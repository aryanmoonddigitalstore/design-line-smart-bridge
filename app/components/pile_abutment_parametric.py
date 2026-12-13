"""Shared Pile + Pile Cap + Wall-Type Abutment + Solid Return Wall + Dirt Wall Parametric 2D + 3D Engine (K-217).

SHARED ACROSS BOTH RCC T-GIRDER (`tbeam`) AND PSC I-GIRDER (`psci`) SUBSTRUCTURE (`AB-02 + PF-01`)!
Built from 100% Vector DXF + Zoomed 4-Part Vision Research of:
  - 08/09 ASTRA_IRC_STR. DET. OF PILE, CAP & ABUTMENT3/4.dxf (Pile Cap PG1/PG3 + 1.2m Bored Piles: Bars 1..8)
  - 10 ASTRA_IRC_STR. DET. OF PILE, CAP & ABUTMENT5.dxf (Wall Abutment + Solid Return Wall + Junctions + Staggered Links)
  - 11 ASTRA_IRC_STR. DET. OF PILE, CAP & ABUTMENT6.dxf (Dirt Wall + Flared Abutment Cap + Approach Corbel Detail Y + Pedestal: Bars 1..30)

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
    """Consultant BBS Schedule Table with 100% view-synced IS:2502 vector bar-shape glyphs."""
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
        elif shp == "corbel_trap":
            # Closed cyan trapezoidal approach corbel stirrup matching Detail 'Y' 1:1
            hw_c = min(14.0, sw * 0.30)
            cad_pl(
                msp,
                [(xm - hw_c, sy1), (xm + hw_c, sy1), (xm + hw_c, sy0), (xm - hw_c * 0.15, sy0 + sh * 0.12), (xm - hw_c, sy0 + sh * 0.52)],
                layer="REBAR_STIRRUP",
                close=True,
                fillet_r=0.45,
            )
        elif shp == "haunch_diag":
            # Cyan 45-degree diagonal haunch bar matching Junction Details (29)/(30) 1:1
            dx_h = min(18.0, sw * 0.34)
            cad_pl(
                msp,
                [(xm - dx_h, sy0), (xm - dx_h * 0.30, sy0), (xm + dx_h * 0.35, sy1), (xm + dx_h, sy1)],
                layer="REBAR_STIRRUP",
                fillet_r=0.55,
            )
        elif shp == "mesh_grid":
            # Crisp GREEN orthogonal bearing mesh grid matching Pedestal Bearing Mesh (21)
            mw = min(24.0, sw * 0.44)
            mh = sh * 0.88
            my0 = ym - mh * 0.5
            for gi in range(4):
                yy_m = my0 + gi * mh / 3.0
                cad_line(msp, xm - mw * 0.5, yy_m, xm + mw * 0.5, yy_m, layer="REBAR_MESH")
            for gj in range(5):
                xx_m = xm - mw * 0.5 + gj * mw / 4.0
                cad_line(msp, xx_m, my0, xx_m, my0 + mh, layer="REBAR_MESH")
        elif shp == "circle_ring":
            cad_circle(msp, xm, ym, r=min(sh * 0.46, 5.5), layer="REBAR_STIRRUP")
        elif shp == "hairpin_180":
            cad_pl(msp, [(sx0 + 18.0, sy0 + 1.4), (sx0 + 8.0, sy0 + 1.4), (sx0 + 8.0, sy1 - 1.4), (sx0 + sw - 8.0, sy1 - 1.4), (sx0 + sw - 8.0, sy0 + 1.4), (sx0 + sw - 18.0, sy0 + 1.4)], layer="REBAR_STIRRUP", fillet_r=0.75)
        elif shp == "u_side_400":
            cad_pl(msp, [(xm + 6.0, sy1), (xm - 6.0, sy1), (xm - 6.0, sy0), (xm + 6.0, sy0)], layer="REBAR_STIRRUP", fillet_r=0.55)
        elif shp == "cranked":
            cad_pl(msp, [(sx0 + 8.0, sy1), (sx0 + 8.0, sy0), (sx0 + sw * 0.52, sy0), (sx0 + sw * 0.72, sy1), (sx0 + sw - 8.0, sy1)], layer="REBAR_MAIN", fillet_r=0.55)
        else:
            cad_pl(msp, [(sx0 + 10.0, ym), (sx0 + sw - 10.0, ym)], layer="REBAR_MAIN", fillet_r=0.0)
        y -= row_h
    return y


PILE_ABUTMENT_NAMED_SHEETS: list[dict[str, Any]] = [
    {
        "sheet_id": "01_Abutment_Pile_and_PileCap_Rebar",
        "sheet_role": "pile_and_pilecap_rebar",
        "sheet_title": "Abutment Bored Piles & Pile Cap — Concrete, Rebar Plan, Sections A-C & Schedule",
        "show_rebar": True,
        "scale_hint": "1:75 / 1:50",
        "scale": "1:75 / 1:50",
        "ref_dxf": "08/09 ASTRA Pile Cap PG1/PG3",
    },
    {
        "sheet_id": "02_Wall_Abutment_ReturnWall_DirtWall_Rebar",
        "sheet_role": "wall_abutment_return_dirt",
        "sheet_title": "Wall-Type Abutment, Solid Return Wall, Dirt Wall, Flared Cap & Corbel — Rebar & 30-Bar Schedule",
        "show_rebar": True,
        "scale_hint": "1:75 / 1:40 / 1:25",
        "scale": "1:75 / 1:40 / 1:25",
        "ref_dxf": "10/11 ASTRA Wall Abutment, Return Wall & Dirt Wall",
    },
]


def build_pile_abutment_spec(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 100% parametric Pile + Pile Cap + Wall Abutment + Solid Return Wall + Dirt Wall spec."""
    P = app_P if isinstance(app_P, dict) else {}
    ov = overrides if isinstance(overrides, dict) else {}

    from app.component_shape_settings import resolve_bridge_3d_to_2d_state
    s_cfg_in = ov.get("component_shapes") if isinstance(ov.get("component_shapes"), dict) else None
    resolved_pab = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=app_res, component_shapes=s_cfg_in,
        default_pier="wall", default_found="pile",
    )
    abut_type_k = str(ov.get("abut_type") or resolved_pab["abut_type"] or "wall").lower()
    abut_cap_prof_k = str(ov.get("abut_cap_profile") or resolved_pab["abut_cap_profile"] or "curved").lower()
    wing_wall_type_k = str(ov.get("wing_wall_type") or resolved_pab["wing_wall_type"] or "return_parallel").lower()

    deck_w = float(ov.get("deck_w") or ov.get("abL") or P.get("deckW") or P.get("W") or P.get("w") or 11850.0)
    if deck_w < 100.0:
        deck_w *= 1000.0
    deck_w = round(max(6500.0, min(20000.0, deck_w)))

    # Live Abutment Pile Dimensions (K-236: canonical resolver honoring foundAbut pile10/pile15/pile20, afN/afLen/afD, res.ab.f & geometry_3d!)
    from app.component_shape_settings import parse_pile_dia_from_found_key, resolve_live_foundation_dims
    geo3d_ab = ov.get("geometry_3d") if isinstance(ov.get("geometry_3d"), dict) else None
    ab_res_p = app_res.get("ab") if isinstance(app_res, dict) and isinstance(app_res.get("ab"), dict) else {}
    ab_f_res = ab_res_p.get("f") if isinstance(ab_res_p.get("f"), dict) else {}
    _af_live = resolve_live_foundation_dims(app_P=P, app_res=app_res, geometry_3d=geo3d_ab, is_abut=True)
    _af_key_d = parse_pile_dia_from_found_key(P.get("foundAbut") or P.get("found"))
    _raw_adp = (
        ov.get("D_pile") or ov.get("pileDia")
        or P.get("afD") or P.get("pileDia") or P.get("pDia")
        or _af_key_d
        or (_af_live["pile_dia_mm"] if (app_res or geo3d_ab or P.get("foundAbut")) else None)
        or 1200.0
    )
    D_pile = float(_raw_adp)
    if D_pile < 20.0:
        D_pile *= 1000.0
    D_pile = round(max(600.0, min(2200.0, D_pile)))

    S_pile = round(float(ov.get("S_pile") or (3.0 * D_pile)))
    e_pile = round(float(ov.get("e_pile") or max(650.0, round(0.625 * D_pile / 50.0) * 50.0)))
    _has_ab_grid = bool(
        ov.get("N_px") or ov.get("N_py")
        or P.get("afN") or P.get("afNl") or P.get("afNt") or P.get("pileRowsAbut")
        or ab_f_res.get("nx") or ab_f_res.get("ny")
        or (geo3d_ab and (geo3d_ab.get("abutments") or []))
    )
    N_px = max(1, min(6, int(ov.get("N_px") or P.get("pileRowsAbut") or P.get("afNl") or (_af_live["n_long"] if _has_ab_grid else 3))))
    N_py = max(1, min(8, int(ov.get("N_py") or P.get("afNt") or (_af_live["n_trans"] if _has_ab_grid else max(3, int(math.ceil((deck_w - 2.0 * e_pile) / S_pile)) + 1)))))
    L_pcap_LL = round(max(2.0 * e_pile, (N_px - 1) * S_pile + 2.0 * e_pile))
    W_pcap_TT = round(max(2.0 * e_pile, (N_py - 1) * S_pile + 2.0 * e_pile))
    D_pcap = round(float(ov.get("D_pcap") or ov.get("pcD") or (_af_live["cap_h_mm"] if (P.get("afT") or ab_f_res.get("tc") or ab_f_res.get("tf") or geo3d_ab) else 0.0) or max(1400.0, round(1.5 * D_pile / 50.0) * 50.0)))
    L_pile = float(
        ov.get("L_pile") or ov.get("pileLen")
        or P.get("afLen") or P.get("pileLen")
        or (_af_live["pile_len_mm"] if (ab_f_res.get("Le") or geo3d_ab) else 0.0)
        or 20000.0
    )
    if L_pile < 100.0:
        L_pile *= 1000.0
    L_pile = round(L_pile)
    pcc_t = 100.0

    # Wall-type Abutment + Flared Cap + Dirt Wall + Solid Return Wall
    T_stem = float(ov.get("T_stem") or ov.get("abT") or P.get("abT") or P.get("abutT") or 1200.0)
    if T_stem < 20.0:
        T_stem *= 1000.0
    T_stem = round(T_stem)
    H_stem = float(ov.get("H_stem") or ov.get("abH") or P.get("abH") or P.get("abutH") or P.get("H") or 5200.0)
    if H_stem < 50.0:
        H_stem *= 1000.0
    H_stem = round(H_stem)
    W_abut = round(min(W_pcap_TT - 450.0, deck_w))
    cap_flare = round(float(ov.get("cap_flare") or 225.0))
    W_cap = round(T_stem + 2.0 * cap_flare)
    H_cap_vert = 300.0
    H_cap_bevel = 300.0
    H_cap = H_cap_vert + H_cap_bevel
    T_dirt = round(float(ov.get("T_dirt") or 300.0))
    H_dirt = round(float(ov.get("H_dirt") or 2150.0))
    corbel_proj = 200.0
    corbel_h = 300.0
    T_ret = round(float(ov.get("T_ret") or 500.0))
    L_ret = round(float(ov.get("L_ret") or max(3500.0, (L_pcap_LL - T_stem) * 0.5)))

    fck = int(round(float(ov.get("fck_sub") or P.get("fckS") or 35)))
    grade_steel = str(ov.get("grade_steel") or P.get("rebarGrade") or "Fe 500D")
    cov_pile = 50.0
    cov_pcap = 75.0
    cov_wall = 50.0

    # Pile & Pile Cap 8-Mark Schedule (08 ASTRA PG1)
    n_piles = N_px * N_py
    n_pile_vert = max(16, int(round(float(ov.get("n_pile_vert") or 20))))
    d_pile_vert = int(round(float(ov.get("d_pile_vert") or 25)))
    pcap_bars: dict[str, dict[str, Any]] = {
        "1": {"dia": 25, "spacing": 100, "count": int(W_pcap_TT // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(L_pcap_LL + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pile Cap Bottom L-L Main Bars"},
        "2": {"dia": 16, "spacing": 100, "count": int(L_pcap_LL // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(W_pcap_TT + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pile Cap Bottom T-T Distribution Bars"},
        "3": {"dia": 16, "spacing": 100, "count": int(W_pcap_TT // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(L_pcap_LL + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pile Cap Top L-L Mat Bars"},
        "4": {"dia": 16, "spacing": 100, "count": int(L_pcap_LL // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(W_pcap_TT + 2 * (D_pcap - 2 * cov_pcap)), "desc": "Pile Cap Top T-T Mat Bars"},
        "5": {"dia": 16, "count": 9, "spec": "9 NOS. ALL AROUND", "shape": "stirrup_2l", "cut_len": round(2 * (L_pcap_LL + W_pcap_TT) + 800), "desc": "Pile Cap Side-Face Horizontal Perimeter Ties"},
        "6": {"dia": d_pile_vert, "count": n_pile_vert * n_piles, "spec": f"{n_pile_vert} NOS./PILE", "shape": "l_up", "cut_len": round(L_pile + 1200), "desc": "Bored Pile Main Longitudinal Bars (+1000mm into Cap)"},
        "7": {"dia": 12, "spacing": 100, "count": 60 * n_piles, "spec": "100 c/c (TOP/BOT 3m)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2 * cov_pile) + 500), "desc": "Pile Confining Circular Links (Top & Bottom 3000mm)"},
        "8": {"dia": 10, "spacing": 150, "count": max(20, int((L_pile - 6000) // 150)) * n_piles, "spec": "150 c/c (MID SHAFT)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2 * cov_pile) + 450), "desc": "Pile Mid-Shaft Circular Helical Links"},
    }

    # Wall Abutment + Return Wall + Dirt Wall + Flared Cap + Corbel 30-Mark Schedule (10/11 ASTRA)
    n_v_main = max(40, int(W_abut // 140))
    n_v_curt = int(round(n_v_main * 0.75))
    wall_bars: dict[str, dict[str, Any]] = {
        "1": {"dia": 25, "count": n_v_main, "spec": f"{n_v_main} NOS.", "shape": "l_up", "cut_len": round(H_stem + D_pcap + 600), "desc": "Abutment Earth-Face Main Vertical Bars"},
        "1a": {"dia": 25, "count": n_v_curt, "spec": f"{n_v_curt} NOS.", "shape": "l_up", "cut_len": round(H_stem * 0.65 + D_pcap + 500), "desc": "Abutment Earth-Face Curtailed Vertical Bars"},
        "2": {"dia": 16, "count": n_v_main, "spec": f"{n_v_main} NOS.", "shape": "l_up", "cut_len": round(H_stem + D_pcap + 500), "desc": "Abutment Outer-Face Vertical Bars"},
        "2a": {"dia": 16, "count": n_v_curt, "spec": f"{n_v_curt} NOS.", "shape": "l_up", "cut_len": round(H_stem * 0.65 + D_pcap + 400), "desc": "Abutment Outer-Face Curtailed Vertical Bars"},
        "3": {"dia": 16, "spacing": 120, "count": int(H_stem // 120) + 1, "spec": "120 c/c", "shape": "u_side_400", "cut_len": round(W_abut + 600), "desc": "Abutment Earth-Face Horizontal Distribution"},
        "4": {"dia": 16, "spacing": 120, "count": int(H_stem // 120) + 1, "spec": "120 c/c", "shape": "u_side_400", "cut_len": round(W_abut + 600), "desc": "Abutment Outer-Face Horizontal Distribution"},
        "5": {"dia": 10, "spacing": 280, "count": int((W_abut / 280) * (H_stem / 560)), "spec": "280x560 STAGGERED", "shape": "hairpin_180", "cut_len": round(T_stem + 160), "desc": "Staggered Cross-Links Through Stem (Lvls G & H)"},
        "6": {"dia": 20, "count": 10, "spec": "10 NOS.", "shape": "u_side_400", "cut_len": round(H_stem + D_pcap), "desc": "Abutment End-Face Vertical Edge Bars"},
        "7": {"dia": 16, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c", "shape": "u_side_400", "cut_len": round(H_dirt + H_cap + 600), "desc": "Dirt Wall Earth-Face Vertical Bars"},
        "8": {"dia": 10, "spacing": 150, "count": int(H_dirt // 150) + 1, "spec": "150 c/c", "shape": "u_down", "cut_len": round(W_abut + 400), "desc": "Dirt Wall Earth-Face Horizontal Bars"},
        "9": {"dia": 12, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c", "shape": "u_side_400", "cut_len": round(H_dirt + H_cap + 500), "desc": "Dirt Wall Outer-Face Vertical Bars"},
        "10": {"dia": 10, "spacing": 150, "count": int(H_dirt // 150) + 1, "spec": "150 c/c", "shape": "u_down", "cut_len": round(W_abut + 400), "desc": "Dirt Wall Outer-Face Horizontal Bars"},
        "11": {"dia": 12, "count": 3, "spec": "3 NOS.", "shape": "straight", "cut_len": round(W_abut), "desc": "Dirt Wall Top Edge Bars (Row 1)"},
        "12": {"dia": 12, "count": 3, "spec": "3 NOS.", "shape": "straight", "cut_len": round(W_abut), "desc": "Dirt Wall Top Edge Bars (Row 2)"},
        "13": {"dia": 12, "count": 12, "spec": "12 NOS.", "shape": "u_down", "cut_len": round(W_abut + 500), "desc": "Flared Abutment Cap Top Longitudinal Bars"},
        "14": {"dia": 12, "count": 13, "spec": "13 NOS.", "shape": "u_up", "cut_len": round(W_abut + 500), "desc": "Flared Abutment Cap Bottom Longitudinal Bars"},
        "15": {"dia": 12, "count": 4, "spec": "2 NOS./TAPER FACE", "shape": "straight", "cut_len": round(W_abut), "desc": "Abutment Cap Tapered Side-Face Bars"},
        "16": {"dia": 12, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c (6-LEG)", "shape": "trap_6leg", "cut_len": round(2 * W_cap + 6 * H_cap), "desc": "Flared Abutment Cap 6-Legged Trapezoidal Closed Stirrups"},
        "17": {"dia": 12, "spacing": 100, "count": int(W_abut // 100) + 1, "spec": "100 c/c", "shape": "corbel_trap", "cut_len": 1150, "desc": "Approach Slab Corbel Closed Trapezoidal Stirrups (Detail Y)"},
        "18": {"dia": 12, "count": 2, "spec": "2 NOS.", "shape": "straight", "cut_len": round(W_abut), "desc": "Approach Slab Corbel Corner Main Bars (Detail Y)"},
        "19": {"dia": 10, "spacing": 300, "count": int(W_abut // 300) + 1, "spec": "300 c/c", "shape": "stirrup_2l", "cut_len": 800, "desc": "Corbel Horizontal Closed Tie Bars (Detail Y)"},
        "20": {"dia": 12, "spacing": 75, "count": 32, "spec": "75 c/c", "shape": "u_down", "cut_len": 1250, "desc": "Pedestal Inverted-U Bars Both Ways"},
        "21": {"dia": 8, "spacing": 75, "count": 8, "spec": "75 c/c MESH", "shape": "mesh_grid", "cut_len": 5600, "desc": "Pedestal 8 DIA @ 75 c/c Bearing Mesh (2 Layers)"},
        "21a": {"dia": 10, "spacing": 125, "count": 16, "spec": "125 c/c", "shape": "stirrup_2l", "cut_len": 2600, "desc": "Pedestal Horizontal Closed Ties"},
        "24": {"dia": 12, "spacing": 100, "count": 2 * (int(L_ret // 100) + 1), "spec": "100 c/c", "shape": "u_side_400", "cut_len": round(H_stem + H_dirt + 400), "desc": "Solid Return Wall Earth-Face Vertical Bars"},
        "25": {"dia": 12, "spacing": 100, "count": 2 * (int(L_ret // 100) + 1), "spec": "100 c/c", "shape": "u_side_400", "cut_len": round(H_stem + H_dirt + 400), "desc": "Solid Return Wall Outer-Face Vertical Bars"},
        "26": {"dia": 16, "spacing": 150, "count": 2 * (int((H_stem + H_dirt) // 150) + 1), "spec": "150 c/c", "shape": "u_down", "cut_len": round(L_ret + 1200), "desc": "Solid Return Wall Earth-Face Horizontal Bars"},
        "27": {"dia": 16, "spacing": 150, "count": 2 * (int((H_stem + H_dirt) // 150) + 1), "spec": "150 c/c", "shape": "u_down", "cut_len": round(L_ret + 1200), "desc": "Solid Return Wall Outer-Face Horizontal Bars"},
        "29": {"dia": 12, "spacing": 150, "count": 2 * (int(H_stem // 150) + 1), "spec": "150 c/c", "shape": "haunch_diag", "cut_len": 1650, "desc": "Diagonal Haunch Bars at Abutment-Return Junction (300x300)"},
        "30": {"dia": 12, "spacing": 150, "count": 2 * (int(H_dirt // 150) + 1), "spec": "150 c/c", "shape": "haunch_diag", "cut_len": 1650, "desc": "Diagonal Haunch Bars at Return-Dirt Wall Junction (300x300)"},
    }

    return {
        "component_id": "pile_abutment",
        "shape_code": "AB-02+PF-01",
        "abut_type": abut_type_k,
        "abut_cap_profile": abut_cap_prof_k,
        "wing_wall_type": wing_wall_type_k,
        "deck_w": deck_w,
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
        "pcc_t": pcc_t,
        "T_stem": T_stem,
        "H_stem": H_stem,
        "W_abut": W_abut,
        "cap_flare": cap_flare,
        "W_cap": W_cap,
        "H_cap_vert": H_cap_vert,
        "H_cap_bevel": H_cap_bevel,
        "H_cap": H_cap,
        "T_dirt": T_dirt,
        "H_dirt": H_dirt,
        "corbel_proj": corbel_proj,
        "corbel_h": corbel_h,
        "T_ret": T_ret,
        "L_ret": L_ret,
        "fck": fck,
        "grade_steel": grade_steel,
        "cov_pile": cov_pile,
        "cov_pcap": cov_pcap,
        "cov_wall": cov_wall,
        "pcap_bars": pcap_bars,
        "wall_bars": wall_bars,
    }


def build_pile_abutment_bar_registry(spec: dict[str, Any]) -> dict[str, Any]:
    rows = []
    tot_kg = 0.0
    for grp_lbl, bdict in (("PILE_AND_CAP", spec["pcap_bars"]), ("WALL_RETURN_DIRT", spec["wall_bars"])):
        pfx = "PC-" if grp_lbl == "PILE_AND_CAP" else "WA-"
        for mk, b in bdict.items():
            wt = round(int(b["count"]) * (float(b["cut_len"]) / 1000.0) * _unit_wt_kg_m(b["dia"]), 2)
            tot_kg += wt
            rows.append({
                "group": grp_lbl, "mark": f"{pfx}{mk}", "raw_mark": mk,
                "dia_mm": int(b["dia"]), "legs": 1, "spacing_mm": None, "spec": b["spec"],
                "nos": int(b["count"]), "count_per_girder": int(b["count"]), "qty_per_abutment": int(b["count"]),
                "cut_len_mm": int(b["cut_len"]), "cut_length_mm": int(b["cut_len"]),
                "total_wt_kg": wt, "total_weight_kg": wt,
                "shape_code_is2502": b["shape"], "desc": b["desc"], "structural_function": b["desc"],
            })
    return {
        "component_id": "pile_abutment",
        "shape_code": "AB-02+PF-01",
        "total_marks": len(rows),
        "total_steel_kg_per_abutment": round(tot_kg, 2),
        "total_unfactored_steel_kg_per_abutment": round(tot_kg, 2),
        "bars": rows,
        "schedule": rows,
    }


def build_pile_abutment_3d_rebar_cage(spec: dict[str, Any]) -> dict[str, Any]:
    """Generate 100% 2D-synced 3D Pile + Pile Cap + Wall Abutment + Return Wall + Dirt Wall Cage (0 protrusions!)."""
    Lx = float(spec["L_pcap_LL"])
    Wy = float(spec["W_pcap_TT"])
    Dc = float(spec["D_pcap"])
    Dp = float(spec["D_pile"])
    Sp = float(spec["S_pile"])
    ep = float(spec["e_pile"])
    Npx, Npy = int(spec["N_px"]), int(spec["N_py"])
    T_s = float(spec["T_stem"])
    H_s = float(spec["H_stem"])
    W_a = float(spec["W_abut"])
    W_c = float(spec["W_cap"])
    H_c = float(spec["H_cap"])
    T_d = float(spec["T_dirt"])
    H_d = float(spec["H_dirt"])
    T_r = float(spec["T_ret"])
    L_r = float(spec["L_ret"])
    cp = float(spec["cov_pcap"])
    cw = float(spec["cov_wall"])
    L_p_vis = min(4500.0, float(spec["L_pile"]))  # Visual pile cage length in 3D Studio

    groups: dict[str, dict[str, Any]] = {}

    def _add(mk: str, pts: list[tuple[float, float, float]], dia: int, color: str, layer: str = "REBAR_MAIN"):
        if mk not in groups:
            groups[mk] = {"mark": mk, "layer": layer, "dia_mm": dia, "color": color, "polylines_raw_mm": []}
        groups[mk]["polylines_raw_mm"].append([(round(p[0], 1), round(p[1], 1), round(p[2], 1)) for p in pts])

    # Coordinate convention: X = L-L (-Lx/2..+Lx/2), Y = T-T (-Wy/2..+Wy/2), Z = 0 at Pile Cap Bottom
    # 1. Pile Cap Bottom & Top Mats (1, 2, 3, 4) + Side Perimeter Ties (5)
    x0, x1 = -Lx * 0.5 + cp, Lx * 0.5 - cp
    y0, y1 = -Wy * 0.5 + cp, Wy * 0.5 - cp
    zb, zt = cp + 20.0, Dc - cp - 20.0
    for i in range(max(6, int(Wy // 450))):
        yy = y0 + i * (y1 - y0) / max(1, max(6, int(Wy // 450)) - 1)
        _add("P1", [(x0, yy, zt - 80.0), (x0, yy, zb), (x1, yy, zb), (x1, yy, zt - 80.0)], 25, "#dc2626")
        _add("P3", [(x0, yy, zb + 80.0), (x0, yy, zt), (x1, yy, zt), (x1, yy, zb + 80.0)], 16, "#2563eb")
    for i in range(max(6, int(Lx // 450))):
        xx = x0 + i * (x1 - x0) / max(1, max(6, int(Lx // 450)) - 1)
        _add("P2", [(xx, y0, zt - 100.0), (xx, y0, zb + 24.0), (xx, y1, zb + 24.0), (xx, y1, zt - 100.0)], 16, "#ea580c")
        _add("P4", [(xx, y0, zb + 100.0), (xx, y0, zt - 24.0), (xx, y1, zt - 24.0), (xx, y1, zb + 100.0)], 16, "#3b82f6")
    for k in range(5):
        zp = zb + 180.0 + k * (zt - zb - 360.0) / 4.0
        _add("P5", [(x0, y0, zp), (x1, y0, zp), (x1, y1, zp), (x0, y1, zp), (x0, y0, zp)], 16, "#0284c7", "REBAR_STIRRUP")

    # 2. Bored Pile Main Bars (P6) + Circular Spirals (P7/P8)
    r_cage = Dp * 0.5 - float(spec["cov_pile"]) - 15.0
    for ix in range(Npx):
        px = -Lx * 0.5 + ep + ix * Sp
        for iy in range(Npy):
            py = -Wy * 0.5 + ep + iy * Sp
            for bi in range(12):
                ang = bi * (2.0 * math.pi / 12.0)
                bx = px + r_cage * math.cos(ang)
                by = py + r_cage * math.sin(ang)
                bx_in = px + (r_cage - 200.0) * math.cos(ang)
                by_in = py + (r_cage - 200.0) * math.sin(ang)
                _add("P6", [(bx, by, -L_p_vis), (bx, by, 1000.0), (bx_in, by_in, 1000.0)], 25, "#b91c1c")
            for zp in (-250.0, -750.0, -1600.0, -2800.0, -3900.0):
                ring = [(px + r_cage * math.cos(k * math.pi / 8.0), py + r_cage * math.sin(k * math.pi / 8.0), zp) for k in range(17)]
                _add("P7" if zp > -1100.0 else "P8", ring, 12 if zp > -1100.0 else 10, "#059669", "REBAR_STIRRUP")

    # 3. Wall-Type Abutment Stem Verticals (1/2) & Horizontals (3/4) + Staggered Links (5)
    xs_e, xs_o = -T_s * 0.5 + cw, T_s * 0.5 - cw
    ya0, ya1 = -W_a * 0.5 + cw, W_a * 0.5 - cw
    z_top_stem = Dc + H_s
    for i in range(max(10, int(W_a // 400))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(10, int(W_a // 400)) - 1)
        _add("1", [(xs_e - 300.0, yy, zb + 60.0), (xs_e, yy, zb + 60.0), (xs_e, yy, z_top_stem + H_c - cw)], 25, "#dc2626")
        _add("2", [(xs_o + 300.0, yy, zb + 60.0), (xs_o, yy, zb + 60.0), (xs_o, yy, z_top_stem + H_c - cw)], 16, "#ea580c")
    for k in range(max(8, int(H_s // 400))):
        zz = Dc + 150.0 + k * (H_s - 300.0) / max(1, max(8, int(H_s // 400)) - 1)
        _add("3", [(xs_e, ya0, zz), (xs_e, ya1, zz)], 16, "#0284c7", "REBAR_STIRRUP")
        _add("4", [(xs_o, ya0, zz), (xs_o, ya1, zz)], 16, "#0ea5e9", "REBAR_STIRRUP")

    # 4. Flared Abutment Cap (13, 14, 16) + Dirt Wall (7..10) + Solid Return Walls (24..27) + Diagonal Junction Bars (29, 30)
    xc0, xc1 = -W_c * 0.5 + cw, W_c * 0.5 - cw
    zc0, zc1 = z_top_stem + cw, z_top_stem + H_c - cw
    for i in range(max(8, int(W_a // 500))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(8, int(W_a // 500)) - 1)
        _add("16", [(xs_e, yy, zc0), (xs_o, yy, zc0), (xc1, yy, zc0 + 240.0), (xc1, yy, zc1), (xc0, yy, zc1), (xc0, yy, zc0 + 240.0), (xs_e, yy, zc0)], 12, "#9333ea", "REBAR_STIRRUP")
    # Dirt Wall rising from earth edge of cap
    xd0, xd1 = xc0, xc0 + T_d - 2 * cw
    zd_top = z_top_stem + H_c + H_d - cw
    for i in range(max(8, int(W_a // 500))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(8, int(W_a // 500)) - 1)
        _add("7", [(xd0, yy, zc0), (xd0, yy, zd_top)], 16, "#16a34a")
        _add("9", [(xd1, yy, zc0), (xd1, yy, zd_top)], 12, "#22c55e")
    # Solid Return Walls on BOTH ends (extending into earth side -X) + Diagonal Haunch Bars 29/30!
    xr_end = max(-Lx * 0.5 + cp, -T_s * 0.5 - L_r + cw)
    for sgn in (-1.0, 1.0):
        yr_out = sgn * (W_a * 0.5 - cw)
        yr_in = sgn * (W_a * 0.5 - T_r + cw)
        for k in range(6):
            xr = -T_s * 0.5 - k * (abs(xr_end + T_s * 0.5)) / 5.0
            _add("24", [(xr, yr_in, Dc + 60.0), (xr, yr_in, zd_top)], 12, "#d97706")
            _add("25", [(xr, yr_out, Dc + 60.0), (xr, yr_out, zd_top)], 12, "#f59e0b")
        for k in range(6):
            zz = Dc + 250.0 + k * (H_s + H_c + H_d - 450.0) / 5.0
            _add("26", [(xr_end, yr_in, zz), (xs_o, yr_in, zz)], 16, "#7c3aed", "REBAR_STIRRUP")
            _add("29", [(xs_e - 450.0, yr_in, zz), (xs_e, yr_in - sgn * 450.0, zz)], 12, "#db2777", "REBAR_STIRRUP")

    # Exact 3D Concrete Containment Audit (Piles + Pile Cap + Stem + Flared Cap + Dirt Wall + Return Walls + 450 Haunch!)
    protrusions = 0
    for mk, g in groups.items():
        for poly in g["polylines_raw_mm"]:
            for (x, y, z) in poly:
                if z < -L_p_vis - 1.0 or z > z_top_stem + H_c + H_d + 1.0:
                    protrusions += 1
                elif z < -1.0:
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
                elif z <= Dc + 1.0:
                    if abs(x) > Lx * 0.5 + 1.0 or abs(y) > Wy * 0.5 + 1.0:
                        protrusions += 1
                else:
                    in_stem = abs(x) <= T_s * 0.5 + 1.0 and abs(y) <= W_a * 0.5 + 1.0 and z <= z_top_stem + H_c + 1.0
                    in_cap = abs(x) <= W_c * 0.5 + 1.0 and abs(y) <= W_a * 0.5 + 1.0 and z_top_stem - 1.0 <= z <= z_top_stem + H_c + 1.0
                    in_dirt = (-W_c * 0.5 - 1.0 <= x <= -W_c * 0.5 + T_d + 1.0) and abs(y) <= W_a * 0.5 + 1.0
                    in_ret = (-T_s * 0.5 - L_r - 1.0 <= x <= T_s * 0.5 + 1.0) and (W_a * 0.5 - T_r - 1.0 <= abs(y) <= W_a * 0.5 + 1.0)
                    dx_h = -T_s * 0.5 - x
                    dy_h = (W_a * 0.5 - T_r) - abs(y)
                    in_haunch = dx_h >= -1.0 and dy_h >= -1.0 and (dx_h + dy_h) <= 460.0
                    if not (in_stem or in_cap or in_dirt or in_ret or in_haunch):
                        protrusions += 1

    studio_groups = [
        {"mark": mk, "layer": g["layer"], "dia_mm": g["dia_mm"], "color": g["color"], "count": len(g["polylines_raw_mm"]), "polylines_3d_mm": g["polylines_raw_mm"]}
        for mk, g in groups.items()
    ]
    return {
        "component_id": "pile_abutment",
        "marks_present": sorted(groups.keys()),
        "total_marks": len(groups),
        "protrusions": protrusions,
        "studio_groups": studio_groups,
        "bounds_mm": {"W": Wy, "L": Lx, "H": Dc + H_s + H_c + H_d + L_p_vis},
    }


def generate_sheet_01_pile_cap(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    reg = build_pile_abutment_bar_registry(spec)
    draw_a1_border_and_titleblock(
        msp,
        title="ABUTMENT BORED PILES & PILE CAP — ELEVATIONS, REINF. PLANS & SCHEDULE",
        subtitle=f"{spec['N_px']}x{spec['N_py']}={spec['n_piles']} PILES ({int(spec['D_pile'])} DIA @ {int(spec['S_pile'])} C/C) · CAP {int(spec['L_pcap_LL'])}x{int(spec['W_pcap_TT'])}x{int(spec['D_pcap'])}mm",
        dwg_no="AIC/AB-02/SH-01",
        scale_txt="1:75 / 1:50",
        sheet_meta=f"M{spec['fck']} PILE/CAP · {spec['grade_steel']} · COVER PILE {int(spec['cov_pile'])}mm / CAP {int(spec['cov_pcap'])}mm · IS:2911",
        project_title="SHARED PILE SUBSTRUCTURE — WALL ABUTMENT",
    )

    Lx, Wy, Dc, Dp, Sp, ep = float(spec["L_pcap_LL"]), float(spec["W_pcap_TT"]), float(spec["D_pcap"]), float(spec["D_pile"]), float(spec["S_pile"]), float(spec["e_pile"])
    sc = min(132.0 / Lx, 168.0 / Wy, 32.0 / Dc)
    cov_sc = max(2.0, float(spec["cov_pcap"]) * sc)

    # --- VIEW 1 (TOP-LEFT): ELEVATION ALONG L-L AXIS ---
    ex0, ey0 = 46.0, 488.0
    ew, eh = Lx * sc, Dc * sc
    cad_rect(msp, ex0, ey0, ew, eh, layer="CONC_OUTLINE")
    cad_rect(msp, ex0 - 2.0, ey0 - 2.5, ew + 4.0, 2.5, layer="CONC_HIDDEN")  # 100mm M15 PCC
    # Wall Abutment stem stub on top
    st_w = float(spec["T_stem"]) * sc
    cad_rect(msp, ex0 + (ew - st_w) * 0.5, ey0 + eh, st_w, 26.0, layer="CONC_OUTLINE")
    # Piles along L-L
    for ix in range(int(spec["N_px"])):
        pcx = ex0 + (ep + ix * Sp) * sc
        pw = Dp * sc
        cad_rect(msp, pcx - pw * 0.5, ey0 - 48.0, pw, 48.0 + 1.5, layer="CONC_OUTLINE")
        cad_line(msp, pcx, ey0 - 52.0, pcx, ey0 + eh + 8.0, layer="CENTERLINE")
        # Pile starter rebar projecting 1000mm into cap
        cad_pl(msp, [(pcx - pw * 0.38, ey0 - 46.0), (pcx - pw * 0.38, ey0 + eh * 0.55), (pcx - pw * 0.16, ey0 + eh * 0.55)], layer="REBAR_MAIN")
        cad_pl(msp, [(pcx + pw * 0.38, ey0 - 46.0), (pcx + pw * 0.38, ey0 + eh * 0.55), (pcx + pw * 0.16, ey0 + eh * 0.55)], layer="REBAR_MAIN")
    # Cap Bottom (1), Top (3), and Side-Face Perimeter Bar Dots (5)
    cad_pl(msp, [(ex0 + 2.0, ey0 + eh - 4.0), (ex0 + 2.0, ey0 + 2.2), (ex0 + ew - 2.0, ey0 + 2.2), (ex0 + ew - 2.0, ey0 + eh - 4.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(ex0 + 3.5, ey0 + 4.0), (ex0 + 3.5, ey0 + eh - 2.2), (ex0 + ew - 3.5, ey0 + eh - 2.2), (ex0 + ew - 3.5, ey0 + 4.0)], layer="REBAR_MAIN")
    for k_sf in range(4):
        y_sf = ey0 + 4.8 + k_sf * (eh - 9.6) / 3.0
        cad_dot(msp, ex0 + 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
        cad_dot(msp, ex0 + ew - 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
    cad_dim_h(msp, ex0, ex0 + ew, ey0 + eh + 36.0, ey0 + eh, f"{int(Lx)}")
    cad_dim_v(msp, ey0, ey0 + eh, ex0 - 11.0, ex0, f"{int(Dc)}", left=True)
    # Bubble (1) centered cleanly in the clear inter-pile gap between Pile 1 & Pile 2
    x_gap_ll = ex0 + (ep + 0.5 * Sp) * sc
    cad_callout_bubble(msp, "1", x_gap_ll, ey0 - 15.0, x_gap_ll, ey0 + 2.2, r=2.6)
    cad_callout_bubble(msp, "3", ex0 + ew * 0.72, ey0 + eh + 14.0, ex0 + ew * 0.72, ey0 + eh - 2.2, r=2.6)
    y_sf_mid = ey0 + 4.8 + 2.0 * (eh - 9.6) / 3.0
    cad_callout_bubble(msp, "5", ex0 + ew + 12.0, y_sf_mid, ex0 + ew - 4.0, y_sf_mid, r=2.5)
    cad_title_underlined(msp, "ELEVATION ALONG L-L AXIS (SECTION B-B)", "(SCALE 1:75)", ex0 + ew * 0.5, ey0 - 60.0, h=1.85)

    # --- VIEW 2 (TOP-MID): ELEVATION ALONG T-T AXIS ---
    tx0, ty0 = 216.0, 488.0
    tw = Wy * sc
    cad_rect(msp, tx0, ty0, tw, eh, layer="CONC_OUTLINE")
    cad_rect(msp, tx0 - 2.0, ty0 - 2.5, tw + 4.0, 2.5, layer="CONC_HIDDEN")
    cad_rect(msp, tx0 + 4.0, ty0 + eh, tw - 8.0, 26.0, layer="CONC_OUTLINE")
    for iy in range(int(spec["N_py"])):
        pcx = tx0 + (ep + iy * Sp) * sc
        pw = Dp * sc
        cad_rect(msp, pcx - pw * 0.5, ty0 - 48.0, pw, 48.0 + 1.5, layer="CONC_OUTLINE")
        cad_line(msp, pcx, ty0 - 52.0, pcx, ty0 + eh + 8.0, layer="CENTERLINE")
        # Pile longitudinal bars + cap anchorage hooks inside ALL piles in T-T matching L-L
        cad_pl(msp, [(pcx - pw * 0.38, ty0 - 46.0), (pcx - pw * 0.38, ty0 + eh * 0.55), (pcx - pw * 0.16, ty0 + eh * 0.55)], layer="REBAR_MAIN")
        cad_pl(msp, [(pcx + pw * 0.38, ty0 - 46.0), (pcx + pw * 0.38, ty0 + eh * 0.55), (pcx + pw * 0.16, ty0 + eh * 0.55)], layer="REBAR_MAIN")
    cad_pl(msp, [(tx0 + 2.0, ty0 + eh - 4.0), (tx0 + 2.0, ty0 + 2.2), (tx0 + tw - 2.0, ty0 + 2.2), (tx0 + tw - 2.0, ty0 + eh - 4.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(tx0 + 3.5, ty0 + 4.0), (tx0 + 3.5, ty0 + eh - 2.2), (tx0 + tw - 3.5, ty0 + eh - 2.2), (tx0 + tw - 3.5, ty0 + 4.0)], layer="REBAR_MAIN")
    for k_sf in range(4):
        y_sf = ty0 + 4.8 + k_sf * (eh - 9.6) / 3.0
        cad_dot(msp, tx0 + 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
        cad_dot(msp, tx0 + tw - 4.0, y_sf, r=0.58, layer="REBAR_STIRRUP")
    cad_dim_h(msp, tx0, tx0 + tw, ty0 + eh + 36.0, ty0 + eh, f"{int(Wy)}")
    # Bubble (2) strictly in the clear inter-pile gap between Pile 1 & Pile 2 (NEVER inside pile concrete!)
    x_gap_tt = tx0 + (ep + 0.5 * Sp) * sc
    cad_callout_bubble(msp, "2", x_gap_tt, ty0 - 15.0, x_gap_tt, ty0 + 2.2, r=2.6)
    # Bubble (4) strictly OUTSIDE abutment stem concrete (M-15!)
    cad_callout_bubble(msp, "4", tx0 + tw + 12.0, ty0 + eh + 9.0, tx0 + tw - 9.0, ty0 + eh - 2.2, r=2.6)
    cad_callout_bubble(msp, "5", tx0 + tw + 12.0, y_sf_mid, tx0 + tw - 4.0, y_sf_mid, r=2.5)
    cad_title_underlined(msp, "ELEVATION ALONG T-T AXIS (SECTION A-A)", "(SCALE 1:75)", tx0 + tw * 0.5, ty0 - 60.0, h=1.85)

    # --- VIEW 3 & 4 (BOTTOM-LEFT & MID): PLAN AT TOP + REINF. PLAN OF PILE CAP ---
    for p_idx, (px0, ptitle, is_reinf) in enumerate((
        (52.0, "PLAN AT TOP OF PILE CAP (PC1)", False),
        (246.0, "REINFORCEMENT PLAN OF PILE CAP", True),
    )):
        py0 = 152.0
        plw, plh = Lx * sc, Wy * sc
        cad_rect(msp, px0, py0, plw, plh, layer="CONC_OUTLINE")
        # Hidden piles below cap ALWAYS drawn on dashed CONC_HIDDEN layer in both top plans!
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
            # Show Abutment Wall + Solid Return Walls footprint on pile cap + A-A / B-B cut markers + 3600 c/c pile dims!
            cad_rect(msp, px0 + (plw - st_w) * 0.5, py0 + 6.0, st_w, plh - 12.0, layer="CONC_OUTLINE")
            rw_l = min(plw * 0.45, float(spec["L_ret"]) * sc)
            rw_t = float(spec["T_ret"]) * sc
            cad_rect(msp, px0 + (plw - st_w) * 0.5 - rw_l, py0 + 6.0, rw_l, rw_t, layer="CONC_OUTLINE")
            cad_rect(msp, px0 + (plw - st_w) * 0.5 - rw_l, py0 + plh - 6.0 - rw_t, rw_l, rw_t, layer="CONC_OUTLINE")
            # Section cut lines & markers: A-A (vertical along T-T) and B-B (horizontal along L-L)
            cad_line(msp, px0 + plw * 0.5, py0 - 6.0, px0 + plw * 0.5, py0 + plh + 6.0, layer="CENTERLINE")
            cad_cut_marker(msp, "A", px0 + plw * 0.5, py0 + plh + 5.0, py0 - 5.0, direction=1)
            cad_line(msp, px0 - 6.0, py0 + plh * 0.5, px0 + plw + 6.0, py0 + plh * 0.5, layer="CENTERLINE")
            cad_cut_marker_horiz(msp, "B", px0 - 4.0, py0 + plh * 0.5, up=True)
            cad_cut_marker_horiz(msp, "B", px0 + plw + 4.0, py0 + plh * 0.5, up=True)
            # Two-tier dims: overall Lx / Wy + pile c/c spacing!
            cad_dim_h(msp, px0, px0 + plw, py0 + plh + 22.0, py0 + plh, f"{int(Lx)}")
            if int(spec["N_px"]) >= 2:
                cad_dim_h(msp, px0 + ep * sc, px0 + (ep + Sp) * sc, py0 + plh + 11.0, py0 + plh, f"{int(Sp)} C/C", h=1.85, style="AIC_DIM_SM")
            cad_dim_v(msp, py0, py0 + plh, px0 - 24.0, px0, f"{int(Wy)}", left=True)
            if int(spec["N_py"]) >= 2:
                cad_dim_v(msp, py0 + ep * sc, py0 + (ep + Sp) * sc, px0 - 12.0, px0, f"{int(Sp)} C/C", h=1.85, left=True, style="AIC_DIM_SM")
        else:
            # Representative horizontal red bar for Mark (1) spanning pile cap inside 75mm side covers
            y_bar1 = py0 + plh * 0.36
            x_tr1 = px0 + plw * 0.35
            cad_pl(msp, [(px0 + cov_sc, y_bar1), (px0 + plw - cov_sc, y_bar1)], layer="REBAR_MAIN")
            cad_k185_dist_track_v(msp, x_tr1, py0 + cov_sc, py0 + plh - cov_sc)
            # Offset horizontal leader to bubble (1) by +3.5 mm so it NEVER overwrites the red bar!
            cad_k185_dist_callout(msp, "1", x_tr1, y_bar1, px0 + plw + 13.0, y_bar1 + 3.5, r=2.6)
            # Representative vertical cyan bar for Mark (2) + clean straight-up leader (no tight jog!)
            x_bar2 = px0 + plw * 0.65
            y_tr2 = py0 + plh * 0.68
            cad_k185_thick_rep_bar(msp, x_bar2, py0 + cov_sc, py0 + plh - cov_sc, layer="REBAR_STIRRUP")
            cad_k185_dist_track(msp, y_tr2, [px0 + cov_sc, px0 + plw - cov_sc], end_arrow=True)
            cad_k185_dist_callout(msp, "2", x_bar2, y_tr2, x_bar2 + 1.85, py0 + plh + 14.0, r=2.6)
        cad_title_underlined(msp, ptitle, "(SCALE 1:75)", px0 + plw * 0.5, py0 - 18.0, h=1.85)

    # --- VIEW 5 (MID-RIGHT): BORED PILE REINFORCEMENT + SECTION C-C ---
    px_d, py_d = 478.0, 345.0
    cad_rect(msp, px_d - 18.0, py_d, 36.0, 145.0, layer="CONC_OUTLINE")
    cad_rect(msp, px_d - 34.0, py_d + 142.0, 68.0, 34.0, layer="CONC_OUTLINE")
    cad_pl(msp, [(px_d - 14.0, py_d + 4.0), (px_d - 14.0, py_d + 165.0), (px_d - 6.0, py_d + 165.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(px_d + 14.0, py_d + 4.0), (px_d + 14.0, py_d + 165.0), (px_d + 6.0, py_d + 165.0)], layer="REBAR_MAIN")
    # Visual spiral links: dense at top 3m & bottom 3m confinement zones, wider in mid-shaft
    for y_sp in (118.0, 123.0, 128.0, 133.0, 138.0, 34.0, 48.0, 62.0, 76.0, 90.0, 104.0, 7.0, 12.0, 17.0, 22.0):
        cad_pl(msp, [(px_d - 14.0, py_d + y_sp), (px_d + 14.0, py_d + y_sp)], layer="REBAR_STIRRUP")
    # TOP 3m confinement zone (7), MID-SHAFT (8), and BOTTOM 3m confinement zone (7)!
    cad_k185_dist_track_v(msp, px_d, py_d + 115.0, py_d + 141.0)
    cad_k185_dist_callout(msp, "7", px_d, py_d + 128.0, px_d + 30.0, py_d + 128.0, r=2.6)
    cad_k185_dist_track_v(msp, px_d, py_d + 28.0, py_d + 112.0)
    cad_k185_dist_callout(msp, "8", px_d, py_d + 70.0, px_d + 30.0, py_d + 70.0, r=2.6)
    cad_k185_dist_track_v(msp, px_d, py_d + 4.0, py_d + 25.0)
    cad_k185_dist_callout(msp, "7", px_d, py_d + 14.5, px_d + 30.0, py_d + 14.5, r=2.6)
    cad_callout_bubble(msp, "6", px_d - 30.0, py_d + 92.0, px_d - 14.0, py_d + 92.0, r=2.6)
    cad_dim_v(msp, py_d + 142.0, py_d + 165.0, px_d + 40.0, px_d + 14.0, "1000", left=False, style="AIC_DIM_SM")
    cad_title_underlined(msp, f"R/F DETAILS OF {int(Dp)} DIA PILE", "(TOP/BOT 3m CONFINED · 1:50)", px_d, py_d - 14.0, h=1.8)

    # Section C-C circular pile cross-section — bar dot count 100% synced with BBS spec['n_pile_vert']!
    scx, scy, scr = 478.0, 212.0, 27.0
    n_p_bars = int(spec["n_pile_vert"])
    d_p_bars = int(spec["d_pile_vert"])
    cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
    cad_circle(msp, scx, scy, r=scr - 3.0, layer="REBAR_STIRRUP")
    for k in range(n_p_bars):
        ang = k * 2.0 * math.pi / float(n_p_bars)
        cad_dot(msp, scx + (scr - 4.3) * math.cos(ang), scy + (scr - 4.3) * math.sin(ang), r=0.80, layer="REBAR_MAIN")
    # Callout bubbles (6) for main longitudinal bars & (7/8) for helical links on SECTION C-C!
    ang_6 = math.pi  # leftmost dot
    cad_callout_bubble(msp, "6", scx - scr - 13.0, scy, scx + (scr - 4.3) * math.cos(ang_6), scy + (scr - 4.3) * math.sin(ang_6), r=2.6)
    cad_callout_bubble(msp, "7/8", scx + scr + 14.0, scy, scx + (scr - 3.0), scy, r=2.9)
    cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"{int(Dp)} DIA ({n_p_bars}-{d_p_bars} DIA)")
    cad_title_underlined(msp, "SECTION C-C (PILE SECTION)", "(SCALE 1:25)", scx, scy - scr - 14.0, h=1.75)

    # --- RIGHT SIDE: PILE & PILE CAP SCHEDULE (BARS 1..8) + IS:2911 NOTES ---
    p_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["pcap_bars"].items()]
    y_after = _draw_schedule_table(msp, 558.0, 574.0, [18.0, 16.0, 78.0, 148.0], "PILE & PILE CAP REINFORCEMENT SCHEDULE", p_rows, row_h=24.0)
    notes = [
        "GENERAL NOTES (PILE & PILE CAP — IS:2911 / IRC:78):",
        f"1. CONCRETE GRADE: PILE = M{spec['fck']}, PILE CAP = M{spec['fck']}, PCC = M15 (100mm).",
        f"2. STEEL: {spec['grade_steel']} PER IS:1786. MIN BOND = 40D, LAP = 72D (MAX 50% AT ONE SEC).",
        f"3. CLEAR COVER: PILE = {int(spec['cov_pile'])}mm, PILE CAP = {int(spec['cov_pcap'])}mm.",
        "4. ABUTMENT STARTER BARS SHALL BE LEFT IN POSITION WHILE CASTING PILE CAP.",
        "5. PILE EMBEDMENT INTO PILE CAP = 50mm; PILE REBAR ANCHORAGE = 1000mm.",
        "6. VERIFY VERTICAL & LATERAL PILE CAPACITY BY LOAD TEST PER IS:2911 (PART-1/SEC-2).",
    ]
    for i, ln in enumerate(notes):
        cad_text(msp, ln, 558.0, y_after - 10.0 - i * 8.2, h=1.65 if i == 0 else 1.42, layer="TEXT_TITLE" if i == 0 else "TEXT_NOTE")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_sheet_02_wall_abutment_return_dirt(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    reg = build_pile_abutment_bar_registry(spec)
    draw_a1_border_and_titleblock(
        msp,
        title="WALL-TYPE ABUTMENT, SOLID RETURN WALL, DIRT WALL & FLARED CAP — REINFORCEMENT",
        subtitle=f"WALL {int(spec['T_stem'])}x{int(spec['W_abut'])}mm · FLARED CAP {int(spec['W_cap'])}x{int(spec['H_cap'])}mm · DIRT WALL {int(spec['T_dirt'])}mm · RETURN WALL {int(spec['T_ret'])}x{int(spec['L_ret'])}mm",
        dwg_no="AIC/AB-02/SH-02",
        scale_txt="1:75 / 1:40 / 1:25",
        sheet_meta=f"30 BAR MARKS (1..30) · CORBEL DETAIL Y + JUNCTION HAUNCHES · TOTAL ABUT STEEL = {reg['total_steel_kg_per_abutment']:,.1f} kg",
        project_title="SHARED PILE SUBSTRUCTURE — WALL ABUTMENT",
    )

    T_s, H_s, W_c, H_c, T_d, H_d = float(spec["T_stem"]), float(spec["H_stem"]), float(spec["W_cap"]), float(spec["H_cap"]), float(spec["T_dirt"]), float(spec["H_dirt"])
    Dc = float(spec["D_pcap"])

    # --- VIEW 1 (TOP-LEFT): ABUTMENT SHAFT + FLARED CAP + DIRT WALL + CORBEL SECTION (L-L) ---
    sc_v = min(155.0 / (Dc + H_s + H_c + H_d), 24.0 / T_s)
    cx, y0 = 112.0, 365.0
    dc_s, hs_s, hc_s, hd_s = Dc * sc_v, H_s * sc_v, H_c * sc_v, H_d * sc_v
    ts_s, wc_s, td_s = T_s * sc_v, W_c * sc_v, T_d * sc_v
    # Pile Cap top slice + Stem + Flared Cap + Dirt Wall + Approach Corbel
    cad_rect(msp, cx - wc_s * 1.15, y0, wc_s * 2.30, dc_s, layer="CONC_OUTLINE")
    cad_rect(msp, cx - ts_s * 0.5, y0 + dc_s, ts_s, hs_s, layer="CONC_OUTLINE")
    # Flared Abutment Cap polygon
    yc0 = y0 + dc_s + hs_s
    hbv_c = float(spec["H_cap_bevel"]) * sc_v
    cad_pl(msp, [
        (cx - ts_s * 0.5, yc0), (cx + ts_s * 0.5, yc0), (cx + wc_s * 0.5, yc0 + hbv_c),
        (cx + wc_s * 0.5, yc0 + hc_s), (cx - wc_s * 0.5, yc0 + hc_s), (cx - wc_s * 0.5, yc0 + hbv_c),
    ], layer="CONC_OUTLINE", close=True)
    # Dirt Wall + Approach Corbel Bracket (Detail Y)
    cad_pl(msp, [
        (cx - wc_s * 0.5, yc0 + hc_s), (cx - wc_s * 0.5 + td_s, yc0 + hc_s),
        (cx - wc_s * 0.5 + td_s, yc0 + hc_s + hd_s), (cx - wc_s * 0.5, yc0 + hc_s + hd_s),
        (cx - wc_s * 0.5, yc0 + hc_s + hd_s - 4.0), (cx - wc_s * 0.5 - 5.5, yc0 + hc_s + hd_s - 4.0),
        (cx - wc_s * 0.5 - 5.5, yc0 + hc_s + hd_s - 9.0), (cx - wc_s * 0.5, yc0 + hc_s + hd_s - 12.0),
    ], layer="CONC_OUTLINE", close=True)
    # Pedestal on Abutment Cap + inverted-U bar (20) & bearing mesh (21)
    cad_rect(msp, cx - 4.0, yc0 + hc_s, 14.0, 9.0, layer="CONC_OUTLINE")
    cad_pl(msp, [(cx - 2.6, yc0 + hc_s - 3.5), (cx - 2.6, yc0 + hc_s + 7.4), (cx + 8.6, yc0 + hc_s + 7.4), (cx + 8.6, yc0 + hc_s - 3.5)], layer="REBAR_MAIN")
    cad_pl(msp, [(cx - 1.5, yc0 + hc_s + 5.8), (cx + 7.5, yc0 + hc_s + 5.8)], layer="REBAR_MESH")
    # Rebars 1 (earth), 2 (outer), 3/4 (horizontal dots), 7/9 (dirt wall), 16 (flared cap stirrup)
    cad_pl(msp, [(cx - ts_s * 0.5 - 10.0, y0 + 3.0), (cx - ts_s * 0.5 + 2.0, y0 + 3.0), (cx - ts_s * 0.5 + 2.0, yc0 + hc_s - 2.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(cx + ts_s * 0.5 + 10.0, y0 + 3.0), (cx + ts_s * 0.5 - 2.0, y0 + 3.0), (cx + ts_s * 0.5 - 2.0, yc0 + hc_s - 2.0)], layer="REBAR_MAIN")
    for k_h in range(6):
        yh_d = y0 + dc_s + 6.0 + k_h * (hs_s - 12.0) / 5.0
        cad_dot(msp, cx - ts_s * 0.5 + 3.4, yh_d, r=0.55, layer="REBAR_STIRRUP")
        cad_dot(msp, cx + ts_s * 0.5 - 3.4, yh_d, r=0.55, layer="REBAR_STIRRUP")
    cad_pl(msp, [(cx - wc_s * 0.5 + 1.5, yc0 + 2.5), (cx - wc_s * 0.5 + 1.5, yc0 + hc_s + hd_s - 2.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(cx - wc_s * 0.5 + td_s - 1.5, yc0 + 2.5), (cx - wc_s * 0.5 + td_s - 1.5, yc0 + hc_s + hd_s - 2.0)], layer="REBAR_MAIN")
    cad_callout_bubble(msp, "1", cx - ts_s * 0.5 - 22.0, y0 + dc_s + hs_s * 0.62, cx - ts_s * 0.5 + 2.0, y0 + dc_s + hs_s * 0.62, r=2.6)
    cad_callout_bubble(msp, "3", cx - ts_s * 0.5 - 22.0, y0 + dc_s + hs_s * 0.34, cx - ts_s * 0.5 + 3.4, y0 + dc_s + 6.0 + 2.0 * (hs_s - 12.0) / 5.0, r=2.5)
    cad_callout_bubble(msp, "2", cx + ts_s * 0.5 + 22.0, y0 + dc_s + hs_s * 0.62, cx + ts_s * 0.5 - 2.0, y0 + dc_s + hs_s * 0.62, r=2.6)
    cad_callout_bubble(msp, "4", cx + ts_s * 0.5 + 22.0, y0 + dc_s + hs_s * 0.34, cx + ts_s * 0.5 - 3.4, y0 + dc_s + 6.0 + 2.0 * (hs_s - 12.0) / 5.0, r=2.5)
    cad_callout_bubble(msp, "7", cx - wc_s * 0.5 - 22.0, yc0 + hc_s + hd_s * 0.42, cx - wc_s * 0.5 + 1.5, yc0 + hc_s + hd_s * 0.42, r=2.6)
    cad_callout_bubble(msp, "9", cx + wc_s * 0.5 + 22.0, yc0 + hc_s + hd_s * 0.72, cx - wc_s * 0.5 + td_s - 1.5, yc0 + hc_s + hd_s * 0.72, r=2.5)
    cad_callout_bubble(msp, "20", cx + wc_s * 0.5 + 22.0, yc0 + hc_s + 14.0, cx + 8.6, yc0 + hc_s + 7.4, r=2.5)
    cad_callout_bubble(msp, "16", cx + wc_s * 0.5 + 22.0, yc0 + hc_s * 0.55, cx + wc_s * 0.5 - 2.0, yc0 + hc_s * 0.55, r=2.6)
    # Explicit "SEE DETAIL AT 'Y'" callout pointing directly to the Approach Corbel on main elevation!
    cad_leader_arrow(
        msp,
        cx - wc_s * 0.5 - 5.5,
        yc0 + hc_s + hd_s - 6.5,
        cx - wc_s * 0.5 - 16.0,
        yc0 + hc_s + hd_s - 2.0,
        cx - wc_s * 0.5 - 20.0,
        ["SEE DETAIL AT 'Y'", "(APPROACH CORBEL)"],
        h=1.40,
    )
    cad_dim_h(msp, cx - ts_s * 0.5, cx + ts_s * 0.5, y0 - 11.0, y0 + dc_s, f"STEM = {int(T_s)}")
    cad_dim_h(msp, cx - wc_s * 0.5, cx + wc_s * 0.5, yc0 + hc_s + hd_s + 12.0, yc0 + hc_s, f"CAP = {int(W_c)}")
    cad_title_underlined(msp, "WALL ABUTMENT, FLARED CAP & DIRT WALL (L-L)", "(SCALE 1:50)", cx, y0 - 22.0, h=1.85)

    # --- VIEW 2 (TOP-MID): ENLARGED FLARED CAP (6-LEG STIRRUP, 12 TOP / 13 BOT / 2x2 TAPER DOTS!) ---
    fx, fy = 282.0, 422.0
    cad_pl(msp, [(fx - 36.0, fy), (fx + 36.0, fy), (fx + 52.0, fy + 22.0), (fx + 52.0, fy + 44.0), (fx - 52.0, fy + 44.0), (fx - 52.0, fy + 22.0)], layer="CONC_OUTLINE", close=True)
    # Closed 6-legged trapezoidal stirrup Bar 16 — inner 4 vertical legs STRICTLY clamped inside [y_bot, y_top] (ZERO overshoot!)
    y_st_bot = fy + 3.0
    y_st_top = fy + 41.0
    cad_pl(
        msp,
        [(fx - 33.0, y_st_bot), (fx + 33.0, y_st_bot), (fx + 49.0, fy + 22.0), (fx + 49.0, y_st_top), (fx - 49.0, y_st_top), (fx - 49.0, fy + 22.0)],
        layer="REBAR_STIRRUP",
        close=True,
    )
    for lx_s in (-26.0, -9.0, 9.0, 26.0):
        cad_line(msp, fx + lx_s, y_st_bot + 0.25, fx + lx_s, y_st_top - 0.25, layer="REBAR_STIRRUP")
    # 12 top dots (Mark 13) + 13 bottom dots (Mark 14 — exact BBS match!) + 2 dots on EACH tapered face (Mark 15!) — EXACT TANGENT!
    n_top_cap = int(spec["wall_bars"]["13"]["count"])
    n_bot_cap = int(spec["wall_bars"]["14"]["count"])
    for k in range(n_top_cap):
        cad_dot(msp, fx - 46.0 + k * 92.0 / max(1, n_top_cap - 1), y_st_top - 0.82, r=0.82, layer="REBAR_MAIN")
    for k in range(n_bot_cap):
        cad_dot(msp, fx - 31.0 + k * 62.0 / max(1, n_bot_cap - 1), y_st_bot + 0.82, r=0.82, layer="REBAR_MAIN")
    for frac_t in (0.35, 0.72):
        xt_in = 33.0 + frac_t * (49.0 - 33.0) - 2.2
        yt_in = y_st_bot + frac_t * ((fy + 22.0) - y_st_bot) + 1.4
        cad_dot(msp, fx - xt_in, yt_in, r=0.80, layer="REBAR_MAIN")
        cad_dot(msp, fx + xt_in, yt_in, r=0.80, layer="REBAR_MAIN")
    # Move vertical 600 dim cleanly to the LEFT so Bubble (16) on the RIGHT has >= 15 mm clear whitespace & ZERO collisions!
    cad_dim_v(msp, fy, fy + 44.0, fx - 64.0, fx - 52.0, f"{int(H_c)}", left=True)
    cad_dim_h(msp, fx - 52.0, fx + 52.0, fy + 62.0, fy + 44.0, f"{int(W_c)}")
    cad_callout_bubble(msp, "13", fx - 24.0, fy + 51.0, fx - 24.0, fy + 39.2, r=2.6)
    cad_callout_bubble(msp, "14", fx + 14.0, fy - 7.5, fx + 14.0, fy + 4.8, r=2.6)
    xt_ref = 33.0 + 0.55 * (49.0 - 33.0) - 2.2
    yt_ref = y_st_bot + 0.35 * ((fy + 22.0) - y_st_bot) + 1.4
    cad_callout_bubble(msp, "15", fx + 66.0, fy + 10.0, fx + (33.0 + 0.35 * 16.0 - 2.2), yt_ref, r=2.6)
    cad_callout_bubble(msp, "16", fx + 66.0, fy + 33.0, fx + 49.0, fy + 33.0, r=2.6)
    cad_title_underlined(msp, "R/F DETAILS OF FLARED ABUTMENT CAP (6-LEG STIRRUP)", "(12 TOP / 13 BOT / 2x2 TAPER · 1:25)", fx, fy - 20.0, h=1.75)

    # Concise General Notes block in clean open middle zone (syncs views & BBS)
    ab_notes = [
        "GENERAL NOTES (WALL ABUTMENT, RETURN & DIRT WALL):",
        f"1. CONCRETE: M{spec['fck']} (STEM/CAP/RETURN/DIRT); STEEL: {spec['grade_steel']} (IS:1786).",
        f"2. CLEAR COVER: {int(spec['cov_wall'])}mm ALL FACES; HAUNCH CHAMFER = 300x300mm.",
        "3. STAGGERED LINKS (5): 10 DIA @ 280x560 C/C WITH 135/180 DEG HOOKS.",
        "4. PROVIDE 100 DIA WEEP HOLES @ 1000 C/C STAGGERED WITH FILTER MEDIA.",
    ]
    for ni, nln in enumerate(ab_notes):
        cad_text(msp, nln, 186.0, 368.0 - ni * 7.8, h=1.45 if ni == 0 else 1.28, layer="TEXT_TITLE" if ni == 0 else "TEXT_NOTE")

    # --- VIEW 2B (MID-CENTER): PEDESTAL SERPENTINE S-BEND MESH DETAIL (MARK 21 — 8 DIA @ 75 C/C — 11 ASTRA ABUT6!) ---
    amx, amy = 238.0, 276.0
    amw, amh = 56.0, 36.0
    nh_a, nv_a = 6, 8
    dya, dxa = amh / float(nh_a - 1), amw / float(nv_a - 1)
    pts_ah = []
    for i in range(nh_a):
        yy = amy + i * dya
        if i % 2 == 0:
            pts_ah.extend([(amx, yy, 0.0), (amx + amw, yy, 1.0 if i < nh_a - 1 else 0.0)])
        else:
            pts_ah.extend([(amx + amw, yy, 0.0), (amx, yy, -1.0 if i < nh_a - 1 else 0.0)])
    msp.add_lwpolyline(pts_ah, format="xyb", dxfattribs={"layer": "REBAR_MESH"})
    pts_av = []
    for j in range(nv_a):
        xx = amx + j * dxa
        if j % 2 == 0:
            pts_av.extend([(xx, amy, 0.0), (xx, amy + amh, -1.0 if j < nv_a - 1 else 0.0)])
        else:
            pts_av.extend([(xx, amy + amh, 0.0), (xx, amy, 1.0 if j < nv_a - 1 else 0.0)])
    msp.add_lwpolyline(pts_av, format="xyb", dxfattribs={"layer": "REBAR_MESH"})
    cad_callout_bubble(msp, "21", amx + amw + 13.0, amy + amh * 0.65, amx + amw, amy + amh * 0.65, r=2.4)
    cad_title_underlined(msp, "DETAILS OF PEDESTAL MESH (21)", "(8 DIA @ 75 SERPENTINE S-BEND · 1:20)", amx + amw * 0.5, amy - 11.0, h=1.45)

    # --- VIEW 3 (BOTTOM-LEFT): PARAMETERIZED JUNCTION DETAILS (ABUTMENT 1200mm vs DIRT WALL 300mm + TRUE COVER HAUNCH BARS!) ---
    sc_j = min(22.0 / max(300.0, float(spec["T_ret"])), 44.0 / max(600.0, T_s))
    tr_s = float(spec["T_ret"]) * sc_j
    hch_s = 300.0 * sc_j
    cov_j = max(2.2, float(spec["cov_wall"]) * sc_j)
    cov_diag = cov_j + 1.0  # True perpendicular cover + bar radius inward from 45-deg concrete chamfer!
    for jx, jy, jtitle, b_diag, w_main_mm, w_lbl in (
        (48.0, 148.0, "JUNCTION: ABUTMENT & SOLID RETURN WALL", "29", T_s, f"ABUT = {int(T_s)}"),
        (224.0, 148.0, "JUNCTION: SOLID RETURN & DIRT WALL", "30", T_d, f"DIRT = {int(T_d)}"),
    ):
        wj_tot = 114.0
        hj_tot = 84.0
        tw_s = max(9.5, min(48.0, float(w_main_mm) * sc_j))
        x_wi = jx + wj_tot - tw_s
        y_ri = jy + tr_s
        # L-shaped junction concrete plan with true parameterized wall thickness + 300x300 inner haunch
        cad_pl(
            msp,
            [
                (jx, jy), (jx + wj_tot, jy), (jx + wj_tot, jy + hj_tot),
                (x_wi, jy + hj_tot), (x_wi, y_ri + hch_s), (x_wi - hch_s, y_ri), (jx, y_ri),
            ],
            layer="CONC_OUTLINE",
            close=True,
        )
        # Return wall outer L-bar (27) + inner return wall bar (26) + inner vertical wall bar cleanly hooked into return wall!
        cad_pl(msp, [(jx + cov_j, jy + cov_j), (jx + wj_tot - cov_j, jy + cov_j), (jx + wj_tot - cov_j, jy + hj_tot - cov_j)], layer="REBAR_MAIN")
        cad_pl(msp, [(jx + cov_j, y_ri - cov_j), (jx + wj_tot - cov_j - 1.6, y_ri - cov_j), (jx + wj_tot - cov_j - 1.6, jy + cov_j + 1.6)], layer="REBAR_MAIN")
        # Inner vertical wall red bar cleanly anchored with 90-deg L-hook into return wall (NO raw hanging stub!)
        x_v_in = x_wi + cov_j
        y_v_bot = jy + cov_j + 1.8
        cad_pl(msp, [(x_v_in, jy + hj_tot - cov_j), (x_v_in, y_v_bot), (max(jx + cov_j + 8.0, x_v_in - 16.0), y_v_bot)], layer="REBAR_MAIN")
        # 45-degree Diagonal Corner Haunch Bar (29 or 30) offset INWARD perpendicular to chamfer by true scaled cover (cov_diag)!
        y_h1 = y_ri - cov_j - 0.9
        x_h2 = x_wi + cov_j + 0.9
        x_d1 = (x_wi - hch_s) + (y_h1 - y_ri) + cov_diag * math.sqrt(2.0)
        y_d2 = (y_ri + hch_s) + (x_h2 - x_wi) - cov_diag * math.sqrt(2.0)
        cad_pl(
            msp,
            [(max(jx + cov_j + 6.0, x_d1 - 16.0), y_h1), (x_d1, y_h1), (x_h2, y_d2), (x_h2, min(jy + hj_tot - cov_j - 4.0, y_d2 + 16.0))],
            layer="REBAR_STIRRUP",
        )
        xm_d, ym_d = 0.5 * (x_d1 + x_h2), 0.5 * (y_h1 + y_d2)
        cad_callout_bubble(msp, b_diag, xm_d - 16.0, ym_d + 16.0, xm_d, ym_d, r=2.6)
        cad_callout_bubble(msp, "26", jx + 18.0, y_ri + 14.0, jx + 18.0, y_ri - cov_j, r=2.6)
        cad_callout_bubble(msp, "27", jx + 18.0, jy - 10.0, jx + 18.0, jy + cov_j, r=2.6)
        cad_dim_v(msp, jy, y_ri, jx - 10.0, jx, f"{int(spec['T_ret'])}", left=True, style="AIC_DIM_SM")
        cad_dim_h(msp, x_wi, jx + wj_tot, jy + hj_tot + 9.0, jy + hj_tot, w_lbl, h=1.80, style="AIC_DIM_SM")
        cad_title_underlined(msp, jtitle, "(300x300 HAUNCH · SCALE 1:25)", jx + wj_tot * 0.5, jy - 22.0, h=1.60)

    # --- VIEW 4 (MID-RIGHT-INNER): STAGGERED CROSS-LINKS (LVLS G & H) WITH 135/180 HOOKS + DETAIL Y CORBEL ---
    gx, gy = 398.0, 295.0
    cad_rect(msp, gx, gy, 62.0, 24.0, layer="CONC_OUTLINE")
    for k in range(5):
        lx = gx + 6.0 + k * 12.5
        cad_dot(msp, lx, gy + 3.8, r=0.8, layer="REBAR_MAIN")
        cad_dot(msp, lx, gy + 20.2, r=0.8, layer="REBAR_MAIN")
        if k % 2 == 0:
            # Staggered cross-link with crisp 180-deg / 135-deg hooks wrapping around both face bars!
            cad_pl(
                msp,
                [(lx - 2.4, gy + 18.0), (lx - 2.4, gy + 21.8), (lx, gy + 21.8), (lx, gy + 2.2), (lx + 2.4, gy + 2.2), (lx + 2.4, gy + 6.0)],
                layer="REBAR_STIRRUP",
                fillet_r=0.75,
            )
    cad_callout_bubble(msp, "5", gx + 74.0, gy + 12.0, gx + 56.0, gy + 12.0, r=2.5)
    cad_title_underlined(msp, "SECTION AT LVL. G / H (STAGGERED LINKS)", "(10 DIA ALTERNATE STAGGERED)", gx + 31.0, gy - 10.0, h=1.5)

    # Detail Y Approach Slab Corbel — Closed Cyan Trapezoidal Stirrup (17), Corner Bars (18) & Horizontal Tie (19)
    yx, yy = 402.0, 150.0
    cad_pl(msp, [(yx + 22.0, yy), (yx + 52.0, yy), (yx + 52.0, yy + 68.0), (yx + 22.0, yy + 68.0), (yx + 22.0, yy + 50.0), (yx, yy + 50.0), (yx, yy + 32.0), (yx + 22.0, yy + 20.0)], layer="CONC_OUTLINE", close=True)
    # Closed cyan trapezoidal corbel stirrup (Mark 17 — exact match with BBS Row 17 corbel_trap!)
    cad_pl(msp, [(yx + 4.0, yy + 46.0), (yx + 46.0, yy + 46.0), (yx + 46.0, yy + 22.0), (yx + 22.0, yy + 24.0), (yx + 4.0, yy + 35.0)], layer="REBAR_STIRRUP", close=True)
    # Horizontal closed tie bar (Mark 19)
    cad_pl(msp, [(yx + 4.0, yy + 40.5), (yx + 46.0, yy + 40.5)], layer="REBAR_STIRRUP")
    cad_dot(msp, yx + 6.5, yy + 44.0, r=0.95, layer="REBAR_MAIN")
    cad_dot(msp, yx + 6.5, yy + 36.5, r=0.95, layer="REBAR_MAIN")
    cad_callout_bubble(msp, "17", yx - 10.0, yy + 24.0, yx + 12.0, yy + 30.0, r=2.5)
    cad_callout_bubble(msp, "18", yx - 10.0, yy + 48.0, yx + 6.5, yy + 44.0, r=2.5)
    cad_callout_bubble(msp, "19", yx + 64.0, yy + 40.5, yx + 46.0, yy + 40.5, r=2.5)
    cad_dim_h(msp, yx, yx + 22.0, yy + 75.0, yy + 50.0, "200", style="AIC_DIM_SM")
    cad_title_underlined(msp, "DETAIL AT 'Y' (APPROACH CORBEL)", "(SCALE 1:20)", yx + 26.0, yy - 12.0, h=1.55)

    # --- RIGHT SIDE: TWO-COLUMN 30-MARK REINFORCEMENT SCHEDULE (10/11 ASTRA) ---
    w_items = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["wall_bars"].items()]
    mid_i = len(w_items) // 2
    _draw_schedule_table(msp, 492.0, 574.0, [14.0, 13.0, 56.0, 80.0], "ABUTMENT & DIRT WALL REINF. (1)", w_items[:mid_i], row_h=27.5)
    _draw_schedule_table(msp, 660.0, 574.0, [14.0, 13.0, 56.0, 80.0], "CAP, CORBEL & RETURN REINF. (2)", w_items[mid_i:], row_h=27.5)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_single_pile_abutment_sheet(spec: dict[str, Any], sheet_id: str, out_path: Path) -> dict[str, Any]:
    if sheet_id == "02_Wall_Abutment_ReturnWall_DirtWall_Rebar":
        return generate_sheet_02_wall_abutment_return_dirt(spec, out_path)
    return generate_sheet_01_pile_cap(spec, out_path)


def build_complete_pile_abutment_pack(
    out_dir: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    render_previews: bool = False,
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = build_pile_abutment_spec(app_P=app_P, app_res=app_res, overrides=overrides)
    reg = build_pile_abutment_bar_registry(spec)
    cage = build_pile_abutment_3d_rebar_cage(spec)
    reg_p = out_dir / "00_Pile_Abutment_Master_Bar_Registry.json"
    reg_p.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    from app.components.psc_l_girder_parametric import render_dxf_white_png_and_pdf
    sheets_out = []
    for sdef in PILE_ABUTMENT_NAMED_SHEETS:
        sid = sdef["sheet_id"]
        dxf_p = out_dir / f"{sid}.dxf"
        st = generate_single_pile_abutment_sheet(spec, sid, dxf_p)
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
        "component_id": "pile_abutment",
        "master_bar_registry": str(reg_p),
        "deck_w_mm": spec["deck_w"],
        "n_piles": spec["n_piles"],
        "L_pcap_mm": spec["L_pcap_LL"],
        "W_pcap_mm": spec["W_pcap_TT"],
        "total_marks": reg["total_marks"],
        "total_steel_kg_per_abutment": reg["total_steel_kg_per_abutment"],
        "3d_cage_marks": cage["total_marks"],
        "3d_protrusions": cage["protrusions"],
        "sheets": sheets_out,
    }
