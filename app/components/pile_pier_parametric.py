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
        elif shp in ("trap_6leg", "trap_4leg", "trap_2leg"):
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
            # Clamp inner vertical legs strictly between sy0 and sy1 (ZERO downward overshoot!)
            inner_fracs = (-0.60, -0.20, 0.20, 0.60) if shp == "trap_6leg" else ((-0.35, 0.35) if shp == "trap_4leg" else ())
            for frac in inner_fracs:
                cad_line(msp, xm + w_bot * frac, sy0 + 0.25, xm + w_bot * frac, sy1 - 0.25, layer="REBAR_STIRRUP")
        elif shp == "circle_ring":
            cad_circle(msp, xm, ym, r=min(sh * 0.46, 5.5), layer="REBAR_STIRRUP")
        elif shp == "pointed_hoop":
            rs = min(sh * 0.42, 4.0)
            ls = min(11.0, sw * 0.22)
            pr = rs * 1.45
            pts_pt = [
                (xm - ls - pr, ym), (xm - ls, ym + rs), (xm + ls, ym + rs),
                (xm + ls + pr, ym), (xm + ls, ym - rs), (xm - ls, ym - rs),
            ]
            cad_pl(msp, pts_pt, layer="REBAR_STIRRUP", close=True, fillet_r=0.45)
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
        elif shp == "chair_link":
            cw_c = min(14.0, sw * 0.24)
            cad_pl(
                msp,
                [(xm - cw_c * 1.4, sy0), (xm - cw_c * 0.6, sy0), (xm - cw_c * 0.6, sy1), (xm + cw_c * 0.6, sy1), (xm + cw_c * 0.6, sy0), (xm + cw_c * 1.4, sy0)],
                layer="REBAR_STIRRUP",
                fillet_r=0.45,
            )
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


_CLEAN_PP_SCALES = (15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200)


def _snap_pp_scale_den(sc_val: float, min_den: int = 20, max_den: int = 200) -> int:
    raw = 1.0 / max(1e-6, float(sc_val))
    for s in _CLEAN_PP_SCALES:
        if s >= raw * 0.96 and s >= min_den:
            return min(max_den, s)
    return max_den


def _extract_live_comp_cfg(
    comp_keys: tuple[str, ...],
    rebar_cfgs: dict[str, Any] | None,
    live_layers: list[dict[str, Any]] | dict[str, Any] | None,
    live_cover: float | dict[str, Any] | None,
) -> dict[str, Any]:
    """Extract normalized live reinforcement parameters (template_id, cover, layers, scalar dia/spacing/count/legs)."""
    out: dict[str, Any] = {"layers": []}
    cfgs = rebar_cfgs if isinstance(rebar_cfgs, dict) else {}

    def _cfg_get(obj: Any, *names: str) -> Any:
        for nm in names:
            if isinstance(obj, dict) and obj.get(nm) is not None:
                return obj.get(nm)
            if not isinstance(obj, dict) and hasattr(obj, nm):
                v = getattr(obj, nm)
                if v is not None:
                    return v
        return None

    matched_cfg = None
    for ck in comp_keys:
        if ck in cfgs and cfgs[ck] is not None:
            matched_cfg = cfgs[ck]
            break

    if matched_cfg is not None:
        st_obj = _cfg_get(matched_cfg, "liveStudioState", "studioState")
        if isinstance(st_obj, dict):
            if isinstance(st_obj.get("layers"), list):
                out["layers"] = [dict(x) for x in st_obj["layers"] if isinstance(x, dict) and x.get("visible", True) is not False]
            if st_obj.get("cover") is not None:
                try:
                    out["cover_mm"] = float(st_obj["cover"])
                except Exception:
                    pass
        raw_lys = _cfg_get(matched_cfg, "layers")
        if not out["layers"] and isinstance(raw_lys, list):
            out["layers"] = [dict(x) for x in raw_lys if isinstance(x, dict) and x.get("visible", True) is not False]
        tid = _cfg_get(matched_cfg, "template_id", "templateId", "id")
        if tid:
            out["template_id"] = str(tid).strip()
        tname = _cfg_get(matched_cfg, "template_name", "templateName", "name")
        if tname:
            out["template_name"] = str(tname).strip()
        for dst, srcs in (
            ("cover_mm", ("cover_mm", "cover", "coverMm")),
            ("main_dia", ("main_dia_mm", "main_dia", "mainDia")),
            ("main_count", ("main_count", "mainCount")),
            ("main_spacing", ("main_spacing_mm", "main_spacing", "mainSpacing")),
            ("sec_dia", ("sec_dia_mm", "sec_dia", "secDia")),
            ("sec_count", ("sec_count", "secCount")),
            ("sec_spacing", ("sec_spacing_mm", "sec_spacing", "secSpacing")),
            ("stirrup_dia", ("stirrup_dia_mm", "stirrup_dia", "stirrupDia", "tie_dia_mm", "tie_dia")),
            ("stirrup_spc_end", ("stirrup_spc_end_mm", "stirrup_spc_end", "stirrup_spacing_mm", "stirrup_spacing", "endPitchMm")),
            ("stirrup_spc_mid", ("stirrup_spc_mid_mm", "stirrup_spc_mid", "midPitchMm")),
            ("stirrup_legs", ("stirrup_legs", "legs")),
        ):
            val = _cfg_get(matched_cfg, *srcs)
            if val is not None and val != "":
                try:
                    fval = float(val)
                    if math.isfinite(fval) and fval > 0.0:
                        out[dst] = fval
                except Exception:
                    pass
        hd = _cfg_get(matched_cfg, "has_diamond_tie", "hasDiamondTie")
        if hd is not None:
            out["has_diamond_tie"] = bool(hd)

    if isinstance(live_layers, dict):
        for ck in comp_keys:
            if isinstance(live_layers.get(ck), list) and live_layers[ck]:
                out["layers"] = [dict(x) for x in live_layers[ck] if isinstance(x, dict) and x.get("visible", True) is not False]
                break
    elif isinstance(live_layers, list) and live_layers:
        out["layers"] = [dict(x) for x in live_layers if isinstance(x, dict) and x.get("visible", True) is not False]

    if isinstance(live_cover, dict):
        for ck in comp_keys:
            if live_cover.get(ck) is not None:
                try:
                    out["cover_mm"] = float(live_cover[ck])
                    break
                except Exception:
                    pass
    elif live_cover is not None:
        try:
            out["cover_mm"] = float(live_cover)
        except Exception:
            pass

    return out


def _find_live_layer(
    layers: list[dict[str, Any]],
    *,
    marks: tuple[str, ...] = (),
    roles: tuple[str, ...] = (),
    exclude_roles: tuple[str, ...] = (),
) -> dict[str, Any] | None:
    mk_set = {m.upper() for m in marks}
    rl_set = {r.lower() for r in roles}
    ex_set = {r.lower() for r in exclude_roles}
    if mk_set:
        for ly in layers:
            rl = str(ly.get("role") or "").strip().lower()
            if ex_set and rl in ex_set:
                continue
            if str(ly.get("mark") or "").strip().upper() in mk_set:
                return ly
    if rl_set:
        for ly in layers:
            rl = str(ly.get("role") or "").strip().lower()
            if ex_set and rl in ex_set:
                continue
            if rl in rl_set:
                return ly
    return None


def _ly_spacing(ly: dict[str, Any] | None) -> int:
    if not isinstance(ly, dict):
        return 0
    for k in ("endPitchMm", "spacing", "spacing_mm"):
        v = ly.get(k)
        if v is not None and v != "":
            try:
                fv = float(v)
                if fv >= 40.0:
                    return int(round(fv))
            except Exception:
                pass
    mode = str(ly.get("mode") or "").strip().lower()
    qv = ly.get("qty")
    if qv is not None and qv != "":
        try:
            fv = float(qv)
            if (mode == "spacing" and fv >= 40.0) or (not mode and fv >= 60.0):
                return int(round(fv))
        except Exception:
            pass
    return 0


def _ly_count(ly: dict[str, Any] | None) -> int:
    if not isinstance(ly, dict):
        return 0
    for k in ("count", "nos"):
        v = ly.get(k)
        if v is not None and v != "":
            try:
                fv = float(v)
                if fv >= 1.0:
                    return int(round(fv))
            except Exception:
                pass
    mode = str(ly.get("mode") or "").strip().lower()
    qv = ly.get("qty")
    if qv is not None and qv != "":
        try:
            fv = float(qv)
            if (mode == "count" and fv >= 1.0) or (not mode and 0.0 < fv < 60.0):
                return int(round(fv))
        except Exception:
            pass
    return 0


def _fmt_pitch_spec(end_mm: int, mid_mm: int | None = None, suffix: str = "") -> str:
    base = f"{end_mm}/{mid_mm} c/c" if (mid_mm and mid_mm > end_mm + 5) else f"{end_mm} c/c"
    return f"{base} ({suffix})" if suffix else base


def build_pile_pier_spec(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | dict[str, Any] | None = None,
    live_cover: float | dict[str, Any] | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 100% parametric Pile + Pile Cap + Semicircular/Pointed/Square Wall/Circular/Multi/Hammer Pier + Flared/Stepped Pier Cap spec."""
    P = app_P if isinstance(app_P, dict) else {}
    ov = overrides if isinstance(overrides, dict) else {}
    eff_live_layers = live_layers if live_layers is not None else (ov.get("live_layers") if ov.get("live_layers") is not None else ov.get("layers"))
    eff_live_cover = live_cover if live_cover is not None else (ov.get("live_cover") if ov.get("live_cover") is not None else ov.get("cover_mm"))
    eff_rebar_cfgs = rebar_cfgs if rebar_cfgs is not None else (ov.get("rebar_cfgs") if isinstance(ov.get("rebar_cfgs"), dict) else None)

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
        normalize_found_kind,
        normalize_pier_type,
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

    geo3d_in = (
        ov.get("geometry_3d")
        if isinstance(ov.get("geometry_3d"), dict)
        else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    )
    pr_res = (app_res.get("pier") if isinstance(app_res, dict) and isinstance(app_res.get("pier"), dict) else {})
    pr_f_res = (
        pr_res.get("fnd")
        if isinstance(pr_res.get("fnd"), dict)
        else (pr_res.get("f") if isinstance(pr_res.get("f"), dict) else {})
    )

    s_cfg_in = ov.get("component_shapes") if isinstance(ov.get("component_shapes"), dict) else (
        ov.get("shape_cfg") if isinstance(ov.get("shape_cfg"), dict) else None
    )
    resolved = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=app_res, geometry_3d=geo3d_in, component_shapes=s_cfg_in,
        default_pier="wall", default_found="pile",
    )
    s_cfg = resolved["component_shapes"]
    if ov.get("pier_type"):
        pier_type = normalize_pier_type(ov.get("pier_type"), fallback=resolved["pier_type"])
    else:
        pier_type = resolved["pier_type"]
    pier_n_cols = (
        2 if pier_type == "pylon"
        else (max(2, min(5, int(ov.get("pier_n_cols") or resolved["pier_n_cols"] or (3 if deck_w >= 13500.0 else 2)))) if pier_type == "multi" else 1)
    )
    pier_wall_cutwater = str(ov.get("pier_wall_cutwater") or resolved["pier_wall_cutwater"] or "semicircular").strip().lower()
    if pier_wall_cutwater not in ("semicircular", "pointed", "square"):
        pier_wall_cutwater = "semicircular"
    pier_cap_profile = str(ov.get("pier_cap_profile") or resolved["pier_cap_profile"] or "curved").strip().lower()
    if pier_cap_profile not in ("curved", "chamfered", "flat"):
        pier_cap_profile = "curved"
    pier_col_collar = bool(ov.get("pier_col_collar") if ov.get("pier_col_collar") is not None else resolved["pier_col_collar"])
    if ov.get("found_pier"):
        found_pier = normalize_found_kind(ov.get("found_pier"), fallback=resolved["found_pier"])
    else:
        found_pier = resolved["found_pier"]
    footing_profile = str(ov.get("footing_profile") or resolved["footing_profile"] or "sloped").strip().lower()
    if footing_profile not in ("sloped", "stepped", "flat"):
        footing_profile = "sloped"
    footing_edge_ratio = max(0.35, min(0.85, float(ov.get("footing_edge_ratio") or s_cfg.get("footing_edge_ratio") or 0.50)))
    footing_collar_mm = max(150.0, min(350.0, float(ov.get("footing_collar_mm") or s_cfg.get("footing_collar_mm") or 220.0)))

    _pf_live = resolve_live_foundation_dims(app_P=P, app_res=app_res, geometry_3d=geo3d_in, is_abut=False)
    _pf_key_d = parse_pile_dia_from_found_key(P.get("foundPier") or P.get("found"))

    # Pier shaft thickness needed early for open/raft/well defaults
    T_pier = _to_mm(ov.get("T_pier") or ov.get("pierD") or ov.get("by") or P.get("pierT") or P.get("pT"), thr=20.0) or 1200.0
    T_pier = round(max(600.0, min(3600.0, T_pier)))
    R_cw = round(T_pier * 0.5)

    # Pile diameter (never read well diameter > 2.5m from P.pfD as pile dia!)
    _p_pfd_pile = _to_mm(P.get("pfD") or P.get("pfDia"), thr=20.0) if found_pier == "pile" else 0.0
    if _p_pfd_pile > 2500.0:
        _p_pfd_pile = 0.0
    _raw_dp = (
        _to_mm(ov.get("D_pile") or ov.get("pileDia"), thr=20.0)
        or _p_pfd_pile
        or _to_mm(P.get("pileDia") or P.get("pDia"), thr=20.0)
        or _pf_key_d
        or (_pf_live["pile_dia_mm"] if (app_res or geo3d_in or P.get("foundPier")) else 0.0)
        or 1200.0
    )
    D_pile = round(max(600.0, min(2500.0, _raw_dp)))

    # K-250 IRC:78 / IS:2911 Code-Compliant Pile Spacing, Overhang (>=150mm), Edge Distance & Cap Floor
    _soil_str = str(ov.get("soil") or P.get("soil") or P.get("soilType") or P.get("foundSoil") or "").lower()
    _is_rock_pile = bool(ov.get("is_rock") or ("rock" in _soil_str))
    _s_min_code = round((2.5 if _is_rock_pile else 3.0) * D_pile)
    _ovh_in_mm = _to_mm(
        ov.get("pile_overhang_mm") or P.get("pileOvh") or P.get("pileOverhang") or P.get("pile_overhang_mm"),
        thr=10.0,
    )
    _ovh_min_mm = max(150.0, _ovh_in_mm)
    _edge_min_code = float(math.ceil((0.5 * D_pile + _ovh_min_mm) / 50.0) * 50.0)

    # Custom Pile Spacing (longitudinal & transverse) & Edge Distance (#12 + K-250 Code Floors!)
    _raw_sp_l = _to_mm(ov.get("S_pile_long") or ov.get("S_pile") or _pf_live.get("pitch_long_mm") or P.get("pileSp"), thr=20.0)
    _raw_sp_t = _to_mm(ov.get("S_pile_trans") or ov.get("S_pile") or _pf_live.get("pitch_trans_mm") or P.get("pileSp"), thr=20.0)
    S_pile_long = round(max(_s_min_code, _raw_sp_l or _s_min_code))
    S_pile_trans = round(max(_s_min_code, _raw_sp_t or S_pile_long))
    S_pile = S_pile_long
    _raw_e_pile = _to_mm(ov.get("e_pile") or P.get("pileEdge"), thr=10.0)
    e_pile = round(max(_edge_min_code, _raw_e_pile or _edge_min_code))

    # Well Foundation Dimensions (#16 — honor _pf_live, P["pfD"/"wellOD"/"wellID"/"wellStein"/"pfNW"/"pfDf"], pr_f_res)
    _well_od_cand = (
        _to_mm(ov.get("well_outer_d"), thr=30.0)
        or (_to_mm(P.get("pfD"), thr=30.0) if found_pier == "well" else 0.0)
        or _to_mm(P.get("wellOD") or P.get("wellD"), thr=30.0)
        or float(_pf_live.get("well_outer_d_mm") or 0.0)
        or _to_mm(pr_f_res.get("D") or pr_f_res.get("D_outer"), thr=30.0)
        or max(5500.0, min(9000.0, deck_w * 0.65))
    )
    well_outer_d = round(max(3000.0, min(14000.0, _well_od_cand)))
    _stein_in = _to_mm(ov.get("well_stein") or P.get("wellStein") or pr_f_res.get("stein"), thr=10.0)
    _wid_explicit = _to_mm(ov.get("well_inner_d") or P.get("wellID"), thr=30.0)
    _wid_in = (
        _wid_explicit
        or (0.0 if _stein_in >= 300.0 else (
            (float(_pf_live.get("well_inner_d_mm") or 0.0) if (not ov.get("well_outer_d") and abs(float(_pf_live.get("well_outer_d_mm") or 0.0) - well_outer_d) <= 50.0) else 0.0)
            or _to_mm(pr_f_res.get("di") or pr_f_res.get("D_inner"), thr=30.0)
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
    n_wells = max(1, min(3, int(round(float(ov.get("n_wells") or P.get("pfNW") or _pf_live.get("n_wells") or pr_f_res.get("nW") or 1)))))
    well_cc = round(well_outer_d + max(1000.0, round(well_outer_d * 0.15 / 50.0) * 50.0)) if n_wells >= 2 else 0.0
    well_len = round(
        _to_mm(ov.get("well_len") or (P.get("pfDf") if found_pier == "well" else None) or P.get("wellLen"), thr=100.0)
        or float(_pf_live.get("well_len_mm") or 0.0)
        or _to_mm(pr_f_res.get("Df") if found_pier == "well" else None, thr=100.0)
        or 18000.0
    )

    # Guard _has_live_grid strictly with n_long > 0 and n_trans > 0 (#13 — ZERO 1x1 collapse on open/well!)
    _live_nl = int(_pf_live.get("n_long") or 0)
    _live_nt = int(_pf_live.get("n_trans") or 0)
    _has_live_grid = bool(found_pier == "pile" and _live_nl > 0 and _live_nt > 0)

    if found_pier == "pile":
        N_px = max(1, min(6, int(ov.get("N_px") or P.get("pileRowsPier") or P.get("pfNl") or (_live_nl if _has_live_grid else 2))))
        _n_py_explicit = int(ov.get("N_py") or P.get("pfNt") or (_live_nt if _has_live_grid else 0))
    else:
        N_px = 0
        _n_py_explicit = 0

    _open_b_in = _to_mm(ov.get("L_pcap_LL") or P.get("pfB") or pr_f_res.get("B") or _pf_live.get("cap_w_long_mm"), thr=60.0)
    _open_l_in = _to_mm(ov.get("W_pcap_TT") or P.get("pfL") or pr_f_res.get("Lt") or pr_f_res.get("L") or _pf_live.get("cap_l_trans_mm"), thr=60.0)

    # Wall / Hammerhead / Circular / Multi-Column Pier Geometry (1:1 Locked to Canonical compute_auto_pier_wall_dims!)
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
        pier_pile_n_long_in=N_px if found_pier == "pile" else 2,
        pier_pile_n_trans_in=_n_py_explicit if _has_live_grid else 0,
        pile_sp_in_mm=S_pile_long,
        pile_edge_in_mm=e_pile,
        open_B_in_mm=_open_b_in,
        open_Lt_in_mm=_open_l_in,
    )

    # Target Pier Cap / Stem Transverse Width (needed before pile cap sizing so stem-governed minPcW = W_pier_tot + 600 aligns with Stage-1!)
    W_pier_tot_target = round(max(2.2 * T_pier, float(ov.get("W_pier_tot") or ov.get("bx") or _pw_pp["pier_cap_l_mm"])))
    stem_governed_pcap_tt = False

    # Mode-specific Footing / Cap Plan Dimensions (#12 + K-250 + v6.93.0 Stage-1 minPcW alignment!)
    if found_pier == "pile":
        N_py = max(1, min(8, _n_py_explicit if _n_py_explicit > 0 else int(_pw_pp["pier_pile_n_trans"])))
        _auto_Lx = round(max(2.0 * e_pile, (N_px - 1) * S_pile_long + 2.0 * e_pile))
        _auto_Wy_piles = round(max(2.0 * e_pile, (N_py - 1) * S_pile_trans + 2.0 * e_pile))
        _min_pc_w_stem = round(W_pier_tot_target + 600.0)
        _auto_Wy = max(_auto_Wy_piles, _min_pc_w_stem)
        _min_Lx_p = (N_px - 1) * S_pile_long + 2.0 * _edge_min_code
        _min_Wy_p = (N_py - 1) * S_pile_trans + 2.0 * _edge_min_code
        L_pcap_LL = round(_open_b_in if (_open_b_in >= _min_Lx_p and (ov.get("L_pcap_LL") or P.get("pfB"))) else _auto_Lx)
        W_pcap_TT = round(_open_l_in if (_open_l_in >= _min_Wy_p and (ov.get("W_pcap_TT") or P.get("pfL"))) else _auto_Wy)
        stem_governed_pcap_tt = bool(W_pcap_TT > _auto_Wy_piles + 1.0)
    elif found_pier == "well":
        N_py = 0
        well_trans_span = (n_wells - 1) * well_cc + well_outer_d
        L_pcap_LL = round(_open_b_in if _open_b_in >= 2500.0 else max(well_outer_d + 400.0, float(_pw_pp["pier_pc_l_mm"])))
        W_pcap_TT = round(_open_l_in if _open_l_in >= 2500.0 else max(well_trans_span + 600.0, float(_pw_pp["pier_pc_w_mm"])))
    else:
        # Open / Raft footing
        N_py = 0
        L_pcap_LL = round(_open_b_in if _open_b_in >= 1500.0 else float(_pw_pp["pier_pc_l_mm"]))
        W_pcap_TT = round(_open_l_in if _open_l_in >= 2000.0 else float(_pw_pp["pier_pc_w_mm"]))

    # D_pcap with strict m-to-mm unit normalization (#18: < 20 -> *1000) & K-250 min cap thickness >= max(1500, 1.5*D)
    _min_pile_cap_h = max(1500.0, float(math.ceil((1.5 * D_pile) / 50.0) * 50.0))
    _raw_d_pcap = (
        _to_mm(ov.get("D_pcap") or ov.get("pcD"), thr=20.0)
        or _to_mm(P.get("pfT") or P.get("pcD"), thr=20.0)
        or (float(_pf_live.get("cap_h_mm") or 0.0) if (P.get("pfT") or pr_f_res.get("tc") or pr_f_res.get("tf") or pr_f_res.get("capT") or geo3d_in) else 0.0)
    )
    if _raw_d_pcap <= 0.0:
        if found_pier == "well":
            _raw_d_pcap = max(1500.0, round(0.25 * well_outer_d / 50.0) * 50.0)
        elif found_pier in ("open", "raft"):
            _raw_d_pcap = max(1100.0, round(1.0 * T_pier / 50.0) * 50.0)
        else:
            _raw_d_pcap = _min_pile_cap_h
    if found_pier == "pile":
        _raw_d_pcap = max(_min_pile_cap_h, _raw_d_pcap)
    D_pcap = round(max(600.0, min(4000.0, _raw_d_pcap)))

    L_pile = round(
        _to_mm(ov.get("L_pile") or ov.get("pileLen") or P.get("pfLen") or P.get("pileLen"), thr=100.0)
        or (float(_pf_live.get("pile_len_mm") or 0.0) if (pr_f_res.get("Le") or pr_f_res.get("Ltot") or geo3d_in) else 0.0)
        or 21000.0
    )

    W_pier_tot = round(min(max(2.2 * T_pier, W_pcap_TT - 400.0), W_pier_tot_target))
    W_pier_stem = round(float(ov.get("W_pier_stem") or (_pw_pp["pier_wall_l_mm"] if pier_type == "hammer" else W_pier_tot)))
    W_pier_stem = round(min(max(T_pier, W_pcap_TT - 300.0), W_pier_stem))
    nose_pp = 0.0 if pier_wall_cutwater == "square" else (round(R_cw * 1.45) if pier_wall_cutwater == "pointed" else R_cw)
    L_pier_straight = round(max(600.0 if pier_type == "hammer" else 1600.0, W_pier_stem - 2.0 * nose_pp))
    H_pier = round(_to_mm(ov.get("H_pier") or ov.get("hz") or P.get("pierH") or P.get("H"), thr=50.0) or 5500.0)

    # Flared / Curved / Flat Pier Cap (B3_14) + K-249 Stepped-Seat Transition Pier Cap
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

    # K-249: Extract stepped-seat transition pier metadata from geometry_3d.piers or explicit overrides
    _step_pier_src: dict[str, Any] = {}
    if isinstance(geo3d_in, dict) and isinstance(geo3d_in.get("piers"), list):
        for _gp in geo3d_in["piers"]:
            if not isinstance(_gp, dict):
                continue
            _csm = float(_gp.get("cap_step_m") or 0.0)
            _csmm = float(_gp.get("cap_step_mm") or 0.0)
            _zl_c = _gp.get("z_cap_top_left_m")
            _zr_c = _gp.get("z_cap_top_right_m")
            _d_cap = abs(float(_zl_c) - float(_zr_c)) if (_zl_c is not None and _zr_c is not None) else 0.0
            if _csm > 0.01 or _csmm > 10.0 or _d_cap > 0.01 or bool(_gp.get("is_stepped_cap")):
                _step_pier_src = _gp
                break
        if not _step_pier_src and geo3d_in["piers"] and isinstance(geo3d_in["piers"][0], dict):
            _step_pier_src = geo3d_in["piers"][0]

    def _opt_float(val: Any) -> float | None:
        if val is None or val == "":
            return None
        try:
            f = float(val)
            return f if math.isfinite(f) else None
        except Exception:
            return None

    seat_left_rl_m = _opt_float(
        ov.get("seat_left_rl_m") if ov.get("seat_left_rl_m") is not None else (
            _step_pier_src.get("z_cap_top_left_m") if _step_pier_src.get("z_cap_top_left_m") is not None else _step_pier_src.get("seat_left_rl_m")
        )
    )
    seat_right_rl_m = _opt_float(
        ov.get("seat_right_rl_m") if ov.get("seat_right_rl_m") is not None else (
            _step_pier_src.get("z_cap_top_right_m") if _step_pier_src.get("z_cap_top_right_m") is not None else _step_pier_src.get("seat_right_rl_m")
        )
    )
    _raw_step_mm = (
        _to_mm(ov.get("cap_step_mm") or ov.get("capStepH") or ov.get("cap_step_m"), thr=10.0)
        or _to_mm(_step_pier_src.get("cap_step_mm") or _step_pier_src.get("cap_step_m"), thr=10.0)
    )
    if _raw_step_mm <= 10.0 and seat_left_rl_m is not None and seat_right_rl_m is not None:
        _raw_step_mm = abs(seat_left_rl_m - seat_right_rl_m) * 1000.0
    cap_step_mm = round(max(0.0, min(2500.0, _raw_step_mm))) if _raw_step_mm > 10.0 else 0.0
    is_stepped_cap = bool(cap_step_mm > 10.0)
    _raw_side = str(ov.get("step_side") or ov.get("stepSide") or _step_pier_src.get("step_side") or "").strip().lower()
    if _raw_side in ("left", "right"):
        step_side = _raw_side
    elif seat_left_rl_m is not None and seat_right_rl_m is not None and abs(seat_left_rl_m - seat_right_rl_m) > 0.005:
        step_side = "left" if seat_left_rl_m > seat_right_rl_m else "right"
    else:
        step_side = "left"
    ped_h_left_mm = round(
        _to_mm(
            ov.get("ped_h_left_mm") or ov.get("pedHL") or _step_pier_src.get("ped_h_left_mm") or _step_pier_src.get("ped_h_left_m"),
            thr=10.0,
        ) or ped_H
    )
    ped_h_right_mm = round(
        _to_mm(
            ov.get("ped_h_right_mm") or ov.get("pedHR") or _step_pier_src.get("ped_h_right_mm") or _step_pier_src.get("ped_h_right_m"),
            thr=10.0,
        ) or ped_H
    )

    fck = int(round(float(ov.get("fck_sub") or P.get("fckS") or 35)))
    grade_steel = str(ov.get("grade_steel") or P.get("rebarGrade") or "Fe 500D")
    # Extract live reinforcement templates (`PR-01..04` / `CR-01..04` / `PC-01..05` / `PL-01..04`)!
    shaft_keys = ("pier_circ", "pier_stem", "pier_rect") if pier_type in ("circ", "multi") else ("pier_rect", "pier_stem", "pier_circ")
    live_shaft = _extract_live_comp_cfg(shaft_keys, eff_rebar_cfgs, eff_live_layers if isinstance(eff_live_layers, dict) else None, eff_live_cover)
    live_cap = _extract_live_comp_cfg(("pier_cap",), eff_rebar_cfgs, eff_live_layers if isinstance(eff_live_layers, dict) else None, eff_live_cover)
    live_fnd = _extract_live_comp_cfg(("pile_cap", "foundation"), eff_rebar_cfgs, eff_live_layers if isinstance(eff_live_layers, dict) else None, eff_live_cover)
    # If caller passed a flat list of `live_layers`, route matching marks/roles into shaft, cap, and pile cap automatically!
    if isinstance(eff_live_layers, list) and eff_live_layers:
        flat_lys = [dict(x) for x in eff_live_layers if isinstance(x, dict) and x.get("visible", True) is not False]
        if not live_shaft["layers"]:
            live_shaft["layers"] = [
                x for x in flat_lys
                if str(x.get("mark") or "").upper().startswith(("M", "T", "P1", "P2", "P3", "P4", "P5", "P6", "P7"))
                or str(x.get("role") or "").lower() in ("inner_ring", "diamond_tie", "hinge_hoop", "cap_grid")
            ]
        if not live_cap["layers"]:
            live_cap["layers"] = [
                x for x in flat_lys
                if str(x.get("mark") or "").upper().startswith(("PC", "C"))
                or str(x.get("role") or "").lower() in ("main_high", "main_low", "tie_high", "tie_low", "step_hanger", "step_u_bar", "ped_cage", "haunch")
            ]
        if not live_fnd["layers"]:
            live_fnd["layers"] = [
                x for x in flat_lys
                if str(x.get("mark") or "").upper().startswith(("F", "PP", "OF", "WL"))
                or str(x.get("mark") or "").strip() in ("1", "2", "3", "4", "5", "6", "7", "8")
                or str(x.get("role") or "").lower() in ("chair_link", "deck_tr")
            ]

    # K-250: 75mm bored pile clear cover per IRC:78 Cl. 709.4 & IRC:112 Table 14.2 (overridable via live cover)!
    cov_pile = float(live_fnd.get("cover_mm") or 75.0)
    cov_pcap = float(live_fnd.get("cover_mm") or 75.0)
    cov_pier = float(live_shaft.get("cover_mm") or live_cap.get("cover_mm") or 50.0)
    pile_embed_mm = 75.0  # IS:2911 Cl. 6.12.7 / IRC:78 Cl. 709.5.2

    # Unified Collision-Free Foundation & Pile Bar Layer Lookup (accepts F1..F6/PP1/PP2a/PP2b AND legacy "1".."8"!)
    _ly_pp1 = _find_live_layer(live_fnd["layers"], marks=("PP1", "6", "PC6"), roles=("skin",))
    _ly_pp2a = _find_live_layer(live_fnd["layers"], marks=("PP2A", "PP2", "7", "PC7"), roles=("tie",))
    _ly_pp2b = _find_live_layer(live_fnd["layers"], marks=("PP2B", "PP2", "8", "PC8"), roles=("tie",))
    _ly_f1 = _find_live_layer(live_fnd["layers"], marks=("F1", "1", "OF1"), roles=("main",))
    _ly_f2 = _find_live_layer(live_fnd["layers"], marks=("F2", "2", "OF2"), roles=("deck_tr",))
    _ly_f3 = _find_live_layer(live_fnd["layers"], marks=("F3", "3", "OF3"), roles=("curtailed",))
    _ly_f4 = _find_live_layer(live_fnd["layers"], marks=("F4", "4", "OF4"), roles=("top_bar",))
    _ly_f5 = _find_live_layer(live_fnd["layers"], marks=("F5", "5", "OF5"), roles=("link",))
    _ly_f6 = _find_live_layer(live_fnd["layers"], marks=("F6",), roles=("chair_link",))

    n_piles = int(N_px * N_py) if found_pier == "pile" else 0
    _def_npv = 24 if D_pile >= 1500.0 else 20
    _def_dpv = 25 if D_pile >= 1500.0 else 20
    n_pile_vert = max(12, int(round(float(
        ov.get("n_pile_vert")
        or _ly_count(_ly_pp1)
        or _def_npv
    ))))
    d_pile_vert = int(round(float(
        ov.get("d_pile_vert")
        or (_ly_pp1.get("dia") if (_ly_pp1 and _ly_pp1.get("dia")) else 0)
        or _def_dpv
    )))

    # Accurate BBS Cut Lengths & Mode-Synced Bar Counts (#14, #17)
    is_tapered_open = (found_pier in ("open", "raft")) and (footing_profile != "flat")
    D_edge = round(D_pcap * footing_edge_ratio) if is_tapered_open else D_pcap
    net_L = max(300.0, L_pcap_LL - 2.0 * cov_pcap)
    net_W = max(300.0, W_pcap_TT - 2.0 * cov_pcap)
    leg_bot = max(250.0, D_edge - 2.0 * cov_pcap)
    leg_top = leg_bot
    if is_tapered_open:
        b_top_L = min(max(T_pier, L_pcap_LL - 400.0), T_pier + 2.0 * footing_collar_mm)
        b_top_W = min(max(W_pier_stem, W_pcap_TT - 400.0), W_pier_stem + 2.0 * footing_collar_mm)
        run_L = max(0.0, 0.5 * (L_pcap_LL - b_top_L))
        run_W = max(0.0, 0.5 * (W_pcap_TT - b_top_W))
        rise_h = max(0.0, D_pcap - D_edge)
        if footing_profile == "sloped":
            top_span_L = max(300.0, b_top_L + 2.0 * math.hypot(run_L, rise_h) - 2.0 * cov_pcap)
            top_span_W = max(300.0, b_top_W + 2.0 * math.hypot(run_W, rise_h) - 2.0 * cov_pcap)
        else:
            top_span_L = max(300.0, net_L + 2.0 * rise_h)
            top_span_W = max(300.0, net_W + 2.0 * rise_h)
    else:
        top_span_L = net_L
        top_span_W = net_W

    # Dynamic F5 Side-Face Perimeter Bar Count (1:1 synced across BBS, 2D dots & 3D rings!)
    _f5_dia = int(round(float(_ly_f5.get("dia") if (_ly_f5 and _ly_f5.get("dia")) else 16)))
    _f5_sp_in = _ly_spacing(_ly_f5)
    h_sf_zone = max(200.0, D_edge - 2.0 * cov_pcap - 160.0)
    if _f5_sp_in >= 60:
        n_side_face = max(2, min(10, int(round(h_sf_zone / float(_f5_sp_in))) + 1))
        sf_spacing = _f5_sp_in
    else:
        n_side_face = max(2, min(8, int(round(h_sf_zone / 250.0)) + 1))
        sf_spacing = int(round(h_sf_zone / max(1, n_side_face - 1)))

    # Common Cap / Footing Mats (Unified Collision-Free Marks F1..F6 — driven by live `pile_cap` template!)
    _d_f1 = int(round(float((_ly_f1.get("dia") if _ly_f1 and _ly_f1.get("dia") else 0) or live_fnd.get("main_dia") or 20)))
    _sp_f1 = int(round(float(_ly_spacing(_ly_f1) or live_fnd.get("main_spacing") or 100)))
    _d_f2 = int(round(float((_ly_f2.get("dia") if _ly_f2 and _ly_f2.get("dia") else 0) or (live_fnd.get("main_dia") if live_fnd.get("main_dia") else 16))))
    _sp_f2 = int(round(float(_ly_spacing(_ly_f2) or live_fnd.get("main_spacing") or 100)))
    _def_top_sp = 125 if found_pier in ("open", "raft") else 100
    _d_f3 = int(round(float((_ly_f3.get("dia") if _ly_f3 and _ly_f3.get("dia") else 0) or live_fnd.get("sec_dia") or 16)))
    _sp_f3 = int(round(float(_ly_spacing(_ly_f3) or live_fnd.get("sec_spacing") or _def_top_sp)))
    _d_f4 = int(round(float((_ly_f4.get("dia") if _ly_f4 and _ly_f4.get("dia") else 0) or live_fnd.get("sec_dia") or 16)))
    _sp_f4 = int(round(float(_ly_spacing(_ly_f4) or live_fnd.get("sec_spacing") or _def_top_sp)))
    _d_f6 = int(round(float((_ly_f6.get("dia") if _ly_f6 and _ly_f6.get("dia") else 0) or 12)))
    _sp_f6 = int(round(float(_ly_spacing(_ly_f6) or 300)))
    _d_pp2a = int(round(float((_ly_pp2a.get("dia") if _ly_pp2a and _ly_pp2a.get("dia") else 0) or live_fnd.get("stirrup_dia") or 12)))
    _sp_pp2_end = int(round(float(_ly_spacing(_ly_pp2a) or live_fnd.get("stirrup_spc_end") or 100)))
    _d_pp2b = int(round(float((_ly_pp2b.get("dia") if (_ly_pp2b and _ly_pp2b is not _ly_pp2a and _ly_pp2b.get("dia")) else 0) or (max(10, _d_pp2a - 2) if (not _ly_pp2a and not live_fnd.get("stirrup_dia")) else _d_pp2a))))
    _sp_pp2_mid = int(round(float((_ly_pp2b.get("midPitchMm") if _ly_pp2b and _ly_pp2b.get("midPitchMm") else 0) or (_ly_spacing(_ly_pp2b) if _ly_pp2b is not _ly_pp2a else 0) or live_fnd.get("stirrup_spc_mid") or max(_sp_pp2_end, 150))))

    cap_tag = "Pier Open/Raft Footing" if found_pier in ("open", "raft") else ("Pier Well Cap" if found_pier == "well" else "Pier Pile Cap")
    n_f6_chairs = max(12, (int(net_L // max(300, _sp_f6 * 2)) + 1) * (int(net_W // max(300, _sp_f6 * 2)) + 1))
    pcap_bars: dict[str, dict[str, Any]] = {
        "F1": {"dia": _d_f1, "spacing": _sp_f1, "count": int(net_W // max(50, _sp_f1)) + 1, "spec": f"{_sp_f1} c/c", "shape": "u_up", "cut_len": round(net_L + 2.0 * leg_bot), "desc": f"{cap_tag} Bottom L-L Main U-Mat Bars"},
        "F2": {"dia": _d_f2, "spacing": _sp_f2, "count": int(net_L // max(50, _sp_f2)) + 1, "spec": f"{_sp_f2} c/c", "shape": "u_up", "cut_len": round(net_W + 2.0 * leg_bot), "desc": f"{cap_tag} Bottom T-T Distribution U-Mat Bars"},
        "F3": {"dia": _d_f3, "spacing": _sp_f3, "count": int(net_W // max(50, _sp_f3)) + 1, "spec": f"{_sp_f3} c/c", "shape": "u_down", "cut_len": round(top_span_L + 2.0 * leg_top), "desc": f"{cap_tag} Top L-L U-Mat Bars ({footing_profile.upper() if found_pier in ('open', 'raft') else 'FLAT'})"},
        "F4": {"dia": _d_f4, "spacing": _sp_f4, "count": int(net_L // max(50, _sp_f4)) + 1, "spec": f"{_sp_f4} c/c", "shape": "u_down", "cut_len": round(top_span_W + 2.0 * leg_top), "desc": f"{cap_tag} Top T-T U-Mat Bars ({footing_profile.upper() if found_pier in ('open', 'raft') else 'FLAT'})"},
        "F5": {"dia": _f5_dia, "spacing": sf_spacing, "count": n_side_face, "spec": f"{n_side_face} NOS. @ {sf_spacing} c/c", "shape": "stirrup_2l", "cut_len": round(2.0 * (net_L + net_W) + 800.0), "desc": f"{cap_tag} Side-Face Perimeter Binders"},
        "F6": {"dia": _d_f6, "spacing": _sp_f6, "count": n_f6_chairs, "spec": f"{_sp_f6} c/c ({n_f6_chairs} NOS.)", "shape": "chair_link", "cut_len": round(2.0 * leg_bot + 600.0), "desc": f"{cap_tag} Vertical Mat Chairs / Shear Links"},
    }
    if found_pier == "pile":
        end_zone = min(3000.0, L_pile * 0.35)
        n_end_sp = max(4, int(round((2.0 * end_zone) / max(50.0, float(_sp_pp2_end)))))
        mid_zone = max(0.0, L_pile - 2.0 * end_zone)
        n_mid_sp = max(1, int(math.ceil(mid_zone / max(60.0, float(_sp_pp2_mid))))) if mid_zone > 0.0 else 0
        anch_cap = min(max(1000.0, D_pcap - cov_pcap - 50.0), D_pcap - cov_pcap)
        pcap_bars["PP1"] = {"dia": d_pile_vert, "spacing": round(math.pi * (D_pile - 2.0 * cov_pile) / max(1, n_pile_vert)), "count": n_pile_vert * n_piles, "spec": f"{n_pile_vert} NOS./PILE", "shape": "l_up", "cut_len": round(L_pile + anch_cap + 300.0), "desc": f"Pier Bored Pile Main Vertical Bars (+{int(anch_cap)}mm into Cap)"}
        pcap_bars["PP2a"] = {"dia": _d_pp2a, "spacing": _sp_pp2_end, "count": n_end_sp * n_piles, "spec": f"{_sp_pp2_end} c/c (ENDS {end_zone/1000.0:.1f}m)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2.0 * cov_pile) + 500.0), "desc": f"Pier Pile End-Zone Confining Spiral (Top & Bot {int(end_zone)}mm)"}
        pcap_bars["PP2b"] = {"dia": _d_pp2b, "spacing": _sp_pp2_mid, "count": n_mid_sp * n_piles, "spec": f"{_sp_pp2_mid} c/c (MID SHAFT)", "shape": "circle_ring", "cut_len": round(math.pi * (D_pile - 2.0 * cov_pile) + 450.0), "desc": "Pier Pile Mid-Shaft Confining Spiral"}
    elif found_pier == "well":
        n_w_vert_ring = max(20, int(round(math.pi * (well_outer_d - 2.0 * cov_pile) / 150.0)))
        n_w_hoops_face = max(10, int(round(well_len / 150.0)))
        n_w_curb_diag = max(20, int(round(math.pi * well_outer_d / 200.0)))
        pcap_bars["WL1"] = {"dia": 20, "spacing": 150, "count": n_wells * 2 * n_w_vert_ring, "spec": f"150 c/c ({n_wells}W OUT+IN)", "shape": "l_up", "cut_len": round(well_len + D_pcap - cov_pcap + 400.0), "desc": "Well Steining Outer & Inner Face Vertical Main Bars"}
        pcap_bars["WL2"] = {"dia": 12, "spacing": 150, "count": n_wells * 2 * n_w_hoops_face, "spec": "150 c/c (OUT+IN HOOPS)", "shape": "circle_ring", "cut_len": round(math.pi * (0.5 * (well_outer_d + well_inner_d)) + 600.0), "desc": "Well Steining Outer & Inner Horizontal Circular Hoops"}
        pcap_bars["WL3"] = {"dia": 16, "spacing": 200, "count": n_wells * n_w_curb_diag, "spec": "200 c/c (37 DEG CURB)", "shape": "l_up", "cut_len": round(max(2200.0, well_stein * 2.6) + 600.0), "desc": "Well Curb Inclined Diagonal & Cutting Edge Reinforcement"}
    else:
        # Open / Raft Footing — footing mats F1..F6 + pier starter dowels F7 (ZERO phantom piles!)
        n_start = max(16, 2 * (int(W_pier_stem // 120) + 1))
        pcap_bars["F7"] = {"dia": 20, "spacing": 120, "count": n_start, "spec": "120 c/c (PIER STARTERS)", "shape": "l_up", "cut_len": round(D_pcap - cov_pcap + 1200.0 + 450.0), "desc": "Pier Shaft Starter Dowels Anchored to Footing Bottom Mat"}

    # Pier Shaft Unified Schedule (P1, P2, P3, P4, P6, +P7 when wall/rect/hammer/pylon) — Accepts M1/M2/T1/T2/T3/T4/P1..P7!
    _ly_p1 = _find_live_layer(live_shaft["layers"], marks=("P1", "M1"), roles=("main",))
    _ly_p2 = _find_live_layer(live_shaft["layers"], marks=("P2", "M2"), roles=("inner_ring",), exclude_roles=("cap_grid",))
    _ly_p3 = _find_live_layer(live_shaft["layers"], marks=("P3", "T1"), roles=("tie",))
    _ly_p4 = _find_live_layer(live_shaft["layers"], marks=("P4", "T2", "T3"), roles=("diamond_tie", "link"), exclude_roles=("hinge_hoop",))
    _ly_p6 = _find_live_layer(live_shaft["layers"], marks=("P6", "T4"), roles=("hinge_hoop",))
    _ly_p7 = _find_live_layer(live_shaft["layers"], marks=("P7",), roles=("cap_grid",))

    _p1_dia = int(round(float((_ly_p1.get("dia") if _ly_p1 and _ly_p1.get("dia") else 0) or live_shaft.get("main_dia") or 20)))
    _p2_dia = int(round(float((_ly_p2.get("dia") if _ly_p2 and _ly_p2.get("dia") else 0) or live_shaft.get("sec_dia") or 16)))
    _p3_dia = int(round(float((_ly_p3.get("dia") if _ly_p3 and _ly_p3.get("dia") else 0) or live_shaft.get("stirrup_dia") or 16)))
    _p3_end = int(round(float(_ly_spacing(_ly_p3) or live_shaft.get("stirrup_spc_end") or 100)))
    _p3_mid = int(round(float((_ly_p3.get("midPitchMm") if _ly_p3 and _ly_p3.get("midPitchMm") else 0) or live_shaft.get("stirrup_spc_mid") or _p3_end)))
    _p4_dia = int(round(float((_ly_p4.get("dia") if _ly_p4 and _ly_p4.get("dia") else 0) or (live_shaft.get("stirrup_dia") if live_shaft.get("has_diamond_tie") else 0) or 10)))
    _p4_spc = int(round(float(_ly_spacing(_ly_p4) or (live_shaft.get("stirrup_spc_end") if live_shaft.get("has_diamond_tie") else 0) or 236)))
    _p6_dia = int(round(float((_ly_p6.get("dia") if _ly_p6 and _ly_p6.get("dia") else 0) or max(12, _p3_dia))))
    _p6_spc = int(round(float(_ly_spacing(_ly_p6) or max(75, min(100, _p3_end)))))
    _p7_dia = int(round(float((_ly_p7.get("dia") if _ly_p7 and _ly_p7.get("dia") else 0) or 12)))
    _p7_spc = int(round(float(_ly_spacing(_ly_p7) or 100)))

    _p1_cnt_live = int(round(float(_ly_count(_ly_p1) or live_shaft.get("main_count") or 0)))
    _p1_sp_live = float(_ly_spacing(_ly_p1) or live_shaft.get("main_spacing") or 0)
    _hinge_h = min(H_pier * 0.40, max(1200.0, 1.5 * T_pier))

    if pier_type in ("circ", "multi"):
        n_cols_sh = pier_n_cols if pier_type == "multi" else 1
        n_per_col = max(12, _p1_cnt_live) if _p1_cnt_live >= 8 else (max(12, int(round(math.pi * (T_pier - 2.0 * cov_pier) / max(80.0, _p1_sp_live)))) if _p1_sp_live >= 60 else (16 if pier_type == "multi" else 24))
        n_p1_tot = n_cols_sh * n_per_col
        n_p2_inner = max(8, int(round(float(_ly_count(_ly_p2) or live_shaft.get("sec_count") or 12)))) * n_cols_sh
        p3_eff_sp = 0.5 * (_p3_end + _p3_mid) if _p3_mid > _p3_end else float(_p3_end)
        p1_sp_tag = f" (@ {int(_p1_sp_live)})" if _p1_sp_live >= 60 else ""
        pier_bars: dict[str, dict[str, Any]] = {
            "P1": {"dia": _p1_dia, "count": n_p1_tot, "spec": (f"{n_cols_sh}x{n_per_col} NOS.{p1_sp_tag}" if n_cols_sh > 1 else f"{n_per_col} NOS. RADIAL{p1_sp_tag}"), "shape": "l_up", "cut_len": round(H_pier + D_pcap + H_piercap), "desc": f"{'Multi-Column' if n_cols_sh > 1 else 'Circular Column'} Outer Main Verticals (L-Hooked)"},
            "P2": {"dia": _p2_dia, "count": n_p2_inner, "spec": f"{n_p2_inner // n_cols_sh} NOS./COL" if n_cols_sh > 1 else f"{n_p2_inner} NOS. INNER", "shape": "straight", "cut_len": round(H_pier + H_piercap), "desc": "Inner Ring Secondary / Core Vertical Bars"},
            "P3": {"dia": _p3_dia, "spacing": _p3_end, "spacing_mid": _p3_mid, "count": (int(H_pier // max(50.0, p3_eff_sp)) + 1) * n_cols_sh, "spec": _fmt_pitch_spec(_p3_end, _p3_mid, "SPIRAL"), "shape": "circle_ring", "cut_len": round(math.pi * (T_pier - 2.0 * cov_pier) + 500.0), "desc": "Outer 3-Zone Confining Helical Spiral / Closed Hoops"},
            "P4": {"dia": _p4_dia, "spacing": _p4_spc, "count": (int(H_pier // max(60.0, float(_p4_spc))) + 1) * n_cols_sh, "spec": f"{_p4_spc} c/c (DIAMOND)", "shape": "stirrup_2l", "cut_len": round(4.0 * 0.707 * max(120.0, R_cw - cov_pier) + 240.0), "desc": "Internal Core 135° Seismic Diamond Ties / Cross-Links"},
            "P6": {"dia": _p6_dia, "spacing": _p6_spc, "count": (int(_hinge_h // max(50.0, float(_p6_spc))) + 1) * n_cols_sh, "spec": f"{_p6_spc} c/c (BASE {int(_hinge_h)}mm)", "shape": "circle_ring", "cut_len": round(math.pi * (T_pier - 2.0 * cov_pier) + 550.0), "desc": f"Base Plastic-Hinge Extra Confining Hoops (IRC:112, H={int(_hinge_h)}mm)"},
        }
    elif pier_type == "pylon":
        n_legs_pyl = 2
        w_leg_pyl = max(900.0, round(min(T_pier * 1.15, W_pier_tot * 0.22)))
        n_v_leg = max(16, _p1_cnt_live // 2) if _p1_cnt_live >= 16 else (max(16, int(round(2.0 * (T_pier + w_leg_pyl) / max(80.0, _p1_sp_live)))) if _p1_sp_live >= 60 else 24)
        p3_eff_sp = 0.5 * (_p3_end + _p3_mid) if _p3_mid > _p3_end else float(_p3_end)
        p1_sp_tag = f" (@ {int(_p1_sp_live)})" if _p1_sp_live >= 60 else ""
        pier_bars = {
            "P1": {"dia": _p1_dia, "count": n_legs_pyl * n_v_leg, "spec": f"2x{n_v_leg} NOS. TWIN{p1_sp_tag}", "shape": "l_up", "cut_len": round(H_pier + D_pcap + H_piercap), "desc": "Pylon Twin-Tower Outer Main Vertical Bars (Both Legs, L-Hooked)"},
            "P2": {"dia": _p2_dia, "count": n_legs_pyl * 8, "spec": "2x8 NOS. INNER", "shape": "straight", "cut_len": round(H_pier + H_piercap), "desc": "Pylon Twin-Tower Inner Core Vertical Bars"},
            "P3": {"dia": _p3_dia, "spacing": _p3_end, "spacing_mid": _p3_mid, "count": n_legs_pyl * (int(H_pier // max(50.0, p3_eff_sp)) + 1), "spec": _fmt_pitch_spec(_p3_end, _p3_mid, "TOWER HOOP"), "shape": "stirrup_2l", "cut_len": round(2.0 * (T_pier + w_leg_pyl - 4.0 * cov_pier) + 500.0), "desc": "Pylon Twin-Tower Outer 3-Zone Closed Confining Ties"},
            "P4": {"dia": _p4_dia, "spacing": _p4_spc, "count": n_legs_pyl * (int(H_pier // max(60.0, float(_p4_spc))) + 1), "spec": f"{_p4_spc} c/c (CROSS-TIE)", "shape": "hairpin_180", "cut_len": round(T_pier + 180.0), "desc": "Pylon Twin-Tower Internal Diamond / Cross-Links"},
            "P6": {"dia": _p6_dia, "spacing": _p6_spc, "count": n_legs_pyl * (int(_hinge_h // max(50.0, float(_p6_spc))) + 1), "spec": f"{_p6_spc} c/c (BASE {int(_hinge_h)}mm)", "shape": "stirrup_2l", "cut_len": round(2.0 * (T_pier + w_leg_pyl - 4.0 * cov_pier) + 550.0), "desc": f"Pylon Base Plastic-Hinge Extra Hoops (H={int(_hinge_h)}mm)"},
            "P7": {"dia": _p7_dia, "spacing": _p7_spc, "count": 3 * n_legs_pyl, "spec": f"3 LYR @ {_p7_spc} c/c", "shape": "mesh_grid", "cut_len": round(2.0 * (T_pier + w_leg_pyl) * 2.5), "desc": "Top Pylon-to-Cross-Beam Anti-Bursting Grid (3 Layers)"},
        }
    else:
        n_v_face = max(8, _p1_cnt_live // 2) if _p1_cnt_live >= 8 else (max(10, int(L_pier_straight // max(80.0, _p1_sp_live)) + 1) if _p1_sp_live >= 60 else max(40, int(L_pier_straight // 120)))
        p3_eff_sp = 0.5 * (_p3_end + _p3_mid) if _p3_mid > _p3_end else float(_p3_end)
        if pier_wall_cutwater == "pointed":
            _l_sl_p = math.hypot(R_cw, nose_pp)
            _y_sh_p = max(100.0, 0.5 * L_pier_straight - cov_pier * (_l_sl_p - nose_pp) / max(1.0, R_cw))
            _y_ap_p = 0.5 * L_pier_straight + nose_pp - cov_pier * _l_sl_p / max(1.0, R_cw)
            _p3_cut = round(4.0 * _y_sh_p + 4.0 * math.hypot(max(80.0, R_cw - cov_pier), max(80.0, _y_ap_p - _y_sh_p)) + 800.0)
            _p3_shape = "pointed_hoop"
            _p3_tag = "60 DEG PROW"
            _p3_desc = "Outer 3-Zone 60° Pointed Cutwater Closed Horizontal Ties"
            _p2_desc = "60° Pointed Cutwater Nose Vertical Bars (V-Faces + Apex)"
            _p2_cnt = max(10, int(round(float(_ly_count(_ly_p2) or live_shaft.get("sec_count") or 10))))
            _p2_spec = f"{max(5, _p2_cnt // 2)} NOS./PROW"
        elif pier_wall_cutwater == "square":
            _p3_cut = round(2.0 * (W_pier_stem - 2.0 * cov_pier) + 2.0 * (T_pier - 2.0 * cov_pier) + 800.0)
            _p3_shape = "stirrup_2l"
            _p3_tag = "RECT. HOOP"
            _p3_desc = "Outer 3-Zone Closed Rectangular Horizontal Ties"
            _p2_desc = "End-Face / Corner Vertical Bars (L-Hooked)"
            _p2_cnt = max(8, int(round(float(_ly_count(_ly_p2) or live_shaft.get("sec_count") or 12))))
            _p2_spec = f"{max(4, _p2_cnt // 2)} NOS./END"
        else:
            _p3_cut = round(2.0 * L_pier_straight + 2.0 * math.pi * max(80.0, R_cw - cov_pier) + 800.0)
            _p3_shape = "stadium_hoop"
            _p3_tag = "STADIUM"
            _p3_desc = "Outer 3-Zone Full-Stadium Closed Horizontal Cutwater Ties"
            _p2_desc = "Semicircular Cutwater Nose Vertical Bars (L-Hooked)"
            _p2_cnt = max(10, int(round(float(_ly_count(_ly_p2) or live_shaft.get("sec_count") or 20))))
            _p2_spec = f"{max(5, _p2_cnt // 2)} NOS./CUTWATER"
        p1_sp_tag = f" (@ {int(_p1_sp_live)})" if _p1_sp_live >= 60 else ""
        pier_bars = {
            "P1": {"dia": _p1_dia, "count": 2 * n_v_face, "spec": f"2 x {n_v_face} NOS.{p1_sp_tag}", "shape": "l_up", "cut_len": round(H_pier + D_pcap + H_piercap), "desc": f"{'Hammerhead' if pier_type == 'hammer' else 'Wall Pier'} Outer Main Vertical Bars (Both Faces, L-Hooked)"},
            "P2": {"dia": _p2_dia, "count": _p2_cnt, "spec": _p2_spec, "shape": "l_up", "cut_len": round(H_pier + D_pcap + H_piercap), "desc": _p2_desc},
            "P3": {"dia": _p3_dia, "spacing": _p3_end, "spacing_mid": _p3_mid, "count": int(H_pier // max(50.0, p3_eff_sp)) + 1, "spec": _fmt_pitch_spec(_p3_end, _p3_mid, _p3_tag), "shape": _p3_shape, "cut_len": _p3_cut, "desc": _p3_desc},
            "P4": {"dia": _p4_dia, "spacing": _p4_spc, "count": max(12, int((L_pier_straight / max(60.0, float(_p4_spc))) * (H_pier / max(120.0, 2.0 * float(_p4_spc))))), "spec": f"{_p4_spc} STAGGERED", "shape": "hairpin_180", "cut_len": round(T_pier + 160), "desc": "Inner Diamond Ties / Alternate Staggered Cross-Links (Lvls G & H)"},
            "P6": {"dia": _p6_dia, "spacing": _p6_spc, "count": int(_hinge_h // max(50.0, float(_p6_spc))) + 1, "spec": f"{_p6_spc} c/c (BASE {int(_hinge_h)}mm)", "shape": _p3_shape, "cut_len": _p3_cut, "desc": f"Base Plastic-Hinge Extra Confining Hoops (IRC:112, H={int(_hinge_h)}mm)"},
            "P7": {"dia": _p7_dia, "spacing": _p7_spc, "count": 3 * (int(W_pier_stem // max(100, _p7_spc * 4)) + 1), "spec": f"3 LYR @ {_p7_spc} c/c", "shape": "mesh_grid", "cut_len": round(W_pier_stem - 2.0 * cov_pier + T_pier), "desc": "Top Pier-to-Cap Anti-Bursting Grid (3 Layers under Pier Cap)"},
        }

    # Flared / Stepped Pier Cap & Pedestal Schedule — Unified PC1..PC9 (incl. PC2 Over-Pier Hogging!) accepting PC1..PC9 & C1..C10!
    _ly_pc1 = _find_live_layer(live_cap["layers"], marks=("PC1", "C1"), roles=("main",))
    _ly_pc1a = _find_live_layer(live_cap["layers"], marks=("PC1A", "C1A"), roles=("main_high",))
    _ly_pc1b = _find_live_layer(live_cap["layers"], marks=("PC1B", "C1B"), roles=("main_low",))
    _ly_pc2 = _find_live_layer(live_cap["layers"], marks=("PC2",), roles=("top_bar",))
    _ly_pc3 = _find_live_layer(live_cap["layers"], marks=("PC3", "C2"), roles=("curtailed",))
    _ly_pc4 = _find_live_layer(live_cap["layers"], marks=("PC4", "C4"), roles=("tie",))
    _ly_pc4a = _find_live_layer(live_cap["layers"], marks=("PC4A", "C4A"), roles=("tie_high",))
    _ly_pc4b = _find_live_layer(live_cap["layers"], marks=("PC4B", "C4B"), roles=("tie_low",))
    _ly_pc5 = _find_live_layer(live_cap["layers"], marks=("PC5", "C3"), roles=("skin",))
    _ly_pc6 = _find_live_layer(live_cap["layers"], marks=("PC6", "C8"), roles=("haunch",))
    _ly_pc7 = _find_live_layer(live_cap["layers"], marks=("PC7", "C5", "C6", "C7"), roles=("ped_cage",))
    _ly_pc8 = _find_live_layer(live_cap["layers"], marks=("PC8", "C9"), roles=("step_hanger",))
    _ly_pc9 = _find_live_layer(live_cap["layers"], marks=("PC9", "C10"), roles=("step_u_bar",))

    _pc1_dia = int(round(float((_ly_pc1.get("dia") if _ly_pc1 and _ly_pc1.get("dia") else 0) or live_cap.get("main_dia") or 25)))
    _pc1_cnt = int(round(float(_ly_count(_ly_pc1) or live_cap.get("main_count") or 16)))
    _pc1a_dia = int(round(float((_ly_pc1a.get("dia") if _ly_pc1a and _ly_pc1a.get("dia") else 0) or _pc1_dia)))
    _pc1a_cnt = int(round(float(_ly_count(_ly_pc1a) or (max(6, _pc1_cnt // 2) if live_cap.get("main_count") else 10))))
    _pc1b_dia = int(round(float((_ly_pc1b.get("dia") if _ly_pc1b and _ly_pc1b.get("dia") else 0) or _pc1_dia)))
    _pc1b_cnt = int(round(float(_ly_count(_ly_pc1b) or (max(6, _pc1_cnt // 2) if live_cap.get("main_count") else 10))))
    _pc2_dia = int(round(float((_ly_pc2.get("dia") if _ly_pc2 and _ly_pc2.get("dia") else 0) or min(25, _pc1_dia))))
    _pc2_cnt = int(round(float(_ly_count(_ly_pc2) or 10)))
    _pc3_dia = int(round(float((_ly_pc3.get("dia") if _ly_pc3 and _ly_pc3.get("dia") else 0) or live_cap.get("sec_dia") or 20)))
    _pc3_cnt = int(round(float(_ly_count(_ly_pc3) or live_cap.get("sec_count") or 12)))
    _pc5_dia = int(round(float((_ly_pc5.get("dia") if _ly_pc5 and _ly_pc5.get("dia") else 0) or 16)))
    _pc5_cnt = max(4, int(round(float(_ly_count(_ly_pc5) or (6 if is_stepped_cap else 5)))))
    _pc4_dia = int(round(float((_ly_pc4.get("dia") if _ly_pc4 and _ly_pc4.get("dia") else 0) or live_cap.get("stirrup_dia") or 12)))
    _pc4_end = int(round(float(_ly_spacing(_ly_pc4) or live_cap.get("stirrup_spc_end") or 125)))
    _pc4_mid = int(round(float((_ly_pc4.get("midPitchMm") if _ly_pc4 and _ly_pc4.get("midPitchMm") else 0) or live_cap.get("stirrup_spc_mid") or _pc4_end)))
    _c4_legs = max(2, min(6, int(round(float((_ly_pc4.get("legs") if _ly_pc4 and _ly_pc4.get("legs") else 0) or (_ly_pc4a.get("legs") if _ly_pc4a and _ly_pc4a.get("legs") else 0) or live_cap.get("stirrup_legs") or 6)))))
    _c4_shape = "trap_6leg" if _c4_legs >= 6 else ("trap_4leg" if _c4_legs >= 4 else "trap_2leg")
    _pc4a_dia = int(round(float((_ly_pc4a.get("dia") if _ly_pc4a and _ly_pc4a.get("dia") else 0) or _pc4_dia)))
    _pc4a_sp = int(round(float(_ly_spacing(_ly_pc4a) or _pc4_end)))
    _pc4b_dia = int(round(float((_ly_pc4b.get("dia") if _ly_pc4b and _ly_pc4b.get("dia") else 0) or _pc4_dia)))
    _pc4b_sp = int(round(float(_ly_spacing(_ly_pc4b) or _pc4_end)))
    _pc8_dia = int(round(float((_ly_pc8.get("dia") if _ly_pc8 and _ly_pc8.get("dia") else 0) or _pc4_dia)))
    _pc8_sp = int(round(float(_ly_spacing(_ly_pc8) or 100)))
    _pc9_dia = int(round(float((_ly_pc9.get("dia") if _ly_pc9 and _ly_pc9.get("dia") else 0) or 16)))
    _pc9_sp = int(round(float(_ly_spacing(_ly_pc9) or 150)))
    _ped_dia = int(round(float((_ly_pc7.get("dia") if _ly_pc7 and _ly_pc7.get("dia") else 0) or 12)))
    _ped_sp = int(round(float(_ly_spacing(_ly_pc7) or 75)))
    _mesh_dia = int(round(float((_ly_pc6.get("dia") if _ly_pc6 and _ly_pc6.get("dia") else 0) or 8)))
    _mesh_sp = int(round(float(_ly_spacing(_ly_pc6) or 75)))

    ped_h_avg = 0.5 * (ped_h_left_mm + ped_h_right_mm)
    _pc2_cut = round(W_pier_tot * 0.72 + 2.0 * max(400.0, H_piercap * 0.60))
    _pc7_cnt = n_girders * (max(4, int(ped_L_LL // max(50, _ped_sp))) + max(4, int(ped_W_TT // max(50, _ped_sp))))
    if is_stepped_cap:
        H_piercap_hi = H_piercap + cap_step_mm
        cap_bars: dict[str, dict[str, Any]] = {
            "PC1A": {"dia": _pc1a_dia, "count": _pc1a_cnt, "spec": f"{_pc1a_cnt} NOS. (HIGH L1)", "shape": "u_down", "cut_len": round(W_pier_tot + 2 * H_piercap_hi), "desc": f"Stepped Cap Raised-Bench Top L1 Main Bars ({step_side.upper()} +{int(cap_step_mm)}mm)"},
            "PC1B": {"dia": _pc1b_dia, "count": _pc1b_cnt, "spec": f"{_pc1b_cnt} NOS. (LOW + Ld)", "shape": "u_down", "cut_len": round(W_pier_tot + 2 * H_piercap), "desc": "Stepped Cap Lower-Bench Top L1 Bars (Ext. Ld Past Step Riser)"},
            "PC2": {"dia": _pc2_dia, "count": _pc2_cnt, "spec": f"{_pc2_cnt} NOS. (TOP L2)", "shape": "u_down", "cut_len": _pc2_cut, "desc": "Pier Cap Top Layer-2 Over-Pier Hogging Bars (Curtailed 0.72L)"},
            "PC3": {"dia": _pc3_dia, "count": _pc3_cnt, "spec": f"{_pc3_cnt} NOS. (BOT)", "shape": "u_up", "cut_len": round(W_pier_tot + 2 * H_piercap), "desc": "Stepped Pier Cap Bottom Soffit Longitudinal Main Bars"},
            "PC4A": {"dia": _pc4a_dia, "spacing": _pc4a_sp, "legs": _c4_legs, "count": int(W_pier_tot // max(50, _pc4a_sp)) + 1, "spec": f"{_pc4a_sp} c/c ({_c4_legs}L HIGH)", "shape": _c4_shape, "cut_len": round(W_piercap_LL + _c4_legs * H_piercap_hi), "desc": f"Stepped Cap Raised-Bench Vertical Stirrups (H={int(H_piercap_hi)}mm)"},
            "PC4B": {"dia": _pc4b_dia, "spacing": _pc4b_sp, "legs": _c4_legs, "count": int(W_pier_tot // max(50, _pc4b_sp)) + 1, "spec": f"{_pc4b_sp} c/c ({_c4_legs}L LOW)", "shape": _c4_shape, "cut_len": round(W_piercap_LL + _c4_legs * H_piercap), "desc": f"Stepped Cap Lower-Bench Vertical Stirrups (H={int(H_piercap)}mm)"},
            "PC5": {"dia": _pc5_dia, "count": _pc5_cnt, "spec": f"{_pc5_cnt} NOS./FACE", "shape": "straight", "cut_len": round(W_pier_tot), "desc": "Stepped Pier Cap Side-Face / Bevel Skin Longitudinal Bars"},
            "PC6": {"dia": _mesh_dia, "spacing": _mesh_sp, "count": n_girders * 2, "spec": f"{_mesh_sp} c/c MESH (2L)", "shape": "mesh_grid", "cut_len": 12500, "desc": f"Bearing / Haunch Mesh {_mesh_dia} DIA @ {_mesh_sp} c/c ((A-100)x(B-100))"},
            "PC7": {"dia": _ped_dia, "spacing": _ped_sp, "count": _pc7_cnt, "spec": f"{_ped_sp} c/c (CAGE+TIES)", "shape": "u_down", "cut_len": round(ped_W_TT + 2 * ped_h_avg + 300), "desc": "Dual Pedestal Cages (Inverted-U + Horizontal Closed Ties)"},
            "PC8": {"dia": _pc8_dia, "spacing": _pc8_sp, "count": int(W_pier_tot // max(50, _pc8_sp)) + 1, "spec": f"{_pc8_sp} c/c (STEP RISER)", "shape": "stirrup_2l", "cut_len": round(2 * (0.45 * W_piercap_LL + H_piercap_hi) + 240), "desc": f"Step-Riser Vertical Hanger Stirrups (+{int(cap_step_mm)}mm Step)"},
            "PC9": {"dia": _pc9_dia, "spacing": _pc9_sp, "count": int(W_pier_tot // max(50, _pc9_sp)) + 1, "spec": f"{_pc9_sp} c/c (STEP U-BAR)", "shape": "u_up", "cut_len": round(2 * max(600.0, 0.45 * W_piercap_LL) + cap_step_mm + 200), "desc": "Step-Face Horizontal U-Bars Anchored into Raised Bench"},
        }
    else:
        _pc4_eff_sp = 0.5 * (_pc4_end + _pc4_mid) if _pc4_mid > _pc4_end else float(_pc4_end)
        cap_bars = {
            "PC1": {"dia": _pc1_dia, "count": _pc1_cnt, "spec": f"{_pc1_cnt} NOS. (TOP L1)", "shape": "u_down", "cut_len": round(W_pier_tot + 2 * H_piercap), "desc": "Pier Cap Top Layer-1 Full Longitudinal Main Bars"},
            "PC2": {"dia": _pc2_dia, "count": _pc2_cnt, "spec": f"{_pc2_cnt} NOS. (TOP L2)", "shape": "u_down", "cut_len": _pc2_cut, "desc": "Pier Cap Top Layer-2 Over-Pier Hogging Bars (Curtailed 0.72L)"},
            "PC3": {"dia": _pc3_dia, "count": _pc3_cnt, "spec": f"{_pc3_cnt} NOS. (BOT)", "shape": "u_up", "cut_len": round(W_pier_tot + 2 * H_piercap), "desc": "Pier Cap Bottom Soffit Longitudinal Main Bars"},
            "PC4": {"dia": _pc4_dia, "spacing": _pc4_end, "spacing_mid": _pc4_mid, "legs": _c4_legs, "count": int(W_pier_tot // max(50.0, _pc4_eff_sp)) + 1, "spec": _fmt_pitch_spec(_pc4_end, _pc4_mid, f"{_c4_legs}-LEG"), "shape": _c4_shape, "cut_len": round(2 * W_piercap_LL + _c4_legs * H_piercap), "desc": f"Pier Cap {_c4_legs}-Legged Vertical Trapezoidal Closed Stirrups"},
            "PC5": {"dia": _pc5_dia, "count": _pc5_cnt, "spec": f"{_pc5_cnt} NOS./FACE", "shape": "straight", "cut_len": round(W_pier_tot), "desc": "Pier Cap Side-Face / Bevel Skin Longitudinal Bars"},
            "PC6": {"dia": _mesh_dia, "spacing": _mesh_sp, "count": n_girders * 2, "spec": f"{_mesh_sp} c/c MESH (2L)", "shape": "mesh_grid", "cut_len": 12500, "desc": f"Bearing / Haunch Mesh {_mesh_dia} DIA @ {_mesh_sp} c/c ((A-100)x(B-100))"},
            "PC7": {"dia": _ped_dia, "spacing": _ped_sp, "count": _pc7_cnt, "spec": f"{_ped_sp} c/c (CAGE+TIES)", "shape": "u_down", "cut_len": round(ped_W_TT + 2 * ped_H + 300), "desc": "Pedestal Cages (Trans/Long Inverted-U + Closed Ties)"},
        }

    pier_tpl_id = str(live_shaft.get("template_id") or ("PY-01" if pier_type == "pylon" else ("CR-01" if pier_type in ("circ", "multi") else ("HH-01" if pier_type == "hammer" else "PR-01"))))
    cap_tpl_id = str(live_cap.get("template_id") or ("PC-05" if is_stepped_cap else ("PC-03" if _c4_legs >= 6 else "PC-01")))
    fnd_tpl_id = str(live_fnd.get("template_id") or ("PL-01" if found_pier == "pile" else ("WL-01" if found_pier == "well" else "OF-01")))
    dwg_prefix = str(ov.get("dwg_prefix") or P.get("drawing_prefix") or "AIC").strip().rstrip("/")

    return {
        "component_id": "pile_pier",
        "shape_code": f"{pier_tpl_id}+{cap_tpl_id}+{fnd_tpl_id}",
        "dwg_prefix": dwg_prefix,
        "pier_tpl_id": pier_tpl_id,
        "cap_tpl_id": cap_tpl_id,
        "fnd_tpl_id": fnd_tpl_id,
        "cap_stirrup_legs": _c4_legs,
        "nose_pp_mm": float(nose_pp),
        "deck_w": deck_w,
        "n_girders": n_girders,
        "girder_spacing": girder_spacing,
        "D_pile": D_pile,
        "S_pile": S_pile,
        "S_pile_long": S_pile_long,
        "S_pile_trans": S_pile_trans,
        "e_pile": e_pile,
        "pile_overhang_mm": _ovh_min_mm,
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
        "stem_governed_pcap_tt": stem_governed_pcap_tt,
        "D_pcap": D_pcap,
        "D_edge": D_edge,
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
        "footing_collar_mm": footing_collar_mm,
        "well_outer_d": well_outer_d,
        "well_stein": well_stein,
        "well_inner_d": well_inner_d,
        "n_wells": n_wells,
        "well_cc": well_cc,
        "well_len": well_len,
        "pcap_flare": pcap_flare,
        "W_piercap_LL": W_piercap_LL,
        "H_piercap_vert": H_piercap_vert,
        "H_piercap_bevel": H_piercap_bevel,
        "H_piercap": H_piercap,
        "cap_step_mm": cap_step_mm,
        "step_side": step_side,
        "is_stepped_cap": is_stepped_cap,
        "ped_h_left_mm": ped_h_left_mm,
        "ped_h_right_mm": ped_h_right_mm,
        "seat_left_rl_m": seat_left_rl_m,
        "seat_right_rl_m": seat_right_rl_m,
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
    fp_k = str(spec.get("found_pier") or "pile").lower()
    fnd_grp = (
        "OPEN_FOOTING_RAFT" if fp_k in ("open", "raft")
        else ("WELL_CAISSON_AND_CAP" if fp_k == "well" else "PILE_AND_CAP")
    )
    pt_reg = str(spec.get("pier_type") or "wall").lower()
    pier_grp_name = (
        "PYLON_TWIN_TOWER_PIER" if pt_reg == "pylon"
        else ("CIRCULAR_COLUMN_PIER" if pt_reg == "circ"
              else ("MULTI_COLUMN_PIER" if pt_reg == "multi"
                    else ("HAMMERHEAD_PIER" if pt_reg == "hammer" else "WALL_PIER")))
    )
    for grp, bdict in (
        (fnd_grp, spec["pcap_bars"]),
        (pier_grp_name, spec["pier_bars"]),
        ("STEPPED_PIER_CAP" if spec.get("is_stepped_cap") else "FLARED_PIER_CAP", spec["cap_bars"]),
    ):
        for mk, b in bdict.items():
            wt = round(int(b["count"]) * (float(b["cut_len"]) / 1000.0) * _unit_wt_kg_m(b["dia"]), 2)
            tot_kg += wt
            sp_val = int(round(float(b["spacing"]))) if b.get("spacing") else None
            rows.append({
                "group": grp, "mark": mk, "raw_mark": mk,
                "dia_mm": int(b["dia"]), "legs": int(b.get("legs") or 1), "spacing_mm": sp_val, "spec": b["spec"],
                "nos": int(b["count"]), "count_per_girder": int(b["count"]),
                "cut_len_mm": int(b["cut_len"]), "cut_length_mm": int(b["cut_len"]),
                "total_wt_kg": wt, "total_weight_kg": wt,
                "shape_code_is2502": b["shape"], "desc": b["desc"], "structural_function": b["desc"],
            })
    return {
        "component_id": "pile_pier",
        "shape_code": str(spec.get("shape_code") or "PR-01+PF-02"),
        "found_pier": fp_k,
        "total_marks": len(rows),
        "total_steel_kg_per_pier": round(tot_kg, 2),
        "bars": rows,
        "schedule": rows,
    }


def build_pile_pier_3d_rebar_cage(spec: dict[str, Any]) -> dict[str, Any]:
    """Generate 100% 2D-synced 3D Pier Foundation (Pile / Open / Raft / Well) + Pier Shaft + Flared Pier Cap Cage (0 protrusions!)."""
    Lx, Wy, Dc = float(spec["L_pcap_LL"]), float(spec["W_pcap_TT"]), float(spec["D_pcap"])
    Dp = float(spec["D_pile"])
    Sp_x = float(spec.get("S_pile_long") or spec["S_pile"])
    Sp_y = float(spec.get("S_pile_trans") or spec["S_pile"])
    Npx, Npy = int(spec["N_px"]), int(spec["N_py"])
    Tp, Rcw, Ls, Hp = float(spec["T_pier"]), float(spec["R_cw"]), float(spec["L_pier_straight"]), float(spec["H_pier"])
    Wpc, Hpc = float(spec["W_piercap_LL"]), float(spec["H_piercap"])
    cp, cw = float(spec["cov_pcap"]), float(spec["cov_pier"])
    fp_kind_3d = str(spec.get("found_pier") or "pile").lower()
    ftg_prof_3d = str(spec.get("footing_profile") or "sloped").lower()
    edge_ratio_3d = float(spec.get("footing_edge_ratio") or 0.50)
    collar_3d = float(spec.get("footing_collar_mm") or 220.0)
    pt_3d = str(spec.get("pier_type") or "wall").lower()
    cw_3d = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    W_stem_3d = float(spec.get("W_pier_stem") or spec["W_pier_tot"])

    # Full foundation embedment depth (never truncated to 4500mm!)
    L_sub_full = float(spec.get("well_len") or 18000.0) if fp_kind_3d == "well" else (float(spec["L_pile"]) if fp_kind_3d == "pile" else 0.0)
    n_sf_3d = max(2, int(spec.get("n_side_face") or 5))

    # Centered pile coordinates (handles Npx==1, Npy==1 and dual-pitch S_pile_long / S_pile_trans)
    pile_xs = [(-0.5 * (Npx - 1) * Sp_x + ix * Sp_x) if Npx > 1 else 0.0 for ix in range(Npx)]
    pile_ys = [(-0.5 * (Npy - 1) * Sp_y + iy * Sp_y) if Npy > 1 else 0.0 for iy in range(Npy)]

    # Well center Y coordinates (supports twin/multi wells!)
    n_wells_3d = max(1, int(spec.get("n_wells") or 1))
    well_cc_3d = float(spec.get("well_cc") or 0.0)
    well_ys = [(-0.5 * (n_wells_3d - 1) * well_cc_3d + iw * well_cc_3d) if n_wells_3d > 1 else 0.0 for iw in range(n_wells_3d)]

    is_taper_open_3d = (fp_kind_3d in ("open", "raft")) and (ftg_prof_3d != "flat")
    D_edge_3d = Dc * edge_ratio_3d if is_taper_open_3d else Dc
    half_top_x = min(Lx * 0.5 - 150.0, Tp * 0.5 + collar_3d)
    half_top_y = min(Wy * 0.5 - 150.0, W_stem_3d * 0.5 + collar_3d)

    def _cap_top_z(xm: float, ym: float) -> float:
        if not is_taper_open_3d:
            return Dc
        if ftg_prof_3d == "stepped":
            return Dc if (abs(xm) <= half_top_x + 1.0 and abs(ym) <= half_top_y + 1.0) else D_edge_3d
        tx = max(0.0, (abs(xm) - half_top_x) / max(1.0, Lx * 0.5 - half_top_x))
        ty = max(0.0, (abs(ym) - half_top_y) / max(1.0, Wy * 0.5 - half_top_y))
        t = min(1.0, max(tx, ty))
        return Dc - t * (Dc - D_edge_3d)

    groups: dict[str, dict[str, Any]] = {}

    def _add(mk: str, pts: list[tuple[float, float, float]], dia: int, color: str, layer: str = "REBAR_MAIN"):
        if mk not in groups:
            groups[mk] = {"mark": mk, "layer": layer, "dia_mm": dia, "color": color, "polylines_raw_mm": []}
        groups[mk]["polylines_raw_mm"].append([(round(p[0], 1), round(p[1], 1), round(p[2], 1)) for p in pts])

    # 1. Foundation Cap / Footing Mats (Unified Collision-Free Marks F1..F6 — ZERO collision with Pier Cap PC1..PC9!)
    pb_3d = spec.get("pcap_bars") or {}
    x0, x1 = -Lx * 0.5 + cp, Lx * 0.5 - cp
    y0, y1 = -Wy * 0.5 + cp, Wy * 0.5 - cp
    zb = cp + 20.0
    zt_edge = max(zb + 120.0, D_edge_3d - cp - 20.0)
    zt_full = max(zb + 120.0, Dc - cp - 20.0)

    d_f1_3d = int((pb_3d.get("F1") or {}).get("dia") or 20)
    d_f2_3d = int((pb_3d.get("F2") or {}).get("dia") or 16)
    d_f3_3d = int((pb_3d.get("F3") or {}).get("dia") or 16)
    d_f4_3d = int((pb_3d.get("F4") or {}).get("dia") or 16)
    d_f5_3d = int((pb_3d.get("F5") or {}).get("dia") or 16)
    d_f6_3d = int((pb_3d.get("F6") or {}).get("dia") or 12)

    n_b_y = max(6, int(Wy // 450))
    for i in range(n_b_y):
        yy = y0 + i * (y1 - y0) / max(1, n_b_y - 1)
        _add("F1", [(x0, yy, zt_edge - 60.0), (x0, yy, zb), (x1, yy, zb), (x1, yy, zt_edge - 60.0)], d_f1_3d, "#dc2626")
        if is_taper_open_3d and abs(yy) <= half_top_y:
            zt_mid = min(zt_full, _cap_top_z(0.0, yy) - cp - 20.0)
            if ftg_prof_3d == "stepped":
                _add("F3", [(x0, yy, zb + 60.0), (x0, yy, zt_edge), (-half_top_x + cp, yy, zt_edge), (-half_top_x + cp, yy, zt_mid), (half_top_x - cp, yy, zt_mid), (half_top_x - cp, yy, zt_edge), (x1, yy, zt_edge), (x1, yy, zb + 60.0)], d_f3_3d, "#2563eb")
            else:
                _add("F3", [(x0, yy, zb + 60.0), (x0, yy, zt_edge), (-half_top_x, yy, zt_mid), (half_top_x, yy, zt_mid), (x1, yy, zt_edge), (x1, yy, zb + 60.0)], d_f3_3d, "#2563eb")
        else:
            zt_row = min(zt_full, _cap_top_z(0.0, yy) - cp - 20.0)
            _add("F3", [(x0, yy, zb + 60.0), (x0, yy, zt_edge), (0.0, yy, zt_row), (x1, yy, zt_edge), (x1, yy, zb + 60.0)], d_f3_3d, "#2563eb")
    n_b_x = max(5, int(Lx // 450))
    for i in range(n_b_x):
        xx = x0 + i * (x1 - x0) / max(1, n_b_x - 1)
        _add("F2", [(xx, y0, zt_edge - 80.0), (xx, y0, zb + 24.0), (xx, y1, zb + 24.0), (xx, y1, zt_edge - 80.0)], d_f2_3d, "#ea580c")
        if is_taper_open_3d and abs(xx) <= half_top_x:
            zt_mid = min(zt_full - 24.0, _cap_top_z(xx, 0.0) - cp - 40.0)
            if ftg_prof_3d == "stepped":
                _add("F4", [(xx, y0, zb + 80.0), (xx, y0, zt_edge - 20.0), (xx, -half_top_y + cp, zt_edge - 20.0), (xx, -half_top_y + cp, zt_mid), (xx, half_top_y - cp, zt_mid), (xx, half_top_y - cp, zt_edge - 20.0), (xx, y1, zt_edge - 20.0), (xx, y1, zb + 80.0)], d_f4_3d, "#3b82f6")
            else:
                _add("F4", [(xx, y0, zb + 80.0), (xx, y0, zt_edge - 20.0), (xx, -half_top_y, zt_mid), (xx, half_top_y, zt_mid), (xx, y1, zt_edge - 20.0), (xx, y1, zb + 80.0)], d_f4_3d, "#3b82f6")
        else:
            zt_col = min(zt_full - 24.0, _cap_top_z(xx, 0.0) - cp - 40.0)
            _add("F4", [(xx, y0, zb + 80.0), (xx, y0, zt_edge - 20.0), (xx, 0.0, zt_col), (xx, y1, zt_edge - 20.0), (xx, y1, zb + 80.0)], d_f4_3d, "#3b82f6")
    # Synced F5 Side-Face Perimeter Binders (exact count = n_side_face matching BBS & 2D!)
    for k in range(n_sf_3d):
        zp = zb + 80.0 + k * max(40.0, (zt_edge - zb - 160.0)) / max(1, n_sf_3d - 1)
        _add("F5", [(x0, y0, zp), (x1, y0, zp), (x1, y1, zp), (x0, y1, zp), (x0, y0, zp)], d_f5_3d, "#0284c7", "REBAR_STIRRUP")
    # F6 Vertical Mat Chairs / Shear Links connecting Bottom & Top Mats cleanly inside concrete!
    for cx_f in (-0.32 * Lx, 0.32 * Lx):
        xc_cl = max(x0 + 80.0, min(x1 - 80.0, cx_f))
        for cy_f in (-0.30 * Wy, 0.0, 0.30 * Wy):
            yc_cl = max(y0 + 80.0, min(y1 - 80.0, cy_f))
            zt_ch = min(zt_edge - 25.0, _cap_top_z(xc_cl, yc_cl) - cp - 35.0)
            if zt_ch > zb + 100.0:
                _add("F6", [(xc_cl - 60.0, yc_cl, zb + 30.0), (xc_cl, yc_cl, zb + 30.0), (xc_cl, yc_cl, zt_ch), (xc_cl + 60.0, yc_cl, zt_ch)], d_f6_3d, "#0d9488", "REBAR_STIRRUP")

    # 2. Foundation Below Cap (Synced 1:1 with found_pier: pile | well | open | raft — FULL depth!)
    if fp_kind_3d == "pile":
        r_cage = Dp * 0.5 - float(spec["cov_pile"]) - 15.0
        n_pv = max(12, int(spec.get("n_pile_vert") or 20))
        d_pv = int(spec.get("d_pile_vert") or 20)
        d_pp2a_3d = int((pb_3d.get("PP2a") or {}).get("dia") or 12)
        d_pp2b_3d = int((pb_3d.get("PP2b") or {}).get("dia") or 10)
        z_p_top = min(Dc - cp - 30.0, max(Dc * 0.60, min(1050.0, Dc - cp - 30.0)))
        for px in pile_xs:
            for py in pile_ys:
                hook_in_len = max(240.0, 12.0 * float(d_pv))  # K-250: >= 12d full anchorage bent radially INWARD!
                for bi in range(n_pv):
                    ang = bi * (2.0 * math.pi / float(n_pv))
                    bx, by = px + r_cage * math.cos(ang), py + r_cage * math.sin(ang)
                    # K-250: Bend starter hook radially INWARD inside pile core/cap (NEVER protruding or clipped!)
                    hx = max(x0, min(x1, px + (r_cage - hook_in_len) * math.cos(ang)))
                    hy = max(y0, min(y1, py + (r_cage - hook_in_len) * math.sin(ang)))
                    _add("PP1", [(bx, by, -L_sub_full + 75.0), (bx, by, z_p_top), (hx, hy, z_p_top)], d_pv, "#b91c1c")
                end_z = min(3000.0, L_sub_full * 0.35)
                z_end_rings = [(-250.0 - k * (end_z - 350.0) / 3.0) for k in range(4)] + [(-L_sub_full + 250.0 + k * (end_z - 350.0) / 2.0) for k in range(3)]
                for zp in z_end_rings:
                    ring = [(px + r_cage * math.cos(k * math.pi / 8.0), py + r_cage * math.sin(k * math.pi / 8.0), zp) for k in range(17)]
                    _add("PP2a", ring, d_pp2a_3d, "#059669", "REBAR_STIRRUP")
                mid_span = max(0.0, L_sub_full - 2.0 * end_z)
                n_mid_vis = max(4, min(12, int(mid_span // 1500) + 2))
                for k in range(n_mid_vis):
                    zp = -end_z - (k + 0.5) * mid_span / float(n_mid_vis) if mid_span > 50.0 else (-0.5 * L_sub_full)
                    ring = [(px + r_cage * math.cos(s * math.pi / 8.0), py + r_cage * math.sin(s * math.pi / 8.0), zp) for s in range(17)]
                    _add("PP2b", ring, d_pp2b_3d, "#10b981", "REBAR_STIRRUP")
    elif fp_kind_3d == "well":
        # Double-Face Outer + Inner Well Steining Verticals (WL1), Hoops (WL2), & 37° Curb Diagonals (WL3)
        r_wo = 0.5 * float(spec.get("well_outer_d") or 6500.0)
        r_wi = 0.5 * float(spec.get("well_inner_d") or 4600.0)
        cov_w = float(spec["cov_pile"]) + 20.0
        r_out_bar = max(r_wi + 100.0, r_wo - cov_w)
        r_in_bar = min(r_out_bar - 80.0, r_wi + cov_w)
        curb_h = min(L_sub_full * 0.25, max(1800.0, (r_wo - r_wi) * 1.35))
        for wy_c in well_ys:
            for bi in range(20):
                ang = bi * (2.0 * math.pi / 20.0)
                ca, sa = math.cos(ang), math.sin(ang)
                _add("WL1", [(r_out_bar * ca, wy_c + r_out_bar * sa, -L_sub_full + 100.0), (r_out_bar * ca, wy_c + r_out_bar * sa, Dc - cp - 30.0)], 20, "#b91c1c")
                _add("WL1", [(r_in_bar * ca, wy_c + r_in_bar * sa, -L_sub_full + curb_h), (r_in_bar * ca, wy_c + r_in_bar * sa, Dc - cp - 30.0)], 20, "#b91c1c")
                _add("WL3", [(r_out_bar * ca, wy_c + r_out_bar * sa, -L_sub_full + 120.0), (r_in_bar * ca, wy_c + r_in_bar * sa, -L_sub_full + curb_h)], 16, "#ea580c")
            n_h_vis = max(6, min(14, int(L_sub_full // 1800) + 2))
            for ih in range(n_h_vis):
                zp = -400.0 - ih * (L_sub_full - curb_h - 500.0) / max(1, n_h_vis - 1)
                ring_o = [(r_out_bar * math.cos(k * math.pi / 12.0), wy_c + r_out_bar * math.sin(k * math.pi / 12.0), zp) for k in range(25)]
                ring_i = [(r_in_bar * math.cos(k * math.pi / 12.0), wy_c + r_in_bar * math.sin(k * math.pi / 12.0), zp) for k in range(25)]
                _add("WL2", ring_o, 12, "#059669", "REBAR_STIRRUP")
                _add("WL2", ring_i, 12, "#059669", "REBAR_STIRRUP")
    else:
        # Open / Raft footing — Pier Starter Dowels (F7) synced 1:1 with active pier_type (circ / multi / pylon / wall / hammer!)
        if pt_3d == "circ":
            r_st_c = max(80.0, Rcw - cw)
            for bi in range(12):
                ang = bi * (2.0 * math.pi / 12.0)
                bx, by = r_st_c * math.cos(ang), r_st_c * math.sin(ang)
                hx = max(x0, min(x1, (r_st_c + 260.0) * math.cos(ang)))
                hy = max(y0, min(y1, (r_st_c + 260.0) * math.sin(ang)))
                _add("F7", [(hx, hy, zb + 50.0), (bx, by, zb + 50.0), (bx, by, Dc + 900.0)], 20, "#b91c1c")
        elif pt_3d in ("multi", "pylon"):
            nc_st = 2 if pt_3d == "pylon" else max(2, min(5, int(spec.get("pier_n_cols") or 2)))
            span_st = max(2.0 * Tp, float(spec["W_pier_tot"]) - 2.0 * Tp)
            r_st_c = max(80.0, Rcw - cw)
            for ic in range(nc_st):
                yc_st = -0.5 * span_st + ic * (span_st / max(1, nc_st - 1))
                for bi in range(10):
                    ang = bi * (2.0 * math.pi / 10.0)
                    bx, by = r_st_c * math.cos(ang), yc_st + r_st_c * math.sin(ang)
                    hx = max(x0, min(x1, (r_st_c + 240.0) * math.cos(ang)))
                    hy = max(y0, min(y1, yc_st + (r_st_c + 240.0) * math.sin(ang)))
                    _add("F7", [(hx, hy, zb + 50.0), (bx, by, zb + 50.0), (bx, by, Dc + 900.0)], 20, "#b91c1c")
        else:
            xp_st = max(100.0, Tp * 0.5 - cw)
            n_st_d = max(6, int(Ls // 450))
            for i in range(n_st_d):
                yy = -Ls * 0.5 + i * Ls / max(1, n_st_d - 1)
                for sgn in (-1.0, 1.0):
                    hx_st = max(x0, min(x1, sgn * (xp_st + 300.0)))
                    _add("F7", [(hx_st, yy, zb + 50.0), (sgn * xp_st, yy, zb + 50.0), (sgn * xp_st, yy, Dc + 900.0)], 20, "#b91c1c")

    # 3. 3D-Synced Pier Shaft Cage (wall | hammer | multi | circ | pylon) — Unified P1/P2/P3/P4/P6/P7 + Stepped Cap!
    cap_step_3d = float(spec.get("cap_step_mm") or 0.0)
    is_stepped_3d = bool(cap_step_3d > 10.0)
    step_side_3d = str(spec.get("step_side") or "left").strip().lower()

    def _Hpc_local(xv: float) -> float:
        if not is_stepped_3d:
            return Hpc
        if step_side_3d == "left":
            return (Hpc + cap_step_3d) if xv <= 1.0 else Hpc
        return (Hpc + cap_step_3d) if xv >= -1.0 else Hpc

    xp_in = Tp * 0.5 - cw
    r_in = Rcw - cw
    z_top_pier = Dc + Hp
    pb_sh = spec.get("pier_bars") or {}
    cb_3d = spec.get("cap_bars") or {}
    d_p1 = int((pb_sh.get("P1") or {}).get("dia") or 20)
    d_p2 = int((pb_sh.get("P2") or {}).get("dia") or 16)
    d_p3 = int((pb_sh.get("P3") or {}).get("dia") or 16)
    d_p6 = int((pb_sh.get("P6") or {}).get("dia") or 12)
    d_p7 = int((pb_sh.get("P7") or {}).get("dia") or 12)
    d_pc1 = int((cb_3d.get("PC1A") or cb_3d.get("PC1") or {}).get("dia") or 25)
    d_pc1b = int((cb_3d.get("PC1B") or cb_3d.get("PC1") or {}).get("dia") or 25)
    d_pc2 = int((cb_3d.get("PC2") or {}).get("dia") or 25)
    d_pc3 = int((cb_3d.get("PC3") or {}).get("dia") or 20)
    d_pc4 = int((cb_3d.get("PC4A") or cb_3d.get("PC4") or {}).get("dia") or 12)
    d_pc4b = int((cb_3d.get("PC4B") or cb_3d.get("PC4") or {}).get("dia") or 12)
    d_pc8 = int((cb_3d.get("PC8") or {}).get("dia") or 12)
    d_pc9 = int((cb_3d.get("PC9") or {}).get("dia") or 16)
    prow_3d = float(spec.get("nose_pp_mm") or round(Rcw * 1.45)) if cw_3d == "pointed" else Rcw
    col_ys_3d: list[float] = []
    pyl_half_y = 0.0
    if pt_3d == "circ":
        col_ys_3d = [0.0]
        n_c_vis = max(12, min(28, int((pb_sh.get("P1") or {}).get("count") or 16)))
        for bi in range(n_c_vis):
            ang = bi * (2.0 * math.pi / float(n_c_vis))
            bx, by = r_in * math.cos(ang), r_in * math.sin(ang)
            _add("P1", [(bx, by, zb + 60.0), (bx, by, z_top_pier + _Hpc_local(bx) - cw)], d_p1, "#dc2626")
        for bi in range(8):
            ang = bi * (2.0 * math.pi / 8.0)
            bx, by = (r_in * 0.65) * math.cos(ang), (r_in * 0.65) * math.sin(ang)
            _add("P2", [(bx, by, Dc + 50.0), (bx, by, z_top_pier + _Hpc_local(bx) - cw)], d_p2, "#ea580c")
        for k in range(max(8, int(Hp // 380))):
            zz = Dc + 150.0 + k * (Hp - 300.0) / max(1, max(8, int(Hp // 380)) - 1)
            ring = [(r_in * math.cos(s * math.pi / 8.0), r_in * math.sin(s * math.pi / 8.0), zz) for s in range(17)]
            _add("P3", ring, d_p3, "#0284c7", "REBAR_STIRRUP")
        for kh in range(3):
            zz = Dc + 180.0 + kh * 280.0
            ring = [(r_in * math.cos(s * math.pi / 8.0), r_in * math.sin(s * math.pi / 8.0), zz) for s in range(17)]
            _add("P6", ring, d_p6, "#0891b2", "REBAR_STIRRUP")
    elif pt_3d == "multi":
        nc_3d = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        span_c_3d = max(2.0 * Tp, float(spec["W_pier_tot"]) - 2.0 * Tp)
        col_ys_3d = [-0.5 * span_c_3d + ic * (span_c_3d / max(1, nc_3d - 1)) for ic in range(nc_3d)]
        n_mc_vis = max(10, min(20, int((pb_sh.get("P1") or {}).get("count") or 24) // nc_3d))
        for yc_3d in col_ys_3d:
            for bi in range(n_mc_vis):
                ang = bi * (2.0 * math.pi / float(n_mc_vis))
                bx, by = r_in * math.cos(ang), yc_3d + r_in * math.sin(ang)
                _add("P1", [(bx, by, zb + 60.0), (bx, by, z_top_pier + _Hpc_local(bx) - cw)], d_p1, "#dc2626")
            for k in range(max(8, int(Hp // 380))):
                zz = Dc + 150.0 + k * (Hp - 300.0) / max(1, max(8, int(Hp // 380)) - 1)
                ring = [(r_in * math.cos(s * math.pi / 8.0), yc_3d + r_in * math.sin(s * math.pi / 8.0), zz) for s in range(17)]
                _add("P3", ring, d_p3, "#0284c7", "REBAR_STIRRUP")
            for kh in range(3):
                zz = Dc + 180.0 + kh * 280.0
                ring = [(r_in * math.cos(s * math.pi / 8.0), yc_3d + r_in * math.sin(s * math.pi / 8.0), zz) for s in range(17)]
                _add("P6", ring, d_p6, "#0891b2", "REBAR_STIRRUP")
    elif pt_3d == "pylon":
        w_leg_3d = max(900.0, min(Tp * 1.15, float(spec["W_pier_tot"]) * 0.22))
        pyl_half_y = 0.5 * w_leg_3d
        span_pyl_3d = max(w_leg_3d * 1.6, float(spec["W_pier_tot"]) - w_leg_3d)
        col_ys_3d = [-0.5 * span_pyl_3d, 0.5 * span_pyl_3d]
        hy_leg_in = max(80.0, pyl_half_y - cw)
        for yc_3d in col_ys_3d:
            for sx_p in (-xp_in, 0.0, xp_in):
                for sy_p in (-hy_leg_in, hy_leg_in):
                    _add("P1", [(sx_p, yc_3d + sy_p, zb + 60.0), (sx_p, yc_3d + sy_p, z_top_pier + _Hpc_local(sx_p) - cw)], d_p1, "#dc2626")
            for sy_p in (-0.5 * hy_leg_in, 0.5 * hy_leg_in):
                _add("P2", [(0.0, yc_3d + sy_p, Dc + 50.0), (0.0, yc_3d + sy_p, z_top_pier + _Hpc_local(0.0) - cw)], d_p2, "#ea580c")
            for k in range(max(8, int(Hp // 380))):
                zz = Dc + 150.0 + k * (Hp - 300.0) / max(1, max(8, int(Hp // 380)) - 1)
                hoop = [(-xp_in, yc_3d - hy_leg_in, zz), (xp_in, yc_3d - hy_leg_in, zz), (xp_in, yc_3d + hy_leg_in, zz), (-xp_in, yc_3d + hy_leg_in, zz), (-xp_in, yc_3d - hy_leg_in, zz)]
                _add("P3", hoop, d_p3, "#0284c7", "REBAR_STIRRUP")
            for kh in range(3):
                zz = Dc + 180.0 + kh * 280.0
                hoop = [(-xp_in, yc_3d - hy_leg_in, zz), (xp_in, yc_3d - hy_leg_in, zz), (xp_in, yc_3d + hy_leg_in, zz), (-xp_in, yc_3d + hy_leg_in, zz), (-xp_in, yc_3d - hy_leg_in, zz)]
                _add("P6", hoop, d_p6, "#0891b2", "REBAR_STIRRUP")
            for kg in range(3):
                zg = z_top_pier - 120.0 - kg * 110.0
                _add("P7", [(-xp_in, yc_3d - hy_leg_in, zg), (xp_in, yc_3d - hy_leg_in, zg), (xp_in, yc_3d + hy_leg_in, zg), (-xp_in, yc_3d + hy_leg_in, zg), (-xp_in, yc_3d - hy_leg_in, zg)], d_p7, "#16a34a", "REBAR_MESH")
    else:
        # Wall Pier or Hammerhead Elongated Cutwater Stem (semicircular | 60 deg pointed prow | square!)
        n_st_b = max(6 if pt_3d == "hammer" else 10, int(Ls // 350))
        l_sl_3d = math.hypot(Rcw, prow_3d)
        y_sh_pt = max(80.0, Ls * 0.5 - cw * (l_sl_3d - prow_3d) / max(1.0, Rcw))
        y_ap_pt = max(y_sh_pt + 80.0, Ls * 0.5 + prow_3d - cw * l_sl_3d / max(1.0, Rcw))
        y_span_w1 = y_sh_pt if cw_3d == "pointed" else (Ls * 0.5)
        for i in range(n_st_b):
            yy = -y_span_w1 + i * (2.0 * y_span_w1) / max(1, n_st_b - 1)
            for sgn in (-1.0, 1.0):
                _add("P1", [(sgn * (xp_in + 280.0), yy, zb + 60.0), (sgn * xp_in, yy, zb + 60.0), (sgn * xp_in, yy, z_top_pier + _Hpc_local(sgn * xp_in) - cw)], d_p1, "#dc2626")
        if cw_3d == "pointed":
            # True 60° pointed triangular prow vertical main bars (P2) along BOTH V-faces + apex bar!
            for end_s in (-1.0, 1.0):
                for f_v in (0.33, 0.67):
                    bx_v = xp_in * (1.0 - f_v)
                    by_v = end_s * (y_sh_pt + f_v * (y_ap_pt - y_sh_pt))
                    _add("P2", [(bx_v, by_v, zb + 60.0), (bx_v, by_v, z_top_pier + _Hpc_local(bx_v) - cw)], d_p2, "#ea580c")
                    _add("P2", [(-bx_v, by_v, zb + 60.0), (-bx_v, by_v, z_top_pier + _Hpc_local(-bx_v) - cw)], d_p2, "#ea580c")
                _add("P2", [(0.0, end_s * y_ap_pt, zb + 60.0), (0.0, end_s * y_ap_pt, z_top_pier + _Hpc_local(0.0) - cw)], d_p2, "#ea580c")
        elif cw_3d != "square":
            for end_s in (-1.0, 1.0):
                yc_end = end_s * Ls * 0.5
                for k in range(1, 7):
                    ang = -math.pi * 0.5 + k * math.pi / 7.0
                    bx = r_in * math.sin(ang)
                    by = yc_end + end_s * r_in * math.cos(ang)
                    _add("P2", [(bx, by, zb + 60.0), (bx, by, z_top_pier + _Hpc_local(bx) - cw)], d_p2, "#ea580c")

        def _make_wall_hoop(zz_v: float) -> list[tuple[float, float, float]]:
            if cw_3d == "square":
                hy_sq = 0.5 * W_stem_3d - cw
                return [(-xp_in, -hy_sq, zz_v), (xp_in, -hy_sq, zz_v), (xp_in, hy_sq, zz_v), (-xp_in, hy_sq, zz_v), (-xp_in, -hy_sq, zz_v)]
            if cw_3d == "pointed":
                return [
                    (-xp_in, -y_sh_pt, zz_v), (0.0, -y_ap_pt, zz_v), (xp_in, -y_sh_pt, zz_v),
                    (xp_in, y_sh_pt, zz_v), (0.0, y_ap_pt, zz_v), (-xp_in, y_sh_pt, zz_v), (-xp_in, -y_sh_pt, zz_v),
                ]
            hp_pts = []
            for s in range(9):
                a = -math.pi * 0.5 + s * math.pi / 8.0
                hp_pts.append((r_in * math.sin(a), Ls * 0.5 + r_in * math.cos(a), zz_v))
            for s in range(9):
                a = math.pi * 0.5 + s * math.pi / 8.0
                hp_pts.append((r_in * math.sin(a), -Ls * 0.5 + r_in * math.cos(a), zz_v))
            hp_pts.append(hp_pts[0])
            return hp_pts

        for k in range(max(8, int(Hp // 380))):
            zz = Dc + 150.0 + k * (Hp - 300.0) / max(1, max(8, int(Hp // 380)) - 1)
            _add("P3", _make_wall_hoop(zz), d_p3, "#0284c7", "REBAR_STIRRUP")
        for kh in range(3):
            zz = Dc + 180.0 + kh * 280.0
            _add("P6", _make_wall_hoop(zz), d_p6, "#0891b2", "REBAR_STIRRUP")
        for kg in range(3):
            zg = z_top_pier - 120.0 - kg * 110.0
            _add("P7", [(-xp_in, -y_span_w1, zg), (xp_in, -y_span_w1, zg), (xp_in, y_span_w1, zg), (-xp_in, y_span_w1, zg), (-xp_in, -y_span_w1, zg)], d_p7, "#16a34a", "REBAR_MESH")

    # 4. Flared / Stepped Pier Cap Longitudinal & Closed Stirrup Cage (Unified PC1..PC9 incl. PC2 Over-Pier Hogging!)
    xc0, xc1 = -Wpc * 0.5 + cw, Wpc * 0.5 - cw
    zc0, zc1 = z_top_pier + cw, z_top_pier + Hpc - cw
    z_bev = z_top_pier + float(spec["H_piercap_bevel"])
    y_cap0, y_cap1 = -float(spec["W_pier_tot"]) * 0.5 + cw, float(spec["W_pier_tot"]) * 0.5 - cw
    y_pc2_0, y_pc2_1 = y_cap0 * 0.72, y_cap1 * 0.72
    n_c4_st = max(10, int(float(spec["W_pier_tot"]) // 450))
    if is_stepped_3d:
        zc_hi = z_top_pier + Hpc + cap_step_3d - cw
        zc_lo = zc1
        if step_side_3d == "left":
            x_hi_a, x_hi_b = xc0, -cw
            x_lo_a, x_lo_b = cw, xc1
            x_riser_in = -cw
            x_hi_ext = max(xc0 + 60.0, -min(0.45 * Wpc, 600.0))
        else:
            x_hi_a, x_hi_b = cw, xc1
            x_lo_a, x_lo_b = xc0, -cw
            x_riser_in = cw
            x_hi_ext = min(xc1 - 60.0, min(0.45 * Wpc, 600.0))
        # PC1A: Raised-Bench Top L1 Longitudinal Bars
        for i in range(5):
            xx = x_hi_a + i * (x_hi_b - x_hi_a) / 4.0
            _add("PC1A", [(xx, y_cap0, zc0 + 80.0), (xx, y_cap0, zc_hi), (xx, y_cap1, zc_hi), (xx, y_cap1, zc0 + 80.0)], d_pc1, "#1d4ed8")
        # PC1B: Lower-Bench Top L1 Longitudinal Bars
        for i in range(5):
            xx = x_lo_a + i * (x_lo_b - x_lo_a) / 4.0
            _add("PC1B", [(xx, y_cap0, zc0 + 80.0), (xx, y_cap0, zc_lo), (xx, y_cap1, zc_lo), (xx, y_cap1, zc0 + 80.0)], d_pc1b, "#2563eb")
        # PC2: Top L2 Over-Pier Hogging Bars (curtailed 0.72L below Top L1!)
        for i in range(5):
            xx = x_hi_a + i * (x_hi_b - x_hi_a) / 4.0
            _add("PC2", [(xx, y_pc2_0, zc_hi - 55.0), (xx, y_pc2_1, zc_hi - 55.0)], d_pc2, "#4338ca")
        # PC3: Bottom Soffit Longitudinal Bars (full width)
        for i in range(6):
            xx = -xp_in + i * (2.0 * xp_in) / 5.0
            _add("PC3", [(xx, y_cap0, zc_lo - 80.0), (xx, y_cap0, zc0), (xx, y_cap1, zc0), (xx, y_cap1, zc_lo - 80.0)], d_pc3, "#b91c1c")
        # PC4A (High Half) + PC4B (Low Half) + PC8 (Step-Riser Hanger) + PC9 (Horizontal Step Face U-Bars)
        for i in range(n_c4_st):
            yy = y_cap0 + i * (y_cap1 - y_cap0) / max(1, n_c4_st - 1)
            if step_side_3d == "left":
                _add("PC4A", [(-xp_in, yy, zc0), (-cw, yy, zc0), (-cw, yy, zc_hi), (xc0, yy, zc_hi), (xc0, yy, z_bev), (-xp_in, yy, zc0)], d_pc4, "#9333ea", "REBAR_STIRRUP")
                _add("PC4B", [(cw, yy, zc0), (xp_in, yy, zc0), (xc1, yy, z_bev), (xc1, yy, zc_lo), (cw, yy, zc_lo), (cw, yy, zc0)], d_pc4b, "#7c3aed", "REBAR_STIRRUP")
                x_hng_l = max(xc0 + 40.0, -min(320.0, 0.40 * abs(xc0)))
                _add("PC8", [(x_hng_l, yy, zc0), (-cw, yy, zc0), (-cw, yy, zc_hi), (x_hng_l, yy, zc_hi), (x_hng_l, yy, zc0)], d_pc8, "#d97706", "REBAR_STIRRUP")
                _add("PC1B", [(x_hi_ext, yy, zc_lo - 20.0), (xc1, yy, zc_lo - 20.0)], d_pc1b, "#2563eb")
                z_u_lo = zc_lo + 30.0
                z_u_hi = max(z_u_lo + 40.0, zc_hi - 50.0)
                _add("PC9", [(x_hi_ext, yy, z_u_lo), (x_riser_in, yy, z_u_lo), (x_riser_in, yy, z_u_hi), (x_hi_ext, yy, z_u_hi)], d_pc9, "#0891b2", "REBAR_STIRRUP")
            else:
                _add("PC4A", [(cw, yy, zc0), (xp_in, yy, zc0), (xc1, yy, z_bev), (xc1, yy, zc_hi), (cw, yy, zc_hi), (cw, yy, zc0)], d_pc4, "#9333ea", "REBAR_STIRRUP")
                _add("PC4B", [(-xp_in, yy, zc0), (-cw, yy, zc0), (-cw, yy, zc_lo), (xc0, yy, zc_lo), (xc0, yy, z_bev), (-xp_in, yy, zc0)], d_pc4b, "#7c3aed", "REBAR_STIRRUP")
                x_hng_r = min(xc1 - 40.0, min(320.0, 0.40 * abs(xc1)))
                _add("PC8", [(cw, yy, zc0), (x_hng_r, yy, zc0), (x_hng_r, yy, zc_hi), (cw, yy, zc_hi), (cw, yy, zc0)], d_pc8, "#d97706", "REBAR_STIRRUP")
                _add("PC1B", [(xc0, yy, zc_lo - 20.0), (x_hi_ext, yy, zc_lo - 20.0)], d_pc1b, "#2563eb")
                z_u_lo = zc_lo + 30.0
                z_u_hi = max(z_u_lo + 40.0, zc_hi - 50.0)
                _add("PC9", [(x_hi_ext, yy, z_u_lo), (x_riser_in, yy, z_u_lo), (x_riser_in, yy, z_u_hi), (x_hi_ext, yy, z_u_hi)], d_pc9, "#0891b2", "REBAR_STIRRUP")
    else:
        for i in range(9):
            xx = xc0 + i * (xc1 - xc0) / 8.0
            _add("PC1", [(xx, y_cap0, zc0 + 80.0), (xx, y_cap0, zc1), (xx, y_cap1, zc1), (xx, y_cap1, zc0 + 80.0)], d_pc1, "#1d4ed8")
        for i in range(6):
            xx = xc0 + 60.0 + i * max(100.0, (xc1 - xc0 - 120.0)) / 5.0
            _add("PC2", [(xx, y_pc2_0, zc1 - 55.0), (xx, y_pc2_1, zc1 - 55.0)], d_pc2, "#4338ca")
        for i in range(6):
            xx = -xp_in + i * (2.0 * xp_in) / 5.0
            _add("PC3", [(xx, y_cap0, zc1 - 80.0), (xx, y_cap0, zc0), (xx, y_cap1, zc0), (xx, y_cap1, zc1 - 80.0)], d_pc3, "#b91c1c")
        for i in range(n_c4_st):
            yy = y_cap0 + i * (y_cap1 - y_cap0) / max(1, n_c4_st - 1)
            _add("PC4", [(-xp_in, yy, zc0), (xp_in, yy, zc0), (xc1, yy, z_bev), (xc1, yy, zc1), (xc0, yy, zc1), (xc0, yy, z_bev), (-xp_in, yy, zc0)], d_pc4, "#9333ea", "REBAR_STIRRUP")

    # Exact 3D Concrete Polygon Containment Audit (Full Piles / Twin Wells / Sloped-Stepped Open Footing + Pier + Stepped/Flared Cap!)
    protrusions = 0
    Wpt = float(spec["W_pier_tot"])
    for mk, g in groups.items():
        for poly in g["polylines_raw_mm"]:
            for (x, y, z) in poly:
                if z < -L_sub_full - 1.0 or z > z_top_pier + _Hpc_local(x) + 1.0:
                    protrusions += 1
                elif z < -1.0:
                    if fp_kind_3d == "well":
                        r_wo = 0.5 * float(spec.get("well_outer_d") or 6500.0)
                        if not any(math.hypot(x, y - wy_c) <= r_wo + 1.0 for wy_c in well_ys):
                            protrusions += 1
                    elif fp_kind_3d == "pile":
                        in_pile = any(
                            math.hypot(x - px_c, y - py_c) <= Dp * 0.5 + 1.0
                            for px_c in pile_xs for py_c in pile_ys
                        )
                        if not in_pile:
                            protrusions += 1
                    else:
                        protrusions += 1
                elif z <= Dc + 1.0:
                    if fp_kind_3d == "well":
                        r_wo_c = 0.5 * float(spec.get("well_outer_d") or 6500.0)
                        if not (any(math.hypot(x, y - wy_c) <= r_wo_c + 1.0 for wy_c in well_ys) or (abs(x) <= Lx * 0.5 + 1.0 and abs(y) <= Wy * 0.5 + 1.0)):
                            protrusions += 1
                    elif abs(x) > Lx * 0.5 + 1.0 or abs(y) > Wy * 0.5 + 1.0 or z > _cap_top_z(x, y) + 1.0:
                        protrusions += 1
                elif z <= z_top_pier + 1.0:
                    if pt_3d in ("circ", "multi"):
                        if not any(math.hypot(x, y - yc_v) <= Rcw + 1.0 for yc_v in (col_ys_3d or [0.0])):
                            protrusions += 1
                    elif pt_3d == "pylon":
                        if not any(abs(x) <= Tp * 0.5 + 1.0 and abs(y - yc_v) <= pyl_half_y + 1.0 for yc_v in (col_ys_3d or [0.0])):
                            protrusions += 1
                    elif cw_3d == "square":
                        if abs(x) > Tp * 0.5 + 1.0 or abs(y) > 0.5 * W_stem_3d + 1.0:
                            protrusions += 1
                    elif abs(y) <= Ls * 0.5 + 1.0:
                        if abs(x) > Tp * 0.5 + 1.0:
                            protrusions += 1
                    elif cw_3d == "pointed":
                        dy_p = abs(y) - Ls * 0.5
                        if dy_p > prow_3d + 1.0 or abs(x) > Rcw * max(0.0, 1.0 - dy_p / max(1.0, prow_3d)) + 1.0:
                            protrusions += 1
                    else:
                        yc_n = (Ls * 0.5) if y > 0 else (-Ls * 0.5)
                        if math.hypot(x, y - yc_n) > Rcw + 1.0:
                            protrusions += 1
                else:
                    if abs(x) > Wpc * 0.5 + 1.0 or abs(y) > Wpt * 0.5 + 1.0 or z > z_top_pier + _Hpc_local(x) + 1.0:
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
        "bounds_mm": {"W": Wy, "L": Lx, "H": Dc + Hp + Hpc + (cap_step_3d if is_stepped_3d else 0.0) + L_sub_full},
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
    elif pt == "pylon":
        w_tot_s = float(spec["W_pier_tot"]) * sc
        leg_h = max(6.0, min(r_s * 2.2, w_tot_s * 0.24))
        span_y = max(leg_h * 1.4, w_tot_s - leg_h)
        for sgn_py in (-0.5, 0.5):
            yc = pcy_m + sgn_py * span_y
            cad_rect(msp, pcx_m - r_s, yc - 0.5 * leg_h, 2.0 * r_s, leg_h, layer="CONC_OUTLINE")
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
        prow = r_s * 1.45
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


def _draw_broken_pcc_strip(
    msp,
    x0: float,
    x1: float,
    y_top: float,
    h_pcc: float,
    gaps: list[tuple[float, float]],
) -> None:
    """Draw PCC blinding strip cleanly BROKEN around pile / well shaft footprints (never continuous across shafts!)."""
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


def _draw_footing_profile_and_mats_elev(
    msp,
    x0: float,
    y0: float,
    w: float,
    h: float,
    shaft_w: float,
    is_open: bool,
    ftg_prof: str,
    edge_ratio: float,
    collar_s: float,
    cov_s: float,
    n_sf: int,
) -> tuple[float, float, float]:
    """Draw concrete outline, bottom mat, profile-conforming top mat, and synced side-face dots in Elevation.
    Returns (y_top_mat_edge, y_top_mat_peak, y_sf_mid) for clean callout leaders.
    """
    is_taper = is_open and ftg_prof != "flat"
    eh_e = max(6.0, h * edge_ratio) if is_taper else h
    col_w = min(max(2.0, 0.22 * max(0.0, w - shaft_w)), max(2.5, collar_s))
    xl_c = max(x0 + 3.0, x0 + 0.5 * (w - shaft_w) - col_w)
    xr_c = min(x0 + w - 3.0, x0 + 0.5 * (w + shaft_w) + col_w)

    # 1. Concrete outline
    if is_taper:
        if ftg_prof == "stepped":
            cad_pl(msp, [
                (x0, y0), (x0 + w, y0), (x0 + w, y0 + eh_e), (xr_c, y0 + eh_e),
                (xr_c, y0 + h), (xl_c, y0 + h), (xl_c, y0 + eh_e), (x0, y0 + eh_e),
            ], layer="CONC_OUTLINE", close=True)
        else:
            cad_pl(msp, [
                (x0, y0), (x0 + w, y0), (x0 + w, y0 + eh_e), (xr_c, y0 + h),
                (xl_c, y0 + h), (x0, y0 + eh_e),
            ], layer="CONC_OUTLINE", close=True)
    else:
        cad_rect(msp, x0, y0, w, h, layer="CONC_OUTLINE")

    # 2. Bottom mat (U-up, anchored inside edge height!)
    c_in = max(1.6, min(cov_s, 3.0))
    y_bot = y0 + c_in
    y_top_edge = y0 + eh_e - c_in
    y_top_peak = y0 + h - c_in
    cad_pl(msp, [
        (x0 + c_in, max(y_bot + 1.5, y_top_edge - 1.2)),
        (x0 + c_in, y_bot),
        (x0 + w - c_in, y_bot),
        (x0 + w - c_in, max(y_bot + 1.5, y_top_edge - 1.2)),
    ], layer="REBAR_MAIN")

    # 3. Top mat (follows sloped / stepped concrete top surface at exact cover!)
    x_tm_l, x_tm_r = x0 + c_in + 1.2, x0 + w - c_in - 1.2
    if is_taper and ftg_prof == "stepped":
        cad_pl(msp, [
            (x_tm_l, y_bot + 1.5),
            (x_tm_l, y_top_edge),
            (max(x_tm_l + 1.0, xl_c + c_in), y_top_edge),
            (max(x_tm_l + 1.0, xl_c + c_in), y_top_peak),
            (min(x_tm_r - 1.0, xr_c - c_in), y_top_peak),
            (min(x_tm_r - 1.0, xr_c - c_in), y_top_edge),
            (x_tm_r, y_top_edge),
            (x_tm_r, y_bot + 1.5),
        ], layer="REBAR_MAIN")
    elif is_taper and ftg_prof == "sloped":
        cad_pl(msp, [
            (x_tm_l, y_bot + 1.5),
            (x_tm_l, y_top_edge),
            (max(x_tm_l + 1.0, xl_c + 0.5 * c_in), y_top_peak),
            (min(x_tm_r - 1.0, xr_c - 0.5 * c_in), y_top_peak),
            (x_tm_r, y_top_edge),
            (x_tm_r, y_bot + 1.5),
        ], layer="REBAR_MAIN")
    else:
        cad_pl(msp, [
            (x_tm_l, y_bot + 1.5),
            (x_tm_l, y_top_peak),
            (x_tm_r, y_top_peak),
            (x_tm_r, y_bot + 1.5),
        ], layer="REBAR_MAIN")

    # 4. Synced side-face perimeter dots (exact count = n_sf matching BBS & 3D, crisp r <= 0.45!)
    y_sf0 = y_bot + 1.8
    y_sf1 = max(y_sf0 + 2.0, y_top_edge - 1.8)
    for k_sf in range(n_sf):
        y_sf = y_sf0 + k_sf * (y_sf1 - y_sf0) / max(1, n_sf - 1)
        cad_dot(msp, x0 + c_in + 1.4, y_sf, r=0.42, layer="REBAR_STIRRUP")
        cad_dot(msp, x0 + w - c_in - 1.4, y_sf, r=0.42, layer="REBAR_STIRRUP")
    # 5. Vertical mat chairs / shear links (F6) connecting bottom & top mats cleanly inside concrete!
    for f_ch in (0.22, 0.78):
        x_ch = x0 + f_ch * w
        y_ch_top = y_top_edge - 0.6 if is_taper else (y_top_peak - 0.6)
        if y_ch_top > y_bot + 2.5:
            cad_pl(
                msp,
                [(x_ch - 1.8, y_bot + 0.5), (x_ch - 0.6, y_bot + 0.5), (x_ch - 0.6, y_ch_top), (x_ch + 0.6, y_ch_top), (x_ch + 0.6, y_bot + 0.5), (x_ch + 1.8, y_bot + 0.5)],
                layer="REBAR_STIRRUP",
                fillet_r=0.30,
            )
    y_sf_mid = y_sf0 + 0.5 * (y_sf1 - y_sf0)
    return y_top_edge, y_top_peak, y_sf_mid


def generate_sheet_01_pier_pile_cap(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    pt = str(spec.get("pier_type") or "wall").lower()
    cw = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    fp_kind = str(spec.get("found_pier") or "pile").lower()
    ftg_prof = str(spec.get("footing_profile") or "sloped").lower()
    edge_ratio = float(spec.get("footing_edge_ratio") or 0.50)
    collar_mm = float(spec.get("footing_collar_mm") or 220.0)
    is_open_fnd = fp_kind in ("open", "raft")
    is_well_fnd = fp_kind == "well"
    n_wells = max(1, int(spec.get("n_wells") or 1))
    well_od = float(spec.get("well_outer_d") or 6500.0)
    well_id = float(spec.get("well_inner_d") or 4600.0)
    well_cc = float(spec.get("well_cc") or 0.0)
    well_len = float(spec.get("well_len") or 18000.0)
    n_sf = max(2, int(spec.get("n_side_face") or 4))

    Lx, Wy, Dc = float(spec["L_pcap_LL"]), float(spec["W_pcap_TT"]), float(spec["D_pcap"])
    Dp = float(spec["D_pile"])
    Sp_x = float(spec.get("S_pile_long") or spec["S_pile"])
    Sp_y = float(spec.get("S_pile_trans") or spec["S_pile"])
    Npx, Npy = int(spec["N_px"]), int(spec["N_py"])
    L_pile = float(spec["L_pile"])

    # Compute dynamic true scale fitting Lx, Wy, Dc, and well diameter(s) cleanly in all views
    max_ll = max(Lx, well_od if is_well_fnd else 0.0)
    max_tt = max(Wy, ((n_wells - 1) * well_cc + well_od) if is_well_fnd else 0.0)
    sc = min(116.0 / max(1.0, max_ll), 178.0 / max(1.0, max_tt), 33.0 / max(1.0, Dc))
    scale_den = max(20, int(round((1.0 / max(1e-6, sc)) / 5.0) * 5))
    scale_lbl = f"1:{scale_den}"
    cov_sc = max(1.8, float(spec["cov_pcap"]) * sc)

    pier_tag = (
        f"PYLON TWIN-TOWER PIER ({int(spec['T_pier'])}x{int(spec['W_pier_tot'])}mm)" if pt == "pylon"
        else (f"MULTI-COL ({int(spec.get('pier_n_cols') or 2)}x{int(spec['T_pier'])} DIA) PIER" if pt == "multi"
              else (f"HAMMERHEAD PIER ({int(spec['T_pier'])}x{int(spec.get('W_pier_stem') or spec['W_pier_tot'])}mm)" if pt == "hammer"
                    else (f"CIRCULAR COLUMN PIER ({int(spec['T_pier'])} DIA)" if pt == "circ"
                          else f"{cw.upper()} CUTWATER WALL PIER ({int(spec['T_pier'])}x{int(spec['W_pier_tot'])}mm)")))
    )
    if is_open_fnd:
        sh1_title = f"PIER {fp_kind.upper()} FOOTING ({ftg_prof.upper()}) — ELEVATIONS, REINF. PLANS & SCHEDULE"
        sh1_sub = f"FOOTING {int(Lx)}x{int(Wy)}x{int(Dc)}mm ({ftg_prof.upper()}) · {pier_tag}"
    elif is_well_fnd:
        w_cnt_lbl = f"{n_wells}x " if n_wells >= 2 else ""
        sh1_title = f"PIER WELL CAISSON ({w_cnt_lbl}{int(well_od)} DIA) & WELL CAP — REINF. DETAILS"
        sh1_sub = f"WELL O.D. {int(well_od)} / I.D. {int(well_id)} / Df={int(well_len)}mm · CAP {int(Lx)}x{int(Wy)}x{int(Dc)}mm · {pier_tag}"
    else:
        sh1_title = "PIER BORED PILES & PILE CAP (PG2) — ELEVATIONS, REINF. PLANS & SCHEDULE"
        sh1_sub = f"{Npx}x{Npy}={spec['n_piles']} PILES ({int(Dp)} DIA, L={int(L_pile)}mm @ {int(Sp_x)}/{int(Sp_y)} C/C) · CAP {int(Lx)}x{int(Wy)}x{int(Dc)}mm"

    dwg_pfx_sh1 = str(spec.get("dwg_prefix") or "AIC").strip().rstrip("/")
    fnd_code_sh1 = str(spec.get("fnd_tpl_id") or ("PL-01" if not is_open_fnd and not is_well_fnd else ("WL-01" if is_well_fnd else "OF-01")))
    draw_a1_border_and_titleblock(
        msp,
        title=sh1_title,
        subtitle=sh1_sub,
        dwg_no=f"{dwg_pfx_sh1}/{fnd_code_sh1}/SH-01",
        scale_txt=f"{scale_lbl} / 1:50 / 1:25",
        sheet_meta=f"{pier_tag} · M{spec['fck']} · {spec['grade_steel']} · COVER: PILE {int(spec['cov_pile'])}mm, CAP {int(spec['cov_pcap'])}mm · IRC:78",
        project_title=f"3D-SYNCED PIER FOUNDATION — {pier_tag}",
    )

    # Centered pile & well paper offsets relative to cap center
    pile_dx_s = [((-0.5 * (Npx - 1) * Sp_x + ix * Sp_x) * sc if Npx > 1 else 0.0) for ix in range(Npx)]
    pile_dy_s = [((-0.5 * (Npy - 1) * Sp_y + iy * Sp_y) * sc if Npy > 1 else 0.0) for iy in range(Npy)]
    well_dy_s = [((-0.5 * (n_wells - 1) * well_cc + iw * well_cc) * sc if n_wells > 1 else 0.0) for iw in range(n_wells)]

    # True-scale well paper widths (IDENTICAL across View 1, View 2 & View 3/4!)
    w_out_true = well_od * sc
    w_in_true = well_id * sc

    # --- VIEW 1 (TOP-LEFT): ELEVATION ALONG L-L AXIS ---
    ex0, ey0 = 48.0, 488.0
    ew, eh = Lx * sc, Dc * sc
    tp_s = float(spec["T_pier"]) * sc
    y_top_e1, y_top_p1, y_sf_mid1 = _draw_footing_profile_and_mats_elev(
        msp, ex0, ey0, ew, eh, tp_s, is_open_fnd, ftg_prof, edge_ratio, collar_mm * sc, cov_sc, n_sf
    )
    # Pier shaft stub above cap/footing
    cad_rect(msp, ex0 + (ew - tp_s) * 0.5, ey0 + eh, tp_s, 26.0, layer="CONC_OUTLINE")
    # Pier starter dowels (L-hooks anchored at bottom mat rising into pier shaft — ALL modes matching Note 4!)
    for sx_d in (-0.36, 0.36):
        xd = ex0 + 0.5 * ew + sx_d * tp_s
        hk_dx = (5.0 if sx_d > 0 else -5.0)
        cad_pl(msp, [(xd + hk_dx, ey0 + max(2.2, cov_sc) + 1.2), (xd, ey0 + max(2.2, cov_sc) + 1.2), (xd, ey0 + eh + 24.0)], layer="REBAR_MAIN")

    p_stub_h = 46.0
    if is_well_fnd:
        wx_l = ex0 + 0.5 * (ew - w_out_true)
        wx_r = wx_l + w_out_true
        wi_l = ex0 + 0.5 * (ew - w_in_true)
        wi_r = wi_l + w_in_true
        # Blinding ONLY under overhanging cap skirt outside well O.D. (NO PCC across well shaft!)
        _draw_broken_pcc_strip(msp, ex0 - 2.0, ex0 + ew + 2.0, ey0, 2.5, [(wx_l, wx_r)])
        # True-scale well shaft with 37-deg inner beveled curb + zig-zag break line + double-face steining rebar!
        curb_h_s = min(14.0, max(7.0, (w_out_true - w_in_true) * 0.68))
        cad_pl(msp, [(wx_l, ey0), (wx_l, ey0 - p_stub_h), (wx_r, ey0 - p_stub_h), (wx_r, ey0)], layer="CONC_OUTLINE")
        # 37-deg inner cutting curb bevel + steining inner faces
        cad_pl(msp, [(wx_l + 1.2, ey0 - p_stub_h), (wi_l, ey0 - p_stub_h + curb_h_s), (wi_l, ey0)], layer="CONC_HIDDEN")
        cad_pl(msp, [(wx_r - 1.2, ey0 - p_stub_h), (wi_r, ey0 - p_stub_h + curb_h_s), (wi_r, ey0)], layer="CONC_HIDDEN")
        cad_jagged_break_line(msp, wx_l - 2.0, ey0 - p_stub_h * 0.48, wx_r + 2.0, ey0 - p_stub_h * 0.48, layer="CONC_OUTLINE")
        # Double-face outer & inner steining vertical bars + hoops
        st_w_s = max(2.4, 0.5 * (w_out_true - w_in_true))
        for xb_w in (wx_l + 0.22 * st_w_s, wi_l - 0.22 * st_w_s, wi_r + 0.22 * st_w_s, wx_r - 0.22 * st_w_s):
            cad_line(msp, xb_w, ey0 - p_stub_h + 2.5, xb_w, ey0 + eh - max(2.2, cov_sc), layer="REBAR_MAIN")
        cad_line(msp, ex0 + 0.5 * ew, ey0 - p_stub_h - 4.0, ex0 + 0.5 * ew, ey0 + eh + 28.0, layer="CENTERLINE")
        cad_dim_v(msp, ey0 - p_stub_h, ey0, ex0 - 11.0, min(ex0, wx_l), f"Df={int(well_len)}", left=True, style="AIC_DIM_SM")
    elif not is_open_fnd:
        pw = Dp * sc
        p_gaps_ll = [(ex0 + 0.5 * ew + dx - pw * 0.5, ex0 + 0.5 * ew + dx + pw * 0.5) for dx in pile_dx_s]
        # PCC strictly BROKEN around every pile shaft (#20)
        _draw_broken_pcc_strip(msp, ex0 - 2.0, ex0 + ew + 2.0, ey0, 2.5, p_gaps_ll)
        anch_h_s = min(eh - max(2.2, cov_sc) - 1.2, max(eh * 0.65, 1000.0 * sc))
        # K-250: True scaled world-mm 75mm pile head embedment (IS:2911 Cl. 6.12.7 / IRC:78 Cl. 709.5.2)
        embed_mm_v1 = float(spec.get("pile_embed_mm") or 75.0)
        embed_s = embed_mm_v1 * sc
        b_off_p = max(1.4, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc)
        hook_in_s = min(b_off_p * 0.82, max(2.4, 12.0 * float(spec["d_pile_vert"]) * sc))
        for dx in pile_dx_s:
            pcx = ex0 + 0.5 * ew + dx
            cad_pl(msp, [(pcx - pw * 0.5, ey0 - p_stub_h), (pcx - pw * 0.5, ey0 + embed_s), (pcx + pw * 0.5, ey0 + embed_s), (pcx + pw * 0.5, ey0 - p_stub_h)], layer="CONC_OUTLINE")
            cad_line(msp, pcx - pw * 0.5, ey0 + embed_s, pcx + pw * 0.5, ey0 + embed_s, layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, pcx - pw * 0.60, ey0 - p_stub_h, pcx + pw * 0.60, ey0 - p_stub_h, layer="CONC_OUTLINE")
            cad_line(msp, pcx, ey0 - p_stub_h - 4.0, pcx, ey0 + eh + 8.0, layer="CENTERLINE")
            # K-250: Pile starter bars bent radially INWARD >= 12d inside pile core/cap (NEVER outward clipped!)
            cad_pl(msp, [(pcx - b_off_p, ey0 - p_stub_h + 2.0), (pcx - b_off_p, ey0 + anch_h_s), (pcx - b_off_p + hook_in_s, ey0 + anch_h_s)], layer="REBAR_MAIN")
            cad_pl(msp, [(pcx + b_off_p, ey0 - p_stub_h + 2.0), (pcx + b_off_p, ey0 + anch_h_s), (pcx + b_off_p - hook_in_s, ey0 + anch_h_s)], layer="REBAR_MAIN")
        if pile_dx_s:
            pcx_em = ex0 + 0.5 * ew + pile_dx_s[-1]
            cad_leader_arrow(
                msp, pcx_em + pw * 0.5, ey0 + embed_s,
                min(ex0 + ew + 6.0, 174.0), ey0 - 8.0, min(ex0 + ew + 10.0, 178.0),
                [f"{int(embed_mm_v1)}mm PILE EMBED.", "INTO CAP"], h=1.18,
            )
        cad_dim_v(msp, ey0 - p_stub_h, ey0, ex0 - 11.0, ex0, f"L={int(L_pile)}", left=True, style="AIC_DIM_SM")
    else:
        # Open/Raft continuous PCC bed
        cad_rect(msp, ex0 - 2.0, ey0 - 2.5, ew + 4.0, 2.5, layer="CONC_HIDDEN")
        cad_line(msp, ex0 + 0.5 * ew, ey0 - 8.0, ex0 + 0.5 * ew, ey0 + eh + 30.0, layer="CENTERLINE")

    cad_dim_h(msp, ex0, ex0 + ew, ey0 + eh + 36.0, ey0 + eh, f"{int(Lx)}")
    cad_dim_v(msp, ey0, ey0 + eh, ex0 - 11.0, ex0, f"{int(Dc)}", left=True)
    _pb_s1 = spec["pcap_bars"]
    _c_in_r1 = max(1.6, min(cov_sc, 3.0))
    # IS:2502 / SP:34 Bar Array Distribution Path (cad_bar_range) on Section B-B cap mat (F2)
    y_rng1 = ey0 + _c_in_r1 + 3.0
    if ew > 24.0:
        cad_bar_range(
            msp,
            (ex0 + _c_in_r1 + 1.5, y_rng1),
            (ex0 + ew - _c_in_r1 - 1.5, y_rng1),
            rep_pt=(ex0 + ew * 0.36, y_rng1),
            label=f"F2 {_pb_s1['F2']['dia']}@{_pb_s1['F2']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.10,
            offset_dir="up",
        )
    # Guard Bubble (F1) cleanly inside cap even when N_px==1 or open/well (#20)
    if is_well_fnd:
        cad_callout_bubble(msp, "F1", ex0 + ew * 0.25, ey0 - 14.0, ex0 + ew * 0.25, ey0 + max(1.8, cov_sc), r=2.6)
    elif is_open_fnd or Npx <= 1:
        x_b1 = ex0 + ew * 0.24
        cad_callout_bubble(msp, "F1", x_b1, ey0 - 15.0, x_b1, ey0 + max(1.8, cov_sc), r=2.6)
    else:
        x_b1 = ex0 + 0.5 * ew + 0.5 * (pile_dx_s[0] + pile_dx_s[1])
        x_b1 = max(ex0 + 8.0, min(ex0 + ew - 8.0, x_b1))
        cad_callout_bubble(msp, "F1", x_b1, ey0 - 15.0, x_b1, ey0 + max(1.8, cov_sc), r=2.6)
    # Bubble (F3) points to top mat along sloped/flat top surface; Bubble (F6) points to mat chair; Bubble (F5) strictly left of View 2!
    x_b3 = ex0 + ew * 0.78
    y_b3_tgt = y_top_e1 + (0.45 * (y_top_p1 - y_top_e1) if (is_open_fnd and ftg_prof == "sloped") else 0.0)
    cad_callout_bubble(msp, "F3", x_b3, ey0 + eh + 14.0, x_b3, y_b3_tgt, r=2.6)
    x_b6 = ex0 + ew * 0.18
    if abs(x_b3 - x_b6) < 10.0:
        x_b6 = ex0 - 10.0
    cad_callout_bubble(msp, "F6", x_b6, ey0 + eh + 14.0, ex0 + ew * 0.22, 0.5 * (ey0 + _c_in_r1 + y_top_e1), r=2.5)
    cad_callout_bubble(msp, "F5", min(ex0 + ew + 10.0, 182.0), y_sf_mid1, ex0 + ew - max(2.8, cov_sc), y_sf_mid1, r=2.5)
    cad_title_underlined(msp, "ELEVATION ALONG L-L AXIS (SECTION B-B)", f"({fp_kind.upper()} · SCALE {scale_lbl})", ex0 + ew * 0.5, ey0 - 60.0, h=1.80)

    # --- VIEW 2 (TOP-MID): ELEVATION ALONG T-T AXIS (3D-SYNCED PIER SHAPE & FOUNDATION!) ---
    tx0, ty0 = 204.0, 488.0
    tw = Wy * sc
    wp_s = float(spec["W_pier_tot"]) * sc
    wp_stem_s = float(spec.get("W_pier_stem") or spec["W_pier_tot"]) * sc
    shaft_w_tt = tp_s if pt == "circ" else (wp_stem_s if pt == "hammer" else wp_s)
    # Exact sloped/stepped/flat profile & profile-conforming top mat in View 2 T-T too (#15)!
    y_top_e2, y_top_p2, y_sf_mid2 = _draw_footing_profile_and_mats_elev(
        msp, tx0, ty0, tw, eh, shaft_w_tt, is_open_fnd, ftg_prof, edge_ratio, collar_mm * sc, cov_sc, n_sf
    )
    p_off = (tw - wp_s) * 0.5
    if pt == "circ":
        cad_rect(msp, tx0 + 0.5 * (tw - tp_s), ty0 + eh, tp_s, 26.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw, ty0 + eh, tx0 + 0.5 * tw, ty0 + eh + 28.0, layer="CENTERLINE")
        starter_xs_tt = [tx0 + 0.5 * tw - 0.36 * tp_s, tx0 + 0.5 * tw + 0.36 * tp_s]
    elif pt == "pylon":
        leg_w_tt = max(9.0, min(tp_s * 1.15, wp_s * 0.22))
        xl_pyl = tx0 + p_off
        xr_pyl = tx0 + p_off + wp_s - leg_w_tt
        cad_rect(msp, xl_pyl, ty0 + eh, leg_w_tt, 26.0, layer="CONC_OUTLINE")
        cad_rect(msp, xr_pyl, ty0 + eh, leg_w_tt, 26.0, layer="CONC_OUTLINE")
        # Upper portal cross-beam silhouette connecting twin pylon legs
        cad_rect(msp, xl_pyl + leg_w_tt, ty0 + eh + 16.0, max(4.0, xr_pyl - (xl_pyl + leg_w_tt)), 6.5, layer="CONC_HIDDEN")
        cad_line(msp, xl_pyl + 0.5 * leg_w_tt, ty0 + eh, xl_pyl + 0.5 * leg_w_tt, ty0 + eh + 28.0, layer="CENTERLINE")
        cad_line(msp, xr_pyl + 0.5 * leg_w_tt, ty0 + eh, xr_pyl + 0.5 * leg_w_tt, ty0 + eh + 28.0, layer="CENTERLINE")
        starter_xs_tt = [xl_pyl + 0.22 * leg_w_tt, xl_pyl + 0.78 * leg_w_tt, xr_pyl + 0.22 * leg_w_tt, xr_pyl + 0.78 * leg_w_tt]
    elif pt == "hammer":
        cad_rect(msp, tx0 + 0.5 * (tw - wp_stem_s), ty0 + eh, wp_stem_s, 26.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw, ty0 + eh, tx0 + 0.5 * tw, ty0 + eh + 28.0, layer="CENTERLINE")
        if cw != "square":
            cw_s = min(wp_stem_s * 0.28, float(spec["R_cw"]) * sc)
            cad_line(msp, tx0 + 0.5 * (tw - wp_stem_s) + cw_s, ty0 + eh, tx0 + 0.5 * (tw - wp_stem_s) + cw_s, ty0 + eh + 26.0, layer="CONC_HIDDEN")
            cad_line(msp, tx0 + 0.5 * (tw + wp_stem_s) - cw_s, ty0 + eh, tx0 + 0.5 * (tw + wp_stem_s) - cw_s, ty0 + eh + 26.0, layer="CONC_HIDDEN")
        starter_xs_tt = [tx0 + 0.5 * (tw - wp_stem_s) + 2.5, tx0 + 0.5 * tw, tx0 + 0.5 * (tw + wp_stem_s) - 2.5]
    elif pt == "multi":
        nc = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        c_w = max(8.0, min(tp_s, wp_s / (1.8 * nc)))
        span_c = max(c_w, wp_s - c_w)
        starter_xs_tt = []
        for ic in range(nc):
            xc_m = tx0 + p_off + 0.5 * c_w + ic * (span_c / max(1, nc - 1))
            cad_rect(msp, xc_m - 0.5 * c_w, ty0 + eh, c_w, 26.0, layer="CONC_OUTLINE")
            cad_line(msp, xc_m, ty0 + eh, xc_m, ty0 + eh + 28.0, layer="CENTERLINE")
            starter_xs_tt.extend([xc_m - 0.34 * c_w, xc_m + 0.34 * c_w])
    else:
        cad_rect(msp, tx0 + p_off, ty0 + eh, wp_s, 26.0, layer="CONC_OUTLINE")
        if cw != "square":
            cw_s = float(spec["R_cw"]) * sc
            for k in (0.3, 0.65, 1.0):
                cad_line(msp, tx0 + p_off + cw_s * k, ty0 + eh, tx0 + p_off + cw_s * k, ty0 + eh + 26.0, layer="CONC_HIDDEN")
                cad_line(msp, tx0 + p_off + wp_s - cw_s * k, ty0 + eh, tx0 + p_off + wp_s - cw_s * k, ty0 + eh + 26.0, layer="CONC_HIDDEN")
        starter_xs_tt = [tx0 + p_off + 2.5 + k * (wp_s - 5.0) / 4.0 for k in range(5)]
    # Pier starter dowels drawn cleanly in View 2 (T-T) too (#15, #20)!
    for idx_st, x_st in enumerate(starter_xs_tt):
        hk_dir = -4.0 if idx_st < len(starter_xs_tt) * 0.5 else 4.0
        cad_pl(msp, [(x_st + hk_dir, ty0 + max(2.2, cov_sc) + 1.2), (x_st, ty0 + max(2.2, cov_sc) + 1.2), (x_st, ty0 + eh + 24.0)], layer="REBAR_MAIN")

    if is_well_fnd:
        w_gaps_tt = [(tx0 + 0.5 * tw + wy_s - 0.5 * w_out_true, tx0 + 0.5 * tw + wy_s + 0.5 * w_out_true) for wy_s in well_dy_s]
        _draw_broken_pcc_strip(msp, tx0 - 2.0, tx0 + tw + 2.0, ty0, 2.5, w_gaps_tt)
        curb_h_s = min(14.0, max(7.0, (w_out_true - w_in_true) * 0.68))
        st_w_s = max(2.4, 0.5 * (w_out_true - w_in_true))
        for wy_s in well_dy_s:
            wcx = tx0 + 0.5 * tw + wy_s
            wx_l, wx_r = wcx - 0.5 * w_out_true, wcx + 0.5 * w_out_true
            wi_l, wi_r = wcx - 0.5 * w_in_true, wcx + 0.5 * w_in_true
            cad_pl(msp, [(wx_l, ty0), (wx_l, ty0 - p_stub_h), (wx_r, ty0 - p_stub_h), (wx_r, ty0)], layer="CONC_OUTLINE")
            cad_pl(msp, [(wx_l + 1.2, ty0 - p_stub_h), (wi_l, ty0 - p_stub_h + curb_h_s), (wi_l, ty0)], layer="CONC_HIDDEN")
            cad_pl(msp, [(wx_r - 1.2, ty0 - p_stub_h), (wi_r, ty0 - p_stub_h + curb_h_s), (wi_r, ty0)], layer="CONC_HIDDEN")
            cad_jagged_break_line(msp, wx_l - 2.0, ty0 - p_stub_h * 0.48, wx_r + 2.0, ty0 - p_stub_h * 0.48, layer="CONC_OUTLINE")
            for xb_w in (wx_l + 0.22 * st_w_s, wi_l - 0.22 * st_w_s, wi_r + 0.22 * st_w_s, wx_r - 0.22 * st_w_s):
                cad_line(msp, xb_w, ty0 - p_stub_h + 2.5, xb_w, ty0 + eh - max(2.2, cov_sc), layer="REBAR_MAIN")
            cad_line(msp, wcx, ty0 - p_stub_h - 4.0, wcx, ty0 + eh + 8.0, layer="CENTERLINE")
    elif not is_open_fnd:
        pw = Dp * sc
        p_gaps_tt = [(tx0 + 0.5 * tw + dy - pw * 0.5, tx0 + 0.5 * tw + dy + pw * 0.5) for dy in pile_dy_s]
        _draw_broken_pcc_strip(msp, tx0 - 2.0, tx0 + tw + 2.0, ty0, 2.5, p_gaps_tt)
        anch_h_s = min(eh - max(2.2, cov_sc) - 1.2, max(eh * 0.65, 1000.0 * sc))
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

    # IS:2502 / SP:34 Bar Array Distribution Paths (cad_bar_range) on Section A-A (T-T) cap mats (F1, F3)
    y_rng2_b = ty0 + _c_in_r1 + 3.0
    if tw > 30.0:
        cad_bar_range(
            msp,
            (tx0 + _c_in_r1 + 2.0, y_rng2_b),
            (tx0 + tw - _c_in_r1 - 2.0, y_rng2_b),
            rep_pt=(tx0 + tw * 0.38, y_rng2_b),
            label=f"F1 {_pb_s1['F1']['dia']}@{_pb_s1['F1']['spacing']}",
            mark=None,
            is_crossing=True,
            text_h=1.10,
            offset_dir="up",
        )
        if y_top_e2 - y_rng2_b >= 6.5:
            y_rng2_t = y_top_e2 - 2.8
            cad_bar_range(
                msp,
                (tx0 + _c_in_r1 + 2.0, y_rng2_t),
                (tx0 + tw - _c_in_r1 - 2.0, y_rng2_t),
                rep_pt=(tx0 + tw * 0.64, y_rng2_t),
                label=f"F3 {_pb_s1['F3']['dia']}@{_pb_s1['F3']['spacing']}",
                mark=None,
                is_crossing=True,
                text_h=1.10,
                offset_dir="down",
            )

    # Bubble (F2) guarded cleanly inside View 2 & NEVER colliding with View 1 Bubble (F5)!
    if is_well_fnd or is_open_fnd or Npy <= 1:
        x_gap_tt = tx0 + tw * 0.28
    else:
        x_gap_tt = tx0 + 0.5 * tw + 0.5 * (pile_dy_s[0] + pile_dy_s[1])
        x_gap_tt = max(tx0 + 10.0, min(tx0 + tw - 10.0, x_gap_tt))
    cad_callout_bubble(msp, "F2", x_gap_tt, ty0 - 15.0, x_gap_tt, ty0 + max(1.8, cov_sc), r=2.6)
    # Bubble (F4) strictly OUTSIDE pier concrete & >= 8mm above F5 (ZERO overlap!)
    y_bub_f4 = max(ty0 + eh + 10.0, y_sf_mid2 + 9.0)
    cad_callout_bubble(msp, "F4", tx0 + tw + 11.0, y_bub_f4, tx0 + tw - 8.0, y_top_e2, r=2.6)
    cad_callout_bubble(msp, "F5", tx0 + tw + 11.0, y_sf_mid2, tx0 + tw - max(2.8, cov_sc), y_sf_mid2, r=2.5)
    cad_dim_h(msp, tx0, tx0 + tw, ty0 + eh + 36.0, ty0 + eh, f"{int(Wy)}")
    cad_title_underlined(msp, "ELEVATION ALONG T-T AXIS (SECTION A-A)", f"({pier_tag} · SCALE {scale_lbl})", tx0 + tw * 0.5, ty0 - 60.0, h=1.80)

    # --- VIEW 3 & 4 (BOTTOM-LEFT & MID): 3D-SYNCED PLAN AT TOP & REINF PLAN ---
    for px0, ptitle, is_reinf in (
        (54.0, f"PLAN AT TOP OF PIER {('WELL CAP' if is_well_fnd else ('FOOTING' if is_open_fnd else 'PILE CAP (PG2)'))}", False),
        (224.0, f"REINF. PLAN OF PIER {('WELL CAP' if is_well_fnd else ('FOOTING' if is_open_fnd else 'PILE CAP (PG2)'))}", True),
    ):
        py0 = 152.0
        plw, plh = Lx * sc, Wy * sc
        cad_rect(msp, px0, py0, plw, plh, layer="CONC_OUTLINE")
        if is_well_fnd:
            # Exact TRUE-SCALE well circles (identical diameter to View 1 & View 2, supporting twin wells!)
            r_wo = 0.5 * w_out_true
            r_wi = 0.5 * w_in_true
            for wy_s in well_dy_s:
                wcy = py0 + 0.5 * plh + wy_s
                cad_circle(msp, px0 + 0.5 * plw, wcy, r=r_wo, layer="CONC_HIDDEN")
                cad_circle(msp, px0 + 0.5 * plw, wcy, r=r_wi, layer="CONC_HIDDEN")
        elif not is_open_fnd:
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
            _draw_pier_footprint_on_plan(msp, px0 + plw * 0.5, py0 + plh * 0.5, spec, sc)
            cad_line(msp, px0 + plw * 0.5, py0 - 6.0, px0 + plw * 0.5, py0 + plh + 6.0, layer="CENTERLINE")
            cad_cut_marker(msp, "A", px0 + plw * 0.5, py0 + plh + 5.0, py0 - 5.0, direction=1)
            cad_line(msp, px0 - 6.0, py0 + plh * 0.5, px0 + plw + 6.0, py0 + plh * 0.5, layer="CENTERLINE")
            cad_cut_marker_horiz(msp, "B", px0 - 4.0, py0 + plh * 0.5, up=True)
            cad_cut_marker_horiz(msp, "B", px0 + plw + 4.0, py0 + plh * 0.5, up=True)
            cad_dim_h(msp, px0, px0 + plw, py0 + plh + 22.0, py0 + plh, f"{int(Lx)}")
            if (not is_open_fnd and not is_well_fnd) and Npx >= 2:
                cad_dim_h(msp, px0 + 0.5 * plw + pile_dx_s[0], px0 + 0.5 * plw + pile_dx_s[1], py0 + plh + 11.0, py0 + plh, f"{int(Sp_x)} C/C", h=1.80, style="AIC_DIM_SM")
            cad_dim_v(msp, py0, py0 + plh, px0 - 24.0, px0, f"{int(Wy)}", left=True)
            if (not is_open_fnd and not is_well_fnd) and Npy >= 2:
                cad_dim_v(msp, py0 + 0.5 * plh + pile_dy_s[0], py0 + 0.5 * plh + pile_dy_s[1], px0 - 12.0, px0, f"{int(Sp_y)} C/C", h=1.80, left=True, style="AIC_DIM_SM")
        else:
            # View 4 Reinf Plan: Bottom Mat (F1 & F2) + Top Mat (F3 & F4) + Side-Face Binders (F5) — 100% VALID CAD_LAYERS!
            cad_rect(msp, px0 + cov_sc * 0.85, py0 + cov_sc * 0.85, plw - 1.7 * cov_sc, plh - 1.7 * cov_sc, layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "F5", px0 - 12.0, py0 + plh * 0.82, px0 + cov_sc * 0.85, py0 + plh * 0.82, r=2.6)
            # Bottom L-L (F1)
            y_bar1 = py0 + plh * 0.28
            x_tr1 = px0 + plw * 0.30
            cad_pl(msp, [(px0 + cov_sc, y_bar1), (px0 + plw - cov_sc, y_bar1)], layer="REBAR_MAIN")
            cad_k185_dist_track_v(msp, x_tr1, py0 + cov_sc, py0 + plh - cov_sc)
            cad_k185_dist_callout(msp, "F1", x_tr1, y_bar1, px0 + plw + 13.0, y_bar1 + 3.0, r=2.6)
            # Bottom T-T (F2)
            x_bar2 = px0 + plw * 0.68
            y_tr2 = py0 + plh * 0.68
            cad_k185_thick_rep_bar(msp, x_bar2, py0 + cov_sc, py0 + plh - cov_sc, layer="REBAR_STIRRUP")
            cad_k185_dist_track(msp, y_tr2, [px0 + cov_sc, px0 + plw - cov_sc], end_arrow=True)
            cad_k185_dist_callout(msp, "F2", x_bar2, y_tr2, x_bar2 + 1.85, py0 + plh + 14.0, r=2.6)
            # Top L-L (F3) & Top T-T (F4)
            y_bar3 = py0 + plh * 0.52
            cad_pl(msp, [(px0 + cov_sc + 1.2, y_bar3), (px0 + plw - cov_sc - 1.2, y_bar3)], layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "F3", px0 + plw + 13.0, y_bar3, px0 + plw - cov_sc - 1.2, y_bar3, r=2.6)
            x_bar4 = px0 + plw * 0.45
            cad_pl(msp, [(x_bar4, py0 + cov_sc + 1.2), (x_bar4, py0 + plh - cov_sc - 1.2)], layer="REBAR_STIRRUP")
            cad_callout_bubble(msp, "F4", x_bar4, py0 - 9.0, x_bar4, py0 + cov_sc + 1.2, r=2.6)
        cad_title_underlined(msp, ptitle, f"(SCALE {scale_lbl})", px0 + plw * 0.5, py0 - 20.0, h=1.80)

    # --- VIEW 5A & 5B (CENTER-RIGHT): SCALED FOUNDATION DETAIL (BORED PILE / OPEN FOOTING / WELL STEINING) (#19) ---
    px_d, py_d = 468.0, 345.0
    if is_open_fnd:
        # Open/Raft Footing Detail honoring EXACT flat / sloped / stepped profile & scaled proportionally!
        sc_5a = min(76.0 / max(1.0, Lx), 56.0 / max(1.0, Dc))
        sc5_den = max(20, int(round((1.0 / max(1e-6, sc_5a)) / 5.0) * 5))
        w5, h5 = Lx * sc_5a, Dc * sc_5a
        tp5 = max(14.0, min(w5 * 0.45, float(spec["T_pier"]) * sc_5a))
        x5_0, y5_0 = px_d - 0.5 * w5, py_d + 12.0
        _y5e, _y5p, _ = _draw_footing_profile_and_mats_elev(
            msp, x5_0, y5_0, w5, h5, tp5, True, ftg_prof, edge_ratio, collar_mm * sc_5a, max(2.0, float(spec["cov_pcap"]) * sc_5a), n_sf
        )
        cad_rect(msp, px_d - 0.5 * tp5, y5_0 + h5, tp5, 62.0, layer="CONC_OUTLINE")
        cad_rect(msp, x5_0 - 2.5, y5_0 - 3.5, w5 + 5.0, 3.5, layer="CONC_HIDDEN")
        # Pier starter dowels (F7) + shaft ties + IS:2502 bar distribution ranges
        for sx5 in (-0.36, 0.36):
            xd5 = px_d + sx5 * tp5
            cad_pl(msp, [(xd5 + (8.0 if sx5 > 0 else -8.0), y5_0 + 4.0), (xd5, y5_0 + 4.0), (xd5, y5_0 + h5 + 58.0)], layer="REBAR_MAIN")
        for ks in range(5):
            yt5 = y5_0 + h5 + 10.0 + ks * 10.5
            cad_line(msp, px_d - 0.36 * tp5, yt5, px_d + 0.36 * tp5, yt5, layer="REBAR_STIRRUP")
        cad_bar_range(
            msp, (x5_0 + 3.0, y5_0 + 5.8), (x5_0 + w5 - 3.0, y5_0 + 5.8),
            rep_pt=(px_d, y5_0 + 5.8), label=f"F1 {_pb_s1['F1']['dia']}@{_pb_s1['F1']['spacing']}",
            mark=None, is_crossing=False, text_h=1.10, offset_dir="up",
        )
        cad_bar_range(
            msp, (px_d, y5_0 + h5 + 8.0), (px_d, y5_0 + h5 + 54.0),
            rep_pt=(px_d, y5_0 + h5 + 31.0), label=f"F7 {_pb_s1['F7']['dia']}@{_pb_s1['F7']['spacing']}",
            mark=None, is_crossing=True, text_h=1.08, offset_dir="left",
        )
        cad_callout_bubble(msp, "F1", x5_0 - 9.0, y5_0 + 3.0, x5_0 + 4.0, y5_0 + 3.0, r=2.6)
        cad_callout_bubble(msp, "F3", x5_0 + w5 + 9.0, _y5e + 4.0, x5_0 + w5 - 6.0, _y5e, r=2.6)
        cad_callout_bubble(msp, "F7", px_d + 0.5 * tp5 + 14.0, y5_0 + h5 + 32.0, px_d + 0.36 * tp5, y5_0 + h5 + 32.0, r=2.6)
        cad_title_underlined(msp, f"PIER {fp_kind.upper()} FOOTING STARTER DETAIL", f"({ftg_prof.upper()} · SCALE 1:{sc5_den})", px_d, py_d - 10.0, h=1.70)

        # View 5B: Section C-C — Scaled depth with VERTICAL depth dimension "D={Dc}mm" (NEVER horizontal! #19)
        scx, scy = 468.0, 212.0
        sc_5b = min(58.0 / max(1.0, Lx), 36.0 / max(1.0, Dc))
        bw5 = max(36.0, min(58.0, Lx * sc_5b))
        bh5 = max(18.0, min(36.0, Dc * sc_5b))
        cad_rect(msp, scx - 0.5 * bw5, scy - 0.5 * bh5, bw5, bh5, layer="CONC_OUTLINE")
        cad_rect(msp, scx - 0.5 * bw5 + 2.6, scy - 0.5 * bh5 + 2.6, bw5 - 5.2, bh5 - 5.2, layer="REBAR_MAIN")
        cad_line(msp, scx - 0.5 * bw5 + 2.6, scy, scx + 0.5 * bw5 - 2.6, scy, layer="REBAR_STIRRUP")
        cad_dim_v(msp, scy - 0.5 * bh5, scy + 0.5 * bh5, scx + 0.5 * bw5 + 12.0, scx + 0.5 * bw5, f"D={int(Dc)}mm", left=False, style="AIC_DIM_SM")
        cad_dim_h(msp, scx - 0.5 * bw5, scx + 0.5 * bw5, scy + 0.5 * bh5 + 10.0, scy + 0.5 * bh5, f"B={int(Lx)}mm", style="AIC_DIM_SM")
        cad_title_underlined(msp, "FOOTING MAT DETAIL (SEC C-C)", "(NOT TO SCALE / SCHEMATIC)", scx, scy - 0.5 * bh5 - 14.0, h=1.68)
    elif is_well_fnd:
        # Well Steining + 37° Cutting Curb + Well Cap Detail scaled to well_outer_d / well_inner_d
        sc_w5 = min(64.0 / max(1.0, well_od), 28.0 / max(1.0, Dc))
        scw_den = max(25, int(round((1.0 / max(1e-6, sc_w5)) / 5.0) * 5))
        wo5 = well_od * sc_w5
        wi5 = well_id * sc_w5
        wcap5 = min(78.0, max(wo5 + 8.0, Lx * sc_w5))
        hcap5 = max(14.0, min(32.0, Dc * sc_w5))
        curb5 = max(14.0, min(28.0, (wo5 - wi5) * 0.72))
        st5 = max(3.5, 0.5 * (wo5 - wi5))
        cad_pl(msp, [(px_d - 0.5 * wo5, py_d + 142.0), (px_d - 0.5 * wo5, py_d), (px_d + 0.5 * wo5, py_d), (px_d + 0.5 * wo5, py_d + 142.0)], layer="CONC_OUTLINE")
        cad_pl(msp, [(px_d - 0.5 * wo5 + 1.5, py_d), (px_d - 0.5 * wi5, py_d + curb5), (px_d - 0.5 * wi5, py_d + 142.0)], layer="CONC_HIDDEN")
        cad_pl(msp, [(px_d + 0.5 * wo5 - 1.5, py_d), (px_d + 0.5 * wi5, py_d + curb5), (px_d + 0.5 * wi5, py_d + 142.0)], layer="CONC_HIDDEN")
        cad_rect(msp, px_d - 0.5 * wcap5, py_d + 142.0, wcap5, hcap5, layer="CONC_OUTLINE")
        cad_jagged_break_line(msp, px_d - 0.5 * wo5 - 3.0, py_d + 72.0, px_d + 0.5 * wo5 + 3.0, py_d + 72.0, layer="CONC_OUTLINE")
        # Double-face verticals (WL1), hoops (WL2), curb diagonals (WL3)
        for xw_r in (px_d - 0.5 * wo5 + 0.22 * st5, px_d - 0.5 * wi5 - 0.22 * st5, px_d + 0.5 * wi5 + 0.22 * st5, px_d + 0.5 * wo5 - 0.22 * st5):
            cad_line(msp, xw_r, py_d + 6.0, xw_r, py_d + 142.0 + hcap5 - 3.0, layer="REBAR_MAIN")
        for yh_w in (38.0, 54.0, 90.0, 106.0, 122.0, 134.0):
            cad_line(msp, px_d - 0.5 * wo5 + 1.2, py_d + yh_w, px_d - 0.5 * wi5 - 1.2, py_d + yh_w, layer="REBAR_STIRRUP")
            cad_line(msp, px_d + 0.5 * wi5 + 1.2, py_d + yh_w, px_d + 0.5 * wo5 - 1.2, py_d + yh_w, layer="REBAR_STIRRUP")
        cad_bar_range(
            msp, (px_d, py_d + 36.0), (px_d, py_d + 136.0),
            rep_pt=(px_d, py_d + 90.0), label="WL2 12@150",
            mark=None, is_crossing=True, text_h=1.10, offset_dir="right",
        )
        # Curb inclined diagonal bars (WL3)
        cad_line(msp, px_d - 0.5 * wo5 + 1.5, py_d + 2.0, px_d - 0.5 * wi5 - 1.0, py_d + curb5, layer="REBAR_MAIN")
        cad_line(msp, px_d + 0.5 * wo5 - 1.5, py_d + 2.0, px_d + 0.5 * wi5 + 1.0, py_d + curb5, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "WL1", px_d - 0.5 * wo5 - 11.0, py_d + 104.0, px_d - 0.5 * wo5 + 0.22 * st5, py_d + 104.0, r=2.8)
        cad_callout_bubble(msp, "WL2", px_d + 0.5 * wo5 + 11.0, py_d + 106.0, px_d + 0.5 * wo5 - 1.2, py_d + 106.0, r=2.8)
        cad_callout_bubble(msp, "WL3", px_d + 0.5 * wo5 + 11.0, py_d + 14.0, px_d + 0.5 * wi5 + 2.0, py_d + curb5 * 0.65, r=2.8)
        cad_dim_v(msp, py_d, py_d + 142.0, px_d - 0.5 * wo5 - 13.0, px_d - 0.5 * wo5, f"Df={int(well_len)}", left=True, style="AIC_DIM_SM")
        cad_title_underlined(msp, f"WELL STEINING & CURB ({int(well_od)} DIA)", f"(SCALE 1:{scw_den})", px_d, py_d - 14.0, h=1.70)

        scx, scy = 468.0, 212.0
        scr = max(20.0, min(31.0, well_od * 0.0042))
        scr_i = scr * (well_id / max(1000.0, well_od))
        cad_circle(msp, scx, scy, r=scr, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr_i, layer="CONC_OUTLINE")
        cad_circle(msp, scx, scy, r=scr - 2.0, layer="REBAR_STIRRUP")
        cad_circle(msp, scx, scy, r=scr_i + 2.0, layer="REBAR_STIRRUP")
        for k in range(20):
            ang = k * 2.0 * math.pi / 20.0
            cad_dot(msp, scx + (scr - 3.1) * math.cos(ang), scy + (scr - 3.1) * math.sin(ang), r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, scx + (scr_i + 3.1) * math.cos(ang), scy + (scr_i + 3.1) * math.sin(ang), r=0.42, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "WL1", scx - scr - 11.0, scy, scx - (scr - 3.1), scy, r=2.8)
        cad_callout_bubble(msp, "WL2", scx + scr + 11.0, scy, scx + (scr - 2.0), scy, r=2.8)
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"O.D.{int(well_od)}/I.D.{int(well_id)}", style="AIC_DIM_SM")
        cad_title_underlined(msp, "SECTION C-C (WELL STEINING)", f"(STEINING {int(spec['well_stein'])}mm)", scx, scy - scr - 14.0, h=1.72)
    else:
        # Bored Pile Elevation & Sec C-C dynamically scaled to actual D_pile & L_pile (#19 + K-250 75mm embed & inward hooks!)
        sc_p5 = 1.0 / (50.0 if Dp >= 1400.0 else 40.0)
        sc_p5_den = int(round(1.0 / sc_p5))
        pw5 = max(20.0, min(48.0, Dp * sc_p5))
        cap5_w = min(76.0, pw5 + 28.0)
        cap5_h = max(24.0, min(42.0, Dc * sc_p5))
        anch5_h = min(cap5_h - 4.0, max(16.0, 1000.0 * sc_p5))
        embed5_mm = float(spec.get("pile_embed_mm") or 75.0)
        embed5_s = embed5_mm * sc_p5
        cad_rect(msp, px_d - 0.5 * pw5, py_d, pw5, 139.0 + embed5_s, layer="CONC_OUTLINE")
        cad_rect(msp, px_d - 0.5 * cap5_w, py_d + 139.0, cap5_w, cap5_h, layer="CONC_OUTLINE")
        cad_line(msp, px_d - 0.5 * pw5, py_d + 139.0 + embed5_s, px_d + 0.5 * pw5, py_d + 139.0 + embed5_s, layer="CONC_HIDDEN")
        cad_jagged_break_line(msp, px_d - 0.5 * pw5 - 3.0, py_d + 72.0, px_d + 0.5 * pw5 + 3.0, py_d + 72.0, layer="CONC_OUTLINE")
        # K-250: Inward-bent >= 12d starter hooks in View 5A + 75mm pile embedment callout!
        b_in = max(2.2, (0.5 * Dp - float(spec["cov_pile"]) - 15.0) * sc_p5)
        hook5_in = min(b_in * 0.82, max(4.0, 12.0 * float(spec["d_pile_vert"]) * sc_p5))
        cad_pl(msp, [(px_d - b_in, py_d + 4.0), (px_d - b_in, py_d + 139.0 + anch5_h), (px_d - b_in + hook5_in, py_d + 139.0 + anch5_h)], layer="REBAR_MAIN")
        cad_pl(msp, [(px_d + b_in, py_d + 4.0), (px_d + b_in, py_d + 139.0 + anch5_h), (px_d + b_in - hook5_in, py_d + 139.0 + anch5_h)], layer="REBAR_MAIN")
        cad_leader_arrow(msp, px_d - 0.5 * pw5, py_d + 139.0 + embed5_s, px_d - 0.5 * cap5_w - 6.0, py_d + 137.0, px_d - 0.5 * cap5_w - 10.0, [f"{int(embed5_mm)}mm PILE EMBED.", "INTO CAP"], h=1.20)
        for y_sp in (116.0, 121.0, 126.0, 131.0, 136.0, 34.0, 48.0, 62.0, 82.0, 96.0, 108.0, 7.0, 12.0, 17.0, 22.0):
            cad_line(msp, px_d - b_in, py_d + y_sp, px_d + b_in, py_d + y_sp, layer="REBAR_STIRRUP")
        cad_bar_range(
            msp, (px_d, py_d + 114.0), (px_d, py_d + 138.0),
            rep_pt=(px_d, py_d + 126.0), label=f"PP2a {_pb_s1['PP2a']['dia']}@{_pb_s1['PP2a']['spacing']}",
            mark=None, is_crossing=True, text_h=1.08, offset_dir="left",
        )
        cad_bar_range(
            msp, (px_d, py_d + 28.0), (px_d, py_d + 110.0),
            rep_pt=(px_d, py_d + 66.0), label=f"PP2b {_pb_s1['PP2b']['dia']}@{_pb_s1['PP2b']['spacing']}",
            mark=None, is_crossing=True, text_h=1.08, offset_dir="left",
        )
        cad_k185_dist_callout(msp, "PP2a", px_d, py_d + 126.0, px_d + 0.5 * pw5 + 15.0, py_d + 126.0, r=2.9)
        cad_k185_dist_callout(msp, "PP2b", px_d, py_d + 66.0, px_d + 0.5 * pw5 + 15.0, py_d + 66.0, r=2.9)
        cad_k185_dist_track_v(msp, px_d, py_d + 4.0, py_d + 24.0)
        cad_k185_dist_callout(msp, "PP2a", px_d, py_d + 14.0, px_d + 0.5 * pw5 + 15.0, py_d + 14.0, r=2.9)
        cad_callout_bubble(msp, "PP1", px_d - 0.5 * pw5 - 12.0, py_d + 94.0, px_d - b_in, py_d + 94.0, r=2.8)
        cad_dim_v(msp, py_d, py_d + 139.0, px_d - 0.5 * pw5 - 16.0, px_d - 0.5 * pw5, f"L={int(L_pile)}", left=True, style="AIC_DIM_SM")
        cad_dim_v(msp, py_d + 139.0, py_d + 139.0 + anch5_h, px_d + 0.5 * cap5_w + 8.0, px_d + b_in, "1000", left=False, style="AIC_DIM_SM")
        cad_title_underlined(msp, f"R/F DETAILS OF {int(Dp)} DIA PIER PILE", f"(L={int(L_pile)}mm · SCALE 1:{sc_p5_den})", px_d, py_d - 14.0, h=1.75)

        scx, scy = 468.0, 212.0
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
            cad_dot(msp, scx + r_dot * math.cos(ang), scy + r_dot * math.sin(ang), r=0.42, layer="REBAR_MAIN")
        cad_callout_bubble(msp, "PP1", scx - scr - 12.0, scy, scx - (scr - 3.6), scy, r=2.8)
        cad_callout_bubble(msp, "PP2", scx + scr + 13.0, scy, scx + (scr - 2.4), scy, r=2.8)
        cad_dim_h(msp, scx - scr, scx + scr, scy + scr + 10.0, scy + scr, f"{int(Dp)} DIA ({n_p_bars}-{d_p_bars} DIA)")
        cad_title_underlined(msp, "SECTION C-C (PIER BORED PILE)", f"(SCALE 1:{sc_cc_den})", scx, scy - scr - 14.0, h=1.72)

    # --- RIGHT SIDE: MODE-SPECIFIC SCHEDULE & GENERAL NOTES (#14 + v6.93.0 Stem-Governed W_TT Note!) ---
    p_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["pcap_bars"].items()]
    if is_open_fnd:
        sched_title = "PIER OPEN FOOTING / RAFT SCHEDULE (F1..F7)"
        gen_notes = [
            f"GENERAL NOTES (PIER {fp_kind.upper()} FOOTING — {ftg_prof.upper()}):",
            f"1. CONCRETE GRADE: FOOTING / PIER = M{spec['fck']}; PCC = M15 (100-150mm).",
            f"2. STEEL: {spec['grade_steel']} · COVER: FOOTING {int(spec['cov_pcap'])}mm, PIER {int(spec['cov_pier'])}mm.",
            "3. BOND LENGTH = 40D · LAP = 72D (STAGGERED, MAX 50% AT ONE SECTION).",
            "4. TOP MAT FOLLOWS SLOPED/STEPPED FOOTING PROFILE; STARTERS (F7) SET PRIOR TO POUR.",
        ]
    elif is_well_fnd:
        sched_title = "PIER WELL CAISSON & CAP SCHEDULE (F1..F6, WL1..WL3)"
        gen_notes = [
            "GENERAL NOTES (PIER WELL CAISSON & WELL CAP):",
            f"1. CONCRETE GRADE: WELL STEINING / CURB / CAP = M{spec['fck']}; PLUG = M20.",
            f"2. STEEL: {spec['grade_steel']} · COVER: WELL STEINING {int(spec['cov_pile'])}mm, CAP {int(spec['cov_pcap'])}mm.",
            "3. WELL CURB BEVEL = 37 DEG WITH CUTTING EDGE SHOE; DOUBLE-FACE STEINING REINF.",
            "4. PIER STARTER BARS LEFT IN POSITION WHILE CASTING WELL CAP.",
        ]
    else:
        sched_title = "PIER PILE & PILE CAP SCHEDULE (F1..F6, PP1/PP2)"
        gen_notes = [
            "GENERAL NOTES (PIER PILE & PILE CAP — IRC:78 / IS:2911):",
            f"1. CONCRETE GRADE: PILE / PILE CAP / PIER = M{spec['fck']}; PCC = M15 (100mm).",
            f"2. STEEL: {spec['grade_steel']} · COVER: PILE {int(spec['cov_pile'])}mm, CAP {int(spec['cov_pcap'])}mm (IRC:112 TBL 14.2).",
            "3. BOND LENGTH = 40D · LAP = 72D (STAGGERED, MAX 50% AT ONE SECTION).",
            "4. PIER STARTER BARS LEFT IN POSITION WHILE CASTING PILE CAP.",
            f"5. PILE HEAD EMBEDMENT INTO CAP = {int(spec.get('pile_embed_mm') or 75)}mm (IS:2911 CL. 6.12.7); HOOKS BENT INWARD >=12D.",
        ]
        if spec.get("stem_governed_pcap_tt"):
            gen_notes.append(f"6. CAP WIDTH W_TT ({int(Wy)}mm) GOVERNED BY PIER STEM WIDTH (W_PIER+600mm > 150mm OVERHANG).")
    row_h_s1 = min(22.0, max(14.0, (574.0 - 17.0 - 60.0 - len(gen_notes) * 8.4 - 16.0) / max(1, len(p_rows))))
    y_after = _draw_schedule_table(msp, 558.0, 574.0, [18.0, 16.0, 78.0, 148.0], sched_title, p_rows, row_h=row_h_s1)
    for i, ln in enumerate(gen_notes):
        cad_text(msp, ln, 558.0, y_after - 10.0 - i * 8.4, h=1.62 if i == 0 else 1.38, layer="TEXT_TITLE" if i == 0 else "TEXT_NOTE")

    enforce_cad_dxf_standards(doc)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_sheet_02_wall_pier_and_cap(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    reg = build_pile_pier_bar_registry(spec)
    pt = str(spec.get("pier_type") or "wall").lower()
    cw = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    cap_prof = str(spec.get("pier_cap_profile") or "chamfered").lower()
    Tp, Wpc, Hpc, Hp = float(spec["T_pier"]), float(spec["W_piercap_LL"]), float(spec["H_piercap"]), float(spec["H_pier"])
    cap_step_mm = float(spec.get("cap_step_mm") or 0.0)
    is_stepped = bool(spec.get("is_stepped_cap") or cap_step_mm > 10.0)
    step_side = str(spec.get("step_side") or "left").strip().lower()
    ped_hl_mm = float(spec.get("ped_h_left_mm") or spec["ped_H"])
    ped_hr_mm = float(spec.get("ped_h_right_mm") or spec["ped_H"])
    seat_l_rl = spec.get("seat_left_rl_m")
    seat_r_rl = spec.get("seat_right_rl_m")
    cap_legs = int(spec.get("cap_stirrup_legs") or 6)

    # Compute exact snapped metric scales up front so EVERY view title & the Title Block are 100% honest!
    Hpc_max = Hpc + (cap_step_mm if is_stepped else 0.0)
    sc_c = min(0.052, 68.0 / max(1.0, Hpc_max + max(ped_hl_mm, ped_hr_mm))) if is_stepped else min(0.052, 108.0 / max(1.0, Wpc))
    sc_c_den = _snap_pp_scale_den(sc_c, min_den=20, max_den=60)
    sc_t = min(215.0 / max(1000.0, float(spec["W_pier_tot"])), (36.0 if is_stepped else 32.0) / max(300.0, Hpc_max))
    sc_t_den = _snap_pp_scale_den(sc_t, min_den=25, max_den=150)
    W_plan_stem = float(spec.get("W_pier_stem") or spec["W_pier_tot"]) if pt == "hammer" else float(spec["W_pier_tot"])
    sc_st = min(210.0 / max(1500.0, W_plan_stem), 36.0 / max(500.0, Tp))
    sc_st_den = _snap_pp_scale_den(sc_st, min_den=25, max_den=150)

    dwg_pfx = str(spec.get("dwg_prefix") or "AIC").strip().rstrip("/")
    pier_code = str(spec.get("pier_tpl_id") or ("PY-01" if pt == "pylon" else ("CR-01" if pt == "circ" else ("MC-01" if pt == "multi" else ("HH-01" if pt == "hammer" else "PR-01")))))
    dwg_no_sh2 = f"{dwg_pfx}/{pier_code}{'-ST' if is_stepped else ''}/SH-02"

    pier_hdr = (
        f"PYLON TWIN-TOWER PIER ({int(spec['T_pier'])}x{int(spec['W_pier_tot'])}mm)" if pt == "pylon"
        else (f"MULTI-COLUMN ({int(spec.get('pier_n_cols') or 2)}x{int(spec['T_pier'])} DIA) PIER" if pt == "multi"
              else (f"HAMMERHEAD PIER ({int(spec['T_pier'])}x{int(spec.get('W_pier_stem') or spec['W_pier_tot'])}mm)" if pt == "hammer"
                    else (f"CIRCULAR COLUMN PIER ({int(spec['T_pier'])} DIA)" if pt == "circ"
                          else f"WALL-TYPE PIER ({cw.upper()} CUTWATERS)")))
    )
    draw_a1_border_and_titleblock(
        msp,
        title=f"{pier_hdr} & {'STEPPED ' if is_stepped else ''}{cap_prof.upper()} PIER CAP — REINFORCEMENT",
        subtitle=f"PIER {int(spec['T_pier'])}x{int(spec['W_pier_tot'])}mm · {cap_prof.upper()} CAP {int(spec['W_piercap_LL'])}x{int(spec['H_piercap'])}mm · {spec['n_girders']} PEDESTALS",
        dwg_no=dwg_no_sh2,
        scale_txt=f"1:{sc_c_den} / 1:{sc_t_den} / 1:{sc_st_den} / 1:20",
        sheet_meta=f"3D-SYNCED {pier_hdr} + {cap_legs}-LEG CAP STIRRUPS · COV={int(spec['cov_pier'])}mm · TOTAL PIER STEEL = {reg['total_steel_kg_per_pier']:,.1f} kg",
        project_title=f"3D-SYNCED PIER SUBSTRUCTURE — {pier_hdr}",
    )

    # --- VIEW 1 (TOP-LEFT): 3D-SYNCED PIER CAP CROSS-SECTION (L-L: FLAT / CURVED / CHAMFERED / K-249 STEPPED-SEAT!) ---
    cx, y0 = 132.0, 412.0
    tp_s, wpc_s, hpc_s = Tp * sc_c, Wpc * sc_c, Hpc * sc_c
    hb_s = float(spec["H_piercap_bevel"]) * sc_c
    step_s = (cap_step_mm * sc_c) if is_stepped else 0.0
    y_top_l = y0 + hpc_s + (step_s if (is_stepped and step_side == "left") else 0.0)
    y_top_r = y0 + hpc_s + (step_s if (is_stepped and step_side == "right") else 0.0)
    y_top_hi = max(y_top_l, y_top_r)
    cad_rect(msp, cx - tp_s * 0.5, y0 - 38.0, tp_s, 38.0, layer="CONC_OUTLINE")
    if is_stepped:
        # K-249 True L-Stepped Transition Pier Cap Concrete Polygon (clean vertical riser at centerline!)
        top_edge_pts = [(cx + wpc_s * 0.5, y_top_r), (cx, y_top_r), (cx, y_top_l), (cx - wpc_s * 0.5, y_top_l)]
        if cap_prof == "flat":
            cap_poly = [(cx - wpc_s * 0.5, y0), (cx + wpc_s * 0.5, y0)] + top_edge_pts
        elif cap_prof == "curved":
            r_arc = [(cx + tp_s * 0.5 + (wpc_s * 0.5 - tp_s * 0.5) * (1.0 - math.cos(k * 0.5 * math.pi / 8.0)), y0 + hb_s * math.sin(k * 0.5 * math.pi / 8.0)) for k in range(9)]
            l_arc = [(cx - tp_s * 0.5 - (wpc_s * 0.5 - tp_s * 0.5) * (1.0 - math.cos((8 - k) * 0.5 * math.pi / 8.0)), y0 + hb_s * math.sin((8 - k) * 0.5 * math.pi / 8.0)) for k in range(9)]
            cap_poly = [(cx - tp_s * 0.5, y0)] + r_arc + top_edge_pts + l_arc
        else:
            cap_poly = [(cx - tp_s * 0.5, y0), (cx + tp_s * 0.5, y0), (cx + wpc_s * 0.5, y0 + hb_s)] + top_edge_pts + [(cx - wpc_s * 0.5, y0 + hb_s)]
        cad_pl(msp, cap_poly, layer="CONC_OUTLINE", close=True)
        cad_line(msp, cx, y0 - 42.0, cx, y_top_hi + max(ped_hl_mm, ped_hr_mm) * sc_c + 6.0, layer="CENTERLINE")

        # Two distinct pedestals: Left on Left bench (ped_h_left_mm), Right on Right bench (ped_h_right_mm)
        ped_w_half = min(wpc_s * 0.36, max(10.0, float(spec["ped_L_LL"]) * sc_c * 0.44))
        ped_hl_s = max(4.0, ped_hl_mm * sc_c)
        ped_hr_s = max(4.0, ped_hr_mm * sc_c)
        xl_ped = cx - 0.27 * wpc_s
        xr_ped = cx + 0.27 * wpc_s
        cad_rect(msp, xl_ped - 0.5 * ped_w_half, y_top_l, ped_w_half, ped_hl_s, layer="CONC_OUTLINE")
        cad_rect(msp, xr_ped - 0.5 * ped_w_half, y_top_r, ped_w_half, ped_hr_s, layer="CONC_OUTLINE")

        # Dual-height closed stirrups C4A (raised bench) & C4B (lower bench)
        y_st_b = y0 + 2.5
        y_st_l = y_top_l - 2.5
        y_st_r = y_top_r - 2.5
        y_st_lo = min(y_st_l, y_st_r)
        y_st_hi = max(y_st_l, y_st_r)
        xl_st = cx - wpc_s * 0.5 + 2.5
        xr_st = cx + wpc_s * 0.5 - 2.5
        if step_side == "left":
            st_hi = [(cx - tp_s * 0.5 + 2.5, y_st_b), (cx - 1.5, y_st_b), (cx - 1.5, y_st_l), (xl_st, y_st_l), (xl_st, y0 + hb_s)]
            st_lo = [(cx + 1.5, y_st_b), (cx + tp_s * 0.5 - 2.5, y_st_b), (xr_st, y0 + hb_s), (xr_st, y_st_r), (cx + 1.5, y_st_r)]
            x_hng_in = cx - max(5.5, tp_s * 0.26)
            st_c9 = [(x_hng_in, y_st_b + 0.8), (cx - 2.2, y_st_b + 0.8), (cx - 2.2, y_st_l - 0.8), (x_hng_in, y_st_l - 0.8)]
            # C1B lower bench top bar extending Ld past step riser into raised bench!
            x_ld_ext = max(xl_st + 2.5, cx - max(10.0, wpc_s * 0.24))
            cad_pl(msp, [(x_ld_ext, y_st_lo - 1.2), (xr_st - 1.0, y_st_lo - 1.2)], layer="REBAR_MAIN")
            # C10 horizontal U-bars along step riser face anchored into raised bench!
            for f_u in (0.30, 0.68):
                yu = y_st_lo + f_u * max(3.5, y_st_hi - y_st_lo)
                cad_pl(msp, [(x_ld_ext, yu - 1.0), (cx - 2.4, yu - 1.0), (cx - 2.4, yu + 1.0), (x_ld_ext, yu + 1.0)], layer="REBAR_STIRRUP")
        else:
            st_hi = [(cx + 1.5, y_st_b), (cx + tp_s * 0.5 - 2.5, y_st_b), (xr_st, y0 + hb_s), (xr_st, y_st_r), (cx + 1.5, y_st_r)]
            st_lo = [(cx - tp_s * 0.5 + 2.5, y_st_b), (cx - 1.5, y_st_b), (cx - 1.5, y_st_l), (xl_st, y_st_l), (xl_st, y0 + hb_s)]
            x_hng_in = cx + max(5.5, tp_s * 0.26)
            st_c9 = [(cx + 2.2, y_st_b + 0.8), (x_hng_in, y_st_b + 0.8), (x_hng_in, y_st_r - 0.8), (cx + 2.2, y_st_r - 0.8)]
            x_ld_ext = min(xr_st - 2.5, cx + max(10.0, wpc_s * 0.24))
            cad_pl(msp, [(xl_st + 1.0, y_st_lo - 1.2), (x_ld_ext, y_st_lo - 1.2)], layer="REBAR_MAIN")
            for f_u in (0.30, 0.68):
                yu = y_st_lo + f_u * max(3.5, y_st_hi - y_st_lo)
                cad_pl(msp, [(x_ld_ext, yu - 1.0), (cx + 2.4, yu - 1.0), (cx + 2.4, yu + 1.0), (x_ld_ext, yu + 1.0)], layer="REBAR_STIRRUP")
        cad_pl(msp, st_hi, layer="REBAR_STIRRUP", close=True)
        cad_pl(msp, st_lo, layer="REBAR_STIRRUP", close=True)
        cad_pl(msp, st_c9, layer="REBAR_STIRRUP", close=True)
        # Inner stirrup legs inside raised & lower halves when >= 4L
        if cap_legs >= 4:
            x_mid_l = 0.5 * (cx - tp_s * 0.5 + 2.5 + cx - 1.5)
            x_mid_r = 0.5 * (cx + 1.5 + cx + tp_s * 0.5 - 2.5)
            cad_line(msp, x_mid_l, y_st_b + 0.3, x_mid_l, y_st_l - 0.3, layer="REBAR_STIRRUP")
            cad_line(msp, x_mid_r, y_st_b + 0.3, x_mid_r, y_st_r - 0.3, layer="REBAR_STIRRUP")
        # Split top flexural bar dots PC1A (raised bench), PC1B (lower bench), PC2 (Top L2 over-pier hogging) + bottom PC3 + side PC5 dots (r <= 0.45!)
        n_pc1a = max(2, min(14, int(spec["cap_bars"]["PC1A"]["count"])))
        n_pc1b = max(2, min(14, int(spec["cap_bars"]["PC1B"]["count"])))
        n_pc2 = max(2, min(12, int(spec["cap_bars"]["PC2"]["count"])))
        n_pc3 = max(2, min(14, int(spec["cap_bars"]["PC3"]["count"])))
        hi_x0, hi_x1 = (xl_st + 2.0, cx - 3.5) if step_side == "left" else (cx + 3.5, xr_st - 2.0)
        lo_x0, lo_x1 = (cx + 3.5, xr_st - 2.0) if step_side == "left" else (xl_st + 2.0, cx - 3.5)
        for k in range(n_pc1a):
            cad_dot(msp, hi_x0 + k * (hi_x1 - hi_x0) / max(1, n_pc1a - 1), y_st_hi - 1.5, r=0.42, layer="REBAR_MAIN")
        for k in range(min(n_pc2, 8)):
            cad_dot(msp, hi_x0 + 1.0 + k * max(2.0, hi_x1 - hi_x0 - 2.0) / max(1, min(n_pc2, 8) - 1), y_st_hi - 3.5, r=0.42, layer="REBAR_MAIN")
        for k in range(n_pc1b):
            cad_dot(msp, lo_x0 + k * (lo_x1 - lo_x0) / max(1, n_pc1b - 1), y_st_lo - 1.5, r=0.42, layer="REBAR_MAIN")
        c2_span_w = wpc_s if cap_prof == "flat" else tp_s
        for k in range(n_pc3):
            cad_dot(msp, cx - c2_span_w * 0.5 + 4.5 + k * (c2_span_w - 9.0) / max(1, n_pc3 - 1), y0 + 4.2, r=0.42, layer="REBAR_MAIN")
        for f_sk in (0.35, 0.70):
            cad_dot(msp, xl_st + 1.5, y0 + hb_s + f_sk * max(2.0, y_st_l - (y0 + hb_s)), r=0.40, layer="REBAR_MAIN")
            cad_dot(msp, xr_st - 1.5, y0 + hb_s + f_sk * max(2.0, y_st_r - (y0 + hb_s)), r=0.40, layer="REBAR_MAIN")
        # Pier shaft vertical bars (P1) anchored strictly inside each half's top bench + Top Anti-Bursting Grid (P7) when wall/rect!
        cad_pl(msp, [(cx - tp_s * 0.5 + 2.5, y0 - 36.0), (cx - tp_s * 0.5 + 2.5, y_top_l - 6.0), (cx - tp_s * 0.5 + 11.5, y_top_l - 6.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(cx + tp_s * 0.5 - 2.5, y0 - 36.0), (cx + tp_s * 0.5 - 2.5, y_top_r - 6.0), (cx + tp_s * 0.5 - 11.5, y_top_r - 6.0)], layer="REBAR_MAIN")
        if "P7" in spec["pier_bars"]:
            for y_g7 in (y0 - 3.5, y0 - 6.0, y0 - 8.5):
                cad_line(msp, cx - tp_s * 0.5 + 2.5, y_g7, cx + tp_s * 0.5 - 2.5, y_g7, layer="REBAR_MESH")
        # Vertical dimensions: Left height, Right height, explicit STEP dimension, and LEFT/RIGHT SEAT RL labels!
        cad_dim_v(msp, y0, y_top_l, cx - wpc_s * 0.5 - 14.0, cx - wpc_s * 0.5, f"{int(Hpc + (cap_step_mm if step_side == 'left' else 0.0))}", left=True)
        cad_dim_v(msp, min(y_top_l, y_top_r), max(y_top_l, y_top_r), cx - wpc_s * 0.5 - 26.0, cx, f"STEP={int(cap_step_mm)}", left=True, style="AIC_DIM_SM")
        cad_dim_h(msp, cx - wpc_s * 0.5, cx + wpc_s * 0.5, y_top_hi + max(ped_hl_s, ped_hr_s) + 14.0, y_top_hi, f"STEPPED CAP = {int(Wpc)}")
        cad_dim_h(msp, cx - tp_s * 0.5, cx + tp_s * 0.5, y0 - 48.0, y0 - 38.0, f"PIER = {int(Tp)}")
        lbl_sl = f"LEFT SEAT RL {seat_l_rl:.3f}" if seat_l_rl is not None else f"LEFT SEAT (PED {int(ped_hl_mm)})"
        lbl_sr = f"RIGHT SEAT RL {seat_r_rl:.3f}" if seat_r_rl is not None else f"RIGHT SEAT (PED {int(ped_hr_mm)})"
        cad_text(msp, lbl_sl, xl_ped, y_top_l + ped_hl_s + 2.8, h=1.12, layer="TEXT_TITLE", align=TextEntityAlignment.BOTTOM_CENTER)
        cad_text(msp, lbl_sr, xr_ped, y_top_r + ped_hr_s + 2.8, h=1.12, layer="TEXT_TITLE", align=TextEntityAlignment.BOTTOM_CENTER)
        xr_bub = cx + wpc_s * 0.5 + 18.0
        xl_bub = cx - wpc_s * 0.5 - 18.0
        _b_pc1a = spec["cap_bars"]["PC1A"]
        _b_pc1b = spec["cap_bars"]["PC1B"]
        _b_pc2 = spec["cap_bars"]["PC2"]
        _b_pc4a = spec["cap_bars"]["PC4A"]
        _b_pc8 = spec["cap_bars"]["PC8"]
        y_r0 = max(y_st_hi + 6.0, y0 + 42.0)
        cad_callout_bubble(msp, "PC1A", xr_bub, y_r0, 0.5 * (hi_x0 + hi_x1), y_st_hi - 1.5, r=2.8, suffix=f"{_b_pc1a['count']}-{_b_pc1a['dia']}DIA")
        cad_callout_bubble(msp, "PC1B", xr_bub, y_r0 - 7.5, 0.5 * (lo_x0 + lo_x1), y_st_lo - 1.5, r=2.8, suffix=f"{_b_pc1b['count']}-{_b_pc1b['dia']}DIA")
        cad_callout_bubble(msp, "PC8", xr_bub, y_r0 - 15.0, cx + (-2.2 if step_side == "left" else 2.2), 0.5 * (y_st_lo + y_st_hi), r=2.7, suffix=f"{_b_pc8['dia']}@{_b_pc8['spacing']}")
        cad_callout_bubble(msp, "PC9", xr_bub, y_r0 - 22.5, cx + (-2.4 if step_side == "left" else 2.4), y_st_lo + 0.30 * max(3.5, y_st_hi - y_st_lo), r=2.7)
        cad_callout_bubble(msp, "PC4B", xr_bub, y_r0 - 30.0, xr_st if step_side == "left" else xl_st, y0 + hb_s + 2.0, r=2.8)
        cad_callout_bubble(msp, "PC3", xr_bub, y_r0 - 37.5, cx + tp_s * 0.5 - 4.5, y0 + 4.2, r=2.7)
        cad_callout_bubble(msp, "PC2", xl_bub, y_st_hi + 3.0, hi_x0 + 2.0, y_st_hi - 3.5, r=2.7, suffix=f"{_b_pc2['count']}-{_b_pc2['dia']}DIA")
        cad_callout_bubble(msp, "PC4A", xl_bub, y_st_hi - 5.5, xl_st if step_side == "left" else xr_st, y_st_hi - 5.0, r=2.8)
        cad_callout_bubble(msp, "P1", cx - tp_s * 0.5 - 18.0, y0 - 17.0, cx - tp_s * 0.5 + 2.5, y0 - 17.0, r=2.7)
        if "P7" in spec["pier_bars"]:
            cad_callout_bubble(msp, "P7", cx - tp_s * 0.5 - 18.0, y0 - 26.0, cx - tp_s * 0.5 + 4.0, y0 - 6.0, r=2.7)
        cad_title_underlined(msp, f"STEPPED-SEAT PIER CAP SECTION L-L (+{int(cap_step_mm)}mm {step_side.upper()})", f"({cap_legs}L PC4A/PC4B {_b_pc4a['dia']} DIA @ {_b_pc4a['spacing']} + PC8/PC9 · SCALE 1:{sc_c_den})", cx, y0 - 60.0, h=1.80)
    else:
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
        inner_leg_xs = (
            (-tp_s * 0.40, -tp_s * 0.14, tp_s * 0.14, tp_s * 0.40)
            if cap_legs >= 6
            else ((-tp_s * 0.24, tp_s * 0.24) if cap_legs >= 4 else ())
        )
        for lx_s in inner_leg_xs:
            cad_line(msp, cx + lx_s, y_st_b + 0.25, cx + lx_s, y_st_t - 0.25, layer="REBAR_STIRRUP")
        # Top L1 (PC1), Top L2 Hogging (PC2), Bottom Soffit (PC3), and Side Skin (PC5) synced to live cap_bars (r <= 0.45!)
        n_pc1 = max(2, min(24, int(spec["cap_bars"]["PC1"]["count"])))
        n_pc2 = max(2, min(16, int(spec["cap_bars"]["PC2"]["count"])))
        n_pc3 = max(2, min(20, int(spec["cap_bars"]["PC3"]["count"])))
        for k in range(n_pc1):
            cad_dot(msp, cx - wpc_s * 0.5 + 4.5 + k * (wpc_s - 9.0) / max(1, n_pc1 - 1), y0 + hpc_s - 4.0, r=0.42, layer="REBAR_MAIN")
        for k in range(n_pc2):
            cad_dot(msp, cx - wpc_s * 0.42 + 4.0 + k * (wpc_s * 0.84 - 8.0) / max(1, n_pc2 - 1), y0 + hpc_s - 6.2, r=0.42, layer="REBAR_MAIN")
        c2_span_w = wpc_s if cap_prof == "flat" else tp_s
        for k in range(n_pc3):
            cad_dot(msp, cx - c2_span_w * 0.5 + 4.5 + k * (c2_span_w - 9.0) / max(1, n_pc3 - 1), y0 + 4.2, r=0.42, layer="REBAR_MAIN")
        # Side/bevel/curved face skin longitudinal bars (PC5: strictly INSIDE active stirrup profile!)
        c3_pts_r = []
        if cap_prof == "flat":
            xv = wpc_s * 0.5 - 4.2
            for k_s in range(5):
                yv = (y_st_b + 3.2) + k_s * ((y_st_t - 3.2) - (y_st_b + 3.2)) / 4.0
                cad_dot(msp, cx - xv, yv, r=0.40, layer="REBAR_MAIN")
                cad_dot(msp, cx + xv, yv, r=0.40, layer="REBAR_MAIN")
                c3_pts_r.append((cx + xv, yv))
        elif cap_prof == "curved":
            for k_a in (2, 4, 6):
                th = k_a * 0.5 * math.pi / 8.0
                xb = (tp_s * 0.5 - 2.5) + ((wpc_s * 0.5 - 2.5) - (tp_s * 0.5 - 2.5)) * (1.0 - math.cos(th)) - 1.7
                yb = (y0 + 2.5) + (hb_s - 0.8) * math.sin(th) + 1.5
                cad_dot(msp, cx - xb, yb, r=0.40, layer="REBAR_MAIN")
                cad_dot(msp, cx + xb, yb, r=0.40, layer="REBAR_MAIN")
                c3_pts_r.append((cx + xb, yb))
            for f_vs in (0.35, 0.72):
                xv = wpc_s * 0.5 - 4.2
                yv = (y0 + hb_s) + f_vs * (y_st_t - (y0 + hb_s))
                cad_dot(msp, cx - xv, yv, r=0.40, layer="REBAR_MAIN")
                cad_dot(msp, cx + xv, yv, r=0.40, layer="REBAR_MAIN")
        else:
            for f_bv in (0.28, 0.58, 0.88):
                xb = (tp_s * 0.5 - 2.5) + f_bv * ((wpc_s * 0.5 - 2.5) - (tp_s * 0.5 - 2.5)) - 2.0
                yb = y_st_b + f_bv * ((y0 + hb_s) - y_st_b) + 1.3
                cad_dot(msp, cx - xb, yb, r=0.40, layer="REBAR_MAIN")
                cad_dot(msp, cx + xb, yb, r=0.40, layer="REBAR_MAIN")
                c3_pts_r.append((cx + xb, yb))
            for f_vs in (0.32, 0.68):
                xv = wpc_s * 0.5 - 4.2
                yv = (y0 + hb_s) + f_vs * (y_st_t - (y0 + hb_s))
                cad_dot(msp, cx - xv, yv, r=0.40, layer="REBAR_MAIN")
                cad_dot(msp, cx + xv, yv, r=0.40, layer="REBAR_MAIN")
        # Pier shaft vertical bars (P1) cleanly hooked 90-deg INWARD + Anti-Bursting Grid (P7) when wall/rect!
        cad_pl(msp, [(cx - tp_s * 0.5 + 2.5, y0 - 36.0), (cx - tp_s * 0.5 + 2.5, y0 + hpc_s - 6.0), (cx - tp_s * 0.5 + 11.5, y0 + hpc_s - 6.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(cx + tp_s * 0.5 - 2.5, y0 - 36.0), (cx + tp_s * 0.5 - 2.5, y0 + hpc_s - 6.0), (cx + tp_s * 0.5 - 11.5, y0 + hpc_s - 6.0)], layer="REBAR_MAIN")
        if "P7" in spec["pier_bars"]:
            for y_g7 in (y0 - 3.5, y0 - 6.0, y0 - 8.5):
                cad_line(msp, cx - tp_s * 0.5 + 2.5, y_g7, cx + tp_s * 0.5 - 2.5, y_g7, layer="REBAR_MESH")
        cad_dim_v(msp, y0, y0 + hpc_s, cx - wpc_s * 0.5 - 14.0, cx - wpc_s * 0.5, f"{int(Hpc)}", left=True)
        cad_dim_h(msp, cx - wpc_s * 0.5, cx + wpc_s * 0.5, y0 + hpc_s + float(spec["ped_H"]) * sc_c + 12.0, y0 + hpc_s, f"PIER CAP = {int(Wpc)}")
        cad_dim_h(msp, cx - tp_s * 0.5, cx + tp_s * 0.5, y0 - 48.0, y0 - 38.0, f"PIER = {int(Tp)}")
        xr_bub = cx + wpc_s * 0.5 + 18.0
        _b_pc1 = spec["cap_bars"]["PC1"]
        _b_pc2 = spec["cap_bars"]["PC2"]
        _b_pc3 = spec["cap_bars"]["PC3"]
        _b_pc4 = spec["cap_bars"]["PC4"]
        y_top_slot = max(y0 + hpc_s + 5.0, y0 + 36.0)
        cad_callout_bubble(msp, "PC1", xr_bub, y_top_slot, cx + wpc_s * 0.5 - 4.5, y0 + hpc_s - 4.0, r=2.7, suffix=f"{_b_pc1['count']}-{_b_pc1['dia']}DIA")
        cad_callout_bubble(msp, "PC2", xr_bub, y_top_slot - 7.8, cx + wpc_s * 0.42 - 4.0, y0 + hpc_s - 6.2, r=2.7, suffix=f"{_b_pc2['count']}-{_b_pc2['dia']}DIA")
        cad_callout_bubble(msp, "PC4", xr_bub, y_top_slot - 15.6, cx + wpc_s * 0.5 - 2.5, y0 + hb_s + 4.5, r=2.7, suffix=f"{cap_legs}L-{_b_pc4['dia']}@{_b_pc4['spacing']}")
        cad_callout_bubble(msp, "PC5", xr_bub, y_top_slot - 23.4, c3_pts_r[1][0], c3_pts_r[1][1], r=2.7)
        cad_callout_bubble(msp, "PC3", xr_bub, y_top_slot - 31.2, cx + tp_s * 0.5 - 4.5, y0 + 4.2, r=2.7, suffix=f"{_b_pc3['count']}-{_b_pc3['dia']}DIA")
        cad_callout_bubble(msp, "P1", cx - tp_s * 0.5 - 18.0, y0 - 17.0, cx - tp_s * 0.5 + 2.5, y0 - 17.0, r=2.7)
        if "P7" in spec["pier_bars"]:
            cad_callout_bubble(msp, "P7", cx - tp_s * 0.5 - 18.0, y0 - 26.0, cx - tp_s * 0.5 + 4.0, y0 - 6.0, r=2.7)
        _cap_kind_lbl = "FLAT" if cap_prof == "flat" else ("CHAMFERED" if cap_prof == "chamfered" else "FLARED")
        cad_title_underlined(msp, f"R/F DETAILS OF {_cap_kind_lbl} PIER CAP (L-L)", f"({cap_legs}-LEG STIRRUP PC4 {_b_pc4['dia']} DIA @ {_b_pc4['spacing']} · SCALE 1:{sc_c_den})", cx, y0 - 60.0, h=1.85)

    # --- VIEW 2 (TOP-MID): PIER CAP ELEVATION ALONG T-T AXIS (3D-SYNCED PIER SHAFT + PYLON + K-249 STEP LEDGE + cad_bar_range!) ---
    tx0, ty0 = 278.0, 442.0
    tw_p = float(spec["W_pier_tot"]) * sc_t
    th_c_lo = Hpc * sc_t
    th_c = Hpc_max * sc_t
    cad_rect(msp, tx0, ty0, tw_p, th_c, layer="CONC_OUTLINE")
    if is_stepped:
        cad_line(msp, tx0, ty0 + th_c_lo, tx0 + tw_p, ty0 + th_c_lo, layer="CONC_OUTLINE")
        cad_text(msp, f"STEP LEDGE (+{int(cap_step_mm)}mm {step_side.upper()} RAISED)", tx0 + tw_p * 0.5, ty0 + 0.5 * (th_c_lo + th_c), h=1.22, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    x_sh_rng = tx0 + tw_p * 0.5
    if pt == "circ":
        cw_col = max(16.0, Tp * sc_t * 1.15)
        cad_rect(msp, tx0 + 0.5 * (tw_p - cw_col), ty0 - 45.0, cw_col, 45.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw_p, ty0 - 48.0, tx0 + 0.5 * tw_p, ty0 + th_c + 8.0, layer="CENTERLINE")
        for ys_t in (6.0, 12.0, 18.0, 26.0, 32.0, 36.0, 40.0, 43.0):
            cad_line(msp, tx0 + 0.5 * (tw_p - cw_col) + 1.5, ty0 - ys_t, tx0 + 0.5 * (tw_p + cw_col) - 1.5, ty0 - ys_t, layer="REBAR_STIRRUP")
    elif pt == "pylon":
        leg_t = max(14.0, min(Tp * sc_t * 1.15, tw_p * 0.22))
        cad_rect(msp, tx0, ty0 - 45.0, leg_t, 45.0, layer="CONC_OUTLINE")
        cad_rect(msp, tx0 + tw_p - leg_t, ty0 - 45.0, leg_t, 45.0, layer="CONC_OUTLINE")
        # Upper portal cross-beam silhouette connecting twin pylon tower shafts
        cad_rect(msp, tx0 + leg_t, ty0 - 16.0, max(6.0, tw_p - 2.0 * leg_t), 10.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * leg_t, ty0 - 48.0, tx0 + 0.5 * leg_t, ty0 + th_c + 8.0, layer="CENTERLINE")
        cad_line(msp, tx0 + tw_p - 0.5 * leg_t, ty0 - 48.0, tx0 + tw_p - 0.5 * leg_t, ty0 + th_c + 8.0, layer="CENTERLINE")
        for ys_t in (6.0, 12.0, 18.0, 26.0, 32.0, 36.0, 40.0, 43.0):
            cad_line(msp, tx0 + 1.5, ty0 - ys_t, tx0 + leg_t - 1.5, ty0 - ys_t, layer="REBAR_STIRRUP")
            cad_line(msp, tx0 + tw_p - leg_t + 1.5, ty0 - ys_t, tx0 + tw_p - 1.5, ty0 - ys_t, layer="REBAR_STIRRUP")
        x_sh_rng = tx0 + 0.5 * leg_t
    elif pt == "hammer":
        wh_t = max(32.0, min(tw_p * 0.58, float(spec.get("W_pier_stem") or (2700.0 + Tp)) * sc_t))
        cad_rect(msp, tx0 + 0.5 * (tw_p - wh_t), ty0 - 45.0, wh_t, 45.0, layer="CONC_OUTLINE")
        cad_line(msp, tx0 + 0.5 * tw_p, ty0 - 48.0, tx0 + 0.5 * tw_p, ty0 + th_c + 8.0, layer="CENTERLINE")
        if cw != "square":
            cw_st = min(wh_t * 0.28, float(spec["R_cw"]) * sc_t)
            cad_line(msp, tx0 + 0.5 * (tw_p - wh_t) + cw_st, ty0 - 45.0, tx0 + 0.5 * (tw_p - wh_t) + cw_st, ty0, layer="CONC_HIDDEN")
            cad_line(msp, tx0 + 0.5 * (tw_p + wh_t) - cw_st, ty0 - 45.0, tx0 + 0.5 * (tw_p + wh_t) - cw_st, ty0, layer="CONC_HIDDEN")
        for ys_t in (6.0, 12.0, 18.0, 26.0, 32.0, 36.0, 40.0, 43.0):
            cad_line(msp, tx0 + 0.5 * (tw_p - wh_t) + 1.5, ty0 - ys_t, tx0 + 0.5 * (tw_p + wh_t) - 1.5, ty0 - ys_t, layer="REBAR_STIRRUP")
    elif pt == "multi":
        nc = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        cw_col = max(12.0, min(Tp * sc_t, tw_p / (1.8 * nc)))
        span_c = max(cw_col, tw_p - 2.0 * cw_col)
        for ic in range(nc):
            xc_m = tx0 + cw_col + ic * (span_c / max(1, nc - 1))
            cad_rect(msp, xc_m - 0.5 * cw_col, ty0 - 45.0, cw_col, 45.0, layer="CONC_OUTLINE")
            cad_line(msp, xc_m, ty0 - 48.0, xc_m, ty0 + th_c + 6.0, layer="CENTERLINE")
            for ys_t in (6.0, 12.0, 18.0, 26.0, 32.0, 36.0, 40.0, 43.0):
                cad_line(msp, xc_m - 0.5 * cw_col + 1.2, ty0 - ys_t, xc_m + 0.5 * cw_col - 1.2, ty0 - ys_t, layer="REBAR_STIRRUP")
            if ic == 0:
                x_sh_rng = xc_m
    else:
        cad_rect(msp, tx0, ty0 - 45.0, tw_p, 45.0, layer="CONC_OUTLINE")
        if cw != "square":
            cw_st = float(spec["R_cw"]) * sc_t
            for kf in (0.35, 0.70, 1.0):
                cad_line(msp, tx0 + cw_st * kf, ty0 - 45.0, tx0 + cw_st * kf, ty0, layer="CONC_HIDDEN")
                cad_line(msp, tx0 + tw_p - cw_st * kf, ty0 - 45.0, tx0 + tw_p - cw_st * kf, ty0, layer="CONC_HIDDEN")
        for ys_t in (6.0, 12.0, 18.0, 26.0, 32.0, 36.0, 40.0, 43.0):
            cad_line(msp, tx0 + 2.0, ty0 - ys_t, tx0 + tw_p - 2.0, ty0 - ys_t, layer="REBAR_STIRRUP")

    # Vertical IS:2502 / SP:34 cad_bar_range on Pier Shaft Elevation: Outer Ties (P3) & Base Plastic-Hinge Zone (P6)!
    _b_p3_el = spec["pier_bars"]["P3"]
    _b_p6_el = spec["pier_bars"]["P6"]
    cad_bar_range(
        msp, (x_sh_rng, ty0 - 28.0), (x_sh_rng, ty0 - 4.0),
        rep_pt=(x_sh_rng, ty0 - 16.0), label=f"P3 {_b_p3_el['dia']}@{_b_p3_el['spacing']}",
        mark=None, is_crossing=True, text_h=1.08, offset_dir="right",
    )
    cad_bar_range(
        msp, (x_sh_rng, ty0 - 43.5), (x_sh_rng, ty0 - 29.5),
        rep_pt=(x_sh_rng, ty0 - 36.5), label=f"P6 {_b_p6_el['dia']}@{_b_p6_el['spacing']} HINGE",
        mark=None, is_crossing=True, text_h=1.05, offset_dir="right",
    )

    # Pedestals + Centerlines across all N girders (dual pedestal elevations when stepped!)
    n_g = int(spec["n_girders"])
    ped_hi_h_t = max(7.0, min(14.0, (ped_hl_mm if step_side == "left" else ped_hr_mm) * sc_t * 1.4)) if is_stepped else 11.0
    ped_lo_h_t = max(5.5, min(12.0, (ped_hr_mm if step_side == "left" else ped_hl_mm) * sc_t * 1.4)) if is_stepped else 11.0
    for gi in range(n_g):
        gx_f = (gi + 0.5) / n_g
        px_c = tx0 + gx_f * tw_p
        pw_p = min(22.0, float(spec["ped_W_TT"]) * sc_t)
        cad_rect(msp, px_c - pw_p * 0.5, ty0 + th_c, pw_p, ped_hi_h_t, layer="CONC_OUTLINE")
        if is_stepped:
            cad_rect(msp, px_c - pw_p * 0.44, ty0 + th_c_lo, pw_p * 0.88, ped_lo_h_t, layer="CONC_HIDDEN")
        cad_line(msp, px_c, ty0 - 8.0, px_c, ty0 + th_c + ped_hi_h_t + 6.0, layer="CENTERLINE")

    # Representative vertical stirrup legs in View 2 + horizontal cad_bar_range across pier cap stirrup zone (PC4/PC4A/PC4B)!
    for k_st_v2 in range(7):
        x_stv = tx0 + 6.0 + k_st_v2 * (tw_p - 12.0) / 6.0
        cad_line(msp, x_stv, ty0 + 2.2, x_stv, ty0 + th_c_lo - 2.2, layer="REBAR_STIRRUP")
    _st_lbl_v2 = (
        f"PC4A/PC4B {spec['cap_bars']['PC4A']['dia']}@{spec['cap_bars']['PC4A']['spacing']} ({cap_legs}L)"
        if is_stepped
        else f"PC4 {spec['cap_bars']['PC4']['dia']}@{spec['cap_bars']['PC4']['spacing']} ({cap_legs}L)"
    )
    cad_bar_range(
        msp, (tx0 + 5.0, ty0 + th_c_lo * 0.50), (tx0 + tw_p - 5.0, ty0 + th_c_lo * 0.50),
        rep_pt=(tx0 + tw_p * 0.50, ty0 + th_c_lo * 0.50),
        label=_st_lbl_v2, mark=None, is_crossing=True, text_h=1.10, offset_dir="up",
    )

    if is_stepped:
        cad_text(msp, f"LEFT PEDESTAL (H={int(ped_hl_mm)}mm) / RIGHT PEDESTAL (H={int(ped_hr_mm)}mm)", tx0 + tw_p * 0.5, ty0 + th_c + ped_hi_h_t + 3.2, h=1.22, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_CENTER)
        # Split top longitudinal bars PC1A (raised bench), PC1B (lower bench), PC2 (over-pier L2 hogging) + bottom PC3
        cad_pl(msp, [(tx0 + 2.0, ty0 + 3.0), (tx0 + 2.0, ty0 + th_c - 2.0), (tx0 + tw_p - 2.0, ty0 + th_c - 2.0), (tx0 + tw_p - 2.0, ty0 + 3.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(tx0 + 3.0, ty0 + 3.0), (tx0 + 3.0, ty0 + th_c_lo - 1.8), (tx0 + tw_p - 3.0, ty0 + th_c_lo - 1.8), (tx0 + tw_p - 3.0, ty0 + 3.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(tx0 + tw_p * 0.14, ty0 + th_c - 4.2), (tx0 + tw_p * 0.86, ty0 + th_c - 4.2)], layer="REBAR_MAIN")
        cad_pl(msp, [(tx0 + 4.0, ty0 + th_c_lo - 3.0), (tx0 + 4.0, ty0 + 2.0), (tx0 + tw_p - 4.0, ty0 + 2.0), (tx0 + tw_p - 4.0, ty0 + th_c_lo - 3.0)], layer="REBAR_MAIN")
        cad_dim_h(msp, tx0, tx0 + tw_p, ty0 + th_c + ped_hi_h_t + 14.0, ty0 + th_c, f"PIER CAP LENGTH = {int(spec['W_pier_tot'])}")
        cad_callout_bubble(msp, "PC1A", tx0 + tw_p * (1.0 / n_g), ty0 + th_c + 15.0, tx0 + tw_p * (1.0 / n_g), ty0 + th_c - 2.0, r=2.8)
        y_v2_pc3 = ty0 + 1.5
        y_v2_pc2 = y_v2_pc3 + 8.0
        y_v2_pc1b = y_v2_pc2 + 8.0
        cad_callout_bubble(msp, "PC1B", tx0 + tw_p + 15.0, y_v2_pc1b, tx0 + tw_p - 3.0, ty0 + th_c_lo - 1.8, r=2.8)
        cad_callout_bubble(msp, "PC2", tx0 + tw_p + 15.0, y_v2_pc2, tx0 + tw_p * 0.86, ty0 + th_c - 4.2, r=2.7)
        cad_callout_bubble(msp, "PC3", tx0 + tw_p + 15.0, y_v2_pc3, tx0 + tw_p - 4.0, ty0 + 2.0, r=2.7)
        cad_title_underlined(msp, "ELEVATION OF STEPPED PIER CAP ALONG T-T AXIS", f"(STEP +{int(cap_step_mm)}mm · SCALE 1:{sc_t_den})", tx0 + tw_p * 0.5, ty0 - 58.0, h=1.85)
    else:
        # Pier cap longitudinal bars PC1 (top L1), PC2 (top L2 over-pier hogging) & PC3 (bot soffit)
        cad_pl(msp, [(tx0 + 2.0, ty0 + 3.0), (tx0 + 2.0, ty0 + th_c - 2.2), (tx0 + tw_p - 2.0, ty0 + th_c - 2.2), (tx0 + tw_p - 2.0, ty0 + 3.0)], layer="REBAR_MAIN")
        cad_pl(msp, [(tx0 + tw_p * 0.14, ty0 + th_c - 4.2), (tx0 + tw_p * 0.86, ty0 + th_c - 4.2)], layer="REBAR_MAIN")
        cad_pl(msp, [(tx0 + 3.5, ty0 + th_c - 3.5), (tx0 + 3.5, ty0 + 2.2), (tx0 + tw_p - 3.5, ty0 + 2.2), (tx0 + tw_p - 3.5, ty0 + th_c - 3.5)], layer="REBAR_MAIN")
        cad_dim_h(msp, tx0, tx0 + tw_p, ty0 + th_c + 24.0, ty0 + th_c, f"PIER CAP LENGTH = {int(spec['W_pier_tot'])}")
        cad_callout_bubble(msp, "PC1", tx0 + tw_p * (1.0 / n_g), ty0 + th_c + 15.0, tx0 + tw_p * (1.0 / n_g), ty0 + th_c - 2.2, r=2.7)
        cad_callout_bubble(msp, "PC2", tx0 + tw_p + 15.0, ty0 + max(10.0, th_c - 4.2), tx0 + tw_p * 0.86, ty0 + th_c - 4.2, r=2.7)
        cad_callout_bubble(msp, "PC3", tx0 + tw_p + 15.0, ty0 + 1.5, tx0 + tw_p - 3.5, ty0 + 2.2, r=2.7)
        _cap_kind_lbl2 = "FLAT" if cap_prof == "flat" else ("CHAMFERED" if cap_prof == "chamfered" else "FLARED")
        cad_title_underlined(msp, f"ELEVATION OF {_cap_kind_lbl2} PIER CAP ALONG T-T AXIS", f"(SCALE 1:{sc_t_den})", tx0 + tw_p * 0.5, ty0 - 58.0, h=1.85)

    # --- VIEW 3 (BOTTOM-LEFT): 3D-SYNCED PIER SHAFT REINF. PLAN (STADIUM / POINTED / SQUARE / HAMMER / CIRC / MULTI / PYLON!) ---
    px0, py0 = 56.0, 212.0
    r_st = float(spec["R_cw"]) * sc_st
    ls_st = float(spec["L_pier_straight"]) * sc_st
    pcx_st = px0 + r_st + ls_st * 0.5
    pcy_st = py0 + r_st
    _b_p1 = spec["pier_bars"]["P1"]
    _b_p2 = spec["pier_bars"]["P2"]
    _b_p3 = spec["pier_bars"]["P3"]
    _b_p4 = spec["pier_bars"]["P4"]
    if pt == "circ":
        r_cc = max(24.0, min(32.0, r_st * 1.45))
        cad_circle(msp, pcx_st, pcy_st, r=r_cc, layer="CONC_OUTLINE")
        cad_circle(msp, pcx_st, pcy_st, r=r_cc - 2.6, layer="REBAR_STIRRUP")
        # Inner diamond tie (P4) + inner ring vertical bars (P2) + outer radial verticals (P1)
        r_dia = (r_cc - 4.0) * 0.707
        cad_pl(msp, [(pcx_st, pcy_st + r_dia), (pcx_st + r_dia, pcy_st), (pcx_st, pcy_st - r_dia), (pcx_st - r_dia, pcy_st)], layer="REBAR_STIRRUP", close=True)
        n_cb = max(8, min(36, int(_b_p1["count"])))
        for k in range(n_cb):
            a = k * 2.0 * math.pi / float(n_cb)
            cad_dot(msp, pcx_st + (r_cc - 4.0) * math.cos(a), pcy_st + (r_cc - 4.0) * math.sin(a), r=0.42, layer="REBAR_MAIN")
        for k in range(8):
            a = k * 2.0 * math.pi / 8.0
            cad_dot(msp, pcx_st + (r_cc * 0.58) * math.cos(a), pcy_st + (r_cc * 0.58) * math.sin(a), r=0.40, layer="REBAR_MAIN")
        cad_line(msp, pcx_st - r_cc - 4.0, pcy_st, pcx_st + r_cc + 4.0, pcy_st, layer="CENTERLINE")
        cad_line(msp, pcx_st, pcy_st - r_cc - 4.0, pcx_st, pcy_st + r_cc + 4.0, layer="CENTERLINE")
        cad_dim_h(msp, pcx_st - r_cc, pcx_st + r_cc, pcy_st + r_cc + 12.0, pcy_st + r_cc, f"PIER DIA = {int(Tp)}")
        cad_callout_bubble(msp, "P1", pcx_st - r_cc - 14.0, pcy_st - 10.0, pcx_st - (r_cc - 4.0), pcy_st, r=2.7, suffix=f"{n_cb}-{_b_p1['dia']}DIA")
        cad_callout_bubble(msp, "P2", pcx_st - r_cc - 14.0, pcy_st + 10.0, pcx_st - (r_cc * 0.58), pcy_st, r=2.7, suffix=f"{_b_p2['dia']}DIA")
        cad_callout_bubble(msp, "P3", pcx_st + r_cc + 14.0, pcy_st + 10.0, pcx_st + (r_cc - 2.6), pcy_st, r=2.7, suffix=f"{_b_p3['dia']}@{_b_p3['spacing']}")
        cad_callout_bubble(msp, "P4", pcx_st + r_cc + 14.0, pcy_st - 10.0, pcx_st + r_dia * 0.5, pcy_st - r_dia * 0.5, r=2.7, suffix=f"{_b_p4['dia']}@{_b_p4['spacing']}")
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {pier_hdr}", f"({_b_p1['dia']} DIA MAIN & {_b_p3['dia']} DIA SPIRAL @ {_b_p3['spacing']} · SCALE 1:{sc_st_den})", pcx_st, pcy_st - r_cc - 18.0, h=1.80)
    elif pt == "pylon":
        tot_w_py = ls_st + 2.0 * r_st
        leg_w_py = max(24.0, min(42.0, tot_w_py * 0.24))
        leg_h_py = max(18.0, min(32.0, 2.0 * r_st))
        span_py = max(leg_w_py * 1.8, tot_w_py - leg_w_py)
        leg_xs = [pcx_st - 0.5 * span_py, pcx_st + 0.5 * span_py]
        for xl_p in leg_xs:
            cad_rect(msp, xl_p - 0.5 * leg_w_py, pcy_st - 0.5 * leg_h_py, leg_w_py, leg_h_py, layer="CONC_OUTLINE")
            cad_rect(msp, xl_p - 0.5 * leg_w_py + 2.2, pcy_st - 0.5 * leg_h_py + 2.2, leg_w_py - 4.4, leg_h_py - 4.4, layer="REBAR_STIRRUP")
            cad_line(msp, xl_p, pcy_st - 0.5 * leg_h_py + 2.2, xl_p, pcy_st + 0.5 * leg_h_py - 2.2, layer="REBAR_STIRRUP")
            for k in range(5):
                xd_p = xl_p - 0.5 * leg_w_py + 3.4 + k * (leg_w_py - 6.8) / 4.0
                cad_dot(msp, xd_p, pcy_st + 0.5 * leg_h_py - 3.4, r=0.42, layer="REBAR_MAIN")
                cad_dot(msp, xd_p, pcy_st - 0.5 * leg_h_py + 3.4, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, xl_p - 0.5 * leg_w_py + 5.5, pcy_st, r=0.40, layer="REBAR_MAIN")
            cad_dot(msp, xl_p + 0.5 * leg_w_py - 5.5, pcy_st, r=0.40, layer="REBAR_MAIN")
        # Dashed cross-beam soffit projection between twin legs
        cad_line(msp, leg_xs[0] + 0.5 * leg_w_py, pcy_st + 0.35 * leg_h_py, leg_xs[1] - 0.5 * leg_w_py, pcy_st + 0.35 * leg_h_py, layer="CONC_HIDDEN")
        cad_line(msp, leg_xs[0] + 0.5 * leg_w_py, pcy_st - 0.35 * leg_h_py, leg_xs[1] - 0.5 * leg_w_py, pcy_st - 0.35 * leg_h_py, layer="CONC_HIDDEN")
        cad_dim_h(msp, leg_xs[0] - 0.5 * leg_w_py, leg_xs[1] + 0.5 * leg_w_py, pcy_st + 0.5 * leg_h_py + 14.0, pcy_st + 0.5 * leg_h_py, f"TWIN PYLON = {int(spec['W_pier_tot'])}")
        cad_dim_v(msp, pcy_st - 0.5 * leg_h_py, pcy_st + 0.5 * leg_h_py, leg_xs[0] - 0.5 * leg_w_py - 12.0, leg_xs[0] - 0.5 * leg_w_py, f"{int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", leg_xs[0] - 8.0, pcy_st - 0.5 * leg_h_py - 13.0, leg_xs[0] - 6.0, pcy_st - 0.5 * leg_h_py + 3.4, r=2.7, suffix=f"{_b_p1['dia']}DIA")
        cad_callout_bubble(msp, "P2", leg_xs[0] + 12.0, pcy_st - 0.5 * leg_h_py - 13.0, leg_xs[0] + 0.5 * leg_w_py - 5.5, pcy_st, r=2.7)
        cad_callout_bubble(msp, "P3", leg_xs[1] - 10.0, pcy_st - 0.5 * leg_h_py - 13.0, leg_xs[1] - 8.0, pcy_st - 0.5 * leg_h_py + 2.2, r=2.7, suffix=f"{_b_p3['dia']}@{_b_p3['spacing']}")
        cad_callout_bubble(msp, "P4", leg_xs[1] + 14.0, pcy_st - 0.5 * leg_h_py - 13.0, leg_xs[1], pcy_st, r=2.7)
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {pier_hdr}", f"(TWIN-LEG {_b_p1['dia']} DIA & {_b_p3['dia']} DIA @ {_b_p3['spacing']} · SCALE 1:{sc_st_den})", pcx_st, pcy_st - 0.5 * leg_h_py - 26.0, h=1.80)
    elif pt == "multi":
        nc = max(2, min(5, int(spec.get("pier_n_cols") or 2)))
        r_mc = max(14.0, min(22.0, (ls_st + 2.0 * r_st) / (2.6 * nc)))
        span_mc = max(2.4 * r_mc, (ls_st + 2.0 * r_st) - 2.4 * r_mc)
        col_xs = [pcx_st - 0.5 * span_mc + ic * (span_mc / max(1, nc - 1)) for ic in range(nc)]
        n_per_c = max(8, min(28, int(_b_p1["count"]) // nc))
        for xc_m in col_xs:
            cad_circle(msp, xc_m, pcy_st, r=r_mc, layer="CONC_OUTLINE")
            cad_circle(msp, xc_m, pcy_st, r=r_mc - 2.2, layer="REBAR_STIRRUP")
            r_md = (r_mc - 3.4) * 0.707
            cad_pl(msp, [(xc_m, pcy_st + r_md), (xc_m + r_md, pcy_st), (xc_m, pcy_st - r_md), (xc_m - r_md, pcy_st)], layer="REBAR_STIRRUP", close=True)
            for k in range(n_per_c):
                a = k * 2.0 * math.pi / float(n_per_c)
                cad_dot(msp, xc_m + (r_mc - 3.4) * math.cos(a), pcy_st + (r_mc - 3.4) * math.sin(a), r=0.42, layer="REBAR_MAIN")
        cad_dim_h(msp, col_xs[0], col_xs[-1], pcy_st + r_mc + 14.0, pcy_st + r_mc, f"{nc} COLS · PIER C/C")
        cad_dim_v(msp, pcy_st - r_mc, pcy_st + r_mc, col_xs[0] - r_mc - 12.0, col_xs[0] - r_mc, f"D={int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", col_xs[0], pcy_st - r_mc - 13.0, col_xs[0], pcy_st - (r_mc - 3.4), r=2.7, suffix=f"{n_per_c}-{_b_p1['dia']}DIA/COL")
        cad_callout_bubble(msp, "P3", col_xs[-1], pcy_st - r_mc - 13.0, col_xs[-1], pcy_st - (r_mc - 2.2), r=2.7, suffix=f"{_b_p3['dia']}@{_b_p3['spacing']}")
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {pier_hdr}", f"(MULTI-COL {_b_p1['dia']} DIA & {_b_p3['dia']} DIA @ {_b_p3['spacing']} · SCALE 1:{sc_st_den})", pcx_st, pcy_st - r_mc - 26.0, h=1.80)
    elif cw == "square":
        hw_sq = 0.5 * ls_st + r_st
        cad_rect(msp, pcx_st - hw_sq, pcy_st - r_st, 2.0 * hw_sq, 2.0 * r_st, layer="CONC_OUTLINE")
        cad_rect(msp, pcx_st - hw_sq + 2.2, pcy_st - r_st + 2.2, 2.0 * hw_sq - 4.4, 2.0 * r_st - 4.4, layer="REBAR_STIRRUP")
        r_cw_dot = r_st - 3.5
        n_sq_v = max(8, min(20, int(_b_p1["count"]) // 2))
        sq_xs = [pcx_st - hw_sq + 3.5 + i * (2.0 * hw_sq - 7.0) / float(max(1, n_sq_v - 1)) for i in range(n_sq_v)]
        for i, xx in enumerate(sq_xs):
            cad_dot(msp, xx, pcy_st + r_cw_dot, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, xx, pcy_st - r_cw_dot, r=0.42, layer="REBAR_MAIN")
            if i % 2 == 0 and 0 < i < n_sq_v - 1:
                cad_pl(msp, [(xx - 2.0, pcy_st + r_cw_dot - 1.8), (xx - 2.0, pcy_st + r_cw_dot + 1.1), (xx, pcy_st + r_cw_dot + 1.1), (xx, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot + 1.8)], layer="REBAR_STIRRUP", fillet_r=0.55)
        stem_lbl_p = "HAMMERHEAD PIER" if pt == "hammer" else "SQUARE WALL PIER"
        cad_dim_h(msp, pcx_st - hw_sq, pcx_st + hw_sq, pcy_st + r_st + 14.0, pcy_st + r_st, f"{'HAMMERHEAD' if pt == 'hammer' else 'TOTAL'} PIER = {int(W_plan_stem)} (SQUARE)")
        cad_dim_v(msp, pcy_st - r_st, pcy_st + r_st, pcx_st - hw_sq - 12.0, pcx_st - hw_sq, f"{int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", sq_xs[min(2, len(sq_xs) - 1)], pcy_st - r_st - 13.0, sq_xs[min(2, len(sq_xs) - 1)], pcy_st - r_cw_dot, r=2.7, suffix=f"{_b_p1['dia']}DIA")
        cad_callout_bubble(msp, "P3", sq_xs[len(sq_xs) // 2], pcy_st - r_st - 13.0, sq_xs[len(sq_xs) // 2], pcy_st - (r_st - 2.2), r=2.7, suffix=f"{_b_p3['dia']}@{_b_p3['spacing']}")
        cad_callout_bubble(msp, "P4", sq_xs[min(len(sq_xs) - 2, max(1, (3 * len(sq_xs)) // 4))], pcy_st - r_st - 13.0, sq_xs[min(len(sq_xs) - 2, max(1, (3 * len(sq_xs)) // 4))], pcy_st, r=2.7)
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {stem_lbl_p}", f"(CLOSED RECT. HOOPS {_b_p3['dia']} DIA @ {_b_p3['spacing']} · SCALE 1:{sc_st_den})", pcx_st, pcy_st - r_st - 26.0, h=1.85)
    elif cw == "pointed":
        prow_st = r_st * 1.45
        hs_p = max(12.0, 0.5 * ls_st)
        outer_p = [
            (pcx_st - hs_p - prow_st, pcy_st), (pcx_st - hs_p, pcy_st + r_st), (pcx_st + hs_p, pcy_st + r_st),
            (pcx_st + hs_p + prow_st, pcy_st), (pcx_st + hs_p, pcy_st - r_st), (pcx_st - hs_p, pcy_st - r_st),
        ]
        hoop_p = [
            (pcx_st - hs_p - prow_st + 3.2, pcy_st), (pcx_st - hs_p + 0.6, pcy_st + r_st - 2.2), (pcx_st + hs_p - 0.6, pcy_st + r_st - 2.2),
            (pcx_st + hs_p + prow_st - 3.2, pcy_st), (pcx_st + hs_p - 0.6, pcy_st - r_st + 2.2), (pcx_st - hs_p + 0.6, pcy_st - r_st + 2.2),
        ]
        cad_pl(msp, outer_p, layer="CONC_OUTLINE", close=True)
        cad_pl(msp, hoop_p, layer="REBAR_STIRRUP", close=True)
        r_cw_dot = r_st - 3.5
        n_pt_v = max(8, min(18, int(_b_p1["count"]) // 2))
        straight_xs = [pcx_st - hs_p + 1.5 + i * (2.0 * hs_p - 3.0) / float(max(1, n_pt_v - 1)) for i in range(n_pt_v)]
        for i, xx in enumerate(straight_xs):
            cad_dot(msp, xx, pcy_st + r_cw_dot, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, xx, pcy_st - r_cw_dot, r=0.42, layer="REBAR_MAIN")
            if i % 2 == 0:
                cad_pl(msp, [(xx - 2.0, pcy_st + r_cw_dot - 1.8), (xx - 2.0, pcy_st + r_cw_dot + 1.1), (xx, pcy_st + r_cw_dot + 1.1), (xx, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot + 1.8)], layer="REBAR_STIRRUP", fillet_r=0.55)
        for f_p in (0.35, 0.70):
            cad_dot(msp, pcx_st + hs_p + f_p * (prow_st - 4.5), pcy_st + (1.0 - f_p) * r_cw_dot, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, pcx_st + hs_p + f_p * (prow_st - 4.5), pcy_st - (1.0 - f_p) * r_cw_dot, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, pcx_st - hs_p - f_p * (prow_st - 4.5), pcy_st + (1.0 - f_p) * r_cw_dot, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, pcx_st - hs_p - f_p * (prow_st - 4.5), pcy_st - (1.0 - f_p) * r_cw_dot, r=0.42, layer="REBAR_MAIN")
        cad_dot(msp, pcx_st + hs_p + prow_st - 4.8, pcy_st, r=0.42, layer="REBAR_MAIN")
        cad_dot(msp, pcx_st - hs_p - prow_st + 4.8, pcy_st, r=0.42, layer="REBAR_MAIN")
        cad_dim_h(msp, pcx_st - hs_p - prow_st, pcx_st + hs_p + prow_st, pcy_st + r_st + 14.0, pcy_st + r_st, f"{'HAMMERHEAD' if pt == 'hammer' else 'TOTAL'} PIER = {int(W_plan_stem)} (60 DEG POINTED CUTWATER)")
        cad_dim_v(msp, pcy_st - r_st, pcy_st + r_st, pcx_st - hs_p - prow_st - 12.0, pcx_st - hs_p - prow_st, f"{int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", straight_xs[min(1, len(straight_xs) - 1)], pcy_st - r_st - 13.0, straight_xs[min(1, len(straight_xs) - 1)], pcy_st - r_cw_dot, r=2.7, suffix=f"{_b_p1['dia']}DIA")
        cad_callout_bubble(msp, "P3", straight_xs[len(straight_xs) // 2], pcy_st - r_st - 13.0, straight_xs[len(straight_xs) // 2], pcy_st - (r_st - 2.2), r=2.7, suffix=f"{_b_p3['dia']}@{_b_p3['spacing']}")
        cad_callout_bubble(msp, "P4", straight_xs[min(len(straight_xs) - 2, max(1, (3 * len(straight_xs)) // 4))], pcy_st - r_st - 13.0, straight_xs[min(len(straight_xs) - 2, max(1, (3 * len(straight_xs)) // 4))], pcy_st, r=2.7)
        cad_callout_bubble(msp, "P2", pcx_st + hs_p + prow_st + 12.0, pcy_st - r_st - 10.0, pcx_st + hs_p + prow_st - 4.8, pcy_st, r=2.7, suffix=f"{_b_p2['dia']}DIA")
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {'HAMMERHEAD' if pt == 'hammer' else 'POINTED CUTWATER'} PIER", f"(60 DEG PROW HOOPS {_b_p3['dia']} DIA @ {_b_p3['spacing']} · SCALE 1:{sc_st_den})", pcx_st, pcy_st - r_st - 26.0, h=1.85)
    else:
        # Semicircular Curved Water-Face Wall Pier (Stadium Concrete + Outer Ties P3 + Main P1 + Cutwater Nose P2 + Links P4!)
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
        n_st_v = max(8, min(18, int(_b_p1["count"]) // 2))
        straight_xs = [pcx_st - ls_st * 0.5 + i * ls_st / float(max(1, n_st_v - 1)) for i in range(n_st_v)]
        for i, xx in enumerate(straight_xs):
            cad_dot(msp, xx, pcy_st + r_cw_dot, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, xx, pcy_st - r_cw_dot, r=0.42, layer="REBAR_MAIN")
            if i % 2 == 0:
                cad_pl(
                    msp,
                    [(xx - 2.0, pcy_st + r_cw_dot - 1.8), (xx - 2.0, pcy_st + r_cw_dot + 1.1), (xx, pcy_st + r_cw_dot + 1.1),
                     (xx, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot - 1.1), (xx + 2.0, pcy_st - r_cw_dot + 1.8)],
                    layer="REBAR_STIRRUP",
                    fillet_r=0.55,
                )
        cw_right_dots = []
        n_cw_end = max(5, min(12, int(_b_p2["count"]) // 2))
        for k in range(1, n_cw_end + 1):
            a_r = -math.pi * 0.5 + k * math.pi / float(n_cw_end + 1)
            rx_d = pcx_st + ls_st * 0.5 + r_cw_dot * math.cos(a_r)
            ry_d = pcy_st + r_cw_dot * math.sin(a_r)
            cad_dot(msp, rx_d, ry_d, r=0.42, layer="REBAR_MAIN")
            cw_right_dots.append((rx_d, ry_d))
            a_l = math.pi * 0.5 + k * math.pi / float(n_cw_end + 1)
            cad_dot(msp, pcx_st - ls_st * 0.5 + r_cw_dot * math.cos(a_l), pcy_st + r_cw_dot * math.sin(a_l), r=0.42, layer="REBAR_MAIN")
        cad_dim_h(msp, pcx_st - ls_st * 0.5 - r_st, pcx_st + ls_st * 0.5 + r_st, pcy_st + r_st + 14.0, pcy_st + r_st, f"{'HAMMERHEAD' if pt == 'hammer' else 'TOTAL'} PIER = {int(W_plan_stem)} ({int(spec['R_cw'])} + {int(spec['L_pier_straight'])} + {int(spec['R_cw'])})")
        cad_dim_v(msp, pcy_st - r_st, pcy_st + r_st, pcx_st - ls_st * 0.5 - r_st - 12.0, pcx_st - ls_st * 0.5 - r_st, f"{int(Tp)}", left=True)
        cad_callout_bubble(msp, "P1", straight_xs[min(1, len(straight_xs) - 1)], pcy_st - r_st - 13.0, straight_xs[min(1, len(straight_xs) - 1)], pcy_st - r_cw_dot, r=2.7, suffix=f"{_b_p1['dia']}DIA")
        cad_callout_bubble(msp, "P3", straight_xs[len(straight_xs) // 2], pcy_st - r_st - 13.0, straight_xs[len(straight_xs) // 2], pcy_st - r_hoop, r=2.7, suffix=f"{_b_p3['dia']}@{_b_p3['spacing']}")
        cad_callout_bubble(msp, "P4", straight_xs[min(len(straight_xs) - 2, max(1, (3 * len(straight_xs)) // 4))], pcy_st - r_st - 13.0, straight_xs[min(len(straight_xs) - 2, max(1, (3 * len(straight_xs)) // 4))], pcy_st, r=2.7)
        cad_callout_bubble(msp, "P2", pcx_st + ls_st * 0.5 + r_st + 14.0, pcy_st - r_st - 10.0, cw_right_dots[min(2, len(cw_right_dots) - 1)][0], cw_right_dots[min(2, len(cw_right_dots) - 1)][1], r=2.7, suffix=f"{_b_p2['dia']}DIA")
        cad_title_underlined(msp, f"PLAN SHOWING REINF. IN {'HAMMERHEAD' if pt == 'hammer' else 'WALL-TYPE'} PIER (STADIUM HOOPS)", f"({n_cw_end} CUTWATER BARS P2/END · {_b_p3['dia']} DIA @ {_b_p3['spacing']} · SCALE 1:{sc_st_den})", pcx_st, pcy_st - r_st - 26.0, h=1.85)

    # --- VIEW 4 (BOTTOM-MID): PEDESTAL SECTION E-E WITH TOP PIER CAP SLAB + PEDESTAL CAGE (PC7) & BEARING MESH (PC6) + cad_bar_range! ---
    epx, epy = 345.0, 222.0
    cad_pl(msp, [(epx - 16.0, epy - 16.0), (epx - 16.0, epy), (epx + 92.0, epy), (epx + 92.0, epy - 16.0)], layer="CONC_OUTLINE")
    cad_jagged_break_line(msp, epx - 16.0, epy - 16.0, epx + 92.0, epy - 16.0, layer="CONC_OUTLINE")
    cad_text(msp, "PIER CAP CONCRETE", epx + 38.0, epy - 12.8, h=1.25, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_rect(msp, epx, epy, 76.0, 20.0, layer="CONC_OUTLINE")
    cad_pl(
        msp,
        [(epx - 4.0, epy - 9.5), (epx + 3.0, epy - 9.5), (epx + 3.0, epy + 17.0), (epx + 73.0, epy + 17.0), (epx + 73.0, epy - 9.5), (epx + 80.0, epy - 9.5)],
        layer="REBAR_MAIN",
    )
    cad_pl(msp, [(epx + 3.5, epy + 6.5), (epx + 72.5, epy + 6.5)], layer="REBAR_STIRRUP")
    cad_pl(msp, [(epx + 6.0, epy + 14.5), (epx + 70.0, epy + 14.5)], layer="REBAR_MESH")
    cad_pl(msp, [(epx + 6.0, epy + 11.5), (epx + 70.0, epy + 11.5)], layer="REBAR_MESH")
    for xm_d in range(7):
        xd_m = epx + 8.0 + xm_d * 10.0
        cad_dot(msp, xd_m, epy + 14.5, r=0.42, layer="REBAR_MESH")
        cad_dot(msp, xd_m, epy + 11.5, r=0.42, layer="REBAR_MESH")
    _b_pc7 = spec["cap_bars"]["PC7"]
    _b_pc6 = spec["cap_bars"]["PC6"]
    cad_bar_range(
        msp, (epx + 4.0, epy + 3.5), (epx + 72.0, epy + 3.5),
        rep_pt=(epx + 38.0, epy + 3.5),
        label=f"PC7 {_b_pc7['dia']}@{_b_pc7['spacing']}",
        mark=None, is_crossing=False, text_h=1.08, offset_dir="up",
    )
    cad_callout_bubble(msp, "PC7", epx + 18.0, epy + 31.0, epx + 18.0, epy + 17.0, r=2.7, suffix=f"{_b_pc7['dia']}@{_b_pc7['spacing']}")
    cad_callout_bubble(msp, "PC6", epx + 54.0, epy + 31.0, epx + 54.0, epy + 14.5, r=2.7, suffix=f"{_b_pc6['dia']}@{_b_pc6['spacing']}")
    cad_text(msp, "HEIGHT OF PEDESTAL (H) = VARIES", epx + 38.0, epy - 20.5, h=1.25, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_dim_h(msp, epx, epx + 76.0, epy - 29.0, epy, f"A = {int(spec['ped_L_LL'])}")
    cad_title_underlined(msp, f"SECTION E-E (PEDESTAL & 2-LAYER {_b_pc6['dia']} DIA MESH)", "(SCALE 1:20)", epx + 38.0, epy - 40.5, h=1.7)

    # --- VIEW 5 (BOTTOM-MID): DETAILS OF MESH — TRUE CONTINUOUS SERPENTINE S-BEND (LIVE PC6 DIA @ SPACING!) ---
    mx0, my0 = 352.0, 92.0
    mw_m, mh_m = 68.0, 44.0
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
    cad_dim_h(msp, mx0, mx0 + mw_m, my0 + mh_m + 12.5, my0 + mh_m + 4.0, f"{int(spec['ped_L_LL'])-100} ({_b_pc6['spacing']} TYP.)", h=1.55, style="AIC_DIM_SM")
    cad_dim_v(msp, my0, my0 + mh_m, mx0 - 11.5, mx0 - 4.0, f"{int(spec['ped_W_TT'])-100}", h=1.55, left=True, style="AIC_DIM_SM")
    cad_callout_bubble(msp, "PC6", mx0 + mw_m + 14.0, my0 + mh_m * 0.72, mx0 + mw_m, my0 + mh_m * 0.72, r=2.7)
    cad_title_underlined(msp, "DETAILS OF MESH (SERPENTINE S-BEND)", f"(2 LAYERS {_b_pc6['dia']} DIA @ {_b_pc6['spacing']} C/C · SCALE 1:20)", mx0 + mw_m * 0.5, my0 - 14.5, h=1.55)

    # --- VIEW 6 (BOTTOM-LEFT): STAGGERED CROSS-LINKS ARRANGEMENT (LVL. G & LVL. H — 13 ASTRA PIER2!) ---
    lx0, ly0 = 76.0, 96.0
    for idx_lv, (bx_l, lbl_lv) in enumerate(((lx0, "SECTION AT LVL. G"), (lx0 + 102.0, "SECTION AT LVL. H"))):
        cad_rect(msp, bx_l, ly0 + 10.0, 74.0, 26.0, layer="CONC_OUTLINE")
        for kv in range(6):
            xv = bx_l + 7.0 + kv * 12.0
            cad_dot(msp, xv, ly0 + 13.8, r=0.42, layer="REBAR_MAIN")
            cad_dot(msp, xv, ly0 + 32.2, r=0.42, layer="REBAR_MAIN")
            if (kv + idx_lv) % 2 == 0:
                cad_pl(
                    msp,
                    [(xv - 2.2, ly0 + 29.8), (xv - 2.2, ly0 + 33.6), (xv, ly0 + 33.6), (xv, ly0 + 12.4), (xv + 2.2, ly0 + 12.4), (xv + 2.2, ly0 + 16.2)],
                    layer="REBAR_STIRRUP",
                    fillet_r=0.60,
                )
        cad_text(msp, lbl_lv, bx_l + 37.0, ly0 + 4.0, h=1.35, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_callout_bubble(msp, "P4", lx0 + 188.0, ly0 + 23.0, lx0 + 169.0, ly0 + 23.0, r=2.5, suffix=f"{_b_p4['dia']}@{_b_p4['spacing']}")
    cad_title_underlined(msp, "STAGGERED CROSS-LINKS ARRANGEMENT (LVL. G / LVL. H)", f"({_b_p4['dia']} DIA ALTERNATE STAGGERED @ {_b_p4['spacing']} · SCALE 1:25)", lx0 + 88.0, ly0 - 11.0, h=1.55)

    # --- RIGHT SIDE: DYNAMIC PIER SHAFT SCHEDULE (P1..P7) + FLARED/STEPPED PIER CAP SCHEDULE (PC1..PC9) ---
    shaft_sched_ttl = (
        "PYLON TWIN-TOWER PIER SHAFT SCHEDULE" if pt == "pylon"
        else ("CIRCULAR COLUMN PIER SHAFT SCHEDULE" if pt == "circ"
              else ("MULTI-COLUMN PIER SHAFT SCHEDULE" if pt == "multi"
                    else ("HAMMERHEAD PIER SHAFT SCHEDULE" if pt == "hammer" else "WALL-TYPE PIER SHAFT SCHEDULE")))
    )
    p_marks = list(spec["pier_bars"].keys())
    p_range = f" ({p_marks[0]}..{p_marks[-1]})" if len(p_marks) >= 2 else ""
    w_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["pier_bars"].items()]
    row_h_p = min(22.0, max(13.0, 155.0 / max(1, len(w_rows))))
    y_after = _draw_schedule_table(msp, 558.0, 574.0, [18.0, 16.0, 78.0, 148.0], f"{shaft_sched_ttl}{p_range}", w_rows, row_h=row_h_p)
    c_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in spec["cap_bars"].items()]
    row_h_c = min(22.0, max(13.0, (y_after - 12.0 - 62.0 - 17.0) / max(1, len(c_rows))))
    _cap_kind_lbl3 = "FLAT" if cap_prof == "flat" else ("CHAMFERED" if cap_prof == "chamfered" else "FLARED")
    cap_sched_ttl = "STEPPED PIER CAP & PEDESTAL SCHEDULE (PC1A..PC9)" if is_stepped else f"{_cap_kind_lbl3} PIER CAP & PEDESTAL SCHEDULE (PC1..PC7)"
    _draw_schedule_table(msp, 558.0, y_after - 12.0, [18.0, 16.0, 78.0, 148.0], cap_sched_ttl, c_rows, row_h=row_h_c)

    enforce_cad_dxf_standards(doc)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_single_pile_pier_sheet(spec: dict[str, Any], sheet_id: str, out_path: Path) -> dict[str, Any]:
    if sheet_id == "02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar":
        return generate_sheet_02_wall_pier_and_cap(spec, out_path)
    return generate_sheet_01_pier_pile_cap(spec, out_path)


def generate_pile_pier_dxf(
    out_path: Path | str,
    sheet_id: str = "02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar",
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | dict[str, Any] | None = None,
    live_cover: float | dict[str, Any] | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
    spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a single parametric Pier / Pier Cap / Pile Cap DXF sheet driven by live rebar templates."""
    eff_spec = spec if isinstance(spec, dict) else build_pile_pier_spec(
        app_P=app_P,
        app_res=app_res,
        overrides=overrides,
        live_layers=live_layers,
        live_cover=live_cover,
        rebar_cfgs=rebar_cfgs,
    )
    return generate_single_pile_pier_sheet(eff_spec, sheet_id, Path(out_path))


def export_pile_pier_single_dxf(
    sheet_id: str = "02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar",
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | dict[str, Any] | None = None,
    live_cover: float | dict[str, Any] | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    """Export one Pier / Pier Cap / Pile Cap sheet as DXF bytes with live active-template reinforcement sync."""
    import tempfile

    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    spec = build_pile_pier_spec(
        app_P=app_P,
        app_res=app_res,
        overrides=ov,
        live_layers=live_layers,
        live_cover=live_cover,
        rebar_cfgs=rebar_cfgs,
    )
    valid_ids = {s["sheet_id"] for s in PILE_PIER_NAMED_SHEETS}
    sid = sheet_id if sheet_id in valid_ids else PILE_PIER_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="ppr_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_pile_pier_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    return raw, f"{sid}_{int(spec['n_piles'])}Piles_W{int(spec['W_pier_tot'])}.dxf"


def build_complete_pile_pier_pack(
    out_dir: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    render_previews: bool = False,
    live_layers: list[dict[str, Any]] | dict[str, Any] | None = None,
    live_cover: float | dict[str, Any] | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = build_pile_pier_spec(
        app_P=app_P,
        app_res=app_res,
        overrides=overrides,
        live_layers=live_layers,
        live_cover=live_cover,
        rebar_cfgs=rebar_cfgs,
    )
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
