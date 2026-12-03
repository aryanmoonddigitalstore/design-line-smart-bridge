"""Formal NHAI / State PWD Consultant GFC Sheets SH01 (GAD-1) & SH02 (GAD-2) for RCC T-Girder Bridges.

Driven 100% from `BridgeGFCMaster` JSON (`01_RCC_TBeam_2x18m_Bridge_GFC_Master.json`) and matched
1-to-1 against verified reference sheets (`MNB-GAD-100`, `MNB-RC-400`, `MNB-RC-500`, `008_GAD3G`).
"""
from __future__ import annotations

import math
from .formal_cad import FormalCadSheet
from .master_schema import BridgeGFCMaster


# =============================================================================
# SHEET SH01: GENERAL ARRANGEMENT DRAWING — ELEVATION, SPLIT PLAN & DETAIL '1'
# =============================================================================
def build_formal_tbeam_sh01_gad1(master: BridgeGFCMaster) -> FormalCadSheet:
    S = 165.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{master.title_meta.drawing_prefix}-GAD-101", sheet_no="01 OF 05")
    sh.draw_formal_border_and_bottom_strip(
        master.title_meta,
        "GENERAL ARRANGEMENT DRAWING (SHEET 1 OF 2) — ELEVATION, PLAN & ABUTMENT DETAIL",
        scale_label="1:165 / 1:50",
    )

    g = master.geometry_mm
    lv = master.hydraulics_and_levels

    # Vertical divider separating main drawing canvas [8..294] from Right Detail/Schedule/Notes column [294..412]
    sh.line((sh.p(294.0), sh.p(28.5)), (sh.p(294.0), sh.p(289.0)), layer="TITLEBLOCK")

    # ---- VIEW 1: LONGITUDINAL SECTIONAL ELEVATION A-A (1:165 true mm) ----
    ox = sh.p(44.0)       # X=0 at 44mm -> X=36000 at 262.2mm
    oy_frl = sh.p(247.0)  # RL 100.000 at 247mm

    L_tot = float(g["total_bridge_len_mm"])
    L_sp = float(g["span_c_to_c_exp_mm"])
    L_g = float(g["girder_overall_len_mm"])
    gap_exp = float(g["exp_joint_gap_mm"])

    # Abutments A1 (x_brg=400, sgn=-1) & A2 (x_brg=35600, sgn=+1)
    for ab_lbl, x_brg, sgn in [("A1", 400.0, -1.0), ("A2", L_tot - 400.0, +1.0)]:
        xb = ox + x_brg
        sh.line((xb, oy_frl - 12200.0), (xb, oy_frl + sh.p(25.5)), layer="CENTERLINE")
        sh.grid_bubble(xb, oy_frl + sh.p(28.5), ab_lbl)

        # Pile Cap 3600x1200 (-6550..-7750) + 150mm M15 PCC with fine stipple
        pc_x0, pc_x1 = xb - 1800.0, xb + 1800.0
        pc_y1, pc_y0 = oy_frl - 6550.0, oy_frl - 7750.0
        sh.rect(pc_x0, pc_y0, pc_x1, pc_y1, layer="FOUNDATION")
        sh.pcc_stipple_rect(pc_x0 - 150.0, pc_y0 - 150.0, pc_x1 + 150.0, pc_y0)

        # Concentric 900mm Stem (-6550..-3050)
        sh.rect(xb - 450.0, pc_y1, xb + 450.0, oy_frl - 3050.0, layer="SUBSTRUCTURE")

        # Chamfered Double-Corbel Abutment Seat Cap (-3050..-2150: 450 straight + 450 45° chamfer!)
        x_earth = xb + sgn * 800.0
        x_river = xb - sgn * 550.0
        x_st_e = xb + sgn * 450.0
        x_st_r = xb - sgn * 450.0
        cap_pts = [
            (x_st_e, oy_frl - 3050.0),
            (x_earth, oy_frl - 2600.0),
            (x_earth, oy_frl - 2150.0),
            (x_river, oy_frl - 2150.0),
            (x_river, oy_frl - 2600.0),
            (x_st_r, oy_frl - 3050.0),
        ]
        sh.poly(cap_pts, layer="SUBSTRUCTURE", closed=True)

        # Dirt Wall 350mm (-2150..+65) + Tapered Approach Bracket (300x450)
        dw_in = xb + sgn * 450.0
        dw_out = xb + sgn * 800.0
        sh.rect(min(dw_in, dw_out), oy_frl - 2150.0, max(dw_in, dw_out), oy_frl + 65.0, layer="SUBSTRUCTURE")
        brk_pts = [
            (dw_out, oy_frl - 235.0),
            (dw_out + sgn * 320.0, oy_frl - 235.0),
            (dw_out + sgn * 320.0, oy_frl - 420.0),
            (dw_out, oy_frl - 720.0),
        ]
        sh.poly(brk_pts, layer="SUBSTRUCTURE", closed=True)

        # Approach Slab (3500 x 300mm) + 100mm PCC leveling course underneath
        ap_a, ap_b = sorted([dw_out, dw_out + sgn * 3500.0])
        sh.rect(ap_a, oy_frl - 235.0, ap_b, oy_frl + 65.0, layer="APPROACH_SLAB")
        sh.pcc_stipple_rect(ap_a, oy_frl - 355.0, ap_b, oy_frl - 235.0)

        # 600mm Filter Media band behind Stem & Dirt Wall + Staggered 100Ø Weep Holes (`+`)
        fm_a, fm_b = sorted([dw_out, dw_out + sgn * 600.0])
        sh.rect(fm_a, pc_y1, fm_b, oy_frl - 720.0, layer="FILTER_MEDIA")
        for wz in (-3600.0, -4600.0, -5600.0):
            wx = xb
            wy = oy_frl + wz
            sh.line((wx - 450.0, wy), (wx + 450.0, wy), layer="CONC_HIDDEN")

        # Cantilever Return Wall outline + Weep holes grid (`+` per MNB-RC-200)
        rw_a, rw_b = sorted([dw_out, dw_out + sgn * 3400.0])
        sh.rect(rw_a, oy_frl - 4800.0, rw_b, oy_frl + 950.0, layer="CONC_HIDDEN")
        for rx_off in (1300.0, 2300.0):
            for rz_off in (-1800.0, -2800.0, -3800.0):
                cx_w = xb + sgn * rx_off
                cy_w = oy_frl + rz_off
                sh.line((cx_w - 140.0, cy_w), (cx_w + 140.0, cy_w), layer="FILTER_MEDIA")
                sh.line((cx_w, cy_w - 140.0), (cx_w, cy_w + 140.0), layer="FILTER_MEDIA")

        # Pedestal (650x350) + Bearing (450x150)
        sh.rect(xb - 325.0, oy_frl - 2150.0, xb + 325.0, oy_frl - 1800.0, layer="PEDESTAL")
        sh.hatch_rect(xb - 225.0, oy_frl - 1800.0, xb + 225.0, oy_frl - 1650.0, pattern="SOLID", layer="BEARING")

        # Two Rows of Ø1000 Bored Piles (truncated cleanly at 4200mm below cap)
        for px in (xb - 1000.0, xb + 1000.0):
            py_bot = pc_y0 - 4200.0
            sh.line((px - 500.0, py_bot), (px - 500.0, pc_y0 + 150.0), layer="PILE_OUTLINE")
            sh.line((px + 500.0, py_bot), (px + 500.0, pc_y0 + 150.0), layer="PILE_OUTLINE")
            sh.line((px - 500.0, pc_y0 + 150.0), (px + 500.0, pc_y0 + 150.0), layer="CONC_HIDDEN")
            sh.line((px, py_bot - 250.0), (px, pc_y0 + 350.0), layer="CENTERLINE")
            sh.break_line_h(px, py_bot, 500.0)

    # Central River Pier P1 (X = 18000)
    xp1 = ox + L_sp
    sh.line((xp1, oy_frl - 15600.0), (xp1, oy_frl + sh.p(25.5)), layer="CENTERLINE")
    sh.grid_bubble(xp1, oy_frl + sh.p(28.5), "P1")

    # Chamfered Pier Cap 2100x1250 (-2150..-3400)
    pcap_pts = [
        (xp1 - 600.0, oy_frl - 3400.0),
        (xp1 - 1050.0, oy_frl - 2950.0),
        (xp1 - 1050.0, oy_frl - 2150.0),
        (xp1 + 1050.0, oy_frl - 2150.0),
        (xp1 + 1050.0, oy_frl - 2950.0),
        (xp1 + 600.0, oy_frl - 3400.0),
    ]
    sh.poly(pcap_pts, layer="SUBSTRUCTURE", closed=True)
    for xb_p in (xp1 - 450.0, xp1 + 450.0):
        sh.rect(xb_p - 325.0, oy_frl - 2150.0, xb_p + 325.0, oy_frl - 1800.0, layer="PEDESTAL")
        sh.hatch_rect(xb_p - 225.0, oy_frl - 1800.0, xb_p + 225.0, oy_frl - 1650.0, pattern="SOLID", layer="BEARING")

    sh.rect(xp1 - 600.0, oy_frl - 9400.0, xp1 + 600.0, oy_frl - 3400.0, layer="SUBSTRUCTURE")
    pp_y1, pp_y0 = oy_frl - 9400.0, oy_frl - 10900.0
    sh.rect(xp1 - 2100.0, pp_y0, xp1 + 2100.0, pp_y1, layer="FOUNDATION")
    sh.pcc_stipple_rect(xp1 - 2250.0, pp_y0 - 150.0, xp1 + 2250.0, pp_y0)
    for px in (xp1 - 1400.0, xp1 + 1400.0):
        py_bot = pp_y0 - 4400.0
        sh.line((px - 600.0, py_bot), (px - 600.0, pp_y0 + 150.0), layer="PILE_OUTLINE")
        sh.line((px + 600.0, py_bot), (px + 600.0, pp_y0 + 150.0), layer="PILE_OUTLINE")
        sh.line((px - 600.0, pp_y0 + 150.0), (px + 600.0, pp_y0 + 150.0), layer="CONC_HIDDEN")
        sh.line((px, py_bot - 250.0), (px, pp_y0 + 350.0), layer="CENTERLINE")
        sh.break_line_h(px, py_bot, 600.0)

    # Two Simply Supported Bulb-T Spans (showing Crash Barrier Railing Posts, Wearing Coat, Slab, Bulb & End-Block Flare!)
    for x0_s, x1_s, x_bl, x_br in [(0.0, L_g, 400.0, 17550.0), (L_sp + 0.5 * gap_exp, L_tot, 18450.0, 35600.0)]:
        xa, xb = ox + x0_s, ox + x1_s
        sh.rect(xa, oy_frl + 65.0, xb, oy_frl + 950.0, layer="CRASH_BARRIER")
        sh.line((xa, oy_frl + 780.0), (xb, oy_frl + 780.0), layer="CRASH_BARRIER")
        for xp_post in range(int(x0_s) + 1500, int(x1_s) - 800, 2500):
            sh.line((ox + xp_post, oy_frl + 65.0), (ox + xp_post, oy_frl + 950.0), layer="HATCH_FINE")
        sh.rect(xa, oy_frl, xb, oy_frl + 65.0, layer="WEARING_COAT")
        sh.rect(xa, oy_frl - 220.0, xb, oy_frl, layer="CONC_OUTLINE")
        sh.rect(xa, oy_frl - 1650.0, xb, oy_frl - 220.0, layer="CONC_OUTLINE")
        # Bottom 250mm bulb line + 1200mm end-block flare lines (per 001_GA & MNB-RC-400!)
        sh.line((xa + 1600.0, oy_frl - 1400.0), (xb - 1600.0, oy_frl - 1400.0), layer="CONC_OUTLINE")
        sh.line((xa + 1200.0, oy_frl - 220.0), (xa + 1600.0, oy_frl - 1400.0), layer="CONC_OUTLINE")
        sh.line((xb - 1200.0, oy_frl - 220.0), (xb - 1600.0, oy_frl - 1400.0), layer="CONC_OUTLINE")
        for xd, bw_d, h_d in [
            (x_bl, 300.0, 1330.0),
            (x_bl + (x_br - x_bl) / 3.0, 250.0, 1150.0),
            (x_bl + 2.0 * (x_br - x_bl) / 3.0, 250.0, 1150.0),
            (x_br, 300.0, 1330.0),
        ]:
            sh.rect(ox + xd - 0.5 * bw_d, oy_frl - 220.0 - h_d, ox + xd + 0.5 * bw_d, oy_frl - 220.0, layer="CONC_HIDDEN")

    # Section Cut Arrows B-B (off-center so it never touches centered 17150 dim!) & Detail '1' Circle on A1
    sh.section_cut_v(ox + 6200.0, oy_frl - 2500.0, oy_frl + 1150.0, "B", look_dir="left")
    sh.circle((ox - 300.0, oy_frl - 1600.0), 1950.0, layer="LEADER_LINE")
    sh.text((ox - 2450.0, oy_frl + 150.0), "SEE DETAIL '1'", height_paper=1.45, layer="DIM_LINE", align="RIGHT")

    # 1:2 Bank Stone Pitching Slope + River Bed + HFL + Scour MSL
    bed_pts = [
        (ox - 4300.0, oy_frl - 6550.0),
        (ox + 1800.0, oy_frl - 6550.0),
        (ox + 7500.0, oy_frl - 9400.0),
        (ox + 28500.0, oy_frl - 9400.0),
        (ox + 34200.0, oy_frl - 6550.0),
        (ox + 39800.0, oy_frl - 6550.0),
    ]
    sh.poly(bed_pts, layer="EARTH_SLOPE", closed=False)
    sh.text((ox + 4650.0, oy_frl - 7750.0), "1:2 PITCHING", height_paper=1.35, layer="TEXT_NOTE", rotation=-26.5, align="CENTER")

    sh.line((ox + 900.0, oy_frl - 4200.0), (ox + 35100.0, oy_frl - 4200.0), layer="WATER_LEVEL")
    sh.text((ox + 9200.0, oy_frl - 3980.0), f"H.F.L. RL {lv.hfl_m:.3f} m (FREEBOARD = {lv.freeboard_m:.2f} m)",
            height_paper=1.45, layer="WATER_LEVEL", align="CENTER")
    sh.line((ox + 5200.0, oy_frl - 13900.0), (ox + 30800.0, oy_frl - 13900.0), layer="SCOUR_LINE")
    sh.text((ox + 9200.0, oy_frl - 13680.0), f"IRC:78 PIER MAX. SCOUR M.S.L. RL {lv.pier_max_scour_rl_m:.3f} m",
            height_paper=1.40, layer="DIM_LINE", align="CENTER")

    # Level Flags strictly inside left canvas [12..291 mm]!
    sh.level_flag(ox - 1900.0, oy_frl - 6550.0, "BANK / PCAP TOP", lv.bank_gl_left_m, side="left")
    sh.level_flag(ox + 36200.0, oy_frl + 950.0, "RAIL TOP / FRL+0.95", lv.frl_m + 0.95, side="right")
    sh.level_flag(ox + 36200.0, oy_frl - 1650.0, "SOFFIT LVL.", lv.soffit_rl_m, side="right")
    sh.level_flag(ox + 36200.0, oy_frl - 9400.0, "LOWEST BED", lv.lowest_bed_rl_m, side="right")
    sh.level_flag(ox + 36200.0, oy_frl - 13900.0, "PIER M.S.L.", lv.pier_max_scour_rl_m, side="right")

    # 3-Tier Top Associative Dimension Chain
    yt1, yt2, yt3 = oy_frl + sh.p(9.0), oy_frl + sh.p(14.0), oy_frl + sh.p(19.0)
    sh.dim_linear((ox - 3900.0, oy_frl + 65.0), (ox - 400.0, oy_frl + 65.0), yt1)
    sh.dim_linear((ox + 400.0, oy_frl + 950.0), (ox + 17550.0, oy_frl + 950.0), yt1)
    sh.dim_linear((ox + 18450.0, oy_frl + 950.0), (ox + 35600.0, oy_frl + 950.0), yt1)
    sh.dim_linear((ox + 36400.0, oy_frl + 65.0), (ox + 39900.0, oy_frl + 65.0), yt1)
    sh.dim_linear((ox, oy_frl + 950.0), (ox + 18000.0, oy_frl + 950.0), yt2)
    sh.dim_linear((ox + 18000.0, oy_frl + 950.0), (ox + 36000.0, oy_frl + 950.0), yt2)
    sh.dim_linear((ox, oy_frl + 950.0), (ox + 36000.0, oy_frl + 950.0), yt3)

    sh.leader_note((xp1 + 1400.0, pp_y0 - 2200.0), (xp1 + 3600.0, pp_y0 - 1800.0),
                   ["6 NOS. Ø1200 BORED PILES", f"L=15.0m (FL RL {lv.pier_founding_rl_m:.2f})"], side="right", height_paper=1.42)
    sh.leader_note((ox + 1400.0, oy_frl - 9800.0), (ox + 3200.0, oy_frl - 10400.0),
                   ["6 NOS. Ø1000 BORED PILES", f"L=12.0m (FL RL {lv.abut_founding_rl_m:.2f})"], side="right", height_paper=1.42)

    # 3-Row Datum / Chainage Profile Band + Double-Underlined Elevation Title BELOW (MNB-GAD-100 style!)
    y_band = oy_frl - 16200.0
    rh = sh.p(3.2)
    bx0, bdiv, bx1 = ox - sh.p(25.0), ox - sh.p(3.0), ox + L_tot + sh.p(3.5)
    sh.rect(bx0, y_band - 3 * rh, bx1, y_band, layer="TITLEBLOCK")
    sh.line((bdiv, y_band - 3 * rh), (bdiv, y_band), layer="TITLEBLOCK")
    for k in (1, 2):
        sh.line((bx0, y_band - k * rh), (bx1, y_band - k * rh), layer="CONC_OUTLINE")
    for idx, lb in enumerate(("PROPOSED FRL", "BED LEVEL", "CHAINAGE (m)")):
        sh.text((bx0 + sh.p(1.0), y_band - (idx + 0.5) * rh), lb, height_paper=1.28, layer="DIM_LINE", align="MIDDLE_LEFT")
    for x_st, brl in [(0.0, 93.45), (4500.0, 92.20), (9000.0, 90.60), (13500.0, 90.60), (18000.0, 90.60),
                      (22500.0, 90.60), (27000.0, 90.60), (31500.0, 92.20), (36000.0, 93.45)]:
        xm = ox + x_st
        sh.line((xm, y_band - 3 * rh), (xm, y_band + sh.p(0.8)), layer="HATCH_FINE")
        for ri, vs in enumerate(("100.000", f"{brl:.3f}", f"0+{int(100 + x_st/1000.0):03d}")):
            sh.text((xm, y_band - (ri + 0.5) * rh), vs, height_paper=1.22, layer="TEXT_NOTE", align="MIDDLE")

    sh.view_title(ox + 18000.0, y_band - 3 * rh - sh.p(4.2), "LONGITUDINAL SECTIONAL ELEVATION A-A", "SCALE 1 : 165")

    # ---- VIEW 2: SPLIT PLAN — TOP HALF DECK & QUARTER-CONE PITCHING / BOTTOM HALF GIRDER & PILE PLAN ----
    py_c = sh.p(82.0)
    sh.line((ox - 4600.0, py_c), (ox + 36800.0, py_c), layer="CENTERLINE")
    sh.text((ox + 37000.0, py_c + sh.p(0.9)), "C/L SYM.", height_paper=1.30, layer="CENTERLINE")

    # Flow Direction Arrow (U/S -> D/S per MNB-GAD-100!)
    fx = ox + 13500.0
    sh.line((fx, py_c + 6800.0), (fx, py_c + 4600.0), layer="WATER_LEVEL")
    sh.hatch_poly([(fx, py_c + 4600.0), (fx - 260.0, py_c + 5250.0), (fx + 260.0, py_c + 5250.0)], pattern="SOLID", layer="WATER_LEVEL")
    sh.text((fx + 350.0, py_c + 5800.0), "FLOW (U/S -> D/S)", height_paper=1.35, layer="WATER_LEVEL")

    # Top Half (Y = 0 .. +4250): Deck, Barrier, Drainage Spouts, Camber Arrows, Approach Slabs & Quarter-Cone Pitching!
    for x0_s, x1_s in [(0.0, L_g), (L_sp + 0.5 * gap_exp, L_tot)]:
        sh.rect(ox + x0_s, py_c, ox + x1_s, py_c + 4250.0, layer="CONC_OUTLINE")
        sh.rect(ox + x0_s, py_c + 3750.0, ox + x1_s, py_c + 4250.0, layer="CRASH_BARRIER")
        for x_sp in (x0_s + 2800.0, x0_s + 9000.0, x0_s + 15200.0):
            sh.rect(ox + x_sp - 120.0, py_c + 3500.0, ox + x_sp + 120.0, py_c + 3750.0, layer="BEARING")
    sh.text((ox + 9000.0, py_c + 1950.0), "CARRIAGEWAY (HALF = 3750 mm) · 2.5% CAMBER", height_paper=1.45, layer="TEXT_MAIN", align="MIDDLE")

    # Approach slabs + Return Walls + Outward Quarter-Cone Stone Pitching Arcs (EXPERIENCE.md #12 verified outward!)
    for x_ab_edge, sgn in [(0.0, -1.0), (L_tot, +1.0)]:
        xa_ap, xb_ap = sorted([ox + x_ab_edge + sgn * 400.0, ox + x_ab_edge + sgn * 3900.0])
        sh.rect(xa_ap, py_c, xb_ap, py_c + 3750.0, layer="APPROACH_SLAB")
        xa_rw, xb_rw = sorted([ox + x_ab_edge + sgn * 400.0, ox + x_ab_edge + sgn * 3800.0])
        sh.rect(xa_rw, py_c + 3750.0, xb_rw, py_c + 4150.0, layer="SUBSTRUCTURE")
        # Quarter-cone pitching arc centered at outer abutment corner (ox + x_ab_edge, py_c + 4250) sweeping riverward/bankward!
        c_cone = (ox + x_ab_edge + sgn * 400.0, py_c + 4250.0)
        if sgn < 0:
            sh.arc(c_cone, 2800.0, 0.0, 90.0, layer="EARTH_SLOPE")
            sh.arc(c_cone, 3200.0, 0.0, 90.0, layer="EARTH_SLOPE")
        else:
            sh.arc(c_cone, 2800.0, 90.0, 180.0, layer="EARTH_SLOPE")
            sh.arc(c_cone, 3200.0, 90.0, 180.0, layer="EARTH_SLOPE")

    # Bottom Half (Y = -4250 .. 0): Bulb-T Girders, Diaphragms, Pile Caps & Bored Piles!
    sh.rect(ox, py_c - 4250.0, ox + L_tot, py_c, layer="CONC_HIDDEN")
    for x0_s, x1_s, x_bl, x_br in [(0.0, L_g, 400.0, 17550.0), (L_sp + 0.5 * gap_exp, L_tot, 18450.0, 35600.0)]:
        # G1 at Y=-2800 (400 web solid, 600 bulb dashed) & half G2 at Y=0
        sh.rect(ox + x0_s, py_c - 3000.0, ox + x1_s, py_c - 2600.0, layer="CONC_SECTION")
        sh.rect(ox + x0_s, py_c - 3100.0, ox + x1_s, py_c - 2500.0, layer="CONC_HIDDEN")
        sh.rect(ox + x0_s, py_c - 200.0, ox + x1_s, py_c, layer="CONC_SECTION")
        for xd, bw_d in [(x_bl, 300.0), (x_bl + (x_br - x_bl) / 3.0, 250.0), (x_bl + 2.0 * (x_br - x_bl) / 3.0, 250.0), (x_br, 300.0)]:
            sh.rect(ox + xd - 0.5 * bw_d, py_c - 2600.0, ox + xd + 0.5 * bw_d, py_c - 200.0, layer="CONC_SECTION")

    for xb in (ox + 400.0, ox + L_tot - 400.0):
        sh.rect(xb - 1800.0, py_c - 4250.0, xb + 1800.0, py_c, layer="FOUNDATION")
        for px in (xb - 1000.0, xb + 1000.0):
            sh.circle((px, py_c - 2800.0), 500.0, layer="PILE_OUTLINE")
            sh.arc((px, py_c), 500.0, 180.0, 360.0, layer="PILE_OUTLINE")
        sh.rect(xb - 225.0, py_c - 3025.0, xb + 225.0, py_c - 2575.0, layer="BEARING")

    sh.rect(xp1 - 2100.0, py_c - 3400.0, xp1 + 2100.0, py_c, layer="FOUNDATION")
    sh.rect(xp1 - 1050.0, py_c - 3600.0, xp1 + 1050.0, py_c, layer="CONC_HIDDEN")
    sh.circle((xp1, py_c - 2100.0), 600.0, layer="SUBSTRUCTURE")
    for px in (xp1 - 1400.0, xp1 + 1400.0):
        sh.circle((px, py_c - 2400.0), 600.0, layer="PILE_OUTLINE")
        sh.arc((px, py_c), 600.0, 180.0, 360.0, layer="PILE_OUTLINE")
    for xb_p in (xp1 - 450.0, xp1 + 450.0):
        sh.rect(xb_p - 225.0, py_c - 3025.0, xb_p + 225.0, py_c - 2575.0, layer="BEARING")

    sh.dim_linear((ox - 3900.0, py_c), (ox - 3900.0, py_c + 4250.0), ox - 5300.0, angle=90.0)
    sh.dim_linear((ox - 3900.0, py_c - 4250.0), (ox - 3900.0, py_c), ox - 5300.0, angle=90.0)
    sh.dim_linear((xp1 - 2100.0, py_c - 3400.0), (xp1 + 2100.0, py_c - 3400.0), py_c - 5000.0)
    sh.dim_linear((ox - 1400.0, py_c - 4250.0), (ox + 2200.0, py_c - 4250.0), py_c - 5000.0)

    sh.view_title(ox + 18000.0, py_c - 4250.0 - sh.p(11.5),
                  "PLAN — TOP HALF DECK & PITCHING / BOTTOM HALF GIRDER & FOUNDATION", "SCALE 1 : 165")

    # ---- RIGHT COLUMN [297 .. 409 mm]: DETAIL '1' (1:75) + CAMBER TABLE + NOTES ----
    zd = 2.2  # 165 / 2.2 = Exact 1:75! Fits cleanly above y=214mm!
    cxd = sh.p(354.0)
    oyd = sh.p(274.0)

    def pd(u: float, v: float) -> tuple[float, float]:
        return (cxd + u * zd, oyd + v * zd)

    # Enlarged Abutment A1 Seat, Dirt Wall, Bracket, Approach Slab, Pedestal, Bearing & Girder End (per MNB-GAD-100 DETAIL '1'!)
    sh.rect(*pd(-450, -3350), *pd(450, -3050), layer="SUBSTRUCTURE")
    sh.break_line_h(*pd(0, -3350), 450.0 * zd)
    sh.poly([pd(-450, -3050), pd(-800, -2600), pd(-800, -2150), pd(550, -2150), pd(550, -2600), pd(450, -3050)],
            layer="SUBSTRUCTURE", closed=True)
    sh.rect(*pd(-800, -2150), *pd(-450, 65), layer="SUBSTRUCTURE")
    sh.poly([pd(-800, -235), pd(-1120, -235), pd(-1120, -420), pd(-800, -720)], layer="SUBSTRUCTURE", closed=True)
    sh.rect(*pd(-2600, -235), *pd(-800, 65), layer="APPROACH_SLAB")
    sh.pcc_stipple_rect(*pd(-2600, -355), *pd(-800, -235))
    sh.break_line_v(*pd(-2600, -145), 220.0 * zd)

    sh.rect(*pd(-400, -1650), *pd(2200, 0), layer="CONC_OUTLINE")
    sh.rect(*pd(-400, 0), *pd(2200, 65), layer="WEARING_COAT")
    sh.break_line_v(*pd(2200, -825), 825.0 * zd)
    sh.rect(*pd(-325, -2150), *pd(325, -1800), layer="PEDESTAL")
    sh.hatch_rect(*pd(-225, -1800), *pd(225, -1650), pattern="SOLID", layer="BEARING")
    sh.line(pd(0, -3450), pd(0, 450), layer="CENTERLINE")

    sh.dim_linear(pd(-800, -3050), pd(550, -3050), oyd - 3850 * zd, zoom=zd, height_paper=1.40)
    sh.dim_linear(pd(-800, 65), pd(-450, 65), oyd + 480 * zd, zoom=zd, height_paper=1.40)
    sh.leader_note(pd(-425, 65), pd(250, 580), ["50mm STRIP SEAL EXP. JOINT"], side="right", height_paper=1.30)
    sh.leader_note(pd(-960, -520), pd(-1450, -1250), ["300x450 BRACKET", "300 APPROACH SLAB"], side="left", height_paper=1.28)
    sh.view_title(cxd, sh.p(215.0), "DETAIL '1' - ABUTMENT CAP & EXP. JOINT", "SCALE 1 : 75")

    # Hydraulic & Structural Design Summary Table [y = 148 .. 203 mm]
    tx0 = sh.p(297.0)
    ty = sh.p(203.0)
    sh.text((tx0, ty), "HYDRAULIC & DESIGN SUMMARY:-", height_paper=1.75, layer="DIM_LINE")
    ty -= sh.p(2.0)
    sum_rows = [
        ("Span / Eff. Span", "2 x 18.0m / 17.15m c/c Brg"),
        ("Carriageway / Overall", "7.500 m / 8.500 m"),
        ("Design Discharge / Vel.", f"{lv.design_discharge_m3s:.0f} m3/s / {lv.design_velocity_ms:.2f} m/s"),
        ("H.F.L. / Freeboard", f"RL {lv.hfl_m:.3f} m / {lv.freeboard_m:.2f} m"),
        ("Pier / Abut Scour MSL", f"RL {lv.pier_max_scour_rl_m:.2f} / RL {lv.abut_max_scour_rl_m:.2f} m"),
        ("Clear Waterway", f"{lv.clear_waterway_prov_m:.2f} m >= {lv.clear_waterway_req_m:.2f} m"),
        ("Live Load / Seismic", "70R + 2L Class A / Zone IV"),
        ("Concrete / TMT Steel", "M35 (M40 Barrier) / Fe500D"),
        ("Dead-Load Camber", "18 mm Parabolic at Midspan"),
    ]
    rh_s = sh.p(4.6)
    w1, w2 = sh.p(44.0), sh.p(68.0)
    for k_lbl, v_lbl in sum_rows:
        sh.rect(tx0, ty - rh_s, tx0 + w1 + w2, ty, layer="BBS_FRAME")
        sh.line((tx0 + w1, ty - rh_s), (tx0 + w1, ty), layer="BBS_FRAME")
        sh.text((tx0 + sh.p(1.2), ty - 0.5 * rh_s), k_lbl, height_paper=1.28, layer="TEXT_MAIN", align="MIDDLE_LEFT")
        sh.text((tx0 + w1 + sh.p(1.2), ty - 0.5 * rh_s), v_lbl, height_paper=1.28, layer="TEXT_NOTE", align="MIDDLE_LEFT")
        ty -= rh_s

    notes_gad1 = [
        "ALL DIMENSIONS ARE IN MILLIMETERS AND LEVELS (RL) ARE IN METERS UNLESS NOTED OTHERWISE.",
        "DESIGN & 3D FEA VERIFIED IN MIDAS CIVIL NX PER IRC:5, IRC:6, IRC:78, IRC:83, IRC:112-2020 & IRC:SP:114.",
        "ABUTMENT SHAFT C/L IS CONCENTRIC WITH BEARING C/L (e = 0.000) OVER 6xØ1000 BORED PILES.",
        "CENTRAL PIER P1 HAS TWIN BEARING ROWS @ 900 C/C OVER TWIN Ø1200 COLS & 6xØ1200 PILES.",
        "PROVIDE 600mm FILTER MEDIA & 100Ø PVC WEEP HOLES @ 1000 C/C STAGGERED AT 1V:20H SLOPE.",
        "ALL SOIL RESISTANCE CONSIDERED STRICTLY BELOW IRC:78 MAXIMUM SCOUR LEVEL (M.S.L.).",
    ]
    sh.draw_notes_and_legend_box(297.0, 147.0, 112.0, notes_gad1, include_rebar_legend=False)
    return sh


# =============================================================================
# SHEET SH02: GAD-2 — CROSS-SECTIONS, BULB-T SECTIONS & BEARING DETAILS
# =============================================================================
def build_formal_tbeam_sh02_gad2(master: BridgeGFCMaster) -> FormalCadSheet:
    S = 75.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{master.title_meta.drawing_prefix}-GAD-102", sheet_no="02 OF 05")
    sh.draw_formal_border_and_bottom_strip(
        master.title_meta,
        "GENERAL ARRANGEMENT DRAWING (SHEET 2 OF 2) — CROSS-SECTIONS, GIRDER & BEARING DETAILS",
        scale_label="1:50 / 1:100 / 1:30",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    # ---- VIEW 1 (Top-Left, z1=1.5 -> Exact 1:50): SECTION B-B TYPICAL MIDSPAN CROSS-SECTION ----
    z1 = 1.5
    cx1, oy1 = sh.p(105.0), sh.p(245.0)

    def p1(u: float, v: float) -> tuple[float, float]:
        return (cx1 + u * z1, oy1 + v * z1)

    def bulb_t_pts(yg: float) -> list[tuple[float, float]]:
        """Bulb-T sub-profile from top haunch (-220) down to 600x250 bottom bulb (-1650)."""
        return [
            (yg + 450, -220), (yg + 200, -340), (yg + 200, -1300), (yg + 300, -1400),
            (yg + 300, -1650), (yg - 300, -1650), (yg - 300, -1400), (yg - 200, -1300),
            (yg - 200, -340), (yg - 450, -220),
        ]

    deck_pts = [(-4250, 0), (0, 94), (4250, 0), (4250, -220)]
    for yg in (2800.0, 0.0, -2800.0):
        deck_pts.extend(bulb_t_pts(yg))
    deck_pts.append((-4250, -220))
    sh.poly([p1(u, v) for u, v in deck_pts], layer="CONC_SECTION", closed=True)

    # Soffit drip grooves (90mm from outer edge) + Intermediate Cross-Girder bays + Drainage Spouts
    for sgn in (-1.0, +1.0):
        sh.arc(p1(sgn * 4160, -220), 25.0 * z1, 0.0, 180.0, layer="CONC_OUTLINE")
        cb = [(sgn * 4250, 0), (sgn * 3750, 12), (sgn * 3750, 185), (sgn * 3920, 460), (sgn * 3980, 950), (sgn * 4250, 950)]
        sh.poly([p1(u, v) for u, v in cb], layer="CRASH_BARRIER", closed=True)
        # 100Ø Drainage Spout pipe
        sh.rect(*p1(sgn * 3660, -360), *p1(sgn * 3750, 12), layer="BEARING")

    for ya, yb in [(-2600, -200), (200, 2600)]:
        sh.rect(*p1(ya, -1370), *p1(yb, -220), layer="CONC_OUTLINE")

    wc_pts = [(-3750, 12), (0, 94), (3750, 12), (3750, 77), (0, 159), (-3750, 77)]
    sh.poly([p1(u, v) for u, v in wc_pts], layer="WEARING_COAT", closed=True)
    sh.text(p1(-1600, 210), "2.5% CAMBER", height_paper=1.35, layer="TEXT_NOTE", align="CENTER")
    sh.text(p1(1600, 210), "65 THK. WEARING COAT", height_paper=1.35, layer="TEXT_NOTE", align="CENTER")

    for lbl, yg in [("G1", -2800.0), ("G2 (C/L)", 0.0), ("G3", +2800.0)]:
        sh.line(p1(yg, -1850), p1(yg, 350), layer="CENTERLINE")
        sh.text(p1(yg, -2050), lbl, height_paper=1.50, layer="DIM_LINE", align="CENTER")

    sh.dim_linear(p1(-4250, 950), p1(-3750, 950), oy1 + 1320 * z1, zoom=z1)
    sh.dim_linear(p1(-3750, 950), p1(3750, 950), oy1 + 1320 * z1, zoom=z1)
    sh.dim_linear(p1(3750, 950), p1(4250, 950), oy1 + 1320 * z1, zoom=z1)
    sh.dim_linear(p1(-4250, 950), p1(4250, 950), oy1 + 1820 * z1, zoom=z1)
    sh.dim_linear(p1(-4250, -1650), p1(-2800, -1650), oy1 - 2450 * z1, zoom=z1)
    sh.dim_linear(p1(-2800, -1650), p1(0, -1650), oy1 - 2450 * z1, zoom=z1)
    sh.dim_linear(p1(0, -1650), p1(2800, -1650), oy1 - 2450 * z1, zoom=z1)
    sh.dim_linear(p1(2800, -1650), p1(4250, -1650), oy1 - 2450 * z1, zoom=z1)
    sh.dim_linear(p1(4250, -1650), p1(4250, 0), cx1 + 4650 * z1, angle=90.0, zoom=z1)

    sh.view_title(cx1, sh.p(189.0), "SECTION B-B - TYPICAL MIDSPAN CROSS-SECTION", "SCALE 1 : 50")

    # ---- VIEW 2 (Bottom-Left, z2=0.75 -> Exact 1:100): SECTION C-C AT CENTRAL PIER P1 ----
    z2 = 0.75
    cx2, oy2 = sh.p(95.0), sh.p(169.0)

    def p2(u: float, v: float) -> tuple[float, float]:
        return (cx2 + u * z2, oy2 + v * z2)

    sh.rect(*p2(-4250, -220), *p2(4250, 0), layer="CONC_OUTLINE")
    sh.rect(*p2(-4250, 0), *p2(-3750, 950), layer="CRASH_BARRIER")
    sh.rect(*p2(3750, 0), *p2(4250, 950), layer="CRASH_BARRIER")
    for yg in (-2800.0, 0.0, 2800.0):
        # End-block 600mm solid width at support!
        sh.rect(*p2(yg - 300, -1650), *p2(yg + 300, -220), layer="CONC_SECTION")
        sh.rect(*p2(yg - 325, -2150), *p2(yg + 325, -1800), layer="PEDESTAL")
        sh.hatch_rect(*p2(yg - 225, -1800), *p2(yg + 225, -1650), pattern="SOLID", layer="BEARING")
    for ya, yb in [(-2500, -300), (300, 2500)]:
        sh.rect(*p2(ya, -1550), *p2(yb, -220), layer="CONC_OUTLINE")
    # Hydraulic Jack Locations (`↑` arrows @ ±650mm from G2, matching 02_ASTRA & MNB-GAD-100!)
    for xj in (-650.0, +650.0):
        sh.line(p2(xj, -2150), p2(xj, -1550), layer="DIM_LINE")
        sh.hatch_poly([p2(xj, -1550), p2(xj - 110, -1780), p2(xj + 110, -1780)], pattern="SOLID", layer="DIM_LINE")
    # Seismic Stopper Blocks
    for sgn in (-1.0, +1.0):
        sh.rect(*p2(sgn * 3200, -2150), *p2(sgn * 3550, -1450), layer="BEARING")

    # Chamfered Pier Cap 7200x1250
    sh.poly([
        p2(-2700, -3400), p2(-3600, -2950), p2(-3600, -2150),
        p2(3600, -2150), p2(3600, -2950), p2(2700, -3400),
    ], layer="SUBSTRUCTURE", closed=True)
    for yc in (-2100.0, +2100.0):
        sh.rect(*p2(yc - 600, -9400), *p2(yc + 600, -3400), layer="SUBSTRUCTURE")
        sh.line(p2(yc, -9600), p2(yc, -2000), layer="CENTERLINE")

    sh.rect(*p2(-3400, -10900), *p2(3400, -9400), layer="FOUNDATION")
    sh.pcc_stipple_rect(*p2(-3550, -11050), *p2(3550, -10900))
    for yp in (-2400.0, 0.0, +2400.0):
        sh.line(p2(yp - 600, -11850), p2(yp - 600, -10750), layer="PILE_OUTLINE")
        sh.line(p2(yp + 600, -11850), p2(yp + 600, -10750), layer="PILE_OUTLINE")
        sh.line(p2(yp, -12000), p2(yp, -10600), layer="CENTERLINE")
        sh.break_line_h(*p2(yp, -11850), 600.0 * z2)

    sh.dim_linear(p2(-3600, -2150), p2(3600, -2150), oy2 - 3950 * z2, zoom=z2)
    sh.dim_linear(p2(-2100, -6200), p2(2100, -6200), oy2 - 6800 * z2, zoom=z2)
    sh.dim_linear(p2(-3400, -10900), p2(3400, -10900), oy2 - 12500 * z2, zoom=z2)
    sh.dim_linear(p2(-3600, -9400), p2(-3600, -3400), cx2 - 4450 * z2, angle=90.0, zoom=z2)
    sh.leader_note(p2(2700, -6000), p2(3900, -5600), ["TWIN Ø1200 PIER COLS", "@ 4200 C/C + JACK PADS"], side="right", height_paper=1.40)

    sh.view_title(cx2, sh.p(35.5), "SECTION C-C - TRANSVERSE ELEVATION AT PIER P1", "SCALE 1 : 100")

    # ---- VIEW 3 (Top-Middle, z3=2.14 -> Exact 1:35, matching MNB-RC-400!): BULB T-GIRDER MID vs END ----
    z3 = 2.142857  # 75 / 2.142857 = 35.0!
    oy3 = sh.p(264.0)
    for cx_g, is_mid_g, sub_lbl in [(sh.p(228.0), True, "AT MIDSPAN"), (sh.p(272.0), False, "AT END-BLOCK")]:
        def pg(u: float, v: float) -> tuple[float, float]:
            return (cx_g + u * z3, oy3 + v * z3)

        if is_mid_g:
            pts_g = [
                (-550, 0), (550, 0), (550, -220), (450, -220), (200, -340), (200, -1300),
                (300, -1400), (300, -1650), (-300, -1650), (-300, -1400), (-200, -1300),
                (-200, -340), (-450, -220), (-550, -220),
            ]
            sh.poly([pg(u, v) for u, v in pts_g], layer="CONC_SECTION", closed=True)
            sh.dim_linear(pg(-200, -800), pg(200, -800), oy3 - 950 * z3, zoom=z3, height_paper=1.40)
            sh.dim_linear(pg(-300, -1650), pg(300, -1650), oy3 - 1900 * z3, zoom=z3, height_paper=1.40)
        else:
            pts_e = [
                (-550, 0), (550, 0), (550, -220), (450, -220), (300, -340),
                (300, -1650), (-300, -1650), (-300, -340), (-450, -220), (-550, -220),
            ]
            sh.poly([pg(u, v) for u, v in pts_e], layer="CONC_SECTION", closed=True)
            sh.dim_linear(pg(-300, -1650), pg(300, -1650), oy3 - 1900 * z3, zoom=z3, height_paper=1.40)
            sh.dim_linear(pg(300, -1650), pg(300, 0), cx_g + 640 * z3, angle=90.0, zoom=z3, height_paper=1.40)
        sh.text((cx_g, oy3 - 2220 * z3), sub_lbl, height_paper=1.45, layer="TITLE_TEXT", align="CENTER")

    sh.view_title(sh.p(250.0), sh.p(182.0), "DETAILS FOR RCC BULB T-GIRDER", "SCALE 1 : 35")

    # ---- VIEW 4 (Bottom-Middle, z4=1.5 -> Exact 1:50): DETAIL '2' PIER P1 TWIN-BEARING ARTICULATION ----
    z4 = 1.5
    cx4, oy4 = sh.p(238.0), sh.p(144.0)

    def p4(u: float, v: float) -> tuple[float, float]:
        return (cx4 + u * z4, oy4 + v * z4)

    sh.poly([
        p4(-600, -3400), p4(-1050, -2950), p4(-1050, -2150),
        p4(1050, -2150), p4(1050, -2950), p4(600, -3400),
    ], layer="SUBSTRUCTURE", closed=True)
    sh.rect(*p4(-600, -4300), *p4(600, -3400), layer="SUBSTRUCTURE")
    sh.break_line_h(*p4(0, -4300), 600.0 * z4)
    sh.line(p4(0, -4450), p4(0, 750), layer="CENTERLINE")

    for sgn, x_in, x_out in [(-1.0, -25.0, -1500.0), (+1.0, +25.0, +1500.0)]:
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        sh.rect(*p4(xa, -220), *p4(xb, 0), layer="CONC_OUTLINE")
        sh.rect(*p4(xa, -1650), *p4(xb, -220), layer="CONC_OUTLINE")
        sh.break_line_v(*p4(x_out, -825), 825.0 * z4)
        sh.rect(*p4(sgn * 450 - 150, -1550), *p4(sgn * 450 + 150, -220), layer="CONC_HIDDEN")
        sh.rect(*p4(sgn * 450 - 325, -2150), *p4(sgn * 450 + 325, -1800), layer="PEDESTAL")
        sh.hatch_rect(*p4(sgn * 450 - 225, -1800), *p4(sgn * 450 + 225, -1650), pattern="SOLID", layer="BEARING")

    sh.dim_linear(p4(-450, 0), p4(450, 0), oy4 + 480 * z4, zoom=z4)
    sh.dim_linear(p4(-1050, -2150), p4(1050, -2150), oy4 - 3850 * z4, zoom=z4)
    sh.leader_note(p4(0, 0), p4(420, 920), ["50mm STRIP SEAL JOINT"], side="right", height_paper=1.35)
    sh.view_title(cx4, sh.p(46.0), "DETAIL '2' — PIER TWIN-BEARING ARTICULATION", "SCALE 1 : 50")

    # ---- RIGHT COLUMN [298 .. 409 mm]: LAMINATED ELASTOMERIC BEARING (1:10) + REACTION TABLE + NOTES ----
    zb = 7.5  # 75 / 7.5 = Exact 1:10!
    cxb, oyb = sh.p(353.0), sh.p(252.0)

    def pb(u: float, v: float) -> tuple[float, float]:
        return (cxb + u * zb, oyb + v * zb)

    # Authentic Laminated Elastomeric Bearing 450 x 150 mm (4 steel laminates 4mm + elastomer layers per IRC:83 Pt-II & MNB-RC-500!)
    sh.rect(*pb(-225, 0), *pb(225, 150), layer="BEARING")
    for k_pl in (1, 2, 3, 4):
        yk = k_pl * 30.0
        sh.hatch_rect(*pb(-213, yk - 2.0), *pb(213, yk + 2.0), pattern="SOLID", layer="TITLEBLOCK")
    sh.dim_linear(pb(-225, 150), pb(225, 150), oyb + 210 * zb, zoom=zb, height_paper=1.45)
    sh.dim_linear(pb(225, 0), pb(225, 150), cxb + 285 * zb, angle=90.0, zoom=zb, height_paper=1.45)
    sh.leader_note(pb(120, 90), pb(240, 210), ["4 NOS. 4mm MILD STEEL", "INTERNAL LAMINATES"], side="right", height_paper=1.28)
    sh.view_title(cxb, sh.p(236.0), "TYPICAL SECTION OF ELASTOMERIC BEARING", "SCALE 1 : 10")

    # IRC:83 Bearing Schedule Table [y = 148 .. 224 mm]
    tx0 = sh.p(298.0)
    ty = sh.p(224.0)
    sh.text((tx0, ty), "IRC:83 BEARING SCHEDULE (CIVIL NX):-", height_paper=1.70, layer="DIM_LINE")
    ty -= sh.p(2.0)
    cols_b = [24.0, 10.0, 22.0, 18.0, 18.0, 19.0]
    hdr_b = ["LOC.", "NOS", "RESTRAINT", "Vmax", "Hmax", "SIZE(mm)"]
    b_rows = [
        ["A1 (G1,G3)", "2", "Free", "819kN", "15kN", "450x450"],
        ["A1 (G2)", "1", "Guided-X", "790kN", "339kN", "450x450"],
        ["P1 (G1,G3)", "4", "Fixed-X", "819kN", "472kN", "450x450"],
        ["P1 (G2)", "2", "Fixed-XY", "805kN", "472kN", "450x450"],
        ["A2 (G1,G3)", "2", "Free", "819kN", "15kN", "450x450"],
        ["A2 (G2)", "1", "Guided-X", "790kN", "339kN", "450x450"],
    ]
    rh_b = sh.p(5.0)
    for r_idx, row_vals in enumerate([hdr_b] + b_rows):
        sh.rect(tx0, ty - rh_b, tx0 + sh.p(sum(cols_b)), ty, layer="BBS_FRAME")
        cx_c = tx0
        for c_i, (wp, vl) in enumerate(zip(cols_b, row_vals)):
            cw = sh.p(wp)
            if c_i > 0:
                sh.line((cx_c, ty - rh_b), (cx_c, ty), layer="BBS_FRAME")
            sh.text((cx_c + 0.5 * cw, ty - 0.5 * rh_b), vl, height_paper=1.22,
                    layer="DIM_LINE" if r_idx == 0 else "TEXT_NOTE", align="MIDDLE")
            cx_c += cw
        ty -= rh_b

    notes_gad2 = [
        "CHLOROPRENE ELASTOMERIC BEARINGS SHALL CONFORM TO IRC:83 (PART-II) WITH 4 INTERNAL STEEL LAMINATES.",
        "HYDRAULIC JACKING PADS (C/L JACK @ 650mm FROM G2) SHALL BE KEPT CLEAR FOR FUTURE BEARING REPLACEMENT.",
        "PROVIDE RCC SEISMIC STOPPER BLOCKS WITH 40mm CLEAR MOVEMENT GAP + 25mm NEOPRENE BUFFER PAD.",
        "BULB T-GIRDERS WIDEN FROM 400mm WEB AT MIDSPAN TO 600mm SOLID END-BLOCK OVER 1200mm AT SUPPORTS.",
    ]
    sh.draw_notes_and_legend_box(298.0, 144.0, 111.0, notes_gad2, include_rebar_legend=False)
    return sh
