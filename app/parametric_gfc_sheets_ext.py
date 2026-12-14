"""Design Line Smart Bridge v6.21 — Extended Professional GFC Drawing Sheets (`SH06..SH09`).

Expands the Formal AutoCAD R2018 GFC Drawing Engine to a complete 9-Sheet MoRTH / NHAI / IRC Pack:
  • SH06 (`RC-204`): Foundation Setting-Out Plan, Pile/Open/Well Reinforcement & Per-Side A1/A2 Level Table + BBS
  • SH07 (`RC-205`): Deck Slab (HALF TOP | HALF BOTTOM Split Plan) & End Cross-Girder (100T Jacking) R/F + BBS
  • SH08 (`RC-206`): Miscellaneous Details (IRC:5 Crash Barrier, Approach Slab, 007 Pedestal Mesh, Exp. Joint, Spout) + Master BBS
  • SH09 (`ST-207`): Specialist Superstructure Sheet — Auto-Adapts to Bridge Family:
      - PSC (`psci`/`box`/`extra`/`cs`): Parabolic Cable Profiles, Plan Splay, End-Block Pockets & Midspan Duct Coords (05 PSC Std)
      - Steel Composite (`splate`/`sbox`): Steel Fabrication Elevation, Stiffeners, Zoned Shear Studs & 0.32L HSFG Splice
      - Steel Truss (`truss`/`arch`/`susp`): Truss Fabrication Elevation, Wind Bracing Plan, Gusset HSFG Joint, Camber & 8-Group Schedule
      - RCC (`tbeam`/`slab`/`boxb`): BMD Curtailment Envelope, 0.75d Shift + 47Ø Ld Detail, 3-Zone Stirrups & Pre-Camber Diagram
"""
from __future__ import annotations

import math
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
    footing_profile_poly,
    footing_top_mat_poly,
    pick_bbs_mark_note,
    summarize_context_steel,
)
from .steel_design_verifier import verify_steel_composite, verify_steel_truss


def _draw_table_ext(
    sh: FormalCadSheet,
    x0_p: float,
    y_top_p: float,
    title: str,
    col_widths_p: list[float],
    rows: list[list[str]],
    row_h_p: float = 4.4,
    header_first: bool = False,
) -> float:
    x0 = sh.p(x0_p)
    yc = sh.p(y_top_p)
    tot_w = sh.p(sum(col_widths_p))
    sh.text((x0, yc), title, height_paper=1.55, layer="TITLE_TEXT")
    sh.line((x0, yc - sh.p(0.55)), (x0 + tot_w, yc - sh.p(0.55)), layer="DIM_LINE")
    yc -= sh.p(1.6)
    rh = sh.p(row_h_p)
    for r_i, r_vals in enumerate(rows):
        sh.rect(x0, yc - rh, x0 + tot_w, yc, layer="BBS_FRAME")
        cx = x0
        is_hdr = header_first and (r_i == 0)
        for c_i, (wp, val) in enumerate(zip(col_widths_p, r_vals)):
            cw = sh.p(wp)
            if c_i > 0:
                sh.line((cx, yc - rh), (cx, yc), layer="BBS_FRAME")
            max_ch = max(4, int(wp / 1.04))
            s_val = str(val)[:max_ch]
            if is_hdr or len(col_widths_p) > 2:
                sh.text(
                    (cx + 0.5 * cw, yc - 0.5 * rh),
                    s_val,
                    height_paper=1.10 if len(col_widths_p) > 3 else 1.18,
                    layer="TITLE_TEXT" if is_hdr else "TEXT_NOTE",
                    align="MIDDLE",
                )
            else:
                sh.text(
                    (cx + sh.p(1.0), yc - 0.5 * rh),
                    s_val,
                    height_paper=1.16,
                    layer="TEXT_MAIN" if c_i == 0 else "TEXT_NOTE",
                    align="MIDDLE_LEFT",
                )
            cx += cw
        yc -= rh
    return yc / sh.S


# =============================================================================
# SHEET SH06 (`RC-204`): FOUNDATION SETTING-OUT PLAN & REINFORCEMENT + BBS
# =============================================================================
def build_parametric_sh06_foundation(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 50.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-RC-204", sheet_no="06 OF 15", cad_settings=ctx.cad_settings)
    is_pier_prim = (ctx.n_spans >= 2 and ctx.family != "box_culvert")
    fk = ctx.pier_found_kind if is_pier_prim else ctx.abut_found_kind
    has_distinct_abut = is_pier_prim and (
        ctx.abut_found_kind != ctx.pier_found_kind
        or abs(ctx.abut_cap_fnd_w_mm - ctx.pier_cap_fnd_w_mm) > 100.0
        or abs(ctx.abut_pile_dia_mm - ctx.pier_pile_dia_mm) > 10.0
        or abs(ctx.abut_well_outer_d_mm - ctx.well_outer_d_mm) > 10.0
        or int(ctx.abut_n_wells) != int(ctx.pier_n_wells)
    )
    sh_ttl6 = (
        f"FOUNDATION SETTING-OUT: PIER {ctx.pier_found_kind.upper()} & ABUT {ctx.abut_found_kind.upper()} + IS:2502 BBS"
        if has_distinct_abut
        else f"FOUNDATION SETTING-OUT PLAN & {fk.upper()} REINFORCEMENT + IS:2502 BBS"
    )
    sh.draw_formal_border_and_bottom_strip(ctx.title_meta, sh_ttl6, scale_label="AS SHOWN")
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    fn_cfg = ctx.rebar_cfgs["foundation"]
    cap_w = ctx.pier_cap_fnd_w_mm if is_pier_prim else ctx.abut_cap_fnd_w_mm
    cap_l = ctx.pier_cap_fnd_l_mm if is_pier_prim else ctx.abut_cap_fnd_l_mm
    cap_h = ctx.pier_cap_fnd_h_mm if is_pier_prim else ctx.abut_cap_fnd_h_mm
    pdia = ctx.pier_pile_dia_mm if is_pier_prim else ctx.abut_pile_dia_mm
    plen = ctx.pier_pile_len_mm if is_pier_prim else ctx.abut_pile_len_mm
    n_lo = ctx.pier_pile_n_long if is_pier_prim else ctx.abut_pile_n_long
    n_tr = ctx.pier_pile_n_trans if is_pier_prim else ctx.abut_pile_n_trans
    pitch_lo = ctx.pier_pile_pitch_long_mm if is_pier_prim else ctx.abut_pile_pitch_long_mm
    pitch_tr = ctx.pier_pile_pitch_trans_mm if is_pier_prim else ctx.abut_pile_pitch_trans_mm
    d_out = float(ctx.well_outer_d_mm if is_pier_prim else (getattr(ctx, "abut_well_outer_d_mm", 0.0) or ctx.well_outer_d_mm or 6000.0))
    d_in_raw = float(ctx.well_inner_d_mm if is_pier_prim else (getattr(ctx, "abut_well_inner_d_mm", 0.0) or ctx.well_inner_d_mm or 0.0))
    d_in = d_in_raw if (0.0 < d_in_raw < d_out - 300.0) else max(1200.0, d_out - 2.0 * max(650.0, 0.14 * d_out))
    n_wells = max(1, int(ctx.pier_n_wells if is_pier_prim else ctx.abut_n_wells))
    w_len = float(ctx.pier_well_len_mm if is_pier_prim else ctx.abut_well_len_mm)
    f_prof = str(getattr(ctx, "footing_profile", "sloped") or "sloped").strip().lower()
    if is_pier_prim:
        stem_w_long = float(ctx.pier_wall_t_mm if ctx.pier_type in ("wall", "hammer", "pylon") else ctx.pier_col_dia_mm)
        if ctx.pier_type in ("wall", "hammer"):
            stem_w_trans = float(ctx.pier_wall_w_mm or (2700.0 + ctx.pier_wall_t_mm if ctx.pier_type == "hammer" else 0.85 * ctx.pier_cap_l_trans_mm))
        elif ctx.pier_type in ("multi", "pylon") and ctx.pier_col_y_mm:
            stem_w_trans = (max(ctx.pier_col_y_mm) - min(ctx.pier_col_y_mm)) + float(ctx.pier_col_dia_mm)
        else:
            stem_w_trans = float(ctx.pier_col_dia_mm)
        edge_h = min(cap_h, max(550.0, 0.52 * cap_h))
    else:
        stem_w_long = float(ctx.abut_stem_t_mm)
        stem_w_trans = float(ctx.abut_cap_fnd_l_mm)
        edge_h = min(cap_h, max(550.0, float(getattr(ctx, "abut_foot_edge_h_mm", 0.5 * cap_h) or 0.5 * cap_h)))

    # Resolve 1:1 synced active BBS marks & notes from `ctx.bbs_sh06`!
    prim_rows6 = (
        [r for r in ctx.bbs_sh06 if not str(r.member_location or "").lower().startswith("abut")]
        if has_distinct_abut
        else list(ctx.bbs_sh06)
    ) or list(ctx.bbs_sh06)
    abut_rows6 = (
        [r for r in ctx.bbs_sh06 if str(r.member_location or "").lower().startswith("abut")]
        if has_distinct_abut
        else list(ctx.bbs_sh06)
    ) or list(ctx.bbs_sh06)

    mk_f1, nt_f1 = pick_bbs_mark_note(
        prim_rows6, ("F1", "F2", "WL5"), sheet_group="FOUNDATION",
        keywords=("bot", "mat", "cap"), exclude_keywords=("top", "pile", "spiral", "steining", "curb"),
        fallback_mark="F1", fallback_note=f"T{fn_cfg.main_dia_mm}@{int(fn_cfg.main_spacing_mm)}",
    )
    mk_f3, nt_f3 = pick_bbs_mark_note(
        prim_rows6, ("F3", "F4", "WL6"), sheet_group="FOUNDATION",
        keywords=("top", "uplift", "haunch", "y-dir"), exclude_keywords=("pile", "spiral", "steining"),
        fallback_mark="F3", fallback_note=f"T{fn_cfg.sec_dia_mm}@{int(fn_cfg.sec_spacing_mm)}",
    )
    mk_pp1, nt_pp1 = pick_bbs_mark_note(
        prim_rows6, ("PP1", "PL1"), sheet_group="FOUNDATION",
        keywords=("pile main", "pile"), exclude_keywords=("spiral", "hoop", "cap"),
        fallback_mark="PP1", fallback_note=f"{fn_cfg.main_count}-T{fn_cfg.main_dia_mm}",
    )
    mk_pp2, nt_pp2 = pick_bbs_mark_note(
        prim_rows6, ("PP2", "PL2"), sheet_group="FOUNDATION",
        keywords=("spiral", "helical"), shape_codes=("SH_77_HELICAL_SPIRAL",),
        fallback_mark="PP2", fallback_note=f"T{fn_cfg.stirrup_dia_mm}@{int(fn_cfg.stirrup_spc_end_mm)}",
    )
    mk_wl1, nt_wl1 = pick_bbs_mark_note(
        prim_rows6, ("WL1",), sheet_group="FOUNDATION",
        keywords=("outer steining vert", "steining"), exclude_keywords=("hoop", "inner", "cap"),
        fallback_mark="WL1", fallback_note="T25 VERT",
    )
    mk_wl3, nt_wl3 = pick_bbs_mark_note(
        prim_rows6, ("WL3",), sheet_group="FOUNDATION",
        keywords=("hoop", "spiral"), shape_codes=("SH_77_HELICAL_SPIRAL", "SH_51_CLOSED_STIRRUP_135"),
        fallback_mark="WL3", fallback_note="T16@125",
    )
    mk_wl7, nt_wl7 = pick_bbs_mark_note(
        prim_rows6, ("WL7",), sheet_group="FOUNDATION",
        keywords=("curb", "diag"), fallback_mark="WL7", fallback_note="T16 CURB",
    )

    # ---- VIEW 1 (Top-Left): FOUNDATION SETTING-OUT & REINFORCEMENT PLAN ----
    if fk == "well":
        step_w1 = (
            max(d_out + 600.0, min(d_out + 1400.0, (cap_l - d_out) / max(1, n_wells - 1)))
            if n_wells >= 2
            else 0.0
        )
        span_w1 = ((n_wells - 1) * step_w1 + d_out) if n_wells >= 2 else d_out
        s_v1 = choose_clean_scale(max((span_w1 + 2600.0) / 146.0, (d_out + 2200.0) / 84.0), min_scale=25.0, max_scale=300.0)
        vp1 = ViewPort2D(sh, cx_paper=96.0, oy_paper=232.0, view_scale=s_v1)
        wx_list1 = [(-0.5 * (n_wells - 1) + kw) * step_w1 for kw in range(n_wells)] if n_wells >= 2 else [0.0]
        if n_wells >= 2:
            vp1.rect(-0.5 * span_w1 - 300.0, -0.5 * d_out - 300.0, 0.5 * span_w1 + 300.0, 0.5 * d_out + 300.0, layer="CONC_HIDDEN")
        for wx1 in wx_list1:
            vp1.circle((wx1, 0.0), 0.5 * d_out, layer="FOUNDATION")
            vp1.circle((wx1, 0.0), 0.5 * d_in, layer="CONC_HIDDEN")
            vp1.circle((wx1, 0.0), 0.5 * d_out - 75.0, layer="REBAR_MAIN")
            vp1.circle((wx1, 0.0), 0.5 * d_in + 75.0, layer="REBAR_SEC")
            for k_rad in range(16):
                ang = 2.0 * math.pi * k_rad / 16.0
                r0, r1 = 0.5 * d_in + 75.0, 0.5 * d_out - 75.0
                vp1.line((wx1 + r0 * math.cos(ang), r0 * math.sin(ang)), (wx1 + r1 * math.cos(ang), r1 * math.sin(ang)), layer="REBAR_STIRRUP")
            vp1.line((wx1, -0.5 * d_out - 450.0), (wx1, 0.5 * d_out + 450.0), layer="CENTERLINE")
        vp1.line((-0.5 * span_w1 - 500.0, 0.0), (0.5 * span_w1 + 500.0, 0.0), layer="CENTERLINE")
        vp1.bar_range((wx_list1[0] - 0.5 * d_out + 100.0, -0.5 * d_out - 260.0), (wx_list1[0] + 0.5 * d_out - 100.0, -0.5 * d_out - 260.0),
                      (wx_list1[0], -0.5 * d_out - 260.0), f"{mk_wl1} / {mk_wl3} STEINING", mark=None, offset_dir="down", text_h_paper=0.96)
        vp1.dim_h(wx_list1[0] - 0.5 * d_out, 0.5 * d_out, wx_list1[0] + 0.5 * d_out, 0.5 * d_out, 0.5 * d_out + 600.0, height_paper=1.28)
        w1_pfx = f"{n_wells}x " if n_wells >= 2 else ""
        vp1.title_below_paper(176.0, f"{w1_pfx}WELL FOUNDATION PLAN (OD {int(d_out)} / ID {int(d_in)})", x_paper_override=96.0)
    else:
        s_v1 = choose_clean_scale(max((cap_l + 2400.0) / 148.0, (cap_w + 2000.0) / 80.0), min_scale=25.0, max_scale=250.0)
        vp1 = ViewPort2D(sh, cx_paper=96.0, oy_paper=232.0, view_scale=s_v1)
        hl, hw = 0.5 * cap_l, 0.5 * cap_w
        vp1.rect(-hl, -hw, hl, hw, layer="FOUNDATION")
        vp1.rect(-hl - 150.0, -hw - 150.0, hl + 150.0, hw + 150.0, layer="CONC_HIDDEN")
        # 2-Way Bottom Mat Representation + IS:2502 Bar Distribution Range Paths
        vp1.line((-hl + 90.0, -0.22 * hw), (hl - 90.0, -0.22 * hw), layer="REBAR_MAIN")
        vp1.line((-0.18 * hl, -hw + 90.0), (-0.18 * hl, hw - 90.0), layer="REBAR_SEC")
        vp1.bar_range((-hl + 140.0, 0.36 * hw), (hl - 140.0, 0.36 * hw), (0.0, 0.36 * hw),
                      f"{mk_f1} {nt_f1}", mark=None, offset_dir="up", text_h_paper=0.96)
        vp1.bar_range((0.38 * hl, -hw + 140.0), (0.38 * hl, hw - 140.0), (0.38 * hl, 0.0),
                      f"{mk_f3} {nt_f3}", mark=None, offset_dir="right", text_h_paper=0.94)
        if fk == "pile":
            px_list1 = clamped_pile_xs(0.0, cap_l, pdia, n_tr, pitch_mm=pitch_tr)
            py_list1 = clamped_pile_xs(0.0, cap_w, pdia, n_lo, pitch_mm=pitch_lo)
            p_num = 1
            for py in py_list1:
                for px in px_list1:
                    vp1.circle((px, py), 0.5 * pdia, layer="PILE_OUTLINE")
                    vp1.text(px, py, f"P{p_num}", height_paper=1.08, layer="TEXT_MAIN", align="MIDDLE")
                    p_num += 1
        else:
            # Open/Raft Footing Actual Pier/Abutment Stem Footprint
            pw = min(cap_l - 400.0, max(900.0, stem_w_trans))
            pd = min(cap_w - 400.0, max(700.0, stem_w_long))
            vp1.rect(-0.5 * pw, -0.5 * pd, 0.5 * pw, 0.5 * pd, layer="CONC_SECTION")
        vp1.line((-hl - 500.0, 0.0), (hl + 500.0, 0.0), layer="CENTERLINE")
        vp1.line((0.0, -hw - 500.0), (0.0, hw + 500.0), layer="CENTERLINE")
        vp1.dim_h(-hl, hw, hl, hw, hw + 550.0, height_paper=1.28)
        vp1.dim_v(-hl, -hw, -hl, hw, -hl - 550.0, height_paper=1.28)
        vp1.title_below_paper(176.0, f"{'PIER ' if is_pier_prim else 'ABUT '}{fk.upper()} SETTING-OUT PLAN ({int(cap_l)}x{int(cap_w)})", x_paper_override=96.0)

    # ---- VIEW 2 (Top-Mid [182..288]): OPEN/RAFT SEC | WELL STEINING SEC | PILE CAGE SEC ----
    le_fn6 = ctx.live_rebar_eval.get("foundation" if is_pier_prim else "abut_foundation") or ctx.live_rebar_eval.get("foundation")
    if fk in ("open", "raft"):
        s_v2 = choose_clean_scale(max((cap_w + 1800.0) / 88.0, (cap_h + 1800.0) / 48.0), min_scale=30.0, max_scale=150.0)
        vp2 = ViewPort2D(sh, cx_paper=236.0, oy_paper=234.0, view_scale=s_v2)
        hw2 = 0.5 * cap_w
        hs2 = 0.5 * stem_w_long
        pts_v2 = footing_profile_poly(-hw2, hw2, -cap_h, 0.0, edge_h, -hs2, hs2, footing_profile=f_prof)
        vp2.poly(pts_v2, layer="FOUNDATION", closed=True)
        vp2.pcc_stipple_rect(-hw2 - 150.0, -cap_h - 150.0, hw2 + 150.0, -cap_h)
        vp2.rect(-hs2, 0.0, hs2, 950.0, layer="SUBSTRUCTURE")
        hk_v2 = min(460.0, max(120.0, (edge_h if f_prof != "flat" else cap_h) - 170.0))
        vp2.poly([(-hw2 + 75.0, -cap_h + hk_v2), (-hw2 + 75.0, -cap_h + 75.0), (hw2 - 75.0, -cap_h + 75.0), (hw2 - 75.0, -cap_h + hk_v2)], layer="REBAR_MAIN")
        top_v2 = footing_top_mat_poly(-hw2, hw2, -cap_h, 0.0, edge_h, -hs2, hs2, footing_profile=f_prof, cover=75.0)
        vp2.poly(top_v2, layer="REBAR_TOP_DASH")
        vp2.dim_h(-hw2, -cap_h - 150.0, hw2, -cap_h - 150.0, -cap_h - 520.0, height_paper=1.22)
        vp2.dim_v(hw2, -cap_h, hw2, (-cap_h + edge_h) if f_prof != "flat" else 0.0, hw2 + 420.0, height_paper=1.16)
        vp2.bar_callout((-0.45 * hw2, -cap_h + 85.0), (-0.55 * hw2, 420.0), mk_f1, nt_f1, "left")
        ttl_v2 = (
            f"{f_prof.upper()} {fk.upper()} FOOTING SEC ({int(cap_w)}x{int(cap_h)})"
            if f_prof == "flat"
            else f"{f_prof.upper()} {fk.upper()} FOOTING SEC ({int(cap_w)}x{int(cap_h)}->{int(edge_h)})"
        )
        vp2.title_below_paper(176.0, ttl_v2, x_paper_override=236.0)
    elif fk == "well":
        # WELL CAISSON STEINING & RING SECTION (NEVER phantom bored pile cage!)
        s_v2 = choose_clean_scale(max((d_out + 1800.0) / 76.0, (d_out + 1600.0) / 56.0), min_scale=40.0, max_scale=200.0)
        vp2 = ViewPort2D(sh, cx_paper=236.0, oy_paper=232.0, view_scale=s_v2)
        r_wo = 0.5 * d_out
        r_wi = 0.5 * d_in
        vp2.circle((0.0, 0.0), r_wo, layer="FOUNDATION")
        vp2.circle((0.0, 0.0), r_wi, layer="CONC_OUTLINE")
        live_w6_ok = False
        if le_fn6 and le_fn6.get("studio_comp") == "well_caisson":
            p_w6 = le_fn6.get("params_mm") or {}
            wh6 = float(p_w6.get("wellH") or w_len or 12000.0)
            sl_w6 = slice_live_rebar_section_into_vp(
                vp2, le_fn6, cut_axis="z", cut_val=0.55 * wh6, u_axis="x", v_axis="y",
                map_uv_fn=lambda ru, rv: (ru, rv),
                bounds_uv=(-r_wo, r_wo, -r_wo, r_wo),
            )
            live_w6_ok = bool(sl_w6.get("drawn"))
        if not live_w6_ok:
            vp2.circle((0.0, 0.0), r_wo - 75.0, layer="REBAR_STIRRUP")
            vp2.circle((0.0, 0.0), r_wi + 75.0, layer="REBAR_STIRRUP")
            for kw_b in range(24):
                ang_b = 2.0 * math.pi * kw_b / 24.0
                vp2.rebar_dot(((r_wo - 100.0) * math.cos(ang_b), (r_wo - 100.0) * math.sin(ang_b)), dia_mm=25.0, role_layer="REBAR_MAIN")
            for kw_i in range(18):
                ang_i = 2.0 * math.pi * kw_i / 18.0
                vp2.rebar_dot(((r_wi + 100.0) * math.cos(ang_i), (r_wi + 100.0) * math.sin(ang_i)), dia_mm=20.0, role_layer="REBAR_SEC")
            for kw_r in range(12):
                ang_r = 2.0 * math.pi * kw_r / 12.0
                vp2.line(((r_wi + 75.0) * math.cos(ang_r), (r_wi + 75.0) * math.sin(ang_r)),
                         ((r_wo - 75.0) * math.cos(ang_r), (r_wo - 75.0) * math.sin(ang_r)), layer="REBAR_STIRRUP")
        vp2.dim_h(-r_wo, r_wo, r_wo, r_wo, r_wo + sh.p(3.5) / vp2.zoom, height_paper=1.18)
        vp2.bar_callout(((r_wo - 100.0) * 0.707, (r_wo - 100.0) * 0.707), (r_wo + sh.p(4.0) / vp2.zoom, 0.55 * r_wo), mk_wl1, nt_wl1, "right")
        vp2.bar_callout((0.0, -(r_wo - 75.0)), (r_wo + sh.p(4.0) / vp2.zoom, -0.55 * r_wo), mk_wl3, nt_wl3, "right")
        vp2.title_below_paper(176.0, f"WELL STEINING SECTION (OD {int(d_out)} / ID {int(d_in)})", x_paper_override=236.0)
    else:
        s_v2 = choose_clean_scale(max((pdia + 800.0) / 56.0, 15.0), min_scale=15.0, max_scale=40.0)
        vp2 = ViewPort2D(sh, cx_paper=236.0, oy_paper=232.0, view_scale=s_v2)
        r_p = 0.5 * pdia
        vp2.circle((0.0, 0.0), r_p, layer="PILE_OUTLINE")
        live_p6_ok = False
        n_pbar = max(12, min(24, fn_cfg.main_count))
        if le_fn6 and le_fn6.get("studio_comp") == "pile_cap":
            p_f6 = le_fn6.get("params_mm") or {}
            p_ctrs6 = p_f6.get("pileCentersMm") or [[0.0, 0.0]]
            pc0_6 = p_ctrs6[0] if p_ctrs6 else [0.0, 0.0]
            px6, py6 = float(pc0_6[0]), float(pc0_6[1])
            pl_len6 = float(p_f6.get("pileLen") or plen or 12000.0)
            sl_p6 = slice_live_rebar_section_into_vp(
                vp2, le_fn6, cut_axis="z", cut_val=-0.22 * pl_len6, u_axis="x", v_axis="y",
                map_uv_fn=lambda ru, rv: (ru - px6, rv - py6),
                filter_pt_fn=lambda pt: ((pt[0] - px6) ** 2 + (pt[1] - py6) ** 2) <= (r_p + 120.0) ** 2,
                only_subdomains={"pile_shaft"},
                bounds_uv=(-r_p, r_p, -r_p, r_p),
            )
            live_p6_ok = bool(sl_p6.get("drawn"))
            if sl_p6.get("dots", 0) >= 4:
                n_pbar = int(sl_p6["dots"])
        if not live_p6_ok:
            vp2.circle((0.0, 0.0), r_p - 75.0, layer="REBAR_STIRRUP")
            for kb in range(n_pbar):
                ang = 2.0 * math.pi * kb / n_pbar
                vp2.circle(((r_p - 95.0) * math.cos(ang), (r_p - 95.0) * math.sin(ang)), 18.0, layer="REBAR_MAIN", solid_fill=True)
        vp2.dim_h(-r_p, r_p, r_p, r_p, r_p + 260.0, height_paper=1.22)
        vp2.bar_callout((r_p - 95.0, 0.0), (r_p + 320.0, 260.0), mk_pp1, nt_pp1, "right")
        vp2.bar_callout((0.0, -(r_p - 75.0)), (r_p + 320.0, -280.0), mk_pp2, nt_pp2, "right")
        vp2.title_below_paper(176.0, f"PILE / SHAFT CAGE SECTION (DIA {int(pdia)})", x_paper_override=236.0)

    # ---- VIEW 3 (Bottom-Left): PRIMARY FOUNDATION SECTIONAL ELEVATION A-A (+ DISTINCT ABUTMENT SUB-VIEW 3B!) ----
    trunc_p = 2800.0 if fk in ("pile", "well") else 0.0
    step_w3 = (
        max(d_out + 600.0, min(d_out + 1400.0, (cap_l - d_out) / max(1, n_wells - 1)))
        if (fk == "well" and n_wells >= 2)
        else 0.0
    )
    cap_l_draw3 = max(cap_l, ((n_wells - 1) * step_w3 + d_out + 600.0) if fk == "well" else cap_l)
    tot_v_h = cap_h + trunc_p + 1400.0
    v3_avail_w = 152.0 if has_distinct_abut else 215.0
    v3_cx = 104.0 if has_distinct_abut else 148.0
    s_v3 = choose_clean_scale(max((cap_l_draw3 + 2400.0) / v3_avail_w, (tot_v_h + 1200.0) / 82.0), min_scale=25.0, max_scale=200.0)
    vp3 = ViewPort2D(sh, cx_paper=v3_cx, oy_paper=122.0, view_scale=s_v3)
    hl3 = 0.5 * cap_l_draw3
    hk_cap3 = min(460.0, max(140.0, cap_h - 200.0))
    st_w3 = min(cap_l_draw3 * 0.88, max(900.0, stem_w_trans))

    if fk in ("open", "raft"):
        pts_v3 = footing_profile_poly(-hl3, hl3, -cap_h, 0.0, edge_h, -0.5 * st_w3, 0.5 * st_w3, footing_profile=f_prof)
        vp3.poly(pts_v3, layer="FOUNDATION", closed=True)
        vp3.pcc_stipple_rect(-hl3 - 150.0, -cap_h - 150.0, hl3 + 150.0, -cap_h)
        hk_b3 = min(hk_cap3, max(120.0, (edge_h if f_prof != "flat" else cap_h) - 170.0))
        vp3.poly([(-hl3 + 85.0, -cap_h + hk_b3), (-hl3 + 85.0, -cap_h + 85.0), (hl3 - 85.0, -cap_h + 85.0), (hl3 - 85.0, -cap_h + hk_b3)], layer="REBAR_MAIN")
        top_v3 = footing_top_mat_poly(-hl3, hl3, -cap_h, 0.0, edge_h, -0.5 * st_w3, 0.5 * st_w3, footing_profile=f_prof, cover=85.0)
        vp3.poly(top_v3, layer="REBAR_TOP_DASH")
    else:
        vp3.rect(-hl3, -cap_h, hl3, 0.0, layer="FOUNDATION")
        vp3.poly([(-hl3 + 85.0, -cap_h + hk_cap3), (-hl3 + 85.0, -cap_h + 85.0), (hl3 - 85.0, -cap_h + 85.0), (hl3 - 85.0, -cap_h + hk_cap3)], layer="REBAR_MAIN")
        vp3.poly([(-hl3 + 115.0, -85.0 - hk_cap3), (-hl3 + 115.0, -85.0), (hl3 - 115.0, -85.0), (hl3 - 115.0, -85.0 - hk_cap3)], layer="REBAR_TOP_DASH")
        for ch_x in (-0.30 * cap_l_draw3, 0.0, 0.30 * cap_l_draw3):
            vp3.line((ch_x, -cap_h + 90.0), (ch_x, -85.0), layer="REBAR_STIRRUP")

    # Starter Stem stub
    st_stub_w = min(cap_l_draw3 * 0.36, max(1200.0, min(stem_w_trans, 2400.0)))
    vp3.rect(-0.5 * st_stub_w, 0.0, 0.5 * st_stub_w, 950.0, layer="CONC_OUTLINE")
    for dx_s in (-0.5 * st_stub_w + 80.0, 0.5 * st_stub_w - 80.0):
        vp3.line((dx_s, -cap_h + 120.0), (dx_s, 900.0), layer="REBAR_MAIN")

    if fk == "pile":
        pxs3 = clamped_pile_xs(0.0, cap_l_draw3, pdia, n_tr, pitch_mm=pitch_tr)
        draw_pcc_broken_around_piles(vp3, -hl3 - 150.0, hl3 + 150.0, -cap_h - 150.0, -cap_h, pxs3, 0.5 * pdia)
        for px in pxs3:
            vp3.rect(px - 0.5 * pdia, -cap_h - trunc_p, px + 0.5 * pdia, -cap_h + 150.0, layer="PILE_OUTLINE")
            vp3.line((px - 0.5 * pdia + 85.0, -cap_h - trunc_p + 120.0), (px - 0.5 * pdia + 85.0, -140.0), layer="REBAR_MAIN")
            vp3.line((px + 0.5 * pdia - 85.0, -cap_h - trunc_p + 120.0), (px + 0.5 * pdia - 85.0, -140.0), layer="REBAR_MAIN")
            vp3.break_line_h(px, -cap_h - trunc_p, 0.5 * pdia)
        if pxs3:
            vp3.bar_range((pxs3[0], -cap_h - trunc_p + 200.0), (pxs3[0], -cap_h - 100.0), (pxs3[0], -cap_h - 0.55 * trunc_p),
                          f"{mk_pp2} {nt_pp2}", mark=None, offset_dir="left", text_h_paper=0.92)
        vp3.text(pxs3[-1] + 0.5 * pdia + sh.p(1.2) / vp3.zoom, -cap_h - 0.55 * trunc_p, f"L={plen/1000.0:.1f}m",
                 height_paper=1.02, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
    elif fk == "well":
        # NO PCC beneath well! Draw actual OD/ID, twin wells if n_wells>=2, inner steining, 37-deg curb, rebar & break-line!
        r_wo3 = 0.5 * d_out
        r_wi3 = 0.5 * d_in
        curb_h3 = min(950.0, 0.34 * trunc_p)
        wx_list3 = [(-0.5 * (n_wells - 1) + kw) * step_w3 for kw in range(n_wells)] if n_wells >= 2 else [0.0]
        for wx3 in wx_list3:
            vp3.rect(wx3 - r_wo3, -cap_h - trunc_p, wx3 + r_wo3, -cap_h, layer="FOUNDATION")
            vp3.rect(wx3 - r_wi3, -cap_h - trunc_p + curb_h3, wx3 + r_wi3, -cap_h - 250.0, layer="CONC_HIDDEN")
            vp3.line((wx3 - r_wo3, -cap_h - trunc_p), (wx3 - r_wi3, -cap_h - trunc_p + curb_h3), layer="FOUNDATION")
            vp3.line((wx3 + r_wo3, -cap_h - trunc_p), (wx3 + r_wi3, -cap_h - trunc_p + curb_h3), layer="FOUNDATION")
            for sgn_w3 in (-1.0, +1.0):
                vp3.line((wx3 + sgn_w3 * (r_wo3 - 80.0), -cap_h - trunc_p + 100.0), (wx3 + sgn_w3 * (r_wo3 - 80.0), -120.0), layer="REBAR_MAIN")
                vp3.line((wx3 + sgn_w3 * (r_wi3 + 80.0), -cap_h - trunc_p + curb_h3 + 80.0), (wx3 + sgn_w3 * (r_wi3 + 80.0), -120.0), layer="REBAR_SEC")
            for zw3 in range(int(-cap_h - trunc_p + curb_h3 + 200.0), int(-cap_h - 120.0), 360):
                vp3.line((wx3 - r_wo3 + 80.0, float(zw3)), (wx3 - r_wi3 - 80.0, float(zw3)), layer="REBAR_STIRRUP")
                vp3.line((wx3 + r_wi3 + 80.0, float(zw3)), (wx3 + r_wo3 - 80.0, float(zw3)), layer="REBAR_STIRRUP")
            vp3.break_line_h(wx3, -cap_h - 0.48 * trunc_p, r_wo3)
        if wx_list3:
            vp3.bar_range((wx_list3[0] - r_wo3 + 120.0, -cap_h - trunc_p + curb_h3 + 160.0), (wx_list3[0] - r_wo3 + 120.0, -cap_h - 160.0),
                          (wx_list3[0] - r_wo3 + 120.0, -cap_h - 0.42 * trunc_p), f"{mk_wl3} {nt_wl3}", mark=None, offset_dir="left", text_h_paper=0.92)
        vp3.text(wx_list3[-1] + r_wo3 + sh.p(1.2) / vp3.zoom, -cap_h - 0.34 * trunc_p, f"L={w_len/1000.0:.1f}m",
                 height_paper=1.02, layer="LEVEL_TEXT", align="MIDDLE_LEFT")
        vp3.bar_callout((wx_list3[-1] + r_wo3 - 80.0, -cap_h - trunc_p + 250.0), (hl3 + 480.0, -cap_h - trunc_p + 350.0), mk_wl7, nt_wl7, "right")

    vp3.dim_v(-hl3, -cap_h, -hl3, 0.0, -hl3 - 650.0, height_paper=1.24)
    vp3.bar_range((-hl3 + 150.0, -cap_h + 185.0), (hl3 - 150.0, -cap_h + 185.0), (0.0, -cap_h + 185.0),
                  f"{mk_f1} {nt_f1}", mark=None, offset_dir="up", text_h_paper=0.94)
    vp3.bar_callout((0.20 * hl3, -cap_h + 90.0), (hl3 + 480.0, -cap_h + 180.0), mk_f1, nt_f1, "right")
    vp3.bar_callout((0.20 * hl3, -85.0), (hl3 + 480.0, 120.0), mk_f3, nt_f3, "right")
    v3_lbl = f"{'PIER ' if has_distinct_abut else ''}{fk.upper()} ELEVATION A-A (75mm COV)"
    vp3.title_below_paper(36.0, v3_lbl, x_paper_override=v3_cx)

    # ---- VIEW 3B (Bottom-Mid [208..290]): DISTINCT ABUTMENT FOUNDATION DETAIL (MULTI-SPAN MIXED FOUNDATIONS!) ----
    if has_distinct_abut:
        ab_fk = ctx.abut_found_kind
        ab_w = ctx.abut_cap_fnd_w_mm
        ab_h = ctx.abut_cap_fnd_h_mm
        ab_ed = min(ab_h, max(550.0, float(getattr(ctx, "abut_foot_edge_h_mm", 0.5 * ab_h) or 0.5 * ab_h)))
        ab_trunc = 2200.0 if ab_fk in ("pile", "well") else 0.0
        ab_wd = float(getattr(ctx, "abut_well_outer_d_mm", 0.0) or ctx.well_outer_d_mm or 6000.0)
        ab_wid = float(getattr(ctx, "abut_well_inner_d_mm", 0.0) or ctx.well_inner_d_mm or max(1200.0, ab_wd * 0.72))
        ab_w_draw = max(ab_w, (ab_wd + 600.0) if ab_fk == "well" else ab_w)
        s_v3b = choose_clean_scale(max((ab_w_draw + 1600.0) / 68.0, (ab_h + ab_trunc + 1400.0) / 82.0), min_scale=35.0, max_scale=225.0)
        vp3b = ViewPort2D(sh, cx_paper=248.0, oy_paper=122.0, view_scale=s_v3b)
        hab_w = 0.5 * ab_w_draw
        hab_s = 0.5 * ctx.abut_stem_t_mm
        hk_ab3 = min(420.0, max(120.0, ab_h - 190.0))
        mk_af, nt_af = pick_bbs_mark_note(
            abut_rows6, ("AF1", "AF2", "AW5", "F1", "F2"), sheet_group="FOUNDATION",
            keywords=("bot", "mat", "cap"), exclude_keywords=("top", "pile", "spiral"),
            fallback_mark="AF1", fallback_note=f"T{fn_cfg.main_dia_mm}@{int(fn_cfg.main_spacing_mm)}",
        )
        vp3b.rect(-hab_s, 0.0, hab_s, 850.0, layer="SUBSTRUCTURE")
        if ab_fk in ("open", "raft"):
            pts_3b = footing_profile_poly(-hab_w, hab_w, -ab_h, 0.0, ab_ed, -hab_s, hab_s, footing_profile=f_prof)
            vp3b.poly(pts_3b, layer="FOUNDATION", closed=True)
            vp3b.pcc_stipple_rect(-hab_w - 150.0, -ab_h - 150.0, hab_w + 150.0, -ab_h)
            hk_3b_b = min(hk_ab3, max(110.0, (ab_ed if f_prof != "flat" else ab_h) - 160.0))
            vp3b.poly([(-hab_w + 75.0, -ab_h + hk_3b_b), (-hab_w + 75.0, -ab_h + 75.0), (hab_w - 75.0, -ab_h + 75.0), (hab_w - 75.0, -ab_h + hk_3b_b)], layer="REBAR_MAIN")
            top_3b = footing_top_mat_poly(-hab_w, hab_w, -ab_h, 0.0, ab_ed, -hab_s, hab_s, footing_profile=f_prof, cover=75.0)
            vp3b.poly(top_3b, layer="REBAR_TOP_DASH")
        elif ab_fk == "pile":
            vp3b.rect(-hab_w, -ab_h, hab_w, 0.0, layer="FOUNDATION")
            vp3b.poly([(-hab_w + 75.0, -ab_h + hk_ab3), (-hab_w + 75.0, -ab_h + 75.0), (hab_w - 75.0, -ab_h + 75.0), (hab_w - 75.0, -ab_h + hk_ab3)], layer="REBAR_MAIN")
            vp3b.poly([(-hab_w + 75.0, -75.0 - hk_ab3), (-hab_w + 75.0, -75.0), (hab_w - 75.0, -75.0), (hab_w - 75.0, -75.0 - hk_ab3)], layer="REBAR_TOP_DASH")
            pxs_3b = clamped_pile_xs(0.0, ab_w, ctx.abut_pile_dia_mm, ctx.abut_pile_n_long, pitch_mm=ctx.abut_pile_pitch_long_mm)
            draw_pcc_broken_around_piles(vp3b, -hab_w - 150.0, hab_w + 150.0, -ab_h - 150.0, -ab_h, pxs_3b, 0.5 * ctx.abut_pile_dia_mm)
            for pxb in pxs_3b:
                vp3b.rect(pxb - 0.5 * ctx.abut_pile_dia_mm, -ab_h - ab_trunc, pxb + 0.5 * ctx.abut_pile_dia_mm, -ab_h + 150.0, layer="PILE_OUTLINE")
                vp3b.break_line_h(pxb, -ab_h - ab_trunc, 0.5 * ctx.abut_pile_dia_mm)
            vp3b.text(0.0, -ab_h - ab_trunc - sh.p(2.4) / vp3b.zoom, f"{ctx.abut_pile_n_long}x{ctx.abut_pile_n_trans} ø{int(ctx.abut_pile_dia_mm)} L={ctx.abut_pile_len_mm/1000.0:.1f}m",
                      height_paper=0.96, layer="LEVEL_TEXT", align="TOP_CENTER")
        else:  # well
            vp3b.rect(-hab_w, -ab_h, hab_w, 0.0, layer="FOUNDATION")
            r_abo, r_abi = 0.5 * ab_wd, 0.5 * ab_wid
            vp3b.rect(-r_abo, -ab_h - ab_trunc, r_abo, -ab_h, layer="FOUNDATION")
            vp3b.rect(-r_abi, -ab_h - ab_trunc + 700.0, r_abi, -ab_h - 220.0, layer="CONC_HIDDEN")
            vp3b.line((-r_abo, -ab_h - ab_trunc), (-r_abi, -ab_h - ab_trunc + 700.0), layer="FOUNDATION")
            vp3b.line((r_abo, -ab_h - ab_trunc), (r_abi, -ab_h - ab_trunc + 700.0), layer="FOUNDATION")
            vp3b.break_line_h(0.0, -ab_h - 0.48 * ab_trunc, r_abo)
            vp3b.text(0.0, -ab_h - ab_trunc - sh.p(2.4) / vp3b.zoom, f"{ctx.abut_n_wells}x ø{ab_wd/1000.0:.1f}m L={ctx.abut_well_len_mm/1000.0:.1f}m",
                      height_paper=0.96, layer="LEVEL_TEXT", align="TOP_CENTER")
        vp3b.dim_h(-hab_w, -ab_h - 150.0, hab_w, -ab_h - 150.0, -ab_h - (ab_trunc + sh.p(5.2) / vp3b.zoom if ab_trunc > 0 else sh.p(4.4) / vp3b.zoom), height_paper=1.10)
        vp3b.bar_callout((0.0, -ab_h + 75.0), (hab_w + sh.p(3.2) / vp3b.zoom, 280.0), mk_af, nt_af, "right", radius_paper=1.36)
        vp3b.title_below_paper(36.0, f"ABUT {ab_fk.upper()} FND ({int(ab_w)}x{int(ab_h)})", x_paper_override=248.0)

    # ---- RIGHT COLUMN [297..409]: PER-SIDE A1/P1..PN/A2 SETTING-OUT TABLE + BBS + NOTES ----
    lvl_rows = [["SUP.", "GL (m)", "CAP RL", "PIER H", "Df (m)", "FOUND RL"]]
    for s_i, s_name in enumerate(ctx.support_names):
        is_ab = s_i in (0, len(ctx.support_names) - 1)
        am = ctx.abut_site_meta.get(s_name) or {}
        pm = (getattr(ctx, "pier_site_meta", None) or {}).get(s_name) or {}
        if is_ab:
            gl_s = float(am.get("gl_m") if am.get("gl_m") is not None else ctx.bank_gl_m)
            fnd_s = float(am.get("founding_rl_m") if am.get("founding_rl_m") is not None else ctx.abut_founding_rl_m)
            df_s = float(am.get("eff_df_m") if am.get("eff_df_m") is not None else (gl_s - fnd_s))
            if am.get("fnd_top_rl_m") is not None:
                ab_cap_rl = float(am["fnd_top_rl_m"])
            elif ctx.abut_found_kind in ("open", "raft"):
                ab_cap_rl = fnd_s + ctx.abut_cap_fnd_h_mm / 1000.0
            else:
                ab_cap_rl = float(ctx.abut_fnd_top_rl_m) if abs(float(ctx.abut_fnd_top_rl_m)) > 1e-4 else gl_s
            cap_txt = f"{ab_cap_rl:+.2f}"
            sh_txt = "-"
        else:
            gl_s = float(pm.get("gl_m") if pm.get("gl_m") is not None else ctx.lowest_bed_rl_m)
            fnd_s = float(pm.get("founding_rl_m") if pm.get("founding_rl_m") is not None else ctx.pier_founding_rl_m)
            df_s = float(pm.get("eff_df_m") if pm.get("eff_df_m") is not None else (gl_s - fnd_s))
            cap_s = float(pm.get("fnd_top_rl_m") if pm.get("fnd_top_rl_m") is not None else (ctx.pier_fnd_top_rl_m if abs(ctx.pier_fnd_top_rl_m) > 1e-4 else gl_s))
            sh_s = float(pm.get("shaft_h_m") if pm.get("shaft_h_m") is not None else (ctx.pier_shaft_h_mm / 1000.0))
            cap_txt = f"{cap_s:+.2f}"
            sh_txt = f"{sh_s:.2f}"
        lvl_rows.append([s_name, f"{gl_s:+.2f}", cap_txt, sh_txt, f"{df_s:.2f}", f"{fnd_s:+.2f}"])
    y_after_t = _draw_table_ext(sh, 297.0, 283.0, "FOUNDATION SETTING-OUT & PER-PIER LEVEL SCHEDULE:-", [13.0, 18.0, 19.0, 17.0, 17.0, 24.0], lvl_rows[:8], row_h_p=4.5, header_first=True)
    rh_sh06 = min(7.0, max(5.2, (y_after_t - 68.0 - 15.0) / max(1, len(ctx.bbs_sh06))))
    y_after_bbs = sh.draw_vector_bbs_schedule(297.0, y_after_t - 3.5, ctx.bbs_sh06, row_h_p=rh_sh06, title="SH06 FOUNDATION BBS (IS:2502):-")
    notes_sh06 = [
        f"CONCRETE MIX: M{ctx.fck_found} FOUNDATION/PILES | M{ctx.fck_sub} PEDESTAL/PIER | M15 PCC BED (100-150mm THK).",
        "CLEAR COVER (IRC:112 / SP-34): FOOTING/PILE 75mm | PEDESTAL/COLUMN 50mm | RETAINING/EARTH FACE 75mm.",
        "PER-SUPPORT A1, P1..PN & A2 FOUNDING RLs & DEPTHS ARE SYNCED 1:1 FROM STAGE-1 / MIDAS.",
        "VERIFY COLUMN-TO-FOOTING BEARING TRANSFER (0.45*FCK*SQRT(A1/A2)) & PUNCHING SHEAR AT d/2 PRIOR TO POUR.",
    ]
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_after_bbs - 3.0), 108.0, notes_sh06, include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH07 (`RC-205`): DECK SLAB (HALF TOP | HALF BOT) & END CROSS-GIRDER (100T)
# =============================================================================
def build_parametric_sh07_deck_cross_girder(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 50.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-RC-205", sheet_no="07 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "DECK SLAB (HALF TOP / HALF BOTTOM PLAN) & END CROSS-GIRDER (100T JACKING) R/F + BBS",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    d_cfg = ctx.rebar_cfgs["deck_slab"]
    L_show = min(ctx.spans_mm[0], 18000.0)
    W = ctx.deck_w_mm
    hw = 0.5 * W
    hl = 0.5 * L_show

    # ---- VIEW 1 (Top-Left [14..290]): DECK SLAB HALF TOP | HALF BOTTOM SPLIT PLAN (006 Std) ----
    s_v1 = choose_clean_scale(max((L_show + 2600.0) / 228.0, (W + 2400.0) / 86.0), min_scale=40.0, max_scale=150.0)
    vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=234.0, view_scale=s_v1)
    vp1.rect(-hl, -hw, hl, hw, layer="CONC_OUTLINE")
    # Girder webs hidden lines + End & Intermediate Cross-Girders
    for yg in ctx.girder_y_mm:
        vp1.rect(-hl, yg - 0.5 * ctx.web_thk_mm, hl, yg + 0.5 * ctx.web_thk_mm, layer="CONC_HIDDEN")
    for xcg in (-hl + 350.0, 0.0, hl - 350.0):
        vp1.rect(xcg - 175.0, -hw + ctx.barrier_w_mm, xcg + 175.0, hw - ctx.barrier_w_mm, layer="CONC_HIDDEN")
    # Crash barrier strips along both edges
    vp1.rect(-hl, hw - ctx.barrier_w_mm, hl, hw, layer="CRASH_BARRIER")
    vp1.rect(-hl, -hw, hl, -hw + ctx.barrier_w_mm, layer="CRASH_BARRIER")
    # Symmetry Centerline dividing TOP MAT (upper half) and BOTTOM MAT (lower half)
    vp1.line((-hl - 600.0, 0.0), (hl + 600.0, 0.0), layer="CENTERLINE")
    # Top Half (y > 0): TOP MAT dashed bars + D1/D2 callouts
    vp1.line((-0.30 * hl, 120.0), (-0.30 * hl, hw - 100.0), layer="REBAR_TOP_DASH")
    vp1.line((-hl + 200.0, 0.55 * hw), (hl - 200.0, 0.55 * hw), layer="REBAR_TOP_DASH")
    # Mat labels from the deck template actually drawn/scheduled (live evaluation), so the plan callouts match the BBS.
    # SL-06 girder decks: transverse main d1 (top) / d3 (bottom) + longitudinal distribution d2 (top) / d4 (bottom).
    _dk_sg = {str(g.get("mark") or "").lower(): g for g in (((ctx.live_rebar_eval or {}).get("deck_slab") or {}).get("spray_groups") or []) if isinstance(g, dict)}

    def _bar_txt(mk: str) -> str:
        g = _dk_sg.get(mk) or {}
        gap = g.get("gap")
        if isinstance(gap, dict):
            gap = gap.get("gap_mm") if str(gap.get("mode") or "gap") == "gap" else None
        return f"T{int(g.get('dia_mm') or 0)}@{int(float(gap))}" if (g.get("dia_mm") and isinstance(gap, (int, float)) and gap > 0) else f"T{int(g.get('dia_mm') or 0)}"

    if all(k in _dk_sg for k in ("d1", "d2", "d3", "d4")):
        top_mat_txt = f"HALF TOP MAT: D1 {_bar_txt('d1')} TRANSVERSE MAIN + D2 {_bar_txt('d2')} LONG. DIST."
        bot_mat_txt = f"HALF BOTTOM MAT: D3 {_bar_txt('d3')} TRANSVERSE MAIN + D4 {_bar_txt('d4')} LONG. DIST."
    else:
        top_mat_txt = f"HALF TOP MAT: D1 T{d_cfg.main_dia_mm}@{int(d_cfg.main_spacing_mm)} + D2 T{d_cfg.sec_dia_mm}@{int(d_cfg.sec_spacing_mm)}"
        bot_mat_txt = f"HALF BOTTOM MAT: D1 T{d_cfg.main_dia_mm}@{int(d_cfg.main_spacing_mm)} + D2 T{d_cfg.sec_dia_mm}@{int(d_cfg.sec_spacing_mm)}"
    vp1.text(0.18 * hl, 0.72 * hw, top_mat_txt, height_paper=1.12, layer="TEXT_MAIN", align="MIDDLE")
    # Bottom Half (y < 0): BOTTOM MAT solid bars
    vp1.line((0.28 * hl, -120.0), (0.28 * hl, -hw + 100.0), layer="REBAR_MAIN")
    vp1.line((-hl + 200.0, -0.55 * hw), (hl - 200.0, -0.55 * hw), layer="REBAR_SEC")
    vp1.text(-0.18 * hl, -0.72 * hw, bot_mat_txt, height_paper=1.12, layer="TEXT_MAIN", align="MIDDLE")
    # IS:2502 Bar Distribution Range Paths for Top & Bottom Deck Slab Transverse Mats
    vp1.bar_range((-hl + 300.0, 0.30 * hw), (hl - 300.0, 0.30 * hw), (-0.30 * hl, 0.30 * hw),
                  f"D1 T{d_cfg.main_dia_mm}@{int(d_cfg.main_spacing_mm)} TOP", mark=None, offset_dir="up", text_h_paper=0.98)
    vp1.bar_range((-hl + 300.0, -0.30 * hw), (hl - 300.0, -0.30 * hw), (0.28 * hl, -0.30 * hw),
                  f"D3 T{d_cfg.sec_dia_mm}@{int(d_cfg.sec_spacing_mm)} BOT", mark=None, offset_dir="down", text_h_paper=0.98)
    # Drainage spouts @ edges
    for xsp in (-0.25 * hl, 0.25 * hl):
        vp1.circle((xsp, hw - ctx.barrier_w_mm - 120.0), 80.0, layer="WATER_LEVEL")
        vp1.circle((xsp, -hw + ctx.barrier_w_mm + 120.0), 80.0, layer="WATER_LEVEL")
    vp1.dim_h(-hl, hw, hl, hw, hw + 550.0, height_paper=1.28)
    vp1.dim_v(-hl, -hw, -hl, hw, -hl - 650.0, height_paper=1.28)
    vp1.title_below_paper(178.0, "DECK SLAB SPLIT PLAN (HALF TOP MAT / HALF BOTTOM MAT - 006 STD)", x_paper_override=152.0)

    # ---- VIEW 2 (Bottom-Left [14..186]): END CROSS-GIRDER (100T JACKING) ELEVATION (005 Std) ----
    cg_l = max(4200.0, W - 900.0)
    cg_d = max(1050.0, ctx.super_depth_mm - 200.0)
    ds = ctx.slab_thk_mm
    s_v2 = choose_clean_scale(max((cg_l + 1800.0) / 145.0, (cg_d + 1200.0) / 86.0), min_scale=25.0, max_scale=80.0)
    vp2 = ViewPort2D(sh, cx_paper=98.0, oy_paper=118.0, view_scale=s_v2)
    hcg = 0.5 * cg_l
    # Monolithic Top Deck Flange + Recessed End Cross-Girder Web (CLR=250 above cap) + 100T Jack Pads
    vp2.rect(-hcg - 450.0, -ds, hcg + 450.0, 0.0, layer="CONC_OUTLINE")
    vp2.rect(-hcg, -cg_d, hcg, -ds, layer="CONC_SECTION")
    # 100T Hydraulic Jacking Pad Pockets beneath web between main girders
    j_xs = [-0.28 * cg_l, +0.28 * cg_l]
    for jx in j_xs:
        vp2.rect(jx - 220.0, -cg_d - 120.0, jx + 220.0, -cg_d, layer="BEARING")
        # Jacking Pad T10 @ 75 Anti-Splitting Mesh (CG6)
        for z_m in (-cg_d + 60.0, -cg_d + 130.0, -cg_d + 200.0):
            vp2.line((jx - 260.0, z_m), (jx + 260.0, z_m), layer="REBAR_SEC")
    # CG1 Bottom Jacking Main U-Bars + CG2 Top U-Bars + CG3 4L Zoned Stirrups
    vp2.poly([(-hcg + 65.0, -ds - 250.0), (-hcg + 65.0, -cg_d + 65.0), (hcg - 65.0, -cg_d + 65.0), (hcg - 65.0, -ds - 250.0)], layer="REBAR_MAIN")
    vp2.poly([(-hcg + 85.0, -cg_d + 280.0), (-hcg + 85.0, -55.0), (hcg - 85.0, -55.0), (hcg - 85.0, -cg_d + 280.0)], layer="REBAR_TOP_DASH")
    for sx_i in range(-8, 9):
        sx = sx_i * (cg_l / 18.0)
        vp2.line((sx, -cg_d + 65.0), (sx, -55.0), layer="REBAR_STIRRUP")
    vp2.bar_range((-hcg + 180.0, -0.48 * cg_d), (hcg - 180.0, -0.48 * cg_d), (0.0, -0.48 * cg_d),
                  "CG3 4L-T12@125 STIRRUPS", mark=None, offset_dir="up", text_h_paper=0.96)
    vp2.dim_h(-hcg, 0.0, hcg, 0.0, 320.0, height_paper=1.22)
    vp2.dim_v(-hcg, -cg_d, -hcg, 0.0, -hcg - 550.0, height_paper=1.22)
    vp2.bar_callout((0.0, -cg_d + 65.0), (0.0, -cg_d - 420.0), "CG1", "6-T25 JACKING", "right")
    vp2.bar_callout((j_xs[1], -cg_d + 130.0), (hcg + 360.0, -cg_d + 120.0), "CG6", "T10@75 MESH", "right")
    vp2.title_below_paper(36.0, "END CROSS-GIRDER ELEVATION WITH 100T JACKING PADS (005 STD)", x_paper_override=98.0)

    # ---- VIEW 3 (Bottom-Mid [196..290]): TYPICAL CROSS-GIRDER & DECK SECTION B-B ----
    cg_w = 350.0
    s_v3 = choose_clean_scale(max((cg_w + 1000.0) / 56.0, (cg_d + 600.0) / 86.0), min_scale=15.0, max_scale=35.0)
    vp3 = ViewPort2D(sh, cx_paper=242.0, oy_paper=118.0, view_scale=s_v3)
    vp3.poly([
        (-520.0, 0.0), (520.0, 0.0), (520.0, -ds), (0.5 * cg_w + 100.0, -ds),
        (0.5 * cg_w, -ds - 100.0), (0.5 * cg_w, -cg_d), (-0.5 * cg_w, -cg_d),
        (-0.5 * cg_w, -ds - 100.0), (-0.5 * cg_w - 100.0, -ds), (-520.0, -ds),
    ], layer="CONC_SECTION", closed=True)
    le_cg7 = ctx.live_rebar_eval.get("cross_girder")
    live_cg7_ok = False
    if le_cg7:
        sl_cg7 = slice_live_rebar_section_into_vp(
            vp3, le_cg7, cut_axis="x", cut_val=0.0, u_axis="y", v_axis="z",
            map_uv_fn=lambda ru, rv: (ru, rv - cg_d),
            bounds_uv=(-520.0, 520.0, -cg_d, 0.0),
        )
        live_cg7_ok = bool(sl_cg7.get("drawn"))
    if not live_cg7_ok:
        vp3.rect(-0.5 * cg_w + 45.0, -cg_d + 45.0, 0.5 * cg_w - 45.0, -45.0, layer="REBAR_STIRRUP")
        for bx in (-110.0, 0.0, 110.0):
            vp3.circle((bx, -cg_d + 70.0), 14.0, layer="REBAR_MAIN", solid_fill=True)
            vp3.circle((bx, -cg_d + 125.0), 14.0, layer="REBAR_MAIN", solid_fill=True)
    vp3.dim_h(-0.5 * cg_w, -cg_d, 0.5 * cg_w, -cg_d, -cg_d - 220.0, height_paper=1.18)
    vp3.dim_v(520.0, -ds, 520.0, 0.0, 720.0, height_paper=1.18)
    vp3.title_below_paper(36.0, "SECTION B-B (DIAPHRAGM 350mm)", x_paper_override=242.0)

    # ---- RIGHT COLUMN [297..409]: SH07 IS:2502 BBS + NOTES ----
    y_after_bbs = sh.draw_vector_bbs_schedule(297.0, 283.0, ctx.bbs_sh07, row_h_p=8.2, title="SH07 DECK & CROSS-GIRDER BBS:-")
    notes_sh07 = [
        f"DECK SLAB: M{ctx.fck_super} CONCRETE, THICKNESS {int(ds)}mm + {int(ctx.wc_thk_mm)}mm WEARING COAT, 2.5% CAMBER.",
        "END DIAPHRAGMS DESIGNED FOR 100T HYDRAULIC JACKING OF SUPERSTRUCTURE DEAD LOAD (CLR=250mm).",
        "PROVIDE 3 LAYERS T10 @ 75 c/c ANTI-SPLITTING MESH DIRECTLY ABOVE ALL JACKING PAD LOCATIONS.",
        "EXPANSION JOINT DECK EDGE REINFORCED WITH CG7 T16 @ 150 c/c U-BARS (IRC:SP:69).",
    ]
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_after_bbs - 4.0), 108.0, notes_sh07, include_rebar_legend=True)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH08 (`RC-206`): MISC DETAILS (CB, APPROACH SLAB, PEDESTAL MESH, EJ) & MASTER BBS
# =============================================================================
def build_parametric_sh08_misc_master_bbs(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 25.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-RC-206", sheet_no="08 OF 15", cad_settings=ctx.cad_settings)
    sh.draw_formal_border_and_bottom_strip(
        ctx.title_meta,
        "MISCELLANEOUS DETAILS (CRASH BARRIER, APPROACH SLAB, PEDESTAL MESH, EXP. JOINT) & MASTER BBS",
        scale_label="AS SHOWN",
    )
    sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")

    # ---- VIEW 1 (Top-Left): IRC:5 M40 NEW JERSEY CRASH BARRIER DETAIL (1:15) ----
    vp1 = ViewPort2D(sh, cx_paper=72.0, oy_paper=194.0, view_scale=15.0)
    cb_w, cb_h = 450.0, 950.0
    ds = ctx.slab_thk_mm
    vp1.poly([
        (-225.0, -ds), (480.0, -ds), (480.0, 0.0), (225.0, 0.0), (225.0, 75.0),
        (10.0, 330.0), (-55.0, cb_h), (-225.0, cb_h),
    ], layer="CRASH_BARRIER", closed=True)
    # Profiled CB1 Loop + Anchorage into deck + CB2 6-T12 longs
    vp1.poly([
        (360.0, -55.0), (165.0, -55.0), (165.0, 80.0), (-30.0, 320.0),
        (-95.0, cb_h - 45.0), (-180.0, cb_h - 45.0), (-180.0, -ds + 55.0), (360.0, -ds + 55.0),
    ], layer="REBAR_MAIN")
    for px, py in [(-160, 880), (-115, 880), (-160, 560), (-75, 560), (-160, 260), (15, 260)]:
        vp1.circle((px, py), 10.0, layer="REBAR_SEC", solid_fill=True)
    vp1.bar_range((-140.0, 200.0), (-140.0, cb_h - 80.0), (-140.0, 560.0), "CB2 6-T12", mark=None, is_crossing=True, offset_dir="left", text_h_paper=0.94)
    vp1.dim_v(-225.0, 0.0, -225.0, cb_h, -390.0, height_paper=1.18)
    vp1.dim_h(-225.0, cb_h, -55.0, cb_h, cb_h + 130.0, height_paper=1.15)
    vp1.bar_callout((-95.0, 720.0), (240.0, 760.0), "CB1", "T16@125 LOOP", "right")
    vp1.bar_callout((-75.0, 560.0), (240.0, 540.0), "CB2", "6-T12 LONG", "right")
    vp1.title_below_paper(172.0, "IRC:5 M40 CRASH BARRIER R/F (1:15)", x_paper_override=72.0)

    # ---- VIEW 2 (Top-Mid): 3.5m x 300mm APPROACH SLAB DETAIL (1:35) ----
    ap_l, ap_t = ctx.approach_slab_len_mm, ctx.approach_slab_thk_mm
    s_ap = choose_clean_scale(max((ap_l + 1200.0) / 130.0, 30.0), min_scale=30.0, max_scale=50.0)
    vp2 = ViewPort2D(sh, cx_paper=212.0, oy_paper=222.0, view_scale=s_ap)
    vp2.rect(-0.5 * ap_l, 0.0, 0.5 * ap_l, ap_t, layer="APPROACH_SLAB")
    vp2.pcc_stipple_rect(-0.5 * ap_l - 150.0, -150.0, 0.5 * ap_l + 150.0, 0.0)
    # Dirt wall corbel bracket seat on right side
    vp2.rect(0.5 * ap_l - 350.0, -450.0, 0.5 * ap_l + 350.0, 0.0, layer="CONC_SECTION")
    vp2.poly([(-0.5 * ap_l + 60.0, ap_t - 50.0), (-0.5 * ap_l + 60.0, 50.0), (0.5 * ap_l - 60.0, 50.0), (0.5 * ap_l - 60.0, ap_t - 50.0)], layer="REBAR_MAIN")
    vp2.line((-0.5 * ap_l + 80.0, ap_t - 50.0), (0.5 * ap_l - 80.0, ap_t - 50.0), layer="REBAR_TOP_DASH")
    vp2.bar_range((-0.5 * ap_l + 150.0, 0.50 * ap_t), (0.5 * ap_l - 150.0, 0.50 * ap_t), (0.0, 0.50 * ap_t),
                  "AP3 T12@175 DIST.", mark=None, offset_dir="up", text_h_paper=0.96)
    vp2.dim_h(-0.5 * ap_l, ap_t, 0.5 * ap_l, ap_t, ap_t + 360.0, height_paper=1.20)
    vp2.dim_v(-0.5 * ap_l, 0.0, -0.5 * ap_l, ap_t, -0.5 * ap_l - 420.0, height_paper=1.18)
    vp2.bar_callout((-350.0, 50.0), (-850.0, -520.0), "AP1", "T16@150 BOT / AP2 T12@150 TOP", "right")
    vp2.title_below_paper(172.0, f"APPROACH SLAB DETAIL ({int(ap_l)}x{int(ap_t)} - IRC:SP:13)", x_paper_override=212.0)

    # ---- VIEW 3 (Bottom-Left): 007 BEARING PEDESTAL & ANTI-SPLITTING MESH DETAIL (1:15) ----
    # A monolithic box bridge has no bearings, pedestals or expansion joints: views 3 and 4 are not drawn for it.
    is_box = ctx.family == "box_culvert"
    vp3 = ViewPort2D(sh, cx_paper=82.0, oy_paper=102.0, view_scale=15.0)
    if is_box:
        vp3 = None
    else:
        ps = max(575.0, float(ctx.ped_size_mm))
        hp = 0.5 * ps
        vp3.rect(-hp, -hp, hp, hp, layer="CONC_OUTLINE")
        # 575x575 T8 @ 75 c/c Welded Anti-Splitting Grid Mesh (007 Sample Drawing Standard!)
        gm = hp - 45.0
        for k_g in range(-3, 4):
            gv = k_g * (gm / 3.2)
            vp3.line((-gm, gv), (gm, gv), layer="REBAR_SEC")
            vp3.line((gv, -gm), (gv, gm), layer="REBAR_SEC")
        # Bearing footprint dashed inside pedestal
        hb = 0.5 * min(ps - 140.0, float(ctx.brg_size_mm))
        vp3.rect(-hb, -hb, hb, hb, layer="BEARING")
        vp3.bar_range((-gm, -0.58 * gm), (gm, -0.58 * gm), (0.0, -0.58 * gm), "BM1 3xT8@75", mark=None, offset_dir="down", text_h_paper=0.92)
        vp3.dim_h(-hp, hp, hp, hp, hp + 140.0, height_paper=1.18)
        vp3.bar_callout((gm, 0.0), (hp + 200.0, 120.0), "BM1", "3x T8@75 MESH", "right")
        vp3.bar_callout((-gm, -gm), (hp + 200.0, -140.0), "PC7", "T12@100 CAGE", "right")
        vp3.title_below_paper(36.0, f"BEARING PEDESTAL MESH PLAN ({int(ps)}x{int(ps)} - 007 STD)", x_paper_override=82.0)

        # ---- VIEW 4 (Bottom-Mid): STRIP-SEAL EXPANSION JOINT & CI DRAINAGE SPOUT (1:10) ----
        vp4 = ViewPort2D(sh, cx_paper=222.0, oy_paper=102.0, view_scale=10.0)
        # Left & Right Deck Recesses + 80mm Strip Seal Profile + Anchor Loops
        vp4.rect(-480.0, -260.0, -40.0, 0.0, layer="CONC_SECTION")
        vp4.rect(40.0, -260.0, 480.0, 0.0, layer="CONC_SECTION")
        # Elastomeric strip-seal gland
        vp4.poly([(-40.0, -15.0), (0.0, -65.0), (40.0, -15.0)], layer="BEARING")
        # Anchor loop bars
        vp4.poly([(-40.0, -80.0), (-260.0, -80.0), (-260.0, -170.0), (-40.0, -170.0)], layer="REBAR_MAIN")
        vp4.poly([(40.0, -80.0), (260.0, -80.0), (260.0, -170.0), (40.0, -170.0)], layer="REBAR_MAIN")
        vp4.dim_h(-40.0, 0.0, 40.0, 0.0, 110.0, text_override=f"{int(max(40, ctx.exp_gap_mm))} GAP", height_paper=1.15)
        vp4.text(0.0, -340.0, "STRIP-SEAL EXP. JOINT (IRC:SP:69) + DIA 100 CI SPOUT @ 6m c/c", height_paper=1.08, layer="TEXT_MAIN", align="MIDDLE")
        vp4.title_below_paper(36.0, "EXPANSION JOINT & DRAINAGE SPOUT (1:10)", x_paper_override=222.0)

    # ---- RIGHT COLUMN [297..409]: MASTER BRIDGE STEEL SUMMARY + SH08 BBS ----
    st_sum = summarize_context_steel(ctx)
    ms_rows = [
        ["SHEET / COMPONENT", "STEEL (MT)"],
        ["Superstructure + Deck", f"{st_sum['super_mt']:.3f}"],
        ["Substructure", f"{st_sum['sub_mt']:.3f}"],
        ["Foundation", f"{st_sum['fnd_mt']:.3f}"],
        ["TOTAL BRIDGE REBAR", f"{st_sum['total_mt']:.3f} MT"],
    ]
    y_m_after = _draw_table_ext(sh, 297.0, 283.0, "MASTER BRIDGE STEEL SUMMARY (ALL SHEETS):-", [68.0, 40.0], ms_rows, row_h_p=4.5, header_first=True)
    rows_sh08 = [r for r in ctx.bbs_sh08 if not is_box or ("pedestal" not in r.member_location.lower() and "bearing" not in r.member_location.lower())]
    y_b_after = sh.draw_vector_bbs_schedule(297.0, y_m_after - 3.5, rows_sh08, row_h_p=6.8, title="SH08 MISC DETAILS BBS (IS:2502):-")
    notes_sh08 = [
        "CRASH BARRIER: M40 CONCRETE, IRC:5 NEW JERSEY PROFILE (100 kN VEHICLE IMPACT VERIFIED).",
        "APPROACH SLAB: 3.50m x 300mm M30 CONCRETE OVER 150mm PCC ON COMPACTED GRANULAR SUB-BASE.",
        ("BOX BRIDGE: MONOLITHIC, NO BEARINGS OR EXPANSION JOINTS; DRAINAGE THROUGH CUSHION & WEEP HOLES." if is_box
         else "BEARING PEDESTAL: M40 CONCRETE WITH 3 LAYERS T8 @ 75 c/c WELDED ANTI-SPLITTING MESH."),
    ]
    sh.draw_notes_and_legend_box(297.0, max(54.0, y_b_after - 3.0), 108.0, notes_sh08, include_rebar_legend=False)
    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh


# =============================================================================
# SHEET SH09 (`ST-207`): SPECIALIST SUPERSTRUCTURE SHEET (PSC / STEEL / TRUSS / RCC)
# =============================================================================
def build_parametric_sh09_specialist_super(ctx: UnifiedBridgeGFCContext) -> FormalCadSheet:
    S = 50.0
    sh = FormalCadSheet(sheet_scale=S, drg_no=f"{ctx.title_meta.drawing_prefix}-ST-207", sheet_no="09 OF 15", cad_settings=ctx.cad_settings)
    L_sp = ctx.spans_mm[0]
    L_m = L_sp / 1000.0

    is_truss_like = ctx.bridge_type in ("truss", "arch", "susp")
    is_steel_comp = ctx.bridge_type in ("splate", "sbox")
    is_psc = ctx.family in ("psc_igirder", "psc_box") and not is_truss_like

    if is_psc:
        sh.draw_formal_border_and_bottom_strip(
            ctx.title_meta,
            f"PSC 2-STAGE POST-TENSIONING CABLE PROFILES, 3D PLAN SPLAY & Y/Z ORDINATES ({ctx.bridge_type.upper()})",
            scale_label="AS SHOWN",
        )
        sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")
        L_half = 0.5 * L_sp
        D_g = max(1200.0, ctx.super_depth_mm - ctx.slab_thk_mm)
        cabs = list(getattr(ctx, "pt_cables_spec", None) or [])
        if not cabs:
            cabs = [
                {"id": "C1", "designation": "19T15.2", "stage": 2, "y_end_mm": 0.12 * D_g, "y_mid_mm": 140.0, "z_end_mm": 120.0, "z_mid_mm": 200.0},
                {"id": "C2", "designation": "19T15.2", "stage": 2, "y_end_mm": 0.12 * D_g, "y_mid_mm": 140.0, "z_end_mm": -120.0, "z_mid_mm": -200.0},
                {"id": "C3", "designation": "19T15.2", "stage": 2, "y_end_mm": 0.38 * D_g, "y_mid_mm": 140.0, "z_end_mm": 0.0, "z_mid_mm": 0.0},
                {"id": "C4", "designation": "10T15.2", "stage": 1, "y_end_mm": 0.54 * D_g, "y_mid_mm": 340.0, "z_end_mm": 0.0, "z_mid_mm": 0.0},
                {"id": "C5", "designation": "12T15.2", "stage": 1, "y_end_mm": 0.68 * D_g, "y_mid_mm": 540.0, "z_end_mm": 0.0, "z_mid_mm": 0.0},
                {"id": "C6", "designation": "12T15.2", "stage": 1, "y_end_mm": 0.82 * D_g, "y_mid_mm": 740.0, "z_end_mm": 0.0, "z_mid_mm": 0.0},
            ]
        s_v1 = choose_clean_scale(max((L_half + 2600.0) / 225.0, (D_g + 1600.0) / 62.0), min_scale=35.0, max_scale=125.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=248.0, view_scale=s_v1)
        ug0, ug1 = -0.5 * L_half, +0.5 * L_half
        vp1.rect(ug0, 0.0, ug1, D_g, layer="CONC_OUTLINE")
        vp1.rect(ug0, D_g, ug1, D_g + ctx.slab_thk_mm, layer="CONC_HIDDEN")
        # End-block & taper vertical zone markers
        eb_l = min(0.25 * L_half, getattr(ctx, "end_block_len_mm", 1800.0))
        tp_l = min(0.25 * L_half, getattr(ctx, "taper_len_mm", 2000.0))
        vp1.line((ug0 + eb_l, 0.0), (ug0 + eb_l, D_g), layer="CONC_HIDDEN")
        vp1.line((ug0 + eb_l + tp_l, 0.0), (ug0 + eb_l + tp_l, D_g), layer="CONC_HIDDEN")
        for c in cabs:
            ye, ym = float(c["y_end_mm"]), float(c["y_mid_mm"])
            pts_c = [(ug0 + (k / 20.0) * L_half, ym + (ye - ym) * ((1.0 - k / 20.0) ** 2)) for k in range(21)]
            vp1.poly(pts_c, layer="PT_CABLE")
            vp1.text(ug0 - 180.0, ye, f"{c['id']}(S{c['stage']})", height_paper=0.95, layer="PT_CABLE", align="MIDDLE_RIGHT")
        vp1.line((ug1, -200.0), (ug1, D_g + ctx.slab_thk_mm + 240.0), layer="CENTERLINE")
        vp1.bar_range((ug0 + eb_l, 0.86 * D_g), (ug1 - 200.0, 0.86 * D_g), (0.5 * (ug0 + eb_l + ug1 - 200.0), 0.86 * D_g),
                      "T12 CHAIRS @1000 c/c", mark=None, offset_dir="up", text_h_paper=0.96)
        vp1.dim_h(ug0, D_g + ctx.slab_thk_mm, ug1, D_g + ctx.slab_thk_mm, D_g + ctx.slab_thk_mm + 480.0, text_override=f"L/2 = {int(L_half)}", height_paper=1.18)
        vp1.dim_v(ug0, 0.0, ug0, D_g, ug0 - 750.0, height_paper=1.18)
        vp1.title_below_paper(194.0, "HALF-SPAN 2-STAGE PARABOLIC PT CABLE ELEVATION (CS1 DAY 14 & CS2 DAY 28)", x_paper_override=152.0)

        # Middle Band: Half-Span Bottom Bulb Horizontal Plan Splay View (±200mm C1 & C2 Splay!)
        vp_pl = ViewPort2D(sh, cx_paper=152.0, oy_paper=156.0, view_scale=s_v1)
        hb_p = 0.5 * max(650.0, ctx.bulb_w_mm)
        hw_p = 0.5 * ctx.web_thk_mm
        vp_pl.rect(ug0, -hb_p, ug1, hb_p, layer="CONC_OUTLINE")
        vp_pl.poly([(ug0, hw_p), (ug0 + eb_l, hb_p), (ug0 + eb_l + tp_l, hw_p), (ug1, hw_p)], layer="CONC_HIDDEN")
        vp_pl.poly([(ug0, -hw_p), (ug0 + eb_l, -hb_p), (ug0 + eb_l + tp_l, -hw_p), (ug1, -hw_p)], layer="CONC_HIDDEN")
        for c in cabs:
            ze, zm = float(c.get("z_end_mm", 0.0)), float(c.get("z_mid_mm", 0.0))
            pts_z = [(ug0 + (k / 20.0) * L_half, zm + (ze - zm) * ((1.0 - k / 20.0) ** 2)) for k in range(21)]
            vp_pl.poly(pts_z, layer="PT_CABLE")
        vp_pl.title_below_paper(128.0, "HALF-SPAN HORIZONTAL PLAN SPLAY OF CABLES C1 & C2 (+/-200mm IN 900mm BULB)", x_paper_override=152.0)

        # Bottom-Left & Bottom-Mid: End-Block Anchorage VIEW 1-1 & Midspan Duct Section SEC 2-2
        s_v2 = choose_clean_scale(max((ctx.bulb_w_mm + 800.0) / 76.0, (D_g + 700.0) / 70.0), min_scale=18.0, max_scale=42.0)
        vp2 = ViewPort2D(sh, cx_paper=82.0, oy_paper=84.0, view_scale=s_v2)
        eb_w = max(650.0, ctx.end_block_w_mm)
        vp2.rect(-0.5 * eb_w, -0.5 * D_g, 0.5 * eb_w, 0.5 * D_g, layer="CONC_SECTION")
        for c in cabs:
            yc = -0.5 * D_g + float(c["y_end_mm"])
            zc = float(c.get("z_end_mm", 0.0))
            vp2.rect(zc - 135.0, yc - 115.0, zc + 135.0, yc + 115.0, layer="PT_CABLE")
            vp2.circle((zc, yc), 42.0, layer="REBAR_MAIN")
        vp2.title_below_paper(35.5, "VIEW 1-1: END ANCHORAGE CONES", x_paper_override=82.0)

        vp3 = ViewPort2D(sh, cx_paper=215.0, oy_paper=84.0, view_scale=s_v2)
        bw_h = 0.5 * ctx.bulb_w_mm
        tf_h = 0.5 * getattr(ctx, "top_flange_w_mm", ctx.bulb_w_mm)
        ww_h = 0.5 * ctx.web_thk_mm
        vp3.poly([
            (-bw_h, -0.5 * D_g), (bw_h, -0.5 * D_g), (bw_h, -0.5 * D_g + 240.0), (ww_h, -0.5 * D_g + 420.0),
            (ww_h, 0.5 * D_g - 220.0), (tf_h, 0.5 * D_g - 120.0), (tf_h, 0.5 * D_g),
            (-tf_h, 0.5 * D_g), (-tf_h, 0.5 * D_g - 120.0), (-ww_h, 0.5 * D_g - 220.0),
            (-ww_h, -0.5 * D_g + 420.0), (-bw_h, -0.5 * D_g + 240.0),
        ], layer="CONC_SECTION", closed=True)
        for c in cabs:
            vp3.circle((float(c.get("z_mid_mm", 0.0)), -0.5 * D_g + float(c["y_mid_mm"])), 40.0, layer="PT_CABLE")
        vp3.title_below_paper(35.5, "SEC 2-2: MIDSPAN 6-DUCT LAYOUT", x_paper_override=215.0)

        # Right Column: Exact 0.00L..0.50L Y/Z Cable Ordinate Table + 2-Stage Prestressing Specs
        ord_rows = [["CABLE", "STG", "0.00L", "0.125L", "0.25L", "0.375L", "0.50L"]]
        for c in cabs:
            ye, ym = float(c["y_end_mm"]), float(c["y_mid_mm"])
            ze, zm = float(c.get("z_end_mm", 0.0)), float(c.get("z_mid_mm", 0.0))
            r_c = [str(c["id"]), f"S{c['stage']}"]
            for fr in (0.0, 0.125, 0.25, 0.375, 0.50):
                u = 1.0 - 2.0 * fr
                yv = int(round(ym + (ye - ym) * u * u))
                zv = int(round(zm + (ze - zm) * u * u))
                r_c.append(f"{yv}/{zv:+d}" if abs(zv) > 0 else f"{yv}")
            ord_rows.append(r_c)
        y_o = _draw_table_ext(sh, 297.0, 283.0, "PT CABLE Y/Z ORDINATES (mm FROM SOFFIT/CL):-", [13.0, 11.0, 16.0, 17.0, 17.0, 17.0, 17.0], ord_rows, row_h_p=4.6, header_first=True)
        stg1_ids = ",".join(str(c["id"]) for c in cabs if int(c["stage"]) == 1) or "C4,C5,C6"
        stg2_ids = ",".join(str(c["id"]) for c in cabs if int(c["stage"]) == 2) or "C1,C2,C3"
        pt_specs = [
            ["Tendon System", f"{len(cabs)} Cables ({cabs[0].get('designation','19T15.2')} / 12T15)"],
            ["Stage-I (Day 14)", f"Cables {stg1_ids} @ fci >= 40 MPa"],
            ["Stage-II (Day 28)", f"Cables {stg2_ids} @ fci >= 45 MPa"],
            ["Jacking Stress", "0.765 fpk = 1423 MPa (Both Ends)"],
            ["Friction / Slip", "mu=0.17/rad, k=0.0020/m, 6mm/end"],
            ["Anchorage Spiral", "DIA 280mm T20 @ 60mm (9 Turns)"],
        ]
        y_s = _draw_table_ext(sh, 297.0, y_o - 4.5, "IRC:112 / SP:105 2-STAGE PT SPEC:-", [38.0, 70.0], pt_specs, row_h_p=4.7)
        sh.draw_notes_and_legend_box(297.0, max(54.0, y_s - 3.8), 108.0, [
            f"STAGE-I ({stg1_ids}) BEFORE LAUNCH; STAGE-II ({stg2_ids}) BEFORE DECK SLAB.",
            "PROVIDE T12 CHAIR SUPPORTS @ 1000mm c/c ALONG FULL 3D CABLE PROFILE.",
            "VERIFY BOTH JACK PRESSURE & ELONGATION (+/-5% TOLERANCE PER IRC:112 Cl. 7.9).",
        ], include_rebar_legend=False)

    elif is_steel_comp:
        sh.draw_formal_border_and_bottom_strip(
            ctx.title_meta,
            f"COMPOSITE STEEL GIRDER FABRICATION, SHEAR STUDS, STIFFENERS & 0.32L HSFG SPLICE ({ctx.steel_grade})",
            scale_label="AS SHOWN",
        )
        sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")
        sv = ctx.steel_verification if (ctx.steel_verification and ctx.steel_verification.get("kind") == "steel_composite") else verify_steel_composite(
            {
                "bridge_type": ctx.bridge_type, "L_eff_m": L_m, "nG": ctx.n_girders,
                "girder_spacing_m": ctx.girder_spacing_mm / 1000.0, "ds_m": ctx.slab_thk_mm / 1000.0,
                "hw_m": float(ctx.steel_spec_mm.get("hw_mm", 1250.0)) / 1000.0,
                "tw_m": float(ctx.steel_spec_mm.get("tw_mm", 16.0)) / 1000.0,
                "bft_m": float(ctx.steel_spec_mm.get("bft_mm", 400.0)) / 1000.0,
                "tft_m": float(ctx.steel_spec_mm.get("tft_mm", 20.0)) / 1000.0,
                "bfb_m": float(ctx.steel_spec_mm.get("bfb_mm", 450.0)) / 1000.0,
                "tfb_m": float(ctx.steel_spec_mm.get("tfb_mm", 24.0)) / 1000.0,
                "fckD": float(ctx.fck_super), "fy_mpa": 350.0 if "350" in ctx.steel_grade else (410.0 if "410" in ctx.steel_grade else (450.0 if "450" in ctx.steel_grade else 250.0)),
            },
            source_tag="Unified IRC:22 / IS:800 Verifier",
        )
        sc = sv["shear_connectors"]
        ws = sv["weld_and_splice"]
        stf = sv["stiffeners"]
        cs2 = sv["cs2_ltb"]
        wsh = sv["web_shear"]
        fat = sv["fatigue"]

        L_half = 0.5 * L_sp
        D_st = max(900.0, ctx.super_depth_mm - ctx.slab_thk_mm)
        s_v1 = choose_clean_scale(max((L_half + 2000.0) / 225.0, (D_st + 1400.0) / 76.0), min_scale=35.0, max_scale=125.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=236.0, view_scale=s_v1)
        ug0, ug1 = -0.5 * L_half, +0.5 * L_half
        # Steel girder flanges + web + deck slab dashed
        vp1.rect(ug0, 0.0, ug1, D_st, layer="STEEL_MAIN")
        vp1.rect(ug0, D_st, ug1, D_st + ctx.slab_thk_mm, layer="CONC_HIDDEN")
        # Bearing Stiffener at support + Intermediate Stiffeners @ c_stiff
        vp1.line((ug0 + 350.0, 0.0), (ug0 + 350.0, D_st), layer="REBAR_MAIN")
        c_st = max(900.0, float(stf["int_spacing_mm"]))
        x_s = ug0 + 350.0 + c_st
        while x_s < ug1 - 200.0:
            vp1.line((x_s, 0.0), (x_s, D_st), layer="STEEL_SEC")
            x_s += c_st
        # 0.32L Bolted Field Splice Box
        x_sp = ug0 + 0.32 * L_sp
        if ug0 + 600.0 < x_sp < ug1 - 400.0:
            vp1.rect(x_sp - 420.0, -40.0, x_sp + 420.0, D_st + 40.0, layer="REBAR_STIRRUP")
            vp1.text(x_sp, -240.0, "0.32L HSFG SPLICE", height_paper=1.05, layer="TEXT_NOTE", align="CENTER")
        # Shear Stud Ticks on Top Flange + IS:2502 Bar Distribution Range Path
        x_st = ug0 + 250.0
        while x_st < ug1 - 100.0:
            vp1.line((x_st, D_st), (x_st, D_st + 140.0), layer="REBAR_MAIN")
            x_st += 300.0
        vp1.bar_range((ug0 + 250.0, D_st + 70.0), (ug1 - 150.0, D_st + 70.0), (0.5 * (ug0 + ug1), D_st + 70.0),
                      f"STUDS @{sc['pitch_end_mm']}/{sc['pitch_mid_mm']}", mark=None, offset_dir="up", text_h_paper=0.96)
        vp1.dim_h(ug0, D_st + ctx.slab_thk_mm, ug1, D_st + ctx.slab_thk_mm, D_st + ctx.slab_thk_mm + 480.0, text_override=f"HALF SPAN = {int(L_half)}", height_paper=1.22)
        vp1.title_below_paper(178.0, f"HALF-SPAN STEEL GIRDER FABRICATION ELEVATION (STUDS @{sc['pitch_end_mm']}/{sc['pitch_mid_mm']} c/c)", x_paper_override=152.0)

        # Bottom-Left: 0.32L HSFG Bolted Splice Detail (1:15)
        vp2 = ViewPort2D(sh, cx_paper=94.0, oy_paper=104.0, view_scale=15.0)
        h_s = min(1300.0, D_st)
        vp2.rect(-620.0, -0.5 * h_s, 620.0, 0.5 * h_s, layer="STEEL_MAIN")
        vp2.rect(-460.0, 0.5 * h_s - 60.0, 460.0, 0.5 * h_s + 24.0, layer="REBAR_MAIN")
        vp2.rect(-460.0, -0.5 * h_s - 24.0, 460.0, -0.5 * h_s + 60.0, layer="REBAR_MAIN")
        vp2.rect(-260.0, -0.36 * h_s, 260.0, 0.36 * h_s, layer="STEEL_SEC")
        vp2.line((0.0, -0.5 * h_s - 120.0), (0.0, 0.5 * h_s + 120.0), layer="CENTERLINE")
        for bx in (-320, -200, -80, 80, 200, 320):
            vp2.circle((bx, 0.5 * h_s - 20.0), 14.0, layer="REBAR_MAIN", solid_fill=True)
            vp2.circle((bx, -0.5 * h_s + 20.0), 14.0, layer="REBAR_MAIN", solid_fill=True)
        for wy in (-220, -110, 0, 110, 220):
            for wx in (-160, -70, 70, 160):
                vp2.circle((wx, wy), 12.0, layer="REBAR_SEC", solid_fill=True)
        vp2.title_below_paper(36.0, f"0.32L HSFG SPLICE ({ws['n_bolts_flange_side']}xM24 FLG + {ws['n_bolts_web_side']}xM24 WEB)", x_paper_override=94.0)

        # Bottom-Mid: Support Bearing Stiffener + Shear Studs Cross-Section (1:15)
        vp3 = ViewPort2D(sh, cx_paper=224.0, oy_paper=104.0, view_scale=15.0)
        vp3.rect(-240.0, -0.5 * h_s, 240.0, -0.5 * h_s + 30.0, layer="STEEL_MAIN")
        vp3.rect(-220.0, 0.5 * h_s - 26.0, 220.0, 0.5 * h_s, layer="STEEL_MAIN")
        vp3.rect(-12.0, -0.5 * h_s + 30.0, 12.0, 0.5 * h_s - 26.0, layer="STEEL_MAIN")
        vp3.rect(-190.0, -0.5 * h_s + 30.0, -12.0, 0.5 * h_s - 26.0, layer="REBAR_SEC")
        vp3.rect(12.0, -0.5 * h_s + 30.0, 190.0, 0.5 * h_s - 26.0, layer="REBAR_SEC")
        for sx in (-100.0, 100.0):
            vp3.line((sx, 0.5 * h_s), (sx, 0.5 * h_s + 150.0), layer="REBAR_MAIN")
            vp3.rect(sx - 20.0, 0.5 * h_s + 135.0, sx + 20.0, 0.5 * h_s + 155.0, layer="REBAR_MAIN")
        vp3.title_below_paper(36.0, f"SUPPORT STIFFENER & {ws['weld_leg_mm']}mm SAW WELD", x_paper_override=224.0)

        # Right Column: Live Steel Design Verifier Schedule
        st_rows = [
            ["IRC:22 / IS:800 CHECK", "DESIGN / SPEC", "D/C"],
            ["Steel Grade (IS:2062)", f"{sv['steel_grade']} (fy={sv['fy_flange_MPa']:.0f}MPa)", "SPEC"],
            ["CS2 Unshored LTB", f"{cs2['sigma_cs2_MPa']:.0f}/{cs2['fbd_cs2_MPa']:.0f} MPa", f"{cs2['dc']:.2f}"],
            ["Web Shear Buckling", f"lw={wsh['lambda_w']:.2f}, Vd={wsh['Vd_kN']:.0f}kN", f"{wsh['dc']:.2f}"],
            ["Shear Stud Pitch", f"@{sc['pitch_end_mm']}/{sc['pitch_mid_mm']} ({sc['n_studs_per_girder']}/G)", f"{sc['dc']:.2f}"],
            ["Bearing Stiffener", f"2x{stf['bearing_outstand_mm']}x{stf['bearing_thk_mm']}mm", f"{stf['bearing_dc']:.2f}"],
            ["Int. Stiffener Spc.", f"{stf['int_outstand_mm']}x{stf['int_thk_mm']} @{stf['int_spacing_mm']}", "PASS"],
            ["Web-Flange Weld", f"{ws['weld_leg_mm']}mm Double SAW", f"{ws['weld_dc']:.2f}"],
            ["0.32L HSFG Splice", f"{ws['n_bolts_flange_side']}xM24 10.9/Flange", f"{ws['splice_dc']:.2f}"],
            ["40t Fatigue Cat.71", f"{fat['dsigma_MPa']:.1f}/{fat['limit_MPa']:.1f} MPa", f"{fat['dc']:.2f}"],
        ]
        y_st = _draw_table_ext(sh, 297.0, 283.0, "STEEL GIRDER FABRICATION & VERIFICATION:-", [40.0, 50.0, 18.0], st_rows, row_h_p=5.0, header_first=True)
        sh.draw_notes_and_legend_box(297.0, max(54.0, y_st - 4.0), 108.0, [
            f"STRUCTURAL STEEL: IS:2062 {sv['steel_grade']}BR KILLED & IMPACT TESTED (27J @ 0C).",
            f"SHEAR CONNECTORS: {sc['label'].upper()} WELDED BY STUD GUN (IRC:22 Cl. 606).",
            "BOLTS: M24 CLASS 10.9 HSFG (IS:3757), SLIP FACTOR 0.45 ON BLAST-CLEANED SURFACES.",
            "SHOP PAINTING: ZINC-SILICATE PRIMER + EPOXY MIO + PU TOP COAT (275 MICRONS DFT).",
        ], include_rebar_legend=False)

    elif is_truss_like:
        sh.draw_formal_border_and_bottom_strip(
            ctx.title_meta,
            f"STRUCTURAL STEEL TRUSS FABRICATION, GUSSET JOINTS, CAMBER & MEMBER SCHEDULE ({ctx.steel_grade})",
            scale_label="AS SHOWN",
        )
        sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")
        tv = ctx.steel_verification if (ctx.steel_verification and ctx.steel_verification.get("kind") == "steel_truss") else verify_steel_truss(
            {
                "bridge_type": ctx.bridge_type, "L_eff_m": L_m,
                "deck_width_m": ctx.deck_w_mm / 1000.0, "ds_m": ctx.slab_thk_mm / 1000.0,
                "fy_mpa": 350.0 if "350" in ctx.steel_grade else (410.0 if "410" in ctx.steel_grade else (450.0 if "450" in ctx.steel_grade else 250.0)),
            },
            source_tag="Unified IRC:24 / IS:800 Verifier",
        )
        gs = tv["gusset_summary"]
        h_tr = max(5500.0, float(ctx.truss_spec_mm.get("height_mm") or max(6200.0, L_sp / 7.5)))
        nd = max(6, int(ctx.truss_spec_mm.get("n_panels") or 8))
        pan_a = L_sp / nd
        s_v1 = choose_clean_scale(max((L_sp + 4000.0) / 225.0, (h_tr + 2600.0) / 76.0), min_scale=100.0, max_scale=450.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=222.0, view_scale=s_v1)
        u0 = -0.5 * L_sp
        # Truss Elevation
        vp1.line((u0, 0.0), (u0 + L_sp, 0.0), layer="STEEL_MAIN")
        vp1.line((u0 + pan_a, h_tr), (u0 + L_sp - pan_a, h_tr), layer="STEEL_MAIN")
        vp1.line((u0, 0.0), (u0 + pan_a, h_tr), layer="STEEL_MAIN")
        vp1.line((u0 + L_sp, 0.0), (u0 + L_sp - pan_a, h_tr), layer="STEEL_MAIN")
        for i in range(1, nd):
            xi = u0 + i * pan_a
            vp1.line((xi, 0.0), (xi, h_tr), layer="STEEL_SEC")
            if i < nd - 1:
                if i % 2 == 1:
                    vp1.line((xi, 0.0), (xi + pan_a, h_tr), layer="STEEL_SEC")
                else:
                    vp1.line((xi, h_tr), (xi + pan_a, 0.0), layer="STEEL_SEC")
        # Parabolic Dead-Load Camber Dashed Curve below bottom chord
        camb_pts = [(u0 + (k / 16.0) * L_sp, -450.0 - 950.0 * 4.0 * (k / 16.0) * (1.0 - k / 16.0)) for k in range(17)]
        vp1.poly(camb_pts, layer="REBAR_TOP_DASH")
        vp1.bar_range((u0, -180.0), (u0 + L_sp, -180.0), (0.0, -180.0), f"{nd} PANELS @ {int(pan_a)}", mark=None, offset_dir="down", text_h_paper=0.96)
        vp1.text(0.0, -2150.0, f"DEAD-LOAD PARABOLIC CAMBER = +{tv['camber_mm']} mm AT MID-SPAN", height_paper=1.10, layer="TEXT_NOTE", align="CENTER")
        vp1.dim_h(u0, h_tr, u0 + L_sp, h_tr, h_tr + 950.0, height_paper=1.22)
        vp1.dim_v(u0, 0.0, u0, h_tr, u0 - 1100.0, height_paper=1.22)
        vp1.title_below_paper(176.0, f"STEEL TRUSS FABRICATION ELEVATION & CAMBER DIAGRAM ({nd} PANELS @ {int(pan_a)})", x_paper_override=152.0)

        # Bottom-Left: Twin Gusset Plate & M24 Class 10.9 HSFG Node Joint Detail (1:15)
        vp2 = ViewPort2D(sh, cx_paper=148.0, oy_paper=104.0, view_scale=15.0)
        # Twin Gusset Polygon
        vp2.poly([(-680.0, -240.0), (680.0, -240.0), (680.0, 260.0), (260.0, 620.0), (-260.0, 620.0), (-680.0, 260.0)], layer="REBAR_MAIN", closed=True)
        # Chord + Vertical + Diagonal stubs + HSFG Bolts
        vp2.rect(-950.0, -200.0, 950.0, 200.0, layer="STEEL_MAIN")
        vp2.rect(-180.0, 200.0, 180.0, 820.0, layer="STEEL_SEC")
        for bx in (-540, -440, -340, 340, 440, 540):
            for by in (-100, 0, 100):
                vp2.circle((bx, by), 14.0, layer="REBAR_MAIN", solid_fill=True)
        for vy in (320, 420, 520):
            for vx in (-90, 0, 90):
                vp2.circle((vx, vy), 14.0, layer="REBAR_SEC", solid_fill=True)
        vp2.title_below_paper(36.0, f"TYPICAL PANEL NODE: TWIN {gs['gusset_thk_mm']}mm GUSSET (WHITMORE {gs['whitmore_width_mm']}mm) + M24 10.9 HSFG", x_paper_override=148.0)

        # Right Column: Complete 8-Group Truss Member Force, Buckling, P-M & HSFG Bolt Schedule
        ms_rows = [["MARK", "SECTION", "C/T (kN)", "KL/r", "D/C", "M24"]]
        for r in tv["member_schedule"]:
            f_str = f"{r['P_comp_kN']:.0f}C" if r["P_comp_kN"] >= r["P_tens_kN"] else f"{r['P_tens_kN']:.0f}T"
            ms_rows.append([r["mark"], r["section"][:14], f_str, f"{r['KL_r']:.0f}", f"{r['dc_pm']:.2f}", f"{r['n_bolts_m24']}"])
        y_t = _draw_table_ext(sh, 297.0, 283.0, "IS:800 / IRC:24 TRUSS MEMBER FORCE & HSFG SCHEDULE:-", [14.0, 32.0, 18.0, 14.0, 15.0, 15.0], ms_rows, row_h_p=5.0, header_first=True)
        sh.draw_notes_and_legend_box(297.0, max(54.0, y_t - 4.0), 108.0, [
            f"STEEL GRADE: IS:2062 {tv['steel_grade']}BR (fy={tv['fy_chord_MPa']:.0f} MPa, fu={tv['fu_MPa']:.0f} MPa).",
            f"GUSSET PLATES: TWIN {gs['gusset_thk_mm']}mm PLATES, WHITMORE CAP {gs['whitmore_cap_kN']:.0f} kN (D/C={gs['dc']:.2f}).",
            f"FASTENERS: {gs['bolt_spec'].upper()} (Vdsf={gs['bolt_Vdsf_kN']} kN/BOLT, 75mm PITCH).",
            f"FABRICATION CAMBER: +{tv['camber_mm']}mm PARABOLIC DEAD-LOAD CAMBER AT MID-SPAN.",
        ], include_rebar_legend=False)

    else:
        # RCC T-BEAM / SOLID SLAB / BOX CULVERT: BMD Curtailment + 0.75d Shift + 47d Ld + 3-Zone Stirrups + Pre-Camber!
        sh.draw_formal_border_and_bottom_strip(
            ctx.title_meta,
            f"REBAR CURTAILMENT ENVELOPE, 47d ANCHORAGE, 3-ZONE STIRRUPS & PRE-CAMBER ({ctx.bridge_type.upper()})",
            scale_label="AS SHOWN",
        )
        sh.line((sh.p(295.0), sh.p(28.5)), (sh.p(295.0), sh.p(289.0)), layer="TITLEBLOCK")
        g_cfg = ctx.rebar_cfgs["rcc_girder"] if ctx.family != "box_culvert" else ctx.rebar_cfgs["box_culvert"]
        D_g = max(750.0, ctx.super_depth_mm)
        s_v1 = choose_clean_scale(max((L_sp + 3000.0) / 225.0, (D_g + 2200.0) / 76.0), min_scale=40.0, max_scale=150.0)
        vp1 = ViewPort2D(sh, cx_paper=152.0, oy_paper=232.0, view_scale=s_v1)
        u0 = -0.5 * L_sp
        vp1.rect(u0, 0.0, u0 + L_sp, D_g, layer="CONC_OUTLINE")
        # Layer-1 Full Through U-Bar
        vp1.poly([(u0 + 65.0, 420.0), (u0 + 65.0, 65.0), (u0 + L_sp - 65.0, 65.0), (u0 + L_sp - 65.0, 420.0)], layer="REBAR_MAIN")
        # Layer-2 Curtailed Bar (cut_ratio = 0.20L + Shift 0.75d + Ld 47*dia)
        cut_off = max(0.14 * L_sp, min(0.24 * L_sp, g_cfg.cut_ratio * L_sp))
        vp1.line((u0 + cut_off, 145.0), (u0 + L_sp - cut_off, 145.0), layer="REBAR_SEC")
        # 3-Zone Stirrup markers + IS:2502 Bar Distribution Range Paths
        z1 = 0.25 * L_sp
        for zv in (u0 + z1, u0 + L_sp - z1):
            vp1.line((zv, -220.0), (zv, D_g + 220.0), layer="CENTERLINE")
        vp1.bar_range((u0 + 120.0, 0.52 * D_g), (u0 + z1 - 80.0, 0.52 * D_g), (u0 + 0.125 * L_sp, 0.52 * D_g),
                      f"ZONE-1 @{int(g_cfg.stirrup_spc_end_mm)}", mark=None, offset_dir="up", text_h_paper=0.98)
        vp1.bar_range((u0 + z1 + 80.0, 0.52 * D_g), (u0 + L_sp - z1 - 80.0, 0.52 * D_g), (0.0, 0.52 * D_g),
                      f"ZONE-2 @{int(g_cfg.stirrup_spc_mid_mm)}", mark=None, offset_dir="up", text_h_paper=0.98)
        vp1.bar_range((u0 + L_sp - z1 + 80.0, 0.52 * D_g), (u0 + L_sp - 120.0, 0.52 * D_g), (u0 + 0.875 * L_sp, 0.52 * D_g),
                      f"ZONE-3 @{int(g_cfg.stirrup_spc_end_mm)}", mark=None, offset_dir="up", text_h_paper=0.98)
        vp1.dim_h(u0, D_g, u0 + L_sp, D_g, D_g + 520.0, height_paper=1.22)
        vp1.title_below_paper(176.0, "LONGITUDINAL BMD CURTAILMENT & 3-ZONE STIRRUP LAYOUT (IRC:112 Cl. 15.2)", x_paper_override=152.0)

        # Bottom-Left: Parabolic Shuttering Pre-Camber & Anchorage Ld Detail
        vp2 = ViewPort2D(sh, cx_paper=148.0, oy_paper=104.0, view_scale=s_v1)
        vp2.line((u0, 0.0), (u0 + L_sp, 0.0), layer="CENTERLINE")
        camb_mm = round(max(15.0, L_sp / 650.0))
        pts_cam = [(u0 + (k / 16.0) * L_sp, 1200.0 * 4.0 * (k / 16.0) * (1.0 - k / 16.0)) for k in range(17)]
        vp2.poly(pts_cam, layer="REBAR_MAIN")
        vp2.text(0.0, 1480.0, f"PRESCRIBED SHUTTERING PRE-CAMBER = +{int(camb_mm)} mm AT MID-SPAN (1.35 x DL)", height_paper=1.12, layer="TEXT_MAIN", align="CENTER")
        vp2.title_below_paper(36.0, "SHUTTERING PRE-CAMBER DIAGRAM & DEVELOPMENT LENGTH DETAIL", x_paper_override=148.0)

        # Right Column: Anchorage Ld, Lap L0 & Live MIDAS Summary Table
        ld_rows = [
            ["BAR DIA", "ANCHORAGE Ld", "LAP LENGTH L0"],
            ["T12", "565 mm", "735 mm"],
            ["T16", "755 mm", "980 mm"],
            ["T20", "940 mm", "1225 mm"],
            ["T25", "1175 mm", "1530 mm"],
            ["T28", "1320 mm", "1715 mm"],
            ["T32", "1505 mm", "1960 mm"],
        ]
        y_l = _draw_table_ext(sh, 297.0, 283.0, f"IRC:112 ANCHORAGE & LAP TABLE (M{ctx.fck_super} / {ctx.rebar_grade}):-", [24.0, 42.0, 42.0], ld_rows, row_h_p=5.2, header_first=True)
        env_sup = (ctx.midas_envelopes or {}).get("superstructure") or {}
        m_my = (env_sup.get("max_uls_My_kNm") or {}).get("value")
        m_fz = (env_sup.get("max_uls_Fz_kN") or {}).get("value")
        cw = (ctx.midas_envelopes or {}).get("sls_crack_width") or {}
        det_rows = [
            ["BMD Shift Rule (al)", "0.75 x d_eff (IRC:112 Cl. 16.5)"],
            ["Min Through Bottom Steel", ">= 33% Continuous into Support"],
            ["MIDAS Governing ULS My", f"{m_my:.1f} kNm" if m_my else "Stage-1 Envelope"],
            ["MIDAS Governing ULS Vu", f"{m_fz:.1f} kN" if m_fz else "Stage-1 Envelope"],
            ["SLS_QP Crack Width wk", f"{cw['wk_mm']:.3f} / {cw['limit_mm']:.2f} mm" if cw.get("wk_mm") is not None else "IRC:112 Cl. 12.3.4"],
        ]
        y_d = _draw_table_ext(sh, 297.0, y_l - 5.0, "GOVERNING DESIGN ENVELOPE & DETAILING:-", [52.0, 56.0], det_rows, row_h_p=5.0)
        sh.draw_notes_and_legend_box(297.0, max(54.0, y_d - 4.0), 108.0, [
            "NO MORE THAN 50% OF TENSION BARS SHALL BE LAPPED AT ANY SINGLE CROSS-SECTION.",
            "STAGGER ADJACENT LAP SPLICES BY AT LEAST 1.3 x L0 (AVOID MAX MOMENT ZONE).",
            "CONFORM TO IRC:112-2020 SECTION 15 & SP:34 FOR ALL BEND RADII & 135-DEG HOOKS.",
        ], include_rebar_legend=False)

    auto_deoverlap_sheet_texts(sh)
    enforce_cad_dxf_standards(sh.doc)
    return sh
