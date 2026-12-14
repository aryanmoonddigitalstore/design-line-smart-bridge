"""3D-Synced 2D Multi-View GFC AutoCAD R2018 DXF Engine (`v6.11.0` — Directive K-78).

1:1 Python mirror of `frontend/rebar_2d_gfc_engine.js`, driven directly by the live 3D
`RebarSprayGroup` engine (`app/rebar_spray_engine.py`):
  • ZERO hardcoded dummy bars — every edit to bar dia, count, spacing, multi-row stacking,
    curtailment/crank, stirrup zoning, hiding/deleting layers (down to 0 bars), or custom
    `Bar Line + Array Path + Gap` updates ALL 2D DXF views automatically.
  • ALL 13 Bridge Components (`tbeam_3g`, `psci_girder`, `psc_box_1cell`, `solid_slab`,
    `box_2cell`, `cross_girder`, `pier_cap`, `pier_rect`, `pier_circ`, `pile_cap`,
    `open_footing`, `well_caisson`, `abutment`).
  • 4 Synchronized Views + Full Dimensions (mm):
      1. PLAN VIEW       — Concrete outline + hidden dashed webs/piles/walls + full dimensions
                           + IS:2502/SP:34 Single Representative Bar + Dimensioned Array Path
                           + Section Cut-Lines A-A (& B-B when arrangement changes).
      2. ELEVATION VIEW  — Longitudinal profile + overall/sub-height dimensions + automatic
                           3-Zone Stirrup Dimension Chain + Single Bar + Array Path + Cut-Lines.
      3. SECTION A-A     — Exact analytic plane intersection (`Pi_A ∩ 3D`) with scaled cut rebar
                           circles, in-plane bent polylines (90°/135° hooks), full cross-section
                           dimensions, and non-overlapping circular Bar-Mark callouts.
      4. SECTION B-B     — Automatically triggered & drawn whenever bar arrangement, bar count,
                           vertical position (crank/taper), spacing zone (`zoned_gap`), or
                           concrete cross-section changes vs Section A-A.
  • Reusable `emit_component_2d_views_to_msp(...)` helper so Stage-3 Final 2D Bridge Drawings
    can directly compose these live 3D-synced views into full bridge drawing packs.
  • Strict AutoCAD R2018 (`$INSUNITS=4`, `$MEASUREMENT=1`, `$LWDISPLAY=0`, ISO thin lineweights,
    0 `ezdxf.audit()` errors).
"""
from __future__ import annotations

import io
import math
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

from app.cad_style_ssot import enforce_cad_dxf_standards
from app.component_shape_settings import resolve_pile_code_geometry
from app.rebar_spray_engine import (
    _resolve_pier_cap_profile,
    _resolve_pier_wall_cutwater,
    compile_layers_to_spray_groups,
    evaluate_spray_groups_3d,
    normalize_raw_spray_group,
)
from app.rebar_spec_v2 import MIN_COVER_BY_STUDIO_COMP

PI = math.pi


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def _fmt_mm(v: float) -> str:
    return str(int(round(float(v))))


def _rect_poly(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _circle_poly(cx: float, cy: float, r: float, segs: int = 48) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(2.0 * PI * i / segs), cy + r * math.sin(2.0 * PI * i / segs))
        for i in range(segs)
    ]


def _pier_rect_concrete_poly(bx: float, by: float, cw_style: str) -> list[tuple[float, float]]:
    """True concrete footprint polygon for `pier_rect` ('none' | 'semicircular' | 'pointed')."""
    hx, hy = 0.5 * bx, 0.5 * by
    if cw_style not in ("semicircular", "pointed"):
        return _rect_poly(-hx, -hy, hx, hy)
    long_is_x = bx >= by
    l_conc = max(bx, by)
    t_conc = min(bx, by)
    r_conc = 0.5 * t_conc

    def _to_xy(u: float, v: float) -> tuple[float, float]:
        return (u, v) if long_is_x else (v, u)

    if cw_style == "semicircular":
        u_body = max(0.0, 0.5 * l_conc - r_conc)
        pts_uv: list[tuple[float, float]] = []
        n_arc = 16
        for k in range(n_arc + 1):
            th = 0.5 * PI - k * PI / float(n_arc)
            pts_uv.append((u_body + r_conc * math.cos(th), r_conc * math.sin(th)))
        for k in range(n_arc + 1):
            th = -0.5 * PI - k * PI / float(n_arc)
            pts_uv.append((-u_body + r_conc * math.cos(th), r_conc * math.sin(th)))
        return [_to_xy(u, v) for u, v in pts_uv]

    # Pointed 60 deg prow hexagon matching rebar_spray_engine._pier_rect_section_geom 1:1
    nose_conc = min(0.45 * l_conc, r_conc * 1.7320508075688772)
    hw_conc = max(0.0, 0.5 * l_conc - nose_conc)
    if hw_conc > 1e-3:
        pts_uv = [
            (hw_conc, r_conc),
            (0.5 * l_conc, 0.0),
            (hw_conc, -r_conc),
            (-hw_conc, -r_conc),
            (-0.5 * l_conc, 0.0),
            (-hw_conc, r_conc),
        ]
    else:
        pts_uv = [(0.5 * l_conc, 0.0), (0.0, -r_conc), (-0.5 * l_conc, 0.0), (0.0, r_conc)]
    return [_to_xy(u, v) for u, v in pts_uv]


def _pier_cap_elev_poly(hl: float, r_half: float, d_top: float, d_base: float, d_tip: float, cap_prof: str) -> list[tuple[float, float]]:
    """True concrete elevation silhouette for `pier_cap` ('flat' | 'chamfered' | 'curved')."""
    if cap_prof == "flat":
        return [(-hl, d_top), (hl, d_top), (hl, 0.0), (-hl, 0.0)]
    if cap_prof == "curved":
        n_seg = 12
        # Right cantilever soffit from (+hl, d_base - d_tip) down along concave quarter-ellipse to (+r_half, 0)
        pts: list[tuple[float, float]] = [(-hl, d_top), (hl, d_top)]
        for k in range(n_seg + 1):
            frac = 1.0 - k / float(n_seg)
            x_k = r_half + frac * (hl - r_half)
            z_k = math.sqrt(max(0.0, 1.0 - (1.0 - frac) ** 2)) * (d_base - d_tip)
            pts.append((x_k, z_k))
        # Left cantilever soffit from (-r_half, 0) up along concave quarter-ellipse to (-hl, d_base - d_tip)
        for k in range(n_seg + 1):
            frac = k / float(n_seg)
            x_k = -(r_half + frac * (hl - r_half))
            z_k = math.sqrt(max(0.0, 1.0 - (1.0 - frac) ** 2)) * (d_base - d_tip)
            pts.append((x_k, z_k))
        return pts
    # Linear chamfered soffit
    return [(-hl, d_top), (hl, d_top), (hl, d_base - d_tip), (r_half, 0.0), (-r_half, 0.0), (-hl, d_base - d_tip)]


def _clip_poly_v_min(pts: list[tuple[float, float]], v_min: float) -> list[list[tuple[float, float]]]:
    """Clip a 2D polyline [(u, v)] linearly against v >= v_min (NEVER drops vertices and breaks vertical bars!)."""
    if len(pts) < 2:
        return []
    runs: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    for k in range(len(pts) - 1):
        u0, v0 = float(pts[k][0]), float(pts[k][1])
        u1, v1 = float(pts[k + 1][0]), float(pts[k + 1][1])
        in0 = v0 >= v_min - 1e-6
        in1 = v1 >= v_min - 1e-6
        if in0 and in1:
            if not cur:
                cur.append((u0, v0))
            cur.append((u1, v1))
        elif in0 and not in1:
            denom = v1 - v0
            t = _clamp((v_min - v0) / denom, 0.0, 1.0) if abs(denom) > 1e-9 else 0.0
            hit = (u0 + t * (u1 - u0), v_min)
            if not cur:
                cur.append((u0, v0))
            if math.hypot(hit[0] - cur[-1][0], hit[1] - cur[-1][1]) > 0.2:
                cur.append(hit)
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
        elif not in0 and in1:
            denom = v1 - v0
            t = _clamp((v_min - v0) / denom, 0.0, 1.0) if abs(denom) > 1e-9 else 1.0
            hit = (u0 + t * (u1 - u0), v_min)
            cur = [hit]
            if math.hypot(u1 - hit[0], v1 - hit[1]) > 0.2:
                cur.append((u1, v1))
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def _extract_inplane_run(
    poly: list[Any],
    n_ax: int,
    u_ax: int,
    v_ax: int,
    tol_n: float = 15.0,
) -> tuple[float, float, list[tuple[float, float]]] | None:
    """Detect the dominant in-plane run of a bent U/L bar whose return hooks run perpendicular to the cut plane."""
    if len(poly) < 2:
        return None
    best_len = 0.0
    best_pts: list[tuple[float, float]] = []
    best_n_vals: list[float] = []
    cur_pts: list[tuple[float, float]] = []
    cur_n_vals: list[float] = []
    cur_len = 0.0
    for k in range(len(poly) - 1):
        p0, p1 = poly[k], poly[k + 1]
        n0, n1 = float(p0[n_ax]), float(p1[n_ax])
        if abs(n1 - n0) <= tol_n:
            u0, v0 = float(p0[u_ax]), float(p0[v_ax])
            u1, v1 = float(p1[u_ax]), float(p1[v_ax])
            if not cur_pts:
                cur_pts = [(u0, v0)]
                cur_n_vals = [n0]
            cur_pts.append((u1, v1))
            cur_n_vals.append(n1)
            cur_len += math.hypot(u1 - u0, v1 - v0)
        else:
            if cur_len > best_len and len(cur_pts) >= 2:
                best_len = cur_len
                best_pts = cur_pts
                best_n_vals = cur_n_vals
            cur_pts, cur_n_vals, cur_len = [], [], 0.0
    if cur_len > best_len and len(cur_pts) >= 2:
        best_len = cur_len
        best_pts = cur_pts
        best_n_vals = cur_n_vals
    if best_len < 250.0 or len(best_pts) < 2:
        return None
    run_n = 0.5 * (min(best_n_vals) + max(best_n_vals))
    return (best_len, run_n, best_pts)


def _girder_xs(deck_w: float, n_g: int, web_b: float, p: dict[str, Any] | None = None) -> list[float]:
    if isinstance(p, dict):
        ym = p.get("girderYmm")
        if isinstance(ym, list) and len(ym) >= 2:
            return [float(v) for v in ym]
        n = max(2, int(round(n_g)))
        sp_g = float(p["girderSp"]) if p.get("girderSp") else (deck_w - 1600.0) / max(1, n - 1)
        return [-0.5 * (n - 1) * sp_g + i * sp_g for i in range(n)]
    n = max(1, int(round(n_g)))
    if n == 1:
        return [0.0]
    edge = max(0.95 * web_b, 0.12 * deck_w)
    usable = max(400.0, deck_w - 2.0 * edge)
    return [-0.5 * usable + (i * usable) / (n - 1) for i in range(n)]


# =============================================================================
# 1. EXACT 13-COMPONENT CONCRETE VIEW GEOMETRY & DIMENSIONS (1:1 PARITY WITH JS)
# =============================================================================
def get_component_view_specs(cid: str, p: dict[str, Any]) -> dict[str, Any]:
    cid = str(cid or "tbeam_3g")

    if cid == "tbeam_3g":
        W = float(p.get("deckW", 8500))
        D = float(p.get("girderD", 1550))
        sT = float(p.get("slabT", 225))
        wB = float(p.get("webB", 350))
        L = float(p.get("span", 18000))
        nG = int(_clamp(round(float(p.get("nGirders", 3))), 2, 6))
        hw, hl = 0.5 * W, 0.5 * L
        gxs = _girder_xs(W, nG, wB, p)
        hh = min(150.0, max(80.0, round(0.40 * wB)))
        cbW, cbH = 450.0, 950.0
        topCbW, kneeCbW = round(0.38 * cbW), round(0.52 * cbW)
        sec_poly: list[tuple[float, float]] = [
            (-hw, D + cbH), (-hw + topCbW, D + cbH), (-hw + kneeCbW, D + 330.0), (-hw + cbW, D + 75.0), (-hw + cbW, D),
            (hw - cbW, D), (hw - cbW, D + 75.0), (hw - kneeCbW, D + 330.0), (hw - topCbW, D + cbH), (hw, D + cbH),
            (hw, D - sT),
        ]
        for gx in reversed(gxs):
            sec_poly.extend([
                (gx + 0.5 * wB + hh, D - sT),
                (gx + 0.5 * wB, D - sT - hh),
                (gx + 0.5 * wB, 0.0),
                (gx - 0.5 * wB, 0.0),
                (gx - 0.5 * wB, D - sT - hh),
                (gx - 0.5 * wB - hh, D - sT),
            ])
        sec_poly.append((-hw, D - sT))
        dH_sec = [{"a": -hw, "b": hw, "v": D + cbH, "side": "top", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}]
        if len(gxs) >= 2:
            dH_sec.append({"a": gxs[0], "b": gxs[1], "v": 0.0, "side": "bot", "tier": 1, "lbl": f"S = {_fmt_mm(gxs[1] - gxs[0])}"})
        dH_sec.append({"a": gxs[0] - 0.5 * wB, "b": gxs[0] + 0.5 * wB, "v": 0.0, "side": "bot", "tier": 2, "lbl": f"bw={_fmt_mm(wB)}"})
        dV_sec = [
            {"a": 0.0, "b": D, "u": -hw, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
            {"a": D - sT, "b": D, "u": hw, "side": "right", "tier": 1, "lbl": f"ts={_fmt_mm(sT)}"},
        ]
        return {
            "title": f"MULTI-GIRDER RCC T-BEAM DECK ({nG} GIRDERS)",
            "plan": {
                "title": "PLAN VIEW (DECK & GIRDERS)",
                "uAxis": 1, "vAxis": 0,
                "outlines": [_rect_poly(-hl, -hw, hl, hw)],
                "dashed": [_rect_poly(-hl, gx - 0.5 * wB, hl, gx + 0.5 * wB) for gx in gxs],
                "dimsH": [{"a": -hl, "b": hl, "v": hw, "side": "top", "tier": 1, "lbl": f"SPAN L = {_fmt_mm(L)}"}],
                "dimsV": [{"a": -hw, "b": hw, "u": -hl, "side": "left", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -0.43 * L, "lbl": "B"},
            },
            "elevation": {
                "title": "LONGITUDINAL ELEVATION (ALONG SPAN)",
                "uAxis": 1, "vAxis": 2,
                "outlines": [_rect_poly(-hl, 0.0, hl, D)],
                "dashed": [[(-hl, D - sT), (hl, D - sT)]],
                "dimsH": [{"a": -hl, "b": hl, "v": D, "side": "top", "tier": 1, "lbl": f"SPAN L = {_fmt_mm(L)}"}],
                "dimsV": [
                    {"a": 0.0, "b": D, "u": -hl, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
                    {"a": D - sT, "b": D, "u": hl, "side": "right", "tier": 1, "lbl": f"ts={_fmt_mm(sT)}"},
                ],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -0.43 * L, "lbl": "B"},
                "zonedAxisLen": L, "zonedU0": -hl,
            },
            "secA": {
                "title": "SECTION A-A (AT MID-SPAN)",
                "normalAxis": 1, "coordMm": 0.0, "bandMm": 240.0, "uAxis": 0, "vAxis": 2,
                "outlines": [sec_poly], "voids": [], "dimsH": dH_sec, "dimsV": dV_sec,
            },
            "secB": {
                "title": "SECTION B-B (AT SUPPORT / END ZONE)",
                "normalAxis": 1, "coordMm": -0.43 * L, "bandMm": 240.0, "uAxis": 0, "vAxis": 2,
                "outlines": [sec_poly], "voids": [], "dimsH": dH_sec, "dimsV": dV_sec,
            },
        }

    if cid == "psci_girder":
        W = float(p.get("deckW", 8400))
        D = float(p.get("girderD", 2720))
        wB = float(p.get("webB", 300))
        bulbW = float(p.get("bulbW", 900))
        sT = float(p.get("slabT", 220))
        L = float(p.get("span", 44500))
        nG = max(2, int(round(float(p.get("nGirders", 4)))))
        h_beam = max(600.0, D - sT)
        hw, hl = 0.5 * W, 0.5 * L
        eb_len = min(max(1200.0, float(p.get("endBlockL") or min(2300.0, 0.08 * L))), 0.22 * L)
        tap_len = min(max(1000.0, float(p.get("taperL") or min(2000.0, 0.07 * L))), 0.20 * L)
        if isinstance(p.get("girderYmm"), list) and len(p["girderYmm"]) >= 2:
            gxs = [float(v) for v in p["girderYmm"]]
        else:
            sp_g = float(p["girderSp"]) if p.get("girderSp") else (W - 1800.0) / max(1, nG - 1)
            gxs = [-0.5 * (nG - 1) * sp_g + i * sp_g for i in range(nG)]
        top_fw = float(p.get("topFlangeW") or max(bulbW, wB + 340.0))
        z_bot = float(min(260, round(0.12 * h_beam)))
        z_bot_h = float(min(460, z_bot + 190.0))
        z_top_f = float(h_beam - min(150, round(0.07 * h_beam)))
        z_top_h = float(z_top_f - min(120, round(0.05 * h_beam)))

        def _build_outlines_for_web_w(cur_wb: float) -> list[list[tuple[float, float]]]:
            outs: list[list[tuple[float, float]]] = []
            for gx in gxs:
                if cur_wb >= bulbW - 8.0:
                    outs.append([
                        (gx - 0.5 * top_fw, h_beam), (gx + 0.5 * top_fw, h_beam),
                        (gx + 0.5 * top_fw, z_top_f), (gx + 0.5 * bulbW, z_top_h),
                        (gx + 0.5 * bulbW, 0.0), (gx - 0.5 * bulbW, 0.0),
                        (gx - 0.5 * bulbW, z_top_h), (gx - 0.5 * top_fw, z_top_f),
                    ])
                else:
                    outs.append([
                        (gx - 0.5 * top_fw, h_beam), (gx + 0.5 * top_fw, h_beam),
                        (gx + 0.5 * top_fw, z_top_f), (gx + 0.5 * cur_wb, z_top_h),
                        (gx + 0.5 * cur_wb, z_bot_h), (gx + 0.5 * bulbW, z_bot),
                        (gx + 0.5 * bulbW, 0.0), (gx - 0.5 * bulbW, 0.0),
                        (gx - 0.5 * bulbW, z_bot), (gx - 0.5 * cur_wb, z_bot_h),
                        (gx - 0.5 * cur_wb, z_top_h), (gx - 0.5 * top_fw, z_top_f),
                    ])
            return outs

        mid_out = _build_outlines_for_web_w(wB)
        end_out = _build_outlines_for_web_w(bulbW)
        g_sp = round(abs(gxs[1] - gxs[0])) if len(gxs) >= 2 else 0
        dH_sec: list[dict[str, Any]] = [
            {"a": gxs[0] - 0.5 * top_fw, "b": gxs[-1] + 0.5 * top_fw, "v": h_beam + 160.0, "side": "top", "tier": 1, "lbl": f"{nG} Girders · tf={_fmt_mm(top_fw)}"},
        ]
        if g_sp > 0:
            dH_sec.append({"a": gxs[0], "b": gxs[1], "v": 0.0, "side": "bot", "tier": 1, "lbl": f"c/c {_fmt_mm(g_sp)}"})
        dH_sec.append({"a": gxs[0] - 0.5 * bulbW, "b": gxs[0] + 0.5 * bulbW, "v": 0.0, "side": "bot", "tier": 2, "lbl": f"bulb={_fmt_mm(bulbW)} / web={_fmt_mm(wB)}"})
        dV_sec = [
            {"a": 0.0, "b": h_beam, "u": gxs[0] - 0.5 * top_fw, "side": "left", "tier": 1, "lbl": f"H_precast = {_fmt_mm(h_beam)}"},
        ]
        return {
            "title": "PRECAST 3-ZONE PSC L-GIRDER / I-BEAM (+ INTERFACE LOOPS)",
            "plan": {
                "title": "PLAN VIEW (3-ZONE PRECAST L-GIRDERS: END-BLOCK · TAPER · MID)",
                "uAxis": 1, "vAxis": 0,
                "outlines": [_rect_poly(-hl, gx - 0.5 * top_fw, hl, gx + 0.5 * top_fw) for gx in gxs],
                "dashed": [
                    *[_rect_poly(-hl + eb_len + tap_len, gx - 0.5 * wB, hl - eb_len - tap_len, gx + 0.5 * wB) for gx in gxs],
                    *[_rect_poly(-hl, gx - 0.5 * bulbW, -hl + eb_len, gx + 0.5 * bulbW) for gx in gxs],
                    *[_rect_poly(hl - eb_len, gx - 0.5 * bulbW, hl, gx + 0.5 * bulbW) for gx in gxs],
                ],
                "dimsH": [
                    {"a": -hl, "b": hl, "v": hw, "side": "top", "tier": 1, "lbl": f"GIRDER L = {_fmt_mm(L)}"},
                    {"a": -hl, "b": -hl + eb_len, "v": -hw, "side": "bot", "tier": 1, "lbl": f"EB={_fmt_mm(eb_len)}"},
                    {"a": -hl + eb_len, "b": -hl + eb_len + tap_len, "v": -hw, "side": "bot", "tier": 1, "lbl": f"TAP={_fmt_mm(tap_len)}"},
                ],
                "dimsV": [{"a": gxs[0] - 0.5 * top_fw, "b": gxs[-1] + 0.5 * top_fw, "u": -hl, "side": "left", "tier": 1, "lbl": f"W_g = {_fmt_mm(gxs[-1] - gxs[0] + top_fw)}"}],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -hl + 0.5 * eb_len, "lbl": "B"},
            },
            "elevation": {
                "title": "LONGITUDINAL ELEVATION (3-ZONE END-BLOCK · TAPER · MID-SPAN)",
                "uAxis": 1, "vAxis": 2,
                "outlines": [_rect_poly(-hl, 0.0, hl, h_beam)],
                "dashed": [
                    [(-hl, h_beam + sT), (hl, h_beam + sT)],
                    [(-hl + eb_len, 0.0), (-hl + eb_len, h_beam)],
                    [(-hl + eb_len + tap_len, z_bot_h), (-hl + eb_len + tap_len, z_top_h)],
                    [(hl - eb_len, 0.0), (hl - eb_len, h_beam)],
                    [(hl - eb_len - tap_len, z_bot_h), (hl - eb_len - tap_len, z_top_h)],
                    [(-hl + eb_len, z_bot), (hl - eb_len, z_bot)],
                ],
                "dimsH": [
                    {"a": -hl, "b": hl, "v": h_beam + sT, "side": "top", "tier": 1, "lbl": f"GIRDER L = {_fmt_mm(L)}"},
                    {"a": -hl, "b": -hl + eb_len, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"EB={_fmt_mm(eb_len)}"},
                    {"a": -hl + eb_len, "b": -hl + eb_len + tap_len, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"TAP={_fmt_mm(tap_len)}"},
                ],
                "dimsV": [
                    {"a": 0.0, "b": h_beam, "u": -hl, "side": "left", "tier": 1, "lbl": f"H={_fmt_mm(h_beam)}"},
                ],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -hl + 0.5 * eb_len, "lbl": "B"},
                "zonedAxisLen": L, "zonedU0": -hl,
            },
            "secA": {
                "title": "SECTION A-A (MID-SPAN BULB-I SECTION)",
                "normalAxis": 1, "coordMm": 0.0, "bandMm": 220.0, "uAxis": 0, "vAxis": 2,
                "outlines": mid_out, "voids": [], "dimsH": dH_sec, "dimsV": dV_sec,
            },
            "secB": {
                "title": "SECTION B-B (SOLID END-BLOCK & BURSTING ZONE)",
                "normalAxis": 1, "coordMm": -hl + 0.5 * eb_len, "bandMm": 240.0, "uAxis": 0, "vAxis": 2,
                "outlines": end_out, "voids": [], "dimsH": dH_sec, "dimsV": dV_sec,
                "forceChangeReason": f"Solid End-Block width {_fmt_mm(bulbW)} mm (vs web {_fmt_mm(wB)} mm) + Anchorage Bursting Zone",
            },
        }

    if cid == "psc_box_1cell":
        W = float(p.get("deckW", 10500))
        D = float(p.get("boxD", 2100))
        botW = float(p.get("botW", 5200))
        webT = float(p.get("webT", 420))
        topT = float(p.get("topT", 260))
        botT = float(p.get("botT", 260))
        L = float(p.get("span", 35000))
        hw, hb, hl = 0.5 * W, 0.5 * botW, 0.5 * L
        h_top_box = hb + 0.16 * (hw - hb)
        htT, htB = 280.0, 200.0
        cbW, cbH = 450.0, 950.0
        topCbW, kneeCbW = round(0.38 * cbW), round(0.52 * cbW)
        outer = [
            (-hw, D + cbH), (-hw + topCbW, D + cbH), (-hw + kneeCbW, D + 330.0), (-hw + cbW, D + 75.0), (-hw + cbW, D),
            (hw - cbW, D), (hw - cbW, D + 75.0), (hw - kneeCbW, D + 330.0), (hw - topCbW, D + cbH), (hw, D + cbH),
            (hw, D - 0.72 * topT), (h_top_box, D - topT), (hb, 0.0), (-hb, 0.0), (-h_top_box, D - topT), (-hw, D - 0.72 * topT),
        ]
        void_p = [
            (-hb + webT + htB, botT), (hb - webT - htB, botT), (hb - webT, botT + htB),
            (h_top_box - webT, D - topT - htT), (h_top_box - webT - htT, D - topT),
            (-h_top_box + webT + htT, D - topT), (-h_top_box + webT, D - topT - htT), (-hb + webT, botT + htB),
        ]
        dH_sec = [
            {"a": -hw, "b": hw, "v": D + cbH, "side": "top", "tier": 1, "lbl": f"TOP W = {_fmt_mm(W)}"},
            {"a": -hb, "b": hb, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"BOT W = {_fmt_mm(botW)}"},
        ]
        dV_sec = [
            {"a": 0.0, "b": D, "u": -hw, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
            {"a": D - topT, "b": D, "u": hw, "side": "right", "tier": 1, "lbl": f"top={_fmt_mm(topT)}"},
        ]
        return {
            "title": "SINGLE-CELL HOLLOW PSC BOX GIRDER",
            "plan": {
                "title": "PLAN VIEW (BOX DECK & TWIN WEBS)",
                "uAxis": 1, "vAxis": 0,
                "outlines": [_rect_poly(-hl, -hw, hl, hw)],
                "dashed": [_rect_poly(-hl, -hb, hl, -hb + webT), _rect_poly(-hl, hb - webT, hl, hb)],
                "dimsH": [{"a": -hl, "b": hl, "v": hw, "side": "top", "tier": 1, "lbl": f"SPAN L = {_fmt_mm(L)}"}],
                "dimsV": [{"a": -hw, "b": hw, "u": -hl, "side": "left", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -0.43 * L, "lbl": "B"},
            },
            "elevation": {
                "title": "LONGITUDINAL ELEVATION (BOX GIRDER)",
                "uAxis": 1, "vAxis": 2,
                "outlines": [_rect_poly(-hl, 0.0, hl, D)],
                "dashed": [[(-hl, D - topT), (hl, D - topT)], [(-hl, botT), (hl, botT)]],
                "dimsH": [{"a": -hl, "b": hl, "v": D, "side": "top", "tier": 1, "lbl": f"SPAN L = {_fmt_mm(L)}"}],
                "dimsV": [{"a": 0.0, "b": D, "u": -hl, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"}],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -0.43 * L, "lbl": "B"},
                "zonedAxisLen": L, "zonedU0": -hl,
            },
            "secA": {
                "title": "SECTION A-A (MID-SPAN BOX SECTION)",
                "normalAxis": 1, "coordMm": 0.0, "bandMm": 260.0, "uAxis": 0, "vAxis": 2,
                "outlines": [outer], "voids": [void_p], "dimsH": dH_sec, "dimsV": dV_sec,
            },
            "secB": {
                "title": "SECTION B-B (SUPPORT / END ZONE)",
                "normalAxis": 1, "coordMm": -0.43 * L, "bandMm": 260.0, "uAxis": 0, "vAxis": 2,
                "outlines": [outer], "voids": [void_p], "dimsH": dH_sec, "dimsV": dV_sec,
            },
        }

    if cid == "solid_slab":
        W = float(p.get("slW", 8500))
        D = float(p.get("slD", 750))
        L = float(p.get("slL") or p.get("span") or 10000)
        cbW = float(p.get("cbW", 450))
        cbH = float(p.get("cbH", 950))
        topW = round(0.38 * cbW)
        kneeW = round(0.52 * cbW)
        hw, hl = 0.5 * W, 0.5 * L
        sec_poly = [
            (-hw, 0.0), (hw, 0.0), (hw, D + cbH), (hw - topW, D + cbH), (hw - kneeW, D + 330.0), (hw - cbW, D + 75.0), (hw - cbW, D),
            (-hw + cbW, D), (-hw + cbW, D + 75.0), (-hw + kneeW, D + 330.0), (-hw + topW, D + cbH), (-hw, D + cbH),
        ]
        dH_sec = [
            {"a": -hw, "b": hw, "v": D + cbH, "side": "top", "tier": 1, "lbl": f"OVERALL W = {_fmt_mm(W)}"},
            {"a": -hw + cbW, "b": hw - cbW, "v": D + cbH, "side": "top", "tier": 2, "lbl": f"CW = {_fmt_mm(W - 2 * cbW)}"},
            {"a": -hw, "b": -hw + cbW, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"CB={_fmt_mm(cbW)}"},
        ]
        dV_sec = [
            {"a": 0.0, "b": D, "u": -hw, "side": "left", "tier": 1, "lbl": f"SLAB={_fmt_mm(D)}"},
            {"a": D, "b": D + cbH, "u": hw, "side": "right", "tier": 1, "lbl": f"CB H={_fmt_mm(cbH)}"},
        ]
        return {
            "title": "RCC SOLID SLAB DECK + M40 NEW JERSEY CRASH BARRIER (IRC:5)",
            "plan": {
                "title": "PLAN VIEW (SLAB DECK & CRASH BARRIERS)",
                "uAxis": 1, "vAxis": 0,
                "outlines": [_rect_poly(-hl, -hw, hl, hw)],
                "dashed": [_rect_poly(-hl, -hw, hl, -hw + cbW), _rect_poly(-hl, hw - cbW, hl, hw)],
                "dimsH": [{"a": -hl, "b": hl, "v": hw, "side": "top", "tier": 1, "lbl": f"SPAN L = {_fmt_mm(L)}"}],
                "dimsV": [{"a": -hw, "b": hw, "u": -hl, "side": "left", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -0.42 * L, "lbl": "B"},
            },
            "elevation": {
                "title": "LONGITUDINAL ELEVATION (SLAB & CRASH BARRIER)",
                "uAxis": 1, "vAxis": 2,
                "outlines": [_rect_poly(-hl, 0.0, hl, D + cbH)],
                "dashed": [[(-hl, D), (hl, D)], [(-hl, D + 330.0), (hl, D + 330.0)]],
                "dimsH": [{"a": -hl, "b": hl, "v": D + cbH, "side": "top", "tier": 1, "lbl": f"SPAN L = {_fmt_mm(L)}"}],
                "dimsV": [
                    {"a": 0.0, "b": D, "u": -hl, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
                    {"a": D, "b": D + cbH, "u": hl, "side": "right", "tier": 1, "lbl": f"CB={_fmt_mm(cbH)}"},
                ],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -0.42 * L, "lbl": "B"},
            },
            "secA": {
                "title": "SECTION A-A (AT MID-SPAN)",
                "normalAxis": 1, "coordMm": 0.0, "bandMm": 220.0, "uAxis": 0, "vAxis": 2,
                "outlines": [sec_poly], "voids": [], "dimsH": dH_sec, "dimsV": dV_sec,
            },
            "secB": {
                "title": "SECTION B-B (AT SUPPORT / CRANKED END ZONE)",
                "normalAxis": 1, "coordMm": -0.42 * L, "bandMm": 220.0, "uAxis": 0, "vAxis": 2,
                "outlines": [sec_poly], "voids": [], "dimsH": dH_sec, "dimsV": dV_sec,
            },
        }

    if cid == "box_2cell":
        cW = float(p.get("cellW", 4000))
        cH = float(p.get("cellH", 3000))
        wT = float(p.get("wallT", 450))
        bL = float(p.get("barrel") or p.get("barrelL") or 12000)
        nC = int(_clamp(round(float(p.get("nCells", 2))), 1, 4))
        totW = nC * cW + (nC + 1) * wT
        totH = cH + 2.0 * wT
        hw, hl, hh = 0.5 * totW, 0.5 * bL, min(300.0, 0.12 * cW)
        voids = []
        wall_dashes = []
        for c in range(nC):
            vx0 = -hw + wT + c * (cW + wT)
            vx1 = vx0 + cW
            voids.append([
                (vx0 + hh, wT), (vx1 - hh, wT), (vx1, wT + hh), (vx1, wT + cH - hh),
                (vx1 - hh, wT + cH), (vx0 + hh, wT + cH), (vx0, wT + cH - hh), (vx0, wT + hh),
            ])
        for w_idx in range(nC + 1):
            wx0 = -hw + w_idx * (cW + wT)
            wall_dashes.append(_rect_poly(wx0, -hl, wx0 + wT, hl))
        dH_sec = [
            {"a": -hw, "b": hw, "v": totH, "side": "top", "tier": 1, "lbl": f"TOT W = {_fmt_mm(totW)}"},
            {"a": -hw + wT, "b": -hw + wT + cW, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"CELL={_fmt_mm(cW)}"},
        ]
        dV_sec = [
            {"a": 0.0, "b": totH, "u": -hw, "side": "left", "tier": 1, "lbl": f"H={_fmt_mm(totH)}"},
            {"a": wT, "b": wT + cH, "u": hw, "side": "right", "tier": 1, "lbl": f"CLR={_fmt_mm(cH)}"},
        ]
        return {
            "title": f"{nC}-CELL RCC BOX CULVERT (WITH 45° HAUNCHES)",
            "plan": {
                "title": "PLAN VIEW (BOX ROOF & WALLS)",
                "uAxis": 0, "vAxis": 1,
                "outlines": [_rect_poly(-hw, -hl, hw, hl)],
                "dashed": wall_dashes,
                "dimsH": [{"a": -hw, "b": hw, "v": hl, "side": "top", "tier": 1, "lbl": f"TOT W = {_fmt_mm(totW)}"}],
                "dimsV": [{"a": -hl, "b": hl, "u": -hw, "side": "left", "tier": 1, "lbl": f"BARREL L = {_fmt_mm(bL)}"}],
                "cutA": {"v": 0.0, "horiz": True, "lbl": "A"},
                "cutB": {"v": -0.42 * bL, "horiz": True, "lbl": "B"},
            },
            "elevation": {
                "title": "LONGITUDINAL SECTION ALONG BARREL",
                "uAxis": 1, "vAxis": 2,
                "outlines": [_rect_poly(-hl, 0.0, hl, totH)],
                "dashed": [[(-hl, wT), (hl, wT)], [(-hl, totH - wT), (hl, totH - wT)]],
                "dimsH": [{"a": -hl, "b": hl, "v": totH, "side": "top", "tier": 1, "lbl": f"BARREL L = {_fmt_mm(bL)}"}],
                "dimsV": [{"a": 0.0, "b": totH, "u": -hl, "side": "left", "tier": 1, "lbl": f"H={_fmt_mm(totH)}"}],
                "cutA": {"u": 0.0, "lbl": "A"},
                "cutB": {"u": -0.42 * bL, "lbl": "B"},
            },
            "secA": {
                "title": "SECTION A-A (MID-BARREL CROSS-SECTION)",
                "normalAxis": 1, "coordMm": 0.0, "bandMm": 240.0, "uAxis": 0, "vAxis": 2,
                "outlines": [_rect_poly(-hw, 0.0, hw, totH)], "voids": voids, "dimsH": dH_sec, "dimsV": dV_sec,
            },
            "secB": {
                "title": "SECTION B-B (EDGE / SUPPORT SHEAR ZONE)",
                "normalAxis": 1, "coordMm": -0.42 * bL, "bandMm": 240.0, "uAxis": 0, "vAxis": 2,
                "outlines": [_rect_poly(-hw, 0.0, hw, totH)], "voids": voids, "dimsH": dH_sec, "dimsV": dV_sec,
            },
        }

    if cid == "cross_girder":
        L = float(p.get("cgL", 6200))
        D = float(p.get("cgD", 1350))
        W = float(p.get("cgW", 350))
        hl, hw = 0.5 * L, 0.5 * W
        slabT = min(240.0, max(200.0, round(0.17 * D)))
        ovh = 600.0
        hl_tot = hl + ovh
        cbW, cbH = 450.0, 950.0
        topCbW, kneeCbW = round(0.38 * cbW), round(0.52 * cbW)
        ext_span_y, ext_out_y, ej_w, ej_h, jack_h = 550.0, 320.0, 120.0, 100.0, 100.0
        nG = 4 if L >= 7000.0 else 3
        spG = (L - 700.0) / max(1, nG - 1)
        gxs = [-0.5 * (nG - 1) * spG + i * spG for i in range(nG)]
        deck_cb_elev = [
            (-hl_tot, D - slabT), (-hl, D - slabT), (-hl, 0.0), (hl, 0.0), (hl, D - slabT), (hl_tot, D - slabT),
            (hl_tot, D + cbH), (hl_tot - topCbW, D + cbH), (hl_tot - kneeCbW, D + 330.0), (hl_tot - cbW, D + 75.0), (hl_tot - cbW, D),
            (-hl_tot + cbW, D), (-hl_tot + cbW, D + 75.0), (-hl_tot + kneeCbW, D + 330.0), (-hl_tot + topCbW, D + cbH), (-hl_tot, D + cbH),
        ]
        jack_pads = []
        for gi in range(nG - 1):
            jack_pads.append(_rect_poly(gxs[gi] + 280.0, -jack_h, gxs[gi] + 760.0, 0.0))
            jack_pads.append(_rect_poly(gxs[gi + 1] - 760.0, -jack_h, gxs[gi + 1] - 280.0, 0.0))
        girder_dash_elev = [_rect_poly(gx - 210.0, -250.0, gx + 210.0, D - slabT) for gx in gxs]
        girder_dash_plan = [_rect_poly(gx - 210.0, -hw - ext_out_y, gx + 210.0, hw + ext_span_y) for gx in gxs]
        sec_poly_a = [
            (-hw, 0.0), (hw, 0.0), (hw, D - slabT - 80.0), (hw + ext_span_y, D - slabT), (hw + ext_span_y, D),
            (-hw - ext_out_y + ej_w, D), (-hw - ext_out_y + ej_w, D - ej_h), (-hw - ext_out_y, D - ej_h),
            (-hw - ext_out_y, D - slabT), (-hw, D - slabT),
        ]
        sec_poly_b = [
            (-hw, -jack_h), (hw, -jack_h), (hw, D - slabT - 80.0), (hw + ext_span_y, D - slabT), (hw + ext_span_y, D),
            (-hw - ext_out_y + ej_w, D), (-hw - ext_out_y + ej_w, D - ej_h), (-hw - ext_out_y, D - ej_h),
            (-hw - ext_out_y, D - slabT), (-hw, D - slabT),
        ]
        dHS = [
            {"a": -hw, "b": hw, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"bw={_fmt_mm(W)}"},
            {"a": -hw - ext_out_y, "b": hw + ext_span_y, "v": D, "side": "top", "tier": 1, "lbl": f"FLG={_fmt_mm(W + ext_span_y + ext_out_y)}"},
        ]
        dVS = [
            {"a": 0.0, "b": D, "u": -hw - ext_out_y, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
            {"a": D - slabT, "b": D, "u": hw + ext_span_y, "side": "right", "tier": 1, "lbl": f"ts={_fmt_mm(slabT)}"},
        ]
        jack_x_cut = round(gxs[0] + 520.0)
        return {
            "title": "RCC END DIAPHRAGM / CROSS-GIRDER (005 DXF — 100T JACK PADS & EXP. RECESS)",
            "plan": {
                "title": "PLAN VIEW (END DIAPHRAGM, DECK & MAIN GIRDERS)",
                "uAxis": 0, "vAxis": 1,
                "outlines": [_rect_poly(-hl_tot, -hw - ext_out_y, hl_tot, hw + ext_span_y)],
                "dashed": [_rect_poly(-hl, -hw, hl, hw)] + girder_dash_plan,
                "dimsH": [
                    {"a": -hl_tot, "b": hl_tot, "v": hw + ext_span_y, "side": "top", "tier": 1, "lbl": f"DECK W = {_fmt_mm(2 * hl_tot)}"},
                    {"a": -hl, "b": hl, "v": -hw - ext_out_y, "side": "bot", "tier": 1, "lbl": f"DIAPH L = {_fmt_mm(L)}"},
                ],
                "dimsV": [{"a": -hw, "b": hw, "u": -hl_tot, "side": "left", "tier": 1, "lbl": f"bw={_fmt_mm(W)}"}],
                "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": float(jack_x_cut), "lbl": "B"},
            },
            "elevation": {
                "title": "ELEVATION VIEW (END DIAPHRAGM, 100T JACK PADS & GIRDER CLEARANCE)",
                "uAxis": 0, "vAxis": 2,
                "outlines": [deck_cb_elev] + jack_pads,
                "dashed": [[(-hl_tot, D - slabT), (hl_tot, D - slabT)]] + girder_dash_elev,
                "dimsH": [
                    {"a": -hl_tot, "b": hl_tot, "v": D + cbH, "side": "top", "tier": 1, "lbl": f"DECK W = {_fmt_mm(2 * hl_tot)}"},
                    {"a": -hl, "b": hl, "v": -250.0, "side": "bot", "tier": 1, "lbl": f"DIAPH L = {_fmt_mm(L)}"},
                ],
                "dimsV": [
                    {"a": 0.0, "b": D, "u": -hl_tot, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
                    {"a": -250.0, "b": 0.0, "u": hl_tot, "side": "right", "tier": 1, "lbl": "CLR=250"},
                ],
                "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": float(jack_x_cut), "lbl": "B"},
                "zonedAxisLen": L, "zonedU0": -hl,
            },
            "secA": {
                "title": "SECTION A-A (MID-BAY — DIAPHRAGM, DECK & EXP. JOINT RECESS)",
                "normalAxis": 0, "coordMm": 0.0, "bandMm": 180.0, "uAxis": 1, "vAxis": 2,
                "outlines": [sec_poly_a], "voids": [], "dimsH": dHS, "dimsV": dVS,
            },
            "secB": {
                "title": "SECTION B-B (AT 100T HYDRAULIC JACKING SEAT)",
                "normalAxis": 0, "coordMm": float(jack_x_cut), "bandMm": 180.0, "uAxis": 1, "vAxis": 2,
                "outlines": [sec_poly_b], "voids": [], "dimsH": dHS,
                "dimsV": dVS + [{"a": -jack_h, "b": 0.0, "u": hw + ext_span_y, "side": "right", "tier": 1, "lbl": f"JACK={int(jack_h)}"}],
                "forceChangeReason": "100T Bearing-Replacement Hydraulic Jacking Seat (+100 mm step) inboard of Main Girder",
            },
        }

    if cid == "pier_cap":
        L = float(p.get("capL", 8500))
        W = float(p.get("capW", 2100))
        D = float(p.get("capD", 1600))
        stepH = max(0.0, float(p.get("capStepH", 0) or 0))
        isStep = stepH > 10.0
        isLeftStep = str(p.get("stepSide") or "right").strip().lower() == "left"
        D_high = D + (stepH if isStep else 0.0)
        D_left = D_high if isLeftStep else D
        D_right = D if isLeftStep else D_high
        pedHL = max(120.0, float(p.get("pedHL", 250) or 250))
        pedHR = max(120.0, float(p.get("pedHR", 250) or 250))
        twinOff = max(0.0, float(p.get("pierTwinOff", 0) or 0))
        useTwin = isStep or twinOff > 50.0
        cap_prof = _resolve_pier_cap_profile(p)
        hl, hw = 0.5 * L, 0.5 * W
        dTip = D if cap_prof == "flat" else max(750.0, round(0.52 * D))
        rHalf = 0.22 * L
        xTipSec = -0.38 * L
        fracT = _clamp((abs(xTipSec) - rHalf) / max(1.0, hl - rHalf), 0.0, 1.0)
        if cap_prof == "flat":
            zSofTip = 0.0
        elif cap_prof == "curved":
            zSofTip = round(math.sqrt(max(0.0, 1.0 - (1.0 - fracT) ** 2)) * (D - dTip))
        else:
            zSofTip = round(fracT * (D - dTip))
        dAtTip = D - zSofTip
        prof_lbl = {"flat": "FLAT RECTANGULAR", "curved": "CURVED ARCH", "chamfered": "TAPERED CHAMFERED"}.get(cap_prof, "TAPERED HAMMERHEAD")
        nPed = 4 if L >= 7500.0 else 3
        pedW = 650.0
        spPed = (L - 1500.0) / max(1, nPed - 1)
        pedXs = [-0.5 * (nPed - 1) * spPed + i * spPed for i in range(nPed)]
        if not useTwin:
            pedH = pedHL
            pedL = min(650.0, round(W * 0.34))
            elev_poly = _pier_cap_elev_poly(hl, rHalf, D, D, dTip, cap_prof)
            ped_elev = [_rect_poly(px - 0.5 * pedW, D, px + 0.5 * pedW, D + pedH) for px in pedXs]
            ped_plan = [_rect_poly(px - 0.5 * pedW, -0.5 * pedL, px + 0.5 * pedW, 0.5 * pedL) for px in pedXs]
            sec_b_spec_single: dict[str, Any] = {
                "title": "SECTION B-B (AT CANTILEVER ZONE)" if cap_prof == "flat" else "SECTION B-B (AT CANTILEVER TAPER)",
                "normalAxis": 0, "coordMm": xTipSec, "bandMm": 220.0, "uAxis": 1, "vAxis": 2,
                "outlines": [_rect_poly(-hw, zSofTip, hw, D)], "voids": [],
                "dimsH": [{"a": -hw, "b": hw, "v": D, "side": "top", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}],
                "dimsV": [{"a": zSofTip, "b": D, "u": -hw, "side": "left", "tier": 1, "lbl": f"d = {_fmt_mm(dAtTip)}"}],
            }
            if cap_prof != "flat":
                sec_b_spec_single["forceChangeReason"] = f"{prof_lbl.title()} cantilever depth reduces from {_fmt_mm(D)} mm (root) to {_fmt_mm(dAtTip)} mm"
            return {
                "title": f"{prof_lbl} PIER CAP + BEARING PEDESTALS",
                "plan": {
                    "title": "PLAN VIEW (PIER CAP TOP & BEARING PEDESTALS)",
                    "uAxis": 0, "vAxis": 1,
                    "outlines": [_rect_poly(-hl, -hw, hl, hw)],
                    "dashed": [_rect_poly(-rHalf, -0.4 * W, rHalf, 0.4 * W)] + ped_plan,
                    "dimsH": [
                        {"a": -hl, "b": hl, "v": hw, "side": "top", "tier": 1, "lbl": f"CAP L = {_fmt_mm(L)}"},
                        {"a": -rHalf, "b": rHalf, "v": -hw, "side": "bot", "tier": 1, "lbl": f"ROOT={_fmt_mm(2 * rHalf)}"},
                    ],
                    "dimsV": [{"a": -hw, "b": hw, "u": -hl, "side": "left", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}],
                    "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": xTipSec, "lbl": "B"},
                },
                "elevation": {
                    "title": f"ELEVATION VIEW ({prof_lbl} PIER CAP & PEDESTALS)",
                    "uAxis": 0, "vAxis": 2,
                    "outlines": [elev_poly] + ped_elev, "dashed": [],
                    "dimsH": [{"a": -hl, "b": hl, "v": D + pedH, "side": "top", "tier": 1, "lbl": f"CAP L = {_fmt_mm(L)}"}],
                    "dimsV": (
                        [
                            {"a": 0.0, "b": D, "u": -hl, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
                            {"a": D, "b": D + pedH, "u": hl, "side": "right", "tier": 1, "lbl": f"PED={int(pedH)}"},
                        ]
                        if cap_prof == "flat" else
                        [
                            {"a": 0.0, "b": D, "u": -hl, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
                            {"a": D - dTip, "b": D, "u": hl, "side": "right", "tier": 1, "lbl": f"TIP={_fmt_mm(dTip)}"},
                            {"a": D, "b": D + pedH, "u": hl, "side": "right", "tier": 1, "lbl": f"PED={int(pedH)}"},
                        ]
                    ),
                    "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": xTipSec, "lbl": "B"},
                    "zonedAxisLen": L, "zonedU0": -hl,
                },
                "secA": {
                    "title": "SECTION A-A (AT PIER SUPPORT ROOT)",
                    "normalAxis": 0, "coordMm": 0.0, "bandMm": 220.0, "uAxis": 1, "vAxis": 2,
                    "outlines": [_rect_poly(-hw, 0.0, hw, D), _rect_poly(-0.5 * pedL, D, 0.5 * pedL, D + pedH)], "voids": [],
                    "dimsH": [{"a": -hw, "b": hw, "v": D + pedH, "side": "top", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}],
                    "dimsV": [{"a": 0.0, "b": D, "u": -hw, "side": "left", "tier": 1, "lbl": f"D = {_fmt_mm(D)}"}],
                },
                "secB": sec_b_spec_single,
            }
        pedL = min(600.0, max(280.0, round(0.44 * W - 120.0)))
        effTwin = twinOff if twinOff > 50.0 else min(0.28 * W, max(350.0, 0.25 * W))
        effTwin = min(effTwin, max(0.5 * pedL + 40.0, 0.5 * W - 0.5 * pedL - 60.0))
        maxTopZ = max(D_left + pedHL, D_right + pedHR)
        elev_poly = _pier_cap_elev_poly(hl, rHalf, D_high, D, dTip, cap_prof)
        ped_elev_l = [_rect_poly(px - 0.5 * pedW, D_left, px + 0.5 * pedW, D_left + pedHL) for px in pedXs]
        ped_elev_r = [_rect_poly(px - 0.5 * pedW, D_right, px + 0.5 * pedW, D_right + pedHR) for px in pedXs]
        ped_plan_l = [_rect_poly(px - 0.5 * pedW, -effTwin - 0.5 * pedL, px + 0.5 * pedW, -effTwin + 0.5 * pedL) for px in pedXs]
        ped_plan_r = [_rect_poly(px - 0.5 * pedW, effTwin - 0.5 * pedL, px + 0.5 * pedW, effTwin + 0.5 * pedL) for px in pedXs]
        secA_cap = [(-hw, 0.0), (hw, 0.0), (hw, D_right), (0.0, D_right), (0.0, D_left), (-hw, D_left)] if isStep else _rect_poly(-hw, 0.0, hw, D)
        secB_cap = [(-hw, zSofTip), (hw, zSofTip), (hw, D_right), (0.0, D_right), (0.0, D_left), (-hw, D_left)] if isStep else _rect_poly(-hw, zSofTip, hw, D)
        return {
            "title": "STEPPED-SEAT TRANSITION PIER CAP + TWIN BEARING PEDESTALS" if isStep else "TWIN-SEAT HAMMERHEAD PIER CAP + BEARING PEDESTALS",
            "plan": {
                "title": "PLAN VIEW (STEPPED BENCH LINE & TWIN PEDESTAL ROWS)" if isStep else "PLAN VIEW (PIER CAP TOP & TWIN PEDESTAL ROWS)",
                "uAxis": 0, "vAxis": 1,
                "outlines": [_rect_poly(-hl, -hw, hl, hw)],
                "dashed": [_rect_poly(-rHalf, -0.4 * W, rHalf, 0.4 * W)] + ([[(-hl, 0.0), (hl, 0.0)]] if isStep else []) + ped_plan_l + ped_plan_r,
                "dimsH": [
                    {"a": -hl, "b": hl, "v": hw, "side": "top", "tier": 1, "lbl": f"CAP L = {_fmt_mm(L)}"},
                    {"a": -rHalf, "b": rHalf, "v": -hw, "side": "bot", "tier": 1, "lbl": f"ROOT={_fmt_mm(2 * rHalf)}"},
                ],
                "dimsV": [
                    {"a": -hw, "b": hw, "u": -hl, "side": "left", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"},
                    {"a": -effTwin, "b": effTwin, "u": hl, "side": "right", "tier": 1, "lbl": f"BRG C/C={_fmt_mm(2 * effTwin)}"},
                ],
                "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": xTipSec, "lbl": "B"},
            },
            "elevation": {
                "title": "ELEVATION VIEW (STEPPED TRANSITION CAP & DUAL PEDESTALS)" if isStep else "ELEVATION VIEW (HAMMERHEAD & TWIN PEDESTALS)",
                "uAxis": 0, "vAxis": 2,
                "outlines": [elev_poly] + ped_elev_l + ped_elev_r,
                "dashed": [[(-hl, D), (hl, D)]] if isStep else [],
                "dimsH": [{"a": -hl, "b": hl, "v": maxTopZ, "side": "top", "tier": 1, "lbl": f"CAP L = {_fmt_mm(L)}"}],
                "dimsV": (
                    [
                        {"a": 0.0, "b": D_high, "u": -hl, "side": "left", "tier": 1, "lbl": f"D_HI={_fmt_mm(D_high)}"},
                        {"a": 0.0, "b": D, "u": -hl, "side": "left", "tier": 2, "lbl": f"D_LO={_fmt_mm(D)}"},
                        {"a": D, "b": D_high, "u": hl, "side": "right", "tier": 1, "lbl": f"STEP={_fmt_mm(stepH)}"},
                        {"a": D - dTip, "b": D, "u": hl, "side": "right", "tier": 2, "lbl": f"TIP={_fmt_mm(dTip)}"},
                    ]
                    if isStep else
                    [
                        {"a": 0.0, "b": D, "u": -hl, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(D)}"},
                        {"a": D - dTip, "b": D, "u": hl, "side": "right", "tier": 1, "lbl": f"TIP={_fmt_mm(dTip)}"},
                        {"a": D, "b": D + max(pedHL, pedHR), "u": hl, "side": "right", "tier": 1, "lbl": f"PED={int(max(pedHL, pedHR))}"},
                    ]
                ),
                "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": xTipSec, "lbl": "B"},
                "zonedAxisLen": L, "zonedU0": -hl,
            },
            "secA": {
                "title": "SECTION A-A (STEPPED BENCH ROOT & TWIN PEDESTALS)" if isStep else "SECTION A-A (PIER SUPPORT ROOT & TWIN PEDESTALS)",
                "normalAxis": 0, "coordMm": 0.0, "bandMm": 220.0, "uAxis": 1, "vAxis": 2,
                "outlines": [
                    secA_cap,
                    _rect_poly(-effTwin - 0.5 * pedL, D_left, -effTwin + 0.5 * pedL, D_left + pedHL),
                    _rect_poly(effTwin - 0.5 * pedL, D_right, effTwin + 0.5 * pedL, D_right + pedHR),
                ],
                "voids": [],
                "dimsH": [
                    {"a": -hw, "b": hw, "v": maxTopZ, "side": "top", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"},
                    {"a": -effTwin, "b": effTwin, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"BRG C/C={_fmt_mm(2 * effTwin)}"},
                ],
                "dimsV": (
                    [
                        {"a": 0.0, "b": D_left, "u": -hw, "side": "left", "tier": 1, "lbl": f"D_L={_fmt_mm(D_left)}"},
                        {"a": 0.0, "b": D_right, "u": hw, "side": "right", "tier": 1, "lbl": f"D_R={_fmt_mm(D_right)}"},
                        {"a": D, "b": D_high, "u": hw, "side": "right", "tier": 2, "lbl": f"STEP={_fmt_mm(stepH)}"},
                    ]
                    if isStep else
                    [{"a": 0.0, "b": D, "u": -hw, "side": "left", "tier": 1, "lbl": f"D = {_fmt_mm(D)}"}]
                ),
            },
            "secB": {
                "title": "SECTION B-B (STEPPED CANTILEVER TAPER)" if isStep else "SECTION B-B (AT CANTILEVER TAPER)",
                "normalAxis": 0, "coordMm": xTipSec, "bandMm": 220.0, "uAxis": 1, "vAxis": 2,
                "outlines": [secB_cap], "voids": [],
                "dimsH": [{"a": -hw, "b": hw, "v": D_high, "side": "top", "tier": 1, "lbl": f"W = {_fmt_mm(W)}"}],
                "dimsV": (
                    [
                        {"a": zSofTip, "b": D_left, "u": -hw, "side": "left", "tier": 1, "lbl": f"d_L={_fmt_mm(D_left - zSofTip)}"},
                        {"a": zSofTip, "b": D_right, "u": hw, "side": "right", "tier": 1, "lbl": f"d_R={_fmt_mm(D_right - zSofTip)}"},
                    ]
                    if isStep else
                    [{"a": zSofTip, "b": D, "u": -hw, "side": "left", "tier": 1, "lbl": f"d = {_fmt_mm(dAtTip)}"}]
                ),
                "forceChangeReason": (
                    f"Stepped transition cap: low bench {_fmt_mm(D)} mm / raised bench {_fmt_mm(D_high)} mm (step {_fmt_mm(stepH)} mm)"
                    if isStep else
                    f"Tapered cantilever depth reduces from {_fmt_mm(D)} mm (root) to {_fmt_mm(dAtTip)} mm"
                ),
            },
        }

    if cid == "pier_rect":
        bx = float(p.get("bx", 1400))
        by = float(p.get("by", 1000))
        hz = float(p.get("hz", 6000))
        hx, hy = 0.5 * bx, 0.5 * by
        cw_style = _resolve_pier_wall_cutwater(p)
        pier_poly = _pier_rect_concrete_poly(bx, by, cw_style)
        cw_tag = {"semicircular": " (SEMICIRCULAR CUTWATER)", "pointed": " (60° POINTED CUTWATER)"}.get(cw_style, "")
        elev_dashed = [[(-hx, 0.22 * hz), (hx, 0.22 * hz)], [(-hx, 0.78 * hz), (hx, 0.78 * hz)]]
        if cw_style != "none" and bx >= by:
            r_c = 0.5 * by
            u_sh = max(0.0, hx - r_c) if cw_style == "semicircular" else max(0.0, hx - min(0.45 * bx, r_c * 1.7320508075688772))
            if u_sh > 20.0:
                elev_dashed.extend([[(-u_sh, 0.0), (-u_sh, hz)], [(u_sh, 0.0), (u_sh, hz)]])
        dHS = [{"a": -hx, "b": hx, "v": hy, "side": "top", "tier": 1, "lbl": f"bx = {_fmt_mm(bx)}"}]
        dVS = [{"a": -hy, "b": hy, "u": -hx, "side": "left", "tier": 1, "lbl": f"by = {_fmt_mm(by)}"}]
        return {
            "title": f"RECTANGULAR / WALL PIER SHAFT{cw_tag}",
            "plan": {
                "title": f"PLAN VIEW (PIER FOOTPRINT{cw_tag})",
                "uAxis": 0, "vAxis": 1,
                "outlines": [pier_poly], "dashed": [], "dimsH": dHS, "dimsV": dVS,
            },
            "elevation": {
                "title": "FRONT ELEVATION (HEIGHT & HINGE ZONES)",
                "uAxis": 0, "vAxis": 2,
                "outlines": [_rect_poly(-hx, 0.0, hx, hz)],
                "dashed": elev_dashed,
                "dimsH": [{"a": -hx, "b": hx, "v": hz, "side": "top", "tier": 1, "lbl": f"bx = {_fmt_mm(bx)}"}],
                "dimsV": [
                    {"a": 0.0, "b": hz, "u": -hx, "side": "left", "tier": 1, "lbl": f"H = {_fmt_mm(hz)}"},
                    {"a": 0.0, "b": 0.22 * hz, "u": hx, "side": "right", "tier": 1, "lbl": f"HINGE={_fmt_mm(0.22 * hz)}"},
                ],
                "cutA": {"v": 0.50 * hz, "horiz": True, "lbl": "A"},
                "cutB": {"v": 0.10 * hz, "horiz": True, "lbl": "B"},
            },
            "secA": {
                "title": f"SECTION A-A (MID-HEIGHT CROSS-SECTION{cw_tag})",
                "normalAxis": 2, "coordMm": 0.50 * hz, "bandMm": 220.0, "uAxis": 0, "vAxis": 1,
                "outlines": [pier_poly], "voids": [], "dimsH": dHS, "dimsV": dVS,
            },
            "secB": {
                "title": f"SECTION B-B (BASE PLASTIC-HINGE ZONE{cw_tag})",
                "normalAxis": 2, "coordMm": 0.10 * hz, "bandMm": 220.0, "uAxis": 0, "vAxis": 1,
                "outlines": [pier_poly], "voids": [], "dimsH": dHS, "dimsV": dVS,
            },
        }

    if cid == "pier_circ":
        dia = float(p.get("dia", 1400))
        hz = float(p.get("hz", 6500))
        r = 0.5 * dia
        circ = _circle_poly(0.0, 0.0, r)
        dHS = [{"a": -r, "b": r, "v": r, "side": "top", "tier": 1, "lbl": f"DIA {_fmt_mm(dia)}"}]
        dVS = [{"a": -r, "b": r, "u": -r, "side": "left", "tier": 1, "lbl": f"DIA {_fmt_mm(dia)}"}]
        return {
            "title": "CIRCULAR RCC PIER COLUMN",
            "plan": {
                "title": "PLAN VIEW (CIRCULAR COLUMN)",
                "uAxis": 0, "vAxis": 1, "outlines": [circ], "dashed": [], "dimsH": dHS, "dimsV": dVS,
            },
            "elevation": {
                "title": "ELEVATION VIEW (COLUMN & SPIRAL CONFINEMENT)",
                "uAxis": 0, "vAxis": 2,
                "outlines": [_rect_poly(-r, 0.0, r, hz)],
                "dashed": [[(-r, 0.22 * hz), (r, 0.22 * hz)], [(-r, 0.78 * hz), (r, 0.78 * hz)]],
                "dimsH": [{"a": -r, "b": r, "v": hz, "side": "top", "tier": 1, "lbl": f"DIA {_fmt_mm(dia)}"}],
                "dimsV": [
                    {"a": 0.0, "b": hz, "u": -r, "side": "left", "tier": 1, "lbl": f"H = {_fmt_mm(hz)}"},
                    {"a": 0.0, "b": 0.22 * hz, "u": r, "side": "right", "tier": 1, "lbl": f"HINGE={_fmt_mm(0.22 * hz)}"},
                ],
                "cutA": {"v": 0.50 * hz, "horiz": True, "lbl": "A"},
                "cutB": {"v": 0.10 * hz, "horiz": True, "lbl": "B"},
            },
            "secA": {
                "title": "SECTION A-A (MID-HEIGHT COLUMN SECTION)",
                "normalAxis": 2, "coordMm": 0.50 * hz, "bandMm": 220.0, "uAxis": 0, "vAxis": 1,
                "outlines": [circ], "voids": [], "dimsH": dHS, "dimsV": dVS,
            },
            "secB": {
                "title": "SECTION B-B (BASE PLASTIC-HINGE SECTION)",
                "normalAxis": 2, "coordMm": 0.10 * hz, "bandMm": 220.0, "uAxis": 0, "vAxis": 1,
                "outlines": [circ], "voids": [], "dimsH": dHS, "dimsV": dVS,
            },
        }

    if cid == "pile_cap":
        pcX = float(p.get("pcX", 5100))
        pcY = float(p.get("pcY", 5100))
        pcD = float(p.get("pcD", 1800))
        pDia = float(p.get("pileDia", 1200))
        real_pile_len = float(p.get("pileLen", 3200))
        vis_pile_len = min(real_pile_len, 3200.0)
        is_pile_trunc = real_pile_len > vis_pile_len + 1.0
        hx, hy, pr = 0.5 * pcX, 0.5 * pcY, 0.5 * pDia
        pile_geo = resolve_pile_code_geometry(
            pDia,
            soil=str(p.get("soil") or "medium"),
            overhang_mm=p.get("pile_edge_overhang_mm") or p.get("pileEdgeOverhangMm"),
            spacing_factor=p.get("pile_spacing_factor") or p.get("pileSpacingFactor"),
        )
        edge_p = float(pile_geo["edge_mm"])  # Exact 0.5*D + 150mm (750mm for D1200; ZERO 0.625*D floor!)
        half_pitch_code = 0.5 * float(pile_geo["s_code_mm"])
        poX = max(0.0, min(half_pitch_code, hx - edge_p))
        poY = max(0.0, min(half_pitch_code, hy - edge_p))
        if poX < 0.65 * pDia:
            poX = 0.0
        if poY < 0.65 * pDia:
            poY = 0.0
        xs_def = [0.0] if poX <= 1e-6 else [-poX, poX]
        ys_def = [0.0] if poY <= 1e-6 else [-poY, poY]
        raw_c = p.get("pileCentersMm")
        centers = [(float(c[0]), float(c[1])) for c in raw_c] if isinstance(raw_c, list) and raw_c else [
            (cx, cy) for cy in ys_def for cx in xs_def
        ]
        uniqX = sorted({round(c[0], 1) for c in centers})
        uniqY = sorted({round(c[1], 1) for c in centers})
        z_embed = min(75.0, 0.25 * pcD)
        elev_out = [_rect_poly(-hx, 0.0, hx, pcD)] + [_rect_poly(cx - pr, -vis_pile_len, cx + pr, 0.0) for cx in uniqX]
        elev_dash = [_rect_poly(cx - pr, 0.0, cx + pr, z_embed) for cx in uniqX]
        break_lines_h = [{"u0": cx - pr, "u1": cx + pr, "v": -vis_pile_len} for cx in uniqX] if is_pile_trunc else []
        pile_cut_y = centers[0][1] if centers else 0.0
        pile_cut_x = centers[0][0] if centers else 0.0
        sec_b_z = -0.45 * vis_pile_len
        dimsH_plan = [{"a": -hx, "b": hx, "v": hy, "side": "top", "tier": 1, "lbl": f"pcX = {_fmt_mm(pcX)}"}]
        if len(uniqX) >= 2:
            dimsH_plan.append({"a": uniqX[0], "b": uniqX[1], "v": -hy, "side": "bot", "tier": 1, "lbl": f"PITCH={_fmt_mm(uniqX[1] - uniqX[0])}"})
        pile_len_lbl = f"PILE LENGTH = {_fmt_mm(real_pile_len)} mm"
        # Anchor Section B-B dimensions cleanly onto the pile circles (NO floating cap dims!)
        top_pile = max(centers, key=lambda c: (c[1], -abs(c[0])))
        left_pile = min(centers, key=lambda c: (c[0], abs(c[1])))
        min_cx = min(c[0] for c in centers)
        max_cx = max(c[0] for c in centers)
        min_cy = min(c[1] for c in centers)
        max_cy = max(c[1] for c in centers)
        dimsH_secB = [
            {"a": top_pile[0] - pr, "b": top_pile[0] + pr, "v": max_cy + pr, "side": "top", "tier": 1, "lbl": f"PILE DIA {_fmt_mm(pDia)} (COV 75)"},
        ]
        if len(uniqX) >= 2:
            dimsH_secB.append({"a": uniqX[0], "b": uniqX[1], "v": min_cy - pr, "side": "bot", "tier": 1, "lbl": f"PITCH X={_fmt_mm(uniqX[1] - uniqX[0])}"})
        dimsV_secB = [
            {"a": left_pile[1] - pr, "b": left_pile[1] + pr, "u": min_cx - pr, "side": "left", "tier": 1, "lbl": f"DIA {_fmt_mm(pDia)}"},
        ]
        if len(uniqY) >= 2:
            dimsV_secB.append({"a": uniqY[0], "b": uniqY[1], "u": max_cx + pr, "side": "right", "tier": 1, "lbl": f"PITCH Y={_fmt_mm(uniqY[1] - uniqY[0])}"})
        return {
            "title": "RCC PILE CAP + BORED PILE CAGES",
            "plan": {
                "title": "PLAN VIEW (PILE CAP & PILE LAYOUT)",
                "uAxis": 0, "vAxis": 1,
                "outlines": [_rect_poly(-hx, -hy, hx, hy)],
                "dashed": [_circle_poly(cx, cy, pr, 28) for cx, cy in centers],
                "dimsH": dimsH_plan,
                "dimsV": [{"a": -hy, "b": hy, "u": -hx, "side": "left", "tier": 1, "lbl": f"pcY = {_fmt_mm(pcY)}"}],
                "cutA": {"v": pile_cut_y, "horiz": True, "lbl": "A"},
            },
            "elevation": {
                "title": "ELEVATION VIEW (PILE CAP & PILE ANCHORAGE)",
                "uAxis": 0, "vAxis": 2,
                "outlines": elev_out, "dashed": elev_dash,
                "breakLinesH": break_lines_h,
                "clipVMin": -vis_pile_len if is_pile_trunc else None,
                "dimsH": [{"a": -hx, "b": hx, "v": pcD, "side": "top", "tier": 1, "lbl": f"pcX = {_fmt_mm(pcX)}"}],
                "dimsV": [
                    {"a": 0.0, "b": pcD, "u": -hx, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(pcD)}"},
                    {"a": -vis_pile_len, "b": 0.0, "u": -hx, "side": "left", "tier": 1, "lbl": pile_len_lbl},
                ],
                "cutB": {"v": sec_b_z, "horiz": True, "lbl": "B"},
            },
            "secA": {
                "title": f"SECTION A-A (PILE CAP SECTION @ Y={_fmt_mm(pile_cut_y)})",
                "normalAxis": 1, "coordMm": pile_cut_y, "bandMm": 280.0, "uAxis": 0, "vAxis": 2,
                "outlines": elev_out, "voids": [], "dashed": elev_dash,
                "breakLinesH": break_lines_h,
                "clipVMin": -vis_pile_len if is_pile_trunc else None,
                "dimsH": [{"a": -hx, "b": hx, "v": pcD, "side": "top", "tier": 1, "lbl": f"pcX = {_fmt_mm(pcX)}"}],
                "dimsV": [
                    {"a": 0.0, "b": pcD, "u": -hx, "side": "left", "tier": 1, "lbl": f"pcD = {_fmt_mm(pcD)}"},
                    {"a": -vis_pile_len, "b": 0.0, "u": -hx, "side": "left", "tier": 1, "lbl": pile_len_lbl},
                ],
            },
            "secB": {
                "title": f"SECTION B-B (BORED PILE SHAFT CROSS-SECTION @ Z={_fmt_mm(sec_b_z)})",
                "normalAxis": 2, "coordMm": sec_b_z, "bandMm": 260.0, "uAxis": 0, "vAxis": 1,
                "outlines": [_circle_poly(cx, cy, pr, 28) for cx, cy in centers], "voids": [],
                "dimsH": dimsH_secB,
                "dimsV": dimsV_secB,
                "forceChangeReason": f"Pile Cap 2-way mat (depth {_fmt_mm(pcD)} mm) vs Circular Pile Shaft cages (DIA {_fmt_mm(pDia)} mm, L={_fmt_mm(real_pile_len)} mm)",
            },
        }

    if cid == "open_footing":
        fx = float(p.get("ftX", 4800))
        fy = float(p.get("ftY", 8200))
        fd = float(p.get("ftD", 1200))
        pedW = float(p.get("pedW", 1600))
        prof_raw = str(p.get("footing_profile") or "").strip().lower()
        if prof_raw in ("flat", "sloped", "stepped"):
            prof = prof_raw
        else:
            prof = "sloped" if bool(p.get("isSlopedRaft")) else "flat"
        is_sloped = prof == "sloped"
        is_stepped = prof == "stepped"
        has_ped = bool(p.get("hasPedestal"))
        hx, hy = 0.5 * fx, 0.5 * fy
        edgeD = _clamp(float(p.get("edgeD", 0.5 * fd)), 250.0, fd) if (is_sloped or is_stepped) else fd
        toeL = _clamp(float(p.get("toeL", 0.20 * fx)), 100.0, max(100.0, fx - 200.0)) if (is_sloped or is_stepped) else 0.5 * max(0.0, fx - pedW)
        stemT = _clamp(float(p.get("stemT", 1000.0)), 200.0, max(200.0, fx - toeL - 100.0)) if (is_sloped or is_stepped) else pedW
        x_st0 = -hx + toeL
        x_st1 = x_st0 + stemT
        hp, pedY, pedH = 0.5 * pedW, 0.325 * fy, (550.0 if has_ped else 0.0)
        pcc_t = 150.0

        if is_sloped and edgeD < fd - 5.0:
            ftg_sec_poly = [(-hx, 0.0), (hx, 0.0), (hx, edgeD), (x_st1, fd), (x_st0, fd), (-hx, edgeD)]
        elif is_stepped and edgeD < fd - 5.0:
            x_s0 = -hx + 0.5 * toeL
            x_s1 = x_st1 + 0.5 * max(100.0, fx - toeL - stemT)
            ftg_sec_poly = [(-hx, 0.0), (hx, 0.0), (hx, edgeD), (x_s1, edgeD), (x_s1, fd), (x_s0, fd), (x_s0, edgeD), (-hx, edgeD)]
        else:
            ftg_sec_poly = _rect_poly(-hx, 0.0, hx, fd)

        pcc_sec = _rect_poly(-hx - pcc_t, -pcc_t, hx + pcc_t, 0.0)
        pcc_elev = _rect_poly(-hy - pcc_t, -pcc_t, hy + pcc_t, 0.0)
        sec_center = [ftg_sec_poly, pcc_sec] + ([_rect_poly(-hp, fd, hp, fd + pedH)] if has_ped else [])
        sec_edge = [ftg_sec_poly, pcc_sec]
        elev_out = [_rect_poly(-hy, 0.0, hy, fd), pcc_elev] + ([_rect_poly(-pedY, fd, pedY, fd + pedH)] if has_ped else [])
        elev_dash = [[(-hy, edgeD), (hy, edgeD)]] if ((is_sloped or is_stepped) and edgeD < fd - 5.0) else []
        plan_dash = [_rect_poly(-hp, -pedY, hp, pedY)] if has_ped else [_rect_poly(x_st0, -hy if is_sloped else -pedY, x_st1, hy if is_sloped else pedY)]
        prof_tag = "SLOPED RAFT" if is_sloped else ("STEPPED" if is_stepped else "FLAT")
        title_str = f"OPEN SPREAD FOOTING ({prof_tag})" + (" + PEDESTAL" if has_ped else "")

        dimsH_plan = [{"a": -hx, "b": hx, "v": hy, "side": "top", "tier": 1, "lbl": f"ftX = {_fmt_mm(fx)}"}]
        if has_ped:
            dimsH_plan.append({"a": -hp, "b": hp, "v": -hy, "side": "bot", "tier": 1, "lbl": f"PED={_fmt_mm(pedW)}"})
        elif is_sloped or is_stepped:
            dimsH_plan.append({"a": -hx, "b": x_st0, "v": -hy, "side": "bot", "tier": 1, "lbl": f"TOE={_fmt_mm(toeL)}"})
            dimsH_plan.append({"a": x_st0, "b": x_st1, "v": -hy, "side": "bot", "tier": 1, "lbl": f"STEM={_fmt_mm(stemT)}"})

        dimsV_elev = [{"a": 0.0, "b": fd, "u": -hy, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(fd)}"}]
        if has_ped:
            dimsV_elev.append({"a": fd, "b": fd + pedH, "u": hy, "side": "right", "tier": 1, "lbl": f"PED={_fmt_mm(pedH)}"})
        elif (is_sloped or is_stepped) and edgeD < fd - 5.0:
            dimsV_elev.append({"a": 0.0, "b": edgeD, "u": hy, "side": "right", "tier": 1, "lbl": f"EDGE={_fmt_mm(edgeD)}"})
        dimsV_elev.append({"a": -pcc_t, "b": 0.0, "u": -hy - pcc_t, "side": "left", "tier": 2, "lbl": "PCC=150"})

        dimsH_secA = [{"a": -hx, "b": hx, "v": fd + pedH, "side": "top", "tier": 1, "lbl": f"ftX = {_fmt_mm(fx)}"}]
        if has_ped:
            dimsH_secA.append({"a": -hp, "b": hp, "v": fd + pedH, "side": "top", "tier": 2, "lbl": f"PED={_fmt_mm(pedW)}"})
        elif is_sloped or is_stepped:
            dimsH_secA.append({"a": x_st0, "b": x_st1, "v": fd, "side": "top", "tier": 2, "lbl": f"STEM={_fmt_mm(stemT)}"})
        dimsV_sec = [{"a": 0.0, "b": fd, "u": -hx, "side": "left", "tier": 1, "lbl": f"D={_fmt_mm(fd)}"}]
        if (is_sloped or is_stepped) and edgeD < fd - 5.0:
            dimsV_sec.append({"a": 0.0, "b": edgeD, "u": hx, "side": "right", "tier": 1, "lbl": f"EDGE={_fmt_mm(edgeD)}"})

        return {
            "title": title_str,
            "plan": {
                "title": "PLAN VIEW (FOOTING MAT & STEM ZONE)",
                "uAxis": 0, "vAxis": 1,
                "outlines": [_rect_poly(-hx, -hy, hx, hy)],
                "dashed": plan_dash,
                "dimsH": dimsH_plan,
                "dimsV": [{"a": -hy, "b": hy, "u": -hx, "side": "left", "tier": 1, "lbl": f"ftY = {_fmt_mm(fy)}"}],
                "cutA": {"v": 0.0, "horiz": True, "lbl": "A"},
                "cutB": {"v": -0.42 * fy, "horiz": True, "lbl": "B"},
            },
            "elevation": {
                "title": "LONGITUDINAL ELEVATION (ALONG FOOTING LENGTH)",
                "uAxis": 1, "vAxis": 2,
                "outlines": elev_out, "dashed": elev_dash,
                "dimsH": [{"a": -hy, "b": hy, "v": fd + pedH, "side": "top", "tier": 1, "lbl": f"ftY = {_fmt_mm(fy)}"}],
                "dimsV": dimsV_elev,
                "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": -0.42 * fy, "lbl": "B"},
            },
            "secA": {
                "title": f"SECTION A-A ({prof_tag} PROFILE & STARTERS)",
                "normalAxis": 1, "coordMm": 0.0, "bandMm": 220.0, "uAxis": 0, "vAxis": 2,
                "outlines": sec_center, "voids": [],
                "dimsH": dimsH_secA,
                "dimsV": dimsV_sec,
            },
            "secB": {
                "title": "SECTION B-B (OUTER FOOTING EDGE — PURE MAT)",
                "normalAxis": 1, "coordMm": -0.42 * fy, "bandMm": 220.0, "uAxis": 0, "vAxis": 2,
                "outlines": sec_edge, "voids": [],
                "dimsH": [{"a": -hx, "b": hx, "v": fd, "side": "top", "tier": 1, "lbl": f"ftX = {_fmt_mm(fx)}"}],
                "dimsV": dimsV_sec,
                "forceChangeReason": "Center section carries stem starter dowels" + (" + pedestal" if has_ped else "") + "; outer edge carries bottom/top mats only",
            },
        }

    if cid == "well_caisson":
        wd = float(p.get("wellDia", 7000))
        stT = float(p.get("steinT") or p.get("steiningT") or 1100)
        wh = float(p.get("wellH", 14000))
        cd = float(p.get("capD", 1800))
        n_wells = max(1, int(round(float(p.get("nWells") or p.get("n_wells") or 1))))
        well_sp = float(p.get("wellSp") or p.get("wellSpacing") or (wd + 1200.0))
        well_xs = [(-0.5 * (n_wells - 1) + i) * well_sp for i in range(n_wells)]
        rO = 0.5 * wd
        rI = max(500.0, rO - stT)
        capDia = max(wd + 400.0, float(p.get("capDia") or (wd + 400.0)))
        rCap = 0.5 * capDia
        curbH = min(2000.0, max(1200.0, float(int(math.floor(0.28 * wd + 0.5))), min(2000.0, 0.22 * wh)))
        curbH = min(curbH, max(900.0, 0.35 * wh))
        rCut = max(rI + 200.0, rO - 180.0)
        bot_plug_h = min(wh * 0.25, max(curbH + 400.0, 1800.0))
        top_plug_h = min(400.0, max(300.0, 0.03 * wh))
        sec_b_z = wh + 0.15 * cd

        cap_plan_poly = (
            _circle_poly(0.0, 0.0, rCap)
            if n_wells == 1
            else _rect_poly(well_xs[0] - rCap, -rCap, well_xs[-1] + rCap, rCap)
        )
        cOuts = [_circle_poly(wx, 0.0, rO) for wx in well_xs]
        cIns = [_circle_poly(wx, 0.0, rI) for wx in well_xs]
        elev_cap_x0, elev_cap_x1 = well_xs[0] - rCap, well_xs[-1] + rCap
        elev_outlines = [_rect_poly(wx - rO, 0.0, wx + rO, wh) for wx in well_xs] + [
            _rect_poly(elev_cap_x0, wh, elev_cap_x1, wh + cd)
        ]
        elev_dashed = []
        for wx in well_xs:
            elev_dashed.extend([
                [(wx - rCut, 0.0), (wx - rI, curbH), (wx - rI, wh)],
                [(wx + rCut, 0.0), (wx + rI, curbH), (wx + rI, wh)],
                [(wx - rO, curbH), (wx + rO, curbH)],
                [(wx - rI, bot_plug_h), (wx + rI, bot_plug_h)],
                [(wx - rI, wh - top_plug_h), (wx + rI, wh - top_plug_h)],
            ])
        dimsH_plan = [
            {"a": elev_cap_x0, "b": elev_cap_x1, "v": rCap, "side": "top", "tier": 1, "lbl": f"CAP {'L' if n_wells >= 2 else 'DIA'} {_fmt_mm(elev_cap_x1 - elev_cap_x0)}"},
            {"a": well_xs[0] + rI, "b": well_xs[0] + rO, "v": -rCap, "side": "bot", "tier": 1, "lbl": f"t={_fmt_mm(stT)}"},
        ]
        if n_wells >= 2:
            dimsH_plan.append({"a": well_xs[0], "b": well_xs[1], "v": -rCap, "side": "bot", "tier": 2, "lbl": f"WELL c/c {_fmt_mm(well_sp)}"})
        return {
            "title": (f"TWIN ({n_wells}x) " if n_wells >= 2 else "") + "CIRCULAR WELL CAISSON (STEINING, 37 DEG CURB, PLUGS & CAP)",
            "plan": {
                "title": "PLAN VIEW (OVERHANGING WELL CAP & HOLLOW STEINING)",
                "uAxis": 0, "vAxis": 1, "outlines": [cap_plan_poly], "dashed": cOuts + cIns,
                "dimsH": dimsH_plan,
                "dimsV": [{"a": -rCap, "b": rCap, "u": elev_cap_x0, "side": "left", "tier": 1, "lbl": f"CAP DIA {_fmt_mm(capDia)}"}],
            },
            "elevation": {
                "title": "VERTICAL ELEVATION (STEINING, 37° WELL CURB, PLUGS & OVERHANG CAP)",
                "uAxis": 0, "vAxis": 2,
                "outlines": elev_outlines,
                "dashed": elev_dashed,
                "dimsH": [
                    {"a": elev_cap_x0, "b": elev_cap_x1, "v": wh + cd, "side": "top", "tier": 1, "lbl": f"CAP {_fmt_mm(elev_cap_x1 - elev_cap_x0)}"},
                    {"a": well_xs[0] - rO, "b": well_xs[0] + rO, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"WELL DIA {_fmt_mm(wd)}"},
                ],
                "dimsV": [
                    {"a": 0.0, "b": curbH, "u": elev_cap_x1, "side": "right", "tier": 1, "lbl": f"CURB={_fmt_mm(curbH)}"},
                    {"a": 0.0, "b": bot_plug_h, "u": elev_cap_x1, "side": "right", "tier": 2, "lbl": f"B.PLUG={_fmt_mm(bot_plug_h)}"},
                    {"a": 0.0, "b": wh, "u": elev_cap_x0, "side": "left", "tier": 1, "lbl": f"H={_fmt_mm(wh)}"},
                    {"a": wh, "b": wh + cd, "u": elev_cap_x0, "side": "left", "tier": 1, "lbl": f"CAP={_fmt_mm(cd)}"},
                ],
                "cutA": {"v": 0.50 * wh, "horiz": True, "lbl": "A"},
                "cutB": {"v": sec_b_z, "horiz": True, "lbl": "B"},
            },
            "secA": {
                "title": "SECTION A-A (HOLLOW STEINING SECTION)",
                "normalAxis": 2, "coordMm": 0.50 * wh, "bandMm": 350.0, "uAxis": 0, "vAxis": 1,
                "outlines": cOuts, "voids": cIns,
                "dimsH": [
                    {"a": well_xs[0] - rO, "b": well_xs[0] + rO, "v": rO, "side": "top", "tier": 1, "lbl": f"DIA {_fmt_mm(wd)}"},
                    {"a": well_xs[0] + rI, "b": well_xs[0] + rO, "v": -rO, "side": "bot", "tier": 1, "lbl": f"t={_fmt_mm(stT)}"},
                ],
                "dimsV": [{"a": -rO, "b": rO, "u": well_xs[0] - rO, "side": "left", "tier": 1, "lbl": f"DIA {_fmt_mm(wd)}"}],
            },
            "secB": {
                "title": "SECTION B-B (SOLID WELL CAP MAT)",
                "normalAxis": 2, "coordMm": sec_b_z, "bandMm": max(350.0, 0.35 * cd), "uAxis": 0, "vAxis": 1,
                "outlines": [cap_plan_poly], "voids": [], "dashed": cOuts + cIns,
                "dimsH": [{"a": elev_cap_x0, "b": elev_cap_x1, "v": rCap, "side": "top", "tier": 1, "lbl": f"CAP {_fmt_mm(elev_cap_x1 - elev_cap_x0)}"}],
                "dimsV": [{"a": -rCap, "b": rCap, "u": elev_cap_x0, "side": "left", "tier": 1, "lbl": f"CAP DIA {_fmt_mm(capDia)}"}],
                "forceChangeReason": f"Hollow steining ring (t={_fmt_mm(stT)} mm) transitions to solid Well Cap 2-way mat (D={_fmt_mm(cd)} mm, overhang {_fmt_mm(0.5*(capDia-wd))} mm)",
            },
        }

    # Default / `abutment`
    L = float(p.get("abL", 8500))
    H = float(p.get("abH", 5000))
    T = float(p.get("abT", 1000))
    capH = float(p.get("capH", 900))
    dwH = float(p.get("dirtWallH", 1800))
    dwT = float(p.get("dirtWallT", 350))
    corbB = float(p.get("corbB", 420))
    hl, ht = 0.5 * L, 0.5 * T
    zCapTop, zTot, yCapMid = H + capH, H + capH + dwH, H + 0.5 * capH
    sec_prof = [
        (-ht, 0.0), (ht, 0.0), (ht, H), (ht + 150.0, yCapMid), (ht + 150.0, zCapTop),
        (-ht - corbB + dwT, zCapTop), (-ht - corbB + dwT, zTot), (-ht - corbB, zTot),
        (-ht - corbB, zTot - 300.0), (-ht - corbB - 320.0, zTot - 300.0), (-ht - corbB - 320.0, zTot - 520.0),
        (-ht - corbB, zTot - 780.0), (-ht - corbB, yCapMid), (-ht, H),
    ]
    return {
        "title": "ABUTMENT STEM + CAP + DIRT WALL + CORBEL",
        "plan": {
            "title": "PLAN VIEW (ABUTMENT STEM & DIRT WALL)",
            "uAxis": 1, "vAxis": 0,
            "outlines": [_rect_poly(-hl, -ht - corbB, hl, ht + 150.0)],
            "dashed": [_rect_poly(-hl, -ht, hl, ht), _rect_poly(-hl, -ht - corbB, hl, -ht - corbB + dwT)],
            "dimsH": [{"a": -hl, "b": hl, "v": ht + 150.0, "side": "top", "tier": 1, "lbl": f"ABUT L = {_fmt_mm(L)}"}],
            "dimsV": [{"a": -ht, "b": ht, "u": -hl, "side": "left", "tier": 1, "lbl": f"t={_fmt_mm(T)}"}],
            "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"u": -0.35 * L, "lbl": "B"},
        },
        "elevation": {
            "title": "FRONT ELEVATION (STEM, CAP & DIRT WALL)",
            "uAxis": 1, "vAxis": 2,
            "outlines": [_rect_poly(-hl, 0.0, hl, zTot)],
            "dashed": [[(-hl, H), (hl, H)], [(-hl, zCapTop), (hl, zCapTop)]],
            "dimsH": [{"a": -hl, "b": hl, "v": zTot, "side": "top", "tier": 1, "lbl": f"ABUT L = {_fmt_mm(L)}"}],
            "dimsV": [
                {"a": 0.0, "b": H, "u": -hl, "side": "left", "tier": 1, "lbl": f"STEM={_fmt_mm(H)}"},
                {"a": H, "b": zCapTop, "u": -hl, "side": "left", "tier": 1, "lbl": f"CAP={_fmt_mm(capH)}"},
                {"a": zCapTop, "b": zTot, "u": -hl, "side": "left", "tier": 1, "lbl": f"DW={_fmt_mm(dwH)}"},
            ],
            "cutA": {"u": 0.0, "lbl": "A"}, "cutB": {"v": 0.20 * H, "horiz": True, "lbl": "B"},
        },
        "secA": {
            "title": "SECTION A-A (TYPICAL ABUTMENT CROSS-SECTION)",
            "normalAxis": 1, "coordMm": 0.0, "bandMm": 220.0, "uAxis": 0, "vAxis": 2,
            "outlines": [sec_prof], "voids": [],
            "dimsH": [
                {"a": -ht, "b": ht, "v": 0.0, "side": "bot", "tier": 1, "lbl": f"t = {_fmt_mm(T)}"},
                {"a": -ht - corbB, "b": ht + 150.0, "v": zTot, "side": "top", "tier": 1, "lbl": f"CAP W={_fmt_mm(T + corbB + 150)}"},
            ],
            "dimsV": [
                {"a": 0.0, "b": H, "u": ht + 150.0, "side": "right", "tier": 1, "lbl": f"H={_fmt_mm(H)}"},
                {"a": H, "b": zCapTop, "u": ht + 150.0, "side": "right", "tier": 1, "lbl": f"{_fmt_mm(capH)}"},
                {"a": zCapTop, "b": zTot, "u": ht + 150.0, "side": "right", "tier": 1, "lbl": f"DW={_fmt_mm(dwH)}"},
            ],
        },
        "secB": {
            "title": "SECTION B-B (HORIZONTAL PLAN SECTION THROUGH STEM)",
            "normalAxis": 2, "coordMm": 0.20 * H, "bandMm": 240.0, "uAxis": 1, "vAxis": 0,
            "outlines": [_rect_poly(-hl, -ht, hl, ht)], "voids": [],
            "dimsH": [{"a": -hl, "b": hl, "v": ht, "side": "top", "tier": 1, "lbl": f"ABUT L = {_fmt_mm(L)}"}],
            "dimsV": [{"a": -ht, "b": ht, "u": -hl, "side": "left", "tier": 1, "lbl": f"t = {_fmt_mm(T)}"}],
            "forceChangeReason": "Vertical elevation profile vs horizontal stem bar layout (both faces + distribution)",
        },
    }


# =============================================================================
# 2. ANALYTIC 3D -> 2D PLANE SLICER + CHANGE DETECTOR + SINGLE-BAR PROJECTOR
# =============================================================================
def slice_groups_at_plane(groups_eval: list[dict[str, Any]], sec_spec: dict[str, Any]) -> dict[str, Any]:
    n_ax = int(sec_spec["normalAxis"])
    u_ax = int(sec_spec["uAxis"])
    v_ax = int(sec_spec["vAxis"])
    c_mm = float(sec_spec.get("coordMm", 0.0))
    band = float(sec_spec.get("bandMm", 220.0))
    clip_v_min = sec_spec.get("clipVMin")

    dots: list[dict[str, Any]] = []
    lines: list[dict[str, Any]] = []
    by_mark: dict[str, dict[str, Any]] = {}

    for ge in groups_eval or []:
        polys = ge.get("polylines_3d_mm") or []
        if not polys:
            continue
        mark = str(ge.get("mark") or "B")
        dia = float(ge.get("dia_mm") or 16.0)
        role = str(ge.get("role") or "main")
        sp_spec = ge.get("spray_spec") or {}
        ap_kind = str(((sp_spec.get("array_path") or {}).get("kind")) or "").lower()
        d2d_axis = str(((ge.get("drafting_2d") or {}).get("bar_axis")) or "").lower()
        shape_l = str(ge.get("shape") or "").lower()
        is_helix = (ap_kind == "helix") or (d2d_axis == "3d_helix") or ("spiral" in shape_l) or ("77" in shape_l) or ("helical" in shape_l)
        mouse_meta = sp_spec.get("_mouseMeta") if isinstance(sp_spec.get("_mouseMeta"), dict) else {}
        has_custom_rot = abs(float(mouse_meta.get("rotZDeg") or 0.0)) > 0.5

        mark_dots: list[dict[str, Any]] = []
        best_dist = float("inf")
        in_plane_cands: list[tuple[float, list[tuple[float, float]]]] = []
        fallback_all_in_plane: list[tuple[float, list[tuple[float, float]]]] = []

        for poly in polys:
            if not poly or len(poly) < 2:
                continue
            n_vals = [float(pt[n_ax]) for pt in poly]
            u_vals = [float(pt[u_ax]) for pt in poly]
            v_vals = [float(pt[v_ax]) for pt in poly]
            min_n, max_n = min(n_vals), max(n_vals)
            span_n = max_n - min_n
            span_u = max(u_vals) - min(u_vals)
            span_v = max(v_vals) - min(v_vals)
            span_uv = math.hypot(span_u, span_v)

            # 1. Helical / Spiral Confinement Tie sliced perpendicular to helix axis -> complete circular hoop ring!
            if (
                is_helix
                and len(poly) >= 12
                and span_uv > 80.0
                and span_n > 45.0
                and abs(n_vals[-1] - n_vals[0]) >= 0.45 * span_n
            ):
                closest_idx = min(range(len(poly)), key=lambda k: abs(n_vals[k] - c_mm))
                closest_d = abs(n_vals[closest_idx] - c_mm)
                win = min(len(poly), 28)
                i0 = max(0, closest_idx - win // 2)
                i1 = min(len(poly) - 1, i0 + win)
                near_pts = [(u_vals[k], v_vals[k]) for k in range(i0, i1 + 1)]
                if len(near_pts) >= 6:
                    cu = sum(q[0] for q in near_pts) / len(near_pts)
                    cv = sum(q[1] for q in near_pts) / len(near_pts)
                    avg_r = sum(math.hypot(q[0] - cu, q[1] - cv) for q in near_pts) / len(near_pts)
                    if avg_r >= 35.0:
                        ring_pts = [
                            (cu + avg_r * math.cos(2.0 * PI * k / 36.0), cv + avg_r * math.sin(2.0 * PI * k / 36.0))
                            for k in range(37)
                        ]
                        fallback_all_in_plane.append((closest_d, ring_pts))
                        if closest_d <= max(band, 350.0):
                            in_plane_cands.append((closest_d, ring_pts))
                            if closest_d < best_dist:
                                best_dist = closest_d
                continue

            # 2. Z-rotated custom 3D polyline -> preserve full 2D shape
            if has_custom_rot and span_uv > 20.0:
                mid_n = 0.5 * (min_n + max_n)
                dist = abs(mid_n - c_mm)
                pts_2d = [(u_vals[k], v_vals[k]) for k in range(len(poly))]
                fallback_all_in_plane.append((dist, pts_2d))
                if dist <= max(band, 0.5 * span_n + 80.0):
                    in_plane_cands.append((dist, pts_2d))
                    if dist < best_dist:
                        best_dist = dist
                continue

            # 3. In-plane mat / U-bar / L-bar whose main run lies parallel to the cut plane (ignoring short perpendicular return hooks!)
            if span_n > 45.0:
                inpl_run = _extract_inplane_run(poly, n_ax, u_ax, v_ax, tol_n=15.0)
                if inpl_run is not None:
                    run_len, run_n, run_pts = inpl_run
                    if run_len >= max(250.0, 2.0 * span_n):
                        dist_r = abs(run_n - c_mm)
                        fallback_all_in_plane.append((dist_r, run_pts))
                        if dist_r <= band:
                            in_plane_cands.append((dist_r, run_pts))
                            if dist_r < best_dist:
                                best_dist = dist_r
                        continue

                if min_n <= c_mm + 1.0 and max_n >= c_mm - 1.0:
                    for k in range(len(poly) - 1):
                        p0, p1 = poly[k], poly[k + 1]
                        a0, a1 = float(p0[n_ax]), float(p1[n_ax])
                        if (a0 <= c_mm <= a1) or (a1 <= c_mm <= a0):
                            denom = a1 - a0
                            t = _clamp((c_mm - a0) / denom, 0.0, 1.0) if abs(denom) > 1e-6 else 0.5
                            u = float(p0[u_ax]) + t * (float(p1[u_ax]) - float(p0[u_ax]))
                            v = float(p0[v_ax]) + t * (float(p1[v_ax]) - float(p0[v_ax]))
                            if clip_v_min is not None and v < float(clip_v_min) - 1.0:
                                continue
                            if not any(math.hypot(d["u"] - u, d["v"] - v) < 6.0 for d in mark_dots):
                                mark_dots.append({"u": u, "v": v, "dia": dia, "mark": mark, "role": role})
            else:
                mid_n = 0.5 * (min_n + max_n)
                dist = abs(mid_n - c_mm)
                pts_2d = [(u_vals[k], v_vals[k]) for k in range(len(poly))]
                fallback_all_in_plane.append((dist, pts_2d))
                if dist <= band:
                    in_plane_cands.append((dist, pts_2d))
                    if dist < best_dist:
                        best_dist = dist

        # Wide-spacing / maxVis closest-station fallback (1:1 parity with JS slicer!)
        if not in_plane_cands and not mark_dots and fallback_all_in_plane:
            min_all_d = min(d for d, _ in fallback_all_in_plane)
            wide_limit = max(band * 2.6, 680.0)
            if min_all_d <= wide_limit:
                best_dist = min_all_d
                in_plane_cands = [(d, pts_2d) for d, pts_2d in fallback_all_in_plane if abs(d - min_all_d) <= 24.0]

        kept_lines: list[dict[str, Any]] = []
        for dist, pts_2d in in_plane_cands:
            if abs(dist - best_dist) <= 24.0:
                if clip_v_min is not None:
                    for sub_pts in _clip_poly_v_min(pts_2d, float(clip_v_min)):
                        kept_lines.append({"pts": sub_pts, "dia": dia, "mark": mark, "role": role})
                else:
                    kept_lines.append({"pts": pts_2d, "dia": dia, "mark": mark, "role": role})

        if mark_dots or kept_lines:
            dots.extend(mark_dots)
            lines.extend(kept_lines)
            all_pts = [(d["u"], d["v"]) for d in mark_dots] + [pt for ln in kept_lines for pt in ln["pts"]]
            avg_u = sum(pt[0] for pt in all_pts) / len(all_pts)
            avg_v = sum(pt[1] for pt in all_pts) / len(all_pts)
            # Pick RIGHT-MOST bar point as callout anchor so AutoCAD LEADER lines never cross spaghetti-style over the concrete section!
            anchor_pool = [(d["u"], d["v"]) for d in mark_dots] if mark_dots else all_pts
            anchor = max(anchor_pool, key=lambda pt: pt[0]) if anchor_pool else (avg_u, avg_v)
            by_mark[mark] = {
                "mark": mark,
                "desc": str(ge.get("desc") or mark),
                "dia_mm": dia,
                "alt_dia_mm": float(ge.get("alt_dia_mm") or 0.0),
                "pt_spec_label": str(ge.get("pt_spec_label") or ""),
                "role": role,
                "gap_label": str(ge.get("gap_label") or ""),
                "sprayed_count": int(ge.get("sprayed_count") or 0),
                "dotCount": len(mark_dots),
                "lineCount": len(kept_lines),
                "avgU": avg_u,
                "avgV": avg_v,
                "anchor": anchor,
            }

    return {"dots": dots, "lines": lines, "byMark": by_mark}


def detect_arrangement_changes(
    sec_a: dict[str, Any],
    sec_b: dict[str, Any],
    groups_eval: list[dict[str, Any]],
    view_specs: dict[str, Any],
) -> dict[str, Any]:
    reasons: list[str] = []
    sec_b_spec = view_specs.get("secB") or {}
    if sec_b_spec.get("forceChangeReason"):
        reasons.append(str(sec_b_spec["forceChangeReason"]))

    by_a = sec_a.get("byMark") or {}
    by_b = sec_b.get("byMark") or {}
    only_a = [m for m in by_a if m not in by_b]
    only_b = [m for m in by_b if m not in by_a]
    if only_a:
        reasons.append(f"Curtailed / absent at B-B: {', '.join(only_a)}")
    if only_b:
        reasons.append(f"Added at B-B zone: {', '.join(only_b)}")

    for m, a in by_a.items():
        b = by_b.get(m)
        if not b:
            continue
        if a["dotCount"] != b["dotCount"]:
            reasons.append(f"{m} bar count changes ({a['dotCount']} at A-A -> {b['dotCount']} at B-B)")
        elif a["dotCount"] >= 2 and b["dotCount"] >= 2 and a.get("role") not in ("tie", "diamond_tie", "link") and abs(a["avgV"] - b["avgV"]) > 30.0:
            reasons.append(f"{m} shifts vertically by {int(round(abs(a['avgV'] - b['avgV'])))} mm (crank/taper)")

    for ge in groups_eval or []:
        gp = ((ge.get("spray_spec") or {}).get("gap") or {})
        if gp.get("mode") == "zoned_gap":
            eg = float(gp.get("end_gap_mm") or 0)
            mg = float(gp.get("mid_gap_mm") or 0)
            if eg > 0 and mg > 0 and abs(eg - mg) >= 10.0:
                reasons.append(f"{ge.get('mark', 'ST')} zoned spacing: @ {int(eg)} c/c (end/hinge) vs @ {int(mg)} c/c (mid)")

    return {"hasChange": len(reasons) > 0, "reasons": reasons[:4]}


def build_plan_or_elev_bars(
    groups_eval: list[dict[str, Any]],
    view_spec: dict[str, Any],
    single_bar_mode: bool = True,
) -> list[dict[str, Any]]:
    u_ax = int(view_spec["uAxis"])
    v_ax = int(view_spec["vAxis"])
    clip_v_min = view_spec.get("clipVMin")
    items: list[dict[str, Any]] = []

    def _clip_list(bars_in: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
        if clip_v_min is None:
            return bars_in
        out_c: list[list[tuple[float, float]]] = []
        v_lo = float(clip_v_min)
        for pl in bars_in:
            out_c.extend(_clip_poly_v_min(pl, v_lo))
        return out_c

    for g_idx, ge in enumerate(groups_eval or []):
        polys = ge.get("polylines_3d_mm") or []
        if not polys:
            continue
        mark = str(ge.get("mark") or f"B{g_idx + 1}")
        dia = float(ge.get("dia_mm") or 16.0)
        alt_dia = float(ge.get("alt_dia_mm") or 0.0)
        role = str(ge.get("role") or "main")
        pt_lbl = str(ge.get("pt_spec_label") or "")
        dia_txt = pt_lbl if pt_lbl else (f"T{int(dia)}+T{int(alt_dia)}" if alt_dia > 0 else f"T{int(dia)}")
        cnt = int(ge.get("sprayed_count") or len(polys))
        label = f"{mark}: {dia_txt} {ge.get('gap_label') or ''} ({cnt} nos)".strip()
        ap3 = ge.get("array_path_mm") or []

        if not single_bar_mode:
            step = max(1, math.ceil(len(polys) / 48)) if len(polys) > 48 else 1
            drawn = _clip_list([[(float(pt[u_ax]), float(pt[v_ax])) for pt in polys[i]] for i in range(0, len(polys), step)])
            if drawn:
                items.append({"mark": mark, "label": label, "dia": dia, "role": role, "repBars": drawn, "arrayPath": None, "fullArray": True})
            continue

        mid_idx = min(len(polys) - 1, int(len(polys) * 0.35))
        if len(ap3) == 2:
            am0 = 0.5 * (float(ap3[0][0]) + float(ap3[1][0]))
            am1 = 0.5 * (float(ap3[0][1]) + float(ap3[1][1]))
            am2 = 0.5 * (float(ap3[0][2]) + float(ap3[1][2]))
            best_d = float("inf")
            for pi, pl in enumerate(polys):
                if not pl:
                    continue
                mp = pl[len(pl) // 2]
                d3 = math.sqrt((float(mp[0]) - am0) ** 2 + (float(mp[1]) - am1) ** 2 + (float(mp[2]) - am2) ** 2)
                if d3 < best_d:
                    best_d = d3
                    mid_idx = pi

        rep1_raw = [(float(pt[u_ax]), float(pt[v_ax])) for pt in (polys[mid_idx] or ge.get("master_bar_mm") or [])]
        rep_bars_raw = [rep1_raw]
        if len(polys) >= 2 and len(rep1_raw) >= 2:
            alt_idx = mid_idx + 1 if mid_idx + 1 < len(polys) else max(0, mid_idx - 1)
            alt_cand = [(float(pt[u_ax]), float(pt[v_ax])) for pt in polys[alt_idx]]
            if len(alt_cand) >= 2:
                len1 = math.hypot(rep1_raw[-1][0] - rep1_raw[0][0], rep1_raw[-1][1] - rep1_raw[0][1])
                len2 = math.hypot(alt_cand[-1][0] - alt_cand[0][0], alt_cand[-1][1] - alt_cand[0][1])
                if abs(len1 - len2) > 150.0:
                    rep_bars_raw.append(alt_cand)
        rep_bars = _clip_list(rep_bars_raw)
        if not rep_bars:
            continue
        rep1 = rep_bars[0]

        array_path = None
        if len(ap3) == 2:
            a0 = (float(ap3[0][u_ax]), float(ap3[0][v_ax]))
            a1 = (float(ap3[1][u_ax]), float(ap3[1][v_ax]))
            real_ap_len = math.hypot(a1[0] - a0[0], a1[1] - a0[1])
            clipped_ap = _clip_poly_v_min([a0, a1], float(clip_v_min)) if clip_v_min is not None else [[a0, a1]]
            if clipped_ap and len(clipped_ap[0]) >= 2:
                ca0, ca1 = clipped_ap[0][0], clipped_ap[0][-1]
                ap_len_vis = math.hypot(ca1[0] - ca0[0], ca1[1] - ca0[1])
                if ap_len_vis > 60.0 and rep1:
                    r_mid = rep1[len(rep1) // 2]
                    dx, dy = ca1[0] - ca0[0], ca1[1] - ca0[1]
                    t_proj = _clamp(((r_mid[0] - ca0[0]) * dx + (r_mid[1] - ca0[1]) * dy) / max(1e-6, dx * dx + dy * dy), 0.12, 0.88)
                    gp = ((ge.get("spray_spec") or {}).get("gap") or {})
                    array_path = {
                        "p0": ca0,
                        "p1": ca1,
                        "tickPt": (ca0[0] + t_proj * dx, ca0[1] + t_proj * dy),
                        "lenMm": int(round(real_ap_len)),
                        "isZoned": gp.get("mode") == "zoned_gap",
                        "gapSpec": gp,
                    }
        elif len(ap3) > 2:
            ap_pts = [(float(pt[u_ax]), float(pt[v_ax])) for pt in ap3]
            if clip_v_min is not None:
                c_ap = _clip_poly_v_min(ap_pts, float(clip_v_min))
                ap_pts = c_ap[0] if c_ap else []
            if len(ap_pts) > 2:
                xs = [q[0] for q in ap_pts]
                ys = [q[1] for q in ap_pts]
                if (max(xs) - min(xs)) > 60.0 or (max(ys) - min(ys)) > 60.0:
                    array_path = {"closedPts": ap_pts, "lenMm": 0, "isRing": True}

        items.append({"mark": mark, "label": label, "dia": dia, "role": role, "repBars": rep_bars, "arrayPath": array_path, "fullArray": False})

    return items


def build_multiview_model_py(payload: dict[str, Any]) -> dict[str, Any]:
    cid = str(payload.get("component") or payload.get("activeComp") or "tbeam_3g")
    # NEVER mutate `pileLen` before evaluating 3D rebar & BBS! Visual depth truncation happens ONLY on 2D views!
    params = dict(payload.get("params") or {})
    cover_mm = float(payload.get("cover") or payload.get("cover_mm") or MIN_COVER_BY_STUDIO_COMP.get(cid, 50))
    single_bar_mode = payload.get("singleBarMode", True) is not False

    # Respect exact live 3D state — including explicit empty `sprayGroups: []` or `layers: []`!
    spray_groups: list[dict[str, Any]] = []
    if "sprayGroups" in payload and isinstance(payload.get("sprayGroups"), list):
        spray_groups = [
            normalize_raw_spray_group(sg, idx, cid, params, cover_mm)
            for idx, sg in enumerate(payload["sprayGroups"])
            if isinstance(sg, dict) and sg.get("visible", True) is not False
        ]
    elif "layers" in payload and isinstance(payload.get("layers"), list):
        vis_layers = [ly for ly in payload["layers"] if isinstance(ly, dict) and ly.get("visible", True) is not False]
        if vis_layers:
            spray_groups = compile_layers_to_spray_groups(
                cid,
                params,
                cover_mm,
                vis_layers,
                pattern=str(payload.get("activePattern") or payload.get("pattern") or "uniform_straight"),
                cut_ratio=float(payload.get("cutRatio", 0.20)),
                stirrup_zone=str(payload.get("stirrupZone") or "zoned_3"),
            )
        for idx, csg in enumerate(payload.get("customSprayGroups") or []):
            if isinstance(csg, dict) and csg.get("visible", True) is not False:
                spray_groups.append(normalize_raw_spray_group(csg, len(spray_groups) + idx, cid, params, cover_mm))
    else:
        # Fallback to studio default template when caller sends only `component` & `params`
        from app.rebar_studio_engine import default_spec_for_component
        def_spec = default_spec_for_component(cid)
        def_layers = list(def_spec.get("layers") or [])
        if not params:
            params = dict(def_spec.get("params") or {})
        spray_groups = compile_layers_to_spray_groups(
            cid,
            params,
            cover_mm,
            def_layers,
            pattern=str(payload.get("activePattern") or "alternate_curtailed"),
            cut_ratio=float(payload.get("cutRatio", 0.20)),
            stirrup_zone=str(payload.get("stirrupZone") or "zoned_3"),
        )

    ev = evaluate_spray_groups_3d(cid, params, cover_mm, spray_groups, max_vis_per_instance=260)
    groups_eval = ev.get("groups_eval") or []
    view_specs = get_component_view_specs(cid, params)

    plan_bars = build_plan_or_elev_bars(groups_eval, view_specs["plan"], single_bar_mode)
    elev_bars = build_plan_or_elev_bars(groups_eval, view_specs["elevation"], single_bar_mode)
    sec_a_data = slice_groups_at_plane(groups_eval, view_specs["secA"])
    sec_b_data = slice_groups_at_plane(groups_eval, view_specs["secB"])
    change_info = detect_arrangement_changes(sec_a_data, sec_b_data, groups_eval, view_specs)

    from app.cad_2d_settings import resolve_cad_2d_settings
    cad_cfg = resolve_cad_2d_settings(payload.get("cad_settings") if isinstance(payload.get("cad_settings"), dict) else None)

    return {
        "component": cid,
        "params": params,
        "cover_mm": cover_mm,
        "concrete_m3": float(ev.get("concrete_m3") or 0.0),
        "total_steel_kg": float(ev.get("total_steel_kg") or 0.0),
        "hysd_steel_kg": float(ev.get("hysd_steel_kg") if ev.get("hysd_steel_kg") is not None else (ev.get("total_steel_kg") or 0.0)),
        "pt_strand_kg": float(ev.get("pt_strand_kg") or 0.0),
        "groups_eval": groups_eval,
        "viewSpecs": view_specs,
        "planBars": plan_bars,
        "elevBars": elev_bars,
        "secAData": sec_a_data,
        "secBData": sec_b_data,
        "changeInfo": change_info,
        "singleBarMode": single_bar_mode,
        "concreteGrade": str(payload.get("concreteGrade") or "M35"),
        "steelGrade": str(payload.get("steelGrade") or "Fe500D"),
        "templateName": str(payload.get("templateName") or view_specs["title"]),
        "cad_settings": cad_cfg,
    }


# =============================================================================
# 3. REUSABLE AUTOCAD R2018 DXF EMITTER (`emit_component_2d_views_to_msp`)
# =============================================================================
def _ensure_2d_gfc_layers(doc: Any, cad_settings: dict[str, Any] | None = None) -> None:
    from app.cad_2d_settings import (
        apply_layer_color_and_lw,
        mm_to_dxf_lineweight,
        rebar_role_hex_color,
        rebar_role_lineweight_mm,
        resolve_cad_2d_settings,
    )

    cfg = resolve_cad_2d_settings(cad_settings)
    is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"
    conc_lw = float(cfg.get("concrete_lineweight_mm") or 0.30)
    top_lt = str(cfg.get("top_bar_linetype") or "DASHED").upper()
    if top_lt not in doc.linetypes:
        top_lt = "Continuous"

    specs = [
        ("CONC_OUTLINE", 7, "Continuous", 25),
        ("CONC_HIDDEN", 8, "DASHED", 13),
        ("REBAR_MAIN", 1, "Continuous", 25),
        ("REBAR_STIRRUP", 4, "Continuous", 20),
        ("REBAR_SEC", 3, "Continuous", 20),
        ("REBAR_DIST", 4, "Continuous", 20),
        ("REBAR_SKIN", 6, "Continuous", 20),
        ("REBAR_TOP_DASH", 4, top_lt, 20),
        ("REBAR_DOT", 1, "Continuous", 20),
        ("PT_DUCT", 6, "DASHED", 25),
        ("REBAR_ARRAY_PATH", 3, "Continuous", 15),
        ("CUT_LINE", 30, "CENTER", 25),
        ("DIM_LINES", 3, "Continuous", 15),
        ("CALLOUTS", 7, "Continuous", 15),
        ("TEXT_NOTE", 7, "Continuous", 15),
        ("BBS_TABLE", 7, "Continuous", 15),
        ("BBS_SHAPE", 1, "Continuous", 18),
        ("TITLE_BLOCK", 7, "Continuous", 25),
    ]
    rebar_layers = {"REBAR_MAIN", "REBAR_STIRRUP", "REBAR_SEC", "REBAR_DIST", "REBAR_SKIN", "REBAR_TOP_DASH", "REBAR_DOT"}
    for name, color, lt, lw in specs:
        lt_use = lt if lt in doc.linetypes else "Continuous"
        if name not in doc.layers:
            lyr = doc.layers.add(name, color=(7 if is_mono else color), linetype=lt_use, lineweight=lw)
        else:
            lyr = doc.layers.get(name)
        if name in rebar_layers:
            apply_layer_color_and_lw(lyr, rebar_role_hex_color(cfg, name), rebar_role_lineweight_mm(cfg, name), monochrome=is_mono)
        elif name == "CONC_OUTLINE":
            lyr.dxf.lineweight = mm_to_dxf_lineweight(conc_lw)
            if is_mono:
                lyr.dxf.color = 7
        elif name == "CALLOUTS":
            co_hex = str(cfg.get("callout_color") or "#1E293B")
            from app.cad_2d_settings import hex_to_rgb
            cr, cg, cb = hex_to_rgb(co_hex)
            if is_mono or (0.299 * cr + 0.587 * cg + 0.114 * cb) < 110.0:
                lyr.dxf.color = 7
                lyr.dxf.discard("true_color")
                lyr.dxf.lineweight = mm_to_dxf_lineweight(0.15)
            else:
                apply_layer_color_and_lw(lyr, co_hex, 0.15, monochrome=False)
        elif name == "DIM_LINES":
            # Dual-background-safe pure ACI 3 (Green) — NEVER dark #0369A1 TrueColor!
            lyr.dxf.color = 7 if is_mono else 3
            lyr.dxf.discard("true_color")
            lyr.dxf.lineweight = mm_to_dxf_lineweight(0.15)
        elif name == "TEXT_NOTE":
            lyr.dxf.color = 7
            lyr.dxf.discard("true_color")
            lyr.dxf.lineweight = mm_to_dxf_lineweight(0.15)
        elif is_mono:
            lyr.dxf.color = 7


def _layer_for_role(role: str, color_role: str = "") -> str:
    cr = str(color_role or "").lower().strip()
    if cr == "pt_tendon":
        return "PT_DUCT"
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
    r = str(role or "").lower()
    if r == "pt_tendon":
        return "PT_DUCT"
    if r in ("tie", "tie_high", "tie_low", "step_hanger", "diamond_tie", "bulb_link", "end_burst", "link", "ped_cage", "cap_grid", "hinge_hoop", "chair_link", "ped_tie", "rad_link", "cap_tie", "jack_mesh"):
        return "REBAR_STIRRUP"
    if r in ("top_bar", "deck_cont", "main_high", "main_low"):
        return "REBAR_TOP_DASH"
    if r in ("deck_tr", "curtailed", "inner_ring", "cb_long", "wall_dist", "dw_dist", "step_u_bar"):
        return "REBAR_SEC"
    if r in ("skin", "haunch", "cb_loop", "curb_diag"):
        return "REBAR_SKIN"
    return "REBAR_MAIN"


def _add_text(
    msp: Any,
    txt: str,
    x: float,
    y: float,
    h: float,
    layer: str,
    align: Any = TextEntityAlignment.LEFT,
    rot: float = 0.0,
) -> None:
    ent = msp.add_text(str(txt), dxfattribs={"layer": layer, "height": float(h), "rotation": float(rot)})
    ent.set_placement((float(x), float(y)), align=align)


def _draw_is2502_array_path(
    msp: Any,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    xt: float,
    yt: float,
    label_txt: str,
    bar_layer: str,
    placed_labels: list[tuple[float, float]],
    text_h: float = 1.75,
) -> None:
    """Draw authentic IS:2502/SP:34 bar array path: extent line + end ticks + filled `<--->` arrows + solid dot `●` + label."""
    dxp, dyp = x1 - x0, y1 - y0
    lp = math.hypot(dxp, dyp)
    if lp < 2.0:
        return
    ux, uy = dxp / lp, dyp / lp
    nx, ny = -uy, ux

    # 1. Distribution extent line on REBAR_ARRAY_PATH (ACI 3 Green, const_width=0)
    msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": "REBAR_ARRAY_PATH"})
    # 2. Perpendicular boundary ticks at both ends
    tk = 1.65
    msp.add_line((x0 - nx * tk, y0 - ny * tk), (x0 + nx * tk, y0 + ny * tk), dxfattribs={"layer": "REBAR_ARRAY_PATH"})
    msp.add_line((x1 - nx * tk, y1 - ny * tk), (x1 + nx * tk, y1 + ny * tk), dxfattribs={"layer": "REBAR_ARRAY_PATH"})
    # 3. Crisp filled outward arrowheads `<--->` at both ends (BYLAYER color=256)
    al = min(2.3, 0.30 * lp)
    aw = 0.44
    tri0 = [
        (x0, y0),
        (x0 + ux * al + nx * aw, y0 + uy * al + ny * aw),
        (x0 + ux * al - nx * aw, y0 + uy * al - ny * aw),
        (x0 + ux * al - nx * aw, y0 + uy * al - ny * aw),
    ]
    tri1 = [
        (x1, y1),
        (x1 - ux * al + nx * aw, y1 - uy * al + ny * aw),
        (x1 - ux * al - nx * aw, y1 - uy * al - ny * aw),
        (x1 - ux * al - nx * aw, y1 - uy * al - ny * aw),
    ]
    msp.add_solid(tri0, dxfattribs={"layer": "REBAR_ARRAY_PATH", "color": 256})
    msp.add_solid(tri1, dxfattribs={"layer": "REBAR_ARRAY_PATH", "color": 256})

    # 4. Solid filled dot `●` on representative bar crossing `(xt, yt)` (crisp r=0.46) + thin ring
    r_dot = 0.46
    hr_dot = 0.5 * r_dot
    msp.add_lwpolyline(
        [(xt - hr_dot, yt, r_dot, r_dot, 1.0), (xt + hr_dot, yt, r_dot, r_dot, 1.0)],
        format="xyseb",
        close=True,
        dxfattribs={"layer": bar_layer},
    )
    msp.add_circle((xt, yt), 0.95, dxfattribs={"layer": "CALLOUTS"})

    # 5. Non-overlapping readable label on TEXT_NOTE (ACI 7) for BOTH horizontal & vertical paths!
    lbl_clean = str(label_txt or "").strip()
    if not lbl_clean or lp < 12.0:
        return
    is_horiz = abs(dxp) >= abs(dyp)
    mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    if is_horiz:
        cand_offsets = [(0.0, 1.8), (0.0, -3.2), (0.18 * lp, 1.8), (-0.18 * lp, 1.8)]
        for ox, oy in cand_offsets:
            lx, ly = mx + ox, my + oy
            if all(abs(lx - px) >= 16.0 or abs(ly - py) >= 3.6 for px, py in placed_labels):
                placed_labels.append((lx, ly))
                _add_text(msp, lbl_clean[:24], lx, ly, text_h, "TEXT_NOTE", TextEntityAlignment.CENTER, rot=0.0)
                return
    else:
        cand_offsets = [(-2.2, 0.0), (2.2, 0.0), (-2.2, 0.18 * lp), (-2.2, -0.18 * lp)]
        for ox, oy in cand_offsets:
            lx, ly = mx + ox, my + oy
            if all(abs(lx - px) >= 4.2 or abs(ly - py) >= 14.0 for px, py in placed_labels):
                placed_labels.append((lx, ly))
                _add_text(msp, lbl_clean[:20], lx, ly, text_h, "TEXT_NOTE", TextEntityAlignment.MIDDLE_CENTER, rot=90.0)
                return


def _draw_dim_h(msp: Any, x1: float, x2: float, y_ref: float, side: str, tier: int, lbl: str, cad_settings: dict[str, Any] | None = None) -> None:
    if abs(x2 - x1) < 3.0:
        return
    from app.cad_2d_settings import resolve_cad_2d_settings

    cfg = resolve_cad_2d_settings(cad_settings)
    is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"
    t_sc = float(cfg.get("dim_text_scale") or 1.0)
    a_sc = float(cfg.get("dim_arrow_scale") or 0.85)
    e_sc = float(cfg.get("dim_ext_scale") or 1.0)
    d_col = 7 if is_mono else 3
    t_col = 7
    d_style = str(cfg.get("dim_arrow_style") or "narrow_arrow").lower()
    sgn = -1.0 if side == "bot" else 1.0
    off = 9.0 + (max(1, int(tier)) - 1) * 9.5
    yd = y_ref + sgn * off
    ov: dict[str, Any] = {
        "dimtxt": 2.2 * t_sc,
        "dimasz": 1.5 * a_sc,
        "dimexe": 1.15 * e_sc,
        "dimexo": 1.15 * e_sc,
        "dimgap": 0.85 * t_sc,
        "dimtad": 1 if str(cfg.get("dim_text_pos") or "above") == "above" else 0,
        "dimclrd": d_col,
        "dimclre": d_col,
        "dimclrt": t_col,
    }
    if d_style == "arch_tick":
        ov["dimtsz"] = 0.9 * a_sc
    dim = msp.add_linear_dim(
        base=(0.5 * (x1 + x2), yd),
        p1=(x1, y_ref),
        p2=(x2, y_ref),
        angle=0.0,
        text=str(lbl),
        override=ov,
        dxfattribs={"layer": "DIM_LINES"},
    )
    dim.render()


def _draw_dim_v(msp: Any, y1: float, y2: float, x_ref: float, side: str, tier: int, lbl: str, cad_settings: dict[str, Any] | None = None) -> None:
    if abs(y2 - y1) < 3.0:
        return
    from app.cad_2d_settings import resolve_cad_2d_settings

    cfg = resolve_cad_2d_settings(cad_settings)
    is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"
    t_sc = float(cfg.get("dim_text_scale") or 1.0)
    a_sc = float(cfg.get("dim_arrow_scale") or 0.85)
    e_sc = float(cfg.get("dim_ext_scale") or 1.0)
    d_col = 7 if is_mono else 3
    t_col = 7
    d_style = str(cfg.get("dim_arrow_style") or "narrow_arrow").lower()
    sgn = 1.0 if side == "right" else -1.0
    off = 10.0 + (max(1, int(tier)) - 1) * 10.5
    xd = x_ref + sgn * off
    ov: dict[str, Any] = {
        "dimtxt": 2.2 * t_sc,
        "dimasz": 1.5 * a_sc,
        "dimexe": 1.15 * e_sc,
        "dimexo": 1.15 * e_sc,
        "dimgap": 0.85 * t_sc,
        "dimtad": 1 if str(cfg.get("dim_text_pos") or "above") == "above" else 0,
        "dimclrd": d_col,
        "dimclre": d_col,
        "dimclrt": t_col,
    }
    if d_style == "arch_tick":
        ov["dimtsz"] = 0.9 * a_sc
    dim = msp.add_linear_dim(
        base=(xd, 0.5 * (y1 + y2)),
        p1=(x_ref, y1),
        p2=(x_ref, y2),
        angle=90.0,
        text=str(lbl),
        override=ov,
        dxfattribs={"layer": "DIM_LINES"},
    )
    dim.render()


def _draw_2d_callout_tip(
    msp: Any,
    tip_pt: tuple[float, float],
    from_pt: tuple[float, float],
    cad_settings: dict[str, Any],
    layer: str = "CALLOUTS",
) -> None:
    """Draw sleek narrow closed-filled CAD arrowhead on Rebar Studio 2D DXF callout leaders (K-94)."""
    tip_style = str(cad_settings.get("callout_leader_tip") or "narrow_arrow").lower()
    if tip_style == "none":
        return
    tx, ty = float(tip_pt[0]), float(tip_pt[1])
    fx, fy = float(from_pt[0]), float(from_pt[1])
    dx, dy = fx - tx, fy - ty
    dist = math.hypot(dx, dy)
    ux, uy = (1.0, 0.0) if dist < 1e-4 else (dx / dist, dy / dist)
    px, py = -uy, ux
    len_sc = float(cad_settings.get("callout_arrow_length_scale") or 1.0)
    aspect = float(cad_settings.get("callout_arrow_aspect") or 0.20)
    arr_len = max(1.4, 2.8 * len_sc)
    half_w = max(0.32, arr_len * aspect)
    if tip_style == "micro_dot":
        msp.add_circle((tx, ty), max(0.45, 0.65 * len_sc), dxfattribs={"layer": layer})
        return
    if tip_style == "arch_tick":
        tl = arr_len * 0.42
        c45 = 0.7071
        rx, ry = ux * c45 - uy * c45, ux * c45 + uy * c45
        msp.add_line((tx - rx * tl, ty - ry * tl), (tx + rx * tl, ty + ry * tl), dxfattribs={"layer": layer})
        return
    b1 = (tx + ux * arr_len + px * half_w, ty + uy * arr_len + py * half_w)
    b2 = (tx + ux * arr_len - px * half_w, ty + uy * arr_len - py * half_w)
    if tip_style == "open_arrow":
        msp.add_lwpolyline([b1, (tx, ty), b2], dxfattribs={"layer": layer})
        return
    try:
        msp.add_solid([(tx, ty), b1, b2], dxfattribs={"layer": layer})
    except Exception:
        pass
    msp.add_lwpolyline([(tx, ty), b1, b2], close=True, dxfattribs={"layer": layer})


def _draw_bbs_shape_sketch(msp: Any, shape_str: str, x0: float, y0: float, w: float, h: float) -> None:
    """Draw a vector IS:2502 bent-bar shape sketch on layer `BBS_SHAPE` inside a BBS row cell."""
    sh = str(shape_str or "00")
    mx, my = x0 + 0.5 * w, y0 + 0.5 * h
    xl, xr = x0 + 3.0, x0 + w - 3.0
    yb, yt = y0 + 2.2, y0 + h - 2.2
    if "PT" in sh.upper() or "PARABOL" in sh.upper():
        pts = [(xl + (xr - xl) * (i / 10.0), yt - (yt - yb) * (1.0 - (2.0 * (i / 10.0) - 1.0) ** 2)) for i in range(11)]
    elif "51" in sh:
        pts = [(xr - 2.2, yt - 2.2), (xr, yt), (xl, yt), (xl, yb), (xr, yb), (xr, yt - 1.2), (xr - 2.6, yt - 1.8)]
    elif "77" in sh:
        pts = [(xl + (xr - xl) * (i / 12.0), my + (0.36 * h) * math.sin(i * 1.4)) for i in range(13)]
    elif "41" in sh:
        dx = (xr - xl) * 0.22
        pts = [(xl, yt), (xl + dx, yt), (xl + 1.8 * dx, yb), (xr - 1.8 * dx, yb), (xr - dx, yt), (xr, yt)]
    elif "21" in sh:
        pts = [(xl, yt), (xl, yb), (xr, yb), (xr, yt)]
    elif "11" in sh:
        pts = [(xl, yt), (xl, yb), (xr, yb)]
    elif "31" in sh:
        pts = [(xl + 2.2, yb + 1.8), (xl, my), (xr, my), (xr - 2.2, yt - 1.8)]
    else:
        pts = [(xl, my), (xr, my)]
    msp.add_lwpolyline(pts, dxfattribs={"layer": "BBS_SHAPE"})


def _draw_panel_dxf(
    msp: Any,
    panel_spec: dict[str, Any],
    box: tuple[float, float, float, float],
    draw_cb: Any,
    show_cut_b: bool = False,
) -> None:
    bx, by, bw, bh = box
    pad_l, pad_r, pad_t, pad_b = 34.0, 62.0, 24.0, 26.0
    inner_w = max(40.0, bw - pad_l - pad_r)
    inner_h = max(40.0, bh - pad_t - pad_b)

    # Panel border + header strip
    msp.add_lwpolyline([(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)], close=True, dxfattribs={"layer": "TITLE_BLOCK"})
    msp.add_line((bx, by + bh - 10.0), (bx + bw, by + bh - 10.0), dxfattribs={"layer": "TITLE_BLOCK"})

    all_pts = [pt for pl in (panel_spec.get("outlines") or []) for pt in pl] + [pt for pl in (panel_spec.get("dashed") or []) for pt in pl]
    if all_pts:
        min_u = min(pt[0] for pt in all_pts)
        max_u = max(pt[0] for pt in all_pts)
        min_v = min(pt[1] for pt in all_pts)
        max_v = max(pt[1] for pt in all_pts)
    else:
        min_u, max_u, min_v, max_v = -1000.0, 1000.0, 0.0, 1000.0

    span_u = max(100.0, max_u - min_u)
    span_v = max(100.0, max_v - min_v)
    sc = min(inner_w / span_u, inner_h / span_v)
    cx_mm, cy_mm = 0.5 * (min_u + max_u), 0.5 * (min_v + max_v)
    cx_p = bx + pad_l + 0.5 * inner_w
    cy_p = by + pad_b + 0.5 * inner_h

    def tx(u: float) -> float:
        return cx_p + (float(u) - cx_mm) * sc

    def ty(v: float) -> float:
        return cy_p + (float(v) - cy_mm) * sc

    scale_den = max(1, int(round(1.0 / max(1e-6, sc))))
    _add_text(msp, panel_spec.get("title", "VIEW"), bx + 4.0, by + bh - 6.8, 3.2, "TITLE_BLOCK", TextEntityAlignment.LEFT)
    _add_text(msp, f"SCALE 1:{scale_den} (mm)", bx + bw - 4.0, by + bh - 6.8, 2.5, "DIM_LINES", TextEntityAlignment.RIGHT)

    # Concrete outlines + voids + hidden dashed lines
    for pl in panel_spec.get("outlines") or []:
        pts_p = [(tx(u), ty(v)) for u, v in pl]
        msp.add_lwpolyline(pts_p, close=True, dxfattribs={"layer": "CONC_OUTLINE"})
    for pl in panel_spec.get("voids") or []:
        pts_p = [(tx(u), ty(v)) for u, v in pl]
        msp.add_lwpolyline(pts_p, close=True, dxfattribs={"layer": "CONC_OUTLINE"})
    for pl in panel_spec.get("dashed") or []:
        pts_p = [(tx(u), ty(v)) for u, v in pl]
        msp.add_lwpolyline(pts_p, close=(len(pts_p) > 2), dxfattribs={"layer": "CONC_HIDDEN"})
    for bl in panel_spec.get("breakLinesH") or []:
        x0_b, x1_b, y_b = tx(bl["u0"]), tx(bl["u1"]), ty(bl["v"])
        xm_b = 0.5 * (x0_b + x1_b)
        dx_b = max(1.6, min(4.2, abs(x1_b - x0_b) * 0.18))
        amp_b = 2.0
        zz_pts = [
            (x0_b - 2.2, y_b), (xm_b - dx_b, y_b),
            (xm_b - 0.35 * dx_b, y_b + amp_b), (xm_b + 0.35 * dx_b, y_b - amp_b),
            (xm_b + dx_b, y_b), (x1_b + 2.2, y_b),
        ]
        msp.add_lwpolyline(zz_pts, dxfattribs={"layer": "CONC_OUTLINE"})

    # Callback draws bars, array paths, section dots/lines, callouts, zoned dim chain
    draw_cb({"tx": tx, "ty": ty, "sc": sc, "minU": min_u, "maxU": max_u, "minV": min_v, "maxV": max_v, "bx": bx, "by": by, "bw": bw, "bh": bh, "padR": pad_r})

    # Concrete Dimensions
    cad_cfg_p = panel_spec.get("_cad_settings")
    for d in panel_spec.get("dimsH") or []:
        _draw_dim_h(msp, tx(d["a"]), tx(d["b"]), ty(d["v"]), d.get("side", "top"), d.get("tier", 1), d["lbl"], cad_settings=cad_cfg_p)
    for d in panel_spec.get("dimsV") or []:
        _draw_dim_v(msp, ty(d["a"]), ty(d["b"]), tx(d["u"]), d.get("side", "left"), d.get("tier", 1), d["lbl"], cad_settings=cad_cfg_p)

    # Section Cut Lines A-A & B-B
    for cut_key, active in (("cutA", True), ("cutB", show_cut_b)):
        cut = panel_spec.get(cut_key)
        if not cut or not active:
            continue
        lbl = str(cut.get("lbl") or "A")
        if cut.get("horiz"):
            yc = ty(cut["v"])
            x_l, x_r = tx(min_u) - 7.0, tx(max_u) + 7.0
            msp.add_line((x_l, yc), (x_r, yc), dxfattribs={"layer": "CUT_LINE"})
            for cx_b in (x_l - 3.5, x_r + 3.5):
                msp.add_circle((cx_b, yc), 3.0, dxfattribs={"layer": "CUT_LINE"})
                _add_text(msp, lbl, cx_b, yc - 1.0, 2.5, "CUT_LINE", TextEntityAlignment.CENTER)
        else:
            xc = tx(cut["u"])
            y_t, y_b = ty(max_v) + 6.0, ty(min_v) - 6.0
            msp.add_line((xc, y_b), (xc, y_t), dxfattribs={"layer": "CUT_LINE"})
            for cy_b in (y_t + 3.5, y_b - 3.5):
                msp.add_circle((xc, cy_b), 3.0, dxfattribs={"layer": "CUT_LINE"})
                _add_text(msp, lbl, xc, cy_b - 1.0, 2.5, "CUT_LINE", TextEntityAlignment.CENTER)


def emit_component_2d_views_to_msp(
    msp: Any,
    doc: Any,
    model: dict[str, Any],
    origin_xy: tuple[float, float] = (0.0, 0.0),
    sheet_w: float = 841.0,
    sheet_h: float = 594.0,
    include_bbs_and_title: bool = True,
) -> dict[str, Any]:
    """Emit ALL live 3D-synced 2D Views (Plan + Elevation + Sec A-A + auto Sec B-B + Dims + BBS) into `msp`.

    Reusable both by Studio `POST /api/rebar-studio/export-dxf` AND Stage-3 Final 2D Bridge Drawing sheets!
    """
    from app.cad_2d_settings import resolve_cad_2d_settings

    cad_cfg = resolve_cad_2d_settings(model.get("cad_settings") if isinstance(model.get("cad_settings"), dict) else None)
    _ensure_2d_gfc_layers(doc, cad_cfg)
    ox, oy = float(origin_xy[0]), float(origin_xy[1])
    vs = model["viewSpecs"]
    for _vk in ("plan", "elevation", "secA", "secB"):
        if isinstance(vs.get(_vk), dict):
            vs[_vk]["_cad_settings"] = cad_cfg
    show_sec_b = bool(model["changeInfo"]["hasChange"])

    # Outer A1 sheet frame & header
    if include_bbs_and_title:
        msp.add_lwpolyline([(ox, oy), (ox + sheet_w, oy), (ox + sheet_w, oy + sheet_h), (ox, oy + sheet_h)], close=True, dxfattribs={"layer": "TITLE_BLOCK"})
        msp.add_lwpolyline([(ox + 8, oy + 8), (ox + sheet_w - 8, oy + 8), (ox + sheet_w - 8, oy + sheet_h - 8), (ox + 8, oy + sheet_h - 8)], close=True, dxfattribs={"layer": "TITLE_BLOCK"})

    m_pad = 12.0 if include_bbs_and_title else 0.0
    bbs_w = 215.0 if include_bbs_and_title else 0.0
    hdr_h = 22.0 if include_bbs_and_title else 0.0
    foot_h = 24.0 if include_bbs_and_title else 0.0

    draw_x = ox + m_pad
    draw_y = oy + m_pad + foot_h
    draw_w = sheet_w - 2.0 * m_pad - bbs_w - (8.0 if include_bbs_and_title else 0.0)
    draw_h = sheet_h - 2.0 * m_pad - hdr_h - foot_h

    if include_bbs_and_title:
        hy = oy + sheet_h - m_pad - hdr_h
        msp.add_lwpolyline([(draw_x, hy), (ox + sheet_w - m_pad, hy), (ox + sheet_w - m_pad, oy + sheet_h - m_pad), (draw_x, oy + sheet_h - m_pad)], close=True, dxfattribs={"layer": "TITLE_BLOCK"})
        _add_text(msp, f"{vs['title']} — 3D-SYNCED 2D MULTI-VIEW GFC DRAWING", draw_x + 5.0, hy + 13.0, 5.0, "TITLE_BLOCK")
        _add_text(
            msp,
            f"ALL DIMS IN mm | COVER={_fmt_mm(model['cover_mm'])} mm | {model['concreteGrade']}/{model['steelGrade']} | TEMPLATE: {model['templateName'][:48]} | MODE: {'SINGLE BAR + ARRAY PATH (IS:2502)' if model['singleBarMode'] else 'FULL ARRAY'}",
            draw_x + 5.0, hy + 4.5, 2.8, "TEXT_NOTE",
        )
        _add_text(msp, f"STEEL: {model['total_steel_kg']:.1f} kg | CONC: {model['concrete_m3']:.2f} m3", ox + sheet_w - m_pad - 5.0, hy + 12.0, 3.6, "TITLE_BLOCK", TextEntityAlignment.RIGHT)

    gap = 8.0
    pw = 0.5 * (draw_w - gap)
    ph = 0.5 * (draw_h - gap)
    y_bot_row = draw_y
    y_top_row = draw_y + ph + gap

    def _emit_plan_or_elev(bars: list[dict[str, Any]], vspec: dict[str, Any]):
        def _cb(ctx: dict[str, Any]) -> None:
            tx, ty = ctx["tx"], ctx["ty"]
            for item in bars:
                lyr = _layer_for_role(item["role"])
                for r_idx, pts in enumerate(item["repBars"]):
                    if len(pts) < 2:
                        continue
                    pts_p = [(tx(u), ty(v)) for u, v in pts]
                    msp.add_lwpolyline(pts_p, dxfattribs={"layer": lyr if r_idx == 0 else "REBAR_ARRAY_PATH"})

            h_band = 0
            v_band = 0
            placed_ap_labels: list[tuple[float, float]] = []
            right_x = ctx["bx"] + ctx["bw"] - ctx["padR"] + 4.0
            for idx, item in enumerate(bars):
                ap = item.get("arrayPath")
                if ap and "p0" in ap and "p1" in ap:
                    x0, y0 = tx(ap["p0"][0]), ty(ap["p0"][1])
                    x1, y1 = tx(ap["p1"][0]), ty(ap["p1"][1])
                    xt, yt = tx(ap["tickPt"][0]), ty(ap["tickPt"][1])
                    is_horiz = abs(x1 - x0) >= abs(y1 - y0)
                    if is_horiz:
                        shift = ((h_band % 5) - 2.0) * 5.2
                        y0 += shift
                        y1 += shift
                        yt += shift
                        h_band += 1
                    else:
                        shift = ((v_band % 4) - 1.5) * 5.8
                        x0 += shift
                        x1 += shift
                        xt += shift
                        v_band += 1
                    span_tag = f" L={ap['lenMm']}" if ap.get("lenMm", 0) > 0 else ""
                    ap_lbl = f"[{item['mark']}]{span_tag}"
                    _draw_is2502_array_path(
                        msp,
                        x0, y0, x1, y1,
                        xt, yt,
                        ap_lbl,
                        _layer_for_role(item["role"]),
                        placed_ap_labels,
                        text_h=1.75,
                    )

                ly = ctx["by"] + ctx["bh"] - 19.0 - idx * 9.8
                if ly > ctx["by"] + 7.0:
                    # Circled Bar Mark Callout + Sleek Narrow Arrowhead pointing to representative bar (K-99!)
                    bub_r_p = 3.1 * float(cad_cfg.get("callout_bubble_scale") or 0.88)
                    txt_sc_p = float(cad_cfg.get("callout_text_scale") or 0.95)
                    shelf_xp = right_x + 2.0
                    rep0 = (item.get("repBars") or [[]])[0]
                    if rep0:
                        rpt_p = max(rep0, key=lambda q: q[0])
                        ax_p, ay_p = tx(rpt_p[0]), ty(rpt_p[1])
                        pts_lp = [(ax_p, ay_p), (shelf_xp - 3.5, ly), (shelf_xp, ly)]
                        msp.add_lwpolyline(pts_lp, dxfattribs={"layer": "CALLOUTS"})
                        _draw_2d_callout_tip(msp, (ax_p, ay_p), (shelf_xp - 3.5, ly), cad_cfg, layer="CALLOUTS")
                    co_lyr = "PT_DUCT" if str(item.get("role") or "").lower() == "pt_tendon" else "CALLOUTS"
                    msp.add_circle((shelf_xp + bub_r_p, ly), bub_r_p, dxfattribs={"layer": co_lyr})
                    _add_text(msp, str(item["mark"])[:4], shelf_xp + bub_r_p, ly - 0.85 * txt_sc_p, 1.9 * txt_sc_p, co_lyr, TextEntityAlignment.CENTER)
                    lbl_body = item["label"].split(":", 1)[-1].strip() if ":" in item["label"] else item["label"]
                    _add_text(msp, lbl_body[:20], shelf_xp + 2.0 * bub_r_p + 1.6, ly - 0.85 * txt_sc_p, 1.9 * txt_sc_p, "CALLOUTS")

            # 3-Zone Stirrup Dimension Chain on Elevation
            z_len = float(vspec.get("zonedAxisLen") or 0.0)
            if z_len > 0.0:
                z_grp = next((b for b in bars if (b.get("arrayPath") or {}).get("isZoned")), None)
                if z_grp:
                    gp = z_grp["arrayPath"]["gapSpec"]
                    er = _clamp(float(gp.get("end_zone_ratio") or 0.24), 0.15, 0.40)
                    u0 = float(vspec.get("zonedU0", -0.5 * z_len))
                    zl = er * z_len
                    ml = z_len - 2.0 * zl
                    eg = int(round(float(gp.get("end_gap_mm") or 100)))
                    mg = int(round(float(gp.get("mid_gap_mm") or 175)))
                    z_tier = 2 if any(d.get("side") == "bot" for d in (vspec.get("dimsH") or [])) else 1
                    _draw_dim_h(msp, tx(u0), tx(u0 + zl), ty(ctx["minV"]), "bot", z_tier, f"END {_fmt_mm(zl)} (@{eg})")
                    _draw_dim_h(msp, tx(u0 + zl), tx(u0 + zl + ml), ty(ctx["minV"]), "bot", z_tier, f"MID {_fmt_mm(ml)} (@{mg})")
                    _draw_dim_h(msp, tx(u0 + zl + ml), tx(u0 + z_len), ty(ctx["minV"]), "bot", z_tier, f"END {_fmt_mm(zl)} (@{eg})")

            if not bars:
                _add_text(msp, "NO REINFORCEMENT BARS (0 LAYERS)", ctx["bx"] + 0.42 * ctx["bw"], ctx["by"] + 0.48 * ctx["bh"], 3.0, "TEXT_NOTE", TextEntityAlignment.CENTER)
        return _cb

    def _emit_section(sec_data: dict[str, Any]):
        def _cb(ctx: dict[str, Any]) -> None:
            tx, ty, sc = ctx["tx"], ctx["ty"], ctx["sc"]
            dot_mode = str(cad_cfg.get("bar_dot_mode") or "constant").lower()
            dot_scale = float(cad_cfg.get("bar_dot_scale") or 1.0)
            dot_paper = float(cad_cfg.get("bar_dot_paper_mm") or 0.62)
            dot_fill = str(cad_cfg.get("bar_dot_fill") or "solid").lower()
            dot_col_mode = str(cad_cfg.get("bar_dot_color_mode") or "by_role").lower()
            bub_scale = float(cad_cfg.get("callout_bubble_scale") or 0.88)
            txt_scale = float(cad_cfg.get("callout_text_scale") or 0.95)
            bub_shape = str(cad_cfg.get("callout_bubble_shape") or "circle").lower()

            for ln in sec_data.get("lines") or []:
                pts = ln.get("pts") or []
                if len(pts) >= 2:
                    msp.add_lwpolyline([(tx(u), ty(v)) for u, v in pts], dxfattribs={"layer": _layer_for_role(ln["role"])})
            dots_by_mark: dict[str, list[tuple[float, float, str]]] = {}
            for d in sec_data.get("dots") or []:
                cx_d, cy_d = tx(d["u"]), ty(d["v"])
                if str(d.get("role") or "").lower() == "pt_tendon":
                    r_pt = _clamp(1.25 * dot_scale, 1.10, 1.60)
                    msp.add_circle((cx_d, cy_d), r_pt, dxfattribs={"layer": "PT_DUCT"})
                    msp.add_circle((cx_d, cy_d), r_pt * 0.52, dxfattribs={"layer": "PT_DUCT"})
                    continue
                if dot_mode == "proportional":
                    r_p = _clamp(0.5 * float(d["dia"]) * sc * dot_scale, 0.28, 0.50)
                else:
                    r_p = _clamp(0.5 * dot_paper * dot_scale, 0.28, 0.50)
                d_lyr = _layer_for_role(d["role"]) if dot_col_mode == "by_role" else "REBAR_DOT"
                msp.add_circle((cx_d, cy_d), r_p, dxfattribs={"layer": d_lyr})
                if dot_fill != "hollow":
                    # Authentic AutoCAD solid DONUT polyline (clean 0.56-1.00 mm dia, zero HATCH entities!)
                    hr = 0.5 * r_p
                    msp.add_lwpolyline(
                        [(cx_d - hr, cy_d, r_p, r_p, 1.0), (cx_d + hr, cy_d, r_p, r_p, 1.0)],
                        format="xyseb",
                        close=True,
                        dxfattribs={"layer": d_lyr},
                    )
                dots_by_mark.setdefault(str(d.get("mark") or ""), []).append((cx_d, cy_d, d_lyr))

            # IS:2502 Bar Array Distribution Paths inside Cross-Sections for slab/mat/wall/pier cut-bar rows!
            sec_placed_lbls: list[tuple[float, float]] = []
            sec_h_idx = 0
            sec_v_idx = 0
            cx_mid_sec = 0.5 * (tx(ctx["minU"]) + tx(ctx["maxU"]))
            cy_mid_sec = 0.5 * (ty(ctx["minV"]) + ty(ctx["maxV"]))
            for mk_s, pts_s in dots_by_mark.items():
                if len(pts_s) < 2:
                    continue
                xs_s = [q[0] for q in pts_s]
                ys_s = [q[1] for q in pts_s]
                span_x = max(xs_s) - min(xs_s)
                span_y = max(ys_s) - min(ys_s)
                bar_lyr_s = pts_s[0][2]
                m_info = (sec_data.get("byMark") or {}).get(mk_s) or {}
                gap_s = str(m_info.get("gap_label") or "").strip()
                lbl_s = f"[{mk_s}] {gap_s}".strip() if gap_s else f"[{mk_s}]"
                if span_x >= 10.0 and (span_y <= 4.0 or span_x >= 2.2 * span_y):
                    # Group horizontal row (take primary row with max horizontal span if 2 faces exist)
                    y_bins: dict[int, list[tuple[float, float]]] = {}
                    for px_d, py_d, _ in pts_s:
                        y_bins.setdefault(int(round(py_d / 3.0)), []).append((px_d, py_d))
                    best_row = max(y_bins.values(), key=lambda r: (max(q[0] for q in r) - min(q[0] for q in r), len(r)))
                    if len(best_row) >= 2:
                        row_sorted = sorted(best_row, key=lambda q: q[0])
                        rx0, rx1 = row_sorted[0][0], row_sorted[-1][0]
                        if (rx1 - rx0) >= 10.0:
                            ry_avg = sum(q[1] for q in row_sorted) / len(row_sorted)
                            sgn_y = 1.0 if ry_avg >= cy_mid_sec else -1.0
                            ry_off = ry_avg + sgn_y * (3.2 + (sec_h_idx % 3) * 3.4)
                            rep_x = row_sorted[len(row_sorted) // 2][0]
                            sec_h_idx += 1
                            _draw_is2502_array_path(msp, rx0, ry_off, rx1, ry_off, rep_x, ry_off, lbl_s, bar_lyr_s, sec_placed_lbls, text_h=1.55)
                elif span_y >= 10.0 and (span_x <= 4.0 or span_y >= 2.2 * span_x):
                    x_bins: dict[int, list[tuple[float, float]]] = {}
                    for px_d, py_d, _ in pts_s:
                        x_bins.setdefault(int(round(px_d / 3.0)), []).append((px_d, py_d))
                    best_col = max(x_bins.values(), key=lambda c: (max(q[1] for q in c) - min(q[1] for q in c), len(c)))
                    if len(best_col) >= 2:
                        col_sorted = sorted(best_col, key=lambda q: q[1])
                        cy0, cy1 = col_sorted[0][1], col_sorted[-1][1]
                        if (cy1 - cy0) >= 10.0:
                            rx_avg = sum(q[0] for q in col_sorted) / len(col_sorted)
                            sgn_x = 1.0 if rx_avg >= cx_mid_sec else -1.0
                            rx_off = rx_avg + sgn_x * (3.2 + (sec_v_idx % 3) * 3.6)
                            rep_y = col_sorted[len(col_sorted) // 2][1]
                            sec_v_idx += 1
                            _draw_is2502_array_path(msp, rx_off, cy0, rx_off, cy1, rx_off, rep_y, lbl_s, bar_lyr_s, sec_placed_lbls, text_h=1.55)

            marks = sorted((sec_data.get("byMark") or {}).values(), key=lambda m: -float(m["avgV"]))
            shelf_x = ctx["bx"] + ctx["bw"] - ctx["padR"] + 6.0
            bub_r = 3.4 * bub_scale
            for idx, m in enumerate(marks[:12]):
                sy = ctx["by"] + ctx["bh"] - 19.0 - idx * 10.5
                if sy < ctx["by"] + 8.0:
                    break
                ax, ay = tx(m["anchor"][0]), ty(m["anchor"][1])
                pts_ldr = [(ax, ay), (shelf_x - 4.0, sy), (shelf_x, sy)]
                msp.add_lwpolyline(pts_ldr, dxfattribs={"layer": "CALLOUTS"})
                try:
                    msp.add_leader(pts_ldr, override={"dimasz": 0.0}, dxfattribs={"layer": "CALLOUTS"})
                except Exception:
                    pass
                _draw_2d_callout_tip(msp, (ax, ay), (shelf_x - 4.0, sy), cad_cfg, layer="CALLOUTS")
                pt_m = str(m.get("pt_spec_label") or "")
                dia_txt = pt_m if pt_m else (f"T{int(m['dia_mm'])}+T{int(m['alt_dia_mm'])}" if m["alt_dia_mm"] > 0 else f"T{int(m['dia_mm'])}")
                info = f"{dia_txt} ({m['dotCount']} cut)" if m["dotCount"] > 0 else f"{dia_txt} {m['gap_label']}"
                if bub_shape == "hexagon":
                    hpts = [(shelf_x + bub_r + bub_r * 1.08 * math.cos(k * math.pi / 3.0), sy + bub_r * 1.08 * math.sin(k * math.pi / 3.0)) for k in range(6)]
                    msp.add_lwpolyline(hpts, close=True, dxfattribs={"layer": "CALLOUTS"})
                    _add_text(msp, m["mark"], shelf_x + bub_r, sy - 0.9 * txt_scale, 2.0 * txt_scale, "CALLOUTS", TextEntityAlignment.CENTER)
                    _add_text(msp, info[:19], shelf_x + 2.0 * bub_r + 1.8, sy - 0.9 * txt_scale, 2.0 * txt_scale, "CALLOUTS")
                elif bub_shape == "none":
                    _add_text(msp, f"[{m['mark']}] {info}"[:24], shelf_x + 1.4, sy - 0.9 * txt_scale, 2.0 * txt_scale, "CALLOUTS")
                else:
                    msp.add_circle((shelf_x + bub_r, sy), bub_r, dxfattribs={"layer": "CALLOUTS"})
                    _add_text(msp, m["mark"], shelf_x + bub_r, sy - 0.9 * txt_scale, 2.0 * txt_scale, "CALLOUTS", TextEntityAlignment.CENTER)
                    _add_text(msp, info[:19], shelf_x + 2.0 * bub_r + 1.8, sy - 0.9 * txt_scale, 2.0 * txt_scale, "CALLOUTS")
            if not marks:
                _add_text(msp, "0 BARS AT THIS SECTION", ctx["bx"] + 0.42 * ctx["bw"], ctx["by"] + 0.48 * ctx["bh"], 3.0, "TEXT_NOTE", TextEntityAlignment.CENTER)
        return _cb

    # Draw 4 views (2×2 Grid: Top=Plan+Elevation, Bottom=Section A-A + Auto Section B-B)
    _draw_panel_dxf(msp, vs["plan"], (draw_x, y_top_row, pw, ph), _emit_plan_or_elev(model["planBars"], vs["plan"]), show_cut_b=show_sec_b)
    _draw_panel_dxf(msp, vs["elevation"], (draw_x + pw + gap, y_top_row, pw, ph), _emit_plan_or_elev(model["elevBars"], vs["elevation"]), show_cut_b=show_sec_b)
    _draw_panel_dxf(msp, vs["secA"], (draw_x, y_bot_row, pw if show_sec_b else draw_w, ph), _emit_section(model["secAData"]), show_cut_b=False)
    if show_sec_b:
        _draw_panel_dxf(msp, vs["secB"], (draw_x + pw + gap, y_bot_row, pw, ph), _emit_section(model["secBData"]), show_cut_b=False)

    if include_bbs_and_title:
        # Bottom Notes & Change Summary Bar
        msp.add_lwpolyline([(draw_x, oy + m_pad), (draw_x + draw_w, oy + m_pad), (draw_x + draw_w, oy + m_pad + foot_h - 4.0), (draw_x, oy + m_pad + foot_h - 4.0)], close=True, dxfattribs={"layer": "TITLE_BLOCK"})
        ch_txt = (
            f"SECTION B-B AUTO-SHOWN: {' | '.join(model['changeInfo']['reasons'])}"
            if show_sec_b
            else "UNIFORM BAR ARRANGEMENT ALONG FULL LENGTH — SECTION A-A APPLIES THROUGHOUT (IRC:112-2020 & IS:2502)"
        )
        _add_text(msp, ch_txt[:130], draw_x + 4.0, oy + m_pad + 12.5, 2.5, "CUT_LINE" if show_sec_b else "TEXT_NOTE")
        _add_text(
            msp,
            "NOTES: 1. NO CONCRETE HATCHING IN REINFORCEMENT DRAWINGS (SP:34).  2. CLOSED TIES: 135 DEG INWARD HOOKS (>= MAX(10d, 75 mm)).  3. CUT LENGTHS TO 25 mm (IS:2502).",
            draw_x + 4.0, oy + m_pad + 4.5, 2.2, "TEXT_NOTE",
        )

        # Right-Side IS:2502 Bar Bending Schedule (BBS) Table + Title Block
        bx_r = draw_x + draw_w + 8.0
        by_r = oy + m_pad
        bh_r = sheet_h - 2.0 * m_pad - hdr_h - 4.0
        msp.add_lwpolyline([(bx_r, by_r), (bx_r + bbs_w, by_r), (bx_r + bbs_w, by_r + bh_r), (bx_r, by_r + bh_r)], close=True, dxfattribs={"layer": "BBS_TABLE"})
        _add_text(msp, "BAR BENDING SCHEDULE (IS:2502)", bx_r + 0.5 * bbs_w, by_r + bh_r - 8.0, 3.6, "TITLE_BLOCK", TextEntityAlignment.CENTER)
        msp.add_line((bx_r, by_r + bh_r - 12.0), (bx_r + bbs_w, by_r + bh_r - 12.0), dxfattribs={"layer": "BBS_TABLE"})

        cols = [("MK", 18), ("DIA", 24), ("NOS", 22), ("GAP/SP", 38), ("CUT(m)", 28), ("WT(kg)", 32), ("SHAPE", 53)]
        cx = bx_r
        y_hdr = by_r + bh_r - 20.0
        for cname, cw in cols:
            _add_text(msp, cname, cx + 2.0, y_hdr + 2.0, 2.4, "TITLE_BLOCK")
            cx += cw
            if cx < bx_r + bbs_w - 1.0:
                msp.add_line((cx, by_r + 68.0), (cx, by_r + bh_r - 12.0), dxfattribs={"layer": "BBS_TABLE"})
        msp.add_line((bx_r, y_hdr - 1.5), (bx_r + bbs_w, y_hdr - 1.5), dxfattribs={"layer": "BBS_TABLE"})

        grp_rows = list(model["groups_eval"] or [])
        avail_bbs_h = max(40.0, (y_hdr - 2.0) - (by_r + 70.0))
        row_step = min(11.0, avail_bbs_h / max(1, len(grp_rows)))
        txt_h_row = min(2.2, max(1.35, row_step * 0.22))
        y_row = y_hdr - row_step
        for ge in grp_rows:
            dia = int(round(float(ge.get("dia_mm") or 16)))
            alt = int(round(float(ge.get("alt_dia_mm") or 0)))
            pt_lbl_b = str(ge.get("pt_spec_label") or "")
            vals = [
                str(ge.get("mark") or ""),
                pt_lbl_b if pt_lbl_b else (f"T{dia}+T{alt}" if alt > 0 else f"T{dia}"),
                str(int(ge.get("sprayed_count") or 0)),
                str(ge.get("gap_label") or "")[:12],
                f"{float(ge.get('cut_length_m') or 0):.2f}",
                f"{float(ge.get('total_wt_kg') or 0):.1f}",
                str(ge.get("shape") or "00")[:15],
            ]
            cx = bx_r
            for c_idx, (val, (_, cw)) in enumerate(zip(vals, cols)):
                if c_idx == len(cols) - 1:
                    _draw_bbs_shape_sketch(msp, val, cx + 1.5, y_row + 0.8, 22.0, max(4.5, row_step - 2.0))
                    _add_text(msp, val[:10], cx + 25.0, y_row + 0.25 * row_step, max(1.25, txt_h_row * 0.86), "BBS_TABLE")
                else:
                    _add_text(msp, val, cx + 2.0, y_row + 0.23 * row_step, txt_h_row, "BBS_TABLE")
                cx += cw
            msp.add_line((bx_r, y_row - 0.8), (bx_r + bbs_w, y_row - 0.8), dxfattribs={"layer": "BBS_TABLE"})
            y_row -= row_step

        # Total Row & Title Block
        msp.add_line((bx_r, by_r + 68.0), (bx_r + bbs_w, by_r + 68.0), dxfattribs={"layer": "TITLE_BLOCK"})
        pt_kg_dxf = float(model.get("pt_strand_kg") or 0.0)
        hysd_kg_dxf = float(model.get("hysd_steel_kg") if model.get("hysd_steel_kg") is not None else model["total_steel_kg"])
        if pt_kg_dxf > 0.05:
            _add_text(msp, f"HYSD: {hysd_kg_dxf:.1f} kg | PT HTS: {pt_kg_dxf:.1f} kg | TOT: {model['total_steel_kg']:.1f} kg", bx_r + 4.0, by_r + 57.0, 2.5, "TITLE_BLOCK")
        else:
            _add_text(msp, f"TOTAL STEEL WEIGHT: {model['total_steel_kg']:.2f} kg", bx_r + 4.0, by_r + 57.0, 3.2, "TITLE_BLOCK")
        _add_text(msp, f"CONCRETE VOL: {model['concrete_m3']:.2f} m3 ({model['concreteGrade']})", bx_r + 4.0, by_r + 48.0, 2.6, "TEXT_NOTE")
        msp.add_line((bx_r, by_r + 42.0), (bx_r + bbs_w, by_r + 42.0), dxfattribs={"layer": "TITLE_BLOCK"})
        _add_text(msp, "DESIGN LINE SMART BRIDGE", bx_r + 0.5 * bbs_w, by_r + 32.0, 4.0, "TITLE_BLOCK", TextEntityAlignment.CENTER)
        _add_text(msp, "DESIGN LINE CONSULTANCY SERVICES PVT LTD", bx_r + 0.5 * bbs_w, by_r + 24.0, 2.8, "CALLOUTS", TextEntityAlignment.CENTER)
        _add_text(msp, f"COMPONENT: {model['component'].upper()}", bx_r + 4.0, by_r + 14.0, 2.5, "TITLE_BLOCK")
        _add_text(msp, "IRC:112-2020 | IS:2502 | SP:34 | R2018", bx_r + 4.0, by_r + 6.0, 2.3, "TEXT_NOTE")

    enforce_cad_dxf_standards(doc)
    return {
        "views_drawn": ["PLAN", "ELEVATION", "SECTION A-A"] + (["SECTION B-B"] if show_sec_b else []),
        "show_sec_b": show_sec_b,
        "change_reasons": model["changeInfo"]["reasons"],
    }


def build_synced_2d_multiview_dxf(payload: dict[str, Any]) -> dict[str, Any]:
    """Build complete AutoCAD R2018 2D Multi-View GFC DXF synced 1:1 with live 3D Template state."""
    model = build_multiview_model_py(payload)
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LWDISPLAY"] = 1 if (model.get("cad_settings") or {}).get("show_lineweights", False) else 0
    msp = doc.modelspace()
    meta = emit_component_2d_views_to_msp(msp, doc, model)
    enforce_cad_dxf_standards(doc)

    aud = doc.audit()
    stream = io.StringIO()
    doc.write(stream)
    dxf_text = stream.getvalue()
    return {
        "ok": True,
        "component": model["component"],
        "dxf_text": dxf_text,
        "views_drawn": meta["views_drawn"],
        "show_sec_b": meta["show_sec_b"],
        "change_reasons": meta["change_reasons"],
        "groups_count": len(model["groups_eval"]),
        "total_steel_kg": round(model["total_steel_kg"], 2),
        "concrete_m3": round(model["concrete_m3"], 3),
        "sec_a_dots": len(model["secAData"]["dots"]),
        "sec_a_lines": len(model["secAData"]["lines"]),
        "sec_b_dots": len(model["secBData"]["dots"]),
        "sec_b_lines": len(model["secBData"]["lines"]),
        "audit_errors": len(aud.errors),
        "entity_count": len(list(msp)),
    }
