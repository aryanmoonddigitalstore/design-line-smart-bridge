"""Comprehensive Verification Suite for v6.57.0 (K-185..K-192):
Component #1 (PSC Longitudinal Bulb-I Girder) 100% Variable-Driven Native AutoCAD 3D + 4x2D Engine & App Integration.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient

from app.components.psc_l_girder_parametric import (
    PSC_LGIRDER_NAMED_SHEETS,
    build_complete_psc_lgirder_pack,
    build_master_bar_registry,
    build_psc_lgirder_spec,
)
from app.rebar_builtin_catalog import get_builtins_for_studio_comp
from app.server import app

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_permanent_bar_research_doc_exists_and_logs_all_6_groups():
    doc_repo = PROJECT_ROOT / "docs" / "components" / "01_PSC_L_Girder_Parametric_Bar_Table.md"
    assert doc_repo.is_file(), "Permanent Component #1 bar research file missing in repo docs/components/"
    txt = doc_repo.read_text(encoding="utf-8")
    for token in ("Group 1", "Group 2", "Group 3", "Group 4", "Group 5", "Group 6", "K-185", "K-186", "K-188", "K-189"):
        assert token in txt, f"Missing {token} in Component #1 permanent research doc"


def test_two_bridge_parametric_stress_test_native_autocad_zero_defects(tmp_path: Path):
    """K-190 + K-191 + K-192: Both 45m & 30m custom bridges pass with 0 audit errors, 0 3D protrusions,
    Native DIMENSION entities on all 4 sheets, and 0 fragmented rebar arcs (single Bulge-LWPOLYLINEs).
    """
    res_45 = build_complete_psc_lgirder_pack(
        tmp_path / "case_45m",
        app_P={
            "span": 45.0, "girderDepth": 2.8, "topFlangeWidth": 1.0,
            "webThickness": 0.32, "endBlockWidth": 0.90, "bottomFlangeWidth": 0.90,
            "clearCover": 40, "nCables": 6,
        },
        app_res={"psc": {"nCables": 6, "strandsPerCable": 19}},
        render_previews=False,
    )
    res_30 = build_complete_psc_lgirder_pack(
        tmp_path / "case_30m",
        app_P={
            "span": 30.0, "girderDepth": 2.1, "topFlangeWidth": 1.1,
            "webThickness": 0.30, "endBlockWidth": 0.85, "bottomFlangeWidth": 0.85,
            "clearCover": 45, "nCables": 4,
        },
        app_res={"psc": {"nCables": 4, "strandsPerCable": 12}},
        overrides={"a1": {"dia": 10, "spacing": 175}, "g1": {"dia": 20, "count": 8}},
        render_previews=False,
    )

    assert res_45["ok"] is True
    assert res_30["ok"] is True
    assert res_45["3d_audit_errors"] == 0 and res_45["3d_containment"]["passed"] is True
    assert res_30["3d_audit_errors"] == 0 and res_30["3d_containment"]["passed"] is True
    assert res_45["D_mm"] == 2800.0 and res_30["D_mm"] == 2100.0
    assert res_45["cover_mm"] == 40.0 and res_30["cover_mm"] == 45.0
    assert res_45["n_cables"] == 6 and res_30["n_cables"] == 4
    assert res_45["total_steel_kg_per_girder"] > res_30["total_steel_kg_per_girder"] > 2000.0

    for pack in (res_45, res_30):
        assert len(pack["sheets"]) == 4
        for sh in pack["sheets"]:
            assert sh["audit_errors"] == 0
            assert sh["native_dimensions"] >= 15
            assert sh["fragmented_rebar_arcs"] == 0
        # Check Sheet 02 & Sheet 04 have continuous rebar polylines
        assert pack["sheets"][1]["rebar_polylines"] >= 200
        assert pack["sheets"][3]["rebar_polylines"] >= 80

    # Verify 6x-zoom verified bar fixes in Master Registry JSON
    reg45 = json.loads(Path(res_45["master_bar_registry"]).read_text(encoding="utf-8"))
    reg30 = json.loads(Path(res_30["master_bar_registry"]).read_text(encoding="utf-8"))
    b45 = {b["mark"]: b for b in reg45["bars"]}
    b30 = {b["mark"]: b for b in reg30["bars"]}
    assert b45["a3"]["zone_x_half_mm"][0] >= 1000.0  # Fix a3-2: starts after M1 bursting zone
    assert b45["2a"]["zone_x_half_mm"][0] == 178.0   # K-197: Bar 2a horizontal wide U-bar behind 150mm recess wrapping cones 1&2
    assert "BB" not in b45["2a"]["view_rules"]["sections"]  # Bar 2a ONLY in Sec A-A & C-C
    assert "CC" not in b45["2"]["view_rules"]["sections"]   # Bar 2 ONLY in Sec A-A & B-B
    assert b45["2"]["count_per_girder"] == 16 and b30["2"]["count_per_girder"] == 8  # Dynamic 2*n_upper per end!
    assert b45["5"]["spacing_mm"] == 100.0 and b45["M1"]["zone_x_half_mm"] == [850.0, 1050.0]
    assert "CC" not in b45["1a"]["view_rules"]["sections"]  # Fix EB-1: no 1a in Sec C-C
    assert "CC" not in b45["3"]["view_rules"]["sections"]   # Fix EB-3: no 3 in Sec C-C
    assert b30["a1"]["dia_mm"] == 10 and b30["a1"]["spacing_mm"] == 175.0
    assert b30["g1"]["dia_mm"] == 20 and b30["g1"]["count_per_girder"] == 8


def test_3d_studio_template_layers_cascade_1to1_into_psc_engine():
    """Switching from PI-01 (6x19T) to PI-04 (3x12T) automatically updates cables, spirals & bars."""
    tpls = {t["id"]: t for t in get_builtins_for_studio_comp("psci_girder")}
    sp1 = build_psc_lgirder_spec(app_P={"span": 45.0}, overrides={"layers": tpls["PI-01"]["studioState"]["layers"]})
    sp4 = build_psc_lgirder_spec(app_P={"span": 26.0}, overrides={"layers": tpls["PI-04"]["studioState"]["layers"]})
    assert len(sp1["cables"]) == 6 and sp1["spiral_spec"]["dia"] == 20
    assert len(sp4["cables"]) == 3 and sp4["spiral_spec"]["dia"] == 16
    assert sp4["bars"]["a1"]["dia"] == 10 and sp4["bars"]["a1"]["spacing"] == 200.0
    assert sp4["bars"]["b1"]["count"] == 6


def test_live_fastapi_endpoints_named_sheets_and_native_dxf_exports(tmp_path: Path):
    with TestClient(app) as client:
        # 1. Named 2D sheets (NO generic SH1/SH2/SH3!)
        lst = client.get("/api/template-bundles?component=psci_girder")
        assert lst.status_code == 200
        j = lst.json()
        assert j["ok"] is True
        std = next(b for b in j["bundles"] if b["bundle_id"] == "STD_BUNDLE_PSCI_GIRDER")
        sids = [s["sheet_id"] for s in std["sheets_2d"]]
        assert sids == [s["sheet_id"] for s in PSC_LGIRDER_NAMED_SHEETS]
        assert not any(sid.upper() in ("SH1", "SH2", "SH3") for sid in sids)

        # 2. Live render-live-2d returns REAL Native AutoCAD DXF PNG + 29-Bar Registry
        r_live = client.post(
            "/api/template-bundles/STD_BUNDLE_PSCI_GIRDER/render-live-2d",
            json={
                "sheet_id": "02_L_Girder_Reinforcement_Details",
                "P": {"span": 35.0, "girderDepth": 2.3},
                "params": {"webB": 320, "topFlangeW": 1050},
                "cover": 45,
            },
        )
        assert r_live.status_code == 200
        jl = r_live.json()
        assert jl["ok"] is True and jl["native_engine"] is True
        assert len(jl["preview_png_b64"]) > 5000
        assert jl["native_stats"]["audit_errors"] == 0
        assert jl["native_stats"]["fragmented_rebar_arcs"] == 0
        assert jl["bar_registry"]["bar_count_marks"] == 29
        assert jl["bar_registry"]["governing_variables_mm"]["D"] == 2300.0
        assert jl["bar_registry"]["governing_variables_mm"]["cover_mm"] == 45.0

        # 3. Master Bar Registry endpoint
        r_reg = client.post(
            "/api/components/psci_girder/bar-registry",
            json={"P": {"span": 32.0, "girderDepth": 2.2}, "overrides": {"a1": {"dia": 10, "spacing": 160}}},
        )
        assert r_reg.status_code == 200
        jr = r_reg.json()
        assert jr["ok"] is True and jr["registry"]["bar_count_marks"] == 29
        a1 = next(b for b in jr["registry"]["bars"] if b["mark"] == "a1")
        assert a1["dia_mm"] == 10 and a1["spacing_mm"] == 160.0

        # 4. Single Named Sheet Native DXF download
        r_dxf = client.post(
            "/api/components/psci_girder/export-sheet-dxf",
            json={"sheet_id": "04_End_Block_and_Anchorage_Bursting_Details", "P": {"span": 45.0}},
        )
        assert r_dxf.status_code == 200
        tmp_dxf = tmp_path / "live_sheet04.dxf"
        tmp_dxf.write_bytes(r_dxf.content)
        dxf_doc = ezdxf.readfile(str(tmp_dxf))
        assert len(dxf_doc.audit().errors) == 0
        assert sum(1 for e in dxf_doc.modelspace() if e.dxftype() == "DIMENSION") >= 40

        # 5. Complete Native 3D + 4x2D Pack ZIP download
        r_zip = client.post(
            "/api/components/psci_girder/export-native-zip",
            json={"P": {"span": 30.0, "girderDepth": 2.1, "clearCover": 45}},
        )
        assert r_zip.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
            names = set(zf.namelist())
            assert "00_PSC_L_Girder_3D_Model.dxf" in names
            assert "00_PSC_L_Girder_Master_Bar_Registry.json" in names
            for sh in PSC_LGIRDER_NAMED_SHEETS:
                assert f"{sh['sheet_id']}.dxf" in names
