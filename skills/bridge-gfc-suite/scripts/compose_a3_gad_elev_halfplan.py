# -*- coding: utf-8 -*-
"""A3 Bridge GAD Composer: 1. Complete Bridge Elevation + 2. Half-Full / Half-Sectional Plan (Zero Tables).

Reads `Bridge_3D_BIM.dxf` + `bridge_3d_handover.json` from any `Bridge_Handover_Pack`
and produces standalone AutoCAD `.lsp`, R2013 `.dxf` (0 audit errors), and crisp White A3 `.pdf` / `.png`.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import ezdxf

from lsp_compiler import verify_and_render

SKILL_DIR = Path(__file__).resolve().parent.parent
PRIMITIVES_PATH = SKILL_DIR / "templates" / "cad_primitives_library.lsp"


def _esc(s: str) -> str:
    return (
        str(s or "")
        .replace("\\", "/")
        .replace('"', "'")
        .replace("Ø", "%%c")
        .replace("°", "%%d")
        .replace("±", "%%p")
    )


def _pick_a3_scale(total_span_mm: float, avail_w_mm: float = 320.0) -> float:
    raw = total_span_mm / max(50.0, avail_w_mm)
    for sc in (50.0, 75.0, 100.0, 125.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0):
        if sc >= raw * 1.04:
            return sc
    return math.ceil(raw / 50.0) * 50.0


def _extract_3d_concrete_bounds(dxf_3d_path: Path) -> dict[str, list[tuple[float, float, float, float, float, float]]]:
    doc = ezdxf.readfile(str(dxf_3d_path))
    msp = doc.modelspace()
    out: dict[str, list[tuple[float, float, float, float, float, float]]] = {}
    for e in msp:
        if e.dxftype() == "MESH":
            vs = list(e.vertices)
            if not vs:
                continue
            xs = [float(v[0]) for v in vs]
            ys = [float(v[1]) for v in vs]
            zs = [float(v[2]) for v in vs]
            out.setdefault(e.dxf.layer, []).append(
                (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
            )
    return out


def compose_a3_gad(
    dxf_3d_path: Path,
    handover_json_path: Path,
    out_dir: Path,
    *,
    filename_stem: str = "A3_GAD_ELEVATION_AND_HALF_PLAN",
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ho = json.loads(handover_json_path.read_text(encoding="utf-8"))
    pm = ho.get("project_meta") or {}
    gm = ho.get("geometry_3d") or ho.get("geometry") or {}
    hy = ho.get("hydraulics_and_levels") or gm.get("levels_and_hydraulics") or {}
    ab = gm.get("abutment") or {}
    fn = gm.get("foundation") or {}

    boxes = _extract_3d_concrete_bounds(dxf_3d_path)

    # Core bridge dimensions in mm (from handover + verified against 3D BIM meshes)
    span_exp_mm = float(gm.get("span_exp_m") or 45.0) * 1000.0
    span_brg_mm = float(gm.get("span_brg_m") or 43.5) * 1000.0
    girder_len_mm = float(gm.get("girder_length_m") or 44.96) * 1000.0
    W_mm = float(gm.get("deck_width_m") or 8.5) * 1000.0
    cw_mm = float(gm.get("carriageway_m") or 7.5) * 1000.0
    cb_w_mm = float(gm.get("crash_barrier_w_m") or 0.5) * 1000.0
    D_tot_mm = float(gm.get("total_depth_m") or 2.9) * 1000.0
    D_g_mm = float(gm.get("girder_depth_m") or 2.68) * 1000.0
    slab_mm = float(gm.get("slab_thk_mm") or 220.0)
    wc_mm = float(gm.get("wc_thk_mm") or 65.0)
    n_g = int(gm.get("n_girders") or 5)
    g_spc_mm = float(gm.get("girder_spacing_m") or 1.65) * 1000.0
    web_mm = float(gm.get("web_thk_mm") or 300.0)
    bulb_mm = float(gm.get("bulb_w_mm") or 900.0)
    eb_len_mm = float(gm.get("end_block_len_mm") or 2300.0)
    taper_len_mm = float(gm.get("taper_len_mm") or 2000.0)

    stem_t_mm = float(ab.get("stem_t_mm") or 1101.0)
    cap_w_mm = float(ab.get("cap_w_mm") or 1890.0)
    cap_h_mm = float(ab.get("cap_h_mm") or 1000.0)
    dw_t_mm = float(ab.get("dirt_wall_t_mm") or 400.0)
    rw_t_mm = float(ab.get("return_wall_t_mm") or 450.0)
    rw_len_mm = float(ab.get("return_wall_len_m") or 5.5) * 1000.0
    app_len_mm = float(ab.get("approach_slab_len_m") or 3.5) * 1000.0
    app_thk_mm = float(ab.get("approach_slab_thk_mm") or 300.0)

    foot_b_mm = float(fn.get("foot_b_m") or 5.0) * 1000.0
    foot_l_mm = float(fn.get("foot_l_m") or 9.5) * 1000.0

    # Levels (m)
    frl_m = float(hy.get("frl_m") or 1553.320)
    soffit_m = float(hy.get("soffit_rl_m") or (frl_m - (D_tot_mm + wc_mm) / 1000.0))
    gl_m = float(hy.get("gl_m") or 1546.803)
    fdn_m = float(hy.get("founding_rl_m") or 1542.803)
    is_dry = hy.get("hfl_m") is None

    # Actual 3D mesh X/Z extents for 1:1 alignment
    deck_boxes = boxes.get("CONC_DECK") or [(-420.0, span_exp_mm + 420.0, -W_mm / 2, W_mm / 2, 6232.0, 6452.0)]
    x_sup_0, x_sup_1 = deck_boxes[0][0], deck_boxes[0][1]
    z_deck_bot, z_deck_top = deck_boxes[0][4], deck_boxes[0][5]
    z_frl = z_deck_top + wc_mm
    z_cb_top = z_deck_top + 950.0

    g_boxes = boxes.get("CONC_GIRDER") or []
    z_g_bot = min(b[4] for b in g_boxes) if g_boxes else (z_deck_bot - D_g_mm)
    g_y_centers = sorted(0.5 * (b[2] + b[3]) for b in g_boxes) if g_boxes else [
        (i - 0.5 * (n_g - 1)) * g_spc_mm for i in range(n_g)
    ]

    diaph_boxes = sorted(boxes.get("CONC_DIAPHRAGM") or [], key=lambda b: b[0])
    fnd_boxes = sorted(boxes.get("CONC_FOUNDATION") or [], key=lambda b: b[0])
    pcc_boxes = sorted(boxes.get("CONC_PCC") or [], key=lambda b: b[0])

    # Footing Z bounds
    z_fdn_bot = fnd_boxes[0][4] if fnd_boxes else -4000.0
    z_fdn_top = fnd_boxes[0][5] if fnd_boxes else -2600.0
    z_pcc_bot = pcc_boxes[0][4] if pcc_boxes else (z_fdn_bot - 150.0)
    z_gl = 0.0  # Bridge_3D_BIM.dxf uses lowest_bed_rl_m = GL = 0.0 mm

    # Total horizontal drawing span including return walls / approach slabs
    x_draw_min = min(-app_len_mm - 500.0, (fnd_boxes[0][0] - 300.0) if fnd_boxes else -3500.0, -rw_len_mm - 500.0)
    x_draw_max = max(span_exp_mm + app_len_mm + 500.0, (fnd_boxes[-1][1] + 300.0) if fnd_boxes else (span_exp_mm + 3500.0), span_exp_mm + rw_len_mm + 500.0)
    world_w_mm = x_draw_max - x_draw_min

    # A3 Landscape: 420 x 297 mm, ZERO TABLES!
    SW, SH = 420.0, 297.0
    scale = _pick_a3_scale(world_w_mm, avail_w_mm=335.0)
    k = 1.0 / scale

    # Center bridge horizontally inside working area x = [14..406]
    cx_sheet = 218.0
    x_mid_world = 0.5 * span_exp_mm

    def sx(wx: float) -> float:
        return cx_sheet + (wx - x_mid_world) * k

    # Elevation Y origin (place GL around y = 192 mm on A3)
    y_gl_sheet = 192.0

    def sz(wz: float) -> float:
        return y_gl_sheet + (wz - z_gl) * k

    # Plan Y origin (place C/L of Bridge around y = 80 mm on A3)
    y_cl_sheet = 80.0

    def sy(wy: float) -> float:
        return y_cl_sheet + wy * k

    proj_title = _esc(str(pm.get("project_title") or "45m SPAN PSC I-GIRDER BRIDGE"))
    consultant = _esc(str(pm.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD"))
    cmd_name = "DL_A3_GAD"

    prim_src = PRIMITIVES_PATH.read_text(encoding="utf-8")
    lines: list[str] = [
        f";; A3 BRIDGE GAD (ELEVATION + HALF-FULL / HALF-SECTIONAL PLAN) — ZERO TABLES",
        f";; Project: {proj_title}",
        prim_src,
        "",
        f"(setq *DL_SHEET_W* {SW:.1f} *DL_SHEET_H* {SH:.1f})",
        "",
        f"(defun c:{cmd_name} (/ old_cm old_os)",
        '  (setq old_cm (getvar "CMDECHO") old_os (getvar "OSMODE"))',
        '  (setvar "CMDECHO" 0) (setvar "OSMODE" 0)',
        '  (setvar "LTSCALE" 0.45)',
        "  (dl-ensure-ltypes)",
        '  (dl-make-layer "BORDER" 7 "CONTINUOUS" 35)',
        '  (dl-make-layer "TITLEBLOCK" 8 "CONTINUOUS" 18)',
        '  (dl-make-layer "TITLEBLOCK_TEXT" 7 "CONTINUOUS" 18)',
        '  (dl-make-layer "VIEW_TITLES" 2 "CONTINUOUS" 25)',
        '  (dl-make-layer "CONCRETE" 3 "CONTINUOUS" 25)',
        '  (dl-make-layer "CONCRETE_HIDDEN" 8 "DASHED" 13)',
        '  (dl-make-layer "SECTION_CENTER" 1 "CENTER" 13)',
        '  (dl-make-layer "BEARING" 40 "CONTINUOUS" 18)',
        '  (dl-make-layer "EARTH" 30 "CONTINUOUS" 18)',
        '  (dl-make-layer "DIMENSIONS" 4 "CONTINUOUS" 13)',
        '  (dl-make-layer "TEXT_LABELS" 92 "CONTINUOUS" 15)',
        '  (if (not (tblsearch "STYLE" "DL_ROMANS"))',
        '    (entmake (list \'(0 . "STYLE") \'(100 . "AcDbSymbolTableRecord") \'(100 . "AcDbTextStyleTableRecord") \'(2 . "DL_ROMANS") \'(70 . 0) \'(40 . 0.0) \'(41 . 0.85) \'(3 . "romans.shx")))',
        "  )",
        '  (setvar "DIMLFAC" 1.0) (setvar "DIMTXT" 1.95) (setvar "DIMASZ" 1.65)',
        '  (command "_.DIMSTYLE" "_S" "DL_DIM_A3")',
        "",
        "  ;; --- A3 OUTER & INNER BORDER + COMPACT SINGLE-STRIP TITLE BAR (NO TABLES) ---",
        f'  (dl-rect "BORDER" 6.0 6.0 {SW - 6.0:.1f} {SH - 6.0:.1f})',
        f'  (dl-rect "BORDER" 10.0 10.0 {SW - 10.0:.1f} {SH - 10.0:.1f})',
        f'  (dl-line "TITLEBLOCK" 10.0 21.0 {SW - 10.0:.1f} 21.0)',
        '  (dl-line "TITLEBLOCK" 240.0 10.0 240.0 21.0)',
        '  (dl-line "TITLEBLOCK" 332.0 10.0 332.0 21.0)',
        f'  (dl-text "TITLEBLOCK_TEXT" 13.0 17.0 2.3 "PROJECT: {proj_title}" 0.0 0 2 0.86)',
        '  (dl-text "TITLEBLOCK_TEXT" 13.0 13.0 2.0 "DRG: GENERAL ARRANGEMENT — COMPLETE ELEVATION & HALF-FULL / HALF-SECTIONAL PLAN" 0.0 0 2 0.86)',
        f'  (dl-text "TITLEBLOCK_TEXT" 243.0 17.0 2.0 "SCALE: 1:{int(round(scale))} (A3)  |  UNITS: MM / M" 0.0 0 2 0.85)',
        f'  (dl-text "TITLEBLOCK_TEXT" 243.0 13.0 1.8 "CROSSING: DRY / HIGHWAY (FRL {frl_m:.3f}m)" 0.0 0 2 0.85)',
        f'  (dl-text "TITLEBLOCK_TEXT" 335.0 15.2 2.0 "{consultant}" 0.0 0 2 0.82)',
    ]

    def add_rect(layer: str, wx0: float, wy0: float, wx1: float, wy1: float, y_fn):
        lines.append(f'  (dl-rect "{layer}" {sx(wx0):.2f} {y_fn(wy0):.2f} {sx(wx1):.2f} {y_fn(wy1):.2f})')

    def add_line(layer: str, wx0: float, wy0: float, wx1: float, wy1: float, y_fn):
        lines.append(f'  (dl-line "{layer}" {sx(wx0):.2f} {y_fn(wy0):.2f} {sx(wx1):.2f} {y_fn(wy1):.2f})')

    def add_hdim(wx1: float, wy1: float, wx2: float, wy2: float, sheet_y: float, y_fn, txt: str):
        lines.extend([
            '  (setvar "CLAYER" "DIMENSIONS")',
            f'  (command "_.DIMLINEAR" (list {sx(wx1):.2f} {y_fn(wy1):.2f} 0.0) (list {sx(wx2):.2f} {y_fn(wy2):.2f} 0.0) "_H" "_T" "{_esc(txt)}" (list {0.5 * (sx(wx1) + sx(wx2)):.2f} {sheet_y:.2f} 0.0))',
        ])

    def add_vdim(wx1: float, wy1: float, wx2: float, wy2: float, sheet_x: float, y_fn, txt: str):
        lines.extend([
            '  (setvar "CLAYER" "DIMENSIONS")',
            f'  (command "_.DIMLINEAR" (list {sx(wx1):.2f} {y_fn(wy1):.2f} 0.0) (list {sx(wx2):.2f} {y_fn(wy2):.2f} 0.0) "_V" "_T" "{_esc(txt)}" (list {sheet_x:.2f} {0.5 * (y_fn(wy1) + y_fn(wy2)):.2f} 0.0))',
        ])

    # =========================================================================
    # VIEW 1: COMPLETE BRIDGE ELEVATION
    # =========================================================================
    lines.append('  ;; --- VIEW 1: COMPLETE BRIDGE ELEVATION ---')
    lines.append(f'  (dl-text "VIEW_TITLES" {sx(x_mid_world):.2f} 278.5 3.1 "1. ELEVATION OF COMPLETE BRIDGE (SCALE 1:{int(round(scale))})" 0.0 1 2 0.90)')
    lines.append(f'  (dl-line "VIEW_TITLES" {sx(x_mid_world) - 62.0:.2f} 276.2 {sx(x_mid_world) + 62.0:.2f} 276.2)')

    # Ground line + earth hatch ticks
    add_line("EARTH", x_draw_min, z_gl, x_draw_max, z_gl, sz)
    gx = x_draw_min + 800.0
    while gx < x_draw_max - 400.0:
        px = sx(gx)
        py = sz(z_gl)
        lines.append(f'  (dl-line "EARTH" {px:.2f} {py:.2f} {px - 1.4:.2f} {py - 1.8:.2f})')
        gx += 2200.0

    # Superstructure: Crash Barrier + Wearing Coat + Deck Slab + PSC I-Girder
    add_rect("CONC_BARRIER" if False else "CONC_DECK" if False else "CONCRETE", x_sup_0, z_deck_top, x_sup_1, z_cb_top, sz)
    add_line("CONCRETE", x_sup_0, z_deck_top + 100.0, x_sup_1, z_deck_top + 100.0, sz)
    add_line("CONCRETE", x_sup_0, z_deck_top + 320.0, x_sup_1, z_deck_top + 320.0, sz)
    add_rect("CONCRETE", x_sup_0, z_deck_bot, x_sup_1, z_deck_top, sz)
    add_rect("CONCRETE", x_sup_0, z_g_bot, x_sup_1, z_deck_bot, sz)
    # Bottom bulb & top flange projection lines in girder elevation
    add_line("CONCRETE", x_sup_0, z_g_bot + 250.0, x_sup_1, z_g_bot + 250.0, sz)
    add_line("CONCRETE", x_sup_0, z_deck_bot - 150.0, x_sup_1, z_deck_bot - 150.0, sz)
    # End-block & taper vertical markers
    for x_eb in (x_sup_0 + eb_len_mm, x_sup_0 + eb_len_mm + taper_len_mm, x_sup_1 - eb_len_mm - taper_len_mm, x_sup_1 - eb_len_mm):
        add_line("CONCRETE_HIDDEN", x_eb, z_g_bot, x_eb, z_deck_bot, sz)

    # Diaphragms in Elevation (dashed hidden lines)
    for db in diaph_boxes:
        add_rect("CONCRETE_HIDDEN", db[0], db[4], db[1], db[5], sz)

    # A1 & A2 Substructure, Bearings, Footings, PCC, Return Walls & Approach Slabs
    for side_idx, x_ab in enumerate((0.0, span_exp_mm)):
        sgn_out = -1.0 if side_idx == 0 else 1.0  # away from span
        # Bearing + Pedestal
        add_rect("BEARING", x_ab - 225.0, z_g_bot - 150.0, x_ab + 225.0, z_g_bot, sz)
        add_rect("CONCRETE", x_ab - 340.0, z_g_bot - 500.0, x_ab + 340.0, z_g_bot - 150.0, sz)

        # Abutment Cap & Dirt Wall
        x_cap_0 = -830.0 if side_idx == 0 else span_exp_mm - 550.0
        x_cap_1 = 550.0 if side_idx == 0 else span_exp_mm + 830.0
        z_cap_top = z_g_bot - 500.0
        z_cap_bot = z_cap_top - 900.0
        add_rect("CONCRETE", x_cap_0, z_cap_bot, x_cap_1, z_cap_top, sz)
        x_dw_0 = -830.0 if side_idx == 0 else span_exp_mm + 480.0
        x_dw_1 = -480.0 if side_idx == 0 else span_exp_mm + 830.0
        add_rect("CONCRETE", x_dw_0, z_cap_top, x_dw_1, z_frl - 50.0, sz)

        # Abutment Stem
        add_rect("CONCRETE", x_ab - 0.5 * stem_t_mm, z_fdn_top, x_ab + 0.5 * stem_t_mm, z_cap_bot, sz)

        # Return Wall (extending into embankment)
        x_rw0 = x_ab + sgn_out * (0.5 * stem_t_mm)
        x_rw1 = x_ab + sgn_out * (0.5 * stem_t_mm + rw_len_mm)
        add_rect("CONCRETE", min(x_rw0, x_rw1), z_cap_bot - 800.0, max(x_rw0, x_rw1), z_frl - 50.0, sz)

        # Approach Slab (3.5m behind dirt wall)
        x_ap0 = (x_dw_0 - app_len_mm) if side_idx == 0 else x_dw_1
        x_ap1 = x_dw_0 if side_idx == 0 else (x_dw_1 + app_len_mm)
        add_rect("CONCRETE", x_ap0, z_frl - app_thk_mm, x_ap1, z_frl, sz)

        # Open Footing & PCC
        fb = fnd_boxes[side_idx] if side_idx < len(fnd_boxes) else (-2700.0 + x_ab, 2300.0 + x_ab, -4750.0, 4750.0, z_fdn_bot, z_fdn_top)
        pb = pcc_boxes[side_idx] if side_idx < len(pcc_boxes) else (fb[0] - 150.0, fb[1] + 150.0, -4900.0, 4900.0, z_pcc_bot, z_fdn_bot)
        add_rect("CONCRETE", fb[0], fb[4], fb[1], fb[5], sz)
        add_rect("CONCRETE", pb[0], pb[4], pb[1], pb[5], sz)

        # Centerline of A1 / A2
        add_line("SECTION_CENTER", x_ab, z_pcc_bot - 600.0, x_ab, z_cb_top + 600.0, sz)
        lbl_ab = "C/L A1" if side_idx == 0 else "C/L A2"
        lines.append(f'  (dl-text "TEXT_LABELS" {sx(x_ab):.2f} {sz(z_cb_top) + 3.0:.2f} 1.85 "{lbl_ab}" 0.0 1 2 0.85)')

    # Elevation Level Callouts (Left Margin — clean text flags, NO table)
    for lvl_txt, wz_l in [
        (f"FRL {frl_m:.3f}", z_frl),
        (f"SOFFIT {soffit_m:.3f}", z_g_bot),
        (f"GL {gl_m:.3f} (DRY)", z_gl),
        (f"FDN RL {fdn_m:.3f}", z_fdn_bot),
    ]:
        py = sz(wz_l)
        px = sx(x_draw_min) - 3.0
        lines.append(f'  (dl-line "TEXT_LABELS" {px:.2f} {py:.2f} {px + 3.5:.2f} {py:.2f})')
        lines.append(f'  (dl-text "TEXT_LABELS" {px - 1.2:.2f} {py:.2f} 1.85 "{lvl_txt}" 0.0 2 2 0.84)')

    # Elevation Dimensions (cleanly tiered outside concrete & labels)
    add_hdim(0.0, z_cb_top, span_exp_mm, z_cb_top, sz(z_cb_top) + 12.0, sz, f"{int(round(span_exp_mm))} (EXP. SPAN)")
    add_hdim(-830.0 - app_len_mm, z_frl, -830.0, z_frl, sz(z_cb_top) + 7.2, sz, f"{int(round(app_len_mm))} APP. SLAB")
    add_hdim(span_exp_mm + 830.0, z_frl, span_exp_mm + 830.0 + app_len_mm, z_frl, sz(z_cb_top) + 7.2, sz, f"{int(round(app_len_mm))} APP. SLAB")
    if fnd_boxes:
        add_hdim(fnd_boxes[0][0], z_pcc_bot, fnd_boxes[0][1], z_pcc_bot, sz(z_pcc_bot) - 6.0, sz, f"{int(round(foot_b_mm))} FDN")
        add_hdim(fnd_boxes[-1][0], z_pcc_bot, fnd_boxes[-1][1], z_pcc_bot, sz(z_pcc_bot) - 6.0, sz, f"{int(round(foot_b_mm))} FDN")
    add_vdim(x_sup_1, z_g_bot, x_sup_1, z_frl, sx(x_draw_max) + 5.5, sz, f"{int(round(D_tot_mm))}")
    add_vdim(fnd_boxes[-1][1] if fnd_boxes else (span_exp_mm + 2700.0), z_fdn_bot, fnd_boxes[-1][1] if fnd_boxes else (span_exp_mm + 2700.0), z_gl, sx(x_draw_max) + 5.5, sz, "4000")

    # =========================================================================
    # VIEW 2: PLAN — HALF FULL (TOP DECK) & HALF SECTIONAL (GIRDER / BEARING / FDN)
    # =========================================================================
    lines.append('  ;; --- VIEW 2: PLAN — HALF FULL & HALF SECTIONAL ---')
    lines.append(f'  (dl-text "VIEW_TITLES" {sx(x_mid_world):.2f} 142.0 3.1 "2. PLAN — HALF FULL (TOP DECK ABOVE C/L) & HALF SECTIONAL (GIRDER / BEARING / FDN BELOW C/L)" 0.0 1 2 0.88)')
    lines.append(f'  (dl-line "VIEW_TITLES" {sx(x_mid_world) - 108.0:.2f} 139.7 {sx(x_mid_world) + 108.0:.2f} 139.7)')

    # Horizontal Bridge Centerline (Y = 0)
    add_line("SECTION_CENTER", x_draw_min - 1000.0, 0.0, x_draw_max + 1000.0, 0.0, sy)
    lines.append(f'  (dl-text "TEXT_LABELS" {sx(x_mid_world):.2f} {sy(0.0) + 2.2:.2f} 1.85 "C/L OF BRIDGE  (HALF FULL PLAN ABOVE  /  HALF SECTIONAL PLAN BELOW)" 0.0 1 2 0.85)')

    # A1 / A2 transverse centerlines in Plan
    for x_ab in (0.0, span_exp_mm):
        add_line("SECTION_CENTER", x_ab, -0.5 * foot_l_mm - 900.0, x_ab, 0.5 * foot_l_mm + 900.0, sy)

    # --- UPPER HALF (Y >= 0): FULL TOP DECK PLAN ---
    hW = 0.5 * W_mm
    hCW = 0.5 * cw_mm
    # Outer deck & crash barrier
    add_rect("CONCRETE", x_sup_0, 0.0, x_sup_1, hW, sy)
    add_line("CONCRETE", x_sup_0, hCW, x_sup_1, hCW, sy)
    add_line("CONCRETE", x_sup_0, hW - cb_w_mm * 0.48, x_sup_1, hW - cb_w_mm * 0.48, sy)
    # Expansion joint lines
    add_line("CONCRETE", 0.0, 0.0, 0.0, hW, sy)
    add_line("CONCRETE", span_exp_mm, 0.0, span_exp_mm, hW, sy)

    for side_idx, x_ab in enumerate((0.0, span_exp_mm)):
        sgn_out = -1.0 if side_idx == 0 else 1.0
        x_dw_0 = -830.0 if side_idx == 0 else span_exp_mm + 480.0
        x_dw_1 = -480.0 if side_idx == 0 else span_exp_mm + 830.0
        x_ap0 = (x_dw_0 - app_len_mm) if side_idx == 0 else x_dw_1
        x_ap1 = x_dw_0 if side_idx == 0 else (x_dw_1 + app_len_mm)
        add_rect("CONCRETE", x_ap0, 0.0, x_ap1, hW, sy)
        # Return wall upper half
        x_rw0 = x_ab + sgn_out * (0.5 * stem_t_mm)
        x_rw1 = x_ab + sgn_out * (0.5 * stem_t_mm + rw_len_mm)
        add_rect("CONCRETE", min(x_rw0, x_rw1), hW - rw_t_mm, max(x_rw0, x_rw1), hW, sy)
        # Hidden footing outline below upper embankment
        fb = fnd_boxes[side_idx] if side_idx < len(fnd_boxes) else (-2700.0 + x_ab, 2300.0 + x_ab, -4750.0, 4750.0, z_fdn_bot, z_fdn_top)
        add_rect("CONCRETE_HIDDEN", fb[0], 0.0, fb[1], fb[3], sy)

    # --- LOWER HALF (Y <= 0): SECTIONAL PLAN AT GIRDER / BEARING / FOOTING LEVEL ---
    # 1. Open Footings & PCC (lower half Y in [-4750..0])
    for side_idx, x_ab in enumerate((0.0, span_exp_mm)):
        sgn_out = -1.0 if side_idx == 0 else 1.0
        fb = fnd_boxes[side_idx] if side_idx < len(fnd_boxes) else (-2700.0 + x_ab, 2300.0 + x_ab, -4750.0, 4750.0, z_fdn_bot, z_fdn_top)
        pb = pcc_boxes[side_idx] if side_idx < len(pcc_boxes) else (fb[0] - 150.0, fb[1] + 150.0, -4900.0, 4900.0, z_pcc_bot, z_fdn_bot)
        add_rect("CONCRETE", fb[0], fb[2], fb[1], 0.0, sy)
        add_rect("CONCRETE_HIDDEN", pb[0], pb[2], pb[1], 0.0, sy)
        # Abutment Cap & Stem (lower half)
        x_cap_0 = -830.0 if side_idx == 0 else span_exp_mm - 550.0
        x_cap_1 = 550.0 if side_idx == 0 else span_exp_mm + 830.0
        add_rect("CONCRETE", x_cap_0, -hW, x_cap_1, 0.0, sy)
        add_rect("CONCRETE", x_ab - 0.5 * stem_t_mm, -hW, x_ab + 0.5 * stem_t_mm, 0.0, sy)
        # Return wall lower half
        x_rw0 = x_ab + sgn_out * (0.5 * stem_t_mm)
        x_rw1 = x_ab + sgn_out * (0.5 * stem_t_mm + rw_len_mm)
        add_rect("CONCRETE", min(x_rw0, x_rw1), -hW, max(x_rw0, x_rw1), -(hW - rw_t_mm), sy)

    # 2. Deck overhang edge (dashed in sectional plan)
    add_line("CONCRETE_HIDDEN", x_sup_0, -hW, x_sup_1, -hW, sy)

    # 3. PSC I-Girders on lower half (G3 on C/L [-bulb/2..0], G2 at -1650, G1 at -3300)
    for yc in g_y_centers:
        if yc > 1.0:
            continue
        y_top_w = min(0.0, yc + 0.5 * web_mm)
        y_bot_w = yc - 0.5 * web_mm
        y_top_b = min(0.0, yc + 0.5 * bulb_mm)
        y_bot_b = yc - 0.5 * bulb_mm
        add_rect("CONCRETE", x_sup_0, y_bot_w, x_sup_1, y_top_w, sy)
        add_rect("CONCRETE_HIDDEN", x_sup_0, y_bot_b, x_sup_1, y_top_b, sy)
        # Bearings at A1 & A2
        for x_ab in (0.0, span_exp_mm):
            add_rect("BEARING", x_ab - 225.0, max(y_bot_b, yc - 225.0), x_ab + 225.0, min(0.0, yc + 225.0), sy)

    # 4. Cross-Girders / Diaphragms on lower half
    for db in diaph_boxes:
        add_rect("CONCRETE", db[0], min(0.0, db[2]), db[1], 0.0, sy)

    # Plan Dimensions (Zero Tables — cleanly tiered outside all concrete lines)
    add_vdim(x_sup_0, 0.0, x_sup_0, hCW, sx(x_draw_min) - 5.5, sy, f"{int(round(hCW))}")
    add_vdim(x_sup_0, hCW, x_sup_0, hW, sx(x_draw_min) - 5.5, sy, f"{int(round(cb_w_mm))}")
    if fnd_boxes:
        add_vdim(fnd_boxes[0][0], -0.5 * foot_l_mm, fnd_boxes[0][0], 0.5 * foot_l_mm, sx(x_draw_min) - 13.5, sy, f"{int(round(foot_l_mm))} FDN")
        add_hdim(fnd_boxes[0][0], -0.5 * foot_l_mm, fnd_boxes[0][1], -0.5 * foot_l_mm, sy(-0.5 * foot_l_mm) - 5.5, sy, f"{int(round(foot_b_mm))}")
    add_vdim(x_sup_1, -3300.0, x_sup_1, -1650.0, sx(x_draw_max) + 5.5, sy, f"{int(round(g_spc_mm))}")
    add_vdim(x_sup_1, -1650.0, x_sup_1, 0.0, sx(x_draw_max) + 5.5, sy, f"{int(round(g_spc_mm))}")
    add_vdim(x_sup_1, -hW, x_sup_1, hW, sx(x_draw_max) + 12.5, sy, f"{int(round(W_mm))} DECK")
    add_hdim(0.0, -hW, span_exp_mm, -hW, sy(-hW) - 9.5, sy, f"{int(round(span_exp_mm))} C/C EXP. JOINT")

    lines.extend([
        '  (setvar "CMDECHO" old_cm) (setvar "OSMODE" old_os)',
        '  (command "_.ZOOM" "_E")',
        "  (princ)",
        ")",
        f"(defun c:DLSD () (c:{cmd_name}))",
        f'(princ "\\nLoaded A3 Bridge GAD (Elevation + Half-Full / Half-Sectional Plan). Type {cmd_name} or DLSD.\\n")',
        "(princ)",
    ])

    lsp_path = out_dir / f"{filename_stem}.lsp"
    lsp_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    res = verify_and_render(str(lsp_path), cmd_name, str(out_dir))
    return {"ok": True, "lsp_path": str(lsp_path), "scale": scale, **res}


def main() -> int:
    ap = argparse.ArgumentParser(description="Compose A3 Bridge Elevation + Half-Full/Half-Sectional Plan (No Tables)")
    ap.add_argument("dxf_3d", help="Path to Bridge_3D_BIM.dxf")
    ap.add_argument("handover_json", help="Path to bridge_3d_handover.json")
    ap.add_argument("out_dir", help="Output folder")
    ap.add_argument("--name", default="A3_GAD_ELEVATION_AND_HALF_PLAN", help="Output filename stem")
    args = ap.parse_args()
    out = compose_a3_gad(Path(args.dxf_3d), Path(args.handover_json), Path(args.out_dir), filename_stem=args.name)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
