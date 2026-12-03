"""Formal NHAI / State PWD Consultant GFC Reinforcement & Vector-BBS Sheets (SH03, SH04, SH05)
for RCC Bulb T-Girder Bridges.

Matched 1-to-1 against authentic consultant sheets on this PC:
  • SH03 (`AIC-TB36-RC-201`): Main Bulb T-Girder, End-Block, Bottom Bulb Plan, Sections 1-1/2-2 with
    32Ø Spacer Bars, Cross-Girder R/F, Lifting Hook & Vector BBS (`003_REINF.dxf` + `MNB-RC-402.pdf`)
  • SH04 (`AIC-TB36-RC-202`): Split Half-Top (Dashed) / Half-Bottom (Solid) Deck Slab R/F Plan,
    Transverse Section A-A, Enlarged Cantilever & M40 Crash Barrier R/F & Vector BBS (`006_SLAB.dxf` + `MNB-RC-401.pdf`)
  • SH05 (`AIC-TB36-RC-203`): Central Pier P1 & Ø1200 Pile R/F, Concentric Wall Abutment & Ø1000 Pile R/F,
    Circular Cage Sections, Abutment-Return Wall Corner Junction, Pedestal 8Ø Mesh & Vector BBS (`MNB-RC-201.pdf`)
"""
from __future__ import annotations

import math
from .bbs_calculator import (
    make_closed_stirrup_135,
    make_double_l_bar,
    make_l_bend_bar,
    make_straight_bar,
)
from .formal_cad import FormalCadSheet
from .master_schema import BBSRow, BridgeGFCMaster


# =============================================================================
# SHEET SH03: MAIN BULB T-GIRDER, END-BLOCK & CROSS-GIRDER REINFORCEMENT + BBS
# =============================================================================
def build_formal_tbeam_sh03_girder_rebar(master: BridgeGFCMaster) -> FormalCadSheet:
    S = 70.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{master.title_meta.drawing_prefix}-RC-201", sheet_no="03 OF 05")
    sh.draw_formal_border_and_bottom_strip(
        master.title_meta,
        "REINFORCEMENT DETAILS OF MAIN RCC BULB T-GIRDER, END-BLOCK & DIAPHRAGMS",
        scale_label="1:70 / 1:25 / 1:35",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    # ---- VIEW 1 (Top Canvas, 1:70): LONGITUDINAL REINFORCEMENT ELEVATION OF MAIN BULB T-GIRDER ----
    ox = sh.p(18.0)
    oy = sh.p(256.0)
    L_g = float(master.geometry_mm["girder_overall_len_mm"])  # 17975 mm -> 256.8 mm paper -> ends at 274.8 mm!

    sh.rect(ox, oy - 220.0, ox + L_g, oy, layer="CONC_OUTLINE")
    sh.rect(ox, oy - 1650.0, ox + L_g, oy - 220.0, layer="CONC_OUTLINE")
    # Bulb & 1200mm End-Block Transition Lines
    sh.line((ox + 1600.0, oy - 1400.0), (ox + L_g - 1600.0, oy - 1400.0), layer="CONC_HIDDEN")
    sh.line((ox + 1200.0, oy - 220.0), (ox + 1600.0, oy - 1400.0), layer="CONC_HIDDEN")
    sh.line((ox + L_g - 1200.0, oy - 220.0), (ox + L_g - 1600.0, oy - 1400.0), layer="CONC_HIDDEN")

    for xb in (ox + 400.0, ox + L_g - 425.0):
        sh.hatch_rect(xb - 225.0, oy - 1800.0, xb + 225.0, oy - 1650.0, pattern="SOLID", layer="BEARING")
        sh.line((xb, oy - 2050.0), (xb, oy + 350.0), layer="CENTERLINE")

    # G1: Bottom Layer 1 Through Bars (8-25Ø) with 420mm 90-deg end hooks
    yb1 = oy - 1585.0
    sh.poly([(ox + 55.0, yb1 + 420.0), (ox + 55.0, yb1), (ox + L_g - 55.0, yb1), (ox + L_g - 55.0, yb1 + 420.0)], layer="REBAR_MAIN")
    # G2: Curtailed Cranked Bars (6-25Ø) cranked @ 45-deg at x=2570 & 15405
    yb2 = oy - 1515.0
    xc1, xc2 = ox + 2570.0, ox + L_g - 2570.0
    sh.poly([
        (xc1 - 1500.0, yb2 + 1150.0), (xc1 - 1150.0, yb2 + 1150.0), (xc1, yb2),
        (xc2, yb2), (xc2 + 1150.0, yb2 + 1150.0), (xc2 + 1500.0, yb2 + 1150.0),
    ], layer="REBAR_MAIN")
    # G3: Top Hanger Bars (4-20Ø) + G4: Side Skin Bars (3x2-12Ø)
    yt1 = oy - 275.0
    sh.poly([(ox + 55.0, yt1 - 300.0), (ox + 55.0, yt1), (ox + L_g - 55.0, yt1), (ox + L_g - 55.0, yt1 - 300.0)], layer="REBAR_SEC")
    for y_sk in (oy - 620.0, oy - 950.0, oy - 1250.0):
        sh.line((ox + 85.0, y_sk), (ox + L_g - 85.0, y_sk), layer="REBAR_SEC")

    # GS1 (End Shear Zone 0..3400) & GS2 (Midspan Shear Zone) Stirrups + End Bursting Mesh M1 + Lifting Hooks!
    xs_st = list(range(140, 3420, 220)) + list(range(3700, 14300, 420)) + list(range(14555, 17850, 220))
    for xs in xs_st:
        sh.line((ox + xs, yb1), (ox + xs, oy - 55.0), layer="REBAR_STIRRUP")
    for xm_end in (ox + 120.0, ox + L_g - 720.0):
        for zm_k in range(4):
            sh.line((xm_end, oy - 1580.0 + zm_k * 110.0), (xm_end + 600.0, oy - 1580.0 + zm_k * 110.0), layer="REBAR_TOP_DASH")
    # Lifting Hooks @ 900mm from girder ends
    for x_lh in (ox + 900.0, ox + L_g - 900.0):
        sh.poly([(x_lh - 90.0, oy - 650.0), (x_lh - 90.0, oy + 220.0), (x_lh + 90.0, oy + 220.0), (x_lh + 90.0, oy - 650.0)],
                layer="REBAR_MAIN")

    # Section Cuts 1-1 (End-Block) & 2-2 (Midspan Bulb — shifted to x=6800 so it never collides with centered 17150 / 11150 dims!)
    sh.section_cut_v(ox + 750.0, oy - 2050.0, oy + 320.0, "1", look_dir="left")
    sh.section_cut_v(ox + 6800.0, oy - 2050.0, oy + 320.0, "2", look_dir="left")

    # Multi-tier Dimensions + Formal Circled Bar Marks `(G1)..(GS2)`!
    sh.dim_linear((ox + 400.0, oy), (ox + L_g - 425.0, oy), oy + sh.p(6.0))
    sh.dim_linear((ox, oy), (ox + L_g, oy), oy + sh.p(10.5))
    sh.dim_linear((ox + 400.0, oy - 1650.0), (ox + 3400.0, oy - 1650.0), oy - sh.p(31.5), text_override="3000 (END SHEAR)")
    sh.dim_linear((ox + 3400.0, oy - 1650.0), (ox + 14550.0, oy - 1650.0), oy - sh.p(31.5), text_override="11150 (MIDSPAN)")
    sh.dim_linear((ox + 14550.0, oy - 1650.0), (ox + 17550.0, oy - 1650.0), oy - sh.p(31.5), text_override="3000 (END SHEAR)")

    sh.bar_callout((ox + 2020.0, oy - 820.0), (ox + 2500.0, oy + sh.p(16.8)), "GS1", "4L-12Ø @ 250", "right")
    sh.bar_callout((ox + 11260.0, oy - 820.0), (ox + 11800.0, oy + sh.p(16.8)), "GS2", "2L-12Ø @ 250", "right")
    sh.bar_callout((ox + 6500.0, yt1), (ox + 6800.0, oy + sh.p(16.8)), "G3", "4-20Ø TOP", "right")
    sh.bar_callout((ox + 5800.0, yb1), (ox + 5200.0, oy - sh.p(38.5)), "G1", "8-25Ø THRU", "left")
    sh.bar_callout((ox + 11800.0, yb2), (ox + 12400.0, oy - sh.p(38.5)), "G2", "6-25Ø CURT.", "right")
    sh.view_title(ox + 0.5 * L_g, oy - sh.p(43.0), "LONGITUDINAL REINFORCEMENT ELEVATION OF MAIN GIRDER", "SCALE 1 : 70")

    # ---- VIEW 2 (Middle Band, 1:70, matching MNB-RC-402!): BOTTOM BULB & END-BLOCK REBAR PLAN ----
    py_b = sh.p(182.0)
    sh.rect(ox, py_b - 300.0, ox + L_g, py_b + 300.0, layer="CONC_OUTLINE")  # 600mm bottom bulb / end-block outer
    sh.line((ox + 1600.0, py_b - 200.0), (ox + L_g - 1600.0, py_b - 200.0), layer="CONC_HIDDEN")
    sh.line((ox + 1600.0, py_b + 200.0), (ox + L_g - 1600.0, py_b + 200.0), layer="CONC_HIDDEN")
    for yb_ln in (-220.0, -110.0, 0.0, +110.0, +220.0):
        sh.line((ox + 55.0, py_b + yb_ln), (ox + L_g - 55.0, py_b + yb_ln), layer="REBAR_MAIN")
    for xs in xs_st[::2]:
        sh.line((ox + xs, py_b - 250.0), (ox + xs, py_b + 250.0), layer="REBAR_STIRRUP")
    sh.dim_linear((ox, py_b - 300.0), (ox, py_b + 300.0), ox - sh.p(5.5), angle=90.0)
    sh.view_title(ox + 0.5 * L_g, py_b - sh.p(10.5), "BOTTOM BULB & END-BLOCK REINFORCEMENT PLAN", "SCALE 1 : 70")

    # ---- VIEWS 3, 4, 5 & 6 (Bottom Detail Band y = 36..156 mm) ----
    # View 3 (x=44mm) & View 4 (x=114mm): SECTION 1-1 (End-Block 1:25) & SECTION 2-2 (Midspan Bulb 1:25) with 32Ø Spacer Bars!
    z_sec = 2.8  # 70 / 2.8 = Exact 1:25!
    oy_s = sh.p(150.0)
    for cx_s, is_mid_s, ttl_s in [
        (sh.p(46.0), False, "SECTION 1-1 (SUPPORT)"),
        (sh.p(116.0), True, "SECTION 2-2 (MIDSPAN)"),
    ]:
        def ps(u: float, v: float) -> tuple[float, float]:
            return (cx_s + u * z_sec, oy_s + v * z_sec)

        if is_mid_s:
            pts_sec = [
                (-650, 0), (650, 0), (650, -220), (450, -220), (200, -340), (200, -1300),
                (300, -1400), (300, -1650), (-300, -1650), (-300, -1400), (-200, -1300),
                (-200, -340), (-450, -220), (-650, -220),
            ]
            sh.poly([ps(u, v) for u, v in pts_sec], layer="CONC_SECTION", closed=True)
            # Outer web closed 135° stirrup + splayed 6-vertex bottom-bulb closed 135° stirrup
            sh.rect(*ps(-148, -1600), *ps(148, -55), layer="REBAR_STIRRUP")
            sh.line(ps(148, -55), ps(96, -107), layer="REBAR_STIRRUP")
            sh.line(ps(136, -55), ps(84, -107), layer="REBAR_STIRRUP")
            bulb_st = [(-148, -1315), (148, -1315), (248, -1415), (248, -1600), (-248, -1600), (-248, -1415)]
            sh.poly([ps(u, v) for u, v in bulb_st], layer="REBAR_STIRRUP", closed=True)
            sh.line(ps(148, -1315), ps(102, -1361), layer="REBAR_STIRRUP")
            sh.line(ps(136, -1315), ps(90, -1361), layer="REBAR_STIRRUP")
            # 14-25Ø in bottom bulb: Layer 1 (5 bars), 32Ø Spacer Bar, Layer 2 (5 bars), Layer 3 (4 bars)!
            for xb_d in (-220, -110, 0, 110, 220):
                sh.circle(ps(xb_d, -1580), 12.5 * z_sec, layer="REBAR_DOT", solid_fill=True)
                sh.circle(ps(xb_d, -1498), 12.5 * z_sec, layer="REBAR_DOT", solid_fill=True)
            sh.line(ps(-245, -1539), ps(245, -1539), layer="BAR_MARK")  # 32Ø Spacer Bar!
            for xb_d3 in (-165, -55, 55, 165):
                sh.circle(ps(xb_d3, -1420), 12.5 * z_sec, layer="REBAR_DOT", solid_fill=True)
            sh.leader_note(ps(245, -1539), ps(380, -1350), ["32Ø SPACER", "@ 1000 C/C"], side="right", height_paper=1.22)
            sh.dim_linear(ps(-300, -1650), ps(300, -1650), oy_s - 1880 * z_sec, zoom=z_sec, height_paper=1.40)
            sh.bar_callout(ps(-220, -1580), ps(-460, -1820), "G1", "", "left", radius_paper=1.7)
            sh.bar_callout(ps(220, -1498), ps(460, -1820), "G2", "", "right", radius_paper=1.7)
        else:
            pts_end = [
                (-650, 0), (650, 0), (650, -220), (450, -220), (300, -340),
                (300, -1650), (-300, -1650), (-300, -340), (-450, -220), (-650, -220),
            ]
            sh.poly([ps(u, v) for u, v in pts_end], layer="CONC_SECTION", closed=True)
            sh.rect(*ps(-248, -1600), *ps(248, -55), layer="REBAR_STIRRUP")
            sh.line(ps(248, -55), ps(196, -107), layer="REBAR_STIRRUP")
            sh.line(ps(236, -55), ps(184, -107), layer="REBAR_STIRRUP")
            sh.rect(*ps(-105, -1600), *ps(105, -55), layer="REBAR_STIRRUP")
            sh.line(ps(105, -55), ps(58, -102), layer="REBAR_STIRRUP")
            sh.line(ps(93, -55), ps(46, -102), layer="REBAR_STIRRUP")
            # 8-25Ø Through Bars (4 + 4 with 32Ø Spacer Bar)
            for xb_d in (-210, -70, 70, 210):
                sh.circle(ps(xb_d, -1580), 12.5 * z_sec, layer="REBAR_DOT", solid_fill=True)
                sh.circle(ps(xb_d, -1498), 12.5 * z_sec, layer="REBAR_DOT", solid_fill=True)
            sh.line(ps(-235, -1539), ps(235, -1539), layer="BAR_MARK")
            sh.dim_linear(ps(-300, -1650), ps(300, -1650), oy_s - 1880 * z_sec, zoom=z_sec, height_paper=1.40)
            # Put 1650 vertical dim on RIGHT side so LEFT side is 100% clear for (GS1)!
            sh.dim_linear(ps(300, -1650), ps(300, 0), cx_s + 460 * z_sec, angle=90.0, zoom=z_sec, height_paper=1.40)
            sh.bar_callout(ps(-248, -900), ps(-540, -900), "GS1", "", "left", radius_paper=1.7)

        for xt_d in (-180, -60, 60, 180):
            sh.circle(ps(xt_d, -75), 10.0 * z_sec, layer="REBAR_DOT", solid_fill=True)
        for ys_d in (-600, -950, -1220):
            sh.circle(ps(-140 if is_mid_s else -235, ys_d), 6.5 * z_sec, layer="REBAR_DOT", solid_fill=True)
            sh.circle(ps(+140 if is_mid_s else +235, ys_d), 6.5 * z_sec, layer="REBAR_DOT", solid_fill=True)
        sh.line(ps(-620, -45), ps(620, -45), layer="REBAR_TOP_DASH")
        sh.line(ps(-620, -175), ps(620, -175), layer="REBAR_MAIN")
        sh.view_title(cx_s, sh.p(62.0), ttl_s, "SCALE 1 : 25")

    # View 5 (x=196mm, y=95..152mm, 1:45): CROSS-GIRDER DIAPHRAGM R/F ELEVATION
    z_xg = 1.555556  # 70 / 1.555556 = Exact 1:45!
    cx_xg, oy_xg = sh.p(195.0), sh.p(150.0)

    def pxg(u: float, v: float) -> tuple[float, float]:
        return (cx_xg + u * z_xg, oy_xg + v * z_xg)

    sh.rect(*pxg(-1400, -1550), *pxg(1400, -220), layer="CONC_OUTLINE")
    sh.rect(*pxg(-1600, -220), *pxg(1600, 0), layer="CONC_OUTLINE")
    sh.poly([pxg(-1550, -1100), pxg(-1550, -1490), pxg(1550, -1490), pxg(1550, -1100)], layer="REBAR_MAIN")
    sh.poly([pxg(-1550, -650), pxg(-1550, -280), pxg(1550, -280), pxg(1550, -650)], layer="REBAR_SEC")
    for ux in range(-1250, 1300, 250):
        sh.line(pxg(ux, -1490), pxg(ux, -280), layer="REBAR_STIRRUP")
    sh.dim_linear(pxg(-1400, -1550), pxg(1400, -1550), oy_xg - 1850 * z_xg, zoom=z_xg, height_paper=1.40)
    sh.bar_callout(pxg(-450, -1490), pxg(-450, -2450), "XG1", "4-25ø TOP & BOT", "right", radius_paper=1.7)
    sh.bar_callout(pxg(500, -900), pxg(650, 320), "XG2", "2L-12ø @ 200", "right", radius_paper=1.7)
    sh.view_title(cx_xg, sh.p(82.0), "END / INT. CROSS-GIRDER R/F", "SCALE 1 : 45")

    # View 6 (Side-by-Side at x=262mm, y=95..142mm, 1:35): LIFTING HOOK DETAIL!
    cx_lh, oy_lh = sh.p(262.0), sh.p(136.0)
    zlh = 2.0  # 1:35
    sh.rect(cx_lh - 450 * zlh, oy_lh - 1150 * zlh, cx_lh + 450 * zlh, oy_lh, layer="CONC_OUTLINE")
    sh.poly([
        (cx_lh - 220 * zlh, oy_lh - 1020 * zlh), (cx_lh - 120 * zlh, oy_lh - 1020 * zlh),
        (cx_lh - 80 * zlh, oy_lh + 220 * zlh), (cx_lh + 80 * zlh, oy_lh + 220 * zlh),
        (cx_lh + 120 * zlh, oy_lh - 1020 * zlh), (cx_lh + 220 * zlh, oy_lh - 1020 * zlh),
    ], layer="REBAR_MAIN")
    sh.leader_note((cx_lh, oy_lh + 220 * zlh), (cx_lh - 100 * zlh, oy_lh + 520 * zlh),
                   ["2 NOS. 32ø LIFTING HOOKS"], side="left", height_paper=1.22)
    sh.view_title(cx_lh, sh.p(82.0), "LIFTING HOOK DETAIL", "SCALE 1 : 35")

    # ---- RIGHT COLUMN [297 .. 409 mm]: VECTOR BBS SCHEDULE + LEGEND + NOTES ----
    sup_bbs = [r for r in master.bbs_schedule if r.sheet_group == "SUPERSTRUCTURE"]
    # Append Cross-Girder BBS rows so SH03 is 100% complete!
    sup_bbs = list(sup_bbs) + [
        make_double_l_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="XG1", member_location="End/Int Diaphragm Main",
            dia_mm=25, main_span_b_mm=5400.0, hook_a_mm=350.0, bars_per_member=8, num_members=8,
        ),
        make_closed_stirrup_135(
            sheet_group="SUPERSTRUCTURE", bar_mark="XG2", member_location="Diaphragm 2L Stirrups",
            dia_mm=12, width_a_mm=210.0, depth_b_mm=1240.0, bars_per_member=26, num_members=8, spacing_mm=200.0, legs=2,
        ),
    ]
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, sup_bbs, row_h_p=7.5)
    notes_sh03 = [
        "CONCRETE GRADE M35; TMT REINFORCEMENT Fe500D CONFORMING TO IS:1786.",
        "CLEAR COVER TO OUTERMOST STIRRUPS IN T-GIRDER & DIAPHRAGM = 45 mm.",
        "PROVIDE 32Ø SPACER BARS @ 1000 mm C/C BETWEEN MULTI-LAYER BOTTOM BARS.",
        "STAGGER LAPS (>= 52 x DIA) AWAY FROM MIDSPAN MAXIMUM MOMENT ZONE.",
    ]
    sh.draw_notes_and_legend_box(297.0, y_after - 3.5, 112.0, notes_sh03, include_rebar_legend=True)
    return sh


# =============================================================================
# SHEET SH04: 220mm DECK SLAB (SPLIT TOP/BOT PLAN) & M40 CRASH BARRIER R/F + BBS
# =============================================================================
def build_formal_tbeam_sh04_deck_rebar(master: BridgeGFCMaster) -> FormalCadSheet:
    S = 72.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{master.title_meta.drawing_prefix}-RC-202", sheet_no="04 OF 05")
    sh.draw_formal_border_and_bottom_strip(
        master.title_meta,
        "REINFORCEMENT DETAILS OF 220mm CAST-IN-SITU DECK SLAB & M40 CRASH BARRIER",
        scale_label="1:72 / 1:45 / 1:20",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    # ---- VIEW 1 (Top Canvas, 1:72, matching 006_SLAB.dxf & MNB-RC-401!): SPLIT HALF-TOP / HALF-BOTTOM DECK PLAN ----
    ox = sh.p(20.0)
    py_c = sh.p(222.0)
    L_g = float(master.geometry_mm["girder_overall_len_mm"])  # 17975 mm -> 249.65 mm paper -> ends at 269.65 mm!
    W_h = 4250.0  # Half deck = 4250 -> total 8500 mm = 118 mm tall -> [163 .. 281 mm] paper!
    mid_x = ox + 0.5 * L_g

    sh.rect(ox, py_c - W_h, ox + L_g, py_c + W_h, layer="CONC_OUTLINE")
    sh.line((mid_x, py_c - W_h - sh.p(4.0)), (mid_x, py_c + W_h + sh.p(4.0)), layer="CENTERLINE")
    sh.text((mid_x, py_c + W_h + sh.p(4.8)), "C/L SPAN SYMMETRY", height_paper=1.35, layer="CENTERLINE", align="CENTER")

    # Underlying 3 Girder Webs & Diaphragms in dashed lines
    for yg in (-2800.0, 0.0, +2800.0):
        sh.line((ox, py_c + yg - 200.0), (ox + L_g, py_c + yg - 200.0), layer="CONC_HIDDEN")
        sh.line((ox, py_c + yg + 200.0), (ox + L_g, py_c + yg + 200.0), layer="CONC_HIDDEN")

    # LEFT HALF [ox .. mid_x]: HALF TOP REINFORCEMENT (Dashed `REBAR_TOP_DASH` per Legend!)
    for xr in range(600, int(0.5 * L_g) - 300, 1400):
        sh.line((ox + xr, py_c - W_h + 60.0), (ox + xr, py_c + W_h - 60.0), layer="REBAR_TOP_DASH")
    for yr in (-3600.0, -2100.0, -700.0, +700.0, +2100.0, +3600.0):
        sh.line((ox + 60.0, py_c + yr), (mid_x - 80.0, py_c + yr), layer="REBAR_TOP_DASH")
    # Crash barrier starter dowel ticks along top/bottom kerbs
    for xd_cb in range(400, int(0.5 * L_g), 900):
        sh.line((ox + xd_cb, py_c + W_h - 420.0), (ox + xd_cb, py_c + W_h - 80.0), layer="REBAR_SEC")

    # RIGHT HALF [mid_x .. ox+L_g]: HALF BOTTOM REINFORCEMENT (Solid `REBAR_MAIN` per Legend!)
    for xr in range(int(0.5 * L_g) + 500, int(L_g) - 400, 1400):
        sh.line((ox + xr, py_c - W_h + 60.0), (ox + xr, py_c + W_h - 60.0), layer="REBAR_MAIN")
    for yr in (-3500.0, -1900.0, -500.0, +500.0, +1900.0, +3500.0):
        sh.line((mid_x + 80.0, py_c + yr), (ox + L_g - 60.0, py_c + yr), layer="REBAR_SEC")

    # Circled Bar Marks on Plan
    sh.bar_callout((ox + 3400.0, py_c + 1400.0), (ox + 2600.0, py_c + W_h + sh.p(4.2)), "D1", "16Ø @ 150 TOP", "left")
    sh.bar_callout((ox + 4800.0, py_c - 2100.0), (ox + 4200.0, py_c - W_h - sh.p(4.2)), "D3", "10Ø @ 150 DIST", "right")
    sh.bar_callout((mid_x + 3300.0, py_c + 1200.0), (mid_x + 4200.0, py_c + W_h + sh.p(4.2)), "D2", "12Ø @ 160 BOT", "right")
    sh.dim_linear((ox - 100.0, py_c - W_h), (ox - 100.0, py_c + W_h), ox - sh.p(6.5), angle=90.0)

    sh.text((ox + 0.25 * L_g, py_c - W_h - sh.p(9.0)), "HALF TOP REINFORCEMENT", height_paper=1.75, layer="TITLE_TEXT", align="CENTER")
    sh.text((ox + 0.75 * L_g, py_c - W_h - sh.p(9.0)), "HALF BOTTOM REINFORCEMENT", height_paper=1.75, layer="TITLE_TEXT", align="CENTER")
    sh.view_title(mid_x, py_c - W_h - sh.p(13.5), "SPLIT PLAN OF DECK SLAB REINFORCEMENT", "SCALE 1 : 72")

    # ---- VIEW 2 (Bottom-Left, z2=1.6 -> Exact 1:45): TRANSVERSE CROSS-SECTION A-A OF DECK SLAB ----
    z2 = 1.6
    cx2, oy2 = sh.p(105.0), sh.p(116.0)

    def p2(u: float, v: float) -> tuple[float, float]:
        return (cx2 + u * z2, oy2 + v * z2)

    slab_sec = [
        (-4250, 0), (0, 94), (4250, 0), (4250, -220),
        (3250, -220), (3000, -340), (3000, -700), (2600, -700), (2600, -340), (2350, -220),
        (450, -220), (200, -340), (200, -700), (-200, -700), (-200, -340), (-450, -220),
        (-2350, -220), (-2600, -340), (-2600, -700), (-3000, -700), (-3000, -340), (-3250, -220),
        (-4250, -220),
    ]
    sh.poly([p2(u, v) for u, v in slab_sec], layer="CONC_SECTION", closed=True)
    for yg in (-2800.0, 0.0, +2800.0):
        sh.break_line_h(*p2(yg, -700), 200.0 * z2)
    # Top & Bottom transverse continuous hooked mats + Longitudinal dots + Haunch bars DH1
    sh.poly([p2(-4200, -170), p2(-4200, -45), p2(0, 48), p2(4200, -45), p2(4200, -170)], layer="REBAR_TOP_DASH")
    sh.poly([p2(-4200, -55), p2(-4200, -175), p2(4200, -175), p2(4200, -55)], layer="REBAR_MAIN")
    for ud in range(-4050, 4100, 260):
        yc_cam = 94.0 * (1.0 - abs(ud) / 4250.0)
        sh.circle(p2(ud, yc_cam - 62.0), 6.0 * z2, layer="REBAR_DOT", solid_fill=True)
        sh.circle(p2(ud, -158.0), 6.0 * z2, layer="REBAR_DOT", solid_fill=True)
    for yg in (-2800.0, 0.0, +2800.0):
        sh.poly([p2(yg - 420, -175), p2(yg - 210, -310), p2(yg + 210, -310), p2(yg + 420, -175)], layer="REBAR_SEC")

    sh.dim_linear(p2(-4250, -700), p2(-2800, -700), oy2 - 1100 * z2, zoom=z2)
    sh.dim_linear(p2(-2800, -700), p2(0, -700), oy2 - 1100 * z2, zoom=z2)
    sh.dim_linear(p2(0, -700), p2(2800, -700), oy2 - 1100 * z2, zoom=z2)
    sh.dim_linear(p2(2800, -700), p2(4250, -700), oy2 - 1100 * z2, zoom=z2)
    sh.bar_callout(p2(-1400, 15), p2(-1400, 480), "D1", "16ø @ 150", "right", radius_paper=1.75)
    sh.bar_callout(p2(1400, -175), p2(1200, -560), "D2", "12ø @ 160", "right", radius_paper=1.75)
    sh.bar_callout(p2(-2800, -310), p2(-2250, -560), "DH1", "12ø @ 200 HAUNCH", "right", radius_paper=1.75)

    sh.view_title(cx2, sh.p(38.0), "CROSS-SECTION A-A OF DECK SLAB & HAUNCHES", "SCALE 1 : 45")

    # ---- VIEW 3 (Bottom-Middle, z3=3.6 -> Exact 1:20!): ENLARGED M40 CRASH BARRIER & CANTILEVER EDGE R/F ----
    z3 = 3.6
    cx3, oy3 = sh.p(252.0), sh.p(76.0)

    def p3(u: float, v: float) -> tuple[float, float]:
        return (cx3 + u * z3, oy3 + v * z3)

    # Cantilever stub [-950..0, -220..0] + M40 New Jersey Crash Barrier [-500..0, 0..950]
    cb_full = [
        (-950, 0), (-500, 0), (-500, 185), (-330, 460), (-270, 950),
        (0, 950), (0, -220), (-950, -220),
    ]
    sh.poly([p3(u, v) for u, v in cb_full], layer="CONC_SECTION", closed=True)
    sh.break_line_v(*p3(-950, -110), 110.0 * z3)
    sh.arc(p3(-90, -220), 22.0 * z3, 0.0, 180.0, layer="CONC_OUTLINE")
    # CB1 Profiled Outer/Inner Loop Bar (16Ø @ 150 anchored right into bottom mat of 220mm slab!)
    cb1_bar = [
        (-680, -175), (-45, -175), (-45, 905), (-235, 905),
        (-290, 450), (-455, 175), (-455, -130), (-320, -130),
    ]
    sh.poly([p3(u, v) for u, v in cb1_bar], layer="REBAR_MAIN")
    # Longitudinal Crash Barrier Bars CB2 (10 Nos. 12Ø dots) + Slab U-edge D1/D2
    for ub, vb in [(-80, 860), (-205, 860), (-80, 660), (-230, 660), (-80, 460), (-265, 460), (-80, 240), (-390, 190)]:
        sh.circle(p3(ub, vb), 6.0 * z3, layer="REBAR_DOT", solid_fill=True)
    sh.poly([p3(-920, -45), p3(-55, -45), p3(-55, -175), p3(-920, -175)], layer="REBAR_TOP_DASH")

    sh.dim_linear(p3(-500, 950), p3(0, 950), oy3 + 1090 * z3, zoom=z3, height_paper=1.40)
    sh.dim_linear(p3(0, -220), p3(0, 950), cx3 + 180 * z3, angle=90.0, zoom=z3, height_paper=1.40)
    sh.bar_callout(p3(-290, 450), p3(-680, 560), "CB1", "16Ø @ 150", "left", radius_paper=1.7)
    sh.bar_callout(p3(-230, 660), p3(-680, 760), "CB2", "10-12Ø LONG.", "left", radius_paper=1.7)
    sh.view_title(sh.p(245.0), sh.p(38.0), "ENLARGED CRASH BARRIER & EDGE R/F", "SCALE 1 : 20")

    # ---- RIGHT COLUMN [297 .. 409 mm]: DECK & BARRIER VECTOR BBS + LEGEND + NOTES ----
    deck_bbs = list([r for r in master.bbs_schedule if r.sheet_group == "DECK_SLAB"]) + [
        make_double_l_bar(
            sheet_group="DECK_SLAB", bar_mark="DH1", member_location="Slab Haunch Bars @ Webs",
            dia_mm=12, main_span_b_mm=840.0, hook_a_mm=220.0, bars_per_member=90, num_members=6, spacing_mm=200.0,
        ),
        make_double_l_bar(
            sheet_group="DECK_SLAB", bar_mark="CB1", member_location="M40 Crash Barrier Loops",
            dia_mm=16, main_span_b_mm=2180.0, hook_a_mm=480.0, invert_u=True, bars_per_member=121, num_members=4, spacing_mm=150.0,
        ),
        make_straight_bar(
            sheet_group="DECK_SLAB", bar_mark="CB2", member_location="Crash Barrier Long. Bars",
            dia_mm=12, straight_len_mm=17885.0, bars_per_member=10, num_members=4,
        ),
    ]
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, deck_bbs, row_h_p=8.0)
    notes_sh04 = [
        "CONCRETE GRADE: M35 FOR DECK SLAB & HAUNCHES; M40 FOR NEW JERSEY CRASH BARRIERS.",
        "CLEAR COVER = 45 mm TOP & SOFFIT OF DECK SLAB; 40 mm IN CRASH BARRIERS.",
        "CAST CRASH BARRIER STARTER BARS (CB1) INTEGRALLY WITH DECK SLAB POUR.",
        "PROVIDE 90mm WIDE HALF-ROUND DRIP GROOVE ALONG BOTH CANTILEVER SOFFIT EDGES.",
    ]
    sh.draw_notes_and_legend_box(297.0, y_after - 4.0, 112.0, notes_sh04, include_rebar_legend=True)
    return sh


# =============================================================================
# SHEET SH05: PIER P1, CONCENTRIC ABUTMENT, CORNER JUNCTION & BORED PILE R/F + BBS
# =============================================================================
def build_formal_tbeam_sh05_substructure_rebar(master: BridgeGFCMaster) -> FormalCadSheet:
    S = 72.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{master.title_meta.drawing_prefix}-RC-203", sheet_no="05 OF 05")
    sh.draw_formal_border_and_bottom_strip(
        master.title_meta,
        "REINFORCEMENT DETAILS OF PIER P1, CONCENTRIC ABUTMENTS, RETURN WALL & BORED PILES",
        scale_label="1:72 / 1:28 / 1:25",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    # ---- VIEW 1 (Left Column x=52mm, 1:72): CENTRAL PIER P1, PILE CAP & Ø1200 PILE REBAR ----
    cx1, oy1 = sh.p(50.0), sh.p(268.0)

    def pp1(u: float, z: float) -> tuple[float, float]:
        return (cx1 + u, oy1 + z)

    sh.poly([
        pp1(-600, -1250), pp1(-1050, -800), pp1(-1050, 0),
        pp1(1050, 0), pp1(1050, -800), pp1(600, -1250),
    ], layer="SUBSTRUCTURE", closed=True)
    sh.rect(*pp1(-600, -7250), *pp1(600, -1250), layer="SUBSTRUCTURE")
    sh.rect(*pp1(-2100, -8750), *pp1(2100, -7250), layer="FOUNDATION")
    sh.pcc_stipple_rect(*pp1(-2250, -8900), *pp1(2250, -8750))

    # Cap cage + Column cage + Pile Cap Mats + Ø1200 Bored Piles
    sh.rect(*pp1(-990, -1180), *pp1(990, -55), layer="REBAR_MAIN")
    for xs in range(-900, 950, 225):
        sh.line(pp1(xs, -1180), pp1(xs, -55), layer="REBAR_STIRRUP")

    for xcb in (-535.0, -270.0, 0.0, +270.0, +535.0):
        bot_bnd = 340.0 if xcb >= 0 else -340.0
        top_bnd = -340.0 if xcb > 0 else +340.0  # Inward 90° hooks into confined Pier-Cap joint core (IRC:SP:114)
        sh.poly([pp1(xcb + bot_bnd, -8600), pp1(xcb, -8600), pp1(xcb, -140), pp1(xcb + top_bnd, -140)], layer="REBAR_MAIN")
    for zc in range(-7200, -1300, 230):
        sh.line(pp1(-535, zc), pp1(535, zc), layer="REBAR_STIRRUP")

    sh.poly([pp1(-2015, -8100), pp1(-2015, -8665), pp1(2015, -8665), pp1(2015, -8100)], layer="REBAR_MAIN")
    sh.poly([pp1(-2015, -7900), pp1(-2015, -7335), pp1(2015, -7335), pp1(2015, -7900)], layer="REBAR_TOP_DASH")
    for xm_d in range(-1920, 1980, 240):
        sh.circle(pp1(xm_d, -8630), 18.0, layer="REBAR_DOT", solid_fill=True)
        sh.circle(pp1(xm_d, -7370), 16.0, layer="REBAR_DOT", solid_fill=True)

    for xp in (-1400.0, +1400.0):
        sh.rect(*pp1(xp - 600, -14200), *pp1(xp + 600, -8600), layer="PILE_OUTLINE")
        sh.break_line_h(*pp1(xp, -14200), 600.0)
        for sb in (-515.0, -250.0, +250.0, +515.0):
            # Radially INWARD 90° top cap anchorage hooks (prevents poking out of ±2100mm pile cap side faces!)
            sh.poly([pp1(xp + sb, -14100), pp1(xp + sb, -7500), pp1(xp + sb + (-250 if sb > 0 else +250), -7500)], layer="REBAR_MAIN")
        for zs in range(-13950, -8750, 320):
            sh.line(pp1(xp - 515, zs), pp1(xp + 515, zs), layer="REBAR_STIRRUP")

    sh.dim_linear(pp1(-1050, 0), pp1(1050, 0), oy1 + 480.0)
    sh.dim_linear(pp1(-2100, -8750), pp1(2100, -8750), oy1 - 9400.0)
    sh.dim_linear(pp1(-1400, -13200), pp1(1400, -13200), oy1 - 14950.0)
    sh.dim_linear(pp1(-1050, -7250), pp1(-1050, -1250), cx1 - 1750.0, angle=90.0)

    sh.bar_callout(pp1(990, -400), pp1(1680, -400), "PC1", "", "right", radius_paper=1.7)
    sh.bar_callout(pp1(535, -3600), pp1(1450, -3400), "P1", "20-25ø", "right", radius_paper=1.7)
    sh.bar_callout(pp1(535, -4500), pp1(1450, -4300), "P2", "12ø@125", "right", radius_paper=1.7)
    sh.bar_callout(pp1(2015, -8100), pp1(2850, -7850), "PPC", "", "right", radius_paper=1.7)
    sh.bar_callout(pp1(1915, -11200), pp1(2600, -11000), "PP1", "18-20ø", "right", radius_paper=1.7)

    sh.view_title(cx1, sh.p(40.0), "CENTRAL PIER P1 & Ø1200 PILE R/F", "SCALE 1 : 72")

    # ---- VIEW 2 (Center Column x=142mm, 1:72): CONCENTRIC ABUTMENT, BRACKET & Ø1000 PILE R/F ----
    cx2, oy2 = sh.p(142.0), sh.p(268.0)

    def pa(u: float, z: float) -> tuple[float, float]:
        return (cx2 + u, oy2 + z)

    sh.rect(*pa(-800, -2150), *pa(-450, 65), layer="SUBSTRUCTURE")
    sh.poly([pa(-800, -235), pa(-1120, -235), pa(-1120, -420), pa(-800, -720)], layer="SUBSTRUCTURE", closed=True)
    sh.poly([
        pa(-450, -3050), pa(-800, -2600), pa(-800, -2150),
        pa(550, -2150), pa(550, -2600), pa(450, -3050),
    ], layer="SUBSTRUCTURE", closed=True)
    sh.rect(*pa(-450, -6550), *pa(450, -3050), layer="SUBSTRUCTURE")
    sh.rect(*pa(-1800, -7750), *pa(1800, -6550), layer="FOUNDATION")
    sh.pcc_stipple_rect(*pa(-1950, -7900), *pa(1950, -7750))
    sh.line(pa(0, -13800), pa(0, 450), layer="CENTERLINE")

    # Stem Earth & Front verticals + Dirt wall U-bar anchored inside seat cap above tapered corbel (-2540) + Bracket loop
    sh.poly([pa(-1100, -7665), pa(-385, -7665), pa(-385, -2215), pa(220, -2215)], layer="REBAR_MAIN")
    sh.poly([pa(1050, -7665), pa(385, -7665), pa(385, -2215), pa(-220, -2215)], layer="REBAR_SEC")
    sh.poly([pa(-350, -2540), pa(-740, -2540), pa(-740, 10), pa(-505, 10), pa(-505, -2540), pa(-150, -2540)], layer="REBAR_SEC")
    sh.poly([pa(-505, -285), pa(-1065, -285), pa(-1065, -390), pa(-505, -680)], layer="REBAR_MAIN")
    for zd in range(-6400, -150, 270):
        if zd < -2200:
            sh.circle(pa(-360, zd), 15.0, layer="REBAR_DOT", solid_fill=True)
            sh.circle(pa(360, zd), 15.0, layer="REBAR_DOT", solid_fill=True)
        if zd >= -2520:
            sh.circle(pa(-715, zd), 13.0, layer="REBAR_DOT", solid_fill=True)
            sh.circle(pa(-530, zd), 13.0, layer="REBAR_DOT", solid_fill=True)

    sh.poly([pa(-1720, -7150), pa(-1720, -7665), pa(1720, -7665), pa(1720, -7150)], layer="REBAR_MAIN")
    sh.poly([pa(-1720, -7050), pa(-1720, -6625), pa(1720, -6625), pa(1720, -7050)], layer="REBAR_TOP_DASH")

    for xp in (-1000.0, +1000.0):
        sh.rect(*pa(xp - 500, -13500), *pa(xp + 500, -7600), layer="PILE_OUTLINE")
        sh.break_line_h(*pa(xp, -13500), 500.0)
        for sb in (-420.0, -180.0, +180.0, +420.0):
            sh.poly([pa(xp + sb, -13400), pa(xp + sb, -6800), pa(xp + sb + (-220 if sb > 0 else +220), -6800)], layer="REBAR_MAIN")
        for zs in range(-13250, -7750, 320):
            sh.line(pa(xp - 420, zs), pa(xp + 420, zs), layer="REBAR_STIRRUP")

    sh.dim_linear(pa(-450, -4800), pa(450, -4800), oy2 - 5200.0)
    sh.dim_linear(pa(-1800, -7750), pa(1800, -7750), oy2 - 8400.0)
    sh.dim_linear(pa(-1000, -12600), pa(1000, -12600), oy2 - 14250.0)
    sh.bar_callout(pa(-385, -4100), pa(-1150, -3900), "AS1", "16Ø@150", "left", radius_paper=1.7)
    sh.bar_callout(pa(1420, -10500), pa(2150, -10300), "AP1", "14-20Ø", "right", radius_paper=1.7)

    sh.view_title(cx2, sh.p(40.0), "WALL ABUTMENT & Ø1000 PILE R/F", "SCALE 1 : 72")

    # ---- VIEWS 3, 4, 5 & 6 (Middle-Right Detail Column x = 200..290 mm — Exact Match to MNB-RC-201!) ----
    # Views 3 & 4: Circular Cage Cross-Sections (1:30 -> zc=2.4)
    zc_s = 2.4
    for cx_c, oy_c, d_mm, nb, bdia, mark_b, mark_s, ttl_c in [
        (sh.p(244.0), sh.p(254.0), 1200.0, 20, 25, "P1", "P2", "PIER COL Ø1200 CAGE"),
        (sh.p(244.0), sh.p(192.0), 1000.0, 14, 20, "AP1", "AP2", "ABUT. PILE Ø1000 CAGE"),
    ]:
        ro = 0.5 * d_mm * zc_s
        rsp = (0.5 * d_mm - 65.0) * zc_s
        rb = (0.5 * d_mm - 88.0) * zc_s
        sh.circle((cx_c, oy_c), ro, layer="SUBSTRUCTURE")
        sh.circle((cx_c, oy_c), rsp, layer="REBAR_STIRRUP")
        sh.line((cx_c - ro - sh.p(2.2), oy_c), (cx_c + ro + sh.p(2.2), oy_c), layer="CENTERLINE")
        sh.line((cx_c, oy_c - ro - sh.p(2.2)), (cx_c, oy_c + ro + sh.p(2.2)), layer="CENTERLINE")
        for k in range(nb):
            ang = 2.0 * math.pi * k / nb
            sh.circle((cx_c + rb * math.cos(ang), oy_c + rb * math.sin(ang)), 0.5 * bdia * zc_s * 1.15, layer="REBAR_DOT", solid_fill=True)
        sh.dim_linear((cx_c - ro, oy_c - ro), (cx_c + ro, oy_c - ro), oy_c - ro - sh.p(4.2), zoom=zc_s, height_paper=1.35)
        sh.bar_callout((cx_c + rb, oy_c), (cx_c + ro + sh.p(6.5), oy_c + sh.p(4.0)), mark_b, f"{nb}-{bdia}Ø", "right", radius_paper=1.65)
        sh.bar_callout((cx_c + rsp * 0.7, oy_c - rsp * 0.7), (cx_c + ro + sh.p(6.5), oy_c - sh.p(4.0)), mark_s, "", "right", radius_paper=1.65)
        sh.view_title(cx_c, oy_c - ro - sh.p(8.5), ttl_c, "SCALE 1 : 30")

    # View 5 (y = 95..148 mm, 1:30): JUNCTION DETAIL OF ABUTMENT STEM & SOLID RETURN WALL (matching MNB-RC-201!)
    zj = 2.0  # 1:36
    cxj, oyj = sh.p(236.0), sh.p(144.0)

    def pj(u: float, v: float) -> tuple[float, float]:
        return (cxj + u * zj, oyj + v * zj)

    # L-shaped plan corner: 900mm Abutment Stem horizontal + 400mm Return Wall vertical
    corner_pts = [
        (-400, 0), (1450, 0), (1450, -900), (0, -900),
        (0, -1650), (-400, -1650),
    ]
    sh.poly([pj(u, v) for u, v in corner_pts], layer="SUBSTRUCTURE", closed=True)
    sh.break_line_v(*pj(1450, -450), 450.0 * zj)
    sh.break_line_h(*pj(-200, -1650), 200.0 * zj)
    # Interlocking Corner L-Bars (`R3/R4` 16Ø @ 150) + Vertical bar dots along faces!
    sh.poly([pj(1350, -75), pj(-325, -75), pj(-325, -1550)], layer="REBAR_MAIN")
    sh.poly([pj(1350, -825), pj(-75, -825), pj(-75, -1550)], layer="REBAR_SEC")
    sh.poly([pj(-325, -900), pj(-325, -75), pj(650, -75)], layer="REBAR_STIRRUP")
    for ux in range(-260, 1300, 220):
        sh.circle(pj(ux, -105), 10.0 * zj, layer="REBAR_DOT", solid_fill=True)
        if ux >= 60:
            sh.circle(pj(ux, -795), 10.0 * zj, layer="REBAR_DOT", solid_fill=True)
    for vy in range(-250, -1520, -220):
        sh.circle(pj(-295, vy), 10.0 * zj, layer="REBAR_DOT", solid_fill=True)
        sh.circle(pj(-105, vy), 10.0 * zj, layer="REBAR_DOT", solid_fill=True)
    sh.dim_linear(pj(-400, -1650), pj(0, -1650), oyj - 1880 * zj, zoom=zj, height_paper=1.35)
    sh.dim_linear(pj(1450, -900), pj(1450, 0), cxj + 1720 * zj, angle=90.0, zoom=zj, height_paper=1.35)
    sh.view_title(sh.p(244.0), sh.p(88.0), "ABUTMENT & RETURN WALL JUNCTION", "SCALE 1 : 36")

    # View 6 (y = 38..78 mm, 1:20 -> zp=3.6): PEDESTAL PLAN & 8Ø BURSTING MESH DETAIL (matching MNB-RC-201!)
    zp = 3.2
    cxp, oyp = sh.p(244.0), sh.p(64.0)
    hp_w = 325.0 * zp
    sh.rect(cxp - hp_w, oyp - hp_w, cxp + hp_w, oyp + hp_w, layer="PEDESTAL")
    for gm in range(-250, 260, 100):
        off = gm * zp
        sh.line((cxp - 275 * zp, oyp + off), (cxp + 275 * zp, oyp + off), layer="REBAR_STIRRUP")
        sh.line((cxp + off, oyp - 275 * zp), (cxp + off, oyp + 275 * zp), layer="REBAR_STIRRUP")
    sh.dim_linear((cxp - hp_w, oyp + hp_w), (cxp + hp_w, oyp + hp_w), oyp + hp_w + sh.p(3.5), zoom=zp, height_paper=1.35)
    sh.view_title(cxp, sh.p(38.0), "8Ø MESH IN 650x650 PEDESTAL", "SCALE 1 : 22.5")

    # ---- RIGHT COLUMN [297 .. 409 mm]: SUBSTRUCTURE & PILE VECTOR BBS + LEGEND + NOTES ----
    sub_bbs = [r for r in master.bbs_schedule if r.sheet_group in ("SUBSTRUCTURE", "FOUNDATION")]
    y_after = sh.draw_vector_bbs_schedule(297.0, 283.0, sub_bbs, row_h_p=7.2)
    notes_sh05 = [
        "CONCRETE: M35 FOR PIER, CAP, ABUTMENT & PILE CAPS; M35 (+10% CEMENT TREMMIE) FOR BORED PILES.",
        "CLEAR COVER: 75mm FOR PILES, PILE CAPS & ABUTMENT EARTH FACE; 50mm FOR PIER COLS & CAPS.",
        "CONFINE PIER COLUMN PLASTIC HINGES WITH 12Ø SPIRAL @ 100/125 C/C PER IRC:SP:114.",
        "EMBED PILE HEADS 150mm INTO PILE CAP & ANCHOR PILE BARS 450mm L-HOOKS ABOVE MAT.",
    ]
    sh.draw_notes_and_legend_box(297.0, y_after - 3.0, 112.0, notes_sh05, include_rebar_legend=True)
    return sh
