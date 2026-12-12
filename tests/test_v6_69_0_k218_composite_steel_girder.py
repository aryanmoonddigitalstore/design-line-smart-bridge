"""v6.69.0 (K-218) Comprehensive Verification Suite:
  1. Composite Steel Plate Girder Superstructure (3 Named Native 2D AutoCAD R2018 DXFs + 21-Mark 3D Cage, 0 errors/OOB/protrusions).
  2. Live Parametric Reactivity across Span, Girder Count, Dual-Check Steel Plate Variables (`stWebThkMm`, `stTopFlgWMm`,
     `stTopFlgThkMm`, `stBotFlgWMm`, `stBotFlgThkMm`, `steelGrade`) & Composite Deck Rebar Overrides.
  3. Strict Shape Guard (`splate`/`sbox` supported; `psci`/`tbeam` cleanly Coming Soon).
  4. Full FastAPI HTTP Round-Trip: `render-live-2d` (all 3 sheets), `rebar-3d-cage`, batch 3D cages (with Shared Pile Abutment
     `AB-02+PF-01` & Cutwater Wall Pier `PR-01+PF-02`), White A1 Vector PDF, and 1-Click Complete Bridge Master Pack ZIP
     (both Multi-Span Pile -> 7 DXFs AND Single-Span Open Raft -> 6 DXFs!).
  5. Invariants: Protected Base HTML (`809,216 B`) & `APP_VERSION == "6.69.0"`.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app import component_template_bundle as ctb
from app.app_paths import APP_VERSION
from app.components.composite_steel_girder_parametric import (
    COMPOSITE_STEEL_NAMED_SHEETS,
    build_complete_composite_steel_pack,
    build_composite_steel_3d_rebar_cage,
    build_composite_steel_spec,
)
from app.server import app

CSG_3X36M_PILE_P = {
    "type": "splate",
    "spans": 3,
    "total": 108.0,
    "W": 11.85,
    "nG": 4,
    "ds": 0.25,
    "steelGrade": "E350",
    "fckD": 35,
    "fckS": 35,
    "fy": 500,
    "foundAbut": "pile",
    "foundPier": "pile",
    "abutType": "wall",
    "pierType": "wall",
    "pileDia": 1.2,
}

CSG_1X26M_OPEN_P = {
    "type": "splate",
    "spans": 1,
    "total": 26.0,
    "W": 8.5,
    "nG": 3,
    "ds": 0.22,
    "steelGrade": "E250",
    "stWebThkMm": 16,
    "stTopFlgWMm": 400,
    "stTopFlgThkMm": 18,
    "stBotFlgWMm": 440,
    "stBotFlgThkMm": 24,
    "fckD": 35,
    "fckS": 35,
    "foundAbut": "open",
    "abutType": "wall",
}


def test_01_composite_steel_3_sheets_zero_audit_errors_and_zero_3d_protrusions(tmp_path: Path):
    res = build_complete_composite_steel_pack(tmp_path / "csg", app_P=CSG_3X36M_PILE_P, render_previews=False)
    assert res["ok"] is True
    assert len(res["sheets"]) == 3
    assert res["D_steel_mm"] == 2100.0
    assert res["total_structural_steel_mt_per_span"] > 50.0
    assert res["3d_cage_marks"] == 21
    assert res["3d_protrusions"] == 0
    for sh in res["sheets"]:
        assert sh["dxf_audit_errors"] == 0 and sh["text_oob"] == 0
        assert Path(sh["dxf"]).is_file() and Path(sh["dxf"]).stat().st_size > 8_000


def test_02_dual_check_steel_plate_and_deck_rebar_parametric_reactivity():
    sp36 = build_composite_steel_spec(CSG_3X36M_PILE_P)
    sp26 = build_composite_steel_spec(CSG_1X26M_OPEN_P)
    assert sp36["L_cc_exp"] == 36000.0 and sp36["D_steel"] == 2100.0 and sp36["n_girders"] == 4
    assert sp26["L_cc_exp"] == 26000.0 and sp26["n_girders"] == 3 and sp26["deck_w"] == 8500.0
    assert sp26["tw"] == 16 and sp26["bf_top"] == 400 and sp26["tf_top"] == 18 and sp26["bf_bot"] == 440 and sp26["tf_bot"] == 24
    assert sp36["steel_weights_kg"]["total_span_mt"] > sp26["steel_weights_kg"]["total_span_mt"]

    # Deck rebar override sync
    sp_ov = build_composite_steel_spec(CSG_3X36M_PILE_P, overrides={"layers": [{"role": "deck_tr_top", "dia": 16, "qty": 100}]})
    assert sp_ov["deck_bars"]["1"]["dia"] == 16 and sp_ov["deck_bars"]["1"]["spacing"] == 100
    assert build_composite_steel_3d_rebar_cage(sp_ov)["protrusions"] == 0


def test_03_shape_guard_blocks_wrong_bridge_types_and_allows_splate_sbox():
    assert ctb.check_component_shape_2d_compatibility("composite_steel_girder", CSG_3X36M_PILE_P)["supported"] is True
    assert ctb.check_component_shape_2d_compatibility("composite_steel_girder", {**CSG_3X36M_PILE_P, "type": "sbox"})["supported"] is True
    assert ctb.check_component_shape_2d_compatibility("composite_steel_girder", {**CSG_3X36M_PILE_P, "type": "psci"})["supported"] is False
    assert ctb.check_component_shape_2d_compatibility("composite_steel_girder", {**CSG_3X36M_PILE_P, "type": "tbeam"})["supported"] is False


def test_04_live_fastapi_2d_3d_pdf_and_complete_bridge_zip_endpoints():
    client = TestClient(app)

    r_h = client.get("/api/health")
    assert r_h.status_code == 200 and r_h.json()["app_version"] == "6.69.0" == APP_VERSION

    # 1. Live 2D Renders (All 3 Sheets!)
    for sdef in COMPOSITE_STEEL_NAMED_SHEETS:
        r = client.post(
            "/api/template-bundles/STD_BUNDLE_COMPOSITE_STEEL_GIRDER/render-live-2d",
            json={"sheet_id": sdef["sheet_id"], "P": CSG_3X36M_PILE_P},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True and d["native_engine"] is True and len(d["preview_png_b64"]) > 10_000

    # 2. Batch 3D Cages for 3-Span Pile Composite Steel Bridge
    r_3d = client.post("/api/components/psc_complete_bridge/rebar-3d-cages", json={"P": CSG_3X36M_PILE_P})
    assert r_3d.status_code == 200
    d_3d = r_3d.json()
    assert d_3d["bridge_type"] == "splate"
    assert set(d_3d["components"].keys()) == {"composite_steel_girder", "abutment", "pile_pier"}
    assert d_3d["components"]["abutment"]["abutment_engine"] == "AB-02+PF-01"
    assert d_3d["components"]["pile_pier"]["pier_engine"] == "PR-01+PF-02"
    assert d_3d["total_2d_marks_in_3d"] == 21 + 19 + 14

    # 3. Complete Bridge Master Pack ZIP — Multi-Span Pile (3 CSG + 2 Pile Abut + 2 Pile Pier = 7 DXFs!)
    r_zip_pile = client.post("/api/components/composite_steel_complete_bridge/export-master-pack-zip", json={"P": CSG_3X36M_PILE_P})
    assert r_zip_pile.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip_pile.content), "r") as zf:
        dxfs = [n for n in zf.namelist() if n.endswith(".dxf")]
        assert len(dxfs) == 7, f"Expected 7 DXFs (3 CSG + 2 Pile Abut + 2 Pile Pier), got {dxfs}"
        sm = json.loads(zf.read("00_Master_Composite_Steel_Bridge_Summary.json").decode("utf-8"))
        assert sm["ok"] is True and sm["has_wall_pier"] is True and sm["total_structural_steel_mt"] > 150.0

    # 4. Complete Bridge Master Pack ZIP — Single-Span Open Raft (3 CSG + 3 Open Abut = 6 DXFs!)
    r_zip_open = client.post("/api/components/composite_steel_complete_bridge/export-master-pack-zip", json={"P": CSG_1X26M_OPEN_P})
    assert r_zip_open.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip_open.content), "r") as zf:
        dxfs = [n for n in zf.namelist() if n.endswith(".dxf")]
        assert len(dxfs) == 6, f"Expected 6 DXFs (3 CSG + 3 Open Abut), got {dxfs}"
        sm_o = json.loads(zf.read("00_Master_Composite_Steel_Bridge_Summary.json").decode("utf-8"))
        assert sm_o["ok"] is True and sm_o["has_wall_pier"] is False and "AB-01" in sm_o["abutment_type"]

    # 5. White A1 Vector PDF Export
    r_pdf = client.post(
        "/api/components/composite_steel_girder/export-sheet-pdf",
        json={"sheet_id": "02_Composite_Steel_Girder_Elevation_Splices_and_Bracing", "P": CSG_3X36M_PILE_P},
    )
    assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")


def test_05_protected_base_html_invariant():
    base_html = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")
    if base_html.is_file():
        assert base_html.stat().st_size == 809216
