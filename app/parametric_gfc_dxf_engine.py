"""100% Parametric 5-Sheet Formal 2D AutoCAD R2018 (`.dxf`) Final Output Engine (`SH01..SH05`).

Generates NHAI / MoRTH / State PWD / ASTRA-grade Good-For-Construction (GFC) sheets for ANY bridge in
Design Line Smart Bridge:
  • SH01 (`GAD-1`): Longitudinal Sectional Elevation A-A, True-Skew Split Plan, 3-Row Datum Band & Hydraulic/Support Tables
  • SH02 (`GAD-2`): Typical Deck Cross-Section (All 6 Bridge Families), Transverse Pier View, Member/Splice Detail & IRC:83 Bearings
  • SH03 (`RC-201`): Superstructure & Deck Slab Detailing (Rebar / PT Cable Profile / Steel Shear Studs) + IS:2502 Vector BBS
  • SH04 (`RC-202`): Pier, Pier-Cap & Pedestal Reinforcement (or Approach Slab & Diaphragm R/F for 1-Span) + IS:2502 Vector BBS
  • SH05 (`RC-203`): Concentric Abutment, Corbel-Safe Dirt-Wall, Return-Wall Corner, Foundation & Pile R/F + Master Steel Summary
"""
from __future__ import annotations

import csv
import io
import json
import math
import zipfile
from pathlib import Path
from typing import Any

from gfc_engine.formal_cad import FormalCadSheet

from app.cad_style_ssot import enforce_cad_dxf_standards
from .gfc_live_rebar_overlay import slice_live_rebar_section_into_vp
from .parametric_gfc_context import (
    UnifiedBridgeGFCContext,
    ViewPort2D,
    auto_deoverlap_sheet_texts,
    choose_clean_scale,
    clamped_pile_xs,
    draw_pcc_broken_around_piles,
    extract_unified_gfc_context,
    footing_profile_poly,
    footing_top_mat_poly,
    format_scale_ratio,
    pick_bbs_mark_note,
    summarize_context_steel,
)
from .parametric_gfc_sheets_ext import (
    build_parametric_sh06_foundation,
    build_parametric_sh07_deck_cross_girder,
    build_parametric_sh08_misc_master_bbs,
    build_parametric_sh09_specialist_super,
)
from .parametric_gfc_sheets_shop import (
    build_parametric_sh10_shuttering_dims,
    build_parametric_sh11_endblock_bursting,
    build_parametric_sh12_cross_girders_jacking,
    build_parametric_sh13_bearing_articulation,
    build_parametric_sh14_abutment_shuttering,
    build_parametric_sh15_returnwall_stoppers_laps,
)

SHEET_CATALOG: list[dict[str, str]] = [
    {"id": "SH01", "code": "GAD-101", "short": "SH01 · GAD-1 (Elevation & Plan)", "title": "GENERAL ARRANGEMENT DRAWING (SHEET 1 OF 2) - ELEVATION & PLAN"},
    {"id": "SH02", "code": "GAD-102", "short": "SH02 · GAD-2 (Sections & Bearings)", "title": "GENERAL ARRANGEMENT DRAWING (SHEET 2 OF 2) - CROSS-SECTIONS & BEARINGS"},
    {"id": "SH03", "code": "RC-201", "short": "SH03 · Superstructure R/F + BBS", "title": "SUPERSTRUCTURE & DECK SLAB DETAILING + SCHEDULE OF REINFORCEMENT"},
    {"id": "SH04", "code": "RC-202", "short": "SH04 · Pier & Cap R/F + BBS", "title": "PIER, PIER-CAP & ARTICULATION REINFORCEMENT + BBS SCHEDULE"},
    {"id": "SH05", "code": "RC-203", "short": "SH05 · Abutment & Return-Wall R/F", "title": "ABUTMENT, DIRT-WALL & RETURN-WALL REINFORCEMENT + BBS"},
    {"id": "SH06", "code": "RC-204", "short": "SH06 · Foundation Setting-Out & R/F", "title": "FOUNDATION SETTING-OUT PLAN, PILE/OPEN/WELL R/F & K-89 LEVELS + BBS"},
    {"id": "SH07", "code": "RC-205", "short": "SH07 · Deck Split Plan & Cross-Girder", "title": "DECK SLAB (HALF TOP/BOT PLAN) & END CROSS-GIRDER (100T JACKING) R/F + BBS"},
    {"id": "SH08", "code": "RC-206", "short": "SH08 · Misc Details & Master BBS", "title": "CRASH BARRIER, APPROACH SLAB, PEDESTAL MESH, EXP. JOINT & MASTER BBS"},
    {"id": "SH09", "code": "ST-207", "short": "SH09 · PT Cables / Steel / Truss / Ld", "title": "SPECIALIST SUPERSTRUCTURE SHEET (PT CABLES / STEEL SPLICE / TRUSS / CURTAILMENT)"},
    {"id": "SH10", "code": "SD-208", "short": "SH10 · Superstructure Shuttering & Camber", "title": "SUPERSTRUCTURE SHUTTERING, 3-ZONE CONCRETE GEOMETRY & PRE-CAMBER"},
    {"id": "SH11", "code": "PT-209", "short": "SH11 · 1:15 End-Block & M1/m1 Meshes", "title": "1:15 END-BLOCK ANCHORAGE, T20 SPIRALS, M1/m1 BURSTING MESHES & SEC A-D + BBS"},
    {"id": "SH12", "code": "XG-210", "short": "SH12 · End & Int. Cross-Girder Jack-Up", "title": "END CROSS-GIRDER (HYDRAULIC JACK-UP DEEP-BEAM) & INT. CROSS-GIRDER R/F + BBS"},
    {"id": "SH13", "code": "BRG-211", "short": "SH13 · Bearings (FX/TG/LG/FR) & LC1-LC5", "title": "BEARING ARTICULATION PLAN (FX/TG/LG/FR), LC-1..LC-5 SCHEDULE & PEDESTALS"},
    {"id": "SH14", "code": "AB-212", "short": "SH14 · Abutment Shuttering & Stoppers", "title": "ABUTMENT SHUTTERING GEOMETRY, TAPERED FOOTING, PEDESTAL RLs & STOPPERS"},
    {"id": "SH15", "code": "RW-213", "short": "SH15 · 2D Return Wall & M30-M55 Laps", "title": "2D PLATE RETURN WALL R/F, SEC E-E/G-G, SEISMIC STOPPERS & IRC:112 LAP TABLE + BBS"},
]


# =============================================================================
# SHARED SUB-DRAWING HELPERS (FOUNDATION, SUPERSTRUCTURE SPAN, TABLES)
# =============================================================================
def _draw_foundation_elev(
    vp: ViewPort2D,
    cx_u: float,
    cap_top_v: float,
    cap_w: float,
    cap_h: float,
    pile_dia: float,
    n_long: int,
    trunc_pile_h: float,
    kind: str,
    well_d: float = 5500.0,
    *,
    well_inner_d: float = 0.0,
    n_wells: int = 1,
    well_len_mm: float = 0.0,
    pile_len_mm: float = 0.0,
    pile_pitch_mm: float = 0.0,
    footing_profile: str = "sloped",
    edge_h_mm: float = 0.0,
    stem_w_mm: float = 0.0,
    is_transverse: bool = False,
) -> float:
    """Draw Pile-Cap + Bored Piles (with broken PCC, break lines & L callout), Open/Raft Footing (`flat`/`sloped`/`stepped`),
    or Hollow Steining Well Caisson (single or twin wells, 37-deg curb & break line) in Elevation.
    Returns bottom-most local `v` coordinate.
    """
    cap_bot_v = cap_top_v - cap_h
    if kind == "well":
        nw = max(1, int(n_wells or 1))
        w_in = (
            float(well_inner_d)
            if (0.0 < float(well_inner_d or 0.0) < well_d - 300.0)
            else max(1200.0, well_d - 2.0 * max(650.0, 0.14 * well_d))
        )
        st_t = 0.5 * (well_d - w_in)
        if is_transverse and nw >= 2:
            step_w = max(well_d + 600.0, min(well_d + 1400.0, (cap_w - well_d) / max(1, nw - 1))) if cap_w > nw * well_d else (well_d + 800.0)
            well_xs = [cx_u - 0.5 * (nw - 1) * step_w + k * step_w for k in range(nw)]
            w_cap = max(cap_w, (nw - 1) * step_w + well_d + 600.0)
        else:
            well_xs = [cx_u]
            w_cap = max(cap_w, well_d + 600.0)
        vp.rect(cx_u - 0.5 * w_cap, cap_bot_v, cx_u + 0.5 * w_cap, cap_top_v, layer="FOUNDATION")
        well_vis_h = max(3800.0, trunc_pile_h)
        well_bot = cap_bot_v - well_vis_h
        is_trunc_w = (well_len_mm <= 0.0) or (well_vis_h < well_len_mm - 500.0)
        curb_h_v = min(1100.0, max(600.0, 0.24 * well_vis_h))
        for wx in well_xs:
            vp.rect(wx - 0.5 * well_d, well_bot, wx + 0.5 * well_d, cap_bot_v, layer="FOUNDATION")
            vp.rect(wx - 0.5 * w_in, well_bot + curb_h_v, wx + 0.5 * w_in, cap_bot_v - 450.0, layer="CONC_HIDDEN")
            # 37-deg well curb cutting-edge bevel at base
            vp.line((wx - 0.5 * well_d, well_bot), (wx - 0.5 * w_in, well_bot + curb_h_v), layer="FOUNDATION")
            vp.line((wx + 0.5 * well_d, well_bot), (wx + 0.5 * w_in, well_bot + curb_h_v), layer="FOUNDATION")
            if is_trunc_w:
                vp.break_line_h(wx, cap_bot_v - 0.48 * well_vis_h, 0.5 * well_d)
            vp.line((wx, well_bot - 300.0), (wx, cap_top_v + 300.0), layer="CENTERLINE")
        if well_len_mm > 0.0:
            w_tag = f"{nw}x L={well_len_mm/1000.0:.1f}m" if (nw >= 2 and not is_transverse) else f"L={well_len_mm/1000.0:.1f}m"
            vp.text(well_xs[-1] + 0.5 * well_d + vp.sh.p(0.8) / vp.zoom, cap_bot_v - 0.34 * well_vis_h, w_tag,
                    height_paper=0.96, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
        return well_bot - 300.0

    if kind in ("open", "raft"):
        eff_stem_w = float(stem_w_mm) if (stem_w_mm and float(stem_w_mm) > 0.0) else max(1200.0, 0.32 * cap_w)
        eh = float(edge_h_mm) if (edge_h_mm and float(edge_h_mm) > 0.0) else max(600.0, 0.52 * cap_h)
        pts = footing_profile_poly(
            cx_u - 0.5 * cap_w,
            cx_u + 0.5 * cap_w,
            cap_bot_v,
            cap_top_v,
            eh,
            cx_u - 0.5 * eff_stem_w,
            cx_u + 0.5 * eff_stem_w,
            footing_profile=footing_profile,
        )
        vp.poly(pts, layer="FOUNDATION", closed=True)
        vp.pcc_stipple_rect(cx_u - 0.5 * cap_w - 150.0, cap_bot_v - 150.0, cx_u + 0.5 * cap_w + 150.0, cap_bot_v)
        return cap_bot_v - 200.0

    # Bored Cast-in-Situ Piles with broken 150mm PCC, 75mm cap embedment (IS:2911 Cl. 6.12.7), break symbols & L annotation
    vp.rect(cx_u - 0.5 * cap_w, cap_bot_v, cx_u + 0.5 * cap_w, cap_top_v, layer="FOUNDATION")
    xs = clamped_pile_xs(cx_u, cap_w, pile_dia, n_long, pitch_mm=pile_pitch_mm)
    r_p = 0.5 * pile_dia
    draw_pcc_broken_around_piles(vp, cx_u - 0.5 * cap_w - 150.0, cx_u + 0.5 * cap_w + 150.0, cap_bot_v - 150.0, cap_bot_v, xs, r_p)
    p_bot = cap_bot_v - trunc_pile_h
    for px in xs:
        vp.line((px - r_p, p_bot), (px - r_p, cap_bot_v + 75.0), layer="PILE_OUTLINE")
        vp.line((px + r_p, p_bot), (px + r_p, cap_bot_v + 75.0), layer="PILE_OUTLINE")
        vp.line((px - r_p, cap_bot_v + 75.0), (px + r_p, cap_bot_v + 75.0), layer="CONC_HIDDEN")
        vp.line((px, p_bot - 220.0), (px, cap_bot_v + 320.0), layer="CENTERLINE")
        vp.break_line_h(px, p_bot, r_p)
    if pile_len_mm > 0.0:
        vp.text(xs[-1] + r_p + vp.sh.p(0.8) / vp.zoom, cap_bot_v - 0.52 * trunc_pile_h, f"L={pile_len_mm/1000.0:.1f}m",
                height_paper=0.96, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
    return p_bot - 250.0


def _draw_table(sh: FormalCadSheet, x0_p: float, y_top_p: float, title: str,
                col_widths_p: list[float], rows: list[list[str]], row_h_p: float = 4.6, header_first: bool = False) -> float:
    """Render crisp consultant schedule table in paper coordinates; returns next free `y_paper`."""
    x0 = sh.p(x0_p)
    yc = sh.p(y_top_p)
    tot_w = sh.p(sum(col_widths_p))
    sh.text((x0, yc), title, height_paper=1.65, layer="TITLE_TEXT")
    sh.line((x0, yc - sh.p(0.55)), (x0 + tot_w, yc - sh.p(0.55)), layer="DIM_LINE")
    yc -= sh.p(1.7)
    rh = sh.p(row_h_p)
    for r_i, r_vals in enumerate(rows):
        sh.rect(x0, yc - rh, x0 + tot_w, yc, layer="BBS_FRAME")
        cx = x0
        is_hdr = header_first and (r_i == 0)
        for c_i, (wp, val) in enumerate(zip(col_widths_p, r_vals)):
            cw = sh.p(wp)
            if c_i > 0:
                sh.line((cx, yc - rh), (cx, yc), layer="BBS_FRAME")
            max_ch = max(4, int(wp / 1.02))
            s_val = str(val)[:max_ch]
            if is_hdr or len(col_widths_p) > 2:
                sh.text((cx + 0.5 * cw, yc - 0.5 * rh), s_val, height_paper=1.18 if len(col_widths_p) > 2 else 1.24,
                        layer="TITLE_TEXT" if is_hdr else "TEXT_NOTE", align="MIDDLE")
            else:
                sh.text((cx + sh.p(1.1), yc - 0.5 * rh), s_val, height_paper=1.22,
                        layer="TEXT_MAIN" if c_i == 0 else "TEXT_NOTE", align="MIDDLE_LEFT")
            cx += cw
        yc -= rh
    return yc / sh.S


# =============================================================================
# SHEET SH01: GAD-1 — LONGITUDINAL SECTIONAL ELEVATION, SKEW PLAN & SCHEDULES
# =============================================================================
def build_parametric_sh01_gad1(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    ap_ext = max(1400.0, ctx.approach_slab_len_mm) + (2400.0 if ctx.family == "box_culvert" else 1400.0)
    trunc_pile_h = min(4200.0, 0.32 * max(ctx.pier_pile_len_mm, ctx.abut_pile_len_mm))
    brg_stack = float(ctx.ped_thk_mm + ctx.brg_thk_mm)
    has_above_truss = (ctx.bridge_type == "truss" and bool(ctx.truss_spec_mm.get("through", True)))
    if has_above_truss:
        v_top_super = float(ctx.truss_spec_mm.get("height_mm") or 7000.0)
    elif ctx.bridge_type == "arch":
        v_top_super = float(ctx.longspan_spec_mm.get("sag_mm") or 18000.0) + float(ctx.longspan_spec_mm.get("arch_rib_b_mm") or 1150.0)
    elif ctx.bridge_type in ("cs", "extra", "susp"):
        v_top_super = float(ctx.longspan_spec_mm.get("hp_above_deck_mm") or 18000.0)
    else:
        v_top_super = ctx.barrier_h_mm

    if ctx.family == "box_culvert":
        v_fnd_bot = -(ctx.super_depth_mm + 2000.0)
    else:
        v_pier_fnd_d = (ctx.frl_m - ctx.pier_fnd_top_rl_m) * 1000.0 if ctx.geometry_3d_synced else (ctx.frl_m - ctx.lowest_bed_rl_m) * 1000.0
        v_abut_fnd_d = (ctx.frl_m - ctx.abut_fnd_top_rl_m) * 1000.0 if (ctx.geometry_3d_synced or abs(ctx.abut_fnd_top_rl_m) > 1e-4) else (ctx.frl_m - ctx.bank_gl_m) * 1000.0 + 1200.0
        v_sc_d = ((ctx.frl_m - min(ctx.pier_scour_rl_m, ctx.abut_scour_rl_m)) * 1000.0 + 1800.0) if ctx.is_river else 0.0
        v_fnd_bot = -max(
            v_pier_fnd_d + ctx.pier_cap_fnd_h_mm + (trunc_pile_h if ctx.pier_found_kind in ("pile", "well") else 450.0),
            v_abut_fnd_d + ctx.abut_cap_fnd_h_mm + (trunc_pile_h if ctx.abut_found_kind in ("pile", "well") else 450.0),
            v_sc_d,
        )
    elev_h_mm = (v_top_super + 900.0) - v_fnd_bot
    plan_h_mm = ctx.deck_w_mm + abs(ctx.tan_skew) * ctx.total_len_mm * 0.35 + 4800.0

    s_raw = max(
        (ctx.total_len_mm + 2.0 * ap_ext) / 212.0,
        elev_h_mm / 84.0,
        plan_h_mm / 66.0,
    )
    S = choose_clean_scale(s_raw, min_scale=50.0, max_scale=2000.0)
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-GAD-101", sheet_no="01 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "GENERAL ARRANGEMENT DRAWING (SHEET 1 OF 2) - ELEVATION, SKEW PLAN & SCHEDULES",
        scale_label=f"1 : {int(round(S))}",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    # ---- VIEW 1: LONGITUDINAL SECTIONAL ELEVATION A-A ----
    cx_paper = 152.0
    above_extra_p = max(0.0, (v_top_super - ctx.barrier_h_mm) / S)
    oy_frl_paper = max(210.0, 250.0 - min(38.0, above_extra_p))
    vp1 = ViewPort2D(sh, cx_paper=cx_paper, oy_paper=oy_frl_paper, view_scale=S)
    u0 = -0.5 * ctx.total_len_mm  # Bridge starts at u0, ends at +0.5*total_len_mm
    v_dim_top = max(ctx.barrier_h_mm, v_top_super)

    if ctx.family == "box_culvert":
        bc = ctx.box_culvert_mm
        ts, tb, tw, hc, fill_h, hn = bc["ts_mm"], bc["tb_mm"], bc["tw_mm"], bc["cell_h_mm"], bc["fill_mm"], bc["haunch_mm"]
        w_barrel = ctx.total_len_mm + 2.0 * tw
        ub0, ub1 = -0.5 * w_barrel, +0.5 * w_barrel
        v_top_slab = -fill_h
        v_soffit = v_top_slab - ts
        v_invert = v_soffit - hc
        v_raft_bot = v_invert - tb

        # Outer Box Barrel + Cells + 45-deg Corner Haunches
        vp1.rect(ub0, v_raft_bot, ub1, v_top_slab, layer="CONC_SECTION")
        vp1.pcc_stipple_rect(ub0 - 150.0, v_raft_bot - 150.0, ub1 + 150.0, v_raft_bot)
        if fill_h > 20.0:
            vp1.rect(ub0, v_top_slab, ub1, 0.0, layer="FILTER_MEDIA")
        vp1.rect(ub0, 0.0, ub1, ctx.wc_thk_mm, layer="WEARING_COAT")
        vp1.rect(ub0, ctx.wc_thk_mm, ub1, ctx.barrier_h_mm, layer="CRASH_BARRIER")

        cur_u = ub0 + tw
        for c_i in range(ctx.n_spans):
            cw_c = ctx.spans_mm[c_i]
            cell_pts = [
                (cur_u, v_invert + hn), (cur_u + hn, v_invert),
                (cur_u + cw_c - hn, v_invert), (cur_u + cw_c, v_invert + hn),
                (cur_u + cw_c, v_soffit - hn), (cur_u + cw_c - hn, v_soffit),
                (cur_u + hn, v_soffit), (cur_u, v_soffit - hn),
            ]
            vp1.poly(cell_pts, layer="CONC_OUTLINE", closed=True)
            vp1.text(cur_u + 0.5 * cw_c, 0.5 * (v_invert + v_soffit), f"CELL-{c_i+1}", height_paper=1.35, align="MIDDLE")
            cur_u += cw_c + tw

        # Approach Slabs + Stepped Curtain Walls + Aprons on Both Sides (EXPERIENCE.md #11!)
        for sgn in (-1.0, +1.0):
            ue = ub1 if sgn > 0 else ub0
            ua_end = ue + sgn * max(2500.0, ctx.approach_slab_len_mm)
            vp1.rect(min(ue, ua_end), -ctx.approach_slab_thk_mm, max(ue, ua_end), 0.0, layer="APPROACH_SLAB")
            vp1.pcc_stipple_rect(min(ue, ua_end), -ctx.approach_slab_thk_mm - 100.0, max(ue, ua_end), -ctx.approach_slab_thk_mm)
            u_apron = ue + sgn * 2200.0
            vp1.rect(min(ue, u_apron), v_raft_bot, max(ue, u_apron), v_invert, layer="FOUNDATION")
            cw_pts = [
                (u_apron, v_invert),
                (u_apron + sgn * 450.0, v_invert),
                (u_apron + sgn * 450.0, v_raft_bot - 1650.0),
                (u_apron - sgn * 350.0, v_raft_bot - 1650.0),
                (u_apron - sgn * 350.0, v_raft_bot - 950.0),
                (u_apron, v_raft_bot - 950.0),
            ]
            vp1.poly(cw_pts, layer="FOUNDATION", closed=True)
        v_bot_drawn = v_raft_bot - 1850.0
    else:
        # Girder / Slab / PSC Box / Steel Composite / Truss / Arch / Long-Span Bridge (K-249 per-span depths & stepped piers!)
        span_specs_g = getattr(ctx, "span_specs_meta", None) or []
        span_depths_g = [
            float(span_specs_g[si].get("D_tot_mm") or ctx.super_depth_mm) if si < len(span_specs_g) else float(ctx.super_depth_mm)
            for si in range(ctx.n_spans)
        ]
        v_soffit = -max(span_depths_g) if span_depths_g else -ctx.super_depth_mm
        v_cap_top = v_soffit - brg_stack
        v_abut_cap_bot = v_cap_top - ctx.abut_cap_h_mm
        v_abut_fnd_top = v_abut_cap_bot - ctx.abut_stem_h_mm
        ped_h_half = 0.5 * ctx.ped_size_mm
        brg_h_half = 0.5 * ctx.brg_size_mm

        # Abutments A1 & A2 (1:1 Concentric with per-side A1/A2 GL & founding RLs, scour-safe deep pile break & foundation kind!)
        v_scour_a_el = -(ctx.frl_m - ctx.abut_scour_rl_m) * 1000.0
        v_bot_drawn = v_abut_fnd_top - ctx.abut_cap_fnd_h_mm - 500.0
        for ab_lbl, u_sup, sgn in [("A1", u0, -1.0), ("A2", u0 + ctx.total_len_mm, +1.0)]:
            v_soff_ab = -span_depths_g[0 if ab_lbl == "A1" else (ctx.n_spans - 1)]
            v_cap_top_ab = v_soff_ab - brg_stack
            v_abut_cap_bot_ab = v_cap_top_ab - ctx.abut_cap_h_mm
            u_brg = u_sup  # Exact 3D chainage station (`A1` at `0`, `A2` at `total_len` with girder end overhang!)
            am_i = (ctx.abut_site_meta or {}).get(ab_lbl) or {}
            if am_i.get("fnd_top_rl_m") is not None:
                v_abut_fnd_top_i = -(ctx.frl_m - float(am_i["fnd_top_rl_m"])) * 1000.0
            elif am_i.get("founding_rl_m") is not None and ctx.abut_found_kind in ("open", "raft"):
                v_abut_fnd_top_i = -(ctx.frl_m - (float(am_i["founding_rl_m"]) + ctx.abut_cap_fnd_h_mm / 1000.0)) * 1000.0
            else:
                v_abut_fnd_top_i = v_abut_fnd_top
            v_abut_fnd_top_i = min(v_abut_cap_bot_ab - 1200.0, max(v_abut_cap_bot_ab - 18000.0, v_abut_fnd_top_i))
            fl_ab_i = float(am_i.get("founding_rl_m") if am_i.get("founding_rl_m") is not None else ctx.abut_founding_rl_m)
            ab_pile_len_i = float(am_i.get("pile_len_m") or (ctx.abut_pile_len_mm / 1000.0)) * 1000.0
            ab_well_len_i = float(am_i.get("well_len_m") or (ctx.abut_well_len_mm / 1000.0)) * 1000.0
            ab_real_len_i = ab_pile_len_i if ctx.abut_found_kind == "pile" else ab_well_len_i
            req_sc_ab = (
                max(0.0, (v_abut_fnd_top_i - ctx.abut_cap_fnd_h_mm) - (v_scour_a_el - 1400.0))
                if (ctx.is_river and ctx.abut_found_kind in ("pile", "well") and fl_ab_i < ctx.abut_scour_rl_m and not am_i.get("abut_outside_river"))
                else 0.0
            )
            trunc_ab_i = max(trunc_pile_h, min(ab_real_len_i, req_sc_ab))

            vp1.line((u_brg, v_fnd_bot - 400.0), (u_brg, v_dim_top + sh.p(16.0) / vp1.zoom), layer="CENTERLINE")
            gx, _ = vp1.pt(u_brg, 0.0)
            sh.grid_bubble(gx, sh.p(281.5), ab_lbl, radius_paper=2.35)

            f_bot = _draw_foundation_elev(
                vp1, u_brg, v_abut_fnd_top_i, ctx.abut_cap_fnd_w_mm, ctx.abut_cap_fnd_h_mm,
                ctx.abut_pile_dia_mm, ctx.abut_pile_n_long, trunc_ab_i, ctx.abut_found_kind,
                ctx.abut_well_outer_d_mm,
                well_inner_d=ctx.abut_well_inner_d_mm,
                n_wells=ctx.abut_n_wells,
                well_len_mm=ab_well_len_i,
                pile_len_mm=ab_pile_len_i,
                pile_pitch_mm=ctx.abut_pile_pitch_long_mm,
                footing_profile=ctx.footing_profile,
                edge_h_mm=ctx.abut_foot_edge_h_mm,
                stem_w_mm=ctx.abut_stem_t_mm,
                is_transverse=False,
            )
            v_bot_drawn = min(v_bot_drawn, f_bot)

            hs = 0.5 * ctx.abut_stem_t_mm
            back_ext = max(hs + ctx.dirt_wall_t_mm, ctx.abut_cap_back_proj_mm)
            front_ext = max(hs + 120.0, ctx.abut_cap_front_proj_mm)
            vp1.rect(u_brg - hs, v_abut_fnd_top_i, u_brg + hs, v_abut_cap_bot_ab, layer="SUBSTRUCTURE")
            u_earth = u_brg + sgn * back_ext
            u_river = u_brg - sgn * front_ext
            vp1.poly([
                (u_brg + sgn * hs, v_abut_cap_bot_ab),
                (u_earth, v_abut_cap_bot_ab + 0.48 * ctx.abut_cap_h_mm),
                (u_earth, v_cap_top_ab),
                (u_river, v_cap_top_ab),
                (u_river, v_abut_cap_bot_ab + 0.48 * ctx.abut_cap_h_mm),
                (u_brg - sgn * hs, v_abut_cap_bot_ab),
            ], layer="SUBSTRUCTURE", closed=True)

            dw_out = u_earth
            dw_in = u_earth - sgn * ctx.dirt_wall_t_mm
            vp1.rect(min(dw_in, dw_out), v_cap_top_ab, max(dw_in, dw_out), ctx.wc_thk_mm, layer="SUBSTRUCTURE")
            vp1.poly([
                (dw_out, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm),
                (dw_out + sgn * 320.0, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm),
                (dw_out + sgn * 320.0, -450.0),
                (dw_out, -750.0),
            ], layer="SUBSTRUCTURE", closed=True)

            if ctx.approach_slab_len_mm > 500.0:
                ap_a, ap_b = sorted([dw_out, dw_out + sgn * ctx.approach_slab_len_mm])
                vp1.rect(ap_a, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm, ap_b, ctx.wc_thk_mm, layer="APPROACH_SLAB")
                vp1.pcc_stipple_rect(ap_a, -ctx.approach_slab_thk_mm - 100.0 + ctx.wc_thk_mm, ap_b, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm)
            fm_a, fm_b = sorted([dw_out, dw_out + sgn * 600.0])
            vp1.rect(fm_a, v_abut_fnd_top_i, fm_b, -750.0, layer="FILTER_MEDIA")
            rw_a, rw_b = sorted([dw_out, dw_out + sgn * ctx.return_wall_len_mm])
            vp1.rect(rw_a, v_abut_fnd_top_i + 900.0, rw_b, ctx.barrier_h_mm, layer="CONC_HIDDEN")

            vp1.rect(u_brg - ped_h_half, v_cap_top_ab, u_brg + ped_h_half, v_soff_ab - ctx.brg_thk_mm, layer="PEDESTAL")
            vp1.hatch_rect(u_brg - brg_h_half, v_soff_ab - ctx.brg_thk_mm, u_brg + brg_h_half, v_soff_ab, pattern="SOLID", layer="BEARING")

        # Intermediate Piers / H-Pylon Towers P1 .. P(N-1) — honors K-104/K-108 per-pier heights AND K-249 stepped transition pier caps!
        v_scour_p_el = -(ctx.frl_m - ctx.pier_scour_rl_m) * 1000.0
        v_pier_cap_bot = v_cap_top - ctx.pier_cap_h_mm
        pylon_tops: list[tuple[float, float]] = []
        pier_fl_vals = [float(pm.get("founding_rl_m")) for pm in (ctx.pier_site_meta or {}).values() if pm.get("founding_rl_m") is not None]
        pier_sh_vals = [float(pm.get("shaft_h_m")) for pm in (ctx.pier_site_meta or {}).values() if pm.get("shaft_h_m") is not None]
        has_diff_pier_fl = len(pier_fl_vals) >= 2 and (max(pier_fl_vals) - min(pier_fl_vals)) > 0.05
        has_diff_pier_h = len(pier_sh_vals) >= 2 and (max(pier_sh_vals) - min(pier_sh_vals)) > 0.05
        for p_idx in range(1, ctx.n_spans):
            up = u0 + ctx.support_x_mm[p_idx]
            p_nm = f"P{p_idx}"
            pm_i = (ctx.pier_site_meta or {}).get(p_nm) or {}
            v_soff_l_p = -span_depths_g[p_idx - 1]
            v_soff_r_p = -span_depths_g[p_idx]
            cap_step_i = float(pm_i.get("cap_step_mm") or 0.0)
            is_st_p = bool(pm_i.get("is_stepped_cap") or cap_step_i > 10.0)
            step_side_i = str(pm_i.get("step_side") or ("left" if v_soff_l_p >= v_soff_r_p else "right")).lower()
            v_cap_lo_p = min(v_soff_l_p, v_soff_r_p) - brg_stack
            v_cap_l_p = (v_cap_lo_p + cap_step_i) if (is_st_p and step_side_i == "left") else v_cap_lo_p
            v_cap_r_p = (v_cap_lo_p + cap_step_i) if (is_st_p and step_side_i == "right") else v_cap_lo_p
            v_pier_cap_bot_i = v_cap_lo_p - ctx.pier_cap_h_mm

            shaft_h_i = float(pm_i.get("shaft_h_m") or (ctx.pier_shaft_h_mm / 1000.0)) * 1000.0
            v_pier_fnd_top_i = v_pier_cap_bot_i - max(1800.0, min(shaft_h_i, 18000.0))
            pile_len_i_mm = float(pm_i.get("pile_len_m") or (ctx.pier_pile_len_mm / 1000.0)) * 1000.0
            well_len_i_mm = float(pm_i.get("well_len_m") or (ctx.pier_well_len_mm / 1000.0)) * 1000.0
            fl_p_i = float(pm_i.get("founding_rl_m") if pm_i.get("founding_rl_m") is not None else ctx.pier_founding_rl_m)
            p_real_len_i = pile_len_i_mm if ctx.pier_found_kind == "pile" else well_len_i_mm
            req_sc_p = (
                max(0.0, (v_pier_fnd_top_i - ctx.pier_cap_fnd_h_mm) - (v_scour_p_el - 1500.0))
                if (ctx.is_river and ctx.pier_found_kind in ("pile", "well") and fl_p_i < ctx.pier_scour_rl_m)
                else 0.0
            )
            trunc_pile_i = max(min(4600.0, max(1800.0, 0.30 * p_real_len_i)), min(p_real_len_i, req_sc_p))

            vp1.line((up, v_fnd_bot - 400.0), (up, v_dim_top + sh.p(16.0) / vp1.zoom), layer="CENTERLINE")
            gx, _ = vp1.pt(up, 0.0)
            sh.grid_bubble(gx, sh.p(281.5), p_nm, radius_paper=2.35)

            hs_p = 0.5 * (ctx.pier_wall_t_mm if ctx.pier_type in ("wall", "pylon") else ctx.pier_col_dia_mm)
            hc_p = 0.5 * ctx.pier_cap_w_long_mm
            if is_st_p:
                vp1.poly([
                    (up - hs_p, v_pier_cap_bot_i), (up - hc_p, v_pier_cap_bot_i + 420.0),
                    (up - hc_p, v_cap_l_p), (up, v_cap_l_p), (up, v_cap_r_p), (up + hc_p, v_cap_r_p),
                    (up + hc_p, v_pier_cap_bot_i + 420.0), (up + hs_p, v_pier_cap_bot_i),
                ], layer="SUBSTRUCTURE", closed=True)
                vp1.text(up + hc_p + sh.p(1.2) / vp1.zoom, 0.5 * (v_cap_l_p + v_cap_r_p), f"STEP +{int(cap_step_i)}", height_paper=0.92, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
            else:
                vp1.poly([
                    (up - hs_p, v_pier_cap_bot_i), (up - hc_p, v_pier_cap_bot_i + 420.0),
                    (up - hc_p, v_cap_lo_p), (up + hc_p, v_cap_lo_p),
                    (up + hc_p, v_pier_cap_bot_i + 420.0), (up + hs_p, v_pier_cap_bot_i),
                ], layer="SUBSTRUCTURE", closed=True)
            vp1.rect(up - hs_p, v_pier_fnd_top_i, up + hs_p, v_pier_cap_bot_i, layer="SUBSTRUCTURE")

            # Above-deck H-Pylon Tower Shaft for Cable-Stayed / Extradosed / Suspension Bridges!
            if ctx.bridge_type in ("cs", "extra", "susp"):
                hp_top = float(ctx.longspan_spec_mm.get("hp_above_deck_mm") or 18000.0)
                vp1.poly([
                    (up - hs_p, 0.0), (up - 0.72 * hs_p, hp_top),
                    (up + 0.72 * hs_p, hp_top), (up + hs_p, 0.0),
                ], layer="SUBSTRUCTURE", closed=True)
                pylon_tops.append((up, hp_top))

            if (not is_st_p) and (ctx.is_continuous or ctx.pier_twin_offset_mm < 50.0):
                vp1.rect(up - ped_h_half, v_cap_lo_p, up + ped_h_half, min(v_soff_l_p, v_soff_r_p) - ctx.brg_thk_mm, layer="PEDESTAL")
                vp1.hatch_rect(up - brg_h_half, min(v_soff_l_p, v_soff_r_p) - ctx.brg_thk_mm, up + brg_h_half, min(v_soff_l_p, v_soff_r_p), pattern="SOLID", layer="BEARING")
            else:
                bo_eff = max(350.0, ctx.pier_twin_offset_mm) if is_st_p else ctx.pier_twin_offset_mm
                vp1.rect(up - bo_eff - ped_h_half, v_cap_l_p, up - bo_eff + ped_h_half, v_soff_l_p - ctx.brg_thk_mm, layer="PEDESTAL")
                vp1.hatch_rect(up - bo_eff - brg_h_half, v_soff_l_p - ctx.brg_thk_mm, up - bo_eff + brg_h_half, v_soff_l_p, pattern="SOLID", layer="BEARING")
                vp1.rect(up + bo_eff - ped_h_half, v_cap_r_p, up + bo_eff + ped_h_half, v_soff_r_p - ctx.brg_thk_mm, layer="PEDESTAL")
                vp1.hatch_rect(up + bo_eff - brg_h_half, v_soff_r_p - ctx.brg_thk_mm, up + bo_eff + brg_h_half, v_soff_r_p, pattern="SOLID", layer="BEARING")

            f_bot = _draw_foundation_elev(
                vp1, up, v_pier_fnd_top_i, ctx.pier_cap_fnd_w_mm, ctx.pier_cap_fnd_h_mm,
                ctx.pier_pile_dia_mm, ctx.pier_pile_n_long, trunc_pile_i, ctx.pier_found_kind,
                ctx.well_outer_d_mm,
                well_inner_d=ctx.well_inner_d_mm,
                n_wells=ctx.pier_n_wells,
                well_len_mm=well_len_i_mm,
                pile_len_mm=pile_len_i_mm,
                pile_pitch_mm=ctx.pier_pile_pitch_long_mm,
                footing_profile=ctx.footing_profile,
                stem_w_mm=2.0 * hs_p,
                is_transverse=False,
            )
            if has_diff_pier_fl or has_diff_pier_h or pm_i.get("is_manual_depth") or pm_i.get("is_manual_pier_h"):
                fl_lbl_i = float(pm_i.get("founding_rl_m") if pm_i.get("founding_rl_m") is not None else ctx.pier_founding_rl_m)
                if has_diff_pier_h or pm_i.get("is_manual_pier_h"):
                    cap_rl_i = float(pm_i.get("fnd_top_rl_m") if pm_i.get("fnd_top_rl_m") is not None else ctx.lowest_bed_rl_m)
                    lbl_p_txt = f"{p_nm} CAP {cap_rl_i:+.2f}m | FL {fl_lbl_i:+.2f}m"
                else:
                    lbl_p_txt = f"{p_nm} FL {fl_lbl_i:+.2f}m"
                vp1.text(up, f_bot - 520.0, lbl_p_txt, height_paper=1.12, layer="LEVEL_TEXT", align="MIDDLE_CENTER")
            v_bot_drawn = min(v_bot_drawn, f_bot)

        # Superstructure Spans (Authentic Profile for ALL 12 Bridge Types + K-249 Per-Span True Depth!)
        for s_i in range(ctx.n_spans):
            us0 = u0 + ctx.support_x_mm[s_i] + (-420.0 if s_i == 0 else (0.0 if ctx.is_continuous else 0.5 * ctx.exp_gap_mm))
            us1 = u0 + ctx.support_x_mm[s_i + 1] + (420.0 if s_i == ctx.n_spans - 1 else (0.0 if ctx.is_continuous else -0.5 * ctx.exp_gap_mm))
            sp_m_g = span_specs_g[s_i] if s_i < len(span_specs_g) else {}
            bt_si = str(sp_m_g.get("type") or ctx.bridge_type).strip().lower()
            ds_si = float(sp_m_g.get("ds_mm") or ctx.slab_thk_mm)
            v_soff_si = -span_depths_g[s_i]
            vp1.rect(us0, ctx.wc_thk_mm, us1, ctx.barrier_h_mm, layer="CRASH_BARRIER")
            vp1.line((us0, ctx.barrier_h_mm - 170.0), (us1, ctx.barrier_h_mm - 170.0), layer="CRASH_BARRIER")
            vp1.rect(us0, 0.0, us1, ctx.wc_thk_mm, layer="WEARING_COAT")
            vp1.rect(us0, -ds_si, us1, 0.0, layer="CONC_OUTLINE")
            if bt_si != "slab":
                vp1.rect(us0, v_soff_si, us1, -ds_si, layer="CONC_OUTLINE")
                if bt_si == "truss":
                    th_mm = float(ctx.truss_spec_mm.get("height_mm") or 7000.0)
                    n_pan = max(4, int(ctx.truss_spec_mm.get("panels") or 8))
                    is_thr = bool(ctx.truss_spec_mm.get("through", True))
                    v_bot_ch = v_soff_si + 180.0 if is_thr else (v_soff_si - th_mm + 200.0)
                    v_top_ch = (v_bot_ch + th_mm) if is_thr else (-ds_si - 150.0)
                    vp1.line((us0, v_top_ch), (us1, v_top_ch), layer="BEARING")
                    vp1.line((us0, v_bot_ch), (us1, v_bot_ch), layer="BEARING")
                    pan_w = (us1 - us0) / n_pan
                    for kp in range(n_pan + 1):
                        up_k = us0 + kp * pan_w
                        vp1.line((up_k, v_bot_ch), (up_k, v_top_ch), layer="SECTION_MARK")
                        if kp < n_pan:
                            up_nx = us0 + (kp + 1) * pan_w
                            if kp % 2 == 0:
                                vp1.line((up_k, v_bot_ch), (up_nx, v_top_ch), layer="BEARING")
                            else:
                                vp1.line((up_k, v_top_ch), (up_nx, v_bot_ch), layer="BEARING")
                elif bt_si == "arch":
                    sag_a = float(ctx.longspan_spec_mm.get("sag_mm") or (us1 - us0) / 6.0)
                    rib_d = float(ctx.longspan_spec_mm.get("arch_rib_b_mm") or 1150.0)
                    h_sp = max(3500.0, float(ctx.longspan_spec_mm.get("hanger_sp_mm") or 10000.0))
                    pts_in, pts_out = [], []
                    for ka in range(29):
                        t_a = ka / 28.0
                        ua = us0 + t_a * (us1 - us0)
                        za = 4.0 * sag_a * t_a * (1.0 - t_a)
                        pts_in.append((ua, za))
                        pts_out.append((ua, za + rib_d))
                    vp1.poly(pts_in, layer="BEARING", closed=False)
                    vp1.poly(pts_out, layer="BEARING", closed=False)
                    n_hang = max(4, int((us1 - us0) / h_sp))
                    for kh in range(1, n_hang):
                        t_h = kh / float(n_hang)
                        uh = us0 + t_h * (us1 - us0)
                        zh = 4.0 * sag_a * t_h * (1.0 - t_h)
                        vp1.line((uh, 0.0), (uh, zh), layer="SECTION_MARK")
                elif bt_si in ("splate", "sbox"):
                    tfb = ctx.steel_spec_mm["tfb_mm"]
                    tft = ctx.steel_spec_mm["tft_mm"]
                    vp1.line((us0, v_soff_si + tfb), (us1, v_soff_si + tfb), layer="BEARING")
                    vp1.line((us0, -ds_si - tft), (us1, -ds_si - tft), layer="BEARING")
                    n_stf = max(4, int((us1 - us0) / 1800.0))
                    for k_st in range(1, n_stf):
                        ust = us0 + k_st * (us1 - us0) / n_stf
                        vp1.line((ust, v_soff_si + tfb), (ust, -ds_si - tft), layer="HATCH_FINE")
                elif bt_si in ("tbeam", "psci"):
                    vp1.line((us0 + 1400.0, v_soff_si + ctx.bulb_h_mm), (us1 - 1400.0, v_soff_si + ctx.bulb_h_mm), layer="CONC_OUTLINE")
                    vp1.line((us0 + 1000.0, -ds_si), (us0 + 1400.0, v_soff_si + ctx.bulb_h_mm), layer="CONC_OUTLINE")
                    vp1.line((us1 - 1000.0, -ds_si), (us1 - 1400.0, v_soff_si + ctx.bulb_h_mm), layer="CONC_OUTLINE")
            else:
                # Solid RCC slab spans fill down to v_soff_si directly
                vp1.rect(us0, v_soff_si, us1, 0.0, layer="CONC_OUTLINE")

        # Stay Cables (CS / Extradosed) or Main Suspension Cable + Suspenders (SUSP)
        if ctx.bridge_type in ("cs", "extra") and pylon_tops:
            n_st_side = 5 if ctx.bridge_type == "extra" else 8
            for idx_p, (up_t, hp_t) in enumerate(pylon_tops):
                sp_l_u = ctx.spans_mm[idx_p]
                sp_r_u = ctx.spans_mm[idx_p + 1] if (idx_p + 1) < len(ctx.spans_mm) else sp_l_u
                for ks in range(1, n_st_side + 1):
                    frac = ks / float(n_st_side + 1)
                    z_anc = hp_t * (0.62 + 0.34 * frac)
                    u_left_c = max(u0 + 1500.0, up_t - frac * 0.46 * sp_l_u)
                    u_right_c = min(u0 + ctx.total_len_mm - 1500.0, up_t + frac * 0.46 * sp_r_u)
                    vp1.line((up_t, z_anc), (u_left_c, 0.0), layer="SECTION_MARK")
                    vp1.line((up_t, z_anc), (u_right_c, 0.0), layer="SECTION_MARK")
        elif ctx.bridge_type == "susp" and len(pylon_tops) >= 2:
            (up1, hp1), (up2, hp2) = pylon_tops[0], pylon_tops[-1]
            sag_s = float(ctx.longspan_spec_mm.get("sag_mm") or max(8000.0, 0.10 * (up2 - up1)))
            z_low = max(1200.0, min(hp1, hp2) - sag_s)
            pts_mc = []
            for km in range(29):
                tm = km / 28.0
                um = up1 + tm * (up2 - up1)
                zm = z_low + (hp1 - z_low) * ((2.0 * tm - 1.0) ** 2)
                pts_mc.append((um, zm))
            vp1.poly(pts_mc, layer="BEARING", closed=False)
            vp1.line((u0, 0.0), (up1, hp1), layer="BEARING")
            vp1.line((up2, hp2), (u0 + ctx.total_len_mm, 0.0), layer="BEARING")
            for kh in range(2, 27, 2):
                um, zm = pts_mc[kh]
                vp1.line((um, 0.0), (um, zm), layer="SECTION_MARK")

        # Ground / River Bed Profile, HFL & Exact 3D IRC:78 Connected Slope Scour Envelope (River Only!)
        v_bed = -(ctx.frl_m - ctx.lowest_bed_rl_m) * 1000.0
        v_bank = -(ctx.frl_m - ctx.bank_gl_m) * 1000.0
        run_slope = max(2200.0, 2.0 * abs(v_bank - v_bed))
        if ctx.is_river:
            vp1.poly([
                (u0 - ap_ext, v_bank),
                (u0 + 800.0, v_bank),
                (u0 + 800.0 + run_slope, v_bed),
                (u0 + ctx.total_len_mm - 800.0 - run_slope, v_bed),
                (u0 + ctx.total_len_mm - 800.0, v_bank),
                (u0 + ctx.total_len_mm + ap_ext, v_bank),
            ], layer="EARTH_SLOPE", closed=False)
            v_hfl = -(ctx.frl_m - ctx.hfl_m) * 1000.0
            v_scour_p = -(ctx.frl_m - ctx.pier_scour_rl_m) * 1000.0
            v_scour_a = -(ctx.frl_m - ctx.abut_scour_rl_m) * 1000.0
            vp1.line((u0 + 600.0, v_hfl), (u0 + ctx.total_len_mm - 600.0, v_hfl), layer="WATER_LEVEL")
            vp1.text(u0 + 0.26 * ctx.total_len_mm, v_hfl + sh.p(1.0) / vp1.zoom,
                     f"H.F.L. RL {ctx.hfl_m:+.2f}m (FB={ctx.freeboard_m:.2f}m)", height_paper=1.26, layer="WATER_LEVEL", align="CENTER")
            # Exact IRC:78 Connected Slope Scour Profile (1.27 dsm Abut -> 2H:1V Slope -> 2.00 dsm Pier) matching live 3D!
            if ctx.n_spans >= 2 and abs(v_scour_a - v_scour_p) > 150.0:
                if len(ctx.scour_breaks_m) == 4:
                    cbL, ctL, ctR, cbR = [u0 + (ch_b - ctx.base_chainage_m) * 1000.0 for ch_b in ctx.scour_breaks_m]
                else:
                    run_sc = max(2500.0, 2.0 * abs(v_scour_a - v_scour_p))
                    cbL = u0 + 1800.0
                    cbR = u0 + ctx.total_len_mm - 1800.0
                    ctL = min(0.0 - 1200.0, cbL + run_sc)
                    ctR = max(0.0 + 1200.0, cbR - run_sc)
                vp1.poly([
                    (u0 - 1200.0, v_scour_a), (cbL, v_scour_a), (ctL, v_scour_p),
                    (ctR, v_scour_p), (cbR, v_scour_a), (u0 + ctx.total_len_mm + 1200.0, v_scour_a),
                ], layer="SCOUR_LINE", closed=False)
            else:
                vp1.line((u0 + 1200.0, v_scour_p), (u0 + ctx.total_len_mm - 1200.0, v_scour_p), layer="SCOUR_LINE")
            vp1.text(u0 + 0.26 * ctx.total_len_mm, v_scour_p + sh.p(1.0) / vp1.zoom,
                     f"IRC:78 MAX. SCOUR RL {ctx.pier_scour_rl_m:+.2f}m (ABUT {ctx.abut_scour_rl_m:+.2f}m)", height_paper=1.22, layer="TEXT_NOTE", align="CENTER")
        else:
            # Dry Crossing (ROB / Flyover / Valley): clean Natural Ground Line only, NO HFL/Scour!
            vp1.line((u0 - ap_ext, v_bed), (u0 + ctx.total_len_mm + ap_ext, v_bed), layer="EARTH_SLOPE")
            vp1.text(0.0, v_bed + sh.p(1.1) / vp1.zoom, f"NATURAL GROUND LEVEL (NGL RL {ctx.lowest_bed_rl_m:+.2f}m — DRY CROSSING)",
                     height_paper=1.22, layer="TEXT_NOTE", align="CENTER")

    # Section Cut B-B & Right/Left RL Flags inside [12..291 mm] paper (auto-stagger on long-span scales so ZERO flag overlap!)
    vp1.sh.section_cut_v(vp1.pt(u0 + 0.31 * ctx.spans_mm[0], 0.0)[0], vp1.pt(0.0, -ctx.super_depth_mm - 900.0)[1],
                         vp1.pt(0.0, ctx.barrier_h_mm + 400.0)[1], "B", look_dir="left")
    rx_flag = min(sh.p(271.5), vp1.pt(u0 + ctx.total_len_mm + ap_ext + sh.p(1.5) / vp1.zoom, 0.0)[0])
    lx_flag = max(sh.p(33.5), vp1.pt(u0 - ap_ext - sh.p(1.5) / vp1.zoom, 0.0)[0])
    y_frl_m = vp1.pt(0.0, 0.0)[1]
    sh.level_flag(rx_flag, y_frl_m, "F.R.L.", ctx.frl_m, side="right")
    if ctx.family == "box_culvert":
        bc_f = ctx.box_culvert_mm
        v_inv_f = -(bc_f["fill_mm"] + bc_f["ts_mm"] + bc_f["cell_h_mm"])
        v_rft_f = v_inv_f - bc_f["tb_mm"]
        sh.level_flag(lx_flag, vp1.pt(0.0, v_inv_f)[1], "INVERT LVL", round(ctx.frl_m + v_inv_f / 1000.0, 3), side="left")
        sh.level_flag(rx_flag, vp1.pt(0.0, v_rft_f)[1], "RAFT BOT", round(ctx.frl_m + v_rft_f / 1000.0, 3), side="right")
    else:
        min_flag_gap = sh.p(4.4)
        right_ys = [y_frl_m]
        left_ys: list[float] = []
        cand_flags = [
            ("SOFFIT", vp1.pt(0.0, -ctx.super_depth_mm)[1], ctx.soffit_rl_m),
            ("BED LVL" if ctx.is_river else "N.G.L.", vp1.pt(0.0, -(ctx.frl_m - ctx.lowest_bed_rl_m) * 1000.0)[1], ctx.lowest_bed_rl_m),
        ]
        if ctx.is_river:
            cand_flags.append(("M.S.L.", vp1.pt(0.0, -(ctx.frl_m - ctx.pier_scour_rl_m) * 1000.0)[1], ctx.pier_scour_rl_m))
        for flbl, fy, frl_v in cand_flags:
            if all(abs(fy - ry) >= min_flag_gap for ry in right_ys):
                sh.level_flag(rx_flag, fy, flbl, frl_v, side="right")
                right_ys.append(fy)
            elif all(abs(fy - ly) >= min_flag_gap for ly in left_ys):
                sh.level_flag(lx_flag, fy, flbl, frl_v, side="left")
                left_ys.append(fy)

    # Top 2-Tier Associative Dimension Chain (Spans + Overall Length) + Vertical Clearance / Girder Depth Dims
    dv1 = v_dim_top + sh.p(5.8) / vp1.zoom
    dv2 = v_dim_top + sh.p(10.8) / vp1.zoom
    for s_i in range(ctx.n_spans):
        vp1.dim_h(u0 + ctx.support_x_mm[s_i], v_dim_top, u0 + ctx.support_x_mm[s_i + 1], v_dim_top, dv1, height_paper=1.38)
    if ctx.n_spans > 1:
        vp1.dim_h(u0, v_dim_top, u0 + ctx.total_len_mm, v_dim_top, dv2, height_paper=1.42)
    if ctx.family != "box_culvert":
        # Vertical Clearance (HFL -> Soffit on River, or NGL -> Soffit on Dry Crossing) cleanly clear of H.F.L. label!
        u_vc = (u0 + ctx.spans_mm[0] + 0.50 * ctx.spans_mm[1]) if ctx.n_spans >= 2 else (u0 + 0.74 * ctx.spans_mm[0])
        v_ref_vc = (-(ctx.frl_m - ctx.hfl_m) * 1000.0) if ctx.is_river else (-(ctx.frl_m - ctx.lowest_bed_rl_m) * 1000.0)
        if (-ctx.super_depth_mm - v_ref_vc) >= 450.0:
            vc_lbl = f"V.C.={int(round(-ctx.super_depth_mm - v_ref_vc))}" if ctx.is_river else f"CLR={int(round(-ctx.super_depth_mm - v_ref_vc))}"
            vp1.dim_v(u_vc, v_ref_vc, u_vc, -ctx.super_depth_mm, u_vc + sh.p(2.2) / vp1.zoom, text_override=vc_lbl, height_paper=1.18)

    # 3-Row Formal Datum Band (`PROPOSED FRL | BED LEVEL | CHAINAGE`) below Elevation
    y_band_top_p = max(154.0, (vp1.oy + v_bot_drawn * vp1.zoom) / sh.S - 2.5)
    rh_b = sh.p(3.0)
    yb_top = sh.p(y_band_top_p)
    bx0 = sh.p(13.0)
    bdiv = sh.p(36.0)
    bx1 = min(sh.p(288.0), max(sh.p(220.0), vp1.pt(u0 + ctx.total_len_mm + ap_ext, 0.0)[0]))
    sh.rect(bx0, yb_top - 3.0 * rh_b, bx1, yb_top, layer="TITLEBLOCK")
    sh.line((bdiv, yb_top - 3.0 * rh_b), (bdiv, yb_top), layer="TITLEBLOCK")
    for k_r in (1, 2):
        sh.line((bx0, yb_top - k_r * rh_b), (bx1, yb_top - k_r * rh_b), layer="CONC_OUTLINE")
    for r_i, lb in enumerate(("PROP. FRL (m)", "BED RL (m)" if ctx.is_river else "N.G.L. (m)", "CHAINAGE (m)")):
        sh.text((bx0 + sh.p(0.9), yb_top - (r_i + 0.5) * rh_b), lb, height_paper=1.18, layer="TITLE_TEXT", align="MIDDLE_LEFT")

    n_st_pts = min(7, max(3, ctx.n_spans + 1))
    for k_st in range(n_st_pts):
        frac = k_st / float(n_st_pts - 1)
        u_st = u0 + frac * ctx.total_len_mm
        xm = vp1.pt(u_st, 0.0)[0]
        if xm <= bdiv + sh.p(4.0) or xm >= bx1 - sh.p(3.0):
            continue
        brl = ctx.bank_gl_m if k_st in (0, n_st_pts - 1) else ctx.lowest_bed_rl_m
        ch_m = ctx.base_chainage_m + (frac * ctx.total_len_mm) / 1000.0
        sh.line((xm, yb_top), (xm, yb_top + sh.p(1.4)), layer="DIM_LINE")
        for ri, vs in enumerate((f"{ctx.frl_m:.2f}", f"{brl:.2f}", f"{int(ch_m // 1000)}+{int(round(ch_m % 1000)):03d}")):
            sh.text((xm, yb_top - (ri + 0.5) * rh_b), vs, height_paper=1.12, layer="TEXT_NOTE", align="MIDDLE")

    vp1.title_below_paper(y_band_top_p - 14.2, "LONGITUDINAL SECTIONAL ELEVATION A-A", x_paper_override=152.0)

    # ---- VIEW 2: SPLIT PLAN — TOP HALF DECK & CONE PITCHING / BOTTOM HALF FRAMING & FOUNDATION (WITH TRUE SKEW θ!) ----
    vp2 = ViewPort2D(sh, cx_paper=cx_paper, oy_paper=86.0, view_scale=S)
    hw = 0.5 * ctx.deck_w_mm

    def sk_pt(x_road: float, y_trans: float) -> tuple[float, float]:
        return (x_road + y_trans * ctx.tan_skew, y_trans)

    vp2.line((u0 - ap_ext - 1200.0, 0.0), (u0 + ctx.total_len_mm + ap_ext + 1200.0, 0.0), layer="CENTERLINE")
    vp2.text(u0 + ctx.total_len_mm + ap_ext + 1400.0, 180.0, "C/L BRIDGE", height_paper=1.18, layer="CENTERLINE")

    # Top Half (y = 0 .. +hw): Per-Span Skewed Deck Bays Separated by Expansion Joints, Crash Barrier & Footpath!
    span_specs_p = list(getattr(ctx, "span_specs", None) or getattr(ctx, "span_specs_meta", None) or [])
    span_groups_p = list(getattr(ctx, "span_groups", None) or [])
    is_mixed_plan = len(span_groups_p) >= 2
    ej_half_p = 0.0 if (ctx.is_continuous or ctx.family == "box_culvert") else 0.5 * max(40.0, float(ctx.exp_gap_mm or 50.0))

    for si_p in range(ctx.n_spans):
        u_sp0 = u0 + ctx.support_x_mm[si_p]
        u_sp1 = u0 + ctx.support_x_mm[si_p + 1]
        ub_l = u_sp0 + (ej_half_p if si_p > 0 else 0.0)
        ub_r = u_sp1 - (ej_half_p if si_p < ctx.n_spans - 1 else 0.0)
        vp2.poly([sk_pt(ub_l, 0.0), sk_pt(ub_r, 0.0), sk_pt(ub_r, hw), sk_pt(ub_l, hw)],
                 layer="CONC_OUTLINE", closed=True)
        vp2.poly([sk_pt(ub_l, hw - ctx.barrier_w_mm), sk_pt(ub_r, hw - ctx.barrier_w_mm),
                  sk_pt(ub_r, hw), sk_pt(ub_l, hw)], layer="CRASH_BARRIER", closed=True)
        if ctx.foot_count >= 1 and ctx.foot_w_mm > 100.0:
            fp_in = hw - ctx.barrier_w_mm - ctx.foot_w_mm
            vp2.poly([sk_pt(ub_l, fp_in), sk_pt(ub_r, fp_in),
                      sk_pt(ub_r, hw - ctx.barrier_w_mm), sk_pt(ub_l, hw - ctx.barrier_w_mm)],
                     layer="APPROACH_SLAB", closed=True)
        # Expansion joint gap strip at interior piers (for simply-supported / mixed spans)
        if si_p > 0 and ej_half_p > 0.0:
            vp2.line(sk_pt(u_sp0 - ej_half_p, 0.0), sk_pt(u_sp0 - ej_half_p, hw), layer="EXP_JOINT")
            vp2.line(sk_pt(u_sp0 + ej_half_p, 0.0), sk_pt(u_sp0 + ej_half_p, hw), layer="EXP_JOINT")
        if is_mixed_plan:
            sp_i = span_specs_p[si_p] if si_p < len(span_specs_p) else {}
            bt_lbl = str(sp_i.get("type") or ctx.bridge_type).upper()
            lm_lbl = float(sp_i.get("span_m") or (ctx.spans_mm[si_p] / 1000.0))
            ng_lbl = int(sp_i.get("n_girders") or 0)
            bay_txt = f"S{si_p + 1}: {bt_lbl} {lm_lbl:g}m ({ng_lbl}G)" if ng_lbl >= 2 else f"S{si_p + 1}: {bt_lbl} {lm_lbl:g}m"
            vp2.text(0.5 * (ub_l + ub_r), 0.44 * hw, bay_txt, height_paper=1.08, layer="TEXT_MAIN", align="MIDDLE")

    skew_lbl = f" | SKEW {ctx.skew_deg:+.1f} DEG" if abs(ctx.skew_deg) >= 0.5 else ""
    if not is_mixed_plan:
        vp2.text(0.0, 0.46 * hw, f"TOP HALF DECK PLAN (C/W {int(ctx.cway_w_mm)}, 2.5% CAMBER{skew_lbl})", height_paper=1.22, align="MIDDLE")
    else:
        vp2.text(0.0, hw + sh.p(5.0) / vp2.zoom, f"MIXED-SPAN DECK PLAN (C/W {int(ctx.cway_w_mm)}{skew_lbl})", height_paper=1.10, layer="TITLE_TEXT", align="CENTER")
    vp2.text(u0 + 0.14 * ctx.total_len_mm, hw + sh.p(2.4) / vp2.zoom,
             f"{int(ctx.barrier_w_mm)} M40 CRASH BARRIER", height_paper=1.08, layer="CRASH_BARRIER", align="LEFT")
    if ctx.approach_slab_len_mm > 500.0:
        vp2.text(u0 - 0.5 * ctx.approach_slab_len_mm, 0.48 * (hw - ctx.barrier_w_mm),
                 "APPROACH", height_paper=1.02, layer="APPROACH_SLAB", align="MIDDLE")
    vp2.leader_note(sk_pt(u0, 0.85 * hw), (u0 - sh.p(5.0) / vp2.zoom, hw + sh.p(4.2) / vp2.zoom),
                    [f"{int(max(40, ctx.exp_gap_mm))}mm EXP. JOINT"], side="left", height_paper=1.08)

    for u_end, sgn in [(u0, -1.0), (u0 + ctx.total_len_mm, +1.0)]:
        if ctx.approach_slab_len_mm > 500.0:
            vp2.poly([
                sk_pt(u_end, 0.0), sk_pt(u_end + sgn * ctx.approach_slab_len_mm, 0.0),
                sk_pt(u_end + sgn * ctx.approach_slab_len_mm, hw - ctx.barrier_w_mm),
                sk_pt(u_end, hw - ctx.barrier_w_mm),
            ], layer="APPROACH_SLAB", closed=True)
        # Outward Quarter-Cone Stone Pitching Arcs (EXPERIENCE.md #12!)
        c_cone = sk_pt(u_end, hw)
        a0, a1 = (0.0, 90.0) if sgn < 0 else (90.0, 180.0)
        vp2.arc(c_cone, 2400.0, a0, a1, layer="EARTH_SLOPE")
        vp2.arc(c_cone, 2850.0, a0, a1, layer="EARTH_SLOPE")

    # Bottom Half (y = -hw .. 0): Per-Span Girders (`span_spec["n_girders"]` / `girder_y_mm`), Diaphragms & Foundations
    for si_p in range(ctx.n_spans):
        u_sp0 = u0 + ctx.support_x_mm[si_p]
        u_sp1 = u0 + ctx.support_x_mm[si_p + 1]
        ub_l = u_sp0 + (ej_half_p if si_p > 0 else 0.0)
        ub_r = u_sp1 - (ej_half_p if si_p < ctx.n_spans - 1 else 0.0)
        vp2.poly([sk_pt(ub_l, -hw), sk_pt(ub_r, -hw), sk_pt(ub_r, 0.0), sk_pt(ub_l, 0.0)],
                 layer="CONC_HIDDEN", closed=True)
        sp_i = span_specs_p[si_p] if si_p < len(span_specs_p) else {}
        sp_bt = str(sp_i.get("type") or ctx.bridge_type).strip().lower()
        sp_ng = int(sp_i.get("n_girders") if sp_i.get("n_girders") is not None else ctx.n_girders)
        sp_ys = [float(y) for y in (sp_i.get("girder_y_mm") or [])]
        if not sp_ys and sp_bt not in ("slab", "boxb"):
            if sp_bt in ("box", "extra", "cs"):
                sp_ys = [0.0]
            elif sp_ng >= 2:
                cant_p = 1200.0 if (sp_ng == 3 and 8000.0 <= ctx.deck_w_mm <= 9200.0) else 950.0
                gsp_p = max(1200.0, (ctx.deck_w_mm - 2.0 * cant_p) / float(sp_ng - 1))
                sp_ys = [round(-0.5 * (sp_ng - 1) * gsp_p + k * gsp_p, 1) for k in range(sp_ng)]
            else:
                sp_ys = list(ctx.girder_y_mm)
        if sp_bt not in ("slab", "boxb"):
            g_lyr = "STEEL_MAIN" if sp_bt in ("splate", "sbox", "truss", "arch", "susp") else "CONC_SECTION"
            w_g_sp = (
                float(ctx.psc_box_mm.get("w_bot_box_mm") or (0.55 * ctx.deck_w_mm))
                if sp_bt in ("box", "extra", "cs")
                else float(sp_i.get("bw_mm") or ctx.web_thk_mm or 350.0)
            )
            w_g_vis = max(240.0, w_g_sp)
            for yg in sp_ys:
                if yg <= 50.0:
                    yb_top_g = min(0.0, yg + 0.5 * w_g_vis)
                    yb_bot_g = max(-hw, yg - 0.5 * w_g_vis)
                    vp2.poly([sk_pt(ub_l, yb_bot_g), sk_pt(ub_r, yb_bot_g),
                              sk_pt(ub_r, yb_top_g), sk_pt(ub_l, yb_top_g)], layer=g_lyr, closed=True)
            # End diaphragms inside each bay
            if (ub_r - ub_l) > 2000.0 and len(sp_ys) >= 2:
                y_gmin = max(-hw + 300.0, min(sp_ys))
                for u_xg in (ub_l + 320.0, ub_r - 320.0):
                    vp2.line(sk_pt(u_xg, y_gmin), sk_pt(u_xg, 0.0), layer="CONC_HIDDEN")

    # Support Foundations in Bottom Half Plan — EXACT 3D Foundation Kind & Full Pile Grid (n_long x n_trans)!
    if ctx.family != "box_culvert":
        for s_idx, u_sup in enumerate([u0 + sx for sx in ctx.support_x_mm]):
            is_ab = (s_idx == 0 or s_idx == ctx.n_spans)
            fk = ctx.abut_found_kind if is_ab else ctx.pier_found_kind
            fw = ctx.abut_cap_fnd_w_mm if is_ab else ctx.pier_cap_fnd_w_mm
            fl_half = 0.5 * (ctx.abut_cap_fnd_l_mm if is_ab else ctx.pier_cap_fnd_l_mm)
            pdia = ctx.abut_pile_dia_mm if is_ab else ctx.pier_pile_dia_mm
            n_lo = ctx.abut_pile_n_long if is_ab else ctx.pier_pile_n_long
            n_tr = ctx.abut_pile_n_trans if is_ab else ctx.pier_pile_n_trans
            vp2.poly([sk_pt(u_sup - 0.5 * fw, -fl_half), sk_pt(u_sup + 0.5 * fw, -fl_half),
                      sk_pt(u_sup + 0.5 * fw, 0.0), sk_pt(u_sup - 0.5 * fw, 0.0)], layer="FOUNDATION", closed=True)
            if fk == "pile":
                p_lo_r = ctx.abut_pile_pitch_long_mm if is_ab else ctx.pier_pile_pitch_long_mm
                p_tr_r = ctx.abut_pile_pitch_trans_mm if is_ab else ctx.pier_pile_pitch_trans_mm
                px_list = clamped_pile_xs(0.0, fw, pdia, n_lo, pitch_mm=p_lo_r)
                py_list = clamped_pile_xs(0.0, 2.0 * fl_half, pdia, n_tr, pitch_mm=p_tr_r)
                for px_o in px_list:
                    for py_o in py_list:
                        if py_o < -50.0:
                            vp2.circle(sk_pt(u_sup + px_o, py_o), 0.5 * pdia, layer="PILE_OUTLINE")
                        elif abs(py_o) <= 50.0:
                            vp2.arc(sk_pt(u_sup + px_o, 0.0), 0.5 * pdia, 180.0, 360.0, layer="PILE_OUTLINE")
            elif fk == "well":
                wd_p = ctx.abut_well_outer_d_mm if is_ab else ctx.well_outer_d_mm
                wid_p = ctx.abut_well_inner_d_mm if is_ab else ctx.well_inner_d_mm
                nw_p = max(1, int(ctx.abut_n_wells if is_ab else ctx.pier_n_wells))
                if nw_p == 1:
                    vp2.arc(sk_pt(u_sup, 0.0), 0.5 * wd_p, 180.0, 360.0, layer="FOUNDATION")
                    if 0.0 < wid_p < wd_p:
                        vp2.arc(sk_pt(u_sup, 0.0), 0.5 * wid_p, 180.0, 360.0, layer="CONC_HIDDEN")
                else:
                    step_wp = max(wd_p + 500.0, min(wd_p + 1400.0, (2.0 * fl_half - wd_p) / max(1, nw_p - 1))) if (2.0 * fl_half > nw_p * wd_p) else (wd_p + 800.0)
                    for kw in range(nw_p):
                        wy_p = (-0.5 * (nw_p - 1) + kw) * step_wp
                        if wy_p < -50.0:
                            vp2.circle(sk_pt(u_sup, wy_p), 0.5 * wd_p, layer="FOUNDATION")
                            if 0.0 < wid_p < wd_p:
                                vp2.circle(sk_pt(u_sup, wy_p), 0.5 * wid_p, layer="CONC_HIDDEN")
                        elif abs(wy_p) <= 50.0:
                            vp2.arc(sk_pt(u_sup, 0.0), 0.5 * wd_p, 180.0, 360.0, layer="FOUNDATION")
                            if 0.0 < wid_p < wd_p:
                                vp2.arc(sk_pt(u_sup, 0.0), 0.5 * wid_p, 180.0, 360.0, layer="CONC_HIDDEN")

            # 1:1 3D-Synced Support Shaft Footprint in Bottom Half Plan (K-231!)
            if is_ab:
                ab_t_k = str(getattr(ctx, "abut_type", "wall") or "wall").lower()
                if ab_t_k == "spill":
                    r_sp = max(450.0, 0.55 * ctx.abut_stem_t_mm)
                    vp2.arc(sk_pt(u_sup, 0.0), r_sp, 180.0, 360.0, layer="SUBSTRUCTURE")
                    vp2.circle(sk_pt(u_sup, -0.68 * hw), r_sp, layer="SUBSTRUCTURE")
                else:
                    vp2.poly([
                        sk_pt(u_sup - 0.5 * ctx.abut_stem_t_mm, -hw),
                        sk_pt(u_sup + 0.5 * ctx.abut_stem_t_mm, -hw),
                        sk_pt(u_sup + 0.5 * ctx.abut_stem_t_mm, 0.0),
                        sk_pt(u_sup - 0.5 * ctx.abut_stem_t_mm, 0.0),
                    ], layer="SUBSTRUCTURE", closed=True)
                    if ab_t_k == "cfort":
                        sgn_b = -1.0 if s_idx == 0 else 1.0
                        x_cf0 = u_sup + sgn_b * 0.5 * ctx.abut_stem_t_mm
                        x_cf1 = x_cf0 + sgn_b * min(2200.0, 0.42 * fw)
                        for y_cf in (-0.58 * hw, -225.0):
                            vp2.poly([
                                sk_pt(x_cf0, y_cf - 225.0), sk_pt(x_cf1, y_cf - 225.0),
                                sk_pt(x_cf1, min(0.0, y_cf + 225.0)), sk_pt(x_cf0, min(0.0, y_cf + 225.0)),
                            ], layer="SUBSTRUCTURE", closed=True)
            else:
                cw_sh = str(getattr(ctx, "pier_wall_cutwater", "semicircular") or "semicircular").lower()
                if ctx.pier_type in ("wall", "hammer"):
                    wt_s = float(ctx.pier_wall_t_mm or 1200.0)
                    wl_s = float(ctx.pier_wall_w_mm or (5000.0 + wt_s if ctx.pier_type == "hammer" else ctx.pier_cap_l_trans_mm))
                    rt_s = 0.5 * wt_s
                    nose_s = rt_s * 1.45 if cw_sh == "pointed" else (0.0 if cw_sh == "square" else rt_s)
                    hy_s = max(300.0, 0.5 * wl_s - nose_s)
                    if cw_sh == "square":
                        vp2.poly([sk_pt(u_sup - rt_s, -0.5 * wl_s), sk_pt(u_sup + rt_s, -0.5 * wl_s),
                                  sk_pt(u_sup + rt_s, 0.0), sk_pt(u_sup - rt_s, 0.0)], layer="SUBSTRUCTURE", closed=True)
                    elif cw_sh == "pointed":
                        vp2.poly([sk_pt(u_sup - rt_s, 0.0), sk_pt(u_sup - rt_s, -hy_s),
                                  sk_pt(u_sup, -hy_s - nose_s), sk_pt(u_sup + rt_s, -hy_s),
                                  sk_pt(u_sup + rt_s, 0.0)], layer="SUBSTRUCTURE", closed=True)
                    else:
                        vp2.line(sk_pt(u_sup - rt_s, 0.0), sk_pt(u_sup - rt_s, -hy_s), layer="SUBSTRUCTURE")
                        vp2.line(sk_pt(u_sup + rt_s, 0.0), sk_pt(u_sup + rt_s, -hy_s), layer="SUBSTRUCTURE")
                        vp2.arc(sk_pt(u_sup, -hy_s), rt_s, 180.0, 360.0, layer="SUBSTRUCTURE")
                elif ctx.pier_type in ("multi", "pylon"):
                    rc_s = 0.5 * float(ctx.pier_col_dia_mm or 1200.0)
                    cys_p = list(ctx.pier_col_y_mm) if ctx.pier_col_y_mm else [-2200.0, 2200.0]
                    for yc_p in cys_p:
                        if yc_p < -50.0:
                            vp2.circle(sk_pt(u_sup, yc_p), rc_s, layer="SUBSTRUCTURE")
                        elif abs(yc_p) <= 50.0:
                            vp2.arc(sk_pt(u_sup, 0.0), rc_s, 180.0, 360.0, layer="SUBSTRUCTURE")
                else:
                    vp2.arc(sk_pt(u_sup, 0.0), 0.5 * float(ctx.pier_col_dia_mm or 1200.0), 180.0, 360.0, layer="SUBSTRUCTURE")

    # Flow Arrow (River crossings only!) & Transverse Deck Width Dimension
    if ctx.is_river:
        u_flw = u0 + 0.72 * ctx.total_len_mm
        vp2.line((u_flw, hw + 2800.0), (u_flw, hw + 900.0), layer="WATER_LEVEL")
        vp2.hatch_poly([(u_flw, hw + 900.0), (u_flw - 280.0, hw + 1550.0), (u_flw + 280.0, hw + 1550.0)], pattern="SOLID", layer="WATER_LEVEL")
        vp2.text(u_flw + 420.0, hw + 1850.0, "FLOW (U/S -> D/S)", height_paper=1.22, layer="WATER_LEVEL")
    vp2.dim_v(u0 - ap_ext, -hw, u0 - ap_ext, +hw, u0 - ap_ext - sh.p(6.0) / vp2.zoom, height_paper=1.35)
    vp2.title_below_paper(36.5, "SPLIT PLAN - TOP HALF DECK & PITCHING / BOTTOM HALF FRAMING & FOUNDATION", x_paper_override=152.0)

    # ---- RIGHT CONSULTANT COLUMN [297 .. 409 mm]: HYDRAULIC SUMMARY + SUPPORT SCHEDULE + NOTES ----
    fnd_summary_str = (
        f"P:{ctx.pier_found_kind.upper()} ({ctx.pier_founding_rl_m:+.1f}m) / A:{ctx.abut_found_kind.upper()} ({ctx.abut_founding_rl_m:+.1f}m)"
        if (ctx.n_spans >= 2 and ctx.family != "box_culvert")
        else f"{ctx.abut_found_kind.upper()} (TOE RL {ctx.abut_founding_rl_m:+.2f}m)"
    )
    _span_arr_h = (
        "+".join(f"{s/1000.0:g}m" for s in ctx.spans_mm)
        if len({round(float(s)) for s in ctx.spans_mm}) > 1
        else f"{ctx.n_spans} x {ctx.spans_mm[0]/1000.0:.2f}m"
    )
    hyd_rows = [
        ["Bridge Family / Type", f"{ctx.bridge_type.upper()} ({ctx.family.replace('_', ' ').upper()})"],
        ["Span Arrangement", f"{_span_arr_h} = {ctx.total_len_mm/1000.0:.2f}m"],
        ["Carriageway / Overall", f"{ctx.cway_w_mm/1000.0:.2f}m / {ctx.deck_w_mm/1000.0:.2f}m (FP:{ctx.foot_count})"],
        ["Skew Angle / Artic.", f"{ctx.skew_deg:.1f} deg / {'Continuous' if ctx.is_continuous else 'Simply Supp.'}"],
        ["Crossing / Hydraulics", (f"River Q={ctx.discharge_m3s:.0f} m3/s | V={ctx.velocity_ms:.2f} m/s" if ctx.is_river else "Dry Crossing / Overpass (No River)")],
        ["F.R.L. / Soffit RL", f"RL {ctx.frl_m:+.2f}m / RL {ctx.soffit_rl_m:+.2f}m"],
        ["H.F.L. / Freeboard" if ctx.is_river else "N.G.L. / Clear Ht", (f"RL {ctx.hfl_m:+.2f}m / FB={ctx.freeboard_m:.2f}m" if ctx.is_river else f"RL {ctx.lowest_bed_rl_m:+.2f}m / {ctx.soffit_rl_m - ctx.lowest_bed_rl_m:.2f}m")],
        [("Box Scour MSL" if ctx.family == "box_culvert" else "Pier / Abut Scour MSL") if ctx.is_river else "Site Scour Status", (f"RL {ctx.pier_scour_rl_m:+.2f}m / RL {ctx.abut_scour_rl_m:+.2f}m" if ctx.is_river else "Not Applicable (Dry Site)")],
        ["Foundation System", fnd_summary_str],
        ["Materials (Conc/Steel)", f"M{ctx.fck_super}/M{ctx.fck_sub} | {ctx.rebar_grade}"],
        [
            "3D Sync / Rebar Opt.",
            (
                f"MIDAS AUTO-OPT (D/C={max((c.worst_segment_dc for c in ctx.rebar_cfgs.values() if c.is_auto_optimized), default=ctx.midas_worst_dc):.2f})"
                if any(c.is_auto_optimized for c in ctx.rebar_cfgs.values())
                else (f"VERIFIED (D/C={ctx.midas_worst_dc:.3f})" if (ctx.midas_verified and 0.0 < ctx.midas_worst_dc <= 1.0)
                      else ("1:1 3D GEOMETRY SYNCED" if ctx.geometry_3d_synced else "IRC:6 + IRC:112 GFC"))
            ),
        ],
    ]
    y_next = _draw_table(sh, 297.0, 284.0, "HYDRAULIC & DESIGN PARTICULARS:-", [44.0, 68.0], hyd_rows, row_h_p=4.5)

    sup_rows = [["SUPP", "CH.(m)", "CAP RL", "FND RL", "FOUNDATION / SITE"]]
    for idx, s_nm in enumerate(ctx.support_names[:6]):
        ch_v = ctx.base_chainage_m + ctx.support_x_mm[idx] / 1000.0
        is_ab = (idx == 0 or idx == ctx.n_spans)
        fk = ctx.abut_found_kind if is_ab else ctx.pier_found_kind
        am = ctx.abut_site_meta.get(s_nm) if is_ab else None
        pm = (ctx.pier_site_meta or {}).get(s_nm) if not is_ab else None
        if is_ab:
            fl_rl = float(am["founding_rl_m"]) if (am and am.get("founding_rl_m") is not None) else ctx.abut_founding_rl_m
            if am and am.get("fnd_top_rl_m") is not None:
                fnd_cap_rl = float(am["fnd_top_rl_m"])
            elif fk in ("open", "raft"):
                fnd_cap_rl = fl_rl + ctx.abut_cap_fnd_h_mm / 1000.0
            else:
                fnd_cap_rl = float(ctx.abut_fnd_top_rl_m) if abs(float(ctx.abut_fnd_top_rl_m)) > 1e-4 else ctx.bank_gl_m
            site_tag = (" [OUT]" if am.get("abut_outside_river") else " [IN]") if (am and ctx.is_river) else ""
        else:
            fl_rl = float(pm["founding_rl_m"]) if (pm and pm.get("founding_rl_m") is not None) else ctx.pier_founding_rl_m
            if pm and pm.get("fnd_top_rl_m") is not None:
                fnd_cap_rl = float(pm["fnd_top_rl_m"])
            elif fk in ("open", "raft"):
                fnd_cap_rl = fl_rl + ctx.pier_cap_fnd_h_mm / 1000.0
            else:
                fnd_cap_rl = float(ctx.pier_fnd_top_rl_m) if abs(float(ctx.pier_fnd_top_rl_m)) > 1e-4 else ctx.lowest_bed_rl_m
            site_tag = " [MAN]" if (pm and pm.get("is_manual_depth")) else ""
        wd_sched = ctx.abut_well_outer_d_mm if is_ab else ctx.well_outer_d_mm
        nw_sched = max(1, int(ctx.abut_n_wells if is_ab else ctx.pier_n_wells))
        well_txt = (f"{nw_sched}xWell ø{wd_sched/1000.0:.1f}m{site_tag}" if nw_sched >= 2 else f"Well DIA {wd_sched/1000.0:.1f}m{site_tag}")
        f_txt = (
            f"{(ctx.abut_pile_n_long*ctx.abut_pile_n_trans if is_ab else ctx.pier_pile_n_long*ctx.pier_pile_n_trans)}x DIA {int(ctx.abut_pile_dia_mm if is_ab else ctx.pier_pile_dia_mm)}{site_tag}"
            if fk == "pile"
            else (well_txt if fk == "well" else f"{fk.title()} {(ctx.abut_cap_fnd_w_mm if is_ab else ctx.pier_cap_fnd_w_mm)/1000.0:.1f}m{site_tag}")
        )
        sup_rows.append([s_nm, f"{ch_v:.1f}", f"{fnd_cap_rl:+.2f}", f"{fl_rl:+.2f}", f_txt])
    y_next2 = _draw_table(sh, 297.0, y_next - 3.5, "SUPPORT & FOUNDING SCHEDULE (K-89/K-104):-", [14.0, 19.0, 21.0, 21.0, 37.0], sup_rows, row_h_p=4.4, header_first=True)

    notes_gad1 = [
        "ALL DIMENSIONS ARE IN MILLIMETERS AND REDUCED LEVELS (RL) ARE IN METERS. DO NOT SCALE DRAWING.",
        "DESIGN CONFORMS TO IRC:5, IRC:6 (CLASS 70R + CLASS A + SV), IRC:78, IRC:83, IRC:112-2020 & IRC:SP:114.",
        "LEGEND: F.R.L=FINISHED ROAD LVL | H.F.L=HIGH FLOOD LVL | M.S.L=MAX SCOUR LVL | FDN=FOUNDING LVL | FX=FIXED | LG/TG=GUIDED | FR=FREE.",
        f"EXPOSURE: SEVERE (IRC:112 TBL 14.1) | CLEAR COVERS: SUPER 45mm, SUB EARTH FACE 75mm / NON-EARTH 50mm, FDN 75mm | 100mm M15 PCC BED.",
        "65mm WEARING COAT (40mm AC + 25mm MASTIC ASPHALT), 2.5% CROSS-CAMBER, 600mm FILTER MEDIA & 1:1.5 BOULDER PITCHING.",
        "SOIL RESISTANCE ABOVE IRC:78 MAXIMUM SCOUR LEVEL (M.S.L.) IS STRICTLY NEGLECTED." if ctx.is_river else "FOUNDATION BEARING VERIFIED PER IRC:78 SAFE BEARING CAPACITY AT FOUNDING LEVEL.",
    ]
    sh.draw_notes_and_legend_box(297.0, y_next2 - 3.5, 112.0, notes_gad1, include_rebar_legend=False)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH02: GAD-2 — CROSS-SECTIONS, TRANSVERSE PIER & ARTICULATION DETAILS
# =============================================================================
def _build_sh02_box_culvert(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    """GAD sheet 2 for an RCC box bridge: barrel section through all cells, section along the barrel, corner haunch
    detail and a geometry schedule. A box bridge has no girders, bearings, piers or separate abutments, so none are drawn."""
    sh = FormalCadSheet(sheet_scale=100.0, drg_no=f"{ctx.title_meta.drawing_prefix}-GAD-102", sheet_no="02 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "GENERAL ARRANGEMENT DRAWING (SHEET 2 OF 2) - BOX BARREL SECTIONS & HAUNCH DETAIL",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")
    bc = ctx.box_culvert_mm
    n_c = max(1, int(round(float(bc.get("n_cells") or ctx.n_spans or 1))))
    cw, hc = float(bc["cell_w_mm"]), float(bc["cell_h_mm"])
    ts, tb, tw = float(bc["ts_mm"]), float(bc["tb_mm"]), float(bc["tw_mm"])
    hn = float(bc.get("haunch_mm") or 0.0)
    fill = float(bc.get("fill_mm") or 0.0)
    wc = float(ctx.wc_thk_mm or 0.0)
    W = n_c * cw + (n_c + 1) * tw
    H = tb + hc + ts
    hw = 0.5 * W

    def _cell_poly(x0: float, x1: float, y0: float, y1: float, h: float) -> list[tuple[float, float]]:
        h = max(0.0, min(h, 0.45 * (x1 - x0), 0.45 * (y1 - y0)))
        return [(x0 + h, y0), (x1 - h, y0), (x1, y0 + h), (x1, y1 - h), (x1 - h, y1), (x0 + h, y1), (x0, y1 - h), (x0, y0 + h)]

    # ---- VIEW 1: SECTION A-A ACROSS THE CELLS (along the road) ----
    s_v1 = choose_clean_scale(max((W + 2400.0) / 160.0, (H + fill + 2200.0) / 72.0), min_scale=30.0, max_scale=200.0)
    vp1 = ViewPort2D(sh, cx_paper=104.0, oy_paper=200.0, view_scale=s_v1)
    vp1.rect(-hw, 0.0, hw, H, layer="CONC_SECTION")
    cell_x = []
    for i in range(n_c):
        x0 = -hw + tw + i * (cw + tw)
        cell_x.append((x0, x0 + cw))
        vp1.poly(_cell_poly(x0, x0 + cw, tb, tb + hc, hn), layer="CONC_OUTLINE", closed=True)
        vp1.text(x0 + 0.5 * cw, tb + 0.5 * hc, f"CELL {i + 1}", height_paper=1.10, layer="TEXT_MAIN", align="MIDDLE")
    if fill > 1.0:
        vp1.hatch_rect(-hw - 600.0, H, hw + 600.0, H + fill, pattern="ANSI31", scale=30.0, layer="HATCH_SOIL")
        vp1.rect(-hw - 600.0, H, hw + 600.0, H + fill, layer="SUBSTRUCTURE")
    if wc > 1.0:
        vp1.rect(-hw - 600.0, H + fill, hw + 600.0, H + fill + wc, layer="WEARING_COAT")
    vp1.pcc_stipple_rect(-hw - 150.0, -150.0, hw + 150.0, 0.0)
    vp1.line((0.0, -sh.p(4.0) / vp1.zoom), (0.0, H + fill + wc + sh.p(4.0) / vp1.zoom), layer="CENTERLINE")
    x_prev = -hw
    for (x0, x1) in cell_x:
        vp1.dim_h(x_prev, H, x0, H, H + fill + wc + sh.p(3.4) / vp1.zoom, height_paper=1.10)
        vp1.dim_h(x0, H, x1, H, H + fill + wc + sh.p(3.4) / vp1.zoom, height_paper=1.10)
        x_prev = x1
    vp1.dim_h(x_prev, H, hw, H, H + fill + wc + sh.p(3.4) / vp1.zoom, height_paper=1.10)
    vp1.dim_h(-hw, H, hw, H, H + fill + wc + sh.p(7.0) / vp1.zoom, height_paper=1.25)
    vp1.dim_v(hw, 0.0, hw, tb, hw + sh.p(4.0) / vp1.zoom, height_paper=1.10)
    vp1.dim_v(hw, tb, hw, tb + hc, hw + sh.p(4.0) / vp1.zoom, height_paper=1.10)
    vp1.dim_v(hw, tb + hc, hw, H, hw + sh.p(4.0) / vp1.zoom, height_paper=1.10)
    vp1.dim_v(-hw, 0.0, -hw, H, -hw - sh.p(4.0) / vp1.zoom, height_paper=1.20)
    if fill > 1.0:
        vp1.dim_v(-hw - 600.0, H, -hw - 600.0, H + fill, -hw - 600.0 - sh.p(4.0) / vp1.zoom, height_paper=1.05)
    vp1.title_below_paper(146.0, f"SECTION A-A - {n_c}-CELL BOX BARREL ACROSS CELLS", x_paper_override=104.0)

    # ---- VIEW 2: SECTION B-B ALONG THE BARREL (across the carriageway) ----
    L_b = float(ctx.deck_w_mm)
    s_v2 = choose_clean_scale(max((L_b + 2400.0) / 160.0, (H + fill + ctx.barrier_h_mm + 2000.0) / 72.0), min_scale=30.0, max_scale=200.0)
    vp2 = ViewPort2D(sh, cx_paper=104.0, oy_paper=72.0, view_scale=s_v2)
    hb = 0.5 * L_b
    vp2.rect(-hb, H - ts, hb, H, layer="CONC_SECTION")
    vp2.rect(-hb, 0.0, hb, tb, layer="CONC_SECTION")
    vp2.rect(-hb, tb, hb, H - ts, layer="CONC_HIDDEN")
    v_top = H + fill
    if fill > 1.0:
        vp2.hatch_rect(-hb, H, hb, v_top, pattern="ANSI31", scale=30.0, layer="HATCH_SOIL")
    for sgn in (-1.0, +1.0):
        vp2.rect(sgn * hb, v_top, sgn * (hb - ctx.barrier_w_mm), v_top + ctx.barrier_h_mm, layer="CRASH_BARRIER")
    if wc > 1.0:
        vp2.rect(-hb + ctx.barrier_w_mm, v_top, hb - ctx.barrier_w_mm, v_top + wc, layer="WEARING_COAT")
    vp2.pcc_stipple_rect(-hb - 150.0, -150.0, hb + 150.0, 0.0)
    vp2.dim_h(-hb, v_top + ctx.barrier_h_mm, hb, v_top + ctx.barrier_h_mm, v_top + ctx.barrier_h_mm + sh.p(3.6) / vp2.zoom, height_paper=1.20)
    vp2.dim_v(hb, 0.0, hb, H, hb + sh.p(4.0) / vp2.zoom, height_paper=1.15)
    vp2.text(0.0, 0.5 * H, f"BARREL LENGTH {int(round(L_b))} (= OVERALL DECK WIDTH)", height_paper=1.05, layer="TEXT_NOTE", align="MIDDLE")
    vp2.title_below_paper(36.5, "SECTION B-B - ALONG BARREL (ACROSS CARRIAGEWAY)", x_paper_override=104.0)

    # ---- VIEW 3: ENLARGED CORNER HAUNCH DETAIL (top-slab / outer-wall junction) ----
    span_d = max(tw, ts) + max(hn, 200.0) + 700.0
    s_v3 = choose_clean_scale(span_d / 60.0, min_scale=10.0, max_scale=50.0)
    vp3 = ViewPort2D(sh, cx_paper=232.0, oy_paper=190.0, view_scale=s_v3)
    vp3.poly([(0.0, 0.0), (tw, 0.0), (tw, -700.0), (0.0, -700.0)], layer="CONC_SECTION", closed=True)
    vp3.poly([(0.0, 0.0), (tw + 700.0, 0.0), (tw + 700.0, ts), (0.0, ts)], layer="CONC_SECTION", closed=True)
    if hn > 1.0:
        vp3.poly([(tw, 0.0), (tw + hn, 0.0), (tw, -hn)], layer="CONC_SECTION", closed=True)
        vp3.dim_h(tw, -hn, tw + hn, -hn, -hn - sh.p(3.6) / vp3.zoom, height_paper=1.05)
    vp3.break_line_v(tw + 700.0, 0.5 * ts, 0.6 * ts)
    vp3.break_line_h(0.5 * tw, -700.0, 0.6 * tw)
    vp3.dim_h(0.0, ts, tw, ts, ts + sh.p(3.6) / vp3.zoom, height_paper=1.05)
    vp3.dim_v(tw + 700.0, 0.0, tw + 700.0, ts, tw + 700.0 + sh.p(3.6) / vp3.zoom, height_paper=1.05)
    vp3.title_below_paper(146.0, f"DETAIL 'C' - CORNER HAUNCH {int(hn)}x{int(hn)}", x_paper_override=232.0)

    # ---- RIGHT COLUMN: GEOMETRY SCHEDULE + NOTES ----
    rows = [["ITEM", "VALUE"],
            ["Number of cells", str(n_c)],
            ["Clear span of each cell", f"{int(round(cw))} mm"],
            ["Clear height of cell", f"{int(round(hc))} mm"],
            ["Top slab thickness", f"{int(round(ts))} mm"],
            ["Bottom slab thickness", f"{int(round(tb))} mm"],
            ["Wall thickness (outer & inner)", f"{int(round(tw))} mm"],
            ["Corner haunch", f"{int(round(hn))} x {int(round(hn))} mm"],
            ["Earth cushion over top slab", f"{int(round(fill))} mm"],
            ["Overall width across cells", f"{int(round(W))} mm"],
            ["Overall height", f"{int(round(H))} mm"],
            ["Barrel length (deck width)", f"{int(round(L_b))} mm"],
            ["Wearing coat", f"{int(round(wc))} mm"]]
    y_after = _draw_table(sh, 298.0, 280.0, "BOX GEOMETRY SCHEDULE:-", [62.0, 46.0], rows, row_h_p=5.0, header_first=True)
    notes = [
        "ALL DIMENSIONS IN mm AND LEVELS IN m. LEVELS AS PER SH01 (GAD-101).",
        "MONOLITHIC RCC BOX: NO BEARINGS, PIERS OR SEPARATE ABUTMENTS.",
        "REINFORCEMENT OF TOP SLAB, BOTTOM SLAB, WALLS & HAUNCHES ON SH03.",
        f"M15 PCC LEVELLING COURSE 150 THK BELOW BOTTOM SLAB; CONCRETE M{ctx.fck_super} FOR BOX.",
        "REBAR LAPS STAGGERED PER IRC:112 CL. 15.2.2 (MAX 50% BARS AT ANY SECTION).",
    ]
    sh.draw_notes_and_legend_box(298.0, y_after - 4.0, 111.0, notes, include_rebar_legend=False)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


def build_parametric_sh02_gad2(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    if ctx.family == "box_culvert" and ctx.box_culvert_mm:
        return _build_sh02_box_culvert(ctx)
    S = 100.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-GAD-102", sheet_no="02 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "GENERAL ARRANGEMENT DRAWING (SHEET 2 OF 2) - DECK CROSS-SECTIONS, PIER & BEARINGS",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    hw = 0.5 * ctx.deck_w_mm
    hcw = 0.5 * ctx.cway_w_mm
    cam_type = str(getattr(ctx, "deck_camber_type", "two_way") or "two_way").lower()
    cam_pct = max(0.0, min(6.0, float(getattr(ctx, "deck_camber_pct", 2.5) or 2.5)))
    cam_slope = cam_pct / 100.0
    camber_mm = round(cam_slope * hcw)

    def _dk_v(u_val: float) -> float:
        if cam_type == "one_way_left":
            # HIGH on Right (+hw), slopes continuously DOWN toward Left (-hw)
            return cam_slope * (u_val + hw)
        if cam_type == "one_way_right":
            # HIGH on Left (-hw), slopes continuously DOWN toward Right (+hw)
            return cam_slope * (hw - u_val)
        return camber_mm * max(0.0, 1.0 - abs(u_val) / max(1.0, hw))

    # ---- VIEW 1 (Top Band [14..290] x [180..285] mm): SUPERSTRUCTURE CROSS-SECTION B-B (+ B1-B1 FOR MIXED SPANS!) ----
    span_groups_02 = list(getattr(ctx, "span_groups", None) or [])
    is_mixed_02 = len(span_groups_02) >= 2

    def _draw_super_xsec_in_vp(
        vp_x: ViewPort2D,
        *,
        bt_x: str,
        d_sup_x: float,
        ds_x: float,
        g_ys_x: list[float],
        bw_x: float,
        sec_title: str,
        cx_p: float,
        compact_x: bool = False,
    ) -> None:
        bt_l = str(bt_x or ctx.bridge_type).strip().lower()
        fam_x = (
            "box_culvert" if bt_l == "boxb"
            else "psc_box" if bt_l in ("box", "extra", "cs")
            else "psc_igirder" if bt_l == "psci"
            else "steel_composite" if bt_l in ("splate", "sbox", "truss", "arch", "susp")
            else "rcc_slab" if bt_l == "slab"
            else "rcc_tbeam"
        )
        # Deck Slab + 2-Way / 1-Way Camber + Wearing Coat + Footpaths (1 FP = LEFT/-hw!) + M40 Crash Barriers + Drip Grooves
        if cam_type in ("one_way_left", "one_way_right"):
            vp_x.poly([(-hw, _dk_v(-hw)), (hw, _dk_v(hw)), (hw, -ds_x), (-hw, -ds_x)], layer="CONC_SECTION", closed=True)
        else:
            vp_x.poly([(-hw, _dk_v(-hw)), (0.0, _dk_v(0.0)), (hw, _dk_v(hw)), (hw, -ds_x), (-hw, -ds_x)], layer="CONC_SECTION", closed=True)
        fp_l_w = ctx.foot_w_mm if ctx.foot_count >= 1 else 0.0
        fp_r_w = ctx.foot_w_mm if ctx.foot_count >= 2 else 0.0
        cw_u0 = -hw + ctx.barrier_w_mm + fp_l_w
        cw_u1 = hw - ctx.barrier_w_mm - fp_r_w
        if cw_u1 <= cw_u0 + 500.0:
            cw_u0, cw_u1 = -hcw, hcw
        cw_mid = 0.5 * (cw_u0 + cw_u1)
        if cam_type in ("one_way_left", "one_way_right"):
            vp_x.poly([
                (cw_u0, _dk_v(cw_u0)), (cw_u1, _dk_v(cw_u1)),
                (cw_u1, _dk_v(cw_u1) + ctx.wc_thk_mm), (cw_u0, _dk_v(cw_u0) + ctx.wc_thk_mm),
            ], layer="WEARING_COAT", closed=True)
        else:
            vp_x.poly([
                (cw_u0, _dk_v(cw_u0)), (cw_mid, _dk_v(cw_mid)), (cw_u1, _dk_v(cw_u1)),
                (cw_u1, _dk_v(cw_u1) + ctx.wc_thk_mm), (cw_mid, _dk_v(cw_mid) + ctx.wc_thk_mm), (cw_u0, _dk_v(cw_u0) + ctx.wc_thk_mm),
            ], layer="WEARING_COAT", closed=True)
        if fp_l_w > 100.0:
            vp_x.rect(-hw + ctx.barrier_w_mm, _dk_v(-hw + ctx.barrier_w_mm), cw_u0, _dk_v(cw_u0) + 225.0, layer="APPROACH_SLAB")
        if fp_r_w > 100.0:
            vp_x.rect(cw_u1, _dk_v(cw_u1), hw - ctx.barrier_w_mm, _dk_v(hw - ctx.barrier_w_mm) + 225.0, layer="APPROACH_SLAB")
        for sgn in (-1.0, +1.0):
            v_cb0 = _dk_v(sgn * hw)
            cb_pts = [
                (sgn * hw, v_cb0), (sgn * (hw - ctx.barrier_w_mm), v_cb0 + 12.0),
                (sgn * (hw - ctx.barrier_w_mm), v_cb0 + 185.0), (sgn * (hw - 180.0), v_cb0 + 460.0),
                (sgn * (hw - 120.0), v_cb0 + ctx.barrier_h_mm), (sgn * hw, v_cb0 + ctx.barrier_h_mm),
            ]
            vp_x.poly(cb_pts, layer="CRASH_BARRIER", closed=True)
            vp_x.arc((sgn * (hw - 90.0), -ds_x), 25.0, 0.0, 180.0, layer="CONC_OUTLINE")

        if fam_x == "psc_box":
            pb = ctx.psc_box_mm or {"w_top_box_mm": 0.62 * ctx.deck_w_mm, "w_bot_box_mm": 0.48 * ctx.deck_w_mm, "top_slab_mm": ds_x, "bot_slab_mm": 260.0, "web_thk_mm": 400.0, "cells": 1}
            wt, wb, ts_b, tb_b, tw_b = 0.5 * pb["w_top_box_mm"], 0.5 * pb["w_bot_box_mm"], pb["top_slab_mm"], pb["bot_slab_mm"], pb["web_thk_mm"]
            vp_x.poly([(-wt, -ds_x), (-wb, -d_sup_x), (wb, -d_sup_x), (wt, -ds_x)], layer="CONC_SECTION", closed=True)
            n_c = int(pb.get("cells") or 1)
            cell_tot_top = 2.0 * wt - (n_c + 1) * tw_b
            cell_tot_bot = 2.0 * wb - (n_c + 1) * tw_b
            for c_i in range(n_c):
                ut0 = -wt + tw_b + c_i * (cell_tot_top / n_c + tw_b)
                ut1 = ut0 + cell_tot_top / n_c
                ub0 = -wb + tw_b + c_i * (cell_tot_bot / n_c + tw_b)
                ub1 = ub0 + cell_tot_bot / n_c
                vp_x.poly([(ut0, -ts_b), (ub0, -d_sup_x + tb_b), (ub1, -d_sup_x + tb_b), (ut1, -ts_b)], layer="CONC_OUTLINE", closed=True)
        elif fam_x == "steel_composite":
            st = ctx.steel_spec_mm or {"tft_mm": 25.0, "tfb_mm": 32.0, "tw_mm": 16.0, "bft_mm": 420.0, "bfb_mm": 480.0, "haunch_mm": 75.0}
            tft, tfb, tw_s, bft, bfb = st["tft_mm"], st["tfb_mm"], st["tw_mm"], st["bft_mm"], st["bfb_mm"]
            v_top_fl = -ds_x - st.get("haunch_mm", 75.0)
            v_bot_fl = -d_sup_x
            for idx_g, yg in enumerate(g_ys_x):
                vp_x.poly([(yg - 0.5 * bft - 60.0, -ds_x), (yg + 0.5 * bft + 60.0, -ds_x),
                           (yg + 0.5 * bft, v_top_fl), (yg - 0.5 * bft, v_top_fl)], layer="CONC_OUTLINE", closed=True)
                vp_x.hatch_rect(yg - 0.5 * bft, v_top_fl - tft, yg + 0.5 * bft, v_top_fl, pattern="SOLID", layer="BEARING")
                vp_x.hatch_rect(yg - 0.5 * tw_s, v_bot_fl + tfb, yg + 0.5 * tw_s, v_top_fl - tft, pattern="SOLID", layer="BEARING")
                vp_x.hatch_rect(yg - 0.5 * bfb, v_bot_fl, yg + 0.5 * bfb, v_bot_fl + tfb, pattern="SOLID", layer="BEARING")
                vp_x.line((yg, v_bot_fl - 220.0), (yg, 250.0), layer="CENTERLINE")
                if idx_g < len(g_ys_x) - 1:
                    yg_nx = g_ys_x[idx_g + 1]
                    ym = 0.5 * (yg + yg_nx)
                    vp_x.line((yg, v_top_fl - 120.0), (ym, v_bot_fl + 140.0), layer="SECTION_MARK")
                    vp_x.line((yg_nx, v_top_fl - 120.0), (ym, v_bot_fl + 140.0), layer="SECTION_MARK")
                    vp_x.line((yg, v_bot_fl + 140.0), (yg_nx, v_bot_fl + 140.0), layer="SECTION_MARK")
        elif fam_x == "box_culvert":
            bc = ctx.box_culvert_mm or {"tw_mm": 350.0, "tb_mm": 350.0}
            vp_x.rect(-hw, -d_sup_x, hw, -ds_x, layer="CONC_SECTION")
            vp_x.rect(-hw + bc["tw_mm"], -d_sup_x + bc["tb_mm"], hw - bc["tw_mm"], -ds_x, layer="CONC_OUTLINE")
        elif fam_x != "rcc_slab":
            # Authentic RCC T-Beam (rectangular web + haunches) vs PSC Bulb I-Girder (bottom bulb + top flange)
            w_web_x = max(250.0, float(bw_x or ctx.web_thk_mm or 350.0))
            hw_w = 0.5 * w_web_x
            hw_eb = 0.5 * max(w_web_x + 150.0, ctx.end_block_w_mm if fam_x == "psc_igirder" else (w_web_x + 150.0))
            hw_b = 0.5 * max(w_web_x + 280.0, ctx.bulb_w_mm) if fam_x == "psc_igirder" else hw_w
            v_blb = -d_sup_x + min(ctx.bulb_h_mm, 0.28 * max(600.0, d_sup_x - ds_x))
            for idx_g, yg in enumerate(g_ys_x):
                if yg < -50.0:
                    vp_x.rect(yg - hw_eb, -d_sup_x, yg + hw_eb, -ds_x, layer="CONC_SECTION")
                elif fam_x == "rcc_tbeam":
                    vp_x.poly([
                        (yg - hw_w - 150.0, -ds_x), (yg + hw_w + 150.0, -ds_x),
                        (yg + hw_w, -ds_x - 140.0), (yg + hw_w, -d_sup_x),
                        (yg - hw_w, -d_sup_x), (yg - hw_w, -ds_x - 140.0),
                    ], layer="CONC_SECTION", closed=True)
                else:
                    vp_x.poly([
                        (yg - hw_w - 200.0, -ds_x), (yg + hw_w + 200.0, -ds_x),
                        (yg + hw_w, -ds_x - 120.0), (yg + hw_w, v_blb + 100.0),
                        (yg + hw_b, v_blb), (yg + hw_b, -d_sup_x),
                        (yg - hw_b, -d_sup_x), (yg - hw_b, v_blb),
                        (yg - hw_w, v_blb + 100.0), (yg - hw_w, -ds_x - 120.0),
                    ], layer="CONC_SECTION", closed=True)
                vp_x.line((yg, -d_sup_x - 200.0), (yg, 250.0), layer="CENTERLINE")
                if idx_g < len(g_ys_x) - 1:
                    vp_x.rect(yg + hw_w, -d_sup_x + 250.0, g_ys_x[idx_g + 1] - hw_w, -ds_x, layer="CONC_OUTLINE")

        # C/L BRIDGE + Top Width Dims + Bottom Girder Spacing + Side Depth Dims
        vp_x.line((0.0, -d_sup_x - sh.p(3.2) / vp_x.zoom), (0.0, ctx.barrier_h_mm + sh.p(8.5 if compact_x else 9.8) / vp_x.zoom), layer="CENTERLINE")
        vp_x.text(0.0, ctx.barrier_h_mm + sh.p(9.2 if compact_x else 10.5) / vp_x.zoom, "C/L BRIDGE", height_paper=1.05 if compact_x else 1.18, layer="CENTERLINE", align="CENTER")
        if not compact_x and fam_x in ("rcc_tbeam", "psc_igirder"):
            vp_x.text(-0.52 * hw, -d_sup_x - sh.p(8.2) / vp_x.zoom, "HALF SECTION AT SUPPORT / END DIAPHRAGM", height_paper=1.02, layer="TEXT_NOTE", align="CENTER")
            vp_x.text(+0.52 * hw, -d_sup_x - sh.p(8.2) / vp_x.zoom, "HALF SECTION AT MID-SPAN", height_paper=1.02, layer="TEXT_NOTE", align="CENTER")
        cam_tag = (
            f"{cam_pct:g}% 1-WAY {'LHS' if cam_type == 'one_way_left' else 'RHS'} | {int(ctx.wc_thk_mm)}mm W.C."
            if cam_type in ("one_way_left", "one_way_right")
            else f"{cam_pct:g}% 2-WAY SLOPE | {int(ctx.wc_thk_mm)}mm W.C."
        )
        vp_x.text(0.5 * cw_u1, max(_dk_v(-hw), _dk_v(0.0), _dk_v(hw)) + ctx.wc_thk_mm + sh.p(1.4) / vp_x.zoom, cam_tag, height_paper=0.88 if compact_x else 0.96, layer="TEXT_MAIN", align="CENTER")
        vp_x.dim_h(-hw, ctx.barrier_h_mm, hw, ctx.barrier_h_mm, ctx.barrier_h_mm + sh.p(5.8 if compact_x else 6.8) / vp_x.zoom, height_paper=1.18 if compact_x else 1.35)
        vp_x.dim_h(cw_u0, ctx.barrier_h_mm, cw_u1, ctx.barrier_h_mm, ctx.barrier_h_mm + sh.p(2.8 if compact_x else 3.2) / vp_x.zoom, height_paper=1.12 if compact_x else 1.30)
        if len(g_ys_x) >= 2 and fam_x in ("rcc_tbeam", "psc_igirder", "steel_composite"):
            for idx_g in range(len(g_ys_x) - 1):
                vp_x.dim_h(g_ys_x[idx_g], -d_sup_x, g_ys_x[idx_g + 1], -d_sup_x,
                           -d_sup_x - sh.p(4.0 if compact_x else 4.4) / vp_x.zoom, height_paper=1.06 if compact_x else 1.22)
        vp_x.dim_v(hw, -d_sup_x, hw, 0.0, hw + sh.p(4.2 if compact_x else 4.8) / vp_x.zoom, height_paper=1.18 if compact_x else 1.35)
        vp_x.dim_v(-hw, -ds_x, -hw, 0.0, -hw - sh.p(4.0 if compact_x else 4.6) / vp_x.zoom, height_paper=1.05 if compact_x else 1.18)
        vp_x.dim_v(-hw, 0.0, -hw, ctx.barrier_h_mm, -hw - sh.p(4.0 if compact_x else 4.6) / vp_x.zoom, height_paper=1.05 if compact_x else 1.18)
        vp_x.title_below_paper(184.0, sec_title, x_paper_override=cx_p)

    if is_mixed_02:
        grp1, grp2 = span_groups_02[0], span_groups_02[1]
        max_d_mix = max(float(grp1.get("D_tot_mm") or ctx.super_depth_mm), float(grp2.get("D_tot_mm") or ctx.super_depth_mm))
        s_v1_mix = choose_clean_scale(max((ctx.deck_w_mm + 2400.0) / 108.0, (max_d_mix + 2800.0) / 68.0), min_scale=50.0, max_scale=250.0)
        vp1a = ViewPort2D(sh, cx_paper=82.0, oy_paper=246.0, view_scale=s_v1_mix)
        vp1b = ViewPort2D(sh, cx_paper=222.0, oy_paper=246.0, view_scale=s_v1_mix)
        g1_lbl = f"{str(grp1.get('span_label') or 'SPAN 1').upper()} - {str(grp1.get('type') or ctx.bridge_type).upper()} {float(grp1.get('span_m') or 0):g}m"
        g2_lbl = f"{str(grp2.get('span_label') or 'SPAN 2').upper()} - {str(grp2.get('type') or ctx.bridge_type).upper()} {float(grp2.get('span_m') or 0):g}m"
        _draw_super_xsec_in_vp(
            vp1a,
            bt_x=str(grp1.get("type") or ctx.bridge_type),
            d_sup_x=float(grp1.get("D_tot_mm") or ctx.super_depth_mm),
            ds_x=float(grp1.get("ds_mm") or ctx.slab_thk_mm),
            g_ys_x=list(grp1.get("girder_y_mm") or ctx.girder_y_mm),
            bw_x=float(grp1.get("bw_mm") or ctx.web_thk_mm),
            sec_title=f"SECTION B-B ({g1_lbl})",
            cx_p=82.0,
            compact_x=True,
        )
        _draw_super_xsec_in_vp(
            vp1b,
            bt_x=str(grp2.get("type") or ctx.bridge_type),
            d_sup_x=float(grp2.get("D_tot_mm") or ctx.super_depth_mm),
            ds_x=float(grp2.get("ds_mm") or ctx.slab_thk_mm),
            g_ys_x=list(grp2.get("girder_y_mm") or ctx.girder_y_mm),
            bw_x=float(grp2.get("bw_mm") or ctx.web_thk_mm),
            sec_title=f"SECTION B1-B1 ({g2_lbl})",
            cx_p=222.0,
            compact_x=True,
        )
    else:
        s_v1 = choose_clean_scale(max((ctx.deck_w_mm + 2400.0) / 150.0, (ctx.super_depth_mm + 2800.0) / 72.0), min_scale=30.0, max_scale=200.0)
        vp1 = ViewPort2D(sh, cx_paper=104.0, oy_paper=246.0, view_scale=s_v1)
        _draw_super_xsec_in_vp(
            vp1,
            bt_x=ctx.bridge_type,
            d_sup_x=ctx.super_depth_mm,
            ds_x=ctx.slab_thk_mm,
            g_ys_x=list(ctx.girder_y_mm),
            bw_x=ctx.web_thk_mm,
            sec_title="SECTION B-B - TYPICAL SUPERSTRUCTURE CROSS-SECTION",
            cx_p=104.0,
            compact_x=False,
        )

    # ---- VIEW 2 (Bottom-Left [14..194] x [34..174] mm): TRANSVERSE ELEVATION AT PIER OR ABUTMENT (ZERO PHANTOM PIER ON 1-SPAN!) ----
    brg_stack2 = float(ctx.ped_thk_mm + ctx.brg_thk_mm)
    has_pier_v2 = (ctx.n_spans >= 2 and ctx.family != "box_culvert")
    if has_pier_v2:
        tot_pier_v = ctx.super_depth_mm + brg_stack2 + ctx.pier_cap_h_mm + ctx.pier_shaft_h_mm + ctx.pier_cap_fnd_h_mm + (3200.0 if ctx.pier_found_kind in ("pile", "well") else 800.0)
        tot_pier_w = max(ctx.deck_w_mm, ctx.pier_cap_fnd_l_mm) + 2400.0
        s_v2 = choose_clean_scale(max(tot_pier_w / 150.0, tot_pier_v / 102.0), min_scale=50.0, max_scale=250.0)
        vp2 = ViewPort2D(sh, cx_paper=104.0, oy_paper=164.0, view_scale=s_v2)

        vp2.rect(-hw, -ctx.super_depth_mm, hw, 0.0, layer="CONC_OUTLINE")
        vp2.rect(-hw, 0.0, -hw + ctx.barrier_w_mm, ctx.barrier_h_mm, layer="CRASH_BARRIER")
        vp2.rect(hw - ctx.barrier_w_mm, 0.0, hw, ctx.barrier_h_mm, layer="CRASH_BARRIER")

        v_ct = -ctx.super_depth_mm - brg_stack2
        v_cb = v_ct - ctx.pier_cap_h_mm
        v_ft = v_cb - ctx.pier_shaft_h_mm
        hcl = 0.5 * ctx.pier_cap_l_trans_mm

        brg_ys = ctx.bearing_y_mm if len(ctx.bearing_y_mm) >= 1 else (ctx.girder_y_mm if len(ctx.girder_y_mm) > 1 else [-0.32 * ctx.deck_w_mm, +0.32 * ctx.deck_w_mm])
        ped_hw = 0.5 * ctx.ped_size_mm
        brg_hw = 0.5 * ctx.brg_size_mm
        for yb in brg_ys:
            vp2.rect(yb - ped_hw, v_ct, yb + ped_hw, v_ct + ctx.ped_thk_mm, layer="PEDESTAL")
            vp2.hatch_rect(yb - brg_hw, v_ct + ctx.ped_thk_mm, yb + brg_hw, -ctx.super_depth_mm, pattern="SOLID", layer="BEARING")
        for sgn in (-1.0, +1.0):
            vp2.rect(sgn * (hcl - 450.0), v_ct, sgn * hcl, v_ct + 650.0, layer="BEARING")

        pc_prof = str(getattr(ctx, "pier_cap_profile", "curved") or "curved").lower()
        cw_sh2 = str(getattr(ctx, "pier_wall_cutwater", "semicircular") or "semicircular").lower()
        if pc_prof == "flat" or ctx.pier_type == "wall":
            vp2.rect(-hcl, v_cb, hcl, v_ct, layer="SUBSTRUCTURE")
        else:
            vp2.poly([
                (-hcl + 650.0, v_cb), (-hcl, v_cb + 420.0), (-hcl, v_ct),
                (hcl, v_ct), (hcl, v_cb + 420.0), (hcl - 650.0, v_cb),
            ], layer="SUBSTRUCTURE", closed=True)

        if ctx.pier_type == "wall":
            hw_wall = 0.5 * ctx.pier_wall_w_mm
            vp2.rect(-hw_wall, v_ft, hw_wall, v_cb, layer="SUBSTRUCTURE")
            if cw_sh2 != "square":
                cw_r = min(0.5 * ctx.pier_wall_t_mm * (1.45 if cw_sh2 == "pointed" else 1.0), 0.30 * hw_wall)
                for sgn_cw in (-1.0, +1.0):
                    vp2.line((sgn_cw * (hw_wall - cw_r), v_ft), (sgn_cw * (hw_wall - cw_r), v_cb), layer="CONC_HIDDEN")
            vp2.text(0.0, 0.5 * (v_ft + v_cb), f"WALL PIER ({int(ctx.pier_wall_w_mm)}x{int(ctx.pier_wall_t_mm)}) [{cw_sh2.upper()}]", height_paper=1.18, align="MIDDLE")
        elif ctx.pier_type == "hammer":
            hw_ham = 0.5 * float(ctx.pier_wall_w_mm or (2700.0 + ctx.pier_wall_t_mm))
            vp2.rect(-hw_ham, v_ft, hw_ham, v_cb, layer="SUBSTRUCTURE")
            vp2.line((0.0, v_ft - 300.0), (0.0, v_ct + 200.0), layer="CENTERLINE")
            vp2.text(0.0, 0.5 * (v_ft + v_cb), f"HAMMERHEAD ({int(2.0 * hw_ham)}x{int(ctx.pier_wall_t_mm)})", height_paper=1.16, align="MIDDLE")
        elif ctx.pier_type in ("multi", "pylon") and (len(ctx.pier_col_y_mm) >= 2 or ctx.pier_n_cols >= 2):
            col_ys2 = list(ctx.pier_col_y_mm) if len(ctx.pier_col_y_mm) >= 2 else [
                -0.5 * (ctx.pier_n_cols - 1) * ((ctx.pier_cap_l_trans_mm - 2.4 * ctx.pier_col_dia_mm) / max(1, ctx.pier_n_cols - 1)) + k * ((ctx.pier_cap_l_trans_mm - 2.4 * ctx.pier_col_dia_mm) / max(1, ctx.pier_n_cols - 1))
                for k in range(ctx.pier_n_cols)
            ]
            rc = 0.5 * (float(ctx.longspan_spec_mm.get("pylon_bt_mm") or ctx.pier_col_dia_mm) if ctx.pier_type == "pylon" else ctx.pier_col_dia_mm)
            for yc in col_ys2:
                vp2.rect(yc - rc, v_ft, yc + rc, v_cb, layer="SUBSTRUCTURE")
                if getattr(ctx, "pier_col_collar", True):
                    vp2.rect(yc - 1.15 * rc, v_ft, yc + 1.15 * rc, v_ft + 260.0, layer="SUBSTRUCTURE")
                    vp2.rect(yc - 1.15 * rc, v_cb - 260.0, yc + 1.15 * rc, v_cb, layer="SUBSTRUCTURE")
                vp2.line((yc, v_ft - 300.0), (yc, v_ct + 200.0), layer="CENTERLINE")
        else:
            rc = 0.5 * ctx.pier_col_dia_mm
            vp2.rect(-rc, v_ft, rc, v_cb, layer="SUBSTRUCTURE")
            if getattr(ctx, "pier_col_collar", True):
                vp2.rect(-1.15 * rc, v_ft, 1.15 * rc, v_ft + 260.0, layer="SUBSTRUCTURE")
                vp2.rect(-1.15 * rc, v_cb - 260.0, 1.15 * rc, v_cb, layer="SUBSTRUCTURE")
            vp2.line((0.0, v_ft - 300.0), (0.0, v_ct + 200.0), layer="CENTERLINE")

        if ctx.pier_type == "wall":
            pier_trans_stem_w = float(ctx.pier_wall_w_mm)
        elif ctx.pier_type == "hammer":
            pier_trans_stem_w = float(ctx.pier_wall_w_mm or (2700.0 + ctx.pier_wall_t_mm))
        elif ctx.pier_type in ("multi", "pylon") and (len(ctx.pier_col_y_mm) >= 2 or ctx.pier_n_cols >= 2):
            pier_trans_stem_w = (max(col_ys2) - min(col_ys2)) + 2.0 * rc
        else:
            pier_trans_stem_w = float(ctx.pier_col_dia_mm)
        f_bot2 = _draw_foundation_elev(
            vp2, 0.0, v_ft, ctx.pier_cap_fnd_l_mm, ctx.pier_cap_fnd_h_mm,
            ctx.pier_pile_dia_mm, ctx.pier_pile_n_trans, 2400.0, ctx.pier_found_kind,
            ctx.well_outer_d_mm,
            well_inner_d=ctx.well_inner_d_mm,
            n_wells=ctx.pier_n_wells,
            well_len_mm=ctx.pier_well_len_mm,
            pile_len_mm=ctx.pier_pile_len_mm,
            pile_pitch_mm=ctx.pier_pile_pitch_trans_mm,
            footing_profile=ctx.footing_profile,
            stem_w_mm=pier_trans_stem_w,
            is_transverse=True,
        )
        vp2.dim_h(-hcl, v_ct, hcl, v_ct, v_cb - sh.p(3.5) / vp2.zoom, height_paper=1.32)
        vp2.dim_h(-0.5 * ctx.pier_cap_fnd_l_mm, v_ft - ctx.pier_cap_fnd_h_mm, 0.5 * ctx.pier_cap_fnd_l_mm, v_ft - ctx.pier_cap_fnd_h_mm,
                  f_bot2 - sh.p(3.5) / vp2.zoom, height_paper=1.32)
        vp2.dim_v(-hcl, v_ft, -hcl, v_cb, -0.5 * ctx.pier_cap_fnd_l_mm - sh.p(5.0) / vp2.zoom, height_paper=1.32)
        u_rdim2 = max(hcl, 0.5 * ctx.pier_cap_fnd_l_mm) + sh.p(4.6) / vp2.zoom
        vp2.dim_v(hcl, v_cb, hcl, v_ct, u_rdim2, height_paper=1.22)
        vp2.dim_v(0.5 * ctx.pier_cap_fnd_l_mm, v_ft - ctx.pier_cap_fnd_h_mm, 0.5 * ctx.pier_cap_fnd_l_mm, v_ft, u_rdim2, height_paper=1.22)
        if ctx.pier_type not in ("wall", "hammer"):
            col_tag = f"{ctx.pier_n_cols}xDIA {int(ctx.pier_col_dia_mm)} PIER" if ctx.pier_n_cols >= 2 else f"SINGLE DIA {int(ctx.pier_col_dia_mm)} PIER"
            vp2.text(0.0, 0.5 * (v_ft + v_cb), col_tag, height_paper=1.18, layer="TEXT_NOTE", align="MIDDLE")
        vp2.title_below_paper(36.5, "SECTION C-C - TRANSVERSE SUBSTRUCTURE & FOUNDATION VIEW", x_paper_override=104.0)
    else:
        # 1-Span / Box Bridge: True Transverse Abutment Front Elevation with Pedestals, Transverse Seismic Stoppers & Abutment Foundation!
        tot_ab_v = ctx.super_depth_mm + brg_stack2 + ctx.abut_cap_h_mm + ctx.abut_stem_h_mm + ctx.abut_cap_fnd_h_mm + (2800.0 if ctx.abut_found_kind in ("pile", "well") else 800.0)
        tot_ab_w = max(ctx.deck_w_mm, ctx.abut_cap_fnd_l_mm) + 2400.0
        s_v2 = choose_clean_scale(max(tot_ab_w / 150.0, tot_ab_v / 102.0), min_scale=50.0, max_scale=250.0)
        vp2 = ViewPort2D(sh, cx_paper=104.0, oy_paper=164.0, view_scale=s_v2)

        vp2.rect(-hw, -ctx.super_depth_mm, hw, 0.0, layer="CONC_OUTLINE")
        vp2.rect(-hw, 0.0, -hw + ctx.barrier_w_mm, ctx.barrier_h_mm, layer="CRASH_BARRIER")
        vp2.rect(hw - ctx.barrier_w_mm, 0.0, hw, ctx.barrier_h_mm, layer="CRASH_BARRIER")

        v_ct = -ctx.super_depth_mm - brg_stack2
        v_cb = v_ct - ctx.abut_cap_h_mm
        v_ft = v_cb - ctx.abut_stem_h_mm
        hal = 0.5 * ctx.abut_cap_fnd_l_mm

        brg_ys = ctx.bearing_y_mm if len(ctx.bearing_y_mm) >= 1 else (ctx.girder_y_mm if len(ctx.girder_y_mm) > 1 else [-0.32 * ctx.deck_w_mm, +0.32 * ctx.deck_w_mm])
        ped_hw = 0.5 * ctx.ped_size_mm
        brg_hw = 0.5 * ctx.brg_size_mm
        for yb in brg_ys:
            vp2.rect(yb - ped_hw, v_ct, yb + ped_hw, v_ct + ctx.ped_thk_mm, layer="PEDESTAL")
            vp2.hatch_rect(yb - brg_hw, v_ct + ctx.ped_thk_mm, yb + brg_hw, -ctx.super_depth_mm, pattern="SOLID", layer="BEARING")
        # Outer 800x900x700 Transverse Seismic Stoppers on Abutment Cap
        for sgn in (-1.0, +1.0):
            vp2.rect(sgn * (hal - 800.0), v_ct, sgn * hal, v_ct + 700.0, layer="BEARING")

        vp2.rect(-hal, v_cb, hal, v_ct, layer="SUBSTRUCTURE")
        ab_t_v2 = str(getattr(ctx, "abut_type", "wall") or "wall").lower()
        if ab_t_v2 == "spill":
            rc_sp = max(450.0, 0.55 * ctx.abut_stem_t_mm)
            for y_sp in (-0.68 * hal, 0.0, +0.68 * hal):
                vp2.rect(y_sp - rc_sp, v_ft, y_sp + rc_sp, v_cb, layer="SUBSTRUCTURE")
            vp2.text(0.0, 0.5 * (v_ft + v_cb), "SPILL-THROUGH ABUTMENT (3 COLS)", height_paper=1.15, layer="TEXT_NOTE", align="MIDDLE")
            ab_trans_stem_w = min(ctx.abut_cap_fnd_l_mm, 2.0 * (0.68 * hal + rc_sp))
        else:
            vp2.rect(-hal, v_ft, hal, v_cb, layer="SUBSTRUCTURE")
            ab_trans_stem_w = ctx.abut_cap_fnd_l_mm
            if ab_t_v2 == "cfort":
                for y_cf in (-0.58 * hal, 0.0, +0.58 * hal):
                    vp2.rect(y_cf - 225.0, v_ft, y_cf + 225.0, v_cb, layer="CONC_HIDDEN")
                vp2.text(0.0, 0.5 * (v_ft + v_cb), "COUNTERFORT ABUTMENT", height_paper=1.15, layer="TEXT_NOTE", align="MIDDLE")
            else:
                vp2.text(0.0, 0.5 * (v_ft + v_cb), f"FULL-WIDTH ABUTMENT WALL ({int(ctx.abut_cap_fnd_l_mm)}x{int(ctx.abut_stem_t_mm)})", height_paper=1.12, layer="TEXT_NOTE", align="MIDDLE")
        vp2.line((0.0, v_ft - ctx.abut_cap_fnd_h_mm - 300.0), (0.0, ctx.barrier_h_mm + 200.0), layer="CENTERLINE")
        f_bot2 = _draw_foundation_elev(
            vp2, 0.0, v_ft, ctx.abut_cap_fnd_l_mm, ctx.abut_cap_fnd_h_mm,
            ctx.abut_pile_dia_mm, ctx.abut_pile_n_trans, 2400.0, ctx.abut_found_kind,
            ctx.abut_well_outer_d_mm,
            well_inner_d=ctx.abut_well_inner_d_mm,
            n_wells=ctx.abut_n_wells,
            well_len_mm=ctx.abut_well_len_mm,
            pile_len_mm=ctx.abut_pile_len_mm,
            pile_pitch_mm=ctx.abut_pile_pitch_trans_mm,
            footing_profile=ctx.footing_profile,
            edge_h_mm=ctx.abut_foot_edge_h_mm,
            stem_w_mm=ab_trans_stem_w,
            is_transverse=True,
        )
        vp2.dim_h(-hal, v_ft - ctx.abut_cap_fnd_h_mm, hal, v_ft - ctx.abut_cap_fnd_h_mm, f_bot2 - sh.p(3.5) / vp2.zoom, height_paper=1.30)
        vp2.dim_v(-hal, v_ft, -hal, v_ct, -hal - sh.p(5.0) / vp2.zoom, height_paper=1.28)
        vp2.title_below_paper(36.5, f"SECTION C-C - TRANSVERSE ABUTMENT, STOPPERS & {ctx.abut_found_kind.upper()} FOUNDATION", x_paper_override=104.0)

    # ---- VIEW 3 (Top-Middle [202..291] x [182..285] mm): ENLARGED MEMBER / SPLICE DETAIL (non-mixed bridges only!) ----
    if not is_mixed_02:
        vp3 = ViewPort2D(sh, cx_paper=247.0, oy_paper=252.0, view_scale=40.0)
        if ctx.family == "steel_composite":
            # Bolted Field Splice Detail (EXPERIENCE.md #16 real thicknesses!)
            hw_s = min(1600.0, ctx.steel_spec_mm["hw_mm"])
            tf_s = ctx.steel_spec_mm["tfb_mm"]
            vp3.rect(-950.0, -hw_s, -8.0, 0.0, layer="CONC_OUTLINE")
            vp3.rect(8.0, -hw_s, 950.0, 0.0, layer="CONC_OUTLINE")
            vp3.hatch_rect(-950.0, -tf_s, 950.0, 0.0, pattern="SOLID", layer="BEARING")
            vp3.hatch_rect(-950.0, -hw_s, 950.0, -hw_s + tf_s, pattern="SOLID", layer="BEARING")
            # Web splice cover plate + M24 HSFG bolt grid
            vp3.rect(-320.0, -hw_s + tf_s + 60.0, 320.0, -tf_s - 60.0, layer="PEDESTAL")
            for bx in (-220.0, -100.0, 100.0, 220.0):
                for by in range(int(-hw_s + tf_s + 140.0), int(-tf_s - 100.0), 160):
                    vp3.circle((bx, float(by)), 18.0, layer="BAR_MARK", solid_fill=True)
            vp3.dim_h(-320.0, 0.0, 320.0, 0.0, 240.0, height_paper=1.32)
            vp3.title_below_paper(184.0, "BOLTED HSFG FIELD SPLICE DETAIL", x_paper_override=247.0)
        elif ctx.family == "psc_box":
            # Enlarged PSC Box Inclined Web, Cantilever Fillet & PT Duct Detail
            vp3 = ViewPort2D(sh, cx_paper=247.0, oy_paper=252.0, view_scale=45.0)
            d_det = min(2000.0, ctx.super_depth_mm)
            ts_b = ctx.psc_box_mm["top_slab_mm"]
            tb_b = ctx.psc_box_mm["bot_slab_mm"]
            tw_b = ctx.psc_box_mm["web_thk_mm"]
            vp3.poly([(-1250.0, 0.0), (950.0, 0.0), (950.0, -ts_b), (320.0, -ts_b), (120.0, -ts_b - 180.0),
                      (-120.0, -d_det + tb_b + 160.0), (850.0, -d_det + tb_b), (850.0, -d_det),
                      (-620.0, -d_det), (-280.0, -ts_b), (-1250.0, -ts_b)], layer="CONC_SECTION", closed=True)
            for vd in (-0.42 * d_det, -0.68 * d_det, -d_det + 0.5 * tb_b):
                vp3.circle((-180.0 if vd > -d_det + tb_b else 240.0, vd), 45.0, layer="BAR_MARK")
            vp3.dim_v(950.0, -d_det, 950.0, 0.0, 1180.0, height_paper=1.32)
            vp3.title_below_paper(184.0, "PSC BOX WEB, FILLET & PT DUCT DETAIL", x_paper_override=247.0)
        else:
            # Enlarged Girder/Spine Midspan vs Support Detail (exact true depth, zero 1850mm truncation!)
            d_det = min(2400.0, ctx.super_depth_mm)
            s_v3_d = choose_clean_scale(max(1300.0 / 56.0, (d_det + 560.0) / 56.0), min_scale=35.0, max_scale=65.0)
            vp3 = ViewPort2D(sh, cx_paper=247.0, oy_paper=252.0, view_scale=s_v3_d)
            bw_m = 0.5 * ctx.web_thk_mm
            bw_b = 0.5 * ctx.bulb_w_mm
            vp3.poly([(-480.0, 0.0), (480.0, 0.0), (480.0, -ctx.slab_thk_mm), (bw_m, -ctx.slab_thk_mm - 100.0), (bw_m, -d_det + ctx.bulb_h_mm),
                      (bw_b, -d_det + 0.65 * ctx.bulb_h_mm), (bw_b, -d_det), (-bw_b, -d_det), (-bw_b, -d_det + 0.65 * ctx.bulb_h_mm),
                      (-bw_m, -d_det + ctx.bulb_h_mm), (-bw_m, -ctx.slab_thk_mm - 100.0), (-480.0, -ctx.slab_thk_mm)], layer="CONC_SECTION", closed=True)
            vp3.dim_h(-bw_b, -d_det, bw_b, -d_det, -d_det - 260.0, height_paper=1.32)
            vp3.dim_v(480.0, -d_det, 480.0, 0.0, 680.0, height_paper=1.32)
            vp3.title_below_paper(184.0, "ENLARGED SUPERSTRUCTURE MEMBER PROFILE", x_paper_override=247.0)

    # ---- VIEW 4 (Bottom-Middle [202..291] x [34..174] mm): ZOOMED ABUTMENT CAP, CORBEL & EXP. JOINT ----
    d_v4 = min(2000.0, ctx.super_depth_mm)
    hs_4 = 0.5 * ctx.abut_stem_t_mm
    back_4 = max(hs_4 + ctx.dirt_wall_t_mm, ctx.abut_cap_back_proj_mm)
    front_4 = max(hs_4 + 120.0, ctx.abut_cap_front_proj_mm)
    dw_in4 = -back_4 + ctx.dirt_wall_t_mm
    dw_out4 = -back_4
    v_ct4 = -d_v4 - brg_stack2
    v_cb4 = v_ct4 - ctx.abut_cap_h_mm
    s_v4_d = choose_clean_scale(max((back_4 + 2600.0) / 80.0, (abs(v_cb4) + 1200.0) / 96.0), min_scale=50.0, max_scale=80.0)
    vp4 = ViewPort2D(sh, cx_paper=249.0, oy_paper=152.0, view_scale=s_v4_d)
    vp4.rect(-hs_4, v_cb4 - 550.0, hs_4, v_cb4, layer="SUBSTRUCTURE")
    vp4.break_line_h(0.0, v_cb4 - 550.0, hs_4)
    vp4.poly([(-hs_4, v_cb4), (dw_out4, v_cb4 + 0.48 * ctx.abut_cap_h_mm), (dw_out4, v_ct4),
              (front_4, v_ct4), (front_4, v_cb4 + 0.48 * ctx.abut_cap_h_mm), (hs_4, v_cb4)], layer="SUBSTRUCTURE", closed=True)
    vp4.rect(dw_out4, v_ct4, dw_in4, ctx.wc_thk_mm, layer="SUBSTRUCTURE")
    vp4.poly([(dw_out4, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm), (dw_out4 - 320.0, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm),
              (dw_out4 - 320.0, -420.0), (dw_out4, -720.0)], layer="SUBSTRUCTURE", closed=True)
    vp4.rect(dw_out4 - 1150.0, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm, dw_out4, ctx.wc_thk_mm, layer="APPROACH_SLAB")
    # 150mm PCC levelling course under Approach Slab & 600mm Graded Filter Media behind Abutment (45m D&D DETAIL-'A' standard!)
    vp4.rect(dw_out4 - 1150.0, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm - 150.0, dw_out4 - 320.0, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm, layer="PCC_BED")
    vp4.hatch_rect(dw_out4 - 600.0, v_cb4 - 450.0, dw_out4, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm - 150.0, pattern="ANSI31", scale=22.0, layer="HATCH_SOIL")
    vp4.rect(dw_out4 - 600.0, v_cb4 - 450.0, dw_out4, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm - 150.0, layer="SUBSTRUCTURE")
    vp4.break_line_v(dw_out4 - 1150.0, -85.0, 180.0)
    vp4.rect(dw_in4 + max(40.0, ctx.exp_gap_mm), -d_v4, 1550.0, ctx.wc_thk_mm, layer="CONC_OUTLINE")
    vp4.break_line_v(1550.0, -0.5 * d_v4, 0.5 * d_v4)
    vp4.rect(-ped_hw, v_ct4, ped_hw, -d_v4 - ctx.brg_thk_mm, layer="PEDESTAL")
    vp4.hatch_rect(-brg_hw, -d_v4 - ctx.brg_thk_mm, brg_hw, -d_v4, pattern="SOLID", layer="BEARING")
    vp4.line((0.0, v_cb4 - 700.0), (0.0, 320.0), layer="CENTERLINE")
    vp4.dim_h(dw_out4, ctx.wc_thk_mm, dw_in4, ctx.wc_thk_mm, 360.0, height_paper=1.30)
    vp4.leader_note((dw_in4 + 25.0, ctx.wc_thk_mm), (150.0, 520.0), [f"{int(max(40, ctx.exp_gap_mm))}mm STRIP SEAL JOINT"], side="right", height_paper=1.18)
    vp4.leader_note((dw_out4 - 550.0, -0.5 * ctx.approach_slab_thk_mm), (dw_out4 - 950.0, 460.0), [f"{int(ctx.approach_slab_thk_mm)} APPROACH SLAB + 150 PCC"], side="left", height_paper=1.08)
    vp4.leader_note((dw_out4 - 300.0, v_ct4 - 220.0), (dw_out4 - 980.0, v_ct4 - 480.0), ["600mm FILTER MEDIA"], side="left", height_paper=1.08)
    vp4.leader_note((brg_hw, -d_v4 - 0.5 * ctx.brg_thk_mm), (front_4 + 420.0, -d_v4 - 120.0), ["IRC:83 BEARING (FX/LG/TG/FR)"], side="right", height_paper=1.08)
    vp4.leader_note((ped_hw, v_ct4 + 0.5 * ctx.ped_thk_mm), (front_4 + 420.0, v_ct4 - 380.0), ["M40 PEDESTAL + 8ø MESH 'm1'"], side="right", height_paper=1.08)
    vp4.text(0.0, v_cb4 - 900.0, "C/L STEM & BEARING (e=0)", height_paper=1.08, layer="CENTERLINE", align="CENTER")
    vp4.title_below_paper(36.5, "DETAIL 'A' - SEAT CAP, APPROACH SLAB, FILTER MEDIA & EXP. JOINT", x_paper_override=247.0)

    # ---- RIGHT COLUMN [298 .. 409 mm]: BEARING SECTION + IRC:83 BEARING SCHEDULE + NOTES ----
    b_sc = choose_clean_scale(max((ctx.brg_size_mm + 200.0) / 56.0, (ctx.brg_thk_mm + 120.0) / 24.0), min_scale=10.0, max_scale=25.0)
    vpb = ViewPort2D(sh, cx_paper=353.0, oy_paper=252.0, view_scale=b_sc)
    vpb.rect(-brg_hw, 0.0, brg_hw, float(ctx.brg_thk_mm), layer="BEARING")
    for k_p in (1, 2, 3, 4):
        yk = k_p * (float(ctx.brg_thk_mm) / 5.0)
        vpb.hatch_rect(-brg_hw + 13.0, yk - 2.0, brg_hw - 13.0, yk + 2.0, pattern="SOLID", layer="TITLEBLOCK")
    vpb.dim_h(-brg_hw, float(ctx.brg_thk_mm), brg_hw, float(ctx.brg_thk_mm), float(ctx.brg_thk_mm) + sh.p(5.0) / vpb.zoom, height_paper=1.35)
    vpb.dim_v(brg_hw, 0.0, brg_hw, float(ctx.brg_thk_mm), brg_hw + sh.p(5.5) / vpb.zoom, height_paper=1.35)
    vpb.title_below_paper(235.0, "ELASTOMERIC / POT-PTFE BEARING", x_paper_override=353.0)

    vm = int(round(ctx.brg_vmax_kn))
    hm = int(round(ctx.brg_hmax_kn))
    n_brg_line = max(2, len(brg_ys))
    b_sz_lbl = f"{ctx.brg_size_mm}x{ctx.brg_size_mm}"
    brg_rows = [["LOC.", "NOS", "TYPE", "Vmax", "Hmax", "SIZE"]]
    if ctx.bearings_by_support:
        for s_lbl, binfo in list(ctx.bearings_by_support.items())[:5]:
            is_p = str(s_lbl).upper().startswith("P")
            brg_rows.append([
                str(s_lbl),
                str(binfo.get("n_bearings", n_brg_line)),
                "Fixed/Guided" if is_p else "Free/Guided",
                f"{int(round(float(binfo.get('max_uls_V_kN') or vm)))}kN",
                f"{int(round(float(binfo.get('max_uls_H_kN') or (hm if is_p else hm * 0.45))))}kN",
                b_sz_lbl,
            ])
    else:
        brg_rows.append(["A1 End", str(n_brg_line), "Free/Guided", f"{vm}kN", f"{int(hm*0.45)}kN", b_sz_lbl])
        if ctx.n_spans >= 2 and ctx.family != "box_culvert":
            pier_mult = 1 if (ctx.is_continuous or ctx.pier_twin_offset_mm < 50.0) else 2
            brg_rows.append(["Pier P1", str(n_brg_line * pier_mult), "Fixed/Guided", f"{int(vm*1.12)}kN", f"{hm}kN", b_sz_lbl])
        brg_rows.append(["A2 End", str(n_brg_line), "Free/Guided", f"{vm}kN", f"{int(hm*0.45)}kN", b_sz_lbl])
    brg_title = "IRC:83 BEARING SCHEDULE (LIVE MIDAS):-" if ctx.bearings_by_support else "IRC:83 BEARING SCHEDULE:-"
    y_b_after = _draw_table(sh, 298.0, 222.0, brg_title, [20.0, 11.0, 24.0, 18.0, 18.0, 20.0], brg_rows, row_h_p=5.0, header_first=True)
    notes_gad2 = [
        "BEARINGS PER IRC:83 (PART-II ELASTOMERIC / PART-III POT-PTFE / SPHERICAL) — FIXED, LONG. GUIDED, TRANS. GUIDED & FREE.",
        f"M40 PEDESTALS ({ctx.ped_size_mm}x{ctx.ped_size_mm}x{ctx.ped_thk_mm}) WITH 2 LAYERS Ø8 MESH 'm1' @ 75 C/C & C/L JACKING CLEARANCE.",
        "CROSS-CAMBER 2.5% BOTH SIDES | Ø100 DRAINAGE SPOUTS @ 6.0m C/C | Ø100 PVC WEEP HOLES @ 1000 C/C (1V:20H SLOPE).",
        "REBAR LAPS STAGGERED PER IRC:112 CL. 15.2.2 (MAX 50% BARS AT ANY SECTION, LAP LENGTH >= 60d, STAGGER Lp/3).",
        "SEISMIC STOPPER BLOCKS WITH 40mm FREE SLIDING GAP + 25mm ELASTOMERIC BUFFER PAD PER IRC:SP:114 CL. 7.3.",
    ]
    sh.draw_notes_and_legend_box(298.0, y_b_after - 4.0, 111.0, notes_gad2, include_rebar_legend=False)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH03: SUPERSTRUCTURE & DECK DETAILING + IS:2502 VECTOR BBS
# =============================================================================
def build_parametric_sh03_superstructure(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 75.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-RC-201", sheet_no="03 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        f"SUPERSTRUCTURE & DECK SLAB DETAILING ({ctx.bridge_type.upper()}) + SCHEDULE OF REINFORCEMENT",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    g_cfg = ctx.rebar_cfgs["rcc_girder"]
    d_cfg = ctx.rebar_cfgs["deck_slab"]
    bx_cfg = ctx.rebar_cfgs["box_culvert"]
    L_sp = ctx.spans_mm[0]
    L_g = L_sp - ctx.exp_gap_mm

    # ---- VIEW 1 (Top-Left [14..290] x [182..285] mm): LONGITUDINAL / BOX SUPERSTRUCTURE DETAILING ----
    if ctx.family == "box_culvert":
        bc = ctx.box_culvert_mm
        w_tot = ctx.total_len_mm + 2.0 * bc["tw_mm"]
        h_tot = bc["ts_mm"] + bc["cell_h_mm"] + bc["tb_mm"]
        s_v1 = choose_clean_scale(max((w_tot + 2000.0) / 235.0, (h_tot + 2200.0) / 72.0), min_scale=25.0, max_scale=150.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=258.0, view_scale=s_v1)
        ub0, ub1 = -0.5 * w_tot, 0.5 * w_tot
        vp1.rect(ub0, -h_tot, ub1, 0.0, layer="CONC_SECTION")
        cur_u = ub0 + bc["tw_mm"]
        for c_i in range(ctx.n_spans):
            cw_c = ctx.spans_mm[c_i]
            hn = bc["haunch_mm"]
            vp1.poly([
                (cur_u, -h_tot + bc["tb_mm"] + hn), (cur_u + hn, -h_tot + bc["tb_mm"]),
                (cur_u + cw_c - hn, -h_tot + bc["tb_mm"]), (cur_u + cw_c, -h_tot + bc["tb_mm"] + hn),
                (cur_u + cw_c, -bc["ts_mm"] - hn), (cur_u + cw_c - hn, -bc["ts_mm"]),
                (cur_u + hn, -bc["ts_mm"]), (cur_u, -bc["ts_mm"] - hn),
            ], layer="CONC_OUTLINE", closed=True)
            # 45-deg Corner Haunch Bars H1 (SP:34 inward!)
            vp1.line((cur_u - 120.0, -bc["ts_mm"] - hn - 160.0), (cur_u + hn + 160.0, -bc["ts_mm"] + 120.0), layer="REBAR_SEC")
            vp1.line((cur_u - 120.0, -h_tot + bc["tb_mm"] + hn + 160.0), (cur_u + hn + 160.0, -h_tot + bc["tb_mm"] - 120.0), layer="REBAR_SEC")
            cur_u += cw_c + bc["tw_mm"]
        # Outer & Inner Top/Bottom Hooked Mats (B1, B2) + Wall Verticals (W1)
        vp1.rect(ub0 + 55.0, -h_tot + 55.0, ub1 - 55.0, -55.0, layer="REBAR_MAIN")
        vp1.line((ub0 + 110.0, -bc["ts_mm"] + 55.0), (ub1 - 110.0, -bc["ts_mm"] + 55.0), layer="REBAR_TOP_DASH")
        vp1.line((ub0 + 110.0, -h_tot + bc["tb_mm"] - 55.0), (ub1 - 110.0, -h_tot + bc["tb_mm"] - 55.0), layer="REBAR_TOP_DASH")
        # IS:2502 Bar Distribution Range Path for box slab main bars
        vp1.bar_range((ub0 + 120.0, -0.5 * bc["ts_mm"]), (ub1 - 120.0, -0.5 * bc["ts_mm"]), (0.0, -0.5 * bc["ts_mm"]),
                      f"B1 T{bx_cfg.main_dia_mm}@{int(bx_cfg.main_spacing_mm)}", mark=None, offset_dir="down", text_h_paper=1.08)
        vp1.dim_h(ub0, 0.0, ub1, 0.0, sh.p(5.5) / vp1.zoom, height_paper=1.35)
        vp1.bar_callout((0.0, -55.0), (0.0, sh.p(11.0) / vp1.zoom), "B1", f"{bx_cfg.main_dia_mm}ø@{int(bx_cfg.main_spacing_mm)}", "right")
        vp1.bar_callout((ub1 - 55.0, -0.5 * h_tot), (ub1 + sh.p(7.5) / vp1.zoom, -0.5 * h_tot), "W1", f"{bx_cfg.main_dia_mm}ø@{int(bx_cfg.main_spacing_mm)}", "right")
        vp1.title_below_paper(184.0, f"MONOLITHIC {ctx.n_spans}-CELL RCC BOX REINFORCEMENT SECTION (SP:34)", x_paper_override=152.0)
    elif ctx.family == "psc_igirder":
        # ---------------------------------------------------------------------
        # AUTHENTIC CONSULTANT PSC I-GIRDER (Matches Kapil Sir's 05 Cable Profiles + 06 Coords + 07 Anchorage DXFs!)
        # Top-Left: HALF-SPAN SYMMETRY ELEVATION (2x Larger Scale!) with 4 Parabolic PT Cables (C1..C4) + End-Block Bursting Spirals
        # ---------------------------------------------------------------------
        L_half = 0.5 * L_g
        D_g = ctx.super_depth_mm
        ds_g = ctx.slab_thk_mm
        eb_len = min(1800.0, max(1200.0, 0.06 * L_g))
        s_v1 = choose_clean_scale(max((L_half + 2400.0) / 230.0, (D_g + 1800.0) / 68.0), min_scale=35.0, max_scale=125.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=258.0, view_scale=s_v1)
        ug0, ug1 = -0.5 * L_half, +0.5 * L_half  # Left = Girder End, Right = C/L Symmetry (Mid-Span)

        # Deck Slab + Precast PSC I-Girder Web + End-Block Solid Zone + Bearing
        vp1.rect(ug0, -ds_g, ug1, 0.0, layer="CONC_OUTLINE")
        vp1.rect(ug0, -D_g, ug1, -ds_g, layer="CONC_OUTLINE")
        vp1.rect(ug0, -D_g, ug0 + eb_len, -ds_g, layer="CONC_SECTION")
        vp1.hatch_rect(ug0 + 400.0 - 225.0, -D_g - 150.0, ug0 + 400.0 + 225.0, -D_g, pattern="SOLID", layer="BEARING")
        vp1.line((ug0 + 400.0, -D_g - sh.p(5.2) / vp1.zoom), (ug0 + 400.0, 180.0), layer="CENTERLINE")
        vp1.text(ug0 + 400.0, -D_g - sh.p(6.8) / vp1.zoom, "C/L BRG", height_paper=1.00, layer="CENTERLINE", align="CENTER")

        # Right-Edge C/L SYMMETRY Butterfly Line
        vp1.line((ug1, -D_g - sh.p(5.0) / vp1.zoom), (ug1, sh.p(9.5) / vp1.zoom), layer="CENTERLINE")
        vp1.text(ug1, sh.p(10.8) / vp1.zoom, "C/L SYMMETRY (MID-SPAN)", height_paper=1.02, layer="CENTERLINE", align="CENTER")
        # Symmetry double-ticks on right edge
        for vy_s in (-0.30 * D_g, -0.70 * D_g):
            vp1.line((ug1 - sh.p(1.4) / vp1.zoom, vy_s - sh.p(0.6) / vp1.zoom), (ug1 + sh.p(1.4) / vp1.zoom, vy_s + sh.p(0.6) / vp1.zoom), layer="SECTION_MARK")

        # 4 Parabolic Post-Tensioning Cables (C1..C4: 19T15.2 / 12T15.2 HDPE Ø90mm)
        # Anchor heights from soffit: stacked @ ~350-400mm c/c; Mid-span heights: bottom bulb (120, 120, 120, 290mm)
        web_h = max(900.0, D_g - ds_g)
        anc_step = min(400.0, max(240.0, (web_h - 460.0) / 3.0))
        y_anc_list = [280.0 + k * anc_step for k in range(4)]   # height above soffit at support end (mm)
        y_mid_list = [120.0, 130.0, 145.0, 300.0]               # height above soffit at mid-span (mm)
        cable_coords_rows = [["CABLE", "0.00L", "0.125L", "0.25L", "0.375L", "0.50L"]]

        for ci in range(4):
            ya, ym = y_anc_list[ci], y_mid_list[ci]
            pts_c = []
            for kp in range(21):
                s_frac = kp / 20.0  # 0 at end -> 1 at mid-span (0.50L)
                u_p = ug0 + 60.0 + s_frac * (L_half - 60.0)
                y_soff = ym + (ya - ym) * ((1.0 - s_frac) ** 2)
                pts_c.append((u_p, -D_g + y_soff))
            vp1.poly(pts_c, layer="REBAR_MAIN" if ci in (0, 3) else "REBAR_SEC", closed=False)
            # Anchorage cone block at left end + bursting spiral zigzag inside end-block!
            vp1.rect(ug0 - 60.0, -D_g + ya - 75.0, ug0 + 95.0, -D_g + ya + 75.0, layer="BAR_MARK")
            z_zig = [(ug0 + 115.0 + k_z * 58.0, -D_g + ya + (55.0 if k_z % 2 == 0 else -55.0)) for k_z in range(8)]
            vp1.poly(z_zig, layer="REBAR_STIRRUP", closed=False)
            # Populate exact Cable Coordinate Table row (Y mm from soffit at 0.00L .. 0.50L)
            row_vals = [f"C{ci+1} (Y)"]
            for sf in (0.0, 0.25, 0.50, 0.75, 1.0):
                row_vals.append(str(int(round(ym + (ya - ym) * ((1.0 - sf) ** 2)))))
            cable_coords_rows.append(row_vals)

        # Untensioned Bulb Bars (P1) & Top Hangers (P2) + Zoned Web Stirrups (PS1 / PS2)
        vp1.line((ug0 + 60.0, -D_g + 55.0), (ug1, -D_g + 55.0), layer="REBAR_TOP_DASH")
        vp1.line((ug0 + 60.0, -ds_g - 55.0), (ug1, -ds_g - 55.0), layer="REBAR_TOP_DASH")
        u_z1 = ug0 + 0.50 * L_half  # = 0.25L of full span!
        for kz in range(9):
            us_e = ug0 + eb_len + 80.0 + kz * max(120.0, (u_z1 - ug0 - eb_len - 120.0) / 8.0)
            if us_e < u_z1:
                vp1.line((us_e, -D_g + 55.0), (us_e, -60.0), layer="REBAR_STIRRUP")
        for km in range(1, 8):
            us_m = u_z1 + km * (ug1 - u_z1) / 8.0
            vp1.line((us_m, -D_g + 55.0), (us_m, -60.0), layer="REBAR_STIRRUP")
        # IS:2502 Bar Distribution Range Paths for zoned web stirrups (End Zone & Mid-Span)
        vp1.bar_range((ug0 + eb_len + 80.0, -0.34 * D_g), (u_z1, -0.34 * D_g), (0.5 * (ug0 + eb_len + 80.0 + u_z1), -0.34 * D_g),
                      f"T{g_cfg.stirrup_dia_mm}@{int(g_cfg.stirrup_spc_end_mm)} END", mark=None, offset_dir="up", text_h_paper=1.02)
        vp1.bar_range((u_z1 + 80.0, -0.34 * D_g), (ug1 - 80.0, -0.34 * D_g), (0.5 * (u_z1 + ug1), -0.34 * D_g),
                      f"T{g_cfg.stirrup_dia_mm}@{int(g_cfg.stirrup_spc_mid_mm)} MID", mark=None, offset_dir="up", text_h_paper=1.02)

        # 3-Zone Top Bracket Chain + End-Block Dim + Callouts
        vp1.dim_h(ug0, 0.0, ug0 + eb_len, 0.0, sh.p(3.6) / vp1.zoom, text_override=f"EB={int(eb_len)}", height_paper=1.05)
        vp1.dim_h(ug0 + eb_len, 0.0, u_z1, 0.0, sh.p(3.6) / vp1.zoom, text_override=f"PS1 @{int(g_cfg.stirrup_spc_end_mm)}", height_paper=1.08)
        vp1.dim_h(u_z1, 0.0, ug1, 0.0, sh.p(3.6) / vp1.zoom, text_override=f"PS2 @{int(g_cfg.stirrup_spc_mid_mm)}", height_paper=1.08)
        vp1.dim_h(ug0, 0.0, ug1, 0.0, sh.p(7.8) / vp1.zoom, text_override=f"HALF SPAN = {int(round(L_half))} (FULL L={int(round(L_g))})", height_paper=1.22)
        vp1.dim_v(ug0, -D_g, ug0, 0.0, ug0 - sh.p(5.2) / vp1.zoom, height_paper=1.20)
        vp1.leader_note(
            (ug0 + 0.62 * L_half, -D_g + 150.0),
            (ug0 + 0.68 * L_half, -D_g - sh.p(6.4) / vp1.zoom),
            [f"{max(4, len(ctx.pt_cables_spec))}x19T15.2 PT CABLES (SH09)"],
            side="right",
            height_paper=1.35,
        )
        vp1.bar_callout((ug0 + 300.0, -D_g + y_anc_list[2]), (ug0 - sh.p(12.2) / vp1.zoom, -D_g + y_anc_list[2]), "EB1", "T16 SPIRAL", "left", radius_paper=1.45)
        vp1.title_below_paper(184.0, "HALF-SPAN SYMMETRY PSC I-GIRDER PT CABLE PROFILE & END-BLOCK", x_paper_override=152.0)

        # ---- BOTTOM ZONE FOR PSC I-GIRDER (3 CONSULTANT PANELS: VIEW 1-1 + SEC 2-2 + COORD TABLE & CHAIR DETAIL) ----
        d_sec = min(2100.0, D_g)
        s_psc_sec = choose_clean_scale(max(1350.0 / 54.0, (d_sec + 520.0) / 88.0), min_scale=25.0, max_scale=45.0)
        # Panel A (cx=46): VIEW 1-1 — END BLOCK FACE & 4 STACKED ANCHORAGE POCKETS (Matches 05/07 DXF!)
        vp2a = ViewPort2D(sh, cx_paper=46.0, oy_paper=152.0, view_scale=s_psc_sec)
        hw_eb = 0.5 * max(ctx.bulb_w_mm, ctx.end_block_w_mm, 620.0)
        vp2a.rect(-hw_eb, -d_sec, hw_eb, -ds_g, layer="CONC_SECTION")
        vp2a.rect(-hw_eb - 180.0, -ds_g, hw_eb + 180.0, 0.0, layer="CONC_OUTLINE")
        vp2a.line((0.0, -d_sec - 180.0), (0.0, 160.0), layer="CENTERLINE")
        for ci, ya in enumerate(y_anc_list):
            v_pkt = -d_sec + min(d_sec - ds_g - 180.0, ya)
            vp2a.rect(-135.0, v_pkt - 115.0, 135.0, v_pkt + 115.0, layer="BAR_MARK")
            vp2a.circle((0.0, v_pkt), 85.0, layer="REBAR_STIRRUP")
            vp2a.text(0.0, v_pkt, str(ci + 1), height_paper=1.08, layer="BAR_MARK", align="MIDDLE")
        vp2a.dim_h(-hw_eb, -d_sec, hw_eb, -d_sec, -d_sec - 230.0, height_paper=1.12)
        vp2a.dim_v(-hw_eb, -d_sec + y_anc_list[0], -hw_eb, -d_sec + y_anc_list[1], -hw_eb - 260.0, height_paper=1.05)
        vp2a.dim_v(-hw_eb, -d_sec + y_anc_list[1], -hw_eb, -d_sec + y_anc_list[2], -hw_eb - 260.0, height_paper=1.05)
        vp2a.title_below_paper(36.5, "VIEW 1-1: END ANCHORAGE BLOCK", x_paper_override=46.0)

        # Panel B (cx=124): SECTION 2-2 — MID-SPAN BULB, 4 HDPE PT DUCTS (1,3,2 + 4) & UNTENSIONED CAGE!
        vp2b = ViewPort2D(sh, cx_paper=124.0, oy_paper=152.0, view_scale=s_psc_sec)
        hw_b = 0.5 * max(600.0, ctx.bulb_w_mm)
        hw_w = 0.5 * max(240.0, ctx.web_thk_mm)
        vp2b.poly([
            (-620.0, 0.0), (620.0, 0.0), (620.0, -ds_g), (hw_w + 140.0, -ds_g),
            (hw_w, -ds_g - 110.0), (hw_w, -d_sec + 320.0), (hw_b, -d_sec + 220.0),
            (hw_b, -d_sec), (-hw_b, -d_sec), (-hw_b, -d_sec + 220.0),
            (-hw_w, -d_sec + 320.0), (-hw_w, -ds_g - 110.0), (-hw_w - 140.0, -ds_g), (-620.0, -ds_g),
        ], layer="CONC_SECTION", closed=True)
        # Live 1:1 Active-Template Sliced Rebar for PSC Mid-Span Section 2-2 (falls back to schematic if unavailable)
        le_psc = ctx.live_rebar_eval.get("rcc_girder")
        psc_live_ok = False
        if le_psc:
            g_ys_p = list((le_psc.get("params_mm") or {}).get("girderYmm") or ctx.girder_y_mm or [0.0])
            x_g0_p = min(g_ys_p, key=lambda v: abs(float(v))) if g_ys_p else 0.0
            d_live_p = max(400.0, float((le_psc.get("params_mm") or {}).get("girderD") or D_g))
            psc_sl = slice_live_rebar_section_into_vp(
                vp2b,
                le_psc,
                cut_axis="y",
                cut_val=0.0,
                u_axis="x",
                v_axis="z",
                map_uv_fn=lambda ru, rv: (ru - x_g0_p, (rv / d_live_p) * d_sec - d_sec),
                filter_pt_fn=lambda pt: abs(pt[0] - x_g0_p) <= max(680.0, hw_b + 360.0),
                exclude_subdomains={"crash_barrier"},
                bounds_uv=(-630.0, 630.0, -d_sec - 10.0, 10.0),
            )
            psc_live_ok = bool(psc_sl.get("drawn"))
        if not psc_live_ok:
            vp2b.rect(-hw_w + 40.0, -d_sec + 45.0, hw_w - 40.0, -45.0, layer="REBAR_STIRRUP")
            vp2b.rect(-hw_b + 45.0, -d_sec + 45.0, hw_b - 45.0, -d_sec + 235.0, layer="REBAR_STIRRUP")
            for ux_p in (-hw_b + 75.0, -0.35 * hw_b, +0.35 * hw_b, hw_b - 75.0):
                vp2b.circle((ux_p, -d_sec + 60.0), 11.0, layer="REBAR_DOT", solid_fill=True)
        # 4 HDPE PT Ducts (1, 3, 2 on lower row @ y=125mm + 4 centered above @ y=285mm)
        for d_lbl, ux_d, vy_d in [("1", -165.0, -d_sec + 125.0), ("3", 0.0, -d_sec + 125.0), ("2", +165.0, -d_sec + 125.0), ("4", 0.0, -d_sec + 275.0)]:
            vp2b.circle((ux_d, vy_d), 44.0, layer="BAR_MARK")
            vp2b.text(ux_d, vy_d, d_lbl, height_paper=0.90, layer="BAR_MARK", align="MIDDLE")
        vp2b.line((-590.0, -45.0), (590.0, -45.0), layer="REBAR_TOP_DASH")
        vp2b.line((-590.0, -ds_g + 45.0), (590.0, -ds_g + 45.0), layer="REBAR_MAIN")
        vp2b.dim_h(-hw_b, -d_sec, hw_b, -d_sec, -d_sec - 230.0, height_paper=1.15)
        vp2b.dim_v(-620.0, -d_sec, -620.0, 0.0, -790.0, height_paper=1.15)
        vp2b.bar_callout((hw_w - 40.0, -0.52 * d_sec), (660.0, -0.52 * d_sec), "PS1", f"2L-{max(12, g_cfg.stirrup_dia_mm)}ø", "right", radius_paper=1.40)
        vp2b.bar_callout((-hw_b + 75.0, -d_sec + 60.0), (-640.0, -d_sec + 60.0), "P1", f"{g_cfg.main_count}-T{g_cfg.main_dia_mm} BULB", "left", radius_paper=1.40)
        vp2b.title_below_paper(36.5, "SECTION 2-2: MID-SPAN DUCTS & CAGE", x_paper_override=124.0)

        # Panel C-Top (x=176..291, y=126..175): PT CABLE COORDINATES TABLE (Directly from Kapil Sir's 06 Cable Coordinates.dxf!)
        y_ct_end = _draw_table(sh, 176.0, 172.0, "PT CABLE ORDINATES Y (mm FROM SOFFIT):-", [21.0, 18.0, 19.0, 19.0, 19.0, 18.0], cable_coords_rows, row_h_p=5.6, header_first=True)
        sh.text((sh.p(176.0), sh.p(y_ct_end - 3.5)), "NOTE: STRESS FROM BOTH ENDS SIMULTANEOUSLY (MULTIPULL JACK).", height_paper=1.02, layer="BAR_MARK")

        # Panel C-Bottom-Left (cx=205): DETAIL 'A' — CABLE SUPPORT CHAIR (1:10) (Matches 05 Cable Profiles.dxf!)
        vp_ch = ViewPort2D(sh, cx_paper=204.0, oy_paper=74.0, view_scale=12.0)
        vp_ch.line((-130.0, -210.0), (-130.0, 210.0), layer="CONC_OUTLINE")
        vp_ch.line((+130.0, -210.0), (+130.0, 210.0), layer="CONC_OUTLINE")
        vp_ch.line((-85.0, -195.0), (-85.0, 195.0), layer="REBAR_STIRRUP")
        vp_ch.line((+85.0, -195.0), (+85.0, 195.0), layer="REBAR_STIRRUP")
        vp_ch.circle((0.0, 0.0), 45.0, layer="BAR_MARK")
        vp_ch.poly([(-85.0, 60.0), (-50.0, -52.0), (50.0, -52.0), (85.0, 60.0)], layer="REBAR_MAIN", closed=False)
        vp_ch.text(0.0, -245.0, "T10 CHAIR @1000 C/C", height_paper=0.95, layer="TEXT_MAIN", align="CENTER")
        vp_ch.title_below_paper(36.5, "DETAIL 'A': CABLE CHAIR", x_paper_override=204.0)

        # Panel C-Bottom-Right (cx=263): M40 CRASH BARRIER R/F (1:30)
        vp4 = ViewPort2D(sh, cx_paper=266.0, oy_paper=62.0, view_scale=30.0)
        vp4.poly([(-760.0, 0.0), (-500.0, 0.0), (-500.0, 185.0), (-330.0, 460.0), (-270.0, 950.0),
                  (0.0, 950.0), (0.0, -220.0), (-760.0, -220.0)], layer="CONC_SECTION", closed=True)
        vp4.poly([(-580.0, -175.0), (-45.0, -175.0), (-45.0, 905.0), (-235.0, 905.0), (-290.0, 450.0), (-455.0, 175.0), (-455.0, -130.0)],
                 layer="REBAR_MAIN", closed=False)
        for ub, vb in [(-80, 850), (-205, 850), (-80, 580), (-250, 580), (-80, 280), (-390, 200)]:
            vp4.circle((float(ub), float(vb)), 8.0, layer="REBAR_DOT", solid_fill=True)
        vp4.bar_callout((-290.0, 450.0), (-590.0, 560.0), "CB1", "16ø@150", "left", radius_paper=1.45)
        vp4.title_below_paper(36.5, "M40 CRASH BARRIER", x_paper_override=262.0)

        # Right Column BBS & PSC Notes
        y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh03, row_h_p=6.5)
        notes_psc = [
            f"POST-TENSIONING: 4 CABLES/GIRDER (19T15.2 LOW-RELAX STRANDS, fpu=1860 MPa, HDPE Ø90 DUCTS).",
            f"CONCRETE M{max(40, ctx.fck_super)} PRECAST GIRDER / M40 DECK & CRASH BARRIER; TMT {ctx.rebar_grade}.",
            "PROVIDE T16 BURSTING SPIRALS @ 50 PITCH + T8 MESH TYPE-A BEHIND EACH ANCHORAGE CONE.",
            "CABLE SUPPORT CHAIRS (T10 U-BARS) TACK-WELDED TO WEB STIRRUPS @ 1000 C/C MAX.",
        ]
        sh.draw_notes_and_legend_box(297.0, y_after - 3.0, 112.0, notes_psc, include_rebar_legend=True)
        auto_deoverlap_sheet_texts(sh)
        enforce_cad_dxf_standards(sh.doc)
        return sh

    elif ctx.family == "rcc_tbeam":
        # ---------------------------------------------------------------------
        # AUTHENTIC CONSULTANT RCC T-GIRDER (Matches Kapil Sir's 003 Reinf + 005 Cross Girder + 006 Deck Slab DXFs!)
        # Top: HALF-SPAN SYMMETRY ELEVATION (2x Larger Scale!) + 3 Progressive Sections (A-A, B-B, D-D) + Full Deck Plan
        # ---------------------------------------------------------------------
        L_half = 0.5 * L_g
        D_g = ctx.super_depth_mm
        ds_g = ctx.slab_thk_mm
        s_v1 = choose_clean_scale(max((L_half + 2200.0) / 230.0, (D_g + 1800.0) / 68.0), min_scale=30.0, max_scale=125.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=258.0, view_scale=s_v1)
        ug0, ug1 = -0.5 * L_half, +0.5 * L_half  # Left = Support End, Right = C/L Symmetry (Mid-Span)

        # Concrete Elevation (Deck + Girder Web + End-Block Flare Zone + Bearing)
        eb_len = min(1500.0, max(900.0, 0.14 * L_half))
        vp1.rect(ug0, -ds_g, ug1, 0.0, layer="CONC_OUTLINE")
        vp1.rect(ug0, -D_g, ug1, -ds_g, layer="CONC_OUTLINE")
        vp1.rect(ug0, -D_g, ug0 + eb_len, -ds_g, layer="CONC_SECTION")
        vp1.hatch_rect(ug0 + 400.0 - 225.0, -D_g - 150.0, ug0 + 400.0 + 225.0, -D_g, pattern="SOLID", layer="BEARING")
        vp1.line((ug0 + 400.0, -D_g - sh.p(5.2) / vp1.zoom), (ug0 + 400.0, 180.0), layer="CENTERLINE")
        vp1.text(ug0 + 400.0, -D_g - sh.p(6.8) / vp1.zoom, "C/L BRG", height_paper=1.02, layer="CENTERLINE", align="CENTER")

        # Right-Edge C/L SYMMETRY Butterfly Line
        vp1.line((ug1, -D_g - sh.p(5.0) / vp1.zoom), (ug1, sh.p(9.5) / vp1.zoom), layer="CENTERLINE")
        vp1.text(ug1, sh.p(10.8) / vp1.zoom, "C/L SYMMETRY (MID-SPAN)", height_paper=1.02, layer="CENTERLINE", align="CENTER")
        for vy_s in (-0.30 * D_g, -0.70 * D_g):
            vp1.line((ug1 - sh.p(1.4) / vp1.zoom, vy_s - sh.p(0.6) / vp1.zoom), (ug1 + sh.p(1.4) / vp1.zoom, vy_s + sh.p(0.6) / vp1.zoom), layer="SECTION_MARK")

        # Main Thru Bar G1 + Curtailed Bar G2 @ exact `g_cfg.cut_ratio` + Top Hanger + Web Face Skin Bar
        vb1 = -D_g + 60.0
        vb2 = vb1 + 72.0
        cut_r = max(0.10, min(0.32, float(g_cfg.cut_ratio or 0.20)))
        cut_len = cut_r * L_g
        u_cut = min(ug1 - 0.18 * L_half, ug0 + cut_len)
        vp1.poly([(ug0 + 55.0, vb1 + 360.0), (ug0 + 55.0, vb1), (ug1, vb1)], layer="REBAR_MAIN", closed=False)
        vp1.poly([(u_cut - 350.0, -140.0), (u_cut, vb2), (ug1, vb2)], layer="REBAR_SEC", closed=False)
        vp1.line((ug0 + 55.0, -60.0), (ug1, -60.0), layer="REBAR_TOP_DASH")
        vp1.line((ug0 + 55.0, -0.52 * D_g), (ug1, -0.52 * D_g), layer="REBAR_SEC")

        # Zoned Stirrups (0.25L End Zone GS1 + 0.25L Mid Zone GS2 in half-span)
        u_z1 = ug0 + 0.50 * L_half
        for kz in range(9):
            us_e = ug0 + 180.0 + kz * (u_z1 - ug0 - 220.0) / 8.0
            vp1.line((us_e, -D_g + 60.0), (us_e, -55.0), layer="REBAR_STIRRUP")
        for km in range(1, 7):
            us_m = u_z1 + km * (ug1 - u_z1) / 7.0
            vp1.line((us_m, -D_g + 60.0), (us_m, -55.0), layer="REBAR_STIRRUP")
        # IS:2502 Bar Distribution Range Paths for zoned web stirrups (End Zone GS1 & Mid-Span GS2)
        vp1.bar_range((ug0 + 180.0, -0.32 * D_g), (u_z1, -0.32 * D_g), (0.5 * (ug0 + 180.0 + u_z1), -0.32 * D_g),
                      f"T{g_cfg.stirrup_dia_mm}@{int(g_cfg.stirrup_spc_end_mm)} END", mark=None, offset_dir="up", text_h_paper=1.00)
        vp1.bar_range((u_z1 + 60.0, -0.32 * D_g), (ug1 - 60.0, -0.32 * D_g), (0.5 * (u_z1 + ug1), -0.32 * D_g),
                      f"T{g_cfg.stirrup_dia_mm}@{int(g_cfg.stirrup_spc_mid_mm)} MID", mark=None, offset_dir="up", text_h_paper=1.00)

        # Section Cut Markers (D-D End, B-B Quarter, A-A Mid-Span)
        for slbl, ux_s in [("D", ug0 + 620.0), ("B", ug0 + 0.48 * L_half), ("A", ug1 - 380.0)]:
            vp1.text(ux_s, sh.p(1.8) / vp1.zoom, slbl, height_paper=1.08, layer="SECTION_MARK", align="CENTER")

        # Exact Top Bracket Chain + Curtailment Dim + Bar Bubbles
        vp1.dim_h(ug0, 0.0, u_z1, 0.0, sh.p(4.4) / vp1.zoom, text_override=f"0.25L (GS1 @{int(g_cfg.stirrup_spc_end_mm)})", height_paper=1.10)
        vp1.dim_h(u_z1, 0.0, ug1, 0.0, sh.p(4.4) / vp1.zoom, text_override=f"0.25L (GS2 @{int(g_cfg.stirrup_spc_mid_mm)})", height_paper=1.10)
        vp1.dim_h(ug0, 0.0, ug1, 0.0, sh.p(8.4) / vp1.zoom, text_override=f"HALF SPAN = {int(round(L_half))} (FULL L={int(round(L_g))})", height_paper=1.22)
        vp1.dim_h(ug0 + 400.0, -D_g, u_cut, -D_g, -D_g - sh.p(3.6) / vp1.zoom, text_override=f"CUT={int(round(cut_len))} ({int(round(cut_r*100))}%L)", height_paper=1.08)
        vp1.dim_v(ug0, -D_g, ug0, 0.0, ug0 - sh.p(5.2) / vp1.zoom, height_paper=1.20)
        vp1.bar_callout((ug0 + 0.56 * L_half, vb1), (ug0 + 0.50 * L_half, -D_g - sh.p(6.8) / vp1.zoom), "G1", f"{g_cfg.main_count}-{g_cfg.main_dia_mm}ø THRU", "left", radius_paper=1.50)
        vp1.bar_callout((ug0 + 0.78 * L_half, vb2), (ug0 + 0.82 * L_half, -D_g - sh.p(6.8) / vp1.zoom), "G2", f"{g_cfg.sec_count}-{g_cfg.sec_dia_mm}ø CURT.", "right", radius_paper=1.50)
        vp1.bar_callout((ug0 + 0.22 * L_half, -0.5 * D_g), (ug0 - sh.p(12.0) / vp1.zoom, -0.5 * D_g), "GS1", f"{g_cfg.stirrup_legs}L-{g_cfg.stirrup_dia_mm}ø@{int(g_cfg.stirrup_spc_end_mm)}", "left", radius_paper=1.45)
        vp1.title_below_paper(184.0, f"HALF-SPAN SYMMETRY RCC T-GIRDER ELEVATION ({g_cfg.template_name[:28].upper()})", x_paper_override=152.0)

        # ---- BOTTOM-LEFT (3 PROGRESSIVE SECTIONS: A-A MID-SPAN, B-B QUARTER, D-D SUPPORT END-BLOCK! Matches 003 Reinf DXF!) ----
        d_sec = min(1950.0, D_g)
        s_tb_sec = choose_clean_scale(max(1350.0 / 48.0, (d_sec + 520.0) / 88.0), min_scale=25.0, max_scale=45.0)
        hw_w = 0.5 * max(320.0, ctx.web_thk_mm)
        hw_eb = 0.5 * max(ctx.web_thk_mm + 160.0, ctx.end_block_w_mm)

        le_tb = ctx.live_rebar_eval.get("rcc_girder")

        def _draw_rcc_tbeam_sec(cx_p: float, hw_use: float, n_bars_bot: int, sec_title: str, show_left_dims: bool, is_end_block: bool, y_cut_frac: float = 0.0) -> None:
            vp_s = ViewPort2D(sh, cx_paper=cx_p, oy_paper=152.0, view_scale=s_tb_sec)
            fl_w = max(560.0, hw_use + 320.0)
            # Authentic Rectangular RCC T-Beam Web + 45-deg Deck-Web Haunches (NO fake PSC bulb!)
            vp_s.poly([
                (-fl_w, 0.0), (fl_w, 0.0), (fl_w, -ds_g), (hw_use + 130.0, -ds_g),
                (hw_use, -ds_g - 130.0), (hw_use, -d_sec), (-hw_use, -d_sec),
                (-hw_use, -ds_g - 130.0), (-hw_use - 130.0, -ds_g), (-fl_w, -ds_g),
            ], layer="CONC_SECTION", closed=True)
            # Live 1:1 Active-Template Sliced Rebar (dots + stirrups + custom mouse bars/hooks/auto-stirrups!)
            live_ok_tb = False
            if le_tb:
                p_tb = le_tb.get("params_mm") or {}
                g_ys_tb = list(p_tb.get("girderYmm") or ctx.girder_y_mm or [0.0])
                x_g0_tb = min(g_ys_tb, key=lambda v: abs(float(v))) if g_ys_tb else 0.0
                d_live_tb = max(400.0, float(p_tb.get("girderD") or D_g))
                sp_live_tb = float(p_tb.get("span") or L_g)
                y_cut_mm = y_cut_frac * sp_live_tb
                sl_tb = slice_live_rebar_section_into_vp(
                    vp_s,
                    le_tb,
                    cut_axis="y",
                    cut_val=y_cut_mm,
                    u_axis="x",
                    v_axis="z",
                    map_uv_fn=lambda ru, rv: (ru - x_g0_tb, (rv / d_live_tb) * d_sec - d_sec),
                    filter_pt_fn=lambda pt: abs(pt[0] - x_g0_tb) <= fl_w + 40.0,
                    exclude_subdomains={"crash_barrier", "deck_slab"},
                    bounds_uv=(-fl_w + 15.0, fl_w - 15.0, -d_sec - 10.0, 10.0),
                )
                live_ok_tb = bool(sl_tb.get("drawn"))
            if not live_ok_tb:
                # Fallback Closed 4L Stirrup + Side Skin Bars + Multi-row stacked flexural bars
                vp_s.rect(-hw_use + 45.0, -d_sec + 48.0, hw_use - 45.0, -48.0, layer="REBAR_STIRRUP")
                if g_cfg.stirrup_legs >= 4 and hw_use >= 170.0:
                    vp_s.rect(-0.42 * hw_use, -d_sec + 52.0, 0.42 * hw_use, -52.0, layer="REBAR_STIRRUP")
                for vy_sk in (-0.42 * d_sec, -0.64 * d_sec):
                    vp_s.circle((-hw_use + 58.0, vy_sk), 8.0, layer="REBAR_DOT", solid_fill=True)
                    vp_s.circle((+hw_use - 58.0, vy_sk), 8.0, layer="REBAR_DOT", solid_fill=True)
                max_pr = max(2, int((2.0 * hw_use - 120.0) / max(60.0, g_cfg.main_dia_mm + 40.0)) + 1)
                n_rows = max(1, min(3, int(math.ceil(n_bars_bot / float(max_pr)))))
                rem = n_bars_bot
                for r_i in range(n_rows):
                    c_r = min(max_pr, rem) if r_i < n_rows - 1 else max(1, rem)
                    rem -= c_r
                    vy_b = -d_sec + 64.0 + r_i * 62.0
                    for k_b in range(c_r):
                        ux_b = 0.0 if c_r == 1 else ((-hw_use + 65.0) + k_b * (2.0 * (hw_use - 65.0)) / (c_r - 1))
                        vp_s.circle((ux_b, vy_b), 0.42 * g_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
                    if r_i == 0 and n_rows >= 2:
                        vp_s.line((-hw_use + 52.0, vy_b + 31.0), (hw_use - 52.0, vy_b + 31.0), layer="BAR_MARK")
            vp_s.line((-fl_w + 35.0, -45.0), (fl_w - 35.0, -45.0), layer="REBAR_TOP_DASH")
            vp_s.line((-fl_w + 35.0, -ds_g + 45.0), (fl_w - 35.0, -ds_g + 45.0), layer="REBAR_MAIN")
            if is_end_block:
                # 100T Jacking Pad & T8 Mesh (2 Layers) at Support End-Block (Matches 003/005 DXF!)
                vp_s.hatch_rect(-180.0, -d_sec - 120.0, 180.0, -d_sec, pattern="ANSI31", layer="BEARING")
                vp_s.text(0.0, -d_sec - 210.0, "100T JACK + T8 MESH", height_paper=0.92, layer="BAR_MARK", align="CENTER")
            else:
                vp_s.dim_h(-hw_use, -d_sec, hw_use, -d_sec, -d_sec - 230.0, height_paper=1.10)
            if show_left_dims:
                vp_s.dim_v(-fl_w, -ds_g, -fl_w, 0.0, -fl_w - 200.0, height_paper=1.05)
                vp_s.dim_v(-fl_w, -d_sec, -fl_w, 0.0, -fl_w - 440.0, height_paper=1.12)
            vp_s.title_below_paper(36.5, sec_title, x_paper_override=cx_p)

        _draw_rcc_tbeam_sec(50.0, hw_w, max(4, g_cfg.main_count), "SEC A-A (MID-SPAN)", True, False, y_cut_frac=0.0)
        _draw_rcc_tbeam_sec(106.0, hw_w, max(3, int(math.ceil(g_cfg.main_count * 0.60))), "SEC B-B (QUARTER)", False, False, y_cut_frac=-0.25)
        _draw_rcc_tbeam_sec(162.0, hw_eb, max(3, int(math.ceil(g_cfg.main_count * 0.55))), "SEC D-D (END-BLOCK)", False, True, y_cut_frac=-0.43)

        # ---- BOTTOM-RIGHT-OF-MAIN ([192..291]): FULL HALF-TOP/HALF-BOT DECK PLAN + M40 CRASH BARRIER ----
        vp3 = ViewPort2D(sh, cx_paper=241.0, oy_paper=142.0, view_scale=choose_clean_scale(ctx.deck_w_mm / 44.0, min_scale=75.0, max_scale=250.0))
        lp_vis = min(ctx.spans_mm[0], ctx.deck_w_mm * 1.45)
        hp_vis = 0.5 * ctx.deck_w_mm
        vp3.rect(-0.5 * lp_vis, -hp_vis, 0.5 * lp_vis, hp_vis, layer="CONC_OUTLINE")
        vp3.line((0.0, -hp_vis - 300.0), (0.0, hp_vis + 300.0), layer="CENTERLINE")
        # Actual Girder Centerlines across Deck Plan (Matches 006 Deck Slab.dxf!)
        for yg_p in (ctx.girder_y_mm or [-2400.0, 0.0, 2400.0]):
            if abs(yg_p) < hp_vis - 100.0:
                vp3.line((-0.5 * lp_vis, yg_p), (0.5 * lp_vis, yg_p), layer="CENTERLINE")
        for k_m in range(5):
            um_l = -0.44 * lp_vis + k_m * (0.09 * lp_vis)
            um_r = 0.08 * lp_vis + k_m * (0.09 * lp_vis)
            vp3.line((um_l, -hp_vis + 80.0), (um_l, hp_vis - 80.0), layer="REBAR_TOP_DASH")
            vp3.line((um_r, -hp_vis + 80.0), (um_r, hp_vis - 80.0), layer="REBAR_MAIN")
        # IS:2502 Bar Distribution Range Paths for Deck Slab Transverse Bars (Top & Bot)
        vp3.bar_range((-0.44 * lp_vis, -0.22 * hp_vis), (-0.08 * lp_vis, -0.22 * hp_vis), (-0.26 * lp_vis, -0.22 * hp_vis),
                      f"T{d_cfg.main_dia_mm}@{int(d_cfg.main_spacing_mm)}", mark=None, offset_dir="down", text_h_paper=0.95)
        vp3.bar_range((0.08 * lp_vis, -0.22 * hp_vis), (0.44 * lp_vis, -0.22 * hp_vis), (0.26 * lp_vis, -0.22 * hp_vis),
                      f"T{d_cfg.sec_dia_mm}@{int(d_cfg.sec_spacing_mm)}", mark=None, offset_dir="down", text_h_paper=0.95)
        vp3.dim_v(0.5 * lp_vis, -hp_vis, 0.5 * lp_vis, hp_vis, 0.5 * lp_vis + sh.p(4.4) / vp3.zoom, height_paper=1.15)
        vp3.bar_callout((-0.26 * lp_vis, 0.35 * hp_vis), (-0.28 * lp_vis, hp_vis + sh.p(3.5) / vp3.zoom), "D1", f"{d_cfg.main_dia_mm}ø@{int(d_cfg.main_spacing_mm)} TOP", "left", radius_paper=1.45)
        vp3.bar_callout((0.26 * lp_vis, 0.35 * hp_vis), (0.28 * lp_vis, hp_vis + sh.p(3.5) / vp3.zoom), "D2", f"{d_cfg.sec_dia_mm}ø@{int(d_cfg.sec_spacing_mm)} BOT", "right", radius_paper=1.45)
        vp3.title_below_paper(104.0, "HALF TOP (DASH) / HALF BOT (SOLID) DECK PLAN", x_paper_override=241.0)

        vp4 = ViewPort2D(sh, cx_paper=246.0, oy_paper=58.0, view_scale=25.0)
        vp4.poly([(-820.0, 0.0), (-500.0, 0.0), (-500.0, 185.0), (-330.0, 460.0), (-270.0, 950.0),
                  (0.0, 950.0), (0.0, -220.0), (-820.0, -220.0)], layer="CONC_SECTION", closed=True)
        vp4.break_line_v(-820.0, -110.0, 110.0)
        vp4.poly([(-620.0, -175.0), (-45.0, -175.0), (-45.0, 905.0), (-235.0, 905.0), (-290.0, 450.0), (-455.0, 175.0), (-455.0, -130.0)],
                 layer="REBAR_MAIN", closed=False)
        for ub, vb in [(-80, 850), (-205, 850), (-80, 580), (-250, 580), (-80, 280), (-390, 200)]:
            vp4.circle((float(ub), float(vb)), 8.0, layer="REBAR_DOT", solid_fill=True)
        vp4.dim_v(0.0, 0.0, 0.0, 950.0, 185.0, height_paper=1.18)
        vp4.dim_h(-500.0, -220.0, 0.0, -220.0, -370.0, height_paper=1.18)
        vp4.bar_callout((-290.0, 450.0), (-640.0, 560.0), "CB1", "16ø@150", "left", radius_paper=1.60)
        vp4.title_below_paper(36.5, "M40 CRASH BARRIER & EDGE R/F", x_paper_override=241.0)

        y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh03, row_h_p=7.0)
        notes_tb = [
            f"ACTIVE REBAR TEMPLATES: {g_cfg.template_name} & {d_cfg.template_name}.",
            f"CONCRETE M{ctx.fck_super} (M40 CRASH BARRIERS); TMT {ctx.rebar_grade} PER IS:1786 / IRC:112-2020.",
            f"CLEAR COVER = {int(g_cfg.cover_mm)}mm IN GIRDERS; {int(d_cfg.cover_mm)}mm IN DECK SLAB.",
            "PROVIDE T32 SPACER BARS @ 1000 C/C BETWEEN MULTI-LAYER BARS & T8 MESH (2L) AT 100T JACKS.",
        ]
        sh.draw_notes_and_legend_box(297.0, y_after - 3.2, 112.0, notes_tb, include_rebar_legend=True)
        auto_deoverlap_sheet_texts(sh)
        enforce_cad_dxf_standards(sh.doc)
        return sh

    elif ctx.family == "steel_composite":
        # ---------------------------------------------------------------------
        # AUTHENTIC CONSULTANT COMPOSITE STEEL PLATE GIRDER (Matches Kapil Sir's 01 ASTRA GA + 02 SECTION1 DXFs!)
        # Top: HALF-SPAN SYMMETRY STEEL PLATE GIRDER ELEVATION with Web Stiffeners, Bearing Stiffeners, Splice & Shear Studs!
        # Bottom-Left: MULTI-GIRDER COMPOSITE CROSS-SECTION with K-Bracing, Haunches, Studs, Bearings & 100T Jacks!
        # ---------------------------------------------------------------------
        st = ctx.steel_spec_mm
        L_half = 0.5 * L_g
        # Truss / arch / suspension decks: the steel I-sections on this sheet are the deck stringers spanning between
        # cross girders at the panel points (main truss on SH09), so they are drawn over one panel, not the full span.
        is_truss_deck = ctx.bridge_type in ("truss", "arch", "susp")
        if is_truss_deck:
            n_pan = max(6, int((ctx.truss_spec_mm or {}).get("n_panels") or 8))
            L_half = 0.5 * (ctx.spans_mm[0] / n_pan)
        D_g = ctx.super_depth_mm
        ds_g = ctx.slab_thk_mm
        tft, tfb, tw_s, bft, bfb = st["tft_mm"], st["tfb_mm"], st["tw_mm"], st["bft_mm"], st["bfb_mm"]
        v_tfl = -ds_g - st["haunch_mm"]
        s_v1 = choose_clean_scale(max((L_half + 2200.0) / 230.0, (D_g + 1800.0) / 68.0), min_scale=35.0, max_scale=125.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=258.0, view_scale=s_v1)
        ug0, ug1 = -0.5 * L_half, +0.5 * L_half

        # RCC Deck Slab + Concrete Haunch + Real-Thickness Steel Top Flange, Web & Bottom Flange
        vp1.rect(ug0, -ds_g, ug1, 0.0, layer="CONC_OUTLINE")
        vp1.rect(ug0, v_tfl, ug1, -ds_g, layer="CONC_OUTLINE")
        vp1.hatch_rect(ug0, v_tfl - max(24.0, tft), ug1, v_tfl, pattern="SOLID", layer="BEARING")
        vp1.rect(ug0, -D_g + max(28.0, tfb), ug1, v_tfl - max(24.0, tft), layer="CONC_SECTION")
        vp1.hatch_rect(ug0, -D_g, ug1, -D_g + max(28.0, tfb), pattern="SOLID", layer="BEARING")

        # Double Bearing Stiffeners over Support + Regular Vertical Intermediate Web Stiffeners (@ ~1.8m panels)
        u_brg = ug0 + 400.0
        vp1.hatch_rect(u_brg - 225.0, -D_g - 150.0, u_brg + 225.0, -D_g, pattern="SOLID", layer="BEARING")
        vp1.line((u_brg, -D_g - sh.p(5.2) / vp1.zoom), (u_brg, 180.0), layer="CENTERLINE")
        vp1.text(u_brg, -D_g - sh.p(6.8) / vp1.zoom, "C/L BRG", height_paper=1.00, layer="CENTERLINE", align="CENTER")
        for dx_bs in (-90.0, 0.0, +90.0):
            vp1.line((u_brg + dx_bs, -D_g + tfb), (u_brg + dx_bs, v_tfl - tft), layer="BAR_MARK")
        n_panels = max(4, min(10, int(round(L_half / 1800.0))))
        p_step = (L_half - 450.0) / float(n_panels)
        for ip in range(1, n_panels + 1):
            u_st = u_brg + ip * p_step
            if u_st < ug1 - 120.0:
                vp1.line((u_st - 16.0, -D_g + tfb), (u_st - 16.0, v_tfl - tft), layer="SECTION_MARK")
                vp1.line((u_st + 16.0, -D_g + tfb), (u_st + 16.0, v_tfl - tft), layer="SECTION_MARK")

        # Bolted HSFG Field Splice Zone near Quarter-Span (0.50 * L_half)
        u_spl = ug0 + 0.52 * L_half
        vp1.rect(u_spl - 280.0, -D_g + tfb + 80.0, u_spl + 280.0, v_tfl - tft - 80.0, layer="PEDESTAL")
        for bx_s in (-180.0, -60.0, +60.0, +180.0):
            for k_by in range(4):
                vy_b = (-D_g + tfb + 200.0) + k_by * max(140.0, (v_tfl - tft - (-D_g + tfb) - 400.0) / 3.0)
                vp1.circle((u_spl + bx_s, vy_b), 22.0, layer="BAR_MARK", solid_fill=True)

        # Ø22 Headed Shear Connector Studs along Top Flange + Deck Slab Longitudinal Steel
        for k_st in range(25):
            us = ug0 + 180.0 + k_st * (L_half - 240.0) / 24.0
            vp1.line((us, v_tfl), (us, v_tfl + 150.0), layer="BAR_MARK")
        vp1.bar_range((ug0 + 180.0, v_tfl + 80.0), (ug1 - 80.0, v_tfl + 80.0), (0.5 * (ug0 + ug1), v_tfl + 80.0),
                      "DIA 22 STUDS @150/225", mark=None, offset_dir="up", text_h_paper=0.98)
        vp1.line((ug0 + 60.0, -55.0), (ug1, -55.0), layer="REBAR_TOP_DASH")
        vp1.line((ug0 + 60.0, -ds_g + 50.0), (ug1, -ds_g + 50.0), layer="REBAR_MAIN")

        # C/L SYMMETRY on right edge + Callouts + Dims
        vp1.line((ug1, -D_g - sh.p(5.0) / vp1.zoom), (ug1, sh.p(9.5) / vp1.zoom), layer="CENTERLINE")
        vp1.text(ug1, sh.p(10.8) / vp1.zoom, "C/L SYMMETRY (MID-SPAN)", height_paper=1.02, layer="CENTERLINE", align="CENTER")
        vp1.dim_h(ug0, 0.0, ug1, 0.0, sh.p(7.5) / vp1.zoom, text_override=(f"HALF PANEL = {int(round(L_half))} (IS:2062 {ctx.steel_grade})" if is_truss_deck else f"HALF SPAN = {int(round(L_half))} (IS:2062 {ctx.steel_grade})"), height_paper=1.20)
        vp1.dim_v(ug0, -D_g, ug0, 0.0, ug0 - sh.p(5.2) / vp1.zoom, height_paper=1.20)
        vp1.bar_callout((ug0 + 0.25 * L_half, v_tfl + 120.0), (ug0 + 0.25 * L_half, sh.p(4.0) / vp1.zoom), "SC1", "DIA 22 STUDS @150/225", "right", radius_paper=1.55)
        vp1.leader_note((u_spl, -0.5 * D_g), (u_spl + 750.0, -D_g - sh.p(6.0) / vp1.zoom), ["HSFG M24 BOLTED FIELD SPLICE"], side="right", height_paper=1.05)
        vp1.leader_note((u_brg + 2.0 * p_step, -0.5 * D_g), (u_brg + 1.6 * p_step, -D_g - sh.p(6.0) / vp1.zoom), [f"VERT. WEB STIFFENERS @{int(round(p_step))}"], side="left", height_paper=1.02)
        vp1.title_below_paper(184.0, ("DECK STRINGER ELEVATION BETWEEN CROSS GIRDERS (HALF PANEL) - MAIN TRUSS ON SH09" if is_truss_deck
                                      else "HALF-SPAN STEEL PLATE GIRDER ELEVATION (STIFFENERS, SPLICE & STUDS)"), x_paper_override=152.0)

        # ---- BOTTOM-LEFT ([14..186] x [34..174]): MULTI-GIRDER COMPOSITE CROSS-SECTION WITH K-BRACING & JACKS ----
        g_sp = max(2000.0, min(3200.0, float(ctx.girder_spacing_mm or 2500.0)))
        s_cs = choose_clean_scale(max((g_sp + 2000.0) / 145.0, (D_g + 1300.0) / 88.0), min_scale=30.0, max_scale=60.0)
        vp2 = ViewPort2D(sh, cx_paper=98.0, oy_paper=148.0, view_scale=s_cs)
        u_gL, u_gR = -0.5 * g_sp, +0.5 * g_sp
        u_d0, u_d1 = u_gL - 820.0, u_gR + 820.0
        # RCC Deck Slab + Top/Bot Rebar + Haunches + 2 Adjacent Steel Plate I-Girders + Ø22 Studs + K-Bracing + Bearings/Jacks!
        vp2.rect(u_d0, -ds_g, u_d1, 0.0, layer="CONC_SECTION")
        vp2.line((u_d0 + 40.0, -45.0), (u_d1 - 40.0, -45.0), layer="REBAR_TOP_DASH")
        vp2.line((u_d0 + 40.0, -ds_g + 45.0), (u_d1 - 40.0, -ds_g + 45.0), layer="REBAR_MAIN")
        for ug_i in (u_gL, u_gR):
            vp2.poly([(ug_i - 0.5 * bft - 60.0, -ds_g), (ug_i + 0.5 * bft + 60.0, -ds_g),
                      (ug_i + 0.5 * bft, v_tfl), (ug_i - 0.5 * bft, v_tfl)], layer="CONC_OUTLINE", closed=True)
            vp2.hatch_rect(ug_i - 0.5 * bft, v_tfl - max(24.0, tft), ug_i + 0.5 * bft, v_tfl, pattern="SOLID", layer="BEARING")
            vp2.hatch_rect(ug_i - 0.5 * max(18.0, tw_s), -D_g + max(28.0, tfb), ug_i + 0.5 * max(18.0, tw_s), v_tfl - max(24.0, tft), pattern="SOLID", layer="BEARING")
            vp2.hatch_rect(ug_i - 0.5 * bfb, -D_g, ug_i + 0.5 * bfb, -D_g + max(28.0, tfb), pattern="SOLID", layer="BEARING")
            # Pair of Ø22 Headed Studs
            for sx_o in (-85.0, +85.0):
                vp2.rect(ug_i + sx_o - 11.0, v_tfl, ug_i + sx_o + 11.0, v_tfl + 150.0, layer="BAR_MARK")
                vp2.rect(ug_i + sx_o - 20.0, v_tfl + 150.0, ug_i + sx_o + 20.0, v_tfl + 162.0, layer="BAR_MARK")
            # Bearing Pedestal & C/L Girder
            vp2.hatch_rect(ug_i - 220.0, -D_g - 150.0, ug_i + 220.0, -D_g, pattern="SOLID", layer="PEDESTAL")
            vp2.line((ug_i, -D_g - 320.0), (ug_i, 220.0), layer="CENTERLINE")
        # K-Bracing Cross-Frame (Double-Line Angle Struts + Bottom Tie + Gusset Plates — Matches 02 ASTRA SECTION1.dxf!)
        v_kb_top = v_tfl - 140.0
        v_kb_bot = -D_g + 160.0
        for dy_k in (-22.0, +22.0):
            vp2.line((u_gL + 20.0, v_kb_top + dy_k), (0.0, v_kb_bot + dy_k), layer="SECTION_MARK")
            vp2.line((u_gR - 20.0, v_kb_top + dy_k), (0.0, v_kb_bot + dy_k), layer="SECTION_MARK")
            vp2.line((u_gL + 20.0, v_kb_bot + dy_k), (u_gR - 20.0, v_kb_bot + dy_k), layer="SECTION_MARK")
        vp2.rect(-140.0, v_kb_bot - 65.0, 140.0, v_kb_bot + 105.0, layer="PEDESTAL")
        # 100T Jacking Points beside bearings
        vp2.text(0.0, v_kb_bot - 140.0, "K-BRACING CROSS FRAME (ISA 100x100x10)", height_paper=1.00, layer="SECTION_MARK", align="CENTER")
        vp2.text(u_gL + 420.0, -D_g - 190.0, "C JACK (100T)", height_paper=0.95, layer="BAR_MARK", align="LEFT")
        vp2.dim_h(u_gL, -D_g, u_gR, -D_g, -D_g - 380.0, height_paper=1.18)
        vp2.dim_v(u_d1, -D_g, u_d1, 0.0, u_d1 + 260.0, height_paper=1.18)
        vp2.dim_v(u_d0, -ds_g, u_d0, 0.0, u_d0 - 240.0, height_paper=1.08)
        vp2.title_below_paper(36.5, ("COMPOSITE DECK STRINGER SECTION & BRACING" if is_truss_deck else "COMPOSITE MULTI-GIRDER SECTION, K-BRACING & JACKS"), x_paper_override=98.0)

        # Bottom-Right-of-Main ([192..291]): Split Deck Plan + M40 Crash Barrier
        vp3 = ViewPort2D(sh, cx_paper=241.0, oy_paper=142.0, view_scale=choose_clean_scale(ctx.deck_w_mm / 44.0, min_scale=75.0, max_scale=250.0))
        lp_vis = min(ctx.spans_mm[0], ctx.deck_w_mm * 1.45)
        hp_vis = 0.5 * ctx.deck_w_mm
        vp3.rect(-0.5 * lp_vis, -hp_vis, 0.5 * lp_vis, hp_vis, layer="CONC_OUTLINE")
        vp3.line((0.0, -hp_vis - 300.0), (0.0, hp_vis + 300.0), layer="CENTERLINE")
        for yg_p in (ctx.girder_y_mm or [-2400.0, 0.0, 2400.0]):
            if abs(yg_p) < hp_vis - 100.0:
                vp3.line((-0.5 * lp_vis, yg_p), (0.5 * lp_vis, yg_p), layer="CENTERLINE")
        for k_m in range(5):
            um_l = -0.44 * lp_vis + k_m * (0.09 * lp_vis)
            um_r = 0.08 * lp_vis + k_m * (0.09 * lp_vis)
            vp3.line((um_l, -hp_vis + 80.0), (um_l, hp_vis - 80.0), layer="REBAR_TOP_DASH")
            vp3.line((um_r, -hp_vis + 80.0), (um_r, hp_vis - 80.0), layer="REBAR_MAIN")
        # IS:2502 Bar Distribution Range Paths for Deck Slab Transverse Bars (Top & Bot)
        vp3.bar_range((-0.44 * lp_vis, -0.22 * hp_vis), (-0.08 * lp_vis, -0.22 * hp_vis), (-0.26 * lp_vis, -0.22 * hp_vis),
                      f"T{d_cfg.main_dia_mm}@{int(d_cfg.main_spacing_mm)}", mark=None, offset_dir="down", text_h_paper=0.95)
        vp3.bar_range((0.08 * lp_vis, -0.22 * hp_vis), (0.44 * lp_vis, -0.22 * hp_vis), (0.26 * lp_vis, -0.22 * hp_vis),
                      f"T{d_cfg.sec_dia_mm}@{int(d_cfg.sec_spacing_mm)}", mark=None, offset_dir="down", text_h_paper=0.95)
        vp3.dim_v(0.5 * lp_vis, -hp_vis, 0.5 * lp_vis, hp_vis, 0.5 * lp_vis + sh.p(4.4) / vp3.zoom, height_paper=1.15)
        vp3.bar_callout((-0.26 * lp_vis, 0.35 * hp_vis), (-0.28 * lp_vis, hp_vis + sh.p(3.5) / vp3.zoom), "D1", f"{d_cfg.main_dia_mm}ø@{int(d_cfg.main_spacing_mm)} TOP", "left", radius_paper=1.45)
        vp3.bar_callout((0.26 * lp_vis, 0.35 * hp_vis), (0.28 * lp_vis, hp_vis + sh.p(3.5) / vp3.zoom), "D2", f"{d_cfg.sec_dia_mm}ø@{int(d_cfg.sec_spacing_mm)} BOT", "right", radius_paper=1.45)
        vp3.title_below_paper(104.0, "HALF TOP (DASH) / HALF BOT (SOLID) DECK PLAN", x_paper_override=241.0)

        vp4 = ViewPort2D(sh, cx_paper=246.0, oy_paper=58.0, view_scale=25.0)
        vp4.poly([(-820.0, 0.0), (-500.0, 0.0), (-500.0, 185.0), (-330.0, 460.0), (-270.0, 950.0),
                  (0.0, 950.0), (0.0, -220.0), (-820.0, -220.0)], layer="CONC_SECTION", closed=True)
        vp4.break_line_v(-820.0, -110.0, 110.0)
        vp4.poly([(-620.0, -175.0), (-45.0, -175.0), (-45.0, 905.0), (-235.0, 905.0), (-290.0, 450.0), (-455.0, 175.0), (-455.0, -130.0)],
                 layer="REBAR_MAIN", closed=False)
        for ub, vb in [(-80, 850), (-205, 850), (-80, 580), (-250, 580), (-80, 280), (-390, 200)]:
            vp4.circle((float(ub), float(vb)), 8.0, layer="REBAR_DOT", solid_fill=True)
        vp4.dim_v(0.0, 0.0, 0.0, 950.0, 185.0, height_paper=1.18)
        vp4.dim_h(-500.0, -220.0, 0.0, -220.0, -370.0, height_paper=1.18)
        vp4.bar_callout((-290.0, 450.0), (-640.0, 560.0), "CB1", "16ø@150", "left", radius_paper=1.60)
        vp4.title_below_paper(36.5, "M40 CRASH BARRIER & EDGE R/F", x_paper_override=241.0)

        y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh03, row_h_p=7.0)
        notes_sc = [
            ("MAIN TRUSS MEMBERS, GUSSETS & CAMBER: SEE SH09. " if is_truss_deck else "") + f"STRUCTURAL STEEL: IS:2062 {ctx.steel_grade} PLATES — TOP FLG {int(bft)}x{int(tft)}, WEB {int(st['hw_mm'])}x{int(tw_s)}, BOT FLG {int(bfb)}x{int(tfb)}mm.",
            "SHEAR CONNECTORS: DIA 22x150mm HEADED NELSON STUDS (IS:11384 / IRC:22), 2-3 ROWS @ 150 END / 225 MID.",
            "ALL FIELD SPLICES WITH M24 10.9 HSFG BOLTS; VERTICAL STIFFENERS WELDED BOTH SIDES OF WEB.",
            f"DECK SLAB M{ctx.fck_super} & M40 CRASH BARRIER; TMT {ctx.rebar_grade}, CLEAR COVER {int(d_cfg.cover_mm)}mm.",
        ]
        sh.draw_notes_and_legend_box(297.0, y_after - 3.2, 112.0, notes_sc, include_rebar_legend=True)
        auto_deoverlap_sheet_texts(sh)
        enforce_cad_dxf_standards(sh.doc)
        return sh

    else:
        s_v1 = choose_clean_scale(max((L_g + 2400.0) / 245.0, (ctx.super_depth_mm + 2400.0) / 68.0), min_scale=40.0, max_scale=250.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=258.0, view_scale=s_v1)
        ug0, ug1 = -0.5 * L_g, +0.5 * L_g
        vp1.rect(ug0, -ctx.slab_thk_mm, ug1, 0.0, layer="CONC_OUTLINE")
        if ctx.family != "rcc_slab":
            vp1.rect(ug0, -ctx.super_depth_mm, ug1, -ctx.slab_thk_mm, layer="CONC_OUTLINE")
        for ub in (ug0 + 400.0, ug1 - 400.0):
            vp1.hatch_rect(ub - 225.0, -ctx.super_depth_mm - 150.0, ub + 225.0, -ctx.super_depth_mm, pattern="SOLID", layer="BEARING")

        if ctx.family in ("psc_box", "psc_igirder"):
            # Parabolic Post-Tensioning Cable Profile (C1, C2) + End Bursting Spirals + Shear Stirrups!
            for idx_c, (v_anc, v_mid_c) in enumerate([
                (-0.42 * ctx.super_depth_mm, -ctx.super_depth_mm + 165.0),
                (-0.62 * ctx.super_depth_mm, -ctx.super_depth_mm + 260.0),
            ]):
                pts_pt = []
                for k_pt in range(25):
                    xi = -1.0 + 2.0 * k_pt / 24.0
                    u_p = xi * (0.5 * L_g - 80.0)
                    v_p = v_mid_c + (v_anc - v_mid_c) * (xi ** 2)
                    pts_pt.append((u_p, v_p))
                vp1.poly(pts_pt, layer="REBAR_MAIN" if idx_c == 0 else "REBAR_SEC", closed=False)
            # Untensioned Bottom Bar G1 & Stirrups GS1/GS2
            vp1.line((ug0 + 60.0, -ctx.super_depth_mm + 65.0), (ug1 - 60.0, -ctx.super_depth_mm + 65.0), layer="REBAR_TOP_DASH")
            vp1.bar_callout((0.0, -ctx.super_depth_mm + 165.0), (0.0, -ctx.super_depth_mm - sh.p(6.5) / vp1.zoom), "C1", "19T15.2 PT CABLES", "right")
        elif ctx.family == "steel_composite":
            # Composite Steel Girder + Ø22 Shear Connector Studs along Top Flange + Deck Long. Rebar!
            n_stud_vis = 36
            for k_st in range(n_stud_vis + 1):
                us = ug0 + 180.0 + k_st * (L_g - 360.0) / n_stud_vis
                vp1.line((us, -ctx.slab_thk_mm), (us, -ctx.slab_thk_mm + 135.0), layer="BAR_MARK")
            vp1.line((ug0 + 60.0, -65.0), (ug1 - 60.0, -65.0), layer="REBAR_TOP_DASH")
            vp1.line((ug0 + 60.0, -ctx.slab_thk_mm + 55.0), (ug1 - 60.0, -ctx.slab_thk_mm + 55.0), layer="REBAR_MAIN")
            vp1.bar_callout((0.20 * L_g, -ctx.slab_thk_mm + 110.0), (0.24 * L_g, sh.p(11.0) / vp1.zoom), "SC1", "ø22 STUDS @ 150/225", "right", radius_paper=1.85)
        else:
            # RCC T-Beam / Solid Slab: G1 Thru + G2 Curtailed/Cranked @ exact `g_cfg.cut_ratio` + G3 Top + 3-Zone Stirrups GS1/GS2!
            vb1 = -ctx.super_depth_mm + 65.0
            vb2 = vb1 + 75.0
            vp1.poly([(ug0 + 60.0, vb1 + 380.0), (ug0 + 60.0, vb1), (ug1 - 60.0, vb1), (ug1 - 60.0, vb1 + 380.0)], layer="REBAR_MAIN")
            cut_r = max(0.10, min(0.32, float(g_cfg.cut_ratio or 0.20)))
            cut_len = cut_r * L_g
            uc = max(0.18 * L_g, 0.5 * L_g - cut_len)
            vp1.poly([(-uc - 650.0, -140.0), (-uc, vb2), (uc, vb2), (uc + 650.0, -140.0)], layer="REBAR_SEC")
            vp1.line((ug0 + 60.0, -65.0), (ug1 - 60.0, -65.0), layer="REBAR_TOP_DASH")
            vp1.bar_callout((-0.24 * L_g, vb1), (-0.28 * L_g, -ctx.super_depth_mm - sh.p(6.8) / vp1.zoom),
                            "G1", f"{g_cfg.main_count}-{g_cfg.main_dia_mm}ø THRU", "left", radius_paper=1.60)
            vp1.bar_callout((0.12 * L_g, vb2), (0.16 * L_g, -ctx.super_depth_mm - sh.p(6.8) / vp1.zoom),
                            "G2", f"{g_cfg.sec_count}-{g_cfg.sec_dia_mm}ø CURT.", "right", radius_paper=1.60)
            # Explicit Curtailment Cut-Off Dimension on right end (terminates cleanly at C/L bearing)!
            vp1.dim_h(uc, -ctx.super_depth_mm, ug1 - 400.0, -ctx.super_depth_mm, -ctx.super_depth_mm - sh.p(3.8) / vp1.zoom,
                      text_override=f"CUT={int(round(cut_len))} ({int(round(cut_r*100))}%L)", height_paper=1.12)

        # True Variable 3-Zone Stirrup Spacing Visuals + Explicit 3-Zone Top Bracket Chain + C/L Bearing Markers
        for ub in (ug0 + 400.0, ug1 - 400.0):
            vp1.line((ub, -ctx.super_depth_mm - sh.p(5.2) / vp1.zoom), (ub, 180.0), layer="CENTERLINE")
        vp1.text(ug0 + 400.0, -ctx.super_depth_mm - sh.p(6.8) / vp1.zoom, "C/L BRG", height_paper=1.02, layer="CENTERLINE", align="CENTER")
        vp1.text(ug1 - 400.0, -ctx.super_depth_mm - sh.p(6.8) / vp1.zoom, "C/L BRG", height_paper=1.02, layer="CENTERLINE", align="CENTER")

        if ctx.family != "steel_composite":
            u_z1 = ug0 + 0.25 * L_g
            u_z2 = ug1 - 0.25 * L_g
            # Dense end-zone stirrups (left & right 0.25L) + wider mid-span stirrups (0.50L)
            for kz in range(9):
                us_l = ug0 + 180.0 + kz * (u_z1 - ug0 - 220.0) / 8.0
                us_r = u_z2 + 40.0 + kz * (ug1 - u_z2 - 220.0) / 8.0
                vp1.line((us_l, -ctx.super_depth_mm + 65.0), (us_l, -60.0), layer="REBAR_STIRRUP")
                vp1.line((us_r, -ctx.super_depth_mm + 65.0), (us_r, -60.0), layer="REBAR_STIRRUP")
            for km in range(1, 10):
                us_m = u_z1 + km * (u_z2 - u_z1) / 10.0
                vp1.line((us_m, -ctx.super_depth_mm + 65.0), (us_m, -60.0), layer="REBAR_STIRRUP")
            # IS:2502 Bar Distribution Range Paths across 3-zone stirrups
            vp1.bar_range((ug0 + 180.0, -0.34 * ctx.super_depth_mm), (u_z1, -0.34 * ctx.super_depth_mm), (0.5 * (ug0 + 180.0 + u_z1), -0.34 * ctx.super_depth_mm),
                          f"T{g_cfg.stirrup_dia_mm}@{int(g_cfg.stirrup_spc_end_mm)}", mark=None, offset_dir="up", text_h_paper=0.98)
            vp1.bar_range((u_z1 + 60.0, -0.34 * ctx.super_depth_mm), (u_z2 - 60.0, -0.34 * ctx.super_depth_mm), (0.0, -0.34 * ctx.super_depth_mm),
                          f"T{g_cfg.stirrup_dia_mm}@{int(g_cfg.stirrup_spc_mid_mm)}", mark=None, offset_dir="up", text_h_paper=0.98)
            vp1.dim_h(ug0, 0.0, u_z1, 0.0, sh.p(4.4) / vp1.zoom,
                      text_override=f"0.25L (GS1 @{int(g_cfg.stirrup_spc_end_mm)})", height_paper=1.12)
            vp1.dim_h(u_z1, 0.0, u_z2, 0.0, sh.p(4.4) / vp1.zoom,
                      text_override=f"0.50L (GS2 @{int(g_cfg.stirrup_spc_mid_mm)})", height_paper=1.12)
            vp1.dim_h(u_z2, 0.0, ug1, 0.0, sh.p(4.4) / vp1.zoom,
                      text_override=f"0.25L (GS1 @{int(g_cfg.stirrup_spc_end_mm)})", height_paper=1.12)
            vp1.dim_h(ug0, 0.0, ug1, 0.0, sh.p(9.2) / vp1.zoom, height_paper=1.35)
            vp1.bar_callout((ug0 + 0.12 * L_g, -0.5 * ctx.super_depth_mm), (ug0 - sh.p(3.0) / vp1.zoom, -0.5 * ctx.super_depth_mm),
                            "GS1", f"{g_cfg.stirrup_legs}L-{g_cfg.stirrup_dia_mm}ø@{int(g_cfg.stirrup_spc_end_mm)}", "left", radius_paper=1.55)
        else:
            vp1.dim_h(ug0, 0.0, ug1, 0.0, sh.p(5.5) / vp1.zoom, height_paper=1.35)
        vp1.dim_v(ug1, -ctx.super_depth_mm, ug1, 0.0, ug1 + sh.p(4.8) / vp1.zoom, height_paper=1.25)
        sh03_v1_title = (
            "COMPOSITE STEEL GIRDER, DIA 22 SHEAR STUDS & RCC DECK R/F"
            if ctx.family == "steel_composite" else
            "PSC BOX GIRDER LONGITUDINAL PT CABLES & WEB CAGE"
            if ctx.family == "psc_box" else
            "PSC I-GIRDER LONGITUDINAL PT CABLES & ZONED SHEAR CAGE"
            if ctx.family == "psc_igirder" else
            "RCC SOLID SLAB LONGITUDINAL & CRANKED MAT DETAILING"
            if ctx.family == "rcc_slab" else
            f"LONGITUDINAL SUPERSTRUCTURE DETAILING ({g_cfg.template_name[:34].upper()})"
        )
        vp1.title_below_paper(184.0, sh03_v1_title, x_paper_override=152.0)

    # ---- VIEW 2 (Bottom-Left [14..146] x [34..172] mm): ZOOMED MEMBER REBAR CROSS-SECTION ----
    d_sec = min(1950.0, ctx.super_depth_mm)
    s_v2 = choose_clean_scale(max(1900.0 / 92.0, (d_sec + 600.0) / 92.0), min_scale=20.0, max_scale=50.0)
    vp2 = ViewPort2D(sh, cx_paper=80.0, oy_paper=152.0, view_scale=s_v2)
    if ctx.family == "psc_box":
        ts_b = ctx.psc_box_mm["top_slab_mm"]
        tb_b = ctx.psc_box_mm["bot_slab_mm"]
        vp2.poly([(-900.0, 0.0), (850.0, 0.0), (850.0, -ts_b), (240.0, -ts_b), (-80.0, -d_sec + tb_b),
                  (800.0, -d_sec + tb_b), (800.0, -d_sec), (-500.0, -d_sec), (-180.0, -ts_b), (-900.0, -ts_b)],
                 layer="CONC_SECTION", closed=True)
        vp2.poly([(-130.0, -ts_b - 40.0), (190.0, -ts_b - 40.0), (-120.0, -d_sec + 55.0), (-440.0, -d_sec + 55.0)],
                 layer="REBAR_STIRRUP", closed=True)
        for vd in (-0.42 * d_sec, -0.68 * d_sec):
            vp2.circle((-95.0, vd), 45.0, layer="BAR_MARK")
            vp2.circle((-95.0, vd), 24.0, layer="REBAR_DOT", solid_fill=True)
        vp2.line((-860.0, -50.0), (810.0, -50.0), layer="REBAR_TOP_DASH")
        vp2.line((-860.0, -ts_b + 50.0), (810.0, -ts_b + 50.0), layer="REBAR_MAIN")
        vp2.line((-450.0, -d_sec + 55.0), (760.0, -d_sec + 55.0), layer="REBAR_MAIN")
        vp2.dim_v(850.0, -d_sec, 850.0, 0.0, 1020.0, height_paper=1.32)
        vp2.title_below_paper(36.5, "PSC BOX INCLINED WEB & PT DUCT R/F", x_paper_override=80.0)
    elif ctx.family == "steel_composite":
        st = ctx.steel_spec_mm
        tft, tfb, tw_s, bft, bfb = st["tft_mm"], st["tfb_mm"], st["tw_mm"], st["bft_mm"], st["bfb_mm"]
        v_tfl = -ctx.slab_thk_mm - st["haunch_mm"]
        vp2.rect(-750.0, -ctx.slab_thk_mm, 750.0, 0.0, layer="CONC_SECTION")
        vp2.poly([(-0.5 * bft - 60.0, -ctx.slab_thk_mm), (0.5 * bft + 60.0, -ctx.slab_thk_mm),
                  (0.5 * bft, v_tfl), (-0.5 * bft, v_tfl)], layer="CONC_OUTLINE", closed=True)
        vp2.hatch_rect(-0.5 * bft, v_tfl - tft, 0.5 * bft, v_tfl, pattern="SOLID", layer="BEARING")
        vp2.hatch_rect(-0.5 * tw_s, -d_sec + tfb, 0.5 * tw_s, v_tfl - tft, pattern="SOLID", layer="BEARING")
        vp2.hatch_rect(-0.5 * bfb, -d_sec, 0.5 * bfb, -d_sec + tfb, pattern="SOLID", layer="BEARING")
        for sx in (-95.0, 95.0):
            vp2.rect(sx - 11.0, v_tfl, sx + 11.0, v_tfl + 150.0, layer="BAR_MARK")
            vp2.rect(sx - 20.0, v_tfl + 150.0, sx + 20.0, v_tfl + 162.0, layer="BAR_MARK")
        vp2.line((-710.0, -50.0), (710.0, -50.0), layer="REBAR_TOP_DASH")
        vp2.line((-710.0, -ctx.slab_thk_mm + 50.0), (710.0, -ctx.slab_thk_mm + 50.0), layer="REBAR_MAIN")
        vp2.dim_h(-0.5 * bfb, -d_sec, 0.5 * bfb, -d_sec, -d_sec - 220.0, height_paper=1.32)
        vp2.dim_v(750.0, -d_sec, 750.0, 0.0, 920.0, height_paper=1.32)
        vp2.title_below_paper(36.5, "COMPOSITE GIRDER, ø22 STUDS & DECK R/F", x_paper_override=80.0)
    else:
        hw_b = 0.5 * ctx.bulb_w_mm
        hw_w = 0.5 * ctx.web_thk_mm
        vp2.poly([(-650.0, 0.0), (650.0, 0.0), (650.0, -ctx.slab_thk_mm), (hw_w, -ctx.slab_thk_mm - 100.0),
                  (hw_w, -d_sec + 260.0), (hw_b, -d_sec + 180.0), (hw_b, -d_sec), (-hw_b, -d_sec),
                  (-hw_b, -d_sec + 180.0), (-hw_w, -d_sec + 260.0), (-hw_w, -ctx.slab_thk_mm - 100.0), (-650.0, -ctx.slab_thk_mm)],
                 layer="CONC_SECTION", closed=True)
        vp2.rect(-hw_w + 48.0, -d_sec + 52.0, hw_w - 48.0, -55.0, layer="REBAR_STIRRUP")
        vp2.line((hw_w - 48.0, -55.0), (hw_w - 105.0, -112.0), layer="REBAR_STIRRUP")
        vp2.rect(-hw_b + 52.0, -d_sec + 52.0, hw_b - 52.0, -d_sec + 220.0, layer="REBAR_STIRRUP")
        # Exact bar count dots matching g_cfg.main_count distributed symmetrically across bulb rows!
        rem_bars = max(4, int(g_cfg.main_count))
        n_rows_use = 3 if rem_bars > 10 else 2
        row_counts: list[int] = []
        base_r = rem_bars // n_rows_use
        extra_r = rem_bars % n_rows_use
        for r_l in range(n_rows_use):
            row_counts.append(min(6, base_r + (1 if r_l < extra_r else 0)))
        row_step = min(64.0, (160.0) / max(1, n_rows_use - 1))
        for r_l, cnt_r in enumerate(row_counts):
            vy = -d_sec + 68.0 + r_l * row_step
            for k_b in range(cnt_r):
                ux = 0.0 if cnt_r == 1 else ((-hw_b + 74.0) + k_b * (2.0 * (hw_b - 74.0)) / (cnt_r - 1))
                vp2.circle((ux, vy), 0.45 * g_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
            if r_l == 0:
                vp2.line((-hw_b + 62.0, vy + 0.5 * row_step), (hw_b - 62.0, vy + 0.5 * row_step), layer="BAR_MARK")
        vp2.line((-620.0, -50.0), (620.0, -50.0), layer="REBAR_TOP_DASH")
        vp2.line((-620.0, -ctx.slab_thk_mm + 50.0), (620.0, -ctx.slab_thk_mm + 50.0), layer="REBAR_MAIN")
        # Full Consultant Dimensions (Left 2-tier vertical dims + Bottom bulb/web width) + Right/Left Clear Bar Bubbles!
        vp2.dim_h(-hw_b, -d_sec, hw_b, -d_sec, -d_sec - 240.0, height_paper=1.30)
        vp2.dim_h(-hw_w, -0.52 * d_sec, hw_w, -0.52 * d_sec, -0.52 * d_sec, height_paper=1.18)
        vp2.dim_v(-650.0, -ctx.slab_thk_mm, -650.0, 0.0, -780.0, height_paper=1.18)
        vp2.dim_v(-650.0, -d_sec, -650.0, 0.0, -1080.0, height_paper=1.28)
        vp2.bar_callout((-500.0, -50.0), (-640.0, sh.p(4.5) / vp2.zoom), "D1", f"{d_cfg.main_dia_mm}ø@{int(d_cfg.main_spacing_mm)}", "left", radius_paper=1.50)
        vp2.bar_callout((hw_w - 48.0, -0.45 * d_sec), (720.0, -0.45 * d_sec), "GS1", f"{g_cfg.stirrup_legs}L-{g_cfg.stirrup_dia_mm}ø", "right", radius_paper=1.50)
        vp2.bar_callout((-hw_b + 74.0, -d_sec + 70.0), (-680.0, -d_sec + 70.0), "G1", f"{g_cfg.main_count}-{g_cfg.main_dia_mm}ø", "left", radius_paper=1.50)
        vp2.bar_callout((hw_b - 74.0, -d_sec + 145.0), (720.0, -d_sec + 145.0), "G2", f"{g_cfg.sec_count}-{g_cfg.sec_dia_mm}ø", "right", radius_paper=1.50)
        vp2.title_below_paper(36.5, "MIDSPAN REBAR SECTION & 32ø SPACER", x_paper_override=80.0)

    # ---- VIEW 3 (Bottom-Middle [150..290] x [98..172] mm): SPLIT HALF-TOP / HALF-BOTTOM DECK SLAB PLAN ----
    vp3 = ViewPort2D(sh, cx_paper=220.0, oy_paper=142.0, view_scale=choose_clean_scale(ctx.deck_w_mm / 42.0, min_scale=75.0, max_scale=250.0))
    lp_vis = min(ctx.spans_mm[0], ctx.deck_w_mm * 1.35)
    hp_vis = 0.5 * ctx.deck_w_mm
    vp3.rect(-0.5 * lp_vis, -hp_vis, 0.5 * lp_vis, hp_vis, layer="CONC_OUTLINE")
    vp3.line((0.0, -hp_vis - 300.0), (0.0, hp_vis + 300.0), layer="CENTERLINE")
    for k_m in range(5):
        um_l = -0.44 * lp_vis + k_m * (0.09 * lp_vis)
        um_r = 0.08 * lp_vis + k_m * (0.09 * lp_vis)
        vp3.line((um_l, -hp_vis + 80.0), (um_l, hp_vis - 80.0), layer="REBAR_TOP_DASH")
        vp3.line((um_r, -hp_vis + 80.0), (um_r, hp_vis - 80.0), layer="REBAR_MAIN")
    # Longitudinal distribution bars D3 + IS:2502 Bar Distribution Range Paths for Deck Slab Mats
    for y_d3 in (-0.55 * hp_vis, 0.0, 0.55 * hp_vis):
        vp3.line((-0.46 * lp_vis, y_d3), (0.46 * lp_vis, y_d3), layer="REBAR_SEC")
    vp3.bar_range((-0.44 * lp_vis, -0.24 * hp_vis), (-0.08 * lp_vis, -0.24 * hp_vis), (-0.26 * lp_vis, -0.24 * hp_vis),
                  f"T{d_cfg.main_dia_mm}@{int(d_cfg.main_spacing_mm)}", mark=None, offset_dir="down", text_h_paper=0.95)
    vp3.bar_range((0.08 * lp_vis, -0.24 * hp_vis), (0.44 * lp_vis, -0.24 * hp_vis), (0.26 * lp_vis, -0.24 * hp_vis),
                  f"T{d_cfg.sec_dia_mm}@{int(d_cfg.sec_spacing_mm)}", mark=None, offset_dir="down", text_h_paper=0.95)
    vp3.dim_v(0.5 * lp_vis, -hp_vis, 0.5 * lp_vis, hp_vis, 0.5 * lp_vis + sh.p(4.4) / vp3.zoom, height_paper=1.22)
    vp3.bar_callout((-0.26 * lp_vis, 0.3 * hp_vis), (-0.28 * lp_vis, hp_vis + sh.p(3.5) / vp3.zoom),
                    "D1", f"{d_cfg.main_dia_mm}ø@{int(d_cfg.main_spacing_mm)} TOP", "left", radius_paper=1.55)
    vp3.bar_callout((0.26 * lp_vis, 0.3 * hp_vis), (0.28 * lp_vis, hp_vis + sh.p(3.5) / vp3.zoom),
                    "D2", f"{d_cfg.sec_dia_mm}ø@{int(d_cfg.sec_spacing_mm)} BOT", "right", radius_paper=1.55)
    vp3.bar_callout((0.0, -0.55 * hp_vis), (0.0, -hp_vis - sh.p(3.2) / vp3.zoom),
                    "D3", "12ø@150 DIST.", "right", radius_paper=1.45)
    vp3.title_below_paper(104.0, "SPLIT TOP (DASHED) / BOT (SOLID) DECK PLAN", x_paper_override=220.0)

    # ---- VIEW 4 (Bottom-Middle Lower [150..290] x [34..96] mm): M40 CRASH BARRIER R/F DETAIL (1:25) ----
    vp4 = ViewPort2D(sh, cx_paper=228.0, oy_paper=58.0, view_scale=25.0)
    vp4.poly([(-850.0, 0.0), (-500.0, 0.0), (-500.0, 185.0), (-330.0, 460.0), (-270.0, 950.0),
              (0.0, 950.0), (0.0, -220.0), (-850.0, -220.0)], layer="CONC_SECTION", closed=True)
    vp4.break_line_v(-850.0, -110.0, 110.0)
    vp4.poly([(-640.0, -175.0), (-45.0, -175.0), (-45.0, 905.0), (-235.0, 905.0), (-290.0, 450.0), (-455.0, 175.0), (-455.0, -130.0)],
             layer="REBAR_MAIN", closed=False)
    for ub, vb in [(-80, 850), (-205, 850), (-80, 580), (-250, 580), (-80, 280), (-390, 200)]:
        vp4.circle((float(ub), float(vb)), 8.0, layer="REBAR_DOT", solid_fill=True)
    vp4.dim_v(0.0, 0.0, 0.0, 950.0, 185.0, height_paper=1.22)
    vp4.dim_h(-500.0, -220.0, 0.0, -220.0, -370.0, height_paper=1.22)
    vp4.bar_callout((-290.0, 450.0), (-680.0, 560.0), "CB1", "16ø@150", "left", radius_paper=1.80)
    vp4.title_below_paper(36.5, "M40 CRASH BARRIER & EDGE R/F", x_paper_override=220.0)

    # ---- RIGHT COLUMN [297 .. 409 mm]: VECTOR IS:2502 BBS + LEGEND + NOTES ----
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh03, row_h_p=7.0)
    opt_note_sh03 = (
        f"MIDAS NX AUTO-OPT: BASE {g_cfg.base_template_id or g_cfg.template_id} (WORST D/C={g_cfg.worst_segment_dc:.2f}, PASS)."
        if g_cfg.is_auto_optimized
        else f"ACTIVE REBAR TEMPLATES: {g_cfg.template_name} & {d_cfg.template_name}."
    )
    notes_sh03 = [
        opt_note_sh03,
        f"CONCRETE M{ctx.fck_super} (M40 CRASH BARRIERS); TMT {ctx.rebar_grade} PER IS:1786 / IRC:112-2020.",
        (f"CLEAR COVER = {int(d_cfg.cover_mm)}mm IN SOLID SLAB." if ctx.family == "rcc_slab"
         else f"CLEAR COVER = {int(g_cfg.cover_mm)}mm IN BOX SLABS & WALLS." if ctx.family == "box_culvert"
         else f"CLEAR COVER = {int(g_cfg.cover_mm)}mm IN GIRDERS/BOX WEBS; {int(d_cfg.cover_mm)}mm IN DECK SLAB."),
        ("PROVIDE 32ø SPACER BARS @ 1000 C/C BETWEEN BAR LAYERS & STAGGER 52d LAPS." if ctx.family in ("rcc_slab", "box_culvert")
         else "PROVIDE 32ø SPACER BARS @ 1000 C/C BETWEEN MULTI-LAYER GIRDERS & STAGGER 52d LAPS."),
    ]
    sh.draw_notes_and_legend_box(297.0, y_after - 3.2, 112.0, notes_sh03, include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH04: PIER, PIER-CAP & ARTICULATION REINFORCEMENT + IS:2502 VECTOR BBS
# =============================================================================
def build_parametric_sh04_pier_or_deck(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 75.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-RC-202", sheet_no="04 OF 15", cad_settings=ctx.cad_settings)
    pc_cfg = ctx.rebar_cfgs["pier_cap"]
    ps_cfg = ctx.rebar_cfgs["pier_stem"]

    has_pier = (ctx.n_spans >= 2 and ctx.family != "box_culvert")
    ttl = (
        f"REINFORCEMENT DETAILS OF PIER ({ctx.pier_type.upper()}), PIER-CAP & PEDESTALS + BBS"
        if has_pier
        else "REINFORCEMENT DETAILS OF 3.5m APPROACH SLABS, END DIAPHRAGMS & CURTAIN WALLS + BBS"
    )
    sh.draw_formal_border_and_bottom_strip(ctx.title_meta, ttl, scale_label="AS SHOWN")
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    if has_pier:
        fn_cfg = ctx.rebar_cfgs["foundation"]
        mk_p1, nt_p1 = pick_bbs_mark_note(
            ctx.bbs_sh04, ("M1", "P1"), sheet_group="SUBSTRUCTURE",
            keywords=("pier", "col", "vert", "shaft", "main"),
            exclude_keywords=("cap", "hog", "soffit", "stirrup", "spiral", "tie", "pedestal", "mesh"),
            fallback_mark="P1", fallback_note=f"{ps_cfg.main_dia_mm}ø ({ps_cfg.main_count})",
        )
        mk_p2, nt_p2 = pick_bbs_mark_note(
            ctx.bbs_sh04, ("T1", "P2"), sheet_group="SUBSTRUCTURE",
            keywords=("spiral", "hinge", "tie"), exclude_keywords=("cap", "pedestal"),
            shape_codes=("SH_77_HELICAL_SPIRAL", "SH_51_CLOSED_STIRRUP_135"),
            fallback_mark="P2", fallback_note=f"{ps_cfg.stirrup_dia_mm}ø@{int(ps_cfg.stirrup_spc_end_mm)}",
        )
        mk_pc1, nt_pc1 = pick_bbs_mark_note(
            ctx.bbs_sh04, ("PC1",), sheet_group="SUBSTRUCTURE",
            keywords=("hogging", "cap top"),
            fallback_mark="PC1", fallback_note=f"{pc_cfg.main_count}-{pc_cfg.main_dia_mm}ø",
        )
        mk_pc2, nt_pc2 = pick_bbs_mark_note(
            ctx.bbs_sh04, ("PC3", "PC2"), sheet_group="SUBSTRUCTURE",
            keywords=("soffit", "cap bot"),
            fallback_mark="PC2", fallback_note=f"{pc_cfg.sec_count}-{pc_cfg.sec_dia_mm}ø",
        )
        mk_pc3, nt_pc3 = pick_bbs_mark_note(
            ctx.bbs_sh04, ("PC4", "PC4A", "PC4B"), sheet_group="SUBSTRUCTURE",
            keywords=("stirrup", "shear"), exclude_keywords=("pier", "spiral"),
            shape_codes=("SH_51_CLOSED_STIRRUP_135",),
            fallback_mark="PC4", fallback_note=f"{pc_cfg.stirrup_legs}L-{pc_cfg.stirrup_dia_mm}ø@{int(pc_cfg.stirrup_spc_end_mm)}",
        )
        mk_pd1, nt_pd1 = pick_bbs_mark_note(
            ctx.bbs_sh04, ("PD1", "PC6", "PC7"), sheet_group="SUBSTRUCTURE",
            keywords=("pedestal", "burst", "dispersion"),
            fallback_mark="PD1", fallback_note="10ø@100",
        )
        mk_fn4, nt_fn4 = pick_bbs_mark_note(
            ctx.bbs_sh04, ("F1", "F2", "WL5", "FC1"), sheet_group="FOUNDATION",
            keywords=("mat", "cap", "foot", "bot"),
            fallback_mark="F1", fallback_note=f"T{fn_cfg.main_dia_mm}@{int(fn_cfg.main_spacing_mm)}",
        )

        # K-249: Detect governing stepped-seat transition pier for SH04 Views 1, 2 & 4!
        _gov_st4 = next(
            (pm for pm in (ctx.pier_site_meta or {}).values() if isinstance(pm, dict) and (bool(pm.get("is_stepped_cap")) or float(pm.get("cap_step_mm") or 0.0) > 10.0)),
            None,
        )
        step_h4 = float(_gov_st4.get("cap_step_mm") or 0.0) if (_gov_st4 and getattr(ctx, "has_stepped_pier_cap", False)) else 0.0
        is_st4 = bool(step_h4 > 10.0)
        sside4 = str(_gov_st4.get("step_side") or "left").strip().lower() if _gov_st4 else "left"
        v_top_l4 = step_h4 if (is_st4 and sside4 == "left") else 0.0
        v_top_r4 = step_h4 if (is_st4 and sside4 == "right") else 0.0

        # ---- VIEW 1 (Left [14..110] x [34..285] mm): LONGITUDINAL PIER, CAP & ACTUAL PIER FOUNDATION R/F ----
        fnd_vis_ext = 2600.0 if ctx.pier_found_kind in ("pile", "well") else 400.0
        w_fnd_v1 = max(ctx.pier_cap_fnd_w_mm, (ctx.well_outer_d_mm + 600.0) if ctx.pier_found_kind == "well" else 0.0)
        tot_h = ctx.pier_cap_h_mm + step_h4 + ctx.pier_shaft_h_mm + ctx.pier_cap_fnd_h_mm + fnd_vis_ext + 1100.0
        s_v1 = choose_clean_scale(max((w_fnd_v1 + 1800.0) / 76.0, tot_h / 195.0), min_scale=50.0, max_scale=175.0)
        vp1 = ViewPort2D(sh, cx_paper=62.0, oy_paper=268.0 - min(12.0, step_h4 / s_v1), view_scale=s_v1)

        hc_w = 0.5 * ctx.pier_cap_w_long_mm
        hs_t = 0.5 * (ctx.pier_wall_t_mm if ctx.pier_type in ("wall", "hammer", "pylon") else ctx.pier_col_dia_mm)
        hf_w = 0.5 * w_fnd_v1
        v_cb = -ctx.pier_cap_h_mm
        v_ft = v_cb - ctx.pier_shaft_h_mm
        v_fb = v_ft - ctx.pier_cap_fnd_h_mm
        hk_cap = min(520.0, max(150.0, ctx.pier_cap_fnd_h_mm - 200.0))

        if is_st4:
            vp1.poly([
                (-hs_t, v_cb), (-hc_w, v_cb + 400.0), (-hc_w, v_top_l4),
                (0.0, v_top_l4), (0.0, v_top_r4), (hc_w, v_top_r4),
                (hc_w, v_cb + 400.0), (hs_t, v_cb),
            ], layer="SUBSTRUCTURE", closed=True)
        else:
            vp1.poly([(-hs_t, v_cb), (-hc_w, v_cb + 400.0), (-hc_w, 0.0), (hc_w, 0.0), (hc_w, v_cb + 400.0), (hs_t, v_cb)],
                     layer="SUBSTRUCTURE", closed=True)
        vp1.rect(-hs_t, v_ft, hs_t, v_cb, layer="SUBSTRUCTURE")

        # Draw ACTUAL Pier Foundation Kind (`pile` | `well` | `open`/`raft` honoring `footing_profile`)!
        if ctx.pier_found_kind == "pile":
            vp1.rect(-hf_w, v_fb, hf_w, v_ft, layer="FOUNDATION")
            rp4 = 0.5 * ctx.pier_pile_dia_mm
            pxs4 = clamped_pile_xs(
                0.0, ctx.pier_cap_fnd_w_mm, ctx.pier_pile_dia_mm, ctx.pier_pile_n_long,
                pitch_mm=ctx.pier_pile_pitch_long_mm, ovh_mm=float(getattr(ctx, "pile_overhang_mm", 150.0) or 150.0),
            )
            draw_pcc_broken_around_piles(vp1, -hf_w - 150.0, hf_w + 150.0, v_fb - 150.0, v_fb, pxs4, rp4)
            vp1.poly([(-hf_w + 75.0, v_fb + hk_cap), (-hf_w + 75.0, v_fb + 75.0), (hf_w - 75.0, v_fb + 75.0), (hf_w - 75.0, v_fb + hk_cap)], layer="REBAR_MAIN")
            vp1.poly([(-hf_w + 75.0, v_ft - hk_cap), (-hf_w + 75.0, v_ft - 75.0), (hf_w - 75.0, v_ft - 75.0), (hf_w - 75.0, v_ft - hk_cap)], layer="REBAR_TOP_DASH")
            for px4 in pxs4:
                vp1.rect(px4 - rp4, v_fb - fnd_vis_ext, px4 + rp4, v_fb + 75.0, layer="PILE_OUTLINE")
                vp1.break_line_h(px4, v_fb - fnd_vis_ext, rp4)
                for sb4 in (-rp4 + 80.0, rp4 - 80.0):
                    hk4 = -240.0 if sb4 > 0 else 240.0
                    vp1.poly([(px4 + sb4, v_fb - fnd_vis_ext + 100.0), (px4 + sb4, v_ft - 200.0), (px4 + sb4 + hk4, v_ft - 200.0)], layer="REBAR_MAIN")
                for zs4 in range(int(v_fb - fnd_vis_ext + 220.0), int(v_fb), 320):
                    vp1.line((px4 - rp4 + 80.0, float(zs4)), (px4 + rp4 - 80.0, float(zs4)), layer="REBAR_STIRRUP")
            vp1.text(pxs4[-1] + rp4 + sh.p(1.0) / vp1.zoom, v_fb - 0.55 * fnd_vis_ext, f"L={ctx.pier_pile_len_mm/1000.0:.1f}m",
                     height_paper=1.02, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
        elif ctx.pier_found_kind == "well":
            vp1.rect(-hf_w, v_fb, hf_w, v_ft, layer="FOUNDATION")
            vp1.poly([(-hf_w + 75.0, v_fb + hk_cap), (-hf_w + 75.0, v_fb + 75.0), (hf_w - 75.0, v_fb + 75.0), (hf_w - 75.0, v_fb + hk_cap)], layer="REBAR_MAIN")
            vp1.poly([(-hf_w + 75.0, v_ft - hk_cap), (-hf_w + 75.0, v_ft - 75.0), (hf_w - 75.0, v_ft - 75.0), (hf_w - 75.0, v_ft - hk_cap)], layer="REBAR_TOP_DASH")
            rw4_o = 0.5 * ctx.well_outer_d_mm
            rw4_i = 0.5 * ctx.well_inner_d_mm if (0.0 < ctx.well_inner_d_mm < ctx.well_outer_d_mm - 300.0) else max(600.0, rw4_o - max(650.0, 0.14 * ctx.well_outer_d_mm))
            curb_h4 = min(900.0, 0.32 * fnd_vis_ext)
            vp1.rect(-rw4_o, v_fb - fnd_vis_ext, rw4_o, v_fb, layer="FOUNDATION")
            vp1.rect(-rw4_i, v_fb - fnd_vis_ext + curb_h4, rw4_i, v_fb - 300.0, layer="CONC_HIDDEN")
            vp1.line((-rw4_o, v_fb - fnd_vis_ext), (-rw4_i, v_fb - fnd_vis_ext + curb_h4), layer="FOUNDATION")
            vp1.line((rw4_o, v_fb - fnd_vis_ext), (rw4_i, v_fb - fnd_vis_ext + curb_h4), layer="FOUNDATION")
            for sgn_w4 in (-1.0, +1.0):
                vp1.line((sgn_w4 * (rw4_o - 80.0), v_fb - fnd_vis_ext + 100.0), (sgn_w4 * (rw4_o - 80.0), v_ft - 120.0), layer="REBAR_MAIN")
                vp1.line((sgn_w4 * (rw4_i + 80.0), v_fb - fnd_vis_ext + curb_h4 + 80.0), (sgn_w4 * (rw4_i + 80.0), v_ft - 120.0), layer="REBAR_SEC")
            for zw4 in range(int(v_fb - fnd_vis_ext + curb_h4 + 180.0), int(v_fb - 120.0), 340):
                vp1.line((-rw4_o + 80.0, float(zw4)), (-rw4_i - 80.0, float(zw4)), layer="REBAR_STIRRUP")
                vp1.line((rw4_i + 80.0, float(zw4)), (rw4_o - 80.0, float(zw4)), layer="REBAR_STIRRUP")
            vp1.break_line_h(0.0, v_fb - 0.50 * fnd_vis_ext, rw4_o)
            w_lbl4 = f"{ctx.pier_n_wells}x L={ctx.pier_well_len_mm/1000.0:.1f}m" if ctx.pier_n_wells >= 2 else f"L={ctx.pier_well_len_mm/1000.0:.1f}m"
            vp1.text(rw4_o + sh.p(1.0) / vp1.zoom, v_fb - 0.35 * fnd_vis_ext, w_lbl4, height_paper=1.02, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
        else:
            edge_p4 = min(ctx.pier_cap_fnd_h_mm, max(550.0, 0.52 * ctx.pier_cap_fnd_h_mm))
            pts_f4 = footing_profile_poly(-hf_w, hf_w, v_fb, v_ft, edge_p4, -hs_t, hs_t, footing_profile=ctx.footing_profile)
            vp1.poly(pts_f4, layer="FOUNDATION", closed=True)
            vp1.pcc_stipple_rect(-hf_w - 150.0, v_fb - 150.0, hf_w + 150.0, v_fb)
            hk_b4 = min(hk_cap, max(120.0, (edge_p4 if ctx.footing_profile != "flat" else ctx.pier_cap_fnd_h_mm) - 170.0))
            vp1.poly([(-hf_w + 75.0, v_fb + hk_b4), (-hf_w + 75.0, v_fb + 75.0), (hf_w - 75.0, v_fb + 75.0), (hf_w - 75.0, v_fb + hk_b4)], layer="REBAR_MAIN")
            top_m4 = footing_top_mat_poly(-hf_w, hf_w, v_fb, v_ft, edge_p4, -hs_t, hs_t, footing_profile=ctx.footing_profile, cover=75.0)
            vp1.poly(top_m4, layer="REBAR_TOP_DASH")

        # Pier Cap Cage (K-249 Stepped or Standard) + Pier Verticals with Inward 90° Joint Hooks (IRC:SP:114!) + Plastic-Hinge Ties
        if is_st4:
            if sside4 == "left":
                vp1.rect(-hc_w + 55.0, v_cb + 55.0, -55.0, step_h4 - 55.0, layer="REBAR_MAIN")
                vp1.rect(55.0, v_cb + 55.0, hc_w - 55.0, -55.0, layer="REBAR_MAIN")
                vp1.line((-min(hc_w - 80.0, 520.0), -75.0), (hc_w - 55.0, -75.0), layer="REBAR_TOP_DASH")
                vp1.rect(-min(hc_w - 75.0, 320.0), v_cb + 65.0, -65.0, step_h4 - 65.0, layer="REBAR_STIRRUP")
            else:
                vp1.rect(55.0, v_cb + 55.0, hc_w - 55.0, step_h4 - 55.0, layer="REBAR_MAIN")
                vp1.rect(-hc_w + 55.0, v_cb + 55.0, -55.0, -55.0, layer="REBAR_MAIN")
                vp1.line((-hc_w + 55.0, -75.0), (min(hc_w - 80.0, 520.0), -75.0), layer="REBAR_TOP_DASH")
                vp1.rect(65.0, v_cb + 65.0, min(hc_w - 75.0, 320.0), step_h4 - 65.0, layer="REBAR_STIRRUP")
        else:
            vp1.rect(-hc_w + 55.0, v_cb + 55.0, hc_w - 55.0, -55.0, layer="REBAR_MAIN")
        for xcb in (-hs_t + 65.0, 0.0, hs_t - 65.0):
            top_hk = -320.0 if xcb > 0 else 320.0
            bot_hk = 340.0 if xcb >= 0 else -340.0
            v_anc_top = (v_top_l4 if xcb < 0 else (v_top_r4 if xcb > 0 else 0.0)) - 135.0
            vp1.poly([(xcb + bot_hk, v_fb + 85.0), (xcb, v_fb + 85.0), (xcb, v_anc_top), (xcb + top_hk, v_anc_top)], layer="REBAR_MAIN")
        n_ties = 22
        for kt in range(n_ties + 1):
            zt = v_ft + 100.0 + kt * (ctx.pier_shaft_h_mm - 200.0) / n_ties
            vp1.line((-hs_t + 60.0, zt), (hs_t - 60.0, zt), layer="REBAR_STIRRUP")
        # IS:2502 Bar Distribution Range Paths on Pier Shaft Ties & Pier Foundation Mat
        vp1.bar_range((-0.32 * hs_t, v_ft + 160.0), (-0.32 * hs_t, v_cb - 160.0), (-0.32 * hs_t, 0.5 * (v_ft + v_cb)),
                      f"{mk_p2} {nt_p2}", mark=None, offset_dir="left", text_h_paper=0.96)
        vp1.bar_range((-hf_w + 150.0, v_fb + 170.0), (hf_w - 150.0, v_fb + 170.0), (0.0, v_fb + 170.0),
                      f"{mk_fn4} {nt_fn4}", mark=None, offset_dir="up", text_h_paper=0.95)

        vp1.dim_h(-hc_w, step_h4, hc_w, step_h4, step_h4 + sh.p(4.5) / vp1.zoom, height_paper=1.32)
        v_bot_dim4 = (v_fb - fnd_vis_ext - sh.p(4.5) / vp1.zoom) if ctx.pier_found_kind in ("pile", "well") else (v_fb - sh.p(5.0) / vp1.zoom)
        vp1.dim_h(-hf_w, v_fb, hf_w, v_fb, v_bot_dim4, height_paper=1.30)
        # Left 3-tier vertical dimension chain (Pier Cap, Pier Shaft, Pile Cap) + Step dim + C/L PIER
        u_ld1 = -hf_w - sh.p(4.4) / vp1.zoom
        vp1.dim_v(-hc_w, v_cb, -hc_w, v_top_l4, u_ld1, height_paper=1.18)
        if is_st4:
            vp1.dim_v(0.0, 0.0, 0.0, step_h4, hc_w + sh.p(4.4) / vp1.zoom, text_override=f"STEP {int(step_h4)}", height_paper=1.12)
        vp1.dim_v(-hs_t, v_ft, -hs_t, v_cb, u_ld1, height_paper=1.18)
        vp1.dim_v(-hf_w, v_fb, -hf_w, v_ft, u_ld1, height_paper=1.18)
        vp1.line((0.0, v_fb - (fnd_vis_ext + 220.0 if ctx.pier_found_kind in ("pile", "well") else 220.0)), (0.0, step_h4 + 280.0), layer="CENTERLINE")
        vp1.bar_callout((hs_t - 65.0, 0.42 * (v_cb + v_ft)), (hs_t + sh.p(6.8) / vp1.zoom, 0.42 * (v_cb + v_ft)),
                        mk_p1, nt_p1, "right", radius_paper=1.55)
        vp1.bar_callout((hs_t - 65.0, 0.64 * (v_cb + v_ft)), (hs_t + sh.p(6.8) / vp1.zoom, 0.64 * (v_cb + v_ft)),
                        mk_p2, nt_p2, "right", radius_paper=1.55)
        vp1.bar_callout((hf_w - 75.0, v_fb + 120.0), (hf_w + sh.p(4.8) / vp1.zoom, v_fb + 120.0),
                        mk_fn4, nt_fn4, "right", radius_paper=1.50)
        y_v1_bot_p = (vp1.oy + (v_fb - fnd_vis_ext) * vp1.zoom) / sh.S
        vp1.title_below_paper(max(36.5, min(140.0, y_v1_bot_p - 12.0)), "LONGITUDINAL PIER & CAP R/F", x_paper_override=62.0)

        # ---- VIEW 2 (Center [114..214] x [34..285] mm): TRANSVERSE PIER-CAP HOGGING, SHAFT & FOUNDATION R/F ----
        is_pylon_v2 = (str(ctx.pier_type or "").strip().lower() == "pylon")
        h_pyl_vis = min(max(4200.0, 0.55 * ctx.pier_shaft_h_mm), 6800.0) if is_pylon_v2 else 0.0
        w_v2_span = max(ctx.pier_cap_l_trans_mm, ctx.pier_cap_fnd_l_mm)
        s_v2 = choose_clean_scale(max((w_v2_span + 1800.0) / 84.0, (tot_h + h_pyl_vis) / 192.0), min_scale=60.0, max_scale=250.0)
        oy_v2 = (264.0 - min(42.0, (h_pyl_vis + step_h4) / s_v2) - 4.0) if is_pylon_v2 else (264.0 - min(10.0, step_h4 / s_v2))
        vp2 = ViewPort2D(sh, cx_paper=164.0, oy_paper=oy_v2, view_scale=s_v2)
        hcl = 0.5 * ctx.pier_cap_l_trans_mm
        vp2.poly([(-hcl + 600.0, v_cb), (-hcl, v_cb + 400.0), (-hcl, step_h4), (hcl, step_h4), (hcl, v_cb + 400.0), (hcl - 600.0, v_cb)],
                 layer="SUBSTRUCTURE", closed=True)
        if is_st4:
            # Distinct step ledge line at v=0.0 across transverse cap elevation!
            vp2.line((-hcl, 0.0), (hcl, 0.0), layer="SUBSTRUCTURE")
            vp2.text(0.0, 0.5 * step_h4, f"STEP LEDGE (+{int(step_h4)}mm)", height_paper=1.05, layer="LEVEL_TEXT", align="MIDDLE")
        # Cantilever Top Hogging U-Bar + Bot Bar + Shear Stirrups
        vp2.poly([(-hcl + 60.0, -0.65 * ctx.pier_cap_h_mm), (-hcl + 60.0, step_h4 - 55.0), (hcl - 60.0, step_h4 - 55.0), (hcl - 60.0, -0.65 * ctx.pier_cap_h_mm)],
                 layer="REBAR_TOP_DASH")
        if is_st4:
            vp2.line((-hcl + 80.0, -55.0), (hcl - 80.0, -55.0), layer="REBAR_TOP_DASH")
        vp2.poly([(-hcl + 650.0, -180.0), (-hcl + 650.0, v_cb + 55.0), (hcl - 650.0, v_cb + 55.0), (hcl - 650.0, -180.0)],
                 layer="REBAR_MAIN")
        for us_c in range(int(-hcl + 180.0), int(hcl - 150.0), max(220, int(ctx.pier_cap_l_trans_mm / 18.0))):
            vp2.line((float(us_c), v_cb + 60.0), (float(us_c), step_h4 - 55.0), layer="REBAR_STIRRUP")
        # IS:2502 Bar Distribution Range Path for Pier Cap Shear Stirrups
        vp2.bar_range((-hcl + 220.0, v_cb + 0.50 * ctx.pier_cap_h_mm), (hcl - 220.0, v_cb + 0.50 * ctx.pier_cap_h_mm),
                      (0.0, v_cb + 0.50 * ctx.pier_cap_h_mm), f"{mk_pc3} {nt_pc3}", mark=None, offset_dir="up", text_h_paper=0.98)

        ys_c_draw: list[float] = []
        cw_sh4 = str(getattr(ctx, "pier_wall_cutwater", "semicircular") or "semicircular").lower()
        if ctx.pier_type in ("wall", "hammer"):
            hw_w = 0.5 * float(ctx.pier_wall_w_mm or (2700.0 + ctx.pier_wall_t_mm if ctx.pier_type == "hammer" else 0.85 * ctx.pier_cap_l_trans_mm))
            pier_v2_stem_w = 2.0 * hw_w
            vp2.rect(-hw_w, v_ft, hw_w, v_cb, layer="SUBSTRUCTURE")
            for uw_b in range(int(-hw_w + 120.0), int(hw_w - 80.0), max(280, int(2.0 * hw_w / 10.0))):
                vp2.line((float(uw_b), v_ft), (float(uw_b), v_cb), layer="REBAR_MAIN")
        else:
            rc = 0.5 * (float(ctx.longspan_spec_mm.get("pylon_bt_mm") or ctx.pier_col_dia_mm) if is_pylon_v2 else ctx.pier_col_dia_mm)
            ys_c_draw = (
                list(ctx.pier_col_y_mm)
                if len(ctx.pier_col_y_mm) >= 1
                else ([-0.28 * ctx.pier_cap_l_trans_mm, +0.28 * ctx.pier_cap_l_trans_mm] if (ctx.pier_type in ("multi", "pylon") and ctx.pier_n_cols >= 2) else [0.0])
            )
            pier_v2_stem_w = (max(ys_c_draw) - min(ys_c_draw)) + 2.0 * rc
            for yc in ys_c_draw:
                vp2.rect(yc - rc, v_ft, yc + rc, v_cb, layer="SUBSTRUCTURE")
                vp2.rect(yc - rc + 60.0, v_ft, yc + rc - 60.0, v_cb, layer="REBAR_MAIN")
                vp2.line((yc, v_ft - 220.0), (yc, step_h4 + h_pyl_vis + 240.0 if is_pylon_v2 else 150.0), layer="CENTERLINE")
            if is_pylon_v2:
                # Upper Pylon Tower Legs + Top Cross-Beam + Stay-Cable Saddle Zone above Deck!
                v_pyl_top = step_h4 + h_pyl_vis
                rc_top = max(350.0, 0.82 * rc)
                pyl_legs = [ys_c_draw[0], ys_c_draw[-1]] if len(ys_c_draw) >= 2 else [-0.36 * ctx.pier_cap_l_trans_mm, +0.36 * ctx.pier_cap_l_trans_mm]
                for yl_p in pyl_legs:
                    vp2.poly([
                        (yl_p - rc, step_h4), (yl_p + rc, step_h4),
                        (yl_p + rc_top, v_pyl_top), (yl_p - rc_top, v_pyl_top),
                    ], layer="SUBSTRUCTURE", closed=True)
                    vp2.line((yl_p - rc + 75.0, step_h4), (yl_p - rc_top + 75.0, v_pyl_top - 80.0), layer="REBAR_MAIN")
                    vp2.line((yl_p + rc - 75.0, step_h4), (yl_p + rc_top - 75.0, v_pyl_top - 80.0), layer="REBAR_MAIN")
                    # Stay-cable anchor saddle block near pylon crown
                    vp2.hatch_rect(yl_p - 0.65 * rc_top, v_pyl_top - 1250.0, yl_p + 0.65 * rc_top, v_pyl_top - 220.0, pattern="ANSI31", layer="PT_CABLE")
                    # Fanned stay-cable guide lines radiating outward from saddle
                    for k_st in range(3):
                        v_anc_s = v_pyl_top - 360.0 - k_st * 280.0
                        sgn_o = -1.0 if yl_p < 0.0 else 1.0
                        vp2.line((yl_p, v_anc_s), (yl_p + sgn_o * (0.45 * rc + 950.0), step_h4 + 450.0 + k_st * 400.0), layer="PT_CABLE")
                # Upper Pylon Cross-Beam (Portal Strut) connecting both tower legs
                v_xb_bot = v_pyl_top - min(1450.0, 0.28 * h_pyl_vis)
                v_xb_top = v_pyl_top - min(420.0, 0.08 * h_pyl_vis)
                u_xl = pyl_legs[0] + rc_top
                u_xr = pyl_legs[-1] - rc_top
                if u_xr > u_xl + 200.0:
                    vp2.rect(u_xl, v_xb_bot, u_xr, v_xb_top, layer="SUBSTRUCTURE")
                    vp2.line((u_xl + 60.0, v_xb_top - 70.0), (u_xr - 60.0, v_xb_top - 70.0), layer="REBAR_TOP_DASH")
                    vp2.line((u_xl + 60.0, v_xb_bot + 70.0), (u_xr - 60.0, v_xb_bot + 70.0), layer="REBAR_MAIN")
                    vp2.text(0.0, 0.5 * (v_xb_bot + v_xb_top), "PYLON TOP CROSS-BEAM", height_paper=0.92, layer="TEXT_NOTE", align="MIDDLE")
                vp2.text(0.0, v_pyl_top + sh.p(1.6) / vp2.zoom, "PYLON TOWER & STAY-CABLE SADDLE ZONE", height_paper=0.96, layer="TITLE_TEXT", align="BOTTOM_CENTER")
            if len(ys_c_draw) >= 2:
                vp2.dim_h(ys_c_draw[0], v_ft, ys_c_draw[-1], v_ft, v_ft + sh.p(3.2) / vp2.zoom, height_paper=1.18)

        # Draw Pier Foundation below Pier Shaft in View 2!
        f_bot_v2 = _draw_foundation_elev(
            vp2, 0.0, v_ft, ctx.pier_cap_fnd_l_mm, ctx.pier_cap_fnd_h_mm,
            ctx.pier_pile_dia_mm, ctx.pier_pile_n_trans, 2000.0, ctx.pier_found_kind,
            ctx.well_outer_d_mm,
            well_inner_d=ctx.well_inner_d_mm,
            n_wells=ctx.pier_n_wells,
            well_len_mm=ctx.pier_well_len_mm,
            pile_len_mm=ctx.pier_pile_len_mm,
            pile_pitch_mm=ctx.pier_pile_pitch_trans_mm,
            footing_profile=ctx.footing_profile,
            stem_w_mm=pier_v2_stem_w,
            is_transverse=True,
        )

        vp2.dim_h(-hcl, step_h4, hcl, step_h4, step_h4 + sh.p(4.5) / vp2.zoom, height_paper=1.30)
        vp2.dim_v(-hcl, v_cb, -hcl, step_h4, -hcl - sh.p(4.4) / vp2.zoom, height_paper=1.18)
        vp2.bar_callout((0.0, step_h4 - 55.0), (0.0, step_h4 + sh.p(10.5) / vp2.zoom), mk_pc1, nt_pc1, "right", radius_paper=1.70)
        vp2.bar_callout((0.0, v_cb + 55.0), (-0.42 * hcl, v_cb - sh.p(5.0) / vp2.zoom), mk_pc2, nt_pc2, "left", radius_paper=1.55)
        vp2.bar_callout((0.72 * hcl, v_cb + 220.0), (hcl + sh.p(3.8) / vp2.zoom, v_cb - sh.p(4.0) / vp2.zoom), mk_pc3, nt_pc3, "right", radius_paper=1.65)
        y_v2_bot_p = (vp2.oy + f_bot_v2 * vp2.zoom) / sh.S
        vp2.title_below_paper(max(36.5, min(145.0, y_v2_bot_p - 9.0)), "TRANSVERSE CANTILEVER CAP, SHAFT & FND R/F", x_paper_override=164.0)

        # ---- VIEW 3 & 4 (Middle-Right [218..291] x [34..285] mm): SHAFT CAGE SECTION + CAP SECTION + PEDESTAL ----
        le_ps = ctx.live_rebar_eval.get("pier_stem")
        le_pc = ctx.live_rebar_eval.get("pier_cap")
        if ctx.pier_type in ("wall", "hammer"):
            wl_sh4 = float(ctx.pier_wall_w_mm or (2700.0 + ctx.pier_wall_t_mm if ctx.pier_type == "hammer" else 0.85 * ctx.pier_cap_l_trans_mm))
            s_v3 = choose_clean_scale((wl_sh4 + 800.0) / 56.0, min_scale=50.0, max_scale=200.0)
            vp3 = ViewPort2D(sh, cx_paper=255.0, oy_paper=242.0, view_scale=s_v3)
            rt = 0.5 * ctx.pier_wall_t_mm
            hw_l = max(250.0, 0.5 * (wl_sh4 - ctx.pier_wall_t_mm))
            # Honor 3D cutwater style (semicircular | pointed 60° | square)!
            if cw_sh4 == "square":
                vp3.rect(-0.5 * wl_sh4, -rt, 0.5 * wl_sh4, rt, layer="SUBSTRUCTURE")
                u_ext = 0.5 * wl_sh4
            elif cw_sh4 == "pointed":
                nose_4 = rt * 1.45
                vp3.poly([(-hw_l, -rt), (hw_l, -rt), (hw_l + nose_4, 0.0), (hw_l, rt), (-hw_l, rt), (-hw_l - nose_4, 0.0)],
                         layer="SUBSTRUCTURE", closed=True)
                u_ext = hw_l + nose_4
            else:
                vp3.line((-hw_l, -rt), (hw_l, -rt), layer="SUBSTRUCTURE")
                vp3.line((-hw_l, rt), (hw_l, rt), layer="SUBSTRUCTURE")
                vp3.arc((-hw_l, 0.0), rt, 90.0, 270.0, layer="SUBSTRUCTURE")
                vp3.arc((hw_l, 0.0), rt, -90.0, 90.0, layer="SUBSTRUCTURE")
                u_ext = hw_l + rt
            live_wall_ok = False
            if le_ps and le_ps.get("studio_comp") == "pier_rect":
                hz_w = float((le_ps.get("params_mm") or {}).get("hz") or ctx.pier_shaft_h_mm or 6000.0)
                sl_w = slice_live_rebar_section_into_vp(
                    vp3, le_ps, cut_axis="z", cut_val=0.18 * hz_w, u_axis="x", v_axis="y",
                    map_uv_fn=lambda ru, rv: (ru, rv),
                    bounds_uv=(-u_ext, u_ext, -rt, rt),
                )
                live_wall_ok = bool(sl_w.get("drawn"))
            if not live_wall_ok:
                if cw_sh4 == "pointed":
                    nose_fb = rt * 1.45
                    l_sl_fb = math.hypot(rt, nose_fb)
                    cov_fb = max(45.0, float(ps_cfg.cover_mm or 50.0))
                    r_fb = max(60.0, rt - cov_fb)
                    u_sh_fb = max(60.0, hw_l - cov_fb * (l_sl_fb - nose_fb) / max(1.0, rt))
                    u_ap_fb = max(u_sh_fb + 40.0, hw_l + nose_fb - cov_fb * l_sl_fb / max(1.0, rt))
                    vp3.poly([
                        (u_ap_fb, 0.0), (u_sh_fb, r_fb), (-u_sh_fb, r_fb),
                        (-u_ap_fb, 0.0), (-u_sh_fb, -r_fb), (u_sh_fb, -r_fb),
                    ], layer="REBAR_STIRRUP", closed=True)
                    vp3.circle((u_ap_fb - 20.0, 0.0), 20.0, layer="REBAR_DOT", solid_fill=True)
                    vp3.circle((-u_ap_fb + 20.0, 0.0), 20.0, layer="REBAR_DOT", solid_fill=True)
                    for ux in range(int(-u_sh_fb), int(u_sh_fb + 50.0), max(220, int(wl_sh4 / 14.0))):
                        vp3.circle((float(ux), r_fb - 18.0), 20.0, layer="REBAR_DOT", solid_fill=True)
                        vp3.circle((float(ux), -r_fb + 18.0), 20.0, layer="REBAR_DOT", solid_fill=True)
                        vp3.line((float(ux), -r_fb), (float(ux), r_fb), layer="REBAR_STIRRUP")
                elif cw_sh4 == "semicircular":
                    cov_fb = max(45.0, float(ps_cfg.cover_mm or 50.0))
                    r_fb = max(60.0, rt - cov_fb)
                    vp3.line((-hw_l, -r_fb), (hw_l, -r_fb), layer="REBAR_STIRRUP")
                    vp3.line((-hw_l, r_fb), (hw_l, r_fb), layer="REBAR_STIRRUP")
                    vp3.arc((-hw_l, 0.0), r_fb, 90.0, 270.0, layer="REBAR_STIRRUP")
                    vp3.arc((hw_l, 0.0), r_fb, -90.0, 90.0, layer="REBAR_STIRRUP")
                    for ux in range(int(-hw_l), int(hw_l + 50.0), max(220, int(wl_sh4 / 14.0))):
                        vp3.circle((float(ux), r_fb - 18.0), 20.0, layer="REBAR_DOT", solid_fill=True)
                        vp3.circle((float(ux), -r_fb + 18.0), 20.0, layer="REBAR_DOT", solid_fill=True)
                        vp3.line((float(ux), -r_fb), (float(ux), r_fb), layer="REBAR_STIRRUP")
                    for sgn_fb in (-1.0, 1.0):
                        for ang_fb in (-60.0, -30.0, 0.0, 30.0, 60.0):
                            rad_fb = math.radians(ang_fb)
                            vp3.circle((sgn_fb * (hw_l + (r_fb - 18.0) * math.cos(rad_fb)), (r_fb - 18.0) * math.sin(rad_fb)), 20.0, layer="REBAR_DOT", solid_fill=True)
                else:
                    vp3.rect(-hw_l, -rt + 60.0, hw_l, rt - 60.0, layer="REBAR_STIRRUP")
                    for ux in range(int(-hw_l), int(hw_l + 50.0), max(220, int(wl_sh4 / 14.0))):
                        vp3.circle((float(ux), rt - 80.0), 22.0, layer="REBAR_DOT", solid_fill=True)
                        vp3.circle((float(ux), -rt + 80.0), 22.0, layer="REBAR_DOT", solid_fill=True)
                        vp3.line((float(ux), -rt + 60.0), (float(ux), rt - 60.0), layer="REBAR_STIRRUP")
            vp3.dim_h(-u_ext, -rt, u_ext, -rt, -rt - sh.p(4.5) / vp3.zoom, height_paper=1.28)
            vp3.bar_callout((0.35 * hw_l, rt - 70.0), (0.35 * hw_l + sh.p(3.5) / vp3.zoom, rt + sh.p(4.2) / vp3.zoom), mk_p1, nt_p1, "right", radius_paper=1.40)
            vp3.bar_callout((-0.35 * hw_l, rt - 50.0), (-0.35 * hw_l - sh.p(3.5) / vp3.zoom, rt + sh.p(4.2) / vp3.zoom), mk_p2, nt_p2, "left", radius_paper=1.40)
            ttl_v3 = f"{'HAMMERHEAD' if ctx.pier_type == 'hammer' else 'WALL PIER'} {cw_sh4.upper()} CAGE PLAN"
            vp3.title_below_paper(208.0, ttl_v3, x_paper_override=255.0)
        else:
            s_v3 = choose_clean_scale((ctx.pier_col_dia_mm + 500.0) / 42.0, min_scale=25.0, max_scale=75.0)
            vp3 = ViewPort2D(sh, cx_paper=255.0, oy_paper=242.0, view_scale=s_v3)
            ro = 0.5 * ctx.pier_col_dia_mm
            rsp = ro - ps_cfg.cover_mm
            rb = rsp - 0.5 * ps_cfg.main_dia_mm - ps_cfg.stirrup_dia_mm
            vp3.circle((0.0, 0.0), ro, layer="SUBSTRUCTURE")
            live_circ_ok = False
            nb_drawn = max(12, ps_cfg.main_count)
            if le_ps and le_ps.get("studio_comp") == "pier_circ":
                p_pc = le_ps.get("params_mm") or {}
                hz_c = float(p_pc.get("hz") or ctx.pier_shaft_h_mm or 6000.0)
                col_xs = list(p_pc.get("colYmm") or [0.0])
                x_c0 = min(col_xs, key=lambda v: abs(float(v))) if col_xs else 0.0
                sl_c = slice_live_rebar_section_into_vp(
                    vp3, le_ps, cut_axis="z", cut_val=0.18 * hz_c, u_axis="x", v_axis="y",
                    map_uv_fn=lambda ru, rv: (ru - x_c0, rv),
                    filter_pt_fn=lambda pt: abs(pt[0] - x_c0) <= ro + 60.0,
                    bounds_uv=(-ro, ro, -ro, ro),
                )
                live_circ_ok = bool(sl_c.get("drawn"))
                if sl_c.get("dots", 0) >= 4:
                    nb_drawn = int(sl_c["dots"])
            if not live_circ_ok:
                vp3.circle((0.0, 0.0), rsp, layer="REBAR_STIRRUP")
                if ps_cfg.has_diamond_tie:
                    vp3.poly([(0.0, rsp), (rsp, 0.0), (0.0, -rsp), (-rsp, 0.0)], layer="REBAR_STIRRUP", closed=True)
                for k_b in range(nb_drawn):
                    ang = 2.0 * math.pi * k_b / nb_drawn
                    vp3.circle((rb * math.cos(ang), rb * math.sin(ang)), 0.6 * ps_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
            vp3.dim_h(-ro, -ro, ro, -ro, -ro - sh.p(4.2) / vp3.zoom, height_paper=1.28)
            vp3.bar_callout((rb * 0.707, rb * 0.707), (ro + sh.p(4.5) / vp3.zoom, 0.55 * ro), mk_p1, nt_p1, "right", radius_paper=1.45)
            vp3.bar_callout((-rsp * 0.707, rsp * 0.707), (-ro - sh.p(4.5) / vp3.zoom, 0.55 * ro), mk_p2, nt_p2, "left", radius_paper=1.45)
            vp3.title_below_paper(206.0, f"PIER COL ø{int(ctx.pier_col_dia_mm)} CAGE ({int(ps_cfg.cover_mm)}mm COV)", x_paper_override=255.0)

        # Pier-Cap Beam Cross-Section (Middle-Right Center) — K-249 Stepped L-Section OR Standard 1:1 Live Active-Template Sliced!
        import re as _re_sh4
        cap_legs_v4 = int(getattr(pc_cfg, "stirrup_legs", 4) or 4)
        if isinstance(le_pc, dict):
            _found_legs: int | None = None
            for _sg_c in (le_pc.get("spray_groups") or []):
                if not isinstance(_sg_c, dict):
                    continue
                _rl_c = str(_sg_c.get("role") or "").lower()
                _mk_c = str(_sg_c.get("mark") or "").upper()
                if _rl_c in ("tie", "tie_high", "tie_low", "stirrup") or _mk_c.startswith("PC4"):
                    _lg_c = _sg_c.get("legs") or (_sg_c.get("spray_spec") or {}).get("legs")
                    if _lg_c is not None and int(round(float(_lg_c))) >= 2:
                        _found_legs = int(round(float(_lg_c)))
                        break
                    _dm_c = _re_sh4.search(r"(\d+)\s*-?\s*leg", str(_sg_c.get("desc") or ""), _re_sh4.IGNORECASE)
                    if _dm_c:
                        _found_legs = int(_dm_c.group(1))
                        break
            if _found_legs is None:
                for _ge_c in ((le_pc.get("eval") or {}).get("groups_eval") or []):
                    if not isinstance(_ge_c, dict):
                        continue
                    _rl_c = str(_ge_c.get("role") or "").lower()
                    _mk_c = str(_ge_c.get("mark") or "").upper()
                    if _rl_c in ("tie", "tie_high", "tie_low", "stirrup") or _mk_c.startswith("PC4"):
                        _dm_c = _re_sh4.search(r"(\d+)\s*-?\s*leg", str(_ge_c.get("desc") or ""), _re_sh4.IGNORECASE)
                        if _dm_c:
                            _found_legs = int(_dm_c.group(1))
                            break
                        _lg_c = (_ge_c.get("spray_spec") or {}).get("legs")
                        if _lg_c is not None and int(round(float(_lg_c))) >= 2:
                            _found_legs = int(round(float(_lg_c)))
                            break
            if _found_legs is not None:
                cap_legs_v4 = _found_legs

        s_v4 = choose_clean_scale(max(ctx.pier_cap_w_long_mm / 44.0, (ctx.pier_cap_h_mm + step_h4) / 36.0), min_scale=30.0, max_scale=90.0)
        vp4 = ViewPort2D(sh, cx_paper=255.0, oy_paper=174.0 - min(10.0, step_h4 / s_v4), view_scale=s_v4)
        hcw = 0.5 * ctx.pier_cap_w_long_mm
        if is_st4:
            # True L-stepped concrete outline in YZ plane + LIVE `PC-05` sliced overlay (fallback only if no live bars!)
            vp4.poly([
                (-hcw, -ctx.pier_cap_h_mm), (hcw, -ctx.pier_cap_h_mm),
                (hcw, v_top_r4), (0.0, v_top_r4), (0.0, v_top_l4), (-hcw, v_top_l4),
            ], layer="SUBSTRUCTURE", closed=True)
            live_pcap_st_ok = False
            if le_pc:
                def _step_cap_pt_ok(pt3: tuple[float, float, float]) -> bool:
                    # Exclude any bar whose midpoint falls inside the empty air notch above the low bench!
                    py_l = float(pt3[1])
                    pv_l = float(pt3[2]) - ctx.pier_cap_h_mm
                    if sside4 == "left" and py_l > 20.0 and pv_l > 15.0:
                        return False
                    if sside4 == "right" and py_l < -20.0 and pv_l > 15.0:
                        return False
                    return True

                sl_pc_st = slice_live_rebar_section_into_vp(
                    vp4, le_pc, cut_axis="x", cut_val=0.0, u_axis="y", v_axis="z",
                    map_uv_fn=lambda ru, rv: (ru, rv - ctx.pier_cap_h_mm),
                    filter_pt_fn=_step_cap_pt_ok,
                    exclude_subdomains={"pedestals"},
                    bounds_uv=(-hcw, hcw, -ctx.pier_cap_h_mm, step_h4),
                )
                live_pcap_st_ok = bool(sl_pc_st.get("drawn"))
            if not live_pcap_st_ok:
                if sside4 == "left":
                    vp4.rect(-hcw + 55.0, -ctx.pier_cap_h_mm + 55.0, -55.0, step_h4 - 55.0, layer="REBAR_STIRRUP")
                    vp4.rect(55.0, -ctx.pier_cap_h_mm + 55.0, hcw - 55.0, -55.0, layer="REBAR_STIRRUP")
                    vp4.rect(-min(hcw - 70.0, 280.0), -ctx.pier_cap_h_mm + 65.0, -65.0, step_h4 - 65.0, layer="REBAR_STIRRUP")
                    vp4.line((-min(hcw - 85.0, 500.0), -80.0), (hcw - 85.0, -80.0), layer="REBAR_MAIN")
                    for k_c in range(4):
                        ux_hi = (-hcw + 85.0) + k_c * (hcw - 170.0) / 3.0
                        ux_lo = 85.0 + k_c * (hcw - 170.0) / 3.0
                        vp4.circle((ux_hi, step_h4 - 80.0), 0.6 * pc_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
                        vp4.circle((ux_lo, -80.0), 0.6 * pc_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
                else:
                    vp4.rect(55.0, -ctx.pier_cap_h_mm + 55.0, hcw - 55.0, step_h4 - 55.0, layer="REBAR_STIRRUP")
                    vp4.rect(-hcw + 55.0, -ctx.pier_cap_h_mm + 55.0, -55.0, -55.0, layer="REBAR_STIRRUP")
                    vp4.rect(65.0, -ctx.pier_cap_h_mm + 65.0, min(hcw - 70.0, 280.0), step_h4 - 65.0, layer="REBAR_STIRRUP")
                    vp4.line((-hcw + 85.0, -80.0), (min(hcw - 85.0, 500.0), -80.0), layer="REBAR_MAIN")
                    for k_c in range(4):
                        ux_hi = 85.0 + k_c * (hcw - 170.0) / 3.0
                        ux_lo = (-hcw + 85.0) + k_c * (hcw - 170.0) / 3.0
                        vp4.circle((ux_hi, step_h4 - 80.0), 0.6 * pc_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
                        vp4.circle((ux_lo, -80.0), 0.6 * pc_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
                for k_b in range(6):
                    ux_b = (-hcw + 85.0) + k_b * (2.0 * (hcw - 85.0)) / 5.0
                    vp4.circle((ux_b, -ctx.pier_cap_h_mm + 80.0), 0.6 * pc_cfg.sec_dia_mm, layer="REBAR_DOT", solid_fill=True)
            vp4.dim_h(-hcw, -ctx.pier_cap_h_mm, hcw, -ctx.pier_cap_h_mm, -ctx.pier_cap_h_mm - sh.p(4.0) / vp4.zoom, height_paper=1.26)
            vp4.dim_v(hcw, -ctx.pier_cap_h_mm, hcw, step_h4, hcw + sh.p(4.2) / vp4.zoom, height_paper=1.22)
            vp4.bar_callout((-hcw + 85.0, v_top_l4 - 80.0), (-hcw - sh.p(4.6) / vp4.zoom, v_top_l4 - 80.0), mk_pc1, nt_pc1, "left", radius_paper=1.42)
            vp4.bar_callout((-hcw + 55.0, -0.5 * ctx.pier_cap_h_mm), (-hcw - sh.p(4.6) / vp4.zoom, -0.5 * ctx.pier_cap_h_mm), mk_pc3, nt_pc3, "left", radius_paper=1.42)
            vp4.title_below_paper(116.0, f"STEPPED PIER CAP (+{int(step_h4)}mm, {cap_legs_v4}L STIRRUPS)", x_paper_override=255.0)
        else:
            vp4.rect(-hcw, -ctx.pier_cap_h_mm, hcw, 0.0, layer="SUBSTRUCTURE")
            live_pcap_ok = False
            if le_pc:
                sl_pc = slice_live_rebar_section_into_vp(
                    vp4, le_pc, cut_axis="x", cut_val=0.0, u_axis="y", v_axis="z",
                    map_uv_fn=lambda ru, rv: (ru, rv - ctx.pier_cap_h_mm),
                    exclude_subdomains={"pedestals"},
                    bounds_uv=(-hcw, hcw, -ctx.pier_cap_h_mm, 0.0),
                )
                live_pcap_ok = bool(sl_pc.get("drawn"))
            if not live_pcap_ok:
                vp4.rect(-hcw + 55.0, -ctx.pier_cap_h_mm + 55.0, hcw - 55.0, -55.0, layer="REBAR_STIRRUP")
                vp4.rect(-0.42 * hcw, -ctx.pier_cap_h_mm + 55.0, 0.42 * hcw, -55.0, layer="REBAR_STIRRUP")
                n_top_c = min(8, max(4, pc_cfg.main_count // max(1, pc_cfg.layers_count)))
                for k_c in range(n_top_c):
                    ux = (-hcw + 85.0) + k_c * (2.0 * (hcw - 85.0)) / max(1, n_top_c - 1)
                    vp4.circle((ux, -80.0), 0.6 * pc_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
                    vp4.circle((ux, -ctx.pier_cap_h_mm + 80.0), 0.6 * pc_cfg.sec_dia_mm, layer="REBAR_DOT", solid_fill=True)
            vp4.dim_h(-hcw, -ctx.pier_cap_h_mm, hcw, -ctx.pier_cap_h_mm, -ctx.pier_cap_h_mm - sh.p(4.0) / vp4.zoom, height_paper=1.26)
            vp4.dim_v(hcw, -ctx.pier_cap_h_mm, hcw, 0.0, hcw + sh.p(4.2) / vp4.zoom, height_paper=1.22)
            vp4.bar_callout((-hcw + 85.0, -80.0), (-hcw - sh.p(4.6) / vp4.zoom, -80.0), mk_pc1, nt_pc1, "left", radius_paper=1.42)
            vp4.bar_callout((-hcw + 55.0, -0.5 * ctx.pier_cap_h_mm), (-hcw - sh.p(4.6) / vp4.zoom, -0.5 * ctx.pier_cap_h_mm), mk_pc3, nt_pc3, "left", radius_paper=1.42)
            vp4.title_below_paper(116.0, f"PIER CAP CROSS-SECTION ({cap_legs_v4}L STIRRUPS)", x_paper_override=255.0)

        # Pedestal Detail (Bottom Middle-Right) — Dynamic concrete size, height & live `PC7` cage mesh!
        ped_w_mm = max(450.0, float(ctx.ped_size_mm or 680.0))
        ped_h_l4 = float((_gov_st4 or {}).get("ped_h_left_mm") or ctx.ped_thk_mm or 350.0)
        ped_h_r4 = float((_gov_st4 or {}).get("ped_h_right_mm") or ctx.ped_thk_mm or 350.0)
        ped_h_lbl = f"{int(round(ped_h_l4))}/{int(round(ped_h_r4))}" if abs(ped_h_l4 - ped_h_r4) > 10.0 else f"{int(round(ped_h_l4))}"
        ped_dia_v5 = 10
        ped_spc_v5 = 100
        ped_mk_v5 = mk_pd1
        ped_nt_v5 = nt_pd1
        if isinstance(le_pc, dict):
            _pc7_src = None
            for _sg_p in (le_pc.get("spray_groups") or []):
                if isinstance(_sg_p, dict) and (str(_sg_p.get("role") or "").lower() == "ped_cage" or str(_sg_p.get("mark") or "").upper() == "PC7"):
                    _pc7_src = _sg_p
                    break
            _pc7_ge = None
            for _ge_p in ((le_pc.get("eval") or {}).get("groups_eval") or []):
                if isinstance(_ge_p, dict) and (str(_ge_p.get("role") or "").lower() == "ped_cage" or str(_ge_p.get("mark") or "").upper() == "PC7"):
                    _pc7_ge = _ge_p
                    break
            if _pc7_src or _pc7_ge:
                _d_raw = (_pc7_src or {}).get("dia") or (_pc7_ge or {}).get("dia_mm")
                if _d_raw:
                    ped_dia_v5 = max(8, int(round(float(_d_raw))))
                _sp_raw = None
                if _pc7_src and str(_pc7_src.get("mode") or "").lower() == "spacing" and _pc7_src.get("qty"):
                    _sp_raw = float(_pc7_src["qty"])
                elif _pc7_ge and _pc7_ge.get("gap_label"):
                    _m_sp = _re_sh4.search(r"(\d+(?:\.\d+)?)", str(_pc7_ge["gap_label"]))
                    if _m_sp:
                        _sp_raw = float(_m_sp.group(1))
                if _sp_raw and 50.0 <= _sp_raw <= 300.0:
                    ped_spc_v5 = int(round(_sp_raw))
                _mk_p7 = str((_pc7_src or _pc7_ge or {}).get("mark") or "").upper()
                if _mk_p7:
                    ped_mk_v5 = _mk_p7
                ped_nt_v5 = f"{ped_dia_v5}ø@{ped_spc_v5}"

        s_v5 = choose_clean_scale((ped_w_mm + 420.0) / 36.0, min_scale=20.0, max_scale=50.0)
        vpp = ViewPort2D(sh, cx_paper=255.0, oy_paper=70.0, view_scale=s_v5)
        hp = 0.5 * ped_w_mm
        ped_cov = min(45.0, max(30.0, float((le_pc or {}).get("cover_mm") or 40.0) - 10.0))
        vpp.rect(-hp, -hp, hp, hp, layer="PEDESTAL")
        # Outer closed bursting cage stirrup + dynamic grid at live `PC7` spacing + corner starter dots
        vpp.rect(-hp + ped_cov, -hp + ped_cov, hp - ped_cov, hp - ped_cov, layer="REBAR_STIRRUP")
        inner_span = max(80.0, 2.0 * (hp - ped_cov - 15.0))
        n_grid_p5 = max(3, min(11, int(round(inner_span / float(max(60, ped_spc_v5)))) + 1))
        for k_gm in range(n_grid_p5):
            gm = (-0.5 * inner_span) + k_gm * (inner_span / max(1, n_grid_p5 - 1))
            vpp.line((-hp + ped_cov, gm), (hp - ped_cov, gm), layer="REBAR_STIRRUP")
            vpp.line((gm, -hp + ped_cov), (gm, hp - ped_cov), layer="REBAR_STIRRUP")
        dot_off = max(40.0, hp - ped_cov - 14.0)
        for dx_p, dy_p in ((-dot_off, -dot_off), (dot_off, -dot_off), (dot_off, dot_off), (-dot_off, dot_off), (0.0, -dot_off), (0.0, dot_off), (-dot_off, 0.0), (dot_off, 0.0)):
            vpp.circle((dx_p, dy_p), max(8.0, 0.85 * ped_dia_v5), layer="REBAR_DOT", solid_fill=True)
        vpp.dim_h(-hp, hp, hp, hp, hp + sh.p(3.5) / vpp.zoom, height_paper=1.22)
        vpp.dim_v(hp, -hp, hp, hp, hp + sh.p(3.5) / vpp.zoom, height_paper=1.20)
        vpp.bar_callout((-hp + ped_cov + 20.0, 0.0), (-hp - sh.p(4.6) / vpp.zoom, 0.0), ped_mk_v5, ped_nt_v5, "left", radius_paper=1.42)
        vpp.title_below_paper(36.5, f"PEDESTAL {int(round(ped_w_mm))}x{int(round(ped_w_mm))} (H={ped_h_lbl}) {ped_dia_v5}ø@{ped_spc_v5}", x_paper_override=255.0)
    else:
        # 1-Span / Box Culvert: Approach Slab R/F Plan & Section + End Cross-Girder / Stepped Curtain Wall R/F
        hw_ap = 0.5 * min(7500.0, ctx.cway_w_mm)
        s_ap = choose_clean_scale((2.0 * hw_ap + 1800.0) / 86.0, min_scale=60.0, max_scale=125.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=200.0, view_scale=s_ap)
        vp1.rect(-1750.0, -hw_ap, 1750.0, hw_ap, layer="APPROACH_SLAB")
        for ux in range(-1550, 1600, 350):
            vp1.line((float(ux), -hw_ap + 60.0), (float(ux), hw_ap - 60.0), layer="REBAR_TOP_DASH" if ux < 0 else "REBAR_MAIN")
        for vy in range(int(-hw_ap + 300), int(hw_ap - 200), 550):
            vp1.line((-1680.0, float(vy)), (1680.0, float(vy)), layer="REBAR_SEC")
        vp1.dim_h(-1750.0, hw_ap, 1750.0, hw_ap, hw_ap + 320.0, height_paper=1.35)
        vp1.bar_range((-1550.0, 0.0), (1550.0, 0.0), (0.0, 0.0), "AP1 T16@150 BOT / AP2 T12@150 TOP", mark=None, offset_dir="up", text_h_paper=1.02)
        vp1.bar_callout((700.0, 0.0), (950.0, hw_ap + 650.0), "AP1", "16ø@150 BOT", "right")
        vp1.title_below_paper(130.0, "3500x300 RCC APPROACH SLAB DOUBLE-MESH R/F PLAN", x_paper_override=152.0)

        vp2 = ViewPort2D(sh, cx_paper=152.0, oy_paper=92.0, view_scale=30.0)
        vp2.rect(-1750.0, -300.0, 1750.0, 0.0, layer="APPROACH_SLAB")
        vp2.pcc_stipple_rect(-1850.0, -400.0, 1850.0, -300.0)
        vp2.poly([(-1695.0, -240.0), (-1695.0, -55.0), (1695.0, -55.0), (1695.0, -240.0)], layer="REBAR_TOP_DASH")
        vp2.poly([(-1695.0, -65.0), (-1695.0, -245.0), (1695.0, -245.0), (1695.0, -65.0)], layer="REBAR_MAIN")
        vp2.dim_v(1750.0, -300.0, 1750.0, 0.0, 1980.0, height_paper=1.35)
        vp2.title_below_paper(36.5, "APPROACH SLAB LONGITUDINAL SECTION", x_paper_override=152.0)

    # ---- RIGHT COLUMN [297 .. 409 mm]: VECTOR IS:2502 BBS + LEGEND + NOTES ----
    rh_sh04 = min(7.4, max(5.2, (283.0 - 72.0 - 14.0) / max(1, len(ctx.bbs_sh04))))
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh04, row_h_p=rh_sh04)
    notes_sh04 = [
        f"ACTIVE TEMPLATES: {pc_cfg.template_name} & {ps_cfg.template_name}.",
        f"CONCRETE GRADE M{ctx.fck_sub}; TMT REINFORCEMENT {ctx.rebar_grade} CONFORMING TO IS:1786.",
        "ANCHOR PIER VERTICALS INWARD 90-DEG INTO CONFINED PIER-CAP JOINT CORE PER IRC:SP:114.",
        f"CONFINE PLASTIC HINGE ZONES WITH {ps_cfg.stirrup_dia_mm}ø SPIRAL/TIES @ {int(ps_cfg.stirrup_spc_end_mm)} C/C.",
    ]
    sh.draw_notes_and_legend_box(297.0, y_after - 3.2, 112.0, notes_sh04, include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH05: ABUTMENT, DIRT-WALL, RETURN-WALL & FOUNDATION R/F + MASTER BBS
# =============================================================================
def build_parametric_sh05_abutment_foundation(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 75.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-RC-203", sheet_no="05 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "ABUTMENT, CORBEL-SAFE DIRT-WALL, RETURN-WALL & FOUNDATION R/F + MASTER BBS",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    ab_cfg = ctx.rebar_cfgs["abutment"]
    fn_cfg = ctx.rebar_cfgs["foundation"]

    # Resolve 1:1 synced active BBS marks & notes directly from `ctx.bbs_sh05`!
    mk_as1, nt_as1 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("S1", "AS1"), sheet_group="SUBSTRUCTURE",
        keywords=("earth", "vert"), exclude_keywords=("return", "dirt", "horz"),
        fallback_mark="AS1", fallback_note=f"T{ab_cfg.main_dia_mm}@{int(ab_cfg.main_spacing_mm)}",
    )
    mk_as2, nt_as2 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("S1B", "AS2"), sheet_group="SUBSTRUCTURE",
        keywords=("front", "river", "other-face"), exclude_keywords=("return", "dirt", "horz"),
        fallback_mark="AS2", fallback_note=f"T{ab_cfg.sec_dia_mm}@{int(ab_cfg.sec_spacing_mm)}",
    )
    mk_dw1, nt_dw1 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("D1", "DW1"), sheet_group="SUBSTRUCTURE",
        keywords=("dirt",), fallback_mark="DW1", fallback_note="T16@150",
    )
    mk_rw1, nt_rw1 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("R5", "R3", "RW1"), sheet_group="SUBSTRUCTURE",
        keywords=("return",), fallback_mark="RW1", fallback_note="T16@150",
    )
    mk_fc1, nt_fc1 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("F1", "F2", "WL5", "FC1"), sheet_group="FOUNDATION",
        keywords=("bot", "mat", "cap"), exclude_keywords=("top", "pile", "spiral", "steining", "curb"),
        fallback_mark="F1", fallback_note=f"T{fn_cfg.main_dia_mm}@{int(fn_cfg.main_spacing_mm)}",
    )
    mk_fc2, nt_fc2 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("F3", "F4", "WL6", "FC2"), sheet_group="FOUNDATION",
        keywords=("top", "uplift", "haunch"), exclude_keywords=("pile", "spiral"),
        fallback_mark="F3", fallback_note=f"T{fn_cfg.sec_dia_mm}@{int(fn_cfg.sec_spacing_mm)}",
    )
    mk_pl1, nt_pl1 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("PP1", "PL1"), sheet_group="FOUNDATION",
        keywords=("pile main", "pile"), exclude_keywords=("spiral", "hoop", "cap"),
        fallback_mark="PP1", fallback_note=f"{fn_cfg.main_count}-T{fn_cfg.main_dia_mm}",
    )
    mk_pl2, nt_pl2 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("PP2", "PL2"), sheet_group="FOUNDATION",
        keywords=("spiral", "helical"), shape_codes=("SH_77_HELICAL_SPIRAL",),
        fallback_mark="PP2", fallback_note=f"T{fn_cfg.stirrup_dia_mm}@{int(fn_cfg.stirrup_spc_end_mm)}",
    )
    mk_wl1, nt_wl1 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("WL1",), sheet_group="FOUNDATION",
        keywords=("outer steining vert", "steining"), exclude_keywords=("hoop", "inner"),
        fallback_mark="WL1", fallback_note="T25 VERT",
    )
    mk_wl3, nt_wl3 = pick_bbs_mark_note(
        ctx.bbs_sh05, ("WL3",), sheet_group="FOUNDATION",
        keywords=("hoop", "spiral"), shape_codes=("SH_77_HELICAL_SPIRAL", "SH_51_CLOSED_STIRRUP_135"),
        fallback_mark="WL3", fallback_note="T16@125",
    )

    # ---- VIEW 1 (Left [14..116] x [34..285] mm): ABUTMENT & ACTUAL ABUTMENT FOUNDATION R/F ELEVATION ----
    brg_stack5 = float(ctx.ped_thk_mm + ctx.brg_thk_mm)
    dw_vis_h = min(2600.0, max(1200.0, ctx.dirt_wall_h_mm if ctx.geometry_3d_synced else (ctx.super_depth_mm + brg_stack5)))
    pile_vis_h = 3500.0 if ctx.abut_found_kind == "pile" else (3400.0 if ctx.abut_found_kind == "well" else 400.0)
    wd_ab5 = float(getattr(ctx, "abut_well_outer_d_mm", 0.0) or ctx.well_outer_d_mm or 6000.0)
    wid_ab5 = float(getattr(ctx, "abut_well_inner_d_mm", 0.0) or ctx.well_inner_d_mm or max(1200.0, wd_ab5 - 2.0 * max(650.0, 0.14 * wd_ab5)))
    w_fnd_ab5 = max(ctx.abut_cap_fnd_w_mm, (wd_ab5 + 600.0) if ctx.abut_found_kind == "well" else 0.0)
    tot_ab_h = dw_vis_h + ctx.abut_cap_h_mm + ctx.abut_stem_h_mm + ctx.abut_cap_fnd_h_mm + pile_vis_h + 900.0
    s_v1 = choose_clean_scale(max((w_fnd_ab5 + 1800.0) / 82.0, tot_ab_h / 195.0), min_scale=50.0, max_scale=175.0)
    vp1 = ViewPort2D(sh, cx_paper=65.0, oy_paper=268.0, view_scale=s_v1)

    hs = 0.5 * ctx.abut_stem_t_mm
    hf = 0.5 * w_fnd_ab5
    # Realistic eccentric toe (front / +u) & heel (backfill / -u) matching SH14!
    avail_th5 = max(0.0, w_fnd_ab5 - ctx.abut_stem_t_mm)
    if ctx.abut_found_kind in ("open", "raft") and avail_th5 > 400.0:
        w_toe_5 = min(max(900.0, float(getattr(ctx, "abut_toe_w_mm", 0.22 * w_fnd_ab5) or 0.22 * w_fnd_ab5)), 0.36 * avail_th5)
        w_heel_5 = avail_th5 - w_toe_5
        u_st_c = -hf + w_heel_5 + hs
    else:
        u_st_c = 0.0
    back_5 = max(hs + ctx.dirt_wall_t_mm, ctx.abut_cap_back_proj_mm)
    front_5 = max(hs + 120.0, ctx.abut_cap_front_proj_mm)
    dw_out5 = u_st_c - back_5
    dw_in5 = dw_out5 + ctx.dirt_wall_t_mm
    u_front5 = u_st_c + front_5
    v_ct = -dw_vis_h
    v_cb = v_ct - ctx.abut_cap_h_mm
    v_ft = v_cb - ctx.abut_stem_h_mm
    v_fb = v_ft - ctx.abut_cap_fnd_h_mm

    ab_t5 = str(getattr(ctx, "abut_type", "wall") or "wall").strip().lower()
    ww_t5 = str(getattr(ctx, "wing_wall_type", "return_parallel") or "return_parallel").strip().lower()
    is_cfort5 = ab_t5 in ("cfort", "counterfort")
    is_spill5 = ab_t5 == "spill"

    vp1.rect(dw_out5, v_ct, dw_in5, ctx.wc_thk_mm, layer="SUBSTRUCTURE")
    vp1.poly([(dw_out5, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm), (dw_out5 - 320.0, -ctx.approach_slab_thk_mm + ctx.wc_thk_mm),
              (dw_out5 - 320.0, -420.0), (dw_out5, -720.0)], layer="SUBSTRUCTURE", closed=True)
    vp1.poly([(u_st_c - hs, v_cb), (dw_out5, v_cb + 0.48 * ctx.abut_cap_h_mm), (dw_out5, v_ct), (u_front5, v_ct),
              (u_front5, v_cb + 0.48 * ctx.abut_cap_h_mm), (u_st_c + hs, v_cb)], layer="SUBSTRUCTURE", closed=True)
    vp1.rect(u_st_c - hs, v_ft, u_st_c + hs, v_cb, layer="SUBSTRUCTURE")
    if is_cfort5:
        # Counterfort Abutment: Triangular Buttress Rib behind Stem + Inclined Back-Face Tension Bars + Shear Ties!
        u_cf_heel = max(-hf + 120.0, min(u_st_c - hs - 900.0, u_st_c - hs - min(2200.0, 0.50 * w_fnd_ab5)))
        vp1.poly([(u_st_c - hs, v_ft), (u_cf_heel, v_ft), (u_st_c - hs, v_cb)], layer="SUBSTRUCTURE", closed=True)
        # Inclined counterfort tension bars (2 layers anchored into heel footing & cap)
        for off_cf in (85.0, 165.0):
            vp1.poly([
                (u_cf_heel + off_cf, v_fb + 120.0),
                (u_cf_heel + off_cf, v_ft + 40.0),
                (u_st_c - hs - 40.0, v_cb - off_cf),
                (u_st_c + hs - 90.0, v_cb - off_cf),
            ], layer="REBAR_MAIN")
        # Horizontal counterfort shear ties connecting rib into stem wall
        n_cf_ties = max(6, int(round(ctx.abut_stem_h_mm / 500.0)))
        for k_ct in range(1, n_cf_ties):
            frac_ct = k_ct / float(n_cf_ties)
            vt_cf = v_ft + frac_ct * (v_cb - v_ft)
            u_slope_cf = u_cf_heel + frac_ct * ((u_st_c - hs) - u_cf_heel)
            vp1.line((u_slope_cf + 75.0, vt_cf), (u_st_c + hs - 75.0, vt_cf), layer="REBAR_STIRRUP")
        vp1.text(0.5 * (u_cf_heel + u_st_c - hs), v_ft + 0.28 * (v_cb - v_ft), "COUNTERFORT RIB", height_paper=0.92, layer="TEXT_NOTE", align="MIDDLE")
    elif is_spill5:
        # Spill-Through Abutment: Framed Column Outline + 1V:1.5H Embankment Spill Slope + Column Closed Ties!
        vp1.line((dw_out5 - 200.0, v_ct - 120.0), (u_st_c + hs + min(1800.0, 1.5 * ctx.abut_stem_h_mm * 0.25), v_ft), layer="EARTH_SLOPE")
        for k_st5 in range(1, 12):
            v_st5 = v_ft + k_st5 * (v_cb - v_ft) / 12.0
            vp1.line((u_st_c - hs + 60.0, v_st5), (u_st_c + hs - 60.0, v_st5), layer="REBAR_STIRRUP")
        vp1.text(u_st_c + hs + sh.p(1.4) / vp1.zoom, v_ft + 0.20 * (v_cb - v_ft), "SPILL-THROUGH COL", height_paper=0.92, layer="TEXT_NOTE", align="MIDDLE_LEFT")

    hk_ab_cap = min(480.0, max(150.0, ctx.abut_cap_fnd_h_mm - 200.0))
    pxs5: list[float] = []
    if ctx.abut_found_kind in ("open", "raft"):
        edge_5 = min(ctx.abut_cap_fnd_h_mm, max(550.0, float(getattr(ctx, "abut_foot_edge_h_mm", 0.5 * ctx.abut_cap_fnd_h_mm) or 0.5 * ctx.abut_cap_fnd_h_mm)))
        pts_ab5 = footing_profile_poly(-hf, hf, v_fb, v_ft, edge_5, u_st_c - hs, u_st_c + hs, footing_profile=ctx.footing_profile)
        vp1.poly(pts_ab5, layer="FOUNDATION", closed=True)
        vp1.pcc_stipple_rect(-hf - 150.0, v_fb - 150.0, hf + 150.0, v_fb)
        hk_b5 = min(hk_ab_cap, max(120.0, (edge_5 if ctx.footing_profile != "flat" else ctx.abut_cap_fnd_h_mm) - 170.0))
        vp1.poly([(-hf + 75.0, v_fb + hk_b5), (-hf + 75.0, v_fb + 75.0), (hf - 75.0, v_fb + 75.0), (hf - 75.0, v_fb + hk_b5)], layer="REBAR_MAIN")
        top_m5 = footing_top_mat_poly(-hf, hf, v_fb, v_ft, edge_5, u_st_c - hs, u_st_c + hs, footing_profile=ctx.footing_profile, cover=75.0)
        vp1.poly(top_m5, layer="REBAR_TOP_DASH")
    elif ctx.abut_found_kind == "pile":
        vp1.rect(-hf, v_fb, hf, v_ft, layer="FOUNDATION")
        rp = 0.5 * ctx.abut_pile_dia_mm
        pxs5 = clamped_pile_xs(
            0.0, ctx.abut_cap_fnd_w_mm, ctx.abut_pile_dia_mm, ctx.abut_pile_n_long,
            pitch_mm=ctx.abut_pile_pitch_long_mm, ovh_mm=float(getattr(ctx, "pile_overhang_mm", 150.0) or 150.0),
        )
        draw_pcc_broken_around_piles(vp1, -hf - 150.0, hf + 150.0, v_fb - 150.0, v_fb, pxs5, rp)
        vp1.poly([(-hf + 75.0, v_fb + hk_ab_cap), (-hf + 75.0, v_fb + 75.0), (hf - 75.0, v_fb + 75.0), (hf - 75.0, v_fb + hk_ab_cap)], layer="REBAR_MAIN")
        vp1.poly([(-hf + 75.0, v_ft - hk_ab_cap), (-hf + 75.0, v_ft - 75.0), (hf - 75.0, v_ft - 75.0), (hf - 75.0, v_ft - hk_ab_cap)], layer="REBAR_TOP_DASH")
        for px in pxs5:
            vp1.rect(px - rp, v_fb - 3500.0, px + rp, v_fb + 75.0, layer="PILE_OUTLINE")
            vp1.break_line_h(px, v_fb - 3500.0, rp)
            for sb in (-rp + 80.0, rp - 80.0):
                hk = -240.0 if sb > 0 else 240.0
                vp1.poly([(px + sb, v_fb - 3400.0), (px + sb, v_ft - 240.0), (px + sb + hk, v_ft - 240.0)], layer="REBAR_MAIN")
            for zs in range(int(v_fb - 3300.0), int(v_fb), 320):
                vp1.line((px - rp + 80.0, float(zs)), (px + rp - 80.0, float(zs)), layer="REBAR_STIRRUP")
        vp1.text(pxs5[-1] + rp + sh.p(1.0) / vp1.zoom, v_fb - 2400.0, f"L={ctx.abut_pile_len_mm/1000.0:.1f}m",
                 height_paper=1.00, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
    elif ctx.abut_found_kind == "well":
        vp1.rect(-hf, v_fb, hf, v_ft, layer="FOUNDATION")
        vp1.poly([(-hf + 75.0, v_fb + hk_ab_cap), (-hf + 75.0, v_fb + 75.0), (hf - 75.0, v_fb + 75.0), (hf - 75.0, v_fb + hk_ab_cap)], layer="REBAR_MAIN")
        vp1.poly([(-hf + 75.0, v_ft - hk_ab_cap), (-hf + 75.0, v_ft - 75.0), (hf - 75.0, v_ft - 75.0), (hf - 75.0, v_ft - hk_ab_cap)], layer="REBAR_TOP_DASH")
        rw_o = 0.5 * wd_ab5
        rw_i = 0.5 * wid_ab5
        curb_h5 = 950.0
        vp1.rect(-rw_o, v_fb - 3400.0, rw_o, v_fb, layer="FOUNDATION")
        vp1.rect(-rw_i, v_fb - 3400.0 + curb_h5, rw_i, v_fb - 300.0, layer="CONC_HIDDEN")
        vp1.line((-rw_o, v_fb - 3400.0), (-rw_i, v_fb - 3400.0 + curb_h5), layer="FOUNDATION")
        vp1.line((rw_o, v_fb - 3400.0), (rw_i, v_fb - 3400.0 + curb_h5), layer="FOUNDATION")
        for sgn_w5 in (-1.0, +1.0):
            vp1.line((sgn_w5 * (rw_o - 80.0), v_fb - 3300.0), (sgn_w5 * (rw_o - 80.0), v_ft - 120.0), layer="REBAR_MAIN")
            vp1.line((sgn_w5 * (rw_i + 80.0), v_fb - 3400.0 + curb_h5 + 80.0), (sgn_w5 * (rw_i + 80.0), v_ft - 120.0), layer="REBAR_SEC")
        for zw5 in range(int(v_fb - 3400.0 + curb_h5 + 220.0), int(v_fb - 120.0), 340):
            vp1.line((-rw_o + 80.0, float(zw5)), (-rw_i - 80.0, float(zw5)), layer="REBAR_STIRRUP")
            vp1.line((rw_i + 80.0, float(zw5)), (rw_o - 80.0, float(zw5)), layer="REBAR_STIRRUP")
        vp1.break_line_h(0.0, v_fb - 1700.0, rw_o)
        w_l_ab5 = float(getattr(ctx, "abut_well_len_mm", 12000.0) or 12000.0)
        vp1.text(rw_o + sh.p(1.0) / vp1.zoom, v_fb - 1200.0, f"L={w_l_ab5/1000.0:.1f}m", height_paper=1.00, layer="LEVEL_TEXT", align="MIDDLE_LEFT")

    vp1.line((u_st_c, v_fb - pile_vis_h - 300.0), (u_st_c, 350.0), layer="CENTERLINE")

    # Earth-face vert, River-face vert, Corbel-Safe Dirt-Wall U-Bar (anchored above chamfer!) & Bracket loop
    as1_u = u_st_c - hs + 75.0
    as2_u = u_st_c + hs - 55.0
    as1_bot_l = max(-hf + 95.0, min(as1_u - 250.0, -hf + 280.0))
    as2_bot_r = min(hf - 95.0, max(as2_u + 250.0, hf - 280.0))
    vp1.poly([(as1_bot_l, v_fb + 85.0), (as1_u, v_fb + 85.0), (as1_u, v_ct - 65.0), (u_st_c + hs - 120.0, v_ct - 65.0)], layer="REBAR_MAIN")
    vp1.poly([(as2_bot_r, v_fb + 85.0), (as2_u, v_fb + 85.0), (as2_u, v_ct - 85.0), (u_st_c - hs + 120.0, v_ct - 85.0)], layer="REBAR_SEC")
    v_dw_anc = v_cb + 0.54 * ctx.abut_cap_h_mm  # Strictly above 45-deg corbel chamfer so zero concrete exit!
    vp1.poly([(dw_in5 + 160.0, v_dw_anc), (dw_out5 + 60.0, v_dw_anc), (dw_out5 + 60.0, 10.0), (dw_in5 - 55.0, 10.0), (dw_in5 - 55.0, v_dw_anc), (u_st_c, v_dw_anc)],
             layer="REBAR_SEC")
    vp1.poly([(dw_in5 - 55.0, -285.0), (dw_out5 - 265.0, -285.0), (dw_out5 - 265.0, -385.0), (dw_in5 - 55.0, -675.0)], layer="REBAR_MAIN")
    # IS:2502 Bar Distribution Range Paths on Abutment Stem Horizontals & Foundation Bottom Mat
    vp1.bar_range((u_st_c, v_ft + 180.0), (u_st_c, v_cb - 180.0), (u_st_c, 0.5 * (v_ft + v_cb)),
                  f"T{ab_cfg.sec_dia_mm}@{int(ab_cfg.sec_spacing_mm)} HORZ", mark=None, offset_dir="right", text_h_paper=0.92)
    vp1.bar_range((-hf + 150.0, v_fb + 170.0), (hf - 150.0, v_fb + 170.0), (0.0, v_fb + 170.0),
                  f"{mk_fc1} {nt_fc1}", mark=None, offset_dir="up", text_h_paper=0.92)

    v_dim_bot5 = (v_fb - pile_vis_h - sh.p(4.4) / vp1.zoom) if ctx.abut_found_kind in ("pile", "well") else (v_fb - 150.0 - sh.p(5.2) / vp1.zoom)
    vp1.dim_h(-hf, v_fb - 150.0, hf, v_fb - 150.0, v_dim_bot5, height_paper=1.28)
    # Left vertical dimension chain (Dirt Wall, Seat Cap, Stem, Footing/Cap) + Synced Bar Callouts!
    u_ld5 = min(-hf, dw_out5 - 320.0) - sh.p(4.4) / vp1.zoom
    vp1.dim_v(dw_out5, v_ct, dw_out5, 0.0, u_ld5, height_paper=1.15)
    vp1.dim_v(dw_out5, v_cb, dw_out5, v_ct, u_ld5, height_paper=1.15)
    vp1.dim_v(u_st_c - hs, v_ft, u_st_c - hs, v_cb, u_ld5, height_paper=1.15)
    vp1.dim_v(-hf, v_fb, -hf, v_ft, u_ld5, height_paper=1.15)
    u_rc5 = max(hf, u_front5) + sh.p(5.2) / vp1.zoom
    vp1.bar_callout((dw_in5 - 55.0, 0.5 * v_ct), (u_rc5, 0.5 * v_ct), mk_dw1, nt_dw1, "right", radius_paper=1.55)
    vp1.bar_callout((as1_u, 0.5 * (v_cb + v_ft)), (min(u_st_c - hs, dw_out5) - sh.p(6.8) / vp1.zoom, 0.5 * (v_cb + v_ft)),
                    mk_as1, nt_as1, "left", radius_paper=1.65)
    vp1.bar_callout((as2_u, 0.45 * (v_cb + v_ft)), (u_rc5, 0.45 * (v_cb + v_ft)), mk_as2, nt_as2, "right", radius_paper=1.55)
    vp1.bar_callout((hf - 75.0, v_fb + 160.0), (u_rc5, v_fb + 160.0), mk_fc1, nt_fc1, "right", radius_paper=1.65)
    if ctx.abut_found_kind == "pile" and pxs5:
        vp1.bar_callout((pxs5[-1] + 0.5 * ctx.abut_pile_dia_mm - 80.0, v_fb - 1600.0), (u_rc5, v_fb - 1600.0),
                        mk_pl1, nt_pl1, "right", radius_paper=1.50)
    elif ctx.abut_found_kind == "well":
        vp1.bar_callout((0.5 * wd_ab5 - 80.0, v_fb - 1900.0), (u_rc5, v_fb - 1900.0),
                        mk_wl1, nt_wl1, "right", radius_paper=1.50)
    bot_ext_5 = 3500.0 if ctx.abut_found_kind == "pile" else (3400.0 if ctx.abut_found_kind == "well" else 600.0)
    y_ab_bot_p = (vp1.oy + (v_fb - bot_ext_5) * vp1.zoom) / sh.S
    vp1.title_below_paper(max(36.5, min(112.0, y_ab_bot_p - 10.5)), "ABUTMENT & FOUNDATION R/F ELEVATION", x_paper_override=65.0)

    # ---- VIEW 2 (Center [120..216] x [112..285] mm): FOUNDATION 2-WAY MAT & PILE/WELL LAYOUT PLAN ----
    nw_ab5 = max(1, int(getattr(ctx, "abut_n_wells", 1) or 1))
    step_wy5 = (
        max(wd_ab5 + 500.0, min(wd_ab5 + 1400.0, (ctx.abut_cap_fnd_l_mm - wd_ab5) / max(1, nw_ab5 - 1)))
        if (ctx.abut_found_kind == "well" and nw_ab5 >= 2)
        else 0.0
    )
    l_fnd_ab5 = max(ctx.abut_cap_fnd_l_mm, ((nw_ab5 - 1) * step_wy5 + wd_ab5 + 600.0) if ctx.abut_found_kind == "well" else 0.0)
    s_v2 = choose_clean_scale(max((w_fnd_ab5 + 1200.0) / 76.0, (l_fnd_ab5 + 1400.0) / 135.0), min_scale=60.0, max_scale=250.0)
    vp2 = ViewPort2D(sh, cx_paper=168.0, oy_paper=205.0, view_scale=s_v2)
    hfw = 0.5 * w_fnd_ab5
    hfl = 0.5 * l_fnd_ab5
    vp2.rect(-hfw, -hfl, hfw, hfl, layer="FOUNDATION")
    if is_spill5:
        rc_sp5 = max(420.0, 0.55 * ctx.abut_stem_t_mm)
        for y_sp5 in (-0.64 * hfl, 0.0, +0.64 * hfl):
            vp2.circle((u_st_c, y_sp5), rc_sp5, layer="SUBSTRUCTURE")
    else:
        vp2.rect(u_st_c - hs, -hfl + 200.0, u_st_c + hs, hfl - 200.0, layer="CONC_HIDDEN")
        if is_cfort5:
            u_cf_p = max(-hfw + 120.0, u_st_c - hs - min(2200.0, 0.50 * w_fnd_ab5))
            for y_cf5 in (-0.60 * hfl, 0.0, +0.60 * hfl):
                vp2.rect(u_cf_p, y_cf5 - 225.0, u_st_c - hs, y_cf5 + 225.0, layer="SUBSTRUCTURE")
    # Honor `ctx.wing_wall_type` (`splayed_30` / `splayed_45` / `straight_90`) in Plan!
    if ww_t5 in ("splayed_30", "splayed_45", "straight_90"):
        ang_w_deg = 30.0 if ww_t5 == "splayed_30" else (45.0 if ww_t5 == "splayed_45" else 90.0)
        ang_w_rad = math.radians(ang_w_deg)
        ww_len_p = min(1350.0, 0.34 * w_fnd_ab5)
        tw_w = max(350.0, ctx.return_wall_t_mm)
        for sgn_y in (-1.0, +1.0):
            u_w0, v_w0 = u_st_c - hs, sgn_y * (hfl - 200.0)
            du_w = -ww_len_p * math.cos(ang_w_rad)
            dv_w = sgn_y * ww_len_p * math.sin(ang_w_rad)
            # Perpendicular normal for wall thickness
            nx_w = sgn_y * math.sin(ang_w_rad) * tw_w
            ny_w = math.cos(ang_w_rad) * tw_w
            vp2.poly([
                (u_w0, v_w0),
                (u_w0 + du_w, v_w0 + dv_w),
                (u_w0 + du_w + nx_w, v_w0 + dv_w - sgn_y * ny_w),
                (u_w0 + nx_w, v_w0 - sgn_y * ny_w),
            ], layer="SUBSTRUCTURE", closed=True)
        y_ww_lbl = max(hfl + sh.p(8.0) / vp2.zoom, hfl + ww_len_p * math.sin(ang_w_rad) + sh.p(2.2) / vp2.zoom)
        vp2.text(0.0, y_ww_lbl, f"WING WALLS: {ww_t5.upper().replace('_', ' ')}", height_paper=0.92, layer="TEXT_NOTE", align="CENTER")
    # Split Top Dashed (y > 0) / Bottom Solid (y < 0) 2-WAY ORTHOGONAL MAT (BOTH X-dir AND Y-dir bars!)
    vp2.line((-hfw - 250.0, 0.0), (hfw + 250.0, 0.0), layer="CENTERLINE")
    for vy in range(250, int(hfl - 150.0), max(350, int(hfl / 5.0))):
        vp2.line((-hfw + 80.0, float(vy)), (hfw - 80.0, float(vy)), layer="REBAR_TOP_DASH")
        vp2.line((-hfw + 80.0, float(-vy)), (hfw - 80.0, float(-vy)), layer="REBAR_MAIN")
    step_ux2 = max(350, int((2.0 * hfw - 300.0) / 5.0))
    for ux2 in range(int(-hfw + 220.0), int(hfw - 150.0), step_ux2):
        vp2.line((float(ux2), 80.0), (float(ux2), hfl - 80.0), layer="REBAR_TOP_DASH")
        vp2.line((float(ux2), -hfl + 80.0), (float(ux2), -80.0), layer="REBAR_SEC")
    # IS:2502 Bar Distribution Range Paths on Foundation Top & Bottom Mats
    vp2.bar_range((-0.55 * hfw, 180.0), (-0.55 * hfw, hfl - 180.0), (-0.55 * hfw, 0.5 * hfl),
                  f"{mk_fc2} {nt_fc2}", mark=None, offset_dir="right", text_h_paper=0.92)
    vp2.bar_range((-0.55 * hfw, -hfl + 180.0), (-0.55 * hfw, -180.0), (-0.55 * hfw, -0.5 * hfl),
                  f"{mk_fc1} {nt_fc1}", mark=None, offset_dir="right", text_h_paper=0.92)
    if ctx.abut_found_kind == "pile":
        rp = 0.5 * ctx.abut_pile_dia_mm
        xs_pl2 = clamped_pile_xs(0.0, ctx.abut_cap_fnd_w_mm, ctx.abut_pile_dia_mm, ctx.abut_pile_n_long, pitch_mm=ctx.abut_pile_pitch_long_mm)
        ys_pl2 = clamped_pile_xs(0.0, ctx.abut_cap_fnd_l_mm, ctx.abut_pile_dia_mm, ctx.abut_pile_n_trans, pitch_mm=ctx.abut_pile_pitch_trans_mm)
        for kx in xs_pl2:
            for yp in ys_pl2:
                vp2.circle((kx, yp), rp, layer="PILE_OUTLINE")
        if len(xs_pl2) >= 2:
            vp2.dim_h(xs_pl2[0], hfl, xs_pl2[1], hfl, hfl + sh.p(4.2) / vp2.zoom, height_paper=1.20)
    elif ctx.abut_found_kind == "well":
        wy_wells = [(-0.5 * (nw_ab5 - 1) + kw) * step_wy5 for kw in range(nw_ab5)] if nw_ab5 >= 2 else [0.0]
        for wy_w in wy_wells:
            vp2.circle((0.0, wy_w), 0.5 * wd_ab5, layer="FOUNDATION")
            vp2.circle((0.0, wy_w), 0.5 * wid_ab5, layer="CONC_HIDDEN")
    vp2.dim_h(-hfw, -hfl, hfw, -hfl, -hfl - sh.p(4.5) / vp2.zoom, height_paper=1.28)
    vp2.dim_v(hfw, -hfl, hfw, hfl, hfw + sh.p(4.5) / vp2.zoom, height_paper=1.22)
    vp2.text(0.54 * hfw, 0.34 * hfl, "TOP MAT (DASH)", height_paper=0.98, layer="REBAR_TOP_DASH", align="MIDDLE")
    vp2.text(0.54 * hfw, -0.34 * hfl, "BOT MAT (SOLID)", height_paper=0.98, layer="REBAR_MAIN", align="MIDDLE")
    vp2_ttl = (
        f"PILE CAP MAT & {ctx.abut_pile_n_long*ctx.abut_pile_n_trans}xø{int(ctx.abut_pile_dia_mm)} PILE PLAN"
        if ctx.abut_found_kind == "pile"
        else (f"{nw_ab5}x WELL CAP & STEINING PLAN" if (ctx.abut_found_kind == "well" and nw_ab5 >= 2)
              else ("WELL CAP & STEINING PLAN" if ctx.abut_found_kind == "well" else "OPEN / RAFT FOOTING 2-WAY MAT PLAN"))
    )
    vp2.title_below_paper(116.0, vp2_ttl, x_paper_override=168.0)

    # ---- VIEW 3 (Center-Bottom [120..216] x [34..108] mm): ABUTMENT & RETURN / SPLAYED WING-WALL CORNER DETAIL ----
    vp3 = ViewPort2D(sh, cx_paper=165.0, oy_paper=94.0, view_scale=40.0)
    if ww_t5 in ("splayed_30", "splayed_45"):
        sp_deg = 30.0 if ww_t5 == "splayed_30" else 45.0
        sp_rad = math.radians(sp_deg)
        L_ww3 = 1450.0
        t_ww3 = 400.0
        # Splayed wing wall leaving left corner (-400, 0) outward at sp_deg toward (-u, -v)
        # Stem runs along +u from x=0..1400, y=0..-900; wing goes from (0, -900) along (-sin(a), -cos(a))
        dx_w = -math.sin(sp_rad) * L_ww3
        dy_w = -math.cos(sp_rad) * L_ww3
        nx_t = -math.cos(sp_rad) * t_ww3
        ny_t = math.sin(sp_rad) * t_ww3
        vp3.poly([
            (1400.0, 0.0), (0.0, 0.0), (-400.0, -450.0),
            (dx_w + nx_t, -900.0 + dy_w + ny_t),
            (dx_w, -900.0 + dy_w),
            (0.0, -900.0), (1400.0, -900.0),
        ], layer="SUBSTRUCTURE", closed=True)
        vp3.break_line_v(1400.0, -450.0, 450.0)
        # Continuous outer & inner bent closing corner bars following splay angle
        vp3.poly([(1300.0, -75.0), (-300.0, -75.0), (dx_w + 0.80 * nx_t, -900.0 + dy_w + 0.80 * ny_t)], layer="REBAR_MAIN")
        vp3.poly([(1300.0, -825.0), (-60.0, -825.0), (dx_w + 0.20 * nx_t, -900.0 + dy_w + 0.20 * ny_t)], layer="REBAR_SEC")
        for ux in range(-180, 1250, 240):
            vp3.circle((float(ux), -105.0), 12.0, layer="REBAR_DOT", solid_fill=True)
        vp3.bar_range((0.0, -450.0), (1250.0, -450.0), (620.0, -450.0), f"{mk_rw1} {nt_rw1}", mark=None, offset_dir="down", text_h_paper=0.92)
        vp3.text(dx_w - 150.0, -900.0 + 0.55 * dy_w, f"SPLAY {int(sp_deg)} DEG", height_paper=0.96, layer="TEXT_NOTE", align="RIGHT")
        vp3.bar_callout((-280.0, -320.0), (-780.0, -240.0), mk_rw1, nt_rw1, "left", radius_paper=1.50)
        vp3.title_below_paper(36.5, f"STEM & SPLAYED {int(sp_deg)} DEG WING-WALL CORNER", x_paper_override=168.0)
    else:
        vp3.poly([(-400.0, 0.0), (1400.0, 0.0), (1400.0, -900.0), (0.0, -900.0), (0.0, -1600.0), (-400.0, -1600.0)],
                 layer="SUBSTRUCTURE", closed=True)
        vp3.break_line_v(1400.0, -450.0, 450.0)
        vp3.break_line_h(-200.0, -1600.0, 200.0)
        vp3.poly([(1300.0, -75.0), (-325.0, -75.0), (-325.0, -1500.0)], layer="REBAR_MAIN")
        vp3.poly([(1300.0, -825.0), (-75.0, -825.0), (-75.0, -1500.0)], layer="REBAR_SEC")
        for ux in range(-260, 1250, 240):
            vp3.circle((float(ux), -105.0), 12.0, layer="REBAR_DOT", solid_fill=True)
        vp3.bar_range((-200.0, -450.0), (1250.0, -450.0), (520.0, -450.0), f"{mk_rw1} {nt_rw1}", mark=None, offset_dir="down", text_h_paper=0.92)
        vp3.bar_callout((-325.0, -500.0), (-680.0, -500.0), mk_rw1, nt_rw1, "left", radius_paper=1.50)
        vp3.title_below_paper(36.5, "STEM & RETURN-WALL CORNER JUNCTION", x_paper_override=168.0)

    # ---- VIEW 4 (Middle-Right Top [220..291] x [188..285] mm): STRICTLY `ctx.abut_found_kind` SECTION! ----
    le_ab_fn5 = ctx.live_rebar_eval.get("abut_foundation") or (ctx.live_rebar_eval.get("foundation") if ctx.n_spans < 2 else None)
    if ctx.abut_found_kind == "pile":
        p_dia_v4 = ctx.abut_pile_dia_mm
        s_v4 = choose_clean_scale((p_dia_v4 + 500.0) / 42.0, min_scale=25.0, max_scale=60.0)
        vp4 = ViewPort2D(sh, cx_paper=255.0, oy_paper=245.0, view_scale=s_v4)
        ro_p = 0.5 * p_dia_v4
        rsp_p = ro_p - max(75.0, fn_cfg.cover_mm)
        rb_p = rsp_p - 22.0
        vp4.circle((0.0, 0.0), ro_p, layer="PILE_OUTLINE")
        live_p5_ok = False
        nb_p = max(10, fn_cfg.main_count)
        if le_ab_fn5 and le_ab_fn5.get("studio_comp") == "pile_cap":
            p_f5 = le_ab_fn5.get("params_mm") or {}
            p_ctrs = p_f5.get("pileCentersMm") or [[0.0, 0.0]]
            pc0 = p_ctrs[0] if p_ctrs else [0.0, 0.0]
            px0, py0 = float(pc0[0]), float(pc0[1])
            pl_len5 = float(p_f5.get("pileLen") or ctx.abut_pile_len_mm or 12000.0)
            sl_p5 = slice_live_rebar_section_into_vp(
                vp4, le_ab_fn5, cut_axis="z", cut_val=-0.22 * pl_len5, u_axis="x", v_axis="y",
                map_uv_fn=lambda ru, rv: (ru - px0, rv - py0),
                filter_pt_fn=lambda pt: ((pt[0] - px0) ** 2 + (pt[1] - py0) ** 2) <= (ro_p + 120.0) ** 2,
                only_subdomains={"pile_shaft"},
                bounds_uv=(-ro_p, ro_p, -ro_p, ro_p),
            )
            live_p5_ok = bool(sl_p5.get("drawn"))
            if sl_p5.get("dots", 0) >= 4:
                nb_p = int(sl_p5["dots"])
        if not live_p5_ok:
            vp4.circle((0.0, 0.0), rsp_p, layer="REBAR_STIRRUP")
            for kb in range(nb_p):
                ang = 2.0 * math.pi * kb / nb_p
                vp4.circle((rb_p * math.cos(ang), rb_p * math.sin(ang)), 0.6 * fn_cfg.main_dia_mm, layer="REBAR_DOT", solid_fill=True)
        vp4.dim_h(-ro_p, -ro_p, ro_p, -ro_p, -ro_p - sh.p(4.2) / vp4.zoom, height_paper=1.28)
        vp4.bar_callout((rb_p * 0.707, rb_p * 0.707), (ro_p + sh.p(4.2) / vp4.zoom, 0.55 * ro_p), mk_pl1, nt_pl1, "right", radius_paper=1.42)
        vp4.bar_callout((-rsp_p * 0.707, rsp_p * 0.707), (-ro_p - sh.p(4.2) / vp4.zoom, 0.55 * ro_p), mk_pl2, nt_pl2, "left", radius_paper=1.42)
        vp4.title_below_paper(204.0, f"ABUT PILE ø{int(p_dia_v4)} CAGE (75mm COV)", x_paper_override=255.0)
    elif ctx.abut_found_kind == "well":
        s_v4 = choose_clean_scale((wd_ab5 + 900.0) / 42.0, min_scale=100.0, max_scale=250.0)
        vp4 = ViewPort2D(sh, cx_paper=255.0, oy_paper=245.0, view_scale=s_v4)
        ro_w = 0.5 * wd_ab5
        ri_w = 0.5 * wid_ab5
        vp4.circle((0.0, 0.0), ro_w, layer="FOUNDATION")
        vp4.circle((0.0, 0.0), ri_w, layer="CONC_OUTLINE")
        vp4.circle((0.0, 0.0), ro_w - 75.0, layer="REBAR_STIRRUP")
        vp4.circle((0.0, 0.0), ri_w + 75.0, layer="REBAR_STIRRUP")
        for kw_d in range(24):
            ang_w = 2.0 * math.pi * kw_d / 24.0
            vp4.rebar_dot(((ro_w - 95.0) * math.cos(ang_w), (ro_w - 95.0) * math.sin(ang_w)), dia_mm=25.0, role_layer="REBAR_MAIN")
        for kw_i in range(16):
            ang_i = 2.0 * math.pi * kw_i / 16.0
            vp4.rebar_dot(((ri_w + 95.0) * math.cos(ang_i), (ri_w + 95.0) * math.sin(ang_i)), dia_mm=20.0, role_layer="REBAR_SEC")
            if kw_i % 2 == 0:
                vp4.line(((ri_w + 75.0) * math.cos(ang_i), (ri_w + 75.0) * math.sin(ang_i)),
                         ((ro_w - 75.0) * math.cos(ang_i), (ro_w - 75.0) * math.sin(ang_i)), layer="REBAR_STIRRUP")
        vp4.dim_h(-ro_w, -ro_w, ro_w, -ro_w, -ro_w - sh.p(4.2) / vp4.zoom, height_paper=1.28)
        vp4.bar_callout(((ro_w - 95.0) * 0.707, (ro_w - 95.0) * 0.707), (ro_w + sh.p(4.0) / vp4.zoom, 0.55 * ro_w), mk_wl1, nt_wl1, "right", radius_paper=1.40)
        vp4.bar_callout((-(ro_w - 75.0) * 0.707, (ro_w - 75.0) * 0.707), (-ro_w - sh.p(4.0) / vp4.zoom, 0.55 * ro_w), mk_wl3, nt_wl3, "left", radius_paper=1.40)
        vp4.title_below_paper(204.0, f"ABUT WELL ø{wd_ab5/1000.0:.1f}m / ø{wid_ab5/1000.0:.1f}m", x_paper_override=255.0)
    else:
        # True-Scale Open / Raft Footing Section honoring `footing_profile` (`flat`/`sloped`/`stepped`) + Top & Bottom Mats!
        B_v4 = ctx.abut_cap_fnd_w_mm
        ft_h = ctx.abut_cap_fnd_h_mm
        hw_v4 = 0.5 * B_v4
        edge_v4 = min(ft_h, max(550.0, float(getattr(ctx, "abut_foot_edge_h_mm", 0.5 * ft_h) or 0.5 * ft_h)))
        s_v4 = choose_clean_scale(max((B_v4 + 1200.0) / 52.0, (ft_h + 1100.0) / 38.0), min_scale=50.0, max_scale=175.0)
        vp4 = ViewPort2D(sh, cx_paper=255.0, oy_paper=255.0, view_scale=s_v4)
        pts_v4 = footing_profile_poly(-hw_v4, hw_v4, -ft_h, 0.0, edge_v4, u_st_c - hs, u_st_c + hs, footing_profile=ctx.footing_profile)
        vp4.poly(pts_v4, layer="FOUNDATION", closed=True)
        vp4.rect(u_st_c - hs, 0.0, u_st_c + hs, 550.0, layer="SUBSTRUCTURE")
        vp4.pcc_stipple_rect(-hw_v4 - 150.0, -ft_h - 150.0, hw_v4 + 150.0, -ft_h)
        hk_v4 = min(450.0, max(120.0, (edge_v4 if ctx.footing_profile != "flat" else ft_h) - 170.0))
        vp4.poly([(-hw_v4 + 75.0, -ft_h + hk_v4), (-hw_v4 + 75.0, -ft_h + 75.0), (hw_v4 - 75.0, -ft_h + 75.0), (hw_v4 - 75.0, -ft_h + hk_v4)], layer="REBAR_MAIN")
        top_v4 = footing_top_mat_poly(-hw_v4, hw_v4, -ft_h, 0.0, edge_v4, u_st_c - hs, u_st_c + hs, footing_profile=ctx.footing_profile, cover=75.0)
        vp4.poly(top_v4, layer="REBAR_TOP_DASH")
        vp4.dim_h(-hw_v4, -ft_h - 150.0, hw_v4, -ft_h - 150.0, -ft_h - sh.p(5.2) / vp4.zoom, height_paper=1.18)
        vp4.dim_v(hw_v4, -ft_h, hw_v4, 0.0, hw_v4 + sh.p(4.0) / vp4.zoom, height_paper=1.18)
        vp4.bar_callout((0.0, -ft_h + 75.0), (-hw_v4 - sh.p(3.6) / vp4.zoom, -ft_h + 160.0), mk_fc1, nt_fc1, "left", radius_paper=1.36)
        vp4.bar_callout((u_st_c, -75.0), (hw_v4 + sh.p(3.6) / vp4.zoom, 240.0), mk_fc2, nt_fc2, "right", radius_paper=1.36)
        vp4.title_below_paper(204.0, f"ABUT {ctx.abut_found_kind.upper()} ({ctx.footing_profile.upper()} {int(B_v4)}x{int(ft_h)})", x_paper_override=255.0)

    # ---- VIEW 5 (Middle-Right Lower [220..291] x [44..186] mm): MASTER BRIDGE STEEL SUMMARY TABLE ----
    st_sum = summarize_context_steel(ctx)
    sum_rows = [
        ["SHEET / GROUP", "TONNAGE (MT)"],
        ["Superstructure + Deck", f"{st_sum['super_mt']:.3f} MT"],
        ["Substructure", f"{st_sum['sub_mt']:.3f} MT"],
        ["Foundation", f"{st_sum['fnd_mt']:.3f} MT"],
        [f"TOTAL ({ctx.rebar_grade})", f"{st_sum['total_mt']:.3f} MT"],
    ]
    y_st_after = _draw_table(sh, 220.0, 184.0, "TOTAL BRIDGE REBAR:-", [44.0, 27.0], sum_rows, row_h_p=5.2, header_first=True)
    dia_rows = [["DIA", "WEIGHT (kg)"]] + [[k, f"{v:,.1f}"] for k, v in sorted(st_sum["by_diameter_kg"].items(), key=lambda x: int(x[0].replace("Ø", "").replace("ø", "")))]
    _draw_table(sh, 220.0, y_st_after - 4.0, "BY DIAMETER (IS:2502):-", [28.0, 43.0], dia_rows[:8], row_h_p=4.6, header_first=True)

    # ---- RIGHT COLUMN [297 .. 409 mm]: VECTOR IS:2502 BBS + LEGEND + MANDATORY SITE NOTES ----
    rh_sh05 = min(6.8, max(5.2, (283.0 - 72.0 - 14.0) / max(1, len(ctx.bbs_sh05))))
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh05, row_h_p=rh_sh05)
    fnd_site_note5 = (
        "SITE NOTE: CHIP PILE HEAD OVER 75mm EMBEDMENT (IS:2911 CL. 6.12.7) & USE +10% CEMENT FOR TREMIE M35 PILE CONCRETE (IRC:78)."
        if ctx.abut_found_kind == "pile"
        else (
            "SITE NOTE: SINK WELL CAISSON TO DESIGN FOUNDING RL, PLUG BOTTOM & VERIFY STEINING PLUMB (IRC:78)."
            if ctx.abut_found_kind == "well"
            else f"SITE NOTE: VERIFY SBC AT FOUNDING RL OVER 150mm M15 PCC BED ({ctx.footing_profile.upper()} FOOTING)."
        )
    )
    notes_sh05 = [
        f"ACTIVE TEMPLATES: {ab_cfg.template_name} & {fn_cfg.template_name}.",
        "CLEAR COVER: 75mm FOR PILES, FOUNDATIONS & EARTH FACES (IRC:112 TBL 14.2); 50mm FOR FRONT/NON-EARTH FACES.",
        fnd_site_note5,
        "STAGGER LAPS (52d) & PROVIDE 600mm GRANULAR FILTER MEDIA + DIA 100 WEEP HOLES BEHIND ABUTMENT STEM.",
    ]
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_after - 3.0), 108.0, notes_sh05, include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# HIGH-LEVEL ORCHESTRATION: SINGLE SHEET PREVIEW/DXF & COMPLETE 5-SHEET ZIP PACK
# =============================================================================
SHEET_BUILDERS = {
    "SH01": build_parametric_sh01_gad1,
    "SH02": build_parametric_sh02_gad2,
    "SH03": build_parametric_sh03_superstructure,
    "SH04": build_parametric_sh04_pier_or_deck,
    "SH05": build_parametric_sh05_abutment_foundation,
    "SH06": build_parametric_sh06_foundation,
    "SH07": build_parametric_sh07_deck_cross_girder,
    "SH08": build_parametric_sh08_misc_master_bbs,
    "SH09": build_parametric_sh09_specialist_super,
    "SH10": build_parametric_sh10_shuttering_dims,
    "SH11": build_parametric_sh11_endblock_bursting,
    "SH12": build_parametric_sh12_cross_girders_jacking,
    "SH13": build_parametric_sh13_bearing_articulation,
    "SH14": build_parametric_sh14_abutment_shuttering,
    "SH15": build_parametric_sh15_returnwall_stoppers_laps,
}


# Sheets that do not belong to a structure type. Every pack used to contain all 15 sheets, so e.g. an RCC solid slab
# pack carried the PSC post-tensioning end-block sheet (SH11, spirals and I-girder sections) and a box culvert carried
# bearing and cross-girder sheets.
#   SH04 pier & cap ............ only when the bridge has piers
#   SH07 deck plan + end cross-girder ... girder decks only (a solid slab has no separate deck or cross girders)
#   SH11 PT end-block .......... PSC only
#   SH12 RCC cross-girder jacking ... RCC T-beam and PSC only (steel bridges use cross-frames, shown on SH09)
#   SH10 girder shuttering ...... girder / steel bridges only (end-block, web taper and pre-camber of girders)
#   SH05/SH06/SH09/SH13/SH14/SH15 not for box culverts: a monolithic box has no abutments, separate foundations,
#                                 bearings or specialist superstructure; its whole geometry is on SH02 and its steel on SH03
_SHEETS_NOT_FOR_FAMILY: dict[str, set[str]] = {
    "rcc_slab": {"SH07", "SH10", "SH11", "SH12"},
    "rcc_tbeam": {"SH11"},
    "psc_igirder": set(),
    "psc_box": set(),
    "steel_composite": {"SH11", "SH12"},
    "box_culvert": {"SH04", "SH05", "SH06", "SH07", "SH09", "SH10", "SH11", "SH12", "SH13", "SH14", "SH15"},
}


def applicable_sheet_ids(ctx: UnifiedBridgeGFCContext) -> list[str]:
    """Sheet ids (catalogue order) that apply to the current bridge type and span arrangement."""
    skip = set(_SHEETS_NOT_FOR_FAMILY.get(str(ctx.family or ""), set()))
    if int(ctx.n_spans or 1) < 2:
        skip.add("SH04")
    return [c["id"] for c in SHEET_CATALOG if c["id"] not in skip]


def _renumber_sheet(sh: FormalCadSheet, idx: int, n_total: int) -> None:
    """Rewrite the title-block 'NN OF 15' text to the position in the type-specific set."""
    old = str(getattr(sh, "sheet_no", "") or "")
    new = f"{idx:02d} OF {n_total:02d}"
    if not old or old == new:
        return
    for e in sh.msp.query("TEXT MTEXT"):
        try:
            if e.dxftype() == "TEXT" and e.dxf.text == old:
                e.dxf.text = new
            elif e.dxftype() == "MTEXT" and e.text == old:
                e.text = new
        except Exception:
            pass
    sh.sheet_no = new


def generate_single_gfc_sheet(
    payload: dict[str, Any] | None,
    sheet_id: str = "SH01",
    out_dir: Path | str | None = None,
    dpi: int = 190,
) -> dict[str, Any]:
    sid = str(sheet_id or "SH01").upper().strip()
    if sid not in SHEET_BUILDERS:
        sid = "SH01"

    ctx = payload if hasattr(payload, "bridge_type") and hasattr(payload, "spans_mm") else extract_unified_gfc_context(payload)
    applicable = applicable_sheet_ids(ctx)
    if sid not in applicable:
        raise ValueError(f"Sheet {sid} does not apply to a {ctx.bridge_type.upper()} bridge with {ctx.n_spans} span(s). Sheets for this bridge: {', '.join(applicable)}.")
    sh = SHEET_BUILDERS[sid](ctx)
    _renumber_sheet(sh, applicable.index(sid) + 1, len(applicable))

    base_dir = Path(out_dir) if out_dir else (Path(__file__).resolve().parent.parent / "generated_gfc_sheets")
    base_dir.mkdir(parents=True, exist_ok=True)

    safe_btype = ctx.bridge_type.upper()
    len_tag = f"{int(round(ctx.total_len_mm / 1000.0))}m"
    stem = f"{sid}_{safe_btype}_{len_tag}"
    dxf_path = base_dir / f"{stem}.dxf"
    pdf_path = base_dir / f"{stem}.pdf"
    png_path = base_dir / f"{stem}.png"

    enforce_cad_dxf_standards(sh.doc)
    audit = sh.save_and_render(dxf_path, pdf_path, png_path, dpi=dpi)
    steel_sum = summarize_context_steel(ctx)
    cat_meta = next((c for c in SHEET_CATALOG if c["id"] == sid), SHEET_CATALOG[0])

    return {
        "ok": True,
        "sheet_id": sid,
        "sheet_code": cat_meta["code"],
        "sheet_short": cat_meta["short"],
        "sheet_title": cat_meta["title"],
        "sheet_scale": sh.S,
        "bridge_type": ctx.bridge_type,
        "family": ctx.family,
        "n_spans": ctx.n_spans,
        "total_len_m": round(ctx.total_len_mm / 1000.0, 2),
        "deck_w_m": round(ctx.deck_w_mm / 1000.0, 2),
        "skew_deg": ctx.skew_deg,
        "midas_verified": ctx.midas_verified,
        "midas_run_id": ctx.midas_run_id,
        "dxf_path": str(dxf_path),
        "pdf_path": str(pdf_path),
        "png_path": str(png_path),
        "png_filename": png_path.name,
        "dxf_filename": dxf_path.name,
        "audit": audit,
        "applicable_sheets": applicable,
        "steel_summary": steel_sum,
        "cad_settings_applied": ctx.cad_settings,
        "active_templates": {
            k: {
                "id": v.template_id,
                "name": v.template_name,
                "main_dia_mm": v.main_dia_mm,
                "main_spacing_mm": v.main_spacing_mm,
                "stirrup_spc_end_mm": v.stirrup_spc_end_mm,
                "stirrup_spc_mid_mm": v.stirrup_spc_mid_mm,
                "live_synced": k in (ctx.live_rebar_eval or {}),
                "custom_marks": list(((ctx.live_rebar_eval or {}).get(k) or {}).get("custom_marks") or []),
            }
            for k, v in ctx.rebar_cfgs.items()
        },
    }


def generate_complete_5sheet_gfc_pack(
    payload: dict[str, Any] | None,
    out_dir: Path | str | None = None,
    dpi: int = 190,
) -> dict[str, Any]:
    """Generate all 5 Formal AutoCAD R2018 `.dxf` + `.pdf` + `.png` sheets + Master IS:2502 BBS `.csv`/`.json` + `.zip`."""
    ctx = payload if hasattr(payload, "bridge_type") and hasattr(payload, "spans_mm") else extract_unified_gfc_context(payload)
    safe_btype = ctx.bridge_type.upper()
    len_tag = f"{int(round(ctx.total_len_mm / 1000.0))}m"

    base_dir = Path(out_dir) if out_dir else (Path(__file__).resolve().parent.parent / "generated_gfc_sheets" / f"Pack_{safe_btype}_{len_tag}")
    base_dir.mkdir(parents=True, exist_ok=True)

    sheets_out: list[dict[str, Any]] = []
    applicable = applicable_sheet_ids(ctx)
    for cat in SHEET_CATALOG:
        sid = cat["id"]
        if sid not in applicable:
            continue
        sh = SHEET_BUILDERS[sid](ctx)
        _renumber_sheet(sh, applicable.index(sid) + 1, len(applicable))
        stem = f"{sid}_{cat['code']}_{safe_btype}_{len_tag}"
        dxf_p = base_dir / f"{stem}.dxf"
        pdf_p = base_dir / f"{stem}.pdf"
        png_p = base_dir / f"{stem}.png"
        enforce_cad_dxf_standards(sh.doc)
        audit = sh.save_and_render(dxf_p, pdf_p, png_p, dpi=dpi)
        sheets_out.append({
            "sheet_id": sid,
            "code": cat["code"],
            "title": cat["title"],
            "scale": sh.S,
            "dxf_path": str(dxf_p),
            "pdf_path": str(pdf_p),
            "png_path": str(png_p),
            "dxf_filename": dxf_p.name,
            "png_filename": png_p.name,
            "audit": audit,
        })

    # Write Master IS:2502 BBS CSV + Context JSON (All Reinforcement Sheets SH03..SH15)
    all_bbs = [
        (s_id, r)
        for s_id, rows_s in (
            ("SH03", ctx.bbs_sh03), ("SH04", ctx.bbs_sh04), ("SH05", ctx.bbs_sh05), ("SH06", ctx.bbs_sh06),
            ("SH07", ctx.bbs_sh07), ("SH08", ctx.bbs_sh08), ("SH11", ctx.bbs_sh11), ("SH12", ctx.bbs_sh12),
            ("SH15", ctx.bbs_sh13),
        )
        if s_id in applicable  # schedules of sheets that are not issued for this type are not listed
        for r in rows_s
        if not (ctx.family == "box_culvert" and ("pedestal" in r.member_location.lower() or "bearing" in r.member_location.lower()))
    ]
    csv_path = base_dir / f"MASTER_IS2502_BBS_{safe_btype}_{len_tag}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as cf:
        wr = csv.writer(cf)
        wr.writerow(["Sheet", "Group", "Bar_Mark", "Location", "Dia_mm", "Spacing_mm", "Members", "Bars_per_Member", "Total_Bars", "Cut_Length_mm", "Unit_Wt_kg_m", "Total_Wt_kg"])
        for s_id, r in all_bbs:
            wr.writerow([s_id, r.sheet_group, r.bar_mark, r.member_location, r.dia_mm, r.spacing_mm or "", r.num_members, r.bars_per_member, r.total_bars, int(r.cut_length_mm), r.unit_wt_kg_m, r.total_wt_kg])

    psci_lsp_extra: dict[str, Any] | None = None
    autolisp_sd_pack: list[dict[str, Any]] = []
    try:
        from app.rebar_autolisp_engine import build_all_bridge_lsp_payloads_from_gfc_ctx, render_component_lsp_bundle
        all_lsp_pls = build_all_bridge_lsp_payloads_from_gfc_ctx(ctx)
        lsp_sub = base_dir / "AutoLISP_21Layer_Shop_Drawings"
        lsp_sub.mkdir(parents=True, exist_ok=True)
        for pl_item in all_lsp_pls:
            is_psci_main = pl_item["component"] == "psci_girder"
            lsp_res = render_component_lsp_bundle(pl_item, theme="dark", include_pdf=is_psci_main)
            f_stem = f"{pl_item['file_stem']}_{len_tag}"
            lsp_f = lsp_sub / f"{f_stem}.lsp"
            sd_dxf_f = lsp_sub / f"{f_stem}_21LAYER.dxf"
            lsp_f.write_text(lsp_res["lsp_text"], encoding="utf-8")
            sd_dxf_f.write_bytes(lsp_res["dxf_bytes"])
            entry_sd: dict[str, Any] = {
                "component": pl_item["component"],
                "label": pl_item["label"],
                "template_used": pl_item["templateName"],
                "lsp_path": str(lsp_f),
                "lsp_filename": lsp_f.name,
                "dxf_path": str(sd_dxf_f),
                "dxf_filename": sd_dxf_f.name,
                "audit": lsp_res["audit"],
            }
            if is_psci_main and lsp_res.get("pdf_bytes"):
                sd_pdf_f = base_dir / f"SH03A_PSC_L_GIRDER_SD_COLOR_{len_tag}.pdf"
                sd_pdf_f.write_bytes(lsp_res["pdf_bytes"])
                entry_sd["pdf_path"] = str(sd_pdf_f)
                entry_sd["pdf_filename"] = sd_pdf_f.name
                psci_lsp_extra = dict(entry_sd)
            autolisp_sd_pack.append(entry_sd)
    except Exception:
        pass

    steel_sum = summarize_context_steel(ctx)
    manifest = {
        "bridge_type": ctx.bridge_type,
        "family": ctx.family,
        "spans_mm": ctx.spans_mm,
        "total_len_mm": ctx.total_len_mm,
        "deck_w_mm": ctx.deck_w_mm,
        "skew_deg": ctx.skew_deg,
        "midas_verified": ctx.midas_verified,
        "midas_run_id": ctx.midas_run_id,
        "applicable_sheets": applicable,
        "steel_summary": steel_sum,
        "psci_autolisp_sd": psci_lsp_extra,
        "autolisp_shop_drawings": autolisp_sd_pack,
        "sheets": sheets_out,
    }
    json_path = base_dir / f"GFC_PACK_MANIFEST_{safe_btype}_{len_tag}.json"
    json_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    zip_path = base_dir / f"Formal_GFC_Drawings_{safe_btype}_{len_tag}_{len(sheets_out)}Sheets_DXF_PDF_BBS.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for s_info in sheets_out:
            zf.write(s_info["dxf_path"], arcname=Path(s_info["dxf_path"]).name)
            zf.write(s_info["pdf_path"], arcname=Path(s_info["pdf_path"]).name)
        for sd_info in autolisp_sd_pack:
            zf.write(sd_info["lsp_path"], arcname=f"AutoLISP_Shop_Drawings/{sd_info['lsp_filename']}")
            zf.write(sd_info["dxf_path"], arcname=f"AutoLISP_Shop_Drawings/{sd_info['dxf_filename']}")
            if sd_info.get("component") == "psci_girder" and ctx.bridge_type == "psci":
                zf.write(sd_info["lsp_path"], arcname=f"SH03A_PSC_L_GIRDER_SD_AUTOLISP_{len_tag}.lsp")
                zf.write(sd_info["dxf_path"], arcname=f"SH03A_PSC_L_GIRDER_SD_21LAYER_{len_tag}.dxf")
            if sd_info.get("pdf_path"):
                zf.write(sd_info["pdf_path"], arcname=sd_info["pdf_filename"])
        zf.write(csv_path, arcname=csv_path.name)
        zf.write(json_path, arcname=json_path.name)

    return {
        "ok": True,
        "bridge_type": ctx.bridge_type,
        "family": ctx.family,
        "zip_path": str(zip_path),
        "zip_filename": zip_path.name,
        "csv_path": str(csv_path),
        "manifest_path": str(json_path),
        "steel_summary": steel_sum,
        "psci_autolisp_sd": psci_lsp_extra,
        "sheets": sheets_out,
    }


generate_complete_gfc_pack = generate_complete_5sheet_gfc_pack
