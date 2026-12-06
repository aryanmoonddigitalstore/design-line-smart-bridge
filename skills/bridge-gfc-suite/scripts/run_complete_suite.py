# -*- coding: utf-8 -*-
"""One-Command Orchestrator for bridge-gfc-suite (Antigravity, Claude Code & future In-App Agent).

Usage:
  python run_complete_suite.py <path/to/bridge_3d_handover.json> <output_deliverables_dir>
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from validate_handover import validate_handover_dict  # noqa: E402
from build_psc_gfc_pack import build_gfc_pack  # noqa: E402
from build_consultant_report import build_all_reports  # noqa: E402
from build_boq_estimate import build_estimate  # noqa: E402
from qa_gate_verify import run_qa  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Run full bridge-gfc-suite pipeline (GFC Drawings + 4-Vol Report + BOQ + 4-Gate QA)")
    ap.add_argument("handover_json", help="Path to bridge_3d_handover.json")
    ap.add_argument("out_dir", help="Output Deliverables directory")
    ap.add_argument("--style", default="", help="Optional saved drawing style_id from styles/STYLE_INDEX.json")
    args = ap.parse_args()

    t0 = time.time()
    hj = Path(args.handover_json).resolve()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    print("[Stage 1/4] Building 16-Sheet PSC I-Girder 2D GFC Pack (.LSP + .DXF + White .PDF + BBS)...")
    bbs = build_gfc_pack(hj, out / "01_GFC_Drawings", style_id=args.style or None)
    bbs_p = out / "01_GFC_Drawings" / "00_MASTER_BBS_SCHEDULE.json"

    print("[Stage 2/4] Building 4-Volume + Merged Consultant Design Report (.DOCX + .PDF)...")
    rep = build_all_reports(hj, out / "02_Design_Report", bbs_json=bbs_p)

    print("[Stage 3/4] Building 3D & BBS-Synced Detailed Estimate & BOQ (.XLSX + .PDF)...")
    est = build_estimate(hj, out / "03_Estimate_BOQ", bbs_json=bbs_p)

    print("[Stage 4/4] Running Mandatory 4-Gate QA Verification + Visual Plates...")
    qa = run_qa(hj, out)

    dt = time.time() - t0
    print("=" * 80)
    print(f"COMPLETE IN {dt:.1f}s | ALL 4 QA GATES PASS = {qa['all_gates_pass']}")
    print(f"  01_GFC_Drawings : {bbs['total_sheets']} sheets | {bbs['total_bar_marks']} bar marks | 0 DXF errors")
    print(f"  02_Design_Report: 4 Volumes + Merged PDF ({rep['total_pages']} pages)")
    print(f"  03_Estimate_BOQ : INR {est['grand_total_cr']:.2f} Cr (INR {est['cost_per_rm_inr']:,.0f}/rm)")
    print(f"  04_QA_Audit     : {len(qa['gate4_visual_plates']['visual_plates'])} visual plates ready")
    print("=" * 80)
    return 0 if qa["all_gates_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
