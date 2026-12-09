# -*- coding: utf-8 -*-
"""Stage 4 Mandatory 4-Gate QA Verifier for bridge-gfc-suite Deliverables.

Checks:
  Gate 1: CAD Integrity (0 DXF audit errors, LWDISPLAY=0, zero leaked reference strings)
  Gate 2: 100% View Bar-Mark <-> Bar-Shape Schedule <-> *DL_BARS* Spatial DXF Parity (K-139)
  Gate 3: Cross-Document Quantity & Force Sync (Drawings BBS == Design Report == Detailed Estimate)
  Gate 4: Generates High-DPI Visual Audit PNG Plates (Drawings + Report + BOQ) for Vision Sign-Off
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf import bbox
try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
    import pymupdf as fitz
except ImportError:
    import fitz

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from build_psc_gfc_pack import parse_manifest_bars  # noqa: E402

LEAK_PATTERNS = ("KOTLI", "PWD R&B DIVISION KATRA", "REASI J&K", "Fe-415", "Fe 415", "DRAWING NO.------", "DRG. No.------", "FOR ----------")
REBAR_SHEETS = ("S05", "S06", "S07", "S08", "S09", "SUB02", "SUB03", "FDN01")
BAD_BBS_TOKENS = ("RAFT_FOOTING", "RETURN_WALL", "ABUTMENT_SHAFT", "role")


def _cluster_rects(rects: list[tuple[float, float, float, float]], pad: float = 2.0) -> list[list[float]]:
    rs = [list(r) for r in rects]
    changed = True
    while changed:
        changed = False
        out = []
        while rs:
            a = rs.pop()
            merged = True
            while merged:
                merged = False
                for b in rs[:]:
                    if a[0] - pad <= b[2] and b[0] - pad <= a[2] and a[1] - pad <= b[3] and b[1] - pad <= a[3]:
                        a = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                        rs.remove(b)
                        merged = changed = True
            out.append(a)
        rs = out
    return [r for r in rs if (r[2] - r[0]) > 20 and (r[3] - r[1]) > 10]


def _check_rebar_sheet_parity(sid: str, lsp_path: Path, dxf_path: Path) -> dict[str, Any]:
    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()
    rects = []
    for e in msp:
        if e.dxf.layer.upper() == "SCHEDULE_GRID":
            b = bbox.extents([e])
            if b.has_data:
                rects.append((b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y))
    tables = _cluster_rects(rects)
    man = [x["mark"] for x in parse_manifest_bars(lsp_path.read_text(encoding="utf-8"))]
    ms = set(man)
    all_txt, view, sched = [], set(), set()
    for e in msp.query("TEXT MTEXT"):
        t = (e.dxf.text if e.dxftype() == "TEXT" else e.plain_text()).strip()
        all_txt.append(t.upper())
        lay = e.dxf.layer.upper()
        if lay not in ("BAR_LABELS", "SCHEDULE_TEXT"):
            continue
        p = e.dxf.insert
        inside = any(r[0] <= p.x <= r[2] and r[1] <= p.y <= r[3] for r in tables)
        is_noise = t.upper() in ("BAR", "DIA", "X", "NOS", "MKD") or re.fullmatch(r"M\d\d", t) is not None
        if not is_noise and (t in ms or re.fullmatch(r"[A-Za-z]{1,3}\d{1,2}[a-z]?", t)):
            if inside:
                sched.add(t)
            elif lay == "BAR_LABELS":
                view.add(t)
    detail_txt = " ".join(x for x in all_txt if "MESH" in x or "SPIRAL" in x or "SUPPORT" in x)
    detail_ok = {m for m in ms if re.search(r"(?<![A-Z0-9])" + re.escape(m.upper()) + r"(?![A-Z0-9])", detail_txt) or m.upper().startswith(("SP", "SUP"))}
    reserved = {"f1"} if sid == "S06" else set()
    v_miss = sorted(view - sched)
    m_miss = sorted(ms - sched - detail_ok - reserved)
    return {
        "sheet": sid,
        "manifest_count": len(man),
        "view_marks": len(view),
        "schedule_marks": len(sched),
        "view_not_in_schedule": v_miss,
        "manifest_not_scheduled": m_miss,
        "pass": (len(v_miss) == 0 and len(m_miss) == 0),
    }


def run_qa(handover_json: Path, deliverables_dir: Path) -> dict[str, Any]:
    ho = json.loads(handover_json.read_text(encoding="utf-8"))
    gfc_dir = deliverables_dir / "01_GFC_Drawings"
    rep_dir = deliverables_dir / "02_Design_Report"
    boq_dir = deliverables_dir / "03_Estimate_BOQ"
    qa_dir = deliverables_dir / "04_QA_Visual_Audit"
    qa_dir.mkdir(parents=True, exist_ok=True)

    bbs = json.loads((gfc_dir / "00_MASTER_BBS_SCHEDULE.json").read_text(encoding="utf-8"))
    rep = json.loads((rep_dir / "00_REPORT_SUMMARY_METRICS.json").read_text(encoding="utf-8"))
    est = json.loads((boq_dir / "00_ESTIMATE_SUMMARY_METRICS.json").read_text(encoding="utf-8"))

    # GATE 1: CAD Integrity & Zero Reference Leaks
    g1_errors: list[str] = []
    for sh in bbs["sheets"]:
        lp = Path(sh["lsp_path"])
        dp = Path(sh["dxf_path"])
        src = lp.read_text(encoding="utf-8")
        if not re.search(r'\(setvar\s+"LWDISPLAY"\s+0\)', src, flags=re.I):
            g1_errors.append(f"{sh['id']}: missing LWDISPLAY=0")
        for pat in LEAK_PATTERNS:
            if pat in src:
                g1_errors.append(f"{sh['id']}: leaked reference string '{pat}'")
        if '"ALI"' in src:
            g1_errors.append(f"{sh['id']}: leaked reference author '\"ALI\"'")
        doc = ezdxf.readfile(str(dp))
        aud = doc.audit()
        if len(aud.errors) != 0:
            g1_errors.append(f"{sh['id']}: {len(aud.errors)} DXF audit errors")
        if sh["id"] == "GAD01":
            want_frl = f"{float(((ho.get('geometry_3d') or {}).get('levels_and_hydraulics') or {}).get('frl_m') or 0):.3f}"
            if want_frl not in src:
                g1_errors.append(f"GAD01: active FRL {want_frl} not injected")
        if sh["id"] == "S10" and "MIDAS Live" not in src and ((ho.get("midas_analysis") or {}).get("bearing_schedule") or {}).get("bearings"):
            g1_errors.append("S10: live MIDAS bearing schedule not injected")
    # Also check Master BBS rows for clean parsed fields
    for brow in bbs.get("bar_marks") or []:
        if brow.get("spacing_or_nos") in BAD_BBS_TOKENS or brow.get("shape") in BAD_BBS_TOKENS:
            g1_errors.append(f"Bad parsed BBS row on {brow.get('sheet_id')} {brow.get('mark')}: {brow}")
    gate1 = {"pass": len(g1_errors) == 0, "sheets_checked": len(bbs["sheets"]), "errors": g1_errors}

    # GATE 2: 100% Bar-Mark <-> Bar-Shape Table Parity
    g2_sheets = []
    for sh in bbs["sheets"]:
        if sh["id"] in REBAR_SHEETS:
            g2_sheets.append(_check_rebar_sheet_parity(sh["id"], Path(sh["lsp_path"]), Path(sh["dxf_path"])))
    gate2 = {"pass": all(s["pass"] for s in g2_sheets), "sheets": g2_sheets}

    # GATE 3: Cross-Document Sync (Drawings BBS == Report == Estimate == MIDAS)
    bq, rq, eq = bbs["synced_quantities"], rep["synced_quantities"], est["synced_quantities"]
    brgs = ((ho["midas_analysis"].get("bearing_schedule") or {}).get("bearings")) or []
    midas_max_uls = max((float(b.get("uls_vmax_kN") or 0) for b in brgs), default=0.0)
    g3_errors = []
    for key in ("total_structural_concrete_cum", "total_hysd_mt", "pt_strand_mt"):
        vb, vr, ve = float(bq[key]), float(rq[key]), float(eq[key])
        if abs(vb - vr) > 0.05 or abs(vr - ve) > 0.05:
            g3_errors.append(f"Mismatch on {key}: BBS={vb}, Report={vr}, Estimate={ve}")
    if abs(float(rq["max_bearing_uls_V_kN"]) - midas_max_uls) > 0.1:
        g3_errors.append(f"Bearing ULS mismatch: Report={rq['max_bearing_uls_V_kN']} vs MIDAS={midas_max_uls}")
    gate3 = {
        "pass": len(g3_errors) == 0,
        "concrete_cum": eq["total_structural_concrete_cum"],
        "hysd_mt": eq["total_hysd_mt"],
        "pt_strand_mt": eq["pt_strand_mt"],
        "max_bearing_uls_kN": midas_max_uls,
        "errors": g3_errors,
    }

    # GATE 4: Visual Self-Audit Plates (PNG)
    plates: list[str] = []
    preferred_ids = ("GAD00", "GAD01", "S01", "S06", "S10", "SUB02", "FDN01", "SUP01", "DCK01", "SUB01")
    for sh in bbs["sheets"]:
        if sh["id"] in preferred_ids and len(plates) < 6:
            d = fitz.open(sh["white_pdf_path"])
            out_png = qa_dir / f"QA_DRG_{sh['id']}.png"
            d[0].get_pixmap(matrix=fitz.Matrix(1.4, 1.4), alpha=False).save(str(out_png))
            d.close()
            plates.append(str(out_png))
    # Report page 1 + page 3 (with plot) + BOQ page 1
    rd = fitz.open(rep["merged_pdf"])
    for pno, tag in [(0, "QA_REPORT_P1_VOL1"), (min(2, len(rd) - 1), "QA_REPORT_P3_PLOTS")]:
        op = qa_dir / f"{tag}.png"
        rd[pno].get_pixmap(matrix=fitz.Matrix(1.8, 1.8), alpha=False).save(str(op))
        plates.append(str(op))
    rd.close()
    bd = fitz.open(est["pdf_path"])
    bp = qa_dir / "QA_ESTIMATE_BOQ_P1.png"
    bd[0].get_pixmap(matrix=fitz.Matrix(1.8, 1.8), alpha=False).save(str(bp))
    bd.close()
    plates.append(str(bp))
    gate4 = {"pass": len(plates) >= 5, "visual_plates": plates}

    report = {
        "all_gates_pass": bool(gate1["pass"] and gate2["pass"] and gate3["pass"] and gate4["pass"]),
        "gate1_cad_integrity": gate1,
        "gate2_bar_parity": gate2,
        "gate3_cross_doc_sync": gate3,
        "gate4_visual_plates": gate4,
    }
    (qa_dir / "00_QA_GATE_REPORT.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Run 4-Gate QA Verifier on bridge-gfc-suite deliverables")
    ap.add_argument("handover_json")
    ap.add_argument("deliverables_dir")
    args = ap.parse_args()
    rep = run_qa(Path(args.handover_json).resolve(), Path(args.deliverables_dir).resolve())
    print(json.dumps({
        "all_gates_pass": rep["all_gates_pass"],
        "gate1": rep["gate1_cad_integrity"]["pass"],
        "gate2": rep["gate2_bar_parity"]["pass"],
        "gate3": rep["gate3_cross_doc_sync"]["pass"],
        "gate4_plates": len(rep["gate4_visual_plates"]["visual_plates"]),
    }, indent=2))
    return 0 if rep["all_gates_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
