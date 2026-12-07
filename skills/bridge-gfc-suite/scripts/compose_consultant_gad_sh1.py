# -*- coding: utf-8 -*-
"""100% Parametric Consultant-Standard GAD Sheet-1 AutoLISP Composer (`GAD01` — `K-168`).

Reproduces the exact Indian Highway/Bridge Consultant GAD SH-1 drafting standard
(matching `45 M SPAN PSC GIRDER GAD SH-1.pdf` 1:1 in visual richness & layout) while
driving EVERY single coordinate, girder count, span length, multi-span pier (if present),
deck/carriageway width, stone-pitched quarter-cone fan, sloped raft toe/shaft/heel/depth,
1:50 girder support & mid-span cross-sections, datum triangle level markers, and revision
titleblock strictly from `bridge_3d_handover.json` (`component_registry_mm` + `geometry_3d`)!

Zero hardcoded reference leaks (`KATRA`, `KOTLI`, `REASI`, `1552.568` never appear unless in input).
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import sys
import textwrap
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from lsp_compiler import verify_and_render  # noqa: E402


def _esc(s: Any) -> str:
    return (
        str(s if s is not None else "")
        .replace("\\", "/")
        .replace('"', "'")
        .replace("Ø", "%%c")
        .replace("°", "%%d")
        .replace("±", "%%p")
    )


def _wrap_lines(text: str, width: int, n_lines: int) -> list[str]:
    clean = " ".join(str(text or "").split())
    lines = textwrap.wrap(clean, width=width) if clean else [""]
    if len(lines) > n_lines:
        kept = lines[: n_lines - 1]
        rest = " ".join(lines[n_lines - 1:])
        if len(rest) > width + 4:
            rest = rest[: width + 3].rsplit(" ", 1)[0]
        kept.append(rest)
        lines = kept
    return lines + [""] * (n_lines - len(lines))


def _pick_clean_display_scale(span_total_mm: float, raft_heel_mm: float, deck_w_mm: float) -> tuple[int, float]:
    """Return `(nominal_scale_label, exact_model_to_sheet_factor_sc)`.
    Follows the Consultant A1 layout envelope (`x = 12..575 mm` for total bridge + approaches + cones,
    and `y` height for elevation + plan) while keeping exact associative `DIMLFAC = sc` so EVERY
    `_.DIMLINEAR` displays the exact true millimeter value!
    """
    total_world_x = span_total_mm + 2.0 * max(raft_heel_mm + 6500.0, 15500.0)
    avail_sheet_x = 552.0  # x = 14 .. 566 mm (leaving x = 580..835 for Level Markers, Legend & 1:50 Girder Sections)
    sc_x = total_world_x / avail_sheet_x
    sc_y = max(110.0, (deck_w_mm + 19500.0) / 195.0)
    sc = round(max(115.0, sc_x, sc_y), 3)
    # Pick closest standard label (1:150, 1:200, 1:250, 1:300) for view subtitle
    nom = min((100, 150, 200, 250, 300, 400), key=lambda s: abs(s - sc * 1.45))
    return nom, sc


def compose_consultant_gad_sh1(
    handover_json_path: Path,
    out_dir: Path,
    *,
    filename_stem: str = "CONSULTANT_GAD_SH1_FROM_DUMMY_DATA",
) -> dict[str, Any]:
    ho = json.loads(handover_json_path.read_text(encoding="utf-8"))
    pm = ho.get("project_meta") or {}
    gm = ho.get("geometry_3d") or {}
    reg = ho.get("component_registry_mm") or {}

    gd = (reg.get("superstructure_girder") or {}).get("dimensions_mm") or {}
    dk = (reg.get("deck_slab") or {}).get("dimensions_mm") or {}
    ab = (reg.get("abutment") or {}).get("dimensions_mm") or {}
    rf = (reg.get("abutment_foundation") or {}).get("dimensions_mm") or {}
    pr_info = reg.get("pier_shaft") or {}
    pc_info = reg.get("pier_cap") or {}
    pf_info = reg.get("pier_foundation") or {}

    # --- Extract 100% Dynamic Engineering Dimensions (mm) from Dummy Data ---
    n_spans = max(1, int(gm.get("n_spans") or 1))
    span_exp_mm = float(gm.get("span_exp_m") or 45.0) * 1000.0
    total_exp_mm = n_spans * span_exp_mm
    end_to_exp_mm = float(gd.get("end_to_exp_mm") or round(max(500.0, 0.5 * (span_exp_mm - float(gm.get("span_c2c_brg_m") or (span_exp_mm / 1000.0 - 1.5)) * 1000.0))))
    span_brg_mm = span_exp_mm - 2.0 * end_to_exp_mm
    exp_gap_mm = int(round(float(gd.get("exp_joint_gap_mm") or 40.0)))

    deck_w_mm = float(dk.get("deck_width_mm") or float(gm.get("deck_width_m") or 8.4) * 1000.0)
    cway_w_mm = float(dk.get("carriageway_width_mm") or float(gm.get("carriageway_width_m") or (deck_w_mm / 1000.0 - 0.9)) * 1000.0)
    cb_w_mm = round(0.5 * max(600.0, deck_w_mm - cway_w_mm))
    slab_thk_mm = float(dk.get("slab_thk_mm") or float(gm.get("deck_slab_thk_m") or 0.22) * 1000.0)
    wc_thk_mm = float(dk.get("wearing_coat_mm") or 65.0)

    n_girders = max(2, int(gd.get("n_girders") or gm.get("n_girders") or 3))
    g_sp_mm = float(gd.get("girder_spacing_mm") or float(gm.get("girder_spacing_m") or 3.0) * 1000.0)
    tot_sup_d_mm = float(gd.get("total_depth_mm") or float(gm.get("total_super_depth_m") or 3.02) * 1000.0)
    g_depth_mm = float(gd.get("girder_only_depth_mm") or (tot_sup_d_mm - slab_thk_mm))
    tf_w_mm = float(gd.get("top_flange_w_mm") or 1000.0)
    tf_lip_mm = float(gd.get("top_flange_lip_mm") or 150.0)
    tf_ch_mm = float(gd.get("top_flange_chamfer_mm") or 100.0)
    bf_w_mm = float(gd.get("bottom_bulb_w_mm") or 900.0)
    bf_lip_mm = float(gd.get("bottom_bulb_lip_mm") or 250.0)
    bf_ch_mm = float(gd.get("bottom_bulb_chamfer_mm") or 200.0)
    web_mm = float(gd.get("web_thk_mm") or 300.0)
    eb_len_mm = float(gd.get("end_block_len_mm") or 2300.0)
    eb_taper_mm = float(gd.get("end_block_taper_mm") or 1500.0)
    spout_sp_mm = float(dk.get("spout_spacing_mm") or 5000.0)
    appr_len_mm = float(dk.get("approach_slab_len_mm") or 3500.0)
    ret_wall_top_mm = float(ab.get("return_wall_top_t_mm") or 300.0)
    ret_wall_bot_mm = float(ab.get("return_wall_bot_t_mm") or 850.0)

    ab_thk_mm = float(ab.get("shaft_thk_mm") or 1000.0)
    cap_w_mm = float(ab.get("cap_width_long_mm") or 2000.0)
    cap_d_mm = float(ab.get("cap_depth_mm") or 600.0)
    cap_front_mm = float(ab.get("cap_front_proj_mm") or 100.0)
    cap_back_mm = max(300.0, cap_w_mm - ab_thk_mm - cap_front_mm)
    ped_brg_mm = float(ab.get("pedestal_conc_h_mm") or 210.0) + float(ab.get("bearing_h_mm") or 140.0)

    raft_len_mm = float(rf.get("raft_length_long_mm") or 12500.0)
    toe_mm = float(rf.get("toe_length_mm") or 2500.0)
    heel_mm = max(2000.0, raft_len_mm - toe_mm - ab_thk_mm)
    ft_max_d_mm = float(rf.get("depth_under_stem_mm") or 2000.0)
    ft_edge_d_mm = float(rf.get("depth_at_edge_mm") or 1000.0)
    pcc_mm = float(rf.get("pcc_thk_mm") or 100.0)

    # Levels (m)
    lv = gm.get("hydraulics_and_levels") or gm.get("levels_m") or {}
    frl_m = float(lv.get("frl_m") or 107.750)
    gl_m = float(lv.get("gl_m") or (frl_m - 5.765))
    fdn_m = float(lv.get("founding_rl_m") or lv.get("fdn_bot_m") or (gl_m - 4.000))
    cap_top_m = float(lv.get("cap_top_m") or round(frl_m - (g_depth_mm + slab_thk_mm + wc_thk_mm + ped_brg_mm) / 1000.0, 3))
    hfl_m = lv.get("hfl_m")

    nom_sc, sc = _pick_clean_display_scale(total_exp_mm, heel_mm, deck_w_mm)
    sc_cs = round(max(28.0, g_depth_mm / 82.5, max(tf_w_mm, bf_w_mm) / 31.0), 3)

    # Compute exact sheet coordinates for Elevation & Plan
    xmid = 292.0
    xA1_exp = xmid - 0.5 * total_exp_mm / sc
    xA2_exp = xmid + 0.5 * total_exp_mm / sc
    xA1_brg = xA1_exp + end_to_exp_mm / sc
    xA2_brg = xA2_exp - end_to_exp_mm / sc

    y_fdn = 433.5
    y_pcc = y_fdn - pcc_mm / sc
    y_ft1 = y_fdn + ft_edge_d_mm / sc
    y_ft2 = y_fdn + ft_max_d_mm / sc
    z_gl_above_fdn_mm = max(ft_max_d_mm + 400.0, (gl_m - fdn_m) * 1000.0)
    z_cap_above_fdn_mm = max(z_gl_above_fdn_mm + 1400.0, (cap_top_m - fdn_m) * 1000.0)
    y_gl = y_fdn + z_gl_above_fdn_mm / sc
    y_cap = y_fdn + z_cap_above_fdn_mm / sc
    y_cap_b = y_cap - cap_d_mm / sc
    y_gir_b = y_cap + ped_brg_mm / sc
    y_gir_t = y_gir_b + g_depth_mm / sc
    y_deck_t = y_gir_t + slab_thk_mm / sc
    y_frl = y_deck_t + wc_thk_mm / sc
    y_cb_t = y_frl + 1000.0 / sc

    # Left A1 & Right A2 Abutment + Sloped Raft X-coordinates
    half_ab = 0.5 * ab_thk_mm / sc
    xA1_shL, xA1_shR = xA1_brg - half_ab, xA1_brg + half_ab
    xA1_hl, xA1_toe = xA1_shL - heel_mm / sc, xA1_shR + toe_mm / sc
    xA1_capL, xA1_capR = xA1_shL - cap_back_mm / sc, xA1_shR + cap_front_mm / sc
    xA1_dwR = xA1_exp - (0.5 * exp_gap_mm) / sc

    xA2_shL, xA2_shR = xA2_brg - half_ab, xA2_brg + half_ab
    xA2_toe, xA2_hl = xA2_shL - toe_mm / sc, xA2_shR + heel_mm / sc
    xA2_capL, xA2_capR = xA2_shL - cap_front_mm / sc, xA2_shR + cap_back_mm / sc
    xA2_dwL = xA2_exp + (0.5 * exp_gap_mm) / sc

    x_left_brk = max(11.5, xA1_hl - 38.0)
    x_right_brk = min(572.0, xA2_hl + 38.0)

    # Plan Y coordinates
    yc = 222.5
    hw_deck = 0.5 * deck_w_mm / sc
    hw_cway = 0.5 * cway_w_mm / sc
    yD_bot, yD_top = yc - hw_deck, yc + hw_deck
    yC_bot, yC_top = yc - hw_cway, yc + hw_cway
    g_ys_sheet = [yc + ((-0.5 * (n_girders - 1) + i) * g_sp_mm) / sc for i in range(n_girders)]

    # Titleblock Metadata (Zero Reference Leaks!)
    client_lines = _wrap_lines(pm.get("client_name") or "EXECUTIVE ENGINEER, BRIDGE DIVISION", 26, 3)
    proj_lines = _wrap_lines(pm.get("project_title") or f"CONSTRUCTION OF {n_spans}x{span_exp_mm/1000.0:g}m PSC I-GIRDER BRIDGE", 38, 3)
    chain_line = str(pm.get("chainage_km") or pm.get("location") or "CH. 0+000")[:38]
    consultant = str(pm.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES")[:34]
    c_addr1 = str(pm.get("consultant_addr1") or "SCO 752-754, 7TH FLOOR, SATYA THE HIVE,")[:42]
    c_addr2 = str(pm.get("consultant_addr2") or "SECTOR 102, GURUGRAM-122505")[:38]
    c_phone = str(pm.get("consultant_phone") or "DESIGN & ENGINEERING DIVISION")[:34]
    drawn_by = str(pm.get("drawn_by") or "DLCS")[:8]
    designed_by = str(pm.get("designed_by") or "SBE")[:8]
    checked_by = str(pm.get("checked_by") or "CHE")[:8]
    approved_by = str(pm.get("approved_by") or "TL")[:8]
    date_str = str(pm.get("issue_date") or "DECEMBER 2026").upper()[:16]
    status_str = str(pm.get("location_status") or pm.get("location") or "GFC / GAD").upper()[:26]
    drg_prefix = str(pm.get("drawing_prefix") or "DLCS/GAD/2026")
    drg_no = f"{drg_prefix}/GAD-SH1"
    is_psc = "psc" in str(ho.get("bridge_family") or "psc").lower()
    girder_lbl = "PRECAST PSC GIRDER" if is_psc else "RCC T-BEAM GIRDER"
    sec_grp_lbl = "CROSS SECTION OF PSC GIRDER" if is_psc else "CROSS SECTION OF RCC GIRDER"
    span_str = f"{n_spans}x{span_exp_mm/1000.0:.1f}m"

    # Load pure project-independent AutoLISP CAD geometry primitives (`gad_primitives_library.lsp`)
    gad_prim_path = SKILL_DIR / "templates" / "gad_primitives_library.lsp"
    if not gad_prim_path.is_file():
        gad_prim_path = SCRIPT_DIR.parent / "templates" / "gad_primitives_library.lsp"
    foundation_helpers = gad_prim_path.read_text(encoding="utf-8")
    extra_helpers = ""

    L: list[str] = [
        ";; ============================================================================",
        f";; {_esc(consultant)} — 100% PARAMETRIC CONSULTANT GAD SHEET-1",
        f";; PROJECT : {_esc(pm.get('project_title', ''))}",
        f";; SPAN    : {span_str} ({int(round(total_exp_mm))} mm) | DECK WIDTH : {int(round(deck_w_mm))} mm | {n_girders} GIRDERS",
        f";; DRG NO  : {_esc(drg_no)} | COMMAND : GADSH1 (or DLSD)",
        ";; ============================================================================\n",
        foundation_helpers,
        extra_helpers,
        "",
        "(defun dl-draw-custom-titleblock ()",
        '  (dl-rect "BORDER" 0.0 0.0 841.0 594.0)',
        '  (dl-rect "BORDER" 0.55 5.21 839.11 590.13)',
        '  (dl-line "TITLEBLOCK" 0.55 49.23 839.11 49.23)',
        "  (foreach xv '(112.48 209.93 310.59 436.06 597.31 635.41 686.97)",
        '    (dl-line "TITLEBLOCK" xv 5.21 xv 49.23))',
        '  (dl-line "TITLEBLOCK" 10.08 5.21 10.08 49.23)',
        '  (dl-line "TITLEBLOCK" 31.33 5.21 31.33 49.23)',
        "  (foreach yr '(10.12 15.70 21.29 26.88 32.47 38.05 43.64)",
        '    (dl-line "TITLEBLOCK" 0.55 yr 112.48 yr))',
        '  (dl-text "TITLEBLOCK_TEXT"  5.20 7.55 2.25 "REV"  0.0 1 2 0.82)',
        '  (dl-text "TITLEBLOCK_TEXT" 20.60 7.55 2.25 "DATE" 0.0 1 2 0.82)',
        '  (dl-text "TITLEBLOCK_TEXT" 63.50 7.55 2.25 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)',
        '  (dl-text "TITLEBLOCK_TEXT" 115.1 44.5 2.35 "CLIENT / AUTHORITY :" 0.0 0 0 0.84)',
        f'  (dl-text "TITLEBLOCK_TEXT" 118.0 33.0 2.55 "{_esc(client_lines[0])}" 0.0 0 0 0.82)',
        f'  (dl-text "TITLEBLOCK_TEXT" 118.0 26.5 2.55 "{_esc(client_lines[1])}" 0.0 0 0 0.82)',
        f'  (dl-text "TITLEBLOCK_TEXT" 118.0 20.0 2.55 "{_esc(client_lines[2])}" 0.0 0 0 0.82)',
        '  (dl-text "TITLEBLOCK_TEXT" 211.4 44.5 2.35 "PROJECT :" 0.0 0 0 0.84)',
        f'  (dl-text "TITLEBLOCK_TEXT" 214.0 34.8 2.45 "{_esc(proj_lines[0])}" 0.0 0 0 0.78)',
        f'  (dl-text "TITLEBLOCK_TEXT" 214.0 28.4 2.45 "{_esc(proj_lines[1])}" 0.0 0 0 0.78)',
        f'  (dl-text "TITLEBLOCK_TEXT" 214.0 22.0 2.45 "{_esc(proj_lines[2])}" 0.0 0 0 0.78)',
        f'  (dl-text "TITLEBLOCK_TEXT" 214.0 15.6 2.45 "{_esc(chain_line)}" 0.0 0 0 0.78)',
        '  (dl-text "TITLEBLOCK_TEXT" 313.8 44.5 2.35 "CONSULTANT :" 0.0 0 0 0.84)',
        '  (dl-solid3 "CONSULTANT_LOGO" 331.0 37.0 327.0 29.0 330.2 30.1)',
        '  (dl-solid3 "CONSULTANT_LOGO" 331.0 37.0 335.0 29.0 331.8 30.1)',
        '  (dl-poly   "CONSULTANT_LOGO" \'((324.2 30.8) (331.0 26.2) (337.8 30.8) (336.0 31.9) (331.0 28.5) (326.0 31.9)) T)',
        '  (dl-text   "CONSULTANT_LOGO" 331.0 22.2 3.00 "DESIGN LINE" 0.0 1 0 0.85)',
        '  (dl-text   "CONSULTANT_LOGO" 331.0 19.0 1.70 "CONSULTANCY SERVICES" 0.0 1 0 0.82)',
        f'  (dl-text "TITLEBLOCK_TEXT" 440.0 34.0 2.80 "{_esc(consultant)}" 0.0 0 0 0.82)',
        f'  (dl-text "TITLEBLOCK_TEXT" 440.0 28.2 2.35 "{_esc(c_addr1)}" 0.0 0 0 0.78)',
        f'  (dl-text "TITLEBLOCK_TEXT" 440.0 23.2 2.35 "{_esc(c_addr2)}" 0.0 0 0 0.80)',
        f'  (dl-text "TITLEBLOCK_TEXT" 440.0 18.2 2.35 "{_esc(c_phone)}" 0.0 0 0 0.80)',
        "  (foreach yr '(14.01 22.81 31.62 40.42)",
        '    (dl-line "TITLEBLOCK" 597.31 yr 686.97 yr))',
        f'  (dl-text "TITLEBLOCK_TEXT" 600.5 44.8 2.45 "DRAWN BY"    0.0 0 2 0.82) (dl-text "TITLEBLOCK_TEXT" 661.0 44.8 2.75 "{_esc(drawn_by)}"    0.0 1 2 0.84)',
        f'  (dl-text "TITLEBLOCK_TEXT" 600.5 36.0 2.45 "DESIGNED BY" 0.0 0 2 0.82) (dl-text "TITLEBLOCK_TEXT" 661.0 36.0 2.75 "{_esc(designed_by)}" 0.0 1 2 0.84)',
        f'  (dl-text "TITLEBLOCK_TEXT" 600.5 27.2 2.45 "CHECKED BY"  0.0 0 2 0.82) (dl-text "TITLEBLOCK_TEXT" 661.0 27.2 2.75 "{_esc(checked_by)}"  0.0 1 2 0.84)',
        f'  (dl-text "TITLEBLOCK_TEXT" 600.5 18.4 2.45 "APPROVED BY" 0.0 0 2 0.82) (dl-text "TITLEBLOCK_TEXT" 661.0 18.4 2.75 "{_esc(approved_by)}" 0.0 1 2 0.84)',
        f'  (dl-text "TITLEBLOCK_TEXT" 600.5  9.6 2.45 "DATE:"       0.0 0 2 0.82) (dl-text "TITLEBLOCK_TEXT" 661.0  9.6 2.45 "{_esc(date_str)}"    0.0 1 2 0.80)',
        '  (dl-line "TITLEBLOCK" 686.97 36.40 839.11 36.40)',
        '  (dl-line "TITLEBLOCK" 686.97 19.64 839.11 19.64)',
        f'  (dl-text "TITLEBLOCK_TEXT" 690.4 42.6 2.85 "STATUS :" 0.0 0 2 0.84) (dl-text "TITLEBLOCK_TEXT" 776.0 42.6 3.05 "{_esc(status_str)}" 0.0 1 2 0.84)',
        '  (dl-text "TITLEBLOCK_TEXT" 690.4 28.0 2.85 "TITLE  :" 0.0 0 2 0.84)',
        '  (dl-text "TITLEBLOCK_TEXT" 776.0 33.3 2.55 "GENERAL ARRANGEMENT DRAWING" 0.0 1 2 0.78)',
        '  (dl-text "TITLEBLOCK_TEXT" 776.0 28.1 2.55 "FOR MAJOR BRIDGE (SH-1)" 0.0 1 2 0.78)',
        f'  (dl-text "TITLEBLOCK_TEXT" 776.0 22.5 2.65 "(SPAN {_esc(span_str)})" 0.0 1 2 0.82)',
        f'  (dl-text "TITLEBLOCK_TEXT" 690.4 12.4 2.85 "DRG. NO.:" 0.0 0 2 0.84) (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 2.95 "{_esc(drg_no)}" 0.0 1 2 0.82)',
        ")",
    ]

    # =========================================================================
    # 1. DYNAMIC LONGITUDINAL ELEVATION
    # =========================================================================
    L.append("\n(defun dl-draw-param-elevation ( / fy ti tx1 tx2 sx slen)")
    L.append(f'  (dl-oval-axis-bubble {xA1_exp:.3f} 567.5 13.0 8.0 "A1" {y_pcc - 6.0:.2f} 559.3)')
    L.append(f'  (dl-oval-axis-bubble {xA2_exp:.3f} 567.5 13.0 8.0 "A2" {y_pcc - 6.0:.2f} 559.3)')
    for pi in range(1, n_spans):
        xp_i = xA1_exp + pi * (span_exp_mm / sc)
        L.append(f'  (dl-oval-axis-bubble {xp_i:.3f} 567.5 13.0 8.0 "P{pi}" {y_pcc - 18.0:.2f} 559.3)')

    L.append(f'  (dl-ltype-line "SECTION_CENTER" "CENTER" {xA1_brg:.3f} {y_pcc - 4.0:.2f} {xA1_brg:.3f} 540.0)')
    L.append(f'  (dl-ltype-line "SECTION_CENTER" "CENTER" {xA2_brg:.3f} {y_pcc - 4.0:.2f} {xA2_brg:.3f} 540.0)')
    L.append(f'  (dl-line "EARTH_FILTER" {x_left_brk:.2f} {y_gl:.3f} {x_right_brk:.2f} {y_gl:.3f})')
    for frac_g in (0.14, 0.38, 0.63, 0.90):
        L.append(f'  (dl-ground-symbol {x_left_brk + frac_g * (x_right_brk - x_left_brk):.2f} {y_gl:.3f})')
    if hfl_m is not None and float(hfl_m) > gl_m + 0.15:
        y_hfl = min(y_gir_b - 2.5, y_fdn + ((float(hfl_m) - fdn_m) * 1000.0) / sc)
        L.append(f'  (dl-ltype-line "DIMENSIONS" "DASHED" {xA1_toe + 4.0:.2f} {y_hfl:.3f} {xA2_toe - 4.0:.2f} {y_hfl:.3f})')
        L.append(f'  (dl-text "DIMENSIONS" {xmid:.2f} {y_hfl + 1.4:.2f} 2.6 "H.F.L = {float(hfl_m):.3f}M" 0.0 1 0 0.82)')

    # Left A1 Abutment + Sloped Raft + Filter Media + Weep Holes + Corbel + Return Wall + Bearing/Stopper
    L.extend([
        f'  (dl-rect "CONCRETE" {xA1_hl - 0.8:.3f} {y_pcc:.3f} {xA1_toe + 0.8:.3f} {y_fdn:.3f})',
        f'  (dl-poly "CONCRETE" (list (list {xA1_hl:.3f} {y_fdn:.3f}) (list {xA1_toe:.3f} {y_fdn:.3f}) (list {xA1_toe:.3f} {y_ft1:.3f}) (list {xA1_shR:.3f} {y_ft2:.3f}) (list {xA1_shL:.3f} {y_ft2:.3f}) (list {xA1_hl:.3f} {y_ft1:.3f})) T)',
        f'  (dl-rect "CONCRETE" {xA1_shL:.3f} {y_ft2:.3f} {xA1_shR:.3f} {y_cap_b:.3f})',
        f'  (dl-line "EARTH_FILTER" {xA1_shL - 4.2:.3f} {y_ft2:.3f} {xA1_shL - 4.2:.3f} {y_cap_b:.3f})',
        f'  (setq fy {y_ft2 + 1.8:.3f})',
        f'  (while (< fy {y_cap_b - 1.0:.3f}) (dl-circle "HATCH" {xA1_shL - 1.5:.3f} fy 0.90) (dl-circle "HATCH" {xA1_shL - 3.1:.3f} (+ fy 0.9) 0.80) (setq fy (+ fy 2.4)))',
        f'  (dl-rect "CONCRETE" {xA1_capL:.3f} {y_cap_b:.3f} {xA1_capR:.3f} {y_cap:.3f})',
        f'  (dl-rect "CONCRETE" {xA1_capL:.3f} {y_cap:.3f} {xA1_dwR:.3f} {y_frl + 0.45:.3f})',
        f'  (dl-poly "CONCRETE" (list (list {xA1_capL:.3f} {y_frl - 2.2:.3f}) (list {xA1_capL - 2.2:.3f} {y_frl - 2.2:.3f}) (list {xA1_capL - 2.2:.3f} {y_frl - 4.4:.3f}) (list {xA1_capL:.3f} {y_frl - 6.6:.3f})) nil)',
        f'  (dl-poly "CONCRETE" (list (list {xA1_hl:.3f} {y_ft1:.3f}) (list {xA1_hl:.3f} {y_frl:.3f}) (list {xA1_capL:.3f} {y_frl:.3f})) nil)',
        f'  (dl-rect "BEARING_STOPPER" {xA1_dwR + 0.2:.3f} {y_cap:.3f} {xA1_brg - 2.2:.3f} {y_cap + 5.0:.3f})',
        f'  (dl-rect "BEARING_STOPPER" {xA1_brg - 2.6:.3f} {y_cap:.3f} {xA1_brg + 2.6:.3f} {y_gir_b - 0.7:.3f})',
        f'  (dl-rect "BEARING_STOPPER" {xA1_brg - 1.9:.3f} {y_gir_b - 0.7:.3f} {xA1_brg + 1.9:.3f} {y_gir_b:.3f})',
    ])
    for wf in (0.22, 0.44, 0.66, 0.85):
        wy = y_ft2 + wf * (y_cap_b - y_ft2)
        L.append(f'  (dl-line "CONCRETE_HIDDEN" {xA1_shL:.3f} {wy:.3f} {xA1_shR:.3f} {wy - 0.4:.3f})')
        L.append(f'  (dl-line "CONCRETE_HIDDEN" {xA2_shL:.3f} {wy - 0.4:.3f} {xA2_shR:.3f} {wy:.3f})')

    # Right A2 Abutment + Sloped Raft
    L.extend([
        f'  (dl-rect "CONCRETE" {xA2_toe - 0.8:.3f} {y_pcc:.3f} {xA2_hl + 0.8:.3f} {y_fdn:.3f})',
        f'  (dl-poly "CONCRETE" (list (list {xA2_toe:.3f} {y_fdn:.3f}) (list {xA2_hl:.3f} {y_fdn:.3f}) (list {xA2_hl:.3f} {y_ft1:.3f}) (list {xA2_shR:.3f} {y_ft2:.3f}) (list {xA2_shL:.3f} {y_ft2:.3f}) (list {xA2_toe:.3f} {y_ft1:.3f})) T)',
        f'  (dl-rect "CONCRETE" {xA2_shL:.3f} {y_ft2:.3f} {xA2_shR:.3f} {y_cap_b:.3f})',
        f'  (dl-line "EARTH_FILTER" {xA2_shR + 4.2:.3f} {y_ft2:.3f} {xA2_shR + 4.2:.3f} {y_cap_b:.3f})',
        f'  (setq fy {y_ft2 + 1.8:.3f})',
        f'  (while (< fy {y_cap_b - 1.0:.3f}) (dl-circle "HATCH" {xA2_shR + 1.5:.3f} fy 0.90) (dl-circle "HATCH" {xA2_shR + 3.1:.3f} (+ fy 0.9) 0.80) (setq fy (+ fy 2.4)))',
        f'  (dl-rect "CONCRETE" {xA2_capL:.3f} {y_cap_b:.3f} {xA2_capR:.3f} {y_cap:.3f})',
        f'  (dl-rect "CONCRETE" {xA2_dwL:.3f} {y_cap:.3f} {xA2_capR:.3f} {y_frl + 0.45:.3f})',
        f'  (dl-poly "CONCRETE" (list (list {xA2_capR:.3f} {y_frl - 2.2:.3f}) (list {xA2_capR + 2.2:.3f} {y_frl - 2.2:.3f}) (list {xA2_capR + 2.2:.3f} {y_frl - 4.4:.3f}) (list {xA2_capR:.3f} {y_frl - 6.6:.3f})) nil)',
        f'  (dl-poly "CONCRETE" (list (list {xA2_capR:.3f} {y_frl:.3f}) (list {xA2_hl:.3f} {y_frl:.3f}) (list {xA2_hl:.3f} {y_ft1:.3f})) nil)',
        f'  (dl-rect "BEARING_STOPPER" {xA2_brg + 2.2:.3f} {y_cap:.3f} {xA2_dwL - 0.2:.3f} {y_cap + 5.0:.3f})',
        f'  (dl-rect "BEARING_STOPPER" {xA2_brg - 2.6:.3f} {y_cap:.3f} {xA2_brg + 2.6:.3f} {y_gir_b - 0.7:.3f})',
        f'  (dl-rect "BEARING_STOPPER" {xA2_brg - 1.9:.3f} {y_gir_b - 0.7:.3f} {xA2_brg + 1.9:.3f} {y_gir_b:.3f})',
    ])

    # Optional Intermediate Pier(s) if `n_spans > 1` or `pier_shaft.present == True`!
    if n_spans > 1 or pr_info.get("present"):
        p_dia = float((pr_info.get("dimensions_mm") or {}).get("diameter_or_width_mm") or 1600.0) / sc
        pc_w = float((pc_info.get("dimensions_mm") or {}).get("cap_width_long_mm") or 1800.0) / sc
        pf_w = float((pf_info.get("dimensions_mm") or {}).get("cap_width_long_mm") or 4800.0) / sc
        pf_d = float((pf_info.get("dimensions_mm") or {}).get("cap_depth_mm") or 1800.0) / sc
        pl_d = float((pf_info.get("dimensions_mm") or {}).get("pile_dia_mm") or 1200.0) / sc
        for pi in range(1, max(2, n_spans)):
            xp_i = xA1_exp + pi * (span_exp_mm / sc) if n_spans > 1 else xmid
            L.append(f'  (dl-rect "CONCRETE" {xp_i - 0.5 * pc_w:.3f} {y_cap_b:.3f} {xp_i + 0.5 * pc_w:.3f} {y_cap:.3f})')
            L.append(f'  (dl-rect "CONCRETE" {xp_i - 0.5 * p_dia:.3f} {y_fdn + pf_d:.3f} {xp_i + 0.5 * p_dia:.3f} {y_cap_b:.3f})')
            L.append(f'  (dl-rect "CONCRETE" {xp_i - 0.5 * pf_w:.3f} {y_fdn:.3f} {xp_i + 0.5 * pf_w:.3f} {y_fdn + pf_d:.3f})')
            for sgn_p in (-0.30, 0.30):
                L.append(f'  (dl-rect "CONCRETE_HIDDEN" {xp_i + sgn_p * pf_w - 0.5 * pl_d:.3f} {y_fdn - 18.0:.3f} {xp_i + sgn_p * pf_w + 0.5 * pl_d:.3f} {y_fdn:.3f})')

    # Superstructure Span(s): Precast Girder + End-Block Taper Ribs + Bulb Line + Deck Slab + Wearing Coat
    eb_s = eb_len_mm / sc
    tp_s = eb_taper_mm / sc
    bulb_s = (bf_lip_mm + bf_ch_mm) / sc
    tf_s = tf_lip_mm / sc
    for si in range(n_spans):
        xs0 = xA1_exp + si * (span_exp_mm / sc) + (0.5 * exp_gap_mm) / sc
        xs1 = xA1_exp + (si + 1) * (span_exp_mm / sc) - (0.5 * exp_gap_mm) / sc
        xsm = 0.5 * (xs0 + xs1)
        L.extend([
            f'  (dl-rect "CONCRETE" {xs0:.3f} {y_gir_b:.3f} {xs1:.3f} {y_gir_t:.3f})',
            f'  (dl-line "CONCRETE" {xs0:.3f} {y_gir_t - tf_s:.3f} {xs1:.3f} {y_gir_t - tf_s:.3f})',
            f'  (dl-line "CONCRETE" {xs0 + eb_s + tp_s:.3f} {y_gir_b + bulb_s:.3f} {xs1 - eb_s - tp_s:.3f} {y_gir_b + bulb_s:.3f})',
            f'  (dl-line "CONCRETE" {xs0 + eb_s:.3f} {y_gir_b:.3f} {xs0 + eb_s + tp_s:.3f} {y_gir_b + bulb_s:.3f})',
            f'  (dl-line "CONCRETE" {xs1 - eb_s:.3f} {y_gir_b:.3f} {xs1 - eb_s - tp_s:.3f} {y_gir_b + bulb_s:.3f})',
            f'  (dl-line "CONCRETE" {xsm - 1.0:.3f} {y_gir_b + bulb_s:.3f} {xsm - 1.0:.3f} {y_gir_t - tf_s:.3f})',
            f'  (dl-line "CONCRETE" {xsm + 1.0:.3f} {y_gir_b + bulb_s:.3f} {xsm + 1.0:.3f} {y_gir_t - tf_s:.3f})',
            f'  (dl-rect "CONCRETE" {xs0:.3f} {y_gir_t:.3f} {xs1:.3f} {y_frl + 0.45:.3f})',
            f'  (dl-line "CONCRETE" {xs0:.3f} {y_deck_t:.3f} {xs1:.3f} {y_deck_t:.3f})',
            f'  (dl-rect "CONCRETE" {xs0:.3f} {y_frl:.3f} {xs1:.3f} {y_cb_t:.3f})',
            f'  (dl-line "CONCRETE" {xs0:.3f} {y_frl + 1.2:.3f} {xs1:.3f} {y_frl + 1.2:.3f})',
        ])
        for k_rib in range(9):
            u_r = k_rib / 8.0
            rx1 = xs0 + eb_s + u_r * tp_s
            rx2 = xs1 - eb_s - u_r * tp_s
            ry_b = y_gir_b + u_r * bulb_s
            L.append(f'  (dl-line "HATCH" {rx1:.3f} {ry_b:.3f} {rx1:.3f} {y_gir_t - tf_s:.3f})')
            L.append(f'  (dl-line "HATCH" {rx2:.3f} {ry_b:.3f} {rx2:.3f} {y_gir_t - tf_s:.3f})')

    # Approach Slabs, Parapets, 1.5:1 Stone-Pitched Cones, Embankment Stripes & Slope Triangles
    aps_s = appr_len_mm / sc
    y_cone_bot = max(y_ft2 + 3.0, y_gl - 2.0)
    L.extend([
        f'  (dl-line "CONCRETE" {x_left_brk:.2f} {y_frl:.3f} {xA1_capL:.3f} {y_frl:.3f})',
        f'  (dl-rect "CONCRETE" {xA1_capL - aps_s:.3f} {y_frl - 2.2:.3f} {xA1_capL:.3f} {y_frl:.3f})',
        f'  (dl-rect "CONCRETE" {xA1_capL - 0.85 * aps_s:.3f} {y_frl:.3f} {xA1_dwR - 0.3:.3f} {y_cb_t:.3f})',
        f'  (dl-break-v "CONCRETE_HIDDEN" {x_left_brk:.2f} {y_gl - 6.0:.2f} {y_frl + 4.5:.2f})',
        f'  (dl-line "CONCRETE" {xA2_capR:.3f} {y_frl:.3f} {x_right_brk:.2f} {y_frl:.3f})',
        f'  (dl-rect "CONCRETE" {xA2_capR:.3f} {y_frl - 2.2:.3f} {xA2_capR + aps_s:.3f} {y_frl:.3f})',
        f'  (dl-rect "CONCRETE" {xA2_dwL + 0.3:.3f} {y_frl:.3f} {xA2_capR + 0.85 * aps_s:.3f} {y_cb_t:.3f})',
        f'  (dl-break-v "CONCRETE_HIDDEN" {x_right_brk:.2f} {y_gl - 6.0:.2f} {y_frl + 4.5:.2f})',
        f'  (dl-draw-pitched-slope {xA1_hl:.3f} {y_frl - 0.4:.3f} {xA1_shL:.3f} {y_cone_bot:.3f} 4.0)',
        f'  (dl-draw-pitched-slope {xA2_shR:.3f} {y_cone_bot:.3f} {xA2_hl:.3f} {y_frl - 0.4:.3f} 4.0)',
        f'  (setq sx {x_left_brk + 5.0:.2f})',
        f'  (while (< sx {xA1_hl - 2.5:.2f}) (setq slen (if (= (rem (fix (/ sx 5.5)) 2) 0) 34.0 21.0)) (dl-line "HATCH" sx {y_frl:.3f} sx (- {y_frl:.3f} slen)) (setq sx (+ sx 5.5)))',
        f'  (setq sx {xA2_hl + 3.5:.2f})',
        f'  (while (< sx {x_right_brk - 3.5:.2f}) (setq slen (if (= (rem (fix (/ sx 5.5)) 2) 0) 34.0 21.0)) (dl-line "HATCH" sx {y_frl:.3f} sx (- {y_frl:.3f} slen)) (setq sx (+ sx 5.5)))',
        # 1.5 : 1 Slope Triangles
        f'  (dl-poly "TEXT_LABELS" (list (list {xA1_hl + 11.0:.2f} {y_frl - 9.0:.2f}) (list {xA1_hl + 22.0:.2f} {y_frl - 9.0:.2f}) (list {xA1_hl + 22.0:.2f} {y_frl - 16.5:.2f})) nil)',
        f'  (dl-text "TEXT_LABELS" {xA1_hl + 16.5:.2f} {y_frl - 8.0:.2f} 3.0 "1.5" 0.0 1 0 0.84) (dl-text "TEXT_LABELS" {xA1_hl + 23.2:.2f} {y_frl - 14.0:.2f} 3.0 "1" 0.0 0 0 0.84)',
        f'  (dl-poly "TEXT_LABELS" (list (list {xA2_hl - 11.0:.2f} {y_frl - 9.0:.2f}) (list {xA2_hl - 22.0:.2f} {y_frl - 9.0:.2f}) (list {xA2_hl - 22.0:.2f} {y_frl - 16.5:.2f})) nil)',
        f'  (dl-text "TEXT_LABELS" {xA2_hl - 16.5:.2f} {y_frl - 8.0:.2f} 3.0 "1.5" 0.0 1 0 0.84) (dl-text "TEXT_LABELS" {xA2_hl - 25.0:.2f} {y_frl - 14.0:.2f} 3.0 "1" 0.0 0 0 0.84)',
        # Detail 'A' Callout Circle
        f'  (dl-circle "SECTION_CENTER" {xA1_brg - 1.5:.2f} {0.5 * (y_cap + y_frl):.2f} 13.5)',
        f'  (dl-poly "SECTION_CENTER" (list (list {xA1_brg + 10.0:.2f} {y_cap + 2.5:.2f}) (list {xA1_brg + 28.0:.2f} {y_cap - 6.0:.2f}) (list {xA1_brg + 35.0:.2f} {y_cap - 6.0:.2f})) nil)',
        f'  (dl-text "VIEW_TITLES" {xA1_brg + 36.5:.2f} {y_cap - 9.5:.2f} 6.6 "\'A\'" 0.0 0 0 0.88)',
    ])

    # Associative Elevation Dimensions (`GFC_DIM_MAIN` -> `DIMLFAC = sc`, displays exact dummy millimeter numbers!)
    L.extend([
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA1_exp:.3f} {xA2_exp:.3f} {y_cb_t:.3f} {y_cb_t:.3f} 547.5 "{int(round(total_exp_mm))} C/C OF EXP. GAP")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA1_brg:.3f} {xA1_exp + span_exp_mm / sc - end_to_exp_mm / sc:.3f} {y_frl:.3f} {y_frl:.3f} 535.8 "{int(round(span_brg_mm))} C/C OF BRG.")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA1_exp:.3f} {xA1_brg:.3f} {y_cb_t:.3f} {y_frl:.3f} 535.8 "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA2_brg:.3f} {xA2_exp:.3f} {y_frl:.3f} {y_cb_t:.3f} 535.8 "")',
        # A2 Sloped Raft Dimensions (Toe + Shaft + Heel = Total Raft; Edge Depth + Haunch)
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA2_toe:.3f} {xA2_shL:.3f} {y_fdn:.3f} {y_fdn:.3f} {y_fdn - 12.5:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA2_shL:.3f} {xA2_shR:.3f} {y_fdn:.3f} {y_fdn:.3f} {y_fdn - 12.5:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA2_shR:.3f} {xA2_hl:.3f}  {y_fdn:.3f} {y_fdn:.3f} {y_fdn - 12.5:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA2_toe:.3f} {xA2_hl:.3f}  {y_fdn - 12.5:.2f} {y_fdn - 12.5:.2f} {y_fdn - 21.5:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_MAIN" {y_fdn:.3f} {y_ft1:.3f} {xA2_toe:.3f} {xA2_toe:.3f} {xA2_toe - 11.0:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_MAIN" {y_ft1:.3f} {y_ft2:.3f} {xA2_toe:.3f} {xA2_shL:.3f} {xA2_toe - 18.0:.2f} "")',
        # Callout Text & C/L Monograms
        f'  (dl-cl-symbol "TEXT_LABELS" {xA1_exp - 49.0:.2f} 546.2 2.9) (dl-text "TEXT_LABELS" {xA1_exp - 44.0:.2f} 545.6 2.8 "OF EXP. JOINT" 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA1_exp - 13.0:.2f} 546.8 {xA1_exp:.2f} 546.8) (dl-arrow "TEXT_LABELS" {xA1_exp - 5.5:.2f} 546.8 {xA1_exp:.2f} 546.8 2.3 0.78)',
        f'  (dl-cl-symbol "TEXT_LABELS" {xA2_exp + 14.0:.2f} 546.2 2.9) (dl-text "TEXT_LABELS" {xA2_exp + 19.0:.2f} 545.6 2.8 "OF EXP. JOINT" 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA2_exp + 12.5:.2f} 546.8 {xA2_exp:.2f} 546.8) (dl-arrow "TEXT_LABELS" {xA2_exp + 5.5:.2f} 546.8 {xA2_exp:.2f} 546.8 2.3 0.78)',
        f'  (dl-cl-symbol "TEXT_LABELS" {xA1_brg + 12.0:.2f} 524.0 2.9) (dl-text "TEXT_LABELS" {xA1_brg + 17.0:.2f} 523.4 2.8 "OF BRG." 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA1_brg + 10.5:.2f} 524.6 {xA1_brg:.2f} 524.6) (dl-arrow "TEXT_LABELS" {xA1_brg + 5.0:.2f} 524.6 {xA1_brg:.2f} 524.6 2.3 0.78)',
        f'  (dl-cl-symbol "TEXT_LABELS" {xA2_brg - 35.0:.2f} 524.0 2.9) (dl-text "TEXT_LABELS" {xA2_brg - 30.0:.2f} 523.4 2.8 "OF BRG." 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA2_brg - 10.5:.2f} 524.6 {xA2_brg:.2f} 524.6) (dl-arrow "TEXT_LABELS" {xA2_brg - 5.0:.2f} 524.6 {xA2_brg:.2f} 524.6 2.3 0.78)',
        f'  (dl-text "TEXT_LABELS" {xA1_exp + 13.0:.2f} {y_cb_t + 2.2:.2f} 2.7 "{exp_gap_mm}mm EXP. JOINT" 0.0 0 0 0.84)',
        f'  (dl-text "TEXT_LABELS" {xA2_exp - 46.0:.2f} {y_cb_t + 2.2:.2f} 2.7 "{exp_gap_mm}mm EXP. JOINT" 0.0 0 0 0.84)',
        f'  (dl-text "TEXT_LABELS" {x_left_brk + 18.0:.2f} {y_cb_t + 14.0:.2f} 2.75 "RCC CRASH" 0.0 0 0 0.84) (dl-text "TEXT_LABELS" {x_left_brk + 18.0:.2f} {y_cb_t + 10.0:.2f} 2.75 "BARRIER (TYP.)" 0.0 0 0 0.84)',
        f'  (dl-poly "TEXT_LABELS" (list (list {x_left_brk + 48.0:.2f} {y_cb_t + 14.5:.2f}) (list {xA1_capL - 8.0:.2f} {y_cb_t + 14.5:.2f}) (list {xA1_capL - 8.0:.2f} {y_cb_t:.2f})) nil)',
        f'  (dl-text "TEXT_LABELS" {0.5 * (xA1_exp + xA1_exp + span_exp_mm / sc):.2f} {0.5 * (y_gir_b + y_gir_t):.2f} 3.0 "{_esc(girder_lbl)}" 0.0 1 2 0.85)',
        f'  (dl-poly "TEXT_LABELS" (list (list {xA1_toe - 6.0:.2f} {y_pcc:.2f}) (list {xA1_toe + 8.0:.2f} {y_pcc - 10.5:.2f}) (list {xA1_toe + 15.0:.2f} {y_pcc - 10.5:.2f})) nil)',
        f'  (dl-arrow "TEXT_LABELS" {xA1_toe - 1.5:.2f} {y_pcc - 3.5:.2f} {xA1_toe - 6.0:.2f} {y_pcc:.2f} 2.2 0.72)',
        f'  (dl-text "TEXT_LABELS" {xA1_toe + 16.5:.2f} {y_pcc - 9.8:.2f} 2.7 "{int(round(pcc_mm))}mm THK. LEVELLING" 0.0 0 0 0.84)',
        f'  (dl-text "TEXT_LABELS" {xA1_toe + 16.5:.2f} {y_pcc - 13.8:.2f} 2.7 "COURSE (TYP.)" 0.0 0 0 0.84)',
        # 4 Bold Datum Level Triangles on Right of Elevation (Strictly from Dummy Levels!)
        f'  (dl-level-mark2 "TEXT_LABELS" 586.0 {y_frl:.3f} "F.R.L={frl_m:.3f}M" "")',
        f'  (dl-level-mark2 "TEXT_LABELS" 586.0 {y_cap:.3f} "CAP TOP" "LVL.={cap_top_m:.3f}M")',
        f'  (dl-level-mark2 "TEXT_LABELS" 586.0 {y_gl:.3f}  "G.L.={gl_m:.3f}M" "")',
        f'  (dl-level-mark2 "TEXT_LABELS" 586.0 {y_fdn:.3f} "FDN={fdn_m:.3f}M" "")',
        f'  (dl-title-ul {xmid:.2f} 388.5 6.3 "LONGITUDINAL ELEVATION OF PROPOSED BRIDGE" "(SCALE 1:{nom_sc})")',
        ")",
    ])

    # =========================================================================
    # 2. DYNAMIC PLAN (HALF TOP PLAN <-- | --> HALF BOTTOM PLAN)
    # =========================================================================
    x_aprL = xA1_capL
    x_apsL = x_aprL - aps_s
    x_coneC = xA1_hl
    r_cone = min(74.0, max(54.0, (xA1_toe - x_coneC) * 0.82))
    r_in = r_cone - 7.2
    rw_top_s = ret_wall_top_mm / sc
    rw_bot_s = ret_wall_bot_mm / sc

    # Right Half Bottom Plan A2 Raft coordinates
    xF_L = xA2_toe
    xC_L = xA2_capL
    xC_R = xA2_capR
    xF_R = xA2_hl

    L.extend([
        "\n(defun dl-draw-param-plan ( / ang-d ar rc1 rc2 ri r-end ex elen)",
        f'  (dl-oval-axis-bubble {xA1_exp:.3f} 343.2 13.0 8.0 "A1" 165.0 335.0)',
        f'  (dl-oval-axis-bubble {xA2_exp:.3f} 343.2 13.0 8.0 "A2" 165.0 335.0)',
        f'  (dl-ltype-line "SECTION_CENTER" "CENTER" {xA1_brg:.3f} 174.0 {xA1_brg:.3f} 318.0)',
        f'  (dl-ltype-line "SECTION_CENTER" "CENTER" {xA2_brg:.3f} 174.0 {xA2_brg:.3f} 318.0)',
        f'  (dl-ltype-line "SECTION_CENTER" "CENTER" {xmid:.3f} 95.0 {xmid:.3f} 306.0)',
        f'  (dl-dot-on "SECTION_CENTER" {xmid:.3f} 95.0 2.8)',
        f'  (dl-line "SECTION_CENTER" {xmid - 112.0:.2f} 95.0 {xmid + 112.0:.2f} 95.0)',
        f'  (dl-arrow "SECTION_CENTER" {xmid - 98.0:.2f} 95.0 {xmid - 112.0:.2f} 95.0 4.5 1.5)',
        f'  (dl-arrow "SECTION_CENTER" {xmid + 98.0:.2f} 95.0 {xmid + 112.0:.2f} 95.0 4.5 1.5)',
        f'  (dl-text "VIEW_TITLES" {xmid - 56.0:.2f} 99.2 5.8 "HALF TOP PLAN" 0.0 1 0 0.86)',
        f'  (dl-text "VIEW_TITLES" {xmid + 58.0:.2f} 99.2 5.8 "HALF BOTTOM PLAN" 0.0 1 0 0.86)',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xA1_exp:.3f} {xA2_exp:.3f} 319.0 319.0 322.5 "")',
        f'  (dl-text "DIMENSIONS" {xmid:.3f} 318.0 3.0 "EXP. JOINT TO EXP. JOINT" 0.0 1 0 0.85)',
        f'  (dl-cl-symbol "TEXT_LABELS" {xA1_exp + 17.0:.2f} 329.5 2.8) (dl-text "TEXT_LABELS" {xA1_exp + 22.0:.2f} 328.9 2.7 "OF EXP. JOINT" 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA1_exp + 15.5:.2f} 330.0 {xA1_exp:.2f} 330.0) (dl-arrow "TEXT_LABELS" {xA1_exp + 5.0:.2f} 330.0 {xA1_exp:.2f} 330.0 2.2 0.75)',
        f'  (dl-cl-symbol "TEXT_LABELS" {xA2_exp - 54.0:.2f} 329.5 2.8) (dl-text "TEXT_LABELS" {xA2_exp - 49.0:.2f} 328.9 2.7 "OF EXP. JOINT" 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA2_exp - 15.5:.2f} 330.0 {xA2_exp:.2f} 330.0) (dl-arrow "TEXT_LABELS" {xA2_exp - 5.0:.2f} 330.0 {xA2_exp:.2f} 330.0 2.2 0.75)',
        f'  (dl-cl-symbol "TEXT_LABELS" {xA1_brg + 17.0:.2f} 310.5 2.8) (dl-text "TEXT_LABELS" {xA1_brg + 22.0:.2f} 309.9 2.7 "OF BRG." 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA1_brg + 15.5:.2f} 311.0 {xA1_brg:.2f} 311.0) (dl-arrow "TEXT_LABELS" {xA1_brg + 5.0:.2f} 311.0 {xA1_brg:.2f} 311.0 2.2 0.75)',
        f'  (dl-cl-symbol "TEXT_LABELS" {xA2_brg - 40.0:.2f} 310.5 2.8) (dl-text "TEXT_LABELS" {xA2_brg - 35.0:.2f} 309.9 2.7 "OF BRG." 0.0 0 0 0.84) (dl-line "TEXT_LABELS" {xA2_brg - 15.5:.2f} 311.0 {xA2_brg:.2f} 311.0) (dl-arrow "TEXT_LABELS" {xA2_brg - 5.0:.2f} 311.0 {xA2_brg:.2f} 311.0 2.2 0.75)',
        # Left Half Top Plan Deck, Carriageway & Parapets
        f'  (dl-rect "CONCRETE" {xA1_exp:.3f} {yD_bot:.3f} {xmid:.3f} {yD_top:.3f})',
        f'  (dl-line "CONCRETE" {xA1_exp:.3f} {yC_bot:.3f} {xmid:.3f} {yC_bot:.3f})',
        f'  (dl-line "CONCRETE" {xA1_exp:.3f} {yC_top:.3f} {xmid:.3f} {yC_top:.3f})',
        f'  (dl-line "CONCRETE" {xA1_exp:.3f} {yD_bot + 1.1:.3f} {xmid:.3f} {yD_bot + 1.1:.3f})',
        f'  (dl-line "CONCRETE" {xA1_exp:.3f} {yD_top - 1.1:.3f} {xmid:.3f} {yD_top - 1.1:.3f})',
    ])

    # Dynamic N Girders + Tapered End-Blocks + Hatched Bearings + Girder Spacing Dims!
    htf_p = 0.5 * tf_w_mm / sc
    hbf_p = 0.5 * bf_w_mm / sc
    hwb_p = 0.5 * web_mm / sc
    for gy in g_ys_sheet:
        L.extend([
            f'  (dl-ltype-line "CONCRETE_HIDDEN" "CENTER" {xA1_exp:.3f} {gy:.3f} {xmid + 5.0:.3f} {gy:.3f})',
            f'  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" {xA1_exp + 0.3:.3f} {gy - htf_p:.3f} {xmid:.3f} {gy - htf_p:.3f})',
            f'  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" {xA1_exp + 0.3:.3f} {gy + htf_p:.3f} {xmid:.3f} {gy + htf_p:.3f})',
            f'  (dl-poly "CONCRETE_HIDDEN" (list (list {xA1_exp + 0.3:.3f} {gy - hbf_p:.3f}) (list {xA1_exp + eb_s:.3f} {gy - hbf_p:.3f}) (list {xA1_exp + eb_s + tp_s:.3f} {gy - hwb_p:.3f}) (list {xmid:.3f} {gy - hwb_p:.3f})) nil)',
            f'  (dl-poly "CONCRETE_HIDDEN" (list (list {xA1_exp + 0.3:.3f} {gy + hbf_p:.3f}) (list {xA1_exp + eb_s:.3f} {gy + hbf_p:.3f}) (list {xA1_exp + eb_s + tp_s:.3f} {gy + hwb_p:.3f}) (list {xmid:.3f} {gy + hwb_p:.3f})) nil)',
            f'  (dl-rect "BEARING_STOPPER" {xA1_brg - 2.9:.3f} {gy - 2.9:.3f} {xA1_brg + 2.9:.3f} {gy + 2.9:.3f})',
            f'  (dl-rect "BEARING_STOPPER" {xA1_brg - 1.9:.3f} {gy - 1.9:.3f} {xA1_brg + 1.9:.3f} {gy + 1.9:.3f})',
            f'  (dl-line "BEARING_STOPPER" {xA1_brg - 1.9:.3f} {gy - 1.9:.3f} {xA1_brg + 1.9:.3f} {gy + 1.9:.3f})',
            f'  (dl-line "BEARING_STOPPER" {xA1_brg - 1.9:.3f} {gy + 1.9:.3f} {xA1_brg + 1.9:.3f} {gy - 1.9:.3f})',
        ])
    for gi in range(len(g_ys_sheet) - 1):
        L.append(f'  (dl-dim-v "GFC_DIM_MAIN" {g_ys_sheet[gi]:.3f} {g_ys_sheet[gi + 1]:.3f} {xmid:.3f} {xmid:.3f} {xmid + 11.5:.3f} "")')

    # Drainage Spouts @ `spout_sp_mm`
    sp_step = spout_sp_mm / sc
    x_sp0 = xA1_exp + eb_s + 4.0
    n_spouts = max(2, int((xmid - 6.0 - x_sp0) // sp_step) + 1)
    for si_p in range(n_spouts):
        sx_p = x_sp0 + si_p * sp_step
        if sx_p < xmid - 3.0:
            L.extend([
                f'  (dl-rect "BEARING_STOPPER" {sx_p - 1.0:.3f} {yC_bot + 0.3:.3f} {sx_p + 1.0:.3f} {yC_bot + 2.1:.3f})',
                f'  (dl-solid3 "BEARING_STOPPER" {sx_p - 0.75:.3f} {yC_bot + 0.4:.3f} {sx_p + 0.75:.3f} {yC_bot + 0.4:.3f} {sx_p:.3f} {yC_bot + 1.8:.3f})',
                f'  (dl-rect "BEARING_STOPPER" {sx_p - 1.0:.3f} {yC_top - 2.1:.3f} {sx_p + 1.0:.3f} {yC_top - 0.3:.3f})',
                f'  (dl-solid3 "BEARING_STOPPER" {sx_p - 0.75:.3f} {yC_top - 0.4:.3f} {sx_p + 0.75:.3f} {yC_top - 0.4:.3f} {sx_p:.3f} {yC_top - 1.8:.3f})',
            ])
    if x_sp0 + sp_step < xmid:
        L.append(f'  (dl-dim-h "GFC_DIM_MAIN" {x_sp0:.3f} {x_sp0 + sp_step:.3f} {yC_bot + 2.1:.3f} {yC_bot + 2.1:.3f} {yC_bot + 11.5:.3f} "{int(round(spout_sp_mm))} (TYP.)")')

    # Crash Barrier Callouts, Approach Slab, Deck Width & Carriageway Dimensions, and Radial Quarter-Cone Pitching!
    x_dw_dim = max(24.0, x_left_brk + 18.0)
    x_cw_dim = max(x_dw_dim + 24.0, x_coneC + 5.0)
    L.extend([
        f'  (dl-poly "TEXT_LABELS" (list (list {xA1_brg + 12.0:.2f} {yD_top:.3f}) (list {xA1_brg + 12.0:.2f} {yD_top + 16.0:.2f}) (list {xA1_brg + 16.5:.2f} {yD_top + 16.0:.2f})) nil)',
        f'  (dl-text "TEXT_LABELS" {xA1_brg + 17.5:.2f} {yD_top + 15.0:.2f} 2.8 "CRASH BARRIER" 0.0 0 0 0.84)',
        f'  (dl-poly "TEXT_LABELS" (list (list {xA1_brg + 12.0:.2f} {yD_bot:.3f}) (list {xA1_brg + 12.0:.2f} {yD_bot - 16.0:.2f}) (list {xA1_brg + 16.5:.2f} {yD_bot - 16.0:.2f})) nil)',
        f'  (dl-text "TEXT_LABELS" {xA1_brg + 17.5:.2f} {yD_bot - 17.0:.2f} 2.8 "CRASH BARRIER" 0.0 0 0 0.84)',
        f'  (dl-rect "CONCRETE" {x_apsL:.3f} {yD_bot:.3f} {x_aprL:.3f} {yD_top:.3f})',
        f'  (dl-text "TEXT_LABELS" {0.5 * (x_apsL + x_aprL) - 1.8:.2f} {yc:.2f} 2.65 "RCC APPROACH" 90.0 1 2 0.82)',
        f'  (dl-text "TEXT_LABELS" {0.5 * (x_apsL + x_aprL) + 2.2:.2f} {yc:.2f} 2.65 "SLAB" 90.0 1 2 0.82)',
        f'  (dl-line "CONCRETE" {x_left_brk:.2f} {yD_bot:.3f} {x_apsL:.3f} {yD_bot:.3f})',
        f'  (dl-line "CONCRETE" {x_left_brk:.2f} {yD_top:.3f} {x_apsL:.3f} {yD_top:.3f})',
        f'  (dl-line "CONCRETE" {x_left_brk:.2f} {yC_bot:.3f} {x_apsL:.3f} {yC_bot:.3f})',
        f'  (dl-line "CONCRETE" {x_left_brk:.2f} {yC_top:.3f} {x_apsL:.3f} {yC_top:.3f})',
        f'  (dl-line "CONCRETE" {x_coneC:.3f} {yD_bot - rw_top_s:.3f} {x_aprL:.3f} {yD_bot - rw_top_s:.3f})',
        f'  (dl-line "CONCRETE" {x_coneC:.3f} {yD_top + rw_top_s:.3f} {x_aprL:.3f} {yD_top + rw_top_s:.3f})',
        f'  (dl-break-v "CONCRETE_HIDDEN" {x_left_brk:.2f} {max(54.0, yD_bot - r_cone - 2.0):.2f} {min(380.0, yD_top + r_cone + 2.0):.2f})',
        f'  (dl-dim-v "GFC_DIM_MAIN" {yD_bot:.3f} {yD_top:.3f} {x_dw_dim:.2f} {x_dw_dim:.2f} {x_dw_dim:.2f} "")',
        f'  (dl-text "DIMENSIONS" {x_dw_dim + 4.8:.2f} {yc:.2f} 2.85 "DECK WIDTH" 90.0 1 0 0.85)',
        f'  (dl-dim-v "GFC_DIM_MAIN" {yC_bot:.3f} {yC_top:.3f} {x_cw_dim:.2f} {x_cw_dim:.2f} {x_cw_dim:.2f} "")',
        f'  (dl-text "DIMENSIONS" {x_cw_dim + 4.8:.2f} {yc:.2f} 2.85 "CARRIAGEWAY" 90.0 1 0 0.85)',
        # Radial Quarter Cones + Packed Boulders + Radial Slope Rays
        f'  (dl-arc "EARTH_FILTER" {x_coneC:.3f} {yD_top:.3f} {r_cone:.3f} 0.0 90.0)',
        f'  (dl-arc "EARTH_FILTER" {x_coneC:.3f} {yD_top:.3f} {r_in:.3f}   0.0 90.0)',
        f'  (dl-line "EARTH_FILTER" {x_left_brk:.2f} {yD_top + r_cone:.3f} {x_coneC:.3f} {yD_top + r_cone:.3f})',
        f'  (dl-arc "EARTH_FILTER" {x_coneC:.3f} {yD_bot:.3f} {r_cone:.3f} 270.0 360.0)',
        f'  (dl-arc "EARTH_FILTER" {x_coneC:.3f} {yD_bot:.3f} {r_in:.3f}   270.0 360.0)',
        f'  (dl-line "EARTH_FILTER" {x_left_brk:.2f} {yD_bot - r_cone:.3f} {x_coneC:.3f} {yD_bot - r_cone:.3f})',
        f'  (setq ang-d 2.0)',
        f'  (while (<= ang-d 88.0)',
        f'    (setq ar (* pi (/ ang-d 180.0)) rc1 {r_in + 1.8:.3f} rc2 {r_cone - 1.8:.3f})',
        f'    (dl-circle "HATCH" (+ {x_coneC:.3f} (* rc1 (cos ar))) (+ {yD_top:.3f} (* rc1 (sin ar))) 1.50)',
        f'    (dl-circle "HATCH" (+ {x_coneC:.3f} (* rc2 (cos (+ ar 0.025)))) (+ {yD_top:.3f} (* rc2 (sin (+ ar 0.025)))) 1.55)',
        f'    (dl-circle "HATCH" (+ {x_coneC:.3f} (* rc1 (cos ar))) (- {yD_bot:.3f} (* rc1 (sin ar))) 1.50)',
        f'    (dl-circle "HATCH" (+ {x_coneC:.3f} (* rc2 (cos (+ ar 0.025)))) (- {yD_bot:.3f} (* rc2 (sin (+ ar 0.025)))) 1.55)',
        '    (setq ang-d (+ ang-d 3.2)))',
        '  (setq ri 1)',
        '  (while (<= ri 19)',
        f'    (setq ar (* pi (/ (* ri 4.5) 180.0)) r-end (if (= (rem ri 2) 0) {r_in - 1.2:.3f} {0.58 * r_in:.3f}))',
        f'    (dl-line "HATCH" (+ {x_coneC:.3f} (* 5.0 (cos ar))) (+ {yD_top:.3f} (* 5.0 (sin ar))) (+ {x_coneC:.3f} (* r-end (cos ar))) (+ {yD_top:.3f} (* r-end (sin ar))))',
        f'    (dl-line "HATCH" (+ {x_coneC:.3f} (* 5.0 (cos ar))) (- {yD_bot:.3f} (* 5.0 (sin ar))) (+ {x_coneC:.3f} (* r-end (cos ar))) (- {yD_bot:.3f} (* r-end (sin ar))))',
        '    (setq ri (1+ ri)))',
        f'  (setq ex {x_left_brk + 5.5:.2f})',
        f'  (while (< ex {x_coneC - 2.5:.2f}) (setq elen (if (= (rem (fix (/ ex 7.2)) 2) 0) {0.82 * r_cone:.2f} {0.50 * r_cone:.2f})) (dl-line "HATCH" ex {yD_top:.3f} ex (+ {yD_top:.3f} elen)) (dl-line "HATCH" ex {yD_bot:.3f} ex (- {yD_bot:.3f} elen)) (setq ex (+ ex 7.2)))',
        f'  (dl-text "TEXT_LABELS" {x_coneC + 0.52 * r_cone:.2f} {yD_top + 6.5:.2f} 2.7 "1:1.5" 0.0 1 0 0.84)',
        f'  (dl-text "TEXT_LABELS" {x_coneC + 0.52 * r_cone:.2f} {yD_bot - 9.8:.2f} 2.7 "1:1.5" 0.0 1 0 0.84)',
        f'  (dl-poly "TEXT_LABELS" (list (list {x_coneC + 0.72 * r_cone:.2f} {yD_bot - 0.35 * r_cone:.2f}) (list {xA1_brg + 18.0:.2f} 135.0) (list {xA1_brg + 23.0:.2f} 135.0)) nil)',
        f'  (dl-text "TEXT_LABELS" {xA1_brg + 24.0:.2f} 135.8 2.8 "RCC RETAINING WALL" 0.0 0 0 0.84)',
        f'  (dl-text "TEXT_LABELS" {xA1_brg + 24.0:.2f} 131.6 2.8 "(TYP.)" 0.0 0 0 0.84)',
        # Section 1-1 Cut Markers
        f'  (dl-line "SECTION_CENTER" {xmid + 48.0:.2f} {yD_top + 14.0:.2f} {xmid + 48.0:.2f} {yD_top + 36.0:.2f})',
        f'  (dl-solid3 "SECTION_CENTER" {xmid + 48.0:.2f} {yD_top + 36.0:.2f} {xmid + 48.0:.2f} {yD_top + 27.0:.2f} {xmid + 57.0:.2f} {yD_top + 31.5:.2f})',
        f'  (dl-text "VIEW_TITLES" {xmid + 58.5:.2f} {yD_top + 28.0:.2f} 6.8 "1" 0.0 0 0 0.88)',
        f'  (dl-line "SECTION_CENTER" {xmid + 48.0:.2f} {yD_bot - 36.0:.2f} {xmid + 48.0:.2f} {yD_bot - 14.0:.2f})',
        f'  (dl-solid3 "SECTION_CENTER" {xmid + 48.0:.2f} {yD_bot - 36.0:.2f} {xmid + 48.0:.2f} {yD_bot - 27.0:.2f} {xmid + 57.0:.2f} {yD_bot - 31.5:.2f})',
        f'  (dl-text "VIEW_TITLES" {xmid + 58.5:.2f} {yD_bot - 35.0:.2f} 6.8 "1" 0.0 0 0 0.88)',
        # Right Half Bottom Plan: A2 Foundation Raft + Cap + Solid Return Walls
        f'  (dl-rect "CONCRETE" {xF_L:.3f} {yD_bot:.3f} {xF_R:.3f} {yD_top:.3f})',
        f'  (dl-line "CONCRETE" {xC_L:.3f} {yD_bot:.3f} {xC_L:.3f} {yD_top:.3f})',
        f'  (dl-line "CONCRETE" {xA2_dwL:.3f} {yD_bot:.3f} {xA2_dwL:.3f} {yD_top:.3f})',
        f'  (dl-line "CONCRETE" {xC_R:.3f} {yD_bot:.3f} {xC_R:.3f} {yD_top:.3f})',
        f'  (dl-line "CONCRETE" {xC_R:.3f} {yD_bot + rw_bot_s:.3f} {xF_R:.3f} {yD_bot + rw_bot_s:.3f})',
        f'  (dl-line "CONCRETE" {xC_R:.3f} {yD_top - rw_bot_s:.3f} {xF_R:.3f} {yD_top - rw_bot_s:.3f})',
        f'  (dl-dim-v "GFC_DIM_MAIN" {yD_bot:.3f} {yD_top:.3f} {xF_L:.3f} {xF_L:.3f} {xF_L - 11.5:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xF_L:.3f} {xC_L:.3f} {yD_bot:.3f} {yD_bot:.3f} {yD_bot - 10.5:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xC_L:.3f} {xC_R:.3f} {yD_bot:.3f} {yD_bot:.3f} {yD_bot - 10.5:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xC_R:.3f} {xF_R:.3f} {yD_bot:.3f} {yD_bot:.3f} {yD_bot - 10.5:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_MAIN" {xF_L:.3f} {xF_R:.3f} {yD_bot - 10.5:.2f} {yD_bot - 10.5:.2f} {yD_bot - 19.5:.2f} "")',
        f'  (dl-poly "TEXT_LABELS" (list (list {xC_R + 12.0:.2f} {yD_top:.3f}) (list {xC_R + 12.0:.2f} {yD_top + 28.0:.2f}) (list {xC_R + 18.0:.2f} {yD_top + 28.0:.2f})) nil)',
        f'  (dl-arrow "TEXT_LABELS" {xC_R + 12.0:.2f} {yD_top + 5.0:.2f} {xC_R + 12.0:.2f} {yD_top:.3f} 2.2 0.75)',
        f'  (dl-text "TEXT_LABELS" {xC_R + 19.0:.2f} {yD_top + 28.6:.2f} 2.8 "RCC SOLID RETURN WALL" 0.0 0 0 0.84)',
        f'  (dl-text "TEXT_LABELS" {xC_R + 19.0:.2f} {yD_top + 24.4:.2f} 2.8 "(TYP.)" 0.0 0 0 0.84)',
        f'  (dl-title-ul {xmid:.2f} 78.5 6.5 "PLAN" "(SCALE 1:{nom_sc})")',
        ")",
    ])

    # =========================================================================
    # 3. DYNAMIC GIRDER CROSS SECTIONS (`AT SUPPORT` & `AT MID SPAN`, 1:50)
    # =========================================================================
    cx1, cx2 = 696.0, 775.0
    yb = 255.0
    yt = yb + g_depth_mm / sc_cs
    yt_lip = yt - tf_lip_mm / sc_cs
    yt_ch = yt_lip - tf_ch_mm / sc_cs
    yb_lip = yb + bf_lip_mm / sc_cs
    yb_ch = yb_lip + bf_ch_mm / sc_cs
    hw_tf = 0.5 * tf_w_mm / sc_cs
    hw_bf = 0.5 * bf_w_mm / sc_cs
    hw_wb = 0.5 * web_mm / sc_cs

    L.extend([
        "\n(defun dl-draw-param-girder-sections ()",
        # AT SUPPORT
        f'  (dl-poly "CONCRETE" (list (list {cx1 - hw_bf:.3f} {yb:.3f}) (list {cx1 + hw_bf:.3f} {yb:.3f}) (list {cx1 + hw_bf:.3f} {yt_lip - 0.85:.3f}) (list {cx1 + hw_tf:.3f} {yt_lip:.3f}) (list {cx1 + hw_tf:.3f} {yt:.3f}) (list {cx1 - hw_tf:.3f} {yt:.3f}) (list {cx1 - hw_tf:.3f} {yt_lip:.3f}) (list {cx1 - hw_bf:.3f} {yt_lip - 0.85:.3f})) T)',
        f'  (dl-dim-h "GFC_DIM_50" {cx1 - hw_tf:.3f} {cx1 + hw_tf:.3f} {yt:.3f} {yt:.3f} {yt + 8.0:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_50" {cx1 - hw_bf:.3f} {cx1 + hw_bf:.3f} {yb:.3f} {yb:.3f} {yb - 8.5:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yt_lip:.3f} {yt:.3f} {cx1 + hw_tf:.3f} {cx1 + hw_tf:.3f} {cx1 + hw_tf + 6.5:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yb:.3f} {yt:.3f} {cx1 + hw_bf:.3f} {cx1 + hw_tf:.3f} {cx1 + hw_tf + 15.5:.2f} "")',
        f'  (dl-title-ul {cx1:.2f} 232.0 4.6 "AT SUPPORT" "")',
        # AT MID SPAN
        f'  (dl-poly "CONCRETE" (list (list {cx2 - hw_bf:.3f} {yb:.3f}) (list {cx2 + hw_bf:.3f} {yb:.3f}) (list {cx2 + hw_bf:.3f} {yb_lip:.3f}) (list {cx2 + hw_wb:.3f} {yb_ch:.3f}) (list {cx2 + hw_wb:.3f} {yt_ch:.3f}) (list {cx2 + hw_tf:.3f} {yt_lip:.3f}) (list {cx2 + hw_tf:.3f} {yt:.3f}) (list {cx2 - hw_tf:.3f} {yt:.3f}) (list {cx2 - hw_tf:.3f} {yt_lip:.3f}) (list {cx2 - hw_wb:.3f} {yt_ch:.3f}) (list {cx2 - hw_wb:.3f} {yb_ch:.3f}) (list {cx2 - hw_bf:.3f} {yb_lip:.3f})) T)',
        f'  (dl-dim-h "GFC_DIM_50" {cx2 - hw_tf:.3f} {cx2 + hw_tf:.3f} {yt:.3f} {yt:.3f} {yt + 8.0:.2f} "")',
        f'  (dl-dim-h "GFC_DIM_50" {cx2 - hw_wb:.3f} {cx2 + hw_wb:.3f} {0.5 * (yb_ch + yt_ch):.3f} {0.5 * (yb_ch + yt_ch):.3f} {0.5 * (yb_ch + yt_ch):.3f} "")',
        f'  (dl-dim-h "GFC_DIM_50" {cx2 - hw_bf:.3f} {cx2 + hw_bf:.3f} {yb:.3f} {yb:.3f} {yb - 8.5:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yb:.3f}     {yb_lip:.3f} {cx2 + hw_bf:.3f} {cx2 + hw_bf:.3f} {cx2 + hw_tf + 8.5:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yb_lip:.3f} {yb_ch:.3f}  {cx2 + hw_bf:.3f} {cx2 + hw_wb:.3f} {cx2 + hw_tf + 4.0:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yb_ch:.3f}  {yt_ch:.3f}  {cx2 + hw_wb:.3f} {cx2 + hw_wb:.3f} {cx2 + hw_tf + 8.5:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yt_ch:.3f}  {yt_lip:.3f} {cx2 + hw_wb:.3f} {cx2 + hw_tf:.3f} {cx2 + hw_tf + 4.0:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yt_lip:.3f} {yt:.3f}     {cx2 + hw_tf:.3f} {cx2 + hw_tf:.3f} {cx2 + hw_tf + 8.5:.2f} "")',
        f'  (dl-dim-v "GFC_DIM_50" {yb:.3f}     {yt:.3f}     {cx2 + hw_bf:.3f} {cx2 + hw_tf:.3f} {cx2 + hw_tf + 19.5:.2f} "")',
        f'  (dl-title-ul {cx2:.2f} 232.0 4.6 "AT MID SPAN" "")',
        f'  (dl-title-ul 740.0 219.5 5.2 "{_esc(sec_grp_lbl)}" "")',
        f'  (dl-title-ul 740.0 210.5 4.8 "(FOR {span_exp_mm/1000.0:g}m. SPAN)" "(SCALE 1:50)")',
        ")",
        """
(defun dl-draw-standard-gad-legend ( / xl yl leg-items cy row)
  (setq xl 702.0 yl 545.0)
  (dl-text "VIEW_TITLES" xl yl 5.5 "LEGEND:-" 0.0 0 0 0.88)
  (dl-line "VIEW_TITLES" xl (- yl 1.2) (+ xl 41.0) (- yl 1.2))
  (setq leg-items
    (list
      '("F.R.L" "FINISHED ROAD LEVEL")
      '("H.F.L" "HIGH FLOOD LEVEL")
      '("C/L"   "CENTER LINE")
      '("LVL."  "LEVEL")
      '("TYP."  "TYPICAL")
      '("THK."  "THICKNESS")
      '("C/C"   "CENTER TO CENTER")
      '("G.L"   "GROUND LEVEL")
      '("LBL."  "LOWEST BED LEVEL")
      '("M.S.L" "MAXIMUM SCOUR LEVEL")
      '("MIN."  "MINIMUM")
      '("FDN."  "FOUNDING LEVEL")
      '("EXP."  "EXPANSION")
      '("BRG."  "BEARING")
      '("FX"    "FIX BEARING")
      '("FR"    "FREE BEARING")
      '("LHS"   "LEFT HAND SIDE")
      '("RHS"   "RIGHT HAND SIDE")
      '("D/S"   "DOWNSTREAM")
      '("U/S"   "UPSTREAM")
    )
  )
  (setq cy (- yl 8.5))
  (foreach row leg-items
    (if (= (car row) "C/L")
      (dl-cl-symbol "NOTES" xl (+ cy 0.8) 2.8)
      (dl-text "NOTES" xl cy 2.85 (car row) 0.0 0 0 0.82)
    )
    (dl-text "NOTES" (+ xl 28.0) cy 2.85 ":" 0.0 0 0 0.82)
    (dl-text "NOTES" (+ xl 36.5) cy 2.85 (cadr row) 0.0 0 0 0.82)
    (setq cy (- cy 6.45))
  )
)""",
        "",
        "(defun c:GADSH1 ()",
        '  (setvar "CMDECHO" 0) (setvar "OSMODE" 0) (setvar "FILLMODE" 1) (setvar "LWDISPLAY" 0)',
        f'  (dl-setup-layers-and-styles \'(("GFC_DIM_MAIN" {sc:.4f}) ("GFC_DIM_50" {sc_cs:.4f})))',
        "  (dl-draw-param-elevation)",
        "  (dl-draw-param-plan)",
        "  (dl-draw-param-girder-sections)",
        "  (dl-draw-standard-gad-legend)",
        "  (dl-draw-custom-titleblock)",
        '  (setvar "CLAYER" "0") (command "_.ZOOM" "_E") (princ)',
        ")",
        "(defun c:DLSD () (c:GADSH1))",
        "(princ)\n",
    ])

    out_dir.mkdir(parents=True, exist_ok=True)
    lsp_path = out_dir / f"{filename_stem}.lsp"
    lsp_path.write_text("\n".join(L), encoding="utf-8", newline="\n")
    with contextlib.redirect_stdout(sys.stderr):
        comp = verify_and_render(str(lsp_path), "GADSH1", str(out_dir))
    return {
        "ok": comp["dxf_errors"] == 0,
        "span_str": span_str,
        "deck_width_mm": int(round(deck_w_mm)),
        "n_girders": n_girders,
        "girder_depth_mm": int(round(g_depth_mm)),
        "raft_length_mm": int(round(raft_len_mm)),
        "frl_m": frl_m,
        "lsp_path": str(lsp_path),
        "dxf_path": comp["dxf_path"],
        "white_pdf": comp["white_pdf"],
        "white_png": comp["white_png"],
        "dxf_errors": comp["dxf_errors"],
        "entities": comp["entities"],
        "dims": comp["dims"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Compose 100% Parametric Consultant GAD Sheet-1 from Dummy/Handover JSON")
    ap.add_argument("handover_json", help="Path to bridge_3d_handover.json")
    ap.add_argument("out_dir", help="Output folder")
    ap.add_argument("--stem", default="CONSULTANT_GAD_SH1_FROM_DUMMY_DATA", help="Output filename stem")
    args = ap.parse_args()
    res = compose_consultant_gad_sh1(Path(args.handover_json).resolve(), Path(args.out_dir).resolve(), filename_stem=args.stem)
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
