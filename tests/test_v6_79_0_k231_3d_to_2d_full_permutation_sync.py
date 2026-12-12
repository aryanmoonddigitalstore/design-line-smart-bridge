"""v6.79.0 (K-231): Complete 3D-to-2D Component Synchronization & Permutation Matrix Tests.

Verifies 1:1 geometric & shape parity between Stage-1 3D Viewer and ALL 6 2D engines +
Pure 3D DXF + Dual Steel Check + Frontend Payloads across all 3 primary bridge types:
  - PSC I-Girder (`psci`)
  - RCC Bulb-T Girder (`tbeam`)
  - Composite Steel Plate Girder (`splate`)
"""
from __future__ import annotations

from pathlib import Path

import ezdxf
import pytest
from fastapi.testclient import TestClient

from app.bar_steel_decision_engine import build_bridge_bar_decision_board
from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf
from app.bridge_3d_raw_views_exporter import export_3d_to_2d_formatted_gad
from app.component_shape_settings import (
    normalize_abut_type,
    normalize_found_kind,
    normalize_pier_type,
    resolve_bridge_3d_to_2d_state,
)
from app.components.composite_steel_girder_parametric import (
    build_composite_steel_spec,
    generate_sheet_01_composite_gad,
)
from app.components.pile_abutment_parametric import build_pile_abutment_spec
from app.components.pile_pier_parametric import (
    build_pile_pier_3d_rebar_cage,
    build_pile_pier_spec,
    generate_sheet_01_pier_pile_cap,
    generate_sheet_02_wall_pier_and_cap,
)
from app.components.psc_abutment_parametric import build_psc_abutment_spec
from app.components.psc_gad_bearing_parametric import (
    build_psc_gad_bearing_spec,
    generate_gad_sheet_01,
    generate_gad_sheet_02,
)
from app.components.universal_standard_gad_parametric import (
    build_standard_gad_spec,
    generate_standard_gad_sh01,
    generate_standard_gad_sh02,
)
from app.parametric_gfc_context import extract_unified_gfc_context
from app.parametric_gfc_dxf_engine import (
    build_parametric_sh01_gad1,
    build_parametric_sh02_gad2,
    build_parametric_sh04_pier_or_deck,
)
from app.server import app as fastapi_app

REPO_ROOT = Path(__file__).resolve().parent.parent


def _all_texts(dxf_path: Path) -> str:
    doc = ezdxf.readfile(str(dxf_path))
    parts = []
    for e in doc.modelspace():
        if e.dxftype() == "TEXT":
            parts.append(str(e.dxf.text or ""))
        elif e.dxftype() == "MTEXT":
            parts.append(str(e.text or ""))
        elif e.dxftype() == "DIMENSION":
            parts.append(str(getattr(e.dxf, "text", "") or ""))
    return "\n".join(parts)


# =============================================================================
# 1. CANONICAL 3D-TO-2D RESOLVER UNIT MATRIX
# =============================================================================

def test_canonical_resolver_normalizes_all_stage1_enums():
    assert normalize_pier_type("single") == "circ"
    assert normalize_pier_type("Single Circular Column") == "circ"
    assert normalize_pier_type("multi") == "multi"
    assert normalize_pier_type("wall") == "wall"
    assert normalize_pier_type("hammer") == "hammer"
    assert normalize_abut_type("counterfort") == "cfort"
    assert normalize_abut_type("spill") == "spill"
    assert normalize_abut_type("wall") == "wall"
    assert normalize_found_kind("pile12") == "pile"
    assert normalize_found_kind("open") == "open"
    assert normalize_found_kind("raft") == "raft"
    assert normalize_found_kind("well") == "well"

    # Stage-1 "single" + "auto" foundation resolved from res + 1 footpath LEFT + 1-way left camber
    st = resolve_bridge_3d_to_2d_state(
        app_P={"type": "psci", "spans": 3, "total": 90.0, "W": 11.5, "pier": "single", "abutType": "counterfort", "foundPier": "auto", "foundAbut": "auto", "foot": 1},
        app_res={"pier": {"ptype": "single", "fnd": {"kind": "well"}}, "ab": {"f": {"kind": "pile"}}},
        component_shapes={"pier_cap_profile": "curved", "pier_wall_cutwater": "pointed", "deck_camber_type": "one_way_left", "deck_camber_pct": 3.0},
    )
    assert st["pier_type"] == "circ"
    assert st["pier_n_cols"] == 1
    assert st["abut_type"] == "cfort"
    assert st["found_pier"] == "well"
    assert st["found_abut"] == "pile"
    assert st["foot_count"] == 1
    assert st["has_fp_left"] is True
    assert st["has_fp_right"] is False
    assert st["deck_camber_type"] == "one_way_left"
    assert st["deck_camber_pct"] == 3.0
    assert st["pier_cap_profile"] == "curved"
    assert st["pier_wall_cutwater"] == "pointed"
    assert st["component_shapes"] == st["shapes"]


# =============================================================================
# 2. FULL 3-BRIDGE x PIER x FOUNDATION x ABUTMENT x FOOTPATH x CAMBER MATRIX
# =============================================================================

@pytest.mark.parametrize(
    "case_id,P_in,shp_in,exp_pier_txt,exp_found_pier",
    [
        (
            "psci_3sp_wall_semi_pile_open_1fp_1wayL",
            {"type": "psci", "spans": 3, "total": 90.0, "W": 11.5, "Wc": 7.5, "foot": 1, "footWOv": 1.5, "pier": "wall", "foundPier": "pile12", "foundAbut": "open", "abutType": "wall"},
            {"pier_wall_cutwater": "semicircular", "pier_cap_profile": "curved", "footing_profile": "sloped", "deck_camber_type": "one_way_left", "deck_camber_pct": 2.5},
            "SEMICIRC. CUTWATER",
            "pile",
        ),
        (
            "tbeam_2sp_wall_pointed_open_cfort_2fp_2way",
            {"type": "tbeam", "spans": 2, "total": 40.0, "W": 11.5, "Wc": 7.5, "foot": 2, "footWOv": 1.5, "pier": "wall", "foundPier": "open", "foundAbut": "open", "abutType": "counterfort"},
            {"pier_wall_cutwater": "pointed", "pier_cap_profile": "flat", "footing_profile": "stepped", "wing_wall_type": "splayed_30", "deck_camber_type": "two_way"},
            "60 DEG POINTED CW",
            "open",
        ),
        (
            "splate_3sp_multi3_well_spill_0fp_1wayR",
            {"type": "splate", "spans": 3, "total": 108.0, "W": 13.5, "Wc": 12.5, "foot": 0, "pier": "multi", "pierCols": 3, "foundPier": "well", "foundAbut": "pile12", "abutType": "spill"},
            {"pier_cap_profile": "curved", "pier_col_collar": True, "deck_camber_type": "one_way_right", "deck_camber_pct": 2.5},
            "3x1200 DIA COLS",
            "well",
        ),
        (
            "psci_2sp_hammer_chamfered_sq",
            {"type": "psci", "spans": 2, "total": 60.0, "W": 10.5, "Wc": 7.5, "foot": 1, "footWOv": 1.5, "pier": "hammer", "foundPier": "pile12", "foundAbut": "pile12", "abutType": "wall"},
            {"pier_cap_profile": "chamfered", "pier_wall_cutwater": "square", "deck_camber_type": "two_way"},
            "HAMMERHEAD",
            "pile",
        ),
        (
            "tbeam_2sp_single_curved_flat",
            {"type": "tbeam", "spans": 2, "total": 36.0, "W": 8.5, "Wc": 7.5, "foot": 0, "pier": "single", "foundPier": "raft", "foundAbut": "open", "abutType": "wall"},
            {"pier_cap_profile": "curved", "footing_profile": "flat", "pier_col_collar": True},
            "SINGLE COL",
            "raft",
        ),
    ],
)
def test_standard_gad_sh01_sh02_full_3bridge_permutation_sync(tmp_path: Path, case_id, P_in, shp_in, exp_pier_txt, exp_found_pier):
    spec = build_standard_gad_spec(app_P=P_in, component_shapes=shp_in)
    assert spec["found_pier"] == exp_found_pier
    d1 = tmp_path / f"{case_id}_SH01.dxf"
    d2 = tmp_path / f"{case_id}_SH02.dxf"
    st1 = generate_standard_gad_sh01(spec, d1)
    st2 = generate_standard_gad_sh02(spec, d2)
    assert st1["dxf_audit_errors"] == 0 and st1["text_oob"] == 0
    assert st2["dxf_audit_errors"] == 0 and st2["text_oob"] == 0
    txt2 = _all_texts(d2)
    assert "SECTION 2-2 (AT PIER" in txt2
    assert exp_pier_txt in txt2
    # Dual side-by-side Pier & Abutment foundation plans on multi-span SH-02!
    assert "PIER " in txt2 and "ABUTMENT " in txt2


@pytest.mark.parametrize("bt,pier_t,cw,fp_kind", [
    ("psci", "wall", "semicircular", "pile12"),
    ("tbeam", "wall", "pointed", "open"),
    ("psci", "hammer", "square", "pile12"),
    ("splate", "multi", "semicircular", "well"),
    ("tbeam", "single", "semicircular", "raft"),
])
def test_stage3_pile_pier_2d_and_3d_cage_zero_protrusions(tmp_path: Path, bt, pier_t, cw, fp_kind):
    P = {"type": bt, "spans": 3, "total": 90.0, "W": 11.5, "pier": pier_t, "pierCols": 3, "foundPier": fp_kind, "foundAbut": "open"}
    shp = {"pier_wall_cutwater": cw, "pier_cap_profile": "curved", "footing_profile": "sloped"}
    spec = build_pile_pier_spec(app_P=P, overrides={"component_shapes": shp})
    exp_pt = "circ" if pier_t == "single" else pier_t
    assert spec["pier_type"] == exp_pt
    if exp_pt == "hammer":
        assert spec["W_pier_stem"] < spec["W_pier_tot"]
    cage = build_pile_pier_3d_rebar_cage(spec)
    assert cage["protrusions"] == 0
    s1 = generate_sheet_01_pier_pile_cap(spec, tmp_path / f"{bt}_{pier_t}_SH01.dxf")
    s2 = generate_sheet_02_wall_pier_and_cap(spec, tmp_path / f"{bt}_{pier_t}_SH02.dxf")
    assert s1["dxf_audit_errors"] == 0 and s1["text_oob"] == 0
    assert s2["dxf_audit_errors"] == 0 and s2["text_oob"] == 0
    if exp_pt == "hammer":
        assert "HAMMERHEAD" in _all_texts(tmp_path / f"{bt}_{pier_t}_SH02.dxf")


@pytest.mark.parametrize("bt,pier_t,fp_n,cam_t", [
    ("psci", "wall", 1, "one_way_left"),
    ("tbeam", "hammer", 2, "two_way"),
    ("splate", "multi", 0, "one_way_right"),
])
def test_3d_to_2d_projected_gad_unoccluded_pier_and_slice(tmp_path: Path, bt, pier_t, fp_n, cam_t):
    P = {"type": bt, "spans": 3, "total": 90.0, "W": 12.0, "Wc": 7.5 if fp_n else 11.0, "foot": fp_n, "pier": pier_t, "pierCols": 3, "foundPier": "pile12", "foundAbut": "open"}
    shp = {"pier_wall_cutwater": "semicircular", "pier_cap_profile": "curved", "deck_camber_type": cam_t, "deck_camber_pct": 2.5}
    res = export_3d_to_2d_formatted_gad({"P": P, "component_shapes": shp}, out_dir=tmp_path, dpi=120)
    assert res["ok"] is True
    assert res["audit"]["dxf_audit_errors"] == 0
    assert res["audit"]["text_oob"] == 0
    placed = res["placed_views"]
    assert "pier_transverse_elevation" in placed
    assert "section_50" in placed
    assert placed["section_50"]["polys"] >= 1
    assert placed["pier_transverse_elevation"]["segments_visible"] > 20


def test_formal_gfc_and_pure_3d_dxf_single_hammer_wall_sync(tmp_path: Path):
    for pier_in, exp_pt, exp_cols in (("single", "circ", 1), ("wall", "wall", 1), ("hammer", "hammer", 1), ("multi", "multi", 3)):
        P = {"type": "tbeam", "spans": 2, "total": 40.0, "W": 12.0, "foot": 1, "pier": pier_in, "pierCols": 3, "abutType": "spill", "foundPier": "pile12", "foundAbut": "open"}
        shp = {"pier_wall_cutwater": "pointed", "pier_cap_profile": "curved", "deck_camber_type": "one_way_left", "deck_camber_pct": 2.5}
        ctx = extract_unified_gfc_context({"P": P, "component_shapes": shp}, skip_live_rebar_eval=True)
        assert ctx.pier_type == exp_pt
        assert ctx.pier_n_cols == exp_cols
        assert ctx.abut_type == "spill"
        assert ctx.deck_camber_type == "one_way_left"
        assert ctx.pier_wall_cutwater == "pointed"
        sh1 = build_parametric_sh01_gad1(ctx)
        sh2 = build_parametric_sh02_gad2(ctx)
        sh4 = build_parametric_sh04_pier_or_deck(ctx)
        assert len(sh1.doc.audit().errors) == 0
        assert len(sh2.doc.audit().errors) == 0
        assert len(sh4.doc.audit().errors) == 0

    # Pure 3D DXF across composite steel (splate) + 1 footpath + 1-way camber + well foundation
    out_3d = export_pure_3d_bridge_dxf(
        {"P": {"type": "splate", "spans": 3, "total": 108.0, "W": 13.5, "foot": 1, "pier": "multi", "pierCols": 3, "foundPier": "well", "foundAbut": "open", "abutType": "counterfort"},
         "component_shapes": {"deck_camber_type": "one_way_right", "pier_col_collar": True},
         "concrete_only": True, "render_preview": False},
        out_dir=tmp_path,
    )
    assert out_3d["ok"] is True
    assert int((out_3d.get("audit") or {}).get("dxf_audit_errors", 0)) == 0


def test_stage3_psc_gad_bearings_composite_steel_and_abutments_sync(tmp_path: Path):
    P_psc = {"type": "psci", "spans": 3, "total": 90.0, "W": 11.5, "foot": 1, "pier": "wall", "foundPier": "pile12", "foundAbut": "open", "abutType": "wall"}
    shp = {"pier_wall_cutwater": "pointed", "deck_camber_type": "one_way_left", "deck_camber_pct": 2.5, "wing_wall_type": "splayed_30"}
    gbs = build_psc_gad_bearing_spec(app_P=P_psc, overrides={"component_shapes": shp})
    assert gbs["pier_type"] == "wall" and gbs["pier_wall_cutwater"] == "pointed" and gbs["foot_count"] == 1 and gbs["deck_camber_type"] == "one_way_left"
    assert generate_gad_sheet_01(gbs, tmp_path / "psc_gb_01.dxf")["dxf_audit_errors"] == 0
    assert generate_gad_sheet_02(gbs, tmp_path / "psc_gb_02.dxf")["dxf_audit_errors"] == 0

    P_csg = {"type": "splate", "spans": 3, "total": 108.0, "W": 13.5, "foot": 0, "pier": "wall", "foundPier": "well", "foundAbut": "open", "abutType": "spill"}
    csg = build_composite_steel_spec(app_P=P_csg, overrides={"component_shapes": shp})
    assert csg["foot_count"] == 0 and csg["fp_w"] == 0.0 and csg["pier_type"] == "wall" and csg["found_pier"] == "well"
    d_csg = tmp_path / "csg_01.dxf"
    assert generate_sheet_01_composite_gad(csg, d_csg)["dxf_audit_errors"] == 0
    assert "FOOTPATH" not in _all_texts(d_csg).split("HALF ROADWAY PLAN")[1].split("\n")[0]

    ab = build_psc_abutment_spec(app_P=P_psc, overrides={"component_shapes": shp})
    pab = build_pile_abutment_spec(app_P=P_psc, overrides={"component_shapes": shp})
    assert ab["wing_wall_type"] == "splayed_30" and pab["wing_wall_type"] == "splayed_30"

    # Dual Steel Check sync
    dc = build_bridge_bar_decision_board({"P": {"type": "psci", "spans": 2, "total": 60.0, "W": 10.5, "pier": "single", "foundPier": "open"}, "res": {}})
    assert isinstance(dc, dict) and dc.get("ok") is not False and len(dc.get("rows") or []) > 0


def test_frontend_and_server_payload_sync_guards():
    midas_js = (REPO_ROOT / "frontend" / "midas_plugin.js").read_text(encoding="utf-8")
    assert "window.DL_COMP_SHAPES" not in midas_js
    assert "window.DLComponentShapes" in midas_js
    assert "snapNow.res || snapNow.R" in midas_js

    tb_js = (REPO_ROOT / "frontend" / "template_bundle_manager.js").read_text(encoding="utf-8")
    assert tb_js.count("component_shapes: shapeCfg") >= 3

    diag_js = (REPO_ROOT / "frontend" / "diagrams_pro.js").read_text(encoding="utf-8")
    assert "DLComponentShapes" in diag_js
    assert "WALL PIER" in diag_js and "HAMMERHEAD PIER" in diag_js

    shp_js = (REPO_ROOT / "frontend" / "component_shape_settings.js").read_text(encoding="utf-8")
    assert 'document.getElementById("sketch")' in shp_js

    srv_py = (REPO_ROOT / "app" / "server.py").read_text(encoding="utf-8")
    assert "import load_component_shapes\n" not in srv_py
    assert "load_component_shape_settings" in srv_py

    # API smoke check (Health 6.79.0 + Standard GAD + Component Shapes)
    client = TestClient(fastapi_app)
    r_hlth = client.get("/api/health")
    v_parts = tuple(int(x) for x in str(r_hlth.json().get("app_version") or "0.0.0").split(".")[:3])
    assert r_hlth.status_code == 200 and v_parts >= (6, 79, 0)

    r_shp = client.get("/api/settings/component-shapes")
    assert r_shp.status_code == 200 and r_shp.json().get("ok") is True

    r_std = client.post(
        "/api/export/standard-gad/render",
        json={
            "P": {"type": "psci", "spans": 3, "total": 90.0, "W": 11.5, "foot": 1, "pier": "wall", "foundPier": "pile12", "foundAbut": "open"},
            "component_shapes": {"pier_wall_cutwater": "pointed", "deck_camber_type": "one_way_left"},
        },
    )
    assert r_std.status_code == 200
    d_std = r_std.json()
    assert d_std.get("ok") is True and len(d_std.get("sheets") or []) == 2
