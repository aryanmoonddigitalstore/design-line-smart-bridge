"""Universal Variable-Driven Standard 2D Bridge GAD Engine (v6.72.0 — K-222).

Consultant-Grade Standard Layout, 100% Connected to Live Bridge Variables & 14 Toggleable Components:
  - Researched via Zoomed 4-Quadrant Vision Audit of:
      1. 45 M SPAN PSC GIRDER GAD SH-1 & SH-2
      2. MNB-GAD-210+012-100-100 (RCC Girder Minor Bridge + Toe Wall + RL Band)
      3. DLC-MNB-241+300-GAD-100-DETAIL (Box Bridge + Curtain Wall + IRC:SP:13 Scour Table)
      4. ASTRA Composite Steel Plate Girder GAD (Multi-Span Steel + Pile Cap + Cutwater Pier)
  - Works seamlessly across ALL bridge families:
      * `psci`   : Precast Post-Tensioned PSC I-Girder
      * `tbeam`  : Precast / Cast-in-Situ RCC Bulb-T Girder
      * `splate` / `sbox` : Composite Steel Plate / Box Girder & RCC Deck
      * `slab`   : RCC Solid Slab Bridge
      * `boxb`   : Multi-Cell RCC Box Culvert / Bridge
  - Supports Single-Span & Multi-Span (1..6 spans), Open/Raft Footing, Bored Piles + Pile Cap, Well Foundation.
  - Supports 14 Live Toggleable Components (`gad_components`) so the engineer or Export AI Chatbot can
    add/remove ANY component (Approach Slab, Return Walls, Stone Pitching & Toe Wall, Footpath, Crash Barrier,
    Filter Media & Weep Holes, Bearings & Pedestals, Seismic Stoppers, Drainage Spouts, Cross Girders,
    Foundation, Hydraulic Levels & Scour Table, Girder Inset & Legend) while preserving the crisp A1 Standard Layout!
  - Enforces ALL 9 Zero-Defect CAD Audit Metrics (0 OOB, 0 Titleblock Intrusion, 0 Overlaps, 0 Unicode DIA,
    0 Unregistered Layers, 0 `const_width` bugs, pure Aaklan Infra Consultancy / Client Branding).
"""
from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

from app.components.cad_native_primitives import (
    SHEET_H,
    SHEET_W,
    cad_circle,
    cad_cut_marker,
    cad_dim_h,
    cad_dim_v,
    cad_dot,
    cad_leader_arrow,
    cad_line,
    cad_pl,
    cad_rect,
    cad_solid_tri,
    cad_text,
    cad_title_underlined,
    new_consultant_dxf,
)
from app.components.psc_abutment_parametric import cad_hatch_polygon, draw_a1_border_and_titleblock
from app.components.tbeam_girder_parametric import _audit_sheet_stats


DEFAULT_GAD_COMPONENTS: dict[str, bool] = {
    "superstructure": True,
    "cross_girders": True,
    "crash_barrier": True,
    "footpath": False,
    "approach_slab": True,
    "return_walls": True,
    "stone_pitching": True,
    "filter_media": True,
    "bearings": True,
    "seismic_stoppers": True,
    "drainage_spouts": True,
    "foundation": True,
    "hydraulic_levels": True,
    "girder_inset_and_legend": True,
}

GAD_COMPONENT_CATALOG: list[dict[str, str]] = [
    {"key": "superstructure", "label": "Superstructure / Girders", "group": "Super"},
    {"key": "cross_girders", "label": "Cross Girders / Diaphragms", "group": "Super"},
    {"key": "crash_barrier", "label": "M40 NJ Crash Barriers", "group": "Super"},
    {"key": "footpath", "label": "Footpaths (1.5m) & Railing", "group": "Super"},
    {"key": "drainage_spouts", "label": "Drainage Spouts & Drip Course", "group": "Super"},
    {"key": "bearings", "label": "Bearings & Pedestals", "group": "Sub"},
    {"key": "seismic_stoppers", "label": "Seismic Stoppers (L & T)", "group": "Sub"},
    {"key": "approach_slab", "label": "3.5m Approach Slabs", "group": "Sub"},
    {"key": "return_walls", "label": "Return / Wing Walls", "group": "Sub"},
    {"key": "filter_media", "label": "600mm Filter Media & Weep Holes", "group": "Sub"},
    {"key": "foundation", "label": "Foundation (Piles / Open Raft)", "group": "Found"},
    {"key": "stone_pitching", "label": "Stone Pitching & Toe Wall", "group": "Prot"},
    {"key": "hydraulic_levels", "label": "Hydraulic RLs & Scour Table", "group": "Data"},
    {"key": "girder_inset_and_legend", "label": "Girder Sections & Legend", "group": "Data"},
]

STANDARD_GAD_SHEETS: list[dict[str, Any]] = [
    {
        "sheet_id": "GAD_SH01_Elevation_Plan_and_Girder_Sections",
        "sheet_role": "gad_elevation_plan",
        "sheet_title": "Standard General Arrangement Drawing (SH-1) — Longitudinal Elevation, Split Top/Bottom Plan, Girder Sections & Legend",
        "scale_hint": "1:200 / 1:50",
    },
    {
        "sheet_id": "GAD_SH02_Section_Details_Hydraulics_and_Notes",
        "sheet_role": "gad_section_details",
        "sheet_title": "Standard General Arrangement Drawing (SH-2) — Section 1-1, Detail-'A' Bearing/Dirt Wall, Toe Wall/Scour Table & IRC Notes",
        "scale_hint": "1:75 / 1:50",
    },
]


def _f(val: Any, default: float = 0.0) -> float:
    try:
        v = float(val)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def normalize_gad_components(raw: dict[str, Any] | None = None, app_P: dict[str, Any] | None = None) -> dict[str, bool]:
    out = dict(DEFAULT_GAD_COMPONENTS)
    P = app_P if isinstance(app_P, dict) else {}
    bt = str(P.get("type") or P.get("bridgeType") or "tbeam").strip().lower()
    # Auto-enable footpath when deck width >= 11.5m or footpath explicitly set in P
    fp_cnt = int(_f(P.get("fpCount") or P.get("footpathCount") or (2 if _f(P.get("fpW") or 0) > 0.2 else 0), 0))
    if fp_cnt > 0 or _f(P.get("W") or P.get("deckW") or 0) >= 13.5:
        out["footpath"] = True
    if bt in ("slab", "boxb"):
        out["cross_girders"] = False
    if bt == "boxb":
        out["bearings"] = False
        out["seismic_stoppers"] = False
    if isinstance(raw, dict):
        for k in out:
            if k in raw:
                out[k] = bool(raw[k])
    return out


def _bridge_family_label(bt: str) -> str:
    m = {
        "psci": "PRECAST POST-TENSIONED PSC I-GIRDER BRIDGE",
        "tbeam": "RCC BULB-T GIRDER & COMPOSITE DECK BRIDGE",
        "splate": "COMPOSITE STEEL PLATE GIRDER BRIDGE",
        "sbox": "COMPOSITE STEEL BOX GIRDER BRIDGE",
        "slab": "RCC SOLID SLAB BRIDGE",
        "boxb": "RCC MULTI-CELL BOX BRIDGE / CULVERT",
        "box": "POST-TENSIONED PSC BOX GIRDER BRIDGE",
    }
    return m.get(bt, f"{bt.upper()} BRIDGE")


def build_standard_gad_spec(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    gad_components: dict[str, Any] | None = None,
    meta: dict[str, Any] | None = None,
    custom_notes: list[str] | None = None,
) -> dict[str, Any]:
    """Build 100% variable-driven Standard GAD specification synced with live P, res, and component toggles."""
    P = app_P if isinstance(app_P, dict) else {}
    R = app_res if isinstance(app_res, dict) else {}
    M = meta if isinstance(meta, dict) else {}
    comps = normalize_gad_components(gad_components, P)

    bt = str(P.get("type") or P.get("bridgeType") or P.get("bridge_type") or "tbeam").strip().lower()
    n_spans = max(1, min(6, int(_f(P.get("spans") or P.get("n_spans") or P.get("nSpans") or P.get("num_spans") or R.get("nS"), 1))))
    raw_tot = _f(P.get("total") or P.get("total_len_m") or R.get("Ltot"), 0.0)
    raw_span = _f(P.get("span") or P.get("span_m") or R.get("Lmax"), 0.0)
    if raw_span > 200.0:
        raw_span /= 1000.0
    if raw_span <= 0.5:
        raw_span = (raw_tot / n_spans) if raw_tot > 2.0 else (45.0 if bt == "psci" else (36.0 if bt in ("splate", "sbox") else (18.0 if bt == "tbeam" else 12.0)))
    span_m = round(max(4.0, min(65.0, raw_span)), 3)
    L_tot_m = round(n_spans * span_m, 3)

    deck_w = _f(P.get("W") or P.get("deckW") or P.get("deck_w") or P.get("w"), 12.0 if bt in ("tbeam", "splate", "sbox") else 8.4)
    if deck_w > 50.0:
        deck_w /= 1000.0
    deck_w_mm = round(max(5500.0, min(20000.0, deck_w * 1000.0)))
    cb_w_mm = round(_f(P.get("cbW") or P.get("cb_w"), 450.0) * (1000.0 if _f(P.get("cbW") or P.get("cb_w"), 450.0) < 10.0 else 1.0))
    fp_w_mm = round(_f(P.get("fpW") or P.get("fp_w"), 1500.0) * (1000.0 if _f(P.get("fpW") or P.get("fp_w"), 1500.0) < 10.0 else 1.0)) if comps["footpath"] else 0.0
    if comps["footpath"] and deck_w_mm < 10500.0:
        fp_w_mm = 1200.0
    cw_w_mm = round(max(4250.0, deck_w_mm - (2.0 * cb_w_mm if comps["crash_barrier"] else 0.0) - (2.0 * fp_w_mm if comps["footpath"] else 0.0)))

    # Girders & Superstructure Depths
    S_res = R.get("S") if isinstance(R.get("S"), dict) else {}
    n_girders = max(2, min(6, int(_f(P.get("nG") or P.get("nGirders") or P.get("n_girders") or S_res.get("nG"), 3 if deck_w_mm <= 9500 else 4))))
    if bt in ("slab", "boxb"):
        n_girders = 0
    deck_t_mm = round(max(180.0, min(350.0, _f(P.get("ds") or S_res.get("ds"), 0.22 if bt == "psci" else (0.25 if bt in ("splate", "sbox") else 0.21)) * (1000.0 if _f(P.get("ds") or S_res.get("ds"), 0.22) < 10.0 else 1.0))))
    d_man = _f(P.get("Dman") or P.get("dOv") or S_res.get("Dsup") or S_res.get("D"), 0.0)
    if 0.0 < d_man < 10.0:
        d_man *= 1000.0
    if d_man > 250.0:
        D_tot_mm = round(d_man)
        D_girder_mm = round(max(500.0, D_tot_mm - deck_t_mm)) if bt not in ("slab", "boxb") else D_tot_mm
    else:
        if bt == "psci":
            D_girder_mm = round(max(1400.0, min(3000.0, span_m * 62.0 / 50.0) * 50.0))
            D_tot_mm = D_girder_mm + deck_t_mm
        elif bt in ("splate", "sbox"):
            D_girder_mm = round(max(1100.0, min(2800.0, (span_m * 1000.0 / 17.0) / 50.0) * 50.0))
            D_tot_mm = D_girder_mm + deck_t_mm
        elif bt == "tbeam":
            D_girder_mm = round(max(1050.0, min(2200.0, (span_m * 1000.0 / 11.3) / 50.0) * 50.0))
            D_tot_mm = D_girder_mm + deck_t_mm
        elif bt == "slab":
            D_tot_mm = round(max(500.0, min(1150.0, span_m * 75.0)))
            D_girder_mm = D_tot_mm
        else:  # boxb
            D_tot_mm = round(max(3000.0, _f(P.get("boxH"), 4.0) * 1000.0 + 900.0))
            D_girder_mm = D_tot_mm

    bw_mm = round(_f(P.get("bw") or S_res.get("bw"), 0.30) * (1000.0 if _f(P.get("bw") or S_res.get("bw"), 0.30) < 10.0 else 1.0))
    bf_top_mm = round(1000.0 if bt == "psci" else (500.0 if bt in ("splate", "sbox") else 800.0))
    bw_bot_mm = round(900.0 if bt == "psci" else (600.0 if bt in ("splate", "sbox") else 625.0))
    if n_girders >= 2:
        ovh_est = max(900.0, round(0.5 * (deck_w_mm - (n_girders - 1) * round(deck_w_mm / n_girders / 25.0) * 25.0)))
        g_sp_mm = round((deck_w_mm - 2.0 * ovh_est) / max(1, n_girders - 1))
        girder_xs = [round(-0.5 * (n_girders - 1) * g_sp_mm + i * g_sp_mm, 1) for i in range(n_girders)]
    else:
        g_sp_mm = 0.0
        girder_xs = []

    exp_gap_mm = round(_f(P.get("expGap"), 40.0 if span_m <= 45.0 else 50.0))
    brg_off_mm = round(_f(P.get("brgOff"), 750.0 if bt == "psci" else 500.0))
    L_cc_brg_mm = round(max(3000.0, span_m * 1000.0 - 2.0 * brg_off_mm))
    wc_t_mm = round(_f(P.get("wcT"), 65.0))
    camber_pct = round(_f(P.get("camber"), 2.5), 2)

    # Foundation & Substructure Variables
    fnd_ab_str = str(P.get("foundAbut") or P.get("fdn_type") or P.get("af") or P.get("found") or "open").strip().lower()
    is_pile = "pile" in fnd_ab_str
    is_well = "well" in fnd_ab_str
    pile_dia_mm = round(_f(P.get("pileDia") or P.get("pDia") or P.get("pfD"), 1.2) * (1000.0 if _f(P.get("pileDia") or P.get("pDia") or P.get("pfD"), 1.2) < 20.0 else 1.0))
    pile_len_m = round(_f(P.get("pileLen"), 18.0), 1)
    ab_t_mm = round(_f(P.get("abT"), 1.0 if not is_pile else 1.2) * (1000.0 if _f(P.get("abT"), 1.0) < 20.0 else 1.0))
    L_toe_mm = round(_f(P.get("toeL"), 2500.0))
    L_heel_mm = round(_f(P.get("heelL"), 7500.0 if span_m < 30.0 else 9000.0))
    ftg_d_max_mm = round(_f(P.get("ftD"), 1800.0 if is_pile else 2000.0))
    ftg_d_edge_mm = round(ftg_d_max_mm * 0.5)
    cap_d_mm = round(_f(P.get("capD"), 600.0))
    pier_t_mm = round(_f(P.get("pierD") or P.get("pierT"), 1.2) * (1000.0 if _f(P.get("pierD") or P.get("pierT"), 1.2) < 20.0 else 1.0))

    # Real Levels & Hydraulics (IRC:SP:13 Scour Depth)
    frl = round(_f(P.get("FRL") or P.get("frl"), 205.500), 3)
    hfl = round(_f(P.get("HFL") or P.get("hfl"), frl - (D_tot_mm / 1000.0) - 2.15), 3)
    lwl = round(_f(P.get("LWL") or P.get("lwl"), hfl - 2.40), 3)
    gl = round(_f(P.get("GL") or P.get("LBL") or P.get("bedRL"), hfl - 3.20), 3)
    h_clear = max(3.0, frl - gl)
    cap_top_rl = round(frl - (D_tot_mm + wc_t_mm + 450.0) / 1000.0, 3)
    fdn_rl = round(gl - (2.80 if not is_pile else 1.80), 3)
    Q_des = round(_f(P.get("Q") or P.get("discharge"), max(45.0, L_tot_m * 14.5)), 2)
    Q_fdn = round(Q_des * 1.30, 2)
    L_eff_w = round(max(4.0, L_tot_m - (n_spans - 1) * (pier_t_mm / 1000.0)), 2)
    q_int = round(Q_fdn / max(1.0, L_eff_w), 3)
    d50_mm = round(_f(P.get("d50"), 0.45), 2)
    Ksf = round(1.76 * math.sqrt(max(0.05, d50_mm)), 3)
    dsm = round(1.34 * ((q_int ** 2) / max(0.2, Ksf)) ** (1.0 / 3.0), 3)
    scour_pier = round(2.0 * dsm, 3)
    scour_abut = round(1.27 * dsm, 3)
    msl = round(hfl - scour_abut, 3)

    # Materials & Codes
    fck_g = int(round(_f(P.get("fckG"), 50 if bt == "psci" else 35)))
    fck_d = int(round(_f(P.get("fckD"), 40 if bt == "psci" else 35)))
    fck_s = int(round(_f(P.get("fckS"), 35)))
    fy = int(round(_f(P.get("fy"), 500)))
    zone = str(P.get("zone") or P.get("seismicZone") or "IV").strip().upper().replace("ZONE", "").strip() or "IV"
    skew_deg = round(_f(P.get("skew"), 0.0), 1)
    sbc_kpa = round(_f(P.get("SBC") or P.get("sbc"), 250.0), 0)
    brg_raw = str(P.get("brgType") or P.get("bearingType") or "").strip().lower()
    if "spher" in brg_raw or (not brg_raw and bt == "psci" and span_m >= 32.0):
        brg_label = "SPHERICAL BEARING (IRC:83 PART-IV)"
    elif "pot" in brg_raw or (not brg_raw and bt in ("splate", "sbox", "psci")):
        brg_label = "POT-PTFE BEARING (IRC:83 PART-III)"
    else:
        brg_label = "ELASTOMERIC BEARING (IRC:83 PART-II)"

    proj_title = str(M.get("project_title") or P.get("proj") or f"{n_spans}x{span_m:g}m {_bridge_family_label(bt)}").strip()
    client_name = str(M.get("client_name") or "PWD (B&R) / NHAI").strip()
    consultant_name = str(M.get("consultant_name") or "AAKLAN INFRA CONSULTANCY").strip()
    dwg_prefix = str(M.get("drawing_prefix") or f"AIC/GAD/{bt.upper()}").strip()

    # Standard IRC/MoRTH Consultant General Notes (100% live-variable driven + user/AI custom notes)
    notes: list[str] = [
        "1. ALL DIMENSIONS ARE IN MILLIMETERS & LEVELS IN METERS UNLESS OTHERWISE MENTIONED. DO NOT SCALE.",
        f"2. DESIGNED AS PER IRC:5, IRC:6-2017 (CLASS A, 70R & SV LOADING), IRC:112-2020 & IRC:78-2024.",
        f"3. CONCRETE GRADES: SUPERSTRUCTURE M{fck_g} / DECK SLAB M{fck_d} / SUBSTRUCTURE & FDN M{fck_s} / CRASH BARRIER M40 / PCC M15.",
        f"4. REINFORCING STEEL: HYSD Fe{fy}D CONFORMING TO IS:1786. CLEAR COVERS: SUPER 40mm, SUB 50mm, EARTH/FDN 75mm.",
        f"5. SPAN ARRANGEMENT: {n_spans} x {span_m:g}m = {L_tot_m:g}m C/C EXP. JOINT ({L_cc_brg_mm/1000:.2f}m C/C BRG.) | SKEW = {skew_deg:g} DEG.",
        f"6. OVERALL DECK WIDTH = {int(deck_w_mm)}mm (CARRIAGEWAY {int(cw_w_mm)}mm"
        + (f" + 2x{int(fp_w_mm)}mm FOOTPATHS" if comps["footpath"] else "")
        + (f" + 2x{int(cb_w_mm)}mm CRASH BARRIERS" if comps["crash_barrier"] else "") + ").",
        f"7. CROSSFALL CAMBER = {camber_pct:g}% BOTH WAYS FROM CL. WEARING COAT = {int(wc_t_mm)}mm (40mm BC + 25mm MASTIC).",
        f"8. BEARINGS: {brg_label}." if comps["bearings"] else "8. MONOLITHIC / INTEGRAL FRAME CONNECTION (NO SEPARATE BEARINGS).",
        f"9. EXPANSION JOINT: {int(exp_gap_mm)}mm STRIP-SEAL EXPANSION JOINT PER IRC:SP:69-2011.",
        f"10. FOUNDATION: {'BORED CAST-IN-SITU PILES ' + str(int(pile_dia_mm)) + ' DIA (L=' + str(pile_len_m) + 'm) + PILE CAP (IS:2911)' if is_pile else ('CIRCULAR WELL FOUNDATION (IRC:78)' if is_well else f'OPEN/RAFT SLOPED FOOTING AT RL {fdn_rl:.3f}m (MIN. SBC {int(sbc_kpa)} kN/m2)')}.",
        "11. BACKFILL BEHIND ABUTMENT & RETURN WALLS: SELECTED GRANULAR MATERIAL PER IRC:78 APPENDIX-8 (PHI>=35 DEG).",
        "12. 600mm THK. FILTER MEDIA & 100 DIA AC/PVC WEEP HOLES @ 1000 C/C STAGGERED (1V:20H SLOPE)." if comps["filter_media"] else "12. DRAINAGE BEHIND ABUTMENT AS PER SITE GEOTECHNICAL SPECIFICATION.",
        "13. 3500mm LONG x 300mm THK. M30 RCC APPROACH SLAB OVER 150mm M15 PCC AT BOTH ABUTMENTS." if comps["approach_slab"] else "13. APPROACH ROAD TRANSITION TO BE COORDINATED WITH HIGHWAY PAVEMENT DRAWINGS.",
        "14. QUARTER-CONE 1:1.5 / 1:2 STONE PITCHING (300mm ON 150mm FILTER) WITH TOE WALL & BOULDER APRON." if comps["stone_pitching"] else "14. EMBANKMENT SLOPE PROTECTION TO BE COORDINATED WITH HIGHWAY DRAWINGS.",
        f"15. SEISMIC DESIGN: ZONE-{zone} PER IRC:6-2017 & IRC:SP:114-2018. DUCTILE DETAILING MANDATORY.",
        "16. DRAINAGE SPOUTS @ 5000mm C/C WITH 50mm DRIP COURSE ALONG BOTH CANTILEVER EDGES (MoRTH CL. 2705)." if comps["drainage_spouts"] else "16. DECK SURFACE DRAINAGE TO BE ROUTED TO END CATCH-PITS.",
        "17. CONFIRMATORY GEOTECHNICAL BORING & SBC / PILE LOAD TEST SHALL BE COMPLETED PRIOR TO EXECUTION.",
        "18. LEVELS, CHAINAGES & HYDRAULIC DATA TO BE VERIFIED WITH APPROVED HIGHWAY PLAN & PROFILE AT SITE.",
    ]
    if isinstance(custom_notes, list):
        for cn in custom_notes:
            cns = str(cn or "").strip()
            if cns:
                notes.append(f"{len(notes) + 1}. {cns.upper()}")

    return {
        "bridge_type": bt,
        "family_label": _bridge_family_label(bt),
        "n_spans": n_spans,
        "span_m": span_m,
        "L_tot_m": L_tot_m,
        "L_cc_brg_mm": L_cc_brg_mm,
        "exp_gap_mm": exp_gap_mm,
        "brg_off_mm": brg_off_mm,
        "deck_w_mm": deck_w_mm,
        "cw_w_mm": cw_w_mm,
        "cb_w_mm": cb_w_mm,
        "fp_w_mm": fp_w_mm,
        "n_girders": n_girders,
        "g_sp_mm": g_sp_mm,
        "girder_xs": girder_xs,
        "D_girder_mm": D_girder_mm,
        "deck_t_mm": deck_t_mm,
        "D_tot_mm": D_tot_mm,
        "wc_t_mm": wc_t_mm,
        "bw_mm": bw_mm,
        "bf_top_mm": bf_top_mm,
        "bw_bot_mm": bw_bot_mm,
        "camber_pct": camber_pct,
        "is_pile": is_pile,
        "is_well": is_well,
        "pile_dia_mm": pile_dia_mm,
        "pile_len_m": pile_len_m,
        "ab_t_mm": ab_t_mm,
        "L_toe_mm": L_toe_mm,
        "L_heel_mm": L_heel_mm,
        "ftg_d_max_mm": ftg_d_max_mm,
        "ftg_d_edge_mm": ftg_d_edge_mm,
        "cap_d_mm": cap_d_mm,
        "pier_t_mm": pier_t_mm,
        "frl": frl,
        "hfl": hfl,
        "lwl": lwl,
        "gl": gl,
        "cap_top_rl": cap_top_rl,
        "fdn_rl": fdn_rl,
        "msl": msl,
        "h_clear": h_clear,
        "Q_des": Q_des,
        "Q_fdn": Q_fdn,
        "L_eff_w": L_eff_w,
        "q_int": q_int,
        "d50_mm": d50_mm,
        "Ksf": Ksf,
        "dsm": dsm,
        "scour_pier": scour_pier,
        "scour_abut": scour_abut,
        "fck_g": fck_g,
        "fck_d": fck_d,
        "fck_s": fck_s,
        "fy": fy,
        "zone": zone,
        "skew_deg": skew_deg,
        "sbc_kpa": sbc_kpa,
        "brg_label": brg_label,
        "components": comps,
        "project_title": proj_title,
        "client_name": client_name,
        "consultant_name": consultant_name,
        "dwg_prefix": dwg_prefix,
        "notes": notes,
    }


def _draw_rl_marker(msp, x: float, y: float, label: str, side: str = "right"):
    """Draw classic Indian GAD inverted solid RL triangle with horizontal datum tick & crisp label."""
    s = 2.4
    cad_solid_tri(msp, [(x, y), (x - s * 0.65, y + s), (x + s * 0.65, y + s)], layer="CONC_OUTLINE")
    if side == "right":
        cad_line(msp, x - 3.5, y, x + 36.0, y, layer="DIMENSIONS")
        cad_text(msp, label, x + 2.8, y + 0.9, h=1.55, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_LEFT)
    else:
        cad_line(msp, x - 36.0, y, x + 3.5, y, layer="DIMENSIONS")
        cad_text(msp, label, x - 2.8, y + 0.9, h=1.55, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_RIGHT)


def _draw_girder_mini_section(msp, cx: float, y_bot: float, spec: dict[str, Any], is_support: bool, sc: float):
    """Draw scaled Cross-Section of Superstructure Girder (Support vs Mid-Span) per bridge family."""
    bt = spec["bridge_type"]
    Dg = spec["D_girder_mm"] * sc
    if bt in ("splate", "sbox"):
        bft = spec["bf_top_mm"] * sc
        bfb = spec["bw_bot_mm"] * sc
        tw = max(1.1, 20.0 * sc)
        tf = max(1.4, 30.0 * sc)
        # Welded I-Plate Girder
        pts = [
            (cx - bfb / 2, y_bot), (cx + bfb / 2, y_bot), (cx + bfb / 2, y_bot + tf),
            (cx + tw / 2, y_bot + tf), (cx + tw / 2, y_bot + Dg - tf),
            (cx + bft / 2, y_bot + Dg - tf), (cx + bft / 2, y_bot + Dg),
            (cx - bft / 2, y_bot + Dg), (cx - bft / 2, y_bot + Dg - tf),
            (cx - tw / 2, y_bot + Dg - tf), (cx - tw / 2, y_bot + tf),
            (cx - bfb / 2, y_bot + tf),
        ]
        cad_pl(msp, pts, layer="CONC_OUTLINE", close=True)
        if is_support:
            # Bearing stiffener lines
            cad_line(msp, cx - bfb * 0.42, y_bot + tf, cx - bfb * 0.42, y_bot + Dg - tf, layer="CONC_HIDDEN")
            cad_line(msp, cx + bfb * 0.42, y_bot + tf, cx + bfb * 0.42, y_bot + Dg - tf, layer="CONC_HIDDEN")
    elif bt in ("psci", "tbeam"):
        bft = spec["bf_top_mm"] * sc
        bfb = spec["bw_bot_mm"] * sc
        bw = (spec["bw_bot_mm"] if is_support else spec["bw_mm"]) * sc
        tf_e = max(2.2, 150.0 * sc)
        tf_h = max(1.6, (50.0 if is_support else 140.0) * sc)
        tb_e = max(3.2, 250.0 * sc)
        tb_h = max(2.0, (0.0 if is_support else 220.0) * sc)
        pts = [
            (cx - bfb / 2, y_bot), (cx + bfb / 2, y_bot), (cx + bfb / 2, y_bot + tb_e),
            (cx + bw / 2, y_bot + tb_e + tb_h), (cx + bw / 2, y_bot + Dg - tf_e - tf_h),
            (cx + bft / 2, y_bot + Dg - tf_e), (cx + bft / 2, y_bot + Dg),
            (cx - bft / 2, y_bot + Dg), (cx - bft / 2, y_bot + Dg - tf_e),
            (cx - bw / 2, y_bot + Dg - tf_e - tf_h), (cx - bw / 2, y_bot + tb_e + tb_h),
            (cx - bfb / 2, y_bot + tb_e),
        ]
        cad_pl(msp, pts, layer="CONC_OUTLINE", close=True)
    else:
        # Solid Slab or Box Cell mini-profile
        bw = max(18.0, 1200.0 * sc)
        cad_rect(msp, cx - bw / 2, y_bot, bw, Dg, layer="CONC_OUTLINE")
        if bt == "boxb":
            t = max(2.5, 450.0 * sc)
            cad_rect(msp, cx - bw / 2 + t, y_bot + t, bw - 2 * t, Dg - 2 * t, layer="CONC_OUTLINE")
    # Dimensions (NOTE: cad_dim_v signature is (msp, y1, y2, x_line, x_from, text_val))
    cad_dim_h(msp, cx - spec["bf_top_mm"] * sc / 2, cx + spec["bf_top_mm"] * sc / 2, y_bot + Dg + 6.5, y_bot + Dg, str(int(spec["bf_top_mm"])), h=1.4)
    cad_dim_h(msp, cx - spec["bw_bot_mm"] * sc / 2, cx + spec["bw_bot_mm"] * sc / 2, y_bot - 6.5, y_bot, str(int(spec["bw_bot_mm"])), h=1.4)
    cad_dim_v(msp, y_bot, y_bot + Dg, cx + max(spec["bf_top_mm"], spec["bw_bot_mm"]) * sc / 2 + 8.5, cx + spec["bw_bot_mm"] * sc / 2, str(int(spec["D_girder_mm"])), h=1.4)


# =============================================================================
# SHEET 1: STANDARD GAD SH-01 — ELEVATION, SPLIT TOP/BOTTOM PLAN, GIRDER SECTIONS & LEGEND
# =============================================================================
def generate_standard_gad_sh01(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    c = spec["components"]
    n_sp = spec["n_spans"]
    L_tot = spec["L_tot_m"] * 1000.0
    span_mm = spec["span_m"] * 1000.0

    active_tags = [k.replace("_", " ").upper() for k, v in c.items() if v]
    draw_a1_border_and_titleblock(
        msp,
        title=f"GENERAL ARRANGEMENT DRAWING (SH-1) — {spec['family_label']}",
        subtitle=f"SPAN: {n_sp} x {spec['span_m']:g}m = {spec['L_tot_m']:g}m | DECK WIDTH: {int(spec['deck_w_mm'])}mm | {'BORED PILES' if spec['is_pile'] else 'OPEN/RAFT FOOTING'}",
        dwg_no=f"{spec['dwg_prefix']}/GAD-SH-01",
        scale_txt="1:200 / 1:50",
        sheet_meta=f"M{spec['fck_g']}/M{spec['fck_d']}/M{spec['fck_s']} | Fe{spec['fy']}D | ZONE-{spec['zone']} | SKEW {spec['skew_deg']:g} DEG | {spec['client_name']}",
        project_title=spec["project_title"],
    )

    # --- ZONE A (TOP-LEFT): LONGITUDINAL ELEVATION ---
    # Sheet safe drawing area: X = 32..810, Y = 82..575 (Titleblock at Y=12..68!)
    el_x_min, el_x_max = 95.0, 505.0
    el_span_w = el_x_max - el_x_min  # 410 mm paper width for bridge length
    sc_e = min(el_span_w / max(10000.0, L_tot), 56.0 / max(4500.0, (spec["frl"] - spec["fdn_rl"] + 2.5) * 1000.0))
    # Ensure comfortable elevation width even for short bridges
    sc_e = max(sc_e, min(el_span_w / max(8000.0, L_tot), 0.009))
    draw_L = L_tot * sc_e
    el_x0 = 0.5 * (el_x_min + el_x_max) - 0.5 * draw_L
    el_x1 = el_x0 + draw_L
    y_frl = 508.0
    D_sup_p = max(12.0, min(26.0, spec["D_tot_mm"] * sc_e * 1.15))
    y_soff = y_frl - D_sup_p
    y_cb_top = y_frl + (5.2 if c["crash_barrier"] else 0.0)
    y_cap_top = y_soff - (3.5 if c["bearings"] else 0.0)
    h_sub_p = max(24.0, min(42.0, (spec["cap_top_rl"] - spec["fdn_rl"]) * 1000.0 * sc_e * 1.15))
    y_ftg_top = y_cap_top - h_sub_p
    ftg_h_p = max(7.0, min(14.0, spec["ftg_d_max_mm"] * sc_e * 1.15))
    y_fdn = y_ftg_top - ftg_h_p

    # Axis lines & bubbles (A1, P1..P{n-1}, A2)
    axes_x = [el_x0 + i * (draw_L / n_sp) for i in range(n_sp + 1)]
    for idx_a, ax in enumerate(axes_x):
        lbl_a = "A1" if idx_a == 0 else ("A2" if idx_a == n_sp else f"P{idx_a}")
        cad_line(msp, ax, y_fdn - 10.0, ax, y_frl + 30.0, layer="CENTERLINE")
        cad_circle(msp, ax, y_frl + 36.0, r=5.2, layer="CALLOUT_BUBBLE")
        cad_text(msp, lbl_a, ax, y_frl + 36.0, h=2.4, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)

    # Superstructure per span
    if c["superstructure"]:
        for s_i in range(n_sp):
            sx0, sx1 = axes_x[s_i] + 1.0, axes_x[s_i + 1] - 1.0
            if spec["bridge_type"] == "boxb":
                # Box culvert elevation outline with haunched openings
                cad_rect(msp, sx0, y_fdn + 2.0, sx1 - sx0, y_frl - (y_fdn + 2.0), layer="CONC_OUTLINE")
                cell_w_p = (sx1 - sx0 - 10.0)
                cad_rect(msp, sx0 + 5.0, y_fdn + 7.5, max(8.0, cell_w_p), max(12.0, y_frl - y_fdn - 13.0), layer="CONC_OUTLINE")
            else:
                cad_rect(msp, sx0, y_soff, sx1 - sx0, D_sup_p, layer="CONC_OUTLINE")
                # Deck slab soffit line
                dk_p = max(2.0, D_sup_p * 0.14)
                cad_line(msp, sx0, y_frl - dk_p, sx1, y_frl - dk_p, layer="CONC_OUTLINE")
                if spec["bridge_type"] in ("splate", "sbox"):
                    # Vertical web stiffeners & field splice ticks
                    n_stf = max(6, min(14, int((sx1 - sx0) // 16.0)))
                    for k_st in range(1, n_stf):
                        xs_t = sx0 + k_st * (sx1 - sx0) / n_stf
                        cad_line(msp, xs_t, y_soff, xs_t, y_frl - dk_p, layer="CONC_HIDDEN")
                if c["cross_girders"]:
                    for frac_xg in (0.04, 0.25, 0.50, 0.75, 0.96):
                        x_xg = sx0 + frac_xg * (sx1 - sx0)
                        cad_rect(msp, x_xg - 1.2, y_soff + 1.4, 2.4, D_sup_p - dk_p - 1.4, layer="CONC_HIDDEN")
                if c["crash_barrier"]:
                    cad_rect(msp, sx0, y_frl, sx1 - sx0, y_cb_top - y_frl, layer="CONC_OUTLINE")
                    if c["footpath"]:
                        cad_line(msp, sx0, y_cb_top + 2.2, sx1, y_cb_top + 2.2, layer="CONC_OUTLINE")
                if c["drainage_spouts"]:
                    for frac_ds in (0.18, 0.38, 0.62, 0.82):
                        x_ds = sx0 + frac_ds * (sx1 - sx0)
                        cad_line(msp, x_ds, y_soff - 1.8, x_ds, y_frl - dk_p, layer="CONC_HIDDEN")

        # Span & Total Dimensions above Elevation
        cad_dim_h(msp, el_x0, el_x1, y_frl + 24.0, y_cb_top + 2.0, f"{int(round(L_tot))} C/C OF EXP. JOINT", h=1.8)
        if n_sp > 1:
            for s_i in range(n_sp):
                cad_dim_h(msp, axes_x[s_i], axes_x[s_i + 1], y_frl + 15.0, y_cb_top + 1.0, f"{int(round(span_mm))}", h=1.55)
        else:
            b_off_p = max(4.0, spec["brg_off_mm"] * sc_e)
            cad_dim_h(msp, el_x0 + b_off_p, el_x1 - b_off_p, y_frl + 15.0, y_cb_top + 1.0, f"{int(spec['L_cc_brg_mm'])} C/C OF BRG.", h=1.6)

    # Abutments, Intermediate Piers, Bearings, Approach Slabs, Return Walls, Stone Pitching & Foundations
    ab_w_p = max(5.5, min(11.0, spec["ab_t_mm"] * sc_e * 1.4))
    ret_l_p = max(24.0, min(46.0, spec["L_heel_mm"] * sc_e * 1.05))
    toe_l_p = max(9.0, min(18.0, spec["L_toe_mm"] * sc_e * 1.05))
    for end_i, (ax, sgn_out) in enumerate(((el_x0, -1.0), (el_x1, 1.0))):
        if spec["bridge_type"] != "boxb":
            # Wall Abutment Stem + Cap + Dirt Wall
            cad_rect(msp, ax - 0.5 * ab_w_p, y_ftg_top, ab_w_p, y_cap_top - y_ftg_top, layer="CONC_OUTLINE")
            cad_rect(msp, ax - 0.75 * ab_w_p, y_cap_top - 4.0, 1.5 * ab_w_p, 4.0, layer="CONC_OUTLINE")
            # Dirt wall behind bearing seat
            x_dw0 = ax + sgn_out * 0.55 * ab_w_p
            cad_rect(msp, min(x_dw0, x_dw0 + sgn_out * 2.5), y_cap_top, 2.5, y_frl - y_cap_top, layer="CONC_OUTLINE")
            if c["bearings"]:
                bx_p = ax - sgn_out * max(3.5, spec["brg_off_mm"] * sc_e * 0.7)
                cad_rect(msp, bx_p - 2.6, y_cap_top, 5.2, 1.8, layer="CONC_OUTLINE")
                cad_rect(msp, bx_p - 2.0, y_cap_top + 1.8, 4.0, 1.7, layer="REBAR_MAIN")
            if c["filter_media"]:
                x_fm0 = ax + sgn_out * (0.55 * ab_w_p + 2.5)
                x_fm1 = x_fm0 + sgn_out * 4.2
                cad_hatch_polygon(msp, [(x_fm0, y_ftg_top), (x_fm1, y_ftg_top), (x_fm1, y_frl - 3.0), (x_fm0, y_frl - 3.0)], pattern="ANSI31", scale=2.2, layer="CONC_HATCH")
        if c["approach_slab"]:
            x_ap0 = ax + sgn_out * (0.55 * ab_w_p + 2.5)
            x_ap1 = x_ap0 + sgn_out * 18.0
            cad_rect(msp, min(x_ap0, x_ap1), y_frl - 3.0, abs(x_ap1 - x_ap0), 3.0, layer="CONC_OUTLINE")
            cad_rect(msp, min(x_ap0, x_ap1), y_frl - 4.4, abs(x_ap1 - x_ap0), 1.4, layer="CONC_HIDDEN")
            if end_i == 0:
                cad_leader_arrow(msp, 0.5 * (x_ap0 + x_ap1), y_frl - 1.5, x_ap1 - 6.0, y_frl + 11.0, x_ap1 - 12.0, ["3500 APPROACH SLAB", "(300 THK + 150 PCC)"], h=1.4)
        if c["return_walls"]:
            x_r0 = ax + sgn_out * 0.5 * ab_w_p
            x_r1 = x_r0 + sgn_out * ret_l_p
            cad_pl(msp, [(x_r0, y_frl), (x_r1, y_frl), (x_r1, y_ftg_top + 8.0), (x_r0, y_ftg_top)], layer="CONC_OUTLINE", close=True)
        if c["stone_pitching"]:
            x_sp0 = ax + sgn_out * (0.5 * ab_w_p + ret_l_p * 0.85)
            x_sp1 = ax - sgn_out * (toe_l_p * 0.7)
            y_gl_p = y_ftg_top + h_sub_p * 0.35
            cad_line(msp, x_sp0, y_frl - 4.0, x_sp1, y_gl_p, layer="CONC_OUTLINE")
            cad_line(msp, x_sp0, y_frl - 6.5, x_sp1, y_gl_p - 2.5, layer="CONC_HIDDEN")
            # Slope 1:1.5 label
            cad_text(msp, "1:1.5", 0.5 * (x_sp0 + x_sp1), 0.5 * (y_frl - 4.0 + y_gl_p) + 3.0, h=1.45, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
        if c["foundation"]:
            if spec["is_pile"]:
                # Pile Cap + 3 Bored Piles in Elevation
                pc_l_p = max(24.0, ret_l_p * 0.85)
                x_pc0 = ax - 0.45 * pc_l_p if sgn_out < 0 else ax - 0.55 * pc_l_p
                cad_rect(msp, x_pc0, y_fdn, pc_l_p, ftg_h_p, layer="CONC_OUTLINE")
                p_w = max(3.6, min(6.0, spec["pile_dia_mm"] * sc_e * 1.4))
                for pf in (0.18, 0.50, 0.82):
                    px_p = x_pc0 + pf * pc_l_p
                    cad_rect(msp, px_p - 0.5 * p_w, y_fdn - 20.0, p_w, 20.0, layer="CONC_OUTLINE")
                    cad_line(msp, px_p, y_fdn - 22.0, px_p, y_fdn + ftg_h_p + 2.0, layer="CENTERLINE")
                if end_i == 1:
                    cad_dim_h(msp, x_pc0, x_pc0 + pc_l_p, y_fdn - 27.0, y_fdn - 20.0, f"PILE CAP ({int(spec['pile_dia_mm'])} DIA PILES)", h=1.45)
            else:
                # Asymmetric Sloped Open/Raft Footing + 100mm Levelling Course
                x_toe = ax - sgn_out * (0.5 * ab_w_p + toe_l_p)
                x_heel = ax + sgn_out * (0.5 * ab_w_p + ret_l_p)
                y_ed = y_fdn + ftg_h_p * 0.50
                pts_f = [
                    (x_toe, y_fdn), (x_heel, y_fdn), (x_heel, y_ed),
                    (ax + sgn_out * 0.5 * ab_w_p, y_ftg_top),
                    (ax - sgn_out * 0.5 * ab_w_p, y_ftg_top),
                    (x_toe, y_ed),
                ]
                cad_pl(msp, pts_f, layer="CONC_OUTLINE", close=True)
                cad_rect(msp, min(x_toe, x_heel) - 1.5, y_fdn - 1.8, abs(x_heel - x_toe) + 3.0, 1.8, layer="CONC_HIDDEN")
                if end_i == 1:
                    tot_ftg_mm = int(spec["L_toe_mm"] + spec["ab_t_mm"] + spec["L_heel_mm"])
                    cad_dim_h(msp, min(x_toe, x_heel), max(x_toe, x_heel), y_fdn - 10.5, y_fdn - 1.8, f"{tot_ftg_mm} ({int(spec['L_toe_mm'])}+{int(spec['ab_t_mm'])}+{int(spec['L_heel_mm'])})", h=1.45)

    # Intermediate Piers for Multi-Span Bridges
    if n_sp > 1 and spec["bridge_type"] != "boxb":
        pw_p = max(5.0, min(9.5, spec["pier_t_mm"] * sc_e * 1.4))
        for p_i in range(1, n_sp):
            px = axes_x[p_i]
            cad_rect(msp, px - 0.5 * pw_p, y_ftg_top, pw_p, y_cap_top - y_ftg_top - 4.0, layer="CONC_OUTLINE")
            # Flared Pier Cap
            cad_pl(msp, [
                (px - 0.5 * pw_p, y_cap_top - 4.0), (px + 0.5 * pw_p, y_cap_top - 4.0),
                (px + 0.9 * pw_p, y_cap_top - 1.8), (px + 0.9 * pw_p, y_cap_top),
                (px - 0.9 * pw_p, y_cap_top), (px - 0.9 * pw_p, y_cap_top - 1.8),
            ], layer="CONC_OUTLINE", close=True)
            if c["bearings"]:
                for s_b in (-1.0, 1.0):
                    cad_rect(msp, px + s_b * 3.0 - 1.6, y_cap_top, 3.2, 3.3, layer="REBAR_MAIN")
            if c["foundation"]:
                if spec["is_pile"]:
                    cad_rect(msp, px - 10.0, y_fdn, 20.0, ftg_h_p, layer="CONC_OUTLINE")
                    for s_p in (-6.0, 6.0):
                        cad_rect(msp, px + s_p - 2.0, y_fdn - 20.0, 4.0, 20.0, layer="CONC_OUTLINE")
                else:
                    cad_pl(msp, [
                        (px - 11.0, y_fdn), (px + 11.0, y_fdn), (px + 11.0, y_fdn + ftg_h_p * 0.5),
                        (px + 0.5 * pw_p, y_ftg_top), (px - 0.5 * pw_p, y_ftg_top), (px - 11.0, y_fdn + ftg_h_p * 0.5),
                    ], layer="CONC_OUTLINE", close=True)

    # Hydraulic & Level Datum Markers on Right Side of Elevation (de-overlapped vertically!)
    if c["hydraulic_levels"]:
        x_rl = min(572.0, el_x1 + ret_l_p + 12.0)
        y_gl_el = y_ftg_top + h_sub_p * 0.35
        y_hfl_el = min(y_cap_top - 6.5, y_soff - 9.0)
        cad_line(msp, el_x0 - 10.0, y_gl_el, el_x1 + 10.0, y_gl_el, layer="CONC_HIDDEN")
        cad_line(msp, el_x0, y_hfl_el, el_x1, y_hfl_el, layer="DIMENSIONS")
        rl_items = [
            (y_frl, f"F.R.L.={spec['frl']:.3f}m"),
            (y_cap_top, f"CAP TOP={spec['cap_top_rl']:.3f}m"),
            (y_hfl_el, f"H.F.L.={spec['hfl']:.3f}m"),
            (y_gl_el, f"G.L./LBL={spec['gl']:.3f}m"),
            (y_fdn, f"FDN.={spec['fdn_rl']:.3f}m"),
        ]
        prev_y = 9999.0
        for ry_raw, rlbl in rl_items:
            ry = min(ry_raw, prev_y - 6.2)
            _draw_rl_marker(msp, x_rl, ry, rlbl)
            prev_y = ry

    cad_title_underlined(msp, "LONGITUDINAL ELEVATION OF PROPOSED BRIDGE", f"(SCALE 1:{int(round(1.0 / sc_e))})", 0.5 * (el_x0 + el_x1), y_fdn - (36.0 if spec["is_pile"] else 20.0), h=2.5)

    # --- ZONE B (BOTTOM-LEFT): SPLIT PLAN (HALF TOP PLAN | HALF BOTTOM PLAN) ---
    pl_yc = 215.0
    pl_dw = max(48.0, min(92.0, spec["deck_w_mm"] * sc_e * 1.45))
    pl_hw = 0.5 * pl_dw
    pl_xm = 0.5 * (el_x0 + el_x1)

    # Centerline of Bridge & Split Vertical Line
    cad_line(msp, el_x0 - ret_l_p - 12.0, pl_yc, el_x1 + ret_l_p + 12.0, pl_yc, layer="CENTERLINE")
    cad_line(msp, pl_xm, pl_yc - pl_hw - 26.0, pl_xm, pl_yc + pl_hw + 26.0, layer="CENTERLINE")
    cad_dot(msp, pl_xm, pl_yc - pl_hw - 26.0, r=1.8, layer="CONC_OUTLINE")
    cad_text(msp, "<-- HALF TOP PLAN", pl_xm - 5.0, pl_yc - pl_hw - 26.0, h=2.0, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_RIGHT)
    cad_text(msp, "HALF BOTTOM PLAN -->", pl_xm + 5.0, pl_yc - pl_hw - 26.0, h=2.0, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)
    cad_text(msp, "U/S", pl_xm - 24.0, pl_yc + pl_hw + 14.0, h=1.9, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "D/S", pl_xm - 24.0, pl_yc - pl_hw - 14.0, h=1.9, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)

    # LEFT HALF (HALF TOP PLAN: el_x0 .. pl_xm)
    cad_rect(msp, el_x0, pl_yc - pl_hw, pl_xm - el_x0, pl_dw, layer="CONC_OUTLINE")
    if c["crash_barrier"]:
        cb_p = max(2.2, pl_dw * (spec["cb_w_mm"] / spec["deck_w_mm"]))
        cad_line(msp, el_x0, pl_yc + pl_hw - cb_p, pl_xm, pl_yc + pl_hw - cb_p, layer="CONC_OUTLINE")
        cad_line(msp, el_x0, pl_yc - pl_hw + cb_p, pl_xm, pl_yc - pl_hw + cb_p, layer="CONC_OUTLINE")
    if c["footpath"]:
        fp_p = max(5.5, pl_dw * (spec["fp_w_mm"] / spec["deck_w_mm"]))
        cad_line(msp, el_x0, pl_yc + pl_hw - fp_p, pl_xm, pl_yc + pl_hw - fp_p, layer="CONC_HIDDEN")
        cad_line(msp, el_x0, pl_yc - pl_hw + fp_p, pl_xm, pl_yc - pl_hw + fp_p, layer="CONC_HIDDEN")
    # Dashed girder framing lines + cross girders in Half Top Plan
    if c["superstructure"] and spec["n_girders"] >= 2:
        for gx_mm in spec["girder_xs"]:
            gy_p = pl_yc + (gx_mm / (spec["deck_w_mm"] * 0.5)) * pl_hw
            cad_line(msp, el_x0, gy_p - 1.2, pl_xm, gy_p - 1.2, layer="CONC_HIDDEN")
            cad_line(msp, el_x0, gy_p + 1.2, pl_xm, gy_p + 1.2, layer="CONC_HIDDEN")
        if c["cross_girders"]:
            for frac_x in (0.04, 0.25, 0.50, 0.75, 0.96):
                xx_g = el_x0 + frac_x * (pl_xm - el_x0)
                cad_line(msp, xx_g, pl_yc - pl_hw + 3.0, xx_g, pl_yc + pl_hw - 3.0, layer="CONC_HIDDEN")
    if c["drainage_spouts"]:
        for frac_ds in (0.18, 0.42, 0.66, 0.88):
            x_ds = el_x0 + frac_ds * (pl_xm - el_x0)
            cad_rect(msp, x_ds - 1.2, pl_yc + pl_hw - 4.2, 2.4, 2.0, layer="CONC_OUTLINE")
            cad_rect(msp, x_ds - 1.2, pl_yc - pl_hw + 2.2, 2.4, 2.0, layer="CONC_OUTLINE")
    if c["approach_slab"]:
        cad_rect(msp, el_x0 - 18.0, pl_yc - pl_hw + 2.2, 18.0, pl_dw - 4.4, layer="CONC_OUTLINE")
        cad_text(msp, "APPROACH SLAB", el_x0 - 9.0, pl_yc, h=1.45, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER, rot=90.0)
    if c["stone_pitching"]:
        # Quarter-cone outward pitching arcs at A1 both sides
        r_qc = max(24.0, ret_l_p * 0.85)
        for sgn_y in (-1.0, 1.0):
            cy_qc = pl_yc + sgn_y * pl_hw
            pts_arc = [
                (el_x0 - r_qc * math.sin(k_a * math.pi / 24.0), cy_qc + sgn_y * r_qc * math.cos(k_a * math.pi / 24.0))
                for k_a in range(13)
            ]
            cad_pl(msp, pts_arc, layer="CONC_OUTLINE")
            for k_ray in (2, 4, 6, 8, 10):
                cad_line(msp, el_x0, cy_qc, pts_arc[k_ray][0], pts_arc[k_ray][1], layer="CONC_HIDDEN")

    # RIGHT HALF (HALF BOTTOM PLAN: pl_xm .. el_x1 — Foundation Plan, Pile Grid / Raft, Pier Footings, Return Walls!)
    cad_rect(msp, pl_xm, pl_yc - pl_hw, el_x1 - pl_xm, pl_dw, layer="CONC_HIDDEN")
    if c["foundation"]:
        if spec["is_pile"]:
            pc_w_p = pl_dw + 10.0
            pc_l_p = max(24.0, ret_l_p * 0.85)
            x_pc0 = el_x1 - 0.5 * pc_l_p
            cad_rect(msp, x_pc0, pl_yc - 0.5 * pc_w_p, pc_l_p, pc_w_p, layer="CONC_OUTLINE")
            p_r = max(2.0, min(3.4, 0.5 * spec["pile_dia_mm"] * sc_e * 1.4))
            for ix in (0.18, 0.50, 0.82):
                for iy in (0.14, 0.38, 0.62, 0.86):
                    cad_circle(msp, x_pc0 + ix * pc_l_p, pl_yc - 0.5 * pc_w_p + iy * pc_w_p, r=p_r, layer="CONC_OUTLINE")
        else:
            cad_rect(msp, el_x1 - toe_l_p - 0.5 * ab_w_p, pl_yc - pl_hw, toe_l_p + ab_w_p + ret_l_p, pl_dw, layer="CONC_OUTLINE")
        cad_rect(msp, el_x1 - 0.5 * ab_w_p, pl_yc - pl_hw, ab_w_p, pl_dw, layer="CONC_OUTLINE")
        if c["return_walls"]:
            for sgn_y in (-1.0, 1.0):
                ry0 = pl_yc + sgn_y * (pl_hw - 3.2) if sgn_y > 0 else pl_yc - pl_hw
                cad_rect(msp, el_x1 + 0.5 * ab_w_p, ry0, ret_l_p, 3.2, layer="CONC_OUTLINE")
    # Intermediate Pier in Right Half Bottom Plan (if multi-span)
    if n_sp > 1:
        for p_i in range(1, n_sp):
            px_p = axes_x[p_i]
            if px_p >= pl_xm + 4.0:
                cad_rect(msp, px_p - 9.0, pl_yc - pl_hw - 4.0, 18.0, pl_dw + 8.0, layer="CONC_OUTLINE")
                cad_rect(msp, px_p - 3.0, pl_yc - pl_hw + 2.0, 6.0, pl_dw - 4.0, layer="CONC_OUTLINE")

    # Section 1-1 Cut Markers + Deck Width Dimension (cad_dim_v: y1, y2, x_line, x_from)
    cad_cut_marker(msp, "1", pl_xm + 24.0, pl_yc + pl_hw + 14.0, pl_yc - pl_hw - 14.0, direction=-1)
    cad_dim_v(msp, pl_yc - pl_hw, pl_yc + pl_hw, el_x0 - (30.0 if c["approach_slab"] else 16.0), el_x0 - (18.0 if c["approach_slab"] else 0.0), f"{int(spec['deck_w_mm'])} DECK W", h=1.65)
    cad_dim_h(msp, el_x0, el_x1, pl_yc + pl_hw + 18.0, pl_yc + pl_hw, f"{int(round(L_tot))} OVERALL BRIDGE LENGTH", h=1.7)
    cad_title_underlined(msp, "PLAN (HALF TOP PLAN / HALF BOTTOM PLAN)", f"(SCALE 1:{int(round(1.0 / sc_e))})", pl_xm, pl_yc - pl_hw - 38.0, h=2.5)

    # --- ZONE C (RIGHT PANEL): LEGEND + SALIENT DATA + GIRDER CROSS SECTIONS ---
    rx0 = 625.0
    if c["girder_inset_and_legend"]:
        # Framed LEGEND Box (Top-Right)
        leg_rows = [
            ("F.R.L.", "FINISHED ROAD LEVEL"),
            ("H.F.L.", "HIGH FLOOD LEVEL"),
            ("L.W.L.", "LOW WATER LEVEL"),
            ("G.L./LBL", "GROUND / LOWEST BED LEVEL"),
            ("M.S.L.", "MAXIMUM SCOUR LEVEL"),
            ("FDN.", "FOUNDING LEVEL"),
            ("EXP.", "EXPANSION JOINT"),
            ("BRG.", "BEARING"),
            ("C/C", "CENTER TO CENTER"),
            ("TYP.", "TYPICAL"),
            ("U/S, D/S", "UPSTREAM / DOWNSTREAM"),
        ]
        leg_h = 10.0 + len(leg_rows) * 6.0 + 4.0
        leg_y1 = 564.0
        leg_y0 = leg_y1 - leg_h
        cad_rect(msp, rx0, leg_y0, 178.0, leg_h, layer="TABLE_GRID")
        cad_text(msp, "LEGEND:-", rx0 + 6.0, leg_y1 - 5.5, h=2.3, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)
        cad_line(msp, rx0, leg_y1 - 10.0, rx0 + 178.0, leg_y1 - 10.0, layer="TABLE_GRID")
        for idx_l, (lk, lv) in enumerate(leg_rows):
            yl = leg_y1 - 14.5 - idx_l * 6.0
            cad_text(msp, lk, rx0 + 6.0, yl, h=1.55, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)
            cad_text(msp, f":  {lv}", rx0 + 38.0, yl, h=1.50, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)

        # Salient Features Box (Middle-Right)
        fam_clean = spec["family_label"].replace(" BRIDGE", "").replace("PRECAST POST-TENSIONED ", "PSC ").replace(" & COMPOSITE DECK", "")
        sal_rows = [
            ("BRIDGE TYPE", fam_clean[:34]),
            ("SPAN ARRANGEMENT", f"{n_sp} x {spec['span_m']:g}m = {spec['L_tot_m']:g}m"),
            ("DECK / CARRIAGEWAY", f"{int(spec['deck_w_mm'])}mm / {int(spec['cw_w_mm'])}mm"),
            ("SUPERSTRUCTURE DEPTH", f"{int(spec['D_tot_mm'])}mm (SLAB {int(spec['deck_t_mm'])}mm)"),
            ("FOUNDATION", f"PILES {int(spec['pile_dia_mm'])} DIA" if spec["is_pile"] else "OPEN / RAFT FOOTING"),
            ("SEISMIC / LIVE LOAD", f"ZONE-{spec['zone']} | IRC CLASS A, 70R, SV"),
            ("ACTIVE GAD ITEMS", f"{len(active_tags)} / {len(c)} COMPONENTS ON"),
        ]
        sal_y1 = leg_y0 - 14.0
        sal_h = 10.0 + len(sal_rows) * 7.0 + 4.0
        sal_y0 = sal_y1 - sal_h
        cad_rect(msp, rx0, sal_y0, 178.0, sal_h, layer="TABLE_GRID")
        cad_text(msp, "SALIENT BRIDGE DATA", rx0 + 89.0, sal_y1 - 5.0, h=2.1, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cad_line(msp, rx0, sal_y1 - 10.0, rx0 + 178.0, sal_y1 - 10.0, layer="TABLE_GRID")
        for idx_s, (sk, sv) in enumerate(sal_rows):
            ys = sal_y1 - 14.5 - idx_s * 7.0
            cad_text(msp, sk, rx0 + 4.5, ys, h=1.42, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)
            cad_text(msp, f": {sv}", rx0 + 64.0, ys, h=1.42, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)

        # Girder Cross-Sections AT SUPPORT & AT MID SPAN (Bottom-Right, well above Titleblock Y=68!)
        if c["superstructure"] and spec["bridge_type"] not in ("slab", "boxb"):
            sc_g = min(72.0 / max(1000.0, spec["D_girder_mm"]), 34.0 / max(500.0, max(spec["bf_top_mm"], spec["bw_bot_mm"])))
            y_gb = 140.0
            _draw_girder_mini_section(msp, rx0 + 42.0, y_gb, spec, is_support=True, sc=sc_g)
            _draw_girder_mini_section(msp, rx0 + 132.0, y_gb, spec, is_support=False, sc=sc_g)
            cad_text(msp, "AT SUPPORT", rx0 + 42.0, y_gb - 14.5, h=1.75, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
            cad_text(msp, "AT MID SPAN", rx0 + 132.0, y_gb - 14.5, h=1.75, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
            cad_title_underlined(msp, "CROSS SECTION OF MAIN GIRDER", f"(SCALE 1:{int(round(1.0 / sc_g))})", rx0 + 89.0, y_gb - 25.0, h=2.1)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    stats = _audit_sheet_stats(doc, out_path)
    return {"sheet_id": "GAD_SH01_Elevation_Plan_and_Girder_Sections", "dxf": str(out_path), **stats}


# =============================================================================
# SHEET 2: STANDARD GAD SH-02 — SECTION 1-1, DETAIL-'A', TOE WALL / SCOUR TABLE & IRC NOTES
# =============================================================================
def generate_standard_gad_sh02(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    c = spec["components"]
    draw_a1_border_and_titleblock(
        msp,
        title=f"GENERAL ARRANGEMENT DRAWING (SH-2) — SECTION 1-1, DETAIL-'A' & NOTES",
        subtitle=f"{spec['n_spans']}x{spec['span_m']:g}m {spec['family_label']} | W={int(spec['deck_w_mm'])}mm | {spec['brg_label']}",
        dwg_no=f"{spec['dwg_prefix']}/GAD-SH-02",
        scale_txt="1:75 / 1:50",
        sheet_meta=f"M{spec['fck_g']}/M{spec['fck_d']}/M{spec['fck_s']} | Fe{spec['fy']}D | ZONE-{spec['zone']} | {spec['client_name']}",
        project_title=spec["project_title"],
    )

    # --- VIEW 1 (TOP-LEFT): SECTION 1-1 (TRANSVERSE CROSS-SECTION AT SUPPORT / ABUTMENT) ---
    sc_x = min(220.0 / max(6000.0, spec["deck_w_mm"]), 155.0 / max(5000.0, (spec["frl"] - spec["fdn_rl"] + 1.5) * 1000.0))
    cx = 195.0
    hw_p = 0.5 * spec["deck_w_mm"] * sc_x
    y_frl = 528.0
    cam_p = (spec["camber_pct"] / 100.0) * hw_p
    dt_p = max(3.5, spec["deck_t_mm"] * sc_x)
    dg_p = max(16.0, spec["D_girder_mm"] * sc_x) if spec["bridge_type"] not in ("slab", "boxb") else max(12.0, spec["D_tot_mm"] * sc_x)
    y_dk_edge = y_frl - cam_p
    y_g_bot = y_dk_edge - dt_p - (dg_p if spec["bridge_type"] not in ("slab", "boxb") else 0.0)
    y_cap_top = y_g_bot - (5.5 if c["bearings"] else 0.0)
    y_ftg_top = y_cap_top - 48.0
    y_fdn = y_ftg_top - 22.0

    # Deck Slab with 2.5% Crossfall Camber
    cad_line(msp, cx, y_fdn - 10.0, cx, y_frl + 24.0, layer="CENTERLINE")
    cad_text(msp, "CL OF STRUCTURE", cx, y_frl + 26.0, h=1.65, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_CENTER)
    if c["superstructure"]:
        cad_pl(msp, [
            (cx - hw_p, y_dk_edge - dt_p), (cx - hw_p, y_dk_edge), (cx, y_frl),
            (cx + hw_p, y_dk_edge), (cx + hw_p, y_dk_edge - dt_p), (cx, y_frl - dt_p),
        ], layer="CONC_OUTLINE", close=True)
        cad_text(msp, f"SLOPE {spec['camber_pct']:g}%", cx - 0.42 * hw_p, y_frl + 2.5, h=1.45, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_CENTER)
        cad_text(msp, f"SLOPE {spec['camber_pct']:g}%", cx + 0.42 * hw_p, y_frl + 2.5, h=1.45, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_CENTER)

        # Crash Barriers & Footpaths
        if c["crash_barrier"]:
            cb_p = max(5.5, spec["cb_w_mm"] * sc_x)
            cb_h = max(11.0, 950.0 * sc_x)
            for sgn in (-1.0, 1.0):
                xo = cx + sgn * hw_p
                s = -sgn
                cad_pl(msp, [
                    (xo, y_dk_edge), (xo + s * cb_p, y_dk_edge),
                    (xo + s * cb_p, y_dk_edge + cb_h * 0.12),
                    (xo + s * cb_p * 0.52, y_dk_edge + cb_h * 0.36),
                    (xo + s * cb_p * 0.38, y_dk_edge + cb_h), (xo, y_dk_edge + cb_h),
                ], layer="CONC_OUTLINE", close=True)
        if c["footpath"]:
            fp_p = max(14.0, spec["fp_w_mm"] * sc_x)
            cb_p = max(5.5, spec["cb_w_mm"] * sc_x) if c["crash_barrier"] else 0.0
            for sgn in (-1.0, 1.0):
                x0_f = cx + sgn * (hw_p - cb_p)
                x1_f = cx + sgn * (hw_p - cb_p - fp_p)
                cad_rect(msp, min(x0_f, x1_f), y_dk_edge, abs(x1_f - x0_f), 3.6, layer="CONC_OUTLINE")
                # 3 utility ducts inside footpath
                for k_u in (0.25, 0.50, 0.75):
                    cad_circle(msp, min(x0_f, x1_f) + k_u * abs(x1_f - x0_f), y_dk_edge + 1.8, r=1.0, layer="CONC_HIDDEN")

        # Main Girders & Bearings / Pedestals
        if spec["n_girders"] >= 2:
            for gx_mm in spec["girder_xs"]:
                gx = cx + gx_mm * sc_x
                _draw_girder_mini_section_plain(msp, gx, y_g_bot, dg_p, spec, sc_x)
                if c["bearings"]:
                    cad_rect(msp, gx - 5.2, y_cap_top, 10.4, 2.8, layer="CONC_OUTLINE")
                    cad_rect(msp, gx - 4.0, y_cap_top + 2.8, 8.0, 2.6, layer="REBAR_MAIN")
            if c["seismic_stoppers"]:
                for g_i in range(len(spec["girder_xs"]) - 1):
                    xm_st = cx + 0.5 * (spec["girder_xs"][g_i] + spec["girder_xs"][g_i + 1]) * sc_x
                    cad_rect(msp, xm_st - 4.5, y_cap_top, 9.0, 9.5, layer="CONC_OUTLINE")
                    cad_hatch_polygon(msp, [(xm_st - 4.5, y_cap_top), (xm_st + 4.5, y_cap_top), (xm_st + 4.5, y_cap_top + 9.5), (xm_st - 4.5, y_cap_top + 9.5)], pattern="ANSI31", scale=2.2, layer="CONC_HATCH")
                # Outer transverse stoppers
                for sgn in (-1.0, 1.0):
                    x_ts = cx + sgn * (hw_p - 6.0)
                    cad_rect(msp, x_ts - 4.0, y_cap_top, 8.0, 7.5, layer="CONC_OUTLINE")

    # Substructure Wall Abutment + Staggered Weep Holes + Foundation
    cad_rect(msp, cx - hw_p, y_ftg_top, 2.0 * hw_p, y_cap_top - y_ftg_top, layer="CONC_OUTLINE")
    cad_line(msp, cx - hw_p, y_cap_top - 7.5, cx + hw_p, y_cap_top - 7.5, layer="CONC_OUTLINE")
    if c["filter_media"]:
        for r_w, y_w in enumerate((y_ftg_top + 14.0, y_ftg_top + 27.0)):
            n_w = 6
            for iw in range(n_w):
                xw = (cx - hw_p + 18.0) + iw * (2.0 * hw_p - 36.0) / max(1, n_w - 1) + (6.0 if r_w == 1 else 0.0)
                if abs(xw - cx) < hw_p - 8.0:
                    cad_circle(msp, xw, y_w, r=1.1, layer="CONC_OUTLINE")
    if c["foundation"]:
        if spec["is_pile"]:
            cad_rect(msp, cx - hw_p - 8.0, y_fdn, 2.0 * hw_p + 16.0, y_ftg_top - y_fdn, layer="CONC_OUTLINE")
            for p_f in (-0.78, -0.26, 0.26, 0.78):
                px_s = cx + p_f * hw_p
                cad_rect(msp, px_s - 5.5, y_fdn - 20.0, 11.0, 20.0, layer="CONC_OUTLINE")
        else:
            cad_rect(msp, cx - hw_p, y_fdn, 2.0 * hw_p, y_ftg_top - y_fdn, layer="CONC_OUTLINE")
            cad_rect(msp, cx - hw_p - 2.0, y_fdn - 2.2, 2.0 * hw_p + 4.0, 2.2, layer="CONC_HIDDEN")

    # Overall Width Dimensions & Right RL Markers
    cad_dim_h(msp, cx - hw_p, cx + hw_p, y_frl + 18.0, y_dk_edge + 12.0, f"{int(spec['deck_w_mm'])} OVERALL DECK WIDTH", h=1.7)
    cad_dim_h(msp, cx - 0.5 * spec["cw_w_mm"] * sc_x, cx + 0.5 * spec["cw_w_mm"] * sc_x, y_frl + 10.5, y_frl, f"{int(spec['cw_w_mm'])} CARRIAGEWAY", h=1.55)
    if c["hydraulic_levels"]:
        _draw_rl_marker(msp, cx + hw_p + 18.0, y_frl, f"F.R.L.={spec['frl']:.3f}m")
        _draw_rl_marker(msp, cx + hw_p + 18.0, y_cap_top, f"CAP TOP={spec['cap_top_rl']:.3f}m")
        _draw_rl_marker(msp, cx + hw_p + 18.0, y_ftg_top + 18.0, f"G.L.={spec['gl']:.3f}m")
        _draw_rl_marker(msp, cx + hw_p + 18.0, y_fdn, f"FDN.={spec['fdn_rl']:.3f}m")
    cad_title_underlined(msp, "SECTION 1-1 (TRANSVERSE CROSS SECTION)", f"(SCALE 1:{int(round(1.0 / sc_x))})", cx, y_fdn - (30.0 if spec["is_pile"] else 16.0), h=2.4)

    # --- VIEW 2 (BOTTOM-LEFT): DETAIL-'A' (BEARING SEAT, DIRT WALL, APPROACH SLAB, EXP. JOINT & FILTER MEDIA) ---
    dx0, dy0 = 85.0, 125.0
    cad_rect(msp, dx0 + 38.0, dy0, 26.0, 52.0, layer="CONC_OUTLINE")  # Abutment stem
    cad_rect(msp, dx0 + 28.0, dy0 + 52.0, 42.0, 14.0, layer="CONC_OUTLINE")  # Abutment cap
    cad_rect(msp, dx0 + 28.0, dy0 + 66.0, 9.0, 52.0, layer="CONC_OUTLINE")  # Dirt wall
    if c["approach_slab"]:
        # Approach bracket + 300mm Approach Slab + 150mm PCC
        cad_pl(msp, [(dx0 + 28.0, dy0 + 111.0), (dx0 + 21.0, dy0 + 111.0), (dx0 + 21.0, dy0 + 104.0), (dx0 + 28.0, dy0 + 98.0)], layer="CONC_OUTLINE", close=True)
        cad_rect(msp, dx0 - 20.0, dy0 + 111.0, 48.0, 7.0, layer="CONC_OUTLINE")
        cad_rect(msp, dx0 - 20.0, dy0 + 107.5, 41.0, 3.5, layer="CONC_HIDDEN")
        cad_leader_arrow(msp, dx0 + 2.0, dy0 + 114.5, dx0 - 12.0, dy0 + 128.0, dx0 - 22.0, ["300 THK. APPROACH SLAB", "+ 150 THK. M15 PCC"], h=1.4)
    if c["filter_media"]:
        cad_hatch_polygon(msp, [(dx0 + 14.0, dy0), (dx0 + 28.0, dy0), (dx0 + 28.0, dy0 + 107.0), (dx0 + 14.0, dy0 + 107.0)], pattern="ANSI31", scale=2.5, layer="CONC_HATCH")
        cad_leader_arrow(msp, dx0 + 21.0, dy0 + 38.0, dx0 - 4.0, dy0 + 38.0, dx0 - 12.0, ["600mm THK.", "FILTER MEDIA"], h=1.4)
    if c["bearings"]:
        cad_rect(msp, dx0 + 46.0, dy0 + 66.0, 16.0, 5.5, layer="CONC_OUTLINE")  # Pedestal
        cad_rect(msp, dx0 + 48.5, dy0 + 71.5, 11.0, 4.5, layer="REBAR_MAIN")  # Bearing
        brg_parts = spec["brg_label"].split("(")
        brg_l1 = brg_parts[0].strip()
        brg_l2 = ("(" + brg_parts[1].strip()) if len(brg_parts) > 1 else "ON M40 PEDESTAL"
        cad_leader_arrow(msp, dx0 + 54.0, dy0 + 73.5, dx0 + 76.0, dy0 + 58.0, dx0 + 82.0, [brg_l1, f"{brg_l2} ON M40 PED."], h=1.35)
    if c["superstructure"]:
        # Girder end + Deck + Wearing coat + Expansion Joint
        cad_rect(msp, dx0 + 39.5, dy0 + 76.0, 72.0, 34.0, layer="CONC_OUTLINE")
        cad_rect(msp, dx0 + 39.5, dy0 + 110.0, 72.0, 6.0, layer="CONC_OUTLINE")
        cad_rect(msp, dx0 + 39.5, dy0 + 116.0, 72.0, 2.0, layer="CONC_HIDDEN")
        cad_leader_arrow(msp, dx0 + 38.2, dy0 + 117.0, dx0 + 55.0, dy0 + 130.0, dx0 + 62.0, [f"{int(spec['exp_gap_mm'])}mm STRIP-SEAL EXP. JOINT", f"{int(spec['wc_t_mm'])}mm WEARING COAT"], h=1.4)
    cad_title_underlined(msp, "DETAIL - 'A' (BEARING SEAT & DIRT WALL)", "(SCALE 1:50)", dx0 + 45.0, dy0 - 15.0, h=2.2)

    # --- VIEW 3 (BOTTOM-CENTER): HYDRAULIC SCOUR TABLE (IRC:SP:13) & TOE WALL DETAIL ---
    tx0 = 268.0
    if c["hydraulic_levels"]:
        hyd_rows = [
            ("HIGH FLOOD LEVEL (H.F.L.)", f"{spec['hfl']:.3f} m"),
            ("DESIGN DISCHARGE (Q)", f"{spec['Q_des']:.2f} cumec"),
            ("FOUNDATION DISCHARGE (1.3Q)", f"{spec['Q_fdn']:.2f} cumec"),
            ("EFFECTIVE LINEAR WATERWAY", f"{spec['L_eff_w']:.2f} m"),
            ("DISCHARGE INTENSITY (q)", f"{spec['q_int']:.3f} cumec/m"),
            ("SILT FACTOR (Ksf = 1.76*sqrt(d50))", f"{spec['Ksf']:.3f} (d50={spec['d50_mm']}mm)"),
            ("MEAN SCOUR DEPTH (dsm)", f"{spec['dsm']:.3f} m"),
            ("MAX SCOUR PIER / ABUTMENT", f"{spec['scour_pier']:.2f}m / {spec['scour_abut']:.2f}m"),
            ("MAX SCOUR LEVEL (M.S.L.)", f"{spec['msl']:.3f} m"),
        ]
        ty1 = 248.0
        cad_rect(msp, tx0, ty1 - 9.0, 195.0, 9.0, layer="TABLE_GRID")
        cad_text(msp, "HYDRAULIC & SCOUR DEPTH CALCULATION (IRC:SP:13)", tx0 + 97.5, ty1 - 4.5, h=1.85, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        yy = ty1 - 9.0
        for hk, hv in hyd_rows:
            cad_rect(msp, tx0, yy - 8.5, 195.0, 8.5, layer="TABLE_GRID")
            cad_line(msp, tx0 + 122.0, yy, tx0 + 122.0, yy - 8.5, layer="TABLE_GRID")
            cad_text(msp, hk, tx0 + 3.5, yy - 4.25, h=1.42, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)
            cad_text(msp, hv, tx0 + 125.5, yy - 4.25, h=1.48, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)
            yy -= 8.5
    if c["stone_pitching"]:
        # Typical C/S of Toe Wall (Stone Pitching) right below or beside
        tw_x0, tw_y0 = tx0 + 20.0, 108.0
        cad_rect(msp, tw_x0, tw_y0, 26.0, 18.0, layer="CONC_OUTLINE")
        cad_rect(msp, tw_x0 - 3.0, tw_y0 - 3.0, 32.0, 3.0, layer="CONC_HIDDEN")
        cad_pl(msp, [(tw_x0 + 26.0, tw_y0 + 18.0), (tw_x0 + 78.0, tw_y0 + 48.0), (tw_x0 + 82.0, tw_y0 + 42.0), (tw_x0 + 30.0, tw_y0 + 12.0)], layer="CONC_OUTLINE", close=True)
        cad_text(msp, "300 STONE PITCHING + 150 FILTER (1:1.5)", tw_x0 + 52.0, tw_y0 + 50.0, h=1.35, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_CENTER)
        cad_title_underlined(msp, "TYPICAL C/S OF TOE WALL (STONE PITCHING)", "(SCALE 1:50)", tw_x0 + 50.0, tw_y0 - 11.0, h=1.95)

    # --- VIEW 4 (RIGHT HALF): COMPLETE VARIABLE-DRIVEN GENERAL NOTES ---
    nx0 = 485.0
    ny_top = 556.0
    cad_rect(msp, nx0 - 4.0, 90.0, 324.0, ny_top - 84.0, layer="TABLE_GRID")
    cad_text(msp, "GENERAL NOTES:-", nx0 + 2.0, ny_top - 2.0, h=2.6, layer="TEXT_TITLE", align=TextEntityAlignment.TOP_LEFT)
    cad_line(msp, nx0 - 4.0, ny_top - 10.0, nx0 + 320.0, ny_top - 10.0, layer="TABLE_GRID")
    yn = ny_top - 16.0
    max_chars = 88
    for nt in spec["notes"]:
        # Clean word wrap inside right notes box (0 OOB!)
        words = nt.split()
        cur = ""
        lines_w = []
        for w in words:
            if len(cur) + len(w) + 1 <= max_chars:
                cur = f"{cur} {w}".strip()
            else:
                lines_w.append(cur)
                cur = "    " + w
        if cur:
            lines_w.append(cur)
        for lw in lines_w:
            if yn < 98.0:
                break
            cad_text(msp, lw, nx0 + 2.0, yn, h=1.52, layer="TEXT_NOTE", align=TextEntityAlignment.TOP_LEFT)
            yn -= 4.8
        yn -= 2.2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    stats = _audit_sheet_stats(doc, out_path)
    return {"sheet_id": "GAD_SH02_Section_Details_Hydraulics_and_Notes", "dxf": str(out_path), **stats}


def _draw_girder_mini_section_plain(msp, cx: float, y_bot: float, dg_p: float, spec: dict[str, Any], sc: float):
    """Draw a clean girder profile inside Section 1-1 without individual inset dimensions."""
    bt = spec["bridge_type"]
    bft = max(5.5, spec["bf_top_mm"] * sc)
    bfb = max(5.5, spec["bw_bot_mm"] * sc)
    bw = max(2.0, spec["bw_mm"] * sc)
    if bt in ("splate", "sbox"):
        tf = max(1.4, 28.0 * sc)
        tw = max(1.2, 20.0 * sc)
        pts = [
            (cx - bfb / 2, y_bot), (cx + bfb / 2, y_bot), (cx + bfb / 2, y_bot + tf),
            (cx + tw / 2, y_bot + tf), (cx + tw / 2, y_bot + dg_p - tf),
            (cx + bft / 2, y_bot + dg_p - tf), (cx + bft / 2, y_bot + dg_p),
            (cx - bft / 2, y_bot + dg_p), (cx - bft / 2, y_bot + dg_p - tf),
            (cx - tw / 2, y_bot + dg_p - tf), (cx - tw / 2, y_bot + tf), (cx - bfb / 2, y_bot + tf),
        ]
    else:
        tbe = max(2.8, 250.0 * sc)
        tfe = max(2.0, 150.0 * sc)
        pts = [
            (cx - bfb / 2, y_bot), (cx + bfb / 2, y_bot), (cx + bfb / 2, y_bot + tbe),
            (cx + bw / 2, y_bot + tbe + 2.2), (cx + bw / 2, y_bot + dg_p - tfe - 2.0),
            (cx + bft / 2, y_bot + dg_p - tfe), (cx + bft / 2, y_bot + dg_p),
            (cx - bft / 2, y_bot + dg_p), (cx - bft / 2, y_bot + dg_p - tfe),
            (cx - bw / 2, y_bot + dg_p - tfe - 2.0), (cx - bw / 2, y_bot + tbe + 2.2),
            (cx - bfb / 2, y_bot + tbe),
        ]
    cad_pl(msp, pts, layer="CONC_OUTLINE", close=True)


def build_complete_standard_gad_pack(
    out_dir: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    gad_components: dict[str, Any] | None = None,
    meta: dict[str, Any] | None = None,
    custom_notes: list[str] | None = None,
    render_previews: bool = True,
) -> dict[str, Any]:
    """Generate BOTH Standard Parametric GAD Sheets (.dxf + White A1 .pdf + Preview .png) with 0 audit defects."""
    from app.rebar_section_slicer_dxf import _render_dxf_directly_to_png_and_pdf

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = build_standard_gad_spec(app_P=app_P, app_res=app_res, gad_components=gad_components, meta=meta, custom_notes=custom_notes)

    sh1_dxf = out_dir / "GAD_SH01_Elevation_Plan_and_Girder_Sections.dxf"
    sh2_dxf = out_dir / "GAD_SH02_Section_Details_Hydraulics_and_Notes.dxf"
    r1 = generate_standard_gad_sh01(spec, sh1_dxf)
    r2 = generate_standard_gad_sh02(spec, sh2_dxf)

    sheets_out: list[dict[str, Any]] = []
    for meta_s, res_s in zip(STANDARD_GAD_SHEETS, (r1, r2)):
        entry = {**meta_s, **res_s}
        if render_previews:
            dxf_p = Path(res_s["dxf"])
            png_p = dxf_p.with_suffix(".png")
            pdf_p = dxf_p.with_suffix(".pdf")
            try:
                _render_dxf_directly_to_png_and_pdf(ezdxf.readfile(str(dxf_p)), png_p, pdf_p, dpi=180)
                entry["png"] = str(png_p)
                entry["pdf"] = str(pdf_p)
            except Exception as exc:
                entry["render_error"] = str(exc)
        sheets_out.append(entry)

    return {
        "ok": True,
        "bridge_type": spec["bridge_type"],
        "family_label": spec["family_label"],
        "spec": spec,
        "components": spec["components"],
        "component_catalog": copy.deepcopy(GAD_COMPONENT_CATALOG),
        "sheets": sheets_out,
    }
