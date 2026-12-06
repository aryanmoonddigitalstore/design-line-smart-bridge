# -*- coding: utf-8 -*-
"""Universal 21-Layer Colored Parametric AutoLISP (`DL-SD-LSP-1.0`) Generator for All 13 Bridge Components (`K-125`, `v6.38.0`).

Extends Design Line Smart Bridge's Consultant AutoLISP Shop-Drawing Standard (`psci_girder`) to all
remaining 12 structural bridge components:
  • `solid_slab`     — RCC / PSC Deck Slab & M40 Crash Barrier (`c:DECKSLAB`)
  • `cross_girder`   — End & Intermediate Cross-Girder / Diaphragm + `'m2'` Jacking Mesh (`c:CROSSGIRDER`)
  • `tbeam_3g`       — RCC T-Beam / Composite Superstructure (`c:TBEAM`)
  • `psc_box_1cell`  — Single-Cell PSC Box Girder + Parabolic PT Ducts (`c:PSCBOX`)
  • `box_2cell`      — Multi-Cell RCC Box Bridge / Culvert + Haunches (`c:BOXCULVERT`)
  • `abutment`       — Full-Height RCC Cantilever Abutment, Dirt Wall & `'m1'` Mesh (`c:ABUTMENT`)
  • `pier_cap`       — Hammerhead / Flare RCC Pier Cap & Bearing Pedestals (`c:PIERCAP`)
  • `pier_circ`      — Circular RCC Pier Shaft & Seismic Confinement (`c:PIERCIRC`)
  • `pier_rect`      — Rectangular / Wall RCC Pier & Diamond Ties (`c:PIERRECT`)
  • `pile_cap`       — RCC Bored Cast-in-Situ Pile Cap & Pile Cage (`c:PILECAP`)
  • `open_footing`   — RCC Open / Spread Foundation & Pedestal Starter (`c:FOOTING`)
  • `well_caisson`   — Sunk Well Caisson Steining, Curb & Well Cap (`c:WELLCAISSON`)

Every generated `.lsp` file:
  1. Carries the lossless declarative header (`*DL_META*`, `*DL_PARAMS*`, `*DL_BARS*`) for bidirectional
     Studio `.LSP` upload, `Auto` template competition, and MIDAS `Dia / Spacing` checks.
  2. Defines a self-contained AutoCAD command (`c:<CMD>` + alias `c:DLSD`) that creates all 21 ACI-colored
     consultant layers, metric `DIMSTYLE`s (`DIMLFAC = S`), 4 coordinated orthographic/section views
     (`Elevation`, `Plan`, `Section A-A`, `Section B-B`), 1 high-detail sub-assembly (`1:10 / 1:15`),
     `SCHEDULE OF REINFORCEMENT` with vector `IS:2502` bar shapes, `IS:2502 BBS SUMMARY`, `NOTES`, and
     the `DESIGN LINE CONSULTANCY SERVICES PVT LTD` A1 title block.
"""
from __future__ import annotations

import math
from typing import Any

from app.rebar_builtin_catalog import COMPONENT_DEFAULT_PARAMS, get_default_builtin_for_component
from app.rebar_section_slicer_dxf import (
    _is2502_shape_poly,
    _safe_cad_text,
    _slice_or_project_view,
    build_3d_assembly_scene,
)
from app.rebar_spec_v2 import STUDIO_TO_BRIDGE_KEY, nearest_dia, normalize_shape
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d


COMPONENT_LISP_META: dict[str, dict[str, str]] = {
    "solid_slab": {
        "cmd": "DECKSLAB",
        "drg_code": "SLAB",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "RCC / PSC DECK SLAB & CRASH BARRIER",
        "code_std": "IRC:112-2020 / IRC:5-2015 / IS:2502",
        "detail_kind": "crash_barrier",
    },
    "cross_girder": {
        "cmd": "CROSSGIRDER",
        "drg_code": "XGRD",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "END & INTERMEDIATE CROSS GIRDER",
        "code_std": "IRC:112-2020 / MoRTH / IS:2502",
        "detail_kind": "mesh_m2",
    },
    "tbeam_3g": {
        "cmd": "TBEAM",
        "drg_code": "TBEM",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "RCC T-BEAM GIRDER & DECK SLAB",
        "code_std": "IRC:112-2020 / MoRTH STD PLANS / IS:2502",
        "detail_kind": "crash_barrier",
    },
    "psc_box_1cell": {
        "cmd": "PSCBOX",
        "drg_code": "PBOX",
        "title_1": "REINFORCEMENT & PT DETAILS OF",
        "title_2": "SINGLE-CELL PSC BOX GIRDER",
        "code_std": "IRC:112-2020 / IRC:SP:65 / IS:14268",
        "detail_kind": "crash_barrier",
    },
    "box_2cell": {
        "cmd": "BOXCULVERT",
        "drg_code": "BCUL",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "MULTI-CELL RCC BOX BRIDGE / CULVERT",
        "code_std": "IRC:112-2020 / IRC:SP:13 / SP:34",
        "detail_kind": "box_haunch",
    },
    "abutment": {
        "cmd": "ABUTMENT",
        "drg_code": "ABUT",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "RCC ABUTMENT STEM, CAP & DIRT WALL",
        "code_std": "IRC:78-2014 / IRC:112-2020 / IS:2502",
        "detail_kind": "mesh_m1",
    },
    "pier_cap": {
        "cmd": "PIERCAP",
        "drg_code": "PCAP",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "RCC FLARED PIER CAP & PEDESTALS",
        "code_std": "IRC:112-2020 / IRC:78-2014 / IS:2502",
        "detail_kind": "mesh_m1",
    },
    "pier_circ": {
        "cmd": "PIERCIRC",
        "drg_code": "PCRC",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "CIRCULAR RCC PIER & SEISMIC SPIRAL",
        "code_std": "IRC:112-2020 / IRC:SP:114-2018 / IS:2502",
        "detail_kind": "seismic_hook",
    },
    "pier_rect": {
        "cmd": "PIERRECT",
        "drg_code": "PRCT",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "RECTANGULAR / WALL RCC PIER SHAFT",
        "code_std": "IRC:112-2020 / IRC:SP:114-2018 / IS:2502",
        "detail_kind": "seismic_hook",
    },
    "pile_cap": {
        "cmd": "PILECAP",
        "drg_code": "PLCP",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "RCC PILE CAP & BORED PILE CAGE",
        "code_std": "IRC:78-2014 / IS:2911 / IRC:112-2020",
        "detail_kind": "pile_head",
    },
    "open_footing": {
        "cmd": "FOOTING",
        "drg_code": "OFTG",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "RCC OPEN / SPREAD FOUNDATION",
        "code_std": "IRC:78-2014 / IRC:112-2020 / SP:34",
        "detail_kind": "pile_head",
    },
    "well_caisson": {
        "cmd": "WELLCAISSON",
        "drg_code": "WELL",
        "title_1": "REINFORCEMENT DETAILS OF",
        "title_2": "WELL CAISSON STEINING, CURB & CAP",
        "code_std": "IRC:78-2014 / MoRTH SEC 1200 / IS:2502",
        "detail_kind": "well_curb",
    },
}

STANDARD_SCALES: tuple[int, ...] = (
    10, 12, 15, 20, 25, 30, 35, 40, 50, 60, 75, 80, 90, 100, 120, 125, 150, 175, 200, 250, 300
)


def _esc(s: Any) -> str:
    return (
        _safe_cad_text(str(s or ""))
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", " ")
        .replace("\n", " ")
        .strip()
    )


def _wrap_words(text: Any, max_chars: int = 38, max_lines: int = 3) -> list[str]:
    """Word-boundary wrapper so CAD titles and title-block fields NEVER slice words mid-letter."""
    clean = " ".join(_esc(text).split())
    if not clean:
        return [""] * max_lines
    words = clean.split(" ")
    out: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if len(cand) <= max_chars or not cur:
            cur = cand[:max_chars]
        else:
            out.append(cur)
            cur = w[:max_chars]
            if len(out) >= max_lines:
                break
    if cur and len(out) < max_lines:
        out.append(cur)
    while len(out) < max_lines:
        out.append("")
    return out[:max_lines]


def _crop_half_symmetry_view(view: dict[str, Any], u_cut_max: float = 450.0) -> dict[str, Any]:
    """Crop a wide symmetrical transverse section (`[-W/2 .. +W/2]`) to `[-W/2 .. +u_cut_max]` so thin slabs draw at 1:25–1:30!"""
    u0, u1, v0, v1 = view["bbox_2d"]
    if (u1 - u0) < 3600.0 or u0 >= -500.0:
        return view
    umax_new = min(u1, float(u_cut_max))
    out = dict(view)
    out["bbox_2d"] = (u0, umax_new, v0, v1)

    new_polys = []
    for cp in (view.get("concrete_polys") or []):
        pts = cp.get("pts") or []
        clipped = [(min(float(q[0]), umax_new), float(q[1])) for q in pts]
        if len(clipped) >= 3:
            cp2 = dict(cp)
            cp2["pts"] = clipped
            new_polys.append(cp2)
    out["concrete_polys"] = new_polys

    new_ib = []
    for ib in (view.get("inplane_bars") or []):
        pts = [(min(float(q[0]), umax_new), float(q[1])) for q in (ib.get("pts") or []) if float(q[0]) <= umax_new + 180.0]
        if len(pts) >= 2:
            ib2 = dict(ib)
            ib2["pts"] = pts
            new_ib.append(ib2)
    out["inplane_bars"] = new_ib
    out["cut_dots"] = [d for d in (view.get("cut_dots") or []) if float(d.get("u", 0.0)) <= umax_new + 20.0]
    out["callouts"] = [
        {**c, "u": min(float(c.get("u", 0.0)), umax_new)}
        for c in (view.get("callouts") or [])
    ]
    return out


def _pick_metric_scale(w_mm: float, h_mm: float, box_w: float, box_h: float, min_scale: int = 15) -> int:
    w_use = max(250.0, float(w_mm))
    h_use = max(250.0, float(h_mm))
    for sc in STANDARD_SCALES:
        if sc < min_scale:
            continue
        if (w_use / sc) <= box_w and (h_use / sc) <= box_h:
            return sc
    raw = max(w_use / max(20.0, box_w), h_use / max(20.0, box_h))
    return int(math.ceil(raw / 25.0) * 25)


def _role_to_cad_layer(role: str) -> str:
    rl = str(role or "main").lower()
    if rl == "pt_tendon":
        return "REBAR_MESH"
    if rl in ("tie", "diamond_tie", "link", "spiral", "bulb_link", "tf_hairpin", "shear_loop", "haunch"):
        return "REBAR_STIRRUP"
    if rl in ("skin", "dist", "deck_long", "eb_outer_skin", "temp"):
        return "REBAR_WEB_SKIN"
    if rl in ("bearing_mesh", "mesh"):
        return "REBAR_MESH"
    if rl in ("dowel", "starter"):
        return "REBAR_HIDDEN"
    return "REBAR_MAIN"


def _emit_projected_view_lisp(
    fn_name: str,
    view: dict[str, Any],
    cx_box: float,
    cy_box: float,
    box_w: float,
    box_h: float,
    dimstyle_name: str,
    scale_denom: int,
    title_line_1: str,
    title_line_2: str = "",
    add_cut_markers: bool = False,
    sub_dims_h: list[tuple[float, float]] | None = None,
    sub_dims_v: list[tuple[float, float]] | None = None,
    right_dims_v: list[tuple[float, float]] | None = None,
    band_plan_bars: bool = False,
    symmetry_break_right: bool = False,
    schedule_by_mark: dict[str, dict[str, Any]] | None = None,
    emitted_marks: set[str] | None = None,
) -> list[str]:
    """Convert a sliced 1:1 mm structural `view` dict into pure `ByLayer` AutoLISP calls inside `(defun fn_name () ...)`."""
    umin, umax, vmin, vmax = view["bbox_2d"]
    w_mm = max(200.0, umax - umin)
    h_mm = max(200.0, vmax - vmin)
    sc = float(scale_denom)
    w_pap = w_mm / sc
    h_pap = h_mm / sc
    x0_pap = cx_box - 0.5 * w_pap
    y0_pap = cy_box - 0.5 * h_pap

    def px(u_val: float) -> float:
        return round(x0_pap + (float(u_val) - umin) / sc, 2)

    def py(v_val: float) -> float:
        return round(y0_pap + (float(v_val) - vmin) / sc, 2)

    lines: list[str] = [f"(defun {fn_name} ()"]

    # Track true leftmost & rightmost paper anchor per bar mark so callout leaders NEVER cross the view!
    mark_left_anchor: dict[str, tuple[float, float]] = {}
    mark_right_anchor: dict[str, tuple[float, float]] = {}

    def _record_anchor(mk_key: str, xp: float, yp: float) -> None:
        if not mk_key:
            return
        if mk_key not in mark_left_anchor or xp < mark_left_anchor[mk_key][0]:
            mark_left_anchor[mk_key] = (xp, yp)
        if mk_key not in mark_right_anchor or xp > mark_right_anchor[mk_key][0]:
            mark_right_anchor[mk_key] = (xp, yp)

    # 1. PCC bed (if any) on CONCRETE_HIDDEN
    for u0, u1, v0, v1 in (view.get("pcc_rects") or []):
        lines.append(f'  (dl-rect "CONCRETE_HIDDEN" {px(u0):.2f} {py(v0):.2f} {px(u1):.2f} {py(v1):.2f})')

    # 2. Concrete solid & void outlines (deduplicate consecutive vertices)
    for cp in (view.get("concrete_polys") or []):
        pts = cp.get("pts") or []
        if len(pts) < 3:
            continue
        lay_c = "CONCRETE_HIDDEN" if (cp.get("void") or cp.get("hidden")) else "CONCRETE"
        if "circle" in cp:
            ccx, ccy, ccr = cp["circle"]
            lines.append(f'  (dl-circle "{lay_c}" {px(ccx):.2f} {py(ccy):.2f} {max(0.6, float(ccr) / sc):.2f})')
        else:
            step_p = max(1, len(pts) // 36)
            pts_raw = [(px(q[0]), py(q[1])) for q in pts[::step_p]]
            pts_use: list[tuple[float, float]] = []
            for qp in pts_raw:
                if not pts_use or math.hypot(qp[0] - pts_use[-1][0], qp[1] - pts_use[-1][1]) >= 0.04:
                    pts_use.append(qp)
            if len(pts_use) >= 3:
                p_expr = " ".join(f"'({q[0]:.2f} {q[1]:.2f})" for q in pts_use)
                lines.append(f'  (dl-poly "{lay_c}" (list {p_expr}) T)')

    # 3. PT cable ducts on REBAR_MESH
    for pd in (view.get("pt_ducts_2d") or [])[:16]:
        if pd.get("kind") == "circle":
            rr = max(0.45, float(pd.get("r", 42.0)) / sc)
            lines.append(f'  (dl-circle "REBAR_MESH" {px(pd["u"]):.2f} {py(pd["v"]):.2f} {rr:.2f})')
        elif pd.get("kind") == "poly" and len(pd.get("pts") or []) >= 2:
            pts_d = pd["pts"][::max(1, len(pd["pts"]) // 18)]
            p_expr = " ".join(f"'({px(q[0]):.2f} {py(q[1]):.2f})" for q in pts_d)
            lines.append(f'  (dl-poly "REBAR_MESH" (list {p_expr}) nil)')

    # 4. In-plane reinforcement bars (SP:34 banded representative bars in Plan + zero-length -> REBAR_DOT!)
    inplane_all = view.get("inplane_bars") or []
    if band_plan_bars and len(inplane_all) > 10:
        by_mk: dict[str, list[dict[str, Any]]] = {}
        for ib_item in inplane_all:
            mk_i = str(ib_item.get("mark") or "")
            by_mk.setdefault(mk_i, []).append(ib_item)
        inplane_sel: list[dict[str, Any]] = []
        for _, grp_list in by_mk.items():
            if len(grp_list) <= 3:
                inplane_sel.extend(grp_list)
            else:
                inplane_sel.extend([grp_list[0], grp_list[len(grp_list) // 2], grp_list[-1]])
    else:
        step_ib = max(1, len(inplane_all) // 42)
        inplane_sel = inplane_all[::step_ib]

    for ib in inplane_sel:
        pts_b = ib.get("pts") or []
        if len(pts_b) < 2:
            continue
        mk_ib = _esc(str(ib.get("mark") or "")[:4])
        pts_pap_raw = [(px(q[0]), py(q[1])) for q in pts_b]
        pts_pap: list[tuple[float, float]] = []
        for qp in pts_pap_raw:
            if not pts_pap or math.hypot(qp[0] - pts_pap[-1][0], qp[1] - pts_pap[-1][1]) >= 0.04:
                pts_pap.append(qp)
        if len(pts_pap) < 2:
            # Perpendicular cut bar -> emit as crisp REBAR_DOT instead of a degenerate 0-length line!
            cx_d, cy_d = pts_pap_raw[0]
            r_d = max(0.36, min(0.68, 0.5 * float(ib.get("dia_mm", 16.0)) / sc * 1.45))
            lines.append(f"  (dl-dot {cx_d:.2f} {cy_d:.2f} {r_d:.2f})")
            _record_anchor(mk_ib, cx_d, cy_d)
            continue
        tot_len_pap = sum(
            math.hypot(pts_pap[k + 1][0] - pts_pap[k][0], pts_pap[k + 1][1] - pts_pap[k][1])
            for k in range(len(pts_pap) - 1)
        )
        if tot_len_pap < 0.45:
            cx_d, cy_d = pts_pap[0]
            r_d = max(0.36, min(0.68, 0.5 * float(ib.get("dia_mm", 16.0)) / sc * 1.45))
            lines.append(f"  (dl-dot {cx_d:.2f} {cy_d:.2f} {r_d:.2f})")
            _record_anchor(mk_ib, cx_d, cy_d)
            continue
        for qp in pts_pap:
            _record_anchor(mk_ib, qp[0], qp[1])
        lay_b = _role_to_cad_layer(ib.get("role", "main"))
        if len(pts_pap) == 2:
            lines.append(
                f'  (dl-line "{lay_b}" {pts_pap[0][0]:.2f} {pts_pap[0][1]:.2f} {pts_pap[1][0]:.2f} {pts_pap[1][1]:.2f})'
            )
        else:
            pts_s = pts_pap[::max(1, len(pts_pap) // 16)]
            if pts_s[-1] != pts_pap[-1]:
                pts_s = list(pts_s) + [pts_pap[-1]]
            p_expr = " ".join(f"'({q[0]:.2f} {q[1]:.2f})" for q in pts_s)
            lines.append(f'  (dl-poly "{lay_b}" (list {p_expr}) nil)')

    # 5. Zone distribution range arrows (SP:34 stirrup/spacing zones)
    for zr in (view.get("zone_ranges") or [])[:8]:
        s0, s1 = float(zr.get("s0", 0.0)), float(zr.get("s1", 0.0))
        c_pos = float(zr.get("cross_pos", 0.5 * (vmin + vmax)))
        if int(zr.get("axis", 0)) == 0:
            xa, xb, yy = px(s0), px(s1), py(c_pos)
            if abs(xb - xa) >= 4.0:
                lines.append(f'  (dl-line "REBAR_STIRRUP" {xa:.2f} {yy:.2f} {xb:.2f} {yy:.2f})')
        else:
            ya, yb, xx = py(s0), py(s1), px(c_pos)
            if abs(yb - ya) >= 4.0:
                lines.append(f'  (dl-line "REBAR_STIRRUP" {xx:.2f} {ya:.2f} {xx:.2f} {yb:.2f})')

    # 6. Cut bar dots on REBAR_DOT
    dots = view.get("cut_dots") or []
    step_dt = max(1, len(dots) // 84)
    for d in dots[::step_dt]:
        dxp, dyp = px(d["u"]), py(d["v"])
        r_dot = max(0.36, min(0.72, 0.5 * float(d.get("dia_mm", 16.0)) / sc * 1.55))
        lines.append(f"  (dl-dot {dxp:.2f} {dyp:.2f} {r_dot:.2f})")
        _record_anchor(_esc(str(d.get("mark") or "")[:4]), dxp, dyp)

    # 7. Centerline & Section Cut A-A / B-B markers on Parent Elevation
    xc_mid = round(px(0.0) if (umin < 0.0 < umax and symmetry_break_right) else 0.5 * (px(umin) + px(umax)), 2)
    lines.append(f'  (dl-ltype-line "SECTION_CENTER" "CENTER" {xc_mid:.2f} {py(vmin) - 3.5:.2f} {xc_mid:.2f} {py(vmax) + 3.5:.2f})')
    if symmetry_break_right:
        lines.append(f'  (dl-text "SECTION_CENTER" {xc_mid:.2f} {py(vmax) + 4.8:.2f} 1.85 "CL OF SYMMETRY" 0.0 1 0 0.84)')
    if add_cut_markers and w_pap >= 28.0:
        xa_cut = round(px(umin + 0.12 * w_mm), 2)
        xb_cut = round(px(umin + 0.50 * w_mm), 2)
        yt_c = round(py(vmax) + 9.5, 2)
        yb_c = round(py(vmin) - 9.5, 2)
        lines.append(f'  (dl-sec-cut-top {xa_cut:.2f} {yt_c - 6.0:.2f} {yt_c:.2f} "A")')
        lines.append(f'  (dl-sec-cut-bot {xa_cut:.2f} {yb_c + 6.0:.2f} {yb_c:.2f} "A")')
        lines.append(f'  (dl-sec-cut-top {xb_cut:.2f} {yt_c - 6.0:.2f} {yt_c:.2f} "B")')
        lines.append(f'  (dl-sec-cut-bot {xb_cut:.2f} {yb_c + 6.0:.2f} {yb_c:.2f} "B")')

    # 8. Nearest-Side Cranked Bar-Mark Callouts (`BAR_LABELS` + `TEXT_LABELS` — 100% synced with `SCHEDULE OF REINFORCEMENT` & `NOS`!)
    raw_co_list = list(view.get("callouts") or [])
    if schedule_by_mark is not None:
        raw_co_list = [
            c for c in raw_co_list
            if _esc(str((c.get("grp") or {}).get("mark") or "")[:4]) in schedule_by_mark
        ]
    seen_in_view: set[str] = set()
    dedup_co: list[dict[str, Any]] = []
    # Prioritize marks not yet called out in earlier views so 100% of schedule rows appear on the sheet!
    for c_cand in sorted(
        raw_co_list,
        key=lambda c: (
            1 if (emitted_marks is not None and _esc(str((c.get("grp") or {}).get("mark") or "")[:4]) in emitted_marks) else 0,
            -float(c.get("v", 0.0)),
        ),
    ):
        mk_k = _esc(str((c_cand.get("grp") or {}).get("mark") or "")[:4])
        if mk_k and mk_k not in seen_in_view:
            seen_in_view.add(mk_k)
            dedup_co.append(c_cand)
    callouts = sorted(dedup_co[:10], key=lambda c: float(c.get("v", 0.0)), reverse=True)
    xr_bub = round(px(umax) + 9.5, 2)
    xl_bub = round(px(umin) - 9.5, 2)
    left_slot = 0
    right_slot = 0
    cx_box_mid = 0.5 * (px(umin) + px(umax))
    slot_step = 6.2 if len(callouts) > 6 else 7.6
    for idx_c, co in enumerate(callouts):
        grp = co.get("grp") or {}
        mk = _esc(str(grp.get("mark") or f"B{idx_c + 1}")[:4])
        sch_entry = (schedule_by_mark or {}).get(mk) or grp
        dia_i = int(round(float(sch_entry.get("dia_mm") or grp.get("dia_mm") or 16)))
        nos_i = int(round(float(sch_entry.get("sprayed_count") or grp.get("sprayed_count") or 1)))
        if emitted_marks is not None:
            emitted_marks.add(mk)
        raw_pt = (px(co["u"]), py(co["v"]))
        l_pt = mark_left_anchor.get(mk, raw_pt)
        r_pt = mark_right_anchor.get(mk, raw_pt)

        # Pick side that has a nearby anchor without EVER crossing `cx_box_mid`!
        want_right = (idx_c % 2 == 0)
        can_left = l_pt[0] <= (cx_box_mid + 4.0)
        can_right = r_pt[0] >= (cx_box_mid - 4.0)
        if want_right and can_right:
            on_right = True
        elif (not want_right) and can_left:
            on_right = False
        elif can_right and not can_left:
            on_right = True
        elif can_left and not can_right:
            on_right = False
        else:
            on_right = abs(px(umax) - r_pt[0]) <= abs(l_pt[0] - px(umin))

        tx_c, ty_c = r_pt if on_right else l_pt
        if on_right:
            bx_c = xr_bub
            by_c = round(py(vmax) - 1.5 - right_slot * slot_step, 2)
            right_slot += 1
            knee_x = round(bx_c - 5.2, 2)
            edge_x = round(bx_c - 2.45, 2)
            tx_lbl, ha_lbl = round(bx_c + 3.1, 2), 0
        else:
            bx_c = xl_bub
            by_c = round(py(vmax) - 1.5 - left_slot * slot_step, 2)
            left_slot += 1
            knee_x = round(bx_c + 5.2, 2)
            edge_x = round(bx_c + 2.45, 2)
            tx_lbl, ha_lbl = round(bx_c - 3.1, 2), 2

        lines.append(
            f'  (dl-poly "BAR_LABELS" (list \'({tx_c:.2f} {ty_c:.2f}) \'({knee_x:.2f} {by_c:.2f}) \'({edge_x:.2f} {by_c:.2f})) nil)'
        )
        lines.append(f'  (dl-bm {bx_c:.2f} {by_c:.2f} 2.45 "{mk}")')
        lines.append(f'  (dl-text "TEXT_LABELS" {tx_lbl:.2f} {by_c:.2f} 1.68 "T{dia_i} ({nos_i}N)" 0.0 {ha_lbl} 2 0.80)')

    # 9. Native Associative Concrete Dimensions (`_.DIMLINEAR` on `DIMENSIONS` layer!)
    xL, xR = px(umin), px(umax)
    yB, yT = py(vmin), py(vmax)
    if sub_dims_h:
        for u_a, u_b in sub_dims_h:
            if abs(u_b - u_a) >= 120.0 and (abs(px(u_b) - px(u_a)) >= 3.0):
                lines.append(f'  (dl-dim-h "{dimstyle_name}" {px(u_a):.2f} {px(u_b):.2f} {yT:.2f} {yT:.2f} {yT + 4.8:.2f} "")')
    lines.append(f'  (dl-dim-h "{dimstyle_name}" {xL:.2f} {xR:.2f} {yB:.2f} {yB:.2f} {yB - 5.6:.2f} "")')

    if sub_dims_v:
        for v_a, v_b in sub_dims_v:
            if abs(v_b - v_a) >= 100.0 and (abs(py(v_b) - py(v_a)) >= 2.2):
                lines.append(f'  (dl-dim-v "{dimstyle_name}" {py(v_a):.2f} {py(v_b):.2f} {xL:.2f} {xL:.2f} {xL - 5.0:.2f} "")')
    lines.append(f'  (dl-dim-v "{dimstyle_name}" {yB:.2f} {yT:.2f} {xL:.2f} {xL:.2f} {xL - 10.2:.2f} "")')

    if right_dims_v:
        for idx_rv, (v_a, v_b) in enumerate(right_dims_v):
            if abs(v_b - v_a) >= 100.0 and (abs(py(v_b) - py(v_a)) >= 1.8):
                lines.append(
                    f'  (dl-dim-v "{dimstyle_name}" {py(v_a):.2f} {py(v_b):.2f} {xR:.2f} {xR:.2f} {xR + 5.2 + idx_rv * 4.8:.2f} "")'
                )

    # 10. Underlined View Title & Scale (word-wrapped cleanly — never truncated!)
    y_ttl = round(yB - 13.5, 2)
    t1_clean = _wrap_words(title_line_1, 42, 1)[0]
    lines.append(f'  (dl-title-ul {cx_box:.2f} {y_ttl:.2f} 3.0 "{t1_clean}")')
    if title_line_2:
        t2_clean = _wrap_words(title_line_2, 42, 1)[0]
        lines.append(f'  (dl-title-ul {cx_box:.2f} {y_ttl - 4.6:.2f} 2.75 "{t2_clean}")')
        lines.append(f'  (dl-text "VIEW_TITLES" {cx_box:.2f} {y_ttl - 8.6:.2f} 2.15 "(SCALE 1:{scale_denom})" 0.0 1 0 0.85)')
    else:
        lines.append(f'  (dl-text "VIEW_TITLES" {cx_box:.2f} {y_ttl - 4.4:.2f} 2.15 "(SCALE 1:{scale_denom})" 0.0 1 0 0.85)')

    lines.append(")")
    return lines


def _emit_special_detail_lisp(detail_kind: str, cover_mm: int, detail_mark: str = "") -> list[str]:
    """Emit Viewport 5 (`X = 544..658, Y = 96..298`) consultant detail using `REBAR_MESH`, `REBAR_HIDDEN`, `DIMENSIONS` (`GFC_DIM_10`)."""
    lines: list[str] = ["(defun dl-draw-special-detail ()"]
    mk_det = _esc(detail_mark or "B1")
    if detail_kind in ("mesh_m1", "mesh_m2"):
        is_m2 = detail_kind == "mesh_m2"
        dia_m = 8 if is_m2 else 10
        pitch_mm = 65 if is_m2 else 75
        n_grid = 5 if is_m2 else 7
        p_pap = round(pitch_mm / 10.0, 2)
        r_pap = round(0.5 * p_pap, 2)
        tot_pap = round(n_grid * p_pap, 2)
        xL = round(600.0 - 0.5 * tot_pap, 2)
        xR = round(xL + tot_pap, 2)
        yB = 158.0
        yT = round(yB + tot_pap, 2)
        m_tag = "m2" if is_m2 else "m1"
        sub_note = "(ABOVE JACKING PAD - 2 LAYERS)" if is_m2 else "(ABOVE BEARING PEDESTAL - 2 LAYERS)"
        lines.extend([
            f'  (setq xL {xL:.2f} xR {xR:.2f} yB {yB:.2f} yT {yT:.2f} pitch {p_pap:.2f} rad {r_pap:.2f})',
            '  (dl-rect "CONCRETE" (- xL 3.5) (- yB 3.5) (+ xR 3.5) (+ yT 3.5))',
            '  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (- xL 2.0) (- yB 1.8) (+ xR 2.0) (- yB 1.8))',
            '  (dl-rect "REBAR_MESH" xL yB xR yT)',
            '  (setq i 0)',
            f'  (while (<= i {n_grid})',
            '    (setq y (+ yB (* i pitch)))',
            '    (dl-line "REBAR_MESH" (+ xL rad) y (- xR rad) y)',
            f'    (if (< i {n_grid})',
            '      (if (= (rem i 2) 0)',
            '        (dl-arc "REBAR_MESH" (- xR rad) (+ y rad) rad 270.0 90.0)',
            '        (dl-arc "REBAR_MESH" (+ xL rad) (+ y rad) rad 90.0 270.0)))',
            '    (setq i (1+ i)))',
            '  (setq j 0)',
            f'  (while (<= j {n_grid})',
            '    (setq x (+ xL (* j pitch)))',
            '    (dl-line "REBAR_MESH" x (+ yB rad) x (- yT rad))',
            f'    (if (< j {n_grid})',
            '      (if (= (rem j 2) 1)',
            '        (dl-arc "REBAR_MESH" (+ x rad) (- yT rad) rad 0.0 180.0)',
            '        (dl-arc "REBAR_MESH" (+ x rad) (+ yB rad) rad 180.0 360.0)))',
            '    (setq j (1+ j)))',
            '  (dl-dim-h "GFC_DIM_10" xL xR yT yT (+ yT 11.0) "")',
            f'  (dl-dim-h "GFC_DIM_10" (+ xL pitch) (+ xL (* 2 pitch)) yT yT (+ yT 5.5) "{pitch_mm} (TYP.)")',
            '  (dl-dim-v "GFC_DIM_10" yB yT xL xL (- xL 8.5) "")',
            f'  (dl-title-ul 600.0 140.0 3.0 "DETAIL OF {dia_m} %%c MESH \'{m_tag}\'")',
            '  (dl-text "VIEW_TITLES" 600.0 135.2 2.1 "(SCALE 1:10)" 0.0 1 0 0.85)',
            f'  (dl-text "TEXT_LABELS" 600.0 131.0 1.85 "{sub_note}" 0.0 1 0 0.84)',
        ])
    elif detail_kind == "crash_barrier":
        # M40 IRC:5 Crash Barrier + Deck Slab Anchorage Detail at Scale 1:15 (DIMLFAC = 15 on GFC_DIM_DET)
        lines.extend([
            '  ;; M40 IRC:5 Crash Barrier & Deck Edge Detail (1:15)',
            '  (dl-poly "CONCRETE" \'((568.0 156.0) (632.0 156.0) (632.0 171.0) (603.3 171.0) (603.3 176.0) (588.0 198.0) (582.5 234.3) (568.0 234.3)) T)',
            '  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" 603.3 175.3 632.0 175.3)',
            '  (dl-poly "REBAR_STIRRUP" \'((571.2 160.0) (571.2 231.0) (580.0 231.0) (585.0 197.0) (599.5 175.0) (599.5 160.0) (571.2 160.0)) nil)',
            '  (dl-poly "REBAR_MAIN" \'((574.0 159.5) (629.0 159.5)) nil)',
            '  (dl-poly "REBAR_MAIN" \'((574.0 167.5) (629.0 167.5)) nil)',
            '  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 575.0 156.0 575.0 178.0)',
            '  (dl-poly "REBAR_MESH" \'((604.5 173.0) (630.5 173.0)) nil)',
            '  (foreach p \'((573.5 174.0) (573.5 190.0) (573.5 208.0) (573.5 227.0) (579.0 227.0) (583.0 198.0)) (dl-dot (car p) (cadr p) 0.42))',
            f'  (dl-bm 618.0 212.0 2.5 "{mk_det}")',
            '  (dl-line "BAR_LABELS" 583.5 212.0 615.5 212.0)',
            '  (dl-text "TEXT_LABELS" 606.0 180.5 1.85 "65mm WEARING COAT" 0.0 0 0 0.82)',
            '  (dl-dim-h "GFC_DIM_DET" 568.0 603.3 156.0 156.0 149.5 "")',
            '  (dl-dim-v "GFC_DIM_DET" 171.0 234.3 568.0 568.0 560.5 "")',
            '  (dl-dim-v "GFC_DIM_DET" 156.0 171.0 632.0 632.0 638.5 "")',
            '  (dl-title-ul 600.0 139.0 3.0 "DETAIL - SLAB & CRASH BARRIER")',
            '  (dl-text "VIEW_TITLES" 600.0 134.2 2.1 "(IRC:5 M40 | SCALE 1:15)" 0.0 1 0 0.85)',
        ])
    elif detail_kind == "box_haunch":
        lines.extend([
            '  ;; 300x300 Box Corner Haunch & Diagonal Bar Detail (1:15)',
            '  (dl-poly "CONCRETE" \'((566.0 156.0) (634.0 156.0) (634.0 186.0) (616.0 186.0) (596.0 206.0) (596.0 232.0) (566.0 232.0)) T)',
            '  (dl-poly "REBAR_MAIN" \'((570.0 229.0) (570.0 160.0) (631.0 160.0)) nil)',
            '  (dl-poly "REBAR_MAIN" \'((592.5 229.0) (592.5 182.5) (631.0 182.5)) nil)',
            '  (dl-poly "REBAR_STIRRUP" \'((586.0 218.0) (620.0 184.0)) nil)',
            '  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 570.0 198.0 596.0 198.0)',
            '  (dl-rect "REBAR_MESH" 579.5 196.2 583.0 199.8)',
            '  (foreach dx \'(575.0 585.0 602.0 615.0 627.0) (dl-dot dx 161.5 0.42))',
            f'  (dl-bm 618.0 214.0 2.5 "{mk_det}")',
            '  (dl-line "BAR_LABELS" 603.0 201.0 615.5 214.0)',
            '  (dl-text "TEXT_LABELS" 600.0 224.0 1.85 "PVC WATERSTOP" 0.0 0 0 0.82)',
            '  (dl-dim-h "GFC_DIM_DET" 596.0 616.0 186.0 186.0 193.5 "")',
            '  (dl-dim-v "GFC_DIM_DET" 156.0 186.0 634.0 634.0 640.5 "")',
            '  (dl-title-ul 600.0 139.0 3.0 "DETAIL - 300x300 HAUNCH")',
            '  (dl-text "VIEW_TITLES" 600.0 134.2 2.1 "(SP:34 | SCALE 1:15)" 0.0 1 0 0.85)',
        ])
    elif detail_kind == "seismic_hook":
        lines.extend([
            f'  ;; IRC:SP:114 135-Deg Seismic Confinement Hook Detail (1:10, Cover {cover_mm}mm)',
            '  (dl-circle "CONCRETE" 600.0 196.0 34.0)',
            '  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" 566.0 196.0 634.0 196.0)',
            '  (dl-circle "REBAR_STIRRUP" 600.0 196.0 29.2)',
            '  (dl-circle "REBAR_MESH" 600.0 196.0 27.6)',
            '  (dl-line "REBAR_STIRRUP" 620.6 216.6 609.5 208.0)',
            '  (dl-line "REBAR_STIRRUP" 616.6 220.6 607.5 210.0)',
            '  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 572.4 196.0 627.6 196.0)',
            '  (setq a 0) (while (< a 12) (setq r (* a (/ pi 6.0))) (dl-dot (+ 600.0 (* 26.8 (cos r))) (+ 196.0 (* 26.8 (sin r))) 0.50) (setq a (1+ a)))',
            f'  (dl-bm 630.0 228.0 2.5 "{mk_det}")',
            '  (dl-line "BAR_LABELS" 614.0 214.0 627.5 228.0)',
            '  (dl-text "TEXT_LABELS" 600.0 196.0 1.90 "135 DEG HOOK >= 10d" 0.0 1 2 0.82)',
            '  (dl-dim-h "GFC_DIM_10" 566.0 634.0 162.0 162.0 153.5 "")',
            '  (dl-title-ul 600.0 139.0 3.0 "SEISMIC 135-DEG HOOK DETAIL")',
            '  (dl-text "VIEW_TITLES" 600.0 134.2 2.1 "(IRC:SP:114 | SCALE 1:10)" 0.0 1 0 0.85)',
        ])
    else:
        # Pile-Head / Footing / Well Curb Anchorage Detail (1:15)
        lines.extend([
            '  ;; Pile-Head 150mm Embedment / Well Curb Cutting Edge Detail (1:15)',
            '  (dl-rect "CONCRETE" 564.0 184.0 636.0 232.0)',
            '  (dl-rect "CONCRETE_HIDDEN" 561.0 174.0 639.0 184.0)',
            '  (dl-line "CONCRETE" 578.0 154.0 578.0 194.0)',
            '  (dl-line "CONCRETE" 622.0 154.0 622.0 194.0)',
            '  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" 578.0 194.0 622.0 194.0)',
            '  (dl-poly "REBAR_MAIN" \'((568.0 198.0) (568.0 188.5) (632.0 188.5) (632.0 198.0)) nil)',
            '  (dl-poly "REBAR_HIDDEN" \'((583.0 154.0) (583.0 222.0) (572.0 222.0)) nil)',
            '  (dl-poly "REBAR_HIDDEN" \'((617.0 154.0) (617.0 222.0) (628.0 222.0)) nil)',
            '  (dl-line "REBAR_STIRRUP" 581.5 162.0 618.5 162.0)',
            '  (dl-line "REBAR_STIRRUP" 581.5 170.0 618.5 170.0)',
            '  (dl-line "REBAR_MESH" 568.0 226.5 632.0 226.5)',
            '  (foreach dx \'(573.0 584.0 595.0 606.0 617.0 628.0) (dl-dot dx 190.0 0.44))',
            f'  (dl-bm 633.0 216.0 2.5 "{mk_det}")',
            '  (dl-line "BAR_LABELS" 617.0 216.0 630.5 216.0)',
            '  (dl-text "TEXT_LABELS" 600.0 179.0 1.80 "150mm M15 PCC" 0.0 1 2 0.82)',
            '  (dl-dim-h "GFC_DIM_DET" 578.0 622.0 154.0 154.0 148.0 "")',
            '  (dl-dim-v "GFC_DIM_DET" 184.0 194.0 564.0 578.0 556.5 "")',
            '  (dl-title-ul 600.0 139.0 3.0 "ANCHORAGE / JUNCTION DETAIL")',
            '  (dl-text "VIEW_TITLES" 600.0 134.2 2.1 "(IRC:78 | SCALE 1:15)" 0.0 1 0 0.85)',
        ])
    lines.append(")")
    return lines


def generate_general_component_parametric_lsp(cid: str, payload: dict[str, Any] | None = None) -> str:
    """Generate a complete 21-layer colored `DL-SD-LSP-1.0` AutoLISP Shop Drawing for ANY of the 12 non-psci components."""
    payload = payload or {}
    cid_clean = str(cid or "solid_slab").strip().lower()
    if cid_clean not in COMPONENT_LISP_META:
        cid_clean = "solid_slab"

    meta_cfg = COMPONENT_LISP_META[cid_clean]
    b_key = STUDIO_TO_BRIDGE_KEY.get(cid_clean, "deck_slab")
    def_tpl = get_default_builtin_for_component(cid_clean)
    raw_params = dict(COMPONENT_DEFAULT_PARAMS.get(cid_clean) or {})
    if isinstance(payload.get("params"), dict):
        for k, v in payload["params"].items():
            if v is not None:
                raw_params[k] = v

    cover_mm = int(round(max(25.0, min(100.0, float(payload.get("cover_mm") or payload.get("cover") or def_tpl.get("cover") or 45)))))
    conc_grade = str(payload.get("concreteGrade") or payload.get("concrete_grade") or def_tpl.get("concreteGrade") or "M35").strip()
    steel_grade = str(payload.get("steelGrade") or payload.get("steel_grade") or def_tpl.get("steelGrade") or "Fe500D").strip()
    tpl_name = str(payload.get("templateName") or payload.get("name") or def_tpl["name"]).strip()
    code_ref = str(payload.get("codeRef") or payload.get("code_ref") or def_tpl.get("codeRef") or meta_cfg["code_std"]).strip()
    pattern = str(payload.get("pattern") or payload.get("activePattern") or def_tpl.get("pattern") or "uniform_straight")
    cut_ratio = float(payload.get("cutRatio") if payload.get("cutRatio") is not None else float(def_tpl.get("cutRatio") or 0.20))
    stirrup_zone = str(payload.get("stirrupZone") or def_tpl.get("stirrupZone") or "zoned_3")

    in_layers = payload.get("layers")
    in_sgs = payload.get("sprayGroups") or payload.get("spray_groups")
    if isinstance(in_layers, list) and len(in_layers) > 0:
        layers_use = [dict(x) for x in in_layers if isinstance(x, dict)]
        sgs = compile_layers_to_spray_groups(cid_clean, raw_params, cover_mm, layers_use, pattern, cut_ratio, stirrup_zone)
    elif isinstance(in_sgs, list) and len(in_sgs) > 0:
        sgs = [dict(x) for x in in_sgs if isinstance(x, dict)]
        layers_use = []
        for idx, g in enumerate(sgs):
            gp = g.get("gap") if isinstance(g.get("gap"), dict) else {}
            mode_g = "count" if gp.get("mode") == "count" else "spacing"
            qty_g = int(gp.get("count", 6)) if mode_g == "count" else int(gp.get("end_gap_mm") or gp.get("gap_mm") or 150)
            layers_use.append({
                "id": str(g.get("id") or f"L{idx + 1}"),
                "mark": str(g.get("mark") or f"B{idx + 1}"),
                "role": str(g.get("role") or "main"),
                "desc": str(g.get("desc") or g.get("role") or "Bar"),
                "shape": str(g.get("shape") or "00 (Straight)"),
                "dia": nearest_dia(g.get("dia_mm") or g.get("dia") or 16, 16),
                "altDia": nearest_dia(g.get("alt_dia_mm") or g.get("altDia") or 0, 0),
                "mode": mode_g,
                "qty": qty_g,
                "endPitchMm": int(gp.get("end_gap_mm") or qty_g),
                "midPitchMm": int(gp.get("mid_gap_mm") or qty_g),
                "legs": int(g.get("legs") or 2),
                "strandsPerCable": int(g.get("strands_per_cable") or 0),
                "visible": g.get("visible") is not False,
                "color": str(g.get("color") or "#ef4444"),
            })
    else:
        layers_use = [dict(x) for x in def_tpl["studioState"]["layers"]]
        sgs = compile_layers_to_spray_groups(cid_clean, raw_params, cover_mm, layers_use, pattern, cut_ratio, stirrup_zone)

    ev = evaluate_spray_groups_3d(cid_clean, raw_params, cover_mm, sgs, max_vis_per_instance=72)

    # Slice exact 1:1 3D concrete + rebar scene into 4 orthographic/section views!
    vis_params = dict(raw_params)
    if cid_clean == "pile_cap":
        vis_params["pileLen"] = min(4200, int(round(float(vis_params.get("pileLen", 12000)))))
    elif cid_clean == "well_caisson":
        vis_params["wellH"] = min(8500, int(round(float(vis_params.get("wellH", 14000)))))

    scene = build_3d_assembly_scene({
        "assembly": "single_component",
        "component": cid_clean,
        "params": vis_params,
        "cover_mm": cover_mm,
        "spray_groups": sgs,
    })

    is_vertical_shaft = cid_clean in ("pier_circ", "pier_rect", "well_caisson")
    vw_elev = _slice_or_project_view(scene, "elevation", station_ratio=0.50)
    vw_plan = _slice_or_project_view(scene, "horizontal_plan_section" if is_vertical_shaft else "plan", station_ratio=0.50)
    sec_vtype = "horizontal_plan_section" if is_vertical_shaft else "cross_section"
    vw_seca = _slice_or_project_view(scene, sec_vtype, station_ratio=0.10)
    vw_secb = _slice_or_project_view(scene, sec_vtype, station_ratio=0.50)

    is_slab_comp = cid_clean == "solid_slab"
    slab_d_mm = float(raw_params.get("slD", 220.0)) if is_slab_comp else 0.0
    if is_slab_comp:
        # Mark tall outer crash-barrier side wall in Elevation as dashed CONCRETE_HIDDEN so slab rebar is never obscured!
        ev_min = vw_elev["bbox_2d"][2]
        for cp_e in (vw_elev.get("concrete_polys") or []):
            pts_e = cp_e.get("pts") or []
            if pts_e and (max(q[1] for q in pts_e) - ev_min) > (slab_d_mm + 160.0):
                cp_e["hidden"] = True
        # Crop symmetrical wide Deck Slab sections to Half-Symmetry (`[-W/2 .. +450 mm]`) so 220mm slab renders >2.5x larger!
        vw_seca = _crop_half_symmetry_view(vw_seca, u_cut_max=450.0)
        vw_secb = _crop_half_symmetry_view(vw_secb, u_cut_max=450.0)

    s_elev = _pick_metric_scale(vw_elev["bbox_2d"][1] - vw_elev["bbox_2d"][0], vw_elev["bbox_2d"][3] - vw_elev["bbox_2d"][2], 275.0, 145.0, 20)
    s_plan = _pick_metric_scale(vw_plan["bbox_2d"][1] - vw_plan["bbox_2d"][0], vw_plan["bbox_2d"][3] - vw_plan["bbox_2d"][2], 275.0, 145.0, 20)
    s_sec = _pick_metric_scale(
        max(vw_seca["bbox_2d"][1] - vw_seca["bbox_2d"][0], vw_secb["bbox_2d"][1] - vw_secb["bbox_2d"][0]),
        max(vw_seca["bbox_2d"][3] - vw_seca["bbox_2d"][2], vw_secb["bbox_2d"][3] - vw_secb["bbox_2d"][2]),
        155.0 if is_slab_comp else 130.0,
        135.0,
        15,
    )

    # Compute mid-subdivision dimensions on Elevation & Section A-A so >= 14 associative DIMENSIONs are emitted
    eu0, eu1, ev0, ev1 = vw_elev["bbox_2d"]
    emid = 0.5 * (eu0 + eu1)
    equart = eu0 + 0.25 * (eu1 - eu0)
    elev_sub_h = [(eu0, equart), (equart, emid), (emid, eu1)]
    elev_right_v = [(ev0, ev0 + slab_d_mm)] if (is_slab_comp and slab_d_mm >= 120.0) else None

    pu0, pu1, pv0, pv1 = vw_plan["bbox_2d"]
    pmid = 0.5 * (pu0 + pu1)
    plan_sub_h = [(pu0, pmid), (pmid, pu1)]

    su0, su1, sv0, sv1 = vw_seca["bbox_2d"]
    if is_slab_comp:
        seca_sub_h = [(su0, su0 + 500.0), (su0 + 500.0, 0.0)] if su0 < -1200.0 else [(su0, 0.5 * (su0 + su1))]
        sec_right_v = [(sv0, sv0 + slab_d_mm)]
    else:
        smid = 0.5 * (su0 + su1)
        seca_sub_h = [(su0, smid), (smid, su1)]
        sec_right_v = None

    # Declarative *DL_PARAMS* & *DL_BARS*
    dl_params_lines = [
        f'    ("{_esc(k)}" . {int(round(float(v))) if isinstance(v, (int, float)) else 0})'
        for k, v in raw_params.items()
        if isinstance(v, (int, float))
    ]
    dl_bars_lines: list[str] = []
    for ly in layers_use:
        if ly.get("visible") is False:
            continue
        mk = _esc(ly.get("mark", "B1"))
        rl = _esc(ly.get("role", "main"))
        sh = _esc(normalize_shape(ly.get("shape"), "00 (Straight)"))
        cl = str(ly.get("color", "#ef4444")).replace('"', "")
        ds = _esc(ly.get("desc", rl))
        dia_i = int(nearest_dia(ly.get("dia") or 16, 16))
        alt_i = int(nearest_dia(ly.get("altDia") or 0, 0))
        md_s = "count" if ly.get("mode") == "count" else "spacing"
        qty_i = int(round(float(ly.get("qty") or 6)))
        ep_i = int(round(float(ly.get("endPitchMm") or qty_i)))
        mp_i = int(round(float(ly.get("midPitchMm") or qty_i)))
        lg_i = int(round(float(ly.get("legs") or 2)))
        st_i = int(round(float(ly.get("strandsPerCable") or ly.get("strands_per_cable") or 0)))
        dl_bars_lines.append(
            f'  \'(("MARK" . "{mk}") ("ROLE" . "{rl}") ("DIA" . {dia_i}) ("ALT_DIA" . {alt_i}) '
            f'("MODE" . "{md_s}") ("QTY" . {qty_i}) ("END_PITCH" . {ep_i}) ("MID_PITCH" . {mp_i}) '
            f'("LEGS" . {lg_i}) ("STRANDS" . {st_i}) ("SHAPE" . "{sh}") ("COLOR" . "{cl}") ("DESC" . "{ds}"))'
        )

    # Build Right-Hand Schedule of Reinforcement Lisp (100% View Bar-Mark <-> NOS <-> IS:2502 Shape Table Parity!)
    groups_eval = [g for g in (ev.get("groups_eval") or []) if int(g.get("sprayed_count") or 0) > 0][:18]
    if not groups_eval:
        groups_eval = list(ev.get("groups_eval") or [])[:12]
    schedule_by_mark: dict[str, dict[str, Any]] = {}
    for idx_g, ge_it in enumerate(groups_eval):
        mk_g = _esc(str(ge_it.get("mark") or f"B{idx_g + 1}")[:4])
        schedule_by_mark[mk_g] = ge_it

    n_rows = max(1, len(groups_eval))
    y_top_tbl = 556.0
    y_hdr_bot = 546.5
    row_h = min(14.5, 198.0 / float(n_rows))
    y_bot_tbl = round(y_hdr_bot - n_rows * row_h, 2)

    sched_lines: list[str] = [
        "(defun dl-draw-schedule ()",
        f"  (setq x0 672.0 x1 684.5 x2 698.0 x3 727.5 x4 743.5 x5 763.5 x6 835.0 yB {y_bot_tbl:.2f} yH {y_hdr_bot:.2f} yT {y_top_tbl:.2f})",
        '  (dl-title-ul-on "VIEW_TITLES" 753.5 566.5 3.0 "SCHEDULE OF REINFORCEMENT")',
        '  (dl-rect "SCHEDULE_GRID" x0 yB x6 yT)',
        '  (foreach xv (list x1 x2 x3 x4 x5) (dl-line "SCHEDULE_GRID" xv yB xv yT))',
        '  (dl-line "SCHEDULE_GRID" x0 yH x6 yH)',
        '  (dl-text "SCHEDULE_TEXT" 678.2 551.2 1.75 "MKD" 0.0 1 2 0.80)',
        '  (dl-text "SCHEDULE_TEXT" 691.2 551.2 1.75 "DIA" 0.0 1 2 0.80)',
        '  (dl-text "SCHEDULE_TEXT" 712.7 551.2 1.75 "SPACING" 0.0 1 2 0.80)',
        '  (dl-text "SCHEDULE_TEXT" 735.5 551.2 1.75 "NOS" 0.0 1 2 0.82)',
        '  (dl-text "SCHEDULE_TEXT" 753.5 551.2 1.75 "CUT(m)" 0.0 1 2 0.80)',
        '  (dl-text "SCHEDULE_TEXT" 799.2 551.2 1.75 "IS:2502 BAR SHAPE" 0.0 1 2 0.82)',
    ]
    txt_sc_r = 0.84 if row_h < 10.8 else 1.0
    for idx_r, ge in enumerate(groups_eval):
        yr_top = y_hdr_bot - idx_r * row_h
        yr_bot = yr_top - row_h
        ym = 0.5 * (yr_top + yr_bot)
        if idx_r < n_rows - 1:
            sched_lines.append(f'  (dl-line "SCHEDULE_GRID" x0 {yr_bot:.2f} x6 {yr_bot:.2f})')
        mk_r = _esc(str(ge.get("mark") or f"B{idx_r + 1}")[:4])
        dia_r = int(round(float(ge.get("dia_mm") or 16)))
        nos_r = int(round(float(ge.get("sprayed_count") or 1)))
        raw_gap = str(ge.get("gap_label") or "").strip()
        spc_r = _esc((raw_gap if "@" in raw_gap else "COUNTED")[:13])
        cut_r = float(ge.get("cut_length_m") or 1.0)
        sh_pts = _is2502_shape_poly(str(ge.get("shape") or "00"), str(ge.get("role") or "main"))
        sx0, sx1 = 768.0, 830.0
        sy0, sy1 = yr_bot + max(1.6, 0.24 * row_h), yr_top - max(1.2, 0.14 * row_h)
        sh_expr = " ".join(
            f"'({sx0 + nx * (sx1 - sx0):.2f} {sy0 + ny * (sy1 - sy0):.2f})"
            for nx, ny in sh_pts
        )
        bm_r = min(2.45, 0.36 * row_h)
        sched_lines.extend([
            f'  (dl-bm 678.2 {ym:.2f} {bm_r:.2f} "{mk_r}")',
            f'  (dl-text "SCHEDULE_TEXT" 691.2 {ym:.2f} {1.82 * txt_sc_r:.2f} "T{dia_r}" 0.0 1 2 0.82)',
            f'  (dl-text "SCHEDULE_TEXT" 712.7 {ym:.2f} {1.68 * txt_sc_r:.2f} "{spc_r}" 0.0 1 2 0.78)',
            f'  (dl-text "SCHEDULE_TEXT" 735.5 {ym:.2f} {1.82 * txt_sc_r:.2f} "{nos_r}" 0.0 1 2 0.84)',
            f'  (dl-text "SCHEDULE_TEXT" 753.5 {ym:.2f} {1.75 * txt_sc_r:.2f} "{cut_r:.2f}" 0.0 1 2 0.80)',
            f'  (dl-poly "SCHEDULE_SHAPES" (list {sh_expr}) nil)',
            f'  (dl-text "SCHEDULE_TEXT" 799.0 {yr_bot + 1.05:.2f} {1.35 * txt_sc_r:.2f} "L={int(round(cut_r * 1000))}mm" 0.0 1 0 0.78)',
        ])

    conc_m3 = float(ev.get("concrete_m3") or 1.0)
    hysd_kg = float(ev.get("hysd_steel_kg") or 0.0)
    pt_kg = float(ev.get("pt_strand_kg") or 0.0)
    tot_kg = float(ev.get("total_steel_kg") or 0.0)
    rat_kg_m3 = float(ev.get("steel_ratio_kg_m3") or 0.0)
    max_dia = max([int(nearest_dia(ly.get("dia") or 16, 16)) for ly in layers_use] or [16])
    lap_mm = max(600, int(round((56.0 * max_dia) / 50.0) * 50))

    sched_lines.extend([
        '  ;; IS:2502 BBS & Concrete Summary Box',
        '  (dl-rect "SCHEDULE_GRID" 672.0 312.0 835.0 340.5)',
        '  (dl-line "SCHEDULE_GRID" 672.0 333.5 835.0 333.5)',
        '  (dl-text "VIEW_TITLES" 753.5 337.0 2.10 "IS:2502 BBS & QUANTITY SUMMARY" 0.0 1 2 0.84)',
        f'  (dl-text "SCHEDULE_TEXT" 675.0 328.8 1.85 "CONCRETE ({_esc(conc_grade)}): {conc_m3:.2f} cu.m  |  CLEAR COVER: {cover_mm} mm" 0.0 0 2 0.80)',
        f'  (dl-text "SCHEDULE_TEXT" 675.0 323.2 1.85 "HYSD STEEL ({_esc(steel_grade)}): {hysd_kg:.1f} kg  |  PT STRANDS: {pt_kg:.1f} kg" 0.0 0 2 0.80)',
        f'  (dl-text "SCHEDULE_TEXT" 675.0 317.2 1.90 "TOTAL COMPONENT STEEL: {tot_kg:.1f} kg ({rat_kg_m3:.1f} kg/cu.m)" 0.0 0 2 0.82)',
        ")",
    ])

    emitted_marks: set[str] = set()
    band_plan = cid_clean in ("solid_slab", "pile_cap", "open_footing", "box_2cell")
    elev_fn = _emit_projected_view_lisp(
        "dl-draw-elevation",
        vw_elev,
        cx_box=190.0,
        cy_box=472.0,
        box_w=275.0,
        box_h=145.0,
        dimstyle_name="GFC_DIM_ELEV",
        scale_denom=s_elev,
        title_line_1="LONGITUDINAL SECTION SHOWING REINF." if is_slab_comp else "ELEVATION SHOWING REINFORCEMENT",
        title_line_2=meta_cfg["title_2"],
        add_cut_markers=True,
        sub_dims_h=elev_sub_h,
        right_dims_v=elev_right_v,
        schedule_by_mark=schedule_by_mark,
        emitted_marks=emitted_marks,
    )
    plan_fn = _emit_projected_view_lisp(
        "dl-draw-plan",
        vw_plan,
        cx_box=190.0,
        cy_box=215.0,
        box_w=275.0,
        box_h=145.0,
        dimstyle_name="GFC_DIM_PLAN",
        scale_denom=s_plan,
        title_line_1="HORIZONTAL SECTION / PLAN VIEW" if is_vertical_shaft else "PLAN SHOWING REINFORCEMENT (REPRESENTATIVE)",
        sub_dims_h=plan_sub_h,
        band_plan_bars=band_plan,
        schedule_by_mark=schedule_by_mark,
        emitted_marks=emitted_marks,
    )
    seca_fn = _emit_projected_view_lisp(
        "dl-draw-sec-aa",
        vw_seca,
        cx_box=505.0,
        cy_box=472.0,
        box_w=195.0,
        box_h=145.0,
        dimstyle_name="GFC_DIM_SEC",
        scale_denom=s_sec,
        title_line_1="HALF-SECTION A-A (SUPPORT / END ZONE)" if is_slab_comp else "SECTION A-A (END / HINGE ZONE)",
        sub_dims_h=seca_sub_h,
        right_dims_v=sec_right_v,
        symmetry_break_right=is_slab_comp,
        schedule_by_mark=schedule_by_mark,
        emitted_marks=emitted_marks,
    )
    secb_fn = _emit_projected_view_lisp(
        "dl-draw-sec-bb",
        vw_secb,
        cx_box=445.0,
        cy_box=215.0,
        box_w=155.0 if is_slab_comp else 135.0,
        box_h=145.0,
        dimstyle_name="GFC_DIM_SEC",
        scale_denom=s_sec,
        title_line_1="HALF-SECTION B-B (MID-SPAN ZONE)" if is_slab_comp else "SECTION B-B (MID ZONE)",
        right_dims_v=sec_right_v,
        symmetry_break_right=is_slab_comp,
        schedule_by_mark=schedule_by_mark,
        emitted_marks=emitted_marks,
    )
    # Pick a genuine bar mark from `schedule_by_mark` for Special Detail (preferring any un-emitted mark or role match!)
    rem_marks = [m for m in schedule_by_mark if m not in emitted_marks]
    det_mk_pick = rem_marks[0] if rem_marks else (next(iter(schedule_by_mark), "B1"))
    detail_fn = _emit_special_detail_lisp(meta_cfg["detail_kind"], cover_mm, detail_mark=det_mk_pick)
    if meta_cfg["detail_kind"] not in ("mesh_m1", "mesh_m2"):
        emitted_marks.add(det_mk_pick)
    still_missing = [m for m in schedule_by_mark if m not in emitted_marks]
    if still_missing:
        extra_co_lines: list[str] = []
        for idx_m, mk_m in enumerate(still_missing[:6]):
            ge_m = schedule_by_mark[mk_m]
            d_m = int(round(float(ge_m.get("dia_mm") or 16)))
            n_m = int(round(float(ge_m.get("sprayed_count") or 1)))
            ym_sup = round(254.0 + idx_m * 6.0, 2)
            extra_co_lines.append(f'  (dl-bm 568.0 {ym_sup:.2f} 2.35 "{mk_m}")')
            extra_co_lines.append(f'  (dl-text "TEXT_LABELS" 571.2 {ym_sup:.2f} 1.65 "T{d_m} ({n_m}N)" 0.0 0 2 0.80)')
            emitted_marks.add(mk_m)
        detail_fn = detail_fn[:-1] + extra_co_lines + [")"]

    proj_title = _esc(payload.get("projectTitle") or f"CONSTRUCTION OF BRIDGE - {meta_cfg['title_2']}").upper()
    proj_lines = _wrap_words(proj_title, max_chars=38, max_lines=3)
    client_nm = _wrap_words(_esc(payload.get("clientName") or "PROJECT AUTHORITY / CLIENT").upper(), max_chars=34, max_lines=1)[0]
    drg_no = _esc(payload.get("drawingNo") or f"DLCSPL-GFC-{meta_cfg['drg_code']}-RF-01").upper()
    span_lbl = _wrap_words(_esc(payload.get("spanLabel") or f"({conc_grade} | {steel_grade} | COVER {cover_mm}mm)").upper(), max_chars=34, max_lines=1)[0]
    tb_title2 = _wrap_words(meta_cfg["title_2"], max_chars=34, max_lines=1)[0]
    cmd_name = meta_cfg["cmd"]

    return f""";; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — PARAMETRIC HYBRID DL-SD AUTOLISP (.LSP)
;; FORMAT    : DL-SD-LSP-1.0 (Bidirectional Custom Template Input + GFC SD Output)
;; COMPONENT : {cid_clean} ({meta_cfg["title_2"]})
;; SHEET     : A1 LANDSCAPE (841 x 594 mm) — 21 SEMANTIC ACI-COLORED LAYERS
;; SCALES    : Elevation 1:{s_elev} | Plan 1:{s_plan} | Sections A-A & B-B 1:{s_sec}
;; USAGE     : 1) In AutoCAD: APPLOAD -> Type Command: {cmd_name}  (or DLSD)
;;             2) In Design Line Smart Bridge: Rebar & .LSP Studio -> Upload .LSP
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. DECLARATIVE PARAMETRIC RULE HEADER (READ BY SMART BRIDGE .LSP IMPORTER)
;; ----------------------------------------------------------------------------
(setq *DL_META*
  '(("FORMAT" . "DL-SD-LSP-1.0")
    ("COMPONENT" . "{cid_clean}")
    ("BRIDGE_KEY" . "{b_key}")
    ("NAME" . "{_esc(tpl_name)}")
    ("CODE_REF" . "{_esc(code_ref)}")
    ("CONCRETE_GRADE" . "{_esc(conc_grade)}")
    ("STEEL_GRADE" . "{_esc(steel_grade)}")
    ("COVER_MM" . {cover_mm})
    ("PATTERN" . "{_esc(pattern)}")
    ("CUT_RATIO" . {cut_ratio:.3f})
    ("STIRRUP_ZONE" . "{_esc(stirrup_zone)}")))

(setq *DL_PARAMS*
  '(
{chr(10).join(dl_params_lines)}
  ))

(setq *DL_BARS*
  (list
{chr(10).join(dl_bars_lines)}
  ))

;; ----------------------------------------------------------------------------
;; 1. LINETYPES, TEXT STYLE, 21 COLORED LAYERS & METRIC NATIVE DIMSTYLES
;; ----------------------------------------------------------------------------
(defun dl-ensure-ltypes ()
  (if (not (tblsearch "LTYPE" "DASHED"))
    (entmake (list '(0 . "LTYPE") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLinetypeTableRecord")
      '(2 . "DASHED") '(70 . 0) '(3 . "Dashed __ __ __") '(72 . 65) '(73 . 2) '(40 . 3.0) '(49 . 2.0) '(74 . 0) '(49 . -1.0) '(74 . 0))))
  (if (not (tblsearch "LTYPE" "CENTER"))
    (entmake (list '(0 . "LTYPE") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLinetypeTableRecord")
      '(2 . "CENTER") '(70 . 0) '(3 . "Center ____ _ ____") '(72 . 65) '(73 . 4) '(40 . 8.0)
      '(49 . 4.5) '(74 . 0) '(49 . -1.0) '(74 . 0) '(49 . 1.5) '(74 . 0) '(49 . -1.0) '(74 . 0))))
)

(defun dl-make-layer (name col ltype lw)
  (if (not (tblsearch "LAYER" name))
    (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLayerTableRecord")
      (cons 2 name) '(70 . 0) (cons 62 col) (cons 6 ltype) (cons 370 lw)))
    (command "_.LAYER" "_C" (itoa col) name "_LT" ltype name "_LW" (/ (float lw) 100.0) name "")
  )
)

(defun dl-setup-layers-and-styles ()
  (dl-ensure-ltypes)
  (if (not (tblsearch "STYLE" "DL_ROMANS"))
    (entmake (list '(0 . "STYLE") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbTextStyleTableRecord")
      '(2 . "DL_ROMANS") '(70 . 0) '(40 . 0.0) '(41 . 0.85) '(50 . 0.0) '(71 . 0) '(42 . 2.2) '(3 . "romans.shx") '(4 . ""))))

  (dl-make-layer "BORDER"          7   "CONTINUOUS" 35)
  (dl-make-layer "TITLEBLOCK"      8   "CONTINUOUS" 20)
  (dl-make-layer "TITLEBLOCK_TEXT" 7   "CONTINUOUS" 18)
  (dl-make-layer "CONSULTANT_LOGO" 140 "CONTINUOUS" 25)
  (dl-make-layer "CONCRETE"        3   "CONTINUOUS" 30)
  (dl-make-layer "CONCRETE_HIDDEN" 8   "DASHED"     15)
  (dl-make-layer "REBAR_MAIN"      1   "CONTINUOUS" 25)
  (dl-make-layer "REBAR_WEB_SKIN"  30  "CONTINUOUS" 20)
  (dl-make-layer "REBAR_HIDDEN"    30  "DASHED"     18)
  (dl-make-layer "REBAR_STIRRUP"   6   "CONTINUOUS" 20)
  (dl-make-layer "REBAR_DOT"       2   "CONTINUOUS" 25)
  (dl-make-layer "REBAR_MESH"      40  "CONTINUOUS" 20)
  (dl-make-layer "DIMENSIONS"      4   "CONTINUOUS" 13)
  (dl-make-layer "BAR_LABELS"      2   "CONTINUOUS" 15)
  (dl-make-layer "TEXT_LABELS"     92  "CONTINUOUS" 15)
  (dl-make-layer "SECTION_CENTER"  1   "CONTINUOUS" 18)
  (dl-make-layer "VIEW_TITLES"     2   "CONTINUOUS" 25)
  (dl-make-layer "SCHEDULE_GRID"   4   "CONTINUOUS" 20)
  (dl-make-layer "SCHEDULE_TEXT"   7   "CONTINUOUS" 18)
  (dl-make-layer "SCHEDULE_SHAPES" 1   "CONTINUOUS" 20)
  (dl-make-layer "NOTES"           7   "CONTINUOUS" 18)

  (setvar "DIMTXSTY" "DL_ROMANS")
  (setvar "DIMCLRD" 256) (setvar "DIMCLRE" 256) (setvar "DIMCLRT" 256)
  (setvar "DIMTXT" 2.10) (setvar "DIMASZ" 1.95) (setvar "DIMEXE" 1.10) (setvar "DIMEXO" 0.60)
  (setvar "DIMGAP" 0.55) (setvar "DIMTAD" 1) (setvar "DIMTIH" 0) (setvar "DIMTOH" 0) (setvar "DIMDEC" 0)

  (setvar "DIMLFAC" {float(s_elev):.1f})
  (if (tblsearch "DIMSTYLE" "GFC_DIM_ELEV") (command "_.DIMSTYLE" "_S" "GFC_DIM_ELEV" "_Y") (command "_.DIMSTYLE" "_S" "GFC_DIM_ELEV"))
  (setvar "DIMLFAC" {float(s_plan):.1f})
  (if (tblsearch "DIMSTYLE" "GFC_DIM_PLAN") (command "_.DIMSTYLE" "_S" "GFC_DIM_PLAN" "_Y") (command "_.DIMSTYLE" "_S" "GFC_DIM_PLAN"))
  (setvar "DIMLFAC" {float(s_sec):.1f})
  (if (tblsearch "DIMSTYLE" "GFC_DIM_SEC")  (command "_.DIMSTYLE" "_S" "GFC_DIM_SEC" "_Y")  (command "_.DIMSTYLE" "_S" "GFC_DIM_SEC"))
  (setvar "DIMLFAC" 10.0)
  (if (tblsearch "DIMSTYLE" "GFC_DIM_10")   (command "_.DIMSTYLE" "_S" "GFC_DIM_10" "_Y")   (command "_.DIMSTYLE" "_S" "GFC_DIM_10"))
  (setvar "DIMLFAC" 15.0)
  (if (tblsearch "DIMSTYLE" "GFC_DIM_DET")  (command "_.DIMSTYLE" "_S" "GFC_DIM_DET" "_Y")  (command "_.DIMSTYLE" "_S" "GFC_DIM_DET"))
)

;; ----------------------------------------------------------------------------
;; 2. PURE BYLAYER CAD ENTITY & ANNOTATION HELPERS
;; ----------------------------------------------------------------------------
(defun dl-line (lay x1 y1 x2 y2)
  (entmake (list '(0 . "LINE") (cons 8 lay) '(62 . 256) (list 10 (float x1) (float y1) 0.0) (list 11 (float x2) (float y2) 0.0))))
(defun dl-ltype-line (lay ltype x1 y1 x2 y2)
  (entmake (list '(0 . "LINE") (cons 8 lay) (cons 6 ltype) '(62 . 256) (list 10 (float x1) (float y1) 0.0) (list 11 (float x2) (float y2) 0.0))))
(defun dl-poly (lay pts closed)
  (entmake (append (list '(0 . "LWPOLYLINE") '(100 . "AcDbEntity") (cons 8 lay) '(62 . 256) '(100 . "AcDbPolyline") (cons 90 (length pts)) (cons 70 (if closed 1 0)) '(43 . 0.0))
    (mapcar '(lambda (p) (list 10 (float (car p)) (float (cadr p)))) pts))))
(defun dl-rect (lay x1 y1 x2 y2) (dl-poly lay (list (list x1 y1) (list x2 y1) (list x2 y2) (list x1 y2)) T))
(defun dl-circle (lay cx cy r) (entmake (list '(0 . "CIRCLE") (cons 8 lay) '(62 . 256) (list 10 (float cx) (float cy) 0.0) (cons 40 (float r)))))
(defun dl-dot-on (lay cx cy r)
  (entmake (list '(0 . "LWPOLYLINE") '(100 . "AcDbEntity") (cons 8 lay) '(62 . 256) '(100 . "AcDbPolyline") '(90 . 2) '(70 . 1)
    (cons 43 (float r)) (list 10 (float (- cx (* 0.5 r))) (float cy)) '(42 . 1.0) (list 10 (float (+ cx (* 0.5 r))) (float cy)) '(42 . 1.0))))
(defun dl-dot (cx cy r) (dl-dot-on "REBAR_DOT" cx cy r))
(defun dl-arc (lay cx cy r ang1-deg ang2-deg)
  (entmake (list '(0 . "ARC") (cons 8 lay) '(62 . 256) (list 10 (float cx) (float cy) 0.0) (cons 40 (float r)) (cons 50 (* pi (/ (float ang1-deg) 180.0))) (cons 51 (* pi (/ (float ang2-deg) 180.0))))))
(defun dl-solid3 (lay x1 y1 x2 y2 x3 y3)
  (entmake (list '(0 . "SOLID") (cons 8 lay) '(62 . 256) (list 10 (float x1) (float y1) 0.0) (list 11 (float x2) (float y2) 0.0) (list 12 (float x3) (float y3) 0.0) (list 13 (float x3) (float y3) 0.0))))
(defun dl-text (lay x y h txt rot-deg halign valign wid)
  (setq pt (list (float x) (float y) 0.0) rot-rad (* pi (/ (float rot-deg) 180.0)))
  (if (and (= halign 0) (= valign 0))
    (entmake (list '(0 . "TEXT") (cons 8 lay) '(62 . 256) '(7 . "DL_ROMANS") (cons 10 pt) (cons 40 (float h)) (cons 41 (float wid)) (cons 50 rot-rad) (cons 1 txt)))
    (entmake (list '(0 . "TEXT") (cons 8 lay) '(62 . 256) '(7 . "DL_ROMANS") (cons 10 pt) (cons 11 pt) (cons 40 (float h)) (cons 41 (float wid)) (cons 50 rot-rad) (cons 72 halign) (cons 73 valign) (cons 1 txt)))))
(defun dl-title-ul-on (lay cx y h txt)
  (dl-text lay cx y h txt 0.0 1 0 0.90)
  (setq halfw (* 0.43 h (strlen txt)))
  (dl-line lay (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h))))
(defun dl-title-ul (cx y h txt) (dl-title-ul-on "VIEW_TITLES" cx y h txt))
(defun dl-bm (cx cy r lbl) (dl-circle "BAR_LABELS" cx cy r) (dl-text "BAR_LABELS" cx cy (* r 0.72) lbl 0.0 1 2 0.82))
(defun dl-dim-h (dstyle x1 x2 yext1 yext2 ydim txt-ovr)
  (setvar "CLAYER" "DIMENSIONS") (command "_.DIMSTYLE" "_R" dstyle)
  (setq p1 (list (float x1) (float yext1) 0.0) p2 (list (float x2) (float yext2) 0.0) pd (list (float (* 0.5 (+ x1 x2))) (float ydim) 0.0))
  (if (and txt-ovr (> (strlen txt-ovr) 0)) (command "_.DIMLINEAR" p1 p2 "_T" txt-ovr "_H" pd) (command "_.DIMLINEAR" p1 p2 "_H" pd)))
(defun dl-dim-v (dstyle y1 y2 xext1 xext2 xdim txt-ovr)
  (setvar "CLAYER" "DIMENSIONS") (command "_.DIMSTYLE" "_R" dstyle)
  (setq p1 (list (float xext1) (float y1) 0.0) p2 (list (float xext2) (float y2) 0.0) pd (list (float xdim) (float (* 0.5 (+ y1 y2))) 0.0))
  (if (and txt-ovr (> (strlen txt-ovr) 0)) (command "_.DIMLINEAR" p1 p2 "_T" txt-ovr "_V" pd) (command "_.DIMLINEAR" p1 p2 "_V" pd)))
(defun dl-sec-cut-top (x ybot ytop lbl)
  (dl-line "SECTION_CENTER" x ybot x ytop)
  (dl-solid3 "SECTION_CENTER" x ytop x (- ytop 3.2) (+ x 3.1) (- ytop 1.6))
  (dl-text "SECTION_CENTER" (+ x 3.8) (- ytop 2.6) 2.8 lbl 0.0 0 0 0.88))
(defun dl-sec-cut-bot (x ytop ybot lbl)
  (dl-line "SECTION_CENTER" x ytop x ybot)
  (dl-solid3 "SECTION_CENTER" x ybot x (+ ybot 3.2) (+ x 3.1) (+ ybot 1.6))
  (dl-text "SECTION_CENTER" (+ x 3.8) (+ ybot 0.5) 2.8 lbl 0.0 0 0 0.88))

;; ----------------------------------------------------------------------------
;; 3. COORDINATED STRUCTURAL VIEWS + SPECIAL DETAIL + REINFORCEMENT SCHEDULE
;; ----------------------------------------------------------------------------
{chr(10).join(elev_fn)}

{chr(10).join(plan_fn)}

{chr(10).join(seca_fn)}

{chr(10).join(secb_fn)}

{chr(10).join(detail_fn)}

{chr(10).join(sched_lines)}

;; ----------------------------------------------------------------------------
;; 4. GENERAL NOTES & DESIGN LINE A1 TITLE BLOCK
;; ----------------------------------------------------------------------------
(defun dl-draw-notes ()
  (setq xn 676.0 yn 304.5)
  (dl-text "NOTES" xn yn 3.4 "NOTES:-" 0.0 0 0 0.90)
  (dl-line "NOTES" xn (- yn 1.1) (+ xn 26.0) (- yn 1.1))
  (setq notes-list
    (list
      '(0.0 "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS NOTED OTHERWISE.")
      '(0.0 "2. DO NOT SCALE DRAWING. FOLLOW WRITTEN DIMENSIONS ONLY.")
      '(0.0 "3. STRUCTURAL CONCRETE GRADE: {_esc(conc_grade)} AS PER IRC:112-2020.")
      '(0.0 "4. REINFORCEMENT STEEL: {_esc(steel_grade)} HYSD BARS PER IS:1786.")
      '(0.0 "5. CLEAR COVER TO OUTERMOST REINFORCEMENT: {cover_mm} mm.")
      '(0.0 "6. MINIMUM TENSILE LAP LENGTH: 56xDIA ({lap_mm} mm MIN),")
      '(4.0 "STAGGERED SO <= 50% BARS ARE LAPPED AT ONE SECTION.")
      '(0.0 "7. ALL CLOSED STIRRUPS & SEISMIC TIES SHALL HAVE 135-DEG")
      '(4.0 "HOOKS ANCHORED >= 10xDIA INTO CONFINED CONCRETE CORE.")
      '(0.0 "8. DESIGN STANDARD: {_esc(meta_cfg['code_std'])}.")
      '(0.0 "9. READ THIS DRAWING WITH BRIDGE GAD & FOUNDATION SHEETS.")
    ))
  (setq cur-y (- yn 6.0))
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 1.95 (cadr item) 0.0 0 0 0.82)
    (setq cur-y (- cur-y 4.1)))
)

(defun dl-draw-border-and-titleblock ()
  (dl-rect "BORDER" 0.55 5.21 839.13 590.50)
  (dl-line "BORDER" 0.55 49.23 839.13 49.23)
  (foreach xv '(10.08 31.33 112.48 209.93 310.60 436.08 597.32 635.42 686.99 717.42)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.23))
  (foreach yr '(10.12 15.71 21.29 26.88 32.47 38.06 43.65)
    (dl-line "TITLEBLOCK" 0.55 yr 112.48 yr))
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.0 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.0 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.0 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 115.2 44.5 2.0 "CLIENT / AUTHORITY :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 116.5 28.5 2.1 "{client_nm}" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 212.5 44.5 2.0 "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.8 33.2 2.05 "{proj_lines[0]}" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 214.8 27.6 2.05 "{proj_lines[1]}" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 214.8 22.0 2.05 "{proj_lines[2]}" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 313.5 44.5 2.0 "CONSULTANT :" 0.0 0 0 0.84)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 327.2 28.5 330.3 29.5)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 334.8 28.5 331.7 29.5)
  (dl-poly   "CONSULTANT_LOGO" '((324.5 30.2) (331.0 25.8) (337.5 30.2) (335.8 31.3) (331.0 28.0) (326.2 31.3)) T)
  (dl-text   "CONSULTANT_LOGO" 331.0 21.8 2.8  "DESIGN LINE"          0.0 1 0 0.85)
  (dl-text   "CONSULTANT_LOGO" 331.0 18.8 1.55 "CONSULTANCY SERVICES" 0.0 1 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.0 32.5 2.35 "DESIGN LINE CONSULTANCY SERVICES PVT LTD" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 27.6 2.00 "SCO 752-754, 7TH FLOOR, SATYA THE HIVE,"  0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 23.2 2.00 "SECTOR 102, GURUGRAM-122505"              0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.0 18.8 2.00 "SMART BRIDGE PARAMETRIC GFC ENGINE"       0.0 0 0 0.82)
  (foreach yr '(14.01 22.82 31.62 40.43) (dl-line "TITLEBLOCK" 597.32 yr 686.99 yr))
  (dl-text "TITLEBLOCK_TEXT" 601.5 44.8 2.2 "DRAWN BY"    0.0 0 2 0.84) (dl-text "TITLEBLOCK_TEXT" 661.2 44.8 2.4 "DLCS" 0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 36.0 2.2 "DESIGNED BY" 0.0 0 2 0.84) (dl-text "TITLEBLOCK_TEXT" 661.2 36.0 2.4 "DLCS" 0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 27.2 2.2 "CHECKED BY"  0.0 0 2 0.84) (dl-text "TITLEBLOCK_TEXT" 661.2 27.2 2.4 "AK"   0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 18.4 2.2 "APPROVED BY" 0.0 0 2 0.84) (dl-text "TITLEBLOCK_TEXT" 661.2 18.4 2.4 "AK"   0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5  9.6 2.2 "TEMPLATE:"   0.0 0 2 0.84) (dl-text "TITLEBLOCK_TEXT" 661.2  9.6 2.0 "{_esc(tpl_name[:14])}" 0.0 1 2 0.82)
  (dl-line "TITLEBLOCK" 686.99 36.41 839.13 36.41)
  (dl-line "TITLEBLOCK" 686.99 19.64 839.13 19.64)
  (dl-text "TITLEBLOCK_TEXT" 689.5 42.5 2.5 "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 42.5 2.8 "GFC / SD"   0.0 1 2 0.88)
  (dl-text "TITLEBLOCK_TEXT" 689.5 28.0 2.5 "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 32.6 2.15 "{meta_cfg['title_1']}"      0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.0 27.8 2.05 "{tb_title2}" 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 778.0 22.8 2.00 "{span_lbl}"            0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.5 "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 12.4 2.4 "{drg_no}"   0.0 1 2 0.85)
)

;; ----------------------------------------------------------------------------
;; 5. MASTER COMMANDS: {cmd_name} & DLSD
;; ----------------------------------------------------------------------------
(defun c:{cmd_name} ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
  (setq old-cmd (getvar "CMDECHO") old-osm (getvar "OSMODE") old-fil (getvar "FILLMODE")
        old-lay (getvar "CLAYER")  old-col (getvar "CECOLOR") old-lt (getvar "CELTYPE") old-lts (getvar "LTSCALE"))
  (defun *error* (msg)
    (if old-osm (setvar "OSMODE" old-osm)) (if old-fil (setvar "FILLMODE" old-fil))
    (if old-lay (setvar "CLAYER" old-lay)) (if old-col (setvar "CECOLOR" old-col))
    (if old-lt  (setvar "CELTYPE" old-lt)) (if old-lts (setvar "LTSCALE" old-lts))
    (if old-cmd (setvar "CMDECHO" old-cmd)) (princ))
  (setvar "CMDECHO" 0) (setvar "OSMODE" 0) (setvar "FILLMODE" 1)
  (setvar "CECOLOR" "BYLAYER") (setvar "CELTYPE" "BYLAYER") (setvar "MEASUREMENT" 1) (setvar "INSUNITS" 4) (setvar "LTSCALE" 1.0)
  (dl-setup-layers-and-styles)
  (dl-draw-elevation)
  (dl-draw-plan)
  (dl-draw-sec-aa)
  (dl-draw-sec-bb)
  (dl-draw-special-detail)
  (dl-draw-schedule)
  (dl-draw-notes)
  (dl-draw-border-and-titleblock)
  (setvar "CLAYER" "0") (setvar "OSMODE" old-osm) (setvar "FILLMODE" old-fil)
  (setvar "CECOLOR" old-col) (setvar "CELTYPE" old-lt) (command "_.REGEN") (command "_.ZOOM" "_.E") (setvar "CMDECHO" old-cmd)
  (princ)
)

(defun c:DLSD () (c:{cmd_name}))
(princ "\\n[Design Line Smart Bridge] Loaded {meta_cfg['title_2']}. Type {cmd_name} or DLSD to draw.\\n")
(princ)
"""
