"""Live 3D-to-2D Active-Template Rebar Overlay & IS:2502 BBS Sync for Formal 9-Sheet GFC (`v6.23.0` / K-93).

Guarantees a SINGLE SOURCE OF TRUTH across:
  1. Pure 3D Bridge DXF (`bridge_3d_pure_dxf_exporter.py`)
  2. Stage-3 1:1 3D-Synced 2D Slicer (`rebar_section_slicer_dxf.py`)
  3. Stage-3 Formal 9-Sheet Consultant GFC Pack (`SH03..SH08`)

Every change to an active rebar template (switching template, editing bar dia/count/spacing,
or drawing custom bars, hooks `90°/135°/180°/Z`, dots, or auto-stirrups in the Full-Screen
Mouse Designer) automatically flows through `_resolve_active_spray_groups_for_component()` ->
`evaluate_spray_groups_3d()` into BOTH the 2D GFC viewports AND the IS:2502 BBS schedules!
"""
from __future__ import annotations

import math
import re
from typing import Any, Callable

from gfc_engine.bbs_calculator import rebar_unit_weight_kg_m, round_cut_mm
from gfc_engine.master_schema import BBSRow

from .rebar_spray_engine import evaluate_spray_groups_3d
from .segment_ast_checker import _resolve_active_spray_groups_for_component

_AX_IDX = {"x": 0, "y": 1, "z": 2}


def _is_custom_group(ge: dict[str, Any]) -> bool:
    gid = str(ge.get("id") or "").lower()
    sp = ge.get("spray_spec") if isinstance(ge.get("spray_spec"), dict) else {}
    orig = str(ge.get("origin") or sp.get("origin") or "").lower()
    mk = str(ge.get("mark") or "").upper()
    if orig in ("mouse_2d", "auto_stirrup", "custom", "user_drawn"):
        return True
    if gid.startswith(("usr_", "custom_", "md_", "st_auto_", "as_")):
        return True
    if re.match(r"^(U|M|AS)\d+", mk):
        return True
    return False


def _layer_for_role(role: str, is_custom: bool = False, color_role: str = "") -> str:
    cr = str(color_role or "").lower().strip()
    if cr == "stirrup":
        return "REBAR_STIRRUP"
    if cr == "top_dash":
        return "REBAR_TOP_DASH"
    if cr == "sec":
        return "REBAR_SEC"
    if cr == "skin":
        return "REBAR_SKIN"
    if cr == "main":
        return "REBAR_MAIN"
    r = str(role or "main").lower()
    if r in ("tie", "tie_high", "tie_low", "step_hanger", "hinge_hoop", "ped_cage", "diamond_tie", "link", "stirrup", "spiral"):
        return "REBAR_STIRRUP"
    if r in ("top_bar", "deck_cont"):
        return "REBAR_TOP_DASH"
    if r in ("curtailed", "inner_ring", "sec", "dist", "step_u_bar"):
        return "REBAR_SEC"
    if r in ("skin", "haunch", "cb_loop"):
        return "REBAR_SKIN"
    if is_custom:
        return "REBAR_MAIN"
    return "REBAR_MAIN"


def _parse_spacing_mm(gap_label: str) -> float | None:
    m = re.search(r"@\s*(\d+(?:\.\d+)?)", str(gap_label or ""))
    if m:
        try:
            v = float(m.group(1))
            if 35.0 <= v <= 1000.0:
                return round(v, 0)
        except Exception:
            pass
    return None


def _shape_poly_for_group(ge: dict[str, Any]) -> tuple[str, list[tuple[float, float]]]:
    """Return `(shape_code, normalized_2d_polyline)` for the IS:2502 BBS shape sketch."""
    sh = str(ge.get("shape") or "00").upper().strip()
    role = str(ge.get("role") or "main").lower()
    desc = str(ge.get("desc") or "").lower()

    if "octag" in desc:
        return "SH_51_CLOSED_STIRRUP_135", [
            (0.32, 0.85), (0.68, 0.85), (0.86, 0.66), (0.86, 0.34),
            (0.68, 0.15), (0.32, 0.15), (0.14, 0.34), (0.14, 0.66), (0.32, 0.85),
        ]
    if "diamond" in desc or role == "diamond_tie":
        return "SH_51_CLOSED_STIRRUP_135", [(0.50, 0.86), (0.86, 0.50), (0.50, 0.14), (0.14, 0.50), (0.50, 0.86)]
    if "crosstie" in desc or "90/135" in desc or sh == "99":
        return "SH_99_CHAIR_BAR", [(0.22, 0.66), (0.12, 0.48), (0.88, 0.48), (0.88, 0.24)]
    if "spiral" in desc or "helix" in desc or sh in ("67", "77"):
        return "SH_77_HELICAL_SPIRAL", [
            (0.10, 0.28), (0.24, 0.78), (0.38, 0.22), (0.52, 0.78),
            (0.66, 0.22), (0.80, 0.78), (0.90, 0.45),
        ]
    if "z-bend" in desc or "z_bend" in desc or sh in ("34", "41"):
        return "SH_26_CRANKED_CURTAIL", [(0.10, 0.22), (0.28, 0.22), (0.28, 0.50), (0.72, 0.50), (0.72, 0.78), (0.90, 0.78)]
    if "180" in desc or sh in ("12", "13"):
        return "SH_12_DOUBLE_L_U", [
            (0.24, 0.72), (0.12, 0.72), (0.12, 0.44), (0.88, 0.44), (0.88, 0.72), (0.76, 0.72),
        ]
    if role in ("tie", "tie_high", "tie_low", "step_hanger", "hinge_hoop", "ped_cage", "stirrup", "link") or sh in ("51", "52", "56"):
        return "SH_51_CLOSED_STIRRUP_135", [
            (0.28, 0.68), (0.18, 0.82), (0.82, 0.82), (0.82, 0.18),
            (0.18, 0.18), (0.18, 0.82), (0.32, 0.72),
        ]
    if role == "step_u_bar" or sh in ("21", "26", "31") or "u-bar" in desc or "u bar" in desc or "double" in desc or "hook" in desc:
        return "SH_21_DEEP_U_CAP", [(0.14, 0.74), (0.14, 0.26), (0.86, 0.26), (0.86, 0.74)]
    if sh in ("11", "15") or "l-bar" in desc or "l bar" in desc:
        return "SH_11_L_BEND", [(0.18, 0.82), (0.18, 0.24), (0.84, 0.24)]
    if "crank" in desc or "bent" in desc:
        return "SH_26_CRANKED_CURTAIL", [(0.08, 0.26), (0.28, 0.26), (0.38, 0.74), (0.62, 0.74), (0.72, 0.26), (0.92, 0.26)]
    return "SH_00_STRAIGHT", [(0.10, 0.50), (0.90, 0.50)]


def build_live_bbs_rows_from_eval(
    live_entry: dict[str, Any] | None,
    sheet_group: str,
    num_members: int = 1,
    steel_grade: str = "Fe500D",
    exclude_subdomains: set[str] | None = None,
    only_subdomains: set[str] | None = None,
    max_rows: int = 8,
    mark_prefix: str = "",
) -> list[BBSRow]:
    """Convert evaluated `groups_eval` from the active template into formal IS:2502 `BBSRow` items."""
    if not isinstance(live_entry, dict):
        return []
    ev = live_entry.get("eval")
    if not isinstance(ev, dict):
        return []
    ge_list = ev.get("groups_eval") or []
    if not ge_list:
        return []

    excl = {s.lower() for s in (exclude_subdomains or set())}
    only = {s.lower() for s in (only_subdomains or set())} if only_subdomains else None

    filtered: list[dict[str, Any]] = []
    for ge in ge_list:
        if not isinstance(ge, dict):
            continue
        is_c = _is_custom_group(ge)
        sd = str(((ge.get("spray_spec") or {}).get("sub_domain")) or "").lower()
        if excl and sd in excl and not is_c:
            continue
        if only is not None and sd not in only and not is_c:
            continue
        if int(ge.get("sprayed_count") or 0) <= 0:
            continue
        filtered.append(ge)

    if not filtered:
        return []

    # Prioritize custom/user-drawn groups so they are NEVER dropped by max_rows!
    custom_ge = [g for g in filtered if _is_custom_group(g)]
    std_ge = [g for g in filtered if not _is_custom_group(g)]
    ordered = (std_ge[: max(1, max_rows - len(custom_ge))] + custom_ge)[:max_rows]

    rows: list[BBSRow] = []
    used_marks: set[str] = set()
    n_mem = max(1, int(num_members))
    for idx, ge in enumerate(ordered):
        raw_mk = str(ge.get("mark") or f"B{idx + 1}").strip().upper()[:5]
        mk = f"{mark_prefix}{raw_mk}" if (mark_prefix and not raw_mk.startswith(mark_prefix) and not _is_custom_group(ge)) else raw_mk
        mk = mk[:5]
        if mk in used_marks:
            mk = f"{mk[:3]}{idx + 1}"[:5]
        used_marks.add(mk)

        dia = max(8, min(40, int(round(float(ge.get("dia_mm") or 16)))))
        cnt_one = max(1, int(ge.get("sprayed_count") or 1))
        tot_bars = cnt_one * n_mem
        cut_mm = round_cut_mm(max(300.0, float(ge.get("cut_length_m") or 1.0) * 1000.0))
        tot_len_m = round(tot_bars * cut_mm / 1000.0, 3)
        uw = rebar_unit_weight_kg_m(dia)
        tot_wt = round(tot_len_m * uw, 2)
        spc_mm = _parse_spacing_mm(str(ge.get("gap_label") or ""))
        sh_code, sh_poly = _shape_poly_for_group(ge)
        desc = str(ge.get("desc") or "Active Template Bar").strip()
        if len(desc) > 28:
            desc = desc[:27].rstrip(" -/,(")

        rows.append(
            BBSRow(
                sheet_group=sheet_group,  # type: ignore[arg-type]
                bar_mark=mk,
                member_location=desc,
                shape_code=sh_code,  # type: ignore[arg-type]
                dia_mm=dia,
                spacing_mm=spc_mm,
                num_members=n_mem,
                bars_per_member=cnt_one,
                total_bars=tot_bars,
                leg_dims_mm={"L": round(cut_mm, 0)},
                bend_deduction_mm=0.0,
                lap_allowance_mm=0.0,
                cut_length_mm=cut_mm,
                total_length_m=tot_len_m,
                unit_wt_kg_m=uw,
                total_wt_kg=tot_wt,
                steel_grade=steel_grade,
                shape_poly_norm=sh_poly,
                shape_label_text=f"L={int(round(cut_mm))}",
            )
        )
    return rows


def build_slab_steel_trace(slab_design: dict[str, Any] | None, slab_eval: dict[str, Any] | None) -> dict[str, Any]:
    """Required -> designed -> drawn trace for the RCC solid slab main (bottom, longitudinal) and distribution bars.

    `slab_design` comes from the Stage-1 engine (`res.S`); `slab_eval` is the evaluated drawing template. Any value the
    payload does not carry is reported as "Not in the provided input" and the item stays UNVERIFIED.
    """
    NA = "Not in the provided input"
    sd = slab_design or {}
    groups = (((slab_eval or {}).get("eval") or {}).get("groups_eval")) or []

    def _grp(role_words: tuple[str, ...]) -> dict[str, Any] | None:
        for g in groups:
            if not isinstance(g, dict):
                continue
            mk = str(g.get("mark") or "").upper()
            if mk in role_words:
                return g
        return None

    def _per_m(g: dict[str, Any] | None) -> tuple[float | None, int | None, float | None]:
        if not g:
            return None, None, None
        dia = int(round(float(g.get("dia_mm") or 0)))
        lbl = str(g.get("gap_label") or "")
        sp = _parse_spacing_mm(lbl)
        if not sp:
            m_cc = re.match(r"\s*(\d+(?:\.\d+)?)\s*c/c", lbl)
            sp = float(m_cc.group(1)) if (m_cc and 35.0 <= float(m_cc.group(1)) <= 1000.0) else None
        if dia <= 0 or not sp:
            return None, dia or None, None
        return round(math.pi / 4.0 * dia * dia * 1000.0 / sp, 0), dia, float(sp)

    main_g, dist_g = _grp(("SL1", "DSL1")), _grp(("SL3", "DSL3"))
    a_main, d_main, s_main = _per_m(main_g)
    a_dist, d_dist, s_dist = _per_m(dist_g)
    a_req = sd.get("ast_req_mm2_m")
    a_min = sd.get("ast_min_mm2_m")
    a_des = max(a_req or 0.0, a_min or 0.0) if (a_req is not None or a_min is not None) else None

    rows: list[dict[str, Any]] = []
    if a_des is None:
        st_main = "UNVERIFIED"
        note_main = f"Stage-1 required steel: {NA}."
    elif a_main is None:
        st_main = "UNVERIFIED"
        note_main = f"Drawn main bar spacing: {NA}."
    else:
        st_main = "OK" if a_main >= a_des - 0.5 else "FAIL"
        note_main = f"Drawn {a_main:,.0f} mm2/m vs required max(Ast,req, Ast,min) {a_des:,.0f} mm2/m."
    rows.append({
        "item": "Main bottom bars (longitudinal, mid-span)",
        "required_mm2_m": None if a_des is None else round(a_des, 0),
        "designed": sd.get("bars_text") or NA,
        "drawn": (f"T{d_main} @ {int(s_main)} c/c" if a_main is not None else NA),
        "drawn_mm2_m": a_main,
        "status": st_main,
        "note": note_main,
    })
    # Distribution steel: the only rule in the provided input is the template text ">=20% Main" (SL-01 layer SL3);
    # the drawn SL3 is one mat each face, so compare one mat against 20 % of the drawn main steel.
    if a_main is None or a_dist is None:
        st_d, note_d, req_d = "UNVERIFIED", f"Distribution bars or main bars: {NA}.", None
    else:
        req_d = round(0.20 * a_main, 0)
        st_d = "OK" if a_dist >= req_d - 0.5 else "FAIL"
        note_d = "Rule used: '>=20% Main' from the built-in SL-01 template description (only basis in the provided input; IRC clause reference not supplied)."
    rows.append({
        "item": "Distribution bars (transverse, per mat)",
        "required_mm2_m": req_d,
        "designed": NA,
        "drawn": (f"T{d_dist} @ {int(s_dist)} c/c" if a_dist is not None else NA),
        "drawn_mm2_m": a_dist,
        "status": st_d,
        "note": note_d,
    })
    rows.append({
        "item": "Top bars / hogging, kerb and skew regions",
        "required_mm2_m": None,
        "designed": NA,
        "drawn": "Template value",
        "drawn_mm2_m": None,
        "status": "UNVERIFIED",
        "note": f"Stage-1 engine designs only the sagging main steel of a simply supported strip; top-face, kerb and skew design: {NA}.",
    })
    return {
        "source_design": "Stage-1 engine res.S" if sd else NA,
        "MEd_kNm_per_m": sd.get("MEd_kNm_per_m"),
        "d_eff_mm": sd.get("d_eff_mm"),
        "ast_req_mm2_m": a_req,
        "ast_min_mm2_m": a_min,
        "main_bar_from_design": bool((slab_eval or {}).get("main_bar_from_design")),
        "template": (slab_eval or {}).get("tpl_label"),
        "rows": rows,
        "all_ok": all(r["status"] == "OK" for r in rows[:2]),
    }


def evaluate_bridge_active_rebar_for_gfc(
    ctx: Any,
    user_tpl_cfg: dict[str, Any] | None = None,
    payload_tpls: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Evaluate real 3D sprayed rebar cages for EVERY active bridge concrete component (1:1 with Pure 3D DXF)."""
    out: dict[str, dict[str, Any]] = {}
    btype = str(ctx.bridge_type or "tbeam").lower()
    W = float(ctx.deck_w_mm)
    ds = float(ctx.slab_thk_mm)
    # `super_depth_mm` is the designed concrete depth D for girder / slab decks (wearing coat is extra, above it).
    D_sup = max(450.0, float(ctx.super_depth_mm) - (float(ctx.wc_thk_mm) if btype in ("boxb", "truss", "arch", "cs", "extra", "susp") else 0.0))
    L_sp = max(3000.0, float(ctx.spans_mm[0]) - float(ctx.exp_gap_mm or 0.0))

    # Girder decks span TRANSVERSELY between girders, so their main bars run across the bridge. The solid-slab
    # default SL-01 has its main bars along the span (right for an RCC solid-slab bridge, wrong for a girder deck).
    # Unless the user picked or edited a deck template, girder bridges use the transverse-main deck template SL-06
    # (the 3D DXF exporter already does this for PSC I-girders).
    def _user_chose(comp_key: str) -> bool:
        cfg = user_tpl_cfg if isinstance(user_tpl_cfg, dict) else {}
        pt = payload_tpls if isinstance(payload_tpls, dict) else {}
        if cfg.get(comp_key):
            return True
        if isinstance(pt.get(comp_key), dict) and str((pt.get(comp_key) or {}).get("mode") or "auto") != "auto":
            return True
        try:
            from .rebar_template_store import get_store_snapshot as _snap
            return bool(((_snap() or {}).get("default_templates") or {}).get(comp_key))
        except Exception:
            return False

    girder_deck_default = None
    if btype in ("tbeam", "psci", "splate", "sbox") and not _user_chose("deck_slab"):
        girder_deck_default = "SL-06"

    def _reshape_pier_rect_cutwater_eval(ev: dict[str, Any], prms: dict[str, Any], cov: float) -> None:
        """Conformally reshape `pier_rect` 3D rebar polylines to match `semicircular` or 60° `pointed` cutwater noses."""
        cw = str(prms.get("pier_wall_cutwater") or "").strip().lower()
        if cw not in ("semicircular", "pointed"):
            return
        bx = max(600.0, float(prms.get("bx") or 4500.0))
        by = max(400.0, float(prms.get("by") or 1200.0))
        rt = 0.5 * by
        hw_l = max(250.0, 0.5 * (bx - by))
        cov_in = max(35.0, float(cov or 50.0))
        r_in = max(60.0, rt - cov_in)
        nose = rt * 1.45

        def _build_loop(c_off: float) -> tuple[list[tuple[float, float]], float, float]:
            r_c = max(40.0, rt - c_off)
            if cw == "pointed":
                l_sl = math.hypot(rt, nose)
                u_sh = max(60.0, hw_l - c_off * (l_sl - nose) / max(1.0, rt))
                u_ap = max(u_sh + 40.0, hw_l + nose - c_off * l_sl / max(1.0, rt))
                pts = [
                    (u_ap, 0.0),
                    (u_sh, r_c),
                    (-u_sh, r_c),
                    (-u_ap, 0.0),
                    (-u_sh, -r_c),
                    (u_sh, -r_c),
                    (u_ap, 0.0),
                ]
                return pts, u_sh, u_ap
            # Semicircular stadium loop starting at right apex (+hw_l + r_c, 0)
            pts: list[tuple[float, float]] = []
            n_arc = 12
            for k in range(n_arc + 1):
                a = 0.0 + (0.5 * math.pi) * k / n_arc
                pts.append((hw_l + r_c * math.cos(a), r_c * math.sin(a)))
            for k in range(n_arc + 1):
                a = 0.5 * math.pi + math.pi * k / n_arc
                pts.append((-hw_l + r_c * math.cos(a), r_c * math.sin(a)))
            for k in range(1, n_arc + 1):
                a = -0.5 * math.pi + (0.5 * math.pi) * k / n_arc
                pts.append((hw_l + r_c * math.cos(a), r_c * math.sin(a)))
            return pts, hw_l, hw_l + r_c

        tie_loop, u_sh_in, u_ap_in = _build_loop(cov_in)

        def _sample_loop_with_normals(loop_pts: list[tuple[float, float]], n_pts: int) -> list[tuple[float, float, float, float]]:
            segs: list[tuple[float, float, float, float, float]] = []
            tot_len = 0.0
            for idx in range(len(loop_pts) - 1):
                x0, y0 = loop_pts[idx]
                x1, y1 = loop_pts[idx + 1]
                ds_seg = math.hypot(x1 - x0, y1 - y0)
                if ds_seg > 1e-6:
                    segs.append((x0, y0, x1, y1, ds_seg))
                    tot_len += ds_seg
            if not segs or tot_len <= 1e-6 or n_pts <= 0:
                return []
            res_pts: list[tuple[float, float, float, float]] = []
            for k in range(n_pts):
                target = (tot_len * k) / float(n_pts)
                acc = 0.0
                for x0, y0, x1, y1, ds_seg in segs:
                    if acc + ds_seg >= target - 1e-6:
                        frac = max(0.0, min(1.0, (target - acc) / ds_seg))
                        px = x0 + frac * (x1 - x0)
                        py = y0 + frac * (y1 - y0)
                        # Loop is CCW -> inward normal points left of segment vector: (-dy/ds, +dx/ds)
                        nx = -(y1 - y0) / ds_seg
                        ny = (x1 - x0) / ds_seg
                        # At pointed/curved nose apex (|py| near 0, |px| past shoulder), hook straight inward along X-axis!
                        if abs(px) > u_sh_in - 10.0 and abs(py) < 0.35 * r_in:
                            nx = -1.0 if px > 0.0 else 1.0
                            ny = 0.0
                        res_pts.append((px, py, nx, ny))
                        break
                    acc += ds_seg
            return res_pts

        for ge in (ev.get("groups_eval") or []):
            if not isinstance(ge, dict):
                continue
            polys = ge.get("polylines_3d_mm") or []
            if not polys:
                continue
            role = str(ge.get("role") or "").lower()
            dia = float(ge.get("dia_mm") or 16.0)
            if role == "main":
                bar_loop, _, _ = _build_loop(cov_in + 12.0 + 0.5 * dia)
                n_bars = len(polys)
                placed = _sample_loop_with_normals(bar_loop, n_bars)
                if len(placed) == n_bars:
                    new_polys: list[list[list[float]]] = []
                    hk_len = min(220.0, max(100.0, r_in * 0.42))
                    for pl, (px, py, nx, ny) in zip(polys, placed):
                        zs = [float(pt[2]) for pt in pl]
                        z_bot = min(zs)
                        z_top = max(zs)
                        if len(pl) >= 4:
                            new_polys.append([
                                [round(px + nx * hk_len, 1), round(py + ny * hk_len, 1), round(z_bot, 1)],
                                [round(px, 1), round(py, 1), round(z_bot, 1)],
                                [round(px, 1), round(py, 1), round(z_top, 1)],
                                [round(px + nx * hk_len, 1), round(py + ny * hk_len, 1), round(z_top, 1)],
                            ])
                        else:
                            new_polys.append([
                                [round(px, 1), round(py, 1), round(z_bot, 1)],
                                [round(px, 1), round(py, 1), round(z_top, 1)],
                            ])
                    ge["polylines_3d_mm"] = new_polys
            elif role in ("tie", "cap_grid", "hinge_hoop"):
                new_polys = []
                for pl in polys:
                    z_mid = sum(float(pt[2]) for pt in pl) / max(1, len(pl))
                    new_polys.append([[round(px, 1), round(py, 1), round(z_mid, 1)] for px, py in tie_loop])
                ge["polylines_3d_mm"] = new_polys
            elif role == "diamond_tie":
                x_lim = max(80.0, u_sh_in - 20.0)
                y_lim = max(40.0, r_in - 20.0)
                new_polys = []
                for pl in polys:
                    new_polys.append([
                        [round(max(-x_lim, min(x_lim, float(pt[0]))), 1), round(max(-y_lim, min(y_lim, float(pt[1]))), 1), round(float(pt[2]), 1)]
                        for pt in pl
                    ])
                ge["polylines_3d_mm"] = new_polys
            elif role == "link":
                x_core = max(80.0, u_sh_in - 60.0)
                x_long = max(120.0, u_ap_in - 45.0)
                y_lim = max(40.0, r_in - 15.0)
                new_polys = []
                for pl in polys:
                    xs = [float(pt[0]) for pt in pl]
                    ys = [float(pt[1]) for pt in pl]
                    dx_s = max(xs) - min(xs)
                    dy_s = max(ys) - min(ys)
                    if dx_s > dy_s * 1.3:
                        # Longitudinal link along X
                        new_polys.append([
                            [round(max(-x_long, min(x_long, float(pt[0]))), 1), round(max(-y_lim, min(y_lim, float(pt[1]))), 1), round(float(pt[2]), 1)]
                            for pt in pl
                        ])
                    else:
                        # Transverse cross-link across Y -> scale X smoothly into straight core [-x_core, +x_core]
                        x_mid = 0.5 * (min(xs) + max(xs))
                        if abs(x_mid) <= x_core + 10.0:
                            new_polys.append([
                                [round(max(-x_core, min(x_core, float(pt[0]))), 1), round(max(-y_lim, min(y_lim, float(pt[1]))), 1), round(float(pt[2]), 1)]
                                for pt in pl
                            ])
                if new_polys:
                    ge["polylines_3d_mm"] = new_polys

    def _eval_one(
        comp_key: str,
        studio_comp: str,
        params_mm: dict[str, Any],
        max_vis: int = 180,
        cfg_comp_key: str | None = None,
        preferred_template_id: str | None = None,
    ) -> None:
        try:
            lookup_key = cfg_comp_key or comp_key
            eff_tpls = payload_tpls
            if comp_key == "deck_slab" and studio_comp == "solid_slab" and girder_deck_default:
                eff_tpls = dict(payload_tpls or {})
                eff_tpls["deck_slab"] = {"mode": "manual", "templateId": girder_deck_default}
            prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
                studio_comp,
                lookup_key,
                params_mm,
                user_tpl_cfg=user_tpl_cfg,
                payload_rebar_templates=eff_tpls,
                preferred_template_id=preferred_template_id,
            )
            # If stepped pier cap (`PC-05` preferred) resolved to a flat saved store default without stepped roles,
            # upgrade to `PC-05` unless the user explicitly selected a template for this session payload.
            if comp_key == "pier_cap" and preferred_template_id == "PC-05" and sgroups:
                _explicit_sess = bool(
                    (isinstance(user_tpl_cfg, dict) and user_tpl_cfg.get(lookup_key))
                    or (isinstance(payload_tpls, dict) and isinstance(payload_tpls.get(lookup_key), dict) and str((payload_tpls.get(lookup_key) or {}).get("mode") or "auto") != "auto")
                )
                _has_step_roles = any(str(g.get("role") or "").lower() in ("main_high", "main_low", "step_hanger") for g in sgroups if isinstance(g, dict))
                if not _explicit_sess and not _has_step_roles:
                    eff_st = dict(payload_tpls or {})
                    eff_st[lookup_key] = {"mode": "manual", "templateId": "PC-05"}
                    prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
                        studio_comp,
                        lookup_key,
                        params_mm,
                        user_tpl_cfg=user_tpl_cfg,
                        payload_rebar_templates=eff_st,
                        preferred_template_id="PC-05",
                    )
            if eff_tpls is not payload_tpls:
                tpl_lbl = f"Built-in Default ({girder_deck_default}) - girder deck, transverse main bars"
            if not sgroups:
                return
            ev = evaluate_spray_groups_3d(studio_comp, prms, cov, sgroups, max_vis_per_instance=max_vis)
            if studio_comp == "pier_rect":
                _reshape_pier_rect_cutwater_eval(ev, prms, cov)
            ge_list = ev.get("groups_eval") or []
            custom_marks = [str(g.get("mark") or "") for g in ge_list if _is_custom_group(g) and g.get("mark")]
            out[comp_key] = {
                "comp_key": comp_key,
                "studio_comp": studio_comp,
                "params_mm": prms,
                "cover_mm": cov,
                "tpl_label": str(tpl_lbl or studio_comp),
                "spray_groups": sgroups,
                "eval": ev,
                "custom_marks": custom_marks,
                "total_steel_kg": float(ev.get("total_steel_kg") or 0.0),
            }
        except Exception:
            pass

    # 1. Superstructure / Box Culvert
    if btype == "boxb":
        bc = ctx.box_culvert_mm or {}
        n_cells = max(1, int(round(bc.get("n_cells", ctx.n_spans or 2))))
        tw = float(bc.get("tw_mm", 400.0))
        Hc = float(bc.get("cell_h_mm", 3500.0))
        cell_w = max(1500.0, float(bc.get("cell_w_mm", ctx.spans_mm[0])))
        _eval_one("box_culvert", "box_2cell", {"nCells": n_cells, "cellW": cell_w, "cellH": Hc, "wallT": tw, "barrel": W})
    elif btype == "slab":
        sl_params = {"slW": W, "slD": D_sup, "slL": L_sp}
        _eval_one("rcc_girder", "solid_slab", sl_params)
        _eval_one("deck_slab", "solid_slab", sl_params)
        # The built-in default template carries a fixed main bar (SL1 T25 @ 100) that is not linked to the Stage-1
        # design. When the user has not chosen or edited a template, draw the main bar the engine designed.
        sd = getattr(ctx, "slab_design", None) or {}
        cur = out.get("rcc_girder") or {}
        if sd.get("bar_dia_mm") and sd.get("bar_spacing_mm") and str(cur.get("tpl_label") or "").startswith("Built-in Default"):
            from .rebar_studio_engine import default_spec_for_component

            base = default_spec_for_component("solid_slab")
            layers = [dict(ly) for ly in base["layers"]]
            for ly in layers:
                if ly.get("role") == "main" and ly.get("mode") == "spacing":
                    ly["dia"] = int(sd["bar_dia_mm"])
                    ly["qty"] = int(round(float(sd["bar_spacing_mm"])))
            live = {
                "templateId": base.get("templateId") or "solid_slab",
                "liveStudioState": {
                    "activeComp": "solid_slab",
                    "cover": base.get("cover"),
                    "layers": layers,
                    "activePattern": base.get("activePattern"),
                    "cutRatio": base.get("cutRatio"),
                    "stirrupZone": base.get("stirrupZone"),
                },
            }
            design_cfg = dict(user_tpl_cfg or {})
            design_cfg["rcc_girder"] = live
            design_cfg["deck_slab"] = live
            saved_cfg = user_tpl_cfg
            user_tpl_cfg = design_cfg
            _eval_one("rcc_girder", "solid_slab", sl_params)
            _eval_one("deck_slab", "solid_slab", sl_params)
            user_tpl_cfg = saved_cfg
            for ck in ("rcc_girder", "deck_slab"):
                if ck in out:
                    out[ck]["tpl_label"] = f"Built-in Default ({base.get('templateId', 'SL-01')}) - main bar from Stage-1 design"
                    out[ck]["main_bar_from_design"] = True
        try:
            ctx.slab_steel_trace = build_slab_steel_trace(sd, out.get("rcc_girder"))
        except Exception:
            ctx.slab_steel_trace = {}
    elif btype in ("box", "extra"):
        pb = ctx.psc_box_mm or {}
        _eval_one(
            "rcc_girder",
            "psc_box_1cell",
            {
                "deckW": W,
                "boxD": D_sup,
                "botW": max(W * 0.44, float(pb.get("w_bot_box_mm", W - 3800.0))),
                "webT": max(320.0, float(pb.get("web_thk_mm", 400.0))),
                "topT": max(240.0, float(pb.get("top_slab_mm", ds))),
                "botT": max(220.0, float(pb.get("bot_slab_mm", 260.0))),
                "span": L_sp,
            },
        )
        _eval_one("deck_slab", "solid_slab", {"slW": W, "slD": ds, "slL": L_sp})
    elif btype == "psci":
        _eval_one(
            "rcc_girder",
            "psci_girder",
            {
                "deckW": W,
                "girderD": D_sup,
                "webB": float(ctx.web_thk_mm or 280.0),
                "bulbW": float(ctx.bulb_w_mm or 650.0),
                "slabT": ds,
                "span": L_sp,
                "nGirders": int(ctx.n_girders or 4),
                "girderYmm": list(ctx.girder_y_mm or []),
            },
        )
        _eval_one("deck_slab", "solid_slab", {"slW": W, "slD": ds, "slL": L_sp})
    else:
        if ctx.family != "steel_composite":
            _eval_one(
                "rcc_girder",
                "tbeam_3g",
                {
                    "deckW": W,
                    "girderD": D_sup,
                    "webB": float(ctx.web_thk_mm or 400.0),
                    "slabT": ds,
                    "span": L_sp,
                    "nGirders": int(ctx.n_girders or 3),
                    "girderYmm": list(ctx.girder_y_mm or []),
                },
            )
        _eval_one("deck_slab", "solid_slab", {"slW": W, "slD": ds, "slL": L_sp})

    # 2. Cross-Girder / End Diaphragm
    if btype in ("tbeam", "psci"):
        cg_l = max(4200.0, W - 900.0)
        cg_d = max(1050.0, ctx.super_depth_mm - 200.0)
        _eval_one("cross_girder", "cross_girder", {"cgL": cg_l, "cgD": cg_d, "cgW": 350.0})

    # 3. Pier Cap & Pier Shaft
    if ctx.n_spans >= 2 and btype != "boxb":
        _p_meta_vals = [pm for pm in (getattr(ctx, "pier_site_meta", None) or {}).values() if isinstance(pm, dict)]
        _gov_pm = next(
            (pm for pm in _p_meta_vals if bool(pm.get("is_stepped_cap")) or float(pm.get("cap_step_mm") or 0.0) > 10.0),
            (_p_meta_vals[0] if _p_meta_vals else {}),
        )
        _cap_step_h = max(0.0, float(_gov_pm.get("cap_step_mm") or 0.0)) if (bool(_gov_pm.get("is_stepped_cap")) or float(_gov_pm.get("cap_step_mm") or 0.0) > 10.0) else 0.0
        _step_side = str(_gov_pm.get("step_side") or "left").strip().lower()
        if _step_side not in ("left", "right"):
            _step_side = "left"
        _base_ped_h = max(120.0, float(getattr(ctx, "ped_thk_mm", 350) or 350.0))
        _ped_hl = max(120.0, float(_gov_pm.get("ped_h_left_mm") or _base_ped_h))
        _ped_hr = max(120.0, float(_gov_pm.get("ped_h_right_mm") or _base_ped_h))
        _twin_off = max(0.0, float(getattr(ctx, "pier_twin_offset_mm", 0.0) or 0.0))
        _pc_prof = str(getattr(ctx, "pier_cap_profile", "curved") or "curved").strip().lower()
        _pc_geo: dict[str, Any] = {
            "capL": float(ctx.pier_cap_l_trans_mm or (W - 600.0)),
            "capW": float(ctx.pier_cap_w_long_mm or 2100.0),
            "capD": float(ctx.pier_cap_h_mm or 1350.0),
            "capStepH": _cap_step_h,
            "stepSide": _step_side,
            "pedHL": _ped_hl,
            "pedHR": _ped_hr,
            "pierTwinOff": _twin_off,
            "pier_cap_profile": _pc_prof,
            "nGirders": int(getattr(ctx, "n_girders", 3) or 3),
            "girderYmm": list(getattr(ctx, "girder_y_mm", None) or []),
        }
        _eval_one(
            "pier_cap",
            "pier_cap",
            _pc_geo,
            preferred_template_id="PC-05" if _cap_step_h > 10.0 else None,
        )
        if str(ctx.pier_type).lower() in ("wall", "hammer", "pylon"):
            _eval_one(
                "pier_stem",
                "pier_rect",
                {
                    "bx": float(ctx.pier_wall_w_mm or 4500.0),
                    "by": float(ctx.pier_wall_t_mm or 1200.0),
                    "hz": float(ctx.pier_shaft_h_mm or 6000.0),
                    "pier_wall_cutwater": str(getattr(ctx, "pier_wall_cutwater", "semicircular") or "semicircular").strip().lower(),
                    "pier_type": str(ctx.pier_type or "wall").strip().lower(),
                    "pier_cap_profile": _pc_prof,
                },
            )
        else:
            col_ys = list(ctx.pier_col_y_mm) if ctx.pier_col_y_mm else [0.0]
            _eval_one(
                "pier_stem",
                "pier_circ",
                {
                    "dia": float(ctx.pier_col_dia_mm or 1200.0),
                    "hz": float(ctx.pier_shaft_h_mm or 6000.0),
                    "colYmm": col_ys,
                },
            )

    # 4. Abutment & Foundation
    if btype != "boxb":
        _eval_one(
            "abutment",
            "abutment",
            {
                "abL": W,
                "abH": max(1800.0, float(ctx.abut_stem_h_mm or 3800.0)),
                "abT": float(ctx.abut_stem_t_mm or 900.0),
                "capH": float(ctx.abut_cap_h_mm or 900.0),
            },
        )
        def _eval_foundation(out_key: str, *, is_abut: bool) -> None:
            fkind = str(ctx.abut_found_kind if is_abut else ctx.pier_found_kind).lower()
            fw = float(ctx.abut_cap_fnd_w_mm if is_abut else ctx.pier_cap_fnd_w_mm)
            fl = float(ctx.abut_cap_fnd_l_mm if is_abut else ctx.pier_cap_fnd_l_mm)
            fh = float(ctx.abut_cap_fnd_h_mm if is_abut else ctx.pier_cap_fnd_h_mm)
            cfg_key = out_key if (
                (isinstance(user_tpl_cfg, dict) and out_key in user_tpl_cfg)
                or (isinstance(payload_tpls, dict) and out_key in payload_tpls)
            ) else "foundation"
            if "well" in fkind:
                wd = float(
                    (getattr(ctx, "abut_well_outer_d_mm", 0.0) or ctx.well_outer_d_mm or 6000.0)
                    if is_abut
                    else (ctx.well_outer_d_mm or 6000.0)
                )
                wid = float(
                    (getattr(ctx, "abut_well_inner_d_mm", 0.0) or ctx.well_inner_d_mm or 0.0)
                    if is_abut
                    else (ctx.well_inner_d_mm or 0.0)
                )
                stein_t = round(max(450.0, 0.5 * (wd - wid))) if (0.0 < wid < wd - 300.0) else round(max(450.0, wd * 0.16))
                well_h = float(
                    (getattr(ctx, "abut_well_len_mm", 0.0) or 12000.0)
                    if is_abut
                    else (getattr(ctx, "pier_well_len_mm", 0.0) or 12000.0)
                )
                _eval_one(
                    out_key,
                    "well_caisson",
                    {"wellDia": wd, "steinT": stein_t, "wellH": well_h, "capD": fh},
                    max_vis=90,
                    cfg_comp_key=cfg_key,
                )
            elif "open" in fkind or "raft" in fkind:
                prof_f = str(getattr(ctx, "footing_profile", "sloped") or "sloped").strip().lower()
                if prof_f not in ("flat", "sloped", "stepped"):
                    prof_f = "sloped"
                ed_f = round(
                    min(
                        fh,
                        max(
                            500.0,
                            float(getattr(ctx, "abut_foot_edge_h_mm", 0.5 * fh) or (0.5 * fh))
                            if is_abut
                            else (0.52 * fh),
                        ),
                    )
                )
                stem_f = float(
                    ctx.abut_stem_t_mm
                    if is_abut
                    else (
                        ctx.pier_wall_t_mm
                        if str(ctx.pier_type).lower() in ("wall", "hammer", "pylon")
                        else ctx.pier_col_dia_mm
                    )
                )
                toe_f = (
                    float(getattr(ctx, "abut_toe_w_mm", 0.22 * fw) or (0.22 * fw))
                    if is_abut
                    else round(0.5 * max(400.0, fw - stem_f))
                )
                _eval_one(
                    out_key,
                    "open_footing",
                    {
                        "ftX": fw,
                        "ftY": fl,
                        "ftD": fh,
                        "footing_profile": prof_f,
                        "isSlopedRaft": (prof_f == "sloped"),
                        "edgeD": ed_f if prof_f != "flat" else fh,
                        "toeL": toe_f,
                        "stemT": stem_f,
                    },
                    max_vis=90,
                    cfg_comp_key=cfg_key,
                )
            else:
                pdia = float(ctx.abut_pile_dia_mm if is_abut else ctx.pier_pile_dia_mm)
                plen = float(ctx.abut_pile_len_mm if is_abut else ctx.pier_pile_len_mm)
                nx = max(1, int(ctx.abut_pile_n_long if is_abut else ctx.pier_pile_n_long))
                ny = max(1, int(ctx.abut_pile_n_trans if is_abut else ctx.pier_pile_n_trans))
                p_lo_raw = float((getattr(ctx, "abut_pile_pitch_long_mm", 0.0) if is_abut else getattr(ctx, "pier_pile_pitch_long_mm", 0.0)) or 0.0)
                p_tr_raw = float((getattr(ctx, "abut_pile_pitch_trans_mm", 0.0) if is_abut else getattr(ctx, "pier_pile_pitch_trans_mm", 0.0)) or 0.0)
                max_px_s = max(0.0, fw - max(1.25 * pdia, pdia + 300.0))
                max_py_s = max(0.0, fl - max(1.25 * pdia, pdia + 300.0))
                px_s = min(max_px_s, (nx - 1) * p_lo_raw) if (nx > 1 and p_lo_raw > 0.0) else max(0.0, fw - 2.0 * pdia)
                py_s = min(max_py_s, (ny - 1) * p_tr_raw) if (ny > 1 and p_tr_raw > 0.0) else max(0.0, fl - 2.0 * pdia)
                xs_p = [0.0] if nx == 1 else [-0.5 * px_s + i * (px_s / (nx - 1)) for i in range(nx)]
                ys_p = [0.0] if ny == 1 else [-0.5 * py_s + j * (py_s / (ny - 1)) for j in range(ny)]
                p_centers = [[dxp, dyp] for dxp in xs_p for dyp in ys_p]
                _eval_one(
                    out_key,
                    "pile_cap",
                    {"pcX": fw, "pcY": fl, "pcD": fh, "pileDia": pdia, "pileLen": plen, "pileCentersMm": p_centers},
                    max_vis=90,
                    cfg_comp_key=cfg_key,
                )

        # Primary foundation (Pier on multi-span / Abutment on 1-span — preserves backward compatibility!)
        _eval_foundation("foundation", is_abut=(ctx.n_spans < 2))
        # Dedicated Abutment foundation (ALWAYS evaluated with exact Abutment kind, dia, len, well/footing dims!)
        _eval_foundation("abut_foundation", is_abut=True)

    return out


# =============================================================================
# 2D VIEWPORT LIVE REBAR SLICER & ELEVATION PROJECTOR (FOR SH03..SH08)
# =============================================================================
def slice_live_rebar_section_into_vp(
    vp: Any,
    live_entry: dict[str, Any] | None,
    *,
    cut_axis: str,
    cut_val: float,
    u_axis: str,
    v_axis: str,
    map_uv_fn: Callable[[float, float], tuple[float, float]],
    filter_pt_fn: Callable[[tuple[float, float, float]], bool] | None = None,
    only_subdomains: set[str] | None = None,
    exclude_subdomains: set[str] | None = None,
    slice_tol_mm: float = 340.0,
    dot_radius_scale: float = 0.50,
    bounds_uv: tuple[float, float, float, float] | None = None,
) -> dict[str, Any]:
    """Slice active-template 3D `groups_eval` at `cut_axis = cut_val` and render crisp 2D dots & in-plane stirrups/bars into `vp`."""
    res_meta = {"drawn": False, "dots": 0, "polys": 0, "marks": [], "custom_marks": []}
    if not isinstance(live_entry, dict) or not isinstance(live_entry.get("eval"), dict):
        return res_meta

    c_i = _AX_IDX[cut_axis.lower()]
    u_i = _AX_IDX[u_axis.lower()]
    v_i = _AX_IDX[v_axis.lower()]
    only = {s.lower() for s in only_subdomains} if only_subdomains else None
    excl = {s.lower() for s in (exclude_subdomains or set())}

    drawn_dots: list[tuple[float, float]] = []
    seen_marks: list[str] = []
    seen_custom: list[str] = []

    def _in_bounds(uu: float, vv: float) -> bool:
        if bounds_uv is None:
            return True
        return (bounds_uv[0] <= uu <= bounds_uv[1]) and (bounds_uv[2] <= vv <= bounds_uv[3])

    def _add_dot(uu: float, vv: float, dia_v: float, role_lyr: str = "REBAR_MAIN") -> None:
        if not _in_bounds(uu, vv):
            return
        for dx, dy in drawn_dots:
            if (uu - dx) ** 2 + (vv - dy) ** 2 < 25.0:
                return
        drawn_dots.append((uu, vv))
        if hasattr(vp, "rebar_dot"):
            vp.rebar_dot((uu, vv), dia_mm=float(dia_v), role_layer=role_lyr)
        else:
            vp.circle((uu, vv), max(7.0, min(22.0, float(dia_v) * dot_radius_scale)), layer="REBAR_DOT", solid_fill=True)
        res_meta["dots"] += 1

    cad_cfg = getattr(getattr(vp, "sh", None), "cad_cfg", {}) or {}
    use_d2d = bool(cad_cfg.get("use_template_drafting_2d", True))
    d2d_vkey = "cross_section" if cut_axis.lower() == "y" else ("plan" if cut_axis.lower() == "z" else "elevation")

    for ge in (live_entry["eval"].get("groups_eval") or []):
        if not isinstance(ge, dict):
            continue
        sd = str(((ge.get("spray_spec") or {}).get("sub_domain")) or ge.get("sub_domain") or "").lower()
        if not sd and str(ge.get("role") or "").lower() == "ped_cage":
            sd = "pedestals"
        if excl and sd in excl:
            continue
        if only is not None and sd not in only:
            continue
        polys = ge.get("polylines_3d_mm") or []
        if not polys:
            continue

        d2d = ge.get("drafting_2d") if isinstance(ge.get("drafting_2d"), dict) else {}
        d2d_v = ((d2d.get("views") or {}).get(d2d_vkey) or {}) if use_d2d else {}
        d2d_repr = str(d2d_v.get("repr") or "").lower()
        if use_d2d and d2d_repr == "hidden":
            continue

        is_cust = _is_custom_group(ge)
        role = str(ge.get("role") or "main").lower()
        lyr = _layer_for_role(role, is_custom=is_cust, color_role=str(d2d.get("color_role") or ""))
        dia = float(ge.get("dia_mm") or 16.0)
        mk = str(ge.get("mark") or "").upper()
        grp_hit = False

        # Candidate in-plane polylines near `cut_val`: collect `(dist_to_cut, pts_2d)`
        inplane_cands: list[tuple[float, list[tuple[float, float]]]] = []

        for poly in polys:
            if not poly or len(poly) < 2:
                continue
            if filter_pt_fn is not None:
                mid_pt = poly[len(poly) // 2]
                if not filter_pt_fn((float(mid_pt[0]), float(mid_pt[1]), float(mid_pt[2]))):
                    continue

            cs = [float(p[c_i]) for p in poly]
            us = [float(p[u_i]) for p in poly]
            vs = [float(p[v_i]) for p in poly]
            c_span = max(cs) - min(cs)
            uv_span = max(max(us) - min(us), max(vs) - min(vs))

            # Case 0: Helical spiral confinement ring cut horizontally (`cut_axis == "z"`): render full circular ring!
            desc_l = str(ge.get("desc") or "").lower()
            is_helix_tie = (
                role in ("tie", "spiral")
                and ("spiral" in desc_l or "helix" in desc_l or str((ge.get("spray_spec") or {}).get("kind") or "").lower() == "helix")
                and cut_axis.lower() == "z"
                and (min(cs) - 50.0 <= cut_val <= max(cs) + 50.0)
                and len(poly) >= 12
                and uv_span > 150.0
            )
            if is_helix_tie and not (use_d2d and d2d_repr == "dot"):
                u_c_raw = 0.5 * (min(us) + max(us))
                v_c_raw = 0.5 * (min(vs) + max(vs))
                r_raw = 0.25 * ((max(us) - min(us)) + (max(vs) - min(vs)))
                cu_m, cv_m = map_uv_fn(u_c_raw, v_c_raw)
                ring_pts = [
                    (cu_m + r_raw * math.cos(2.0 * math.pi * k_ang / 36.0), cv_m + r_raw * math.sin(2.0 * math.pi * k_ang / 36.0))
                    for k_ang in range(37)
                ]
                if any(_in_bounds(px, py) for px, py in ring_pts):
                    inplane_cands.append((0.0, ring_pts))
            # Case 1: Bar runs predominantly along `cut_axis` (or template marks it as `dot` in this view) -> DOT!
            elif (not (use_d2d and d2d_repr == "profile")) and (c_span > max(120.0, uv_span * 1.15) or (use_d2d and d2d_repr == "dot")):
                for k in range(len(poly) - 1):
                    c0, c1 = cs[k], cs[k + 1]
                    if (c0 - cut_val) * (c1 - cut_val) <= 0.0 and abs(c1 - c0) > 1e-4:
                        t = (cut_val - c0) / (c1 - c0)
                        ru = us[k] + t * (us[k + 1] - us[k])
                        rv = vs[k] + t * (vs[k + 1] - vs[k])
                        uu, vv = map_uv_fn(ru, rv)
                        _add_dot(uu, vv, dia, role_lyr=lyr)
                        grp_hit = True
            elif not (use_d2d and d2d_repr == "dot"):
                # Case 2: In-plane stirrup / tie / loop / hook / crosstie lying in the `(u, v)` plane!
                c_mid = 0.5 * (min(cs) + max(cs))
                dist_c = abs(c_mid - cut_val)
                if dist_c <= max(slice_tol_mm, 1200.0):
                    pts_2d: list[tuple[float, float]] = []
                    for pt in poly:
                        uu, vv = map_uv_fn(float(pt[u_i]), float(pt[v_i]))
                        pts_2d.append((uu, vv))
                    if len(pts_2d) >= 2 and any(_in_bounds(px, py) for px, py in pts_2d):
                        inplane_cands.append((dist_c, pts_2d))

        if inplane_cands:
            inplane_cands.sort(key=lambda x: x[0])
            best_d = inplane_cands[0][0]
            # Keep ALL shapes sitting in the exact nearest plane (so multi-bar custom crossties in one plane all appear!),
            # while skipping duplicate copies at other stations along `cut_axis`!
            plane_tol = 35.0
            chosen_polys = [p2 for d, p2 in inplane_cands if d <= best_d + plane_tol]
            # Cap identical copies on huge slabs/spirals
            for p2 in chosen_polys[:10]:
                vp.poly(p2, layer=lyr, closed=False)
                res_meta["polys"] += 1
                grp_hit = True

        if grp_hit and mk:
            if mk not in seen_marks:
                seen_marks.append(mk)
            if is_cust and mk not in seen_custom:
                seen_custom.append(mk)

    res_meta["drawn"] = (res_meta["dots"] + res_meta["polys"]) > 0
    res_meta["marks"] = seen_marks
    res_meta["custom_marks"] = seen_custom
    return res_meta


def project_live_rebar_elevation_into_vp(
    vp: Any,
    live_entry: dict[str, Any] | None,
    *,
    u_axis: str,
    v_axis: str,
    depth_axis: str,
    map_uv_fn: Callable[[float, float], tuple[float, float]],
    filter_pt_fn: Callable[[tuple[float, float, float]], bool] | None = None,
    only_subdomains: set[str] | None = None,
    exclude_subdomains: set[str] | None = None,
    u_clip_raw: tuple[float, float] | None = None,
    max_stirrups: int = 16,
) -> dict[str, Any]:
    """Project active-template longitudinal bars, curtailed/hooked profiles & clean representative stirrups into an elevation `ViewPort2D`."""
    res_meta = {"drawn": False, "bars": 0, "stirrups": 0, "marks": [], "custom_marks": []}
    if not isinstance(live_entry, dict) or not isinstance(live_entry.get("eval"), dict):
        return res_meta

    u_i = _AX_IDX[u_axis.lower()]
    v_i = _AX_IDX[v_axis.lower()]
    d_i = _AX_IDX[depth_axis.lower()]
    only = {s.lower() for s in only_subdomains} if only_subdomains else None
    excl = {s.lower() for s in (exclude_subdomains or set())}

    seen_marks: list[str] = []
    seen_custom: list[str] = []

    def _clip_seg_u(p0: tuple[float, float], p1: tuple[float, float]) -> tuple[tuple[float, float], tuple[float, float]] | None:
        if u_clip_raw is None:
            return p0, p1
        lo, hi = u_clip_raw
        u0, v0 = p0
        u1, v1 = p1
        if (u0 < lo and u1 < lo) or (u0 > hi and u1 > hi):
            return None
        if abs(u1 - u0) < 1e-6:
            return (p0, p1) if (lo <= u0 <= hi) else None
        t0, t1 = 0.0, 1.0
        for bound, is_lo in ((lo, True), (hi, False)):
            if is_lo:
                if u0 < bound and u1 >= bound:
                    t0 = max(t0, (bound - u0) / (u1 - u0))
                elif u1 < bound and u0 >= bound:
                    t1 = min(t1, (bound - u0) / (u1 - u0))
            else:
                if u0 > bound and u1 <= bound:
                    t0 = max(t0, (bound - u0) / (u1 - u0))
                elif u1 > bound and u0 <= bound:
                    t1 = min(t1, (bound - u0) / (u1 - u0))
        if t1 <= t0 + 1e-6:
            return None
        return (u0 + t0 * (u1 - u0), v0 + t0 * (v1 - v0)), (u0 + t1 * (u1 - u0), v0 + t1 * (v1 - v0))

    for ge in (live_entry["eval"].get("groups_eval") or []):
        if not isinstance(ge, dict):
            continue
        sd = str(((ge.get("spray_spec") or {}).get("sub_domain")) or ge.get("sub_domain") or "").lower()
        if not sd and str(ge.get("role") or "").lower() == "ped_cage":
            sd = "pedestals"
        if excl and sd in excl:
            continue
        if only is not None and sd not in only:
            continue
        polys = ge.get("polylines_3d_mm") or []
        if not polys:
            continue

        d2d = ge.get("drafting_2d") if isinstance(ge.get("drafting_2d"), dict) else {}
        cad_cfg_e = getattr(getattr(vp, "sh", None), "cad_cfg", {}) or {}
        use_d2d_e = bool(cad_cfg_e.get("use_template_drafting_2d", True))
        d2d_ve = ((d2d.get("views") or {}).get("elevation") or {}) if use_d2d_e else {}
        if use_d2d_e and str(d2d_ve.get("repr") or "").lower() == "hidden":
            continue

        is_cust = _is_custom_group(ge)
        role = str(ge.get("role") or "main").lower()
        lyr = _layer_for_role(role, is_custom=is_cust, color_role=str(d2d.get("color_role") or ""))
        mk = str(ge.get("mark") or "").upper()
        is_tie = role in ("tie", "tie_high", "tie_low", "step_hanger", "hinge_hoop", "ped_cage", "diamond_tie", "link", "stirrup", "spiral") or (use_d2d_e and str(d2d_ve.get("repr") or "").lower() == "zone_range")

        # Filter polylines to the target member slice (e.g. one girder web)
        valid_polys: list[list[Any]] = []
        for poly in polys:
            if not poly or len(poly) < 2:
                continue
            if filter_pt_fn is not None:
                mp = poly[len(poly) // 2]
                if not filter_pt_fn((float(mp[0]), float(mp[1]), float(mp[2]))):
                    continue
            valid_polys.append(poly)
        if not valid_polys:
            continue

        if is_tie:
            # Sample crisp representative stirrup lines (avoid unreadable solid ink blobs!)
            tie_locs: list[tuple[float, float, float]] = []
            for poly in valid_polys:
                us = [float(p[u_i]) for p in poly]
                vs = [float(p[v_i]) for p in poly]
                u_mid = 0.5 * (min(us) + max(us))
                if u_clip_raw is not None and not (u_clip_raw[0] <= u_mid <= u_clip_raw[1]):
                    continue
                tie_locs.append((u_mid, min(vs), max(vs)))
            tie_locs.sort(key=lambda x: x[0])
            if len(tie_locs) > max_stirrups:
                step = (len(tie_locs) - 1) / float(max(1, max_stirrups - 1))
                tie_locs = [tie_locs[int(round(i * step))] for i in range(max_stirrups)]
            for u_m, v_lo, v_hi in tie_locs:
                p_a = map_uv_fn(u_m, v_lo)
                p_b = map_uv_fn(u_m, v_hi)
                vp.line(p_a, p_b, layer="REBAR_STIRRUP")
                res_meta["stirrups"] += 1
        else:
            # Deduplicate identical projected `(u, v)` elevation profiles across depth (`d_i`) so stacked layers remain crisp!
            seen_prof: set[tuple[int, int, int, int]] = set()
            for poly in valid_polys:
                clipped_pts: list[tuple[float, float]] = []
                for k in range(len(poly) - 1):
                    seg = _clip_seg_u((float(poly[k][u_i]), float(poly[k][v_i])), (float(poly[k + 1][u_i]), float(poly[k + 1][v_i])))
                    if seg is None:
                        continue
                    if not clipped_pts:
                        clipped_pts.append(seg[0])
                    clipped_pts.append(seg[1])
                if len(clipped_pts) < 2:
                    continue
                sig = (
                    int(round(clipped_pts[0][0] / 30.0)),
                    int(round(clipped_pts[0][1] / 18.0)),
                    int(round(clipped_pts[-1][0] / 30.0)),
                    int(round(clipped_pts[-1][1] / 18.0)),
                )
                if sig in seen_prof:
                    continue
                seen_prof.add(sig)
                mapped = [map_uv_fn(pu, pv) for pu, pv in clipped_pts]
                vp.poly(mapped, layer=lyr, closed=False)
                res_meta["bars"] += 1

        if mk and (res_meta["bars"] + res_meta["stirrups"]) > 0:
            if mk not in seen_marks:
                seen_marks.append(mk)
            if is_cust and mk not in seen_custom:
                seen_custom.append(mk)

    res_meta["drawn"] = (res_meta["bars"] + res_meta["stirrups"]) > 0
    res_meta["marks"] = seen_marks
    res_meta["custom_marks"] = seen_custom
    return res_meta
