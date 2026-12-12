"""End-to-End Verification Suite for v6.72.0 (K-222):
  - Universal Variable-Driven Standard 2D GAD (SH-01 & SH-02) with 14 Add/Remove Component Toggles
  - Live A1-Formatted 3D -> 2D Projected GAD Exporter
  - Comprehensive Multi-Page Consultant Design Calculation Report (Ch. 0-13 + Annex A-E)
  - 9-Sheet MoRTH Bill 6A/6B BOQ & Detailed Bridge Cost Estimate
  - Dedicated Stage-4 Export AI Assistant (English & Hindi/Hinglish)
  - Sleek 4-Tab Stage-4 Export Hub API & Frontend Wiring
"""
from __future__ import annotations

from pathlib import Path
import openpyxl
import pytest
from fastapi.testclient import TestClient


def test_standard_gad_all_bridge_families_and_zero_defects(tmp_path: Path):
    from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack

    cases = [
        ("psci", {"type": "psci", "spans": 1, "span": 45.0, "W": 12.0, "nG": 4, "foundAbut": "open"}),
        ("tbeam", {"type": "tbeam", "spans": 2, "span": 18.0, "W": 10.5, "nG": 3, "foundAbut": "pile"}),
        ("splate", {"type": "splate", "spans": 3, "span": 36.0, "W": 12.5, "nG": 4, "foundAbut": "pile"}),
        ("slab", {"type": "slab", "spans": 1, "span": 12.0, "W": 8.5, "foundAbut": "open"}),
        ("boxb", {"type": "boxb", "spans": 2, "span": 6.0, "W": 12.0, "foundAbut": "open"}),
    ]
    for bt, P in cases:
        res = build_complete_standard_gad_pack(tmp_path / bt, app_P=P, render_previews=False)
        assert res["ok"] is True
        assert res["bridge_type"] == bt
        assert len(res["sheets"]) == 2
        for sh in res["sheets"]:
            assert int(sh["dxf_audit_errors"]) == 0
            assert int(sh["text_oob"]) == 0
            assert Path(sh["dxf"]).is_file()


def test_standard_gad_14_component_add_remove_toggles(tmp_path: Path):
    import ezdxf
    from app.components.universal_standard_gad_parametric import (
        DEFAULT_GAD_COMPONENTS,
        build_complete_standard_gad_pack,
    )

    assert len(DEFAULT_GAD_COMPONENTS) == 14
    P = {"type": "psci", "spans": 1, "span": 45.0, "W": 12.0, "nG": 4, "foundAbut": "open"}
    all_on = {k: True for k in DEFAULT_GAD_COMPONENTS}
    minimal = {
        k: (k in ("superstructure", "bearings", "foundation", "hydraulic_levels", "girder_inset_and_legend"))
        for k in DEFAULT_GAD_COMPONENTS
    }

    r_full = build_complete_standard_gad_pack(tmp_path / "full", app_P=P, gad_components=all_on, custom_notes=["VERIFY SBC 280 KPA"], render_previews=False)
    r_min = build_complete_standard_gad_pack(tmp_path / "min", app_P=P, gad_components=minimal, render_previews=False)

    e_full = len(list(ezdxf.readfile(r_full["sheets"][0]["dxf"]).modelspace()))
    e_min = len(list(ezdxf.readfile(r_min["sheets"][0]["dxf"]).modelspace()))
    assert e_full > e_min + 20, f"Toggling components OFF must reduce SH-01 entities ({e_full} vs {e_min})"
    assert any("VERIFY SBC 280 KPA" in n for n in r_full["spec"]["notes"])
    assert r_full["spec"]["components"]["footpath"] is True
    assert r_min["spec"]["components"]["stone_pitching"] is False


def test_3d_to_2d_formatted_gad_respects_component_toggles(tmp_path: Path):
    from app.bridge_3d_raw_views_exporter import export_3d_to_2d_formatted_gad

    P = {"type": "tbeam", "spans": 2, "span": 18.0, "W": 10.5, "nG": 3, "foundAbut": "pile"}
    res = export_3d_to_2d_formatted_gad(
        {"P": P, "gad_components": {"superstructure": True, "bearings": True, "foundation": True, "stone_pitching": False}},
        out_dir=tmp_path,
        dpi=110,
    )
    assert res["ok"] is True
    assert res["audit"]["dxf_audit_errors"] == 0
    assert res["audit"]["text_oob"] == 0
    assert "pitching" not in res["component_groups_included"]
    assert Path(res["dxf_path"]).is_file()
    assert Path(res["pdf_path"]).is_file()
    assert Path(res["png_path"]).is_file()


def test_comprehensive_design_report_and_volume_filters(tmp_path: Path):
    from app.design_report_generator import generate_bridge_design_report_pack

    P = {"type": "psci", "spans": 1, "span": 45.0, "W": 12.0, "cw": 7.5, "nG": 4, "foundAbut": "open", "zone": "IV"}
    r_full = generate_bridge_design_report_pack(
        {"P": P, "report_options": {"detail_level": "comprehensive", "custom_notes": ["Special 385T SV Corridor"]}},
        out_dir=tmp_path / "full_rep",
    )
    assert r_full["ok"] is True
    assert int(r_full["pdf_pages"]) >= 42, f"Comprehensive report expected >= 42 pages, got {r_full['pdf_pages']}"
    for ch in ("0", "1", "6", "9", "12", "13", "A", "B", "C", "D", "E"):
        assert ch in r_full["chapters_included"]
    assert Path(r_full["docx_path"]).is_file()
    assert Path(r_full["pdf_path"]).is_file()
    assert Path(r_full["zip_path"]).is_file()

    r_sup = generate_bridge_design_report_pack(
        {"P": P, "report_options": {"volume_mode": "superstructure", "detail_level": "executive"}},
        out_dir=tmp_path / "sup_rep",
    )
    assert r_sup["ok"] is True
    assert r_sup["pdf_pages"] < r_full["pdf_pages"]
    assert "A" not in r_sup["chapters_included"]


def test_morth_bill6_9sheet_boq_estimate(tmp_path: Path):
    from app.bridge_estimate_engine import generate_detailed_estimate_pack

    P = {"type": "splate", "spans": 2, "span": 30.0, "W": 12.0, "nG": 4, "foundAbut": "pile"}
    res = generate_detailed_estimate_pack({"P": P, "gst_pct": 12.0, "contingency_pct": 4.0}, out_dir=tmp_path)
    assert res["ok"] is True
    xlsx_files = list(tmp_path.glob("*.xlsx"))
    assert len(xlsx_files) == 1
    wb = openpyxl.load_workbook(xlsx_files[0], data_only=False)
    for sheet_name in ("1-Input", "1b-Reinf-Benchmarks", "2a-BBS", "2-Calc", "3-Consolidated-DOQ", "3b-MoRTH-Bill-6-BOQ", "4-Abstract", "5-SOR-Rates", "6-Notes"):
        assert sheet_name in wb.sheetnames
    assert len(wb.sheetnames) == 9
    assert res["estimate"]["financials"]["gst_pct"] == 12.0
    assert res["estimate"]["financials"]["grand_total_inr"] > 0


def test_export_ai_assistant_english_and_hindi_commands():
    from app.export_ai_assistant import process_export_ai_command

    # Hindi/Hinglish GAD component add + remove + variable update
    r1 = process_export_ai_command({"message": "footpath jod do aur stone pitching hatao, change span to 30m"})
    assert r1["ok"] is True
    assert r1["gad_components"]["footpath"] is True
    assert r1["gad_components"]["stone_pitching"] is False
    assert r1["param_updates"]["span"] == 30.0
    assert r1["trigger_action"] == "render_standard_gad"

    # Switch to 3D->2D GAD
    r2 = process_export_ai_command({"message": "switch to 3D to 2D GAD and generate"})
    assert r2["gad_mode"] == "3d_to_2d"
    assert r2["trigger_action"] == "render_3d_to_2d_gad"

    # Report customization + custom note + exclude chapter
    r3 = process_export_ai_command({"message": "make superstructure only design report, exclude chapter 13, report note: Check SBC 260 kPa"})
    assert r3["report_options"]["volume_mode"] == "superstructure"
    assert "13" not in r3["report_options"]["include_chapters"]
    assert any("260 kPa" in x for x in r3["report_options"]["custom_notes"])

    # Estimate commercial overrides + trigger
    r4 = process_export_ai_command({"message": "set GST 12% and contingency 5%, select Haryana HSR, generate BOQ estimate"})
    assert r4["estimate_options"]["gst_pct"] == 12.0
    assert r4["estimate_options"]["contingency_pct"] == 5.0
    assert r4["estimate_options"]["sor_id"] == "haryana_hsr_2021"
    assert r4["trigger_action"] == "generate_estimate"


def test_export_hub_fastapi_endpoints():
    from app.server import app

    client = TestClient(app)
    c_res = client.get("/api/export/gad-catalog")
    assert c_res.status_code == 200
    assert len(c_res.json()["component_catalog"]) == 14

    ai_res = client.post("/api/export/ai-assistant", json={"message": "add footpath and remove approach slab"})
    assert ai_res.status_code == 200
    ai_j = ai_res.json()
    assert ai_j["gad_components"]["footpath"] is True
    assert ai_j["gad_components"]["approach_slab"] is False

    gad_res = client.post("/api/export/standard-gad/render", json={
        "P": {"type": "tbeam", "spans": 2, "span": 18.0, "W": 10.5, "nG": 3, "foundAbut": "pile"},
        "gad_components": {"footpath": True, "stone_pitching": False},
    })
    assert gad_res.status_code == 200
    gj = gad_res.json()
    assert gj["ok"] is True
    assert len(gj["sheets"]) == 2
    assert gj["zip_url"].endswith(".zip") or ".zip?" in gj["zip_url"]
    assert all(s["audit_errors"] == 0 and s["text_oob"] == 0 for s in gj["sheets"])
