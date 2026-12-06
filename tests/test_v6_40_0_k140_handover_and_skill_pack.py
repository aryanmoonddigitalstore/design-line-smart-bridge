# -*- coding: utf-8 -*-
"""Verification Suite for v6.40.0 (K-140, K-141, K-142):
1. Protected Base HTML (`809,216` bytes) & `APP_VERSION == "6.40.0"`.
2. Inbuilt AI keeps Bridge Setup, File Intake & MIDAS tools while removing Report-making tools (`create_document`, `generate_detailed_bridge_estimate`).
3. 3D Rebar Studio keeps Component 3D `.LSP` Template Import (`#rs-btn-imp-lsp` + `DL_IMPORTED_LSP_STORE`) with zero manual bar/mouse editing UI.
4. `POST /api/stage3/export-handover-pack` produces valid Contract-v1.0 `Bridge_Handover_Pack.zip` (`0` DXF errors, `gate0_validation.ok == True`, imported `.lsp` preserved).
5. `GET /api/stage3/download-bridge-skill` streams complete portable `bridge-gfc-suite.zip` (with `styles/STYLE_INDEX.json`, 3D slicer, LSP composer, 4-Vol Report & BOQ engines).
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


def test_v640_version_and_protected_master_html():
    from app.app_paths import APP_VERSION
    from app.html_wrapper import BASE_HTML_PATH, build_wrapped_html

    assert tuple(int(x) for x in APP_VERSION.split(".")) >= (6, 40, 0)
    assert BASE_HTML_PATH.stat().st_size == 809_216
    wrapped = build_wrapped_html()
    assert f"/static/midas_plugin.js?v={APP_VERSION}" in wrapped
    assert f"/static/rebar_studio_panel.js?v={APP_VERSION}" in wrapped
    assert f"/static/ai_copilot.js?v={APP_VERSION}" in wrapped


def test_v640_inbuilt_ai_report_tools_removed():
    from app.ai_copilot import COPILOT_TOOLS, _SERVER_TOOL_NAMES

    tool_names = {t["function"]["name"] for t in COPILOT_TOOLS}
    assert "create_document" not in tool_names
    assert "generate_detailed_bridge_estimate" not in tool_names
    assert "create_document" not in _SERVER_TOOL_NAMES
    assert "generate_detailed_bridge_estimate" not in _SERVER_TOOL_NAMES

    # Core Bridge Design, Intake & Handover tools remain intact
    for keep in ("search_kb", "update_bridge_parameters", "extract_bridge_inputs_from_files", "export_deliverable"):
        assert keep in tool_names

    exp_tool = next(t["function"] for t in COPILOT_TOOLS if t["function"]["name"] == "export_deliverable")
    enums = exp_tool["parameters"]["properties"]["kind"]["enum"]
    assert "handover_pack" in enums
    assert "gfc_zip" not in enums


def test_v640_rebar_studio_keeps_lsp_import_and_removes_manual_editing():
    rs_src = (ROOT / "frontend" / "rebar_studio_panel.js").read_text(encoding="utf-8")
    assert 'id="rs-btn-imp-lsp"' in rs_src
    assert "DL_IMPORTED_LSP_STORE" in rs_src
    assert 'activeView: "3d"' in rs_src
    # Manual bar editing UI removed from renderTabHTML
    assert 'data-rs-ltab="layers"' not in rs_src
    assert "data-rs-edit-tpl=" not in rs_src
    assert 'id="rs-btn-add-layer"' not in rs_src


def test_v640_export_handover_pack_and_gate0_validation():
    from app.server import app

    client = TestClient(app)
    payload = {
        "P": {"type": "psci", "spans": 1, "total": 45.0, "cw": 7.5, "foundAbut": "open", "fckG": 50, "fckD": 40, "sbcOv": 320},
        "R": {"D": 3.02},
        "sor_id": "haryana_hsr_2024",
        "title_meta": {
            "project_title": "1x45m PSC I-Girder Bridge at Hisar",
            "client_name": "EXECUTIVE ENGINEER, PWD B&R HISAR",
            "consultant_name": "DESIGN LINE CONSULTANCY SERVICES",
            "drawing_prefix": "DLCS/HSR/2026",
        },
        "imported_lsp_files": {
            "psci_girder": {
                "filename": "Custom_3D_Girder_Template.lsp",
                "content": ";; Custom 3D Component Template\n(setq *DL_PARAMS* '((\"MODULE_ID\" . \"CUSTOM\")))\n",
            }
        },
    }
    resp = client.post("/api/stage3/export-handover-pack", json=payload)
    assert resp.status_code == 200, resp.text
    j = resp.json()
    assert j["ok"] is True
    assert j["gate0_validation"]["ok"] is True, j["gate0_validation"]
    assert j["imported_lsp_count"] == 1
    assert j["entity_counts"]["concrete_meshes"] >= 10
    assert j["entity_counts"]["rebar_polylines"] >= 100

    zp = ROOT / "generated_gfc_sheets" / j["sub_dir"] / j["zip_filename"]
    assert zp.is_file()
    with zipfile.ZipFile(zp) as zf:
        names = set(zf.namelist())
        assert "Bridge_Handover_Pack/01_3D_BIM/Bridge_3D_BIM.dxf" in names
        assert "Bridge_Handover_Pack/01_3D_BIM/Bridge_3D_Concrete_Only.dxf" in names
        assert "Bridge_Handover_Pack/02_Master_Handover/bridge_3d_handover.json" in names
        assert "Bridge_Handover_Pack/03_MIDAS_Raw/run_summary.json" in names
        assert "Bridge_Handover_Pack/04_Imported_3D_LSP/Custom_3D_Girder_Template.lsp" in names

        dxf_bytes = zf.read("Bridge_Handover_Pack/01_3D_BIM/Bridge_3D_BIM.dxf")
        doc = ezdxf.read(io.StringIO(dxf_bytes.decode("utf-8", errors="ignore")))
        assert len(doc.audit().errors) == 0

        ho = json.loads(zf.read("Bridge_Handover_Pack/02_Master_Handover/bridge_3d_handover.json").decode("utf-8"))
        assert ho["schema_version"] == "1.0"
        assert tuple(int(x) for x in ho["app_version"].split(".")) >= (6, 40, 0)
        assert len(ho["midas_analysis"]["bearing_schedule"]["bearings"]) == 6


def test_v640_download_bridge_skill_zip():
    from app.server import app

    client = TestClient(app)
    r = client.get("/api/stage3/download-bridge-skill")
    assert r.status_code == 200, r.text
    assert "application/zip" in r.headers.get("content-type", "")
    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        names = set(zf.namelist())
    for req_file in (
        "bridge-gfc-suite/SKILL.md",
        "bridge-gfc-suite/HANDOVER_CONTRACT_v1.md",
        "bridge-gfc-suite/styles/STYLE_INDEX.json",
        "bridge-gfc-suite/scripts/style_profile_manager.py",
        "bridge-gfc-suite/scripts/slice_3d_bim_to_views.py",
        "bridge-gfc-suite/scripts/compose_bridge_lsp_sheet.py",
        "bridge-gfc-suite/scripts/build_psc_gfc_pack.py",
        "bridge-gfc-suite/scripts/build_consultant_report.py",
        "bridge-gfc-suite/scripts/build_boq_estimate.py",
        "bridge-gfc-suite/scripts/qa_gate_verify.py",
    ):
        assert req_file in names, f"Missing {req_file} inside bridge-gfc-suite.zip"
