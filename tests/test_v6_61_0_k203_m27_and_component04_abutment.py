"""v6.61.0 Regression Suite — K-203 / M-27 Girder-to-Deck Containment (2..6 Girders)
+ Component #4 (PSC Abutment, Dirt Wall, Solid Return Wall, Open Raft, Pedestals & Seismic Stoppers)
100% Variable-Driven Native 3D BIM + 3×2D AutoCAD R2018 Engine & Live FastAPI Integration.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import ezdxf
import pytest
from fastapi.testclient import TestClient

from app.components.psc_abutment_parametric import (
    ABUTMENT_NAMED_SHEETS,
    build_abutment_bar_registry,
    build_complete_abutment_pack,
    build_psc_abutment_spec,
)
from app.components.psc_cross_girder_parametric import (
    build_psc_cross_girder_spec,
    generate_single_cross_girder_sheet,
)
from app.components.psc_deck_slab_parametric import build_psc_deck_slab_spec
from app.rebar_builtin_catalog import get_default_builtin_for_component
from app.server import app

client = TestClient(app)


# =============================================================================
# 1. M-27 PHYSICAL GIRDER-TO-DECK CONTAINMENT & PARITY (25/25 W × nG MATRIX)
# =============================================================================
@pytest.mark.parametrize("deck_w_m", [7.5, 8.4, 10.5, 12.5, 16.0])
@pytest.mark.parametrize("n_g", [2, 3, 4, 5, 6])
def test_m27_girder_containment_and_three_component_parity(deck_w_m: float, n_g: int):
    """Outer girders MUST NEVER protrude outside deck_w across all 25 (W × nG) combinations,
    and Cross Girder, Deck Slab, and Abutment must share 1:1 girder spacing & X-coordinates!"""
    P = {"W": deck_w_m, "nGirders": n_g, "total": 45.0, "spans": 1}
    xg = build_psc_cross_girder_spec(app_P=P)
    ds = build_psc_deck_slab_spec(app_P=P)
    ab = build_psc_abutment_spec(app_P=P)

    deck_w_mm = deck_w_m * 1000.0
    for name, sp in (("cross_girder", xg), ("deck_slab", ds), ("abutment", ab)):
        assert sp["n_girders"] == n_g, f"{name} n_girders mismatch"
        max_outer_flange = max(abs(x) for x in sp["girder_xs"]) + sp["bf_top"] * 0.5
        assert max_outer_flange <= deck_w_mm * 0.5 - 149.0, (
            f"M-27 VIOLATION in {name} (W={deck_w_m}m, nG={n_g}): "
            f"outer flange {max_outer_flange:.1f} > deck half {deck_w_mm * 0.5 - 150.0:.1f}"
        )
        assert sp["girder_spacing"] >= sp["bf_top"] + 119.0, (
            f"Flange overlap in {name} (W={deck_w_m}m, nG={n_g}): Sg={sp['girder_spacing']} vs bf_top={sp['bf_top']}"
        )

    assert xg["girder_spacing"] == ds["girder_spacing"] == ab["girder_spacing"]
    assert xg["girder_xs"] == ds["girder_xs"] == ab["girder_xs"]


def test_m27_8400w_6girder_cross_girder_sheet_audits_clean(tmp_path: Path):
    """Exact Kapil Sir screenshot regression case: 8400 mm deck with 6 girders."""
    spec = build_psc_cross_girder_spec(app_P={"W": 8.4, "nGirders": 6, "total": 45.0, "spans": 1})
    out_dxf = tmp_path / "xg_8400_6g.dxf"
    generate_single_cross_girder_sheet(spec, "01_Cross_Girder_and_Diaphragm_Dimensions", out_dxf)
    assert out_dxf.is_file()
    doc = ezdxf.readfile(str(out_dxf))
    assert len(doc.audit().errors) == 0
    n_dims = sum(1 for e in doc.modelspace() if e.dxftype() == "DIMENSION")
    assert n_dims >= 15


# =============================================================================
# 2. COMPONENT #4 ABUTMENT 3-SIZE STRESS TEST, 55-BAR REGISTRY & TYPO FIXES
# =============================================================================
@pytest.mark.parametrize(
    "label,P,ov",
    [
        ("45m_3G_Ref", {"total": 45.0, "spans": 1, "W": 8.4, "nGirders": 3}, {}),
        ("30m_4G_Custom", {"total": 30.0, "spans": 1, "W": 11.5, "nGirders": 4}, {"ab_t": 1100, "L_heel": 7500}),
        ("18m_6G_Tight", {"total": 18.0, "spans": 1, "W": 12.0, "nGirders": 6}, {"ab_t": 850, "L_toe": 1800}),
    ],
)
def test_component04_abutment_3size_pack_containment_and_audit(tmp_path: Path, label: str, P: dict, ov: dict):
    out_dir = tmp_path / label
    summary = build_complete_abutment_pack(out_dir, app_P=P, overrides=ov, render_previews=False)
    assert summary["ok"] is True
    assert summary["total_marks"] == 55
    assert summary["3d_containment"]["protrusions"] == 0
    assert len(summary["sheets"]) == 3

    for sh in summary["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0
        min_dims = 25 if sh["sheet_role"] == "concrete_dimensions" else 5
        assert sh["native_dimensions"] >= min_dims
        doc = ezdxf.readfile(sh["dxf"])
        all_txt = " ".join(
            (e.dxf.text if e.dxftype() == "TEXT" else e.text)
            for e in doc.modelspace()
            if e.dxftype() in ("TEXT", "MTEXT")
        )
        # No raw Unicode Ø blobs in AutoCAD/matplotlib text & no legacy PDF typos
        assert "Ø" not in all_txt
        assert "(8b)" not in all_txt
        assert "r1a" not in all_txt

    # Verify exact mathematical geometric closure & frontend bar-registry schema
    spec = build_psc_abutment_spec(app_P=P, overrides=ov)
    assert spec["cap_w"] == pytest.approx(spec["cap_front_proj"] + spec["ab_t"] + spec["cap_back_proj"], abs=0.5)
    assert spec["L_ftg"] == pytest.approx(spec["L_toe"] + spec["ab_t"] + spec["L_heel"], abs=0.5)
    if label == "45m_3G_Ref":
        assert spec["cap_w"] == pytest.approx(1670.0, abs=0.5)
        assert spec["L_ftg"] == pytest.approx(12500.0, abs=0.5)
        assert spec["H_dw"] == pytest.approx(3522.0, abs=0.5)

    reg = build_abutment_bar_registry(spec)
    assert reg["total_marks"] == 55
    for b in reg["bars"]:
        assert b["dia_mm"] == b["dia"] > 0
        assert b["legs"] in (1, 2, 4, 8)
        assert b["count_per_girder"] == b["qty_per_abutment"] > 0
        assert b["total_weight_kg"] == b["steel_kg"] > 0
        assert b["shape_code_is2502"]
        assert b["structural_function"]


def test_component04_ab01_studio_layers_do_not_corrupt_ref_schedule():
    """Passing default AB-01 studio layers must preserve Ts1=20Ø(5), c1=16Ø(13), c3=16Ø(3)
    while custom edits (e.g., s1 -> 25Ø @ 125) cascade 1:1!"""
    ab01 = get_default_builtin_for_component("abutment")
    ab_state = ab01.get("studioState") or ab01.get("studio_state") or ab01
    layers = [dict(x) for x in ab_state["layers"]]
    spec_def = build_psc_abutment_spec(
        app_P={"total": 45.0, "spans": 1, "W": 8.4, "nGirders": 3},
        overrides={"layers": layers, "cover_mm": 75.0, **ab_state.get("params", {})},
    )
    assert spec_def["deck_w"] == pytest.approx(8400.0, abs=0.5)
    assert spec_def["H_shaft_clr"] == pytest.approx(3643.0, abs=0.5)
    assert spec_def["H_dw"] == pytest.approx(3522.0, abs=0.5)
    assert spec_def["L_heel"] == pytest.approx(9000.0, abs=0.5)
    assert spec_def["cov_f"] == 75.0
    assert spec_def["cov_s"] == 50.0
    assert spec_def["cov_c"] == 45.0
    assert spec_def["bars"]["Ts1"]["dia"] == 20
    assert spec_def["bars"]["c1"]["qty_per_abutment"] == 13
    assert spec_def["bars"]["c3"]["qty_per_abutment"] == 3

    # Edit s1 dia/spacing -> must cascade immediately into bar schedule!
    for ly in layers:
        if ly["mark"] == "s1":
            ly["dia"] = 25
            ly["qty"] = 125
    spec_ed = build_psc_abutment_spec(
        app_P={"total": 45.0, "spans": 1, "W": 8.4, "nGirders": 3},
        overrides={"layers": layers},
    )
    assert spec_ed["bars"]["s1"]["dia"] == 25
    assert spec_ed["bars"]["s1"]["spacing"] == 125


# =============================================================================
# 3. LIVE FASTAPI ENDPOINTS & PAIRED 2D BUNDLE INTEGRATION
# =============================================================================
def test_component04_fastapi_bundle_render_and_exports():
    P = {"total": 45.0, "spans": 1, "W": 8.4, "nGirders": 3, "fckS": 35, "fckD": 40, "rebarGrade": "Fe550D"}

    # 1. Bundle listing exposes 3 Named Abutment Sheets
    r_list = client.get("/api/template-bundles?component_id=abutment")
    assert r_list.status_code == 200
    b_list = r_list.json()["bundles"]
    std_b = next(b for b in b_list if b["bundle_id"] == "STD_BUNDLE_ABUTMENT")
    assert std_b["sheet_count_2d"] == 3
    assert [s["sheet_id"] for s in std_b["sheets_2d"]] == [s["sheet_id"] for s in ABUTMENT_NAMED_SHEETS]

    # 2. Live render of ALL 3 Named 2D Sheets
    for sh in ABUTMENT_NAMED_SHEETS:
        r_ren = client.post(
            "/api/template-bundles/STD_BUNDLE_ABUTMENT/render-live-2d",
            json={"sheet_id": sh["sheet_id"], "P": P, "cover": 50},
        )
        assert r_ren.status_code == 200
        d = r_ren.json()
        assert d["ok"] is True
        assert d["native_engine"] is True
        assert d["component_id"] == "abutment"
        assert len(d["preview_png_b64"]) > 2000
        assert d["native_stats"].get("audit_errors", d["native_stats"].get("dxf_audit_errors", 0)) == 0
        assert len(d["bar_registry"]["bars"]) == 55
        assert d["total_steel_kg"] > 20000.0

    # 3. Bar Registry endpoint
    r_reg = client.post("/api/components/abutment/bar-registry", json={"P": P})
    assert r_reg.status_code == 200
    assert r_reg.json()["registry"]["total_marks"] == 55

    # 4. Single Sheet DXF export endpoint
    r_dxf = client.post(
        "/api/components/abutment/export-sheet-dxf",
        json={"sheet_id": "02_Abutment_Footing_Shaft_Cap_and_DirtWall_Rebar", "P": P},
    )
    assert r_dxf.status_code == 200
    assert b"AC1032" in r_dxf.content and b"EOF" in r_dxf.content[-64:]

    # 5. Complete Native 3D + 3x2D ZIP export endpoint
    r_zip = client.post("/api/components/abutment/export-native-zip", json={"P": P})
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = set(zf.namelist())
        assert "00_Abutment_Complete_3D_Model.dxf" in names
        assert "00_Abutment_Master_Bar_Registry.json" in names
        for sh in ABUTMENT_NAMED_SHEETS:
            assert f"{sh['sheet_id']}.dxf" in names


def test_protected_base_html_untouched():
    base_p = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")
    assert base_p.is_file()
    assert base_p.stat().st_size == 809216
