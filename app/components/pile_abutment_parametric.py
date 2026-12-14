"""Shared Pile + Pile Cap + Wall/Counterfort/Spill Abutment + Return/Wing Wall + Dirt Wall Parametric 2D + 3D Engine (v6.92.0).

SHARED ACROSS RCC T-GIRDER (`tbeam`), COMPOSITE STEEL (`splate`), AND PSC I-GIRDER (`psci`) SUBSTRUCTURE (`AB-02 + PF-01`)!
Consulting-Grade AutoCAD R2018 Native Engine:
  - 100% Valid `CAD_LAYERS` Only (ZERO undeclared layers)
  - Exact Snapped Architectural/Engineering Scales (1:20..1:200) matching every view title 1:1
  - Sheet 01: Balanced A1 Pile Cap & Foundation Layout (Zero dead zone, compact 9mm BBS, PG1 plan title,
              full pile C/C + edge-distance chains, section rebar dots, pile helical links, zig-zag break lines,
              IRC:112/IRC:78 Ld anchorage + 75mm embedment + Enlarged Pile-to-Cap Anchorage Detail)
  - Sheet 02: Consulting Abutment Rebuild (L-L Cross-Section + Full-Width T-T Front Elevation with pedestals/weep holes/wings,
              true `abut_type` [wall/counterfort/spill], true `abut_cap_profile` [flat/chamfered/curved/flared],
              true `wing_wall_type` [return/splayed_30/splayed_45], complete vertical height chain + curtailed stem bars,
              scaled concrete-outlined pedestal detail, vertical junction dots, parametric Detail Y corbel, gap-free W1..Wn BBS)
  - 100% SSOT Live Rebar Override Sync (`live_layers`, `live_cover`, `rebar_cfgs`) across Preview, DXF, PDF & 3D Cage!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

from app.cad_style_ssot import enforce_cad_dxf_standards
from app.components.cad_native_primitives import (
    SHEET_H,
    SHEET_W,
    cad_bar_range,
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


_STANDARD_CAD_SCALES: tuple[int, ...] = (20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200)


def _snap_cad_scale(raw_sc: float, min_den: int = 20, max_den: int = 200) -> tuple[float, int, str]:
    """Snap a continuous scale factor (mm_paper / mm_world) DOWN to the nearest standard CAD scale so the view always fits."""
    if raw_sc <= 0.0:
        den = max(min_den, min(max_den, 100))
        return 1.0 / float(den), den, f"1:{den}"
    req_den = 1.0 / float(raw_sc)
    allowed = [d for d in _STANDARD_CAD_SCALES if min_den <= d <= max_den]
    if not allowed:
        allowed = list(_STANDARD_CAD_SCALES)
    for den in allowed:
        if float(den) >= req_den - 1e-6:
            return 1.0 / float(den), den, f"1:{den}"
    den = allowed[-1]
    return 1.0 / float(den), den, f"1:{den}"


def _draw_schedule_table(
    msp,
    x0: float,
    y_top: float,
    col_ws: list[float],
    title: str,
    rows: list[tuple[Any, ...]],
    row_h: float = 9.0,
) -> float:
    """Compact Consultant BBS Schedule Table (8-10mm rows) with 100% view-synced IS:2502 vector bar-shape glyphs.

    Supports both 4-column `(mk, dia, spc, shp)` and 5-column `(mk, dia, spc, cut_len, shp)` rows.
    """
    tot_w = sum(col_ws)
    is_5col = len(col_ws) >= 5 and bool(rows) and len(rows[0]) >= 5
    hdr_h = 7.5
    sub_h = 7.0
    cad_rect(msp, x0, y_top - hdr_h, tot_w, hdr_h, layer="TABLE_GRID")
    cad_text(msp, title, x0 + tot_w * 0.5, y_top - hdr_h * 0.5, h=1.85, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)

    y = y_top - hdr_h
    cad_rect(msp, x0, y - sub_h, tot_w, sub_h, layer="TABLE_GRID")
    headers = ["MARK", "DIA", "SPACING / NOS.", "CUT (mm)", "BAR SHAPE"] if is_5col else ["MARK", "DIA", "SPACING / NOS.", "BAR SHAPE"]
    cx = x0
    total_body_h = len(rows) * row_h
    for i, cw in enumerate(col_ws):
        if i > 0:
            cad_line(msp, cx, y, cx, y - sub_h - total_body_h, layer="TABLE_GRID")
        cad_text(msp, headers[i], cx + cw * 0.5, y - sub_h * 0.5, h=1.42, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cx += cw
    y -= sub_h

    for row in rows:
        if is_5col:
            mk, dia, spc, cut_txt, shp = row[0], row[1], row[2], row[3], row[4]
        else:
            mk, dia, spc, shp = row[0], row[1], row[2], row[3]
            cut_txt = ""
        cad_rect(msp, x0, y - row_h, tot_w, row_h, layer="TABLE_GRID")
        ym = y - row_h * 0.5
        r_bub = min(3.0, row_h * 0.36)
        cad_circle(msp, x0 + col_ws[0] * 0.5, ym, r=r_bub, layer="CALLOUT_BUBBLE")
        cad_text(
            msp, str(mk), x0 + col_ws[0] * 0.5, ym,
            h=(1.18 if len(str(mk)) >= 3 else 1.38),
            layer="TEXT_TITLE",
            align=TextEntityAlignment.MIDDLE_CENTER,
        )
        cad_text(msp, str(dia), x0 + col_ws[0] + col_ws[1] * 0.5, ym, h=1.38, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
        spc_s = str(spc)
        spc_h = 1.28 if len(spc_s) <= 22 else max(1.05, 1.28 * 22.0 / len(spc_s))
        cad_text(msp, spc_s, x0 + col_ws[0] + col_ws[1] + col_ws[2] * 0.5, ym, h=spc_h, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)

        if is_5col:
            cad_text(
                msp, str(cut_txt),
                x0 + col_ws[0] + col_ws[1] + col_ws[2] + col_ws[3] * 0.5, ym,
                h=1.32, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER,
            )
            sx0 = x0 + col_ws[0] + col_ws[1] + col_ws[2] + col_ws[3] + 3.0
            sw = col_ws[4] - 6.0
        else:
            sx0 = x0 + col_ws[0] + col_ws[1] + col_ws[2] + 3.0
            sw = col_ws[3] - 6.0

        sh = min(row_h * 0.62, 6.2)
        sy0 = ym - sh * 0.5
        sy1 = ym + sh * 0.5
        xm = sx0 + sw * 0.5
        pad = min(8.0, sw * 0.14)
        if shp == "u_up":
            cad_pl(msp, [(sx0 + pad, sy1), (sx0 + pad, sy0), (sx0 + sw - pad, sy0), (sx0 + sw - pad, sy1)], layer="REBAR_MAIN", fillet_r=0.55)
        elif shp == "u_down":
            cad_pl(msp, [(sx0 + pad, sy0), (sx0 + pad, sy1), (sx0 + sw - pad, sy1), (sx0 + sw - pad, sy0)], layer="REBAR_MAIN", fillet_r=0.55)
        elif shp == "l_down":
            cad_pl(msp, [(sx0 + pad, sy0), (sx0 + pad, sy1), (sx0 + sw - pad, sy1)], layer="REBAR_MAIN", fillet_r=0.55)
        elif shp == "l_up":
            cad_pl(msp, [(sx0 + pad, sy1), (sx0 + pad, sy0), (sx0 + sw - pad, sy0)], layer="REBAR_MAIN", fillet_r=0.55)
        elif shp == "stirrup_2l":
            _cad_stirrup_cx(msp, xm, min(12.0, sw * 0.28), sy0, sy1, rf=0.45, layer="REBAR_STIRRUP", double_hook=True)
        elif shp == "trap_6leg":
            w_top = min(18.0, sw * 0.40)
            w_bot = w_top * 0.65
            ym_bev = sy0 + (sy1 - sy0) * 0.45
            cad_pl(
                msp,
                [(xm - w_bot, sy0), (xm + w_bot, sy0), (xm + w_top, ym_bev), (xm + w_top, sy1), (xm - w_top, sy1), (xm - w_top, ym_bev)],
                layer="REBAR_STIRRUP",
                close=True,
                fillet_r=0.40,
            )
            for frac in (-0.60, -0.20, 0.20, 0.60):
                cad_line(msp, xm + w_bot * frac, sy0 + 0.20, xm + w_bot * frac, sy1 - 0.20, layer="REBAR_STIRRUP")
        elif shp == "corbel_trap":
            hw_c = min(12.0, sw * 0.28)
            cad_pl(
                msp,
                [(xm - hw_c, sy1), (xm + hw_c, sy1), (xm + hw_c, sy0), (xm - hw_c * 0.15, sy0 + sh * 0.12), (xm - hw_c, sy0 + sh * 0.52)],
                layer="REBAR_STIRRUP",
                close=True,
                fillet_r=0.40,
            )
        elif shp == "haunch_diag":
            dx_h = min(15.0, sw * 0.32)
            cad_pl(
                msp,
                [(xm - dx_h, sy0), (xm - dx_h * 0.30, sy0), (xm + dx_h * 0.35, sy1), (xm + dx_h, sy1)],
                layer="REBAR_STIRRUP",
                fillet_r=0.45,
            )
        elif shp == "mesh_grid":
            mw = min(20.0, sw * 0.42)
            mh = sh * 0.88
            my0 = ym - mh * 0.5
            for gi in range(4):
                yy_m = my0 + gi * mh / 3.0
                cad_line(msp, xm - mw * 0.5, yy_m, xm + mw * 0.5, yy_m, layer="REBAR_MESH")
            for gj in range(5):
                xx_m = xm - mw * 0.5 + gj * mw / 4.0
                cad_line(msp, xx_m, my0, xx_m, my0 + mh, layer="REBAR_MESH")
        elif shp == "circle_ring":
            cad_circle(msp, xm, ym, r=min(sh * 0.45, 2.8), layer="REBAR_STIRRUP")
        elif shp == "hairpin_180":
            cad_pl(
                msp,
                [(sx0 + pad + 6.0, sy0 + 0.7), (sx0 + pad, sy0 + 0.7), (sx0 + pad, sy1 - 0.7),
                 (sx0 + sw - pad, sy1 - 0.7), (sx0 + sw - pad, sy0 + 0.7), (sx0 + sw - pad - 6.0, sy0 + 0.7)],
                layer="REBAR_STIRRUP", fillet_r=0.45,
            )
        elif shp == "u_side_400":
            hw_u = min(6.0, sw * 0.20)
            cad_pl(msp, [(xm + hw_u, sy1), (xm - hw_u, sy1), (xm - hw_u, sy0), (xm + hw_u, sy0)], layer="REBAR_STIRRUP", fillet_r=0.45)
        elif shp == "chair_link":
            hw_ch = min(9.0, sw * 0.24)
            cad_pl(
                msp,
                [(xm - hw_ch, sy0), (xm - hw_ch * 0.45, sy0), (xm - hw_ch * 0.45, sy1),
                 (xm + hw_ch * 0.45, sy1), (xm + hw_ch * 0.45, sy0), (xm + hw_ch, sy0)],
                layer="REBAR_STIRRUP", fillet_r=0.40,
            )
        elif shp == "cranked":
            cad_pl(msp, [(sx0 + pad, sy1), (sx0 + pad, sy0), (sx0 + sw * 0.52, sy0), (sx0 + sw * 0.72, sy1), (sx0 + sw - pad, sy1)], layer="REBAR_MAIN", fillet_r=0.45)
        else:
            cad_pl(msp, [(sx0 + pad, ym), (sx0 + sw - pad, ym)], layer="REBAR_MAIN", fillet_r=0.0)
        y -= row_h
    return y


PILE_ABUTMENT_NAMED_SHEETS: list[dict[str, Any]] = [
    {
        "sheet_id": "01_Abutment_Pile_and_PileCap_Rebar",
        "sheet_role": "pile_and_pilecap_rebar",
        "sheet_title": "Abutment Bored Piles & Pile Cap (PG1) — Elevations, Rebar Plan, Anchorage Detail & Schedule",
        "show_rebar": True,
        "scale_hint": "1:75 / 1:50 / 1:25",
        "scale": "1:75 / 1:50 / 1:25",
        "ref_dxf": "08/09 ASTRA Pile Cap PG1/PG3",
    },
    {
        "sheet_id": "02_Wall_Abutment_ReturnWall_DirtWall_Rebar",
        "sheet_role": "wall_abutment_return_dirt",
        "sheet_title": "Abutment Shaft, Front Elevation, Cap, Dirt Wall, Return/Wing Wall, Pedestal & Schedule",
        "show_rebar": True,
        "scale_hint": "1:75 / 1:50 / 1:25 / 1:20",
        "scale": "1:75 / 1:50 / 1:25 / 1:20",
        "ref_dxf": "10/11 ASTRA Wall Abutment, Return Wall & Dirt Wall",
    },
]


def _normalize_abut_type_local(raw: Any) -> str:
    s = str(raw or "wall").strip().lower()
    if "cfort" in s or "counterfort" in s:
        return "counterfort"
    if "spill" in s:
        return "spill"
    return "wall"


def _normalize_cap_profile_local(raw: Any) -> str:
    s = str(raw or "curved").strip().lower()
    if "flat" in s or "rect" in s:
        return "flat"
    if "curv" in s or "arch" in s or "concave" in s:
        return "curved"
    if "chamf" in s:
        return "chamfered"
    if "flar" in s or "taper" in s:
        return "flared"
    return "curved"


def _normalize_wing_type_local(raw: Any) -> tuple[str, float]:
    s = str(raw or "return_parallel").strip().lower()
    if "none" in s:
        return "none", 0.0
    if "45" in s:
        return "splayed_45", 45.0
    if "30" in s or "splay" in s:
        return "splayed_30", 30.0
    if "90" in s or "straight" in s:
        return "straight_90", 90.0
    if "l_shap" in s or "l-shap" in s or s == "l":
        return "l_shaped", 0.0
    return "return", 0.0


def _extract_layers_from_rebar_cfgs(
    rebar_cfgs: dict[str, Any] | None,
    keys: tuple[str, ...],
) -> tuple[list[dict[str, Any]], float | None]:
    """Extract live layers and cover from a `rebar_cfgs` mapping for specific component keys."""
    if not isinstance(rebar_cfgs, dict):
        return [], None
    out_layers: list[dict[str, Any]] = []
    out_cov: float | None = None
    for k in keys:
        cfg = rebar_cfgs.get(k)
        if not isinstance(cfg, dict):
            continue
        st = cfg.get("studioState") if isinstance(cfg.get("studioState"), dict) else cfg
        lys = st.get("layers") if isinstance(st.get("layers"), list) else cfg.get("layers")
        if isinstance(lys, list):
            for ly in lys:
                if isinstance(ly, dict) and ly.get("visible", True) is not False:
                    out_layers.append(dict(ly))
        cov_v = st.get("cover") if st.get("cover") is not None else cfg.get("cover")
        if cov_v is not None and out_cov is None:
            try:
                out_cov = float(cov_v)
            except Exception:
                pass
    return out_layers, out_cov


def build_pile_abutment_spec(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 100% parametric Foundation (Pile / Open / Raft / Well) + Wall/Counterfort/Spill Abutment + Return/Wing + Dirt Wall spec."""
    P = app_P if isinstance(app_P, dict) else {}
    ov = overrides if isinstance(overrides, dict) else {}
    rcfgs = rebar_cfgs if isinstance(rebar_cfgs, dict) else (ov.get("rebar_cfgs") if isinstance(ov.get("rebar_cfgs"), dict) else None)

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
    s_cfg_in = ov.get("component_shapes") if isinstance(ov.get("component_shapes"), dict) else (
        ov.get("shape_cfg") if isinstance(ov.get("shape_cfg"), dict) else None
    )
    resolved_pab = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=app_res, geometry_3d=geo3d_ab, component_shapes=s_cfg_in,
        default_pier="wall", default_found="pile",
    )
    s_cfg = resolved_pab["component_shapes"]
    abut_type_k = _normalize_abut_type_local(ov.get("abut_type") or ov.get("abutType") or resolved_pab["abut_type"] or "wall")
    abut_cap_prof_k = _normalize_cap_profile_local(ov.get("abut_cap_profile") or resolved_pab["abut_cap_profile"] or "curved")
    wing_wall_type_k, wing_splay_deg = _normalize_wing_type_local(ov.get("wing_wall_type") or resolved_pab["wing_wall_type"] or "return_parallel")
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

    n_g_auto = 3 if deck_w <= 9500.0 else (4 if deck_w <= 12800.0 else (5 if deck_w <= 15500.0 else 6))
    n_girders = max(2, min(6, int(round(float(ov.get("n_girders") or P.get("nGirders") or P.get("nG") or n_g_auto)))))
    girder_spacing = _to_mm(ov.get("girder_spacing") or P.get("girderSpacing") or P.get("gSpace"), thr=20.0)
    if girder_spacing <= 0.0:
        girder_spacing = round(((deck_w - 2.0 * min(1450.0, deck_w * 0.145)) / max(1, n_girders - 1)) / 50.0) * 50.0

    # Abutment stem, cap, pedestal, dirt wall & parametric approach corbel dimensions
    T_stem = round(_to_mm(ov.get("T_stem") or ov.get("abT") or P.get("abT") or P.get("abutT"), thr=20.0) or 1200.0)
    H_stem = round(_to_mm(ov.get("H_stem") or ov.get("abH") or P.get("abH") or P.get("abutH") or P.get("H"), thr=50.0) or 5200.0)
    cap_flare_in = float(ov.get("cap_flare") or s_cfg.get("abut_cap_front_proj_mm") or 225.0)
    if abut_cap_prof_k == "flat":
        cap_flare = round(float(ov.get("cap_flare") or 150.0))
        H_cap_vert = round(float(ov.get("H_cap") or 600.0))
        H_cap_bevel = 0.0
    else:
        cap_flare = round(max(150.0, min(450.0, cap_flare_in)))
        H_cap_vert = 300.0
        H_cap_bevel = 300.0
    W_cap = round(T_stem + 2.0 * cap_flare)
    H_cap = round(H_cap_vert + H_cap_bevel)
    T_dirt = round(_to_mm(ov.get("T_dirt") or P.get("dirtWallT"), thr=10.0) or 300.0)
    H_dirt = round(_to_mm(ov.get("H_dirt") or P.get("dirtWallH"), thr=20.0) or 2150.0)

    # Parametric approach slab & corbel bracket (no hardcoded constants!)
    approach_slab_t = round(_to_mm(ov.get("approach_slab_t") or P.get("approachSlabT") or P.get("appSlabT"), thr=5.0) or 300.0)
    approach_slab_t = max(200.0, min(500.0, approach_slab_t))
    corbel_proj = round(_to_mm(ov.get("corbel_proj") or P.get("corbelProj"), thr=5.0) or max(200.0, min(450.0, round(approach_slab_t * 0.85 / 25.0) * 25.0)))
    corbel_h = round(_to_mm(ov.get("corbel_h") or P.get("corbelH"), thr=5.0) or max(250.0, approach_slab_t))
    corbel_drop = round(_to_mm(ov.get("corbel_drop"), thr=5.0) or max(200.0, approach_slab_t))

    # Bearing Pedestal dimensions (parametric!)
    ped_l = round(_to_mm(ov.get("ped_l") or P.get("pedL"), thr=5.0) or 750.0)
    ped_w = round(_to_mm(ov.get("ped_w") or P.get("pedW"), thr=5.0) or 750.0)
    ped_h = round(_to_mm(ov.get("ped_h") or P.get("pedH"), thr=5.0) or 350.0)

    T_ret = round(_to_mm(ov.get("T_ret") or s_cfg.get("wing_top_thk_mm"), thr=10.0) or 500.0)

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

    _live_nl = int(_af_live.get("n_long") or 0)
    _live_nt = int(_af_live.get("n_trans") or 0)
    _has_ab_grid = bool(found_abut == "pile" and _live_nl > 0 and _live_nt > 0)

    _ab_b_in = _to_mm(ov.get("L_pcap_LL") or P.get("afB") or ab_f_res.get("B") or _af_live.get("cap_w_long_mm"), thr=60.0)
    _ab_l_in = _to_mm(ov.get("W_pcap_TT") or P.get("afL") or ab_f_res.get("Lt") or ab_f_res.get("L") or _af_live.get("cap_l_trans_mm"), thr=60.0)

    stem_governed_pcap_tt = False
    if found_abut == "pile":
        N_px = max(1, min(6, int(ov.get("N_px") or P.get("pileRowsAbut") or P.get("afNl") or (_live_nl if _has_ab_grid else 3))))
        N_py = max(1, min(8, int(ov.get("N_py") or P.get("afNt") or (_live_nt if _has_ab_grid else max(3, int(math.ceil((deck_w - 2.0 * e_pile) / S_pile_trans)) + 1)))))
        _auto_Lx = round(max(2.0 * e_pile, (N_px - 1) * S_pile_long + 2.0 * e_pile))
        _auto_Wy_piles = round(max(2.0 * e_pile, (N_py - 1) * S_pile_trans + 2.0 * e_pile))
        # Stage-1 parity: align pile cap transverse width with stem-governed max(W_pcap_auto, W_abut + 1000)
        _auto_Wy = max(_auto_Wy_piles, round(deck_w + 1000.0))
        _min_Lx_p = (N_px - 1) * S_pile_long + 2.0 * _edge_min_ab
        _min_Wy_p = (N_py - 1) * S_pile_trans + 2.0 * _edge_min_ab
        L_pcap_LL = round(_ab_b_in if (_ab_b_in >= _min_Lx_p and (ov.get("L_pcap_LL") or P.get("afB"))) else _auto_Lx)
        W_pcap_TT = round(_ab_l_in if (_ab_l_in >= _min_Wy_p and (ov.get("W_pcap_TT") or P.get("afL"))) else _auto_Wy)
        stem_governed_pcap_tt = bool(W_pcap_TT > _auto_Wy_piles + 1.0)
        e_x_eff = round(0.5 * (L_pcap_LL - (N_px - 1) * S_pile_long))
        e_y_eff = round(0.5 * (W_pcap_TT - (N_py - 1) * S_pile_trans))
    elif found_abut == "well":
        N_px, N_py = 0, 0
        well_trans_span = (n_wells - 1) * well_cc + well_outer_d
        L_pcap_LL = round(_ab_b_in if _ab_b_in >= 2500.0 else max(well_outer_d + 500.0, T_stem + 4200.0))
        W_pcap_TT = round(_ab_l_in if _ab_l_in >= 2500.0 else max(well_trans_span + 600.0, deck_w + 500.0))
        e_x_eff = e_pile
        e_y_eff = e_pile
    else:
        N_px, N_py = 0, 0
        L_pcap_LL = round(_ab_b_in if _ab_b_in >= 2000.0 else max(5400.0, T_stem + 4500.0))
        W_pcap_TT = round(_ab_l_in if _ab_l_in >= 3000.0 else max(deck_w + 500.0, 8900.0))
        e_x_eff = e_pile
        e_y_eff = e_pile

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

    # Eccentric stem placement toward span side (+X) so return walls / counterforts sit 100% INSIDE cap boundary!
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

    # Counterfort & Spill-Through structural parameters
    n_counterforts = max(2, min(6, int(round(W_abut / 3200.0)) + 1)) if abut_type_k == "counterfort" else 0
    T_cfort = round(max(400.0, min(600.0, T_stem * 0.45)))
    L_cfort = round(max(1200.0, min(L_ret_on_cap, heel_avail - 180.0)))
    n_spill_cols = max(2, min(5, int(round((W_abut - 1200.0) / 3400.0)) + 1)) if abut_type_k == "spill" else 0
    D_spill_col = round(max(800.0, min(1400.0, T_stem)))

    fck = int(round(float(ov.get("fck_sub") or P.get("fckS") or 35)))
    grade_steel = str(ov.get("grade_steel") or P.get("rebarGrade") or "Fe 500D")

    # Resolve live layers & cover from `live_layers`, `live_cover`, `rebar_cfgs`, and `overrides`
    rc_pcap_layers, rc_pcap_cov = _extract_layers_from_rebar_cfgs(rcfgs, ("pile_cap", "foundation", "open_footing", "well_caisson"))
    rc_ab_layers, rc_ab_cov = _extract_layers_from_rebar_cfgs(rcfgs, ("abutment", "pile_abutment"))

    cov_pile = float(ov.get("cov_pile") or 75.0)
    cov_pcap = float(ov.get("cov_pcap") or (rc_pcap_cov if rc_pcap_cov is not None else 75.0))
    cov_wall = float(ov.get("cov_wall") or (rc_ab_cov if rc_ab_cov is not None else 50.0))
    eff_live_cov = live_cover if live_cover is not None else (float(ov["cover_mm"]) if ov.get("cover_mm") is not None else None)
    if eff_live_cov is not None:
        c_clamped = max(35.0, min(100.0, float(eff_live_cov)))
        cov_wall = c_clamped
        if c_clamped >= 60.0:
            cov_pcap = c_clamped

    pile_embed_mm = float(ov.get("pile_embed_mm") or 75.0)  # IS:2911 Cl. 6.12.7 / IRC:78 Cl. 709.5.2 (K-250)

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

    h_sf_zone = max(200.0, D_edge - 2.0 * cov_pcap - 160.0)
    n_side_face = max(2, min(8, int(round(h_sf_zone / 250.0)) + 1))
    sf_spacing = int(round(h_sf_zone / max(1, n_side_face - 1)))

    # Real IRC:112 / IRC:78 Pile Anchorage Length: Ld = max(45 * dia, 750) mm
    Ld_pile_mm = round(max(45.0 * float(d_pile_vert), 750.0) / 25.0) * 25.0
    anch_vert_mm = round(min(Ld_pile_mm, max(300.0, D_pcap - cov_pcap - 50.0)))
    anch_hook_mm = round(max(12.0 * float(d_pile_vert), max(0.0, Ld_pile_mm - anch_vert_mm)))

    cap_tag = "Abutment Open/Raft Footing" if found_abut in ("open", "raft") else ("Abutment Well Cap" if found_abut == "well" else "Abutment Pile Cap")
    n_chairs_ab = max(12, int(math.ceil((net_L / 600.0) * (net_W / 600.0))))
    chair_cut_ab = round(max(450.0, D_edge - 2.0 * cov_pcap) + 450.0)
    pcap_bars: dict[str, dict[str, Any]] = {
        "F1": {"dia": 25, "spacing": 100, "count": int(net_W // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(net_L + 2.0 * leg_bot), "desc": f"{cap_tag} Bottom L-L Main Bars"},
        "F2": {"dia": 16, "spacing": 100, "count": int(net_L // 100) + 1, "spec": "100 c/c", "shape": "u_up", "cut_len": round(net_W + 2.0 * leg_bot), "desc": f"{cap_tag} Bottom T-T Distribution Bars"},
        "F3": {"dia": 16, "spacing": 100, "count": int(net_W // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(top_span_L + 2.0 * leg_top), "desc": f"{cap_tag} Top L-L Mat Bars"},
        "F4": {"dia": 16, "spacing": 100, "count": int(net_L // 100) + 1, "spec": "100 c/c", "shape": "u_down", "cut_len": round(top_span_W + 2.0 * leg_top), "desc": f"{cap_tag} Top T-T Mat Bars"},
        "F5": {"dia": 16, "spacing": sf_spacing, "count": n_side_face, "spec": f"{n_side_face} NOS. @ {sf_spacing} c/c", "shape": "stirrup_2l", "cut_len": round(2.0 * (net_L + net_W) + 800.0), "desc": f"{cap_tag} Side-Face Horizontal Perimeter Ties"},
        "F6": {"dia": 12, "spacing": 300, "count": n_chairs_ab, "spec": "300 c/c (MAT CHAIRS)", "shape": "chair_link", "cut_len": chair_cut_ab, "desc": f"{cap_tag} Vertical Mat Chairs / Shear Links"},
    }
    if found_abut == "pile":
        end_zone = min(3000.0, L_pile * 0.35)
        n_end_sp = max(4, int(round((2.0 * end_zone) / 100.0)))
        mid_zone = max(0.0, L_pile - 2.0 * end_zone)
        n_mid_sp = max(1, int(math.ceil(mid_zone / 150.0))) if mid_zone > 0.0 else 0
        pcap_bars["PP1"] = {
            "dia": d_pile_vert,
            "spacing": round(math.pi * (D_pile - 2.0 * cov_pile) / max(1, n_pile_vert)),
            "count": n_pile_vert * n_piles,
            "spec": f"{n_pile_vert} NOS./PILE",
            "shape": "l_up",
            "cut_len": round(L_pile + anch_vert_mm + anch_hook_mm),
            "desc": f"Bored Pile Main Bars (Ld={int(Ld_pile_mm)}mm: +{int(anch_vert_mm)}v+{int(anch_hook_mm)}h)",
        }
        pcap_bars["PP2a"] = {
            "dia": 12, "spacing": 100, "count": n_end_sp * n_piles,
            "spec": f"100 c/c (ENDS {end_zone/1000.0:.1f}m)", "shape": "circle_ring",
            "cut_len": round(math.pi * (D_pile - 2.0 * cov_pile) + 500.0),
            "desc": f"Pile Confining Circular Links (Top & Bottom {int(end_zone)}mm)",
        }
        pcap_bars["PP2b"] = {
            "dia": 10, "spacing": 150, "count": n_mid_sp * n_piles,
            "spec": "150 c/c (MID SHAFT)", "shape": "circle_ring",
            "cut_len": round(math.pi * (D_pile - 2.0 * cov_pile) + 450.0),
            "desc": "Pile Mid-Shaft Circular Helical Links",
        }
    elif found_abut == "well":
        n_w_vert_ring = max(20, int(round(math.pi * (well_outer_d - 2.0 * cov_pile) / 150.0)))
        n_w_hoops_face = max(10, int(round(well_len / 150.0)))
        n_w_curb_diag = max(20, int(round(math.pi * well_outer_d / 200.0)))
        pcap_bars["WL1"] = {"dia": 20, "spacing": 150, "count": n_wells * 2 * n_w_vert_ring, "spec": f"150 c/c ({n_wells}W OUT+IN)", "shape": "l_up", "cut_len": round(well_len + D_pcap - cov_pcap + 400.0), "desc": "Abutment Well Steining Outer & Inner Face Vertical Main Bars"}
        pcap_bars["WL2"] = {"dia": 12, "spacing": 150, "count": n_wells * 2 * n_w_hoops_face, "spec": "150 c/c (OUT+IN HOOPS)", "shape": "circle_ring", "cut_len": round(math.pi * (0.5 * (well_outer_d + well_inner_d)) + 600.0), "desc": "Abutment Well Steining Outer & Inner Horizontal Circular Hoops"}
        pcap_bars["WL3"] = {"dia": 16, "spacing": 200, "count": n_wells * n_w_curb_diag, "spec": "200 c/c (37 DEG CURB)", "shape": "l_up", "cut_len": round(max(2200.0, well_stein * 2.6) + 600.0), "desc": "Abutment Well Curb Inclined Diagonal & Cutting Edge Bars"}
    else:
        n_start = max(20, 2 * (int(W_abut // 140) + 1))
        pcap_bars["F7"] = {"dia": 25, "spacing": 140, "count": n_start, "spec": "140 c/c (STEM STARTERS)", "shape": "l_up", "cut_len": round(D_pcap - cov_pcap + 1200.0 + 450.0), "desc": "Abutment Stem Starter Dowels Anchored to Footing Bottom Mat"}

    # Clean Sequential Gap-Free Wall/Counterfort/Spill Abutment Schedule (W1..W24, +W25/W26 by type)
    n_v_main = max(36, int(W_abut // 140) + 1)
    n_v_curt = max(24, int(round(n_v_main * 0.75)))
    if wing_wall_type_k == "straight_90":
        wing_lbl = "Straight 90 deg Wing"
    elif wing_wall_type_k == "l_shaped":
        wing_lbl = "L-Shaped Wing"
    elif wing_splay_deg > 0:
        wing_lbl = f"Splayed {int(wing_splay_deg)} deg Wing"
    elif wing_wall_type_k == "none":
        wing_lbl = "No Wing"
    else:
        wing_lbl = "Solid Return"
    corbel_cut_s = round(2.0 * (corbel_proj + T_dirt - 2.0 * cov_wall) + 2.0 * corbel_h + 180.0)
    ped_u_cut = round(ped_l - 2.0 * cov_wall + 2.0 * (ped_h + 350.0))
    wall_bars: dict[str, dict[str, Any]] = {
        "W1":  {"dia": 25, "spacing": 140, "count": n_v_main, "spec": "140 c/c (FULL H)", "shape": "l_up", "cut_len": round(H_stem + D_pcap + 600), "desc": "Abutment Earth-Face Full-Height Vertical Bars"},
        "W2":  {"dia": 25, "spacing": 140, "count": n_v_curt, "spec": "140 c/c (0.65H CUT)", "shape": "l_up", "cut_len": round(H_stem * 0.65 + D_pcap + 500), "desc": "Abutment Earth-Face Curtailed Vertical Bars (0.65H)"},
        "W3":  {"dia": 16, "spacing": 140, "count": n_v_main, "spec": "140 c/c (FULL H)", "shape": "l_up", "cut_len": round(H_stem + D_pcap + 500), "desc": "Abutment Outer-Face Full-Height Vertical Bars"},
        "W4":  {"dia": 16, "spacing": 140, "count": n_v_curt, "spec": "140 c/c (0.65H CUT)", "shape": "l_up", "cut_len": round(H_stem * 0.65 + D_pcap + 400), "desc": "Abutment Outer-Face Curtailed Vertical Bars (0.65H)"},
        "W5":  {"dia": 16, "spacing": 120, "count": int(H_stem // 120) + 1, "spec": "120 c/c", "shape": "u_side_400", "cut_len": round(W_abut + 600), "desc": "Abutment Earth-Face Horizontal Distribution"},
        "W6":  {"dia": 16, "spacing": 120, "count": int(H_stem // 120) + 1, "spec": "120 c/c", "shape": "u_side_400", "cut_len": round(W_abut + 600), "desc": "Abutment Outer-Face Horizontal Distribution"},
        "W7":  {"dia": 10, "spacing": 280, "count": max(20, int((W_abut / 280.0) * (H_stem / 560.0))), "spec": "280x560 STAGGERED", "shape": "hairpin_180", "cut_len": round(T_stem + 160), "desc": "Staggered Cross-Links Through Stem (Lvls G & H)"},
        "W8":  {"dia": 20, "spacing": 150, "count": 10, "spec": "2x5 NOS. ENDS", "shape": "u_side_400", "cut_len": round(H_stem + D_pcap), "desc": "Abutment End-Face Vertical Edge Bars"},
        "W9":  {"dia": 16, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c", "shape": "l_up", "cut_len": round(H_dirt + H_cap + 600), "desc": "Dirt Wall Earth-Face Vertical Bars"},
        "W10": {"dia": 12, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c", "shape": "l_up", "cut_len": round(H_dirt + H_cap + 500), "desc": "Dirt Wall Outer-Face Vertical Bars"},
        "W11": {"dia": 10, "spacing": 150, "count": 2 * (int(H_dirt // 150) + 1) + 6, "spec": "150 c/c (BOTH FACES)", "shape": "u_down", "cut_len": round(W_abut + 400), "desc": "Dirt Wall Horizontal Dist. & Top Edge Bars"},
        "W12": {"dia": 16, "spacing": 125, "count": 12, "spec": "12 NOS. TOP", "shape": "u_down", "cut_len": round(W_abut + 500), "desc": f"{abut_cap_prof_k.title()} Abutment Cap Top Longitudinal Bars"},
        "W13": {"dia": 16, "spacing": 100, "count": 13, "spec": "13 NOS. BOT", "shape": "u_up", "cut_len": round(W_abut + 500), "desc": f"{abut_cap_prof_k.title()} Abutment Cap Bottom Longitudinal Bars"},
        "W14": {"dia": 12, "spacing": 150, "count": 4, "spec": "2 NOS./SIDE FACE", "shape": "straight", "cut_len": round(W_abut), "desc": "Abutment Cap Side/Tapered-Face Longitudinal Bars"},
        "W15": {"dia": 12, "spacing": 150, "count": int(W_abut // 150) + 1, "spec": "150 c/c (6-LEG)", "shape": "stirrup_2l" if abut_cap_prof_k == "flat" else "trap_6leg", "cut_len": round(2.0 * W_cap + 6.0 * H_cap), "desc": f"{abut_cap_prof_k.title()} Abutment Cap 6-Legged Closed Stirrups"},
        "W16": {"dia": 12, "spacing": 100, "count": int(W_abut // 100) + 1, "spec": "100 c/c", "shape": "corbel_trap", "cut_len": corbel_cut_s, "desc": f"Approach Corbel Closed Stirrups ({int(corbel_proj)}x{int(corbel_h)} Detail Y)"},
        "W17": {"dia": 12, "spacing": 150, "count": max(6, int(W_abut // 300) + 3), "spec": "2 CORNER + TIES@300", "shape": "stirrup_2l", "cut_len": round(max(800.0, 2.0 * (corbel_proj + T_dirt))), "desc": "Approach Corbel Corner Main Bars & Horizontal Ties"},
        "W18": {"dia": 12, "spacing": 100, "count": n_girders * 2 * (int(ped_w // 100) + 1), "spec": f"100 c/c ({n_girders} PEDS)", "shape": "u_down", "cut_len": ped_u_cut, "desc": f"Pedestal Inverted-U Bars Both Ways ({int(ped_l)}x{int(ped_w)}x{int(ped_h)})"},
        "W19": {"dia": 8,  "spacing": 75,  "count": n_girders * 2, "spec": "75 c/c (2 LAYERS)", "shape": "mesh_grid", "cut_len": round(2.0 * (ped_l + ped_w) * 4.5), "desc": "Pedestal 8 DIA @ 75 c/c Bearing Mesh (Top & Bot)"},
        "W20": {"dia": 10, "spacing": 100, "count": n_girders * max(3, int(ped_h // 100) + 1), "spec": "100 c/c BINDER", "shape": "stirrup_2l", "cut_len": round(2.0 * (ped_l + ped_w - 4.0 * cov_wall) + 240.0), "desc": "Pedestal Horizontal Closed Binder Links"},
        "W21": {"dia": 12, "spacing": 100, "count": 4 * (int(L_ret // 100) + 1), "spec": "100 c/c (BOTH FACES)", "shape": "u_side_400", "cut_len": round(H_stem + H_dirt + 400), "desc": f"{wing_lbl} Wall Earth & Outer Face Vertical Bars"},
        "W22": {"dia": 16, "spacing": 150, "count": 4 * (int((H_stem + H_dirt) // 150) + 1), "spec": "150 c/c (BOTH FACES)", "shape": "u_down", "cut_len": round(L_ret + 1200), "desc": f"{wing_lbl} Wall Earth & Outer Face Horizontal Bars"},
        "W23": {"dia": 12, "spacing": 150, "count": 2 * (int(H_stem // 150) + 1), "spec": "150 c/c", "shape": "haunch_diag", "cut_len": 1650, "desc": f"Diagonal Haunch Bars at Abutment-{wing_lbl} Junction"},
        "W24": {"dia": 12, "spacing": 150, "count": 2 * (int(H_dirt // 150) + 1), "spec": "150 c/c", "shape": "haunch_diag", "cut_len": 1650, "desc": f"Diagonal Haunch Bars at {wing_lbl}-Dirt Wall Junction"},
    }
    if abut_type_k == "counterfort":
        cf_slope_l = math.hypot(L_cfort, H_stem)
        wall_bars["W25"] = {
            "dia": 25, "spacing": 125, "count": n_counterforts * 6,
            "spec": f"{n_counterforts} RIBS x 6 NOS.", "shape": "l_up",
            "cut_len": round(cf_slope_l + 1400.0),
            "desc": f"Counterfort Inclined Back-Face Tension Bars ({n_counterforts} Ribs, T={int(T_cfort)})",
        }
        wall_bars["W26"] = {
            "dia": 12, "spacing": 150, "count": n_counterforts * (int(H_stem // 150) + 1),
            "spec": "150 c/c (2-LEG RIB)", "shape": "stirrup_2l",
            "cut_len": round(2.0 * (L_cfort * 0.6 + T_cfort) + 300.0),
            "desc": "Counterfort Rib Horizontal & Vertical Shear Links",
        }
    elif abut_type_k == "spill":
        wall_bars["W25"] = {
            "dia": 12, "spacing": 100, "count": n_spill_cols * (int(H_stem // 100) + 1),
            "spec": f"100 c/c ({n_spill_cols} COLS)", "shape": "circle_ring",
            "cut_len": round(4.0 * (D_spill_col - 2.0 * cov_wall) + 300.0),
            "desc": f"Spill-Through Column Confining Hoops ({n_spill_cols}x{int(D_spill_col)}mm)",
        }

    # --- LIVE REBAR OVERRIDE SYNC (SSOT: live_layers / overrides["layers"] / rebar_cfgs / overrides["bars"]) ---
    combined_layers: list[dict[str, Any]] = []
    combined_layers.extend(rc_pcap_layers)
    combined_layers.extend(rc_ab_layers)
    if isinstance(ov.get("layers"), list):
        combined_layers.extend(ly for ly in ov["layers"] if isinstance(ly, dict) and ly.get("visible", True) is not False)
    if isinstance(live_layers, list):
        combined_layers.extend(ly for ly in live_layers if isinstance(ly, dict) and ly.get("visible", True) is not False)

    def _apply_override_to_bar(bdict: dict[str, dict[str, Any]], mk: str, dia_v: int | None, sp_v: int | None, nos_v: int | None, span_for_sp: float | None = None, spec_suffix: str = "") -> None:
        if mk not in bdict:
            return
        b = bdict[mk]
        if dia_v and dia_v >= 6:
            b["dia"] = int(dia_v)
        if nos_v and nos_v > 0:
            b["count"] = int(nos_v)
            b["spec"] = f"{int(nos_v)} NOS.{spec_suffix}"
        elif sp_v and sp_v >= 40:
            b["spacing"] = int(sp_v)
            if span_for_sp is not None and span_for_sp > 0:
                b["count"] = max(2, int(span_for_sp // int(sp_v)) + 1)
            b["spec"] = f"{int(sp_v)} c/c{spec_suffix}"

    _pcap_alias = {
        "F1": ["F1"], "F2": ["F2"], "F3": ["F3"], "F4": ["F4"], "F5": ["F5"], "F6": ["F6"], "F7": ["F7"],
        "PC1": ["F1"], "PC2": ["F2"], "PC3": ["F3"], "PC4": ["F4"], "PC5": ["F5"],
        "PC6": ["PP1", "WL1", "F7"], "PC7": ["PP2a", "WL2"], "PC8": ["PP2b", "WL3"],
        "PP1": ["PP1"], "PP2a": ["PP2a"], "PP2b": ["PP2b"],
        "OF1": ["F1"], "OF2": ["F2"], "OF3": ["F3"], "OF4": ["F4"], "OF5": ["F5"], "OF6": ["F7"],
        "f2": ["F1"], "f1": ["F2"], "f4": ["F3"], "f3": ["F4"], "f5": ["F5"], "f6": ["F6"],
        "WL1": ["WL1"], "WL2": ["WL2"], "WL3": ["WL3"],
        "WL5": ["F1", "F3"], "WL6": ["F2", "F4"], "WL7": ["WL3"],
    }
    _wall_alias = {
        "A1": ["W1", "W2"], "s1": ["W1", "W2"], "s1a": ["W2"],
        "A2": ["W3", "W4"], "s1b": ["W3", "W4"],
        "A3": ["W5", "W6"], "s3": ["W5"], "s3a": ["W6"],
        "A4": ["W7"], "s4": ["W7"], "s2": ["W8"],
        "DW1": ["W9", "W10"], "d1": ["W9"], "d2": ["W10"], "d3": ["W11"],
        "A5": ["W12", "W13"], "c1": ["W12", "W13"], "c2": ["W13"], "c3": ["W14"], "c5": ["W15"],
        "p1": ["W18"], "p3": ["W20"], "r3": ["W21"], "r5": ["W22"],
    }
    for wk in list(wall_bars.keys()):
        _wall_alias[wk] = [wk]

    for ly in combined_layers:
        lmk = str(ly.get("mark") or "").strip()
        if not lmk:
            continue
        mode_l = str(ly.get("mode") or "").strip().lower()
        dia_i = int(round(float(ly["dia"]))) if ly.get("dia") else None
        alt_dia_i = int(round(float(ly["altDia"]))) if ly.get("altDia") else None
        sp_raw = ly.get("spacing") or ly.get("spacing_mm") or ly.get("endPitchMm")
        nos_raw = ly.get("nos") or ly.get("count")
        qty_f = float(ly.get("endPitchMm") or sp_raw or ly.get("qty") or 0.0) if mode_l == "spacing" else float(ly.get("qty") or 0.0)
        mid_f = float(ly.get("midPitchMm") or 0.0)
        if mode_l == "spacing":
            sp_i = int(round(qty_f)) if qty_f >= 40.0 else None
            nos_i = None
        elif mode_l == "count":
            sp_i = None
            nos_i = int(round(float(nos_raw or qty_f))) if float(nos_raw or qty_f) >= 1.0 else None
        else:
            sp_i = int(round(float(sp_raw))) if (sp_raw and float(sp_raw) >= 40.0) else (int(round(qty_f)) if qty_f >= 60.0 else None)
            nos_i = int(round(float(nos_raw))) if (nos_raw and float(nos_raw) >= 1.0) else (int(round(qty_f)) if (sp_i is None and 0 < qty_f < 60.0) else None)

        # Special Pile Main (PP1 / legacy PC6) & Pile Helical (PP2 / PP2a / PP2b) sync!
        if lmk in ("PP1", "PC6") and found_abut == "pile":
            if dia_i and dia_i >= 10:
                d_pile_vert = dia_i
            if nos_i and nos_i >= 6:
                n_pile_vert = nos_i
            Ld_pile_mm = round(max(45.0 * float(d_pile_vert), 750.0) / 25.0) * 25.0
            anch_vert_mm = round(min(Ld_pile_mm, max(300.0, D_pcap - cov_pcap - 50.0)))
            anch_hook_mm = round(max(12.0 * float(d_pile_vert), max(0.0, Ld_pile_mm - anch_vert_mm)))
            pcap_bars["PP1"].update({
                "dia": d_pile_vert,
                "spacing": round(math.pi * (D_pile - 2.0 * cov_pile) / max(1, n_pile_vert)),
                "count": n_pile_vert * n_piles,
                "spec": f"{n_pile_vert} NOS./PILE",
                "cut_len": round(L_pile + anch_vert_mm + anch_hook_mm),
                "desc": f"Bored Pile Main Bars (Ld={int(Ld_pile_mm)}mm: +{int(anch_vert_mm)}v+{int(anch_hook_mm)}h)",
            })
            continue
        if lmk == "PP2" and found_abut == "pile":
            end_zone = min(3000.0, L_pile * 0.35)
            mid_zone = max(0.0, L_pile - 2.0 * end_zone)
            sp_end = sp_i or 100
            sp_mid = int(round(mid_f)) if mid_f >= 40.0 else max(sp_end, 150)
            if dia_i:
                pcap_bars["PP2a"]["dia"] = dia_i
                pcap_bars["PP2b"]["dia"] = max(8, dia_i - 2) if dia_i >= 12 else dia_i
            pcap_bars["PP2a"]["spacing"] = sp_end
            pcap_bars["PP2a"]["count"] = max(4, int(round((2.0 * end_zone) / sp_end))) * n_piles
            pcap_bars["PP2a"]["spec"] = f"{sp_end} c/c (ENDS {end_zone/1000.0:.1f}m)"
            pcap_bars["PP2b"]["spacing"] = sp_mid
            pcap_bars["PP2b"]["count"] = (max(1, int(math.ceil(mid_zone / sp_mid))) if mid_zone > 0.0 else 0) * n_piles
            pcap_bars["PP2b"]["spec"] = f"{sp_mid} c/c (MID SHAFT)"
            continue

        if lmk in _pcap_alias:
            for tk in _pcap_alias[lmk]:
                if tk not in pcap_bars:
                    continue
                span_ref = net_W if tk in ("F1", "F3") else (net_L if tk in ("F2", "F4") else None)
                if tk == "F5" and sp_i:
                    n_side_face = max(2, min(10, int(round(h_sf_zone / sp_i)) + 1))
                    sf_spacing = sp_i
                    pcap_bars["F5"]["spacing"] = sp_i
                    pcap_bars["F5"]["count"] = n_side_face
                    pcap_bars["F5"]["spec"] = f"{n_side_face} NOS. @ {sp_i} c/c"
                    if dia_i:
                        pcap_bars["F5"]["dia"] = dia_i
                elif tk == "F6":
                    if dia_i and dia_i >= 8:
                        pcap_bars["F6"]["dia"] = dia_i
                    if sp_i and sp_i >= 100:
                        pcap_bars["F6"]["spacing"] = sp_i
                        pcap_bars["F6"]["count"] = max(12, int(math.ceil((net_L / max(200.0, sp_i * 2.0)) * (net_W / max(200.0, sp_i * 2.0)))))
                        pcap_bars["F6"]["spec"] = f"{sp_i} c/c (MAT CHAIRS)"
                    elif nos_i and nos_i >= 4:
                        pcap_bars["F6"]["count"] = nos_i
                        pcap_bars["F6"]["spec"] = f"{nos_i} NOS. (MAT CHAIRS)"
                elif tk == "PP2a" and found_abut == "pile":
                    end_zone = min(3000.0, L_pile * 0.35)
                    if dia_i:
                        pcap_bars["PP2a"]["dia"] = dia_i
                    if sp_i:
                        pcap_bars["PP2a"]["spacing"] = sp_i
                        pcap_bars["PP2a"]["count"] = max(4, int(round((2.0 * end_zone) / sp_i))) * n_piles
                        pcap_bars["PP2a"]["spec"] = f"{sp_i} c/c (ENDS {end_zone/1000.0:.1f}m)"
                elif tk == "PP2b" and found_abut == "pile":
                    end_zone = min(3000.0, L_pile * 0.35)
                    mid_zone = max(0.0, L_pile - 2.0 * end_zone)
                    if dia_i:
                        pcap_bars["PP2b"]["dia"] = dia_i
                    if sp_i:
                        pcap_bars["PP2b"]["spacing"] = sp_i
                        pcap_bars["PP2b"]["count"] = (max(1, int(math.ceil(mid_zone / sp_i))) if mid_zone > 0.0 else 0) * n_piles
                        pcap_bars["PP2b"]["spec"] = f"{sp_i} c/c (MID SHAFT)"
                else:
                    _apply_override_to_bar(pcap_bars, tk, dia_i, sp_i, nos_i, span_ref)
        if lmk in _wall_alias:
            for tk in _wall_alias[lmk]:
                use_d = alt_dia_i if (tk in ("W2", "W4") and alt_dia_i and alt_dia_i >= 8) else dia_i
                if tk in ("W1", "W2", "W3", "W4"):
                    suf = " (FULL H)" if tk in ("W1", "W3") else " (0.65H CUT)"
                    _apply_override_to_bar(wall_bars, tk, use_d, sp_i, nos_i, W_abut, suf)
                elif tk in ("W5", "W6"):
                    _apply_override_to_bar(wall_bars, tk, use_d, sp_i, nos_i, H_stem)
                elif tk in ("W9", "W10", "W15", "W16"):
                    suf = " (6-LEG)" if tk == "W15" else ""
                    _apply_override_to_bar(wall_bars, tk, use_d, sp_i, nos_i, W_abut, suf)
                elif tk in ("W12", "W13"):
                    half_n = max(4, int(math.ceil(nos_i / 2.0))) if (lmk in ("c1", "A5") and nos_i and nos_i >= 6) else nos_i
                    suf = " TOP" if tk == "W12" else " BOT"
                    _apply_override_to_bar(wall_bars, tk, use_d, sp_i, half_n, None, suf)
                else:
                    _apply_override_to_bar(wall_bars, tk, use_d, sp_i, nos_i, None)

    # Explicit overrides["bars"] dict support (accepts unified F1..F6/PP1/PP2a/PP2b AND legacy PC1..PC8!)
    if isinstance(ov.get("bars"), dict):
        for bmk, bval in ov["bars"].items():
            if not isinstance(bval, dict):
                continue
            d_o = int(round(float(bval["dia"]))) if bval.get("dia") else None
            s_o = int(round(float(bval["spacing"]))) if bval.get("spacing") else None
            n_o = int(round(float(bval["nos"] or bval.get("count")))) if (bval.get("nos") or bval.get("count")) else None
            for tk in _pcap_alias.get(bmk, [bmk]):
                if tk in pcap_bars:
                    _apply_override_to_bar(pcap_bars, tk, d_o, s_o, n_o, net_W if tk in ("F1", "F3") else net_L)
            if bmk in wall_bars:
                _apply_override_to_bar(wall_bars, bmk, d_o, s_o, n_o, W_abut)

    return {
        "component_id": "pile_abutment",
        "shape_code": "AB-02+PF-01",
        "abut_type": abut_type_k,
        "abut_cap_profile": abut_cap_prof_k,
        "wing_wall_type": wing_wall_type_k,
        "wing_splay_deg": wing_splay_deg,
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
        "n_girders": n_girders,
        "girder_spacing": girder_spacing,
        "D_pile": D_pile,
        "S_pile": S_pile,
        "S_pile_long": S_pile_long,
        "S_pile_trans": S_pile_trans,
        "e_pile": e_pile,
        "e_x_eff": e_x_eff,
        "e_y_eff": e_y_eff,
        "pile_overhang_mm": _ovh_min_ab,
        "pile_embed_mm": pile_embed_mm,
        "Ld_pile_mm": Ld_pile_mm,
        "anch_vert_mm": anch_vert_mm,
        "anch_hook_mm": anch_hook_mm,
        "N_px": N_px,
        "N_py": N_py,
        "n_piles": n_piles,
        "n_pile_vert": n_pile_vert,
        "d_pile_vert": d_pile_vert,
        "n_side_face": n_side_face,
        "sf_spacing": sf_spacing,
        "L_pcap_LL": L_pcap_LL,
        "W_pcap_TT": W_pcap_TT,
        "stem_governed_pcap_tt": stem_governed_pcap_tt,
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
        "approach_slab_t": approach_slab_t,
        "corbel_proj": corbel_proj,
        "corbel_h": corbel_h,
        "corbel_drop": corbel_drop,
        "ped_l": ped_l,
        "ped_w": ped_w,
        "ped_h": ped_h,
        "T_ret": T_ret,
        "L_ret": L_ret,
        "L_ret_on_cap": L_ret_on_cap,
        "n_counterforts": n_counterforts,
        "T_cfort": T_cfort,
        "L_cfort": L_cfort,
        "n_spill_cols": n_spill_cols,
        "D_spill_col": D_spill_col,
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
        "abut_type": str(spec.get("abut_type") or "wall"),
        "abut_cap_profile": str(spec.get("abut_cap_profile") or "curved"),
        "wing_wall_type": str(spec.get("wing_wall_type") or "return"),
        "total_marks": len(rows),
        "total_steel_kg_per_abutment": round(tot_kg, 2),
        "total_unfactored_steel_kg_per_abutment": round(tot_kg, 2),
        "bars": rows,
        "schedule": rows,
    }


def build_pile_abutment_3d_rebar_cage(spec: dict[str, Any]) -> dict[str, Any]:
    """Generate 100% 2D-synced 3D Foundation + Wall/Counterfort/Spill Abutment + Return/Wing + Dirt Wall Cage (0 protrusions!)."""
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
    abut_t = str(spec.get("abut_type") or "wall").lower()
    ftg_prof = str(spec.get("footing_profile") or "sloped").lower()
    edge_ratio = float(spec.get("footing_edge_ratio") or 0.50)
    collar_mm = float(spec.get("footing_collar_mm") or 220.0)
    n_sf_3d = max(2, int(spec.get("n_side_face") or 5))
    pb = spec["pcap_bars"]
    wb = spec["wall_bars"]

    L_sub_full = float(spec.get("well_len") or 16000.0) if fa_kind == "well" else (float(spec["L_pile"]) if fa_kind == "pile" else 0.0)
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
            groups[mk] = {"mark": mk, "layer": layer, "dia_mm": int(dia), "color": color, "polylines_raw_mm": []}
        groups[mk]["polylines_raw_mm"].append([(round(p[0], 1), round(p[1], 1), round(p[2], 1)) for p in pts])

    # 1. Foundation Cap / Footing Bottom & Top Mats (F1..F4) + Side Perimeter Ties (F5) + Vertical Chairs (F6)
    x0, x1 = -Lx * 0.5 + cp, Lx * 0.5 - cp
    y0, y1 = -Wy * 0.5 + cp, Wy * 0.5 - cp
    zb = cp + 20.0
    zt_edge = max(zb + 120.0, D_edge_3d - cp - 20.0)
    zt_full = max(zb + 120.0, Dc - cp - 20.0)

    n_by = max(6, int(Wy // 450))
    for i in range(n_by):
        yy = y0 + i * (y1 - y0) / max(1, n_by - 1)
        _add("F1", [(x0, yy, zt_edge - 60.0), (x0, yy, zb), (x1, yy, zb), (x1, yy, zt_edge - 60.0)], pb["F1"]["dia"], "#dc2626")
        if is_taper_open and ftg_prof == "stepped":
            _add("F3", [(x0, yy, zb + 60.0), (x0, yy, zt_edge), (x_top_l + cp, yy, zt_edge), (x_top_l + cp, yy, zt_full), (x_top_r - cp, yy, zt_full), (x_top_r - cp, yy, zt_edge), (x1, yy, zt_edge), (x1, yy, zb + 60.0)], pb["F3"]["dia"], "#2563eb")
        elif is_taper_open:
            _add("F3", [(x0, yy, zb + 60.0), (x0, yy, zt_edge), (x_top_l, yy, zt_full), (x_top_r, yy, zt_full), (x1, yy, zt_edge), (x1, yy, zb + 60.0)], pb["F3"]["dia"], "#2563eb")
        else:
            _add("F3", [(x0, yy, zb + 60.0), (x0, yy, zt_full), (x1, yy, zt_full), (x1, yy, zb + 60.0)], pb["F3"]["dia"], "#2563eb")
    n_bx = max(6, int(Lx // 450))
    for i in range(n_bx):
        xx = x0 + i * (x1 - x0) / max(1, n_bx - 1)
        zt_xx = max(zb + 100.0, _cap_top_z(xx) - cp - 44.0)
        _add("F2", [(xx, y0, min(zt_edge, zt_xx) - 60.0), (xx, y0, zb + 24.0), (xx, y1, zb + 24.0), (xx, y1, min(zt_edge, zt_xx) - 60.0)], pb["F2"]["dia"], "#ea580c")
        _add("F4", [(xx, y0, zb + 80.0), (xx, y0, zt_xx), (xx, y1, zt_xx), (xx, y1, zb + 80.0)], pb["F4"]["dia"], "#3b82f6")
    for k in range(n_sf_3d):
        zp = zb + 80.0 + k * max(40.0, (zt_edge - zb - 160.0)) / max(1, n_sf_3d - 1)
        _add("F5", [(x0, y0, zp), (x1, y0, zp), (x1, y1, zp), (x0, y1, zp), (x0, y0, zp)], pb["F5"]["dia"], "#0284c7", "REBAR_STIRRUP")
    # F6 Vertical Mat Chairs / Shear Links strictly inside concrete cover
    for ix_c in range(3):
        xc_c = x0 + 300.0 + ix_c * max(100.0, (x1 - x0 - 600.0)) / 2.0
        zt_c = max(zb + 100.0, _cap_top_z(xc_c) - cp - 50.0)
        for iy_c in range(4):
            yc_c = y0 + 400.0 + iy_c * max(100.0, (y1 - y0 - 800.0)) / 3.0
            dx_ch = min(150.0, max(40.0, (x1 - xc_c) * 0.4, (xc_c - x0) * 0.4))
            _add("F6", [(max(x0, xc_c - dx_ch), yc_c, zb + 30.0), (xc_c, yc_c, zb + 30.0), (xc_c, yc_c, zt_c), (min(x1, xc_c + dx_ch), yc_c, zt_c)], pb["F6"]["dia"], "#0891b2", "REBAR_STIRRUP")

    # 2. Foundation Below Cap: Full-Length Bored Piles (PP1/PP2a/PP2b) / Well (WL1..WL3) / Open Starters
    if fa_kind == "pile":
        r_cage = Dp * 0.5 - float(spec["cov_pile"]) - 15.0
        n_pv = max(12, int(spec.get("n_pile_vert") or 20))
        d_pv = int(spec.get("d_pile_vert") or 25)
        z_p_top = min(Dc - cp - 30.0, max(Dc * 0.55, float(spec["anch_vert_mm"])))
        hook_in_len = min(r_cage * 0.85, max(240.0, float(spec["anch_hook_mm"])))
        for px in pile_xs:
            for py in pile_ys:
                for bi in range(n_pv):
                    ang = bi * (2.0 * math.pi / float(n_pv))
                    bx = px + r_cage * math.cos(ang)
                    by = py + r_cage * math.sin(ang)
                    hx = max(x0, min(x1, px + (r_cage - hook_in_len) * math.cos(ang)))
                    hy = max(y0, min(y1, py + (r_cage - hook_in_len) * math.sin(ang)))
                    _add("PP1", [(bx, by, -L_sub_full + 75.0), (bx, by, z_p_top), (hx, hy, z_p_top)], d_pv, "#b91c1c")
                end_z = min(3000.0, L_sub_full * 0.35)
                z_end_rings = [(-250.0 - k * (end_z - 350.0) / 3.0) for k in range(4)] + [(-L_sub_full + 250.0 + k * (end_z - 350.0) / 2.0) for k in range(3)]
                for zp in z_end_rings:
                    ring = [(px + r_cage * math.cos(k * math.pi / 8.0), py + r_cage * math.sin(k * math.pi / 8.0), zp) for k in range(17)]
                    _add("PP2a", ring, pb["PP2a"]["dia"], "#059669", "REBAR_STIRRUP")
                mid_span = max(0.0, L_sub_full - 2.0 * end_z)
                n_mid_vis = max(4, min(12, int(mid_span // 1500) + 2))
                for k in range(n_mid_vis):
                    zp = -end_z - (k + 0.5) * mid_span / float(n_mid_vis) if mid_span > 50.0 else (-0.5 * L_sub_full)
                    ring = [(px + r_cage * math.cos(s * math.pi / 8.0), py + r_cage * math.sin(s * math.pi / 8.0), zp) for s in range(17)]
                    _add("PP2b", ring, pb["PP2b"]["dia"], "#10b981", "REBAR_STIRRUP")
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
                _add("WL1", [(r_out_b * ca, wy_c + r_out_b * sa, -L_sub_full + 100.0), (r_out_b * ca, wy_c + r_out_b * sa, Dc - cp - 30.0)], pb["WL1"]["dia"], "#b91c1c")
                _add("WL1", [(r_in_b * ca, wy_c + r_in_b * sa, -L_sub_full + curb_h), (r_in_b * ca, wy_c + r_in_b * sa, Dc - cp - 30.0)], pb["WL1"]["dia"], "#b91c1c")
                _add("WL3", [(r_out_b * ca, wy_c + r_out_b * sa, -L_sub_full + 120.0), (r_in_b * ca, wy_c + r_in_b * sa, -L_sub_full + curb_h)], pb["WL3"]["dia"], "#ea580c")
            n_h_vis = max(6, min(14, int(L_sub_full // 1800) + 2))
            for ih in range(n_h_vis):
                zp = -400.0 - ih * (L_sub_full - curb_h - 500.0) / max(1, n_h_vis - 1)
                ring_o = [(r_out_b * math.cos(k * math.pi / 12.0), wy_c + r_out_b * math.sin(k * math.pi / 12.0), zp) for k in range(25)]
                ring_i = [(r_in_b * math.cos(k * math.pi / 12.0), wy_c + r_in_b * math.sin(k * math.pi / 12.0), zp) for k in range(25)]
                _add("WL2", ring_o, pb["WL2"]["dia"], "#059669", "REBAR_STIRRUP")
                _add("WL2", ring_i, pb["WL2"]["dia"], "#059669", "REBAR_STIRRUP")

    # 3. Abutment Stem Verticals (W1/W2/W3/W4) & Horizontals (W5/W6)
    xs_e, xs_o = x_sc - T_s * 0.5 + cw, x_sc + T_s * 0.5 - cw
    ya0, ya1 = -W_a * 0.5 + cw, W_a * 0.5 - cw
    z_top_stem = Dc + H_s
    z_curt = Dc + H_s * 0.65
    n_stem_v = max(10, int(W_a // 400))
    for i in range(n_stem_v):
        yy = ya0 + i * (ya1 - ya0) / max(1, n_stem_v - 1)
        hk_e = max(x0, xs_e - 300.0)
        hk_o = min(x1, xs_o + 300.0)
        if i % 2 == 0:
            _add("W1", [(hk_e, yy, zb + 60.0), (xs_e, yy, zb + 60.0), (xs_e, yy, z_top_stem + H_c - cw)], wb["W1"]["dia"], "#dc2626")
            _add("W3", [(hk_o, yy, zb + 60.0), (xs_o, yy, zb + 60.0), (xs_o, yy, z_top_stem + H_c - cw)], wb["W3"]["dia"], "#ea580c")
        else:
            _add("W2", [(hk_e, yy, zb + 60.0), (xs_e, yy, zb + 60.0), (xs_e, yy, z_curt)], wb["W2"]["dia"], "#ef4444")
            _add("W4", [(hk_o, yy, zb + 60.0), (xs_o, yy, zb + 60.0), (xs_o, yy, z_curt)], wb["W4"]["dia"], "#f97316")
    for k in range(max(8, int(H_s // 400))):
        zz = Dc + 150.0 + k * (H_s - 300.0) / max(1, max(8, int(H_s // 400)) - 1)
        _add("W5", [(xs_e, ya0, zz), (xs_e, ya1, zz)], wb["W5"]["dia"], "#0284c7", "REBAR_STIRRUP")
        _add("W6", [(xs_o, ya0, zz), (xs_o, ya1, zz)], wb["W6"]["dia"], "#0ea5e9", "REBAR_STIRRUP")

    # 4. Abutment Cap (W15) + Dirt Wall (W9, W10) + Return Walls (W21, W22) + Diagonal Haunch Bars (W23)
    xc0, xc1 = x_sc - W_c * 0.5 + cw, x_sc + W_c * 0.5 - cw
    zc0, zc1 = z_top_stem + cw, z_top_stem + H_c - cw
    for i in range(max(8, int(W_a // 500))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(8, int(W_a // 500)) - 1)
        if spec["abut_cap_profile"] == "flat":
            _add("W15", [(xc0, yy, zc0), (xc1, yy, zc0), (xc1, yy, zc1), (xc0, yy, zc1), (xc0, yy, zc0)], wb["W15"]["dia"], "#9333ea", "REBAR_STIRRUP")
        else:
            _add("W15", [(xs_e, yy, zc0), (xs_o, yy, zc0), (xc1, yy, zc0 + 240.0), (xc1, yy, zc1), (xc0, yy, zc1), (xc0, yy, zc0 + 240.0), (xs_e, yy, zc0)], wb["W15"]["dia"], "#9333ea", "REBAR_STIRRUP")
    xd0, xd1 = xc0, xc0 + T_d - 2 * cw
    zd_top = z_top_stem + H_c + H_d - cw
    for i in range(max(8, int(W_a // 500))):
        yy = ya0 + i * (ya1 - ya0) / max(1, max(8, int(W_a // 500)) - 1)
        _add("W9", [(xd0, yy, zc0), (xd0, yy, zd_top)], wb["W9"]["dia"], "#16a34a")
        _add("W10", [(xd1, yy, zc0), (xd1, yy, zd_top)], wb["W10"]["dia"], "#22c55e")
    xr_end = max(-Lx * 0.5 + cp, x_sc - T_s * 0.5 - L_r + cw)
    for sgn in (-1.0, 1.0):
        yr_out = sgn * (W_a * 0.5 - cw)
        yr_in = sgn * (W_a * 0.5 - T_r + cw)
        for k in range(6):
            xr = (x_sc - T_s * 0.5) - k * max(0.0, (x_sc - T_s * 0.5) - xr_end) / 5.0
            _add("W21", [(xr, yr_in, Dc + 60.0), (xr, yr_in, zd_top)], wb["W21"]["dia"], "#d97706")
            _add("W21", [(xr, yr_out, Dc + 60.0), (xr, yr_out, zd_top)], wb["W21"]["dia"], "#f59e0b")
        for k in range(6):
            zz = Dc + 250.0 + k * (H_s + H_c + H_d - 450.0) / 5.0
            _add("W22", [(xr_end, yr_in, zz), (xs_o, yr_in, zz)], wb["W22"]["dia"], "#7c3aed", "REBAR_STIRRUP")
            _add("W23", [(max(xr_end, xs_e - 450.0), yr_in, zz), (xs_e, yr_in - sgn * 450.0, zz)], wb["W23"]["dia"], "#db2777", "REBAR_STIRRUP")

    # Counterfort inclined tension steel in 3D when abut_type == counterfort
    cf_ys: list[float] = []
    if abut_t == "counterfort" and int(spec.get("n_counterforts") or 0) >= 2:
        n_cf = int(spec["n_counterforts"])
        L_cf = float(spec["L_cfort"])
        xcf_back = max(-Lx * 0.5 + cp, x_sc - T_s * 0.5 - L_cf + cw)
        for ci in range(n_cf):
            ycf = ya0 + 600.0 + ci * max(200.0, (ya1 - ya0 - 1200.0)) / max(1, n_cf - 1)
            cf_ys.append(ycf)
            _add("W25", [(xcf_back, ycf, Dc + 80.0), (xs_e, ycf, z_top_stem - cw)], wb["W25"]["dia"], "#be123c")

    # Exact 3D Concrete Containment Audit (0 protrusions!)
    protrusions = 0
    T_cf_half = 0.5 * float(spec.get("T_cfort") or 500.0) + 5.0
    L_cf_max = float(spec.get("L_cfort") or L_r) + 5.0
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
                        in_pile = any(math.hypot(x - px_c, y - py_c) <= Dp * 0.5 + 1.0 for px_c in pile_xs for py_c in pile_ys)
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
                    in_cf = bool(cf_ys) and (-T_s * 0.5 - L_cf_max <= xr_loc <= T_s * 0.5 + 1.0) and any(abs(y - ycf) <= T_cf_half for ycf in cf_ys)
                    if not (in_stem or in_cap or in_dirt or in_ret or in_haunch or in_cf):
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


def _draw_cap_outline_and_stirrup_2d(
    msp,
    cx: float,
    y_bot: float,
    w_stem_s: float,
    w_cap_s: float,
    h_cap_s: float,
    h_bev_s: float,
    profile: str,
    cov_s: float,
    draw_stirrup: bool = True,
) -> tuple[float, float]:
    """Draw abutment cap concrete profile (`flat` | `chamfered` | `flared` | `curved`) and matching 6-legged closed stirrup."""
    y_top = y_bot + h_cap_s
    y_bev = y_bot + h_bev_s
    if profile == "flat" or h_bev_s <= 0.5:
        cad_rect(msp, cx - 0.5 * w_cap_s, y_bot, w_cap_s, h_cap_s, layer="CONC_OUTLINE")
        if draw_stirrup:
            sx0, sx1 = cx - 0.5 * w_cap_s + cov_s, cx + 0.5 * w_cap_s - cov_s
            sy0, sy1 = y_bot + cov_s, y_top - cov_s
            cad_rect(msp, sx0, sy0, sx1 - sx0, sy1 - sy0, layer="REBAR_STIRRUP")
            for frac in (-0.60, -0.20, 0.20, 0.60):
                lx = cx + frac * 0.5 * (sx1 - sx0)
                cad_line(msp, lx, sy0 + 0.2, lx, sy1 - 0.2, layer="REBAR_STIRRUP")
        return y_bot + cov_s, y_top - cov_s

    if profile == "curved":
        # Concave curved soffit transition using exact DXF arc bulges
        b_cv = -0.34
        cad_pl(
            msp,
            [
                (cx - 0.5 * w_stem_s, y_bot, 0.0),
                (cx + 0.5 * w_stem_s, y_bot, b_cv),
                (cx + 0.5 * w_cap_s, y_bev, 0.0),
                (cx + 0.5 * w_cap_s, y_top, 0.0),
                (cx - 0.5 * w_cap_s, y_top, 0.0),
                (cx - 0.5 * w_cap_s, y_bev, b_cv),
            ],
            layer="CONC_OUTLINE",
            close=True,
        )
        if draw_stirrup:
            s_hw_b = max(2.0, 0.5 * w_stem_s - cov_s)
            s_hw_t = max(s_hw_b + 1.0, 0.5 * w_cap_s - cov_s)
            sy0, sy1 = y_bot + cov_s, y_top - cov_s
            sy_b = min(sy1 - 1.5, max(sy0 + 1.5, y_bev + 0.15 * cov_s))
            cad_pl(
                msp,
                [
                    (cx - s_hw_b, sy0, 0.0),
                    (cx + s_hw_b, sy0, -0.30),
                    (cx + s_hw_t, sy_b, 0.0),
                    (cx + s_hw_t, sy1, 0.0),
                    (cx - s_hw_t, sy1, 0.0),
                    (cx - s_hw_t, sy_b, -0.30),
                ],
                layer="REBAR_STIRRUP",
                close=True,
            )
            for frac in (-0.65, -0.22, 0.22, 0.65):
                lx = cx + frac * s_hw_b
                cad_line(msp, lx, sy0 + 0.25, lx, sy1 - 0.25, layer="REBAR_STIRRUP")
        return y_bot + cov_s, y_top - cov_s

    # Chamfered / Flared linear bevel
    cad_pl(
        msp,
        [
            (cx - 0.5 * w_stem_s, y_bot),
            (cx + 0.5 * w_stem_s, y_bot),
            (cx + 0.5 * w_cap_s, y_bev),
            (cx + 0.5 * w_cap_s, y_top),
            (cx - 0.5 * w_cap_s, y_top),
            (cx - 0.5 * w_cap_s, y_bev),
        ],
        layer="CONC_OUTLINE",
        close=True,
    )
    if draw_stirrup:
        s_hw_b = max(2.0, 0.5 * w_stem_s - cov_s)
        s_hw_t = max(s_hw_b + 1.0, 0.5 * w_cap_s - cov_s)
        sy0, sy1 = y_bot + cov_s, y_top - cov_s
        sy_b = min(sy1 - 1.5, max(sy0 + 1.5, y_bev))
        cad_pl(
            msp,
            [
                (cx - s_hw_b, sy0),
                (cx + s_hw_b, sy0),
                (cx + s_hw_t, sy_b),
                (cx + s_hw_t, sy1),
                (cx - s_hw_t, sy1),
                (cx - s_hw_t, sy_b),
            ],
            layer="REBAR_STIRRUP",
            close=True,
        )
        for frac in (-0.65, -0.22, 0.22, 0.65):
            lx = cx + frac * s_hw_b
            cad_line(msp, lx, sy0 + 0.25, lx, sy1 - 0.25, layer="REBAR_STIRRUP")
    return y_bot + cov_s, y_top - cov_s


def generate_sheet_01_pile_cap(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    """Sheet 01 — Consulting A1 Foundation Drawing: Zero Dead Zone, Snapped Scales, Full Dim Chains & Anchorage Detail."""
    doc, msp = new_consultant_dxf()
    reg = build_pile_abutment_bar_registry(spec)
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
    e_x_eff = float(spec.get("e_x_eff") or spec["e_pile"])
    e_y_eff = float(spec.get("e_y_eff") or spec["e_pile"])
    Npx, Npy = int(spec["N_px"]), int(spec["N_py"])
    L_pile = float(spec["L_pile"])
    x_sc = float(spec.get("stem_x_off") or 0.0)
    Ld_mm = float(spec["Ld_pile_mm"])
    anch_vert_mm = float(spec["anch_vert_mm"])
    anch_hook_mm = float(spec["anch_hook_mm"])
    embed_mm = float(spec.get("pile_embed_mm") or 75.0)
    wing_deg = float(spec.get("wing_splay_deg") or 0.0)

    # Exact snapped scale for Views 1-4 so Plan & Elevations share one true architectural scale!
    max_ll = max(Lx, well_od if is_well else 0.0)
    max_tt = max(Wy, ((n_wells - 1) * well_cc + well_od) if is_well else 0.0)
    raw_sc = min(132.0 / max(1.0, max_ll), 174.0 / max(1.0, max_tt), 30.0 / max(1.0, Dc))
    sc, scale_den, scale_lbl = _snap_cad_scale(raw_sc, min_den=25, max_den=200)
    cov_sc = max(1.4, float(spec["cov_pcap"]) * sc)

    # Pre-compute snapped scales for Views 5, 6, 7 for accurate title block scale legend
    if is_open:
        sc_5, den_5, lbl_5 = _snap_cad_scale(min(84.0 / max(1.0, Lx), 48.0 / max(1.0, Dc)), min_den=25, max_den=150)
        sc_6, den_6, lbl_6 = _snap_cad_scale(min(100.0 / max(1.0, Lx), 50.0 / max(1.0, Dc)), min_den=25, max_den=150)
        sc_7, den_7, lbl_7 = _snap_cad_scale(min(100.0 / max(1.0, float(spec["T_stem"]) * 2.5), 90.0 / max(1.0, Dc * 1.5)), min_den=20, max_den=75)
    elif is_well:
        sc_5, den_5, lbl_5 = _snap_cad_scale(min(68.0 / max(1.0, well_od), 28.0 / max(1.0, Dc)), min_den=40, max_den=150)
        sc_6, den_6, lbl_6 = _snap_cad_scale(74.0 / max(1.0, well_od), min_den=40, max_den=150)
        sc_7, den_7, lbl_7 = _snap_cad_scale(min(85.0 / max(1.0, well_od * 0.55), 85.0 / max(1.0, float(spec["well_stein"]) * 3.0)), min_den=20, max_den=75)
    else:
        sc_5, den_5, lbl_5 = _snap_cad_scale(min(36.0 / max(1.0, Dp), 36.0 / max(1.0, Dc)), min_den=30, max_den=100)
        sc_6, den_6, lbl_6 = _snap_cad_scale(62.0 / max(1.0, Dp), min_den=20, max_den=50)
        sc_7, den_7, lbl_7 = _snap_cad_scale(min(96.0 / max(1.0, Dp * 1.9), 96.0 / max(1.0, Dc + 450.0)), min_den=20, max_den=50)

    scales_unique = []
    for sl in (scale_lbl, lbl_5, lbl_6, lbl_7):
        if sl not in scales_unique:
            scales_unique.append(sl)
    scale_tb_str = " / ".join(scales_unique)

    if is_open:
        sh1_title = f"ABUTMENT {fa_kind.upper()} FOOTING ({ftg_prof.upper()}) — ELEVATIONS, PLANS & SCHEDULE"
        sh1_sub = f"FOOTING {int(Lx)}x{int(Wy)}x{int(Dc)}mm ({ftg_prof.upper()}) · STEM {int(spec['T_stem'])}mm"
    elif is_well:
        w_cnt = f"{n_wells}x " if n_wells >= 2 else ""
        sh1_title = f"ABUTMENT WELL CAISSON ({w_cnt}{int(well_od)} DIA) & WELL CAP — REINF. DETAILS"
        sh1_sub = f"WELL O.D. {int(well_od)} / I.D. {int(well_id)} / Df={int(well_len)}mm · CAP {int(Lx)}x{int(Wy)}x{int(Dc)}mm"
    else:
        sh1_title = "ABUTMENT BORED PILES & PILE CAP (PG1) — ELEVATIONS, PLANS, ANCHORAGE & SCHEDULE"
        sh1_sub = f"{Npx}x{Npy}={spec['n_piles']} PILES ({int(Dp)} DIA, L={int(L_pile)}mm @ {int(Sp_x)}/{int(Sp_y)} C/C) · CAP {int(Lx)}x{int(Wy)}x{int(Dc)}mm"

    fnd_steel_kg = round(sum(
        int(b["count"]) * (float(b["cut_len"]) / 1000.0) * _unit_wt_kg_m(b["dia"])
        for b in spec["pcap_bars"].values()
    ), 1)
    draw_a1_border_and_titleblock(
        msp,
        title=sh1_title,
        subtitle=sh1_sub,
        dwg_no="AIC/AB-02/SH-01",
        scale_txt=scale_tb_str,
        sheet_meta=f"M{spec['fck']} · {spec['grade_steel']} · COVER PILE {int(spec['cov_pile'])}mm / CAP {int(spec['cov_pcap'])}mm · FDN STEEL = {fnd_steel_kg:,.1f} kg",
        project_title="SHARED SUBSTRUCTURE — ABUTMENT FOUNDATION (PG1)",
    )

    pile_dx_s = [((-0.5 * (Npx - 1) * Sp_x + ix * Sp_x) * sc if Npx > 1 else 0.0) for ix in range(Npx)]
    pile_dy_s = [((-0.5 * (Npy - 1) * Sp_y + iy * Sp_y) * sc if Npy > 1 else 0.0) for iy in range(Npy)]
    well_dy_s = [((-0.5 * (n_wells - 1) * well_cc + iw * well_cc) * sc if n_wells > 1 else 0.0) for iw in range(n_wells)]
    w_out_true, w_in_true = well_od * sc, well_id * sc

    # =========================================================================
    # VIEW 1 (TOP-LEFT): SECTION B-B — ELEVATION ALONG L-L AXIS
    # =========================================================================
    ex0, ey0 = 44.0, 466.0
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

    # Stem stub with crisp CAD zig-zag break line at top!
    stem_stub_h = 22.0
    cad_pl(msp, [(stem_x0_v1, ey0 + eh), (stem_x0_v1, ey0 + eh + stem_stub_h)], layer="CONC_OUTLINE")
    cad_pl(msp, [(stem_x0_v1 + st_w, ey0 + eh), (stem_x0_v1 + st_w, ey0 + eh + stem_stub_h)], layer="CONC_OUTLINE")
    cad_jagged_break_line(msp, stem_x0_v1 - 2.2, ey0 + eh + stem_stub_h, stem_x0_v1 + st_w + 2.2, ey0 + eh + stem_stub_h, layer="CONC_OUTLINE")

    c_in = max(1.5, min(cov_sc, 2.5))
    y_bot1 = ey0 + c_in
    y_top_e1 = ey0 + eh_e - c_in
    y_top_p1 = ey0 + eh - c_in
    for sx_st, hk_dir in ((stem_x0_v1 + 1.6, -5.0), (stem_x0_v1 + st_w - 1.6, 5.0)):
        hx_end = max(ex0 + c_in + 1.0, min(ex0 + ew - c_in - 1.0, sx_st + hk_dir))
        cad_pl(msp, [(hx_end, y_bot1 + 1.3), (sx_st, y_bot1 + 1.3), (sx_st, ey0 + eh + stem_stub_h - 1.5)], layer="REBAR_MAIN")

    p_stub_h = 40.0
    if is_well:
        wx_l = ex0 + 0.5 * (ew - w_out_true)
        wx_r = wx_l + w_out_true
        wi_l = ex0 + 0.5 * (ew - w_in_true)
        wi_r = wi_l + w_in_true
        _draw_broken_pcc_ab(msp, ex0 - 2.0, ex0 + ew + 2.0, ey0, 2.2, [(wx_l, wx_r)])
        curb_s = min(13.0, max(6.5, (w_out_true - w_in_true) * 0.68))
        st_ws = max(2.2, 0.5 * (w_out_true - w_in_true))
        cad_pl(msp, [(wx_l, ey0), (wx_l, ey0 - p_stub_h), (wx_r, ey0 - p_stub_h), (wx_r, ey0)], layer="CONC_OUTLINE")
        cad_pl(msp, [(wx_l + 1.1, ey0 - p_stub_h), (wi_l, ey0 - p_stub_h + curb_s), (wi_l, ey0)], layer="CONC_HIDDEN")
        cad_pl(msp, [(wx_r - 1.1, ey0 - p_stub_h), (wi_r, ey0 - p_stub_h + curb_s), (wi_r, ey0)], layer="CONC_HIDDEN")
        cad_jagged_break_line(msp, wx_l - 2.0, ey0 - p_stub_h * 0.48, wx_r + 2.0, ey0 - p_stub_h * 0.48, layer="CONC_OUTLINE")
        for xb_w in (wx_l + 0.22 * st_ws, wi_l - 0.22 * st_ws, wi_r + 0.22 * st_ws, wx_r - 0.22 * st_ws):
            cad_line(msp, xb_w, ey0 - p_stub_h + 2.0, xb_w, ey0 + eh - c_in, layer="REBAR_MAIN")
        cad_line(msp, ex0 + 0.5 * ew, ey0 - p_stub_h - 3.5, ex0 + 0.5 * ew, ey0 + eh + stem_stub_h + 4.0, layer="CENTERLINE")
        cad_dim_v(msp, ey0 - p_stub_h, ey0, ex0 - 11.0, min(ex0, wx_l), f"Df={int(well_len)}", h=1.80, left=True, style="AIC_DIM_SM")
    elif not is_open:
        pw = Dp * sc
        p_gaps_ll = [(ex0 + 0.5 * ew + dx - pw * 0.5, ex0 + 0.5 * ew + dx + pw * 0.5) for dx in pile_dx_s]
        _draw_broken_pcc_ab(msp, ex0 - 2.0, ex0 + ew + 2.0, ey0, 2.2, p_gaps_ll)
        anch_h_s = min(eh - c_in - 1.2, max(eh * 0.55, anch_vert_mm * sc))
        embed_s_ab = embed_mm * sc
        b_off_ab = max(1.4, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc)
        hook_in_ab = min(b_off_ab * 0.85, max(2.2, anch_hook_mm * sc))
        for dx in pile_dx_s:
            pcx = ex0 + 0.5 * ew + dx
            cad_pl(msp, [(pcx - pw * 0.5, ey0 - p_stub_h), (pcx - pw * 0.5, ey0 + embed_s_ab), (pcx + pw * 0.5, ey0 + embed_s_ab), (pcx + pw * 0.5, ey0 - p_stub_h)], layer="CONC_OUTLINE")
            cad_line(msp, pcx - pw * 0.5, ey0 + embed_s_ab, pcx + pw * 0.5, ey0 + embed_s_ab, layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, pcx - pw * 0.62, ey0 - p_stub_h, pcx + pw * 0.62, ey0 - p_stub_h, layer="CONC_OUTLINE")
            cad_line(msp, pcx, ey0 - p_stub_h - 3.5, pcx, ey0 + eh + 5.0, layer="CENTERLINE")
            # Pile starter bars bent radially INWARD inside pile core/cap (IRC:112 Ld)
            cad_pl(msp, [(pcx - b_off_ab, ey0 - p_stub_h + 2.0), (pcx - b_off_ab, ey0 + anch_h_s), (pcx - b_off_ab + hook_in_ab, ey0 + anch_h_s)], layer="REBAR_MAIN")
            cad_pl(msp, [(pcx + b_off_ab, ey0 - p_stub_h + 2.0), (pcx + b_off_ab, ey0 + anch_h_s), (pcx + b_off_ab - hook_in_ab, ey0 + anch_h_s)], layer="REBAR_MAIN")
            # Pile helical/circular confining links (PC7 near head + PC8 below)
            for y_lk_off in (3.0, 6.0, 9.0, 12.0, 16.5, 22.0, 27.5, 33.0):
                cad_line(msp, pcx - b_off_ab, ey0 - y_lk_off, pcx + b_off_ab, ey0 - y_lk_off, layer="REBAR_STIRRUP")
        cad_dim_v(msp, ey0 - p_stub_h, ey0, ex0 - 11.0, ex0, f"L={int(L_pile)}", h=1.80, left=True, style="AIC_DIM_SM")
    else:
        cad_rect(msp, ex0 - 2.0, ey0 - 2.2, ew + 4.0, 2.2, layer="CONC_HIDDEN")

    # Cap Bottom (F1), Top (F3), Transverse Section Dots (F2, F4), Side-Face Dots (F5), Vertical Chairs (F6)
    cad_pl(msp, [(ex0 + c_in, max(y_bot1 + 1.5, y_top_e1 - 1.2)), (ex0 + c_in, y_bot1), (ex0 + ew - c_in, y_bot1), (ex0 + ew - c_in, max(y_bot1 + 1.5, y_top_e1 - 1.2))], layer="REBAR_MAIN")
    x_tm_l, x_tm_r = ex0 + c_in + 1.1, ex0 + ew - c_in - 1.1
    if is_taper and ftg_prof == "stepped":
        cad_pl(msp, [(x_tm_l, y_bot1 + 1.5), (x_tm_l, y_top_e1), (xl_c + c_in, y_top_e1), (xl_c + c_in, y_top_p1), (xr_c - c_in, y_top_p1), (xr_c - c_in, y_top_e1), (x_tm_r, y_top_e1), (x_tm_r, y_bot1 + 1.5)], layer="REBAR_MAIN")
    elif is_taper:
        cad_pl(msp, [(x_tm_l, y_bot1 + 1.5), (x_tm_l, y_top_e1), (xl_c + 0.5 * c_in, y_top_p1), (xr_c - 0.5 * c_in, y_top_p1), (x_tm_r, y_top_e1), (x_tm_r, y_bot1 + 1.5)], layer="REBAR_MAIN")
    else:
        cad_pl(msp, [(x_tm_l, y_bot1 + 1.5), (x_tm_l, y_top_p1), (x_tm_r, y_top_p1), (x_tm_r, y_bot1 + 1.5)], layer="REBAR_MAIN")

    # Section Rebar Dots for transverse bars F2 (bottom) & F4 (top) in Section B-B (clamped <= 0.45mm)
    n_dots_ll = max(8, min(18, int(ew // 7.0)))
    for kd in range(n_dots_ll):
        xd = ex0 + c_in + 2.5 + kd * max(2.0, ew - 2.0 * c_in - 5.0) / max(1, n_dots_ll - 1)
        cad_dot(msp, xd, y_bot1 + 0.95, r=0.42, layer="REBAR_STIRRUP")
        if not is_taper or (xl_c <= xd <= xr_c):
            cad_dot(msp, xd, y_top_p1 - 0.95, r=0.42, layer="REBAR_STIRRUP")
        else:
            cad_dot(msp, xd, y_top_e1 - 0.95, r=0.42, layer="REBAR_STIRRUP")

    # Vertical Mat Chairs (F6) connecting bottom & top mats inside cap
    x_ch_ll_list = [ex0 + ew * f for f in (0.26, 0.50, 0.78)]
    for xch in x_ch_ll_list:
        ych_top = (y_top_p1 - 0.9) if (not is_taper or (xl_c <= xch <= xr_c)) else (y_top_e1 - 0.9)
        if ych_top > y_bot1 + 3.0:
            cad_pl(msp, [(xch - 1.6, y_bot1 + 0.9), (xch, y_bot1 + 0.9), (xch, ych_top), (xch + 1.6, ych_top)], layer="REBAR_STIRRUP")

    # IS:2502 Bar Distribution Range Path along L-L Cap Mat (F2)
    y_rng_ll = min(y_bot1 + 4.0, 0.5 * (y_bot1 + y_top_e1))
    cad_bar_range(
        msp,
        (ex0 + c_in + 3.0, y_rng_ll),
        (ex0 + ew - c_in - 3.0, y_rng_ll),
        (ex0 + ew * 0.50, y_bot1 + 0.95),
        f"F2:{spec['pcap_bars']['F2']['dia']}@{spec['pcap_bars']['F2']['spacing']}",
        mark=None,
        is_crossing=True,
        text_h=1.22,
    )

    y_sf0 = y_bot1 + 2.2
    y_sf1 = max(y_sf0 + 2.0, y_top_e1 - 2.2)
    for k_sf in range(n_sf):
        y_sf = y_sf0 + k_sf * (y_sf1 - y_sf0) / max(1, n_sf - 1)
        cad_dot(msp, ex0 + c_in + 1.2, y_sf, r=0.42, layer="REBAR_STIRRUP")
        cad_dot(msp, ex0 + ew - c_in - 1.2, y_sf, r=0.42, layer="REBAR_STIRRUP")
    y_sf_mid = 0.5 * (y_sf0 + y_sf1)

    # Complete L-L dimension chain above View 1 (e_x, S_x, ..., e_x + overall Lx)
    y_dim_ch1 = ey0 + eh + stem_stub_h + 10.0
    if (not is_open and not is_well) and Npx >= 2:
        xs_chain = [ex0] + [ex0 + 0.5 * ew + dx for dx in pile_dx_s] + [ex0 + ew]
        for ci in range(len(xs_chain) - 1):
            lbl_c = f"{int(e_x_eff)}" if (ci == 0 or ci == len(xs_chain) - 2) else f"{int(Sp_x)}"
            cad_dim_h(msp, xs_chain[ci], xs_chain[ci + 1], y_dim_ch1, ey0 + eh, lbl_c, h=1.65, style="AIC_DIM_SM")
        cad_dim_h(msp, ex0, ex0 + ew, y_dim_ch1 + 10.0, ey0 + eh, f"{int(Lx)}", h=1.95)
    else:
        cad_dim_h(msp, ex0, ex0 + ew, y_dim_ch1 + 4.0, ey0 + eh, f"{int(Lx)}", h=1.95)
    cad_dim_v(msp, ey0, ey0 + eh, ex0 - 11.0, ex0, f"{int(Dc)}", h=1.90, left=True)

    # Clean non-overlapping bubbles in View 1 (unified F1..F6!)
    x_gap_ll = (ex0 + ew * 0.28) if (is_open or is_well or Npx <= 1) else max(ex0 + 8.0, min(ex0 + ew - 18.0, ex0 + 0.5 * ew + 0.5 * (pile_dx_s[0] + pile_dx_s[1])))
    x_f2_ll = max(x_gap_ll + 12.0, ex0 + ew * 0.72)
    cad_callout_bubble(msp, "F1", x_gap_ll, ey0 - 14.0, x_gap_ll, y_bot1, r=2.6)
    cad_callout_bubble(msp, "F2", x_f2_ll, ey0 - 14.0, min(ex0 + ew - c_in - 2.0, x_f2_ll), y_bot1 + 0.95, r=2.6)
    x_f3_ll = ex0 + ew * 0.16
    x_f4_ll = max(x_f3_ll + 11.0, ex0 + ew * 0.36)
    x_f6_ll = max(x_f4_ll + 11.0, min(ex0 + ew + 4.0, ex0 + ew * 0.84))
    cad_callout_bubble(msp, "F3", x_f3_ll, ey0 + eh + 11.0, x_f3_ll, y_top_e1, r=2.6)
    cad_callout_bubble(msp, "F4", x_f4_ll, ey0 + eh + 11.0, min(ex0 + ew - c_in - 2.0, x_f4_ll), y_top_e1 - 0.95, r=2.6)
    cad_callout_bubble(msp, "F6", x_f6_ll, ey0 + eh + 11.0, x_ch_ll_list[-1], 0.5 * (y_bot1 + y_top_e1), r=2.6)
    cad_callout_bubble(msp, "F5", min(ex0 + ew + 10.0, 198.0), y_sf_mid, ex0 + ew - c_in - 1.2, y_sf_mid, r=2.6)
    cad_title_underlined(msp, "ELEVATION ALONG L-L AXIS (SECTION B-B)", f"({fa_kind.upper()} · SCALE {scale_lbl})", ex0 + ew * 0.5, ey0 - 52.0, h=1.70)

    # =========================================================================
    # VIEW 2 (TOP-MID): SECTION A-A — ELEVATION ALONG T-T AXIS
    # =========================================================================
    tx0, ty0 = 228.0, 466.0
    tw = Wy * sc
    cad_rect(msp, tx0, ty0, tw, eh, layer="CONC_OUTLINE")
    w_ab_s = min(tw - 4.0, float(spec["W_abut"]) * sc)
    ab_off_t = 0.5 * (tw - w_ab_s)
    # Stem stub with crisp zig-zag break line at top!
    cad_pl(msp, [(tx0 + ab_off_t, ty0 + eh), (tx0 + ab_off_t, ty0 + eh + stem_stub_h)], layer="CONC_OUTLINE")
    cad_pl(msp, [(tx0 + ab_off_t + w_ab_s, ty0 + eh), (tx0 + ab_off_t + w_ab_s, ty0 + eh + stem_stub_h)], layer="CONC_OUTLINE")
    cad_jagged_break_line(msp, tx0 + ab_off_t - 2.2, ty0 + eh + stem_stub_h, tx0 + ab_off_t + w_ab_s + 2.2, ty0 + eh + stem_stub_h, layer="CONC_OUTLINE")
    for k_st in range(5):
        xs_t = tx0 + ab_off_t + 2.5 + k_st * max(4.0, w_ab_s - 5.0) / 4.0
        hk_t = -3.8 if k_st < 2 else 3.8
        cad_pl(msp, [(xs_t + hk_t, ty0 + c_in + 1.3), (xs_t, ty0 + c_in + 1.3), (xs_t, ty0 + eh + stem_stub_h - 1.5)], layer="REBAR_MAIN")

    if is_well:
        w_gaps_tt = [(tx0 + 0.5 * tw + wy_s - 0.5 * w_out_true, tx0 + 0.5 * tw + wy_s + 0.5 * w_out_true) for wy_s in well_dy_s]
        _draw_broken_pcc_ab(msp, tx0 - 2.0, tx0 + tw + 2.0, ty0, 2.2, w_gaps_tt)
        curb_s = min(13.0, max(6.5, (w_out_true - w_in_true) * 0.68))
        st_ws = max(2.2, 0.5 * (w_out_true - w_in_true))
        for wy_s in well_dy_s:
            wcx = tx0 + 0.5 * tw + wy_s
            wx_l, wx_r = wcx - 0.5 * w_out_true, wcx + 0.5 * w_out_true
            wi_l, wi_r = wcx - 0.5 * w_in_true, wcx + 0.5 * w_in_true
            cad_pl(msp, [(wx_l, ty0), (wx_l, ty0 - p_stub_h), (wx_r, ty0 - p_stub_h), (wx_r, ty0)], layer="CONC_OUTLINE")
            cad_pl(msp, [(wx_l + 1.1, ty0 - p_stub_h), (wi_l, ty0 - p_stub_h + curb_s), (wi_l, ty0)], layer="CONC_HIDDEN")
            cad_pl(msp, [(wx_r - 1.1, ty0 - p_stub_h), (wi_r, ty0 - p_stub_h + curb_s), (wi_r, ty0)], layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, wx_l - 2.0, ty0 - p_stub_h * 0.48, wx_r + 2.0, ty0 - p_stub_h * 0.48, layer="CONC_OUTLINE")
            for xb_w in (wx_l + 0.22 * st_ws, wi_l - 0.22 * st_ws, wi_r + 0.22 * st_ws, wx_r - 0.22 * st_ws):
                cad_line(msp, xb_w, ty0 - p_stub_h + 2.0, xb_w, ty0 + eh - c_in, layer="REBAR_MAIN")
            cad_line(msp, wcx, ty0 - p_stub_h - 3.5, wcx, ty0 + eh + 5.0, layer="CENTERLINE")
    elif not is_open:
        pw = Dp * sc
        p_gaps_tt = [(tx0 + 0.5 * tw + dy - pw * 0.5, tx0 + 0.5 * tw + dy + pw * 0.5) for dy in pile_dy_s]
        _draw_broken_pcc_ab(msp, tx0 - 2.0, tx0 + tw + 2.0, ty0, 2.2, p_gaps_tt)
        anch_h_s = min(eh - c_in - 1.2, max(eh * 0.55, anch_vert_mm * sc))
        embed_s_tt = embed_mm * sc
        b_off_tt = max(1.4, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc)
        hook_in_tt = min(b_off_tt * 0.85, max(2.2, anch_hook_mm * sc))
        for dy in pile_dy_s:
            pcx = tx0 + 0.5 * tw + dy
            cad_pl(msp, [(pcx - pw * 0.5, ty0 - p_stub_h), (pcx - pw * 0.5, ty0 + embed_s_tt), (pcx + pw * 0.5, ty0 + embed_s_tt), (pcx + pw * 0.5, ty0 - p_stub_h)], layer="CONC_OUTLINE")
            cad_line(msp, pcx - pw * 0.5, ty0 + embed_s_tt, pcx + pw * 0.5, ty0 + embed_s_tt, layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, pcx - pw * 0.62, ty0 - p_stub_h, pcx + pw * 0.62, ty0 - p_stub_h, layer="CONC_OUTLINE")
            cad_line(msp, pcx, ty0 - p_stub_h - 3.5, pcx, ty0 + eh + 5.0, layer="CENTERLINE")
            cad_pl(msp, [(pcx - b_off_tt, ty0 - p_stub_h + 2.0), (pcx - b_off_tt, ty0 + anch_h_s), (pcx - b_off_tt + hook_in_tt, ty0 + anch_h_s)], layer="REBAR_MAIN")
            cad_pl(msp, [(pcx + b_off_tt, ty0 - p_stub_h + 2.0), (pcx + b_off_tt, ty0 + anch_h_s), (pcx + b_off_tt - hook_in_tt, ty0 + anch_h_s)], layer="REBAR_MAIN")
            for y_lk_off in (3.0, 6.0, 9.0, 12.0, 16.5, 22.0, 27.5, 33.0):
                cad_line(msp, pcx - b_off_tt, ty0 - y_lk_off, pcx + b_off_tt, ty0 - y_lk_off, layer="REBAR_STIRRUP")
    else:
        cad_rect(msp, tx0 - 2.0, ty0 - 2.2, tw + 4.0, 2.2, layer="CONC_HIDDEN")

    # T-T Main bars F2/F4 + Longitudinal Section Dots F1/F3 + Side-Face Dots F5 + Mat Chairs F6
    cad_pl(msp, [(tx0 + c_in, ty0 + eh - c_in - 1.2), (tx0 + c_in, ty0 + c_in), (tx0 + tw - c_in, ty0 + c_in), (tx0 + tw - c_in, ty0 + eh - c_in - 1.2)], layer="REBAR_MAIN")
    cad_pl(msp, [(tx0 + c_in + 1.1, ty0 + c_in + 1.5), (tx0 + c_in + 1.1, ty0 + eh - c_in), (tx0 + tw - c_in - 1.1, ty0 + eh - c_in), (tx0 + tw - c_in - 1.1, ty0 + c_in + 1.5)], layer="REBAR_MAIN")
    n_dots_tt = max(10, min(22, int(tw // 7.5)))
    for kd in range(n_dots_tt):
        xd = tx0 + c_in + 2.5 + kd * max(2.0, tw - 2.0 * c_in - 5.0) / max(1, n_dots_tt - 1)
        cad_dot(msp, xd, ty0 + c_in + 0.95, r=0.42, layer="REBAR_MAIN")
        cad_dot(msp, xd, ty0 + eh - c_in - 0.95, r=0.42, layer="REBAR_STIRRUP")
    for k_sf in range(n_sf):
        y_sf = ty0 + c_in + 2.2 + k_sf * max(2.0, (eh - 2.0 * c_in - 4.4)) / max(1, n_sf - 1)
        cad_dot(msp, tx0 + c_in + 1.2, y_sf, r=0.42, layer="REBAR_STIRRUP")
        cad_dot(msp, tx0 + tw - c_in - 1.2, y_sf, r=0.42, layer="REBAR_STIRRUP")
    for f_ch in (0.20, 0.50, 0.80):
        xch_t = tx0 + tw * f_ch
        if eh - 2.0 * c_in > 3.5:
            cad_pl(msp, [(xch_t - 1.6, ty0 + c_in + 0.9), (xch_t, ty0 + c_in + 0.9), (xch_t, ty0 + eh - c_in - 0.9), (xch_t + 1.6, ty0 + eh - c_in - 0.9)], layer="REBAR_STIRRUP")

    # IS:2502 Bar Distribution Range Path along T-T Cap Mat (F1)
    cad_bar_range(
        msp,
        (tx0 + c_in + 3.0, ty0 + 0.5 * eh),
        (tx0 + tw - c_in - 3.0, ty0 + 0.5 * eh),
        (tx0 + tw * 0.50, ty0 + c_in + 0.95),
        f"F1:{spec['pcap_bars']['F1']['dia']}@{spec['pcap_bars']['F1']['spacing']}",
        mark=None,
        is_crossing=True,
        text_h=1.25,
    )

    # Complete T-T dimension chain above View 2 (e_y, S_y, ..., e_y + overall Wy)
    if (not is_open and not is_well) and Npy >= 2:
        ys_chain = [tx0] + [tx0 + 0.5 * tw + dy for dy in pile_dy_s] + [tx0 + tw]
        for ci in range(len(ys_chain) - 1):
            lbl_c = f"{int(e_y_eff)}" if (ci == 0 or ci == len(ys_chain) - 2) else f"{int(Sp_y)}"
            cad_dim_h(msp, ys_chain[ci], ys_chain[ci + 1], y_dim_ch1, ty0 + eh, lbl_c, h=1.65, style="AIC_DIM_SM")
        cad_dim_h(msp, tx0, tx0 + tw, y_dim_ch1 + 10.0, ty0 + eh, f"{int(Wy)}", h=1.95)
    else:
        cad_dim_h(msp, tx0, tx0 + tw, y_dim_ch1 + 4.0, ty0 + eh, f"{int(Wy)}", h=1.95)

    # Zero-overlap bubbles for View 2 (unified F1..F5, kept strictly <= tx0 + tw + 9.0, clear of View 5!)
    x_gap_tt = (tx0 + tw * 0.26) if (is_open or is_well or Npy <= 1) else max(tx0 + 10.0, min(tx0 + tw - 18.0, tx0 + 0.5 * tw + 0.5 * (pile_dy_s[0] + pile_dy_s[1])))
    x_f1_tt = max(x_gap_tt + 12.0, tx0 + tw * 0.72)
    cad_callout_bubble(msp, "F2", x_gap_tt, ty0 - 14.0, x_gap_tt, ty0 + c_in, r=2.6)
    cad_callout_bubble(msp, "F1", x_f1_tt, ty0 - 14.0, min(tx0 + tw - c_in - 2.0, x_f1_tt), ty0 + c_in + 0.95, r=2.6)
    cad_callout_bubble(msp, "F4", tx0 + tw * 0.16, ty0 + eh + 11.0, tx0 + tw * 0.16, ty0 + eh - c_in, r=2.6)
    cad_callout_bubble(msp, "F5", tx0 - 10.0, ty0 + 0.5 * eh, tx0 + c_in + 1.2, ty0 + 0.5 * eh, r=2.6)
    cad_title_underlined(msp, "ELEVATION ALONG T-T AXIS (SECTION A-A)", f"(SCALE {scale_lbl})", tx0 + tw * 0.5, ty0 - 52.0, h=1.70)

    # =========================================================================
    # VIEW 3 & VIEW 4 (BOTTOM-LEFT & MID): PLAN AT TOP OF PILE CAP (PG1) + REINF. PLAN
    # =========================================================================
    # Title renamed from "PC1" to "PG1" (Pile Group 1) — ZERO collision with bar mark PC1!
    fnd_plan_lbl = "WELL CAP (WG1)" if is_well else ("FOOTING (FG1)" if is_open else "PILE CAP (PG1)")
    for px0, ptitle, is_reinf in (
        (54.0, f"PLAN AT TOP OF {fnd_plan_lbl}", False),
        (248.0, f"REINFORCEMENT PLAN OF {fnd_plan_lbl}", True),
    ):
        py0 = 104.0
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
            # Eccentric Abutment Stem + Return / Splayed Wing Walls
            sx_pl = max(px0 + 2.0, min(px0 + plw - st_w - 2.0, px0 + 0.5 * plw + x_sc * sc - 0.5 * st_w))
            wy_ab_s = min(plh - 8.0, float(spec["W_abut"]) * sc)
            ay0_pl = py0 + 0.5 * (plh - wy_ab_s)
            cad_rect(msp, sx_pl, ay0_pl, st_w, wy_ab_s, layer="CONC_OUTLINE")
            rw_avail = max(3.0, sx_pl - (px0 + 1.8))
            rw_l = min(rw_avail, float(spec.get("L_ret_on_cap") or spec["L_ret"]) * sc)
            rw_t = max(2.2, float(spec["T_ret"]) * sc)
            if wing_deg > 1.0 and wing_deg < 89.0:
                rad = math.radians(wing_deg)
                dx_w = rw_l * math.cos(rad)
                dy_w = rw_l * math.sin(rad)
                # Bottom & Top splayed wing wall stubs
                cad_pl(msp, [(sx_pl, ay0_pl), (sx_pl - dx_w, ay0_pl - dy_w), (sx_pl - dx_w + rw_t * math.sin(rad), ay0_pl - dy_w + rw_t * math.cos(rad)), (sx_pl, ay0_pl + rw_t)], layer="CONC_OUTLINE", close=True)
                cad_pl(msp, [(sx_pl, ay0_pl + wy_ab_s), (sx_pl - dx_w, ay0_pl + wy_ab_s + dy_w), (sx_pl - dx_w + rw_t * math.sin(rad), ay0_pl + wy_ab_s + dy_w - rw_t * math.cos(rad)), (sx_pl, ay0_pl + wy_ab_s - rw_t)], layer="CONC_OUTLINE", close=True)
            elif spec["wing_wall_type"] == "straight_90":
                # Straight 90-degree perpendicular wing walls continuing in-line with abutment ends
                w90_len = min(14.0, max(5.5, 0.5 * (plh - wy_ab_s) + 5.0))
                w90_t = max(2.2, min(st_w, rw_t * 1.15))
                cad_rect(msp, sx_pl, ay0_pl - w90_len, w90_t, w90_len, layer="CONC_OUTLINE")
                cad_rect(msp, sx_pl, ay0_pl + wy_ab_s, w90_t, w90_len, layer="CONC_OUTLINE")
            elif spec["wing_wall_type"] == "l_shaped":
                # L-shaped wing walls: return leg back along -X then 90-degree outward flare along ±Y
                leg_x = max(4.5, rw_l * 0.72)
                leg_y = min(11.0, max(4.5, rw_l * 0.36))
                cad_pl(msp, [
                    (sx_pl, ay0_pl), (sx_pl - leg_x, ay0_pl), (sx_pl - leg_x, ay0_pl - leg_y),
                    (sx_pl - leg_x - rw_t, ay0_pl - leg_y), (sx_pl - leg_x - rw_t, ay0_pl + rw_t),
                    (sx_pl, ay0_pl + rw_t),
                ], layer="CONC_OUTLINE", close=True)
                cad_pl(msp, [
                    (sx_pl, ay0_pl + wy_ab_s), (sx_pl - leg_x, ay0_pl + wy_ab_s),
                    (sx_pl - leg_x, ay0_pl + wy_ab_s + leg_y), (sx_pl - leg_x - rw_t, ay0_pl + wy_ab_s + leg_y),
                    (sx_pl - leg_x - rw_t, ay0_pl + wy_ab_s - rw_t), (sx_pl, ay0_pl + wy_ab_s - rw_t),
                ], layer="CONC_OUTLINE", close=True)
            elif spec["wing_wall_type"] != "none":
                cad_rect(msp, sx_pl - rw_l, ay0_pl, rw_l, rw_t, layer="CONC_OUTLINE")
                cad_rect(msp, sx_pl - rw_l, ay0_pl + wy_ab_s - rw_t, rw_l, rw_t, layer="CONC_OUTLINE")
            # Section Cut Markers A-A and B-B
            cad_line(msp, px0 + plw * 0.5, py0 - 5.5, px0 + plw * 0.5, py0 + plh + 5.5, layer="CENTERLINE")
            cad_cut_marker(msp, "A", px0 + plw * 0.5, py0 + plh + 4.5, py0 - 4.5, direction=1)
            cad_line(msp, px0 - 5.5, py0 + plh * 0.5, px0 + plw + 5.5, py0 + plh * 0.5, layer="CENTERLINE")
            cad_cut_marker_horiz(msp, "B", px0 - 4.0, py0 + plh * 0.5, up=True)
            cad_cut_marker_horiz(msp, "B", px0 + plw + 4.0, py0 + plh * 0.5, up=True)
            # COMPLETE pile C/C longitudinal + transverse + edge-distance dimension chains!
            if (not is_open and not is_well) and Npx >= 2:
                xs_p = [px0] + [px0 + 0.5 * plw + dx for dx in pile_dx_s] + [px0 + plw]
                for ci in range(len(xs_p) - 1):
                    lbl_p = f"{int(e_x_eff)}" if (ci == 0 or ci == len(xs_p) - 2) else f"{int(Sp_x)}"
                    cad_dim_h(msp, xs_p[ci], xs_p[ci + 1], py0 + plh + 11.0, py0 + plh, lbl_p, h=1.60, style="AIC_DIM_SM")
                cad_dim_h(msp, px0, px0 + plw, py0 + plh + 21.0, py0 + plh, f"{int(Lx)}", h=1.85)
            else:
                cad_dim_h(msp, px0, px0 + plw, py0 + plh + 16.0, py0 + plh, f"{int(Lx)}", h=1.85)
            if (not is_open and not is_well) and Npy >= 2:
                ys_p = [py0] + [py0 + 0.5 * plh + dy for dy in pile_dy_s] + [py0 + plh]
                for ci in range(len(ys_p) - 1):
                    lbl_p = f"{int(e_y_eff)}" if (ci == 0 or ci == len(ys_p) - 2) else f"{int(Sp_y)}"
                    cad_dim_v(msp, ys_p[ci], ys_p[ci + 1], px0 - 11.0, px0, lbl_p, h=1.60, left=True, style="AIC_DIM_SM")
                cad_dim_v(msp, py0, py0 + plh, px0 - 23.0, px0, f"{int(Wy)}", h=1.85, left=True)
            else:
                cad_dim_v(msp, py0, py0 + plh, px0 - 16.0, px0, f"{int(Wy)}", h=1.85, left=True)
        else:
            # View 4: Bottom Mat (F1, F2) + Top Mat (F3, F4) + Side-Face Perimeter (F5) + Chairs (F6) — 100% VALID CAD_LAYERS!
            cad_rect(msp, px0 + cov_sc * 0.85, py0 + cov_sc * 0.85, plw - 1.7 * cov_sc, plh - 1.7 * cov_sc, layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "F5", px0 - 11.0, py0 + plh * 0.82, px0 + cov_sc * 0.85, py0 + plh * 0.82, r=2.6)
            # Mat chair markers (F6)
            cad_dot(msp, px0 + plw * 0.22, py0 + plh * 0.22, r=0.42, layer="REBAR_STIRRUP")
            cad_dot(msp, px0 + plw * 0.22, py0 + plh * 0.78, r=0.42, layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "F6", px0 - 11.0, py0 + plh * 0.22, px0 + plw * 0.22, py0 + plh * 0.22, r=2.6)
            y_bar1 = py0 + plh * 0.28
            x_tr1 = px0 + plw * 0.30
            cad_pl(msp, [(px0 + cov_sc, y_bar1), (px0 + plw - cov_sc, y_bar1)], layer="REBAR_MAIN")
            cad_k185_dist_track_v(msp, x_tr1, py0 + cov_sc, py0 + plh - cov_sc)
            cad_k185_dist_callout(msp, "F1", x_tr1, y_bar1, px0 + plw + 12.0, y_bar1 + 3.0, r=2.7)
            x_bar2 = px0 + plw * 0.68
            y_tr2 = py0 + plh * 0.68
            cad_k185_thick_rep_bar(msp, x_bar2, py0 + cov_sc, py0 + plh - cov_sc, layer="REBAR_STIRRUP")
            cad_k185_dist_track(msp, y_tr2, [px0 + cov_sc, px0 + plw - cov_sc], end_arrow=True)
            cad_k185_dist_callout(msp, "F2", x_bar2, y_tr2, x_bar2 + 1.85, py0 + plh + 13.0, r=2.7)
            y_bar3 = py0 + plh * 0.52
            cad_pl(msp, [(px0 + cov_sc + 1.2, y_bar3), (px0 + plw - cov_sc - 1.2, y_bar3)], layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "F3", px0 + plw + 12.0, y_bar3, px0 + plw - cov_sc - 1.2, y_bar3, r=2.6)
            x_bar4 = px0 + plw * 0.45
            cad_pl(msp, [(x_bar4, py0 + cov_sc + 1.2), (x_bar4, py0 + plh - cov_sc - 1.2)], layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "F4", x_bar4, py0 - 9.0, x_bar4, py0 + cov_sc + 1.2, r=2.6)
        cad_title_underlined(msp, ptitle, f"(SCALE {scale_lbl})", px0 + plw * 0.5, py0 - 20.0, h=1.70)

    # =========================================================================
    # VIEW 5 (UPPER-RIGHT-INNER, x ∈ [442, 566], y ∈ [345, 568]): PILE / WELL / OPEN ELEVATION
    # =========================================================================
    px_d, py_d = 496.0, 366.0
    if is_open:
        w5, h5 = Lx * sc_5, Dc * sc_5
        ts5 = max(10.0, min(w5 * 0.40, float(spec["T_stem"]) * sc_5))
        x5_0, y5_0 = px_d - 0.5 * w5, py_d + 20.0
        eh5_e = max(6.0, h5 * edge_ratio) if ftg_prof != "flat" else h5
        sx5_0 = max(x5_0 + 4.0, min(x5_0 + w5 - ts5 - 4.0, px_d + x_sc * sc_5 - 0.5 * ts5))
        if ftg_prof == "stepped":
            cad_pl(msp, [(x5_0, y5_0), (x5_0 + w5, y5_0), (x5_0 + w5, y5_0 + eh5_e), (sx5_0 + ts5 + 3.0, y5_0 + eh5_e), (sx5_0 + ts5 + 3.0, y5_0 + h5), (sx5_0 - 3.0, y5_0 + h5), (sx5_0 - 3.0, y5_0 + eh5_e), (x5_0, y5_0 + eh5_e)], layer="CONC_OUTLINE", close=True)
        elif ftg_prof == "sloped":
            cad_pl(msp, [(x5_0, y5_0), (x5_0 + w5, y5_0), (x5_0 + w5, y5_0 + eh5_e), (sx5_0 + ts5 + 3.0, y5_0 + h5), (sx5_0 - 3.0, y5_0 + h5), (x5_0, y5_0 + eh5_e)], layer="CONC_OUTLINE", close=True)
        else:
            cad_rect(msp, x5_0, y5_0, w5, h5, layer="CONC_OUTLINE")
        cad_pl(msp, [(sx5_0, y5_0 + h5), (sx5_0, y5_0 + h5 + 56.0)], layer="CONC_OUTLINE")
        cad_pl(msp, [(sx5_0 + ts5, y5_0 + h5), (sx5_0 + ts5, y5_0 + h5 + 56.0)], layer="CONC_OUTLINE")
        cad_jagged_break_line(msp, sx5_0 - 2.5, y5_0 + h5 + 56.0, sx5_0 + ts5 + 2.5, y5_0 + h5 + 56.0, layer="CONC_OUTLINE")
        cad_rect(msp, x5_0 - 2.5, y5_0 - 3.0, w5 + 5.0, 3.0, layer="CONC_HIDDEN")
        cad_pl(msp, [(x5_0 + 2.5, y5_0 + eh5_e - 3.0), (x5_0 + 2.5, y5_0 + 2.5), (x5_0 + w5 - 2.5, y5_0 + 2.5), (x5_0 + w5 - 2.5, y5_0 + eh5_e - 3.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(sx5_0 - 6.0, y5_0 + 4.2), (sx5_0 + 1.8, y5_0 + 4.2), (sx5_0 + 1.8, y5_0 + h5 + 52.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(sx5_0 + ts5 + 6.0, y5_0 + 4.2), (sx5_0 + ts5 - 1.8, y5_0 + 4.2), (sx5_0 + ts5 - 1.8, y5_0 + h5 + 52.0)], layer="REBAR_MAIN")
        cad_bar_range(
            msp,
            (x5_0 + 4.0, y5_0 + 0.5 * eh5_e),
            (x5_0 + w5 - 4.0, y5_0 + 0.5 * eh5_e),
            (x5_0 + 0.5 * w5, y5_0 + 2.5),
            f"F1:{spec['pcap_bars']['F1']['dia']}@{spec['pcap_bars']['F1']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.22,
        )
        cad_callout_bubble(msp, "F1", x5_0 - 8.5, y5_0 + 3.0, x5_0 + 4.0, y5_0 + 3.0, r=2.6)
        cad_callout_bubble(msp, "F7", sx5_0 + ts5 + 12.0, y5_0 + h5 + 28.0, sx5_0 + ts5 - 1.8, y5_0 + h5 + 28.0, r=2.6)
        cad_title_underlined(msp, f"ABUTMENT {fa_kind.upper()} FOOTING DETAIL", f"({ftg_prof.upper()} · SCALE {lbl_5})", px_d, py_d - 6.0, h=1.65)
    elif is_well:
        wo5, wi5 = well_od * sc_5, well_id * sc_5
        wcap5 = min(76.0, max(wo5 + 8.0, Lx * sc_5))
        hcap5 = max(14.0, min(30.0, Dc * sc_5))
        curb5 = max(14.0, min(26.0, (wo5 - wi5) * 0.72))
        st5 = max(3.5, 0.5 * (wo5 - wi5))
        cad_pl(msp, [(px_d - 0.5 * wo5, py_d + 132.0), (px_d - 0.5 * wo5, py_d), (px_d + 0.5 * wo5, py_d), (px_d + 0.5 * wo5, py_d + 132.0)], layer="CONC_OUTLINE")
        cad_pl(msp, [(px_d - 0.5 * wo5 + 1.5, py_d), (px_d - 0.5 * wi5, py_d + curb5), (px_d - 0.5 * wi5, py_d + 132.0)], layer="CONC_HIDDEN")
        cad_pl(msp, [(px_d + 0.5 * wo5 - 1.5, py_d), (px_d + 0.5 * wi5, py_d + curb5), (px_d + 0.5 * wi5, py_d + 132.0)], layer="CONC_HIDDEN")
        cad_rect(msp, px_d - 0.5 * wcap5, py_d + 132.0, wcap5, hcap5, layer="CONC_OUTLINE")
        cad_jagged_break_line(msp, px_d - 0.5 * wo5 - 3.0, py_d + 66.0, px_d + 0.5 * wo5 + 3.0, py_d + 66.0, layer="CONC_OUTLINE")
        for xw_r in (px_d - 0.5 * wo5 + 0.22 * st5, px_d - 0.5 * wi5 - 0.22 * st5, px_d + 0.5 * wi5 + 0.22 * st5, px_d + 0.5 * wo5 - 0.22 * st5):
            cad_line(msp, xw_r, py_d + 5.0, xw_r, py_d + 132.0 + hcap5 - 3.0, layer="REBAR_MAIN")
        cad_bar_range(
            msp,
            (px_d, py_d + curb5 + 4.0),
            (px_d, py_d + 124.0),
            (px_d + 0.5 * wi5 + 0.5 * st5, py_d + 96.0),
            f"WL2:{spec['pcap_bars']['WL2']['dia']}@{spec['pcap_bars']['WL2']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.22,
        )
        cad_callout_bubble(msp, "WL1", px_d - 0.5 * wo5 - 10.0, py_d + 96.0, px_d - 0.5 * wo5 + 0.22 * st5, py_d + 96.0, r=2.6)
        cad_callout_bubble(msp, "WL2", px_d + 0.5 * wo5 + 10.0, py_d + 96.0, px_d + 0.5 * wo5 - 1.5, py_d + 96.0, r=2.6)
        cad_callout_bubble(msp, "WL3", px_d + 0.5 * wo5 + 10.0, py_d + 14.0, px_d + 0.5 * wi5 + 2.0, py_d + curb5 * 0.65, r=2.6)
        cad_dim_v(msp, py_d, py_d + 132.0, px_d - 0.5 * wo5 - 14.0, px_d - 0.5 * wo5, f"Df={int(well_len)}", h=1.75, left=True, style="AIC_DIM_SM")
        cad_title_underlined(msp, f"WELL STEINING & CURB ({int(well_od)} DIA)", f"(SCALE {lbl_5})", px_d, py_d - 12.0, h=1.65)
    else:
        pw5 = Dp * sc_5
        cap5_w = min(68.0, pw5 + 24.0)
        cap5_h = Dc * sc_5
        anch5_h = min(cap5_h - 3.0, max(12.0, anch_vert_mm * sc_5))
        embed5_s = embed_mm * sc_5
        b_in = max(2.2, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc_5)
        hook5_in = min(b_in * 0.85, max(3.5, anch_hook_mm * sc_5))
        shaft_h5 = 132.0
        cad_rect(msp, px_d - 0.5 * pw5, py_d, pw5, shaft_h5 + embed5_s, layer="CONC_OUTLINE")
        cad_rect(msp, px_d - 0.5 * cap5_w, py_d + shaft_h5, cap5_w, cap5_h, layer="CONC_OUTLINE")
        cad_line(msp, px_d - 0.5 * pw5, py_d + shaft_h5 + embed5_s, px_d + 0.5 * pw5, py_d + shaft_h5 + embed5_s, layer="CONC_HIDDEN")
        cad_jagged_break_line(msp, px_d - 0.5 * pw5 - 3.0, py_d + 66.0, px_d + 0.5 * pw5 + 3.0, py_d + 66.0, layer="CONC_OUTLINE")
        cad_pl(msp, [(px_d - b_in, py_d + 3.5), (px_d - b_in, py_d + shaft_h5 + anch5_h), (px_d - b_in + hook5_in, py_d + shaft_h5 + anch5_h)], layer="REBAR_MAIN")
        cad_pl(msp, [(px_d + b_in, py_d + 3.5), (px_d + b_in, py_d + shaft_h5 + anch5_h), (px_d + b_in - hook5_in, py_d + shaft_h5 + anch5_h)], layer="REBAR_MAIN")
        # Dynamically computed confining link positions (derived from PP2a/PP2b actual pitch!)
        sp7_mm = float(spec["pcap_bars"]["PP2a"]["spacing"] or 100)
        sp8_mm = float(spec["pcap_bars"]["PP2b"]["spacing"] or 150)
        dy_end = max(2.8, min(5.5, (sp7_mm / 100.0) * 4.2))
        dy_mid = max(6.5, min(14.0, (sp8_mm / 150.0) * 10.5))
        y_top_links = [shaft_h5 - 2.0 - k * dy_end for k in range(max(3, min(7, int(24.0 / dy_end))))]
        y_bot_links = [5.0 + k * dy_end for k in range(max(3, min(6, int(20.0 / dy_end))))]
        y_mid_start = (y_bot_links[-1] + 8.0) if y_bot_links else 28.0
        y_mid_end = (y_top_links[-1] - 8.0) if y_top_links else 104.0
        n_mid_lk = max(3, min(10, int((y_mid_end - y_mid_start) / dy_mid)))
        y_mid_links = [y_mid_start + k * (y_mid_end - y_mid_start) / max(1, n_mid_lk - 1) for k in range(n_mid_lk)]
        for y_sp in (y_top_links + y_mid_links + y_bot_links):
            cad_pl(msp, [(px_d - b_in, py_d + y_sp), (px_d + b_in, py_d + y_sp)], layer="REBAR_STIRRUP")
        # IS:2502 Bar Distribution Range Paths for PP2a (Ends) & PP2b (Mid-Shaft)
        cad_bar_range(
            msp,
            (px_d, py_d + min(y_top_links)),
            (px_d, py_d + max(y_top_links)),
            (px_d, py_d + 0.5 * (min(y_top_links) + max(y_top_links))),
            f"PP2a:{spec['pcap_bars']['PP2a']['dia']}@{int(sp7_mm)}",
            mark=None,
            is_crossing=True,
            text_h=1.18,
        )
        cad_k185_dist_callout(msp, "PP2a", px_d, py_d + 0.5 * (min(y_top_links) + max(y_top_links)), px_d + 0.5 * pw5 + 14.0, py_d + 118.0, r=2.6)
        cad_bar_range(
            msp,
            (px_d, py_d + y_mid_start),
            (px_d, py_d + y_mid_end),
            (px_d, py_d + 0.5 * (y_mid_start + y_mid_end)),
            f"PP2b:{spec['pcap_bars']['PP2b']['dia']}@{int(sp8_mm)}",
            mark=None,
            is_crossing=True,
            text_h=1.18,
        )
        cad_k185_dist_callout(msp, "PP2b", px_d, py_d + 0.5 * (y_mid_start + y_mid_end), px_d + 0.5 * pw5 + 14.0, py_d + 66.0, r=2.6)
        cad_k185_dist_track_v(msp, px_d, py_d + min(y_bot_links), py_d + max(y_bot_links))
        cad_k185_dist_callout(msp, "PP2a", px_d, py_d + 0.5 * (min(y_bot_links) + max(y_bot_links)), px_d + 0.5 * pw5 + 14.0, py_d + 14.0, r=2.6)
        cad_callout_bubble(msp, "PP1", px_d - 0.5 * pw5 - 11.0, py_d + 92.0, px_d - b_in, py_d + 92.0, r=2.6)
        cad_dim_v(msp, py_d, py_d + shaft_h5, px_d - 0.5 * pw5 - 18.0, px_d - 0.5 * pw5, f"L={int(L_pile)}", h=1.70, left=True, style="AIC_DIM_SM")
        cad_dim_v(msp, py_d + shaft_h5, py_d + shaft_h5 + anch5_h, px_d + 0.5 * cap5_w + 8.0, px_d + b_in, f"{int(anch_vert_mm)}", h=1.65, left=False, style="AIC_DIM_SM")
        cad_title_underlined(msp, f"R/F DETAILS OF {int(Dp)} DIA PILE", f"(Ld={int(Ld_mm)}mm · SCALE {lbl_5})", px_d, py_d - 12.0, h=1.65)

    # =========================================================================
    # UPPER-RIGHT-OUTER (x ∈ [574, 824], y ∈ [340, 574]): COMPACT SCHEDULE (8.4mm) + NOTES BOX
    # =========================================================================
    p_rows = [(mk, str(b["dia"]), str(b["spec"]), str(int(b["cut_len"])), str(b["shape"])) for mk, b in spec["pcap_bars"].items()]
    if is_open:
        sched_t = "ABUTMENT OPEN FOOTING / RAFT SCHEDULE"
        notes = [
            f"GENERAL NOTES (ABUTMENT {fa_kind.upper()} FOOTING — {ftg_prof.upper()}):",
            f"1. CONCRETE: FOOTING = M{spec['fck']}, PCC = M15 ({int(spec['pcc_t'])}mm). STEEL: {spec['grade_steel']}.",
            f"2. CLEAR COVER: FOOTING = {int(spec['cov_pcap'])}mm, STEM = {int(spec['cov_wall'])}mm (IRC:112).",
            "3. DEV. LENGTH Ld = MAX(45D, 750mm); LAP = 1.4 Ld (MAX 50% AT ONE SEC.).",
            "4. ABUTMENT STARTER BARS (F7) SHALL BE TIED TO BOTTOM MAT BEFORE POUR.",
            f"5. TOTAL FOUNDATION STEEL = {fnd_steel_kg:,.1f} kg ({len(p_rows)} MARKS).",
        ]
    elif is_well:
        sched_t = "ABUTMENT WELL CAISSON & CAP SCHEDULE"
        notes = [
            "GENERAL NOTES (ABUTMENT WELL CAISSON & CAP — IRC:78):",
            f"1. CONCRETE: STEINING / CURB / CAP = M{spec['fck']}; PLUG = M20. STEEL: {spec['grade_steel']}.",
            f"2. CLEAR COVER: STEINING = {int(spec['cov_pile'])}mm, WELL CAP = {int(spec['cov_pcap'])}mm.",
            "3. DEV. LENGTH Ld = MAX(45D, 750mm); CUTTING EDGE CURB = 37 DEG INCLINED.",
            "4. ABUTMENT STARTER BARS SHALL BE LEFT IN POSITION WHILE CASTING WELL CAP.",
            f"5. TOTAL WELL & CAP STEEL = {fnd_steel_kg:,.1f} kg ({len(p_rows)} MARKS).",
        ]
    else:
        sched_t = "PILE & PILE CAP (PG1) REINFORCEMENT SCHEDULE"
        notes = [
            "GENERAL NOTES (PILE & PILE CAP — IS:2911 / IRC:78 / IRC:112):",
            f"1. CONCRETE: PILE = M{spec['fck']}, CAP = M{spec['fck']}, PCC = M15 ({int(spec['pcc_t'])}mm).",
            f"2. STEEL: {spec['grade_steel']} (IS:1786). COVER: PILE = {int(spec['cov_pile'])}mm, CAP = {int(spec['cov_pcap'])}mm.",
            f"3. PILE EMBEDMENT INTO CAP = {int(embed_mm)}mm (IS:2911 CL. 6.12.7 / IRC:78 CL. 709.5.2).",
            f"4. PILE BAR ANCHORAGE Ld = MAX(45D, 750) = {int(Ld_mm)}mm ({int(anch_vert_mm)}v + {int(anch_hook_mm)}h INWARD).",
            "5. ABUTMENT STARTER BARS SHALL BE TIED TO BOTTOM MAT PRIOR TO POURING CAP.",
            f"6. VERIFY PILE CAPACITY BY LOAD TEST (IS:2911-4). TOTAL FDN STEEL = {fnd_steel_kg:,.1f} kg.",
        ]
        if spec.get("stem_governed_pcap_tt"):
            notes.append(f"7. CAP WIDTH W_TT={int(Wy)}mm GOVERNED BY ABUTMENT STEM ({int(spec['W_abut'])}+1000mm) OVER 150mm PILE OVH.")
    row_h_s1 = 8.2 if len(p_rows) >= 9 else 8.8
    y_after = _draw_schedule_table(msp, 574.0, 574.0, [18.0, 15.0, 74.0, 32.0, 111.0], sched_t, p_rows, row_h=row_h_s1)
    # Framed General Notes box cleanly below Schedule Table
    notes_top = y_after - 5.5
    note_step = 7.0 if len(notes) >= 8 else 7.4
    notes_h = len(notes) * note_step + 7.5
    cad_rect(msp, 574.0, notes_top - notes_h, 250.0, notes_h, layer="TABLE_GRID")
    for i, ln in enumerate(notes):
        cad_text(msp, ln, 578.0, notes_top - 5.0 - i * note_step, h=1.42 if i == 0 else 1.20, layer="TEXT_TITLE" if i == 0 else "TEXT_NOTE")

    # =========================================================================
    # LOWER-RIGHT BAND (x ∈ [442, 824], y ∈ [64, 330]): ZERO DEAD ZONE!
    #   VIEW 6 (x ∈ [446, 622]): SECTION C-C (PILE SECTION / WELL STEINING / FOOTING MAT)
    #   VIEW 7 (x ∈ [634, 822]): ENLARGED PILE-TO-CAP ANCHORAGE & EMBEDMENT DETAIL
    # =========================================================================
    scx, scy = 532.0, 196.0
    ax_c, ay_c = 728.0, 146.0
    if is_open:
        bw6, bh6 = Lx * sc_6, Dc * sc_6
        cad_rect(msp, scx - 0.5 * bw6, scy - 0.5 * bh6, bw6, bh6, layer="CONC_OUTLINE")
        cad_rect(msp, scx - 0.5 * bw6 + 2.4, scy - 0.5 * bh6 + 2.4, bw6 - 4.8, bh6 - 4.8, layer="REBAR_MAIN")
        for kd in range(8):
            xd = scx - 0.5 * bw6 + 5.0 + kd * max(2.0, bw6 - 10.0) / 7.0
            cad_dot(msp, xd, scy - 0.5 * bh6 + 3.6, r=0.42, layer="REBAR_STIRRUP")
            cad_dot(msp, xd, scy + 0.5 * bh6 - 3.6, r=0.42, layer="REBAR_STIRRUP")
        cad_dim_v(msp, scy - 0.5 * bh6, scy + 0.5 * bh6, scx + 0.5 * bw6 + 11.0, scx + 0.5 * bw6, f"D={int(Dc)}", h=1.70, left=False, style="AIC_DIM_SM")
        cad_dim_h(msp, scx - 0.5 * bw6, scx + 0.5 * bw6, scy + 0.5 * bh6 + 10.0, scy + 0.5 * bh6, f"B={int(Lx)}", h=1.70, style="AIC_DIM_SM")
        cad_title_underlined(msp, "FOOTING MAT DETAIL (SEC C-C)", f"(SCALE {lbl_6})", scx, scy - 0.5 * bh6 - 18.0, h=1.65)

        # View 7: Enlarged Stem-to-Footing Starter Anchorage Detail
        ts7 = float(spec["T_stem"]) * sc_7
        dc7 = Dc * sc_7
        fw7 = min(130.0, ts7 * 2.4)
        cad_rect(msp, ax_c - 0.5 * fw7, ay_c, fw7, dc7, layer="CONC_OUTLINE")
        cad_pl(msp, [(ax_c - 0.5 * ts7, ay_c + dc7), (ax_c - 0.5 * ts7, ay_c + dc7 + 44.0)], layer="CONC_OUTLINE")
        cad_pl(msp, [(ax_c + 0.5 * ts7, ay_c + dc7), (ax_c + 0.5 * ts7, ay_c + dc7 + 44.0)], layer="CONC_OUTLINE")
        cad_jagged_break_line(msp, ax_c - 0.5 * ts7 - 3.0, ay_c + dc7 + 44.0, ax_c + 0.5 * ts7 + 3.0, ay_c + dc7 + 44.0, layer="CONC_OUTLINE")
        c7 = max(2.2, float(spec["cov_pcap"]) * sc_7)
        cad_line(msp, ax_c - 0.5 * fw7 + c7, ay_c + c7, ax_c + 0.5 * fw7 - c7, ay_c + c7, layer="REBAR_MAIN")
        cad_pl(msp, [(ax_c - 0.5 * ts7 - 12.0, ay_c + c7 + 1.8), (ax_c - 0.5 * ts7 + c7, ay_c + c7 + 1.8), (ax_c - 0.5 * ts7 + c7, ay_c + dc7 + 40.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(ax_c + 0.5 * ts7 + 12.0, ay_c + c7 + 1.8), (ax_c + 0.5 * ts7 - c7, ay_c + c7 + 1.8), (ax_c + 0.5 * ts7 - c7, ay_c + dc7 + 40.0)], layer="REBAR_MAIN")
        cad_dim_v(msp, ay_c, ay_c + dc7, ax_c - 0.5 * fw7 - 12.0, ax_c - 0.5 * fw7, f"{int(Dc)}", h=1.70, left=True, style="AIC_DIM_SM")
        cad_callout_bubble(msp, "F7", ax_c + 0.5 * ts7 + 16.0, ay_c + dc7 + 22.0, ax_c + 0.5 * ts7 - c7, ay_c + dc7 + 22.0, r=2.6)
        cad_title_underlined(msp, "STEM-TO-FOOTING STARTER ANCHORAGE", f"(SCALE {lbl_7})", ax_c, ay_c - 18.0, h=1.65)
    elif is_well:
        scr = 0.5 * well_od * sc_6
        scr_i = 0.5 * well_id * sc_6
        cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr_i, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr - 2.0, layer="REBAR_STIRRUP")
        cad_circle(msp, scx, scy, r=scr_i + 2.0, layer="REBAR_STIRRUP")
        for k in range(20):
            ang = k * 2.0 * math.pi / 20.0
            cad_dot(msp, scx + (scr - 3.1) * math.cos(ang), scy + (scr - 3.1) * math.sin(ang), r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, scx + (scr_i + 3.1) * math.cos(ang), scy + (scr_i + 3.1) * math.sin(ang), r=0.42, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "WL1", scx - scr - 11.0, scy, scx - (scr - 3.1), scy, r=2.6)
        cad_callout_bubble(msp, "WL2", scx + scr + 11.0, scy, scx + (scr - 2.0), scy, r=2.6)
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"O.D.{int(well_od)}/I.D.{int(well_id)}", h=1.65, style="AIC_DIM_SM")
        cad_title_underlined(msp, "SECTION C-C (WELL STEINING)", f"(STEINING {int(spec['well_stein'])}mm · SCALE {lbl_6})", scx, scy - scr - 16.0, h=1.65)

        # View 7: Enlarged 37-deg Cutting Curb Detail
        st7 = float(spec["well_stein"]) * sc_7
        curb_h7 = max(36.0, st7 * 1.45)
        cad_pl(msp, [(ax_c - 0.5 * st7, ay_c + curb_h7 + 26.0), (ax_c - 0.5 * st7, ay_c), (ax_c - 0.5 * st7 + 4.0, ay_c), (ax_c + 0.5 * st7, ay_c + curb_h7), (ax_c + 0.5 * st7, ay_c + curb_h7 + 26.0)], layer="CONC_OUTLINE", close=True)
        cad_line(msp, ax_c - 0.5 * st7 + 3.0, ay_c + 4.0, ax_c + 0.5 * st7 - 3.0, ay_c + curb_h7, layer="REBAR_MAIN")
        cad_line(msp, ax_c - 0.5 * st7 + 3.0, ay_c + 4.0, ax_c - 0.5 * st7 + 3.0, ay_c + curb_h7 + 22.0, layer="REBAR_MAIN")
        cad_line(msp, ax_c + 0.5 * st7 - 3.0, ay_c + curb_h7, ax_c + 0.5 * st7 - 3.0, ay_c + curb_h7 + 22.0, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "WL3", ax_c + 0.5 * st7 + 14.0, ay_c + curb_h7 * 0.5, ax_c, ay_c + curb_h7 * 0.5, r=2.6)
        cad_dim_h(msp, ax_c - 0.5 * st7, ax_c + 0.5 * st7, ay_c + curb_h7 + 34.0, ay_c + curb_h7 + 26.0, f"{int(spec['well_stein'])}", h=1.65, style="AIC_DIM_SM")
        cad_title_underlined(msp, "ENLARGED WELL CURB DETAIL (37 DEG)", f"(SCALE {lbl_7})", ax_c, ay_c - 16.0, h=1.65)
    else:
        # VIEW 6: SECTION C-C (PILE CROSS-SECTION) AT EXACT SNAPPED SCALE (1:20 or 1:25)
        scr = 0.5 * Dp * sc_6
        cov_c6 = max(2.2, float(spec["cov_pile"]) * sc_6)
        n_p_bars = int(spec["n_pile_vert"])
        d_p_bars = int(spec["d_pile_vert"])
        cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr - cov_c6, layer="REBAR_STIRRUP")
        r_dot = scr - cov_c6 - 1.2
        for k in range(n_p_bars):
            ang = k * 2.0 * math.pi / float(n_p_bars)
            cad_dot(msp, scx + r_dot * math.cos(ang), scy + r_dot * math.sin(ang), r=0.42, layer="REBAR_MAIN")
        # Cross centerlines
        cad_line(msp, scx - scr - 5.0, scy, scx + scr + 5.0, scy, layer="CENTERLINE")
        cad_line(msp, scx, scy - scr - 5.0, scx, scy + scr + 5.0, layer="CENTERLINE")
        cad_callout_bubble(msp, "PP1", scx - scr - 14.0, scy + 8.0, scx - r_dot, scy + 4.0, r=2.7)
        cad_callout_bubble(msp, "PP2a", scx + scr + 14.0, scy + 8.0, scx + (scr - cov_c6), scy + 4.0, r=2.7)
        cad_leader_arrow(msp, scx + (scr - 0.5 * cov_c6), scy - 6.0, scx + scr + 10.0, scy - 16.0, scx + scr + 15.0, [f"COVER {int(spec['cov_pile'])}mm", "CLEAR"], h=1.22)
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 12.0, scy + scr, f"{int(Dp)} DIA ({n_p_bars}-{d_p_bars} DIA)", h=1.75)
        cad_title_underlined(msp, "SECTION C-C (PILE CROSS-SECTION)", f"(SCALE {lbl_6})", scx, scy - scr - 18.0, h=1.68)

        # VIEW 7: ENLARGED PILE-TO-CAP ANCHORAGE & HEAD EMBEDMENT DETAIL (EXACT SNAPPED SCALE 1:20/1:25)
        pw7 = Dp * sc_7
        cap7_w = min(132.0, pw7 * 2.15)
        cap7_h = Dc * sc_7
        emb7 = embed_mm * sc_7
        pcc7 = max(2.2, float(spec["pcc_t"]) * sc_7)
        cov7_p = max(2.0, float(spec["cov_pile"]) * sc_7)
        cov7_c = max(2.0, float(spec["cov_pcap"]) * sc_7)
        anch7_v = min(cap7_h - cov7_c - 1.5, anch_vert_mm * sc_7)
        anch7_h = min(0.5 * pw7 - cov7_p - 1.0, max(4.5, anch_hook_mm * sc_7))
        p_tail7 = 30.0

        # Concrete Pile Cap + Broken PCC + Embedded Pile Head + Zig-zag break at bottom of pile
        y_cap7 = ay_c + p_tail7
        cad_rect(msp, ax_c - 0.5 * cap7_w, y_cap7, cap7_w, cap7_h, layer="CONC_OUTLINE")
        _draw_broken_pcc_ab(msp, ax_c - 0.5 * cap7_w - 2.0, ax_c + 0.5 * cap7_w + 2.0, y_cap7, pcc7, [(ax_c - 0.5 * pw7, ax_c + 0.5 * pw7)])
        cad_pl(msp, [
            (ax_c - 0.5 * pw7, ay_c), (ax_c - 0.5 * pw7, y_cap7 + emb7),
            (ax_c + 0.5 * pw7, y_cap7 + emb7), (ax_c + 0.5 * pw7, ay_c),
        ], layer="CONC_OUTLINE")
        cad_line(msp, ax_c - 0.5 * pw7, y_cap7 + emb7, ax_c + 0.5 * pw7, y_cap7 + emb7, layer="CONC_HIDDEN")
        cad_jagged_break_line(msp, ax_c - 0.5 * pw7 - 3.5, ay_c, ax_c + 0.5 * pw7 + 3.5, ay_c, layer="CONC_OUTLINE")
        cad_line(msp, ax_c, ay_c - 4.0, ax_c, y_cap7 + cap7_h + 6.0, layer="CENTERLINE")

        # Bottom & Top Cap Mats (F1, F2 dots, F3, F4 dots) seated cleanly above pile head
        y_mat_b = max(y_cap7 + emb7 + 2.2, y_cap7 + cov7_c)
        y_mat_t = y_cap7 + cap7_h - cov7_c
        cad_line(msp, ax_c - 0.5 * cap7_w + 2.0, y_mat_b, ax_c + 0.5 * cap7_w - 2.0, y_mat_b, layer="REBAR_MAIN")
        cad_line(msp, ax_c - 0.5 * cap7_w + 2.0, y_mat_t, ax_c + 0.5 * cap7_w - 2.0, y_mat_t, layer="REBAR_MAIN")
        for kd7 in range(7):
            xd7 = ax_c - 0.5 * cap7_w + 6.0 + kd7 * (cap7_w - 12.0) / 6.0
            cad_dot(msp, xd7, y_mat_b + 1.2, r=0.42, layer="REBAR_STIRRUP")
            cad_dot(msp, xd7, y_mat_t - 1.2, r=0.42, layer="REBAR_STIRRUP")

        # Pile Longitudinal Bars PP1 rising anch_vert_mm + inward 90 deg L-hook (>=12d) + Confining Links PP2a
        b_off7 = 0.5 * pw7 - cov7_p - 0.8
        for sgn7 in (-1.0, 1.0):
            xb7 = ax_c + sgn7 * b_off7
            cad_pl(msp, [(xb7, ay_c + 2.5), (xb7, y_cap7 + anch7_v), (xb7 - sgn7 * anch7_h, y_cap7 + anch7_v)], layer="REBAR_MAIN")
        for kl in range(5):
            yl7 = ay_c + 5.0 + kl * (p_tail7 - 6.0) / 4.0
            cad_line(msp, ax_c - b_off7, yl7, ax_c + b_off7, yl7, layer="REBAR_STIRRUP")

        # Full Native Dimensions + Callouts on View 7
        cad_dim_v(msp, y_cap7, y_cap7 + cap7_h, ax_c - 0.5 * cap7_w - 12.0, ax_c - 0.5 * cap7_w, f"{int(Dc)}", h=1.65, left=True, style="AIC_DIM_SM")
        cad_dim_v(msp, y_cap7, y_cap7 + anch7_v, ax_c + 0.5 * cap7_w + 10.0, ax_c + b_off7, f"{int(anch_vert_mm)}", h=1.60, left=False, style="AIC_DIM_SM")
        cad_dim_h(msp, ax_c - 0.5 * pw7, ax_c + 0.5 * pw7, ay_c - 9.0, ay_c, f"{int(Dp)} DIA", h=1.65, style="AIC_DIM_SM")
        cad_leader_arrow(
            msp, ax_c + 0.5 * pw7, y_cap7 + emb7,
            ax_c + 0.5 * cap7_w + 8.0, y_cap7 - 6.0, ax_c + 0.5 * cap7_w + 13.0,
            [f"{int(embed_mm)}mm EMBED.", "IS:2911 CL.6.12.7"], h=1.18,
        )
        cad_callout_bubble(msp, "PP1", ax_c - 0.5 * pw7 - 14.0, ay_c + 0.28 * p_tail7, ax_c - b_off7, ay_c + 0.28 * p_tail7, r=2.6)
        cad_callout_bubble(msp, "F1", ax_c - 0.5 * cap7_w + 8.0, y_cap7 - 6.0, ax_c - 0.5 * cap7_w + 14.0, y_mat_b, r=2.6)
        cad_title_underlined(msp, "PILE-TO-CAP ANCHORAGE DETAIL", f"(Ld={int(Ld_mm)}mm · SCALE {lbl_7})", ax_c, ay_c - 24.0, h=1.65)

    enforce_cad_dxf_standards(doc)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_sheet_02_wall_abutment_return_dirt(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    """Sheet 02 — Consulting Abutment Rebuild: L-L Section + Full T-T Front Elevation + True Shapes + Scaled Pedestal + Gap-Free Compact BBS."""
    doc, msp = new_consultant_dxf()
    reg = build_pile_abutment_bar_registry(spec)
    abut_t = str(spec.get("abut_type") or "wall").lower()
    cap_prof = str(spec.get("abut_cap_profile") or "curved").lower()
    wing_t = str(spec.get("wing_wall_type") or "return").lower()
    wing_deg = float(spec.get("wing_splay_deg") or 0.0)

    T_s, H_s = float(spec["T_stem"]), float(spec["H_stem"])
    W_a = float(spec["W_abut"])
    W_c, H_c = float(spec["W_cap"]), float(spec["H_cap"])
    H_cb = float(spec["H_cap_bevel"])
    T_d, H_d = float(spec["T_dirt"]), float(spec["H_dirt"])
    Dc = float(spec["D_pcap"])
    T_ret, L_ret = float(spec["T_ret"]), float(spec["L_ret"])
    corbel_proj, corbel_h, corbel_drop = float(spec["corbel_proj"]), float(spec["corbel_h"]), float(spec["corbel_drop"])
    ped_l, ped_w, ped_h = float(spec["ped_l"]), float(spec["ped_w"]), float(spec["ped_h"])
    n_girders = int(spec["n_girders"])
    g_sp = float(spec["girder_spacing"])
    cov_w = float(spec["cov_wall"])

    # Exact snapped architectural scales for EVERY view on Sheet 02!
    H_tot_mm = Dc + H_s + H_c + H_d
    sc_ll, den_ll, lbl_ll = _snap_cad_scale(
        min(168.0 / max(1.0, H_tot_mm), (78.0 if abut_t == "counterfort" else 42.0) / max(1.0, W_c + (float(spec["L_cfort"]) if abut_t == "counterfort" else 0.0))),
        min_den=30, max_den=125,
    )
    if wing_t == "straight_90":
        wing_extra_tt = 2.0 * L_ret
    elif wing_t == "l_shaped":
        wing_extra_tt = 2.0 * (L_ret * 0.45)
    elif 0.0 < wing_deg < 89.0:
        wing_extra_tt = 2.0 * L_ret * math.sin(math.radians(wing_deg))
    else:
        wing_extra_tt = 0.0
    sc_tt, den_tt, lbl_tt = _snap_cad_scale(min(210.0 / max(1.0, W_a + wing_extra_tt + 800.0), 148.0 / max(1.0, H_tot_mm)), min_den=50, max_den=200)
    sc_cap, den_cap, lbl_cap = _snap_cad_scale(min(92.0 / max(1.0, W_c), 46.0 / max(1.0, H_c)), min_den=20, max_den=50)
    sc_ped, den_ped, lbl_ped = _snap_cad_scale(min(54.0 / max(1.0, max(ped_l, ped_w)), 44.0 / max(1.0, ped_h + 250.0)), min_den=20, max_den=40)
    sc_j, den_j, lbl_j = _snap_cad_scale(min(30.0 / max(300.0, T_ret), 48.0 / max(600.0, T_s)), min_den=20, max_den=50)
    sc_corb, den_corb, lbl_corb = _snap_cad_scale(min(64.0 / max(1.0, T_d + corbel_proj + 350.0), 56.0 / max(1.0, corbel_h + corbel_drop + 350.0)), min_den=20, max_den=40)
    sc_lnk, den_lnk, lbl_lnk = _snap_cad_scale(min(96.0 / max(1.0, T_s * 1.4), 32.0 / max(1.0, T_s)), min_den=20, max_den=50)

    scales_u = []
    for sl in (lbl_ll, lbl_tt, lbl_cap, lbl_ped, lbl_j, lbl_corb):
        if sl not in scales_u:
            scales_u.append(sl)
    abut_lbl = "COUNTERFORT" if abut_t == "counterfort" else ("SPILL-THROUGH" if abut_t == "spill" else "WALL-TYPE")
    if wing_t == "straight_90":
        wing_lbl = "STRAIGHT 90 DEG WING"
    elif wing_t == "l_shaped":
        wing_lbl = "L-SHAPED WING WALL"
    elif wing_deg > 0:
        wing_lbl = f"SPLAYED {int(wing_deg)} DEG WING"
    elif wing_t == "none":
        wing_lbl = "NO WING"
    else:
        wing_lbl = "SOLID RETURN WALL"
    n_marks_s2 = len(spec["wall_bars"])

    draw_a1_border_and_titleblock(
        msp,
        title=f"{abut_lbl} ABUTMENT, {wing_lbl}, DIRT WALL & {cap_prof.upper()} CAP — REINF.",
        subtitle=f"TYPE: {abut_lbl} ({int(T_s)}x{int(W_a)}mm) · CAP: {cap_prof.upper()} ({int(W_c)}x{int(H_c)}mm) · DIRT WALL {int(T_d)}x{int(H_d)}mm · {wing_lbl}",
        dwg_no="AIC/AB-02/SH-02",
        scale_txt=" / ".join(scales_u[:4]),
        sheet_meta=f"W1..W{n_marks_s2} ({n_marks_s2} SEQ. MARKS) · CORBEL DETAIL Y + PEDESTALS · TOTAL ABUT STEEL = {reg['total_steel_kg_per_abutment']:,.1f} kg",
        project_title=f"SHARED SUBSTRUCTURE — {abut_lbl} ABUTMENT",
    )

    # =========================================================================
    # VIEW 1 (TOP-LEFT, x ∈ [20, 198], y ∈ [345, 568]): LONGITUDINAL SECTION (L-L)
    # =========================================================================
    cx, y0 = 122.0, 368.0
    dc_s, hs_s, hc_s, hd_s = Dc * sc_ll, H_s * sc_ll, H_c * sc_ll, H_d * sc_ll
    ts_s, wc_s, td_s = T_s * sc_ll, W_c * sc_ll, T_d * sc_ll
    hbv_s = H_cb * sc_ll
    cov_ll = max(1.3, cov_w * sc_ll)
    yc0 = y0 + dc_s + hs_s
    y_cap_top = yc0 + hc_s
    y_dw_top = y_cap_top + hd_s

    # Pile Cap slice below stem (wider on earth side when counterfort)
    cap_l_ext = max(wc_s * 1.10, (float(spec["L_cfort"]) + 0.5 * T_s + 250.0) * sc_ll if abut_t == "counterfort" else wc_s * 1.10)
    cap_r_ext = wc_s * 0.95
    cad_rect(msp, cx - cap_l_ext, y0, cap_l_ext + cap_r_ext, dc_s, layer="CONC_OUTLINE")

    # Stem Concrete Outline depending on `abut_type` (`wall` / `counterfort` / `spill`)
    if abut_t == "counterfort":
        l_cf_s = float(spec["L_cfort"]) * sc_ll
        # Stem wall + triangular counterfort rib projecting on earth (-X) side
        cad_rect(msp, cx - 0.5 * ts_s, y0 + dc_s, ts_s, hs_s, layer="CONC_OUTLINE")
        cad_pl(
            msp,
            [(cx - 0.5 * ts_s, y0 + dc_s), (cx - 0.5 * ts_s - l_cf_s, y0 + dc_s),
             (cx - 0.5 * ts_s - l_cf_s * 0.14, yc0), (cx - 0.5 * ts_s, yc0)],
            layer="CONC_OUTLINE", close=True,
        )
        # Counterfort inclined tension steel (W25) + horizontal shear ties (W26)
        cad_pl(
            msp,
            [(cx - 0.5 * ts_s - l_cf_s + 2.2, y0 + 2.5),
             (cx - 0.5 * ts_s - l_cf_s + 2.2, y0 + dc_s + 1.5),
             (cx - 0.5 * ts_s - l_cf_s * 0.14 + 1.8, yc0 - 1.5),
             (cx - 0.5 * ts_s + 2.0, yc0 + hc_s - 2.0)],
            layer="REBAR_MAIN",
        )
        for k_cf in range(5):
            frac = 0.14 + k_cf * 0.17
            y_cf = y0 + dc_s + frac * hs_s
            x_cf_back = (cx - 0.5 * ts_s - l_cf_s) + frac * (l_cf_s * 0.86)
            cad_line(msp, x_cf_back + 1.6, y_cf, cx - 0.5 * ts_s + 1.8, y_cf, layer="REBAR_STIRRUP")
        cad_callout_bubble(msp, "W25", cx - 0.5 * ts_s - l_cf_s - 7.0, y0 + dc_s + hs_s * 0.56, cx - 0.5 * ts_s - l_cf_s * 0.52, y0 + dc_s + hs_s * 0.56, r=2.5)
        cad_callout_bubble(msp, "W26", cx - 0.5 * ts_s - l_cf_s - 7.0, y0 + dc_s + hs_s * 0.30, cx - 0.5 * ts_s - l_cf_s * 0.45, y0 + dc_s + hs_s * 0.31, r=2.5)
    elif abut_t == "spill":
        # Framed spill-through column with dashed earth-embankment spill slope behind
        col_s_ll = float(spec["D_spill_col"]) * sc_ll
        cad_rect(msp, cx - 0.5 * col_s_ll, y0 + dc_s, col_s_ll, hs_s, layer="CONC_OUTLINE")
        # Embankment 1:1.5 spill slope line (dashed)
        cad_line(msp, cx - wc_s * 0.5 - 14.0, y_cap_top, cx + cap_r_ext, y0 + dc_s, layer="CONC_HIDDEN")
        # Confining column hoops (W25)
        for k_sp in range(8):
            y_sp = y0 + dc_s + 4.0 + k_sp * (hs_s - 8.0) / 7.0
            cad_line(msp, cx - 0.5 * col_s_ll + cov_ll, y_sp, cx + 0.5 * col_s_ll - cov_ll, y_sp, layer="REBAR_STIRRUP")
        cad_callout_bubble(msp, "W25", cx + 0.5 * wc_s + 18.0, y0 + dc_s + hs_s * 0.20, cx + 0.5 * col_s_ll - cov_ll, y0 + dc_s + 4.0 + (hs_s - 8.0) / 7.0, r=2.5)
    else:
        cad_rect(msp, cx - 0.5 * ts_s, y0 + dc_s, ts_s, hs_s, layer="CONC_OUTLINE")

    # Abutment Cap profile (`flat` | `chamfered` | `flared` | `curved`) — NEVER hardcoded flared!
    _draw_cap_outline_and_stirrup_2d(msp, cx, yc0, ts_s, wc_s, hc_s, hbv_s, cap_prof, cov_ll, draw_stirrup=False)

    # Dirt Wall + Parametric Approach Corbel Bracket (Detail Y)
    cp_s = max(2.8, corbel_proj * sc_ll)
    ch_s = max(3.5, corbel_h * sc_ll)
    cd_s = max(2.5, corbel_drop * sc_ll)
    dw_x0 = cx - 0.5 * wc_s
    cad_pl(
        msp,
        [
            (dw_x0, y_cap_top), (dw_x0 + td_s, y_cap_top),
            (dw_x0 + td_s, y_dw_top), (dw_x0, y_dw_top),
            (dw_x0, y_dw_top - cd_s), (dw_x0 - cp_s, y_dw_top - cd_s),
            (dw_x0 - cp_s, y_dw_top - cd_s - ch_s * 0.60),
            (dw_x0, y_dw_top - cd_s - ch_s),
        ],
        layer="CONC_OUTLINE", close=True,
    )

    # Scaled Pedestal on Abutment Cap
    ped_l_ll = max(6.0, ped_l * sc_ll)
    ped_h_ll = max(4.0, ped_h * sc_ll)
    ped_x0 = max(dw_x0 + td_s + 2.0, cx + 0.5 * wc_s - ped_l_ll - 2.5)
    cad_rect(msp, ped_x0, y_cap_top, ped_l_ll, ped_h_ll, layer="CONC_OUTLINE")
    cad_pl(msp, [(ped_x0 + 1.2, y_cap_top - 3.0), (ped_x0 + 1.2, y_cap_top + ped_h_ll - 1.2), (ped_x0 + ped_l_ll - 1.2, y_cap_top + ped_h_ll - 1.2), (ped_x0 + ped_l_ll - 1.2, y_cap_top - 3.0)], layer="REBAR_MAIN")
    cad_line(msp, ped_x0 + 1.6, y_cap_top + ped_h_ll - 2.2, ped_x0 + ped_l_ll - 1.6, y_cap_top + ped_h_ll - 2.2, layer="REBAR_MESH")

    # Stem Vertical Bars: Full-Height (W1 earth / W3 outer) + Curtailed Staggered Cut-Off at 0.65H (W2 earth / W4 outer)!
    x_e_bar = cx - 0.5 * ts_s + cov_ll
    x_o_bar = cx + 0.5 * ts_s - cov_ll
    y_curt_s = y0 + dc_s + 0.65 * hs_s
    cad_pl(msp, [(x_e_bar - 7.0, y0 + 2.5), (x_e_bar, y0 + 2.5), (x_e_bar, y_cap_top - cov_ll)], layer="REBAR_MAIN")
    cad_pl(msp, [(x_o_bar + 7.0, y0 + 2.5), (x_o_bar, y0 + 2.5), (x_o_bar, y_cap_top - cov_ll)], layer="REBAR_MAIN")
    # Curtailed inner-offset vertical bars W2 & W4 with crisp cut-off tick at 0.65H!
    cad_pl(msp, [(x_e_bar + 1.2, y0 + 3.8), (x_e_bar + 1.2, y_curt_s)], layer="REBAR_MAIN")
    cad_line(msp, x_e_bar + 0.4, y_curt_s, x_e_bar + 2.2, y_curt_s, layer="REBAR_MAIN")
    cad_pl(msp, [(x_o_bar - 1.2, y0 + 3.8), (x_o_bar - 1.2, y_curt_s)], layer="REBAR_MAIN")
    cad_line(msp, x_o_bar - 2.2, y_curt_s, x_o_bar - 0.4, y_curt_s, layer="REBAR_MAIN")

    # Horizontal distribution dots (W5 earth, W6 outer) + wall-to-cap junction dots (W12, W13)
    for k_h in range(6):
        yh_d = y0 + dc_s + 5.0 + k_h * (hs_s - 10.0) / 5.0
        cad_dot(msp, x_e_bar + 1.9, yh_d, r=0.42, layer="REBAR_STIRRUP")
        cad_dot(msp, x_o_bar - 1.9, yh_d, r=0.42, layer="REBAR_STIRRUP")
    # IS:2502 Bar Distribution Range Paths on Section L-L (Stem horizontals W5/W6 & curtailed verticals W1/W2)
    cad_bar_range(
        msp,
        (cx, y0 + dc_s + 5.0),
        (cx, yc0 - 5.0),
        (x_e_bar + 1.9, y0 + dc_s + 0.50 * hs_s),
        f"W5/W6:{spec['wall_bars']['W5']['dia']}@{spec['wall_bars']['W5']['spacing']}",
        mark=None,
        is_crossing=True,
        text_h=1.18,
    )
    cad_bar_range(
        msp,
        (x_o_bar + 5.5, y0 + dc_s + 1.0),
        (x_o_bar + 5.5, y_curt_s),
        (x_o_bar - 1.2, y0 + dc_s + 0.35 * hs_s),
        f"W2/W4:0.65H ({int(round(0.65 * H_s))})",
        mark=None,
        is_crossing=False,
        text_h=1.15,
    )
    # Wall-to-cap junction longitudinal bar section dots!
    for k_cj in range(5):
        xcj = cx - 0.5 * wc_s + 2.2 + k_cj * max(2.0, wc_s - 4.4) / 4.0
        cad_dot(msp, xcj, y_cap_top - cov_ll, r=0.42, layer="REBAR_MAIN")
        if abs(xcj - cx) <= 0.5 * ts_s - cov_ll + 0.5:
            cad_dot(msp, xcj, yc0 + cov_ll, r=0.42, layer="REBAR_MAIN")

    # Dirt wall verticals W9 (earth) & W10 (outer) + horizontal dots W11
    cad_pl(msp, [(dw_x0 + 1.2, yc0 + 2.0), (dw_x0 + 1.2, y_dw_top - 1.5)], layer="REBAR_MAIN")
    cad_pl(msp, [(dw_x0 + td_s - 1.2, yc0 + 2.0), (dw_x0 + td_s - 1.2, y_dw_top - 1.5)], layer="REBAR_MAIN")
    for k_dw in range(4):
        ydw = y_cap_top + 4.0 + k_dw * max(2.0, hd_s - 8.0) / 3.0
        cad_dot(msp, dw_x0 + 2.0, ydw, r=0.38, layer="REBAR_STIRRUP")

    # Callout bubbles on View 1 (strictly outside concrete & counterfort rib!)
    x_bl_v1 = (cx - 0.5 * ts_s - float(spec["L_cfort"]) * sc_ll - 7.0) if abut_t == "counterfort" else (cx - 0.5 * ts_s - 18.0)
    x_br_v1 = cx + 0.5 * wc_s + 18.0
    cad_callout_bubble(msp, "W1", x_bl_v1, y0 + dc_s + hs_s * 0.84, x_e_bar, y0 + dc_s + hs_s * 0.84, r=2.5)
    cad_callout_bubble(msp, "W2", x_bl_v1, y0 + dc_s + hs_s * 0.70, x_e_bar + 1.2, y_curt_s - 1.5, r=2.5)
    if abut_t == "counterfort":
        cad_callout_bubble(msp, "W5", x_bl_v1, y0 + dc_s + hs_s * 0.14, x_e_bar + 1.9, y0 + dc_s + 5.0 + (hs_s - 10.0) / 5.0, r=2.5)
    else:
        cad_callout_bubble(msp, "W5", x_bl_v1, y0 + dc_s + hs_s * 0.36, x_e_bar + 1.9, y0 + dc_s + 5.0 + 2.0 * (hs_s - 10.0) / 5.0, r=2.5)
    cad_callout_bubble(msp, "W3", x_br_v1, y0 + dc_s + hs_s * 0.80, x_o_bar, y0 + dc_s + hs_s * 0.80, r=2.5)
    cad_callout_bubble(msp, "W4", x_br_v1, y_curt_s - 2.0, x_o_bar - 1.2, y_curt_s - 2.0, r=2.5)
    cad_callout_bubble(msp, "W6", x_br_v1, y0 + dc_s + hs_s * 0.36, x_o_bar - 1.9, y0 + dc_s + 5.0 + 2.0 * (hs_s - 10.0) / 5.0, r=2.5)
    cad_callout_bubble(msp, "W9", dw_x0 - 15.0, y_cap_top + hd_s * 0.34, dw_x0 + 1.2, y_cap_top + hd_s * 0.34, r=2.5)
    cad_callout_bubble(msp, "W10", x_br_v1, y_cap_top + hd_s * 0.72, dw_x0 + td_s - 1.2, y_cap_top + hd_s * 0.72, r=2.5)
    cad_callout_bubble(msp, "W18", x_br_v1, y_cap_top + ped_h_ll + 6.0, ped_x0 + ped_l_ll - 1.2, y_cap_top + ped_h_ll - 1.2, r=2.5)
    cad_callout_bubble(msp, "W15", x_br_v1, yc0 + hc_s * 0.50, cx + 0.5 * wc_s - 1.5, yc0 + hc_s * 0.50, r=2.5)
    cad_leader_arrow(
        msp, dw_x0 - cp_s, y_dw_top - cd_s - 0.35 * ch_s,
        dw_x0 - cp_s - 6.0, y_dw_top + 4.0, dw_x0 - cp_s - 10.0,
        ["SEE DETAIL 'Y'", "(CORBEL)"], h=1.18,
    )

    # COMPLETE VERTICAL HEIGHT DIMENSION CHAIN (Pile Cap -> Shaft -> Cap -> Pedestal/Dirt Wall + Overall)!
    x_vchain1 = max(25.0, min(cx - cap_l_ext - 13.0, x_bl_v1 - 11.0))
    x_vchain2 = max(15.0, x_vchain1 - 9.5)
    x_vref = cx - cap_l_ext
    cad_dim_v(msp, y0, y0 + dc_s, x_vchain1, x_vref, f"{int(Dc)}", h=1.55, left=True, style="AIC_DIM_SM")
    cad_dim_v(msp, y0 + dc_s, yc0, x_vchain1, cx - 0.5 * ts_s, f"{int(H_s)}", h=1.60, left=True, style="AIC_DIM_SM")
    cad_dim_v(msp, yc0, y_cap_top, x_vchain1, dw_x0, f"{int(H_c)}", h=1.50, left=True, style="AIC_DIM_SM")
    cad_dim_v(msp, y_cap_top, y_dw_top, x_vchain1, dw_x0, f"{int(H_d)}", h=1.60, left=True, style="AIC_DIM_SM")
    cad_dim_v(msp, y0, y_dw_top, x_vchain2, x_vref, f"H={int(H_tot_mm)}", h=1.70, left=True, style="AIC_DIM_SM")
    # Elevation RL tags on right of View 1
    cad_text(msp, "PILE CAP TOP", cx + cap_r_ext + 2.0, y0 + dc_s, h=1.12, layer="TEXT_NOTE")
    cad_text(msp, "BRG SEAT", ped_x0 + ped_l_ll + 2.0, y_cap_top + ped_h_ll, h=1.12, layer="TEXT_NOTE")

    # Horizontal dims: STEM below cap, and CAP=W_c CLEANLY ABOVE DIRT WALL (y_ref = y_dw_top -> ZERO dirt-wall crossing!)
    cad_dim_h(msp, cx - 0.5 * ts_s, cx + 0.5 * ts_s, y0 - 8.5, y0, f"STEM={int(T_s)}", h=1.65, style="AIC_DIM_SM")
    cad_dim_h(msp, cx - 0.5 * wc_s, cx + 0.5 * wc_s, y_dw_top + 9.0, y_dw_top, f"CAP={int(W_c)}", h=1.65, style="AIC_DIM_SM")
    cad_title_underlined(msp, f"{abut_lbl} ABUTMENT SECTION (L-L)", f"({cap_prof.upper()} CAP · SCALE {lbl_ll})", cx, y0 - 20.0, h=1.62)

    # =========================================================================
    # VIEW 2 (TOP-MID, x ∈ [204, 474], y ∈ [352, 568]): NEW FRONT ELEVATION (SECTION T-T)!
    # =========================================================================
    fx_t, fy_t = 338.0, 384.0
    wa_tt = W_a * sc_tt
    dc_tt, hs_tt, hc_tt, hd_tt = Dc * sc_tt, H_s * sc_tt, H_c * sc_tt, H_d * sc_tt
    pcap_tt = min(220.0, float(spec["W_pcap_TT"]) * sc_tt)
    y_t_stem = fy_t + dc_tt
    y_t_cap = y_t_stem + hs_tt
    y_t_seat = y_t_cap + hc_tt
    y_t_dw = y_t_seat + hd_tt

    # Pile Cap below Front Elevation
    cad_rect(msp, fx_t - 0.5 * pcap_tt, fy_t, pcap_tt, dc_tt, layer="CONC_OUTLINE")

    # Shaft Front Elevation by `abut_type`
    if abut_t == "spill":
        # Open framed spill-through columns + top capping beam
        n_sc = max(2, int(spec["n_spill_cols"]))
        d_sc_s = max(5.0, float(spec["D_spill_col"]) * sc_tt)
        span_c = max(d_sc_s * 1.5, wa_tt - d_sc_s - 6.0)
        for ci in range(n_sc):
            xc_col = (fx_t - 0.5 * span_c + ci * span_c / max(1, n_sc - 1))
            cad_rect(msp, xc_col - 0.5 * d_sc_s, y_t_stem, d_sc_s, hs_tt, layer="CONC_OUTLINE")
            cad_line(msp, xc_col, y_t_stem - 2.0, xc_col, y_t_cap + 2.0, layer="CENTERLINE")
            # Column bars & confining hoops
            cad_line(msp, xc_col - 0.5 * d_sc_s + 1.2, y_t_stem + 1.0, xc_col - 0.5 * d_sc_s + 1.2, y_t_cap - 1.0, layer="REBAR_MAIN")
            cad_line(msp, xc_col + 0.5 * d_sc_s - 1.2, y_t_stem + 1.0, xc_col + 0.5 * d_sc_s - 1.2, y_t_cap - 1.0, layer="REBAR_MAIN")
            for kh in range(5):
                yh_c = y_t_stem + 3.0 + kh * max(2.0, hs_tt - 6.0) / 4.0
                cad_line(msp, xc_col - 0.5 * d_sc_s + 1.2, yh_c, xc_col + 0.5 * d_sc_s - 1.2, yh_c, layer="REBAR_STIRRUP")
    else:
        # Solid Wall / Counterfort front face
        cad_rect(msp, fx_t - 0.5 * wa_tt, y_t_stem, wa_tt, hs_tt, layer="CONC_OUTLINE")
        # Hidden dashed counterfort ribs behind wall when `counterfort`
        if abut_t == "counterfort":
            n_cf = max(2, int(spec["n_counterforts"]))
            tcf_s = max(2.4, float(spec["T_cfort"]) * sc_tt)
            for ci in range(n_cf):
                xcf = fx_t - 0.5 * wa_tt + 6.0 + ci * max(4.0, wa_tt - 12.0) / max(1, n_cf - 1)
                cad_rect(msp, xcf - 0.5 * tcf_s, y_t_stem, tcf_s, hs_tt, layer="CONC_HIDDEN")
        # Staggered Weep Holes Grid (100 DIA @ 1000 C/C STAGGERED)
        n_wh_x = max(5, min(11, int(W_a // 1000)))
        for row_i, frac_y in enumerate((0.25, 0.50, 0.75)):
            y_wh = y_t_stem + frac_y * hs_tt
            n_row = n_wh_x if row_i % 2 == 0 else max(4, n_wh_x - 1)
            margin_w = 8.0 if row_i % 2 == 0 else 14.0
            for wi in range(n_row):
                x_wh = fx_t - 0.5 * wa_tt + margin_w + wi * max(2.0, wa_tt - 2.0 * margin_w) / max(1, n_row - 1)
                cad_circle(msp, x_wh, y_wh, r=0.95, layer="CONC_HIDDEN")
        # Representative curtailed + full vertical stem bars on left bay of front elevation
        for kb in range(4):
            xb_f = fx_t - 0.5 * wa_tt + 3.5 + kb * 3.8
            y_top_b = y_t_seat - 1.2 if kb % 2 == 0 else (y_t_stem + 0.65 * hs_tt)
            cad_line(msp, xb_f, y_t_stem + 1.0, xb_f, y_top_b, layer="REBAR_MAIN")
        cad_line(msp, fx_t - 0.5 * wa_tt + 2.0, y_t_stem + hs_tt * 0.42, fx_t + 0.5 * wa_tt - 2.0, y_t_stem + hs_tt * 0.42, layer="REBAR_STIRRUP")

    # Abutment Cap + Dirt Wall behind Pedestals
    cad_rect(msp, fx_t - 0.5 * wa_tt, y_t_cap, wa_tt, hc_tt, layer="CONC_OUTLINE")
    cad_rect(msp, fx_t - 0.5 * wa_tt, y_t_seat, wa_tt, hd_tt, layer="CONC_HIDDEN")
    # Dirt wall top line crisp outline
    cad_line(msp, fx_t - 0.5 * wa_tt, y_t_dw, fx_t + 0.5 * wa_tt, y_t_dw, layer="CONC_OUTLINE")

    # Pedestals + Elastomeric/POT Bearings at exact girder spacing across full width W_abut!
    ped_w_tt = max(4.0, ped_w * sc_tt)
    ped_h_tt = max(3.0, ped_h * sc_tt)
    g_xs_mm = [((i - 0.5 * (n_girders - 1)) * g_sp) for i in range(n_girders)]
    ped_xs_tt: list[float] = []
    for gx_mm in g_xs_mm:
        px_tt = fx_t + gx_mm * sc_tt
        if abs(px_tt - fx_t) <= 0.5 * wa_tt - 0.5 * ped_w_tt - 1.0:
            ped_xs_tt.append(px_tt)
            cad_rect(msp, px_tt - 0.5 * ped_w_tt, y_t_seat, ped_w_tt, ped_h_tt, layer="CONC_OUTLINE")
            # Bearing pad on top of pedestal
            brg_w = ped_w_tt * 0.65
            brg_h = max(1.4, ped_h_tt * 0.35)
            cad_rect(msp, px_tt - 0.5 * brg_w, y_t_seat + ped_h_tt, brg_w, brg_h, layer="STEEL_MAIN")

    # Return / Splayed / Straight-90 / L-Shaped Wing Walls on BOTH left & right ends of Front Elevation!
    ret_t_tt = max(3.0, T_ret * sc_tt)
    w_ext_eff_tt = 0.0
    if wing_deg > 1.0 and wing_deg < 89.0:
        w_ext_tt = min(34.0, max(12.0, L_ret * math.sin(math.radians(wing_deg)) * sc_tt))
        w_ext_eff_tt = w_ext_tt
        y_wing_end = y_t_stem + (hs_tt + hc_tt + hd_tt) * 0.35
        # Left & Right splayed wing walls with sloped top coping
        cad_pl(msp, [
            (fx_t - 0.5 * wa_tt, y_t_stem), (fx_t - 0.5 * wa_tt - w_ext_tt, y_t_stem),
            (fx_t - 0.5 * wa_tt - w_ext_tt, y_wing_end), (fx_t - 0.5 * wa_tt, y_t_dw),
        ], layer="CONC_OUTLINE", close=True)
        cad_pl(msp, [
            (fx_t + 0.5 * wa_tt, y_t_stem), (fx_t + 0.5 * wa_tt + w_ext_tt, y_t_stem),
            (fx_t + 0.5 * wa_tt + w_ext_tt, y_wing_end), (fx_t + 0.5 * wa_tt, y_t_dw),
        ], layer="CONC_OUTLINE", close=True)
        cad_text(msp, f"{int(wing_deg)} DEG SPLAY", fx_t + 0.5 * wa_tt + 0.5 * w_ext_tt, y_wing_end + 6.0, h=1.20, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    elif wing_t == "straight_90":
        w_ext_90 = min(36.0, max(14.0, L_ret * sc_tt))
        w_ext_eff_tt = w_ext_90
        y_wing_end = y_t_stem + (hs_tt + hc_tt + hd_tt) * 0.38
        # Left & Right 90-degree straight co-planar wing walls with sloped coping + expansion joint line
        cad_pl(msp, [
            (fx_t - 0.5 * wa_tt, y_t_stem), (fx_t - 0.5 * wa_tt - w_ext_90, y_t_stem),
            (fx_t - 0.5 * wa_tt - w_ext_90, y_wing_end), (fx_t - 0.5 * wa_tt, y_t_dw),
        ], layer="CONC_OUTLINE", close=True)
        cad_pl(msp, [
            (fx_t + 0.5 * wa_tt, y_t_stem), (fx_t + 0.5 * wa_tt + w_ext_90, y_t_stem),
            (fx_t + 0.5 * wa_tt + w_ext_90, y_wing_end), (fx_t + 0.5 * wa_tt, y_t_dw),
        ], layer="CONC_OUTLINE", close=True)
        cad_text(msp, "90 DEG STRAIGHT", fx_t + 0.5 * wa_tt + 0.5 * w_ext_90, y_wing_end + 6.0, h=1.18, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    elif wing_t == "l_shaped":
        # Return leg (hidden behind abutment edge) + outward L-flange projecting both sides
        w_ext_l = min(26.0, max(10.0, L_ret * 0.45 * sc_tt))
        w_ext_eff_tt = w_ext_l
        y_wing_end = y_t_stem + (hs_tt + hc_tt + hd_tt) * 0.42
        cad_rect(msp, fx_t - 0.5 * wa_tt, y_t_stem, ret_t_tt, hs_tt + hc_tt + hd_tt, layer="CONC_HIDDEN")
        cad_rect(msp, fx_t + 0.5 * wa_tt - ret_t_tt, y_t_stem, ret_t_tt, hs_tt + hc_tt + hd_tt, layer="CONC_HIDDEN")
        cad_pl(msp, [
            (fx_t - 0.5 * wa_tt, y_t_stem), (fx_t - 0.5 * wa_tt - w_ext_l, y_t_stem),
            (fx_t - 0.5 * wa_tt - w_ext_l, y_wing_end), (fx_t - 0.5 * wa_tt, y_t_dw - 2.0),
        ], layer="CONC_OUTLINE", close=True)
        cad_pl(msp, [
            (fx_t + 0.5 * wa_tt, y_t_stem), (fx_t + 0.5 * wa_tt + w_ext_l, y_t_stem),
            (fx_t + 0.5 * wa_tt + w_ext_l, y_wing_end), (fx_t + 0.5 * wa_tt, y_t_dw - 2.0),
        ], layer="CONC_OUTLINE", close=True)
        cad_text(msp, "L-SHAPED WING", fx_t + 0.5 * wa_tt + 0.5 * w_ext_l, y_wing_end + 6.0, h=1.18, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    elif wing_t != "none":
        # Parallel solid return walls at both ends
        cad_rect(msp, fx_t - 0.5 * wa_tt, y_t_stem, ret_t_tt, hs_tt + hc_tt + hd_tt, layer="CONC_HIDDEN")
        cad_rect(msp, fx_t + 0.5 * wa_tt - ret_t_tt, y_t_stem, ret_t_tt, hs_tt + hc_tt + hd_tt, layer="CONC_HIDDEN")

    # IS:2502 Bar Distribution Range Path across Front Elevation (L_abut)
    cad_bar_range(
        msp,
        (fx_t - 0.5 * wa_tt + 3.0, y_t_stem + 0.22 * hs_tt),
        (fx_t + 0.5 * wa_tt - 3.0, y_t_stem + 0.22 * hs_tt),
        (fx_t - 0.5 * wa_tt + 7.3, y_t_stem + 0.22 * hs_tt),
        f"W1/W2:{spec['wall_bars']['W1']['dia']}@{spec['wall_bars']['W1']['spacing']} c/c ACROSS L_ABUT",
        mark=None,
        is_crossing=False,
        text_h=1.25,
    )

    # Dimensions & Callouts on Front Elevation (T-T)
    cad_dim_h(msp, fx_t - 0.5 * wa_tt, fx_t + 0.5 * wa_tt, y_t_dw + 16.0, y_t_dw, f"L_ABUT = {int(W_a)}", h=1.80)
    if len(ped_xs_tt) >= 2:
        cad_dim_h(msp, ped_xs_tt[0], ped_xs_tt[1], y_t_dw + 7.5, y_t_seat + ped_h_tt, f"Sg={int(g_sp)}", h=1.50, style="AIC_DIM_SM")
    if abut_t != "spill":
        wh_lx = fx_t + 0.5 * wa_tt + ((w_ext_eff_tt + 6.0) if w_ext_eff_tt > 0.0 else 8.0)
        cad_leader_arrow(
            msp, fx_t + 0.25 * wa_tt, y_t_stem + 0.50 * hs_tt,
            min(460.0, wh_lx), y_t_stem + 0.25 * hs_tt, min(464.0, wh_lx + 4.0),
            ["100 DIA WEEP HOLES", "@ 1000 C/C STAG."], h=1.10,
        )
    cad_callout_bubble(msp, "W8", fx_t - 0.5 * wa_tt - 10.0, y_t_stem + 0.72 * hs_tt, fx_t - 0.5 * wa_tt + 1.8, y_t_stem + 0.72 * hs_tt, r=2.5)
    cad_callout_bubble(msp, "W11", fx_t + 0.5 * wa_tt + 10.0, y_t_seat + 0.65 * hd_tt, fx_t + 0.5 * wa_tt - 2.0, y_t_seat + 0.65 * hd_tt, r=2.5)
    cad_title_underlined(msp, "FRONT ELEVATION OF ABUTMENT (SECTION T-T)", f"({n_girders} PEDESTALS · {wing_lbl} · SCALE {lbl_tt})", fx_t, fy_t - 14.0, h=1.65)

    # =========================================================================
    # VIEW 3 (MID-LEFT, x ∈ [26, 232], y ∈ [202, 330]): ENLARGED ABUTMENT CAP DETAIL (TRUE PROFILE!)
    # =========================================================================
    fx_c, fy_c = 128.0, 238.0
    ws_cap3 = T_s * sc_cap
    wc_cap3 = W_c * sc_cap
    hc_cap3 = H_c * sc_cap
    hbv_cap3 = H_cb * sc_cap
    cov_cap3 = max(1.8, cov_w * sc_cap)
    y_st_bot, y_st_top = _draw_cap_outline_and_stirrup_2d(
        msp, fx_c, fy_c, ws_cap3, wc_cap3, hc_cap3, hbv_cap3, cap_prof, cov_cap3, draw_stirrup=True,
    )
    # Stem stub + zig-zag break below cap + wall-to-cap vertical bar dots
    cad_pl(msp, [(fx_c - 0.5 * ws_cap3, fy_c), (fx_c - 0.5 * ws_cap3, fy_c - 10.0)], layer="CONC_OUTLINE")
    cad_pl(msp, [(fx_c + 0.5 * ws_cap3, fy_c), (fx_c + 0.5 * ws_cap3, fy_c - 10.0)], layer="CONC_OUTLINE")
    cad_jagged_break_line(msp, fx_c - 0.5 * ws_cap3 - 3.0, fy_c - 10.0, fx_c + 0.5 * ws_cap3 + 3.0, fy_c - 10.0, layer="CONC_OUTLINE")
    # Stem vertical bars anchored into cap!
    cad_pl(msp, [(fx_c - 0.5 * ws_cap3 + cov_cap3, fy_c - 8.5), (fx_c - 0.5 * ws_cap3 + cov_cap3, y_st_top - 1.5)], layer="REBAR_MAIN")
    cad_pl(msp, [(fx_c + 0.5 * ws_cap3 - cov_cap3, fy_c - 8.5), (fx_c + 0.5 * ws_cap3 - cov_cap3, y_st_top - 1.5)], layer="REBAR_MAIN")

    n_top_cap = max(4, int(spec["wall_bars"]["W12"]["count"]))
    n_bot_cap = max(4, int(spec["wall_bars"]["W13"]["count"]))
    hw_top_dots = 0.5 * wc_cap3 - cov_cap3 - 1.8
    hw_bot_dots = (0.5 * wc_cap3 if cap_prof == "flat" else 0.5 * ws_cap3) - cov_cap3 - 1.5
    for k in range(n_top_cap):
        cad_dot(msp, fx_c - hw_top_dots + k * (2.0 * hw_top_dots) / max(1, n_top_cap - 1), y_st_top - 0.80, r=0.42, layer="REBAR_MAIN")
    for k in range(n_bot_cap):
        cad_dot(msp, fx_c - hw_bot_dots + k * (2.0 * hw_bot_dots) / max(1, n_bot_cap - 1), y_st_bot + 0.80, r=0.42, layer="REBAR_MAIN")
    for frac_t in (0.35, 0.72):
        if cap_prof == "flat":
            xt_s = 0.5 * wc_cap3 - cov_cap3 - 1.2
            yt_s = y_st_bot + frac_t * (y_st_top - y_st_bot)
        else:
            xt_s = (0.5 * ws_cap3 - cov_cap3) + frac_t * (0.5 * (wc_cap3 - ws_cap3)) - 1.4
            yt_s = y_st_bot + frac_t * max(4.0, hbv_cap3) + 0.8
        cad_dot(msp, fx_c - xt_s, yt_s, r=0.42, layer="REBAR_MAIN")
        cad_dot(msp, fx_c + xt_s, yt_s, r=0.42, layer="REBAR_MAIN")

    cad_dim_v(msp, fy_c, fy_c + hc_cap3, fx_c - 0.5 * wc_cap3 - 12.0, fx_c - 0.5 * wc_cap3, f"{int(H_c)}", h=1.65, left=True, style="AIC_DIM_SM")
    cad_dim_h(msp, fx_c - 0.5 * wc_cap3, fx_c + 0.5 * wc_cap3, fy_c + hc_cap3 + 16.0, fy_c + hc_cap3, f"{int(W_c)}", h=1.70, style="AIC_DIM_SM")
    cad_callout_bubble(msp, "W12", fx_c - 0.28 * wc_cap3, fy_c + hc_cap3 + 8.5, fx_c - 0.28 * wc_cap3, y_st_top - 0.8, r=2.5)
    cad_callout_bubble(msp, "W13", fx_c + 0.20 * ws_cap3, fy_c - 15.0, fx_c + 0.20 * ws_cap3, y_st_bot + 0.8, r=2.5)
    cad_callout_bubble(msp, "W14", fx_c + 0.5 * wc_cap3 + 13.0, fy_c + hc_cap3 * 0.30, fx_c + 0.5 * wc_cap3 - cov_cap3 - 2.0, fy_c + hc_cap3 * 0.35, r=2.5)
    cad_callout_bubble(msp, "W15", fx_c + 0.5 * wc_cap3 + 13.0, fy_c + hc_cap3 * 0.75, fx_c + 0.5 * wc_cap3 - cov_cap3, fy_c + hc_cap3 * 0.75, r=2.5)
    cad_title_underlined(msp, f"{cap_prof.upper()} ABUTMENT CAP DETAIL (6-LEG STIRRUP)", f"({n_top_cap} TOP / {n_bot_cap} BOT · SCALE {lbl_cap})", fx_c, fy_c - 26.0, h=1.55)

    # =========================================================================
    # VIEW 4 (MID-CENTER, x ∈ [252, 474], y ∈ [202, 330]): SCALED CONCRETE-OUTLINED PEDESTAL DETAIL (ELEV + PLAN)!
    # =========================================================================
    pl_s = ped_l * sc_ped
    pw_s = ped_w * sc_ped
    ph_s = ped_h * sc_ped
    cov_p4 = max(1.6, min(cov_w * sc_ped, 3.2))

    # 4A: Pedestal Elevation (ped_l x ped_h) seated on abutment cap with top/bot mesh (W19), starter U-bars (W18), binder links (W20)
    pe_x0, pe_y0 = 278.0, 246.0
    # Abutment cap top bench below pedestal
    cad_rect(msp, pe_x0 - 8.0, pe_y0 - 11.0, pl_s + 16.0, 11.0, layer="CONC_HIDDEN")
    # Chamfered Pedestal Concrete Outline
    chf = 1.6
    cad_pl(
        msp,
        [(pe_x0, pe_y0), (pe_x0 + pl_s, pe_y0), (pe_x0 + pl_s, pe_y0 + ph_s - chf),
         (pe_x0 + pl_s - chf, pe_y0 + ph_s), (pe_x0 + chf, pe_y0 + ph_s), (pe_x0, pe_y0 + ph_s - chf)],
        layer="CONC_OUTLINE", close=True,
    )
    # Inverted-U Starter Dowels (W18) anchored into cap
    for k_pu in range(4):
        x_pu = pe_x0 + cov_p4 + k_pu * max(2.0, pl_s - 2.0 * cov_p4) / 3.0
        cad_line(msp, x_pu, pe_y0 - 8.5, x_pu, pe_y0 + ph_s - cov_p4, layer="REBAR_MAIN")
    cad_pl(msp, [(pe_x0 + cov_p4, pe_y0 - 8.5), (pe_x0 + cov_p4, pe_y0 + ph_s - cov_p4), (pe_x0 + pl_s - cov_p4, pe_y0 + ph_s - cov_p4), (pe_x0 + pl_s - cov_p4, pe_y0 - 8.5)], layer="REBAR_MAIN")
    # Top & Bottom Bearing Mesh Layers (W19)
    cad_line(msp, pe_x0 + cov_p4 + 0.8, pe_y0 + ph_s - cov_p4 - 1.5, pe_x0 + pl_s - cov_p4 - 0.8, pe_y0 + ph_s - cov_p4 - 1.5, layer="REBAR_MESH")
    cad_line(msp, pe_x0 + cov_p4 + 0.8, pe_y0 + ph_s - cov_p4 - 4.0, pe_x0 + pl_s - cov_p4 - 0.8, pe_y0 + ph_s - cov_p4 - 4.0, layer="REBAR_MESH")
    # Horizontal Binder Links (W20)
    for k_pb in range(3):
        yb_p = pe_y0 + 2.5 + k_pb * max(2.0, ph_s - cov_p4 - 7.0) / 2.0
        cad_line(msp, pe_x0 + cov_p4 - 0.4, yb_p, pe_x0 + pl_s - cov_p4 + 0.4, yb_p, layer="REBAR_STIRRUP")
    # IS:2502 Bar Distribution Range Paths on Pedestal Elevation (W18 & W20)
    cad_bar_range(
        msp,
        (pe_x0 + cov_p4, pe_y0 + ph_s * 0.48),
        (pe_x0 + pl_s - cov_p4, pe_y0 + ph_s * 0.48),
        (pe_x0 + cov_p4 + max(2.0, pl_s - 2.0 * cov_p4) / 3.0, pe_y0 + ph_s * 0.48),
        f"W18@{spec['wall_bars']['W18']['spacing']}",
        mark=None,
        is_crossing=False,
        text_h=1.15,
    )
    cad_bar_range(
        msp,
        (pe_x0 + pl_s + 4.5, pe_y0 + 2.5),
        (pe_x0 + pl_s + 4.5, max(pe_y0 + 5.5, pe_y0 + ph_s - cov_p4 - 4.5)),
        (pe_x0 + pl_s - cov_p4, pe_y0 + 2.5 + 0.5 * max(2.0, ph_s - cov_p4 - 7.0)),
        f"W20@{spec['wall_bars']['W20']['spacing']}",
        mark=None,
        is_crossing=True,
        text_h=1.12,
    )
    cad_dim_v(msp, pe_y0, pe_y0 + ph_s, pe_x0 - 11.0, pe_x0, f"{int(ped_h)}", h=1.55, left=True, style="AIC_DIM_SM")
    cad_dim_h(msp, pe_x0, pe_x0 + pl_s, pe_y0 + ph_s + 10.0, pe_y0 + ph_s, f"{int(ped_l)}", h=1.55, style="AIC_DIM_SM")
    cad_callout_bubble(msp, "W18", pe_x0 + 0.25 * pl_s, pe_y0 - 17.0, pe_x0 + cov_p4, pe_y0 - 6.0, r=2.4)
    cad_callout_bubble(msp, "W20", pe_x0 + 0.78 * pl_s, pe_y0 - 17.0, pe_x0 + pl_s - cov_p4, pe_y0 + 3.0, r=2.4)

    # 4B: Scaled Concrete-Outlined Pedestal Plan (ped_l x ped_w) with Serpentine S-Bend Mesh (W19) strictly INSIDE cover!
    pp_x0, pp_y0 = 382.0, 238.0
    cad_rect(msp, pp_x0, pp_y0, pl_s, pw_s, layer="CONC_OUTLINE")
    # Closed Binder Hoop (W20) inside cover
    cad_rect(msp, pp_x0 + cov_p4, pp_y0 + cov_p4, pl_s - 2.0 * cov_p4, pw_s - 2.0 * cov_p4, layer="REBAR_STIRRUP")
    # Serpentine Bearing Mesh (W19) cleanly inside concrete cover
    amx, amy = pp_x0 + cov_p4 + 1.5, pp_y0 + cov_p4 + 1.5
    amw, amh = max(8.0, pl_s - 2.0 * cov_p4 - 3.0), max(8.0, pw_s - 2.0 * cov_p4 - 3.0)
    nh_a, nv_a = 5, 5
    dya, dxa = amh / float(nh_a - 1), amw / float(nv_a - 1)
    pts_ah = []
    for i in range(nh_a):
        yy_m = amy + i * dya
        if i % 2 == 0:
            pts_ah.extend([(amx, yy_m, 0.0), (amx + amw, yy_m, 1.0 if i < nh_a - 1 else 0.0)])
        else:
            pts_ah.extend([(amx + amw, yy_m, 0.0), (amx, yy_m, -1.0 if i < nh_a - 1 else 0.0)])
    msp.add_lwpolyline(pts_ah, format="xyb", dxfattribs={"layer": "REBAR_MESH"})
    pts_av = []
    for j in range(nv_a):
        xx_m = amx + j * dxa
        if j % 2 == 0:
            pts_av.extend([(xx_m, amy, 0.0), (xx_m, amy + amh, -1.0 if j < nv_a - 1 else 0.0)])
        else:
            pts_av.extend([(xx_m, amy + amh, 0.0), (xx_m, amy, 1.0 if j < nv_a - 1 else 0.0)])
    msp.add_lwpolyline(pts_av, format="xyb", dxfattribs={"layer": "REBAR_MESH"})
    # Perimeter Vertical Starter Bar Dots (W18, clamped <= 0.45mm)
    for k_d in range(4):
        xd_p = pp_x0 + cov_p4 + 0.8 + k_d * max(1.0, pl_s - 2.0 * cov_p4 - 1.6) / 3.0
        cad_dot(msp, xd_p, pp_y0 + cov_p4 + 0.8, r=0.42, layer="REBAR_MAIN")
        cad_dot(msp, xd_p, pp_y0 + pw_s - cov_p4 - 0.8, r=0.42, layer="REBAR_MAIN")
    cad_dim_h(msp, pp_x0, pp_x0 + pl_s, pp_y0 + pw_s + 9.0, pp_y0 + pw_s, f"{int(ped_l)}", h=1.55, style="AIC_DIM_SM")
    cad_dim_v(msp, pp_y0, pp_y0 + pw_s, pp_x0 + pl_s + 11.0, pp_x0 + pl_s, f"{int(ped_w)}", h=1.55, left=False, style="AIC_DIM_SM")
    cad_callout_bubble(msp, "W19", pp_x0 - 11.0, pp_y0 + 0.55 * pw_s, amx, pp_y0 + 0.55 * pw_s, r=2.5)
    cad_title_underlined(msp, f"PEDESTAL DETAIL ({int(ped_l)}x{int(ped_w)}x{int(ped_h)}mm)", f"(ELEV. & PLAN · COVER {int(cov_w)}mm · SCALE {lbl_ped})", 356.0, 212.0, h=1.55)

    # =========================================================================
    # VIEW 5 (BOTTOM-LEFT/CENTER, x ∈ [28, 472], y ∈ [66, 192]): JUNCTION & WING WALL PLAN DETAILS WITH VERTICAL DOTS!
    # =========================================================================
    tr_s = max(9.0, T_ret * sc_j)
    hch_s = max(6.0, 300.0 * sc_j)
    cov_j = max(1.8, cov_w * sc_j)
    cov_diag = cov_j + 0.9

    # 5A: Abutment-to-Return / Splayed Wing Wall Junction Plan (genuinely honors splayed_30 / splayed_45!)
    jx1, jy1 = 44.0, 88.0
    wj1, hj1 = 132.0, 76.0
    tw1 = max(14.0, min(52.0, T_s * sc_j))
    x_wi1 = jx1 + wj1 - tw1
    y_ri1 = jy1 + tr_s

    if wing_deg > 1.0 and wing_deg < 89.0:
        rad_j = math.radians(wing_deg)
        wing_run = 46.0
        dx_wj = wing_run * math.cos(rad_j)
        dy_wj = wing_run * math.sin(rad_j)
        nx_wj = math.sin(rad_j) * tr_s
        ny_wj = math.cos(rad_j) * tr_s
        # Splayed wing wall leaving abutment end at `wing_deg` (raised cleanly above title & border!)
        y_junc_out = jy1 + max(24.0, dy_wj + 6.0)
        p_outer_end = (x_wi1 - dx_wj, y_junc_out - dy_wj)
        p_inner_end = (x_wi1 - dx_wj + nx_wj, y_junc_out - dy_wj + ny_wj)
        y_junc_in = y_junc_out + tr_s / max(0.35, math.cos(rad_j))
        y_top_j1 = max(jy1 + hj1, y_junc_in + hch_s + 16.0)
        cad_pl(
            msp,
            [
                p_outer_end, (x_wi1, y_junc_out), (jx1 + wj1, y_junc_out), (jx1 + wj1, y_top_j1),
                (x_wi1, y_top_j1), (x_wi1, y_junc_in + hch_s), (x_wi1 - hch_s * math.cos(rad_j), y_junc_in - hch_s * math.sin(rad_j)),
                p_inner_end,
            ],
            layer="CONC_OUTLINE", close=True,
        )
        # Bent horizontal bars (W22) following splayed angle into abutment stem
        ux_w, uy_w = math.cos(rad_j), math.sin(rad_j)
        px_in_n, py_in_n = math.sin(rad_j), math.cos(rad_j)
        cad_pl(msp, [
            (p_outer_end[0] + cov_j * px_in_n, p_outer_end[1] + cov_j * py_in_n),
            (x_wi1 + cov_j, y_junc_out + cov_j),
            (jx1 + wj1 - cov_j, y_junc_out + cov_j),
            (jx1 + wj1 - cov_j, y_top_j1 - cov_j),
        ], layer="REBAR_MAIN")
        cad_pl(msp, [
            (p_inner_end[0] - cov_j * px_in_n, p_inner_end[1] - cov_j * py_in_n),
            (x_wi1 + cov_j, y_junc_in - cov_j),
            (x_wi1 + cov_j, y_top_j1 - cov_j),
        ], layer="REBAR_MAIN")
        # Diagonal haunch bar W23
        cad_pl(msp, [
            (x_wi1 - 16.0 * ux_w + cov_j * px_in_n, y_junc_in - 16.0 * uy_w - cov_j * py_in_n),
            (x_wi1 + cov_j, min(y_top_j1 - cov_j - 2.0, y_junc_in + hch_s + 6.0)),
        ], layer="REBAR_STIRRUP")
        # Vertical bar section dots along BOTH faces of splayed wing & abutment wall!
        for kd_j in range(5):
            t_f = 0.15 + kd_j * 0.19
            cad_dot(msp, p_outer_end[0] + t_f * (x_wi1 - p_outer_end[0]) + cov_j * px_in_n, p_outer_end[1] + t_f * (y_junc_out - p_outer_end[1]) + cov_j * py_in_n, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, p_inner_end[0] + t_f * (x_wi1 - p_inner_end[0]) - cov_j * px_in_n, p_inner_end[1] + t_f * (y_junc_in - p_inner_end[1]) - cov_j * py_in_n, r=0.42, layer="REBAR_MAIN")
        for kv_a in range(4):
            yva = y_junc_out + cov_j + 4.0 + kv_a * max(2.0, y_top_j1 - y_junc_out - 12.0) / 3.0
            cad_dot(msp, jx1 + wj1 - cov_j, yva, r=0.42, layer="REBAR_MAIN")
            if yva >= y_junc_in:
                cad_dot(msp, x_wi1 + cov_j, yva, r=0.42, layer="REBAR_MAIN")
        cad_bar_range(
            msp,
            (p_outer_end[0] + 0.20 * (x_wi1 - p_outer_end[0]), p_outer_end[1] + 0.20 * (y_junc_out - p_outer_end[1]) - 3.0),
            (x_wi1 - 4.0, y_junc_out - 3.0),
            (p_outer_end[0] + 0.55 * (x_wi1 - p_outer_end[0]) + cov_j * px_in_n, p_outer_end[1] + 0.55 * (y_junc_out - p_outer_end[1]) + cov_j * py_in_n),
            f"W21@{spec['wall_bars']['W21']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.12,
        )
        cad_callout_bubble(msp, "W23", x_wi1 - 24.0, y_junc_in + 12.0, x_wi1 - 4.0, y_junc_in + 2.0, r=2.5)
        cad_callout_bubble(msp, "W22", x_wi1 + 6.0, y_junc_out - 12.0, x_wi1 - 6.0, y_junc_out - 2.0, r=2.5)
        cad_callout_bubble(msp, "W21", p_inner_end[0] - 8.0, p_inner_end[1] + 10.0, p_inner_end[0] + 6.0, p_inner_end[1] + 1.0, r=2.5)
        cad_dim_h(msp, x_wi1, jx1 + wj1, y_top_j1 + 7.5, y_top_j1, f"ABUT={int(T_s)}", h=1.55, style="AIC_DIM_SM")
        cad_text(msp, f"{int(wing_deg)} DEG SPLAY", x_wi1 - 14.0, jy1 + 2.0, h=1.38, layer="TEXT_TITLE")
        cad_title_underlined(msp, f"JUNCTION: ABUTMENT & {int(wing_deg)} DEG SPLAYED WING", f"(300x300 HAUNCH · SCALE {lbl_j})", jx1 + 0.5 * wj1, jy1 - 15.0, h=1.48)
    elif wing_t == "straight_90":
        # 5A Straight 90-degree Perpendicular Wing Wall (co-planar continuation of abutment stem along ±Y)
        x_ab_l = jx1 + 0.5 * wj1 - 0.5 * tw1
        x_ab_r = x_ab_l + tw1
        y_j90 = jy1 + 0.44 * hj1
        tw_w90 = max(tr_s, min(tw1, tr_s * 1.15))
        x_w90_r = x_ab_l + tw_w90
        # Abutment stem (upper) + stepped/continuous straight 90-deg wing wall (lower) with 300x300 haunch transition
        cad_pl(
            msp,
            [
                (x_ab_l, jy1), (x_w90_r, jy1), (x_w90_r, y_j90 - hch_s),
                (x_ab_r, y_j90), (x_ab_r, jy1 + hj1), (x_ab_l, jy1 + hj1),
            ],
            layer="CONC_OUTLINE", close=True,
        )
        cad_line(msp, x_ab_l, y_j90, x_ab_r, y_j90, layer="CONC_HIDDEN")
        # Continuous longitudinal/horizontal bars across 90-deg straight junction (W22 & W23 diagonal transition)
        cad_pl(msp, [(x_ab_l + cov_j, jy1 + cov_j), (x_ab_l + cov_j, jy1 + hj1 - cov_j)], layer="REBAR_MAIN")
        cad_pl(msp, [(x_w90_r - cov_j, jy1 + cov_j), (x_w90_r - cov_j, y_j90 - hch_s), (x_ab_r - cov_j, y_j90), (x_ab_r - cov_j, jy1 + hj1 - cov_j)], layer="REBAR_MAIN")
        cad_pl(msp, [(x_w90_r - cov_j - 0.8, max(jy1 + cov_j + 4.0, y_j90 - hch_s - 10.0)), (x_ab_r - cov_j - 0.8, min(jy1 + hj1 - cov_j - 4.0, y_j90 + 10.0))], layer="REBAR_STIRRUP")
        for kd_9 in range(6):
            yd9 = jy1 + cov_j + 3.0 + kd_9 * max(2.0, hj1 - 2.0 * cov_j - 6.0) / 5.0
            cad_dot(msp, x_ab_l + cov_j + 0.9, yd9, r=0.42, layer="REBAR_MAIN")
            xr_9 = (x_w90_r - cov_j - 0.9) if yd9 < y_j90 else (x_ab_r - cov_j - 0.9)
            cad_dot(msp, xr_9, yd9, r=0.42, layer="REBAR_MAIN")
        cad_bar_range(
            msp,
            (x_ab_l - 4.5, jy1 + cov_j + 3.0),
            (x_ab_l - 4.5, y_j90 - 2.0),
            (x_ab_l + cov_j + 0.9, jy1 + 0.22 * hj1),
            f"W21@{spec['wall_bars']['W21']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.15,
        )
        cad_callout_bubble(msp, "W21", x_ab_l - 16.0, jy1 + 0.24 * hj1, x_ab_l + cov_j + 0.9, jy1 + 0.24 * hj1, r=2.5)
        cad_callout_bubble(msp, "W22", x_w90_r + 16.0, jy1 + 0.22 * hj1, x_w90_r - cov_j, jy1 + 0.22 * hj1, r=2.5)
        cad_callout_bubble(msp, "W23", x_ab_r + 16.0, y_j90, x_ab_r - cov_j - 0.8, y_j90, r=2.5)
        cad_dim_h(msp, x_ab_l, x_w90_r, jy1 - 7.5, jy1, f"WING={int(T_ret)}", h=1.50, style="AIC_DIM_SM")
        cad_dim_h(msp, x_ab_l, x_ab_r, jy1 + hj1 + 8.0, jy1 + hj1, f"ABUT={int(T_s)}", h=1.55, style="AIC_DIM_SM")
        cad_title_underlined(msp, "JUNCTION: ABUTMENT & 90 DEG STRAIGHT WING", f"(IN-LINE TRANSITION · SCALE {lbl_j})", jx1 + 0.5 * wj1, jy1 - 15.0, h=1.48)
    elif wing_t == "l_shaped":
        # 5A L-Shaped Wing Wall: Abutment stem + return leg (-X) + 90-deg outward L-flange (-Y) with dual haunches
        y_ret_b = jy1 + 26.0
        y_ret_t = y_ret_b + tr_s
        x_l_in = jx1 + tr_s
        cad_pl(
            msp,
            [
                (jx1, jy1), (x_l_in, jy1), (x_l_in, y_ret_b - hch_s), (x_l_in + hch_s, y_ret_b),
                (jx1 + wj1, y_ret_b), (jx1 + wj1, jy1 + hj1), (x_wi1, jy1 + hj1),
                (x_wi1, y_ret_t + hch_s), (x_wi1 - hch_s, y_ret_t), (jx1, y_ret_t),
            ],
            layer="CONC_OUTLINE", close=True,
        )
        # Continuous L-return main horizontal bars (W22) + inner haunch diagonal bars (W23)
        cad_pl(msp, [(jx1 + cov_j, jy1 + cov_j), (jx1 + cov_j, y_ret_t - cov_j), (jx1 + wj1 - cov_j - 1.5, y_ret_t - cov_j), (jx1 + wj1 - cov_j - 1.5, y_ret_b + cov_j)], layer="REBAR_MAIN")
        cad_pl(msp, [(x_l_in - cov_j, jy1 + cov_j), (x_l_in - cov_j, y_ret_b + cov_j), (jx1 + wj1 - cov_j, y_ret_b + cov_j), (jx1 + wj1 - cov_j, jy1 + hj1 - cov_j)], layer="REBAR_MAIN")
        cad_pl(msp, [(x_wi1 - hch_s - 6.0, y_ret_t - cov_j - 0.8), (x_wi1 + cov_j + 0.8, y_ret_t + hch_s + 6.0)], layer="REBAR_STIRRUP")
        cad_pl(msp, [(x_l_in - cov_j - 0.8, y_ret_b - hch_s - 5.0), (x_l_in + hch_s + 5.0, y_ret_b + cov_j + 0.8)], layer="REBAR_STIRRUP")
        for kd_l in range(5):
            xdl = x_l_in + 4.0 + kd_l * max(2.0, x_wi1 - x_l_in - 8.0) / 4.0
            cad_dot(msp, xdl, y_ret_b + cov_j + 0.8, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, xdl, y_ret_t - cov_j - 0.8, r=0.42, layer="REBAR_MAIN")
        for kd_la in range(4):
            ydla = y_ret_b + cov_j + 3.0 + kd_la * max(2.0, (jy1 + hj1 - y_ret_b - 2.0 * cov_j - 6.0)) / 3.0
            cad_dot(msp, jx1 + wj1 - cov_j - 0.8, ydla, r=0.42, layer="REBAR_MAIN")
        cad_bar_range(
            msp,
            (x_l_in + 4.0, y_ret_t + 3.5),
            (x_wi1 - 4.0, y_ret_t + 3.5),
            (0.5 * (x_l_in + x_wi1), y_ret_t - cov_j - 0.8),
            f"W21@{spec['wall_bars']['W21']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.12,
        )
        cad_callout_bubble(msp, "W23", x_wi1 - 16.0, y_ret_t + 16.0, x_wi1 - 3.0, y_ret_t + 3.0, r=2.5)
        cad_callout_bubble(msp, "W22", jx1 + 24.0, y_ret_t + 14.0, jx1 + 24.0, y_ret_t - cov_j, r=2.5)
        cad_callout_bubble(msp, "W21", jx1 + 48.0, y_ret_b - 12.0, jx1 + 48.0, y_ret_b + cov_j + 0.8, r=2.5)
        cad_dim_v(msp, y_ret_b, y_ret_t, jx1 - 10.0, jx1, f"{int(T_ret)}", h=1.55, left=True, style="AIC_DIM_SM")
        cad_dim_h(msp, x_wi1, jx1 + wj1, jy1 + hj1 + 8.0, jy1 + hj1, f"ABUT={int(T_s)}", h=1.55, style="AIC_DIM_SM")
        cad_title_underlined(msp, "JUNCTION: ABUTMENT & L-SHAPED WING WALL", f"(DUAL 300x300 HAUNCH · SCALE {lbl_j})", jx1 + 0.5 * wj1, jy1 - 15.0, h=1.48)
    else:
        cad_pl(
            msp,
            [(jx1, jy1), (jx1 + wj1, jy1), (jx1 + wj1, jy1 + hj1),
             (x_wi1, jy1 + hj1), (x_wi1, y_ri1 + hch_s), (x_wi1 - hch_s, y_ri1), (jx1, y_ri1)],
            layer="CONC_OUTLINE", close=True,
        )
        cad_pl(msp, [(jx1 + cov_j, jy1 + cov_j), (jx1 + wj1 - cov_j, jy1 + cov_j), (jx1 + wj1 - cov_j, jy1 + hj1 - cov_j)], layer="REBAR_MAIN")
        cad_pl(msp, [(jx1 + cov_j, y_ri1 - cov_j), (jx1 + wj1 - cov_j - 1.5, y_ri1 - cov_j), (jx1 + wj1 - cov_j - 1.5, jy1 + cov_j + 1.5)], layer="REBAR_MAIN")
        x_v_in = x_wi1 + cov_j
        y_v_bot = jy1 + cov_j + 1.6
        cad_pl(msp, [(x_v_in, jy1 + hj1 - cov_j), (x_v_in, y_v_bot), (max(jx1 + cov_j + 8.0, x_v_in - 16.0), y_v_bot)], layer="REBAR_MAIN")
        y_h1 = y_ri1 - cov_j - 0.8
        x_h2 = x_wi1 + cov_j + 0.8
        x_d1 = (x_wi1 - hch_s) + (y_h1 - y_ri1) + cov_diag * math.sqrt(2.0)
        y_d2 = (y_ri1 + hch_s) + (x_h2 - x_wi1) - cov_diag * math.sqrt(2.0)
        cad_pl(msp, [(max(jx1 + cov_j + 6.0, x_d1 - 15.0), y_h1), (x_d1, y_h1), (x_h2, y_d2), (x_h2, min(jy1 + hj1 - cov_j - 4.0, y_d2 + 15.0))], layer="REBAR_STIRRUP")
        # Vertical bar section dots (W21 return wall + W1/W3 abutment wall) at junction (clamped <= 0.45mm)!
        for kd_r in range(6):
            xdr = jx1 + cov_j + 4.0 + kd_r * max(2.0, (x_wi1 - jx1 - cov_j - 8.0)) / 5.0
            cad_dot(msp, xdr, jy1 + cov_j + 0.9, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, xdr, y_ri1 - cov_j - 0.9, r=0.42, layer="REBAR_MAIN")
        for kd_a in range(5):
            yda = jy1 + cov_j + 4.0 + kd_a * max(2.0, hj1 - 2.0 * cov_j - 8.0) / 4.0
            cad_dot(msp, jx1 + wj1 - cov_j - 0.9, yda, r=0.42, layer="REBAR_MAIN")
            if yda >= y_ri1 + 1.0:
                cad_dot(msp, x_wi1 + cov_j + 0.9, yda, r=0.42, layer="REBAR_MAIN")
        cad_bar_range(
            msp,
            (jx1 + cov_j + 4.0, jy1 - 3.5),
            (x_wi1 - 4.0, jy1 - 3.5),
            (jx1 + 0.45 * (x_wi1 - jx1), jy1 + cov_j + 0.9),
            f"W21@{spec['wall_bars']['W21']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.15,
        )
        xm_d, ym_d = 0.5 * (x_d1 + x_h2), 0.5 * (y_h1 + y_d2)
        cad_callout_bubble(msp, "W23", xm_d - 14.0, ym_d + 14.0, xm_d, ym_d, r=2.5)
        cad_callout_bubble(msp, "W22", jx1 + 22.0, y_ri1 + 12.0, jx1 + 22.0, y_ri1 - cov_j, r=2.5)
        cad_callout_bubble(msp, "W21", jx1 + 48.0, y_ri1 + 12.0, jx1 + 48.0, y_ri1 - cov_j - 0.9, r=2.5)
        cad_dim_v(msp, jy1, y_ri1, jx1 - 10.0, jx1, f"{int(T_ret)}", h=1.55, left=True, style="AIC_DIM_SM")
        cad_dim_h(msp, x_wi1, jx1 + wj1, jy1 + hj1 + 8.0, jy1 + hj1, f"ABUT={int(T_s)}", h=1.55, style="AIC_DIM_SM")
        cad_title_underlined(msp, "JUNCTION: ABUTMENT & SOLID RETURN WALL", f"(300x300 HAUNCH · SCALE {lbl_j})", jx1 + 0.5 * wj1, jy1 - 15.0, h=1.48)

    # 5B: Return / Wing Wall-to-Dirt Wall Junction Plan with vertical bar section dots!
    jx2, jy2 = 282.0, 88.0
    wj2, hj2 = 128.0, 76.0
    tw2 = max(9.5, min(32.0, T_d * sc_j))
    x_wi2 = jx2 + wj2 - tw2
    y_ri2 = jy2 + tr_s
    cad_pl(
        msp,
        [(jx2, jy2), (jx2 + wj2, jy2), (jx2 + wj2, jy2 + hj2),
         (x_wi2, jy2 + hj2), (x_wi2, y_ri2 + hch_s), (x_wi2 - hch_s, y_ri2), (jx2, y_ri2)],
        layer="CONC_OUTLINE", close=True,
    )
    cad_pl(msp, [(jx2 + cov_j, jy2 + cov_j), (jx2 + wj2 - cov_j, jy2 + cov_j), (jx2 + wj2 - cov_j, jy2 + hj2 - cov_j)], layer="REBAR_MAIN")
    cad_pl(msp, [(jx2 + cov_j, y_ri2 - cov_j), (jx2 + wj2 - cov_j - 1.5, y_ri2 - cov_j), (jx2 + wj2 - cov_j - 1.5, jy2 + cov_j + 1.5)], layer="REBAR_MAIN")
    x_v2 = x_wi2 + cov_j
    cad_pl(msp, [(x_v2, jy2 + hj2 - cov_j), (x_v2, jy2 + cov_j + 1.6), (max(jx2 + cov_j + 8.0, x_v2 - 16.0), jy2 + cov_j + 1.6)], layer="REBAR_MAIN")
    y_h1b = y_ri2 - cov_j - 0.8
    x_h2b = x_wi2 + cov_j + 0.8
    x_d1b = (x_wi2 - hch_s) + (y_h1b - y_ri2) + cov_diag * math.sqrt(2.0)
    y_d2b = (y_ri2 + hch_s) + (x_h2b - x_wi2) - cov_diag * math.sqrt(2.0)
    cad_pl(msp, [(max(jx2 + cov_j + 6.0, x_d1b - 15.0), y_h1b), (x_d1b, y_h1b), (x_h2b, y_d2b), (x_h2b, min(jy2 + hj2 - cov_j - 4.0, y_d2b + 15.0))], layer="REBAR_STIRRUP")
    # Vertical bar section dots (W21 return + W9/W10 dirt wall, clamped <= 0.45mm)!
    for kd_r in range(6):
        xdr = jx2 + cov_j + 4.0 + kd_r * max(2.0, (x_wi2 - jx2 - cov_j - 8.0)) / 5.0
        cad_dot(msp, xdr, jy2 + cov_j + 0.9, r=0.42, layer="REBAR_MAIN")
        cad_dot(msp, xdr, y_ri2 - cov_j - 0.9, r=0.42, layer="REBAR_MAIN")
    for kd_d in range(5):
        ydd = jy2 + cov_j + 4.0 + kd_d * max(2.0, hj2 - 2.0 * cov_j - 8.0) / 4.0
        cad_dot(msp, jx2 + wj2 - cov_j - 0.8, ydd, r=0.42, layer="REBAR_MAIN")
        if ydd >= y_ri2 + 1.0:
            cad_dot(msp, x_wi2 + cov_j + 0.8, ydd, r=0.42, layer="REBAR_MAIN")
    cad_bar_range(
        msp,
        (jx2 + cov_j + 4.0, jy2 - 3.5),
        (x_wi2 - 4.0, jy2 - 3.5),
        (jx2 + 0.45 * (x_wi2 - jx2), jy2 + cov_j + 0.9),
        f"W21@{spec['wall_bars']['W21']['spacing']}",
        mark=None,
        is_crossing=True,
        text_h=1.15,
    )
    xm_db, ym_db = 0.5 * (x_d1b + x_h2b), 0.5 * (y_h1b + y_d2b)
    cad_callout_bubble(msp, "W24", xm_db - 14.0, ym_db + 14.0, xm_db, ym_db, r=2.5)
    cad_callout_bubble(msp, "W22", jx2 + 22.0, y_ri2 + 12.0, jx2 + 22.0, y_ri2 - cov_j, r=2.5)
    cad_callout_bubble(msp, "W10", jx2 + wj2 + 11.0, jy2 + hj2 * 0.62, jx2 + wj2 - cov_j - 0.8, jy2 + hj2 * 0.62, r=2.5)
    cad_dim_v(msp, jy2, y_ri2, jx2 - 10.0, jx2, f"{int(T_ret)}", h=1.55, left=True, style="AIC_DIM_SM")
    cad_dim_h(msp, x_wi2, jx2 + wj2, jy2 + hj2 + 8.0, jy2 + hj2, f"DIRT={int(T_d)}", h=1.55, style="AIC_DIM_SM")
    cad_title_underlined(msp, "JUNCTION: RETURN / WING & DIRT WALL", f"(300x300 HAUNCH · SCALE {lbl_j})", jx2 + 0.5 * wj2, jy2 - 15.0, h=1.48)

    # =========================================================================
    # RIGHT COLUMN (x ∈ [490, 824], y ∈ [60, 574]):
    #   TOP: COMPACT 5-COLUMN GAP-FREE BBS SCHEDULE (row_h = 9.0mm, W1..Wn)
    #   MID: VIEW 7 (STAGGERED CROSS-LINKS) + VIEW 6 (PARAMETRIC DETAIL Y CORBEL)
    #   BOT: FRAMED GENERAL NOTES & CURTAILMENT / STEEL SUMMARY
    # =========================================================================
    w_items = [
        (mk, str(b["dia"]), str(b["spec"]), str(int(b["cut_len"])), str(b["shape"]))
        for mk, b in spec["wall_bars"].items()
    ]
    # Compact 9.0mm row height (or 8.5mm if 26 rows) — NEVER bloated 27.5mm!
    row_h_s2 = 8.6 if len(w_items) >= 25 else 9.0
    y_after_s2 = _draw_schedule_table(
        msp, 492.0, 574.0, [18.0, 15.0, 82.0, 32.0, 185.0],
        f"{abut_lbl} ABUTMENT, CAP, DIRT & WING WALL REINFORCEMENT SCHEDULE (W1..W{len(w_items)})",
        w_items, row_h=row_h_s2,
    )

    # --- VIEW 7 (RIGHT-MID-LEFT): STAGGERED CROSS-LINKS SECTION AT LVL G / H (SNAPPED SCALE!) ---
    gx, gy = 502.0, max(214.0, min(256.0, y_after_s2 - 58.0))
    gw_s = min(98.0, max(62.0, 1400.0 * sc_lnk))
    gh_s = min(32.0, max(18.0, T_s * sc_lnk))
    cad_rect(msp, gx, gy, gw_s, gh_s, layer="CONC_OUTLINE")
    cov_l7 = max(2.2, cov_w * sc_lnk)
    n_lnk_bars = 5
    for k in range(n_lnk_bars):
        lx = gx + 7.0 + k * (gw_s - 14.0) / float(n_lnk_bars - 1)
        cad_dot(msp, lx, gy + cov_l7, r=0.42, layer="REBAR_MAIN")
        cad_dot(msp, lx, gy + gh_s - cov_l7, r=0.42, layer="REBAR_MAIN")
        if k % 2 == 0:
            cad_pl(
                msp,
                [(lx - 2.2, gy + gh_s - cov_l7 - 2.2), (lx - 2.2, gy + gh_s - cov_l7 + 1.4),
                 (lx, gy + gh_s - cov_l7 + 1.4), (lx, gy + cov_l7 - 1.4),
                 (lx + 2.2, gy + cov_l7 - 1.4), (lx + 2.2, gy + cov_l7 + 2.2)],
                layer="REBAR_STIRRUP", fillet_r=0.65,
            )
    cad_dim_v(msp, gy, gy + gh_s, gx - 8.5, gx, f"{int(T_s)}", h=1.45, left=True, style="AIC_DIM_SM")
    cad_callout_bubble(msp, "W7", gx + gw_s + 11.0, gy + 0.5 * gh_s, gx + gw_s - 7.0, gy + 0.5 * gh_s, r=2.5)
    cad_title_underlined(msp, "SECTION AT LVL. G / H (STAGGERED LINKS)", f"({spec['wall_bars']['W7']['dia']} DIA @ {spec['wall_bars']['W7']['spec']} · SCALE {lbl_lnk})", gx + 0.5 * gw_s, gy - 11.0, h=1.38)

    # --- VIEW 6 (RIGHT-MID-RIGHT): PARAMETRIC DETAIL 'Y' APPROACH SLAB CORBEL (SNAPPED SCALE!) ---
    yx, yy = 696.0, max(194.0, min(232.0, y_after_s2 - 80.0))
    cp6 = corbel_proj * sc_corb
    ch6 = corbel_h * sc_corb
    cd6 = corbel_drop * sc_corb
    td6 = T_d * sc_corb
    tot_h6 = cd6 + ch6 + 22.0
    cov_c6 = max(1.6, cov_w * sc_corb)
    # Concrete profile of dirt wall top + parametric approach corbel bracket
    cad_pl(
        msp,
        [
            (yx + cp6, yy), (yx + cp6 + td6, yy), (yx + cp6 + td6, yy + tot_h6),
            (yx + cp6, yy + tot_h6), (yx + cp6, yy + tot_h6 - cd6),
            (yx, yy + tot_h6 - cd6), (yx, yy + tot_h6 - cd6 - ch6 * 0.58),
            (yx + cp6, yy + tot_h6 - cd6 - ch6),
        ],
        layer="CONC_OUTLINE", close=True,
    )
    cad_jagged_break_line(msp, yx + cp6 - 2.0, yy, yx + cp6 + td6 + 2.0, yy, layer="CONC_OUTLINE")
    # Closed trapezoidal corbel stirrup W16 + horizontal tie & corner bars W17
    y_c_top = yy + tot_h6 - cd6 - cov_c6
    y_c_bot = yy + tot_h6 - cd6 - ch6 + cov_c6
    y_c_mid = yy + tot_h6 - cd6 - ch6 * 0.58 + cov_c6 * 0.6
    cad_pl(
        msp,
        [(yx + cov_c6, y_c_top), (yx + cp6 + td6 - cov_c6, y_c_top),
         (yx + cp6 + td6 - cov_c6, y_c_bot), (yx + cp6, y_c_bot + 1.0), (yx + cov_c6, y_c_mid)],
        layer="REBAR_STIRRUP", close=True,
    )
    cad_line(msp, yx + cov_c6, 0.5 * (y_c_top + y_c_mid), yx + cp6 + td6 - cov_c6, 0.5 * (y_c_top + y_c_mid), layer="REBAR_STIRRUP")
    cad_dot(msp, yx + cov_c6 + 1.2, y_c_top - 1.0, r=0.42, layer="REBAR_MAIN")
    cad_dot(msp, yx + cov_c6 + 1.2, y_c_mid + 0.8, r=0.42, layer="REBAR_MAIN")
    cad_bar_range(
        msp,
        (yx + cov_c6, y_c_top + 2.4),
        (yx + cp6 + td6 - cov_c6, y_c_top + 2.4),
        (yx + 0.5 * (cp6 + td6), y_c_top),
        f"W16@{spec['wall_bars']['W16']['spacing']}",
        mark=None,
        is_crossing=False,
        text_h=1.10,
    )
    cad_dim_h(msp, yx, yx + cp6, yy + tot_h6 + 8.0, yy + tot_h6 - cd6, f"{int(corbel_proj)}", h=1.45, style="AIC_DIM_SM")
    cad_dim_v(msp, yy + tot_h6 - cd6 - ch6, yy + tot_h6 - cd6, yx - 10.0, yx, f"{int(corbel_h)}", h=1.45, left=True, style="AIC_DIM_SM")
    cad_callout_bubble(msp, "W16", yx + cp6 + td6 + 13.0, y_c_bot + 2.0, yx + cp6 + td6 - cov_c6, y_c_bot + 2.0, r=2.4)
    cad_callout_bubble(msp, "W17", yx + cp6 + td6 + 13.0, y_c_top, yx + cp6 + td6 - cov_c6, y_c_top, r=2.4)
    cad_title_underlined(msp, "DETAIL AT 'Y' (APPROACH CORBEL)", f"(SLAB {int(spec['approach_slab_t'])}mm · {int(corbel_proj)}x{int(corbel_h)} · SCALE {lbl_corb})", yx + 0.5 * (cp6 + td6), yy - 11.0, h=1.40)

    # --- FRAMED GENERAL NOTES BOX AT BOTTOM-RIGHT (x ∈ [492, 824], y ∈ [58, 174]) ---
    ab_notes = [
        f"GENERAL NOTES ({abut_lbl} ABUTMENT, {wing_lbl} & {cap_prof.upper()} CAP):",
        f"1. CONCRETE: M{spec['fck']} (STEM / CAP / RETURN / DIRT WALL); STEEL: {spec['grade_steel']} (IS:1786).",
        f"2. CLEAR COVER: {int(cov_w)}mm ALL ABUTMENT FACES; JUNCTION HAUNCH CHAMFER = 300x300mm.",
        f"3. CURTAILMENT: ALTERNATE STEM VERTICALS (W2/W4) CURTAILED AT 0.65H ({int(round(0.65 * H_s))}mm ABOVE CAP).",
        f"4. STAGGERED LINKS (W7): {spec['wall_bars']['W7']['dia']} DIA @ {spec['wall_bars']['W7']['spec']} WITH 135/180 DEG HOOKS.",
        "5. PROVIDE 100 DIA WEEP HOLES @ 1000 C/C STAGGERED WITH GRADED BACKING FILTER MEDIA.",
        f"6. APPROACH CORBEL: {int(corbel_proj)}x{int(corbel_h)}mm FOR {int(spec['approach_slab_t'])}mm APPROACH SLAB. TOTAL STEEL = {reg['total_steel_kg_per_abutment']:,.1f} kg.",
    ]
    n_box_h = len(ab_notes) * 7.2 + 8.0
    n_box_top = min(172.0, yy - 24.0)
    if n_box_top - n_box_h < 56.0:
        n_box_top = 56.0 + n_box_h
    cad_rect(msp, 492.0, n_box_top - n_box_h, 332.0, n_box_h, layer="TABLE_GRID")
    for ni, nln in enumerate(ab_notes):
        cad_text(msp, nln, 496.0, n_box_top - 5.2 - ni * 7.2, h=1.40 if ni == 0 else 1.22, layer="TEXT_TITLE" if ni == 0 else "TEXT_NOTE")

    enforce_cad_dxf_standards(doc)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_single_pile_abutment_sheet(spec: dict[str, Any], sheet_id: str, out_path: Path) -> dict[str, Any]:
    sid = str(sheet_id or "").strip()
    low = sid.lower()
    if sid == "02_Wall_Abutment_ReturnWall_DirtWall_Rebar" or (
        sid != "01_Abutment_Pile_and_PileCap_Rebar"
        and any(tok in low for tok in ("02_", "03_", "wall", "shaft", "stem", "return", "dirt", "wing"))
    ):
        return generate_sheet_02_wall_abutment_return_dirt(spec, out_path)
    return generate_sheet_01_pile_cap(spec, out_path)


def generate_pile_abutment_dxf(
    sheet_id: str,
    out_path: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a single Pile Abutment DXF sheet with optional live Rebar Studio overrides (SSOT)."""
    spec = build_pile_abutment_spec(
        app_P=app_P, app_res=app_res, overrides=overrides,
        live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
    )
    return generate_single_pile_abutment_sheet(spec, sheet_id, Path(out_path))


def build_complete_pile_abutment_pack(
    out_dir: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    render_previews: bool = False,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = build_pile_abutment_spec(
        app_P=app_P, app_res=app_res, overrides=overrides,
        live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
    )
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
        "abut_type": spec["abut_type"],
        "abut_cap_profile": spec["abut_cap_profile"],
        "wing_wall_type": spec["wing_wall_type"],
        "total_marks": reg["total_marks"],
        "total_steel_kg_per_abutment": reg["total_steel_kg_per_abutment"],
        "3d_cage_marks": cage["total_marks"],
        "3d_protrusions": cage["protrusions"],
        "sheets": sheets_out,
    }
