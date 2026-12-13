"""Shared Pile + Pile Cap + Wall-Type Pier (Semicircular Cutwaters) + Flared Pier Cap Parametric 2D + 3D Engine (K-217).

SHARED ACROSS BOTH RCC T-GIRDER (`tbeam`) AND PSC I-GIRDER (`psci`) MULTI-SPAN BRIDGES (`PR-01 + PF-02`)!
Built from 100% Vector DXF + Zoomed 4-Part Vision Research of:
  - 12/15 ASTRA_IRC_STR. DET. OF PILE, CAP & PIER1/4.dxf (Pile Cap PG2/PG4 + 1.2m Bored Piles: Bars 1..8)
  - 13/16 ASTRA_IRC_STR. DET. OF PILE, CAP & PIER2/5.dxf (Wall-Type Pier with Semicircular Cutwaters + Stadium Hoops + Staggered Links: Bars 1..4)
  - 14 ASTRA_IRC_STR. DET. OF PILE, CAP & PIER3.dxf (Flared Pier Cap with 6-Legged Trapezoidal Stirrups + Dual Bearing Pedestals + Mesh: Bars 1..8)

100% Variable-Driven, Native AutoCAD R2018 DIMENSIONs, Continuous LWPOLYLINE Rebars, K-185 Tracks, 0 Protrusions!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

from app.components.cad_native_primitives import (
    SHEET_H,
    SHEET_W,
    cad_callout_bubble,
    cad_circle,
    cad_cut_marker,
    cad_cut_marker_horiz,
    cad_dim_h,
    cad_dim_v,
    cad_dot,
    cad_jagged_break_line,
    cad_k185_dist_callout,
    cad_k185_dist_track,
    cad_k185_dist_track_v,
    cad_k185_thick_rep_bar,
    cad_leader_arrow,
    cad_line,
    cad_pl,
    cad_rect,
    cad_stirrup_single_pl as _cad_stirrup_cx,
    cad_text,
    cad_title_underlined,
    new_consultant_dxf,
)
from app.components.psc_abutment_parametric import draw_a1_border_and_titleblock
from app.components.tbeam_girder_parametric import _audit_sheet_stats, _unit_wt_kg_m


def _draw_schedule_table(
    msp,
    x0: float,
    y_top: float,
    col_ws: list[float],
    title: str,
    rows: list[tuple[str, str, str, str]],
    row_h: float = 9.0,
) -> float:
    """Consultant BBS Schedule Table with view-synced IS:2502 vector bar-shape glyphs (clamped 6-leg, green mesh, red L-bars)."""
    tot_w = sum(col_ws)
    hdr_h = 8.5
    cad_rect(msp, x0, y_top - hdr_h, tot_w, hdr_h, layer="TABLE_GRID")
    cad_text(msp, title, x0 + tot_w * 0.5, y_top - hdr_h * 0.5, h=2.0, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)

    y = y_top - hdr_h
    sub_h = 8.5
    cad_rect(msp, x0, y - sub_h, tot_w, sub_h, layer="TABLE_GRID")
    headers = ["MARK", "DIA", "SPACING / NOS.", "BAR SHAPE"]
    cx = x0
    for i, cw in enumerate(col_ws):
        if i > 0:
            cad_line(msp, cx, y, cx, y - sub_h - len(rows) * row_h, layer="TABLE_GRID")
        cad_text(msp, headers[i], cx + cw * 0.5, y - sub_h * 0.5, h=1.60, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cx += cw
    y -= sub_h

    for mk, dia, spc, shp in rows:
        cad_rect(msp, x0, y - row_h, tot_w, row_h, layer="TABLE_GRID")
        ym = y - row_h * 0.5
        cad_circle(msp, x0 + col_ws[0] * 0.5, ym, r=min(3.1, row_h * 0.36), layer="CALLOUT_BUBBLE")
        cad_text(msp, mk, x0 + col_ws[0] * 0.5, ym, h=(1.35 if len(str(mk)) >= 3 else 1.52), layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cad_text(msp, dia, x0 + col_ws[0] + col_ws[1] * 0.5, ym, h=1.55, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
        cad_text(msp, spc, x0 + col_ws[0] + col_ws[1] + col_ws[2] * 0.5, ym, h=1.42, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)

        sx0 = x0 + col_ws[0] + col_ws[1] + col_ws[2] + 3.0
        sw = col_ws[3] - 6.0
        sh = row_h * 0.60
        sy0 = ym - sh * 0.5
        sy1 = ym + sh * 0.5
        xm = sx0 + sw * 0.5
        if shp == "u_up":
            cad_pl(msp, [(sx0 + 10.0, sy1), (sx0 + 10.0, sy0), (sx0 + sw - 10.0, sy0), (sx0 + sw - 10.0, sy1)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "u_down":
            cad_pl(msp, [(sx0 + 10.0, sy0), (sx0 + 10.0, sy1), (sx0 + sw - 10.0, sy1), (sx0 + sw - 10.0, sy0)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "l_down":
            cad_pl(msp, [(sx0 + 10.0, sy0), (sx0 + 10.0, sy1), (sx0 + sw - 10.0, sy1)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "l_up":
            cad_pl(msp, [(sx0 + 10.0, sy1), (sx0 + 10.0, sy0), (sx0 + sw - 10.0, sy0)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "stirrup_2l":
            _cad_stirrup_cx(msp, xm, min(14.0, sw * 0.28), sy0, sy1, rf=0.55, layer="REBAR_STIRRUP", double_hook=True)
        elif shp == "trap_6leg":
            w_top = min(22.0, sw * 0.42)
            w_bot = w_top * 0.65
            ym_bev = sy0 + (sy1 - sy0) * 0.45
            cad_pl(
                msp,
                [(xm - w_bot, sy0), (xm + w_bot, sy0), (xm + w_top, ym_bev), (xm + w_top, sy1), (xm - w_top, sy1), (xm - w_top, ym_bev)],
                layer="REBAR_STIRRUP",
                close=True,
                fillet_r=0.45,
            )
            # Clamp all 4 inner vertical legs strictly between sy0 and sy1 (ZERO downward overshoot!)
            for frac in (-0.60, -0.20, 0.20, 0.60):
                cad_line(msp, xm + w_bot * frac, sy0 + 0.25, xm + w_bot * frac, sy1 - 0.25, layer="REBAR_STIRRUP")
        elif shp == "circle_ring":
            cad_circle(msp, xm, ym, r=min(sh * 0.46, 5.5), layer="REBAR_STIRRUP")
        elif shp == "stadium_hoop":
            rs = min(sh * 0.42, 4.0)
            ls = min(14.0, sw * 0.28)
            pts_s = [(xm + ls + rs * math.cos(-math.pi * 0.5 + k * math.pi / 8.0), ym + rs * math.sin(-math.pi * 0.5 + k * math.pi / 8.0)) for k in range(9)] + \
                    [(xm - ls + rs * math.cos(math.pi * 0.5 + k * math.pi / 8.0), ym + rs * math.sin(math.pi * 0.5 + k * math.pi / 8.0)) for k in range(9)]
            cad_pl(msp, pts_s, layer="REBAR_STIRRUP", close=True, fillet_r=0.0)
        elif shp == "mesh_grid":
            # Crisp GREEN bearing mesh lines matching SECTION E-E (REBAR_MESH)
            mw = min(28.0, sw * 0.46)
            mh = sh * 0.85
            my0 = ym - mh * 0.5
            for gi in range(4):
                yy_m = my0 + gi * mh / 3.0
                cad_line(msp, xm - mw * 0.5, yy_m, xm + mw * 0.5, yy_m, layer="REBAR_MESH")
            for gj in range(5):
                xx_m = xm - mw * 0.5 + gj * mw / 4.0
                cad_line(msp, xx_m, my0, xx_m, my0 + mh, layer="REBAR_MESH")
        elif shp == "hairpin_180":
            cad_pl(msp, [(sx0 + 18.0, sy0 + 1.4), (sx0 + 8.0, sy0 + 1.4), (sx0 + 8.0, sy1 - 1.4), (sx0 + sw - 8.0, sy1 - 1.4), (sx0 + sw - 8.0, sy0 + 1.4), (sx0 + sw - 18.0, sy0 + 1.4)], layer="REBAR_STIRRUP", fillet_r=0.75)
        else:
            cad_pl(msp, [(sx0 + 10.0, ym), (sx0 + sw - 10.0, ym)], layer="REBAR_MAIN", fillet_r=0.0)
        y -= row_h
    return y


PILE_PIER_NAMED_SHEETS: list[dict[str, Any]] = [
    {
        "sheet_id": "01_Pier_Pile_and_PileCap_Rebar",
        "sheet_role": "pier_pile_and_cap",
        "sheet_title": "Pier Bored Piles & Pile Cap (PG2) — Elevations, Rebar Plan, Sections & Schedule",
        "show_rebar": True,
        "scale_hint": "1:75 / 1:50",
        "scale": "1:75 / 1:50",
        "ref_dxf": "12/15 ASTRA Pier Pile Cap PG2/PG4",
    },
    {
        "sheet_id": "02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar",
        "sheet_role": "wall_pier_and_piercap",
        "sheet_title": "Wall-Type Pier (Cutwaters), Flared Pier Cap (6-Leg Stirrups) & Pedestals — Rebar & Schedules",
        "show_rebar": True,
        "scale_hint": "1:50 / 1:25 / 1:20",
        "scale": "1:50 / 1:25 / 1:20",
        "ref_dxf": "13/14/16 ASTRA Wall Pier & Flared Pier Cap",
    },
]


def build_pile_pier_spec(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 100% parametric Pile + Pile Cap + Semicircular-Cutwater Wall Pier + Flared Pier Cap spec."""
    P = app_P if isinstance(app_P, dict) else {}
    ov = overrides if isinstance(overrides, dict) else {}

    deck_w = float(ov.get("deck_w") or ov.get("capL") or P.get("deckW") or P.get("W") or P.get("w") or 10550.0)
    if deck_w < 100.0:
        deck_w *= 1000.0
    deck_w = round(max(6500.0, min(20000.0, deck_w)))

    n_girders = max(2, min(6, int(ov.get("n_girders") or P.get("nG") or P.get("nGirders") or 4)))
    girder_spacing = float(ov.get("girder_spacing") or P.get("gSpace") or 2850.0)
    if 0.0 < girder_spacing < 20.0:
        girder_spacing *= 1000.0

    # 3D-Synced Pier Shape, Cutwater, Cap Profile & Foundation Type + Live Foundation Dims (K-236 1:1 Parity!)
    from app.component_shape_settings import (
        compute_auto_pier_wall_dims,
        parse_pile_dia_from_found_key,
        resolve_bridge_3d_to_2d_state,
        resolve_live_foundation_dims,
    )
    geo3d_in = ov.get("geometry_3d") if isinstance(ov.get("geometry_3d"), dict) else None
    pr_res = (app_res.get("pier") if isinstance(app_res, dict) and isinstance(app_res.get("pier"), dict) else {})
    pr_f_res = (
        pr_res.get("fnd")
        if isinstance(pr_res.get("fnd"), dict)
        else (pr_res.get("f") if isinstance(pr_res.get("f"), dict) else {})
    )
    _pf_live = resolve_live_foundation_dims(app_P=P, app_res=app_res, geometry_3d=geo3d_in, is_abut=False)
    _pf_key_d = parse_pile_dia_from_found_key(P.get("foundPier") or P.get("found"))
    _raw_dp = (
        ov.get("D_pile") or ov.get("pileDia")
        or P.get("pfD") or P.get("pileDia") or P.get("pDia")
        or _pf_key_d
        or (_pf_live["pile_dia_mm"] if (app_res or geo3d_in or P.get("foundPier")) else None)
        or 1200.0
    )
    D_pile = float(_raw_dp)
    if D_pile < 20.0:
        D_pile *= 1000.0
    D_pile = round(max(600.0, min(2200.0, D_pile)))

    S_pile = round(float(ov.get("S_pile") or (3.0 * D_pile)))
    e_pile = round(float(ov.get("e_pile") or max(650.0, round(0.625 * D_pile / 50.0) * 50.0)))
    _has_live_grid = bool(
        ov.get("N_px") or ov.get("N_py")
        or P.get("pfN") or P.get("pfNl") or P.get("pfNt") or P.get("pileRowsPier")
        or pr_f_res.get("nx") or pr_f_res.get("ny")
        or (geo3d_in and (geo3d_in.get("piers") or []))
    )
    N_px = max(1, min(6, int(ov.get("N_px") or P.get("pileRowsPier") or P.get("pfNl") or (_pf_live["n_long"] if _has_live_grid else 2))))
    N_py = max(1, min(8, int(ov.get("N_py") or P.get("pfNt") or (_pf_live["n_trans"] if _has_live_grid else max(3, int(math.ceil((deck_w - 2.0 * e_pile) / S_pile)) + 1)))))
    L_pcap_LL = round(max(2.0 * e_pile, (N_px - 1) * S_pile + 2.0 * e_pile))
    W_pcap_TT = round(max(2.0 * e_pile, (N_py - 1) * S_pile + 2.0 * e_pile))
    D_pcap = round(float(ov.get("D_pcap") or ov.get("pcD") or (_pf_live["cap_h_mm"] if (P.get("pfT") or pr_f_res.get("tc") or pr_f_res.get("tf") or geo3d_in) else 0.0) or max(1400.0, round(1.5 * D_pile / 50.0) * 50.0)))
    L_pile = float(
        ov.get("L_pile") or ov.get("pileLen")
        or P.get("pfLen") or P.get("pileLen")
        or (_pf_live["pile_len_mm"] if (pr_f_res.get("Le") or geo3d_in) else 0.0)
        or 21000.0
    )
    if L_pile < 100.0:
        L_pile *= 1000.0
    L_pile = round(L_pile)

    s_cfg_in = ov.get("component_shapes") if isinstance(ov.get("component_shapes"), dict) else (
        ov.get("shape_cfg") if isinstance(ov.get("shape_cfg"), dict) else None
    )
    resolved = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=app_res, geometry_3d=geo3d_in, component_shapes=s_cfg_in,
        default_pier="wall", default_found="pile",
    )
    s_cfg = resolved["component_shapes"]
    if ov.get("pier_type"):
        from app.component_shape_settings import normalize_pier_type
        pier_type = normalize_pier_type(ov.get("pier_type"), fallback=resolved["pier_type"])
    else:
        pier_type = resolved["pier_type"]
    pier_n_cols = max(2, min(5, int(ov.get("pier_n_cols") or resolved["pier_n_cols"] or (3 if deck_w >= 13500.0 else 2)))) if pier_type == "multi" else 1
    pier_wall_cutwater = str(ov.get("pier_wall_cutwater") or resolved["pier_wall_cutwater"] or "semicircular").strip().lower()
    if pier_wall_cutwater not in ("semicircular", "pointed", "square"):
        pier_wall_cutwater = "semicircular"
    pier_cap_profile = str(ov.get("pier_cap_profile") or resolved["pier_cap_profile"] or "curved").strip().lower()
    if pier_cap_profile not in ("curved", "chamfered", "flat"):
        pier_cap_profile = "curved"
    pier_col_collar = bool(ov.get("pier_col_collar") if ov.get("pier_col_collar") is not None else resolved["pier_col_collar"])
    if ov.get("found_pier"):
        from app.component_shape_settings import normalize_found_kind
        found_pier = normalize_found_kind(ov.get("found_pier"), fallback=resolved["found_pier"])
    else:
        found_pier = resolved["found_pier"]
    footing_profile = str(ov.get("footing_profile") or resolved["footing_profile"] or "sloped").strip().lower()
    if footing_profile not in ("sloped", "stepped", "flat"):
        footing_profile = "sloped"
    footing_edge_ratio = max(0.35, min(0.85, float(ov.get("footing_edge_ratio") or s_cfg.get("footing_edge_ratio") or 0.50)))
    well_outer_d = float(ov.get("well_outer_d") or P.get("wellD") or pr_f_res.get("D_outer") or max(5500.0, min(9000.0, deck_w * 0.65)))
    if well_outer_d < 30.0:
        well_outer_d *= 1000.0
    well_outer_d = round(well_outer_d)
    well_stein = round(max(800.0, well_outer_d * 0.14))
    well_inner_d = round(max(2000.0, well_outer_d - 2.0 * well_stein))

    # Wall / Hammerhead / Circular / Multi-Column Pier Geometry (1:1 Locked to Canonical compute_auto_pier_wall_dims!)
    T_pier = float(ov.get("T_pier") or ov.get("pierD") or ov.get("by") or P.get("pierT") or P.get("pT") or 1200.0)
    if T_pier < 20.0:
        T_pier *= 1000.0
    T_pier = round(T_pier)
    R_cw = round(T_pier * 0.5)
    _pw_pp = compute_auto_pier_wall_dims(
        bridge_type=str(P.get("type") or "splate"),
        deck_w_mm=deck_w,
        cw_w_mm=max(4250.0, deck_w - 1000.0),
        n_girders=n_girders,
        g_sp_mm=girder_spacing,
        pier_type=pier_type,
        pier_n_cols=pier_n_cols,
        pier_t_mm=T_pier,
        pier_wall_cutwater=pier_wall_cutwater,
        found_pier=found_pier,
        pier_pile_dia_mm=D_pile,
        pier_pile_n_long_in=N_px,
        pier_pile_n_trans_in=N_py if _has_live_grid else 0,
        pile_sp_in_mm=S_pile,
        pile_edge_in_mm=e_pile,
    )
    if not ov.get("N_py") and not _has_live_grid:
        N_py = int(_pw_pp["pier_pile_n_trans"])
        W_pcap_TT = round((N_py - 1) * S_pile + 2.0 * e_pile)
    W_pier_tot = round(float(ov.get("W_pier_tot") or ov.get("bx") or _pw_pp["pier_cap_l_mm"]))
    W_pier_tot = round(min(W_pcap_TT - 600.0, max(2.2 * T_pier, W_pier_tot)))
    W_pier_stem = round(float(ov.get("W_pier_stem") or (_pw_pp["pier_wall_l_mm"] if pier_type == "hammer" else W_pier_tot)))
    nose_pp = 0.0 if pier_wall_cutwater == "square" else (round(R_cw * 1.45) if pier_wall_cutwater == "pointed" else R_cw)
    L_pier_straight = round(max(600.0 if pier_type == "hammer" else 1600.0, W_pier_stem - 2.0 * nose_pp))
    H_pier = float(ov.get("H_pier") or ov.get("hz") or P.get("pierH") or P.get("H") or 5500.0)
    if H_pier < 50.0:
        H_pier *= 1000.0
    H_pier = round(H_pier)

    # Flared / Curved / Flat Pier Cap (B3_14)
    pcap_flare = round(float(ov.get("pcap_flare") or (0.0 if pier_cap_profile == "flat" and pier_type == "wall" else 500.0)))
    W_piercap_LL = round(T_pier + 2.0 * max(300.0 if pier_cap_profile == "flat" else 500.0, pcap_flare))
    H_piercap_vert = 300.0
    H_piercap_bevel = 450.0
    H_piercap = H_piercap_vert + H_piercap_bevel     # 750 mm!
    brg_cc_LL = 1000.0                               # +/-500mm from CL Pier
    ped_L_LL = 2000.0
    ped_W_TT = 1000.0
    ped_H = 300.0
    jack_off_TT = 700.0

    fck = int(round(float(ov.get("fck_sub") or P.get("fckS") or 35)))
    grade_steel = str(ov.get("grade_steel") or P.get("rebarGrade") or "Fe 500D")
    cov_pile, cov_pcap, cov_pier = 50.0, 75.0, 50.0

    n_piles = N_px * N_py
    n_pile_vert = max(16, int(round(float(ov.get("n_pile_vert") or 20))))
    d_pile_vert = int(round(float(ov.get("d_pile_vert") or 20)))
    # Pile & Pile Cap 8-Mark Schedule (12 ASTRA PG2)
    pcap_bars: dict[str, dict[str, Any]] = {
        "1": {"dia": 20, "spacing": 100, "count": int(W_pcap_TT // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(L_pcap_LL + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pier Pile Cap Bottom L-L Main Bars"},
        "2": {"dia": 16, "spacing": 100, "count": int(L_pcap_LL // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(W_pcap_TT + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pier Pile Cap Bottom T-T Distribution Bars"},
        "3": {"dia": 16, "spacing": 100, "count": int(W_pcap_TT // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(L_pcap_LL + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pier Pile Cap Top L-L Mat Bars"},
        "4": {"dia": 16, "spacing": 100, "count": int(L_pcap_LL // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(W_pcap_TT + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pier Pile Cap Top T-T Mat Bars"},
        "5": {"dia": 16, "count": 9, "spec": "9 NOS. ALL AROUND", "shape": "stirrup_2l", "cut_len": round(2 * (L_pcap_LL + W_pcap_TT) + 800), "desc": "Pier Pile Cap Side-Face Perimeter Bars"},
        "6": {"dia": d_pile_vert, "count": n_pile_vert * n_piles, "spec": f"{n_pile_vert} NOS./PILE", "shape": "l_up", "cut_len": round(L_pile + 1200), "desc": "Pier Bored Pile Main Longitudinal Bars (+1000mm into Cap)"},
        "7": {"dia": 12, "spacing": 100, "count": 60 * n_piles, "spec": "100 c/c (TOP/BOT 3m)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2 * cov_pile) + 500), "desc": "Pier Pile End Confining Spirals (Top & Bottom 3000mm)"},
        "8": {"dia": 10, "spacing": 150, "count": max(20, int((L_pile - 6000) // 150)) * n_piles, "spec": "150 c/c (MID SHAFT)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2 * cov_pile) + 450), "desc": "Pier Pile Mid-Shaft Spirals"},
    }

    # Wall Pier Shaft 4-Mark Schedule — UNIQUE marks P1..P4 (ZERO duplicate 1..4 across Sheet 02!)
    n_v_face = max(40, int(L_pier_straight // 120))
    pier_bars: dict[str, dict[str, Any]] = {
        "P1": {"dia": 20, "count": 2 * n_v_face, "spec": f"2 x {n_v_face} NOS.", "shape": "l_up", "cut_len": round(H_pier + D_pcap + H_piercap), "desc": "Wall Pier Straight-Face Vertical Main Bars (Both Faces, L-Hooked)"},
        "P2": {"dia": 16, "spacing": 100, "count": int(H_pier // 100) + 1, "spec": "100 c/c (STADIUM)", "shape": "stadium_hoop", "cut_len": round(2 * L_pier_straight + 2 * math.pi * (R_cw - cov_pier) + 800), "desc": "Full-Stadium Closed Horizontal Cutwater Hoops"},
        "P3": {"dia": 16, "count": 20, "spec": "10 NOS./CUTWATER", "shape": "l_up", "cut_len": round(H_pier + D_pcap + H_piercap), "desc": "Semicircular Cutwater Nose Vertical Bars (L-Hooked)"},
        "P4": {"dia": 10, "spacing": 236, "count": int((L_pier_straight / 236) * (H_pier / 472)), "spec": "236 STAGGERED", "shape": "hairpin_180", "cut_len": round(T_pier + 160), "desc": "Pier Cross-Links Alternate Staggered (Lvls G & H)"},
    }

    # Flared Pier Cap & Pedestal 8-Mark Schedule — UNIQUE marks C1..C8 (ZERO duplicate 1..4 across Sheet 02!)
    cap_bars: dict[str, dict[str, Any]] = {
        "C1": {"dia": 16, "count": 19, "spec": "19 NOS.", "shape": "u_down", "cut_len": round(W_pier_tot + 2 * H_piercap), "desc": "Flared Pier Cap Top Longitudinal Main Bars"},
        "C2": {"dia": 16, "count": 11, "spec": "11 NOS.", "shape": "u_up", "cut_len": round(W_pier_tot + 2 * H_piercap), "desc": "Flared Pier Cap Bottom Longitudinal Main Bars"},
        "C3": {"dia": 16, "count": 5, "spec": "5 NOS./FACE", "shape": "straight", "cut_len": round(W_pier_tot), "desc": "Flared Pier Cap Side-Face / Bevel Longitudinal Bars"},
        "C4": {"dia": 12, "spacing": 150, "count": int(W_pier_tot // 150) + 1, "spec": "150 c/c (6-LEG)", "shape": "trap_6leg", "cut_len": round(2 * W_piercap_LL + 6 * H_piercap), "desc": "Flared Pier Cap 6-Legged Trapezoidal Closed Stirrups"},
        "C5": {"dia": 12, "spacing": 75, "count": n_girders * int(ped_L_LL // 75), "spec": "75 c/c", "shape": "u_down", "cut_len": round(ped_W_TT + 2 * ped_H + 300), "desc": "Pedestal Transverse Inverted-U Bars (L-Hooked into Cap)"},
        "C6": {"dia": 12, "spacing": 75, "count": n_girders * int(ped_W_TT // 75), "spec": "75 c/c", "shape": "u_down", "cut_len": round(ped_L_LL + 2 * ped_H + 300), "desc": "Pedestal Longitudinal Inverted-U Bars"},
        "C7": {"dia": 10, "spacing": 125, "count": n_girders * 4, "spec": "125 c/c", "shape": "stirrup_2l", "cut_len": round(2 * (ped_L_LL + ped_W_TT)), "desc": "Pedestal Horizontal Closed Tie Bars"},
        "C8": {"dia": 8, "spacing": 75, "count": n_girders * 2, "spec": "75 c/c MESH (2L)", "shape": "mesh_grid", "cut_len": 12500, "desc": "Pedestal Bearing Mesh 8 DIA @ 75 c/c ((A-100)x(B-100))"},
    }

    return {
        "component_id": "pile_pier",
        "shape_code": "PR-01+PF-02",
        "deck_w": deck_w,
        "n_girders": n_girders,
        "girder_spacing": girder_spacing,
        "D_pile": D_pile,
        "S_pile": S_pile,
        "e_pile": e_pile,
        "N_px": N_px,
        "N_py": N_py,
        "n_piles": n_piles,
        "n_pile_vert": n_pile_vert,
        "d_pile_vert": d_pile_vert,
        "L_pcap_LL": L_pcap_LL,
        "W_pcap_TT": W_pcap_TT,
        "D_pcap": D_pcap,
        "L_pile": L_pile,
        "T_pier": T_pier,
        "R_cw": R_cw,
        "W_pier_tot": W_pier_tot,
        "W_pier_stem": W_pier_stem,
        "L_pier_straight": L_pier_straight,
        "H_pier": H_pier,
        "pier_type": pier_type,
        "pier_n_cols": pier_n_cols,
        "pier_wall_cutwater": pier_wall_cutwater,
        "pier_cap_profile": pier_cap_profile,
        "pier_col_collar": pier_col_collar,
        "found_pier": found_pier,
        "footing_profile": footing_profile,
        "footing_edge_ratio": footing_edge_ratio,
        "well_outer_d": well_outer_d,
        "well_stein": well_stein,
        "well_inner_d": well_inner_d,
        "pcap_flare": pcap_flare,
        "W_piercap_LL": W_piercap_LL,
        "H_piercap_vert": H_piercap_vert,
        "H_piercap_bevel": H_piercap_bevel,
        "H_piercap": H_piercap,
        "brg_cc_LL": brg_cc_LL,
        "ped_L_LL": ped_L_LL,
        "ped_W_TT": ped_W_TT,
        "ped_H": ped_H,
        "jack_off_TT": jack_off_TT,
        "fck": fck,
        "grade_steel": grade_steel,
        "cov_pile": cov_pile,
        "cov_pcap": cov_pcap,
        "cov_pier": cov_pier,
        "pcap_bars": pcap_bars,
        "pier_bars": pier_bars,
        "cap_bars": cap_bars,
    }


def build_pile_pier_bar_registry(spec: dict[str, Any]) -> dict[str, Any]:
    rows = []
    tot_kg = 0.0
    for grp, pfx, bdict in (
        ("PILE_AND_CAP", "PC-", spec["pcap_bars"]),
        ("WALL_PIER", "WP-", spec["pier_bars"]),
        ("FLARED_PIER_CAP", "CAP-", spec["cap_bars"]),
    ):
        for mk, b in bdict.items():
            wt = round(int(b["count"]) * (float(b["cut_len"]) / 1000.0) * _unit_wt_kg_m(b["dia"]), 2)
            tot_kg += wt
            rows.append({
                "group": grp, "mark": f"{pfx}{mk}", "raw_mark": mk,
                "dia_mm": int(b["dia"]), "legs": 1, "spacing_mm": None, "spec": b["spec"],
                "nos": int(b["count"]), "count_per_girder": int(b["count"]),
                "cut_len_mm": int(b["cut_len"]), "cut_length_mm": int(b["cut_len"]),
                "total_wt_kg": wt, "total_weight_kg": wt,
                "shape_code_is2502": b["shape"], "desc": b["desc"], "structural_function": b["desc"],
            })
    return {
        "component_id": "pile_pier",
        "shape_code": "PR-01+PF-02",
        "total_marks": len(rows),
        "total_steel_kg_per_pier": round(tot_kg, 2),
        "bars": rows,
        "schedule": rows,
    }


def build_pile_pier_3d_rebar_cage(spec: dict[str, Any]) -> dict[str, Any]:
    """Generate 100% 2D-synced 3D Pier Pile + Pile Cap + Semicircular-Cutwater Wall Pier + Flared Pier Cap Cage (0 protrusions!)."""
    Lx, Wy, Dc = float(spec["L_pcap_LL"]), float(spec["W_pcap_TT"]), float(spec["D_pcap"])
    Dp, Sp, ep = float(spec["D_pile"]), float(spec["S_pile"]), float(spec["e_pile"])
    Npx, Npy = int(spec["N_px"]), int(spec["N_py"])
    Tp, Rcw, Ls, Hp = float(spec["T_pier"]), float(spec["R_cw"]), float(spec["L_pier_straight"]), float(spec["H_pier"])
    Wpc, Hpc = float(spec["W_piercap_LL"]), float(spec["H_piercap"])
    cp, cw = float(spec["cov_pcap"]), float(spec["cov_pier"])
    L_p_vis = min(4500.0, float(spec["L_pile"]))

    groups: dict[str, dict[str, Any]] = {}

    def _add(mk: str, pts: list[tuple[float, float, float]], dia: int, color: str, layer: str = "REBAR_MAIN"):
        if mk not in groups:
            groups[mk] = {"mark": mk, "layer": layer, "dia_mm": dia, "color": color, "polylines_raw_mm": []}
        groups[mk]["polylines_raw_mm"].append([(round(p[0], 1), round(p[1], 1), round(p[2], 1)) for p in pts])

    # 1. Pier Pile Cap Mats (P1..P5)
    x0, x1 = -Lx * 0.5 + cp, Lx * 0.5 - cp
    y0, y1 = -Wy * 0.5 + cp, Wy * 0.5 - cp
    zb, zt = cp + 20.0, Dc - cp - 20.0
    for i in range(max(6, int(Wy // 450))):
        yy = y0 + i * (y1 - y0) / max(1, max(6, int(Wy // 450)) - 1)
        _add("P1", [(x0, yy, zt - 80.0), (x0, yy, zb), (x1, yy, zb), (x1, yy, zt - 80.0)], 20, "#dc2626")
        _add("P3", [(x0, yy, zb + 80.0), (x0, yy, zt), (x1, yy, zt), (x1, yy, zb + 80.0)], 16, "#2563eb")
    for i in range(max(5, int(Lx // 450))):
        xx = x0 + i * (x1 - x0) / max(1, max(5, int(Lx // 450)) - 1)
        _add("P2", [(xx, y0, zt - 100.0), (xx, y0, zb + 24.0), (xx, y1, zb + 24.0), (xx, y1, zt - 100.0)], 16, "#ea580c")
        _add("P4", [(xx, y0, zb + 100.0), (xx, y0, zt - 24.0), (xx, y1, zt - 24.0), (xx, y1, zb + 100.0)], 16, "#3b82f6")
    for k in range(5):
        zp = zb + 180.0 + k * (zt - zb - 360.0) / 4.0
        _add("P5", [(x0, y0, zp), (x1, y0, zp), (x1, y1, zp), (x0, y1, zp), (x0, y0, zp)], 16, "#0284c7", "REBAR_STIRRUP")

    # 2. Foundation Below Cap (Synced 1:1 with found_pier: pile | well | open | raft!)
    fp_kind_3d = str(spec.get("found_pier") or "pile").lower()
    pt_3d = str(spec.get("pier_type") or "wall").lower()
    cw_3d = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    if fp_kind_3d == "pile":
        r_cage = Dp * 0.5 - float(spec["cov_pile"]) - 15.0
        for ix in range(Npx):
            px = -Lx * 0.5 + ep + ix * Sp
            for iy in range(Npy):
                py = -Wy * 0.5 + ep + iy * Sp
                for bi in range(12):
                    ang = bi * (2.0 * math.pi / 12.0)
                    bx, by = px + r_cage * math.cos(ang), py + r_cage * math.sin(ang)
                    _add("P6", [(bx, by, -L_p_vis), (bx, by, 1000.0), (px + (r_cage - 200.0) * math.cos(ang), py + (r_cage - 200.0) * math.sin(ang), 1000.0)], 20, "#b91c1c")
                for zp in (-250.0, -750.0, -1800.0, -3200.0):
                    ring = [(px + r_cage * math.cos(k * math.pi / 8.0), py + r_cage * math.sin(k * math.pi / 8.0), zp) for k in range(17)]
                    _add("P7" if zp > -1100.0 else "P8", ring, 12 if zp > -1100.0 else 10, "#059669", "REBAR_STIRRUP")
    elif fp_kind_3d == "well":
        r_wo = 0.5 * float(spec.get("well_outer_d") or 6500.0)
        r_wi = 0.5 * float(spec.get("well_inner_d") or 4600.0)
        r_wm = 0.5 * (r_wo + r_wi)
        for bi in range(20):
            ang = bi * (2.0 * math.pi / 20.0)
            _add("P6", [(r_wm * math.cos(ang), r_wm * math.sin(ang), -L_p_vis), (r_wm * math.cos(ang), r_wm * math.sin(ang), Dc - cp)], 20, "#b91c1c")
        for zp in (-400.0, -1400.0, -2600.0, -3800.0):
            ring = [(r_wm * math.cos(k * math.pi / 12.0), r_wm * math.sin(k * math.pi / 12.0), zp) for k in range(25)]
            _add("P7", ring, 12, "#059669", "REBAR_STIRRUP")

    # 3. 3D-Synced Pier Shaft Cage (wall | hammer | multi | circ)
    xp_in = Tp * 0.5 - cw
    r_in = Rcw - cw
    z_top_pier = Dc + Hp
    W_stem_3d = float(spec.get("W_pier_stem") or spec["W_pier_tot"])
    col_ys_3d: list[float] = []
    if pt_3d == "circ":
        col_ys_3d = [0.0]
        for bi in range(16):
            ang = bi * (2.0 * math.pi / 16.0)
            bx, by = r_in * math.cos(ang), r_in * math.sin(ang)
            _add("W1", [(bx, by, zb + 60.0), (bx, by, z_top_pier + Hpc - cw)], 20, "#dc2626")
        for k in range(max(8, int(Hp // 380))):
            zz = Dc + 150.0 + k * (Hp - 300.0) / max(1, max(8, int(Hp // 380)) - 1)
            ring = [(r_in * math.cos(s * math.pi / 8.0), r_in * math.sin(s * math.pi / 8.0), zz) for s in range(17)]
            _add("W2", ring, 16, "#0284c7", "REBAR_STIRRUP")
    elif pt_3d == "multi":
        nc_3d = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        span_c_3d = max(2.0 * Tp, float(spec["W_pier_tot"]) - 2.0 * Tp)
        col_ys_3d = [-0.5 * span_c_3d + ic * (span_c_3d / max(1, nc_3d - 1)) for ic in range(nc_3d)]
        for yc_3d in col_ys_3d:
            for bi in range(12):
                ang = bi * (2.0 * math.pi / 12.0)
                bx, by = r_in * math.cos(ang), yc_3d + r_in * math.sin(ang)
                _add("W1", [(bx, by, zb + 60.0), (bx, by, z_top_pier + Hpc - cw)], 20, "#dc2626")
            for k in range(max(8, int(Hp // 380))):
                zz = Dc + 150.0 + k * (Hp - 300.0) / max(1, max(8, int(Hp // 380)) - 1)
                ring = [(r_in * math.cos(s * math.pi / 8.0), yc_3d + r_in * math.sin(s * math.pi / 8.0), zz) for s in range(17)]
                _add("W2", ring, 16, "#0284c7", "REBAR_STIRRUP")
    else:
        # Wall Pier or Hammerhead Elongated Cutwater Stem (Ls = L_pier_straight already synced to W_pier_stem!)
        n_st_b = max(6 if pt_3d == "hammer" else 10, int(Ls // 350))
        for i in range(n_st_b):
            yy = -Ls * 0.5 + i * Ls / max(1, n_st_b - 1)
            for sgn in (-1.0, 1.0):
                _add("W1", [(sgn * (xp_in + 280.0), yy, zb + 60.0), (sgn * xp_in, yy, zb + 60.0), (sgn * xp_in, yy, z_top_pier + Hpc - cw)], 20, "#dc2626")
        if cw_3d != "square":
            for end_s in (-1.0, 1.0):
                yc_end = end_s * Ls * 0.5
                for k in range(1, 7):
                    ang = -math.pi * 0.5 + k * math.pi / 7.0
                    bx = r_in * math.sin(ang)
                    by = yc_end + end_s * r_in * math.cos(ang)
                    _add("W3", [(bx, by, zb + 60.0), (bx, by, z_top_pier + Hpc - cw)], 16, "#ea580c")
        for k in range(max(8, int(Hp // 380))):
            zz = Dc + 150.0 + k * (Hp - 300.0) / max(1, max(8, int(Hp // 380)) - 1)
            if cw_3d == "square":
                hy_sq = 0.5 * W_stem_3d - cw
                hoop = [(-xp_in, -hy_sq, zz), (xp_in, -hy_sq, zz), (xp_in, hy_sq, zz), (-xp_in, hy_sq, zz), (-xp_in, -hy_sq, zz)]
            else:
                hoop = []
                for s in range(9):
                    a = -math.pi * 0.5 + s * math.pi / 8.0
                    hoop.append((r_in * math.sin(a), Ls * 0.5 + r_in * math.cos(a), zz))
                for s in range(9):
                    a = math.pi * 0.5 + s * math.pi / 8.0
                    hoop.append((r_in * math.sin(a), -Ls * 0.5 + r_in * math.cos(a), zz))
                hoop.append(hoop[0])
            _add("W2", hoop, 16, "#0284c7", "REBAR_STIRRUP")

    # 4. Flared Pier Cap Top/Bot Longitudinal (C1, C2) & 6-Legged Trapezoidal Closed Stirrups (C4)!
    xc0, xc1 = -Wpc * 0.5 + cw, Wpc * 0.5 - cw
    zc0, zc1 = z_top_pier + cw, z_top_pier + Hpc - cw
    z_bev = z_top_pier + float(spec["H_piercap_bevel"])
    y_cap0, y_cap1 = -float(spec["W_pier_tot"]) * 0.5 + cw, float(spec["W_pier_tot"]) * 0.5 - cw
    for i in range(9):
        xx = xc0 + i * (xc1 - xc0) / 8.0
        _add("C1", [(xx, y_cap0, zc0 + 80.0), (xx, y_cap0, zc1), (xx, y_cap1, zc1), (xx, y_cap1, zc0 + 80.0)], 16, "#1d4ed8")
    for i in range(6):
        xx = -xp_in + i * (2.0 * xp_in) / 5.0
        _add("C2", [(xx, y_cap0, zc1 - 80.0), (xx, y_cap0, zc0), (xx, y_cap1, zc0), (xx, y_cap1, zc1 - 80.0)], 16, "#b91c1c")
    for i in range(max(10, int(float(spec["W_pier_tot"]) // 450))):
        yy = y_cap0 + i * (y_cap1 - y_cap0) / max(1, max(10, int(float(spec["W_pier_tot"]) // 450)) - 1)
        _add("C4", [(-xp_in, yy, zc0), (xp_in, yy, zc0), (xc1, yy, z_bev), (xc1, yy, zc1), (xc0, yy, zc1), (xc0, yy, z_bev), (-xp_in, yy, zc0)], 12, "#9333ea", "REBAR_STIRRUP")

    # Exact 3D Concrete Polygon Containment Audit (Piles + Pile Cap + Semicircular-Cutwater Wall Pier + Flared Cap!)
    protrusions = 0
    Wpt = float(spec["W_pier_tot"])
    for mk, g in groups.items():
        for poly in g["polylines_raw_mm"]:
            for (x, y, z) in poly:
                if z < -L_p_vis - 1.0 or z > z_top_pier + Hpc + 1.0:
                    protrusions += 1
                elif z < -1.0:
                    if fp_kind_3d == "well":
                        r_wo = 0.5 * float(spec.get("well_outer_d") or 6500.0)
                        if math.hypot(x, y) > r_wo + 1.0:
                            protrusions += 1
                    elif fp_kind_3d == "pile":
                        in_pile = False
                        for ix in range(Npx):
                            px_c = -Lx * 0.5 + ep + ix * Sp
                            for iy in range(Npy):
                                py_c = -Wy * 0.5 + ep + iy * Sp
                                if math.hypot(x - px_c, y - py_c) <= Dp * 0.5 + 1.0:
                                    in_pile = True
                                    break
                            if in_pile:
                                break
                        if not in_pile:
                            protrusions += 1
                    else:
                        protrusions += 1
                elif z <= Dc + 1.0:
                    if fp_kind_3d == "well":
                        r_wo_c = 0.5 * float(spec.get("well_outer_d") or 6500.0)
                        if not (math.hypot(x, y) <= r_wo_c + 1.0 or (abs(x) <= Lx * 0.5 + 1.0 and abs(y) <= Wy * 0.5 + 1.0)):
                            protrusions += 1
                    elif abs(x) > Lx * 0.5 + 1.0 or abs(y) > Wy * 0.5 + 1.0:
                        protrusions += 1
                elif z <= z_top_pier + 1.0:
                    if pt_3d in ("circ", "multi"):
                        if not any(math.hypot(x, y - yc_v) <= Rcw + 1.0 for yc_v in (col_ys_3d or [0.0])):
                            protrusions += 1
                    elif cw_3d == "square":
                        if abs(x) > Tp * 0.5 + 1.0 or abs(y) > 0.5 * W_stem_3d + 1.0:
                            protrusions += 1
                    elif abs(y) <= Ls * 0.5 + 1.0:
                        if abs(x) > Tp * 0.5 + 1.0:
                            protrusions += 1
                    else:
                        yc_n = (Ls * 0.5) if y > 0 else (-Ls * 0.5)
                        if math.hypot(x, y - yc_n) > Rcw + 1.0:
                            protrusions += 1
                else:
                    if abs(x) > Wpc * 0.5 + 1.0 or abs(y) > Wpt * 0.5 + 1.0:
                        protrusions += 1

    studio_groups = [
        {"mark": mk, "layer": g["layer"], "dia_mm": g["dia_mm"], "color": g["color"], "count": len(g["polylines_raw_mm"]), "polylines_3d_mm": g["polylines_raw_mm"]}
        for mk, g in groups.items()
    ]
    return {
        "component_id": "pile_pier",
        "marks_present": sorted(groups.keys()),
        "total_marks": len(groups),
        "protrusions": protrusions,
        "studio_groups": studio_groups,
        "bounds_mm": {"W": Wy, "L": Lx, "H": Dc + Hp + Hpc + L_p_vis},
    }


def _draw_pier_footprint_on_plan(msp, pcx_m: float, pcy_m: float, spec: dict[str, Any], sc: float):
    """Draw exact 3D-synced pier shaft outline on Sheet 01 Plan (semicircular / pointed / square wall / hammerhead / circular / multi-col)."""
    pt = str(spec.get("pier_type") or "wall").lower()
    cw = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    r_s = float(spec["R_cw"]) * sc
    ls_s = float(spec["L_pier_straight"]) * sc * 0.5
    wp_s = float(spec.get("W_pier_stem") or spec["W_pier_tot"]) * sc
    if pt == "circ":
        cad_circle(msp, pcx_m, pcy_m, r=max(r_s * 1.15, 5.5), layer="CONC_OUTLINE")
    elif pt == "multi":
        nc = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        w_tot_s = float(spec["W_pier_tot"]) * sc
        r_c = max(4.2, min(r_s, w_tot_s / (2.4 * nc)))
        span_y = max(2.0 * r_c, w_tot_s - 2.0 * r_c)
        for ic in range(nc):
            yc = pcy_m - 0.5 * span_y + ic * (span_y / max(1, nc - 1))
            cad_circle(msp, pcx_m, yc, r=r_c, layer="CONC_OUTLINE")
    elif cw == "square":
        cad_rect(msp, pcx_m - r_s, pcy_m - 0.5 * wp_s, 2.0 * r_s, wp_s, layer="CONC_OUTLINE")
    elif cw == "pointed":
        prow = r_s * 1.732
        hs = max(r_s * 0.5, 0.5 * wp_s - prow)
        cad_pl(msp, [
            (pcx_m, pcy_m - hs - prow), (pcx_m + r_s, pcy_m - hs), (pcx_m + r_s, pcy_m + hs),
            (pcx_m, pcy_m + hs + prow), (pcx_m - r_s, pcy_m + hs), (pcx_m - r_s, pcy_m - hs),
        ], layer="CONC_OUTLINE", close=True)
    else:
        pts_st = []
        for k in range(13):
            a = -math.pi * 0.5 + k * math.pi / 12.0
            pts_st.append((pcx_m + r_s * math.sin(a), pcy_m + ls_s + r_s * math.cos(a)))
        for k in range(13):
            a = math.pi * 0.5 + k * math.pi / 12.0
            pts_st.append((pcx_m + r_s * math.sin(a), pcy_m - ls_s + r_s * math.cos(a)))
        cad_pl(msp, pts_st, layer="CONC_OUTLINE", close=True)


def generate_sheet_01_pier_pile_cap(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    pt = str(spec.get("pier_type") or "wall").lower()
    cw = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    fp_kind = str(spec.get("found_pier") or "pile").lower()
    ftg_prof = str(spec.get("footing_profile") or "sloped").lower()
    is_open_fnd = fp_kind in ("open", "raft")
    is_well_fnd = fp_kind == "well"
    pier_tag = (
        f"MULTI-COL ({int(spec.get('pier_n_cols') or 2)}x{int(spec['T_pier'])} DIA) PIER" if pt == "multi"
        else (f"HAMMERHEAD PIER ({int(spec['T_pier'])}x{int(spec.get('W_pier_stem') or spec['W_pier_tot'])}mm)" if pt == "hammer"
              else (f"CIRCULAR COLUMN PIER ({int(spec['T_pier'])} DIA)" if pt == "circ"
                    else f"{cw.upper()} CUTWATER WALL PIER ({int(spec['T_pier'])}x{int(spec['W_pier_tot'])}mm)"))
    )
    if is_open_fnd:
        sh1_title = f"PIER {fp_kind.upper()} FOOTING ({ftg_prof.upper()}) — ELEVATIONS, REINF. PLANS & SCHEDULE"
        sh1_sub = f"FOOTING {int(spec['L_pcap_LL'])}x{int(spec['W_pcap_TT'])}x{int(spec['D_pcap'])}mm ({ftg_prof.upper()}) · {pier_tag}"
    elif is_well_fnd:
        sh1_title = f"PIER WELL FOUNDATION ({int(spec.get('well_outer_d', 6500))} DIA) & WELL CAP — REINF. DETAILS"
        sh1_sub = f"WELL O.D. {int(spec.get('well_outer_d', 6500))} / STEINING {int(spec.get('well_stein', 900))}mm · {pier_tag}"
    else:
        sh1_title = "PIER BORED PILES & PILE CAP (PG2) — ELEVATIONS, REINF. PLANS & SCHEDULE"
        sh1_sub = f"{spec['N_px']}x{spec['N_py']}={spec['n_piles']} PILES ({int(spec['D_pile'])} DIA @ {int(spec['S_pile'])} C/C) · CAP {int(spec['L_pcap_LL'])}x{int(spec['W_pcap_TT'])}x{int(spec['D_pcap'])}mm"

    draw_a1_border_and_titleblock(
        msp,
        title=sh1_title,
        subtitle=sh1_sub,
        dwg_no="AIC/PR-01/SH-01",
        scale_txt="1:75 / 1:50",
        sheet_meta=f"{pier_tag} · M{spec['fck']} · {spec['grade_steel']} · IRC:78",
        project_title=f"3D-SYNCED PIER FOUNDATION — {pier_tag}",
    )

    Lx, Wy, Dc, Dp, Sp, ep = float(spec["L_pcap_LL"]), float(spec["W_pcap_TT"]), float(spec["D_pcap"]), float(spec["D_pile"]), float(spec["S_pile"]), float(spec["e_pile"])
    sc = min(130.0 / Lx, 178.0 / Wy, 33.0 / Dc)
    cov_sc = max(2.0, float(spec["cov_pcap"]) * sc)

    # --- VIEW 1 (TOP-LEFT): ELEVATION ALONG L-L AXIS ---
    ex0, ey0 = 48.0, 488.0
    ew, eh = Lx * sc, Dc * sc
    tp_s = float(spec["T_pier"]) * sc
    if is_open_fnd and ftg_prof != "flat":
        eh_e = eh * float(spec.get("footing_edge_ratio") or 0.50)
        col_w = min(0.18 * (ew - tp_s), max(3.5, 220.0 * sc))
        xl_s, xr_s = ex0 + 0.5 * (ew - tp_s), ex0 + 0.5 * (ew + tp_s)
        if ftg_prof == "stepped":
            cad_pl(msp, [
                (ex0, ey0), (ex0 + ew, ey0), (ex0 + ew, ey0 + eh_e), (xr_s + col_w, ey0 + eh_e),
                (xr_s + col_w, ey0 + eh), (xl_s - col_w, ey0 + eh), (xl_s - col_w, ey0 + eh_e), (ex0, ey0 + eh_e),
            ], layer="CONC_OUTLINE", close=True)
        else:
            cad_pl(msp, [
                (ex0, ey0), (ex0 + ew, ey0), (ex0 + ew, ey0 + eh_e), (xr_s + col_w, ey0 + eh),
                (xl_s - col_w, ey0 + eh), (ex0, ey0 + eh_e),
            ], layer="CONC_OUTLINE", close=True)
    else:
        cad_rect(msp, ex0, ey0, ew, eh, layer="CONC_OUTLINE")
    cad_rect(msp, ex0 - 2.0, ey0 - 2.5, ew + 4.0, 2.5, layer="CONC_HIDDEN")
    cad_rect(msp, ex0 + (ew - tp_s) * 0.5, ey0 + eh, tp_s, 26.0, layer="CONC_OUTLINE")
    if is_well_fnd:
        w_out = min(ew * 0.92, max(tp_s * 2.2, ew * 0.80))
        w_in = w_out * (float(spec.get("well_inner_d", 4600)) / max(1000.0, float(spec.get("well_outer_d", 6500))))
        cad_rect(msp, ex0 + 0.5 * (ew - w_out), ey0 - 48.0, w_out, 48.0, layer="CONC_OUTLINE")
        cad_rect(msp, ex0 + 0.5 * (ew - w_in), ey0 - 42.0, w_in, 42.0, layer="CONC_HIDDEN")
        cad_line(msp, ex0 + 0.5 * ew, ey0 - 52.0, ex0 + 0.5 * ew, ey0 + eh + 28.0, layer="CENTERLINE")
    elif not is_open_fnd:
        for ix in range(int(spec["N_px"])):
            pcx = ex0 + (ep + ix * Sp) * sc
            pw = Dp * sc
            cad_rect(msp, pcx - pw * 0.5, ey0 - 48.0, pw, 48.0 + 1.5, layer="CONC_OUTLINE")
            cad_line(msp, pcx, ey0 - 52.0, pcx, ey0 + eh + 8.0, layer="CENTERLINE")
            cad_pl(msp, [(pcx - pw * 0.36, ey0 - 46.0), (pcx - pw * 0.36, ey0 + eh * 0.55), (pcx - pw * 0.14, ey0 + eh * 0.55)], layer="REBAR_MAIN")
            cad_pl(msp, [(pcx + pw * 0.36, ey0 - 46.0), (pcx + pw * 0.36, ey0 + eh * 0.55), (pcx + pw * 0.14, ey0 + eh * 0.55)], layer="REBAR_MAIN")
    else:
        cad_line(msp, ex0 + 0.5 * ew, ey0 - 8.0, ex0 + 0.5 * ew, ey0 + eh + 30.0, layer="CENTERLINE")
        # Pier vertical starter bars anchored cleanly into open/raft footing bottom mat!
        for sx_d in (-0.36, 0.36):
            xd = ex0 + 0.5 * ew + sx_d * tp_s
            cad_pl(msp, [(xd + (6.0 if sx_d > 0 else -6.0), ey0 + 4.0), (xd, ey0 + 4.0), (xd, ey0 + eh + 24.0)], layer="REBAR_MAIN")
    y_top_mat = (ey0 + eh * float(spec.get("footing_edge_ratio") or 0.50) - 2.2) if (is_open_fnd and ftg_prof != "flat") else (ey0 + eh - 2.2)
    cad_pl(msp, [(ex0 + 2.0, y_top_mat - 1.5), (ex0 + 2.0, ey0 + 2.2), (ex0 + ew - 2.0, ey0 + 2.2), (ex0 + ew - 2.0, y_top_mat - 1.5)], layer="REBAR_MAIN")
    cad_pl(msp, [(ex0 + 3.5, ey0 + 4.0), (ex0 + 3.5, y_top_mat), (ex0 + ew - 3.5, y_top_mat), (ex0 + ew - 3.5, ey0 + 4.0)], layer="REBAR_MAIN")
    # Side-face perimeter link dots + callout (5)
    for k_sf in range(4):
        y_sf = ey0 + 4.8 + k_sf * (max(6.0, y_top_mat - ey0 - 7.0)) / 3.0
        cad_dot(msp, ex0 + 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
        cad_dot(msp, ex0 + ew - 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
    y_sf_mid = ey0 + 4.8 + 2.0 * (max(6.0, y_top_mat - ey0 - 7.0)) / 3.0
    cad_dim_h(msp, ex0, ex0 + ew, ey0 + eh + 36.0, ey0 + eh, f"{int(Lx)}")
    cad_dim_v(msp, ey0, ey0 + eh, ex0 - 11.0, ex0, f"{int(Dc)}", left=True)
    if is_well_fnd:
        cad_callout_bubble(msp, "1", ex0 - 15.0, ey0 - 10.0, ex0 + ew * 0.28, ey0 + 2.2, r=2.6)
    else:
        x_gap_ll = ex0 + (ep + 0.36 * Sp) * sc if int(spec["N_px"]) == 2 else ex0 + (ep + 0.5 * Sp) * sc
        cad_callout_bubble(msp, "1", x_gap_ll, ey0 - 15.0, x_gap_ll, ey0 + 2.2, r=2.6)
    cad_callout_bubble(msp, "3", ex0 + ew * 0.72, ey0 + eh + 14.0, ex0 + ew * 0.72, y_top_mat, r=2.6)
    cad_callout_bubble(msp, "5", ex0 + ew + 12.0, y_sf_mid, ex0 + ew - 4.0, y_sf_mid, r=2.5)
    cad_title_underlined(msp, "ELEVATION ALONG L-L AXIS (SECTION B-B)", f"({fp_kind.upper()} · SCALE 1:75)", ex0 + ew * 0.5, ey0 - 60.0, h=1.85)

    # --- VIEW 2 (TOP-MID): ELEVATION ALONG T-T AXIS (3D-SYNCED PIER SHAPE & FOUNDATION!) ---
    tx0, ty0 = 202.0, 488.0
    tw = Wy * sc
    cad_rect(msp, tx0, ty0, tw, eh, layer="CONC_OUTLINE")
    cad_rect(msp, tx0 - 2.0, ty0 - 2.5, tw + 4.0, 2.5, layer="CONC_HIDDEN")
    wp_s = float(spec["W_pier_tot"]) * sc
    p_off = (tw - wp_s) * 0.5
    if pt == "circ":
        cad_rect(msp, tx0 + 0.5 * (tw - tp_s), ty0 + eh, tp_s, 26.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw, ty0 + eh, tx0 + 0.5 * tw, ty0 + eh + 28.0, layer="CENTERLINE")
    elif pt == "hammer":
        wh_s = float(spec.get("W_pier_stem") or (2700.0 + float(spec["T_pier"]))) * sc
        cad_rect(msp, tx0 + 0.5 * (tw - wh_s), ty0 + eh, wh_s, 26.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw, ty0 + eh, tx0 + 0.5 * tw, ty0 + eh + 28.0, layer="CENTERLINE")
        if cw != "square":
            cw_s = min(wh_s * 0.28, float(spec["R_cw"]) * sc)
            cad_line(msp, tx0 + 0.5 * (tw - wh_s) + cw_s, ty0 + eh, tx0 + 0.5 * (tw - wh_s) + cw_s, ty0 + eh + 26.0, layer="CONC_HIDDEN")
            cad_line(msp, tx0 + 0.5 * (tw + wh_s) - cw_s, ty0 + eh, tx0 + 0.5 * (tw + wh_s) - cw_s, ty0 + eh + 26.0, layer="CONC_HIDDEN")
    elif pt == "multi":
        nc = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        c_w = max(8.0, min(tp_s, wp_s / (1.8 * nc)))
        span_c = max(c_w, wp_s - c_w)
        for ic in range(nc):
            xc_m = tx0 + p_off + 0.5 * c_w + ic * (span_c / max(1, nc - 1))
            cad_rect(msp, xc_m - 0.5 * c_w, ty0 + eh, c_w, 26.0, layer="CONC_OUTLINE")
            cad_line(msp, xc_m, ty0 + eh, xc_m, ty0 + eh + 28.0, layer="CENTERLINE")
    else:
        cad_rect(msp, tx0 + p_off, ty0 + eh, wp_s, 26.0, layer="CONC_OUTLINE")
        if cw != "square":
            cw_s = float(spec["R_cw"]) * sc
            for k in (0.3, 0.65, 1.0):
                cad_line(msp, tx0 + p_off + cw_s * k, ty0 + eh, tx0 + p_off + cw_s * k, ty0 + eh + 26.0, layer="CONC_HIDDEN")
                cad_line(msp, tx0 + p_off + wp_s - cw_s * k, ty0 + eh, tx0 + p_off + wp_s - cw_s * k, ty0 + eh + 26.0, layer="CONC_HIDDEN")
    if is_well_fnd:
        w_out_t = min(tw * 0.85, max(wp_s * 0.65, 60.0))
        w_in_t = w_out_t * (float(spec.get("well_inner_d", 4600)) / max(1000.0, float(spec.get("well_outer_d", 6500))))
        cad_rect(msp, tx0 + 0.5 * (tw - w_out_t), ty0 - 48.0, w_out_t, 48.0, layer="CONC_OUTLINE")
        cad_rect(msp, tx0 + 0.5 * (tw - w_in_t), ty0 - 42.0, w_in_t, 42.0, layer="CONC_HIDDEN")
    elif not is_open_fnd:
        for iy in range(int(spec["N_py"])):
            pcx = tx0 + (ep + iy * Sp) * sc
            pw = Dp * sc
            cad_rect(msp, pcx - pw * 0.5, ty0 - 48.0, pw, 48.0 + 1.5, layer="CONC_OUTLINE")
            cad_line(msp, pcx, ty0 - 52.0, pcx, ty0 + eh + 8.0, layer="CENTERLINE")
            cad_pl(msp, [(pcx - pw * 0.36, ty0 - 46.0), (pcx - pw * 0.36, ty0 + eh * 0.55), (pcx - pw * 0.14, ty0 + eh * 0.55)], layer="REBAR_MAIN")
            cad_pl(msp, [(pcx + pw * 0.36, ty0 - 46.0), (pcx + pw * 0.36, ty0 + eh * 0.55), (pcx + pw * 0.14, ty0 + eh * 0.55)], layer="REBAR_MAIN")
    cad_pl(msp, [(tx0 + 2.0, ty0 + eh - 4.0), (tx0 + 2.0, ty0 + 2.2), (tx0 + tw - 2.0, ty0 + 2.2), (tx0 + tw - 2.0, ty0 + eh - 4.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(tx0 + 3.5, ty0 + 4.0), (tx0 + 3.5, ty0 + eh - 2.2), (tx0 + tw - 3.5, ty0 + eh - 2.2), (tx0 + tw - 3.5, ty0 + 4.0)], layer="REBAR_MAIN")
    for k_sf in range(4):
        y_sf = ty0 + 4.8 + k_sf * (eh - 9.6) / 3.0
        cad_dot(msp, tx0 + 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
        cad_dot(msp, tx0 + tw - 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
    x_gap_tt = tx0 + (ep + 0.5 * Sp) * sc
    if is_well_fnd:
        cad_callout_bubble(msp, "2", tx0 - 14.0, ty0 - 10.0, tx0 + tw * 0.25, ty0 + 2.2, r=2.6)
    else:
        cad_callout_bubble(msp, "2", x_gap_tt, ty0 - 15.0, x_gap_tt, ty0 + 2.2, r=2.6)
    # Bubble (4) strictly OUTSIDE pier concrete (right of cap top, ZERO collision with wall/hammer/multi pier shaft!)
    cad_callout_bubble(msp, "4", tx0 + tw + 12.0, ty0 + eh + 9.0, tx0 + tw - 9.0, ty0 + eh - 2.2, r=2.6)
    cad_callout_bubble(msp, "5", tx0 + tw + 12.0, y_sf_mid, tx0 + tw - 4.0, y_sf_mid, r=2.5)
    cad_dim_h(msp, tx0, tx0 + tw, ty0 + eh + 36.0, ty0 + eh, f"{int(Wy)}")
    cad_title_underlined(msp, "ELEVATION ALONG T-T AXIS (SECTION A-A)", f"({pier_tag} · 1:75)", tx0 + tw * 0.5, ty0 - 60.0, h=1.80)

    # --- VIEW 3 & 4 (BOTTOM-LEFT & MID): 3D-SYNCED PLAN AT TOP & REINF PLAN ---
    for px0, ptitle, is_reinf in (
        (54.0, f"PLAN AT TOP OF PIER {('WELL CAP' if is_well_fnd else ('FOOTING' if is_open_fnd else 'PILE CAP (PG2)'))}", False),
        (228.0, f"REINF. PLAN OF PIER {('WELL CAP' if is_well_fnd else ('FOOTING' if is_open_fnd else 'PILE CAP (PG2)'))}", True),
    ):
        py0 = 152.0
        plw, plh = Lx * sc, Wy * sc
        cad_rect(msp, px0, py0, plw, plh, layer="CONC_OUTLINE")
        if is_well_fnd:
            r_wo = min(plw, plh) * 0.44
            r_wi = r_wo * (float(spec.get("well_inner_d", 4600)) / max(1000.0, float(spec.get("well_outer_d", 6500))))
            cad_circle(msp, px0 + 0.5 * plw, py0 + 0.5 * plh, r=r_wo, layer="CONC_HIDDEN")
            cad_circle(msp, px0 + 0.5 * plw, py0 + 0.5 * plh, r=r_wi, layer="CONC_HIDDEN")
        elif not is_open_fnd:
            for ix in range(int(spec["N_px"])):
                cxp = px0 + (ep + ix * Sp) * sc
                if not is_reinf:
                    cad_line(msp, cxp, py0 - 2.5, cxp, py0 + plh + 2.5, layer="CENTERLINE")
                for iy in range(int(spec["N_py"])):
                    cyp = py0 + (ep + iy * Sp) * sc
                    cad_circle(msp, cxp, cyp, r=Dp * 0.5 * sc, layer="CONC_HIDDEN")
                    if not is_reinf and ix == 0:
                        cad_line(msp, px0 - 2.5, cyp, px0 + plw + 2.5, cyp, layer="CENTERLINE")
        if not is_reinf:
            # Draw EXACT 3D-synced pier shaft footprint (semicircular / pointed / square / circ / multi!)
            _draw_pier_footprint_on_plan(msp, px0 + plw * 0.5, py0 + plh * 0.5, spec, sc)
            cad_line(msp, px0 + plw * 0.5, py0 - 6.0, px0 + plw * 0.5, py0 + plh + 6.0, layer="CENTERLINE")
            cad_cut_marker(msp, "A", px0 + plw * 0.5, py0 + plh + 5.0, py0 - 5.0, direction=1)
            cad_line(msp, px0 - 6.0, py0 + plh * 0.5, px0 + plw + 6.0, py0 + plh * 0.5, layer="CENTERLINE")
            cad_cut_marker_horiz(msp, "B", px0 - 4.0, py0 + plh * 0.5, up=True)
            cad_cut_marker_horiz(msp, "B", px0 + plw + 4.0, py0 + plh * 0.5, up=True)
            cad_dim_h(msp, px0, px0 + plw, py0 + plh + 22.0, py0 + plh, f"{int(Lx)}")
            if (not is_open_fnd and not is_well_fnd) and int(spec["N_px"]) >= 2:
                cad_dim_h(msp, px0 + ep * sc, px0 + (ep + Sp) * sc, py0 + plh + 11.0, py0 + plh, f"{int(Sp)} C/C", h=1.85, style="AIC_DIM_SM")
            cad_dim_v(msp, py0, py0 + plh, px0 - 24.0, px0, f"{int(Wy)}", left=True)
            if (not is_open_fnd and not is_well_fnd) and int(spec["N_py"]) >= 2:
                cad_dim_v(msp, py0 + ep * sc, py0 + (ep + Sp) * sc, px0 - 12.0, px0, f"{int(Sp)} C/C", h=1.85, left=True, style="AIC_DIM_SM")
        else:
            # Representative horizontal red bar (1) + leader offset +3.5 mm ABOVE red bar so black leader never overwrites red bar!
            y_bar1 = py0 + plh * 0.35
            x_tr1 = px0 + plw * 0.35
            cad_pl(msp, [(px0 + cov_sc, y_bar1), (px0 + plw - cov_sc, y_bar1)], layer="REBAR_MAIN")
            cad_k185_dist_track_v(msp, x_tr1, py0 + cov_sc, py0 + plh - cov_sc)
            cad_k185_dist_callout(msp, "1", x_tr1, y_bar1, px0 + plw + 13.0, y_bar1 + 3.5, r=2.6)
            # Representative vertical cyan bar (2) + clean straight-up leader (zero tight jog!)
            x_bar2 = px0 + plw * 0.65
            y_tr2 = py0 + plh * 0.68
            cad_k185_thick_rep_bar(msp, x_bar2, py0 + cov_sc, py0 + plh - cov_sc, layer="REBAR_STIRRUP")
            cad_k185_dist_track(msp, y_tr2, [px0 + cov_sc, px0 + plw - cov_sc], end_arrow=True)
            cad_k185_dist_callout(msp, "2", x_bar2, y_tr2, x_bar2 + 1.85, py0 + plh + 14.0, r=2.6)
        cad_title_underlined(msp, ptitle, "(SCALE 1:75)", px0 + plw * 0.5, py0 - 18.0, h=1.85)

    # --- VIEW 5A & 5B (CENTER-RIGHT): 3D-SYNCED FOUNDATION DETAIL (BORED PILE / OPEN FOOTING / WELL STEINING) ---
    px_d, py_d = 472.0, 345.0
    if is_open_fnd:
        # Open/Raft Footing Haunch + Pier Starter Anchorage Detail (NO bored piles!)
        cad_pl(msp, [(px_d - 34.0, py_d + 10.0), (px_d + 34.0, py_d + 10.0), (px_d + 34.0, py_d + 46.0), (px_d + 16.0, py_d + 72.0), (px_d - 16.0, py_d + 72.0), (px_d - 34.0, py_d + 46.0)], layer="CONC_OUTLINE", close=True)
        cad_rect(msp, px_d - 12.0, py_d + 72.0, 24.0, 74.0, layer="CONC_OUTLINE")
        cad_rect(msp, px_d - 36.0, py_d + 6.0, 72.0, 4.0, layer="CONC_HIDDEN")
        cad_pl(msp, [(px_d - 31.0, py_d + 42.0), (px_d - 31.0, py_d + 14.0), (px_d + 31.0, py_d + 14.0), (px_d + 31.0, py_d + 42.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(px_d - 22.0, py_d + 17.0), (px_d - 9.0, py_d + 17.0), (px_d - 9.0, py_d + 140.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(px_d + 22.0, py_d + 17.0), (px_d + 9.0, py_d + 17.0), (px_d + 9.0, py_d + 140.0)], layer="REBAR_MAIN")
        for ys_t in (84.0, 96.0, 108.0, 120.0, 132.0):
            cad_line(msp, px_d - 9.0, py_d + ys_t, px_d + 9.0, py_d + ys_t, layer="REBAR_STIRRUP")
        cad_callout_bubble(msp, "1", px_d - 38.0, py_d + 14.0, px_d - 28.0, py_d + 14.0, r=2.6)
        cad_callout_bubble(msp, "6", px_d + 26.0, py_d + 110.0, px_d + 9.0, py_d + 110.0, r=2.6)
        cad_title_underlined(msp, f"PIER {fp_kind.upper()} FOOTING STARTER DETAIL", f"({ftg_prof.upper()} · 1:50)", px_d, py_d - 10.0, h=1.72)
        scx, scy, scr = 472.0, 212.0, 27.0
        cad_rect(msp, scx - 28.0, scy - 16.0, 56.0, 32.0, layer="CONC_OUTLINE")
        cad_rect(msp, scx - 25.0, scy - 13.0, 50.0, 26.0, layer="REBAR_MAIN")
        cad_line(msp, scx - 25.0, scy, scx + 25.0, scy, layer="REBAR_STIRRUP")
        cad_dim_h(msp, scx - 28.0, scx + 28.0, scy + 24.0, scy + 16.0, f"D={int(Dc)}mm")
        cad_title_underlined(msp, "FOOTING MAT DETAIL (SEC C-C)", "(SCALE 1:25)", scx, scy - scr - 10.0, h=1.70)
    elif is_well_fnd:
        # Well Steining + Curb + Well Cap Detail
        cad_rect(msp, px_d - 26.0, py_d, 52.0, 145.0, layer="CONC_OUTLINE")
        cad_rect(msp, px_d - 15.0, py_d + 18.0, 30.0, 127.0, layer="CONC_HIDDEN")
        cad_rect(msp, px_d - 32.0, py_d + 145.0, 64.0, 28.0, layer="CONC_OUTLINE")
        for xw_r in (px_d - 23.0, px_d - 18.0, px_d + 18.0, px_d + 23.0):
            cad_line(msp, xw_r, py_d + 6.0, xw_r, py_d + 166.0, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "6", px_d - 34.0, py_d + 92.0, px_d - 23.0, py_d + 92.0, r=2.6)
        cad_title_underlined(msp, f"WELL STEINING DETAIL ({int(spec.get('well_outer_d', 6500))} DIA)", "(SCALE 1:50)", px_d, py_d - 14.0, h=1.72)
        scx, scy, scr = 472.0, 212.0, 27.0
        scr_i = scr * (float(spec.get("well_inner_d", 4600)) / max(1000.0, float(spec.get("well_outer_d", 6500))))
        cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr_i, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr - 2.2, layer="REBAR_STIRRUP")
        cad_circle(msp, scx, scy, r=scr_i + 2.2, layer="REBAR_STIRRUP")
        for k in range(20):
            ang = k * 2.0 * math.pi / 20.0
            cad_dot(msp, scx + (scr - 3.3) * math.cos(ang), scy + (scr - 3.3) * math.sin(ang), r=0.65, layer="REBAR_MAIN")
            cad_dot(msp, scx + (scr_i + 3.3) * math.cos(ang), scy + (scr_i + 3.3) * math.sin(ang), r=0.65, layer="REBAR_MAIN")
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"O.D. {int(spec.get('well_outer_d', 6500))}")
        cad_title_underlined(msp, "SECTION C-C (WELL STEINING)", "(SCALE 1:50)", scx, scy - scr - 14.0, h=1.75)
    else:
        cad_rect(msp, px_d - 18.0, py_d, 36.0, 145.0, layer="CONC_OUTLINE")
        cad_rect(msp, px_d - 32.0, py_d + 142.0, 64.0, 34.0, layer="CONC_OUTLINE")
        cad_pl(msp, [(px_d - 14.0, py_d + 4.0), (px_d - 14.0, py_d + 165.0), (px_d - 6.0, py_d + 165.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(px_d + 14.0, py_d + 4.0), (px_d + 14.0, py_d + 165.0), (px_d + 6.0, py_d + 165.0)], layer="REBAR_MAIN")
        for y_sp in (118.0, 123.0, 128.0, 133.0, 138.0, 34.0, 48.0, 62.0, 76.0, 90.0, 104.0, 7.0, 12.0, 17.0, 22.0):
            cad_line(msp, px_d - 14.0, py_d + y_sp, px_d + 14.0, py_d + y_sp, layer="REBAR_STIRRUP")
        cad_k185_dist_track_v(msp, px_d, py_d + 115.0, py_d + 141.0)
        cad_k185_dist_callout(msp, "7", px_d, py_d + 128.0, px_d + 28.0, py_d + 128.0, r=2.6)
        cad_k185_dist_track_v(msp, px_d, py_d + 28.0, py_d + 112.0)
        cad_k185_dist_callout(msp, "8", px_d, py_d + 70.0, px_d + 28.0, py_d + 70.0, r=2.6)
        cad_k185_dist_track_v(msp, px_d, py_d + 4.0, py_d + 25.0)
        cad_k185_dist_callout(msp, "7", px_d, py_d + 14.5, px_d + 28.0, py_d + 14.5, r=2.6)
        cad_callout_bubble(msp, "6", px_d - 28.0, py_d + 92.0, px_d - 14.0, py_d + 92.0, r=2.6)
        cad_dim_v(msp, py_d + 142.0, py_d + 165.0, px_d + 38.0, px_d + 14.0, "1000", left=False, style="AIC_DIM_SM")
        cad_title_underlined(msp, f"R/F DETAILS OF {int(Dp)} DIA PIER PILE", "(TOP/BOT 3m CONFINED · 1:50)", px_d, py_d - 14.0, h=1.8)
        scx, scy, scr = 472.0, 212.0, 27.0
        n_p_bars = int(spec["n_pile_vert"])
        d_p_bars = int(spec["d_pile_vert"])
        cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr - 3.0, layer="REBAR_STIRRUP")
        for k in range(n_p_bars):
            ang = k * 2.0 * math.pi / float(n_p_bars)
            cad_dot(msp, scx + (scr - 4.3) * math.cos(ang), scy + (scr - 4.3) * math.sin(ang), r=0.80, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "6", scx - scr - 13.0, scy, scx - (scr - 4.3), scy, r=2.6)
        cad_callout_bubble(msp, "7/8", scx + scr + 14.0, scy, scx + (scr - 3.0), scy, r=2.9)
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"{int(Dp)} DIA ({n_p_bars}-{d_p_bars} DIA)")
        cad_title_underlined(msp, "SECTION C-C (PIER BORED PILE)", "(SCALE 1:25)", scx, scy - scr - 14.0, h=1.75)

    # --- RIGHT SIDE: PIER PILE & PILE CAP SCHEDULE (1..8) ---
    p_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["pcap_bars"].items()]
    y_after = _draw_schedule_table(msp, 558.0, 574.0, [18.0, 16.0, 78.0, 148.0], "PIER PILE & PILE CAP SCHEDULE (PG2)", p_rows, row_h=24.5)
    for i, ln in enumerate((
        "GENERAL NOTES (PIER PILE & PILE CAP):",
        f"1. CONCRETE GRADE: PILE / PILE CAP / PIER = M{spec['fck']}; PCC = M15 (100mm).",
        f"2. STEEL: {spec['grade_steel']} · COVER: PILE {int(spec['cov_pile'])}mm, CAP {int(spec['cov_pcap'])}mm.",
        "3. BOND LENGTH = 40D · LAP = 72D (STAGGERED, MAX 50% AT ONE SECTION).",
        "4. PIER STARTER BARS LEFT IN POSITION WHILE CASTING PILE CAP.",
    )):
        cad_text(msp, ln, 558.0, y_after - 10.0 - i * 8.4, h=1.65 if i == 0 else 1.42, layer="TEXT_TITLE" if i == 0 else "TEXT_NOTE")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_sheet_02_wall_pier_and_cap(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    reg = build_pile_pier_bar_registry(spec)
    pt = str(spec.get("pier_type") or "wall").lower()
    cw = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    cap_prof = str(spec.get("pier_cap_profile") or "chamfered").lower()
    pier_hdr = (
        f"MULTI-COLUMN ({int(spec.get('pier_n_cols') or 2)}x{int(spec['T_pier'])} DIA) PIER" if pt == "multi"
        else (f"HAMMERHEAD PIER ({int(spec['T_pier'])}x{int(spec.get('W_pier_stem') or spec['W_pier_tot'])}mm)" if pt == "hammer"
              else (f"CIRCULAR COLUMN PIER ({int(spec['T_pier'])} DIA)" if pt == "circ"
                    else f"WALL-TYPE PIER ({cw.upper()} CUTWATERS)"))
    )
    draw_a1_border_and_titleblock(
        msp,
        title=f"{pier_hdr} & {cap_prof.upper()} PIER CAP — REINFORCEMENT",
        subtitle=f"PIER {int(spec['T_pier'])}x{int(spec['W_pier_tot'])}mm · {cap_prof.upper()} CAP {int(spec['W_piercap_LL'])}x{int(spec['H_piercap'])}mm · {spec['n_girders']} PEDESTALS",
        dwg_no="AIC/PR-01/SH-02",
        scale_txt="1:50 / 1:25 / 1:20",
        sheet_meta=f"3D-SYNCED {pier_hdr} + 6-LEG CAP STIRRUPS · TOTAL PIER STEEL = {reg['total_steel_kg_per_pier']:,.1f} kg",
        project_title=f"3D-SYNCED PIER SUBSTRUCTURE — {pier_hdr}",
    )

    Tp, Wpc, Hpc, Hp = float(spec["T_pier"]), float(spec["W_piercap_LL"]), float(spec["H_piercap"]), float(spec["H_pier"])

    # --- VIEW 1 (TOP-LEFT): 3D-SYNCED PIER CAP CROSS-SECTION (L-L: CURVED / CHAMFERED / FLAT SOFFIT!) ---
    sc_c = 0.052
    cx, y0 = 132.0, 412.0
    tp_s, wpc_s, hpc_s = Tp * sc_c, Wpc * sc_c, Hpc * sc_c
    hb_s = float(spec["H_piercap_bevel"]) * sc_c
    cad_rect(msp, cx - tp_s * 0.5, y0 - 38.0, tp_s, 38.0, layer="CONC_OUTLINE")
    if cap_prof == "flat":
        cap_poly = [
            (cx - wpc_s * 0.5, y0), (cx + wpc_s * 0.5, y0),
            (cx + wpc_s * 0.5, y0 + hpc_s), (cx - wpc_s * 0.5, y0 + hpc_s),
        ]
        st_poly = [
            (cx - wpc_s * 0.5 + 2.5, y0 + 2.5), (cx + wpc_s * 0.5 - 2.5, y0 + 2.5),
            (cx + wpc_s * 0.5 - 2.5, y0 + hpc_s - 2.5), (cx - wpc_s * 0.5 + 2.5, y0 + hpc_s - 2.5),
        ]
    elif cap_prof == "curved":
        r_arc = [(cx + tp_s * 0.5 + (wpc_s * 0.5 - tp_s * 0.5) * (1.0 - math.cos(k * 0.5 * math.pi / 8.0)), y0 + hb_s * math.sin(k * 0.5 * math.pi / 8.0)) for k in range(9)]
        l_arc = [(cx - tp_s * 0.5 - (wpc_s * 0.5 - tp_s * 0.5) * (1.0 - math.cos((8 - k) * 0.5 * math.pi / 8.0)), y0 + hb_s * math.sin((8 - k) * 0.5 * math.pi / 8.0)) for k in range(9)]
        cap_poly = [(cx - tp_s * 0.5, y0)] + r_arc + [(cx + wpc_s * 0.5, y0 + hpc_s), (cx - wpc_s * 0.5, y0 + hpc_s)] + l_arc
        # Exact inset concave curved stirrup — 100% INSIDE curved concrete soffit (ZERO corner poke-out!)
        r_st_arc = [(cx + (tp_s * 0.5 - 2.5) + ((wpc_s * 0.5 - 2.5) - (tp_s * 0.5 - 2.5)) * (1.0 - math.cos(k * 0.5 * math.pi / 8.0)), (y0 + 2.5) + (hb_s - 0.8) * math.sin(k * 0.5 * math.pi / 8.0)) for k in range(9)]
        l_st_arc = [(cx - (tp_s * 0.5 - 2.5) - ((wpc_s * 0.5 - 2.5) - (tp_s * 0.5 - 2.5)) * (1.0 - math.cos((8 - k) * 0.5 * math.pi / 8.0)), (y0 + 2.5) + (hb_s - 0.8) * math.sin((8 - k) * 0.5 * math.pi / 8.0)) for k in range(9)]
        st_poly = [(cx - tp_s * 0.5 + 2.5, y0 + 2.5)] + r_st_arc + [(cx + wpc_s * 0.5 - 2.5, y0 + hpc_s - 2.5), (cx - wpc_s * 0.5 + 2.5, y0 + hpc_s - 2.5)] + l_st_arc
    else:
        cap_poly = [
            (cx - tp_s * 0.5, y0), (cx + tp_s * 0.5, y0), (cx + wpc_s * 0.5, y0 + hb_s),
            (cx + wpc_s * 0.5, y0 + hpc_s), (cx - wpc_s * 0.5, y0 + hpc_s), (cx - wpc_s * 0.5, y0 + hb_s),
        ]
        st_poly = [
            (cx - tp_s * 0.5 + 2.5, y0 + 2.5), (cx + tp_s * 0.5 - 2.5, y0 + 2.5), (cx + wpc_s * 0.5 - 2.5, y0 + hb_s),
            (cx + wpc_s * 0.5 - 2.5, y0 + hpc_s - 2.5), (cx - wpc_s * 0.5 + 2.5, y0 + hpc_s - 2.5), (cx - wpc_s * 0.5 + 2.5, y0 + hb_s),
        ]
    cad_pl(msp, cap_poly, layer="CONC_OUTLINE", close=True)
    ped_s = float(spec["ped_L_LL"]) * sc_c
    cad_rect(msp, cx - ped_s * 0.5, y0 + hpc_s, ped_s, float(spec["ped_H"]) * sc_c, layer="CONC_OUTLINE")
    y_st_b = y0 + 2.5
    y_st_t = y0 + hpc_s - 2.5
    cad_pl(msp, st_poly, layer="REBAR_STIRRUP", close=True)
    for lx_s in (-tp_s * 0.40, -tp_s * 0.14, tp_s * 0.14, tp_s * 0.40):
        cad_line(msp, cx + lx_s, y_st_b + 0.25, cx + lx_s, y_st_t - 0.25, layer="REBAR_STIRRUP")
    # Top (C1: 19 nos), Bottom (C2: 11 nos), and Bevel/Side-face (C3: 5 nos/face)
    n_c1 = int(spec["cap_bars"]["C1"]["count"])
    n_c2 = int(spec["cap_bars"]["C2"]["count"])
    for k in range(n_c1):
        cad_dot(msp, cx - wpc_s * 0.5 + 4.5 + k * (wpc_s - 9.0) / max(1, n_c1 - 1), y0 + hpc_s - 4.2, r=0.78, layer="REBAR_MAIN")
    c2_span_w = wpc_s if cap_prof == "flat" else tp_s
    for k in range(n_c2):
        cad_dot(msp, cx - c2_span_w * 0.5 + 4.5 + k * (c2_span_w - 9.0) / max(1, n_c2 - 1), y0 + 4.2, r=0.78, layer="REBAR_MAIN")
    # Side/bevel/curved face longitudinal bars (C3: tangential strictly INSIDE active stirrup profile!)
    c3_pts_r = []
    if cap_prof == "flat":
        xv = wpc_s * 0.5 - 4.2
        for k_s in range(5):
            yv = (y_st_b + 3.2) + k_s * ((y_st_t - 3.2) - (y_st_b + 3.2)) / 4.0
            cad_dot(msp, cx - xv, yv, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, cx + xv, yv, r=0.72, layer="REBAR_MAIN")
            c3_pts_r.append((cx + xv, yv))
    elif cap_prof == "curved":
        for k_a in (2, 4, 6):
            th = k_a * 0.5 * math.pi / 8.0
            xb = (tp_s * 0.5 - 2.5) + ((wpc_s * 0.5 - 2.5) - (tp_s * 0.5 - 2.5)) * (1.0 - math.cos(th)) - 1.7
            yb = (y0 + 2.5) + (hb_s - 0.8) * math.sin(th) + 1.5
            cad_dot(msp, cx - xb, yb, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, cx + xb, yb, r=0.72, layer="REBAR_MAIN")
            c3_pts_r.append((cx + xb, yb))
        for f_vs in (0.35, 0.72):
            xv = wpc_s * 0.5 - 4.2
            yv = (y0 + hb_s) + f_vs * (y_st_t - (y0 + hb_s))
            cad_dot(msp, cx - xv, yv, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, cx + xv, yv, r=0.72, layer="REBAR_MAIN")
    else:
        for f_bv in (0.28, 0.58, 0.88):
            xb = (tp_s * 0.5 - 2.5) + f_bv * ((wpc_s * 0.5 - 2.5) - (tp_s * 0.5 - 2.5)) - 2.0
            yb = y_st_b + f_bv * ((y0 + hb_s) - y_st_b) + 1.3
            cad_dot(msp, cx - xb, yb, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, cx + xb, yb, r=0.72, layer="REBAR_MAIN")
            c3_pts_r.append((cx + xb, yb))
        for f_vs in (0.32, 0.68):
            xv = wpc_s * 0.5 - 4.2
            yv = (y0 + hb_s) + f_vs * (y_st_t - (y0 + hb_s))
            cad_dot(msp, cx - xv, yv, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, cx + xv, yv, r=0.72, layer="REBAR_MAIN")
    # Pier shaft vertical bars (P1) cleanly hooked 90-deg INWARD inside the flared cap!
    cad_pl(msp, [(cx - tp_s * 0.5 + 2.5, y0 - 36.0), (cx - tp_s * 0.5 + 2.5, y0 + hpc_s - 6.0), (cx - tp_s * 0.5 + 11.5, y0 + hpc_s - 6.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(cx + tp_s * 0.5 - 2.5, y0 - 36.0), (cx + tp_s * 0.5 - 2.5, y0 + hpc_s - 6.0), (cx + tp_s * 0.5 - 11.5, y0 + hpc_s - 6.0)], layer="REBAR_MAIN")
    # Move 750 vertical dim cleanly to the LEFT so right-side bubbles C1/C4/C3/C2 have ZERO collision & ZERO leader crossings!
    cad_dim_v(msp, y0, y0 + hpc_s, cx - wpc_s * 0.5 - 14.0, cx - wpc_s * 0.5, f"{int(Hpc)}", left=True)
    cad_dim_h(msp, cx - wpc_s * 0.5, cx + wpc_s * 0.5, y0 + hpc_s + float(spec["ped_H"]) * sc_c + 12.0, y0 + hpc_s, f"PIER CAP = {int(Wpc)}")
    cad_dim_h(msp, cx - tp_s * 0.5, cx + tp_s * 0.5, y0 - 48.0, y0 - 38.0, f"PIER = {int(Tp)}")
    xr_bub = cx + wpc_s * 0.5 + 18.0
    cad_callout_bubble(msp, "C1", xr_bub, y0 + hpc_s + 0.5, cx + wpc_s * 0.5 - 4.5, y0 + hpc_s - 4.2, r=2.7)
    cad_callout_bubble(msp, "C4", xr_bub, y0 + hb_s + 4.5, cx + wpc_s * 0.5 - 2.5, y0 + hb_s + 4.5, r=2.7)
    cad_callout_bubble(msp, "C3", xr_bub, y0 + 16.0, c3_pts_r[1][0], c3_pts_r[1][1], r=2.7)
    cad_callout_bubble(msp, "C2", xr_bub, y0 + 3.5, cx + tp_s * 0.5 - 4.5, y0 + 4.2, r=2.7)
    cad_callout_bubble(msp, "P1", cx - tp_s * 0.5 - 18.0, y0 - 20.0, cx - tp_s * 0.5 + 2.5, y0 - 20.0, r=2.7)
    cad_title_underlined(msp, "R/F DETAILS OF FLARED PIER CAP (L-L)", "(6-LEG TRAPEZOIDAL STIRRUP C4 · 1:25)", cx, y0 - 60.0, h=1.85)

    # --- VIEW 2 (TOP-MID): PIER CAP ELEVATION ALONG T-T AXIS (3D-SYNCED PIER SHAFT!) ---
    tx0, ty0 = 278.0, 442.0
    sc_t = min(215.0 / float(spec["W_pier_tot"]), 32.0 / Hpc)
    tw_p = float(spec["W_pier_tot"]) * sc_t
    th_c = Hpc * sc_t
    cad_rect(msp, tx0, ty0, tw_p, th_c, layer="CONC_OUTLINE")
    if pt == "circ":
        cw_col = max(16.0, Tp * sc_t * 1.15)
        cad_rect(msp, tx0 + 0.5 * (tw_p - cw_col), ty0 - 45.0, cw_col, 45.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw_p, ty0 - 48.0, tx0 + 0.5 * tw_p, ty0 + th_c + 8.0, layer="CENTERLINE")
    elif pt == "hammer":
        wh_t = max(32.0, min(tw_p * 0.58, float(spec.get("W_pier_stem") or (2700.0 + Tp)) * sc_t))
        cad_rect(msp, tx0 + 0.5 * (tw_p - wh_t), ty0 - 45.0, wh_t, 45.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw_p, ty0 - 48.0, tx0 + 0.5 * tw_p, ty0 + th_c + 8.0, layer="CENTERLINE")
        if cw != "square":
            cw_st = min(wh_t * 0.28, float(spec["R_cw"]) * sc_t)
            cad_line(msp, tx0 + 0.5 * (tw_p - wh_t) + cw_st, ty0 - 45.0, tx0 + 0.5 * (tw_p - wh_t) + cw_st, ty0, layer="CONC_HIDDEN")
            cad_line(msp, tx0 + 0.5 * (tw_p + wh_t) - cw_st, ty0 - 45.0, tx0 + 0.5 * (tw_p + wh_t) - cw_st, ty0, layer="CONC_HIDDEN")
    elif pt == "multi":
        nc = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        cw_col = max(12.0, min(Tp * sc_t, tw_p / (1.8 * nc)))
        span_c = max(cw_col, tw_p - 2.0 * cw_col)
        for ic in range(nc):
            xc_m = tx0 + cw_col + ic * (span_c / max(1, nc - 1))
            cad_rect(msp, xc_m - 0.5 * cw_col, ty0 - 45.0, cw_col, 45.0, layer="CONC_OUTLINE")
            cad_line(msp, xc_m, ty0 - 48.0, xc_m, ty0 + th_c + 6.0, layer="CENTERLINE")
    else:
        cad_rect(msp, tx0, ty0 - 45.0, tw_p, 45.0, layer="CONC_OUTLINE")
        if cw != "square":
            cw_st = float(spec["R_cw"]) * sc_t
            for kf in (0.35, 0.70, 1.0):
                cad_line(msp, tx0 + cw_st * kf, ty0 - 45.0, tx0 + cw_st * kf, ty0, layer="CONC_HIDDEN")
                cad_line(msp, tx0 + tw_p - cw_st * kf, ty0 - 45.0, tx0 + tw_p - cw_st * kf, ty0, layer="CONC_HIDDEN")
    # Pedestals + Centerlines across all N girders
    n_g = int(spec["n_girders"])
    for gi in range(n_g):
        gx_f = (gi + 0.5) / n_g
        px_c = tx0 + gx_f * tw_p
        pw_p = min(22.0, float(spec["ped_W_TT"]) * sc_t)
        cad_rect(msp, px_c - pw_p * 0.5, ty0 + th_c, pw_p, 11.0, layer="CONC_OUTLINE")
        cad_line(msp, px_c, ty0 - 8.0, px_c, ty0 + th_c + 18.0, layer="CENTERLINE")
    # Pier cap longitudinal bars C1 (top) & C2 (bot)
    cad_pl(msp, [(tx0 + 2.0, ty0 + 3.0), (tx0 + 2.0, ty0 + th_c - 2.2), (tx0 + tw_p - 2.0, ty0 + th_c - 2.2), (tx0 + tw_p - 2.0, ty0 + 3.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(tx0 + 3.5, ty0 + th_c - 3.5), (tx0 + 3.5, ty0 + 2.2), (tx0 + tw_p - 3.5, ty0 + 2.2), (tx0 + tw_p - 3.5, ty0 + th_c - 3.5)], layer="REBAR_MAIN")
    cad_dim_h(msp, tx0, tx0 + tw_p, ty0 + th_c + 24.0, ty0 + th_c, f"PIER CAP LENGTH = {int(spec['W_pier_tot'])}")
    # Bubble C1 cleanly between Pedestals 1 & 2; Bubble C2 completely OUTSIDE concrete outline (right of cap)!
    cad_callout_bubble(msp, "C1", tx0 + tw_p * (1.0 / n_g), ty0 + th_c + 15.0, tx0 + tw_p * (1.0 / n_g), ty0 + th_c - 2.2, r=2.7)
    cad_callout_bubble(msp, "C2", tx0 + tw_p + 15.0, ty0 + 2.2, tx0 + tw_p - 3.5, ty0 + 2.2, r=2.7)
    cad_title_underlined(msp, "ELEVATION OF FLARED PIER CAP ALONG T-T AXIS", "(SCALE 1:50)", tx0 + tw_p * 0.5, ty0 - 58.0, h=1.85)

    # --- VIEW 3 (BOTTOM-LEFT): 3D-SYNCED PIER SHAFT REINF. PLAN (STADIUM / POINTED / SQUARE / HAMMERHEAD / CIRCULAR / MULTI-COL!) ---
    px0, py0 = 56.0, 212.0
    W_plan_stem = float(spec.get("W_pier_stem") or spec["W_pier_tot"]) if pt == "hammer" else float(spec["W_pier_tot"])
    sc_st = min(210.0 / max(1500.0, W_plan_stem), 36.0 / Tp)
    r_st = float(spec["R_cw"]) * sc_st
    ls_st = float(spec["L_pier_straight"]) * sc_st
    pcx_st = px0 + r_st + ls_st * 0.5
    pcy_st = py0 + r_st
    if pt == "circ":
        r_cc = max(24.0, min(32.0, r_st * 1.45))
        cad_circle(msp, pcx_st, pcy_st, r=r_cc, layer="CONC_OUTLINE")
        cad_circle(msp, pcx_st, pcy_st, r=r_cc - 2.6, layer="REBAR_STIRRUP")
        n_cb = 24
        for k in range(n_cb):
            a = k * 2.0 * math.pi / float(n_cb)
            cad_dot(msp, pcx_st + (r_cc - 4.0) * math.cos(a), pcy_st + (r_cc - 4.0) * math.sin(a), r=0.80, layer="REBAR_MAIN")
        cad_line(msp, pcx_st - r_cc - 4.0, pcy_st, pcx_st + r_cc + 4.0, pcy_st, layer="CENTERLINE")
        cad_line(msp, pcx_st, pcy_st - r_cc - 4.0, pcx_st, pcy_st + r_cc + 4.0, layer="CENTERLINE")
        cad_dim_h(msp, pcx_st - r_cc, pcx_st + r_cc, pcy_st + r_cc + 12.0, pcy_st + r_cc, f"PIER DIA = {int(Tp)}")
        cad_callout_bubble(msp, "P1", pcx_st - r_cc - 14.0, pcy_st - 10.0, pcx_st - (r_cc - 4.0), pcy_st, r=2.7)
        cad_callout_bubble(msp, "P2", pcx_st + r_cc + 14.0, pcy_st + 8.0, pcx_st + (r_cc - 2.6), pcy_st, r=2.7)
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {pier_hdr}", "(CIRCULAR SPIRAL & RADIAL MAIN BARS · 1:50)", pcx_st, pcy_st - r_cc - 18.0, h=1.80)
    elif pt == "multi":
        nc = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        r_mc = max(14.0, min(22.0, (ls_st + 2.0 * r_st) / (2.6 * nc)))
        span_mc = max(2.4 * r_mc, (ls_st + 2.0 * r_st) - 2.4 * r_mc)
        col_xs = [pcx_st - 0.5 * span_mc + ic * (span_mc / max(1, nc - 1)) for ic in range(nc)]
        for xc_m in col_xs:
            cad_circle(msp, xc_m, pcy_st, r=r_mc, layer="CONC_OUTLINE")
            cad_circle(msp, xc_m, pcy_st, r=r_mc - 2.2, layer="REBAR_STIRRUP")
            for k in range(16):
                a = k * 2.0 * math.pi / 16.0
                cad_dot(msp, xc_m + (r_mc - 3.4) * math.cos(a), pcy_st + (r_mc - 3.4) * math.sin(a), r=0.70, layer="REBAR_MAIN")
        cad_dim_h(msp, col_xs[0], col_xs[-1], pcy_st + r_mc + 14.0, pcy_st + r_mc, f"{nc} COLS · PIER C/C")
        cad_dim_v(msp, pcy_st - r_mc, pcy_st + r_mc, col_xs[0] - r_mc - 12.0, col_xs[0] - r_mc, f"D={int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", col_xs[0], pcy_st - r_mc - 13.0, col_xs[0], pcy_st - (r_mc - 3.4), r=2.7)
        cad_callout_bubble(msp, "P2", col_xs[-1], pcy_st - r_mc - 13.0, col_xs[-1], pcy_st - (r_mc - 2.2), r=2.7)
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {pier_hdr}", "(MULTI-COLUMN CIRCULAR SPIRALS · 1:50)", pcx_st, pcy_st - r_mc - 26.0, h=1.80)
    elif cw == "square":
        hw_sq = 0.5 * ls_st + r_st
        cad_rect(msp, pcx_st - hw_sq, pcy_st - r_st, 2.0 * hw_sq, 2.0 * r_st, layer="CONC_OUTLINE")
        cad_rect(msp, pcx_st - hw_sq + 2.2, pcy_st - r_st + 2.2, 2.0 * hw_sq - 4.4, 2.0 * r_st - 4.4, layer="REBAR_STIRRUP")
        r_cw_dot = r_st - 3.5
        sq_xs = [pcx_st - hw_sq + 3.5 + i * (2.0 * hw_sq - 7.0) / 15.0 for i in range(16)]
        for i, xx in enumerate(sq_xs):
            cad_dot(msp, xx, pcy_st + r_cw_dot, r=0.75, layer="REBAR_MAIN")
            cad_dot(msp, xx, pcy_st - r_cw_dot, r=0.75, layer="REBAR_MAIN")
            if i % 2 == 0 and 0 < i < 15:
                cad_pl(msp, [(xx - 2.0, pcy_st + r_cw_dot - 1.8), (xx - 2.0, pcy_st + r_cw_dot + 1.1), (xx, pcy_st + r_cw_dot + 1.1), (xx, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot + 1.8)], layer="REBAR_STIRRUP", fillet_r=0.55)
        stem_lbl_p = "HAMMERHEAD PIER" if pt == "hammer" else "SQUARE WALL PIER"
        cad_dim_h(msp, pcx_st - hw_sq, pcx_st + hw_sq, pcy_st + r_st + 14.0, pcy_st + r_st, f"{'HAMMERHEAD' if pt == 'hammer' else 'TOTAL'} PIER = {int(W_plan_stem)} (SQUARE)")
        cad_dim_v(msp, pcy_st - r_st, pcy_st + r_st, pcx_st - hw_sq - 12.0, pcx_st - hw_sq, f"{int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", sq_xs[3], pcy_st - r_st - 13.0, sq_xs[3], pcy_st - r_cw_dot, r=2.7)
        cad_callout_bubble(msp, "P2", sq_xs[7], pcy_st - r_st - 13.0, sq_xs[7], pcy_st - (r_st - 2.2), r=2.7)
        cad_callout_bubble(msp, "P4", sq_xs[10], pcy_st - r_st - 13.0, sq_xs[10], pcy_st, r=2.7)
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {stem_lbl_p}", "(CLOSED RECT. HOOPS & CROSS-LINKS · 1:50)", pcx_st, pcy_st - r_st - 26.0, h=1.85)
    elif cw == "pointed":
        prow_st = r_st * 1.60
        hs_p = max(12.0, 0.5 * ls_st + r_st - prow_st)
        outer_p = [
            (pcx_st - hs_p - prow_st, pcy_st), (pcx_st - hs_p, pcy_st + r_st), (pcx_st + hs_p, pcy_st + r_st),
            (pcx_st + hs_p + prow_st, pcy_st), (pcx_st + hs_p, pcy_st - r_st), (pcx_st - hs_p, pcy_st - r_st),
        ]
        hoop_p = [
            (pcx_st - hs_p - prow_st + 3.2, pcy_st), (pcx_st - hs_p + 0.8, pcy_st + r_st - 2.2), (pcx_st + hs_p - 0.8, pcy_st + r_st - 2.2),
            (pcx_st + hs_p + prow_st - 3.2, pcy_st), (pcx_st + hs_p - 0.8, pcy_st - r_st + 2.2), (pcx_st - hs_p + 0.8, pcy_st - r_st + 2.2),
        ]
        cad_pl(msp, outer_p, layer="CONC_OUTLINE", close=True)
        cad_pl(msp, hoop_p, layer="REBAR_STIRRUP", close=True)
        r_cw_dot = r_st - 3.5
        straight_xs = [pcx_st - hs_p + 1.5 + i * (2.0 * hs_p - 3.0) / 11.0 for i in range(12)]
        for i, xx in enumerate(straight_xs):
            cad_dot(msp, xx, pcy_st + r_cw_dot, r=0.75, layer="REBAR_MAIN")
            cad_dot(msp, xx, pcy_st - r_cw_dot, r=0.75, layer="REBAR_MAIN")
            if i % 2 == 0:
                cad_pl(msp, [(xx - 2.0, pcy_st + r_cw_dot - 1.8), (xx - 2.0, pcy_st + r_cw_dot + 1.1), (xx, pcy_st + r_cw_dot + 1.1), (xx, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot + 1.8)], layer="REBAR_STIRRUP", fillet_r=0.55)
        for f_p in (0.35, 0.70):
            cad_dot(msp, pcx_st + hs_p + f_p * (prow_st - 4.5), pcy_st + (1.0 - f_p) * r_cw_dot, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, pcx_st + hs_p + f_p * (prow_st - 4.5), pcy_st - (1.0 - f_p) * r_cw_dot, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, pcx_st - hs_p - f_p * (prow_st - 4.5), pcy_st + (1.0 - f_p) * r_cw_dot, r=0.72, layer="REBAR_MAIN")
            cad_dot(msp, pcx_st - hs_p - f_p * (prow_st - 4.5), pcy_st - (1.0 - f_p) * r_cw_dot, r=0.72, layer="REBAR_MAIN")
        cad_dot(msp, pcx_st + hs_p + prow_st - 4.8, pcy_st, r=0.75, layer="REBAR_MAIN")
        cad_dot(msp, pcx_st - hs_p - prow_st + 4.8, pcy_st, r=0.75, layer="REBAR_MAIN")
        cad_dim_h(msp, pcx_st - hs_p - prow_st, pcx_st + hs_p + prow_st, pcy_st + r_st + 14.0, pcy_st + r_st, f"{'HAMMERHEAD' if pt == 'hammer' else 'TOTAL'} PIER = {int(W_plan_stem)} (60 DEG POINTED CUTWATER)")
        cad_dim_v(msp, pcy_st - r_st, pcy_st + r_st, pcx_st - hs_p - prow_st - 12.0, pcx_st - hs_p - prow_st, f"{int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", straight_xs[2], pcy_st - r_st - 13.0, straight_xs[2], pcy_st - r_cw_dot, r=2.7)
        cad_callout_bubble(msp, "P2", straight_xs[6], pcy_st - r_st - 13.0, straight_xs[6], pcy_st - (r_st - 2.2), r=2.7)
        cad_callout_bubble(msp, "P4", straight_xs[8], pcy_st - r_st - 13.0, straight_xs[8], pcy_st, r=2.7)
        cad_callout_bubble(msp, "P3", pcx_st + hs_p + prow_st + 12.0, pcy_st - r_st - 10.0, pcx_st + hs_p + prow_st - 4.8, pcy_st, r=2.7)
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {'HAMMERHEAD' if pt == 'hammer' else 'POINTED CUTWATER'} PIER", "(60 DEG PROW HOOPS & NOSE BARS P3 · 1:50)", pcx_st, pcy_st - r_st - 26.0, h=1.85)
    else:
        # Semicircular Curved Water-Face Wall Pier (Stadium Concrete + Stadium Hoop P2 + Straight P1 + Cutwater Nose Dots P3 + Links P4!)
        outer_pts, hoop_pts = [], []
        r_hoop = r_st - 2.2
        r_cw_dot = r_st - 3.5
        for k in range(13):
            a = -math.pi * 0.5 + k * math.pi / 12.0
            outer_pts.append((pcx_st + ls_st * 0.5 + r_st * math.cos(a), pcy_st + r_st * math.sin(a)))
            hoop_pts.append((pcx_st + ls_st * 0.5 + r_hoop * math.cos(a), pcy_st + r_hoop * math.sin(a)))
        for k in range(13):
            a = math.pi * 0.5 + k * math.pi / 12.0
            outer_pts.append((pcx_st - ls_st * 0.5 + r_st * math.cos(a), pcy_st + r_st * math.sin(a)))
            hoop_pts.append((pcx_st - ls_st * 0.5 + r_hoop * math.cos(a), pcy_st + r_hoop * math.sin(a)))
        cad_pl(msp, outer_pts, layer="CONC_OUTLINE", close=True)
        cad_pl(msp, hoop_pts, layer="REBAR_STIRRUP", close=True)
        straight_xs = [pcx_st - ls_st * 0.5 + i * ls_st / 13.0 for i in range(14)]
        for i, xx in enumerate(straight_xs):
            cad_dot(msp, xx, pcy_st + r_cw_dot, r=0.75, layer="REBAR_MAIN")
            cad_dot(msp, xx, pcy_st - r_cw_dot, r=0.75, layer="REBAR_MAIN")
            if i % 2 == 0:
                cad_pl(
                    msp,
                    [(xx - 2.0, pcy_st + r_cw_dot - 1.8), (xx - 2.0, pcy_st + r_cw_dot + 1.1), (xx, pcy_st + r_cw_dot + 1.1),
                     (xx, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot + 1.8)],
                    layer="REBAR_STIRRUP",
                    fillet_r=0.55,
                )
        cw_right_dots = []
        for k in range(1, 11):
            a_r = -math.pi * 0.5 + k * math.pi / 11.0
            rx_d = pcx_st + ls_st * 0.5 + r_cw_dot * math.cos(a_r)
            ry_d = pcy_st + r_cw_dot * math.sin(a_r)
            cad_dot(msp, rx_d, ry_d, r=0.75, layer="REBAR_MAIN")
            cw_right_dots.append((rx_d, ry_d))
            a_l = math.pi * 0.5 + k * math.pi / 11.0
            cad_dot(msp, pcx_st - ls_st * 0.5 + r_cw_dot * math.cos(a_l), pcy_st + r_cw_dot * math.sin(a_l), r=0.75, layer="REBAR_MAIN")
        cad_dim_h(msp, pcx_st - ls_st * 0.5 - r_st, pcx_st + ls_st * 0.5 + r_st, pcy_st + r_st + 14.0, pcy_st + r_st, f"{'HAMMERHEAD' if pt == 'hammer' else 'TOTAL'} PIER = {int(W_plan_stem)} ({int(spec['R_cw'])} + {int(spec['L_pier_straight'])} + {int(spec['R_cw'])})")
        cad_dim_v(msp, pcy_st - r_st, pcy_st + r_st, pcx_st - ls_st * 0.5 - r_st - 12.0, pcx_st - ls_st * 0.5 - r_st, f"{int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", straight_xs[3], pcy_st - r_st - 13.0, straight_xs[3], pcy_st - r_cw_dot, r=2.7)
        cad_callout_bubble(msp, "P2", straight_xs[7], pcy_st - r_st - 13.0, straight_xs[7], pcy_st - r_hoop, r=2.7)
        cad_callout_bubble(msp, "P4", straight_xs[10], pcy_st - r_st - 13.0, straight_xs[10], pcy_st, r=2.7)
        cad_callout_bubble(msp, "P3", pcx_st + ls_st * 0.5 + r_st + 14.0, pcy_st - r_st - 10.0, cw_right_dots[2][0], cw_right_dots[2][1], r=2.7)
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {'HAMMERHEAD' if pt == 'hammer' else 'WALL-TYPE'} PIER (STADIUM HOOPS)", "(10 CUTWATER BARS P3 EACH END · 1:50)", pcx_st, pcy_st - r_st - 26.0, h=1.85)

    # --- VIEW 4 (BOTTOM-MID): PEDESTAL SECTION E-E WITH TOP PIER CAP SLAB + L-HOOKED STARTERS (C5) & 8 DIA MESH (C8)! ---
    epx, epy = 345.0, 222.0
    # Draw top portion of pier cap concrete slab underneath pedestal with clean jagged break-line at bottom!
    cad_pl(msp, [(epx - 16.0, epy - 16.0), (epx - 16.0, epy), (epx + 92.0, epy), (epx + 92.0, epy - 16.0)], layer="CONC_OUTLINE")
    cad_jagged_break_line(msp, epx - 16.0, epy - 16.0, epx + 92.0, epy - 16.0, layer="CONC_OUTLINE")
    cad_text(msp, "PIER CAP CONCRETE", epx + 38.0, epy - 12.8, h=1.25, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    # Pedestal block on top of pier cap
    cad_rect(msp, epx, epy, 76.0, 20.0, layer="CONC_OUTLINE")
    # Pedestal Inverted-U bar C5 anchored cleanly INSIDE pier cap concrete with outward 90-deg L-hooks!
    cad_pl(
        msp,
        [(epx - 4.0, epy - 9.5), (epx + 3.0, epy - 9.5), (epx + 3.0, epy + 17.0), (epx + 73.0, epy + 17.0), (epx + 73.0, epy - 9.5), (epx + 80.0, epy - 9.5)],
        layer="REBAR_MAIN",
    )
    # Horizontal closed pedestal tie bars (C7) + 2-layer green 8 DIA bearing mesh (C8) as unified LWPOLYLINEs (M-13!)
    cad_pl(msp, [(epx + 3.5, epy + 6.5), (epx + 72.5, epy + 6.5)], layer="REBAR_STIRRUP")
    cad_pl(msp, [(epx + 6.0, epy + 14.5), (epx + 70.0, epy + 14.5)], layer="REBAR_MESH")
    cad_pl(msp, [(epx + 6.0, epy + 11.5), (epx + 70.0, epy + 11.5)], layer="REBAR_MESH")
    for xm_d in range(7):
        xd_m = epx + 8.0 + xm_d * 10.0
        cad_dot(msp, xd_m, epy + 14.5, r=0.45, layer="REBAR_MESH")
        cad_dot(msp, xd_m, epy + 11.5, r=0.45, layer="REBAR_MESH")
    cad_callout_bubble(msp, "C5", epx + 18.0, epy + 31.0, epx + 18.0, epy + 17.0, r=2.6)
    cad_callout_bubble(msp, "C8", epx + 54.0, epy + 31.0, epx + 54.0, epy + 14.5, r=2.6)
    cad_callout_bubble(msp, "C7", epx + 98.0, epy + 6.5, epx + 72.5, epy + 6.5, r=2.6)
    cad_text(msp, "HEIGHT OF PEDESTAL (H) = VARIES", epx + 38.0, epy - 20.5, h=1.25, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_dim_h(msp, epx, epx + 76.0, epy - 29.0, epy, f"A = {int(spec['ped_L_LL'])}")
    cad_title_underlined(msp, "SECTION E-E (PEDESTAL & 2-LAYER 8 DIA MESH)", "(SCALE 1:20)", epx + 38.0, epy - 40.5, h=1.7)

    # --- VIEW 5 (BOTTOM-MID): DETAILS OF MESH — TRUE CONTINUOUS SERPENTINE S-BEND (8 DIA @ 75 C/C — 14 ASTRA PIER3!) ---
    mx0, my0 = 352.0, 92.0
    mw_m, mh_m = 68.0, 44.0
    # Orthogonal 2-layer Continuous Serpentine S-Bend Hairpin Mesh using exact BULGE_180_CCW (1.0) U-turns!
    n_h_loops = 7
    n_v_loops = 10
    dy_m = mh_m / float(n_h_loops - 1)
    dx_m = mw_m / float(n_v_loops - 1)
    pts_mh = []
    for i in range(n_h_loops):
        yy = my0 + i * dy_m
        if i % 2 == 0:
            pts_mh.append((mx0, yy, 0.0))
            pts_mh.append((mx0 + mw_m, yy, 1.0 if i < n_h_loops - 1 else 0.0))
        else:
            pts_mh.append((mx0 + mw_m, yy, 0.0))
            pts_mh.append((mx0, yy, -1.0 if i < n_h_loops - 1 else 0.0))
    msp.add_lwpolyline(pts_mh, format="xyb", dxfattribs={"layer": "REBAR_MESH"})
    pts_mv = []
    for j in range(n_v_loops):
        xx = mx0 + j * dx_m
        if j % 2 == 0:
            pts_mv.append((xx, my0, 0.0))
            pts_mv.append((xx, my0 + mh_m, -1.0 if j < n_v_loops - 1 else 0.0))
        else:
            pts_mv.append((xx, my0 + mh_m, 0.0))
            pts_mv.append((xx, my0, 1.0 if j < n_v_loops - 1 else 0.0))
    msp.add_lwpolyline(pts_mv, format="xyb", dxfattribs={"layer": "REBAR_MESH"})
    cad_line(msp, mx0 - 5.0, my0 + mh_m * 0.5, mx0 + mw_m + 5.0, my0 + mh_m * 0.5, layer="CENTERLINE")
    cad_line(msp, mx0 + mw_m * 0.5, my0 - 5.0, mx0 + mw_m * 0.5, my0 + mh_m + 5.0, layer="CENTERLINE")
    cad_dim_h(msp, mx0, mx0 + mw_m, my0 + mh_m + 12.5, my0 + mh_m + 4.0, f"{int(spec['ped_L_LL'])-100} (75 TYP.)", h=1.55, style="AIC_DIM_SM")
    cad_dim_v(msp, my0, my0 + mh_m, mx0 - 11.5, mx0 - 4.0, f"{int(spec['ped_W_TT'])-100}", h=1.55, left=True, style="AIC_DIM_SM")
    cad_callout_bubble(msp, "C8", mx0 + mw_m + 14.0, my0 + mh_m * 0.72, mx0 + mw_m, my0 + mh_m * 0.72, r=2.5)
    cad_title_underlined(msp, "DETAILS OF MESH (SERPENTINE S-BEND)", "(2 LAYERS 8 DIA @ 75 C/C · 37.5 END · 1:20)", mx0 + mw_m * 0.5, my0 - 14.5, h=1.55)

    # --- VIEW 6 (BOTTOM-LEFT): STAGGERED CROSS-LINKS ARRANGEMENT (LVL. G & LVL. H — 13 ASTRA PIER2!) ---
    lx0, ly0 = 76.0, 96.0
    for idx_lv, (bx_l, lbl_lv) in enumerate(((lx0, "SECTION AT LVL. G"), (lx0 + 102.0, "SECTION AT LVL. H"))):
        cad_rect(msp, bx_l, ly0 + 10.0, 74.0, 26.0, layer="CONC_OUTLINE")
        for kv in range(6):
            xv = bx_l + 7.0 + kv * 12.0
            cad_dot(msp, xv, ly0 + 13.8, r=0.75, layer="REBAR_MAIN")
            cad_dot(msp, xv, ly0 + 32.2, r=0.75, layer="REBAR_MAIN")
            if (kv + idx_lv) % 2 == 0:
                cad_pl(
                    msp,
                    [(xv - 2.2, ly0 + 29.8), (xv - 2.2, ly0 + 33.6), (xv, ly0 + 33.6), (xv, ly0 + 12.4), (xv + 2.2, ly0 + 12.4), (xv + 2.2, ly0 + 16.2)],
                    layer="REBAR_STIRRUP",
                    fillet_r=0.60,
                )
        cad_text(msp, lbl_lv, bx_l + 37.0, ly0 + 4.0, h=1.35, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_callout_bubble(msp, "P4", lx0 + 188.0, ly0 + 23.0, lx0 + 169.0, ly0 + 23.0, r=2.5)
    cad_title_underlined(msp, "STAGGERED CROSS-LINKS ARRANGEMENT (LVL. G / LVL. H)", "(10 DIA ALTERNATE STAGGERED @ 236x400 · 1:25)", lx0 + 88.0, ly0 - 11.0, h=1.55)

    # --- RIGHT SIDE: UNIQUE-MARK WALL PIER SCHEDULE (P1..P4) + FLARED PIER CAP SCHEDULE (C1..C8) ---
    w_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["pier_bars"].items()]
    y_after = _draw_schedule_table(msp, 558.0, 574.0, [18.0, 16.0, 78.0, 148.0], "WALL-TYPE PIER SHAFT SCHEDULE (P1..P4)", w_rows, row_h=24.0)
    c_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["cap_bars"].items()]
    _draw_schedule_table(msp, 558.0, y_after - 14.0, [18.0, 16.0, 78.0, 148.0], "FLARED PIER CAP & PEDESTAL SCHEDULE (C1..C8)", c_rows, row_h=24.5)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_single_pile_pier_sheet(spec: dict[str, Any], sheet_id: str, out_path: Path) -> dict[str, Any]:
    if sheet_id == "02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar":
        return generate_sheet_02_wall_pier_and_cap(spec, out_path)
    return generate_sheet_01_pier_pile_cap(spec, out_path)


def build_complete_pile_pier_pack(
    out_dir: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    render_previews: bool = False,
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = build_pile_pier_spec(app_P=app_P, app_res=app_res, overrides=overrides)
    reg = build_pile_pier_bar_registry(spec)
    cage = build_pile_pier_3d_rebar_cage(spec)
    reg_p = out_dir / "00_Pile_Pier_Master_Bar_Registry.json"
    reg_p.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    from app.components.psc_l_girder_parametric import render_dxf_white_png_and_pdf
    sheets_out = []
    for sdef in PILE_PIER_NAMED_SHEETS:
        sid = sdef["sheet_id"]
        dxf_p = out_dir / f"{sid}.dxf"
        st = generate_single_pile_pier_sheet(spec, sid, dxf_p)
        row = {**sdef, **st}
        if render_previews:
            png_p = out_dir / f"{sid}.png"
            pdf_p = out_dir / f"{sid}.pdf"
            render_dxf_white_png_and_pdf(dxf_p, png_p, pdf_p)
            row["png"] = str(png_p)
            row["pdf"] = str(pdf_p)
        sheets_out.append(row)
    return {
        "ok": all(s["dxf_audit_errors"] == 0 and s["text_oob"] == 0 for s in sheets_out) and cage["protrusions"] == 0,
        "component_id": "pile_pier",
        "master_bar_registry": str(reg_p),
        "deck_w_mm": spec["deck_w"],
        "n_piles": spec["n_piles"],
        "W_pier_mm": spec["W_pier_tot"],
        "W_piercap_mm": spec["W_piercap_LL"],
        "total_marks": reg["total_marks"],
        "total_steel_kg_per_pier": reg["total_steel_kg_per_pier"],
        "3d_cage_marks": cage["total_marks"],
        "3d_protrusions": cage["protrusions"],
        "sheets": sheets_out,
    }
