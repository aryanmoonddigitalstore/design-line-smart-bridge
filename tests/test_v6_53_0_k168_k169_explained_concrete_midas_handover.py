# -*- coding: utf-8 -*-
"""End-to-End Pytest Verification for v6.53.0 (`K-168` & `K-169`):
  1. App Handover Pack exports ZERO 3D Steel / 3D Rebar (`rebar_3d == {}`, `rebar_polylines == 0`).
  2. App Handover Pack exports exhaustive Explained Component Concrete Registry (`1:1 mm`) +
     Complete MIDAS/IRC Analysis & Per-Segment Steel Demand (`Safe Load Ast` vs `IRC Code Min Ast`)
     in both `bridge_3d_handover.json` AND `COMPONENT_CONCRETE_AND_MIDAS_EXPLAINED.md`.
  3. Standalone `04_Portable_CAD_Toolkit/` bundled inside the unzipped Handover Pack compiles BOTH
     Consultant GAD Sheet-1 (`45 M SPAN PSC GIRDER GAD SH-1.pdf` sample standard) AND Demand-Driven
     GFC Rebar Sheets into zero-error AutoCAD R2018 `.dxf` + `.lsp` + White `.pdf`!
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from app.app_paths import LEGACY_BASE_HTML_PATH
from app.bridge_handover_exporter import export_complete_bridge_handover_pack


def test_k168_k169_zero_3d_steel_and_complete_explained_handover_to_gad_and_gfc(tmp_path: Path) -> None:
    # Base HTML immutability guard
    if LEGACY_BASE_HTML_PATH.is_file():
        assert LEGACY_BASE_HTML_PATH.stat().st_size == 809_216

    # 1. Export App Handover Pack for a custom 38m 3-Lane (12m Wide, 4-Girder) Haryana Canal PSC Bridge
    res_psc = export_complete_bridge_handover_pack(
        payload={
            "P": {
                "type": "psci",
                "spans": 1,
                "total": 38.0,
                "W": 12.0,
                "Wc": 10.5,
                "midasNgOv": 4,
                "midasDsOv": 0.24,
                "fckG": 45,
                "fckD": 40,
                "fckS": 35,
                "rebarGrade": "Fe500D",
                "brgType": "spherical",
                "foundAbut": "open",
                "river": True,
                "frl": 226.450,
                "hfl": 222.100,
                "gl": 219.800,
                "scour": 218.100,
                "afRlL": 215.800,
                "sbcOv": 290.0,
            },
            "title_meta": {
                "project_title": "CONSTRUCTION OF 1x38.0m 3-LANE PSC I-GIRDER BRIDGE OVER WJC CANAL",
                "client_name": "EXECUTIVE ENGINEER, PWD (B&R) HISAR DIVISION",
                "consultant_name": "DESIGN LINE CONSULTANCY SERVICES",
                "drawing_prefix": "DLCS/WJC38/2026",
                "chainage_km": "RD 42+650",
            },
            "component_shapes": {
                "abutment_type": "katra_sub01_boxu",
                "wing_wall_type": "return_parallel",
                "bearing_pedestal_type": "spherical_bearing",
                "foundation_abut_shape": "open_sloped_raft",
            },
        },
        out_root=tmp_path,
    )
    assert res_psc["ok"] is True
    assert res_psc["schema_version"] == "1.2"
    assert res_psc["total_rebar_kg"] == 0.0
    assert res_psc["entity_counts"].get("rebar_polylines", 0) == 0
    assert res_psc["gate0_validation"]["ok"] is True
    assert res_psc["gate0_validation"]["demand_driven_rebar"] is True

    work_dir = tmp_path / res_psc["sub_dir"]
    zip_path = work_dir / res_psc["zip_filename"]
    assert zip_path.is_file()

    # Unzip into a completely isolated folder (simulating a user dropping the ZIP into Antigravity or Claude!)
    isolated_dir = tmp_path / "isolated_claude_antigravity_workspace"
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        # Verify ZERO 3D Rebar files AND ZERO casual test SH1/SH2/GAD01/S01..S10/sample PNG files in the ZIP! (K-169 & K-172)
        assert not any("3D_TEMPLATE_" in n for n in names)
        assert not any("Bridge_3D_BIM.dxf" in n for n in names)
        assert not any("GAD01" in n or "GAD02" in n or "_SH1" in n.upper() or "_SH2" in n.upper() for n in names if not n.endswith(".py"))
        assert not any("psc_igirder/" in n for n in names)
        assert not any("consultant_sample_learned_a1" in n or "reference_sheet.png" in n for n in names)
        assert any("04_Portable_CAD_Toolkit/templates/cad_primitives_library.lsp" in n for n in names)
        assert any("04_Portable_CAD_Toolkit/templates/gad_primitives_library.lsp" in n for n in names)
        assert any("00_CLIENT_AI_MASTER_INSTRUCTIONS.md" in n for n in names)
        assert any("01_3D_BIM/Bridge_3D_Concrete_Only.dxf" in n for n in names)
        assert any("02_Master_Handover/COMPONENT_CONCRETE_AND_MIDAS_EXPLAINED.md" in n for n in names)
        assert any("05_Report_and_Estimate_Material/REPORT_CALCULATION_MATERIAL_EXPLAINED.md" in n for n in names)
        assert any("05_Report_and_Estimate_Material/ESTIMATE_MEASUREMENT_AND_SOR_MATERIAL.md" in n for n in names)
        assert any("AI_2STAGE_DRAWING_THEN_REPORT_ESTIMATE_PLAYBOOK.md" in n for n in names)
        assert any("04_Portable_CAD_Toolkit/scripts/compose_consultant_gad_sh1.py" in n for n in names)
        assert any("04_Portable_CAD_Toolkit/scripts/build_boq_estimate.py" in n for n in names)
        assert any("04_Portable_CAD_Toolkit/scripts/build_consultant_report.py" in n for n in names)
        zf.extractall(isolated_dir)

    pack_extracted = isolated_dir / "Bridge_Handover_Pack"
    client_guide_md = (pack_extracted / "00_CLIENT_AI_MASTER_INSTRUCTIONS.md").read_text(encoding="utf-8")
    assert "Mission A — Act as a Clear, Helpful Senior Bridge Consultant to the App User" in client_guide_md
    assert "Know the Clean Division of Work Between `Design Line Smart Bridge App` vs `You (Antigravity / Claude)`" in client_guide_md
    assert "Mission B — Autonomously Execute 100% Production-Grade Engineering Deliverables" in client_guide_md
    assert "STAGE 1 EXECUTION MANUAL" in client_guide_md
    assert "STAGE 2 EXECUTION MANUAL" in client_guide_md
    assert "Template B — First Greeting When Client Speaks in Hindi / Hinglish" in client_guide_md
    ho_json = json.loads((pack_extracted / "02_Master_Handover" / "bridge_3d_handover.json").read_text(encoding="utf-8"))
    assert ho_json["rebar_3d"] == {}
    reg = ho_json["component_registry_mm"]
    for ck in ("superstructure_girder", "deck_slab", "cross_girder_diaphragm", "bearings_pedestals_and_stoppers", "abutment", "abutment_foundation"):
        assert reg[ck]["present"] is True
        assert len(reg[ck]["plain_explanation"]) > 60
        assert len(reg[ck]["dimensions_mm"]) >= 4
    # Single-span -> Pier components must be explicitly marked `present: False` with reason!
    assert reg["pier_shaft"]["present"] is False
    assert "Single-span" in reg["pier_shaft"]["why_present_or_absent"]

    explained_md = (pack_extracted / "02_Master_Handover" / "COMPONENT_CONCRETE_AND_MIDAS_EXPLAINED.md").read_text(encoding="utf-8")
    assert "Complete Explained Bridge Concrete & MIDAS/IRC Demand Dossier" in explained_md
    assert "Safe Load Ast" in explained_md
    assert "Bearing Reaction & Displacement Schedule" in explained_md

    # Run the bundled Portable CAD Toolkit directly inside the isolated folder (no repo imports!)
    gen_out = isolated_dir / "Generated_From_Handover_Only"
    cmd_run = [
        sys.executable,
        str(pack_extracted / "04_Portable_CAD_Toolkit" / "scripts" / "demand_driven_gfc_engine.py"),
        str(pack_extracted),
        str(gen_out),
    ]
    proc = subprocess.run(cmd_run, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Portable toolkit failed:\nSTDOUT={proc.stdout}\nSTDERR={proc.stderr}"
    audit = json.loads((gen_out / "DEMAND_DRIVEN_GFC_AUDIT.json").read_text(encoding="utf-8"))
    assert audit["ok"] is True
    assert audit["all_demand_segments_pass"] is True
    assert (gen_out / "00_CONSULTANT_GAD_SH1_ELEV_PLAN_SECTIONS.dxf").is_file()
    assert (gen_out / "00_CONSULTANT_GAD_SH1_ELEV_PLAN_SECTIONS_WHITE_PLOT.pdf").is_file()
    bbs_stage1 = gen_out / "00_MASTER_DRAWING_BBS.json"
    assert bbs_stage1.is_file()
    bbs_data = json.loads(bbs_stage1.read_text(encoding="utf-8"))
    assert bbs_data["stage1_drawings_completed"] is True
    assert bbs_data["steel_quantities_mt"]["total_hysd_mt"] > 0

    # K-170 Gate Check 1: Running Estimate BEFORE / WITHOUT Stage-1 Drawing BBS MUST be blocked!
    boq_script = pack_extracted / "04_Portable_CAD_Toolkit" / "scripts" / "build_boq_estimate.py"
    ho_json_path = pack_extracted / "02_Master_Handover" / "bridge_3d_handover.json"
    est_out = isolated_dir / "Stage2_Complete_Estimate_BOQ"
    proc_premature = subprocess.run([sys.executable, str(boq_script), str(ho_json_path), str(est_out)], capture_output=True, text=True, check=False)
    assert proc_premature.returncode != 0
    assert "STAGE-1 DRAWINGS REQUIRED FIRST" in (proc_premature.stderr + proc_premature.stdout)

    # K-170 Gate Check 2: Running Stage-2 Complete Estimate & Design Report AFTER Stage-1 Drawings (`--bbs 00_MASTER_DRAWING_BBS.json`) MUST succeed with 1:1 steel sync!
    proc_est = subprocess.run(
        [sys.executable, str(boq_script), str(ho_json_path), str(est_out), "--bbs", str(bbs_stage1)],
        capture_output=True, text=True, check=False,
    )
    assert proc_est.returncode == 0, f"Stage-2 BOQ failed:\n{proc_est.stdout}\n{proc_est.stderr}"
    est_res = json.loads((est_out / "00_ESTIMATE_SUMMARY_METRICS.json").read_text(encoding="utf-8"))
    assert abs(est_res["synced_quantities"]["total_hysd_mt"] - bbs_data["steel_quantities_mt"]["total_hysd_mt"]) < 0.01

    rep_script = pack_extracted / "04_Portable_CAD_Toolkit" / "scripts" / "build_consultant_report.py"
    rep_out = isolated_dir / "Stage2_Complete_Design_Report"
    proc_rep = subprocess.run(
        [sys.executable, str(rep_script), str(ho_json_path), str(rep_out), "--bbs", str(bbs_stage1)],
        capture_output=True, text=True, check=False,
    )
    assert proc_rep.returncode == 0, f"Stage-2 Report failed:\n{proc_rep.stdout}\n{proc_rep.stderr}"
    assert (rep_out / "00_COMPLETE_BRIDGE_DESIGN_REPORT_MERGED.pdf").is_file()
    rep_res = json.loads((rep_out / "00_REPORT_SUMMARY_METRICS.json").read_text(encoding="utf-8"))
    assert abs(rep_res["synced_quantities"]["total_hysd_mt"] - bbs_data["steel_quantities_mt"]["total_hysd_mt"]) < 0.01

    # Save real proof deliverables to Downloads folder for Kapil Sir's direct inspection (skipping any file currently open in AutoCAD/Reader)!
    proof_dir = Path(r"C:\Users\LAPTOP PC\Downloads\App_Handover_v6530_Explained_Concrete_MIDAS_Proof_2026-12-07")
    proof_dir.mkdir(parents=True, exist_ok=True)

    def _safe_copy_file(src_f: Path, dst_f: Path) -> None:
        dst_f.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(src_f, dst_f)
        except PermissionError:
            pass

    def _safe_sync_tree(src_d: Path, dst_d: Path) -> None:
        for fp in src_d.rglob("*"):
            if fp.is_file():
                _safe_copy_file(fp, dst_d / fp.relative_to(src_d))

    _safe_copy_file(zip_path, proof_dir / zip_path.name)
    _safe_copy_file(pack_extracted / "00_CLIENT_AI_MASTER_INSTRUCTIONS.md", proof_dir / "00_CLIENT_AI_MASTER_INSTRUCTIONS.md")
    _safe_sync_tree(pack_extracted, proof_dir / "Bridge_Handover_Pack")
    _safe_sync_tree(gen_out, proof_dir / "01_Stage1_Generated_Drawings_and_BBS")
    _safe_sync_tree(rep_out, proof_dir / "02_Stage2_Complete_Design_Report")
    _safe_sync_tree(est_out, proof_dir / "03_Stage2_Complete_Estimate_BOQ")

    # 2. Also verify Multi-Span (2x30m T-Beam) populates Pier Cap, Pier Shaft & Pier Foundation (`present == True`)
    res_ms = export_complete_bridge_handover_pack(
        payload={
            "P": {
                "type": "tbeam",
                "spans": 2,
                "total": 60.0,
                "W": 12.0,
                "pier": "circ",
                "pierD": 1.6,
                "foundPier": "pile",
                "foundAbut": "open",
            }
        },
        out_root=tmp_path,
    )
    assert res_ms["ok"] is True
    assert "pier_shaft" in res_ms["present_components"]
    assert "pier_cap" in res_ms["present_components"]
    assert "pier_foundation" in res_ms["present_components"]
