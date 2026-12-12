"""End-to-end tests for K-199 (6-layer dimension/variable sync) & K-200 (Component #2: PSC Cross Girder & Diaphragm)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient

from app.bar_steel_decision_engine import build_bridge_bar_decision_board
from app.components.psc_cross_girder_parametric import (
    CROSS_GIRDER_NAMED_SHEETS,
    build_complete_cross_girder_pack,
    build_cross_girder_bar_registry,
    build_psc_cross_girder_spec,
)
from app.components.psc_l_girder_parametric import build_master_bar_registry, build_psc_lgirder_spec
from app.server import app

client = TestClient(app)


def test_k199_psc_lgirder_no_double_500mm_subtraction_and_grade_and_endblock_sync():
    # 3D Studio sends params.span = 44500 mm (= L_total for 45m span) -> MUST NOT subtract 500mm twice!
    sp45 = build_psc_lgirder_spec(
        app_P={"total": 45.0, "spans": 2, "W": 8.4, "fckG": 50, "fckD": 40, "rebarGrade": "Fe550D", "clearCover": 45},
        app_res={"S": {"bw": 0.32, "ds": 0.225, "D": 3.025, "Dg": 2.80}},
        overrides={
            "span": 44500,
            "bars": {"5": {"dia": 20, "nos": 8}, "M1": {"dia": 16}, "m1": {"dia": 10, "spacing": 100}},
        },
    )
    assert sp45["L_total"] == 44500.0
    assert abs(sp45["span_m"] - 45.0) < 0.05
    assert sp45["span_label"] == "SPAN 2x45.0 m"
    assert sp45["grade_steel"] == "Fe 550D"
    assert sp45["bw_mid"] == 320.0
    assert sp45["cover_mm"] == 45.0
    assert sp45["mesh_m1"]["dia"] == 10 and sp45["mesh_m1"]["pitch"] == 100.0
    assert sp45["endblock_geom"]["bar_5"]["dia"] == 20
    assert sp45["endblock_geom"]["bar_5"]["nos"] == 8
    assert sp45["endblock_geom"]["mesh_M1"]["dia"] == 16

    reg = build_master_bar_registry(sp45)
    m1_row = next(b for b in reg["bars"] if b["mark"] == "M1")
    b5_row = next(b for b in reg["bars"] if b["mark"] == "5")
    assert m1_row["dia_mm"] == 16
    assert b5_row["dia_mm"] == 20 and b5_row["count_per_girder"] == 16  # 2 ends × 8 nos


def test_k199_steel_decision_board_syncs_dman_ds_fy_and_cover():
    board_shallow = build_bridge_bar_decision_board({
        "stage": "preliminary",
        "P": {"type": "psci", "total": 24.0, "spans": 1, "W": 8.4, "dAuto": False, "Dman": 1.65, "ds": 0.22, "fckG": 45, "rebarGrade": "Fe500D", "clearCover": 45},
    })
    board_deep = build_bridge_bar_decision_board({
        "stage": "preliminary",
        "P": {"type": "psci", "total": 24.0, "spans": 1, "W": 8.4, "dAuto": False, "Dman": 2.40, "ds": 0.22, "fckG": 45, "rebarGrade": "Fe550D", "clearCover": 45},
    })
    assert board_shallow["ok"] and board_deep["ok"]
    assert board_shallow["bridge_meta"]["overall_depth_mm"] == 1650
    assert board_deep["bridge_meta"]["overall_depth_mm"] == 2400
    assert board_deep["bridge_meta"]["fy_mpa"] == 550.0
    assert board_deep["bridge_meta"]["clear_cover"] == 45.0
    # Verify psci_girder params actually picked up live Dman (1650 vs 2400)!
    r_sh = next(r for r in board_shallow["rows"] if r["component"] == "psci_girder")
    r_dp = next(r for r in board_deep["rows"] if r["component"] == "psci_girder")
    assert r_sh["params_used"]["girderD"] == 1650
    assert r_dp["params_used"]["girderD"] == 2400
    assert r_sh["params_used"]["span"] == 23500


def test_k200_cross_girder_parametric_engine_and_3size_stress(tmp_path: Path):
    # 1. Ref 45m 3-girder 8.4m
    p1 = build_complete_cross_girder_pack(
        tmp_path / "ref45",
        app_P={"type": "psci", "total": 45.0, "spans": 1, "W": 8.4, "fckG": 50, "fckD": 40, "rebarGrade": "Fe500D"},
        render_previews=False,
    )
    assert p1["ok"] is True
    assert p1["n_girders"] == 3 and p1["D_mm"] == 2800.0
    assert p1["3d_verification"]["protrusions"] == 0
    assert p1["3d_verification"]["audit_errors"] == 0
    assert len(p1["sheets"]) == 3
    for sh in p1["sheets"]:
        assert sh["audit_errors"] == 0 and sh["text_oob"] == 0

    # 2. Wide 4-girder 12.0m bridge with Fe550D & thicker 450/350mm diaphragms + bar overrides
    spec_4g = build_psc_cross_girder_spec(
        app_P={"type": "psci", "total": 24.0, "spans": 1, "W": 12.0, "midasNgOv": 4, "dAuto": False, "Dman": 1.975, "ds": 0.225, "fckG": 45, "fckD": 35, "rebarGrade": "Fe550D"},
        overrides={"end_xg_w": 450, "int_xg_w": 350, "bars": {"c1": {"dia": 28}, "i2": {"dia": 25}}},
    )
    assert spec_4g["n_girders"] == 4
    assert spec_4g["D"] == 1750.0
    assert spec_4g["end_xg_w"] == 450.0 and spec_4g["int_xg_w"] == 350.0
    assert spec_4g["end_bars"]["m2"]["width"] == 375.0
    assert spec_4g["end_bars"]["c1"]["dia"] == 28
    assert spec_4g["int_bars"]["i2"]["dia"] == 25
    reg = build_cross_girder_bar_registry(spec_4g)
    assert reg["bar_count_marks"] == 26
    assert reg["end_xg_steel_kg"] > 500.0 and reg["int_xg_steel_kg"] > 500.0


def test_k200_cross_girder_live_api_and_paired_bundle():
    # 1. Paired bundle list has 3 named native sheets (no SH1/SH2/SH3)
    rb = client.get("/api/template-bundles?component=cross_girder")
    assert rb.status_code == 200
    bundles = rb.json()["bundles"]
    std = next(b for b in bundles if b["bundle_id"] == "STD_BUNDLE_CROSS_GIRDER")
    sids = [s["sheet_id"] for s in std["sheets_2d"]]
    assert sids == [s["sheet_id"] for s in CROSS_GIRDER_NAMED_SHEETS]

    # 2. Live paired 2D render returns real native AutoCAD preview PNG + 26-bar registry
    rl = client.post(
        "/api/template-bundles/STD_BUNDLE_CROSS_GIRDER/render-live-2d",
        json={
            "sheet_id": "02_End_Cross_Girder_Reinforcement_Details",
            "P": {"type": "psci", "total": 45.0, "spans": 1, "W": 8.4, "fckG": 50, "fckD": 40, "rebarGrade": "Fe500D"},
            "cover": 45,
        },
    )
    assert rl.status_code == 200
    dl = rl.json()
    assert dl["ok"] is True and dl["native_engine"] is True
    assert len(dl["preview_png_b64"]) > 2000
    assert dl["bar_registry"]["bar_count_marks"] == 26

    # 3. Single DXF export returns valid AutoCAD R2018 DXF with 0 audit errors
    rd = client.post(
        "/api/components/cross_girder/export-sheet-dxf",
        json={
            "sheet_id": "03_Intermediate_Cross_Girder_Reinforcement_Details",
            "P": {"type": "psci", "total": 24.0, "spans": 1, "W": 10.5, "midasNgOv": 4, "dAuto": False, "Dman": 1.95, "ds": 0.22},
        },
    )
    assert rd.status_code == 200
    doc = ezdxf.read(io.StringIO(rd.content.decode("utf-8", errors="ignore")))
    assert len(doc.audit().errors) == 0

    # 4. Native 3D + 3×2D ZIP export contains all 6 expected artifacts
    rz = client.post(
        "/api/components/cross_girder/export-native-zip",
        json={"P": {"type": "psci", "total": 45.0, "spans": 1, "W": 8.4, "fckG": 50, "fckD": 40}},
    )
    assert rz.status_code == 200
    with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
        names = set(zf.namelist())
        assert "00_PSC_Cross_Girder_Diaphragm_3D_Model.dxf" in names
        assert "00_Cross_Girder_Master_Bar_Registry.json" in names
        assert "01_Cross_Girder_and_Diaphragm_Concrete_Dimensions.dxf" in names
        assert "02_End_Cross_Girder_Reinforcement_Details.dxf" in names
        assert "03_Intermediate_Cross_Girder_Reinforcement_Details.dxf" in names
