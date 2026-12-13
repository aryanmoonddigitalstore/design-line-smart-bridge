"""Comprehensive Verification Suite for v6.85.0 (K-237 & K-238):
  - Dedicated Foot Over Bridge (FOB) & Skywalk Suite (9 Structural Types, 6 Layouts, 8 Real Presets)
  - Start-Screen Bridge Suite Launcher (National Road Bridges vs FOB vs Extensible Registry)
  - Full Code Engine: IRC:103-2022, HG 2021, IRC:6 Cl.206.3 & Cl.222, IS:800, IS:875 Hoarding, EN 1990 Vibration (fv/fh), IS:2911 Piles
  - MIDAS Civil NX 3D FEA Mesh Builder, .mct Export & Mocked Live REST API Verification (EIGV + BEAMFORCE + REACTIONG + DISPLACEMENTG)
  - 8-Sheet GFC + Shop Fabrication CAD (0 DXF audit errors), Pure 3D DXF, 10-Sheet Zero-#REF! BOQ Excel & DBR PDF/HTML
"""

from __future__ import annotations

import io
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import ezdxf
import openpyxl
from fastapi.testclient import TestClient

from app.app_paths import APP_VERSION
from app.fob_civil_nx_builder import build_fob_3d_fea_mesh, export_fob_mct, run_fob_midas_civil_nx_check
from app.fob_engine import FOB_PRESETS, FOB_STRUCTURAL_TYPES, analyze_fob
from app.html_wrapper import build_wrapped_html
from app.server import app


def test_01_launcher_and_fob_scripts_wired_and_research_docs_exist() -> None:
    root = Path(__file__).resolve().parents[1]
    assert (root / "docs" / "FOB_COMPLETE_ENGINEERING_AND_CODES_RESEARCH.md").is_file()
    assert (root / "docs" / "FOB_COMMON_MISTAKES_AND_PREFLIGHT_CHECKLIST.md").is_file()
    wrapped = build_wrapped_html()
    assert f"/static/bridge_launcher.js?v={APP_VERSION}" in wrapped
    assert f"/static/fob_3d_viewer.js?v={APP_VERSION}" in wrapped
    assert f"/static/fob_studio.js?v={APP_VERSION}" in wrapped
    assert "/static/vendor/three.min.js?v=r128" in wrapped


def test_02_all_8_presets_and_9_structural_types_analyze_cleanly() -> None:
    tc = TestClient(app)
    r_pr = tc.get("/api/fob/presets")
    assert r_pr.status_code == 200
    meta = r_pr.json()
    assert meta["ok"] is True
    assert len(meta["presets"]) >= 8
    assert len(meta["structural_types"]) == 9
    assert len(meta["layout_types"]) == 6
    assert len(meta["all_sheets"]) == 8

    for pid in FOB_PRESETS:
        r = tc.post("/api/fob/analyze", json={"preset_id": pid})
        assert r.status_code == 200, f"Preset {pid} failed: {r.text}"
        d = r.json()
        assert d["ok"] is True
        assert len(d["member_checks"]) >= 8
        assert len(d["irc103_checks"]) >= 6
        assert d["vibration"]["fn_vert_hz"] > 0.5
        assert d["vibration"]["fn_lat_hz"] > 0.3
        assert "<svg" in d["svgs"]["elevation_svg"]

    # Every structural type builds a valid 3D FEA mesh & valid .mct
    for st in FOB_STRUCTURAL_TYPES:
        ft = st["id"]
        res = analyze_fob({"preset_id": "sector_14_29m_clear", "fob_type": ft, "n_spans": 1, "span_lengths_m": [32.0]})
        mesh = build_fob_3d_fea_mesh(res)
        assert len(mesh["nodes"]) >= 30, f"{ft} too few nodes"
        assert len(mesh["elems"]) >= 40, f"{ft} too few elems"
        assert len(mesh["support_base_nodes"]) >= 4
        for el in mesh["elems"]:
            assert el["n1"] in mesh["nodes"] and el["n2"] in mesh["nodes"]
            assert el["len_m"] >= 0.04
        mct = export_fob_mct(res)
        assert "*NODE" in mct and "*ELEMENT" in mct and "*EIGENVALUE" in mct and "*LOADTOMASS" in mct


def test_03_code_clauses_hoarding_collision_ohe_piles_and_ll_reduction() -> None:
    # 1. Advertisement hoarding MUST increase wind line load
    r_no_h = analyze_fob({"preset_id": "cd_chowk_50m", "has_hoarding": False})
    r_hoard = analyze_fob({"preset_id": "cd_chowk_50m", "has_hoarding": True, "hoarding_height_m": 2.0})
    assert r_hoard["loads"]["wind_line_kN_m"] > r_no_h["loads"]["wind_line_kN_m"] * 1.4

    # 2. IRC:6 Cl. 206.3 span reduction reduces pedestrian LL on 30m span
    r_full = analyze_fob({"preset_id": "sector_14_29m_clear", "apply_irc6_ll_reduction": False})
    r_red = analyze_fob({"preset_id": "sector_14_29m_clear", "apply_irc6_ll_reduction": True})
    assert r_red["loads"]["ped_ll_eff_kpa"] < r_full["loads"]["ped_ll_eff_kpa"]

    # 3. IRC:6 Cl. 222 collision triggers 1000 kN when offset < 4.5m and unprotected
    r_unp = analyze_fob({"preset_id": "cd_chowk_50m", "pier_road_offset_m": 2.0, "pier_crash_protected": False})
    assert r_unp["loads"]["collision_kN"] == 1000.0
    col_ck = next(c for c in r_unp["member_checks"] if c["mark"] == "COL222")
    assert col_ck["status"] == "WARN"

    # 4. Railway 25kV OHE clearance requires >= 6.25m
    r_ohe_fail = analyze_fob({"preset_id": "cd_chowk_50m", "crossing_type": "railway_25kv_ohe", "clear_headroom_m": 5.8})
    clr_ck = next(c for c in r_ohe_fail["irc103_checks"] if "Vertical Clearance" in c["parameter"])
    assert clr_ck["status"] == "FAIL"

    # 5. Bored Pile foundation produces PC1/PC2 pile caps
    r_pile = analyze_fob({"preset_id": "nhai_bowstring_42m"})
    assert r_pile["config"]["foundation_type"] == "bored_piles"
    assert any(f["mark"] == "PC1" and f["kind"] == "pile_cap" for f in r_pile["footings"])


def test_04_midas_civil_nx_fob_rest_verification_mocked() -> None:
    """Verify full MIDAS Civil NX REST sequence + post-processing extraction for FOBs without desktop lock."""
    pushed_endpoints: list[str] = []

    class _FakeMC:
        def __init__(self, *a: Any, **kw: Any) -> None:
            pass

        def verify(self, timeout: int = 5) -> dict[str, Any]:
            return {"ok": True, "status": "connected", "program": "CIVIL_NX"}

        def new_project(self) -> dict[str, Any]:
            pushed_endpoints.append("/doc/NEW")
            return {"ok": True}

        def request(self, method: str, endpoint: str, payload: Any = None, timeout: Any = None) -> dict[str, Any]:
            pushed_endpoints.append(endpoint)
            return {"ok": True, "status": 200, "data": {"ok": True}, "error": None}

        def perform_analysis(self, timeout: Any = None) -> dict[str, Any]:
            pushed_endpoints.append("/doc/ANAL")
            return {"ok": True}

        def steel_code_check(self, arg: Any = None) -> dict[str, Any]:
            pushed_endpoints.append("/post/STEELCODECHECK")
            return {"ok": True, "status": 200}

        def post_table(self, arg: dict[str, Any], timeout: Any = None) -> dict[str, Any]:
            tt = arg.get("TABLE_TYPE")
            if tt == "REACTIONG":
                return {"ok": True, "data": {"TBL_REACTIONG": {"HEAD": ["Node", "Load", "FX", "FY", "FZ", "MX", "MY"], "DATA": [
                    [1, "DL_SW(ST)", 0, 0, 210.5, 0, 0],
                    [2, "SIDL_DECK(ST)", 0, 0, 145.0, 0, 0],
                    [1, "ULS_GRAV(CB:max)", 12, 18, 685.0, 42.0, 35.0],
                    [1, "ULS_UPLIFT(CB:min)", 0, 0, 48.0, 0, 0],
                ]}}}
            if tt == "DISPLACEMENTG":
                return {"ok": True, "data": {"TBL_DISPLACEMENTG": {"HEAD": ["Node", "Load", "DX", "DY", "DZ"], "DATA": [
                    [10, "LL_PED(ST)", 0.001, 0.001, -0.0284],
                    [10, "WIND_TRANS(ST)", 0.001, 0.0085, -0.002],
                ]}}}
            if tt == "BEAMFORCE":
                return {"ok": True, "data": {"TBL_BEAMFORCE": {"HEAD": ["Elem", "Load", "Axial", "Shear-z", "Moment-y"], "DATA": [
                    [1, "ULS_GRAV(CB:max)", -580.0, 45.0, 38.0],
                    [12, "ULS_GRAV(CB:max)", 490.0, 22.0, 18.0],
                    [24, "ULS_GRAV(CB:max)", -460.0, 15.0, 12.0],
                ]}}}
            if tt == "EIGENVALUEMODE":
                return {"ok": True, "data": {"TBL_EIGENVALUEMODE": {"SUB_TABLES": [
                    {"EIGENVALUE ANALYSIS": {"HEAD": ["Mode", "Rad", "Freq", "Period"], "DATA": [
                        [1, 18.2, 2.91, 0.3436],
                        [2, 34.1, 5.42, 0.1845],
                    ]}},
                    {"MODAL PARTICIPATION MASSES PRINTOUT (1)": {"HEAD": ["Mode", "TRAN-X(%)", "TRAN-Y(%)", "TRAN-Z(%)"], "DATA": [
                        [1, 1.2, 68.4, 0.5],
                        [2, 0.4, 1.1, 74.2],
                    ]}},
                ]}}}
            return {"ok": True, "data": {}}

    with patch("app.fob_civil_nx_builder.MidasConnector", _FakeMC), patch("app.fob_civil_nx_builder.open_connector", return_value=_FakeMC()):
        mres = run_fob_midas_civil_nx_check({"preset_id": "cd_chowk_50m"})
    assert mres["ok"] is True
    for ep in ("/doc/NEW", "/db/NODE", "/db/ELEM", "/db/CONS", "/db/STLD", "/db/BMLD", "/db/LTOM", "/db/EIGV", "/db/LCOM-GEN", "/doc/ANAL"):
        assert ep in pushed_endpoints, f"Missing Civil NX call {ep}"
    assert mres["modal"]["fh_hz"] == 2.91
    assert mres["modal"]["fv_hz"] == 5.42
    assert mres["deflections"]["ll_vert_mm"] == 28.4
    assert len(mres["fea_checks"]) == 8


def test_05_8sheet_cad_pure_3d_dxf_boq_and_midas_dbr_report() -> None:
    tc = TestClient(app)

    # 1. Core 5-sheet ZIP (backward compatibility!) & Complete 8-sheet GFC+Fab ZIP (0 DXF audit errors!)
    r_zip5 = tc.post("/api/fob/drawings/zip", json={"preset_id": "cd_chowk_50m"})
    assert r_zip5.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip5.content)) as zf5:
        assert len([n for n in zf5.namelist() if n.endswith(".dxf")]) == 5

    r_zip8 = tc.post("/api/fob/drawings/zip", json={"preset_id": "nhai_bowstring_42m", "include_fabrication": True})
    assert r_zip8.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip8.content)) as zf8:
        dxfs = [n for n in zf8.namelist() if n.endswith(".dxf")]
        pdfs = [n for n in zf8.namelist() if n.endswith(".pdf")]
        assert len(dxfs) == 8 and len(pdfs) == 8
        with tempfile.TemporaryDirectory() as td:
            for dn in dxfs:
                fp = Path(td) / Path(dn).name
                fp.write_bytes(zf8.read(dn))
                doc = ezdxf.readfile(str(fp))
                assert len(doc.audit().errors) == 0, f"{dn} audit errors"

    # 2. Pure 3D FOB DXF (0 audit errors!)
    r_3d = tc.post("/api/fob/3d-dxf", json={"preset_id": "nhai_bowstring_42m"})
    assert r_3d.status_code == 200 and len(r_3d.content) > 4000
    with tempfile.TemporaryDirectory() as td:
        p3 = Path(td) / "fob3d.dxf"
        p3.write_bytes(r_3d.content)
        doc3 = ezdxf.readfile(str(p3))
        assert len(doc3.audit().errors) == 0
        assert len(list(doc3.modelspace())) >= 60

    # 3. MCT download endpoint
    r_mct = tc.post("/api/fob/midas/mct", json={"preset_id": "cd_chowk_50m"})
    assert r_mct.status_code == 200 and "*EIGENVALUE" in r_mct.text and "*NODE" in r_mct.text

    # 4. 10-Sheet BOQ Excel with ZERO #REF! or #NAME? formulas
    r_xl = tc.post("/api/fob/boq/xlsx", json={"preset_id": "nhai_bowstring_42m"})
    assert r_xl.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r_xl.content), data_only=False)
    assert len(wb.sheetnames) == 10
    for sh in wb.sheetnames:
        ws = wb[sh]
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str):
                    assert "#REF!" not in val and "#NAME?" not in val, f"Broken Excel ref in {sh}: {val}"

    # 5. DBR HTML & PDF with IRC:103, Vibration & MIDAS Chapter 3B
    fake_midas = {"fea_checks": [{"mark": "FEA-FV", "member": "3D Vertical Mode", "section": "EIGV", "demand": "5.42 Hz", "capacity": ">= 5.0 Hz", "dc": 0.923, "status": "PASS"}]}
    r_htm = tc.post("/api/fob/report", json={"preset_id": "nhai_bowstring_42m", "format": "html", "midas_results": fake_midas})
    assert r_htm.status_code == 200
    assert "3B. Live MIDAS Civil NX" in r_htm.text and "IRC:103" in r_htm.text and "SETRA" in r_htm.text
    r_pdf = tc.post("/api/fob/report", json={"preset_id": "cd_chowk_50m", "format": "pdf"})
    assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF-")


def test_06_v6_86_k239_support_types_skywalk_and_14layer_pure_3d_dxf() -> None:
    """Verify v6.86.0 (K-239) consulting-grade FOB 3D/2D/CAD/MIDAS 1:1 parity across support types, L-Skywalk & Pure 3D DXF."""
    tc = TestClient(app)

    # 1. /api/fob/presets returns support_types (3 types)
    rp = tc.get("/api/fob/presets")
    assert rp.status_code == 200
    jp = rp.json()
    assert len(jp.get("support_types", [])) == 3
    assert {s["id"] for s in jp["support_types"]} == {"twin_braced_portal", "single_median_pier", "rcc_pier"}

    # 2. Single Median T-Pier + RCC Pier affect engine quantities, geometry.section_dims, 2D Sec B-B SVG & MIDAS 3D mesh!
    r_tp = analyze_fob({"preset_id": "cd_chowk_50m", "support_type": "single_median_pier"})
    r_twin = analyze_fob({"preset_id": "cd_chowk_50m", "support_type": "twin_braced_portal"})
    assert r_tp["geometry"]["support_type"] == "single_median_pier"
    assert r_tp["geometry"]["n_main_columns"] == r_twin["geometry"]["n_main_columns"] - 1
    assert "col" in r_tp["geometry"]["section_dims"] and r_tp["geometry"]["section_dims"]["col"]["b_mm"] >= 200
    mesh_tp = build_fob_3d_fea_mesh(r_tp)
    mesh_twin = build_fob_3d_fea_mesh(r_twin)
    assert len(mesh_tp["support_base_nodes"]) == len(mesh_twin["support_base_nodes"]) - 1

    # 3. L-Skywalk perpendicular arm included in MIDAS Civil NX 3D FEA mesh!
    r_sky = analyze_fob({"preset_id": "huda_city", "layout_plan": "L_skywalk", "skywalk_arm_m": 24.0})
    mesh_sky = build_fob_3d_fea_mesh(r_sky)
    min_y = min(pt[1] for pt in mesh_sky["nodes"].values())
    assert min_y < -20.0, f"L-Skywalk arm missing from MIDAS mesh (min_y={min_y})"

    # 4. 2D Live SVGs reflect Single Median Pier, Steel Box & 25kV OHE cleanly
    r_svgs = tc.post("/api/fob/analyze", json={"preset_id": "cd_chowk_50m", "support_type": "single_median_pier", "fob_type": "steel_box", "crossing_type": "railway_25kv_ohe"})
    assert r_svgs.status_code == 200
    svgs = r_svgs.json()["svgs"]
    assert "SINGLE MEDIAN PIER" in svgs["xsec_svg"] and "25kV OHE" in svgs["xsec_svg"]

    # 5. Pure 3D DXF contains all 14 structured layers (Canopy, Stairs, Escalator, Ramp, Lift, Railings, Foundation)
    r_3d = tc.post("/api/fob/3d-dxf", json={"preset_id": "medanta_inline_split", "n_ramps": 2, "n_lifts": 2, "n_stairs": 2, "n_escalators": 2})
    assert r_3d.status_code == 200
    with tempfile.TemporaryDirectory() as td:
        p3 = Path(td) / "fob3d_full.dxf"
        p3.write_bytes(r_3d.content)
        doc3 = ezdxf.readfile(str(p3))
        assert len(doc3.audit().errors) == 0
        layers_used = {e.dxf.layer for e in doc3.modelspace()}
        for req_l in ("FOB_3D_COLUMNS", "FOB_3D_CHORDS", "FOB_3D_CANOPY", "FOB_3D_RAILINGS", "FOB_3D_STAIRS", "FOB_3D_ESCALATOR", "FOB_3D_RAMP", "FOB_3D_LIFT", "FOB_3D_FOUNDATION"):
            assert req_l in layers_used, f"Missing 3D DXF layer: {req_l}"

