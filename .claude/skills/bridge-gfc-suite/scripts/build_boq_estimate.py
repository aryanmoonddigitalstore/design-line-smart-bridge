# -*- coding: utf-8 -*-
"""Stage 3 Deterministic Engine: 3D BIM & Master-BBS-Synced Detailed Estimate & BOQ (.XLSX + .PDF).

Supports built-in Jammu PW(R&B) JKSOR 2022-24, Haryana HSR Ch. 27, and user custom_rates overrides.
Every concrete volume, HYSD steel tonnage, PT strand tonnage, and bearing count matches Drawings & Report 1:1.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from validate_handover import validate_handover_dict  # noqa: E402

SOR_SCHEDULES: dict[str, dict[str, tuple[str, str, str, float, str]]] = {
    "jk_jammu_sor_2022_24": {
        # key: (code, description, unit, rate_inr, morth_ref)
        "excav_hard_soil": ("JKSOR-11.02", "Earthwork in excavation for bridge foundations in hard soil / boulder strata incl. shoring & dewatering", "cum", 585.0, "MoRTH Cl. 304"),
        "pcc_m15": ("JKSOR-11.10", "Plain Cement Concrete M15 levelling course (100–150mm) under foundations & approach slabs", "cum", 6450.0, "MoRTH Cl. 1700"),
        "rcc_fnd_m35": ("JKSOR-11.13", "RCC M35 grade in open/raft foundations complete with formwork & curing (excl. steel)", "cum", 8950.0, "MoRTH Cl. 2100"),
        "rcc_sub_m35": ("JKSOR-11.26", "RCC M35 grade in abutment stem, cap, dirt wall, return walls, pedestals & stoppers (excl. steel)", "cum", 9280.0, "MoRTH Cl. 2200"),
        "backfill": ("JKSOR-11.05", "Granular sandy/gravel backfilling behind abutments & return walls in 150mm compacted layers", "cum", 1380.0, "MoRTH Cl. 305"),
        "filter_media": ("JKSOR-11.06", "Providing & laying 600mm thick graded stone aggregate filter media behind abutments & return walls", "cum", 2450.0, "MoRTH Cl. 2504"),
        "pitching": ("JKSOR-11.07", "Boulder pitching / gabion slope protection (1:1.5) & scour apron around abutments", "cum", 2980.0, "MoRTH Cl. 2504"),
        "weep_hole": ("JKSOR-11.28", "Providing & fixing Ø100 mm PVC weep holes @ 1.0m c/c staggered with geotextile filter", "rm", 420.0, "MoRTH Cl. 2206"),
        "psc_m50": ("JKSOR-11.33", "PSC M50 grade concrete in precast post-tensioned I-girders incl. formwork, curing & launching (excl. steel/PT)", "cum", 14150.0, "MoRTH Cl. 1800/2300"),
        "rcc_super_m40": ("JKSOR-11.31", "RCC M40 grade in cast-in-situ deck slab, end & intermediate cross girders incl. staging (excl. steel)", "cum", 10980.0, "MoRTH Cl. 2300"),
        "rebar_hysd": ("JKSOR-11.40", "Supplying, cutting, bending & placing HYSD Fe500D/Fe550D reinforcement bars (IS:1786) incl. binding wire", "MT", 84500.0, "MoRTH Cl. 1600"),
        "pt_strands": ("JKSOR-11.41", "HT Low-Relaxation 15.2mm LRPC Prestressing Strands (1860 MPa) with HDPE ducts, anchorages, stressing & grouting", "MT", 192000.0, "MoRTH Cl. 1800"),
        "brg_pot_spherical": ("JKSOR-11.52", "Supplying, testing & fixing POT-PTFE / Spherical Bearings (FX, LG, TG, FR per IRC:83) on epoxy pad", "Nos", 185000.0, "MoRTH Cl. 2006"),
        "exp_joint": ("JKSOR-11.53", "Supplying & fixing Strip Seal Elastomeric Expansion Joint (up to 80mm movement, IRC:SP:69)", "rm", 16800.0, "MoRTH Cl. 2607"),
        "crash_barrier": ("JKSOR-11.54", "RCC M40 grade IRC:5 New Jersey Crash Barrier incl. steel shuttering & curing (excl. steel)", "rm", 5850.0, "MoRTH Cl. 811"),
        "wearing_coat": ("JKSOR-11.55", "65mm thick Composite Wearing Coat (25mm Mastic Asphalt + 40mm BC) over bridge deck", "sqm", 1680.0, "MoRTH Cl. 2702"),
        "waterproofing": ("JKSOR-11.56", "4.5mm thick APP Torch-On / Polymeric Waterproofing Membrane over shot-blasted deck slab", "sqm", 690.0, "MoRTH Cl. 2702"),
        "drain_spout": ("JKSOR-11.57", "Ø100 mm CI/GI Drainage Spouts with removable grating trap & downspout pipe", "Nos", 3450.0, "MoRTH Cl. 2705"),
        "approach_slab": ("JKSOR-11.58", "RCC M30/M35 Approach Slab (3.5m × 300mm) complete with formwork (excl. steel)", "cum", 9150.0, "MoRTH Cl. 2704"),
        "load_test": ("JKSOR-11.59", "Full-Scale Bridge Superstructure Proof Load Test (IRC:SP:51-2015) incl. instrumentation & report", "Nos", 485000.0, "IRC:SP:51"),
        "road_furniture": ("JKSOR-11.60", "Bridge Name Board, Reflective Studs, Chevrons, Thermoplastic Road Marking & Safety Furniture", "LS", 165000.0, "MoRTH Cl. 800"),
    },
    "haryana_hsr_ch27": {
        "excav_hard_soil": ("HSR-4.14(1)", "Earthwork in excavation in foundation trenches incl. shoring & dewatering", "cum", 285.0, "HSR Ch.4"),
        "pcc_m15": ("HSR-15.8(1)", "Plain Cement Concrete M15 levelling course under foundations & approach slabs", "cum", 5480.0, "HSR Ch.15"),
        "rcc_fnd_m35": ("HSR-15.8(5.2)", "RCC M35 grade in Open/Raft Foundation complete with formwork (excl. steel)", "cum", 7650.0, "HSR Ch.15"),
        "rcc_sub_m35": ("HSR-27.10(1.1)", "RCC M35 grade in bridge substructure (abutment stem, cap, dirt/return walls, pedestals)", "cum", 8150.0, "HSR Ch.27"),
        "backfill": ("HSR-4.32", "Granular backfilling behind abutments & return walls in compacted layers", "cum", 890.0, "HSR Ch.4"),
        "filter_media": ("HSR-27.14", "600mm thick graded stone filter media behind abutments & return walls", "cum", 2150.0, "HSR Ch.27"),
        "pitching": ("HSR-27.16", "Boulder pitching / stone apron protection around abutments", "cum", 2650.0, "HSR Ch.27"),
        "weep_hole": ("HSR-27.18", "Ø100 mm PVC weep holes @ 1.0m c/c staggered with geotextile filter", "rm", 380.0, "HSR Ch.27"),
        "psc_m50": ("HSR-27.32", "PSC M50 grade in precast post-tensioned I-girders incl. formwork & launching", "cum", 11900.0, "HSR Ch.27"),
        "rcc_super_m40": ("HSR-27.28(1.1)", "RCC M40 grade in cast-in-situ deck slab & cross girders incl. staging", "cum", 9450.0, "HSR Ch.27"),
        "rebar_hysd": ("HSR-15.45", "Supplying, cutting, bending & placing HYSD Fe500D reinforcement bars complete", "MT", 74500.0, "HSR Ch.15/27"),
        "pt_strands": ("HSR-27.39", "HT LRPC Prestressing Strands (1860 MPa) with HDPE sheathing, anchorages, stressing & grouting", "MT", 178000.0, "HSR Ch.27"),
        "brg_pot_spherical": ("HSR-27.49", "POT-PTFE / Spherical Bearings per IRC:83 Part III/IV complete", "Nos", 168000.0, "HSR Ch.27"),
        "exp_joint": ("HSR-27.51", "Strip Seal Expansion Joint (80mm movement) per IRC:SP:69", "rm", 15200.0, "HSR Ch.27"),
        "crash_barrier": ("HSR-27.42", "RCC M40 New Jersey Crash Barrier incl. steel formwork (excl. steel)", "rm", 5250.0, "HSR Ch.27"),
        "wearing_coat": ("HSR-27.40", "65mm thick Composite Wearing Coat (Mastic Asphalt + BC) over bridge deck", "sqm", 1480.0, "HSR Ch.27"),
        "waterproofing": ("HSR-27.41", "4.5mm APP Waterproofing Membrane over bridge deck slab", "sqm", 620.0, "HSR Ch.27"),
        "drain_spout": ("HSR-27.44", "Ø100 mm CI/GI Drainage Spouts with grating & downspout", "Nos", 3100.0, "HSR Ch.27"),
        "approach_slab": ("HSR-27.45", "RCC M30/M35 Approach Slab complete with formwork (excl. steel)", "cum", 8650.0, "HSR Ch.27"),
        "load_test": ("HSR-27.55", "Full-Scale Superstructure Proof Load Test per IRC:SP:51-2015", "Nos", 450000.0, "IRC:SP:51"),
        "road_furniture": ("HSR-27.58", "Bridge Name Board, Reflective Studs, Chevrons & Road Marking", "LS", 145000.0, "MoRTH Cl. 800"),
    },
}


def build_estimate(handover_json: Path, out_dir: Path, bbs_json: Path | None = None) -> dict[str, Any]:
    ho = json.loads(handover_json.read_text(encoding="utf-8"))
    val = validate_handover_dict(ho, base_dir=handover_json.parent.parent)
    if not val["ok"]:
        raise RuntimeError(f"Handover validation failed: {val['errors']}")

    bbs = json.loads(bbs_json.read_text(encoding="utf-8")) if (bbs_json and bbs_json.is_file()) else {}
    is_v12_demand_only = str(ho.get("rebar_mode") or "").startswith("concrete_and_midas_demand")
    if is_v12_demand_only and not bbs:
        raise RuntimeError(
            "STAGE-1 DRAWINGS REQUIRED FIRST (K-170): In Schema v1.2 (Zero App 3D Steel), you MUST generate the 2D GFC Drawings & "
            "Drawing BBS (`00_MASTER_DRAWING_BBS.json`) in Stage 1 FIRST, and then pass `--bbs <00_MASTER_DRAWING_BBS.json>` "
            "to build the Complete Estimate with 100% real Drawing-Derived Steel Tonnage!"
        )
    out_dir.mkdir(parents=True, exist_ok=True)

    pm = ho["project_meta"]
    g = ho["geometry_3d"]
    est = ho["estimate_inputs"]
    cv = est["concrete_volumes_cum"]
    st = dict(est["steel_quantities_mt"])
    bbs_st = bbs.get("steel_quantities_mt") if isinstance(bbs.get("steel_quantities_mt"), dict) else {}
    if bbs_st:
        for k_st in ("hysd_fnd_mt", "hysd_sub_mt", "hysd_super_mt", "total_hysd_mt"):
            if bbs_st.get(k_st) is not None:
                st[k_st] = float(bbs_st[k_st])
    an = est["ancillary_quantities"]

    sor_name = str(est.get("sor_schedule") or est.get("preferred_sor_id") or "jk_jammu_sor_2022_24")
    if sor_name == "haryana_hsr_2024":
        sor_name = "haryana_hsr_ch27"
    sor = dict(SOR_SCHEDULES.get(sor_name, SOR_SCHEDULES["jk_jammu_sor_2022_24"]))
    for s_it in (est.get("sor_items") or []):
        bk = str(s_it.get("bridge_key") or "").strip()
        if bk and bk in sor and s_it.get("rate_inr"):
            sor[bk] = (
                str(s_it.get("item_code") or sor[bk][0]),
                str(s_it.get("description") or sor[bk][1]),
                str(s_it.get("unit") or sor[bk][2]),
                float(s_it["rate_inr"]),
                str(s_it.get("morth_ref") or sor[bk][4]),
            )
    custom = est.get("custom_rates") or {}

    def _item(part: str, sr: str, key: str, qty: float, basis: str) -> dict[str, Any]:
        code, desc, unit, rate, ref = sor[key]
        if key in custom:
            rate = float(custom[key])
        return {
            "part": part,
            "sr": sr,
            "sor_code": code,
            "description": desc,
            "unit": unit,
            "qty": round(float(qty), 3 if unit == "MT" else 2),
            "rate": round(float(rate), 2),
            "amount": round(float(qty) * float(rate), 2),
            "morth_ref": ref,
            "basis": basis,
        }

    items: list[dict[str, Any]] = [
        # PART A: FOUNDATION
        _item("PART A — FOUNDATION WORKS", "A.1", "excav_hard_soil", an["excavation_cum"], "Abutment A1 & A2 excavation"),
        _item("PART A — FOUNDATION WORKS", "A.2", "pcc_m15", cv["pcc_m15"], "100mm PCC under Raft + 150mm under Approach Slab"),
        _item("PART A — FOUNDATION WORKS", "A.3", "rcc_fnd_m35", cv["fnd_rcc"], "3D BIM / FDN01 Tapered Raft Footings"),
        _item("PART A — FOUNDATION WORKS", "A.4", "rebar_hysd", st["hysd_fnd_mt"], "Master BBS (FDN01/SUB02 f1..f7 + Approach Slab)"),
        # PART B: SUBSTRUCTURE & PROTECTION
        _item("PART B — SUBSTRUCTURE & PROTECTION", "B.1", "rcc_sub_m35", cv["sub_rcc"], "3D BIM / SUB01 Stem, Cap, Dirt & Return Walls"),
        _item("PART B — SUBSTRUCTURE & PROTECTION", "B.2", "rebar_hysd", st["hysd_sub_mt"], "Master BBS (SUB02/SUB03 s/c/d/r/Ls/Ts/p/m)"),
        _item("PART B — SUBSTRUCTURE & PROTECTION", "B.3", "backfill", an["backfill_cum"], "Compacted granular backfill behind A1 & A2"),
        _item("PART B — SUBSTRUCTURE & PROTECTION", "B.4", "filter_media", an["filter_media_cum"], "600mm graded stone filter media (SUB01/GAD02)"),
        _item("PART B — SUBSTRUCTURE & PROTECTION", "B.5", "pitching", an["boulder_pitching_cum"], "1:1.5 boulder pitching & apron (GAD01/02)"),
        _item("PART B — SUBSTRUCTURE & PROTECTION", "B.6", "weep_hole", an["weep_holes_rm"], "Ø100 PVC weep holes @ 1000 c/c staggered"),
        # PART C: SUPERSTRUCTURE (GIRDER / SLAB + DECK + DIAPHRAGMS + OPTIONAL PT & BEARINGS)
        *(
            [_item("PART C — SUPERSTRUCTURE & PRESTRESSING", "C.1", "psc_m50", cv["psc_girder"], "3D BIM Superstructure Main Girders")]
            if float(cv.get("psc_girder") or 0) > 0.01 else []
        ),
        _item("PART C — SUPERSTRUCTURE & PRESTRESSING", "C.2", "rcc_super_m40", cv["deck_diaph_rcc"], "3D BIM Deck Slab + Cross Girders"),
        _item("PART C — SUPERSTRUCTURE & PRESTRESSING", "C.3", "rebar_hysd", st["hysd_super_mt"], "Master BBS Superstructure + Crash Barrier HYSD"),
        *(
            [_item("PART C — SUPERSTRUCTURE & PRESTRESSING", "C.4", "pt_strands", st["pt_strand_mt"], "Parabolic LRPC 1860 MPa Cables + Anchorages")]
            if float(st.get("pt_strand_mt") or 0) > 0.001 else []
        ),
        *(
            [_item("PART C — SUPERSTRUCTURE & PRESTRESSING", "C.5", "brg_pot_spherical", an["n_bearings"], "Bearing Schedule (FX/LG/TG/FR)")]
            if int(an.get("n_bearings") or 0) > 0 else []
        ),
        # PART D: APPURTENANCES, APPROACHES & LOAD TEST
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.1", "crash_barrier", an["crash_barrier_rm"], "IRC:5 New Jersey Crash Barriers (Both Sides)"),
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.2", "waterproofing", an["waterproofing_sqm"], "4.5mm APP Waterproofing over Deck Slab"),
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.3", "wearing_coat", an["wearing_coat_sqm"], "65mm Composite Wearing Coat (Carriageway)"),
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.4", "exp_joint", an["exp_joint_rm"], "Strip Seal Expansion Joints (A1 & A2)"),
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.5", "drain_spout", an["n_drain_spouts"], "Ø100 CI/GI Drainage Spouts"),
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.6", "approach_slab", cv["approach_slab"], "3.5m × 300mm RCC Approach Slabs (Both Ends)"),
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.7", "load_test", an["load_test_nos"], "IRC:SP:51 Proof Load Test"),
        _item("PART D — APPURTENANCES, APPROACHES & TESTS", "D.8", "road_furniture", 1.0, "Name board, studs, chevrons & markings"),
    ]

    parts_order = [
        "PART A — FOUNDATION WORKS",
        "PART B — SUBSTRUCTURE & PROTECTION",
        "PART C — SUPERSTRUCTURE & PRESTRESSING",
        "PART D — APPURTENANCES, APPROACHES & TESTS",
    ]
    part_totals = {p: round(sum(it["amount"] for it in items if it["part"] == p), 2) for p in parts_order}
    civil_sub = round(sum(part_totals.values()), 2)
    cont_pct = float(est.get("contingency_pct", 3.0))
    sup_pct = float(est.get("supervision_pct", 2.0))
    gst_pct = float(est.get("gst_pct", 18.0))
    cont_amt = round(civil_sub * cont_pct / 100.0, 2)
    sup_amt = round(civil_sub * sup_pct / 100.0, 2)
    pre_gst = round(civil_sub + cont_amt + sup_amt, 2)
    gst_amt = round(pre_gst * gst_pct / 100.0, 2)
    grand_total = round(pre_gst + gst_amt, 2)

    bridge_len_m = float(g["span_exp_m"]) * int(g["n_spans"])
    deck_area_sqm = bridge_len_m * float(g["deck_width_m"])

    # ---- A. EXCEL WORKBOOK WITH LIVE FORMULAS ----
    wb = openpyxl.Workbook()
    ws_boq = wb.active
    ws_boq.title = "Detailed_BOQ"
    ws_abs = wb.create_sheet("Abstract_of_Cost", 0)
    ws_sync = wb.create_sheet("Steel_and_PT_Sync")
    ws_sor = wb.create_sheet("Rate_Basis_SOR")

    thin = Side(border_style="thin", color="CBD5E1")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    f_navy = PatternFill("solid", fgColor="0F2B46")
    f_part = PatternFill("solid", fgColor="E2E8F0")
    f_tot = PatternFill("solid", fgColor="DCFCE7")
    font_w = Font(bold=True, color="FFFFFF", size=10)
    font_b = Font(bold=True, color="0F172A", size=10)
    inr_fmt = '₹#,##0.00'

    # Detailed_BOQ Sheet
    ws_boq.merge_cells("A1:I1")
    ws_boq["A1"] = f"DETAILED BILL OF QUANTITIES — {pm.get('project_title', '')}"
    ws_boq["A1"].font = Font(bold=True, size=13, color="0F2B46")
    ws_boq.merge_cells("A2:I2")
    ws_boq["A2"] = f"Client: {pm.get('client_name', '')} | Consultant: {pm.get('consultant_name', '')} | Rate Basis: {sor_name.upper()}"
    ws_boq["A2"].font = Font(italic=True, size=9.5, color="475569")

    boq_hdrs = ["Sr.", "SOR Code", "Item Description", "Unit", "Quantity", "Rate (INR)", "Amount (INR)", "MoRTH Ref", "3D / Drawing Sync Basis"]
    ws_boq.append([])
    ws_boq.append(boq_hdrs)
    for ci in range(1, 10):
        c = ws_boq.cell(4, ci)
        c.fill = f_navy
        c.font = font_w
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = bdr

    r_idx = 5
    part_sub_rows: dict[str, int] = {}
    for p_name in parts_order:
        ws_boq.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=9)
        pc = ws_boq.cell(r_idx, 1, p_name)
        pc.fill = f_part
        pc.font = font_b
        r_idx += 1
        start_r = r_idx
        for it in [x for x in items if x["part"] == p_name]:
            vals = [it["sr"], it["sor_code"], it["description"], it["unit"], it["qty"], it["rate"], f"=E{r_idx}*F{r_idx}", it["morth_ref"], it["basis"]]
            for ci, v in enumerate(vals, 1):
                c = ws_boq.cell(r_idx, ci, v)
                c.border = bdr
                c.alignment = Alignment(vertical="center", wrap_text=(ci in (3, 9)), horizontal=("right" if ci in (5, 6, 7) else ("center" if ci in (1, 2, 4) else "left")))
                if ci in (6, 7):
                    c.number_format = inr_fmt
            r_idx += 1
        end_r = r_idx - 1
        ws_boq.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=6)
        st_lbl = ws_boq.cell(r_idx, 1, f"Sub-Total — {p_name}")
        st_lbl.font = font_b
        st_lbl.alignment = Alignment(horizontal="right")
        st_val = ws_boq.cell(r_idx, 7, f"=SUM(G{start_r}:G{end_r})")
        st_val.font = font_b
        st_val.number_format = inr_fmt
        st_val.fill = f_tot
        for ci in range(1, 10):
            ws_boq.cell(r_idx, ci).border = bdr
        part_sub_rows[p_name] = r_idx
        r_idx += 1

    # Abstract_of_Cost Sheet (Live Formulas Linking Directly to Detailed_BOQ!)
    ws_abs.merge_cells("A1:D1")
    ws_abs["A1"] = f"ABSTRACT OF COST — {pm.get('project_title', '')}"
    ws_abs["A1"].font = Font(bold=True, size=13, color="0F2B46")
    ws_abs.merge_cells("A2:D2")
    ws_abs["A2"] = f"Span: {g['n_spans']}x{g['span_exp_m']}m ({bridge_len_m:.1f} rm) | Deck Area: {deck_area_sqm:.1f} sqm | SOR: {sor_name.upper()}"
    ws_abs["A2"].font = Font(italic=True, size=9.5, color="475569")

    abs_hdrs = ["Part", "Component Head", "Amount (INR)", "Share (%)"]
    for ci, h in enumerate(abs_hdrs, 1):
        c = ws_abs.cell(4, ci, h)
        c.fill = f_navy
        c.font = font_w
        c.alignment = Alignment(horizontal="center")
        c.border = bdr
    for idx_p, p_name in enumerate(parts_order, start=5):
        ws_abs.cell(idx_p, 1, f"Part {chr(65 + idx_p - 5)}").border = bdr
        ws_abs.cell(idx_p, 2, p_name).border = bdr
        c_amt = ws_abs.cell(idx_p, 3, f"=Detailed_BOQ!G{part_sub_rows[p_name]}")
        c_amt.number_format = inr_fmt
        c_amt.border = bdr
        c_pct = ws_abs.cell(idx_p, 4, f"=C{idx_p}/C9")
        c_pct.number_format = "0.0%"
        c_pct.border = bdr
    sum_rows = [
        (9, "Sub-Total Civil Works (Parts A + B + C + D)", "=SUM(C5:C8)", False),
        (10, f"Add Contingencies @ {cont_pct:.1f}%", f"=C9*{cont_pct/100.0:.4f}", False),
        (11, f"Add Quality Control & Supervision @ {sup_pct:.1f}%", f"=C9*{sup_pct/100.0:.4f}", False),
        (12, "Total Cost Before GST", "=C9+C10+C11", True),
        (13, f"Add GST @ {gst_pct:.1f}%", f"=C12*{gst_pct/100.0:.4f}", False),
        (14, "GRAND TOTAL PROJECT COST (INR)", "=C12+C13", True),
        (15, "Grand Total in INR Crores", "=C14/10000000", True),
        (16, f"Unit Cost per Running Meter ({bridge_len_m:.1f} rm)", f"=C14/{bridge_len_m:.3f}", False),
        (17, f"Unit Cost per Sqm Deck Area ({deck_area_sqm:.1f} sqm)", f"=C14/{deck_area_sqm:.3f}", False),
    ]
    for rr, lbl, form, bold in sum_rows:
        ws_abs.cell(rr, 1, "").border = bdr
        c2 = ws_abs.cell(rr, 2, lbl)
        c3 = ws_abs.cell(rr, 3, form)
        c4 = ws_abs.cell(rr, 4, "").border = bdr
        c2.border = c3.border = bdr
        c3.number_format = "0.00" if rr == 15 else inr_fmt
        if bold:
            c2.font = c3.font = font_b
            c2.fill = c3.fill = f_tot

    # Steel_and_PT_Sync Sheet
    ws_sync.append(["Parameter", "Value", "Unit", "Synced Source"])
    for ci in range(1, 5):
        c = ws_sync.cell(1, ci)
        c.fill = f_navy
        c.font = font_w
    sync_rows = [
        ("Total Structural Concrete (All Grades)", cv["total_structural_concrete_cum"], "cum", "3D BIM + Design Report Vol 4"),
        ("PSC M50 Girder Concrete", cv["psc_girder"], "cum", "S01–S03"),
        ("RCC M40 Deck + Cross Girders Concrete", cv["deck_diaph_rcc"], "cum", "S02–S03 / S07–S09"),
        ("RCC M35 Substructure Concrete", cv["sub_rcc"], "cum", "SUB01"),
        ("RCC M35 Foundation + Approach + M15 PCC", round(cv["fnd_rcc"] + cv["approach_slab"] + cv["pcc_m15"], 2), "cum", "FDN01 / SUB01"),
        ("Total HYSD Reinforcement (Fe500D)", st["total_hysd_mt"], "MT", f"Master BBS ({bbs.get('total_bar_marks', 0)} Scheduled Bar Marks)"),
        ("Total HT PT LRPC Strands (1860 MPa)", st["pt_strand_mt"], "MT", "S04 Cable Profile"),
        ("Total Bearings (FX/LG/TG/FR)", an["n_bearings"], "Nos", "S10 & Vol 3 Bearing Report"),
    ]
    for sr in sync_rows:
        ws_sync.append(list(sr))

    # Rate_Basis_SOR Sheet
    ws_sor.append(["Bridge Key", "SOR Code", "Description", "Unit", "Rate (INR)", "MoRTH Ref"])
    for ci in range(1, 7):
        ws_sor.cell(1, ci).fill = f_navy
        ws_sor.cell(1, ci).font = font_w
    for k, (code, desc, unit, rate, ref) in sor.items():
        ws_sor.append([k, code, desc, unit, custom.get(k, rate), ref])

    for ws in (ws_abs, ws_boq, ws_sync, ws_sor):
        ws.freeze_panes = "A5" if ws in (ws_abs, ws_boq) else "A2"
        for col in ws.columns:
            ltr = get_column_letter(col[0].column)
            mx = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[ltr].width = min(56, max(11, mx + 3))

    xlsx_path = out_dir / "Detailed_Bridge_Estimate_and_BOQ.xlsx"
    wb.save(str(xlsx_path))

    # ---- B. PRINT-READY LANDSCAPE PDF ----
    pdf_path = out_dir / "Detailed_Bridge_Estimate_and_BOQ.pdf"
    styles = getSampleStyleSheet()
    st_t = ParagraphStyle("ET", parent=styles["Heading1"], fontSize=13, textColor=colors.HexColor("#0f2b46"), alignment=1, spaceAfter=3)
    st_s = ParagraphStyle("ES", parent=styles["Normal"], fontSize=8.5, alignment=1, textColor=colors.HexColor("#475569"), spaceAfter=6)
    st_c = ParagraphStyle("EC", parent=styles["Normal"], fontSize=7.2, leading=9.0)
    st_h = ParagraphStyle("EH", parent=styles["Normal"], fontSize=7.4, leading=9.0, textColor=colors.white, fontName="Helvetica-Bold")

    def _e(s: Any) -> str:
        return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story: list[Any] = [
        Paragraph(_e(f"DETAILED ESTIMATE & BILL OF QUANTITIES — {pm.get('project_title', '')}"), st_t),
        Paragraph(_e(f"Consultant: {pm.get('consultant_name', '')} | Client: {pm.get('client_name', '')} | SOR: {sor_name.upper()} | Grand Total: INR {grand_total:,.2f} (INR {grand_total/1e7:.2f} Cr)"), st_s),
    ]
    abs_pdf_rows = [[Paragraph(_e(h), st_h) for h in ["Part", "Component Head", "Amount (INR)", "Share (%)"]]]
    for idx_p, p_name in enumerate(parts_order):
        amt = part_totals[p_name]
        abs_pdf_rows.append([Paragraph(f"Part {chr(65+idx_p)}", st_c), Paragraph(_e(p_name), st_c), Paragraph(f"{amt:,.2f}", st_c), Paragraph(f"{100.0*amt/max(1,civil_sub):.1f}%", st_c)])
    abs_pdf_rows += [
        [Paragraph("", st_c), Paragraph("<b>Civil Sub-Total</b>", st_c), Paragraph(f"<b>{civil_sub:,.2f}</b>", st_c), Paragraph("100.0%", st_c)],
        [Paragraph("", st_c), Paragraph(f"Contingencies ({cont_pct:.1f}%) + Supervision ({sup_pct:.1f}%) + GST ({gst_pct:.1f}%)", st_c), Paragraph(f"{cont_amt + sup_amt + gst_amt:,.2f}", st_c), Paragraph("—", st_c)],
        [Paragraph("", st_c), Paragraph(f"<b>GRAND TOTAL (INR {grand_total/1e7:.2f} Cr | INR {grand_total/bridge_len_m:,.0f}/rm | INR {grand_total/deck_area_sqm:,.0f}/sqm)</b>", st_c), Paragraph(f"<b>{grand_total:,.2f}</b>", st_c), Paragraph("—", st_c)],
    ]
    t_abs = Table(abs_pdf_rows, colWidths=[24 * mm, 165 * mm, 45 * mm, 26 * mm])
    t_abs.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2b46")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dcfce7")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#94a3b8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story += [t_abs, Spacer(1, 5 * mm)]

    boq_pdf_rows = [[Paragraph(_e(h), st_h) for h in ["Sr", "SOR Code", "Description", "Unit", "Qty", "Rate (INR)", "Amount (INR)", "3D / BBS Basis"]]]
    for it in items:
        boq_pdf_rows.append([
            Paragraph(_e(it["sr"]), st_c), Paragraph(_e(it["sor_code"]), st_c), Paragraph(_e(it["description"]), st_c),
            Paragraph(_e(it["unit"]), st_c), Paragraph(f"{it['qty']:,.2f}", st_c), Paragraph(f"{it['rate']:,.2f}", st_c),
            Paragraph(f"{it['amount']:,.2f}", st_c), Paragraph(_e(it["basis"]), st_c),
        ])
    t_boq = Table(boq_pdf_rows, colWidths=[11 * mm, 23 * mm, 92 * mm, 13 * mm, 19 * mm, 24 * mm, 30 * mm, 48 * mm], repeatRows=1)
    t_boq.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(t_boq)
    SimpleDocTemplate(str(pdf_path), pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm).build(story)

    metrics = {
        "schema_version": "1.0",
        "sor_schedule": sor_name,
        "xlsx_path": str(xlsx_path),
        "pdf_path": str(pdf_path),
        "civil_subtotal_inr": civil_sub,
        "grand_total_inr": grand_total,
        "grand_total_cr": round(grand_total / 1e7, 3),
        "cost_per_rm_inr": round(grand_total / bridge_len_m, 2),
        "cost_per_sqm_inr": round(grand_total / deck_area_sqm, 2),
        "synced_quantities": {
            "total_structural_concrete_cum": round(cv["pcc_m15"] + cv["fnd_rcc"] + cv["sub_rcc"] + cv["deck_diaph_rcc"] + cv["psc_girder"] + cv["approach_slab"], 2),
            "total_hysd_mt": round(st["hysd_fnd_mt"] + st["hysd_sub_mt"] + st["hysd_super_mt"], 3),
            "pt_strand_mt": round(st["pt_strand_mt"], 3),
            "n_bearings": int(an["n_bearings"]),
        },
    }
    (out_dir / "00_ESTIMATE_SUMMARY_METRICS.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def main() -> int:
    ap = argparse.ArgumentParser(description="Build 3D & BBS-Synced Detailed Estimate & BOQ (.XLSX + .PDF)")
    ap.add_argument("handover_json")
    ap.add_argument("out_dir")
    ap.add_argument("--bbs", default="")
    args = ap.parse_args()
    m = build_estimate(Path(args.handover_json).resolve(), Path(args.out_dir).resolve(), Path(args.bbs).resolve() if args.bbs else None)
    print(f"BUILT ESTIMATE & BOQ | Grand Total = INR {m['grand_total_cr']:.2f} Cr ({m['xlsx_path']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
