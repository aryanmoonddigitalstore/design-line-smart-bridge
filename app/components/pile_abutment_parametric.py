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
    """Build 100% parametric Foundation (Pile / Open / Raft / Well) + Wall Abutment + Solid Return Wall + Dirt Wall spec."""
    P = app_P if isinstance(app_P, dict) else {}
    ov = overrides if isinstance(overrides, dict) else {}

    from app.component_shape_settings import (
        normalize_found_kind,
        parse_pile_dia_from_found_key,
        resolve_bridge_3d_to_2d_state,
        resolve_live_foundation_dims,
    )

    def _to_mm(v: Any, thr: float = 40.0) -> float:
        if v is None or v == "":
            return 0.0
        try:
            x = float(v)
        except Exception:
            return 0.0
        if not math.isfinite(x) or x <= 0.0:
            return 0.0
        return x * 1000.0 if x < thr else x

    geo3d_ab = (
        ov.get("geometry_3d")
        if isinstance(ov.get("geometry_3d"), dict)
        else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    )
    s_cfg_in = ov.get("component_shapes") if isinstance(ov.get("component_shapes"), dict) else None
    resolved_pab = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=app_res, geometry_3d=geo3d_ab, component_shapes=s_cfg_in,
        default_pier="wall", default_found="pile",
    )
    s_cfg = resolved_pab["component_shapes"]
    abut_type_k = str(ov.get("abut_type") or resolved_pab["abut_type"] or "wall").lower()
    abut_cap_prof_k = str(ov.get("abut_cap_profile") or resolved_pab["abut_cap_profile"] or "curved").lower()
    wing_wall_type_k = str(ov.get("wing_wall_type") or resolved_pab["wing_wall_type"] or "return_parallel").lower()
    if ov.get("found_abut"):
        found_abut = normalize_found_kind(ov.get("found_abut"), fallback=resolved_pab["found_abut"])
    else:
        found_abut = resolved_pab["found_abut"]
    footing_profile = str(ov.get("footing_profile") or resolved_pab["footing_profile"] or "sloped").strip().lower()
    if footing_profile not in ("sloped", "stepped", "flat"):
        footing_profile = "sloped"
    footing_edge_ratio = max(0.35, min(0.85, float(ov.get("footing_edge_ratio") or s_cfg.get("footing_edge_ratio") or 0.50)))
    footing_collar_mm = max(150.0, min(350.0, float(ov.get("footing_collar_mm") or s_cfg.get("footing_collar_mm") or 220.0)))

    deck_w = _to_mm(ov.get("deck_w") or ov.get("abL") or P.get("deckW") or P.get("W") or P.get("w"), thr=100.0) or 11850.0
    deck_w = round(max(6500.0, min(20000.0, deck_w)))

    # Wall-type Abutment stem & cap dimensions needed before foundation sizing
    T_stem = round(_to_mm(ov.get("T_stem") or ov.get("abT") or P.get("abT") or P.get("abutT"), thr=20.0) or 1200.0)
    H_stem = round(_to_mm(ov.get("H_stem") or ov.get("abH") or P.get("abH") or P.get("abutH") or P.get("H"), thr=50.0) or 5200.0)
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

    # Live Abutment Foundation Dimensions (#22 — zero-collapse guard, custom pitch/edge, D_pcap m->mm, open/raft/well!)
    ab_res_p = app_res.get("ab") if isinstance(app_res, dict) and isinstance(app_res.get("ab"), dict) else {}
    ab_f_res = ab_res_p.get("f") if isinstance(ab_res_p.get("f"), dict) else (
        ab_res_p.get("fnd") if isinstance(ab_res_p.get("fnd"), dict) else {}
    )
    _af_live = resolve_live_foundation_dims(app_P=P, app_res=app_res, geometry_3d=geo3d_ab, is_abut=True)
    _af_key_d = parse_pile_dia_from_found_key(P.get("foundAbut") or P.get("found"))
    _p_afd_pile = _to_mm(P.get("afD") or P.get("afDia"), thr=20.0) if found_abut == "pile" else 0.0
    if _p_afd_pile > 2500.0:
        _p_afd_pile = 0.0
    _raw_adp = (
        _to_mm(ov.get("D_pile") or ov.get("pileDia"), thr=20.0)
        or _p_afd_pile
        or _to_mm(P.get("pileDia") or P.get("pDia"), thr=20.0)
        or _af_key_d
        or (_af_live["pile_dia_mm"] if (app_res or geo3d_ab or P.get("foundAbut")) else 0.0)
        or 1200.0
    )
    D_pile = round(max(600.0, min(2500.0, _raw_adp)))

    # K-250 IRC:78 / IS:2911 Code-Compliant Pile Spacing, Overhang (>=150mm), Edge Distance & Cap Floor
    _soil_str_ab = str(ov.get("soil") or P.get("soil") or P.get("soilType") or P.get("foundSoil") or "").lower()
    _is_rock_ab = bool(ov.get("is_rock") or ("rock" in _soil_str_ab))
    _s_min_ab = round((2.5 if _is_rock_ab else 3.0) * D_pile)
    _ovh_in_ab = _to_mm(
        ov.get("pile_overhang_mm") or P.get("pileOvh") or P.get("pileOverhang") or P.get("pile_overhang_mm"),
        thr=10.0,
    )
    _ovh_min_ab = max(150.0, _ovh_in_ab)
    _edge_min_ab = float(math.ceil((0.5 * D_pile + _ovh_min_ab) / 50.0) * 50.0)

    _raw_sp_l_ab = _to_mm(ov.get("S_pile_long") or ov.get("S_pile") or _af_live.get("pitch_long_mm") or P.get("pileSp"), thr=20.0)
    _raw_sp_t_ab = _to_mm(ov.get("S_pile_trans") or ov.get("S_pile") or _af_live.get("pitch_trans_mm") or P.get("pileSp"), thr=20.0)
    S_pile_long = round(max(_s_min_ab, _raw_sp_l_ab or _s_min_ab))
    S_pile_trans = round(max(_s_min_ab, _raw_sp_t_ab or S_pile_long))
    S_pile = S_pile_long
    _raw_e_ab = _to_mm(ov.get("e_pile") or P.get("pileEdge"), thr=10.0)
    e_pile = round(max(_edge_min_ab, _raw_e_ab or _edge_min_ab))

    # Well Foundation params when found_abut == "well"
    _well_od_cand = (
        _to_mm(ov.get("well_outer_d"), thr=30.0)
        or (_to_mm(P.get("afD"), thr=30.0) if found_abut == "well" else 0.0)
        or _to_mm(P.get("wellOD") or P.get("wellD"), thr=30.0)
        or float(_af_live.get("well_outer_d_mm") or 0.0)
        or _to_mm(ab_f_res.get("D") or ab_f_res.get("D_outer"), thr=30.0)
        or max(5000.0, min(8500.0, deck_w * 0.58))
    )
    well_outer_d = round(max(3000.0, min(14000.0, _well_od_cand)))
    _stein_in = _to_mm(ov.get("well_stein") or P.get("wellStein") or ab_f_res.get("stein"), thr=10.0)
    _wid_explicit = _to_mm(ov.get("well_inner_d") or P.get("wellID"), thr=30.0)
    _wid_in = (
        _wid_explicit
        or (0.0 if _stein_in >= 300.0 else (
            (float(_af_live.get("well_inner_d_mm") or 0.0) if (not ov.get("well_outer_d") and abs(float(_af_live.get("well_outer_d_mm") or 0.0) - well_outer_d) <= 50.0) else 0.0)
            or _to_mm(ab_f_res.get("di") or ab_f_res.get("D_inner"), thr=30.0)
        ))
    )
    if _stein_in >= 300.0 and _wid_explicit <= 0.0:
        well_stein = round(min(well_outer_d * 0.35, _stein_in))
        well_inner_d = round(max(1500.0, well_outer_d - 2.0 * well_stein))
    elif _wid_in >= 1500.0 and _wid_in < well_outer_d - 600.0:
        well_inner_d = round(_wid_in)
        well_stein = round(max(300.0, 0.5 * (well_outer_d - well_inner_d)))
    else:
        well_stein = round(max(750.0, well_outer_d * 0.14))
        well_inner_d = round(max(1500.0, well_outer_d - 2.0 * well_stein))
    n_wells = max(1, min(3, int(round(float(ov.get("n_wells") or P.get("afNW") or _af_live.get("n_wells") or ab_f_res.get("nW") or 1)))))
    well_cc = round(well_outer_d + max(1000.0, round(well_outer_d * 0.15 / 50.0) * 50.0)) if n_wells >= 2 else 0.0
    well_len = round(
        _to_mm(ov.get("well_len") or (P.get("afDf") if found_abut == "well" else None) or P.get("wellLen"), thr=100.0)
        or float(_af_live.get("well_len_mm") or 0.0)
        or _to_mm(ab_f_res.get("Df") if found_abut == "well" else None, thr=100.0)
        or 16000.0
    )

    # Guard _has_ab_grid strictly with n_long > 0 and n_trans > 0 (#22 — ZERO 1x1 collapse!)
    _live_nl = int(_af_live.get("n_long") or 0)
    _live_nt = int(_af_live.get("n_trans") or 0)
    _has_ab_grid = bool(found_abut == "pile" and _live_nl > 0 and _live_nt > 0)

    _ab_b_in = _to_mm(ov.get("L_pcap_LL") or P.get("afB") or ab_f_res.get("B") or _af_live.get("cap_w_long_mm"), thr=60.0)
    _ab_l_in = _to_mm(ov.get("W_pcap_TT") or P.get("afL") or ab_f_res.get("Lt") or ab_f_res.get("L") or _af_live.get("cap_l_trans_mm"), thr=60.0)

    if found_abut == "pile":
        N_px = max(1, min(6, int(ov.get("N_px") or P.get("pileRowsAbut") or P.get("afNl") or (_live_nl if _has_ab_grid else 3))))
        N_py = max(1, min(8, int(ov.get("N_py") or P.get("afNt") or (_live_nt if _has_ab_grid else max(3, int(math.ceil((deck_w - 2.0 * e_pile) / S_pile_trans)) + 1)))))
        _auto_Lx = round(max(2.0 * e_pile, (N_px - 1) * S_pile_long + 2.0 * e_pile))
        _auto_Wy = round(max(2.0 * e_pile, (N_py - 1) * S_pile_trans + 2.0 * e_pile))
        _min_Lx_p = (N_px - 1) * S_pile_long + 2.0 * _edge_min_ab
        _min_Wy_p = (N_py - 1) * S_pile_trans + 2.0 * _edge_min_ab
        L_pcap_LL = round(_ab_b_in if (_ab_b_in >= _min_Lx_p and (ov.get("L_pcap_LL") or P.get("afB"))) else _auto_Lx)
        W_pcap_TT = round(_ab_l_in if (_ab_l_in >= _min_Wy_p and (ov.get("W_pcap_TT") or P.get("afL"))) else _auto_Wy)
    elif found_abut == "well":
        N_px, N_py = 0, 0
        well_trans_span = (n_wells - 1) * well_cc + well_outer_d
        L_pcap_LL = round(_ab_b_in if _ab_b_in >= 2500.0 else max(well_outer_d + 500.0, T_stem + 4200.0))
        W_pcap_TT = round(_ab_l_in if _ab_l_in >= 2500.0 else max(well_trans_span + 600.0, deck_w + 500.0))
    else:
        # Open / Raft footing
        N_px, N_py = 0, 0
        L_pcap_LL = round(_ab_b_in if _ab_b_in >= 2000.0 else max(5400.0, T_stem + 4500.0))
        W_pcap_TT = round(_ab_l_in if _ab_l_in >= 3000.0 else max(deck_w + 500.0, 8900.0))

    # D_pcap with strict m-to-mm normalization (#22: < 20 -> *1000) & K-250 min cap thickness >= max(1500, 1.5*D)
    _min_ab_cap_h = max(1500.0, float(math.ceil((1.5 * D_pile) / 50.0) * 50.0))
    _raw_d_pcap = (
        _to_mm(ov.get("D_pcap") or ov.get("pcD"), thr=20.0)
        or _to_mm(P.get("afT") or P.get("pcD"), thr=20.0)
        or (float(_af_live.get("cap_h_mm") or 0.0) if (P.get("afT") or ab_f_res.get("tc") or ab_f_res.get("tf") or ab_f_res.get("capT") or geo3d_ab) else 0.0)
    )
    if _raw_d_pcap <= 0.0:
        if found_abut == "well":
            _raw_d_pcap = max(1500.0, round(0.25 * well_outer_d / 50.0) * 50.0)
        elif found_abut in ("open", "raft"):
            _raw_d_pcap = max(1100.0, round(1.0 * T_stem / 50.0) * 50.0)
        else:
            _raw_d_pcap = _min_ab_cap_h
    if found_abut == "pile":
        _raw_d_pcap = max(_min_ab_cap_h, _raw_d_pcap)
    D_pcap = round(max(600.0, min(4000.0, _raw_d_pcap)))

    L_pile = round(
        _to_mm(ov.get("L_pile") or ov.get("pileLen") or P.get("afLen") or P.get("pileLen"), thr=100.0)
        or (float(_af_live.get("pile_len_mm") or 0.0) if (ab_f_res.get("Le") or ab_f_res.get("Ltot") or geo3d_ab) else 0.0)
        or 20000.0
    )
    pcc_t = 100.0

    # Eccentric stem placement toward span side (+X) so return walls sit 100% INSIDE pile cap boundary (#21)!
    W_abut = round(min(W_pcap_TT - 450.0, deck_w))
    toe_clear_min = max(550.0, cap_flare + 300.0)
    max_stem_shift = max(0.0, 0.5 * L_pcap_LL - 0.5 * T_stem - toe_clear_min)
    stem_x_off = round(min(max_stem_shift, max(0.0, 0.22 * L_pcap_LL)))
    heel_avail = max(450.0, 0.5 * L_pcap_LL + stem_x_off - 0.5 * T_stem)
    L_ret_max_on_cap = max(450.0, heel_avail - 150.0)
    if ov.get("L_ret"):
        L_ret = round(max(450.0, float(ov.get("L_ret"))))
    else:
        L_ret = round(min(3800.0, L_ret_max_on_cap))
    L_ret_on_cap = round(min(L_ret, L_ret_max_on_cap))

    fck = int(round(float(ov.get("fck_sub") or P.get("fckS") or 35)))
    grade_steel = str(ov.get("grade_steel") or P.get("rebarGrade") or "Fe 500D")
    # K-250: 75mm bored pile clear cover per IRC:78 Cl. 709.4 & IRC:112 Table 14.2!
    cov_pile = 75.0
    cov_pcap = 75.0
    cov_wall = 50.0
    pile_embed_mm = 75.0  # IS:2911 Cl. 6.12.7 / IRC:78 Cl. 709.5.2

    # Foundation Schedule — Disambiguated marks PC1..PC8 (Sheet 01) vs W1..W30 (Sheet 02) (#23)!
    n_piles = int(N_px * N_py) if found_abut == "pile" else 0
    n_pile_vert = max(12, int(round(float(ov.get("n_pile_vert") or (24 if D_pile >= 1500.0 else 20)))))
    d_pile_vert = int(round(float(ov.get("d_pile_vert") or (25 if D_pile >= 1200.0 else 20))))

    is_tapered_open = (found_abut in ("open", "raft")) and (footing_profile != "flat")
    D_edge = round(D_pcap * footing_edge_ratio) if is_tapered_open else D_pcap
    net_L = max(300.0, L_pcap_LL - 2.0 * cov_pcap)
    net_W = max(300.0, W_pcap_TT - 2.0 * cov_pcap)
    leg_bot = max(250.0, D_edge - 2.0 * cov_pcap)
    leg_top = leg_bot
    if is_tapered_open:
        rise_h = max(0.0, D_pcap - D_edge)
        run_toe = max(0.0, (0.5 * L_pcap_LL - stem_x_off) - 0.5 * T_stem - footing_collar_mm)
        run_heel = max(0.0, (0.5 * L_pcap_LL + stem_x_off) - 0.5 * T_stem - footing_collar_mm)
        b_top_L = max(T_stem, L_pcap_LL - run_toe - run_heel)
        if footing_profile == "sloped":
            top_span_L = max(300.0, b_top_L + math.hypot(run_toe, rise_h) + math.hypot(run_heel, rise_h) - 2.0 * cov_pcap)
        else:
            top_span_L = max(300.0, net_L + 2.0 * rise_h)
        top_span_W = net_W
    else:
        top_span_L = net_L
        top_span_W = net_W

    # Dynamic Mark PC5 Side-Face Bar Count (1:1 synced across BBS, 2D dots & 3D rings!)
    h_sf_zone = max(200.0, D_edge - 2.0 * cov_pcap - 160.0)
    n_side_face = max(2, min(8, int(round(h_sf_zone / 250.0)) + 1))
    sf_spacing = int(round(h_sf_zone / max(1, n_side_face - 1)))

    cap_tag = "Abutment Open/Raft Footing" if found_abut in ("open", "raft") else ("Abutment Well Cap" if found_abut == "well" else "Abutment Pile Cap")
    pcap_bars: dict[str, dict[str, Any]] = {
        "PC1": {"dia": 25, "spacing": 100, "count": int(net_W // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(net_L + 2.0 * leg_bot), "desc": f"{cap_tag} Bottom L-L Main Bars"},
        "PC2": {"dia": 16, "spacing": 100, "count": int(net_L // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(net_W + 2.0 * leg_bot), "desc": f"{cap_tag} Bottom T-T Distribution Bars"},
        "PC3": {"dia": 16, "spacing": 100, "count": int(net_W // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(top_span_L + 2.0 * leg_top), "desc": f"{cap_tag} Top L-L Mat Bars"},
        "PC4": {"dia": 16, "spacing": 100, "count": int(net_L // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(top_span_W + 2.0 * leg_top), "desc": f"{cap_tag} Top T-T Mat Bars"},
        "PC5": {"dia": 16, "spacing": sf_spacing, "count": n_side_face, "spec": f"{n_side_face} NOS. @ {sf_spacing} c/c", "shape": "stirrup_2l", "cut_len": round(2.0 * (net_L + net_W) + 800.0), "desc": f"{cap_tag} Side-Face Horizontal Perimeter Ties"},
    }
    if found_abut == "pile":
        end_zone = min(3000.0, L_pile * 0.35)
        n_end_sp = max(4, int(round((2.0 * end_zone) / 100.0)))
        mid_zone = max(0.0, L_pile - 2.0 * end_zone)
        n_mid_sp = max(1, int(math.ceil(mid_zone / 150.0))) if mid_zone > 0.0 else 0
        anch_cap = min(max(1000.0, D_pcap - cov_pcap - 50.0), D_pcap - cov_pcap)
        pcap_bars["PC6"] = {"dia": d_pile_vert, "spacing": round(math.pi * (D_pile - 2.0 * cov_pile) / max(1, n_pile_vert)), "count": n_pile_vert * n_piles, "spec": f"{n_pile_vert} NOS./PILE", "shape": "l_up", "cut_len": round(L_pile + anch_cap + 300.0), "desc": f"Bored Pile Main Longitudinal Bars (+{int(anch_cap)}mm into Cap)"}
        pcap_bars["PC7"] = {"dia": 12, "spacing": 100, "count": n_end_sp * n_piles, "spec": f"100 c/c (TOP/BOT {end_zone/1000.0:.1f}m)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2.0 * cov_pile) + 500.0), "desc": f"Pile Confining Circular Links (Top & Bottom {int(end_zone)}mm)"}
        pcap_bars["PC8"] = {"dia": 10, "spacing": 150, "count": n_mid_sp * n_piles, "spec": "150 c/c (MID SHAFT)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2.0 * cov_pile) + 450.0), "desc": "Pile Mid-Shaft Circular Helical Links"}
    elif found_abut == "well":
        n_w_vert_ring = max(20, int(round(math.pi * (well_outer_d - 2.0 * cov_pile) / 150.0)))
        n_w_hoops_face = max(10, int(round(well_len / 150.0)))
        n_w_curb_diag = max(20, int(round(math.pi * well_outer_d / 200.0)))
        pcap_bars["PC6"] = {"dia": 20, "spacing": 150, "count": n_wells * 2 * n_w_vert_ring, "spec": f"150 c/c ({n_wells}W OUT+IN)", "shape": "l_up", "cut_len": round(well_len + D_pcap - cov_pcap + 400.0), "desc": "Abutment Well Steining Outer & Inner Face Vertical Main Bars"}
        pcap_bars["PC7"] = {"dia": 12, "spacing": 150, "count": n_wells * 2 * n_w_hoops_face, "spec": "150 c/c (OUT+IN HOOPS)", "shape": "circle_ring", "cut_len": round(math.pi * (0.5 * (well_outer_d + well_inner_d)) + 600.0), "desc": "Abutment Well Steining Outer & Inner Horizontal Circular Hoops"}
        pcap_bars["PC8"] = {"dia": 16, "spacing": 200, "count": n_wells * n_w_curb_diag, "spec": "200 c/c (37 DEG CURB)", "shape": "l_up", "cut_len": round(max(2200.0, well_stein * 2.6) + 600.0), "desc": "Abutment Well Curb Inclined Diagonal & Cutting Edge Bars"}
    else:
        n_start = max(20, 2 * (int(W_abut // 140) + 1))
        pcap_bars["PC6"] = {"dia": 25, "spacing": 140, "count": n_start, "spec": "140 c/c (STEM STARTERS)", "shape": "l_up", "cut_len": round(D_pcap - cov_pcap + 1200.0 + 450.0), "desc": "Abutment Stem Starter Dowels Anchored to Footing Bottom Mat"}

    # Wall Abutment + Return Wall + Dirt Wall + Flared Cap + Corbel 30-Mark Schedule — Disambiguated W1..W30!
    n_v_main = max(40, int(W_abut // 140))
    n_v_curt = int(round(n_v_main * 0.75))
    wall_bars: dict[str, dict[str, Any]] = {
        "W1": {"dia": 25, "spacing": 140, "count": n_v_main, "spec": f"{n_v_main} NOS.", "shape": "l_up", "cut_len": round(H_stem + D_pcap + 600), "desc": "Abutment Earth-Face Main Vertical Bars"},
        "W1a": {"dia": 25, "spacing": 140, "count": n_v_curt, "spec": f"{n_v_curt} NOS.", "shape": "l_up", "cut_len": round(H_stem * 0.65 + D_pcap + 500), "desc": "Abutment Earth-Face Curtailed Vertical Bars"},
        "W2": {"dia": 16, "spacing": 140, "count": n_v_main, "spec": f"{n_v_main} NOS.", "shape": "l_up", "cut_len": round(H_stem + D_pcap + 500), "desc": "Abutment Outer-Face Vertical Bars"},
        "W2a": {"dia": 16, "spacing": 140, "count": n_v_curt, "spec": f"{n_v_curt} NOS.", "shape": "l_up", "cut_len": round(H_stem * 0.65 + D_pcap + 400), "desc": "Abutment Outer-Face Curtailed Vertical Bars"},
        "W3": {"dia": 16, "spacing": 120, "count": int(H_stem // 120) + 1, "spec": "120 c/c", "shape": "u_side_400", "cut_len": round(W_abut + 600), "desc": "Abutment Earth-Face Horizontal Distribution"},
        "W4": {"dia": 16, "spacing": 120, "count": int(H_stem // 120) + 1, "spec": "120 c/c", "shape": "u_side_400", "cut_len": round(W_abut + 600), "desc": "Abutment Outer-Face Horizontal Distribution"},
        "W5": {"dia": 10, "spacing": 280, "count": int((W_abut / 280) * (H_stem / 560)), "spec": "280x560 STAGGERED", "shape": "hairpin_180", "cut_len": round(T_stem + 160), "desc": "Staggered Cross-Links Through Stem (Lvls G & H)"},
        "W6": {"dia": 20, "spacing": 150, "count": 10, "spec": "10 NOS.", "shape": "u_side_400", "cut_len": round(H_stem + D_pcap), "desc": "Abutment End-Face Vertical Edge Bars"},
        "W7": {"dia": 16, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c", "shape": "u_side_400", "cut_len": round(H_dirt + H_cap + 600), "desc": "Dirt Wall Earth-Face Vertical Bars"},
        "W8": {"dia": 10, "spacing": 150, "count": int(H_dirt // 150) + 1, "spec": "150 c/c", "shape": "u_down", "cut_len": round(W_abut + 400), "desc": "Dirt Wall Earth-Face Horizontal Bars"},
        "W9": {"dia": 12, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c", "shape": "u_side_400", "cut_len": round(H_dirt + H_cap + 500), "desc": "Dirt Wall Outer-Face Vertical Bars"},
        "W10": {"dia": 10, "spacing": 150, "count": int(H_dirt // 150) + 1, "spec": "150 c/c", "shape": "u_down", "cut_len": round(W_abut + 400), "desc": "Dirt Wall Outer-Face Horizontal Bars"},
        "W11": {"dia": 12, "spacing": 100, "count": 3, "spec": "3 NOS.", "shape": "straight", "cut_len": round(W_abut), "desc": "Dirt Wall Top Edge Bars (Row 1)"},
        "W12": {"dia": 12, "spacing": 100, "count": 3, "spec": "3 NOS.", "shape": "straight", "cut_len": round(W_abut), "desc": "Dirt Wall Top Edge Bars (Row 2)"},
        "W13": {"dia": 12, "spacing": 125, "count": 12, "spec": "12 NOS.", "shape": "u_down", "cut_len": round(W_abut + 500), "desc": "Flared Abutment Cap Top Longitudinal Bars"},
        "W14": {"dia": 12, "spacing": 100, "count": 13, "spec": "13 NOS.", "shape": "u_up", "cut_len": round(W_abut + 500), "desc": "Flared Abutment Cap Bottom Longitudinal Bars"},
        "W15": {"dia": 12, "spacing": 150, "count": 4, "spec": "2 NOS./TAPER FACE", "shape": "straight", "cut_len": round(W_abut), "desc": "Abutment Cap Tapered Side-Face Bars"},
        "W16": {"dia": 12, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c (6-LEG)", "shape": "trap_6leg", "cut_len": round(2 * W_cap + 6 * H_cap), "desc": "Flared Abutment Cap 6-Legged Trapezoidal Closed Stirrups"},
        "W17": {"dia": 12, "spacing": 100, "count": int(W_abut // 100) + 1, "spec": "100 c/c", "shape": "corbel_trap", "cut_len": 1150, "desc": "Approach Slab Corbel Closed Trapezoidal Stirrups (Detail Y)"},
        "W18": {"dia": 12, "spacing": 100, "count": 2, "spec": "2 NOS.", "shape": "straight", "cut_len": round(W_abut), "desc": "Approach Slab Corbel Corner Main Bars (Detail Y)"},
        "W19": {"dia": 10, "spacing": 300, "count": int(W_abut // 300) + 1, "spec": "300 c/c", "shape": "stirrup_2l", "cut_len": 800, "desc": "Corbel Horizontal Closed Tie Bars (Detail Y)"},
        "W20": {"dia": 12, "spacing": 75, "count": 32, "spec": "75 c/c", "shape": "u_down", "cut_len": 1250, "desc": "Pedestal Inverted-U Bars Both Ways"},
        "W21": {"dia": 8, "spacing": 75, "count": 8, "spec": "75 c/c MESH", "shape": "mesh_grid", "cut_len": 5600, "desc": "Pedestal 8 DIA @ 75 c/c Bearing Mesh (2 Layers)"},
        "W21a": {"dia": 10, "spacing": 125, "count": 16, "spec": "125 c/c", "shape": "stirrup_2l", "cut_len": 2600, "desc": "Pedestal Horizontal Closed Ties"},
        "W24": {"dia": 12, "spacing": 100, "count": 2 * (int(L_ret // 100) + 1), "spec": "100 c/c", "shape": "u_side_400", "cut_len": round(H_stem + H_dirt + 400), "desc": "Solid Return Wall Earth-Face Vertical Bars"},
        "W25": {"dia": 12, "spacing": 100, "count": 2 * (int(L_ret // 100) + 1), "spec": "100 c/c", "shape": "u_side_400", "cut_len": round(H_stem + H_dirt + 400), "desc": "Solid Return Wall Outer-Face Vertical Bars"},
        "W26": {"dia": 16, "spacing": 150, "count": 2 * (int((H_stem + H_dirt) // 150) + 1), "spec": "150 c/c", "shape": "u_down", "cut_len": round(L_ret + 1200), "desc": "Solid Return Wall Earth-Face Horizontal Bars"},
        "W27": {"dia": 16, "spacing": 150, "count": 2 * (int((H_stem + H_dirt) // 150) + 1), "spec": "150 c/c", "shape": "u_down", "cut_len": round(L_ret + 1200), "desc": "Solid Return Wall Outer-Face Horizontal Bars"},
        "W29": {"dia": 12, "spacing": 150, "count": 2 * (int(H_stem // 150) + 1), "spec": "150 c/c", "shape": "haunch_diag", "cut_len": 1650, "desc": "Diagonal Haunch Bars at Abutment-Return Junction (300x300)"},
        "W30": {"dia": 12, "spacing": 150, "count": 2 * (int(H_dirt // 150) + 1), "spec": "150 c/c", "shape": "haunch_diag", "cut_len": 1650, "desc": "Diagonal Haunch Bars at Return-Dirt Wall Junction (300x300)"},
    }

    return {
        "component_id": "pile_abutment",
        "shape_code": "AB-02+PF-01",
        "abut_type": abut_type_k,
        "abut_cap_profile": abut_cap_prof_k,
        "wing_wall_type": wing_wall_type_k,
        "found_abut": found_abut,
        "footing_profile": footing_profile,
        "footing_edge_ratio": footing_edge_ratio,
        "footing_collar_mm": footing_collar_mm,
        "well_outer_d": well_outer_d,
        "well_stein": well_stein,
        "well_inner_d": well_inner_d,
        "n_wells": n_wells,
        "well_cc": well_cc,
        "well_len": well_len,
        "deck_w": deck_w,
        "D_pile": D_pile,
        "S_pile": S_pile,
        "S_pile_long": S_pile_long,
        "S_pile_trans": S_pile_trans,
        "e_pile": e_pile,
        "pile_overhang_mm": _ovh_min_ab,
        "pile_embed_mm": pile_embed_mm,
        "N_px": N_px,
        "N_py": N_py,
        "n_piles": n_piles,
        "n_pile_vert": n_pile_vert,
        "d_pile_vert": d_pile_vert,
        "n_side_face": n_side_face,
        "sf_spacing": sf_spacing,
        "L_pcap_LL": L_pcap_LL,
        "W_pcap_TT": W_pcap_TT,
        "D_pcap": D_pcap,
        "D_edge": D_edge,
        "L_pile": L_pile,
        "pcc_t": pcc_t,
        "T_stem": T_stem,
        "H_stem": H_stem,
        "W_abut": W_abut,
        "stem_x_off": stem_x_off,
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
        "L_ret_on_cap": L_ret_on_cap,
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
    fa_k = str(spec.get("found_abut") or "pile").lower()
    fnd_grp = "OPEN_FOOTING_RAFT" if fa_k in ("open", "raft") else ("WELL_CAISSON_AND_CAP" if fa_k == "well" else "PILE_AND_CAP")
    for grp_lbl, bdict in ((fnd_grp, spec["pcap_bars"]), ("WALL_RETURN_DIRT", spec["wall_bars"])):
        for mk, b in bdict.items():
            wt = round(int(b["count"]) * (float(b["cut_len"]) / 1000.0) * _unit_wt_kg_m(b["dia"]), 2)
            tot_kg += wt
            sp_val = int(round(float(b["spacing"]))) if b.get("spacing") else None
            rows.append({
                "group": grp_lbl, "mark": mk, "raw_mark": mk,
                "dia_mm": int(b["dia"]), "legs": 1, "spacing_mm": sp_val, "spec": b["spec"],
                "nos": int(b["count"]), "count_per_girder": int(b["count"]), "qty_per_abutment": int(b["count"]),
                "cut_len_mm": int(b["cut_len"]), "cut_length_mm": int(b["cut_len"]),
                "total_wt_kg": wt, "total_weight_kg": wt,
                "shape_code_is2502": b["shape"], "desc": b["desc"], "structural_function": b["desc"],
            })
    return {
        "component_id": "pile_abutment",
        "shape_code": "AB-02+PF-01",
        "found_abut": fa_k,
        "total_marks": len(rows),
        "total_steel_kg_per_abutment": round(tot_kg, 2),
        "total_unfactored_steel_kg_per_abutment": round(tot_kg, 2),
        "bars": rows,
        "schedule": rows,
    }


def build_pile_abutment_3d_rebar_cage(spec: dict[str, Any]) -> dict[str, Any]:
    """Generate 100% 2D-synced 3D Foundation (Full-Length Piles / Open / Well) + Wall Abutment + Return Wall + Dirt Wall Cage (0 protrusions!)."""
    Lx = float(spec["L_pcap_LL"])
    Wy = float(spec["W_pcap_TT"])
    Dc = float(spec["D_pcap"])
    Dp = float(spec["D_pile"])
    Sp_x = float(spec.get("S_pile_long") or spec["S_pile"])
    Sp_y = float(spec.get("S_pile_trans") or spec["S_pile"])
    Npx, Npy = int(spec["N_px"]), int(spec["N_py"])
    T_s = float(spec["T_stem"])
    H_s = float(spec["H_stem"])
    W_a = float(spec["W_abut"])
    W_c = float(spec["W_cap"])
    H_c = float(spec["H_cap"])
    T_d = float(spec["T_dirt"])
    H_d = float(spec["H_dirt"])
    T_r = float(spec["T_ret"])
    L_r = float(spec.get("L_ret_on_cap") or spec["L_ret"])
    x_sc = float(spec.get("stem_x_off") or 0.0)
    cp = float(spec["cov_pcap"])
    cw = float(spec["cov_wall"])
    fa_kind = str(spec.get("found_abut") or "pile").lower()
    ftg_prof = str(spec.get("footing_profile") or "sloped").lower()
    edge_ratio = float(spec.get("footing_edge_ratio") or 0.50)
    collar_mm = float(spec.get("footing_collar_mm") or 220.0)
    n_sf_3d = max(2, int(spec.get("n_side_face") or 5))

    # Full foundation embedment depth (NEVER truncated to 4500mm! #23)
    L_sub_full = float(spec.get("well_len") or 16000.0) if fa_kind == "well" else (float(spec["L_pile"]) if fa_kind == "pile" else 0.0)

    # Centered dual-pitch pile coordinates (handles Npx==1 / Npy==1!)
    pile_xs = [(-0.5 * (Npx - 1) * Sp_x + ix * Sp_x) if Npx > 1 else 0.0 for ix in range(Npx)]
    pile_ys = [(-0.5 * (Npy - 1) * Sp_y + iy * Sp_y) if Npy > 1 else 0.0 for iy in range(Npy)]
    n_wells_3d = max(1, int(spec.get("n_wells") or 1))
    well_cc_3d = float(spec.get("well_cc") or 0.0)
    well_ys = [(-0.5 * (n_wells_3d - 1) * well_cc_3d + iw * well_cc_3d) if n_wells_3d > 1 else 0.0 for iw in range(n_wells_3d)]

    is_taper_open = (fa_kind in ("open", "raft")) and (ftg_prof != "flat")
    D_edge_3d = Dc * edge_ratio if is_taper_open else Dc
    x_top_l = max(-Lx * 0.5 + 150.0, x_sc - 0.5 * T_s - collar_mm)
    x_top_r = min(Lx * 0.5 - 150.0, x_sc + 0.5 * T_s + collar_mm)

    def _cap_top_z(xm: float) -> float:
        if not is_taper_open:
            return Dc
        if x_top_l <= xm <= x_top_r:
            return Dc
        if ftg_prof == "stepped":
            return D_edge_3d
        if xm < x_top_l:
            t = min(1.0, max(0.0, (x_top_l - xm) / max(1.0, x_top_l - (-Lx * 0.5))))
        else:
            t = min(1.0, max(0.0, (xm - x_top_r) / max(1.0, Lx * 0.5 - x_top_r)))
        return Dc - t * (Dc - D_edge_3d)

    groups: dict[str, dict[str, Any]] = {}

    def _add(mk: str, pts: list[tuple[float, float, float]], dia: int, color: str, layer: str = "REBAR_MAIN"):
        if mk not in groups:
            groups[mk] = {"mark": mk, "layer": layer, "dia_mm": dia, "color": color, "polylines_raw_mm": []}
        groups[mk]["polylines_raw_mm"].append([(round(p[0], 1), round(p[1], 1), round(p[2], 1)) for p in pts])

    # Coordinate convention: X = L-L (-Lx/2..+Lx/2), Y = T-T (-Wy/2..+Wy/2), Z = 0 at Cap Bottom
    # 1. Foundation Cap / Footing Bottom & Top Mats (PC1..PC4) + Synced Side Perimeter Ties (PC5)
    x0, x1 = -Lx * 0.5 + cp, Lx * 0.5 - cp
    y0, y1 = -Wy * 0.5 + cp, Wy * 0.5 - cp
    zb = cp + 20.0
    zt_edge = max(zb + 120.0, D_edge_3d - cp - 20.0)
    zt_full = max(zb + 120.0, Dc - cp - 20.0)

    n_by = max(6, int(Wy // 450))
    for i in range(n_by):
        yy = y0 + i * (y1 - y0) / max(1, n_by - 1)
        _add("PC1", [(x0, yy, zt_edge - 60.0), (x0, yy, zb), (x1, yy, zb), (x1, yy, zt_edge - 60.0)], 25, "#dc2626")
        if is_taper_open and ftg_prof == "stepped":
            _add("PC3", [(x0, yy, zb + 60.0), (x0, yy, zt_edge), (x_top_l + cp, yy, zt_edge), (x_top_l + cp, yy, zt_full), (x_top_r - cp, yy, zt_full), (x_top_r - cp, yy, zt_edge), (x1, yy, zt_edge), (x1, yy, zb + 60.0)], 16, "#2563eb")
        elif is_taper_open:
            _add("PC3", [(x0, yy, zb + 60.0), (x0, yy, zt_edge), (x_top_l, yy, zt_full), (x_top_r, yy, zt_full), (x1, yy, zt_edge), (x1, yy, zb + 60.0)], 16, "#2563eb")
        else:
            _add("PC3", [(x0, yy, zb + 60.0), (x0, yy, zt_full), (x1, yy, zt_full), (x1, yy, zb + 60.0)], 16, "#2563eb")
    n_bx = max(6, int(Lx // 450))
    for i in range(n_bx):
        xx = x0 + i * (x1 - x0) / max(1, n_bx - 1)
        zt_xx = max(zb + 100.0, _cap_top_z(xx) - cp - 44.0)
        _add("PC2", [(xx, y0, min(zt_edge, zt_xx) - 60.0), (xx, y0, zb + 24.0), (xx, y1, zb + 24.0), (xx, y1, min(zt_edge, zt_xx) - 60.0)], 16, "#ea580c")
        _add("PC4", [(xx, y0, zb + 80.0), (xx, y0, zt_xx), (xx, y1, zt_xx), (xx, y1, zb + 80.0)], 16, "#3b82f6")
    # Synced PC5 rings matching BBS & 2D count!
    for k in range(n_sf_3d):
        zp = zb + 80.0 + k * max(40.0, (zt_edge - zb - 160.0)) / max(1, n_sf_3d - 1)
        _add("PC5", [(x0, y0, zp), (x1, y0, zp), (x1, y1, zp), (x0, y1, zp), (x0, y0, zp)], 16, "#0284c7", "REBAR_STIRRUP")

    # 2. Foundation Below Cap: Full-Length Bored Piles (PC6..PC8) | Double-Face Well (PC6..PC8) | Open Starters (PC6)
    if fa_kind == "pile":
        r_cage = Dp * 0.5 - float(spec["cov_pile"]) - 15.0
        n_pv = max(12, int(spec.get("n_pile_vert") or 20))
        d_pv = int(spec.get("d_pile_vert") or 25)
        z_p_top = min(Dc - cp - 30.0, max(Dc * 0.60, min(1050.0, Dc - cp - 30.0)))
        for px in pile_xs:
            for py in pile_ys:
                hook_in_len = max(240.0, 12.0 * float(d_pv))  # K-250: >= 12d full anchorage bent radially INWARD!
                for bi in range(n_pv):
                    ang = bi * (2.0 * math.pi / float(n_pv))
                    bx = px + r_cage * math.cos(ang)
                    by = py + r_cage * math.sin(ang)
                    # K-250: Bend starter hook radially INWARD inside pile core/cap (NEVER outward clipped!)
                    hx = max(x0, min(x1, px + (r_cage - hook_in_len) * math.cos(ang)))
                    hy = max(y0, min(y1, py + (r_cage - hook_in_len) * math.sin(ang)))
                    _add("PC6", [(bx, by, -L_sub_full + 75.0), (bx, by, z_p_top), (hx, hy, z_p_top)], d_pv, "#b91c1c")
                end_z = min(3000.0, L_sub_full * 0.35)
                z_end_rings = [(-250.0 - k * (end_z - 350.0) / 3.0) for k in range(4)] + [(-L_sub_full + 250.0 + k * (end_z - 350.0) / 2.0) for k in range(3)]
                for zp in z_end_rings:
                    ring = [(px + r_cage * math.cos(k * math.pi / 8.0), py + r_cage * math.sin(k * math.pi / 8.0), zp) for k in range(17)]
                    _add("PC7", ring, 12, "#059669", "REBAR_STIRRUP")
                mid_span = max(0.0, L_sub_full - 2.0 * end_z)
                n_mid_vis = max(4, min(12, int(mid_span // 1500) + 2))
                for k in range(n_mid_vis):
                    zp = -end_z - (k + 0.5) * mid_span / float(n_mid_vis) if mid_span > 50.0 else (-0.5 * L_sub_full)
                    ring = [(px + r_cage * math.cos(s * math.pi / 8.0), py + r_cage * math.sin(s * math.pi / 8.0), zp) for s in range(17)]
                    _add("PC8", ring, 10, "#10b981", "REBAR_STIRRUP")
    elif fa_kind == "well":
        r_wo = 0.5 * float(spec.get("well_outer_d") or 5500.0)
        r_wi = 0.5 * float(spec.get("well_inner_d") or 3900.0)
        cov_w = float(spec["cov_pile"]) + 20.0
        r_out_b = max(r_wi + 100.0, r_wo - cov_w)
        r_in_b = min(r_out_b - 80.0, r_wi + cov_w)
        curb_h = min(L_sub_full * 0.25, max(1800.0, (r_wo - r_wi) * 1.35))
        for wy_c in well_ys:
            for bi in range(20):
                ang = bi * (2.0 * math.pi / 20.0)
                ca, sa = math.cos(ang), math.sin(ang)
                _add("PC6", [(r_out_b * ca, wy_c + r_out_b * sa, -L_sub_full + 100.0), (r_out_b * ca, wy_c + r_out_b * sa, Dc - cp - 30.0)], 20, "#b91c1c")
                _add("PC6", [(r_in_b * ca, wy_c + r_in_b * sa, -L_sub_full + curb_h), (r_in_b * ca, wy_c + r_in_b * sa, Dc - cp - 30.0)], 20, "#b91c1c")
                _add("PC8", [(r_out_b * ca, wy_c + r_out_b * sa, -L_sub_full + 120.0), (r_in_b * ca, wy_c + r_in_b * sa, -L_sub_full + curb_h)], 16, "#ea580c")
            n_h_vis = max(6, min(14, int(L_sub_full // 1800) + 2))
            for ih in range(n_h_vis):
                zp = -400.0 - ih * (L_sub_full - curb_h - 500.0) / max(1, n_h_vis - 1)
                ring_o = [(r_out_b * math.cos(k * math.pi / 12.0), wy_c + r_out_b * math.sin(k * math.pi / 12.0), zp) for k in range(25)]
                ring_i = [(r_in_b * math.cos(k * math.pi / 12.0), wy_c + r_in_b * math.sin(k * math.pi / 12.0), zp) for k in range(25)]
                _add("PC7", ring_o, 12, "#059669", "REBAR_STIRRUP")
                _add("PC7", ring_i, 12, "#059669", "REBAR_STIRRUP")

    # 3. Wall-Type Abutment Stem Verticals (W1/W2) & Horizontals (W3/W4) — shifted by x_sc so Return Walls sit INSIDE cap!
    xs_e, xs_o = x_sc - T_s * 0.5 + cw, x_sc + T_s * 0.5 - cw
    ya0, ya1 = -W_a * 0.5 + cw, W_a * 0.5 - cw
    z_top_stem = Dc + H_s
    for i in range(max(10, int(W_a // 400))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(10, int(W_a // 400)) - 1)
        hk_e = max(x0, xs_e - 300.0)
        hk_o = min(x1, xs_o + 300.0)
        _add("W1", [(hk_e, yy, zb + 60.0), (xs_e, yy, zb + 60.0), (xs_e, yy, z_top_stem + H_c - cw)], 25, "#dc2626")
        _add("W2", [(hk_o, yy, zb + 60.0), (xs_o, yy, zb + 60.0), (xs_o, yy, z_top_stem + H_c - cw)], 16, "#ea580c")
    for k in range(max(8, int(H_s // 400))):
        zz = Dc + 150.0 + k * (H_s - 300.0) / max(1, max(8, int(H_s // 400)) - 1)
        _add("W3", [(xs_e, ya0, zz), (xs_e, ya1, zz)], 16, "#0284c7", "REBAR_STIRRUP")
        _add("W4", [(xs_o, ya0, zz), (xs_o, ya1, zz)], 16, "#0ea5e9", "REBAR_STIRRUP")

    # 4. Flared Abutment Cap (W16) + Dirt Wall (W7, W9) + Solid Return Walls (W24..W26) + Diagonal Haunch Bars (W29)!
    xc0, xc1 = x_sc - W_c * 0.5 + cw, x_sc + W_c * 0.5 - cw
    zc0, zc1 = z_top_stem + cw, z_top_stem + H_c - cw
    for i in range(max(8, int(W_a // 500))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(8, int(W_a // 500)) - 1)
        _add("W16", [(xs_e, yy, zc0), (xs_o, yy, zc0), (xc1, yy, zc0 + 240.0), (xc1, yy, zc1), (xc0, yy, zc1), (xc0, yy, zc0 + 240.0), (xs_e, yy, zc0)], 12, "#9333ea", "REBAR_STIRRUP")
    # Dirt Wall rising from earth edge of cap
    xd0, xd1 = xc0, xc0 + T_d - 2 * cw
    zd_top = z_top_stem + H_c + H_d - cw
    for i in range(max(8, int(W_a // 500))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(8, int(W_a // 500)) - 1)
        _add("W7", [(xd0, yy, zc0), (xd0, yy, zd_top)], 16, "#16a34a")
        _add("W9", [(xd1, yy, zc0), (xd1, yy, zd_top)], 12, "#22c55e")
    # Solid Return Walls on BOTH ends (extending into earth side -X, strictly INSIDE pile cap!) + Haunch Bars W29
    xr_end = max(-Lx * 0.5 + cp, x_sc - T_s * 0.5 - L_r + cw)
    for sgn in (-1.0, 1.0):
        yr_out = sgn * (W_a * 0.5 - cw)
        yr_in = sgn * (W_a * 0.5 - T_r + cw)
        for k in range(6):
            xr = (x_sc - T_s * 0.5) - k * max(0.0, (x_sc - T_s * 0.5) - xr_end) / 5.0
            _add("W24", [(xr, yr_in, Dc + 60.0), (xr, yr_in, zd_top)], 12, "#d97706")
            _add("W25", [(xr, yr_out, Dc + 60.0), (xr, yr_out, zd_top)], 12, "#f59e0b")
        for k in range(6):
            zz = Dc + 250.0 + k * (H_s + H_c + H_d - 450.0) / 5.0
            _add("W26", [(xr_end, yr_in, zz), (xs_o, yr_in, zz)], 16, "#7c3aed", "REBAR_STIRRUP")
            _add("W29", [(max(xr_end, xs_e - 450.0), yr_in, zz), (xs_e, yr_in - sgn * 450.0, zz)], 12, "#db2777", "REBAR_STIRRUP")

    # Exact 3D Concrete Containment Audit (Full Piles / Twin Wells / Tapered Open Footing + Eccentric Stem + Cap + Dirt + Return Walls!)
    protrusions = 0
    for mk, g in groups.items():
        for poly in g["polylines_raw_mm"]:
            for (x, y, z) in poly:
                if z < -L_sub_full - 1.0 or z > z_top_stem + H_c + H_d + 1.0:
                    protrusions += 1
                elif z < -1.0:
                    if fa_kind == "well":
                        r_wo = 0.5 * float(spec.get("well_outer_d") or 5500.0)
                        if not any(math.hypot(x, y - wy_c) <= r_wo + 1.0 for wy_c in well_ys):
                            protrusions += 1
                    elif fa_kind == "pile":
                        in_pile = any(
                            math.hypot(x - px_c, y - py_c) <= Dp * 0.5 + 1.0
                            for px_c in pile_xs for py_c in pile_ys
                        )
                        if not in_pile:
                            protrusions += 1
                    else:
                        protrusions += 1
                elif z <= Dc + 1.0:
                    if fa_kind == "well":
                        r_wo_c = 0.5 * float(spec.get("well_outer_d") or 5500.0)
                        if not (any(math.hypot(x, y - wy_c) <= r_wo_c + 1.0 for wy_c in well_ys) or (abs(x) <= Lx * 0.5 + 1.0 and abs(y) <= Wy * 0.5 + 1.0)):
                            protrusions += 1
                    elif abs(x) > Lx * 0.5 + 1.0 or abs(y) > Wy * 0.5 + 1.0 or z > _cap_top_z(x) + 1.0:
                        protrusions += 1
                else:
                    xr_loc = x - x_sc
                    in_stem = abs(xr_loc) <= T_s * 0.5 + 1.0 and abs(y) <= W_a * 0.5 + 1.0 and z <= z_top_stem + H_c + 1.0
                    in_cap = abs(xr_loc) <= W_c * 0.5 + 1.0 and abs(y) <= W_a * 0.5 + 1.0 and z_top_stem - 1.0 <= z <= z_top_stem + H_c + 1.0
                    in_dirt = (-W_c * 0.5 - 1.0 <= xr_loc <= -W_c * 0.5 + T_d + 1.0) and abs(y) <= W_a * 0.5 + 1.0
                    in_ret = (-T_s * 0.5 - L_r - 1.0 <= xr_loc <= T_s * 0.5 + 1.0) and (W_a * 0.5 - T_r - 1.0 <= abs(y) <= W_a * 0.5 + 1.0)
                    dx_h = -T_s * 0.5 - xr_loc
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
        "bounds_mm": {"W": Wy, "L": Lx, "H": Dc + H_s + H_c + H_d + L_sub_full},
    }


def _draw_broken_pcc_ab(
    msp,
    x0: float,
    x1: float,
    y_top: float,
    h_pcc: float,
    gaps: list[tuple[float, float]],
) -> None:
    """Draw PCC blinding strip cleanly BROKEN around piles / well shafts."""
    if x1 <= x0:
        return
    clean_gaps = sorted((max(x0, g0), min(x1, g1)) for g0, g1 in gaps if g1 > x0 and g0 < x1)
    segs: list[tuple[float, float]] = []
    cur = x0
    for g0, g1 in clean_gaps:
        if g0 > cur + 0.4:
            segs.append((cur, g0))
        cur = max(cur, g1)
    if x1 > cur + 0.4:
        segs.append((cur, x1))
    for s0, s1 in segs:
        cad_rect(msp, s0, y_top - h_pcc, s1 - s0, h_pcc, layer="CONC_HIDDEN")


def generate_sheet_01_pile_cap(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    fa_kind = str(spec.get("found_abut") or "pile").lower()
    ftg_prof = str(spec.get("footing_profile") or "sloped").lower()
    edge_ratio = float(spec.get("footing_edge_ratio") or 0.50)
    collar_mm = float(spec.get("footing_collar_mm") or 220.0)
    is_open = fa_kind in ("open", "raft")
    is_well = fa_kind == "well"
    n_wells = max(1, int(spec.get("n_wells") or 1))
    well_od = float(spec.get("well_outer_d") or 5500.0)
    well_id = float(spec.get("well_inner_d") or 3900.0)
    well_cc = float(spec.get("well_cc") or 0.0)
    well_len = float(spec.get("well_len") or 16000.0)
    n_sf = max(2, int(spec.get("n_side_face") or 4))

    Lx, Wy, Dc = float(spec["L_pcap_LL"]), float(spec["W_pcap_TT"]), float(spec["D_pcap"])
    Dp = float(spec["D_pile"])
    Sp_x = float(spec.get("S_pile_long") or spec["S_pile"])
    Sp_y = float(spec.get("S_pile_trans") or spec["S_pile"])
    Npx, Npy = int(spec["N_px"]), int(spec["N_py"])
    L_pile = float(spec["L_pile"])
    x_sc = float(spec.get("stem_x_off") or 0.0)

    max_ll = max(Lx, well_od if is_well else 0.0)
    max_tt = max(Wy, ((n_wells - 1) * well_cc + well_od) if is_well else 0.0)
    sc = min(118.0 / max(1.0, max_ll), 168.0 / max(1.0, max_tt), 32.0 / max(1.0, Dc))
    scale_den = max(20, int(round((1.0 / max(1e-6, sc)) / 5.0) * 5))
    scale_lbl = f"1:{scale_den}"
    cov_sc = max(1.8, float(spec["cov_pcap"]) * sc)

    if is_open:
        sh1_title = f"ABUTMENT {fa_kind.upper()} FOOTING ({ftg_prof.upper()}) — ELEVATIONS, PLANS & SCHEDULE"
        sh1_sub = f"FOOTING {int(Lx)}x{int(Wy)}x{int(Dc)}mm ({ftg_prof.upper()}) · STEM {int(spec['T_stem'])}mm"
    elif is_well:
        w_cnt = f"{n_wells}x " if n_wells >= 2 else ""
        sh1_title = f"ABUTMENT WELL CAISSON ({w_cnt}{int(well_od)} DIA) & WELL CAP — REINF. DETAILS"
        sh1_sub = f"WELL O.D. {int(well_od)} / I.D. {int(well_id)} / Df={int(well_len)}mm · CAP {int(Lx)}x{int(Wy)}x{int(Dc)}mm"
    else:
        sh1_title = "ABUTMENT BORED PILES & PILE CAP — ELEVATIONS, REINF. PLANS & SCHEDULE"
        sh1_sub = f"{Npx}x{Npy}={spec['n_piles']} PILES ({int(Dp)} DIA, L={int(L_pile)}mm @ {int(Sp_x)}/{int(Sp_y)} C/C) · CAP {int(Lx)}x{int(Wy)}x{int(Dc)}mm"

    draw_a1_border_and_titleblock(
        msp,
        title=sh1_title,
        subtitle=sh1_sub,
        dwg_no="AIC/AB-02/SH-01",
        scale_txt=f"{scale_lbl} / 1:50 / 1:25",
        sheet_meta=f"M{spec['fck']} · {spec['grade_steel']} · COVER PILE/WELL {int(spec['cov_pile'])}mm / CAP {int(spec['cov_pcap'])}mm · IRC:78",
        project_title="SHARED SUBSTRUCTURE — WALL ABUTMENT FOUNDATION",
    )

    pile_dx_s = [((-0.5 * (Npx - 1) * Sp_x + ix * Sp_x) * sc if Npx > 1 else 0.0) for ix in range(Npx)]
    pile_dy_s = [((-0.5 * (Npy - 1) * Sp_y + iy * Sp_y) * sc if Npy > 1 else 0.0) for iy in range(Npy)]
    well_dy_s = [((-0.5 * (n_wells - 1) * well_cc + iw * well_cc) * sc if n_wells > 1 else 0.0) for iw in range(n_wells)]
    w_out_true, w_in_true = well_od * sc, well_id * sc

    # --- VIEW 1 (TOP-LEFT): ELEVATION ALONG L-L AXIS ---
    ex0, ey0 = 46.0, 488.0
    ew, eh = Lx * sc, Dc * sc
    st_w = float(spec["T_stem"]) * sc
    stem_cx_v1 = ex0 + 0.5 * ew + x_sc * sc
    stem_x0_v1 = max(ex0 + 2.0, min(ex0 + ew - st_w - 2.0, stem_cx_v1 - 0.5 * st_w))

    is_taper = is_open and ftg_prof != "flat"
    eh_e = max(6.0, eh * edge_ratio) if is_taper else eh
    col_s = min(max(2.0, collar_mm * sc), 6.0)
    xl_c = max(ex0 + 3.0, stem_x0_v1 - col_s)
    xr_c = min(ex0 + ew - 3.0, stem_x0_v1 + st_w + col_s)
    if is_taper and ftg_prof == "stepped":
        cad_pl(msp, [
            (ex0, ey0), (ex0 + ew, ey0), (ex0 + ew, ey0 + eh_e), (xr_c, ey0 + eh_e),
            (xr_c, ey0 + eh), (xl_c, ey0 + eh), (xl_c, ey0 + eh_e), (ex0, ey0 + eh_e),
        ], layer="CONC_OUTLINE", close=True)
    elif is_taper:
        cad_pl(msp, [
            (ex0, ey0), (ex0 + ew, ey0), (ex0 + ew, ey0 + eh_e), (xr_c, ey0 + eh),
            (xl_c, ey0 + eh), (ex0, ey0 + eh_e),
        ], layer="CONC_OUTLINE", close=True)
    else:
        cad_rect(msp, ex0, ey0, ew, eh, layer="CONC_OUTLINE")

    # Wall Abutment stem stub shifted by stem_x_off so return wall sits INSIDE cap (#21)
    cad_rect(msp, stem_x0_v1, ey0 + eh, st_w, 26.0, layer="CONC_OUTLINE")
    # Abutment Stem Starter Dowels anchored cleanly into pile cap / footing bottom mat (matching General Note 4! #24)
    c_in = max(1.6, min(cov_sc, 2.8))
    y_bot1 = ey0 + c_in
    y_top_e1 = ey0 + eh_e - c_in
    y_top_p1 = ey0 + eh - c_in
    for sx_st, hk_dir in ((stem_x0_v1 + 1.8, -5.5), (stem_x0_v1 + st_w - 1.8, 5.5)):
        hx_end = max(ex0 + c_in + 1.0, min(ex0 + ew - c_in - 1.0, sx_st + hk_dir))
        cad_pl(msp, [(hx_end, y_bot1 + 1.4), (sx_st, y_bot1 + 1.4), (sx_st, ey0 + eh + 24.0)], layer="REBAR_MAIN")

    p_stub_h = 46.0
    if is_well:
        wx_l = ex0 + 0.5 * (ew - w_out_true)
        wx_r = wx_l + w_out_true
        wi_l = ex0 + 0.5 * (ew - w_in_true)
        wi_r = wi_l + w_in_true
        _draw_broken_pcc_ab(msp, ex0 - 2.0, ex0 + ew + 2.0, ey0, 2.5, [(wx_l, wx_r)])
        curb_s = min(14.0, max(7.0, (w_out_true - w_in_true) * 0.68))
        st_ws = max(2.4, 0.5 * (w_out_true - w_in_true))
        cad_pl(msp, [(wx_l, ey0), (wx_l, ey0 - p_stub_h), (wx_r, ey0 - p_stub_h), (wx_r, ey0)], layer="CONC_OUTLINE")
        cad_pl(msp, [(wx_l + 1.2, ey0 - p_stub_h), (wi_l, ey0 - p_stub_h + curb_s), (wi_l, ey0)], layer="CONC_HIDDEN")
        cad_pl(msp, [(wx_r - 1.2, ey0 - p_stub_h), (wi_r, ey0 - p_stub_h + curb_s), (wi_r, ey0)], layer="CONC_HIDDEN")
        cad_jagged_break_line(msp, wx_l - 2.0, ey0 - p_stub_h * 0.48, wx_r + 2.0, ey0 - p_stub_h * 0.48, layer="CONC_OUTLINE")
        for xb_w in (wx_l + 0.22 * st_ws, wi_l - 0.22 * st_ws, wi_r + 0.22 * st_ws, wx_r - 0.22 * st_ws):
            cad_line(msp, xb_w, ey0 - p_stub_h + 2.5, xb_w, ey0 + eh - c_in, layer="REBAR_MAIN")
        cad_line(msp, ex0 + 0.5 * ew, ey0 - p_stub_h - 4.0, ex0 + 0.5 * ew, ey0 + eh + 28.0, layer="CENTERLINE")
        cad_dim_v(msp, ey0 - p_stub_h, ey0, ex0 - 11.0, min(ex0, wx_l), f"Df={int(well_len)}", left=True, style="AIC_DIM_SM")
    elif not is_open:
        pw = Dp * sc
        p_gaps_ll = [(ex0 + 0.5 * ew + dx - pw * 0.5, ex0 + 0.5 * ew + dx + pw * 0.5) for dx in pile_dx_s]
        _draw_broken_pcc_ab(msp, ex0 - 2.0, ex0 + ew + 2.0, ey0, 2.5, p_gaps_ll)
        anch_h_s = min(eh - c_in - 1.2, max(eh * 0.65, 1000.0 * sc))
        # K-250: True scaled world-mm 75mm pile head embedment (IS:2911 Cl. 6.12.7 / IRC:78 Cl. 709.5.2)
        embed_mm_ab = float(spec.get("pile_embed_mm") or 75.0)
        embed_s_ab = embed_mm_ab * sc
        b_off_ab = max(1.4, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc)
        hook_in_ab = min(b_off_ab * 0.82, max(2.4, 12.0 * float(spec["d_pile_vert"]) * sc))
        for dx in pile_dx_s:
            pcx = ex0 + 0.5 * ew + dx
            cad_pl(msp, [(pcx - pw * 0.5, ey0 - p_stub_h), (pcx - pw * 0.5, ey0 + embed_s_ab), (pcx + pw * 0.5, ey0 + embed_s_ab), (pcx + pw * 0.5, ey0 - p_stub_h)], layer="CONC_OUTLINE")
            cad_line(msp, pcx - pw * 0.5, ey0 + embed_s_ab, pcx + pw * 0.5, ey0 + embed_s_ab, layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, pcx - pw * 0.60, ey0 - p_stub_h, pcx + pw * 0.60, ey0 - p_stub_h, layer="CONC_OUTLINE")
            cad_line(msp, pcx, ey0 - p_stub_h - 4.0, pcx, ey0 + eh + 8.0, layer="CENTERLINE")
            # K-250: Pile starter bars bent radially INWARD >= 12d inside pile core/cap (NEVER outward clipped!)
            cad_pl(msp, [(pcx - b_off_ab, ey0 - p_stub_h + 2.0), (pcx - b_off_ab, ey0 + anch_h_s), (pcx - b_off_ab + hook_in_ab, ey0 + anch_h_s)], layer="REBAR_MAIN")
            cad_pl(msp, [(pcx + b_off_ab, ey0 - p_stub_h + 2.0), (pcx + b_off_ab, ey0 + anch_h_s), (pcx + b_off_ab - hook_in_ab, ey0 + anch_h_s)], layer="REBAR_MAIN")
        if pile_dx_s:
            pcx_em = ex0 + 0.5 * ew + pile_dx_s[-1]
            cad_leader_arrow(
                msp, pcx_em + pw * 0.5, ey0 + embed_s_ab,
                min(ex0 + ew + 6.0, 178.0), ey0 - 8.0, min(ex0 + ew + 10.0, 182.0),
                [f"{int(embed_mm_ab)}mm PILE EMBED.", "INTO CAP"], h=1.18,
            )
        cad_dim_v(msp, ey0 - p_stub_h, ey0, ex0 - 11.0, ex0, f"L={int(L_pile)}", left=True, style="AIC_DIM_SM")
    else:
        cad_rect(msp, ex0 - 2.0, ey0 - 2.5, ew + 4.0, 2.5, layer="CONC_HIDDEN")

    # Cap/Footing Bottom (PC1), Profile-Conforming Top (PC3), and Synced Side-Face Dots (PC5)
    cad_pl(msp, [(ex0 + c_in, max(y_bot1 + 1.5, y_top_e1 - 1.2)), (ex0 + c_in, y_bot1), (ex0 + ew - c_in, y_bot1), (ex0 + ew - c_in, max(y_bot1 + 1.5, y_top_e1 - 1.2))], layer="REBAR_MAIN")
    x_tm_l, x_tm_r = ex0 + c_in + 1.2, ex0 + ew - c_in - 1.2
    if is_taper and ftg_prof == "stepped":
        cad_pl(msp, [(x_tm_l, y_bot1 + 1.5), (x_tm_l, y_top_e1), (xl_c + c_in, y_top_e1), (xl_c + c_in, y_top_p1), (xr_c - c_in, y_top_p1), (xr_c - c_in, y_top_e1), (x_tm_r, y_top_e1), (x_tm_r, y_bot1 + 1.5)], layer="REBAR_MAIN")
    elif is_taper:
        cad_pl(msp, [(x_tm_l, y_bot1 + 1.5), (x_tm_l, y_top_e1), (xl_c + 0.5 * c_in, y_top_p1), (xr_c - 0.5 * c_in, y_top_p1), (x_tm_r, y_top_e1), (x_tm_r, y_bot1 + 1.5)], layer="REBAR_MAIN")
    else:
        cad_pl(msp, [(x_tm_l, y_bot1 + 1.5), (x_tm_l, y_top_p1), (x_tm_r, y_top_p1), (x_tm_r, y_bot1 + 1.5)], layer="REBAR_MAIN")
    y_sf0 = y_bot1 + 1.8
    y_sf1 = max(y_sf0 + 2.0, y_top_e1 - 1.8)
    for k_sf in range(n_sf):
        y_sf = y_sf0 + k_sf * (y_sf1 - y_sf0) / max(1, n_sf - 1)
        cad_dot(msp, ex0 + c_in + 1.4, y_sf, r=0.55, layer="REBAR_STIRRUP")
        cad_dot(msp, ex0 + ew - c_in - 1.4, y_sf, r=0.55, layer="REBAR_STIRRUP")
    y_sf_mid = y_sf0 + 0.5 * (y_sf1 - y_sf0)

    cad_dim_h(msp, ex0, ex0 + ew, ey0 + eh + 36.0, ey0 + eh, f"{int(Lx)}")
    cad_dim_v(msp, ey0, ey0 + eh, ex0 - 11.0, ex0, f"{int(Dc)}", left=True)
    # Guard Bubble (PC1) cleanly inside cap even when N_px == 1 (#24)
    if is_open or is_well or Npx <= 1:
        x_gap_ll = ex0 + ew * 0.26
    else:
        x_gap_ll = max(ex0 + 8.0, min(ex0 + ew - 8.0, ex0 + 0.5 * ew + 0.5 * (pile_dx_s[0] + pile_dx_s[1])))
    cad_callout_bubble(msp, "PC1", x_gap_ll, ey0 - 15.0, x_gap_ll, y_bot1, r=2.9)
    cad_callout_bubble(msp, "PC3", ex0 + ew * 0.25, ey0 + eh + 14.0, ex0 + ew * 0.25, y_top_e1, r=2.9)
    cad_callout_bubble(msp, "PC5", min(ex0 + ew + 11.0, 184.0), y_sf_mid, ex0 + ew - c_in - 1.4, y_sf_mid, r=2.8)
    cad_title_underlined(msp, "ELEVATION ALONG L-L AXIS (SECTION B-B)", f"({fa_kind.upper()} · SCALE {scale_lbl})", ex0 + ew * 0.5, ey0 - 60.0, h=1.80)

    # --- VIEW 2 (TOP-MID): ELEVATION ALONG T-T AXIS ---
    tx0, ty0 = 212.0, 488.0
    tw = Wy * sc
    cad_rect(msp, tx0, ty0, tw, eh, layer="CONC_OUTLINE")
    w_ab_s = min(tw - 4.0, float(spec["W_abut"]) * sc)
    ab_off_t = 0.5 * (tw - w_ab_s)
    cad_rect(msp, tx0 + ab_off_t, ty0 + eh, w_ab_s, 26.0, layer="CONC_OUTLINE")
    # Stem starter dowels in T-T elevation too (#24)!
    for k_st in range(5):
        xs_t = tx0 + ab_off_t + 2.5 + k_st * max(4.0, w_ab_s - 5.0) / 4.0
        hk_t = -4.0 if k_st < 2 else 4.0
        cad_pl(msp, [(xs_t + hk_t, ty0 + c_in + 1.4), (xs_t, ty0 + c_in + 1.4), (xs_t, ty0 + eh + 24.0)], layer="REBAR_MAIN")

    if is_well:
        w_gaps_tt = [(tx0 + 0.5 * tw + wy_s - 0.5 * w_out_true, tx0 + 0.5 * tw + wy_s + 0.5 * w_out_true) for wy_s in well_dy_s]
        _draw_broken_pcc_ab(msp, tx0 - 2.0, tx0 + tw + 2.0, ty0, 2.5, w_gaps_tt)
        curb_s = min(14.0, max(7.0, (w_out_true - w_in_true) * 0.68))
        st_ws = max(2.4, 0.5 * (w_out_true - w_in_true))
        for wy_s in well_dy_s:
            wcx = tx0 + 0.5 * tw + wy_s
            wx_l, wx_r = wcx - 0.5 * w_out_true, wcx + 0.5 * w_out_true
            wi_l, wi_r = wcx - 0.5 * w_in_true, wcx + 0.5 * w_in_true
            cad_pl(msp, [(wx_l, ty0), (wx_l, ty0 - p_stub_h), (wx_r, ty0 - p_stub_h), (wx_r, ty0)], layer="CONC_OUTLINE")
            cad_pl(msp, [(wx_l + 1.2, ty0 - p_stub_h), (wi_l, ty0 - p_stub_h + curb_s), (wi_l, ty0)], layer="CONC_HIDDEN")
            cad_pl(msp, [(wx_r - 1.2, ty0 - p_stub_h), (wi_r, ty0 - p_stub_h + curb_s), (wi_r, ty0)], layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, wx_l - 2.0, ty0 - p_stub_h * 0.48, wx_r + 2.0, ty0 - p_stub_h * 0.48, layer="CONC_OUTLINE")
            for xb_w in (wx_l + 0.22 * st_ws, wi_l - 0.22 * st_ws, wi_r + 0.22 * st_ws, wx_r - 0.22 * st_ws):
                cad_line(msp, xb_w, ty0 - p_stub_h + 2.5, xb_w, ty0 + eh - c_in, layer="REBAR_MAIN")
            cad_line(msp, wcx, ty0 - p_stub_h - 4.0, wcx, ty0 + eh + 8.0, layer="CENTERLINE")
    elif not is_open:
        pw = Dp * sc
        p_gaps_tt = [(tx0 + 0.5 * tw + dy - pw * 0.5, tx0 + 0.5 * tw + dy + pw * 0.5) for dy in pile_dy_s]
        _draw_broken_pcc_ab(msp, tx0 - 2.0, tx0 + tw + 2.0, ty0, 2.5, p_gaps_tt)
        anch_h_s = min(eh - c_in - 1.2, max(eh * 0.65, 1000.0 * sc))
        embed_s_tt = float(spec.get("pile_embed_mm") or 75.0) * sc
        b_off_tt = max(1.4, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc)
        hook_in_tt = min(b_off_tt * 0.82, max(2.4, 12.0 * float(spec["d_pile_vert"]) * sc))
        for dy in pile_dy_s:
            pcx = tx0 + 0.5 * tw + dy
            cad_pl(msp, [(pcx - pw * 0.5, ty0 - p_stub_h), (pcx - pw * 0.5, ty0 + embed_s_tt), (pcx + pw * 0.5, ty0 + embed_s_tt), (pcx + pw * 0.5, ty0 - p_stub_h)], layer="CONC_OUTLINE")
            cad_line(msp, pcx - pw * 0.5, ty0 + embed_s_tt, pcx + pw * 0.5, ty0 + embed_s_tt, layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, pcx - pw * 0.60, ty0 - p_stub_h, pcx + pw * 0.60, ty0 - p_stub_h, layer="CONC_OUTLINE")
            cad_line(msp, pcx, ty0 - p_stub_h - 4.0, pcx, ty0 + eh + 8.0, layer="CENTERLINE")
            cad_pl(msp, [(pcx - b_off_tt, ty0 - p_stub_h + 2.0), (pcx - b_off_tt, ty0 + anch_h_s), (pcx - b_off_tt + hook_in_tt, ty0 + anch_h_s)], layer="REBAR_MAIN")
            cad_pl(msp, [(pcx + b_off_tt, ty0 - p_stub_h + 2.0), (pcx + b_off_tt, ty0 + anch_h_s), (pcx + b_off_tt - hook_in_tt, ty0 + anch_h_s)], layer="REBAR_MAIN")
    else:
        cad_rect(msp, tx0 - 2.0, ty0 - 2.5, tw + 4.0, 2.5, layer="CONC_HIDDEN")

    cad_pl(msp, [(tx0 + c_in, ty0 + eh - c_in - 1.2), (tx0 + c_in, ty0 + c_in), (tx0 + tw - c_in, ty0 + c_in), (tx0 + tw - c_in, ty0 + eh - c_in - 1.2)], layer="REBAR_MAIN")
    cad_pl(msp, [(tx0 + c_in + 1.2, ty0 + c_in + 1.5), (tx0 + c_in + 1.2, ty0 + eh - c_in), (tx0 + tw - c_in - 1.2, ty0 + eh - c_in), (tx0 + tw - c_in - 1.2, ty0 + c_in + 1.5)], layer="REBAR_MAIN")
    for k_sf in range(n_sf):
        y_sf = ty0 + c_in + 1.8 + k_sf * max(2.0, (eh - 2.0 * c_in - 3.6)) / max(1, n_sf - 1)
        cad_dot(msp, tx0 + c_in + 1.4, y_sf, r=0.55, layer="REBAR_STIRRUP")
        cad_dot(msp, tx0 + tw - c_in - 1.4, y_sf, r=0.55, layer="REBAR_STIRRUP")
    y_sf_mid2 = ty0 + 0.5 * eh
    cad_dim_h(msp, tx0, tx0 + tw, ty0 + eh + 36.0, ty0 + eh, f"{int(Wy)}")
    if is_open or is_well or Npy <= 1:
        x_gap_tt = tx0 + tw * 0.28
    else:
        x_gap_tt = max(tx0 + 10.0, min(tx0 + tw - 10.0, tx0 + 0.5 * tw + 0.5 * (pile_dy_s[0] + pile_dy_s[1])))
    cad_callout_bubble(msp, "PC2", x_gap_tt, ty0 - 15.0, x_gap_tt, ty0 + c_in, r=2.9)
    cad_callout_bubble(msp, "PC4", tx0 + tw + 12.0, ty0 + eh + 9.0, tx0 + tw - 8.0, ty0 + eh - c_in, r=2.9)
    cad_callout_bubble(msp, "PC5", tx0 + tw + 12.0, y_sf_mid2, tx0 + tw - c_in - 1.4, y_sf_mid2, r=2.8)
    cad_title_underlined(msp, "ELEVATION ALONG T-T AXIS (SECTION A-A)", f"(SCALE {scale_lbl})", tx0 + tw * 0.5, ty0 - 60.0, h=1.80)

    # --- VIEW 3 & 4 (BOTTOM-LEFT & MID): PLAN AT TOP + REINF. PLAN OF FOUNDATION ---
    fnd_plan_lbl = "WELL CAP" if is_well else ("FOOTING" if is_open else "PILE CAP (PC1)")
    for p_idx, (px0, ptitle, is_reinf) in enumerate((
        (52.0, f"PLAN AT TOP OF {fnd_plan_lbl}", False),
        (242.0, f"REINFORCEMENT PLAN OF {fnd_plan_lbl}", True),
    )):
        py0 = 152.0
        plw, plh = Lx * sc, Wy * sc
        cad_rect(msp, px0, py0, plw, plh, layer="CONC_OUTLINE")
        if is_well:
            r_wo, r_wi = 0.5 * w_out_true, 0.5 * w_in_true
            for wy_s in well_dy_s:
                wcy = py0 + 0.5 * plh + wy_s
                cad_circle(msp, px0 + 0.5 * plw, wcy, r=r_wo, layer="CONC_HIDDEN")
                cad_circle(msp, px0 + 0.5 * plw, wcy, r=r_wi, layer="CONC_HIDDEN")
        elif not is_open:
            for ix, dx in enumerate(pile_dx_s):
                cxp = px0 + 0.5 * plw + dx
                if not is_reinf:
                    cad_line(msp, cxp, py0 - 2.5, cxp, py0 + plh + 2.5, layer="CENTERLINE")
                for iy, dy in enumerate(pile_dy_s):
                    cyp = py0 + 0.5 * plh + dy
                    cad_circle(msp, cxp, cyp, r=Dp * 0.5 * sc, layer="CONC_HIDDEN")
                    if not is_reinf and ix == 0:
                        cad_line(msp, px0 - 2.5, cyp, px0 + plw + 2.5, cyp, layer="CENTERLINE")
        if not is_reinf:
            # Eccentric Abutment Stem + Return Walls strictly INSIDE the pile cap boundary (#21)!
            sx_pl = max(px0 + 2.0, min(px0 + plw - st_w - 2.0, px0 + 0.5 * plw + x_sc * sc - 0.5 * st_w))
            wy_ab_s = min(plh - 8.0, float(spec["W_abut"]) * sc)
            ay0_pl = py0 + 0.5 * (plh - wy_ab_s)
            cad_rect(msp, sx_pl, ay0_pl, st_w, wy_ab_s, layer="CONC_OUTLINE")
            rw_avail = max(3.0, sx_pl - (px0 + 1.8))
            rw_l = min(rw_avail, float(spec.get("L_ret_on_cap") or spec["L_ret"]) * sc)
            rw_t = max(2.2, float(spec["T_ret"]) * sc)
            cad_rect(msp, sx_pl - rw_l, ay0_pl, rw_l, rw_t, layer="CONC_OUTLINE")
            cad_rect(msp, sx_pl - rw_l, ay0_pl + wy_ab_s - rw_t, rw_l, rw_t, layer="CONC_OUTLINE")
            cad_line(msp, px0 + plw * 0.5, py0 - 6.0, px0 + plw * 0.5, py0 + plh + 6.0, layer="CENTERLINE")
            cad_cut_marker(msp, "A", px0 + plw * 0.5, py0 + plh + 5.0, py0 - 5.0, direction=1)
            cad_line(msp, px0 - 6.0, py0 + plh * 0.5, px0 + plw + 6.0, py0 + plh * 0.5, layer="CENTERLINE")
            cad_cut_marker_horiz(msp, "B", px0 - 4.0, py0 + plh * 0.5, up=True)
            cad_cut_marker_horiz(msp, "B", px0 + plw + 4.0, py0 + plh * 0.5, up=True)
            cad_dim_h(msp, px0, px0 + plw, py0 + plh + 22.0, py0 + plh, f"{int(Lx)}")
            if (not is_open and not is_well) and Npx >= 2:
                cad_dim_h(msp, px0 + 0.5 * plw + pile_dx_s[0], px0 + 0.5 * plw + pile_dx_s[1], py0 + plh + 11.0, py0 + plh, f"{int(Sp_x)} C/C", h=1.80, style="AIC_DIM_SM")
            cad_dim_v(msp, py0, py0 + plh, px0 - 24.0, px0, f"{int(Wy)}", left=True)
            if (not is_open and not is_well) and Npy >= 2:
                cad_dim_v(msp, py0 + 0.5 * plh + pile_dy_s[0], py0 + 0.5 * plh + pile_dy_s[1], px0 - 12.0, px0, f"{int(Sp_y)} C/C", h=1.80, left=True, style="AIC_DIM_SM")
        else:
            # View 4: Bottom Mat (PC1, PC2) + Top Mat (PC3, PC4) + Side-Face Perimeter (PC5) (#24)!
            cad_rect(msp, px0 + cov_sc * 0.85, py0 + cov_sc * 0.85, plw - 1.7 * cov_sc, plh - 1.7 * cov_sc, layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "PC5", px0 - 12.0, py0 + plh * 0.82, px0 + cov_sc * 0.85, py0 + plh * 0.82, r=2.8)
            y_bar1 = py0 + plh * 0.28
            x_tr1 = px0 + plw * 0.30
            cad_pl(msp, [(px0 + cov_sc, y_bar1), (px0 + plw - cov_sc, y_bar1)], layer="REBAR_MAIN")
            cad_k185_dist_track_v(msp, x_tr1, py0 + cov_sc, py0 + plh - cov_sc)
            cad_k185_dist_callout(msp, "PC1", x_tr1, y_bar1, px0 + plw + 13.0, y_bar1 + 3.0, r=2.9)
            x_bar2 = px0 + plw * 0.68
            y_tr2 = py0 + plh * 0.68
            cad_k185_thick_rep_bar(msp, x_bar2, py0 + cov_sc, py0 + plh - cov_sc, layer="REBAR_STIRRUP")
            cad_k185_dist_track(msp, y_tr2, [px0 + cov_sc, px0 + plw - cov_sc], end_arrow=True)
            cad_k185_dist_callout(msp, "PC2", x_bar2, y_tr2, x_bar2 + 1.85, py0 + plh + 14.0, r=2.9)
            y_bar3 = py0 + plh * 0.52
            cad_pl(msp, [(px0 + cov_sc + 1.2, y_bar3), (px0 + plw - cov_sc - 1.2, y_bar3)], layer="REBAR_DIST")
            cad_callout_bubble(msp, "PC3", px0 + plw + 13.0, y_bar3, px0 + plw - cov_sc - 1.2, y_bar3, r=2.8)
            x_bar4 = px0 + plw * 0.45
            cad_pl(msp, [(x_bar4, py0 + cov_sc + 1.2), (x_bar4, py0 + plh - cov_sc - 1.2)], layer="REBAR_DIST")
            cad_callout_bubble(msp, "PC4", x_bar4, py0 - 9.0, x_bar4, py0 + cov_sc + 1.2, r=2.8)
        cad_title_underlined(msp, ptitle, f"(SCALE {scale_lbl})", px0 + plw * 0.5, py0 - 20.0, h=1.80)

    # --- VIEW 5 (MID-RIGHT): DYNAMICALLY SCALED FOUNDATION DETAIL + SECTION C-C (#24) ---
    px_d, py_d = 474.0, 345.0
    if is_open:
        sc_5a = min(74.0 / max(1.0, Lx), 54.0 / max(1.0, Dc))
        sc5_den = max(20, int(round((1.0 / max(1e-6, sc_5a)) / 5.0) * 5))
        w5, h5 = Lx * sc_5a, Dc * sc_5a
        ts5 = max(12.0, min(w5 * 0.40, float(spec["T_stem"]) * sc_5a))
        x5_0, y5_0 = px_d - 0.5 * w5, py_d + 12.0
        eh5_e = max(6.0, h5 * edge_ratio) if ftg_prof != "flat" else h5
        sx5_0 = max(x5_0 + 4.0, min(x5_0 + w5 - ts5 - 4.0, px_d + x_sc * sc_5a - 0.5 * ts5))
        if ftg_prof == "stepped":
            cad_pl(msp, [(x5_0, y5_0), (x5_0 + w5, y5_0), (x5_0 + w5, y5_0 + eh5_e), (sx5_0 + ts5 + 3.0, y5_0 + eh5_e), (sx5_0 + ts5 + 3.0, y5_0 + h5), (sx5_0 - 3.0, y5_0 + h5), (sx5_0 - 3.0, y5_0 + eh5_e), (x5_0, y5_0 + eh5_e)], layer="CONC_OUTLINE", close=True)
        elif ftg_prof == "sloped":
            cad_pl(msp, [(x5_0, y5_0), (x5_0 + w5, y5_0), (x5_0 + w5, y5_0 + eh5_e), (sx5_0 + ts5 + 3.0, y5_0 + h5), (sx5_0 - 3.0, y5_0 + h5), (x5_0, y5_0 + eh5_e)], layer="CONC_OUTLINE", close=True)
        else:
            cad_rect(msp, x5_0, y5_0, w5, h5, layer="CONC_OUTLINE")
        cad_rect(msp, sx5_0, y5_0 + h5, ts5, 62.0, layer="CONC_OUTLINE")
        cad_rect(msp, x5_0 - 2.5, y5_0 - 3.5, w5 + 5.0, 3.5, layer="CONC_HIDDEN")
        cad_pl(msp, [(x5_0 + 2.5, y5_0 + eh5_e - 3.0), (x5_0 + 2.5, y5_0 + 2.5), (x5_0 + w5 - 2.5, y5_0 + 2.5), (x5_0 + w5 - 2.5, y5_0 + eh5_e - 3.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(sx5_0 - 7.0, y5_0 + 4.5), (sx5_0 + 2.0, y5_0 + 4.5), (sx5_0 + 2.0, y5_0 + h5 + 58.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(sx5_0 + ts5 + 7.0, y5_0 + 4.5), (sx5_0 + ts5 - 2.0, y5_0 + 4.5), (sx5_0 + ts5 - 2.0, y5_0 + h5 + 58.0)], layer="REBAR_MAIN")
        cad_callout_bubble(msp, "PC1", x5_0 - 9.0, y5_0 + 3.0, x5_0 + 4.0, y5_0 + 3.0, r=2.8)
        cad_callout_bubble(msp, "PC6", sx5_0 + ts5 + 14.0, y5_0 + h5 + 32.0, sx5_0 + ts5 - 2.0, y5_0 + h5 + 32.0, r=2.8)
        cad_title_underlined(msp, f"ABUTMENT {fa_kind.upper()} FOOTING DETAIL", f"({ftg_prof.upper()} · SCALE 1:{sc5_den})", px_d, py_d - 10.0, h=1.70)

        scx, scy = 474.0, 212.0
        sc_5b = min(56.0 / max(1.0, Lx), 34.0 / max(1.0, Dc))
        bw5, bh5 = max(36.0, min(56.0, Lx * sc_5b)), max(18.0, min(34.0, Dc * sc_5b))
        cad_rect(msp, scx - 0.5 * bw5, scy - 0.5 * bh5, bw5, bh5, layer="CONC_OUTLINE")
        cad_rect(msp, scx - 0.5 * bw5 + 2.6, scy - 0.5 * bh5 + 2.6, bw5 - 5.2, bh5 - 5.2, layer="REBAR_MAIN")
        cad_dim_v(msp, scy - 0.5 * bh5, scy + 0.5 * bh5, scx + 0.5 * bw5 + 12.0, scx + 0.5 * bw5, f"D={int(Dc)}mm", left=False, style="AIC_DIM_SM")
        cad_dim_h(msp, scx - 0.5 * bw5, scx + 0.5 * bw5, scy + 0.5 * bh5 + 10.0, scy + 0.5 * bh5, f"B={int(Lx)}mm", style="AIC_DIM_SM")
        cad_title_underlined(msp, "FOOTING MAT DETAIL (SEC C-C)", "(SCHEMATIC)", scx, scy - 0.5 * bh5 - 14.0, h=1.68)
    elif is_well:
        sc_w5 = min(62.0 / max(1.0, well_od), 28.0 / max(1.0, Dc))
        scw_den = max(25, int(round((1.0 / max(1e-6, sc_w5)) / 5.0) * 5))
        wo5, wi5 = well_od * sc_w5, well_id * sc_w5
        wcap5 = min(76.0, max(wo5 + 8.0, Lx * sc_w5))
        hcap5 = max(14.0, min(32.0, Dc * sc_w5))
        curb5 = max(14.0, min(26.0, (wo5 - wi5) * 0.72))
        st5 = max(3.5, 0.5 * (wo5 - wi5))
        cad_pl(msp, [(px_d - 0.5 * wo5, py_d + 142.0), (px_d - 0.5 * wo5, py_d), (px_d + 0.5 * wo5, py_d), (px_d + 0.5 * wo5, py_d + 142.0)], layer="CONC_OUTLINE")
        cad_pl(msp, [(px_d - 0.5 * wo5 + 1.5, py_d), (px_d - 0.5 * wi5, py_d + curb5), (px_d - 0.5 * wi5, py_d + 142.0)], layer="CONC_HIDDEN")
        cad_pl(msp, [(px_d + 0.5 * wo5 - 1.5, py_d), (px_d + 0.5 * wi5, py_d + curb5), (px_d + 0.5 * wi5, py_d + 142.0)], layer="CONC_HIDDEN")
        cad_rect(msp, px_d - 0.5 * wcap5, py_d + 142.0, wcap5, hcap5, layer="CONC_OUTLINE")
        cad_jagged_break_line(msp, px_d - 0.5 * wo5 - 3.0, py_d + 72.0, px_d + 0.5 * wo5 + 3.0, py_d + 72.0, layer="CONC_OUTLINE")
        for xw_r in (px_d - 0.5 * wo5 + 0.22 * st5, px_d - 0.5 * wi5 - 0.22 * st5, px_d + 0.5 * wi5 + 0.22 * st5, px_d + 0.5 * wo5 - 0.22 * st5):
            cad_line(msp, xw_r, py_d + 6.0, xw_r, py_d + 142.0 + hcap5 - 3.0, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "PC6", px_d - 0.5 * wo5 - 11.0, py_d + 104.0, px_d - 0.5 * wo5 + 0.22 * st5, py_d + 104.0, r=2.8)
        cad_callout_bubble(msp, "PC7", px_d + 0.5 * wo5 + 11.0, py_d + 104.0, px_d + 0.5 * wo5 - 1.5, py_d + 104.0, r=2.8)
        cad_callout_bubble(msp, "PC8", px_d + 0.5 * wo5 + 11.0, py_d + 14.0, px_d + 0.5 * wi5 + 2.0, py_d + curb5 * 0.65, r=2.8)
        cad_dim_v(msp, py_d, py_d + 142.0, px_d - 0.5 * wo5 - 14.0, px_d - 0.5 * wo5, f"Df={int(well_len)}", left=True, style="AIC_DIM_SM")
        cad_title_underlined(msp, f"WELL STEINING & CURB ({int(well_od)} DIA)", f"(SCALE 1:{scw_den})", px_d, py_d - 14.0, h=1.70)

        scx, scy = 474.0, 212.0
        scr = max(20.0, min(30.0, well_od * 0.0042))
        scr_i = scr * (well_id / max(1000.0, well_od))
        cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr_i, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr - 2.0, layer="REBAR_STIRRUP")
        cad_circle(msp, scx, scy, r=scr_i + 2.0, layer="REBAR_STIRRUP")
        for k in range(20):
            ang = k * 2.0 * math.pi / 20.0
            cad_dot(msp, scx + (scr - 3.1) * math.cos(ang), scy + (scr - 3.1) * math.sin(ang), r=0.62, layer="REBAR_MAIN")
            cad_dot(msp, scx + (scr_i + 3.1) * math.cos(ang), scy + (scr_i + 3.1) * math.sin(ang), r=0.62, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "PC6", scx - scr - 11.0, scy, scx - (scr - 3.1), scy, r=2.8)
        cad_callout_bubble(msp, "PC7", scx + scr + 11.0, scy, scx + (scr - 2.0), scy, r=2.8)
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"O.D.{int(well_od)}/I.D.{int(well_id)}", style="AIC_DIM_SM")
        cad_title_underlined(msp, "SECTION C-C (WELL STEINING)", f"(STEINING {int(spec['well_stein'])}mm)", scx, scy - scr - 14.0, h=1.70)
    else:
        sc_p5 = 1.0 / (50.0 if Dp >= 1400.0 else 40.0)
        sc_p5_den = int(round(1.0 / sc_p5))
        pw5 = max(20.0, min(46.0, Dp * sc_p5))
        cap5_w = min(76.0, pw5 + 28.0)
        cap5_h = max(24.0, min(40.0, Dc * sc_p5))
        anch5_h = min(cap5_h - 4.0, max(16.0, 1000.0 * sc_p5))
        embed5_mm = float(spec.get("pile_embed_mm") or 75.0)
        embed5_s = embed5_mm * sc_p5
        b_in = max(2.2, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc_p5)
        hook5_in = min(b_in * 0.82, max(4.0, 12.0 * float(spec["d_pile_vert"]) * sc_p5))
        cad_rect(msp, px_d - 0.5 * pw5, py_d, pw5, 139.0 + embed5_s, layer="CONC_OUTLINE")
        cad_rect(msp, px_d - 0.5 * cap5_w, py_d + 139.0, cap5_w, cap5_h, layer="CONC_OUTLINE")
        cad_line(msp, px_d - 0.5 * pw5, py_d + 139.0 + embed5_s, px_d + 0.5 * pw5, py_d + 139.0 + embed5_s, layer="CONC_HIDDEN")
        cad_jagged_break_line(msp, px_d - 0.5 * pw5 - 3.0, py_d + 72.0, px_d + 0.5 * pw5 + 3.0, py_d + 72.0, layer="CONC_OUTLINE")
        # K-250: Inward-bent >= 12d starter hooks in View 5 + 75mm embedment callout!
        cad_pl(msp, [(px_d - b_in, py_d + 4.0), (px_d - b_in, py_d + 139.0 + anch5_h), (px_d - b_in + hook5_in, py_d + 139.0 + anch5_h)], layer="REBAR_MAIN")
        cad_pl(msp, [(px_d + b_in, py_d + 4.0), (px_d + b_in, py_d + 139.0 + anch5_h), (px_d + b_in - hook5_in, py_d + 139.0 + anch5_h)], layer="REBAR_MAIN")
        cad_leader_arrow(msp, px_d - 0.5 * pw5, py_d + 139.0 + embed5_s, px_d - 0.5 * cap5_w - 6.0, py_d + 137.0, px_d - 0.5 * cap5_w - 10.0, [f"{int(embed5_mm)}mm PILE EMBED.", "INTO CAP"], h=1.20)
        for y_sp in (116.0, 121.0, 126.0, 131.0, 136.0, 34.0, 48.0, 62.0, 82.0, 96.0, 108.0, 7.0, 12.0, 17.0, 22.0):
            cad_pl(msp, [(px_d - b_in, py_d + y_sp), (px_d + b_in, py_d + y_sp)], layer="REBAR_STIRRUP")
        cad_k185_dist_track_v(msp, px_d, py_d + 114.0, py_d + 138.0)
        cad_k185_dist_callout(msp, "PC7", px_d, py_d + 126.0, px_d + 0.5 * pw5 + 15.0, py_d + 126.0, r=2.8)
        cad_k185_dist_track_v(msp, px_d, py_d + 28.0, py_d + 110.0)
        cad_k185_dist_callout(msp, "PC8", px_d, py_d + 66.0, px_d + 0.5 * pw5 + 15.0, py_d + 66.0, r=2.8)
        cad_k185_dist_track_v(msp, px_d, py_d + 4.0, py_d + 24.0)
        cad_k185_dist_callout(msp, "PC7", px_d, py_d + 14.0, px_d + 0.5 * pw5 + 15.0, py_d + 14.0, r=2.8)
        cad_callout_bubble(msp, "PC6", px_d - 0.5 * pw5 - 12.0, py_d + 94.0, px_d - b_in, py_d + 94.0, r=2.8)
        cad_dim_v(msp, py_d, py_d + 139.0, px_d - 0.5 * pw5 - 16.0, px_d - 0.5 * pw5, f"L={int(L_pile)}", left=True, style="AIC_DIM_SM")
        cad_dim_v(msp, py_d + 139.0, py_d + 139.0 + anch5_h, px_d + 0.5 * cap5_w + 8.0, px_d + b_in, "1000", left=False, style="AIC_DIM_SM")
        cad_title_underlined(msp, f"R/F DETAILS OF {int(Dp)} DIA PILE", f"(L={int(L_pile)}mm · SCALE 1:{sc_p5_den})", px_d, py_d - 14.0, h=1.75)

        scx, scy = 474.0, 212.0
        sc_cc = 1.0 / (30.0 if Dp >= 1600.0 else 25.0)
        sc_cc_den = int(round(1.0 / sc_cc))
        scr = max(16.0, min(32.0, 0.5 * Dp * sc_cc))
        n_p_bars = int(spec["n_pile_vert"])
        d_p_bars = int(spec["d_pile_vert"])
        cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr - max(2.2, float(spec["cov_pile"]) * sc_cc), layer="REBAR_STIRRUP")
        for k in range(n_p_bars):
            ang = k * 2.0 * math.pi / float(n_p_bars)
            r_dot = scr - max(3.4, float(spec["cov_pile"]) * sc_cc + 1.2)
            cad_dot(msp, scx + r_dot * math.cos(ang), scy + r_dot * math.sin(ang), r=0.75, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "PC6", scx - scr - 12.0, scy, scx - (scr - 3.6), scy, r=2.8)
        cad_callout_bubble(msp, "PC7", scx + scr + 13.0, scy, scx + (scr - 2.4), scy, r=2.8)
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"{int(Dp)} DIA ({n_p_bars}-{d_p_bars} DIA)")
        cad_title_underlined(msp, "SECTION C-C (PILE SECTION)", f"(SCALE 1:{sc_cc_den})", scx, scy - scr - 14.0, h=1.72)

    # --- RIGHT SIDE: MODE-SPECIFIC SCHEDULE & GENERAL NOTES ---
    p_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["pcap_bars"].items()]
    if is_open:
        sched_t = "ABUTMENT OPEN FOOTING / RAFT SCHEDULE"
        notes = [
            f"GENERAL NOTES (ABUTMENT {fa_kind.upper()} FOOTING — {ftg_prof.upper()}):",
            f"1. CONCRETE GRADE: FOOTING = M{spec['fck']}, PCC = M15 (100-150mm).",
            f"2. STEEL: {spec['grade_steel']} PER IS:1786. MIN BOND = 40D, LAP = 72D.",
            f"3. CLEAR COVER: FOOTING = {int(spec['cov_pcap'])}mm, STEM = {int(spec['cov_wall'])}mm.",
            "4. ABUTMENT STARTER BARS (PC6) SHALL BE LEFT IN POSITION WHILE CASTING FOOTING.",
        ]
    elif is_well:
        sched_t = "ABUTMENT WELL CAISSON & CAP SCHEDULE"
        notes = [
            "GENERAL NOTES (ABUTMENT WELL CAISSON & CAP — IRC:78):",
            f"1. CONCRETE GRADE: WELL STEINING / CURB / CAP = M{spec['fck']}; PLUG = M20.",
            f"2. STEEL: {spec['grade_steel']} PER IS:1786. MIN BOND = 40D, LAP = 72D.",
            f"3. CLEAR COVER: WELL STEINING = {int(spec['cov_pile'])}mm, CAP = {int(spec['cov_pcap'])}mm.",
            "4. ABUTMENT STARTER BARS SHALL BE LEFT IN POSITION WHILE CASTING WELL CAP.",
        ]
    else:
        sched_t = "PILE & PILE CAP REINFORCEMENT SCHEDULE"
        notes = [
            "GENERAL NOTES (PILE & PILE CAP — IS:2911 / IRC:78):",
            f"1. CONCRETE GRADE: PILE = M{spec['fck']}, PILE CAP = M{spec['fck']}, PCC = M15 (100mm).",
            f"2. STEEL: {spec['grade_steel']} PER IS:1786. MIN BOND = 40D, LAP = 72D (MAX 50% AT ONE SEC).",
            f"3. CLEAR COVER: PILE = {int(spec['cov_pile'])}mm, PILE CAP = {int(spec['cov_pcap'])}mm.",
            "4. ABUTMENT STARTER BARS SHALL BE LEFT IN POSITION WHILE CASTING PILE CAP.",
            f"5. PILE EMBEDMENT INTO PILE CAP = {int(spec.get('pile_embed_mm') or 75)}mm (IS:2911 CL. 6.12.7); REBAR ANCHORAGE = 1000mm INWARD.",
            "6. VERIFY VERTICAL & LATERAL PILE CAPACITY BY LOAD TEST PER IS:2911 (PART-1/SEC-2).",
        ]
    y_after = _draw_schedule_table(msp, 558.0, 574.0, [18.0, 16.0, 78.0, 148.0], sched_t, p_rows, row_h=24.0)
    for i, ln in enumerate(notes):
        cad_text(msp, ln, 558.0, y_after - 10.0 - i * 8.2, h=1.62 if i == 0 else 1.38, layer="TEXT_TITLE" if i == 0 else "TEXT_NOTE")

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
    cad_callout_bubble(msp, "W1", cx - ts_s * 0.5 - 22.0, y0 + dc_s + hs_s * 0.62, cx - ts_s * 0.5 + 2.0, y0 + dc_s + hs_s * 0.62, r=2.7)
    cad_callout_bubble(msp, "W3", cx - ts_s * 0.5 - 22.0, y0 + dc_s + hs_s * 0.34, cx - ts_s * 0.5 + 3.4, y0 + dc_s + 6.0 + 2.0 * (hs_s - 12.0) / 5.0, r=2.7)
    cad_callout_bubble(msp, "W2", cx + ts_s * 0.5 + 22.0, y0 + dc_s + hs_s * 0.62, cx + ts_s * 0.5 - 2.0, y0 + dc_s + hs_s * 0.62, r=2.7)
    cad_callout_bubble(msp, "W4", cx + ts_s * 0.5 + 22.0, y0 + dc_s + hs_s * 0.34, cx + ts_s * 0.5 - 3.4, y0 + dc_s + 6.0 + 2.0 * (hs_s - 12.0) / 5.0, r=2.7)
    cad_callout_bubble(msp, "W7", cx - wc_s * 0.5 - 22.0, yc0 + hc_s + hd_s * 0.42, cx - wc_s * 0.5 + 1.5, yc0 + hc_s + hd_s * 0.42, r=2.7)
    cad_callout_bubble(msp, "W9", cx + wc_s * 0.5 + 22.0, yc0 + hc_s + hd_s * 0.72, cx - wc_s * 0.5 + td_s - 1.5, yc0 + hc_s + hd_s * 0.72, r=2.7)
    cad_callout_bubble(msp, "W20", cx + wc_s * 0.5 + 22.0, yc0 + hc_s + 14.0, cx + 8.6, yc0 + hc_s + 7.4, r=2.8)
    cad_callout_bubble(msp, "W16", cx + wc_s * 0.5 + 22.0, yc0 + hc_s * 0.55, cx + wc_s * 0.5 - 2.0, yc0 + hc_s * 0.55, r=2.8)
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
    # 12 top dots (Mark W13) + 13 bottom dots (Mark W14 — exact BBS match!) + 2 dots on EACH tapered face (Mark W15!) — EXACT TANGENT!
    n_top_cap = int(spec["wall_bars"]["W13"]["count"])
    n_bot_cap = int(spec["wall_bars"]["W14"]["count"])
    for k in range(n_top_cap):
        cad_dot(msp, fx - 46.0 + k * 92.0 / max(1, n_top_cap - 1), y_st_top - 0.82, r=0.82, layer="REBAR_MAIN")
    for k in range(n_bot_cap):
        cad_dot(msp, fx - 31.0 + k * 62.0 / max(1, n_bot_cap - 1), y_st_bot + 0.82, r=0.82, layer="REBAR_MAIN")
    for frac_t in (0.35, 0.72):
        xt_in = 33.0 + frac_t * (49.0 - 33.0) - 2.2
        yt_in = y_st_bot + frac_t * ((fy + 22.0) - y_st_bot) + 1.4
        cad_dot(msp, fx - xt_in, yt_in, r=0.80, layer="REBAR_MAIN")
        cad_dot(msp, fx + xt_in, yt_in, r=0.80, layer="REBAR_MAIN")
    # Move vertical 600 dim cleanly to the LEFT so Bubble (W16) on the RIGHT has >= 15 mm clear whitespace & ZERO collisions!
    cad_dim_v(msp, fy, fy + 44.0, fx - 64.0, fx - 52.0, f"{int(H_c)}", left=True)
    cad_dim_h(msp, fx - 52.0, fx + 52.0, fy + 62.0, fy + 44.0, f"{int(W_c)}")
    cad_callout_bubble(msp, "W13", fx - 24.0, fy + 51.0, fx - 24.0, fy + 39.2, r=2.8)
    cad_callout_bubble(msp, "W14", fx + 14.0, fy - 7.5, fx + 14.0, fy + 4.8, r=2.8)
    xt_ref = 33.0 + 0.55 * (49.0 - 33.0) - 2.2
    yt_ref = y_st_bot + 0.35 * ((fy + 22.0) - y_st_bot) + 1.4
    cad_callout_bubble(msp, "W15", fx + 66.0, fy + 10.0, fx + (33.0 + 0.35 * 16.0 - 2.2), yt_ref, r=2.8)
    cad_callout_bubble(msp, "W16", fx + 66.0, fy + 33.0, fx + 49.0, fy + 33.0, r=2.8)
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
    cad_callout_bubble(msp, "W21", amx + amw + 13.0, amy + amh * 0.65, amx + amw, amy + amh * 0.65, r=2.7)
    cad_title_underlined(msp, "DETAILS OF PEDESTAL MESH (W21)", "(8 DIA @ 75 SERPENTINE S-BEND · 1:20)", amx + amw * 0.5, amy - 11.0, h=1.45)

    # --- VIEW 3 (BOTTOM-LEFT): PARAMETERIZED JUNCTION DETAILS (ABUTMENT 1200mm vs DIRT WALL 300mm + TRUE COVER HAUNCH BARS!) ---
    sc_j = min(22.0 / max(300.0, float(spec["T_ret"])), 44.0 / max(600.0, T_s))
    tr_s = float(spec["T_ret"]) * sc_j
    hch_s = 300.0 * sc_j
    cov_j = max(2.2, float(spec["cov_wall"]) * sc_j)
    cov_diag = cov_j + 1.0  # True perpendicular cover + bar radius inward from 45-deg concrete chamfer!
    for jx, jy, jtitle, b_diag, w_main_mm, w_lbl in (
        (48.0, 148.0, "JUNCTION: ABUTMENT & SOLID RETURN WALL", "W29", T_s, f"ABUT = {int(T_s)}"),
        (224.0, 148.0, "JUNCTION: SOLID RETURN & DIRT WALL", "W30", T_d, f"DIRT = {int(T_d)}"),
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
        cad_callout_bubble(msp, b_diag, xm_d - 16.0, ym_d + 16.0, xm_d, ym_d, r=2.8)
        cad_callout_bubble(msp, "W26", jx + 18.0, y_ri + 14.0, jx + 18.0, y_ri - cov_j, r=2.8)
        cad_callout_bubble(msp, "W27", jx + 18.0, jy - 10.0, jx + 18.0, jy + cov_j, r=2.8)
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
    cad_callout_bubble(msp, "W5", gx + 74.0, gy + 12.0, gx + 56.0, gy + 12.0, r=2.7)
    cad_title_underlined(msp, "SECTION AT LVL. G / H (STAGGERED LINKS)", "(10 DIA ALTERNATE STAGGERED)", gx + 31.0, gy - 10.0, h=1.5)

    # Detail Y Approach Slab Corbel — Closed Cyan Trapezoidal Stirrup (W17), Corner Bars (W18) & Horizontal Tie (W19)
    yx, yy = 402.0, 150.0
    cad_pl(msp, [(yx + 22.0, yy), (yx + 52.0, yy), (yx + 52.0, yy + 68.0), (yx + 22.0, yy + 68.0), (yx + 22.0, yy + 50.0), (yx, yy + 50.0), (yx, yy + 32.0), (yx + 22.0, yy + 20.0)], layer="CONC_OUTLINE", close=True)
    cad_pl(msp, [(yx + 4.0, yy + 46.0), (yx + 46.0, yy + 46.0), (yx + 46.0, yy + 22.0), (yx + 22.0, yy + 24.0), (yx + 4.0, yy + 35.0)], layer="REBAR_STIRRUP", close=True)
    cad_pl(msp, [(yx + 4.0, yy + 40.5), (yx + 46.0, yy + 40.5)], layer="REBAR_STIRRUP")
    cad_dot(msp, yx + 6.5, yy + 44.0, r=0.95, layer="REBAR_MAIN")
    cad_dot(msp, yx + 6.5, yy + 36.5, r=0.95, layer="REBAR_MAIN")
    cad_callout_bubble(msp, "W17", yx - 10.0, yy + 24.0, yx + 12.0, yy + 30.0, r=2.8)
    cad_callout_bubble(msp, "W18", yx - 10.0, yy + 48.0, yx + 6.5, yy + 44.0, r=2.8)
    cad_callout_bubble(msp, "W19", yx + 64.0, yy + 40.5, yx + 46.0, yy + 40.5, r=2.8)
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
