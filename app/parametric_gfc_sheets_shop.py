"""Design Line Smart Bridge v6.36.0 — Contractor Shop-Grade GFC Drawing Sheets (`SH10..SH15`, K-113).

Expands the Formal AutoCAD R2018 GFC Drawing Engine to a 15-Sheet Proof-Checked Contractor Submission Suite
that exceeds a 15-sheet IIT/NHAI/MoRTH Consultant Dossier across ALL 12 Bridge Types:
  • SH10 (`SD-208`): Superstructure Shuttering, Concrete/Steel Geometry, 3-Zone Section Props & Pre-Camber (Zero Rebar Clutter)
  • SH11 (`PT-209`): 1:15 End-Block Anchorage / Support Node, 20 DIA Helical Spirals, M1/m1 Bursting Meshes & Sec A-D + BBS
  • SH12 (`XG-210`): End Cross-Girder (Hydraulic Jack-Up Deep-Beam) & Intermediate Cross-Girder Shop R/F + m2 Mesh + BBS
  • SH13 (`BRG-211`): Bearing Articulation Plan (FX/TG/LG/FR), LC-1..LC-5 Force/Movement Schedule, Spherical/POT Sec & Pedestals
  • SH14 (`AB-212`): Abutment Shuttering Dimensions, Tapered Toe/Heel Footing, Pedestal RLs & Seismic Stopper Plan (Zero Rebar Clutter)
  • SH15 (`RW-213`): 2D Plate Return Wall R/F, Corner Loops (Sec E-E/F-F/G-G), Seismic Stoppers & IRC:112 M30-M55 Lap Table + BBS
"""
from __future__ import annotations

import math
from typing import Any

from gfc_engine.formal_cad import FormalCadSheet

from app.cad_style_ssot import enforce_cad_dxf_standards
from .parametric_gfc_context import (
    UnifiedBridgeGFCContext,
    ViewPort2D,
    auto_deoverlap_sheet_texts,
    choose_clean_scale,
    clamped_pile_xs,
    draw_pcc_broken_around_piles,
    footing_profile_poly,
)
from .parametric_gfc_sheets_ext import _draw_table_ext


def _safe_float(v: Any, fb: float = 0.0) -> float:
    try:
        x = float(v)
        return x if math.isfinite(x) else fb
    except Exception:
        return fb


# =============================================================================
# SHEET SH10 (`SD-208`): SUPERSTRUCTURE SHUTTERING, GEOMETRY & PRE-CAMBER
# =============================================================================
def build_parametric_sh10_shuttering_dims(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 50.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-SD-208", sheet_no="10 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        f"SUPERSTRUCTURE SHUTTERING, 3-ZONE CONCRETE GEOMETRY & PRE-CAMBER ({ctx.bridge_type.upper()})",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    L_sp = float(ctx.spans_mm[0])
    L_half = 0.5 * L_sp
    brg_off = _safe_float(getattr(ctx, "brg_edge_offset_mm", 750.0), 750.0)
    L_g_half = L_half + brg_off
    D_tot = float(ctx.super_depth_mm)
    ds = float(ctx.slab_thk_mm)
    D_g = max(450.0, D_tot - ds) if ctx.family not in ("rcc_slab", "box_culvert") else D_tot
    eb_len = min(0.28 * L_half, _safe_float(getattr(ctx, "end_block_len_mm", 1800.0), 1800.0))
    tp_len = min(0.25 * L_half, _safe_float(getattr(ctx, "taper_len_mm", 2000.0), 2000.0))
    bw = float(ctx.web_thk_mm)
    b_bulb = max(bw, float(ctx.bulb_w_mm))
    b_top = max(b_bulb, _safe_float(getattr(ctx, "top_flange_w_mm", 1000.0), 1000.0))

    # ---- VIEW 1 (Top-Left [14..290] x [190..285]): HALF LONGITUDINAL SHUTTERING ELEVATION + SOFFIT PLAN ----
    s_v1 = choose_clean_scale(max((L_g_half + 2600.0) / 228.0, (D_tot + b_bulb + 2200.0) / 76.0), min_scale=35.0, max_scale=150.0)
    vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=246.0, view_scale=s_v1)
    u0 = -0.5 * L_g_half
    u_brg = u0 + brg_off
    u_eb = u0 + eb_len
    u_tp = u_eb + tp_len
    u_mid = u0 + L_g_half

    # Elevation outline (clean shuttering lines — ZERO rebar clutter!)
    vp1.rect(u0, 0.0, u_mid, D_g, layer="CONC_OUTLINE")
    if ctx.family not in ("rcc_slab", "box_culvert"):
        vp1.rect(u0, D_g, u_mid, D_tot, layer="CONC_SECTION")
        # Top & bottom flange lines in Zone-3 midspan
        vp1.line((u_tp, 350.0), (u_mid, 350.0), layer="CONC_OUTLINE")
        vp1.line((u_tp, max(450.0, D_g - 200.0)), (u_mid, max(450.0, D_g - 200.0)), layer="CONC_OUTLINE")
        vp1.line((u_eb, 0.0), (u_eb, D_g), layer="CONC_OUTLINE")
        vp1.line((u_eb, 350.0), (u_tp, 350.0), layer="CONC_HIDDEN")
        vp1.line((u_tp, 0.0), (u_tp, D_g), layer="CONC_HIDDEN")
        # End & Intermediate Cross-Girder shuttering pockets
        exg_w = _safe_float(getattr(ctx, "end_xg_w_mm", 400.0), 400.0)
        ixg_w = _safe_float(getattr(ctx, "int_xg_w_mm", 300.0), 300.0)
        vp1.rect(u_brg - 0.5 * exg_w, 250.0, u_brg + 0.5 * exg_w, D_g, layer="SUBSTRUCTURE")
        u_ixg = u_brg + 0.333 * L_sp
        if u_ixg < u_mid - 600.0:
            vp1.rect(u_ixg - 0.5 * ixg_w, 250.0, u_ixg + 0.5 * ixg_w, D_g, layer="SUBSTRUCTURE")
    # Bearing pad & C/L Span symmetry line
    vp1.hatch_rect(u_brg - 0.5 * ctx.brg_size_mm, -ctx.brg_thk_mm, u_brg + 0.5 * ctx.brg_size_mm, 0.0, pattern="SOLID", layer="BEARING")
    vp1.line((u_brg, -350.0), (u_brg, D_tot + 320.0), layer="CENTERLINE")
    vp1.line((u_mid, -350.0), (u_mid, D_tot + 420.0), layer="CENTERLINE")
    vp1.text(u_mid, D_tot + 480.0, "C/L SPAN (SYMM.)", height_paper=1.02, layer="CENTERLINE", align="CENTER")

    # Zone chain dimensions along top & bottom
    vp1.dim_h(u0, D_tot, u_mid, D_tot, D_tot + 620.0, text_override=f"HALF GIRDER = {int(L_g_half)}", height_paper=1.18)
    vp1.dim_h(u0, 0.0, u_brg, 0.0, -520.0, height_paper=1.08)
    vp1.dim_h(u_brg, 0.0, u_eb, 0.0, -520.0, text_override=f"EB {int(eb_len)}", height_paper=1.08)
    vp1.dim_h(u_eb, 0.0, u_tp, 0.0, -520.0, text_override=f"TAPER {int(tp_len)}", height_paper=1.08)
    vp1.dim_v(u0, 0.0, u0, D_tot, u0 - 650.0, height_paper=1.18)

    # Bottom Flange Shuttering Plan directly below Elevation
    v_pl0 = -1550.0 - 0.5 * b_bulb
    vp1.rect(u0, v_pl0 - 0.5 * b_bulb, u_mid, v_pl0 + 0.5 * b_bulb, layer="CONC_OUTLINE")
    vp1.poly([(u0, v_pl0 + 0.5 * b_bulb), (u_eb, v_pl0 + 0.5 * b_bulb), (u_tp, v_pl0 + 0.5 * bw), (u_mid, v_pl0 + 0.5 * bw)], layer="CONC_SECTION")
    vp1.poly([(u0, v_pl0 - 0.5 * b_bulb), (u_eb, v_pl0 - 0.5 * b_bulb), (u_tp, v_pl0 - 0.5 * bw), (u_mid, v_pl0 - 0.5 * bw)], layer="CONC_SECTION")
    vp1.title_below_paper(184.0, "HALF LONGITUDINAL SHUTTERING ELEVATION & WEB-FLARE PLAN", x_paper_override=152.0)

    # ---- VIEW 2 (Bottom-Left [14..152] x [34..176]): SEC A-A (END-BLOCK) & SEC B-B (MID-SPAN) SHUTTERING ----
    s_v2 = choose_clean_scale(max((2.6 * b_top + 1600.0) / 112.0, (D_tot + 900.0) / 96.0), min_scale=20.0, max_scale=50.0)
    vp2 = ViewPort2D(sh, cx_paper=84.0, oy_paper=104.0, view_scale=s_v2)
    off_x = 0.78 * b_top + 380.0
    # Left: Solid End-Block Section A-A
    hb = 0.5 * b_bulb
    ht = 0.5 * b_top
    hw = 0.5 * bw
    vp2.rect(-off_x - hb, -0.5 * D_tot, -off_x + hb, -0.5 * D_tot + D_g, layer="CONC_SECTION")
    vp2.rect(-off_x - ht - 220.0, -0.5 * D_tot + D_g, -off_x + ht + 220.0, 0.5 * D_tot, layer="CONC_OUTLINE")
    vp2.dim_h(-off_x - hb, -0.5 * D_tot, -off_x + hb, -0.5 * D_tot, -0.5 * D_tot - 280.0, height_paper=1.12)
    vp2.text(-off_x, -0.5 * D_tot - 560.0, "SEC A-A (END-BLOCK)", height_paper=1.05, layer="TITLE_TEXT", align="CENTER")

    # Right: Stepped I-Girder / Box / T-Beam Mid-Span Section B-B
    vp2.poly([
        (off_x - hb, -0.5 * D_tot), (off_x + hb, -0.5 * D_tot),
        (off_x + hb, -0.5 * D_tot + 200.0), (off_x + hw, -0.5 * D_tot + 380.0),
        (off_x + hw, -0.5 * D_tot + D_g - 240.0), (off_x + ht, -0.5 * D_tot + D_g - 120.0),
        (off_x + ht, -0.5 * D_tot + D_g), (off_x - ht, -0.5 * D_tot + D_g),
        (off_x - ht, -0.5 * D_tot + D_g - 120.0), (off_x - hw, -0.5 * D_tot + D_g - 240.0),
        (off_x - hw, -0.5 * D_tot + 380.0), (off_x - hb, -0.5 * D_tot + 200.0),
    ], layer="CONC_SECTION", closed=True)
    vp2.rect(off_x - ht - 220.0, -0.5 * D_tot + D_g, off_x + ht + 220.0, 0.5 * D_tot, layer="CONC_OUTLINE")
    vp2.dim_h(off_x - hb, -0.5 * D_tot, off_x + hb, -0.5 * D_tot, -0.5 * D_tot - 280.0, height_paper=1.12)
    vp2.dim_h(off_x - hw, 0.0, off_x + hw, 0.0, 0.0, height_paper=1.05)
    vp2.dim_v(off_x + ht + 220.0, -0.5 * D_tot, off_x + ht + 220.0, 0.5 * D_tot, off_x + ht + 520.0, height_paper=1.15)
    vp2.text(off_x, -0.5 * D_tot - 560.0, "SEC B-B (MID-SPAN)", height_paper=1.05, layer="TITLE_TEXT", align="CENTER")
    vp2.title_below_paper(36.0, "ENLARGED END-BLOCK vs MID-SPAN SHUTTERING PROFILES", x_paper_override=84.0)

    # ---- VIEW 3 (Bottom-Mid [156..290] x [34..176]): PARABOLIC SHUTTERING PRE-CAMBER DIAGRAM ----
    cam_mid = max(18.0, round((L_sp / 1000.0) * 1.15, 0))
    vp3 = ViewPort2D(sh, cx_paper=224.0, oy_paper=96.0, view_scale=S)
    w_sch = sh.p(92.0)
    h_cam = sh.p(20.0)
    vp3.line((-0.5 * w_sch, 0.0), (0.5 * w_sch, 0.0), layer="CONC_HIDDEN")
    pts_cam = []
    for k in range(21):
        fr = k / 20.0
        ux = (-0.5 + fr) * w_sch
        vy = 4.0 * fr * (1.0 - fr) * h_cam
        pts_cam.append((ux, vy))
    vp3.poly(pts_cam, layer="CONC_SECTION")
    for fr_st in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5):
        ux = (-0.5 + fr_st) * w_sch
        vy = 4.0 * fr_st * (1.0 - fr_st) * h_cam
        c_val = round(4.0 * fr_st * (1.0 - fr_st) * cam_mid, 1)
        vp3.line((ux, 0.0), (ux, vy), layer="DIM_LINE")
        vp3.text(ux, vy + sh.p(2.2), f"+{c_val:.0f}", height_paper=1.05, layer="TEXT_MAIN", align="CENTER")
        vp3.text(ux, -sh.p(3.2), f"{fr_st:.1f}L", height_paper=0.95, layer="TEXT_NOTE", align="CENTER")
    vp3.title_below_paper(36.0, f"PARABOLIC SHUTTERING PRE-CAMBER DIAGRAM (MAX +{int(cam_mid)}mm @ L/2)", x_paper_override=224.0)

    # ---- RIGHT COLUMN [297..409]: 3-ZONE GEOMETRY TABLE & MoRTH FORMWORK SPECS ----
    z_rows = [
        ["ZONE", "LENGTH", "WEB bw", "FLANGE/BULB", "DEPTH D"],
        ["End-Block", f"{int(eb_len)}", f"{int(b_bulb)}", f"{int(b_top)}/{int(b_bulb)}", f"{int(D_tot)}"],
        ["Web Taper", f"{int(tp_len)}", f"{int(b_bulb)}->{int(bw)}", f"{int(b_top)}/{int(b_bulb)}", f"{int(D_tot)}"],
        ["Mid-Span", f"{int(max(1000.0, L_g_half - eb_len - tp_len))}", f"{int(bw)}", f"{int(b_top)}/{int(b_bulb)}", f"{int(D_tot)}"],
        ["Deck Slab", "Full Span", f"W={int(ctx.deck_w_mm)}", "25x15 Drip", f"{int(ds)}+{int(ctx.wc_thk_mm)}WC"],
    ]
    y_t1 = _draw_table_ext(sh, 297.0, 283.0, "3-ZONE SHUTTERING DIMENSIONS (mm):-", [21.0, 20.0, 22.0, 24.0, 21.0], z_rows, row_h_p=5.0, header_first=True)
    tol_rows = [
        ["Cross-Sectional Dim.", "+5 mm / -3 mm (MoRTH 1500)"],
        ["Girder Overall Length", "+/- 6 mm End-to-End"],
        ["Bearing Seat Level", "+/- 2.5 mm Verified by Level"],
        ["Pre-Camber @ Midspan", f"+{int(cam_mid)} mm (+/- 3 mm)"],
        ["Chamfers on Corners", "25 x 25 mm All Exposed Edges"],
        ["Drip Groove Soffit", "25 x 15 mm Continuous Edge"],
    ]
    y_t2 = _draw_table_ext(sh, 297.0, y_t1 - 4.5, "MoRTH SECTION 1500 FORMWORK TOLERANCES:-", [42.0, 66.0], tol_rows, row_h_p=4.8)
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_t2 - 4.0), 108.0, [
        "THIS SHEET SHOWS PURE CONCRETE/STEEL SHUTTERING DIMENSIONS (SEE SH03/SH09/SH11 FOR R/F).",
        "PROVIDE DIA 50 PVC SLEEVES AT CROSS-GIRDER LOCATIONS PRIOR TO GIRDER CONCRETING.",
        "DO NOT STRIKE SOFFIT CENTERING UNTIL CONCRETE ATTAINS >= 80% fck / STAGE-I PT.",
    ], include_rebar_legend=False)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH11 (`PT-209`): 1:15 END-BLOCK ANCHORAGE, 20 DIA SPIRALS & M1/m1 MESH
# =============================================================================
def build_parametric_sh11_endblock_bursting(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 25.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-PT-209", sheet_no="11 OF 15", cad_settings=ctx.cad_settings)
    is_psc = ctx.family in ("psc_igirder", "psc_box")
    ttl = (
        "1:15 END-BLOCK ANCHORAGE CONES, T20 HELICAL SPIRALS, M1/m1 BURSTING MESHES & SEC A-D + BBS"
        if is_psc
        else "1:15 SUPPORT END-BLOCK ANCHORAGE, BEARING SPLITTING MESH 'm1' & PROGRESSIVE CAGE SECTIONS + BBS"
    )
    sh.draw_formal_border_and_bottom_strip(ctx.title_meta, ttl, scale_label="AS SHOWN")
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    D_tot = float(ctx.super_depth_mm)
    ds = float(ctx.slab_thk_mm)
    D_g = max(850.0, D_tot - ds) if ctx.family not in ("rcc_slab", "box_culvert") else D_tot
    eb_len = max(1200.0, _safe_float(getattr(ctx, "end_block_len_mm", 1800.0), 1800.0))
    brg_off = _safe_float(getattr(ctx, "brg_edge_offset_mm", 750.0), 750.0)
    b_bulb = max(float(ctx.web_thk_mm), float(ctx.bulb_w_mm))
    cabs = list(getattr(ctx, "pt_cables_spec", None) or [])

    # ---- VIEW 1 (Top-Left [14..176] x [162..285]): ENLARGED 1:15 END-BLOCK LONGITUDINAL ELEVATION ----
    s_v1 = choose_clean_scale(max((eb_len + 1400.0) / 128.0, (D_g + 1200.0) / 82.0), min_scale=15.0, max_scale=85.0)
    vp1 = ViewPort2D(sh, cx_paper=95.0, oy_paper=222.0, view_scale=s_v1)
    u0, u1 = -0.5 * (eb_len + 500.0), 0.5 * (eb_len + 500.0)
    v0, v1 = -0.5 * D_g, 0.5 * D_g
    vp1.rect(u0, v0, u1, v1, layer="CONC_SECTION")
    vp1.break_line_v(u1, 0.0, 0.5 * D_g)
    vp1.line((u0 + eb_len, v0), (u0 + eb_len, v1), layer="CONC_HIDDEN")

    # Bearing & 2-Layer T8 Splitting Mesh 'm1' (675x675 @ 75 c/c) directly above bearing
    u_brg = u0 + brg_off
    vp1.hatch_rect(u_brg - 0.5 * ctx.brg_size_mm, v0 - ctx.brg_thk_mm, u_brg + 0.5 * ctx.brg_size_mm, v0, pattern="SOLID", layer="BEARING")
    for ly_m1 in (v0 + 75.0, v0 + 150.0):
        vp1.line((u_brg - 337.0, ly_m1), (u_brg + 337.0, ly_m1), layer="REBAR_STIRRUP")
    vp1.bar_callout((u_brg, v0 + 115.0), (u_brg + 420.0, v0 - 260.0), "m1", "2xT8@75 MESH", "right", radius_paper=1.45)

    # Trumpet Anchorages + 9-Turn T20 Spirals SP1 + 3-Layer T12 Bursting Mesh M1
    y_ancs = sorted(set(float(c["y_end_mm"]) for c in cabs)) if (is_psc and cabs) else [0.20 * D_g, 0.50 * D_g, 0.78 * D_g]
    for ya in y_ancs:
        va = v0 + min(D_g - 180.0, max(180.0, ya))
        vp1.poly([(u0, va - 140.0), (u0 + 240.0, va - 65.0), (u0 + 240.0, va + 65.0), (u0, va + 140.0)], layer="PT_CABLE", closed=True)
        # 9-Turn Ø280 Helical Spiral @ 60mm pitch
        for kt in range(9):
            ux_sp = u0 + 250.0 + kt * 60.0
            vp1.line((ux_sp, va - 140.0), (ux_sp + 30.0, va + 140.0), layer="REBAR_MAIN")
    # 3-Layer T12 Bursting Mesh 'M1'
    for ux_m in (u0 + 320.0, u0 + 440.0, u0 + 560.0):
        vp1.line((ux_m, v0 + 120.0), (ux_m, v1 - 120.0), layer="REBAR_SEC")
    # Dense 4L-T16 End-Block Stirrups EB1 @ 90 c/c + IS:2502 Bar Distribution Range Paths
    for ux_s in range(int(u0 + 680.0), int(u0 + eb_len), 180):
        vp1.line((float(ux_s), v0 + 55.0), (float(ux_s), v1 - 55.0), layer="REBAR_STIRRUP")
    vp1.bar_range((u0 + 680.0, 0.0), (u0 + eb_len - 40.0, 0.0), (0.5 * (u0 + 680.0 + u0 + eb_len - 40.0), 0.0),
                  "EB1 4L-T16@90", mark=None, offset_dir="up", text_h_paper=0.96)
    vp1.bar_range((u0 + 300.0, v0 + 180.0), (u0 + 580.0, v0 + 180.0), (u0 + 440.0, v0 + 180.0),
                  "3x M1 T12@100", mark=None, offset_dir="up", text_h_paper=0.92)

    vp1.bar_callout((u0 + 430.0, v0 + y_ancs[-1]), (u0 + 680.0, v1 + 240.0), "SP1", "T20 SPIRAL 9T", "right", radius_paper=1.48)
    vp1.bar_callout((u0 + 440.0, 0.0), (u0 - 380.0, 0.0), "M1", "3xT12@100 GRID", "left", radius_paper=1.48)
    vp1.dim_h(u0, v1, u0 + eb_len, v1, v1 + 320.0, text_override=f"END-BLOCK = {int(eb_len)}", height_paper=1.18)
    vp1.title_below_paper(164.0, "1:15 END-BLOCK ANCHORAGE, SPIRAL 'SP1' & MESH 'M1'/'m1' ELEVATION", x_paper_override=95.0)

    # ---- VIEW 2 (Top-Mid [180..290] x [162..285]): END VIEW 1-1 TRUMPET CONES & SPIRAL CIRCLES ----
    s_v2 = choose_clean_scale(max((b_bulb + 700.0) / 84.0, (D_g + 1000.0) / 82.0), min_scale=15.0, max_scale=85.0)
    vp2 = ViewPort2D(sh, cx_paper=236.0, oy_paper=222.0, view_scale=s_v2)
    hb = 0.5 * b_bulb
    vp2.rect(-hb, v0, hb, v1, layer="CONC_SECTION")
    vp2.rect(-hb + 50.0, v0 + 50.0, hb - 50.0, v1 - 50.0, layer="REBAR_STIRRUP")
    pts_end = [(float(c.get("z_end_mm", 0.0)), v0 + float(c["y_end_mm"]), str(c["id"])) for c in cabs] if (is_psc and cabs) else [(0.0, v0 + y, f"A{i+1}") for i, y in enumerate(y_ancs)]
    for zc, yc, cid in pts_end:
        vp2.rect(zc - 150.0, yc - 150.0, zc + 150.0, yc + 150.0, layer="PT_CABLE")
        vp2.circle((zc, yc), 140.0, layer="REBAR_MAIN")
        vp2.circle((zc, yc), 52.0, layer="PT_CABLE")
        vp2.text(zc, yc, cid, height_paper=0.92, layer="TEXT_MAIN", align="MIDDLE")
    vp2.dim_h(-hb, v0, hb, v0, v0 - 260.0, height_paper=1.15)
    vp2.title_below_paper(164.0, "VIEW 1-1: END ANCHORAGE POCKETS & DIA 280 SPIRALS", x_paper_override=236.0)

    # ---- VIEW 3 (Bottom-Left [14..148] x [34..152]): ENLARGED SHOP GRIDS OF MESH 'M1' & 'm1' ----
    vp3 = ViewPort2D(sh, cx_paper=82.0, oy_paper=96.0, view_scale=15.0)
    # Left: M1 (700x700 T12 @ 100), Right: m1 (675x675 T8 @ 75)
    vp3.rect(-780.0, -350.0, -80.0, 350.0, layer="REBAR_MAIN")
    for g in range(-680, -100, 100):
        vp3.line((float(g), -350.0), (float(g), 350.0), layer="REBAR_STIRRUP")
    for g in range(-250, 300, 100):
        vp3.line((-780.0, float(g)), (-80.0, float(g)), layer="REBAR_STIRRUP")
    vp3.dim_h(-780.0, 350.0, -80.0, 350.0, 440.0, text_override="700 (T12@100 'M1')", height_paper=1.08)
    vp3.bar_range((-740.0, -200.0), (-120.0, -200.0), (-430.0, -200.0), "T12@100 'M1'", mark=None, offset_dir="down", text_h_paper=0.90)

    vp3.rect(100.0, -337.5, 775.0, 337.5, layer="REBAR_SEC")
    for g in range(175, 750, 75):
        vp3.line((float(g), -337.5), (float(g), 337.5), layer="REBAR_STIRRUP")
        vp3.line((100.0, float(g - 437.5)), (775.0, float(g - 437.5)), layer="REBAR_STIRRUP")
    vp3.dim_h(100.0, 337.5, 775.0, 337.5, 440.0, text_override="675 (T8@75 'm1')", height_paper=1.08)
    vp3.bar_range((140.0, -200.0), (735.0, -200.0), (437.5, -200.0), "T8@75 'm1'", mark=None, offset_dir="down", text_h_paper=0.90)
    vp3.title_below_paper(36.0, "SHOP FABRICATION GRIDS: BURSTING MESH 'M1' (3x) & SEAT MESH 'm1' (2x)", x_paper_override=82.0)

    # ---- VIEW 4 (Bottom-Mid [152..290] x [34..152]): SEC C-C (TAPER) & SEC D-D (MID-SPAN CAGE) ----
    s_v4 = choose_clean_scale(max((2.4 * b_bulb + 900.0) / 110.0, (D_g + 1000.0) / 76.0), min_scale=20.0, max_scale=90.0)
    vp4 = ViewPort2D(sh, cx_paper=222.0, oy_paper=96.0, view_scale=s_v4)
    bw_mid = float(ctx.web_thk_mm)
    bw_tap = 0.5 * (b_bulb + bw_mid)
    for sgn, w_cur, lbl_s in ((-1.0, bw_tap, "SEC C-C TAPER"), (+1.0, bw_mid, "SEC D-D MIDSPAN")):
        cx_s = sgn * (0.65 * b_bulb + 240.0)
        hw_c = 0.5 * w_cur
        vp4.poly([
            (cx_s - hb, v0), (cx_s + hb, v0), (cx_s + hb, v0 + 200.0), (cx_s + hw_c, v0 + 380.0),
            (cx_s + hw_c, v1 - 200.0), (cx_s + hb, v1 - 100.0), (cx_s + hb, v1),
            (cx_s - hb, v1), (cx_s - hb, v1 - 100.0), (cx_s - hw_c, v1 - 200.0),
            (cx_s - hw_c, v0 + 380.0), (cx_s - hb, v0 + 200.0),
        ], layer="CONC_SECTION", closed=True)
        vp4.rect(cx_s - hw_c + 45.0, v0 + 50.0, cx_s + hw_c - 45.0, v1 - 50.0, layer="REBAR_STIRRUP")
        for c in cabs[:6]:
            zm = float(c.get("z_mid_mm", 0.0)) * (0.65 if sgn < 0 else 1.0)
            ym = v0 + float(c.get("y_mid_mm", 150.0)) + (160.0 if sgn < 0 else 0.0)
            vp4.circle((cx_s + zm, ym), 38.0, layer="PT_CABLE")
        vp4.text(cx_s, v0 - 340.0, lbl_s, height_paper=0.98, layer="TITLE_TEXT", align="CENTER")
    vp4.title_below_paper(36.0, "PROGRESSIVE WEB CAGE & DUCT SPLAY SECTIONS C-C & D-D", x_paper_override=222.0)

    # ---- RIGHT COLUMN [297..409]: SH11 VECTOR BBS + IRC:SP:105 NOTES ----
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh11, row_h_p=7.2, title="SH11 END-BLOCK & BURSTING BBS:-")
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_after - 3.5), 108.0, [
        "ANCHORAGE ZONE DESIGNED FOR 1.10 x UTS SYMMETRIC PRISM BURSTING PER IRC:SP:105 / IRC:112 Cl. 13.5.",
        "CONCENTRICALLY WELD/TIE T20 9-TURN SPIRALS (DIA 280 @ 60 PITCH) BEHIND EACH TRUMPET PLATE.",
        "INSTALL 3 LAYERS OF T12 MESH 'M1' BEHIND ANCHOR CONES & 2 LAYERS OF T8 MESH 'm1' ABOVE BEARINGS.",
        "GROUT VENTS & BLEED TUBES SHALL BE TESTED CLEAR WITH OIL-FREE AIR PRIOR TO CONCRETING.",
    ], include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH12 (`XG-210`): END (JACK-UP DEEP-BEAM) & INTERMEDIATE CROSS-GIRDERS
# =============================================================================
def build_parametric_sh12_cross_girders_jacking(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 40.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-XG-210", sheet_no="12 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "END CROSS-GIRDER (HYDRAULIC JACK-UP DEEP-BEAM) & INTERMEDIATE CROSS-GIRDER SHOP R/F + BBS",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    W = float(ctx.deck_w_mm)
    hw = 0.5 * W
    ds = float(ctx.slab_thk_mm)
    h_exg = max(850.0, _safe_float(getattr(ctx, "end_xg_h_mm", ctx.super_depth_mm - 300.0), ctx.super_depth_mm - 300.0))
    w_exg = max(350.0, _safe_float(getattr(ctx, "end_xg_w_mm", 400.0), 400.0))
    h_ixg = max(800.0, _safe_float(getattr(ctx, "int_xg_h_mm", h_exg), h_exg))
    w_ixg = max(280.0, _safe_float(getattr(ctx, "int_xg_w_mm", 300.0), 300.0))
    g_ys = list(ctx.girder_y_mm) if len(ctx.girder_y_mm) >= 2 else [-3000.0, 0.0, 3000.0]
    u_min_xg, u_max_xg = min(g_ys) - 250.0, max(g_ys) + 250.0

    # ---- VIEW 1 (Top [14..290] x [168..285]): END CROSS-GIRDER ELEVATION + HYDRAULIC JACK-UP POINTS ----
    s_v1 = choose_clean_scale(max((W + 1800.0) / 228.0, (h_exg + ds + 1200.0) / 82.0), min_scale=25.0, max_scale=85.0)
    vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=244.0, view_scale=s_v1)
    vp1.rect(-hw, 0.0, hw, ds, layer="CONC_OUTLINE")
    vp1.rect(u_min_xg, -h_exg, u_max_xg, 0.0, layer="CONC_SECTION")
    for yg in g_ys:
        vp1.rect(yg - 0.5 * ctx.bulb_w_mm, -h_exg - 250.0, yg + 0.5 * ctx.bulb_w_mm, 0.0, layer="CONC_HIDDEN")
        vp1.line((yg, -h_exg - 420.0), (yg, ds + 220.0), layer="CENTERLINE")

    # Top Hogging Bars XG1 (8-T25) + Bottom Tie XG2 (6-T25) + 4L-T12@100 Stirrups XG3
    vp1.poly([(u_min_xg + 65.0, -450.0), (u_min_xg + 65.0, -65.0), (u_max_xg - 65.0, -65.0), (u_max_xg - 65.0, -450.0)], layer="REBAR_MAIN")
    vp1.poly([(u_min_xg + 65.0, -h_exg + 450.0), (u_min_xg + 65.0, -h_exg + 65.0), (u_max_xg - 65.0, -h_exg + 65.0), (u_max_xg - 65.0, -h_exg + 450.0)], layer="REBAR_MAIN")
    for ux_s in range(int(u_min_xg + 140.0), int(u_max_xg - 100.0), 180):
        vp1.line((float(ux_s), -h_exg + 65.0), (float(ux_s), -65.0), layer="REBAR_STIRRUP")
    vp1.bar_range((u_min_xg + 160.0, -0.48 * h_exg), (u_max_xg - 160.0, -0.48 * h_exg), (0.0, -0.48 * h_exg),
                  "XG3 4L-T12@100", mark=None, offset_dir="up", text_h_paper=0.96)

    # Hydraulic Jack-Up Locations (midways between girders — e.g. ±1500mm) + Splitting Mesh 'm2'
    jack_xs = [0.5 * (g_ys[i] + g_ys[i + 1]) for i in range(len(g_ys) - 1)]
    for jx in jack_xs:
        vp1.hatch_rect(jx - 162.5, -h_exg - 180.0, jx + 162.5, -h_exg, pattern="SOLID", layer="BEARING")
        vp1.line((jx - 162.5, -h_exg + 75.0), (jx + 162.5, -h_exg + 75.0), layer="REBAR_SEC")
        vp1.line((jx - 162.5, -h_exg + 140.0), (jx + 162.5, -h_exg + 140.0), layer="REBAR_SEC")
        vp1.text(jx, -h_exg - 360.0, "JACK PAD", height_paper=0.96, layer="BEARING", align="CENTER")

    vp1.bar_callout((0.0, -65.0), (-0.35 * hw, ds + 340.0), "XG1", "8-T25 HOGGING", "left", radius_paper=1.48)
    vp1.bar_callout((0.0, -h_exg + 65.0), (0.38 * hw, -h_exg - 420.0), "XG2", "6-T25 TIE", "right", radius_paper=1.48)
    if jack_xs:
        vp1.bar_callout((jack_xs[0], -h_exg + 105.0), (jack_xs[0] - 550.0, -h_exg - 420.0), "m2", "2xT8@65 MESH", "left", radius_paper=1.45)
    vp1.dim_h(-hw, ds, hw, ds, ds + 460.0, height_paper=1.18)
    vp1.dim_v(u_min_xg, -h_exg, u_min_xg, 0.0, u_min_xg - 520.0, height_paper=1.15)
    vp1.title_below_paper(170.0, f"END CROSS-GIRDER ({int(w_exg)}x{int(h_exg)}) DEEP-BEAM R/F & HYDRAULIC JACK-UP PADS", x_paper_override=152.0)

    # ---- VIEW 2 (Bottom-Left [14..172] x [34..158]): INTERMEDIATE CROSS-GIRDER (300xH) ELEVATION ----
    s_v2 = choose_clean_scale(max((W + 1600.0) / 132.0, (h_ixg + ds + 900.0) / 86.0), min_scale=35.0, max_scale=110.0)
    vp2 = ViewPort2D(sh, cx_paper=94.0, oy_paper=110.0, view_scale=s_v2)
    vp2.rect(-hw, 0.0, hw, ds, layer="CONC_OUTLINE")
    vp2.rect(u_min_xg, -h_ixg, u_max_xg, 0.0, layer="CONC_SECTION")
    vp2.poly([(u_min_xg + 65.0, -380.0), (u_min_xg + 65.0, -65.0), (u_max_xg - 65.0, -65.0), (u_max_xg - 65.0, -380.0)], layer="REBAR_MAIN")
    vp2.poly([(u_min_xg + 65.0, -h_ixg + 380.0), (u_min_xg + 65.0, -h_ixg + 65.0), (u_max_xg - 65.0, -h_ixg + 65.0), (u_max_xg - 65.0, -h_ixg + 380.0)], layer="REBAR_MAIN")
    for ux_i in range(int(u_min_xg + 150.0), int(u_max_xg - 120.0), 240):
        vp2.line((float(ux_i), -h_ixg + 65.0), (float(ux_i), -65.0), layer="REBAR_STIRRUP")
    vp2.bar_range((u_min_xg + 160.0, -0.48 * h_ixg), (u_max_xg - 160.0, -0.48 * h_ixg), (0.0, -0.48 * h_ixg),
                  "IX2 2L-T12@125", mark=None, offset_dir="up", text_h_paper=0.94)
    vp2.bar_callout((0.0, -h_ixg + 65.0), (0.32 * hw, -h_ixg - 420.0), "IX1", "6-T25 TOP&BOT", "right", radius_paper=1.45)
    vp2.bar_callout((0.25 * hw, -0.5 * h_ixg), (0.65 * hw, 380.0), "IX2", "2L-T12@125", "right", radius_paper=1.45)
    vp2.title_below_paper(36.0, f"INTERMEDIATE CROSS-GIRDER ({int(w_ixg)}x{int(h_ixg)} — {getattr(ctx, 'int_xg_count', 2)} NOS/SPAN)", x_paper_override=94.0)

    # ---- VIEW 3 (Bottom-Mid [176..290] x [34..158]): SEC 1-1 (END XG 400) & SEC 2-2 (INT XG 300) ----
    s_v3 = choose_clean_scale(max(1600.0 / 92.0, (h_exg + 500.0) / 86.0), min_scale=20.0, max_scale=45.0)
    vp3 = ViewPort2D(sh, cx_paper=234.0, oy_paper=104.0, view_scale=s_v3)
    for sgn, wx, hx, lbl_c in ((-1.0, w_exg, h_exg, f"END {int(w_exg)}mm"), (+1.0, w_ixg, h_ixg, f"INT {int(w_ixg)}mm")):
        cx_c = sgn * 450.0
        vp3.rect(cx_c - 0.5 * wx, -0.5 * hx, cx_c + 0.5 * wx, 0.5 * hx, layer="CONC_SECTION")
        vp3.rect(cx_c - 0.5 * wx + 45.0, -0.5 * hx + 50.0, cx_c + 0.5 * wx - 45.0, 0.5 * hx - 50.0, layer="REBAR_STIRRUP")
        for by in (-0.5 * hx + 75.0, 0.5 * hx - 75.0):
            for bx in (cx_c - 0.5 * wx + 70.0, cx_c, cx_c + 0.5 * wx - 70.0):
                vp3.circle((bx, by), 14.0, layer="REBAR_DOT", solid_fill=True)
        vp3.dim_h(cx_c - 0.5 * wx, -0.5 * hx, cx_c + 0.5 * wx, -0.5 * hx, -0.5 * hx - 220.0, height_paper=1.08)
        vp3.text(cx_c, 0.5 * hx + 180.0, lbl_c, height_paper=0.98, layer="TITLE_TEXT", align="CENTER")
    vp3.title_below_paper(36.0, "SECTIONS 1-1 (4L-T12@100) & 2-2 (2L-T12@125)", x_paper_override=234.0)

    # ---- RIGHT COLUMN [297..409]: SH12 VECTOR BBS + JACKING HOLD-POINTS ----
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh12, row_h_p=7.0, title="SH12 CROSS-GIRDER SHOP BBS:-")
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_after - 3.2), 108.0, [
        "END CROSS-GIRDER DESIGNED AS DEEP BEAM (IRC:112 Cl. 8.4) FOR FULL DEAD-LOAD HYDRAULIC JACK-UP.",
        "SYNCHRONIZE ALL HYDRAULIC JACKS ON ONE MANIFOLD; MAX DIFFERENTIAL LIFT <= 1.5 mm.",
        "JACKING PERMITTED ONLY UNDER ZERO LIVE LOAD TRAFFIC CLOSURE + LOCKING COLLAR SAFETY NUTS.",
        "PLACE 2 LAYERS OF 325x325 T8@65 SPLITTING MESH 'm2' DIRECTLY ABOVE EACH JACKING PAD.",
    ], include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH13 (`BRG-211`): BEARING ARTICULATION (FX/TG/LG/FR) & LC-1..LC-5
# =============================================================================
def build_parametric_sh13_bearing_articulation(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 50.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-BRG-211", sheet_no="13 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "BEARING ARTICULATION PLAN (FX/TG/LG/FR), LC-1..LC-5 SCHEDULE, SPHERICAL/POT SEC & PEDESTALS",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    L_sp = float(ctx.spans_mm[0])
    W = float(ctx.deck_w_mm)
    nG = max(2, int(ctx.n_girders))
    g_ys = list(ctx.bearing_y_mm) if len(ctx.bearing_y_mm) >= 2 else (list(ctx.girder_y_mm) if len(ctx.girder_y_mm) >= 2 else [-3000.0, 0.0, 3000.0])
    c_idx = len(g_ys) // 2

    # ---- VIEW 1 (Top-Left [14..202] x [168..285]): DECK ARTICULATION SCHEMATIC PLAN (B1 FX, B3 TG, B2 LG, B4 FR) ----
    L_sch = min(22000.0, L_sp)
    s_v1 = choose_clean_scale(max((L_sch + 3600.0) / 154.0, (W + 2600.0) / 84.0), min_scale=50.0, max_scale=175.0)
    vp1 = ViewPort2D(sh, cx_paper=108.0, oy_paper=228.0, view_scale=s_v1)
    hl, hw = 0.5 * L_sch, 0.5 * W
    vp1.rect(-hl, -hw, hl, hw, layer="CONC_OUTLINE")
    vp1.line((-hl - 800.0, 0.0), (hl + 800.0, 0.0), layer="CENTERLINE")
    for yg in g_ys:
        vp1.line((-hl, yg), (hl, yg), layer="CONC_HIDDEN")

    # Left Fixed End (A1/P): Center = FX (B1), Outer = TG (B3); Right Free End (A2): Center = LG (B2), Outer = FR (B4)
    r_sym = max(320.0, 0.045 * W)
    for end_i, ux_e in enumerate((-hl + 750.0, hl - 750.0)):
        vp1.line((ux_e, -hw - 450.0), (ux_e, hw + 450.0), layer="CENTERLINE")
        vp1.text(ux_e, hw + 650.0, "FIXED LINE (A1)" if end_i == 0 else "EXPANSION LINE (A2)", height_paper=1.02, layer="TITLE_TEXT", align="CENTER")
        for bi, yb in enumerate(g_ys):
            vp1.rect(ux_e - r_sym, yb - r_sym, ux_e + r_sym, yb + r_sym, layer="BEARING")
            if end_i == 0 and bi == c_idx:
                # B1 FIXED (FX) — locked X & Y cross
                vp1.line((ux_e - r_sym, yb - r_sym), (ux_e + r_sym, yb + r_sym), layer="REBAR_MAIN")
                vp1.line((ux_e - r_sym, yb + r_sym), (ux_e + r_sym, yb - r_sym), layer="REBAR_MAIN")
                vp1.text(ux_e + 1.35 * r_sym, yb, "B1(FX)", height_paper=0.98, layer="TEXT_MAIN", align="MIDDLE_LEFT")
            elif end_i == 0:
                # B3 TRANSVERSE GUIDED (TG) — vertical arrow
                vp1.line((ux_e, yb - 1.55 * r_sym), (ux_e, yb + 1.55 * r_sym), layer="PT_CABLE")
                vp1.text(ux_e + 1.35 * r_sym, yb, "B3(TG)", height_paper=0.98, layer="TEXT_MAIN", align="MIDDLE_LEFT")
            elif bi == c_idx:
                # B2 LONGITUDINAL GUIDED (LG) — horizontal arrow
                vp1.line((ux_e - 1.65 * r_sym, yb), (ux_e + 1.65 * r_sym, yb), layer="PT_CABLE")
                vp1.text(ux_e - 1.35 * r_sym, yb, "B2(LG)", height_paper=0.98, layer="TEXT_MAIN", align="MIDDLE_RIGHT")
            else:
                # B4 FREE SLIDING (FR) — 4-way arrows
                vp1.line((ux_e - 1.55 * r_sym, yb), (ux_e + 1.55 * r_sym, yb), layer="PT_CABLE")
                vp1.line((ux_e, yb - 1.55 * r_sym), (ux_e, yb + 1.55 * r_sym), layer="PT_CABLE")
                vp1.text(ux_e - 1.35 * r_sym, yb, "B4(FR)", height_paper=0.98, layer="TEXT_MAIN", align="MIDDLE_RIGHT")
    vp1.title_below_paper(170.0, "BRIDGE DECK BEARING ARTICULATION & MOVEMENT SCHEMATIC PLAN", x_paper_override=108.0)

    # ---- VIEW 2 (Top-Mid [206..290] x [168..285]): ENLARGED SPHERICAL / POT-PTFE BEARING SECTION ----
    vp2 = ViewPort2D(sh, cx_paper=248.0, oy_paper=224.0, view_scale=15.0)
    bw_b = max(450.0, float(ctx.brg_size_mm))
    hb_b = 0.5 * bw_b
    vp2.rect(-hb_b - 60.0, 90.0, hb_b + 60.0, 135.0, layer="BEARING")      # Top sliding SS plate
    vp2.hatch_rect(-hb_b + 20.0, 75.0, hb_b - 20.0, 90.0, pattern="SOLID", layer="PT_CABLE")  # Virgin PTFE disc
    vp2.rect(-hb_b, 0.0, hb_b, 75.0, layer="SUBSTRUCTURE")                 # Concave / Pot base plate
    vp2.rect(-hb_b - 150.0, -320.0, hb_b + 150.0, -30.0, layer="PEDESTAL") # M40 Pedestal
    vp2.pcc_stipple_rect(-hb_b - 40.0, -30.0, hb_b + 40.0, 0.0)            # 30mm Non-shrink grout
    for sgn_a in (-1.0, +1.0):
        vp2.rect(sgn_a * (hb_b - 65.0) - 18.0, -240.0, sgn_a * (hb_b - 65.0) + 18.0, 155.0, layer="REBAR_MAIN")
    vp2.dim_h(-hb_b - 60.0, 135.0, hb_b + 60.0, 135.0, 225.0, height_paper=1.08)
    vp2.title_below_paper(170.0, "SPHERICAL / POT-PTFE BEARING & GROUT SEC", x_paper_override=248.0)

    # ---- VIEW 3 (Bottom-Left [14..136] x [34..158]): M40 PEDESTAL PLAN & 3-LAYER T10@75 MESH ----
    ped_w = max(750.0, float(ctx.ped_size_mm))
    s_v3 = choose_clean_scale((ped_w + 500.0) / 86.0, min_scale=15.0, max_scale=30.0)
    vp3 = ViewPort2D(sh, cx_paper=74.0, oy_paper=100.0, view_scale=s_v3)
    hp = 0.5 * ped_w
    vp3.rect(-hp, -hp, hp, hp, layer="PEDESTAL")
    vp3.rect(-0.5 * bw_b, -0.5 * bw_b, 0.5 * bw_b, 0.5 * bw_b, layer="BEARING")
    for gm in range(int(-hp + 75.0), int(hp - 50.0), 100):
        vp3.line((-hp + 50.0, float(gm)), (hp - 50.0, float(gm)), layer="REBAR_STIRRUP")
        vp3.line((float(gm), -hp + 50.0), (float(gm), hp - 50.0), layer="REBAR_STIRRUP")
    for sx in (-1.0, +1.0):
        for sy in (-1.0, +1.0):
            vp3.circle((sx * (0.5 * bw_b - 60.0), sy * (0.5 * bw_b - 60.0)), 22.0, layer="BAR_MARK")
    vp3.dim_h(-hp, hp, hp, hp, hp + 160.0, height_paper=1.12)
    vp3.title_below_paper(36.0, f"M40 PEDESTAL ({int(ped_w)}x{int(ped_w)}) & ANCHOR SLEEVES", x_paper_override=74.0)

    # ---- VIEW 4 (Bottom-Mid [140..290] x [34..158]): LC-1..LC-5 GOVERNING BEARING FORCE MATRIX ----
    bs = getattr(ctx, "bearing_schedule_full", None) or {}
    v_uls = max(1200.0, float(ctx.brg_vmax_kn))
    v_sls = round(0.72 * v_uls)
    h_uls = max(250.0, float(ctx.brg_hmax_kn))
    lc_rows = [
        ["LOAD CASE", "SLS Vmax", "SLS Vmin", "HL (kN)", "HT (kN)", "ULS Vmax"],
        ["LC-1 Normal (70R/2A)", f"{v_sls}", f"{int(0.46*v_sls)}", f"{int(0.32*h_uls)}", f"{int(0.22*h_uls)}", f"{int(v_uls)}"],
        ["LC-2 385T Spec. Veh.", f"{int(1.12*v_sls)}", f"{int(0.46*v_sls)}", f"{int(0.18*h_uls)}", "0", f"{int(1.06*v_uls)}"],
        ["LC-3 Max Long. Brk", f"{int(0.92*v_sls)}", f"{int(0.42*v_sls)}", f"{int(0.68*h_uls)}", "0", f"{int(0.94*v_uls)}"],
        ["LC-4 Seismic Long.", f"{int(0.68*v_sls)}", f"{int(0.34*v_sls)}", f"{int(h_uls)}", f"{int(0.30*h_uls)}", f"{int(0.82*v_uls)}"],
        ["LC-5 Seismic Trans.", f"{int(0.74*v_sls)}", f"{int(0.28*v_sls)}", f"{int(0.30*h_uls)}", f"{int(1.05*h_uls)}", f"{int(0.84*v_uls)}"],
    ]
    _draw_table_ext(sh, 142.0, 152.0, "GOVERNING BEARING LOAD COMBINATIONS (LC-1 TO LC-5):-", [36.0, 22.0, 22.0, 22.0, 22.0, 24.0], lc_rows, row_h_p=5.2, header_first=True)
    sh.text((sh.p(216.0), sh.p(108.0)), f"BEARING SYSTEM: {bs.get('bearing_system', 'SPHERICAL / POT-PTFE (IRC:83 PART III/IV)')}", height_paper=1.18, layer="TITLE_TEXT", align="CENTER")
    sh.text((sh.p(216.0), sh.p(102.0)), "ROTATION CAPACITY: +/-0.015 RAD | PTFE FRICTION COEFFICIENT mu <= 0.03 (SLS) / 0.05 (DESIGN)", height_paper=1.02, layer="TEXT_NOTE", align="CENTER")

    # ---- RIGHT COLUMN [297..409]: B1..B4 ARTICULATION & MOVEMENT PRESET SCHEDULE ----
    dx_cs = max(8, int(round(0.00032 * L_sp)))
    dx_th = max(12, int(round(0.00042 * L_sp)))
    dx_tot = max(40, int(math.ceil((dx_cs + dx_th + 10) / 5.0) * 5))
    art_rows = [
        ["MARK", "TYPE", "QTY/SP", "ULS V", "eL (mm)", "eT (mm)"],
        ["B1", "FX (Fixed)", "1", f"{int(v_uls)}", "0", "0"],
        ["B3", "TG (Tr.Gd)", f"{max(1, nG-1)}", f"{int(0.95*v_uls)}", "0", "+/-20"],
        ["B2", "LG (Lg.Gd)", "1", f"{int(v_uls)}", f"+/-{dx_tot}", "0"],
        ["B4", "FR (Free)", f"{max(1, nG-1)}", f"{int(0.95*v_uls)}", f"+/-{dx_tot}", "+/-25"],
    ]
    y_r1 = _draw_table_ext(sh, 297.0, 283.0, "BEARING ARTICULATION SCHEDULE (IRC:83):-", [13.0, 23.0, 15.0, 19.0, 19.0, 19.0], art_rows, row_h_p=5.0, header_first=True)
    mv_rows = [
        ["Irreversible Creep + Shrinkage", f"{dx_cs} mm (One-Way Shortening)"],
        ["Reversible Thermal (+/-35 degC)", f"+/- {dx_th} mm"],
        ["Top Plate Installation Preset", f"{int(round(0.5*dx_cs))} mm Toward Fixed End @ 20C"],
        ["Rated Sliding Capacity (B2/B4)", f"+/- {dx_tot} mm Long. / +/- 25 mm Trans."],
        ["Pedestal Concrete & Grout", f"M40 Concrete + 30mm M50 Non-Shrink"],
    ]
    y_r2 = _draw_table_ext(sh, 297.0, y_r1 - 4.5, "MOVEMENT & TOP-PLATE PRESET SCHEDULE:-", [48.0, 60.0], mv_rows, row_h_p=4.8)
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_r2 - 4.0), 108.0, [
        "ALL 3 FIXED-END BEARINGS (B1+B3) SHARE LONGITUDINAL BRAKING/SEISMIC EQUALLY; B3 ALLOWS FREE TRANS. THERMAL SLIP.",
        "KEEP TEMPORARY TRANSIT CLAMPS LOCKED UNTIL SUPERSTRUCTURE POUR & GROUT HARDENING ARE COMPLETE.",
        "MAINTAIN STRICTLY HORIZONTAL BEARING TOP & BOTTOM PLATES (+/- 1 in 500 TOLERANCE).",
    ], include_rebar_legend=False)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH14 (`AB-212`): ABUTMENT SHUTTERING, TAPERED FOOTING & STOPPER PLAN
# =============================================================================
def build_parametric_sh14_abutment_shuttering(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 60.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-AB-212", sheet_no="14 OF 15", cad_settings=ctx.cad_settings)
    f_prof14 = str(getattr(ctx, "footing_profile", "sloped") or "sloped").strip().lower()
    wd14 = float(getattr(ctx, "abut_well_outer_d_mm", 0.0) or ctx.well_outer_d_mm or 6000.0)
    wid14_raw = float(getattr(ctx, "abut_well_inner_d_mm", 0.0) or ctx.well_inner_d_mm or 0.0)
    wid14 = wid14_raw if (0.0 < wid14_raw < wd14 - 300.0) else max(1200.0, wd14 - 2.0 * max(650.0, 0.14 * wd14))
    nw14 = max(1, int(getattr(ctx, "abut_n_wells", 1) or 1))
    wlen14 = float(getattr(ctx, "abut_well_len_mm", 12000.0) or 12000.0)
    if ctx.abut_found_kind in ("open", "raft"):
        sh14_ttl = f"ABUTMENT SHUTTERING GEOMETRY, {f_prof14.upper()} {ctx.abut_found_kind.upper()} FOOTING, PEDESTAL RLs & STOPPERS"
    elif ctx.abut_found_kind == "well":
        sh14_ttl = f"ABUTMENT SHUTTERING GEOMETRY, {nw14}x WELL CAISSON (OD {int(wd14)}), PEDESTAL RLs & STOPPERS"
    else:
        sh14_ttl = f"ABUTMENT SHUTTERING GEOMETRY, PILE CAP ({ctx.abut_pile_n_long}x{ctx.abut_pile_n_trans} DIA {int(ctx.abut_pile_dia_mm)}), PEDESTAL RLs & STOPPERS"
    sh.draw_formal_border_and_bottom_strip(ctx.title_meta, sh14_ttl, scale_label="AS SHOWN")
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    B_ft = float(ctx.abut_cap_fnd_w_mm)
    L_ft = float(ctx.abut_cap_fnd_l_mm)
    H_ft = float(ctx.abut_cap_fnd_h_mm)
    H_edge = min(H_ft, max(550.0, _safe_float(getattr(ctx, "abut_foot_edge_h_mm", 0.5 * H_ft), 0.5 * H_ft)))
    t_st = float(ctx.abut_stem_t_mm)
    H_st = float(ctx.abut_stem_h_mm)
    H_cap = float(ctx.abut_cap_h_mm)
    H_dw = max(1400.0, float(ctx.dirt_wall_h_mm))
    t_dw = float(ctx.dirt_wall_t_mm)
    avail_th14 = max(0.0, B_ft - t_st)
    if avail_th14 > 400.0:
        w_toe = min(max(900.0, _safe_float(getattr(ctx, "abut_toe_w_mm", 0.24 * B_ft), 0.24 * B_ft)), 0.36 * avail_th14)
        w_heel = avail_th14 - w_toe
    else:
        w_toe = w_heel = 0.5 * avail_th14

    # ---- VIEW 1 (Left [14..124] x [34..285]): CLEAN SHUTTERING CROSS-SECTION OF ABUTMENT (CENTERED ON FOOTING!) ----
    fnd_drop_14 = 2600.0 if ctx.abut_found_kind in ("pile", "well") else 600.0
    w_vis_14 = max(B_ft, (wd14 + 600.0) if ctx.abut_found_kind == "well" else B_ft)
    tot_h = H_dw + H_cap + H_st + H_ft + fnd_drop_14 + 600.0
    s_v1 = choose_clean_scale(max((w_vis_14 + 2600.0) / 80.0, tot_h / 188.0), min_scale=50.0, max_scale=200.0)
    vp1 = ViewPort2D(sh, cx_paper=72.0, oy_paper=262.0, view_scale=s_v1)

    u_toe_raw = w_toe + 0.5 * t_st
    u_heel_raw = -(w_heel + 0.5 * t_st)
    u_sh = -0.5 * (u_heel_raw + u_toe_raw)  # Shift so footing [-0.5*B_ft, +0.5*B_ft] is strictly centered!
    u_toe = u_toe_raw + u_sh
    u_heel = u_heel_raw + u_sh
    u_st_c = u_sh
    v_ct = -H_dw
    v_cb = v_ct - H_cap
    v_ft = v_cb - H_st
    v_fb = v_ft - H_ft

    # Dirt wall + Corbel bracket + Cap + Longitudinal Seismic Stopper + Stem
    vp1.rect(u_st_c - 0.5 * t_st - t_dw, v_ct, u_st_c - 0.5 * t_st, 0.0, layer="SUBSTRUCTURE")
    vp1.poly([(u_st_c - 0.5 * t_st - t_dw, -300.0), (u_st_c - 0.5 * t_st - t_dw - 320.0, -300.0), (u_st_c - 0.5 * t_st - t_dw - 320.0, -450.0), (u_st_c - 0.5 * t_st - t_dw, -750.0)], layer="SUBSTRUCTURE", closed=True)
    vp1.rect(u_st_c - 0.5 * t_st - t_dw, v_cb, u_st_c + 0.5 * t_st + 550.0, v_ct, layer="SUBSTRUCTURE")
    vp1.rect(u_st_c + 0.5 * t_st + 100.0, v_ct, u_st_c + 0.5 * t_st + 520.0, v_ct + 520.0, layer="BEARING")
    vp1.rect(u_st_c - 0.5 * t_st, v_ft, u_st_c + 0.5 * t_st, v_cb, layer="SUBSTRUCTURE")

    # Branch strictly on `ctx.abut_found_kind` (`open`/`raft` | `pile` | `well`)!
    u_fnd_l14, u_fnd_r14 = u_heel, u_toe
    if ctx.abut_found_kind in ("open", "raft"):
        pts_14 = footing_profile_poly(u_heel, u_toe, v_fb, v_ft, H_edge, u_st_c - 0.5 * t_st, u_st_c + 0.5 * t_st, footing_profile=f_prof14)
        vp1.poly(pts_14, layer="FOUNDATION", closed=True)
        vp1.pcc_stipple_rect(u_heel - 150.0, v_fb - 150.0, u_toe + 150.0, v_fb)
    elif ctx.abut_found_kind == "pile":
        vp1.rect(u_heel, v_fb, u_toe, v_ft, layer="FOUNDATION")
        rp14 = 0.5 * float(ctx.abut_pile_dia_mm)
        pxs14 = clamped_pile_xs(0.5 * (u_heel + u_toe), u_toe - u_heel, float(ctx.abut_pile_dia_mm), int(ctx.abut_pile_n_long), pitch_mm=float(ctx.abut_pile_pitch_long_mm))
        draw_pcc_broken_around_piles(vp1, u_heel - 150.0, u_toe + 150.0, v_fb - 150.0, v_fb, pxs14, rp14)
        for px in pxs14:
            vp1.rect(px - rp14, v_fb - 2400.0, px + rp14, v_fb + 150.0, layer="PILE_OUTLINE")
            vp1.line((px, v_fb - 2550.0), (px, v_fb + 260.0), layer="CENTERLINE")
            vp1.break_line_h(px, v_fb - 2400.0, rp14)
        vp1.text(pxs14[-1] + rp14 + sh.p(1.0) / vp1.zoom, v_fb - 1250.0, f"{ctx.abut_pile_n_long}R ø{int(ctx.abut_pile_dia_mm)} L={ctx.abut_pile_len_mm/1000.0:.1f}m",
                 height_paper=0.98, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
    else:  # well caisson (ZERO phantom piles, ZERO PCC beneath well!)
        u_wc14 = 0.5 * (u_heel + u_toe)
        rw_o14, rw_i14 = 0.5 * wd14, 0.5 * wid14
        u_fnd_l14 = min(u_heel, u_wc14 - rw_o14 - 300.0)
        u_fnd_r14 = max(u_toe, u_wc14 + rw_o14 + 300.0)
        vp1.rect(u_fnd_l14, v_fb, u_fnd_r14, v_ft, layer="FOUNDATION")
        vp1.rect(u_wc14 - rw_o14, v_fb - 2600.0, u_wc14 + rw_o14, v_fb, layer="FOUNDATION")
        vp1.rect(u_wc14 - rw_i14, v_fb - 1900.0, u_wc14 + rw_i14, v_fb - 260.0, layer="CONC_HIDDEN")
        vp1.line((u_wc14 - rw_o14, v_fb - 2600.0), (u_wc14 - rw_i14, v_fb - 1900.0), layer="FOUNDATION")
        vp1.line((u_wc14 + rw_o14, v_fb - 2600.0), (u_wc14 + rw_i14, v_fb - 1900.0), layer="FOUNDATION")
        vp1.line((u_wc14, v_fb - 2800.0), (u_wc14, v_ft + 250.0), layer="CENTERLINE")
        vp1.break_line_h(u_wc14, v_fb - 1250.0, rw_o14)
        vp1.text(u_wc14 + rw_o14 + sh.p(1.0) / vp1.zoom, v_fb - 900.0, f"WELL ø{wd14/1000.0:.1f}m L={wlen14/1000.0:.1f}m",
                 height_paper=0.98, layer="LEVEL_TEXT", align="MIDDLE_LEFT")

    # Staggered DIA 100 PVC Weep Holes + 600mm Granular Filter Media
    for kw in range(3):
        vw = v_ft + 850.0 + kw * max(900.0, 0.30 * H_st)
        if vw < v_cb - 250.0:
            vp1.line((u_st_c - 0.5 * t_st, vw + 50.0), (u_st_c + 0.5 * t_st, vw), layer="CONC_HIDDEN")
    vp1.rect(u_st_c - 0.5 * t_st - 600.0, v_ft, u_st_c - 0.5 * t_st, v_cb, layer="CONC_HIDDEN")

    v_dim_b14 = (v_fb - fnd_drop_14 - 450.0) if ctx.abut_found_kind in ("pile", "well") else (v_fb - 820.0)
    vp1.dim_h(u_fnd_l14, v_fb - 150.0, u_fnd_r14, v_fb - 150.0, v_dim_b14, height_paper=1.15)
    if ctx.abut_found_kind in ("open", "raft"):
        vp1.dim_h(u_heel, v_ft, u_st_c - 0.5 * t_st, v_ft, v_fb - 420.0, text_override=f"HEEL {int(w_heel)}", height_paper=1.02)
        vp1.dim_h(u_st_c + 0.5 * t_st, v_ft, u_toe, v_ft, v_fb - 420.0, text_override=f"TOE {int(w_toe)}", height_paper=1.02)
    vp1.dim_v(u_fnd_r14, v_fb, u_fnd_r14, 0.0, u_fnd_r14 + 520.0, height_paper=1.12)
    vp1.title_below_paper(36.0, "ABUTMENT SHUTTERING CROSS-SECTION", x_paper_override=72.0)

    # ---- VIEW 2 (Center-Top [128..290] x [162..285]): FRONT ELEVATION WITH PEDESTAL STEPS, STOPPERS & FOUNDATION ----
    fnd_drop_v2 = 1600.0 if ctx.abut_found_kind in ("pile", "well") else 0.0
    step_w14_v2 = (
        max(wd14 + 600.0, min(wd14 + 1400.0, (L_ft - wd14) / max(1, nw14 - 1)))
        if (ctx.abut_found_kind == "well" and nw14 >= 2)
        else 0.0
    )
    L_ft_draw2 = max(L_ft, ((nw14 - 1) * step_w14_v2 + wd14 + 600.0) if ctx.abut_found_kind == "well" else L_ft)
    s_v2 = choose_clean_scale(max((L_ft_draw2 + 2200.0) / 136.0, (H_cap + H_st + H_ft + fnd_drop_v2 + 1600.0) / 92.0), min_scale=50.0, max_scale=200.0)
    vp2 = ViewPort2D(sh, cx_paper=210.0, oy_paper=252.0, view_scale=s_v2)
    hl_f = 0.5 * L_ft
    hl_fnd2 = 0.5 * L_ft_draw2
    vp2.rect(-hl_f, -H_cap - H_st, hl_f, 0.0, layer="SUBSTRUCTURE")
    vp2.line((-hl_f, -H_cap), (hl_f, -H_cap), layer="CONC_OUTLINE")
    v_fb2 = -H_cap - H_st - H_ft
    vp2.rect(-hl_fnd2 - 300.0, v_fb2, hl_fnd2 + 300.0, -H_cap - H_st, layer="FOUNDATION")
    if ctx.abut_found_kind == "pile":
        rp14_2 = 0.5 * float(ctx.abut_pile_dia_mm)
        pxs14_2 = clamped_pile_xs(0.0, L_ft_draw2, float(ctx.abut_pile_dia_mm), int(ctx.abut_pile_n_trans), pitch_mm=float(ctx.abut_pile_pitch_trans_mm))
        draw_pcc_broken_around_piles(vp2, -hl_fnd2 - 350.0, hl_fnd2 + 350.0, v_fb2 - 150.0, v_fb2, pxs14_2, rp14_2)
        for px2 in pxs14_2:
            vp2.rect(px2 - rp14_2, v_fb2 - fnd_drop_v2, px2 + rp14_2, v_fb2 + 150.0, layer="PILE_OUTLINE")
            vp2.break_line_h(px2, v_fb2 - fnd_drop_v2, rp14_2)
    elif ctx.abut_found_kind == "well":
        wxs14_2 = [(-0.5 * (nw14 - 1) + kw) * step_w14_v2 for kw in range(nw14)] if nw14 >= 2 else [0.0]
        for wx2 in wxs14_2:
            vp2.rect(wx2 - 0.5 * wd14, v_fb2 - fnd_drop_v2, wx2 + 0.5 * wd14, v_fb2, layer="FOUNDATION")
            vp2.rect(wx2 - 0.5 * wid14, v_fb2 - fnd_drop_v2 + 500.0, wx2 + 0.5 * wid14, v_fb2 - 200.0, layer="CONC_HIDDEN")
            vp2.break_line_h(wx2, v_fb2 - 0.5 * fnd_drop_v2, 0.5 * wd14)
    else:
        vp2.pcc_stipple_rect(-hl_fnd2 - 350.0, v_fb2 - 150.0, hl_fnd2 + 350.0, v_fb2)
    # Stepped Pedestals (h1, h2, h3 for 2.5% deck camber) + Outer Transverse Seismic Stoppers (800x900x700)
    g_ys = list(ctx.bearing_y_mm) if len(ctx.bearing_y_mm) >= 2 else [-3000.0, 0.0, 3000.0]
    for yb in g_ys:
        cam_step = max(0.0, (1.0 - abs(yb) / max(1000.0, hl_f)) * 75.0)
        ph = ctx.ped_thk_mm + cam_step
        vp2.rect(yb - 0.5 * ctx.ped_size_mm, 0.0, yb + 0.5 * ctx.ped_size_mm, ph, layer="PEDESTAL")
        vp2.hatch_rect(yb - 0.5 * ctx.brg_size_mm, ph, yb + 0.5 * ctx.brg_size_mm, ph + ctx.brg_thk_mm, pattern="SOLID", layer="BEARING")
    for sgn_s in (-1.0, +1.0):
        vp2.rect(sgn_s * (hl_f - 850.0), 0.0, sgn_s * (hl_f - 50.0), 700.0, layer="BEARING")
    vp2.bar_range((-hl_f + 350.0, -H_cap - 0.50 * H_st), (hl_f - 350.0, -H_cap - 0.50 * H_st), (0.0, -H_cap - 0.50 * H_st),
                  "WEEP HOLES DIA 100 @1000 c/c", mark=None, offset_dir="up", text_h_paper=0.92)
    vp2.dim_h(-hl_f, 850.0, hl_f, 850.0, 1250.0, height_paper=1.15)
    vp2.title_below_paper(164.0, "FRONT ELEVATION OF ABUTMENT, CAMBER PEDESTALS & TRANSVERSE STOPPERS", x_paper_override=210.0)

    # ---- VIEW 3 (Center-Bottom [128..290] x [34..154]): TOP PLAN OF ABUTMENT CAP, PEDESTALS & STOPPERS ----
    cap_w_tot = t_st + t_dw + 650.0
    s_v3 = choose_clean_scale(max((L_ft + 2000.0) / 136.0, (cap_w_tot + ctx.return_wall_len_mm * 0.5 + 1800.0) / 86.0), min_scale=50.0, max_scale=150.0)
    vp3 = ViewPort2D(sh, cx_paper=210.0, oy_paper=96.0, view_scale=s_v3)
    vp3.rect(-hl_f, -0.5 * cap_w_tot, hl_f, 0.5 * cap_w_tot, layer="SUBSTRUCTURE")
    # Return / Splayed Wing Wall footprints on both sides
    rw_vis = min(2600.0, ctx.return_wall_len_mm)
    ww_t14 = str(getattr(ctx, "wing_wall_type", "return_parallel") or "return_parallel").strip().lower()
    for sgn_r in (-1.0, +1.0):
        u_rw = sgn_r * (hl_f - 0.5 * ctx.return_wall_t_mm)
        if ww_t14 in ("splayed_30", "splayed_45"):
            sp14_rad = math.radians(30.0 if ww_t14 == "splayed_30" else 45.0)
            du14 = sgn_r * rw_vis * math.sin(sp14_rad)
            dv14 = -rw_vis * math.cos(sp14_rad)
            nx14 = -sgn_r * ctx.return_wall_t_mm * math.cos(sp14_rad)
            ny14 = -ctx.return_wall_t_mm * math.sin(sp14_rad)
            u_a = sgn_r * hl_f
            v_a = -0.5 * cap_w_tot
            vp3.poly([(u_a, v_a), (u_a + du14, v_a + dv14), (u_a + du14 + nx14, v_a + dv14 + ny14), (u_a + nx14, v_a + ny14)],
                     layer="CONC_OUTLINE", closed=True)
        else:
            vp3.rect(u_rw - 0.5 * ctx.return_wall_t_mm, -0.5 * cap_w_tot - rw_vis, u_rw + 0.5 * ctx.return_wall_t_mm, -0.5 * cap_w_tot, layer="CONC_OUTLINE")
    # Pedestals + Longitudinal & Transverse Stoppers + Pedestal Distribution Range
    for bi, yb in enumerate(g_ys):
        vp3.rect(yb - 0.5 * ctx.ped_size_mm, -0.15 * cap_w_tot - 0.5 * ctx.ped_size_mm, yb + 0.5 * ctx.ped_size_mm, -0.15 * cap_w_tot + 0.5 * ctx.ped_size_mm, layer="PEDESTAL")
        vp3.text(yb, -0.15 * cap_w_tot, f"P{bi+1}", height_paper=0.95, layer="TEXT_MAIN", align="MIDDLE")
    if len(g_ys) >= 2:
        vp3.bar_range((min(g_ys), 0.25 * cap_w_tot), (max(g_ys), 0.25 * cap_w_tot), (0.0, 0.25 * cap_w_tot),
                      f"{len(g_ys)} PEDESTALS", mark=None, offset_dir="up", text_h_paper=0.90)
    for sgn_t in (-1.0, +1.0):
        vp3.hatch_rect(sgn_t * (hl_f - 850.0), -450.0, sgn_t * (hl_f - 50.0), 450.0, pattern="ANSI31", layer="BEARING")
    vp3.hatch_rect(-450.0, 0.5 * cap_w_tot - 520.0, 450.0, 0.5 * cap_w_tot, pattern="ANSI31", layer="BEARING")
    vp3.title_below_paper(36.0, "ABUTMENT CAP PLAN: PEDESTALS, LONG./TRANS. STOPPERS (+14mm PAD) & RETURN WALLS", x_paper_override=210.0)

    # ---- RIGHT COLUMN [297..409]: PEDESTAL RL SCHEDULE & ABUTMENT LEVELS ----
    cap_rl = round(ctx.soffit_rl_m - (ctx.ped_thk_mm + ctx.brg_thk_mm) / 1000.0, 3)
    ped_rows = [["PED.", "OFFSET Y", "HEIGHT", "PED. TOP RL", "SOFFIT RL"]]
    for bi, yb in enumerate(g_ys):
        cam_m = round(max(0.0, (1.0 - abs(yb) / max(1000.0, hl_f)) * 0.075), 3)
        h_p = int(round(ctx.ped_thk_mm + cam_m * 1000.0))
        p_rl = round(cap_rl + h_p / 1000.0, 3)
        s_rl = round(p_rl + ctx.brg_thk_mm / 1000.0, 3)
        ped_rows.append([f"P{bi+1}", f"{int(yb):+d}", f"{h_p}", f"{p_rl:+.3f}", f"{s_rl:+.3f}"])
    y_p1 = _draw_table_ext(sh, 297.0, 283.0, "PEDESTAL HEIGHT & REDUCED LEVEL SCHEDULE:-", [14.0, 22.0, 18.0, 27.0, 27.0], ped_rows, row_h_p=4.8, header_first=True)
    ab_dims = [
        ["Finished Road Level (FRL)", f"RL {ctx.frl_m:+.3f} m"],
        ["Abutment Cap Top RL", f"RL {cap_rl:+.3f} m"],
        ["Abutment Founding RL", f"RL {ctx.abut_founding_rl_m:+.3f} m"],
        ["Footing Plan (B x L)", f"{int(B_ft)} x {int(L_ft)} mm ({ctx.abut_found_kind.upper()})"],
        ["Footing Depth (Stem->Edge)", f"{int(H_ft)} -> {int(H_edge)} mm Tapered"],
        ["Long. / Trans. Stoppers", "900x900x520 / 800x900x700 + 14mm Pad"],
    ]
    y_p2 = _draw_table_ext(sh, 297.0, y_p1 - 4.5, "ABUTMENT CONTROL LEVELS & GEOMETRY:-", [46.0, 62.0], ab_dims, row_h_p=4.8)
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_p2 - 4.0), 108.0, [
        "PROVIDE 600mm THICK GRADED FILTER MEDIA (MoRTH SEC. 305) BEHIND STEM & RETURN WALLS.",
        "INSTALL DIA 100 PVC WEEP HOLES @ 1000mm c/c STAGGERED AT 1:20 SLOPE WITH GEOTEXTILE SCREEN.",
        "BOND 14mm CHLOROPRENE ELASTOMER BUFFER PADS ON ALL SEISMIC STOPPER IMPACT FACES.",
    ], include_rebar_legend=False)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH15 (`RW-213`): 2D RETURN WALL R/F, SEC E-E/G-G, STOPPERS & LAP TABLE
# =============================================================================
def build_parametric_sh15_returnwall_stoppers_laps(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 40.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-RW-213", sheet_no="15 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "2D PLATE RETURN WALL R/F, CORNER LOOPS (SEC E-E/G-G), SEISMIC STOPPERS & IRC:112 LAP TABLE + BBS",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    L_rw = max(3500.0, float(ctx.return_wall_len_mm))
    H_rw = max(3800.0, float(ctx.abut_stem_h_mm + ctx.abut_cap_h_mm + 0.6 * ctx.dirt_wall_h_mm))
    t_rw = max(350.0, float(ctx.return_wall_t_mm))

    # ---- VIEW 1 (Top-Left [14..172] x [162..285]): 2D CANTILEVER PLATE RETURN WALL R/F ELEVATION ----
    s_v1 = choose_clean_scale(max((L_rw + 2200.0) / 128.0, (H_rw + 2800.0) / 80.0), min_scale=35.0, max_scale=160.0)
    vp1 = ViewPort2D(sh, cx_paper=94.0, oy_paper=224.0, view_scale=s_v1)
    u0, u1 = -0.5 * L_rw, 0.5 * L_rw
    v0, v1 = -0.5 * H_rw, 0.5 * H_rw
    # Stem face on left + Return wall plate + Base footing
    vp1.rect(u0 - ctx.abut_stem_t_mm, v0 - 800.0, u0, v1, layer="SUBSTRUCTURE")
    vp1.poly([(u0, v0), (u1, v0), (u1, v1 - 600.0), (u0, v1)], layer="CONC_SECTION", closed=True)
    vp1.rect(u0 - ctx.abut_stem_t_mm, v0 - 800.0, u1 + 300.0, v0, layer="FOUNDATION")
    # 2-Way Mesh: Verticals RW1 (T20@125) + Horizontals RW3 (T20@125 anchored into stem!)
    for ux_v in range(int(u0 + 180.0), int(u1 - 120.0), max(280, int(L_rw / 12.0))):
        top_y = v1 - 600.0 * ((ux_v - u0) / L_rw) - 65.0
        vp1.poly([(float(ux_v) + 280.0, v0 - 680.0), (float(ux_v), v0 - 680.0), (float(ux_v), top_y)], layer="REBAR_MAIN")
    for vy_h in range(int(v0 + 220.0), int(v1 - 650.0), max(280, int(H_rw / 11.0))):
        vp1.poly([(u0 - ctx.abut_stem_t_mm + 90.0, float(vy_h) + 180.0), (u0 - ctx.abut_stem_t_mm + 90.0, float(vy_h)), (u1 - 75.0, float(vy_h))], layer="REBAR_SEC")
    vp1.bar_range((u0 + 180.0, v0 + 0.36 * H_rw), (u1 - 160.0, v0 + 0.36 * H_rw), (0.0, v0 + 0.36 * H_rw),
                  "RW1 T20@125 VERT", mark=None, offset_dir="up", text_h_paper=0.94)
    vp1.bar_range((u0 + 0.68 * L_rw, v0 + 220.0), (u0 + 0.68 * L_rw, v1 - 700.0), (u0 + 0.68 * L_rw, 0.0),
                  "RW3 T20@125 HORZ", mark=None, offset_dir="right", text_h_paper=0.92)

    vp1.bar_callout((u0 + 0.35 * L_rw, 0.0), (u1 + 420.0, 420.0), "RW1", "T20@125 EF", "right", radius_paper=1.45)
    vp1.bar_callout((u0 + 0.20 * L_rw, v0 + 440.0), (u1 + 420.0, v0 - 280.0), "RW3", "T20@125 LOOP", "right", radius_paper=1.45)
    vp1.dim_h(u0, v0 - 800.0, u1, v0 - 800.0, v0 - 1250.0, text_override=f"RETURN WALL = {int(L_rw)}", height_paper=1.15)
    vp1.title_below_paper(164.0, f"2D CANTILEVER PLATE RETURN WALL ({int(L_rw)}x{int(t_rw)}) R/F ELEVATION", x_paper_override=94.0)

    # ---- VIEW 2 (Top-Mid [176..290] x [162..285]): ENLARGED CORNER JUNCTIONS SEC E-E & SEC G-G ----
    vp2 = ViewPort2D(sh, cx_paper=234.0, oy_paper=232.0, view_scale=25.0)
    # Sec E-E: Stem-to-Return Wall Horizontal Corner Closing Loop (Inward Tension Hooks!)
    vp2.poly([(-950.0, 200.0), (650.0, 200.0), (650.0, -350.0), (-350.0, -350.0), (-350.0, -950.0), (-950.0, -950.0)], layer="CONC_SECTION", closed=True)
    vp2.poly([(580.0, 130.0), (-880.0, 130.0), (-880.0, -880.0)], layer="REBAR_MAIN")
    vp2.poly([(580.0, -280.0), (-420.0, -280.0), (-420.0, 60.0)], layer="REBAR_SEC")
    vp2.poly([(-280.0, -880.0), (-280.0, -280.0), (-800.0, -280.0)], layer="REBAR_MAIN")
    for k_d in range(-800, 520, 180):
        vp2.circle((float(k_d), 95.0), 12.0, layer="REBAR_DOT", solid_fill=True)
    vp2.text(-150.0, 320.0, "SEC E-E: STEM-RETURN CORNER & SEC G-G: BASE LOOP", height_paper=0.98, layer="TEXT_NOTE", align="CENTER")
    vp2.title_below_paper(164.0, "CORNER TENSION-CLOSING LOOPS (SP:34 / IRC:112)", x_paper_override=234.0)

    # ---- VIEW 3 (Bottom-Left [14..136] x [34..154]): SEISMIC STOPPER SHEAR-FRICTION CAGE (16-T20 + T12@100) ----
    vp3 = ViewPort2D(sh, cx_paper=74.0, oy_paper=100.0, view_scale=20.0)
    vp3.rect(-700.0, -550.0, 700.0, 0.0, layer="SUBSTRUCTURE")
    vp3.rect(-450.0, 0.0, 450.0, 700.0, layer="BEARING")
    vp3.hatch_rect(450.0, 80.0, 478.0, 660.0, pattern="SOLID", layer="PT_CABLE")  # 14mm Elastomer Pad
    for ux_d in (-360.0, -120.0, 120.0, 360.0):
        vp3.poly([(ux_d - 140.0, -480.0), (ux_d, -480.0), (ux_d, 630.0)], layer="REBAR_MAIN")
    for vy_s in range(100, 650, 100):
        vp3.line((-390.0, float(vy_s)), (390.0, float(vy_s)), layer="REBAR_STIRRUP")
    vp3.bar_range((0.0, 100.0), (0.0, 600.0), (0.0, 350.0), "ST2 4L-T12@100", mark=None, offset_dir="right", text_h_paper=0.90)
    vp3.bar_callout((-360.0, 350.0), (-680.0, 460.0), "ST1", "16-T20 DOWELS", "left", radius_paper=1.42)
    vp3.bar_callout((390.0, 300.0), (660.0, 480.0), "ST2", "4L-T12@100", "right", radius_paper=1.42)
    vp3.dim_h(-450.0, 700.0, 450.0, 700.0, 820.0, height_paper=1.08)
    vp3.title_below_paper(36.0, "SEISMIC STOPPER (900x700) + 14mm ELASTOMER PAD", x_paper_override=74.0)

    # ---- VIEW 4 (Bottom-Mid [140..290] x [34..154]): IRC:112 DEVELOPMENT & TENSION LAP TABLE (M30..M55) ----
    lap_rows = [
        ["BAR", "M30 Ld/L0", "M35 Ld/L0", "M40 Ld/L0", "M45 Ld/L0", "M50 Ld/L0", "M55 Ld/L0"],
        ["T10", "450/585", "400/520", "365/475", "335/435", "315/410", "295/385"],
        ["T12", "540/700", "480/625", "440/570", "405/525", "375/490", "355/460"],
        ["T16", "720/935", "640/835", "585/760", "540/700", "500/650", "470/610"],
        ["T20", "900/1170", "800/1040", "730/950", "675/880", "625/815", "590/765"],
        ["T25", "1125/1465", "1000/1300", "915/1190", "845/1100", "785/1020", "735/955"],
        ["T32", "1440/1870", "1280/1665", "1170/1520", "1080/1405", "1005/1305", "940/1225"],
    ]
    _draw_table_ext(sh, 141.0, 152.0, "IRC:112-2020 ANCHORAGE (Ld) / TENSION LAP (L0 = 1.3*Ld) TABLE (Fe500D, mm):-", [14.0, 22.0, 22.0, 22.0, 22.0, 23.0, 23.0], lap_rows, row_h_p=4.8, header_first=True)
    sh.text((sh.p(215.0), sh.p(103.0)), "NOTE: STAGGER TENSION LAPS >= 1.3*L0; MAX 50% BARS LAPPED AT ONE SECTION (IRC:112 Cl. 15.2.5).", height_paper=0.98, layer="TEXT_NOTE", align="CENTER")

    # ---- RIGHT COLUMN [297..409]: SH15 VECTOR BBS + RETURN WALL & STOPPER NOTES ----
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh13, row_h_p=7.2, title="SH15 RETURN-WALL & STOPPER BBS:-")
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_after - 3.2), 108.0, [
        "RETURN WALL DESIGNED AS 2D CANTILEVER PLATE FIXED INTO ABUTMENT STEM & BASE FOOTING.",
        "NEVER USE OUTER OPENING L-HOOKS AT RE-ENTRANT CORNERS — USE CLOSING LOOPS PER SEC E-E.",
        "ROUGHFEN CONSTRUCTION JOINT UNDER SEISMIC STOPPERS TO 6mm AMPLITUDE (Cl. 10.3.4 c=0.4, mu=0.7).",
        "ALL REINFORCEMENT LAPS SHALL STRICTLY FOLLOW THE M30-M55 IRC:112 TABLE ON THIS SHEET.",
    ], include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh
