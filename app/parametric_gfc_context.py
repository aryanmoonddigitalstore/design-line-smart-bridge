"""Unified 100% Parametric Context, Viewport Projector & IS:2502 BBS Extractor for Formal 2D AutoCAD GFC Sheets.

Connects:
  1. Stage-1 Bridge Geometry, Spans (1..12), Skew (0°..45°), Hydraulics & IRC:78 Scour (`P`, `res`, `geometry_3d`)
  2. Stage-2 Live MIDAS Civil NX 2026 Verified Sizes & Reactions (`active_run` when matching active `bridge_type`)
  3. Active / `★ Default` Rebar Templates (`rebar_template_store` + `payload.rebar_templates`)
into a single millimeter-exact `UnifiedBridgeGFCContext` + `ViewPort2D` clean-scale projector.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from ezdxf import bbox as ez_bbox
from ezdxf.enums import TextEntityAlignment

from gfc_engine.bbs_calculator import (
    make_closed_stirrup_135,
    make_cranked_curtailed_bar,
    make_double_l_bar,
    make_helical_spiral_bar,
    make_l_bend_bar,
    make_straight_bar,
    summarize_bbs_by_diameter,
)
from gfc_engine.formal_cad import FormalCadSheet
from gfc_engine.master_schema import BBSRow, ProjectTitleMeta

from . import rebar_template_store
from app.survey_intake import extract_scour_trace, irc78_manual_scour, is_rock_soil

# Standard Consultant Engineering Scales ONLY (EXPERIENCE.md #14: zero odd decimal ratios!)
CLEAN_SCALES: tuple[float, ...] = (
    5.0, 10.0, 12.5, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0,
    60.0, 70.0, 75.0, 80.0, 90.0, 100.0, 120.0, 125.0, 150.0, 165.0,
    175.0, 200.0, 225.0, 250.0, 300.0, 350.0, 400.0, 450.0, 500.0,
    600.0, 750.0, 1000.0, 1250.0, 1500.0, 2000.0,
)


def choose_clean_scale(raw_scale: float, min_scale: float = 10.0, max_scale: float = 2000.0) -> float:
    req = max(float(min_scale), float(raw_scale))
    for sc in CLEAN_SCALES:
        if sc >= req - 1e-6 and sc <= max_scale:
            return float(sc)
    return float(max_scale)


def format_scale_ratio(sc: float) -> str:
    if abs(sc - round(sc)) < 1e-3:
        return f"SCALE 1 : {int(round(sc))}"
    return f"SCALE 1 : {sc:g}"


class ViewPort2D:
    """Projects local 1:1 millimeter coordinates `(u, v)` onto `FormalCadSheet` at an exact clean engineering scale.

    Guarantees `view_scale * DIMLFAC === 1.000` for every associative AutoCAD `AcDbDimension`!
    """

    def __init__(self, sh: FormalCadSheet, cx_paper: float, oy_paper: float, view_scale: float) -> None:
        self.sh = sh
        self.S_view = float(view_scale)
        self.zoom = float(sh.S) / float(view_scale)
        self.cx = sh.p(cx_paper)
        self.oy = sh.p(oy_paper)

    def pt(self, u_mm: float, v_mm: float) -> tuple[float, float]:
        return (self.cx + float(u_mm) * self.zoom, self.oy + float(v_mm) * self.zoom)

    def line(self, p1: tuple[float, float], p2: tuple[float, float], layer: str = "CONC_OUTLINE"):
        return self.sh.line(self.pt(*p1), self.pt(*p2), layer=layer)

    def poly(self, pts: list[tuple[float, float]], layer: str = "CONC_OUTLINE", closed: bool = False):
        return self.sh.poly([self.pt(u, v) for u, v in pts], layer=layer, closed=closed)

    def rect(self, u0: float, v0: float, u1: float, v1: float, layer: str = "CONC_OUTLINE"):
        xa, ya = self.pt(u0, v0)
        xb, yb = self.pt(u1, v1)
        return self.sh.rect(xa, ya, xb, yb, layer=layer)

    def circle(self, center: tuple[float, float], radius_mm: float, layer: str = "CONC_OUTLINE", solid_fill: bool = False):
        if layer == "REBAR_DOT" and solid_fill:
            return self.sh.rebar_dot(self.pt(*center), dia_mm=float(radius_mm) * 2.0, zoom=self.zoom, role_layer="REBAR_MAIN")
        return self.sh.circle(self.pt(*center), float(radius_mm) * self.zoom, layer=layer, solid_fill=solid_fill)

    def rebar_dot(self, center: tuple[float, float], dia_mm: float = 20.0, role_layer: str = "REBAR_MAIN"):
        return self.sh.rebar_dot(self.pt(*center), dia_mm=float(dia_mm), zoom=self.zoom, role_layer=role_layer)

    def arc(self, center: tuple[float, float], radius_mm: float, start_deg: float, end_deg: float, layer: str = "CONC_OUTLINE"):
        return self.sh.arc(self.pt(*center), float(radius_mm) * self.zoom, start_deg, end_deg, layer=layer)

    def hatch_rect(self, u0: float, v0: float, u1: float, v1: float, pattern: str = "ANSI31",
                   scale: float | None = None, angle: float = 0.0, layer: str = "HATCH_FINE"):
        xa, ya = self.pt(u0, v0)
        xb, yb = self.pt(u1, v1)
        return self.sh.hatch_rect(xa, ya, xb, yb, pattern=pattern, scale=scale, angle=angle, layer=layer)

    def hatch_poly(self, pts: list[tuple[float, float]], pattern: str = "ANSI31",
                   scale: float | None = None, angle: float = 0.0, layer: str = "HATCH_FINE"):
        return self.sh.hatch_poly([self.pt(u, v) for u, v in pts], pattern=pattern, scale=scale, angle=angle, layer=layer)

    def pcc_stipple_rect(self, u0: float, v0: float, u1: float, v1: float):
        xa, ya = self.pt(u0, v0)
        xb, yb = self.pt(u1, v1)
        return self.sh.pcc_stipple_rect(xa, ya, xb, yb, zoom=self.zoom)

    def break_line_h(self, cu: float, cv: float, half_w_mm: float, layer: str = "SECTION_MARK"):
        cx, cy = self.pt(cu, cv)
        return self.sh.break_line_h(cx, cy, float(half_w_mm) * self.zoom, layer=layer)

    def break_line_v(self, cu: float, cv: float, half_h_mm: float, layer: str = "SECTION_MARK"):
        cx, cy = self.sh.p(0.0) + self.pt(cu, cv)[0], self.pt(cu, cv)[1]
        return self.sh.break_line_v(cx, cy, float(half_h_mm) * self.zoom, layer=layer)

    def dim_h(self, u1: float, v1: float, u2: float, v2: float, base_v_mm: float,
              text_override: str | None = None, height_paper: float = 1.48):
        if abs(u2 - u1) < 1.0:
            return None
        return self.sh.dim_linear(
            self.pt(u1, v1),
            self.pt(u2, v2),
            self.oy + float(base_v_mm) * self.zoom,
            angle=0.0,
            zoom=self.zoom,
            text_override=text_override,
            height_paper=height_paper,
        )

    def dim_v(self, u1: float, v1: float, u2: float, v2: float, base_u_mm: float,
              text_override: str | None = None, height_paper: float = 1.48):
        if abs(v2 - v1) < 1.0:
            return None
        return self.sh.dim_linear(
            self.pt(u1, v1),
            self.pt(u2, v2),
            self.cx + float(base_u_mm) * self.zoom,
            angle=90.0,
            zoom=self.zoom,
            text_override=text_override,
            height_paper=height_paper,
        )

    def text(self, u_mm: float, v_mm: float, txt: str, height_paper: float = 1.45,
             layer: str = "TEXT_MAIN", align: str = "LEFT", rotation: float = 0.0):
        return self.sh.text(self.pt(u_mm, v_mm), txt, height_paper=height_paper, layer=layer, align=align, rotation=rotation)

    def bar_callout(self, bar_uv: tuple[float, float], circle_uv: tuple[float, float],
                    mark: str, note: str = "", note_side: str = "right", radius_paper: float = 1.72):
        return self.sh.bar_callout(self.pt(*bar_uv), self.pt(*circle_uv), mark, note, note_side, radius_paper=radius_paper)

    def leader_note(self, tip_uv: tuple[float, float], elbow_uv: tuple[float, float],
                    lines: list[str], side: str = "right", height_paper: float = 1.32):
        return self.sh.leader_note(self.pt(*tip_uv), self.pt(*elbow_uv), lines, side=side, height_paper=height_paper)

    def bar_range(
        self,
        p0_uv: tuple[float, float],
        p1_uv: tuple[float, float],
        rep_uv: tuple[float, float] | None,
        label: str,
        mark: str | None = None,
        is_crossing: bool = False,
        text_h_paper: float = 1.35,
        offset_dir: Any = None,
    ) -> dict[str, Any]:
        return self.sh.bar_range(
            self.pt(*p0_uv),
            self.pt(*p1_uv),
            self.pt(*rep_uv) if rep_uv is not None else None,
            label,
            mark=mark,
            is_crossing=is_crossing,
            text_h_paper=text_h_paper,
            offset_dir=offset_dir,
        )

    def title_below_paper(self, y_paper: float, title: str, x_paper_override: float | None = None):
        cx_m = self.sh.p(x_paper_override) if x_paper_override is not None else self.cx
        self.sh.view_title(cx_m, y_paper, title, format_scale_ratio(self.S_view), in_paper=True)


def clamped_pile_xs(
    center_u: float,
    cap_span: float,
    pile_dia: float,
    n_piles: int,
    pitch_mm: float = 0.0,
    ovh_mm: float = 150.0,
) -> list[float]:
    """Return exact pile center coordinates along a cap span honoring real pitch & >=150mm clear overhang (K-250)."""
    n = max(1, int(n_piles))
    if n == 1:
        return [float(center_u)]
    # K-250: pile_dia + 2*max(150, ovh_mm) (= D + 300mm default) preserves exact 3600mm (3.0D) on 5100mm pier caps!
    max_total_span = max(0.0, float(cap_span) - (float(pile_dia) + 2.0 * max(150.0, float(ovh_mm))))
    max_pitch = max_total_span / float(n - 1)
    eff_pitch = min(max_pitch, float(pitch_mm)) if (pitch_mm and float(pitch_mm) > 0.0) else max_pitch
    return [float(center_u) - 0.5 * (n - 1) * eff_pitch + k * eff_pitch for k in range(n)]


def draw_pcc_broken_around_piles(
    vp: ViewPort2D,
    u0: float,
    u1: float,
    v_bot: float,
    v_top: float,
    pile_xs: list[float],
    pile_r: float,
) -> None:
    """Draw 150mm PCC blinding bed broken cleanly around bored pile shafts (never cutting through piles)."""
    if not pile_xs or pile_r <= 0.0:
        vp.pcc_stipple_rect(u0, v_bot, u1, v_top)
        return
    cur = float(u0)
    for px in sorted(float(x) for x in pile_xs):
        seg_end = min(float(u1), px - float(pile_r))
        if seg_end - cur > 35.0:
            vp.pcc_stipple_rect(cur, v_bot, seg_end, v_top)
        cur = max(cur, px + float(pile_r))
    if float(u1) - cur > 35.0:
        vp.pcc_stipple_rect(cur, v_bot, float(u1), v_top)


def footing_profile_poly(
    u_left: float,
    u_right: float,
    v_bot: float,
    v_top: float,
    edge_h: float,
    stem_u_left: float,
    stem_u_right: float,
    footing_profile: str = "sloped",
) -> list[tuple[float, float]]:
    """Return closed 2D concrete outline for `flat` / `sloped` / `stepped` open/raft footing.

    Automatically stays flat full-width when the stem covers >= 85% of the footing width (e.g. transverse full-width abutment wall).
    """
    ul, ur = float(u_left), float(u_right)
    vb, vt = float(v_bot), float(v_top)
    sl = max(ul, min(ur, float(stem_u_left)))
    sr = max(sl, min(ur, float(stem_u_right)))
    cap_w = max(100.0, ur - ul)
    cap_h = max(100.0, vt - vb)
    eh = min(cap_h, max(450.0, float(edge_h) if edge_h and float(edge_h) > 0.0 else 0.52 * cap_h))
    prof = str(footing_profile or "sloped").strip().lower()
    if (sr - sl) >= 0.85 * cap_w or prof == "flat" or eh >= cap_h - 30.0:
        return [(ul, vb), (ur, vb), (ur, vt), (ul, vt)]
    if prof == "stepped":
        step_l = max(ul + 250.0, min(sl - 250.0, 0.5 * (ul + sl))) if (sl - ul) > 520.0 else ul
        step_r = min(ur - 250.0, max(sr + 250.0, 0.5 * (ur + sr))) if (ur - sr) > 520.0 else ur
        pts: list[tuple[float, float]] = [(ul, vb), (ur, vb)]
        if step_r < ur - 10.0:
            pts.extend([(ur, vb + eh), (step_r, vb + eh), (step_r, vt)])
        else:
            pts.append((ur, vt))
        if step_l > ul + 10.0:
            pts.extend([(step_l, vt), (step_l, vb + eh), (ul, vb + eh)])
        else:
            pts.append((ul, vt))
        return pts
    pts = [(ul, vb), (ur, vb)]
    if ur - sr > 40.0:
        pts.extend([(ur, vb + eh), (sr, vt)])
    else:
        pts.append((ur, vt))
    if sl - ul > 40.0:
        pts.extend([(sl, vt), (ul, vb + eh)])
    else:
        pts.append((ul, vt))
    return pts


def footing_top_mat_poly(
    u_left: float,
    u_right: float,
    v_bot: float,
    v_top: float,
    edge_h: float,
    stem_u_left: float,
    stem_u_right: float,
    footing_profile: str = "sloped",
    cover: float = 75.0,
) -> list[tuple[float, float]]:
    """Return top-mat reinforcement polyline strictly inside `flat` / `sloped` / `stepped` footing concrete with >= cover everywhere."""
    ul, ur = float(u_left), float(u_right)
    vb, vt = float(v_bot), float(v_top)
    sl = max(ul, min(ur, float(stem_u_left)))
    sr = max(sl, min(ur, float(stem_u_right)))
    cap_w = max(100.0, ur - ul)
    cap_h = max(100.0, vt - vb)
    cov = float(cover)
    eh = min(cap_h, max(450.0, float(edge_h) if edge_h and float(edge_h) > 0.0 else 0.52 * cap_h))
    prof = str(footing_profile or "sloped").strip().lower()
    if (sr - sl) >= 0.85 * cap_w or prof == "flat" or eh >= cap_h - 30.0:
        hk = min(480.0, max(120.0, cap_h - 2.0 * cov - 50.0))
        return [(ul + cov, vt - cov - hk), (ul + cov, vt - cov), (ur - cov, vt - cov), (ur - cov, vt - cov - hk)]
    v_ed_bar = vb + eh - cov
    hk_e = min(300.0, max(90.0, eh - 2.0 * cov - 30.0))
    if prof == "stepped":
        step_l = max(ul + 250.0, min(sl - 250.0, 0.5 * (ul + sl))) if (sl - ul) > 520.0 else ul
        step_r = min(ur - 250.0, max(sr + 250.0, 0.5 * (ur + sr))) if (ur - sr) > 520.0 else ur
        pts: list[tuple[float, float]] = []
        if step_l > ul + 10.0:
            pts.extend([(ul + cov, v_ed_bar - hk_e), (ul + cov, v_ed_bar), (step_l + cov, v_ed_bar), (step_l + cov, vt - cov)])
        else:
            pts.extend([(ul + cov, vt - cov - hk_e), (ul + cov, vt - cov)])
        if step_r < ur - 10.0:
            pts.extend([(step_r - cov, vt - cov), (step_r - cov, v_ed_bar), (ur - cov, v_ed_bar), (ur - cov, v_ed_bar - hk_e)])
        else:
            pts.extend([(ur - cov, vt - cov), (ur - cov, vt - cov - hk_e)])
        return pts
    # Sloped frustum: top mat follows sloped concrete surface linearly from edge to stem shoulders with >= cover!
    mid_st = 0.5 * (sl + sr)
    u_kl = min(mid_st, sl + 20.0)
    u_kr = max(mid_st, sr - 20.0)
    pts = []
    if sl - ul > 40.0:
        pts.extend([(ul + cov, v_ed_bar - hk_e), (ul + cov, v_ed_bar), (u_kl, vt - cov)])
    else:
        pts.extend([(ul + cov, vt - cov - hk_e), (ul + cov, vt - cov)])
    if ur - sr > 40.0:
        pts.extend([(u_kr, vt - cov), (ur - cov, v_ed_bar), (ur - cov, v_ed_bar - hk_e)])
    else:
        pts.extend([(ur - cov, vt - cov), (ur - cov, vt - cov - hk_e)])
    return pts


def pick_bbs_mark_note(
    bbs_rows: list[BBSRow],
    preferred_marks: tuple[str, ...] = (),
    *,
    sheet_group: str | None = None,
    keywords: tuple[str, ...] = (),
    exclude_keywords: tuple[str, ...] = (),
    shape_codes: tuple[str, ...] = (),
    fallback_mark: str = "F1",
    fallback_note: str = "",
) -> tuple[str, str]:
    """Pick an EXACT active `(bar_mark, note)` directly from `bbs_rows` so callout bubbles match the sheet BBS 1:1."""
    rows_all = list(bbs_rows or [])
    pool = [r for r in rows_all if (not sheet_group or str(r.sheet_group).upper() == sheet_group.upper())] or rows_all
    if not pool:
        return (fallback_mark[:3].upper(), fallback_note)

    def _fmt(row: BBSRow) -> tuple[str, str]:
        mk = str(row.bar_mark).strip().upper()[:3]
        nt = f"T{int(row.dia_mm)}@{int(row.spacing_mm)}" if row.spacing_mm else f"{int(row.bars_per_member)}-T{int(row.dia_mm)}"
        return mk, nt

    by_mk = {str(r.bar_mark).strip().upper(): r for r in pool}
    for pm in preferred_marks:
        r = by_mk.get(str(pm).strip().upper())
        if r is not None:
            return _fmt(r)

    def _ok_excl(r: BBSRow) -> bool:
        loc = str(r.member_location or "").lower()
        return not any(ek.lower() in loc for ek in exclude_keywords)

    if shape_codes and keywords:
        for r in pool:
            loc = str(r.member_location or "").lower()
            if _ok_excl(r) and str(r.shape_code) in shape_codes and any(kw.lower() in loc for kw in keywords):
                return _fmt(r)
    if keywords:
        for r in pool:
            loc = str(r.member_location or "").lower()
            if _ok_excl(r) and any(kw.lower() in loc for kw in keywords):
                return _fmt(r)
    if shape_codes:
        for r in pool:
            if _ok_excl(r) and str(r.shape_code) in shape_codes:
                return _fmt(r)
    return _fmt(pool[0])


@dataclass
class ComponentRebarConfig:
    comp_key: str
    template_id: str
    template_name: str
    main_dia_mm: int
    main_spacing_mm: float
    main_count: int
    sec_dia_mm: int
    sec_spacing_mm: float
    sec_count: int
    stirrup_dia_mm: int
    stirrup_spc_end_mm: float
    stirrup_spc_mid_mm: float
    stirrup_legs: int
    layers_count: int = 1
    has_diamond_tie: bool = False
    cover_mm: float = 50.0
    cut_ratio: float = 0.20
    is_auto_optimized: bool = False
    base_template_id: str = ""
    worst_segment_dc: float = 0.0
    tuned_changes: list[str] = field(default_factory=list)


@dataclass
class UnifiedBridgeGFCContext:
    title_meta: ProjectTitleMeta
    bridge_type: str             # tbeam, slab, psci, box, splate, sbox, truss, arch, cs, extra, boxb
    family: str                  # rcc_tbeam, rcc_slab, psc_box, psc_igirder, steel_composite, box_culvert
    n_spans: int
    spans_mm: list[float]
    support_x_mm: list[float]    # [0, L1, L1+L2, ..., L_tot]
    support_names: list[str]     # ["A1", "P1", ..., "A2"]
    total_len_mm: float
    is_continuous: bool
    exp_gap_mm: float
    skew_deg: float
    tan_skew: float
    sec_skew: float

    # Deck & Superstructure
    lanes: int
    cway_w_mm: float
    foot_count: int
    foot_w_mm: float
    barrier_w_mm: float
    barrier_h_mm: float
    deck_w_mm: float
    slab_thk_mm: float
    wc_thk_mm: float
    super_depth_mm: float
    n_girders: int
    girder_spacing_mm: float
    girder_y_mm: list[float]
    web_thk_mm: float
    bulb_w_mm: float
    bulb_h_mm: float
    end_block_w_mm: float

    # Steel & PSC & Box Culvert & Long-Span specifics
    steel_spec_mm: dict[str, float] = field(default_factory=dict)
    psc_box_mm: dict[str, float] = field(default_factory=dict)
    box_culvert_mm: dict[str, float] = field(default_factory=dict)
    truss_spec_mm: dict[str, Any] = field(default_factory=dict)
    longspan_spec_mm: dict[str, Any] = field(default_factory=dict)

    # Substructure & Foundation
    pier_type: str = "multi"     # circ, multi, wall, hammer, pylon
    pier_n_cols: int = 2
    pier_col_dia_mm: float = 1200.0
    pier_col_y_mm: list[float] = field(default_factory=list)
    pier_wall_t_mm: float = 1200.0
    pier_wall_w_mm: float = 7200.0
    pier_cap_w_long_mm: float = 2100.0
    pier_cap_l_trans_mm: float = 7600.0
    pier_cap_h_mm: float = 1350.0
    pier_shaft_h_mm: float = 6000.0
    pier_wall_cutwater: str = "semicircular"
    pier_cap_profile: str = "curved"
    pier_col_collar: bool = True

    abut_type: str = "wall"      # wall, spill, cfort
    abut_cap_profile: str = "curved"
    footing_profile: str = "sloped"
    wing_wall_type: str = "return_parallel"
    deck_camber_type: str = "two_way"
    deck_camber_pct: float = 2.5
    bearing_style: str = "auto"
    component_shapes: dict[str, Any] = field(default_factory=dict)

    abut_stem_t_mm: float = 900.0
    abut_cap_w_mm: float = 1350.0
    abut_cap_h_mm: float = 900.0
    abut_cap_front_proj_mm: float = 550.0
    abut_cap_back_proj_mm: float = 830.0
    dirt_wall_t_mm: float = 350.0
    dirt_wall_h_mm: float = 2400.0
    return_wall_t_mm: float = 400.0
    return_wall_len_mm: float = 3600.0
    approach_slab_len_mm: float = 3500.0
    approach_slab_thk_mm: float = 300.0
    abut_stem_h_mm: float = 3800.0

    found_kind: str = "pile"     # pile, open, well, raft (back-compat alias for pier_found_kind)
    pier_found_kind: str = "pile"
    abut_found_kind: str = "pile"
    pier_pile_dia_mm: float = 1200.0
    pier_pile_n_long: int = 2
    pier_pile_n_trans: int = 3
    pier_pile_pitch_long_mm: float = 0.0
    pier_pile_pitch_trans_mm: float = 0.0
    pier_pile_len_mm: float = 15000.0
    pier_cap_fnd_w_mm: float = 4200.0
    pier_cap_fnd_l_mm: float = 7600.0
    pier_cap_fnd_h_mm: float = 1500.0
    pier_fnd_top_rl_m: float = 0.0

    abut_pile_dia_mm: float = 1200.0
    abut_pile_n_long: int = 2
    abut_pile_n_trans: int = 3
    abut_pile_pitch_long_mm: float = 0.0
    abut_pile_pitch_trans_mm: float = 0.0
    abut_pile_len_mm: float = 12000.0
    abut_cap_fnd_w_mm: float = 3600.0
    abut_cap_fnd_l_mm: float = 8400.0
    abut_cap_fnd_h_mm: float = 1200.0
    abut_fnd_top_rl_m: float = 0.0

    well_outer_d_mm: float = 6000.0
    well_inner_d_mm: float = 4400.0
    pier_n_wells: int = 1
    abut_n_wells: int = 1
    pier_well_len_mm: float = 12000.0
    abut_well_len_mm: float = 12000.0
    abut_well_outer_d_mm: float = 6000.0
    abut_well_inner_d_mm: float = 4400.0

    # Hydraulics & Levels (RL in meters)
    is_river: bool = True
    frl_m: float = 100.000
    soffit_rl_m: float = 98.350
    hfl_m: float = 95.800
    freeboard_m: float = 2.550
    lowest_bed_rl_m: float = 90.600
    bank_gl_m: float = 93.450
    pier_scour_rl_m: float = 86.600
    abut_scour_rl_m: float = 89.200
    scour_breaks_m: list[float] = field(default_factory=list)
    pier_founding_rl_m: float = 74.100
    abut_founding_rl_m: float = 80.250
    discharge_m3s: float = 380.0
    velocity_ms: float = 2.40
    base_chainage_m: float = 100.0

    # Materials & Grades
    fck_super: int = 35
    fck_sub: int = 35
    fck_found: int = 35
    rebar_grade: str = "Fe500D"
    steel_grade: str = "E350"

    # Stage-2 Live MIDAS Civil NX Verification Info & Exact 3D Bearings
    midas_verified: bool = False
    midas_run_id: str = ""
    midas_worst_dc: float = 0.0
    brg_vmax_kn: float = 850.0
    brg_hmax_kn: float = 320.0
    brg_size_mm: int = 450
    brg_thk_mm: int = 150
    ped_size_mm: int = 680
    ped_thk_mm: int = 350
    pier_twin_offset_mm: float = 450.0
    bearing_y_mm: list[float] = field(default_factory=list)
    geometry_3d_synced: bool = False

    # Synced Rebar Templates & Computed Sheet BBS Schedules
    rebar_cfgs: dict[str, ComponentRebarConfig] = field(default_factory=dict)
    live_rebar_eval: dict[str, dict[str, Any]] = field(default_factory=dict)
    bbs_sh03: list[BBSRow] = field(default_factory=list)
    bbs_sh04: list[BBSRow] = field(default_factory=list)
    bbs_sh05: list[BBSRow] = field(default_factory=list)
    bbs_sh06: list[BBSRow] = field(default_factory=list)
    bbs_sh07: list[BBSRow] = field(default_factory=list)
    bbs_sh08: list[BBSRow] = field(default_factory=list)
    bbs_sh10: list[BBSRow] = field(default_factory=list)
    bbs_sh11: list[BBSRow] = field(default_factory=list)
    bbs_sh12: list[BBSRow] = field(default_factory=list)
    bbs_sh13: list[BBSRow] = field(default_factory=list)
    # v6.36 Consultant-Exceeding Shop-Grade Geometry & Live MIDAS Verification Fields
    top_flange_w_mm: float = 1000.0
    end_block_len_mm: float = 1800.0
    taper_len_mm: float = 2000.0
    brg_edge_offset_mm: float = 750.0
    end_xg_w_mm: float = 400.0
    end_xg_h_mm: float = 2200.0
    int_xg_w_mm: float = 300.0
    int_xg_h_mm: float = 2200.0
    int_xg_count: int = 2
    abut_toe_w_mm: float = 2500.0
    abut_heel_w_mm: float = 4500.0
    abut_foot_edge_h_mm: float = 1000.0
    pt_cables_spec: list[dict[str, Any]] = field(default_factory=list)
    long_stopper_mm: tuple[int, int, int] = (900, 900, 520)
    trans_stopper_mm: tuple[int, int, int] = (800, 900, 700)
    elastomer_pad_mm: int = 14
    psc_live_verification: dict[str, Any] = field(default_factory=dict)
    bearing_schedule_full: dict[str, Any] = field(default_factory=dict)
    # v6.21 Per-Side A1/A2 Inside vs Outside River Meta + v6.32 K-104 Per-Pier Depth Meta + v6.91 K-249/K-250 Stepped Piers & Pile Overhang
    abut_site_meta: dict[str, dict[str, Any]] = field(default_factory=dict)
    pier_site_meta: dict[str, dict[str, Any]] = field(default_factory=dict)
    span_specs_meta: list[dict[str, Any]] = field(default_factory=list)
    span_specs: list[dict[str, Any]] = field(default_factory=list)
    span_groups: list[dict[str, Any]] = field(default_factory=list)
    has_stepped_pier_cap: bool = False
    pile_overhang_mm: float = 150.0
    midas_envelopes: dict[str, Any] = field(default_factory=dict)
    steel_verification: dict[str, Any] = field(default_factory=dict)
    bearings_by_support: dict[str, dict[str, Any]] = field(default_factory=dict)
    cad_settings: dict[str, Any] = field(default_factory=dict)
    # Stage-1 RCC solid-slab design (required -> selected -> provided) forwarded from the engine (`res.S`)
    slab_design: dict[str, Any] = field(default_factory=dict)
    slab_steel_trace: dict[str, Any] = field(default_factory=dict)

    @property
    def pier_col_count(self) -> int:
        return max(1, int(self.pier_n_cols or 1))


def _num(val: Any, default: float) -> float:
    try:
        v = float(val)
        return v if math.isfinite(v) else float(default)
    except Exception:
        return float(default)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _resolve_family(btype: str) -> str:
    bt = btype.lower().strip()
    if bt == "boxb":
        return "box_culvert"
    if bt in ("box", "extra", "cs"):
        return "psc_box"
    if bt == "psci":
        return "psc_igirder"
    if bt in ("splate", "sbox", "truss", "arch", "susp"):
        return "steel_composite"
    if bt == "slab":
        return "rcc_slab"
    return "rcc_tbeam"


def _extract_rebar_component_cfg(
    comp_key: str,
    payload_tpls: dict[str, Any],
    store_snap: dict[str, Any],
    defaults_spec: dict[str, Any],
    user_tpl_cfg: dict[str, Any] | None = None,
) -> ComponentRebarConfig:
    """Resolve active or `★ Default` Rebar Template for `comp_key` from live `user_tpl_cfg` + payload + server store."""
    custom_list = list(store_snap.get("custom_templates") or [])
    default_map = dict(store_snap.get("default_templates") or {})
    auto_opt_map = dict(store_snap.get("auto_optimized") or {})

    # Check live UI `P.rebarTplCfg` (Priority 0a/0c) and payload overrides (Priority 0b) first
    u_cfg = user_tpl_cfg.get(comp_key) if isinstance(user_tpl_cfg, dict) else None
    pt = payload_tpls.get(comp_key) if isinstance(payload_tpls, dict) else None
    chosen_tpl: dict[str, Any] | None = None
    tpl_id = defaults_spec["id"]
    tpl_name = defaults_spec["name"]

    if isinstance(u_cfg, dict) and isinstance(u_cfg.get("liveStudioState"), dict):
        ls = u_cfg["liveStudioState"]
        tpl_id = str(u_cfg.get("templateId") or tpl_id)
        chosen_tpl = {
            "id": tpl_id,
            "name": str(u_cfg.get("templateName") or f"Active Edited ({tpl_id})"),
            "studioState": ls,
            "customSprayGroups": ls.get("customSprayGroups") or [],
        }

    if chosen_tpl is None and isinstance(pt, dict):
        if isinstance(pt.get("template"), dict):
            chosen_tpl = pt["template"]
        elif pt.get("templateId") or pt.get("id"):
            want_id = str(pt.get("templateId") or pt.get("id"))
            tpl_id = want_id
            for ct in custom_list:
                if ct.get("id") == want_id:
                    chosen_tpl = ct
                    break
            if chosen_tpl is None and isinstance(auto_opt_map.get(comp_key), dict) and auto_opt_map[comp_key].get("id") == want_id:
                chosen_tpl = auto_opt_map[comp_key]
            if chosen_tpl is None:
                from app.rebar_builtin_catalog import get_builtin_by_id
                chosen_tpl = get_builtin_by_id(want_id)
        elif pt.get("studioState") or pt.get("customGroups3D") or pt.get("mainDia"):
            chosen_tpl = pt

    if chosen_tpl is None and isinstance(u_cfg, dict) and str(u_cfg.get("mode") or "") in ("manual", "default") and u_cfg.get("templateId"):
        want_id = str(u_cfg["templateId"])
        tpl_id = want_id
        for ct in custom_list:
            if ct.get("id") == want_id:
                chosen_tpl = ct
                break
        if chosen_tpl is None:
            from app.rebar_builtin_catalog import get_builtin_by_id
            chosen_tpl = get_builtin_by_id(want_id)

    # Otherwise check server-persisted manual `★ Default Template` (custom OR any of the 53 built-in templates)
    if chosen_tpl is None and comp_key in default_map:
        def_id = str(default_map[comp_key])
        tpl_id = def_id
        for ct in custom_list:
            if ct.get("id") == def_id:
                chosen_tpl = ct
                break
        if chosen_tpl is None:
            from app.rebar_builtin_catalog import get_builtin_by_id
            chosen_tpl = get_builtin_by_id(def_id)

    # Otherwise check non-destructive MIDAS-NX `auto_optimized` overlay (never spoils standard templates!)
    if chosen_tpl is None and isinstance(auto_opt_map.get(comp_key), dict):
        chosen_tpl = auto_opt_map[comp_key]

    main_dia = int(defaults_spec["main_dia"])
    main_spc = float(defaults_spec["main_spc"])
    main_cnt = int(defaults_spec["main_cnt"])
    sec_dia = int(defaults_spec["sec_dia"])
    sec_spc = float(defaults_spec["sec_spc"])
    sec_cnt = int(defaults_spec["sec_cnt"])
    st_dia = int(defaults_spec["st_dia"])
    st_end = float(defaults_spec["st_end"])
    st_mid = float(defaults_spec["st_mid"])
    st_legs = int(defaults_spec["st_legs"])
    layers_cnt = int(defaults_spec.get("layers", 1))
    has_diamond = False
    cover_mm = float(defaults_spec.get("cover", 50.0))
    cut_ratio = float(defaults_spec.get("cut_ratio", 0.20))
    is_auto_opt = False
    base_tpl_id = ""
    worst_seg_dc = 0.0
    tuned_chgs: list[str] = []

    if isinstance(chosen_tpl, dict):
        tpl_id = str(chosen_tpl.get("id") or tpl_id)
        tpl_name = str(chosen_tpl.get("name") or chosen_tpl.get("title") or tpl_name)
        is_auto_opt = bool(chosen_tpl.get("isAutoOptimized") or chosen_tpl.get("midasOptimized"))
        base_tpl_id = str(chosen_tpl.get("base_template_id") or chosen_tpl.get("baseTemplateId") or "")
        worst_seg_dc = float(_num(chosen_tpl.get("worstSegmentDc"), 0.0))
        if isinstance(chosen_tpl.get("tunedChanges"), list):
            tuned_chgs = [str(x) for x in chosen_tpl["tunedChanges"][:4]]
        st_state = chosen_tpl.get("studioState") if isinstance(chosen_tpl.get("studioState"), dict) else {}
        if st_state.get("cutRatio") is not None or chosen_tpl.get("cutRatio") is not None:
            cut_ratio = float(_clamp(_num(st_state.get("cutRatio") if st_state.get("cutRatio") is not None else chosen_tpl.get("cutRatio"), cut_ratio), 0.0, 0.40))
        layers = st_state.get("layers") if isinstance(st_state.get("layers"), list) else []
        if layers:
            layers_cnt = max(1, len(layers))
            l_main = next((l for l in layers if isinstance(l, dict) and l.get("role") == "main"), layers[0] if isinstance(layers[0], dict) else {})
            l_curt = next((l for l in layers if isinstance(l, dict) and l.get("role") == "curtailed"), layers[1] if len(layers) >= 2 and isinstance(layers[1], dict) else None)
            l_tie = next((l for l in layers if isinstance(l, dict) and l.get("role") in ("tie", "diamond_tie")), None)
            main_dia = int(_clamp(_num(l_main.get("dia"), main_dia), 8, 40))
            if str(l_main.get("mode", "")).lower() == "spacing" and l_main.get("qty"):
                main_spc = float(_clamp(_num(l_main.get("qty"), main_spc), 60, 450))
            elif l_main.get("spacing"):
                main_spc = float(_clamp(_num(l_main.get("spacing"), main_spc), 60, 450))
            if str(l_main.get("mode", "")).lower() == "count" and l_main.get("qty"):
                main_cnt = int(_clamp(_num(l_main.get("qty"), main_cnt), 2, 64))
            elif l_main.get("count"):
                main_cnt = int(_clamp(_num(l_main.get("count"), main_cnt), 2, 64))
            if isinstance(l_curt, dict):
                sec_dia = int(_clamp(_num(l_curt.get("dia"), sec_dia), 8, 36))
                if str(l_curt.get("mode", "")).lower() == "spacing" and l_curt.get("qty"):
                    sec_spc = float(_clamp(_num(l_curt.get("qty"), sec_spc), 65, 450))
                elif l_curt.get("spacing"):
                    sec_spc = float(_clamp(_num(l_curt.get("spacing"), sec_spc), 65, 450))
                if str(l_curt.get("mode", "")).lower() == "count" and l_curt.get("qty"):
                    sec_cnt = int(_clamp(_num(l_curt.get("qty"), sec_cnt), 2, 48))
                elif l_curt.get("count"):
                    sec_cnt = int(_clamp(_num(l_curt.get("count"), sec_cnt), 2, 48))
            if isinstance(l_tie, dict):
                st_dia = int(_clamp(_num(l_tie.get("dia"), st_dia), 8, 25))
                if l_tie.get("legs"):
                    st_legs = int(_clamp(_num(l_tie.get("legs"), st_legs), 2, 6))
                if l_tie.get("endPitchMm"):
                    st_end = float(_clamp(_num(l_tie.get("endPitchMm"), st_end), 60, 350))
                elif l_tie.get("qty"):
                    st_end = float(_clamp(_num(l_tie.get("qty"), st_end), 60, 350))
                if l_tie.get("midPitchMm"):
                    st_mid = float(_clamp(_num(l_tie.get("midPitchMm"), st_mid), st_end, 350))
                else:
                    st_mid = min(300.0, round(st_end * 1.45 / 10.0) * 10.0)
            if l_main.get("stirrupDia"):
                st_dia = int(_clamp(_num(l_main.get("stirrupDia"), st_dia), 8, 25))
            if l_main.get("stirrupSpc"):
                st_end = float(_clamp(_num(l_main.get("stirrupSpc"), st_end), 65, 350))
                st_mid = min(300.0, round(st_end * 1.45 / 10.0) * 10.0)
            if any(isinstance(l, dict) and l.get("role") == "diamond_tie" for l in layers):
                has_diamond = True
        # v5.1: Read canonical `Bar Line + Array Path + Gap` (`sprayGroups`) if present!
        sg_list = chosen_tpl.get("sprayGroups") if isinstance(chosen_tpl.get("sprayGroups"), list) else (
            st_state.get("sprayGroups") if isinstance(st_state.get("sprayGroups"), list) else []
        )
        if sg_list:
            layers_cnt = max(layers_cnt, len(sg_list))
            main_sgs = [g for g in sg_list if isinstance(g, dict) and str(g.get("role", "")) not in ("tie", "diamond_tie", "link")]
            tie_sgs = [g for g in sg_list if isinstance(g, dict) and str(g.get("role", "")) in ("tie", "diamond_tie", "link")]
            if main_sgs:
                m_sg = main_sgs[0]
                gp_m = m_sg.get("gap") if isinstance(m_sg.get("gap"), dict) else {}
                main_dia = int(_clamp(_num(m_sg.get("dia_mm"), main_dia), 8, 40))
                if gp_m.get("mode") == "count":
                    main_cnt = int(_clamp(_num(gp_m.get("count"), main_cnt), 2, 64))
                elif gp_m.get("gap_mm"):
                    main_spc = float(_clamp(_num(gp_m.get("gap_mm"), main_spc), 60, 400))
                if len(main_sgs) >= 2:
                    s_sg = main_sgs[1]
                    gp_s = s_sg.get("gap") if isinstance(s_sg.get("gap"), dict) else {}
                    sec_dia = int(_clamp(_num(s_sg.get("dia_mm"), sec_dia), 8, 36))
                    if gp_s.get("mode") == "count":
                        sec_cnt = int(_clamp(_num(gp_s.get("count"), sec_cnt), 2, 48))
                    elif gp_s.get("gap_mm"):
                        sec_spc = float(_clamp(_num(gp_s.get("gap_mm"), sec_spc), 65, 400))
            if tie_sgs:
                t_sg = tie_sgs[0]
                gp_t = t_sg.get("gap") if isinstance(t_sg.get("gap"), dict) else {}
                st_dia = int(_clamp(_num(t_sg.get("dia_mm"), st_dia), 8, 25))
                st_legs = int(_clamp(_num(t_sg.get("legs"), st_legs), 2, 6))
                if gp_t.get("mode") == "zoned_gap":
                    st_end = float(_clamp(_num(gp_t.get("end_gap_mm"), st_end), 60, 350))
                    st_mid = float(_clamp(_num(gp_t.get("mid_gap_mm"), st_mid), st_end, 350))
                elif gp_t.get("gap_mm"):
                    st_end = float(_clamp(_num(gp_t.get("gap_mm"), st_end), 60, 350))
                    st_mid = min(300.0, round(st_end * 1.4 / 10.0) * 10.0)
                if any(str(g.get("role", "")) == "diamond_tie" or "diamond" in str(g.get("desc", "")).lower() for g in tie_sgs):
                    has_diamond = True
        # Also inspect legacy `customGroups3D` if present
        cgroups = chosen_tpl.get("customGroups3D") if isinstance(chosen_tpl.get("customGroups3D"), list) else []
        if cgroups:
            long_grps = [g for g in cgroups if isinstance(g, dict) and "stirrup" not in str(g.get("label", "")).lower() and "tie" not in str(g.get("label", "")).lower() and "spiral" not in str(g.get("label", "")).lower()]
            tie_grps = [g for g in cgroups if isinstance(g, dict) and any(k in str(g.get("label", "")).lower() for k in ("stirrup", "tie", "spiral", "hoop", "link"))]
            if long_grps:
                g0 = long_grps[0]
                main_dia = int(_clamp(_num(g0.get("dia_mm") or g0.get("dia"), main_dia), 8, 40))
                if g0.get("spacing_mm"):
                    main_spc = float(_clamp(_num(g0.get("spacing_mm"), main_spc), 65, 400))
                if isinstance(g0.get("polylines"), list) and len(g0["polylines"]) >= 2:
                    main_cnt = max(2, len(g0["polylines"]))
            if tie_grps:
                gt = tie_grps[0]
                st_dia = int(_clamp(_num(gt.get("dia_mm") or gt.get("dia"), st_dia), 8, 25))
                if gt.get("spacing_mm"):
                    st_end = float(_clamp(_num(gt.get("spacing_mm"), st_end), 65, 350))
                    st_mid = min(300.0, round(st_end * 1.4 / 10.0) * 10.0)
                if any("diamond" in str(g.get("label", "")).lower() or "rhomb" in str(g.get("label", "")).lower() for g in tie_grps):
                    has_diamond = True
        if chosen_tpl.get("coverMm") or st_state.get("cover"):
            cover_mm = float(_clamp(_num(chosen_tpl.get("coverMm") or st_state.get("cover"), cover_mm), 25, 100))

    # Direct top-level overrides in `pt`
    if isinstance(pt, dict):
        if pt.get("mainDia"):
            main_dia = int(_clamp(_num(pt["mainDia"], main_dia), 8, 40))
        if pt.get("mainSpc"):
            main_spc = float(_clamp(_num(pt["mainSpc"], main_spc), 65, 400))
        if pt.get("mainCount"):
            main_cnt = int(_clamp(_num(pt["mainCount"], main_cnt), 2, 64))

    return ComponentRebarConfig(
        comp_key=comp_key,
        template_id=tpl_id,
        template_name=tpl_name,
        main_dia_mm=main_dia,
        main_spacing_mm=main_spc,
        main_count=main_cnt,
        sec_dia_mm=sec_dia,
        sec_spacing_mm=sec_spc,
        sec_count=sec_cnt,
        stirrup_dia_mm=st_dia,
        stirrup_spc_end_mm=st_end,
        stirrup_spc_mid_mm=st_mid,
        stirrup_legs=st_legs,
        layers_count=layers_cnt,
        has_diamond_tie=has_diamond,
        cover_mm=cover_mm,
        cut_ratio=cut_ratio,
        is_auto_optimized=is_auto_opt,
        base_template_id=base_tpl_id,
        worst_segment_dc=worst_seg_dc,
        tuned_changes=tuned_chgs,
    )


def _slab_design_from_res(btype: str, S_res: dict[str, Any]) -> dict[str, Any]:
    """Stage-1 solid-slab main steel as designed by the engine (`res.S`), or {} when not available.

    Keys are those written by `frontend/stage1_upgrade.js::_fixSlabSteelTrace` (AstReq, AstMin, AstProv, barDia,
    barS, barLayers, dEff) plus the base engine's `MEd`, `D` and `bars`.
    """
    if btype != "slab" or not isinstance(S_res, dict):
        return {}
    try:
        dia = int(round(float(S_res.get("barDia") or 0)))
        sp = float(S_res.get("barS") or 0)
    except (TypeError, ValueError):
        return {}
    if dia <= 0 or sp <= 0:
        return {}
    out: dict[str, Any] = {
        "bar_dia_mm": dia,
        "bar_spacing_mm": sp,
        "bar_layers": int(S_res.get("barLayers") or 1),
        "bars_text": str(S_res.get("bars") or ""),
    }
    for k_src, k_dst in (("MEd", "MEd_kNm_per_m"), ("dEff", "d_eff_mm"), ("AstReq", "ast_req_mm2_m"),
                         ("AstMin", "ast_min_mm2_m"), ("AstProv", "ast_prov_mm2_m"), ("D", "D_m")):
        try:
            v = float(S_res.get(k_src))
        except (TypeError, ValueError):
            continue
        if math.isfinite(v):
            out[k_dst] = v
    return out


def extract_unified_gfc_context(
    payload: dict[str, Any] | None = None,
    *,
    skip_live_rebar_eval: bool = False,
) -> UnifiedBridgeGFCContext:
    """Build complete millimeter-accurate `UnifiedBridgeGFCContext` from Stage-1 + Civil NX + Rebar Templates."""
    payload = payload if isinstance(payload, dict) else {}
    P = payload.get("P") if isinstance(payload.get("P"), dict) else {}
    res = payload.get("res") if isinstance(payload.get("res"), dict) else {}
    S_res = res.get("S") if isinstance(res.get("S"), dict) else {}
    sk_res = res.get("sk") if isinstance(res.get("sk"), dict) else {}
    geo = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else {}
    active_run = payload.get("active_run") if isinstance(payload.get("active_run"), dict) else {}
    meta_in = payload.get("title_meta") if isinstance(payload.get("title_meta"), dict) else {}

    btype = str(geo.get("bridge_type") or P.get("type") or S_res.get("type") or payload.get("bridge_type") or payload.get("bridgeType") or "tbeam").lower().strip()
    family = _resolve_family(btype)

    has_geo = isinstance(geo, dict) and isinstance(geo.get("deck"), dict) and len(geo.get("deck") or {}) > 0
    g_deck = geo.get("deck") if has_geo else {}
    g_tb = geo.get("tbeam_girder") if isinstance(geo.get("tbeam_girder"), dict) else {}
    g_st = geo.get("steel_spec") if isinstance(geo.get("steel_spec"), dict) else {}
    g_pb = geo.get("psc_box_spec") if isinstance(geo.get("psc_box_spec"), dict) else {}
    g_bc = geo.get("box_culvert_spec") if isinstance(geo.get("box_culvert_spec"), dict) else {}
    g_tr = geo.get("truss_spec") if isinstance(geo.get("truss_spec"), dict) else {}
    g_ls = geo.get("longspan_spec") if isinstance(geo.get("longspan_spec"), dict) else {}
    g_brg = geo.get("bearings") if isinstance(geo.get("bearings"), dict) else {}
    g_hyd = geo.get("hydraulics_site") if isinstance(geo.get("hydraulics_site"), dict) else {}
    g_mat = geo.get("materials") if isinstance(geo.get("materials"), dict) else {}
    g_spans = geo.get("spans") if isinstance(geo.get("spans"), list) else []
    g_piers = geo.get("piers") if isinstance(geo.get("piers"), list) else []
    g_abuts = geo.get("abutments") if isinstance(geo.get("abutments"), list) else []
    g_pier0 = g_piers[0] if g_piers and isinstance(g_piers[0], dict) else {}
    g_abut0 = g_abuts[0] if g_abuts and isinstance(g_abuts[0], dict) else {}

    # Spans & Stations
    if g_spans and len(g_spans) >= 1:
        spans_mm = [max(2000.0, round(_num(sp.get("L_c2c_m"), 18.0) * 1000.0)) for sp in g_spans]
    elif btype == "boxb":
        n_cells = max(1, int(round(_num(sk_res.get("n") or P.get("nSpans") or P.get("n_spans") or (P.get("spans") if not isinstance(P.get("spans"), (list, tuple)) else len(P["spans"])) or payload.get("spans"), 2))))
        tot_m = max(3.0, _num(P.get("total") or P.get("L") or payload.get("total_length_m") or payload.get("L"), n_cells * 5.0))
        cell_w = round((tot_m / n_cells) * 1000.0)
        spans_mm = [cell_w for _ in range(n_cells)]
    else:
        p_spans_raw = P.get("spans")
        _r_det_sp = [s for s in (res.get("spanDetails") or []) if isinstance(s, dict)] if isinstance(res.get("spanDetails"), list) else []
        _r_min_sp = [s for s in (res.get("spans") or []) if isinstance(s, dict)] if isinstance(res.get("spans"), list) else []
        _p_indexed_lens = [
            _num(P.get(f"spanLen{k}"), 0.0)
            for k in range(24)
            if P.get(f"spanLen{k}") is not None and _num(P.get(f"spanLen{k}"), 0.0) > 0.0
        ]
        if isinstance(p_spans_raw, (list, tuple)) and len(p_spans_raw) >= 1 and all(_num(x, -1.0) > 1.0 for x in p_spans_raw):
            spans_mm = [round(_num(x, 18.0) * (1000.0 if _num(x, 18.0) < 250.0 else 1.0)) for x in p_spans_raw]
        elif _r_det_sp and all(_num(s.get("len") or s.get("L") or s.get("span_m") or s.get("L_c2c_m"), 0.0) > 1.0 for s in _r_det_sp):
            spans_mm = [
                max(2000.0, round(_num(s.get("len") or s.get("L") or s.get("span_m") or s.get("L_c2c_m"), 18.0) * 1000.0))
                for s in _r_det_sp
            ]
        elif _r_min_sp and all(_num(s.get("len") or s.get("L") or s.get("span_m"), 0.0) > 1.0 for s in _r_min_sp):
            spans_mm = [
                max(2000.0, round(_num(s.get("len") or s.get("L") or s.get("span_m"), 18.0) * 1000.0))
                for s in _r_min_sp
            ]
        else:
            n_s = max(1, int(round(_num(res.get("nS") or P.get("nSpans") or P.get("n_spans") or (p_spans_raw if not isinstance(p_spans_raw, (list, tuple)) else len(p_spans_raw)) or payload.get("spans") or (len(_p_indexed_lens) if _p_indexed_lens else 0), 2))))
            tot_m = max(5.0, _num(P.get("total") or P.get("L") or payload.get("total_length_m") or payload.get("L"), n_s * 18.0))
            if _p_indexed_lens and any(_num(P.get(f"spanLen{k}"), 0.0) > 1.0 for k in range(n_s)):
                avg_sl = sum(_p_indexed_lens) / float(len(_p_indexed_lens))
                spans_mm = [max(2000.0, round((_num(P.get(f"spanLen{k}"), 0.0) or avg_sl) * 1000.0)) for k in range(n_s)]
            elif isinstance(res.get("spanX"), list) and len(res["spanX"]) == n_s + 1:
                sx = [_num(v, 0.0) for v in res["spanX"]]
                spans_mm = [max(2000.0, round((sx[i + 1] - sx[i]) * 1000.0)) for i in range(n_s)]
            else:
                spans_mm = [round((tot_m / n_s) * 1000.0) for _ in range(n_s)]

    n_spans = len(spans_mm)
    support_x_mm = [0.0]
    for sp_l in spans_mm:
        support_x_mm.append(support_x_mm[-1] + sp_l)
    total_len_mm = support_x_mm[-1]
    support_names = ["A1"] + [f"P{i}" for i in range(1, n_spans)] + ["A2"]

    is_cont = bool(geo["continuous"]) if (has_geo and "continuous" in geo) else bool(res.get("cont") or P.get("cont") or btype in ("cs", "extra", "susp"))
    if has_geo and g_brg.get("ej_gap_m") is not None:
        exp_gap_mm = 0.0 if family == "box_culvert" else round(_num(g_brg.get("ej_gap_m"), 0.0 if is_cont else 0.05) * 1000.0)
    else:
        exp_gap_mm = 0.0 if (is_cont or family == "box_culvert") else 50.0
    skew_deg = _clamp(_num(geo.get("skew_deg") if (has_geo and geo.get("skew_deg") is not None) else (P.get("skewDeg") or geo.get("skew_deg")), 0.0), -45.0, 45.0)
    skew_rad = math.radians(skew_deg)
    tan_skew = math.tan(skew_rad)
    sec_skew = 1.0 / max(0.55, math.cos(skew_rad))

    # Transverse Deck Geometry (1:1 Locked to `geometry_3d.deck` when present!)
    lanes = max(1, int(round(_num(g_deck.get("lanes") if has_geo else P.get("lanes"), 2))))
    wc_by_lanes = {1: 4.25, 2: 7.50, 3: 11.00, 4: 14.50}
    cway_m = _num(g_deck.get("carriageway_width_m") if has_geo else (P.get("wcOv") or P.get("Wc") or geo.get("carriageway_w_m")), wc_by_lanes.get(lanes, 7.50))
    foot_cnt = max(0, min(2, int(round(_num(g_deck.get("footpath_count") if has_geo else P.get("foot"), 0)))))
    foot_w_m = _num(g_deck.get("footpath_width_m") if has_geo else P.get("footWOv"), 1.50)
    cb_w_mm = round(_num(g_deck.get("crash_barrier_w_m"), 0.50) * 1000.0) if has_geo else 500.0
    cb_h_mm = round(_num(g_deck.get("crash_barrier_h_m"), 0.95) * 1000.0) if has_geo else 950.0
    cway_w_mm = round(cway_m * 1000.0)
    foot_w_mm = round(foot_w_m * 1000.0)
    deck_w_mm = round(
        _num(g_deck.get("overall_width_m") if has_geo else (P.get("W") or geo.get("deck_w_m")),
             cway_m + 2.0 * (cb_w_mm / 1000.0) + foot_cnt * foot_w_m) * 1000.0
    )

    slab_thk_mm = round(_clamp(
        _num(g_deck.get("slab_thk_m") if has_geo else (P.get("midasDsOv") or S_res.get("ds")),
             0.25 if family == "steel_composite" else 0.22) * 1000.0,
        180.0, 950.0
    ))
    wc_thk_mm = round(_clamp(
        _num(g_deck.get("wearing_coat_m") * 1000.0 if (has_geo and g_deck.get("wearing_coat_m") is not None) else P.get("midasWcMm"), 65.0),
        40.0, 120.0
    ))

    avg_span_m = (total_len_mm / max(1, n_spans)) / 1000.0
    if family == "box_culvert":
        ts_mm = round(_clamp(_num(g_bc.get("ts_m") if g_bc else sk_res.get("ts"), max(0.30, avg_span_m * 0.085)) * 1000.0, 250.0, 1200.0))
        tb_mm = round(_clamp(_num(g_bc.get("tb_m") if g_bc else sk_res.get("tb"), ts_mm / 1000.0 + 0.05) * 1000.0, 280.0, 1300.0))
        tw_mm = round(_clamp(_num(g_bc.get("tw_m") if g_bc else sk_res.get("tw"), ts_mm / 1000.0) * 1000.0, 250.0, 1100.0))
        hc_mm = round(_clamp(_num(g_bc.get("Hc_m") if g_bc else (sk_res.get("Hc") or P.get("boxH")), 3.0) * 1000.0, 1200.0, 8000.0))
        cov_raw = g_bc.get("cover_m") if (g_bc and g_bc.get("cover_m") is not None) else (sk_res.get("cover") if sk_res.get("cover") is not None else P.get("cover"))
        cov_fill_mm = round(max(0.0, _num(cov_raw, 0.0) * 1000.0))
        haunch_mm = round(_clamp(_num(g_bc.get("haunch_m"), min(ts_mm, tw_mm) * 0.72 / 1000.0) * 1000.0 if g_bc else min(ts_mm, tw_mm) * 0.72, 200.0, 450.0))
        super_depth_mm = cov_fill_mm + ts_mm + hc_mm + tb_mm
        slab_thk_mm = ts_mm
        box_culvert_mm = {
            "n_cells": float(int(round(_num(g_bc.get("n_cells"), n_spans))) if g_bc else n_spans),
            "cell_w_mm": spans_mm[0],
            "cell_h_mm": hc_mm,
            "ts_mm": ts_mm,
            "tb_mm": tb_mm,
            "tw_mm": tw_mm,
            "haunch_mm": haunch_mm,
            "fill_mm": cov_fill_mm,
        }
    else:
        box_culvert_mm = {}
        d_auto = P.get("dAuto", True) is not False
        if family == "rcc_slab":
            d_default = max(0.65, avg_span_m / 18.0)
        elif family == "psc_box":
            d_default = max(1.65, avg_span_m / (22.0 if is_cont else 17.5))
        elif family == "psc_igirder":
            # Consultant-verified MoRTH/IRC PSC-I proportioning: D_girder ~ L/16 + ts -> 2.80m + 0.22m = 3.02m for 45m span
            d_g_def = 2.80 if 43.0 <= avg_span_m <= 46.5 else round(max(1.35, avg_span_m / 16.0), 2)
            d_default = round(d_g_def + slab_thk_mm / 1000.0, 3)
        elif family == "steel_composite":
            d_default = max(1.25, round(avg_span_m / (24.0 if is_cont else 20.0), 2))
        else:
            d_default = max(1.35, avg_span_m / 13.5)
        if has_geo and g_deck.get("D_super_m") is not None:
            d_m = _num(g_deck.get("D_super_m"), d_default)
        else:
            d_m = _num(S_res.get("Dsup") or S_res.get("D") or (None if d_auto else P.get("Dman")), d_default)
        super_depth_mm = round(_clamp(d_m * 1000.0, 550.0, 6500.0))
        if family == "rcc_slab":
            slab_thk_mm = super_depth_mm

    # Girders (1:1 Locked to `geometry_3d.tbeam_girder` when present!)
    if family in ("psc_box", "rcc_slab", "box_culvert"):
        n_girders = 1
        girder_spacing_mm = 0.0
        girder_y_mm = [0.0]
    elif has_geo and g_tb:
        n_girders = max(2, int(round(_num(g_tb.get("num_girders"), 4))))
        girder_spacing_mm = round(_num(g_tb.get("girder_spacing_m"), (deck_w_mm - 2400.0) / max(1, n_girders - 1) / 1000.0) * 1000.0)
        g_ys_raw = g_tb.get("girder_y_m") if isinstance(g_tb.get("girder_y_m"), list) else []
        if len(g_ys_raw) >= 2:
            girder_y_mm = [round(_num(y, 0.0) * 1000.0) for y in g_ys_raw]
            n_girders = len(girder_y_mm)
        else:
            girder_y_mm = [round(-0.5 * (n_girders - 1) * girder_spacing_mm + k * girder_spacing_mm) for k in range(n_girders)]
    else:
        ng_ov = int(round(_num(P.get("midasNgOv") or P.get("nG") or P.get("numGirders"), 0))) if (P.get("midasNgOv") or P.get("nG") or P.get("numGirders")) else 0
        if ng_ov >= 2:
            n_girders = ng_ov
        elif S_res.get("nG") and int(round(_num(S_res.get("nG"), 0))) >= 2:
            n_girders = int(round(_num(S_res.get("nG"), 3)))
        elif btype == "sbox":
            n_girders = 2 if deck_w_mm <= 13500.0 else 3
        elif deck_w_mm <= 9200.0:
            # Standard Indian 2-lane 8.4m–9.0m deck: 3 girders @ 3.00m c/c (1.20m cantilevers per MoRTH / Consultant 45m D&D!)
            n_girders = 3
        else:
            n_girders = max(4, int(round((deck_w_mm - 2400.0) / 2850.0)) + 1)
        cant_each_mm = 1200.0 if (n_girders == 3 and 8000.0 <= deck_w_mm <= 9000.0) else 950.0
        p_gsp_raw = _num(P.get("gSp") or P.get("gSpace") or P.get("girderSpacing"), 0.0)
        p_gsp_mm = round(p_gsp_raw * 1000.0) if 0.0 < p_gsp_raw < 25.0 else round(p_gsp_raw)
        if p_gsp_mm >= 800:
            girder_spacing_mm = p_gsp_mm
        elif S_res.get("sp") and int(round(_num(S_res.get("nG"), n_girders))) == n_girders:
            girder_spacing_mm = round(_num(S_res.get("sp"), 0.0) * 1000.0)
        else:
            girder_spacing_mm = round((deck_w_mm - 2.0 * cant_each_mm) / max(1, n_girders - 1)) if n_girders > 1 else 0.0
        girder_y_mm = [round(-0.5 * (n_girders - 1) * girder_spacing_mm + k * girder_spacing_mm) for k in range(n_girders)]

    if has_geo and g_tb:
        web_thk_mm = round(_clamp(_num(g_tb.get("web_bw_m"), 0.30 if family == "psc_igirder" else 0.35) * 1000.0, 220.0, 700.0))
        bulb_w_mm = round(_num(g_tb.get("bulb_w_m"), (0.90 if avg_span_m >= 35.0 else 0.70) if family == "psc_igirder" else max(web_thk_mm / 1000.0 + 0.18, 0.48)) * 1000.0)
        bulb_h_mm = round(_clamp(_num(g_tb.get("bulb_h_m"), (0.45 if avg_span_m >= 35.0 else 0.34) if family == "psc_igirder" else (super_depth_mm - slab_thk_mm) * 0.19 / 1000.0) * 1000.0, 180.0, 500.0))
    elif family == "psc_igirder":
        web_thk_mm = round(_clamp(_num(S_res.get("bw"), 0.30 if avg_span_m >= 28.0 else 0.28) * 1000.0, 260.0, 500.0))
        bulb_w_mm = 900.0 if avg_span_m >= 35.0 else (750.0 if avg_span_m >= 26.0 else 650.0)
        bulb_h_mm = 450.0 if avg_span_m >= 35.0 else 340.0
    else:
        web_thk_mm = round(_clamp(_num(S_res.get("bw"), 0.40 if avg_span_m > 16 else 0.35) * 1000.0, 300.0, 600.0))
        bulb_w_mm = round(max(web_thk_mm + 200.0, round(web_thk_mm * 1.5 / 50.0) * 50.0))
        bulb_h_mm = round(_clamp((super_depth_mm - slab_thk_mm) * 0.19, 220.0, 320.0))
    top_flange_w_mm = 1000.0 if (family == "psc_igirder" and avg_span_m >= 35.0) else (850.0 if family == "psc_igirder" else max(bulb_w_mm, web_thk_mm + 300.0))
    end_block_w_mm = bulb_w_mm if family == "psc_igirder" else max(bulb_w_mm, web_thk_mm + 200.0)
    end_block_len_mm = 1800.0 if avg_span_m >= 35.0 else (1500.0 if avg_span_m >= 24.0 else 1200.0)
    taper_len_mm = 2000.0 if avg_span_m >= 35.0 else (1500.0 if avg_span_m >= 24.0 else 1200.0)
    brg_edge_offset_mm = 750.0 if avg_span_m >= 35.0 else (600.0 if avg_span_m >= 24.0 else 450.0)
    end_xg_w_mm = 400.0 if avg_span_m >= 30.0 else 350.0
    end_xg_h_mm = round(max(850.0, super_depth_mm - 250.0))
    int_xg_w_mm = 300.0 if avg_span_m >= 30.0 else 250.0
    int_xg_h_mm = round(max(800.0, super_depth_mm - 250.0))
    int_xg_count = max(0, int(round(_num(P.get("midasDiaph"), 0))) or (2 if avg_span_m >= 36.0 else (1 if avg_span_m >= 20.0 else 0)))

    # Steel Composite exact plate thicknesses (EXPERIENCE.md #16: NEVER inflate plate thickness!)
    if has_geo and g_st:
        steel_spec_mm = {
            "hw_mm": round(max(650.0, _num(g_st.get("hw_m"), (super_depth_mm - slab_thk_mm - 110.0) / 1000.0) * 1000.0)),
            "tw_mm": _clamp(round(_num(g_st.get("tw_m"), 0.018) * 1000.0), 10.0, 45.0),
            "bft_mm": _clamp(round(_num(g_st.get("bft_m"), 0.42) * 1000.0), 260.0, 1000.0),
            "tft_mm": _clamp(round(_num(g_st.get("tft_m"), 0.024) * 1000.0), 14.0, 75.0),
            "bfb_mm": _clamp(round(_num(g_st.get("bfb_m"), 0.52) * 1000.0), 300.0, 3600.0),
            "tfb_mm": _clamp(round(_num(g_st.get("tfb_m"), 0.028) * 1000.0), 16.0, 85.0),
            "haunch_mm": round(_num(g_st.get("haunch_m"), 0.06) * 1000.0),
            "brace_spc_mm": round(_clamp(_num(g_st.get("brace_sp_m"), 5.0) * 1000.0, 2500.0, 9000.0)),
        }
    else:
        st_sec = S_res.get("sec") if isinstance(S_res.get("sec"), dict) else {}
        man_st = P.get("steelSecAuto") is False
        hw_mm = round(max(800.0, super_depth_mm - slab_thk_mm - 110.0))
        tw_st_mm = round(_num(P.get("stWebThkMm") if man_st else (st_sec.get("tw", 0.016) * 1000.0), 16.0))
        bft_mm = round(_num(P.get("stTopFlgWMm") if man_st else (st_sec.get("bft", 0.42) * 1000.0), 420.0))
        tft_mm = round(_num(P.get("stTopFlgThkMm") if man_st else (st_sec.get("tft", 0.025) * 1000.0), 25.0))
        bfb_mm = round(_num(P.get("stBotFlgWMm") if man_st else (st_sec.get("bfb", 0.52) * 1000.0), 520.0))
        tfb_mm = round(_num(P.get("stBotFlgThkMm") if man_st else (st_sec.get("tfb", 0.032) * 1000.0), 32.0))
        steel_spec_mm = {
            "hw_mm": hw_mm,
            "tw_mm": _clamp(tw_st_mm, 10.0, 40.0),
            "bft_mm": _clamp(bft_mm, 280.0, 900.0),
            "tft_mm": _clamp(tft_mm, 16.0, 65.0),
            "bfb_mm": _clamp(bfb_mm, 320.0, 1200.0),
            "tfb_mm": _clamp(tfb_mm, 20.0, 80.0),
            "haunch_mm": 65.0,
            "brace_spc_mm": round(_clamp(_num(P.get("stBraceSpM"), 5.0) * 1000.0, 3000.0, 8000.0)),
        }

    # PSC Box Girder spine dimensions
    if has_geo and g_pb:
        psc_cells = max(1, int(round(_num(g_pb.get("cells"), 2 if deck_w_mm > 12500.0 else 1))))
        psc_box_mm = {
            "cells": float(psc_cells),
            "top_slab_mm": round(max(220.0, _num(g_pb.get("top_slab_m"), slab_thk_mm / 1000.0) * 1000.0)),
            "bot_slab_mm": round(_clamp(_num(g_pb.get("bot_slab_m"), super_depth_mm * 0.11 / 1000.0) * 1000.0, 200.0, 450.0)),
            "web_thk_mm": round(_clamp(_num(g_pb.get("web_thk_m"), 0.38) * 1000.0, 280.0, 600.0)),
            "w_top_box_mm": round(_num(g_pb.get("w_top_box_m"), max(deck_w_mm * 0.62, deck_w_mm - 2600.0) / 1000.0) * 1000.0),
            "w_bot_box_mm": round(_num(g_pb.get("w_bot_box_m"), max(deck_w_mm * 0.44, deck_w_mm - 4200.0) / 1000.0) * 1000.0),
        }
    else:
        psc_cells = 2 if deck_w_mm > 12500.0 else 1
        psc_box_mm = {
            "cells": float(psc_cells),
            "top_slab_mm": max(240.0, slab_thk_mm),
            "bot_slab_mm": round(_clamp(super_depth_mm * 0.12, 220.0, 380.0)),
            "web_thk_mm": round(_clamp(_num(S_res.get("tw"), 0.40) * 1000.0, 320.0, 550.0)),
            "w_top_box_mm": round(max(deck_w_mm * 0.62, deck_w_mm - 2600.0)),
            "w_bot_box_mm": round(max(deck_w_mm * 0.44, deck_w_mm - 4200.0)),
        }

    # Truss & Long-Span Structural Geometry for Authentic SH01 Elevation (Truss / Arch / CS / Extradosed / Suspension!)
    truss_spec_mm: dict[str, Any] = {}
    if g_tr or btype == "truss":
        truss_spec_mm = {
            "through": bool(g_tr.get("through", (P.get("tdeck") or "through") != "deck")),
            "subtype": str(g_tr.get("subtype") or P.get("tsub") or "warren").lower(),
            "height_mm": round(max(4500.0, _num(g_tr.get("height_m"), max(6.8, avg_span_m * 0.14)) * 1000.0)),
            "plane_spacing_mm": round(_num(g_tr.get("plane_spacing_m"), (cway_w_mm + 1400.0) / 1000.0) * 1000.0),
            "panels": max(4, int(round(_num(g_tr.get("panels"), max(6, round(avg_span_m / 6.0)))))),
            "chord_b_mm": round(_num(g_tr.get("chord_b_m"), 0.48) * 1000.0),
        }
    longspan_spec_mm: dict[str, Any] = {}
    if g_ls or btype in ("arch", "cs", "extra", "susp"):
        lm_def = spans_mm[1] / 1000.0 if (len(spans_mm) >= 3) else (total_len_mm / 1000.0)
        longspan_spec_mm = {
            "Lm_mm": round(_num(g_ls.get("Lm_m"), lm_def) * 1000.0),
            "Ls_mm": round(_num(g_ls.get("Ls_m"), (spans_mm[0] / 1000.0) if len(spans_mm) >= 3 else 0.0) * 1000.0),
            "hp_above_deck_mm": round(_num(g_ls.get("hp_above_deck_m"), 0.12 * lm_def if btype == "extra" else 0.22 * lm_def) * 1000.0),
            "sag_mm": round(_num(g_ls.get("sag_m"), lm_def / (6.0 if btype == "arch" else 10.0)) * 1000.0),
            "stay_arrangement": str(g_ls.get("stay_arrangement") or P.get("csArr") or "semi"),
            "cs_composite": bool(g_ls.get("cs_composite", btype == "cs" and P.get("csDeck") == "comp")),
            "arch_bt_mm": round(_num(g_ls.get("arch_bt_m"), (cway_w_mm + 1400.0) / 1000.0) * 1000.0),
            "arch_rib_b_mm": round(_num(g_ls.get("arch_rib_b_m"), 1.15) * 1000.0),
            "hanger_sp_mm": round(_num(g_ls.get("hanger_sp_m"), 10.0) * 1000.0),
            "pylon_bl_mm": round(_num(g_ls.get("pylon_bl_m"), 3.2) * 1000.0),
            "pylon_bt_mm": round(_num(g_ls.get("pylon_bt_m"), 2.4) * 1000.0),
        }

    # Exact 3D Bearings & Pedestals
    brg_size_mm = int(round(_num(g_brg.get("brg_w_m"), 0.45) * 1000.0)) if (has_geo and g_brg) else 450
    brg_thk_mm = int(round(_num(g_brg.get("brg_h_m"), 0.15) * 1000.0)) if (has_geo and g_brg) else 150
    ped_size_mm = int(round(_num(g_brg.get("ped_w_m"), 0.68) * 1000.0)) if (has_geo and g_brg) else 680
    ped_thk_mm = int(round(_num(g_brg.get("ped_h_m"), 0.35) * 1000.0)) if (has_geo and g_brg) else 350
    pier_twin_offset_mm = round(_num(g_brg.get("pier_twin_offset_m"), 0.0 if is_cont else 0.45) * 1000.0) if (has_geo and g_brg) else (0.0 if is_cont else 450.0)
    bearing_y_mm = (
        [round(_num(y, 0.0) * 1000.0) for y in (g_brg.get("y_positions_m") or [])]
        if (has_geo and isinstance(g_brg.get("y_positions_m"), list) and len(g_brg.get("y_positions_m") or []) >= 1)
        else (list(girder_y_mm) if len(girder_y_mm) > 1 else [-round(0.32 * deck_w_mm), round(0.32 * deck_w_mm)])
    )
    brg_stack_mm = float(ped_thk_mm + brg_thk_mm)

    # Substructure (Pier & Abutment — 1:1 Locked via Canonical 3D-to-2D State Resolver, K-231!)
    from app.component_shape_settings import compute_auto_pier_wall_dims, resolve_bridge_3d_to_2d_state

    sync_state = resolve_bridge_3d_to_2d_state(
        app_P=P,
        app_res=res,
        geometry_3d=geo if has_geo else None,
        component_shapes=payload.get("component_shapes") if isinstance(payload.get("component_shapes"), dict) else None,
        default_pier="multi",
        default_found="pile",
    )
    pier_type = sync_state["pier_type"]
    abut_type = sync_state["abut_type"]
    pier_wall_cutwater = sync_state["pier_wall_cutwater"]
    pier_cap_profile = sync_state["pier_cap_profile"]
    pier_col_collar = bool(sync_state["pier_col_collar"])
    abut_cap_profile = sync_state["abut_cap_profile"]
    footing_profile = sync_state["footing_profile"]
    wing_wall_type = sync_state["wing_wall_type"]
    deck_camber_type = sync_state["deck_camber_type"]
    deck_camber_pct = float(sync_state["deck_camber_pct"])
    bearing_style = sync_state["bearing_style"]
    eff_comp_shapes = dict(sync_state["shapes"])

    if has_geo and g_pier0:
        pier_col_dia_mm = round(_num(g_pier0.get("col_dia_m"), 1.20) * 1000.0)
        raw_col_y = [round(_num(y, 0.0) * 1000.0) for y in (g_pier0.get("col_y_m") or [])]
        if pier_type == "circ":
            pier_n_cols = 1
            pier_col_y_mm = [0.0]
        elif pier_type == "multi":
            pier_n_cols = len(raw_col_y) if len(raw_col_y) >= 2 else sync_state["pier_n_cols"]
            if len(raw_col_y) >= 2:
                pier_col_y_mm = raw_col_y
            else:
                _cl_t = round(_num(g_pier0.get("cap_l_trans_m"), max(deck_w_mm / 1000.0 - 0.6, 6.4)) * 1000.0)
                sp_c = (_cl_t - pier_col_dia_mm - 1100.0) / max(1, pier_n_cols - 1)
                pier_col_y_mm = [round(-0.5 * (pier_n_cols - 1) * sp_c + k * sp_c) for k in range(pier_n_cols)]
        elif pier_type == "pylon":
            pier_n_cols = len(raw_col_y) if len(raw_col_y) >= 2 else 2
            pier_col_y_mm = raw_col_y if len(raw_col_y) >= 2 else [-round(0.45 * deck_w_mm), +round(0.45 * deck_w_mm)]
        else:
            pier_n_cols = 1
            pier_col_y_mm = [0.0]
        pier_wall_t_mm = round(_num(g_pier0.get("pylon_bl_m") if pier_type == "pylon" else g_pier0.get("col_dia_m"), 1.20) * 1000.0)
        if pier_type == "hammer":
            pier_wall_w_mm = round(_num(g_pier0.get("wall_len_trans_m"), (2700.0 + pier_wall_t_mm) / 1000.0) * 1000.0)
        else:
            pier_wall_w_mm = round(_num(g_pier0.get("wall_len_trans_m"), max(deck_w_mm / 1000.0 - 0.9, 4.0)) * 1000.0)
        pier_cap_w_long_mm = round(_num(g_pier0.get("cap_w_long_m"), max(pier_col_dia_mm / 1000.0 + 0.85, 2.1)) * 1000.0)
        pier_cap_l_trans_mm = round(_num(g_pier0.get("cap_l_trans_m"), max(deck_w_mm / 1000.0 - 0.6, 6.4)) * 1000.0)
        pier_cap_h_mm = round(_num(g_pier0.get("cap_h_m"), 1.85 if pier_type == "hammer" else (0.85 if pier_type == "wall" else 1.35)) * 1000.0)
    else:
        from app.component_shape_settings import resolve_live_foundation_dims
        _live_pf = resolve_live_foundation_dims(P, res, None, is_abut=False)
        _live_af = resolve_live_foundation_dims(P, res, None, is_abut=True)
        pier_res = res.get("pier") if isinstance(res.get("pier"), dict) else {}
        pier_best = pier_res.get("best") if isinstance(pier_res.get("best"), dict) else {}
        raw_pt_in = _num(P.get("pierT") or P.get("pierD") or pier_best.get("d"), 0.0)
        if 0.0 < raw_pt_in < 20.0:
            raw_pt_in *= 1000.0
        _auto_pw = compute_auto_pier_wall_dims(
            bridge_type=btype,
            deck_w_mm=deck_w_mm,
            cw_w_mm=cway_w_mm,
            n_girders=n_girders,
            g_sp_mm=girder_spacing_mm,
            max_span_m=max(spans_mm) / 1000.0 if spans_mm else avg_span_m,
            pier_type=pier_type,
            pier_n_cols=sync_state["pier_n_cols"],
            pier_t_mm=raw_pt_in,
            pier_wall_cutwater=pier_wall_cutwater,
            found_pier=sync_state["found_pier"],
            pier_pile_dia_mm=_live_pf["pile_dia_mm"],
            pier_pile_n_long_in=int(_live_pf["n_long"] or 2),
            pier_pile_n_trans_in=int(_live_pf["n_trans"] or 0),
            skew_deg=skew_deg,
            is_cont=is_cont,
            pier_brg_off_mm=pier_twin_offset_mm,
            ped_w_mm=float(ped_size_mm),
            ped_l_mm=float(ped_size_mm),
        )
        pier_col_dia_mm = float(_auto_pw["pier_t_mm"])
        pier_n_cols = int(_auto_pw["pier_n_cols"])
        pier_wall_t_mm = float(_auto_pw["pier_t_mm"])
        pier_wall_w_mm = float(_auto_pw["pier_wall_l_skew_mm"])
        pier_cap_w_long_mm = float(_auto_pw["pier_cap_w_mm"])
        pier_cap_l_trans_mm = float(_auto_pw["pier_cap_l_skew_mm"])
        pier_cap_h_mm = float(_auto_pw["pier_cap_h_mm"])
        pier_col_y_mm = list(_auto_pw["pier_col_y_mm"])

    # Honor explicit user `P["capD"]` (0.6m .. 3.5m) across both 3D-synced and standalone modes
    _cap_d_in = _num(P.get("capD"), 0.0)
    if 0.6 <= _cap_d_in <= 3.5:
        pier_cap_h_mm = round(_cap_d_in * 1000.0)

    # K-250 Code-Compliant Pile Parameters (Soil 3.0D / Rock 2.5D, >=150mm Overhang, ceil50 Edge)
    _soil_ctx_s = str(P.get("soil") or P.get("soilType") or P.get("foundSoil") or "").lower()
    _is_rock_ctx = bool("rock" in _soil_ctx_s)
    _ovh_raw_ctx = _num(P.get("pileOvh") or P.get("pileOverhang") or P.get("pile_overhang_mm"), 0.0)
    if 0.0 < _ovh_raw_ctx < 10.0:
        _ovh_raw_ctx *= 1000.0
    _ovh_min_ctx = max(150.0, _ovh_raw_ctx)

    # Levels, Hydraulics & Foundations (EXACT 3D RLs — ZERO fake +92m shift when `geometry_3d` is supplied!)
    scour_breaks_m: list[float] = []
    if has_geo:
        is_river = bool(g_hyd.get("is_river", True))
        base_chainage_m = round(_num(geo.get("x0_chainage_m"), 0.0), 3)
        frl_src = (g_spans[0].get("frl_start_m") if g_spans else None)
        if frl_src is None:
            frl_src = g_abut0.get("frl_m") if g_abut0 else g_pier0.get("frl_m")
        frl_m = round(_num(frl_src, _num(P.get("H"), 8.0)), 3)
        soff_src = g_pier0.get("z_soffit_m") if (g_pier0 and g_pier0.get("z_soffit_m") is not None) else (g_abut0.get("z_soffit_m") if g_abut0 else None)
        soffit_rl_m = round(_num(soff_src, frl_m - (super_depth_mm + (0.0 if family == "box_culvert" else wc_thk_mm)) / 1000.0), 3)
        lowest_bed_rl_m = round(_num(g_hyd.get("deepest_bed_rl_m"), -1.2 if is_river else 0.0), 3)
        bank_gl_m = round(_num(g_abut0.get("gl_m") if g_abut0 else None, 0.8 if is_river else 0.0), 3)
        _hyd_gfc = res.get("hydraulics_resolved") if isinstance(res.get("hydraulics_resolved"), dict) else {}
        _sc_tr_g = extract_scour_trace(_hyd_gfc)
        if is_river and g_hyd.get("hfl_rl_m") is not None:
            hfl_m = round(_num(g_hyd.get("hfl_rl_m"), lowest_bed_rl_m + 2.5), 3)
            # HYD-04: Include afflux in vertical clearance / freeboard calculation (matches Stage-1 1:1!)
            _aff_gfc = max(0.0, _num(g_hyd.get("afflux_m"), _num(_hyd_gfc.get("afflux_m"), 0.0)))
            freeboard_m = round(max(0.0, soffit_rl_m - (hfl_m + _aff_gfc)), 3)
        else:
            hfl_m = lowest_bed_rl_m
            freeboard_m = round(max(0.0, soffit_rl_m - lowest_bed_rl_m), 3)
        if not is_river:
            pier_scour_rl_m = lowest_bed_rl_m
            abut_scour_rl_m = bank_gl_m
        elif _is_rock_ctx:
            # IRC:78-2014 Cl. 703.2.2.2: Non-scourable rock bed -> scour = 0, MSL = bed
            pier_scour_rl_m = lowest_bed_rl_m
            abut_scour_rl_m = lowest_bed_rl_m
        else:
            _p_g_src = (
                g_hyd.get("pier_scour_rl_m")
                if g_hyd.get("pier_scour_rl_m") is not None
                else (_sc_tr_g.get("pier_msl_m") if _sc_tr_g.get("pier_msl_m") is not None else _hyd_gfc.get("pier_scour_rl_m"))
            )
            _a_g_src = (
                g_hyd.get("abut_scour_rl_m")
                if g_hyd.get("abut_scour_rl_m") is not None
                else (_sc_tr_g.get("abut_msl_m") if _sc_tr_g.get("abut_msl_m") is not None else _hyd_gfc.get("abut_scour_rl_m"))
            )
            pier_scour_rl_m = round(_num(_p_g_src, lowest_bed_rl_m), 3)
            if _a_g_src is not None:
                abut_scour_rl_m = round(_num(_a_g_src, pier_scour_rl_m), 3)
            else:
                abut_scour_rl_m = irc78_manual_scour(
                    max(0.0, lowest_bed_rl_m - pier_scour_rl_m), lowest_bed_rl_m, hfl_m,
                    n_spans=n_spans, abut_type=str(P.get("abutType") or "wall"), soil=_soil_ctx_s, is_river=True,
                )["abut_msl_m"]
        scour_breaks_m = [round(_num(v, 0.0), 3) for v in (g_hyd.get("scour_breaks_m") or [])]

        pf_raw = g_pier0.get("foundation") if isinstance(g_pier0.get("foundation"), dict) else {}
        af_raw = g_abut0.get("foundation") if isinstance(g_abut0.get("foundation"), dict) else {}
        pf_src = pf_raw or af_raw
        af_src = af_raw or pf_raw

        def _norm_fnd_kind(raw_k: Any) -> str:
            ks = str(raw_k or "pile").lower().strip()
            if ks in ("pile", "open", "well", "raft"):
                return ks
            if "well" in ks:
                return "well"
            if "open" in ks or "spread" in ks:
                return "open"
            if "raft" in ks:
                return "raft"
            return "pile"

        if family == "box_culvert":
            pier_found_kind = abut_found_kind = found_kind = "raft"
        else:
            pier_found_kind = _norm_fnd_kind(pf_src.get("kind"))
            abut_found_kind = _norm_fnd_kind(af_src.get("kind"))
            found_kind = pier_found_kind if pf_raw else abut_found_kind

        pier_cap_fnd_w_mm = round(_num(pf_src.get("cap_w_long_m"), 5.0) * 1000.0)
        pier_cap_fnd_l_mm = round(_num(pf_src.get("cap_l_trans_m"), max(pier_cap_l_trans_mm / 1000.0, 7.6)) * 1000.0)
        pier_cap_fnd_h_mm = round(_num(pf_src.get("cap_h_m"), 1.5) * 1000.0)
        pier_fnd_top_rl_m = round(_num(pf_src.get("cap_top_rl_m"), lowest_bed_rl_m), 3)
        pier_founding_rl_m = round(_num(pf_src.get("toe_rl_m"), pier_fnd_top_rl_m - pier_cap_fnd_h_mm / 1000.0), 3)
        from app.component_shape_settings import parse_pile_dia_from_found_key
        _pf_dia_hint = parse_pile_dia_from_found_key(P.get("foundPier") or P.get("found")) or 1200.0
        _af_dia_hint = parse_pile_dia_from_found_key(P.get("foundAbut") or P.get("found")) or 1200.0
        _af_d_raw_g = _num(P.get("afD"), 0.0)
        if 0.4 <= _af_d_raw_g <= 2.5:
            _af_dia_hint = round(_af_d_raw_g * 1000.0)
        elif 400.0 <= _af_d_raw_g <= 2500.0:
            _af_dia_hint = round(_af_d_raw_g)
        pier_pile_dia_mm = round(_num(pf_src.get("Dp"), _pf_dia_hint / 1000.0) * 1000.0)
        pier_pile_n_long = max(1, int(round(_num(pf_src.get("n_long"), 2))))
        pier_pile_n_trans = max(1, int(round(_num(pf_src.get("n_trans"), 4))))
        _s_min_p_g = round((2.5 if _is_rock_ctx else 3.0) * pier_pile_dia_mm)
        _p_edge_g = float(math.ceil((0.5 * pier_pile_dia_mm + _ovh_min_ctx) / 50.0) * 50.0)
        pier_pile_pitch_long_mm = round(max(_s_min_p_g, _num(pf_src.get("pitch_long_m"), 0.0) * 1000.0 or _s_min_p_g))
        pier_pile_pitch_trans_mm = round(max(_s_min_p_g, _num(pf_src.get("pitch_trans_m"), 0.0) * 1000.0 or _s_min_p_g))
        if pier_found_kind == "pile":
            pier_cap_fnd_w_mm = round(max(pier_cap_fnd_w_mm, (pier_pile_n_long - 1) * pier_pile_pitch_long_mm + 2.0 * _p_edge_g))
            pier_cap_fnd_l_mm = round(max(pier_cap_fnd_l_mm, (pier_pile_n_trans - 1) * pier_pile_pitch_trans_mm + 2.0 * _p_edge_g))
        pier_pile_len_mm = round(max(3000.0, _num(pf_src.get("pile_len_m"), 12.5) * 1000.0))

        abut_cap_fnd_w_mm = round(_num(af_src.get("cap_w_long_m"), 5.0) * 1000.0)
        abut_cap_fnd_l_mm = round(_num(af_src.get("cap_l_trans_m"), (deck_w_mm + 800.0) / 1000.0) * 1000.0)
        abut_cap_fnd_h_mm = round(_num(af_src.get("cap_h_m"), 1.5) * 1000.0)
        abut_fnd_top_rl_m = round(_num(af_src.get("cap_top_rl_m"), bank_gl_m), 3)
        abut_founding_rl_m = round(_num(af_src.get("toe_rl_m"), abut_fnd_top_rl_m - abut_cap_fnd_h_mm / 1000.0), 3)
        abut_pile_dia_mm = round(_num(af_src.get("Dp"), _af_dia_hint / 1000.0) * 1000.0)
        abut_pile_n_long = max(1, int(round(_num(af_src.get("n_long"), 2))))
        abut_pile_n_trans = max(1, int(round(_num(af_src.get("n_trans"), 3))))
        _s_min_a_g = round((2.5 if _is_rock_ctx else 3.0) * abut_pile_dia_mm)
        _a_edge_g = float(math.ceil((0.5 * abut_pile_dia_mm + _ovh_min_ctx) / 50.0) * 50.0)
        abut_pile_pitch_long_mm = round(max(_s_min_a_g, _num(af_src.get("pitch_long_m"), 0.0) * 1000.0 or _s_min_a_g))
        abut_pile_pitch_trans_mm = round(max(_s_min_a_g, _num(af_src.get("pitch_trans_m"), 0.0) * 1000.0 or _s_min_a_g))
        if abut_found_kind == "pile":
            abut_cap_fnd_w_mm = round(max(abut_cap_fnd_w_mm, (abut_pile_n_long - 1) * abut_pile_pitch_long_mm + 2.0 * _a_edge_g))
            abut_cap_fnd_l_mm = round(max(abut_cap_fnd_l_mm, (abut_pile_n_trans - 1) * abut_pile_pitch_trans_mm + 2.0 * _a_edge_g))
        abut_pile_len_mm = round(max(3000.0, _num(af_src.get("pile_len_m"), 12.0) * 1000.0))

        well_src = pf_src if pier_found_kind == "well" else (af_src if abut_found_kind == "well" else {})
        well_outer_d_mm = round(_num(well_src.get("D_outer_m"), 6.0) * 1000.0)
        well_inner_d_mm = round(_num(well_src.get("D_inner_m"), 4.4) * 1000.0)
        pier_n_wells = max(1, int(round(_num(pf_src.get("n_wells"), 1))))
        abut_n_wells = max(1, int(round(_num(af_src.get("n_wells"), 1))))
        pier_well_len_mm = round(max(3000.0, _num(pf_src.get("well_len_m"), max(4.0, pier_fnd_top_rl_m - pier_cap_fnd_h_mm / 1000.0 - pier_founding_rl_m)) * 1000.0))
        abut_well_len_mm = round(max(3000.0, _num(af_src.get("well_len_m"), max(4.0, abut_fnd_top_rl_m - abut_cap_fnd_h_mm / 1000.0 - abut_founding_rl_m)) * 1000.0))
        abut_well_outer_d_mm = round(_num(af_src.get("D_outer_m"), well_outer_d_mm / 1000.0) * 1000.0)
        abut_well_inner_d_mm = round(_num(af_src.get("D_inner_m"), well_inner_d_mm / 1000.0) * 1000.0)

        if g_pier0 and g_pier0.get("shaft_h_m") is not None:
            # For pylon towers, shaft_h_m includes above-deck tower; cap-to-fnd height is z_cap_bot - fnd.cap_top
            if pier_type == "pylon":
                pier_shaft_h_mm = round(max(2400.0, (_num(g_pier0.get("z_cap_bot_m"), soffit_rl_m - 2.5) - pier_fnd_top_rl_m) * 1000.0))
            else:
                pier_shaft_h_mm = round(max(1600.0, _num(g_pier0.get("shaft_h_m"), 4.1) * 1000.0))
        else:
            z_pier_cap_bot_rl = soffit_rl_m - (brg_stack_mm + pier_cap_h_mm) / 1000.0
            pier_shaft_h_mm = round(max(2200.0, (z_pier_cap_bot_rl - pier_fnd_top_rl_m) * 1000.0))

        abut_stem_t_mm = round(_num(g_abut0.get("stem_thk_m"), 1.0) * 1000.0) if g_abut0 else 1000.0
        abut_cap_h_mm = round(_num(g_abut0.get("cap_h_m"), 0.90) * 1000.0) if g_abut0 else 900.0
        abut_cap_front_proj_mm = round(_num(g_abut0.get("cap_front_proj_m"), 0.55) * 1000.0) if g_abut0 else 550.0
        abut_cap_back_proj_mm = round(_num(g_abut0.get("cap_back_proj_m"), 0.83) * 1000.0) if g_abut0 else 830.0
        dirt_wall_t_mm = round(_num(g_abut0.get("dirt_wall_thk_m"), 0.35) * 1000.0) if g_abut0 else 350.0
        dirt_wall_h_mm = round(_num(g_abut0.get("dirt_wall_h_m"), (super_depth_mm + brg_stack_mm) / 1000.0) * 1000.0) if g_abut0 else round(super_depth_mm + brg_stack_mm)
        return_wall_t_mm = round(_num(g_abut0.get("return_wall_thk_m"), 0.40) * 1000.0) if g_abut0 else 400.0
        return_wall_len_mm = round(_num(g_abut0.get("return_wall_len_m"), 3.60) * 1000.0) if g_abut0 else 3600.0
        approach_slab_len_mm = round(_num(g_abut0.get("approach_slab_len_m"), 3.50) * 1000.0) if g_abut0 else 3500.0
        approach_slab_thk_mm = round(_num(g_abut0.get("approach_slab_thk_m"), 0.30) * 1000.0) if g_abut0 else 300.0
        abut_cap_w_mm = round(max(abut_stem_t_mm, abut_cap_front_proj_mm + abut_cap_back_proj_mm))
        if g_abut0 and g_abut0.get("stem_h_m") is not None:
            abut_stem_h_mm = round(max(1600.0, _num(g_abut0.get("stem_h_m"), 4.7) * 1000.0))
        else:
            z_abut_cap_bot_rl = soffit_rl_m - (brg_stack_mm + abut_cap_h_mm) / 1000.0
            abut_stem_h_mm = round(max(2200.0, (z_abut_cap_bot_rl - abut_fnd_top_rl_m) * 1000.0))
    else:
        # HYD-20: Standalone fallback aligned with Stage-1 hydraulics_resolved (no -1.4m unexplained drop, no double scour!)
        _hyd_s1 = res.get("hydraulics_resolved") if isinstance(res.get("hydraulics_resolved"), dict) else {}
        sc_s1 = res.get("siteCtx") if isinstance(res.get("siteCtx"), dict) else {}
        is_river = bool(_hyd_s1.get("is_river")) if "is_river" in _hyd_s1 else bool(P.get("river", True))
        base_chainage_m = 100.0
        explicit_frl = _hyd_s1.get("frl_ref_m") if _hyd_s1.get("frl_ref_m") is not None else (P.get("frl") if P.get("frl") is not None else P.get("FRL"))
        raw_frl = _num(explicit_frl if explicit_frl is not None else P.get("H"), 100.0)
        datum_shift = (100.0 - raw_frl) if (explicit_frl is None and raw_frl < 45.0) else 0.0
        frl_m = round(raw_frl + datum_shift, 3)
        # Soffit = FRL - wearing coat - designed concrete depth D (box culverts carry their own fill/cover depth).
        soffit_rl_m = round(frl_m - (super_depth_mm + (0.0 if family == "box_culvert" else wc_thk_mm)) / 1000.0, 3)
        clr_h_m = _clamp(_num(P.get("H"), 8.0), 4.5, 22.0)
        explicit_bed = _hyd_s1.get("deepest_bed_rl_m") if _hyd_s1.get("deepest_bed_rl_m") is not None else (P.get("bed") if P.get("bed") is not None else P.get("bedRL"))
        lowest_bed_rl_m = round(_num(explicit_bed, frl_m - clr_h_m), 3)
        bank_gl_m = round(_num(P.get("bankGL"), lowest_bed_rl_m + (1.40 if is_river else 0.0)), 3)
        explicit_hfl = _hyd_s1.get("hfl_rl_m") if _hyd_s1.get("hfl_rl_m") is not None else (P.get("hfl") if P.get("hfl") is not None else P.get("HFL"))
        if is_river:
            hfl_m = round(_num(explicit_hfl, min(soffit_rl_m - 1.20, lowest_bed_rl_m + max(2.4, (soffit_rl_m - lowest_bed_rl_m) * 0.56))), 3)
            _aff_s1 = max(0.0, _num(_hyd_s1.get("afflux_m"), _num(sc_s1.get("afflux"), 0.0)))
            freeboard_m = round(max(0.0, soffit_rl_m - (hfl_m + _aff_s1)), 3)
        else:
            hfl_m = lowest_bed_rl_m
            freeboard_m = round(max(0.0, soffit_rl_m - lowest_bed_rl_m), 3)
        # K-252: Consume hydraulics_resolved.scour_trace / SSOT first; manual fallback uses HFL datum (NO bed - 0.635*scour & NO 1.27/2 on 1-span!)
        _sc_tr_s1 = extract_scour_trace(_hyd_s1)
        if not is_river:
            scour_d_m = 0.0
            pier_scour_rl_m = lowest_bed_rl_m
            abut_scour_rl_m = bank_gl_m
        elif _is_rock_ctx:
            scour_d_m = 0.0
            pier_scour_rl_m = lowest_bed_rl_m
            abut_scour_rl_m = lowest_bed_rl_m
        else:
            _p_s1_src = (
                _sc_tr_s1.get("pier_msl_m")
                if _sc_tr_s1.get("pier_msl_m") is not None
                else (_hyd_s1.get("pier_scour_rl_m") if _hyd_s1.get("pier_scour_rl_m") is not None else sc_s1.get("pierScourRL"))
            )
            _a_s1_src = (
                _sc_tr_s1.get("abut_msl_m")
                if _sc_tr_s1.get("abut_msl_m") is not None
                else (_hyd_s1.get("abut_scour_rl_m") if _hyd_s1.get("abut_scour_rl_m") is not None else sc_s1.get("abutScourRL"))
            )
            if _p_s1_src is not None:
                pier_scour_rl_m = round(_num(_p_s1_src, lowest_bed_rl_m), 3)
                if _a_s1_src is not None:
                    abut_scour_rl_m = round(_num(_a_s1_src, pier_scour_rl_m), 3)
                else:
                    abut_scour_rl_m = irc78_manual_scour(
                        max(0.0, lowest_bed_rl_m - pier_scour_rl_m), lowest_bed_rl_m, hfl_m,
                        n_spans=n_spans, abut_type=str(P.get("abutType") or "wall"), soil=_soil_ctx_s, is_river=True,
                    )["abut_msl_m"]
                scour_d_m = round(max(0.0, lowest_bed_rl_m - pier_scour_rl_m), 3)
            else:
                scour_d_m = max(0.0, _num(_hyd_s1.get("eff_scour_below_bed_m"), _num(P.get("scour"), 3.2 if n_spans > 1 else 2.2)))
                _man_s1 = irc78_manual_scour(
                    scour_d_m, lowest_bed_rl_m, hfl_m,
                    n_spans=n_spans, abut_type=str(P.get("abutType") or "wall"), soil=_soil_ctx_s, is_river=True,
                )
                pier_scour_rl_m = _man_s1["pier_msl_m"]
                abut_scour_rl_m = _man_s1["abut_msl_m"]

        def _norm_p_fnd(val: Any, fallback: str = "pile") -> str:
            ks = str(val or "").lower().strip()
            if not ks or ks == "auto":
                return fallback
            if "well" in ks or "caisson" in ks:
                return "well"
            if "open" in ks or "spread" in ks or "shallow" in ks or "footing" in ks:
                return "open"
            if "raft" in ks:
                return "raft"
            if "pile" in ks:
                return "pile"
            return fallback

        if family == "box_culvert":
            pier_found_kind = abut_found_kind = found_kind = "raft"
        else:
            pier_found_kind = sync_state["found_pier"]
            abut_found_kind = sync_state["found_abut"]
            found_kind = pier_found_kind if n_spans >= 2 else abut_found_kind

        pier_pile_dia_mm = round(_live_pf["pile_dia_mm"])
        abut_pile_dia_mm = round(_live_af["pile_dia_mm"])
        _s_min_p_s = round((2.5 if _is_rock_ctx else 3.0) * pier_pile_dia_mm)
        _s_min_a_s = round((2.5 if _is_rock_ctx else 3.0) * abut_pile_dia_mm)
        pier_pile_n_long = int(_live_pf["n_long"] if (_live_pf["sized_by_user"] and _live_pf["n_long"] > 0) else _auto_pw["pier_pile_n_long"])
        pier_pile_n_trans = int(_live_pf["n_trans"] if (_live_pf["sized_by_user"] and _live_pf["n_trans"] > 0) else _auto_pw["pier_pile_n_trans"])
        pier_pile_pitch_long_mm = round(max(_s_min_p_s, _auto_pw["pile_sp_mm"]))
        pier_pile_pitch_trans_mm = round(max(_s_min_p_s, _auto_pw["pile_sp_trans_mm"]))
        abut_pile_n_long = int(_live_af["n_long"]) if _live_af["n_long"] > 0 else max(2, int(round(_num(P.get("afNl"), 2))))
        abut_pile_n_trans = int(_live_af["n_trans"]) if _live_af["n_trans"] > 0 else max(3, int(math.ceil((deck_w_mm * sec_skew) / _s_min_a_s)))
        abut_pile_pitch_long_mm = round(max(_s_min_a_s, _live_af["pitch_long_mm"] if _live_af.get("pitch_long_mm", 0.0) > 0 else _s_min_a_s))
        abut_pile_pitch_trans_mm = round(max(_s_min_a_s, _live_af["pitch_trans_mm"] if _live_af.get("pitch_trans_mm", 0.0) > 0 else _s_min_a_s))
        pier_pile_len_mm = round(_live_pf["pile_len_mm"]) if _live_pf["pile_len_mm"] > 0 else round(_clamp(_num(P.get("pfLen") or P.get("pileL"), 15.0), 8.0, 32.0) * 1000.0)
        abut_pile_len_mm = round(_live_af["pile_len_mm"]) if _live_af["pile_len_mm"] > 0 else round(_clamp(_num(P.get("afLen") or P.get("abutPileL"), 12.0), 8.0, 28.0) * 1000.0)

        z_pier_cap_top_rl = soffit_rl_m - brg_stack_mm / 1000.0
        z_pier_cap_bot_rl = z_pier_cap_top_rl - pier_cap_h_mm / 1000.0
        pier_fnd_top_rl_m = lowest_bed_rl_m
        pier_shaft_h_mm = round(max(3200.0, (z_pier_cap_bot_rl - lowest_bed_rl_m) * 1000.0))

        abut_cap_h_mm = round(_clamp(_num(P.get("abutCapH"), 0.60 if avg_span_m >= 35.0 else 0.90) * 1000.0, 500.0, 1400.0))
        abut_stem_t_mm = round(_clamp(_num(P.get("abutT"), 1.00 if clr_h_m > 7.5 else 0.90) * 1000.0, 750.0, 1800.0))
        abut_cap_front_proj_mm = round(max(0.5 * abut_stem_t_mm + 200.0, 0.5 * 2000.0 if avg_span_m >= 35.0 else 0.5 * abut_stem_t_mm + 150.0))
        abut_cap_back_proj_mm = round(max(0.5 * abut_stem_t_mm + 350.0, 0.5 * 2000.0 if avg_span_m >= 35.0 else 0.5 * abut_stem_t_mm + 350.0))
        dirt_wall_t_mm = round(_clamp(_num(P.get("dwT"), 0.30 if avg_span_m >= 35.0 else 0.35) * 1000.0, 250.0, 500.0))
        dirt_wall_h_mm = round(super_depth_mm + brg_stack_mm)
        return_wall_t_mm = round(_clamp(_num(P.get("rwT"), 0.45 if avg_span_m >= 35.0 else 0.40) * 1000.0, 300.0, 750.0))
        return_wall_len_mm = round(_clamp(_num(P.get("rwLen"), 8.40 if avg_span_m >= 35.0 else 3.60) * 1000.0, 3000.0, 12000.0))
        approach_slab_len_mm = 3500.0
        approach_slab_thk_mm = 300.0
        abut_cap_w_mm = round(abut_cap_front_proj_mm + abut_cap_back_proj_mm)
        z_abut_cap_bot_rl = z_pier_cap_top_rl - abut_cap_h_mm / 1000.0

        # Pier Foundation dimensions (1:1 locked to live res/P overrides & compute_auto_pier_wall_dims!)
        if pier_found_kind in ("open", "raft"):
            pf_b_def = _live_pf["cap_w_long_mm"] / 1000.0 if _live_pf["cap_w_long_mm"] > 0 else max(_auto_pw["pier_pc_l_mm"] / 1000.0, round(0.62 * max(5.0, frl_m - lowest_bed_rl_m), 2))
            pf_l_def = _live_pf["cap_l_trans_mm"] / 1000.0 if _live_pf["cap_l_trans_mm"] > 0 else (_auto_pw["pier_pc_w_mm"] / 1000.0)
            pier_cap_fnd_w_mm = round(_num(P.get("pfB"), pf_b_def) * 1000.0)
            pier_cap_fnd_l_mm = round(_num(P.get("pfL"), pf_l_def) * 1000.0)
            pier_cap_fnd_h_mm = round(_num(P.get("pfT"), _live_pf["cap_h_mm"] / 1000.0 if _live_pf["cap_h_mm"] > 0 else 1.60) * 1000.0)
        else:
            # K-250: ceil50(0.5*D + max(150mm, ovh_in)) -> 650mm for Ø1000, 750mm for Ø1200 + strict cap_span floor!
            _p_edge = float(math.ceil((0.5 * pier_pile_dia_mm + _ovh_min_ctx) / 50.0) * 50.0)
            _pf_w_min = (pier_pile_n_long - 1) * pier_pile_pitch_long_mm + 2.0 * _p_edge
            _pf_l_min = (pier_pile_n_trans - 1) * pier_pile_pitch_trans_mm + 2.0 * _p_edge
            _pf_w_auto = _pf_w_min if _live_pf["sized_by_user"] else max(_pf_w_min, float(_auto_pw["pier_pc_l_mm"]))
            _pf_l_auto = _pf_l_min if _live_pf["sized_by_user"] else max(_pf_l_min, float(_auto_pw["pier_pc_w_mm"]))
            pier_cap_fnd_w_mm = round(max(_pf_w_min, _live_pf["cap_w_long_mm"] if (_live_pf["sized_by_user"] and _live_pf["cap_w_long_mm"] > 0) else _num(P.get("pfB"), _pf_w_auto / 1000.0) * 1000.0))
            pier_cap_fnd_l_mm = round(max(_pf_l_min, _live_pf["cap_l_trans_mm"] if (_live_pf["sized_by_user"] and _live_pf["cap_l_trans_mm"] > 0) else _num(P.get("pfL"), _pf_l_auto / 1000.0) * 1000.0))
            pier_cap_fnd_h_mm = round(_live_pf["cap_h_mm"] if _live_pf["cap_h_mm"] > 0 else _num(P.get("pfT"), max(1.5, 1.5 * pier_pile_dia_mm / 1000.0)) * 1000.0)

        # Abutment Foundation dimensions (honors `afB`, `afL`, `afT`, `afDf`, live res.ab.f for Open/Raft/Pile/Well!)
        af_df_m = _num(P.get("afDf"), 3.2 if abut_found_kind in ("open", "raft") else 1.2)
        if abut_found_kind in ("open", "raft"):
            # HYD-20: Subtract manual afDf from bank_gl_m (abutment ground level), NOT lowest_bed_rl_m!
            abut_founding_rl_m = round((abut_scour_rl_m if is_river else bank_gl_m) - max(1.5, af_df_m), 3) if P.get("afDf") is None else round(bank_gl_m - af_df_m, 3)
            abut_cap_fnd_h_mm = round(_num(P.get("afT"), _live_af["cap_h_mm"] / 1000.0 if _live_af["cap_h_mm"] > 0 else (2.00 if avg_span_m >= 35.0 else 1.50)) * 1000.0)
            abut_fnd_top_rl_m = round(abut_founding_rl_m + abut_cap_fnd_h_mm / 1000.0, 3)
            h_tot_ab = max(4.5, frl_m - abut_founding_rl_m)
            af_b_def = _live_af["cap_w_long_mm"] / 1000.0 if _live_af["cap_w_long_mm"] > 0 else round(max(5.5, 0.78 * h_tot_ab), 2)
            af_l_def = _live_af["cap_l_trans_mm"] / 1000.0 if _live_af["cap_l_trans_mm"] > 0 else ((deck_w_mm / 1000.0) * sec_skew)
            abut_cap_fnd_w_mm = round(_num(P.get("afB"), af_b_def) * 1000.0)
            abut_cap_fnd_l_mm = round(_num(P.get("afL"), af_l_def) * 1000.0)
        else:
            abut_fnd_top_rl_m = round(bank_gl_m - 1.2, 3)
            _a_edge = float(math.ceil((0.5 * abut_pile_dia_mm + _ovh_min_ctx) / 50.0) * 50.0)
            _af_w_min = (abut_pile_n_long - 1) * abut_pile_pitch_long_mm + 2.0 * _a_edge
            _af_l_min = (abut_pile_n_trans - 1) * abut_pile_pitch_trans_mm + 2.0 * _a_edge
            _af_w_def = max(_af_w_min, _live_af["cap_w_long_mm"] if _live_af["cap_w_long_mm"] > 0 else max(3600.0, _af_w_min))
            _af_l_def = max(_af_l_min, _live_af["cap_l_trans_mm"] if _live_af["cap_l_trans_mm"] > 0 else max((deck_w_mm + 600.0) * sec_skew, _af_l_min))
            abut_cap_fnd_w_mm = round(max(_af_w_min, _num(P.get("afB"), _af_w_def / 1000.0) * 1000.0))
            abut_cap_fnd_l_mm = round(max(_af_l_min, _num(P.get("afL"), _af_l_def / 1000.0) * 1000.0))
            abut_cap_fnd_h_mm = round(_live_af["cap_h_mm"] if _live_af["cap_h_mm"] > 0 else _num(P.get("afT"), max(1.5, 1.5 * abut_pile_dia_mm / 1000.0)) * 1000.0)
            if abut_found_kind == "pile":
                abut_founding_rl_m = round(abut_fnd_top_rl_m - (abut_cap_fnd_h_mm + abut_pile_len_mm) / 1000.0, 3)
            else:
                abut_founding_rl_m = round(abut_scour_rl_m - 4.5, 3)

        well_outer_d_mm = round(_live_pf["well_outer_d_mm"] or _live_af["well_outer_d_mm"] or _num(P.get("wellOD"), 6.0) * 1000.0)
        well_inner_d_mm = round(_live_pf["well_inner_d_mm"] or _live_af["well_inner_d_mm"] or _num(P.get("wellID"), 4.4) * 1000.0)
        pier_n_wells = int(_live_pf["n_wells"] or 1)
        abut_n_wells = int(_live_af["n_wells"] or 1)
        pier_well_len_mm = round(_live_pf["well_len_mm"] or 12000.0)
        abut_well_len_mm = round(_live_af["well_len_mm"] or 12000.0)
        abut_well_outer_d_mm = round(_live_af["well_outer_d_mm"] or well_outer_d_mm)
        abut_well_inner_d_mm = round(_live_af["well_inner_d_mm"] or well_inner_d_mm)
        abut_stem_h_mm = round(max(2400.0, (z_abut_cap_bot_rl - abut_fnd_top_rl_m) * 1000.0))

        if pier_found_kind == "pile":
            pier_founding_rl_m = round(lowest_bed_rl_m - (pier_cap_fnd_h_mm + pier_pile_len_mm) / 1000.0, 3)
        elif pier_found_kind == "well":
            pier_founding_rl_m = round(pier_scour_rl_m - 5.5, 3)
        else:
            pf_df_m = _num(P.get("pfDf"), 2.2)
            # HYD-20: Manual pfDf is total founding depth below bed (GL), NEVER subtract pfDf below pier_scour_rl_m (which double-counted scour!)
            if P.get("pfDf") is not None:
                pier_founding_rl_m = round(lowest_bed_rl_m - pf_df_m, 3)
            else:
                pier_founding_rl_m = round((pier_scour_rl_m if is_river else lowest_bed_rl_m) - pf_df_m, 3)
            pier_fnd_top_rl_m = round(pier_founding_rl_m + pier_cap_fnd_h_mm / 1000.0, 3)
            pier_shaft_h_mm = round(max(2400.0, (z_pier_cap_bot_rl - pier_fnd_top_rl_m) * 1000.0))

    # Check Stage-2 MIDAS Civil NX Verified Run (strictly matching active `btype` per K-44!)
    midas_verified = False
    midas_run_id = ""
    midas_worst_dc = 0.0
    brg_vmax_kn = round(max(650.0, avg_span_m * (deck_w_mm / 1000.0) * 5.2), 0)
    brg_hmax_kn = round(max(180.0, brg_vmax_kn * 0.32), 0)

    res_mod = active_run.get("resolved_model") if isinstance(active_run.get("resolved_model"), dict) else {}
    run_btype = str(res_mod.get("bridge_type") or active_run.get("bridge_type") or "").lower().strip()
    midas_envelopes: dict[str, Any] = {}
    steel_verification: dict[str, Any] = {}
    bearings_by_support: dict[str, dict[str, Any]] = {}
    abut_site_meta: dict[str, dict[str, Any]] = {}
    psc_live_verification: dict[str, Any] = {}
    bearing_schedule_full: dict[str, Any] = {}
    if active_run and (not run_btype or run_btype == btype):
        midas_run_id = str(active_run.get("run_id") or "")
        midas_worst_dc = float(_num(active_run.get("worst_dc"), 0.0))
        # Strict engineering honesty (K-54): NEVER stamp "VERIFIED" if worst_dc > 1.0 or all_pass is False!
        midas_verified = bool(active_run.get("all_pass")) and (0.0 < midas_worst_dc <= 1.0)
        if active_run.get("max_reaction_kn"):
            brg_vmax_kn = round(_num(active_run.get("max_reaction_kn"), brg_vmax_kn), 0)
        fs_run = active_run.get("final_summary") if isinstance(active_run.get("final_summary"), dict) else (
            active_run.get("summary") if isinstance(active_run.get("summary"), dict) else {}
        )
        if isinstance(fs_run.get("midas_envelopes"), dict):
            midas_envelopes = dict(fs_run["midas_envelopes"])
        if isinstance(fs_run.get("steel_verification"), dict):
            steel_verification = dict(fs_run["steel_verification"])
        if isinstance(fs_run.get("psc_live_verification"), dict):
            psc_live_verification = dict(fs_run["psc_live_verification"])
        if isinstance(fs_run.get("bearing_schedule_full"), dict):
            bearing_schedule_full = dict(fs_run["bearing_schedule_full"])
        if isinstance(fs_run.get("bearings_by_support"), dict):
            bearings_by_support = dict(fs_run["bearings_by_support"])
            all_vs = [float(b.get("max_uls_V_kN") or 0.0) for b in bearings_by_support.values()]
            all_hs = [float(b.get("max_uls_H_kN") or 0.0) for b in bearings_by_support.values()]
            if max(all_vs, default=0.0) > 50.0:
                brg_vmax_kn = round(max(all_vs), 0)
            if max(all_hs, default=0.0) > 10.0:
                brg_hmax_kn = round(max(all_hs), 0)
        if isinstance(fs_run.get("abut_site_meta"), dict):
            abut_site_meta = dict(fs_run["abut_site_meta"])

    # Also extract K-89 Per-Side A1/A2 AND K-104 Per-Pier Independent Founding RL & Depth directly from geometry_3d + Stage-1 siteCtx.supportLevels + P overrides
    pier_site_meta: dict[str, dict[str, Any]] = {}
    if has_geo and isinstance(geo.get("piers"), list):
        for p_idx_g, gp_item in enumerate(geo["piers"]):
            if not isinstance(gp_item, dict):
                continue
            pnm = str(gp_item.get("name") or f"P{p_idx_g + 1}").strip().upper()
            gf_i = gp_item.get("foundation") if isinstance(gp_item.get("foundation"), dict) else {}
            gl_i = round(_num(gp_item.get("gl_m"), lowest_bed_rl_m), 3)
            fl_i = round(_num(gf_i.get("toe_rl_m"), _num(gp_item.get("founding_rl_m"), pier_founding_rl_m)), 3)
            fnd_top_i = round(_num(gf_i.get("cap_top_rl_m"), gl_i), 3)
            pier_site_meta[pnm] = {
                "gl_m": gl_i,
                "founding_rl_m": fl_i,
                "eff_df_m": round(_num(gp_item.get("eff_df_m"), gl_i - fl_i), 2),
                "fnd_top_rl_m": fnd_top_i,
                "shaft_h_m": round(_num(gp_item.get("shaft_h_m"), pier_shaft_h_mm / 1000.0), 3),
                "pile_len_m": round(_num(gf_i.get("pile_len_m"), _num(gf_i.get("well_len_m"), pier_pile_len_mm / 1000.0)), 3),
                "well_len_m": round(_num(gf_i.get("well_len_m"), _num(gf_i.get("pile_len_m"), pier_well_len_mm / 1000.0)), 3),
                "scour_rl_m": _num(gp_item.get("scour_rl_m"), pier_scour_rl_m) if is_river else None,
                "is_manual_depth": bool(gp_item.get("is_manual_depth", False)),
                "pier_depth_source": "Manual" if gp_item.get("is_manual_depth") else "Auto (IRC:78)",
                "is_manual_pier_h": bool(gp_item.get("is_manual_pier_h", False)),
                "pier_h_source": str(gp_item.get("pier_h_source") or ""),
            }
    if has_geo and isinstance(geo.get("abutments"), list):
        for a_idx_g, ga_item in enumerate(geo["abutments"]):
            if not isinstance(ga_item, dict):
                continue
            anm = str(ga_item.get("name") or f"A{a_idx_g + 1}").strip().upper()
            gaf_i = ga_item.get("foundation") if isinstance(ga_item.get("foundation"), dict) else {}
            agl_i = round(_num(ga_item.get("gl_m"), bank_gl_m), 3)
            afl_i = round(_num(gaf_i.get("toe_rl_m"), _num(ga_item.get("founding_rl_m"), abut_founding_rl_m)), 3)
            afnd_top_i = round(_num(gaf_i.get("cap_top_rl_m"), abut_fnd_top_rl_m), 3)
            rec_a = dict(abut_site_meta.get(anm) or {})
            rec_a.setdefault("abut_outside_river", bool(ga_item.get("abut_outside_river", False)))
            rec_a.setdefault("abut_pos_label", str(ga_item.get("abut_pos_label") or ("Outside river" if rec_a.get("abut_outside_river") else ("Inside river" if is_river else "Dry bank"))))
            rec_a.update({
                "gl_m": agl_i,
                "founding_rl_m": afl_i,
                "eff_df_m": round(_num(ga_item.get("eff_df_m"), agl_i - afl_i), 2),
                "fnd_top_rl_m": afnd_top_i,
                "pile_len_m": round(_num(gaf_i.get("pile_len_m"), _num(gaf_i.get("well_len_m"), abut_pile_len_mm / 1000.0)), 3),
                "well_len_m": round(_num(gaf_i.get("well_len_m"), _num(gaf_i.get("pile_len_m"), abut_well_len_mm / 1000.0)), 3),
            })
            abut_site_meta[anm] = rec_a

    site_ctx_s1 = res.get("siteCtx") if isinstance(res.get("siteCtx"), dict) else {}
    sup_lvls_s1 = site_ctx_s1.get("supportLevels") if isinstance(site_ctx_s1.get("supportLevels"), list) else []
    for _sl in sup_lvls_s1:
        if not isinstance(_sl, dict):
            continue
        sn = str(_sl.get("name") or "").strip().upper()
        if sn in ("A1", "A2"):
            gl_a_s = round(_num(_sl.get("gl_m"), bank_gl_m), 3)
            fl_a_s = round(_num(_sl.get("founding_rl_m"), abut_founding_rl_m), 3)
            fnd_top_a_s = (
                round(_num(_sl.get("cap_top_rl_m"), abut_fnd_top_rl_m), 3)
                if _sl.get("cap_top_rl_m") is not None
                else (round(fl_a_s + abut_cap_fnd_h_mm / 1000.0, 3) if abut_found_kind in ("open", "raft") else abut_fnd_top_rl_m)
            )
            if sn not in abut_site_meta:
                abut_site_meta[sn] = {
                    "abut_outside_river": bool(_sl.get("abut_outside_river", False)),
                    "abut_pos_label": str(_sl.get("abut_pos_label") or ("Outside river" if _sl.get("abut_outside_river") else ("Inside river" if is_river else "Dry bank"))),
                    "gl_m": gl_a_s,
                    "founding_rl_m": fl_a_s,
                    "fnd_top_rl_m": fnd_top_a_s,
                    "eff_df_m": round(_num(_sl.get("eff_df_m"), gl_a_s - fl_a_s), 2),
                    "scour_rl_m": None if _sl.get("abut_outside_river") else (_num(_sl.get("scour_rl_m"), abut_scour_rl_m) if _sl.get("scour_rl_m") is not None else None),
                }
            elif abut_site_meta[sn].get("fnd_top_rl_m") is None:
                abut_site_meta[sn]["fnd_top_rl_m"] = fnd_top_a_s
        elif sn.startswith("P") and sn[1:].isdigit():
            gl_s = round(_num(_sl.get("gl_m"), lowest_bed_rl_m), 3)
            fl_s = round(_num(_sl.get("founding_rl_m"), pier_founding_rl_m), 3)
            df_s = round(_num(_sl.get("eff_df_m"), gl_s - fl_s), 2)
            rec = pier_site_meta.get(sn) or {}
            rec.update({
                "gl_m": gl_s,
                "founding_rl_m": fl_s,
                "eff_df_m": df_s,
                "scour_rl_m": _num(_sl.get("scour_rl_m"), pier_scour_rl_m) if (_sl.get("scour_rl_m") is not None and is_river) else (pier_scour_rl_m if is_river else None),
                "is_manual_depth": bool(_sl.get("is_manual_depth", rec.get("is_manual_depth", False))),
                "pier_depth_source": str(_sl.get("pier_depth_source") or rec.get("pier_depth_source") or "Auto (IRC:78)"),
                "is_manual_pier_h": bool(_sl.get("is_manual_pier_h", rec.get("is_manual_pier_h", False))),
                "pier_h_source": str(_sl.get("pier_h_source") or rec.get("pier_h_source") or ""),
            })
            if _sl.get("cap_top_rl_m") is not None:
                rec["fnd_top_rl_m"] = round(_num(_sl.get("cap_top_rl_m"), gl_s), 3)
            elif "fnd_top_rl_m" not in rec:
                rec["fnd_top_rl_m"] = round(fl_s + pier_cap_fnd_h_mm / 1000.0, 3) if pier_found_kind in ("open", "raft") else gl_s
            if _sl.get("pier_shaft_h_m") is not None:
                rec["shaft_h_m"] = round(_num(_sl.get("pier_shaft_h_m"), 6.0), 3)
            elif "shaft_h_m" not in rec:
                z_cap_bot_ref = soffit_rl_m - (brg_stack_mm + pier_cap_h_mm) / 1000.0
                rec["shaft_h_m"] = round(max(1.2, z_cap_bot_ref - rec["fnd_top_rl_m"]), 3)
            if _sl.get("pile_len_below_cap_m") is not None:
                rec["pile_len_m"] = round(_num(_sl.get("pile_len_below_cap_m"), pier_pile_len_mm / 1000.0), 3)
            elif "pile_len_m" not in rec:
                if P.get("pfLen") is not None and _num(P.get("pfLen"), 0.0) > 0 and not rec.get("is_manual_depth"):
                    rec["pile_len_m"] = round(pier_pile_len_mm / 1000.0, 3)
                else:
                    rec["pile_len_m"] = round(max(3.0, (rec["fnd_top_rl_m"] - pier_cap_fnd_h_mm / 1000.0) - fl_s), 3)
            pier_site_meta[sn] = rec

    # Fallback when called directly with P.pfRl / P.pfDf / P.pierDepths OR K-108 P.pfShaftH / P.pfCapBelow / P.pfCapRl / P.pierCapTops
    p_depths_in = P.get("pierDepths") if isinstance(P.get("pierDepths"), dict) else {}
    p_frl_man = P.get("pfRl")
    p_df_man = P.get("pfDf")
    p_cap_tops_in = P.get("pierCapTops") if isinstance(P.get("pierCapTops"), dict) else {}
    p_shaft_h_man = P.get("pfShaftH")
    p_cap_below_man = P.get("pfCapBelow")
    p_cap_rl_man = P.get("pfCapRl")
    for p_idx_fb in range(1, n_spans):
        pnm = f"P{p_idx_fb}"
        if pnm in pier_site_meta:
            continue
        ov_p = p_depths_in.get(pnm) if isinstance(p_depths_in.get(pnm), dict) else {}
        ov_c = p_cap_tops_in.get(pnm) if isinstance(p_cap_tops_in.get(pnm), dict) else {}
        gl_fb = lowest_bed_rl_m
        fl_fb = pier_founding_rl_m
        is_man_fb = False
        src_fb = "Auto (IRC:78)"
        if ov_p.get("rl") is not None:
            fl_fb = round(_num(ov_p.get("rl"), fl_fb), 3)
            is_man_fb = True
            src_fb = "Manual (Per-Pier RL)"
        elif ov_p.get("df") is not None and _num(ov_p.get("df"), 0.0) > 0:
            fl_fb = round(gl_fb - _num(ov_p.get("df"), 4.0), 3)
            is_man_fb = True
            src_fb = "Manual (Per-Pier Depth)"
        elif p_frl_man is not None:
            fl_fb = round(_num(p_frl_man, fl_fb), 3)
            is_man_fb = True
            src_fb = "Manual (Uniform RL)"
        elif p_df_man is not None and _num(p_df_man, 0.0) > 0:
            fl_fb = round(gl_fb - _num(p_df_man, 4.0), 3)
            is_man_fb = True
            src_fb = "Manual (Uniform Depth)"

        z_cap_bot_fb = soffit_rl_m - (brg_stack_mm + pier_cap_h_mm) / 1000.0
        def_cap_fb = round(fl_fb + pier_cap_fnd_h_mm / 1000.0, 3) if pier_found_kind in ("open", "raft") else (gl_fb if is_river else round(gl_fb - 0.50, 3))
        fnd_top_fb = def_cap_fb
        is_man_h_fb = False
        src_h_fb = ""
        if ov_c.get("capRl") is not None:
            fnd_top_fb = round(_num(ov_c.get("capRl"), def_cap_fb), 3)
            is_man_h_fb = True
            src_h_fb = "Manual (Per-Pier Cap RL)"
        elif ov_c.get("capBelow") is not None:
            fnd_top_fb = round(gl_fb - _num(ov_c.get("capBelow"), 0.0), 3)
            is_man_h_fb = True
            src_h_fb = "Manual (Per-Pier Cap Depth)"
        elif ov_c.get("shaftH") is not None and _num(ov_c.get("shaftH"), 0.0) > 0:
            fnd_top_fb = round(z_cap_bot_fb - _num(ov_c.get("shaftH"), 6.0), 3)
            is_man_h_fb = True
            src_h_fb = "Manual (Per-Pier Height)"
        elif p_cap_rl_man is not None:
            fnd_top_fb = round(_num(p_cap_rl_man, def_cap_fb), 3)
            is_man_h_fb = True
            src_h_fb = "Manual (Uniform Cap RL)"
        elif p_cap_below_man is not None:
            fnd_top_fb = round(gl_fb - _num(p_cap_below_man, 0.0), 3)
            is_man_h_fb = True
            src_h_fb = "Manual (Uniform Cap Depth)"
        elif p_shaft_h_man is not None and _num(p_shaft_h_man, 0.0) > 0:
            fnd_top_fb = round(z_cap_bot_fb - _num(p_shaft_h_man, 6.0), 3)
            is_man_h_fb = True
            src_h_fb = "Manual (Uniform Pier Height)"

        fnd_top_fb = round(min(z_cap_bot_fb - 1.20, fnd_top_fb), 3)
        if pier_found_kind in ("open", "raft") and is_man_h_fb:
            fl_fb = round(fnd_top_fb - pier_cap_fnd_h_mm / 1000.0, 3)
            is_man_fb = True
            src_fb = src_h_fb
        elif pier_found_kind in ("pile", "well"):
            cap_bot_fb = fnd_top_fb - pier_cap_fnd_h_mm / 1000.0
            if fl_fb > cap_bot_fb - 3.0:
                fl_fb = round(cap_bot_fb - 3.0, 3)

        pier_site_meta[pnm] = {
            "gl_m": gl_fb,
            "founding_rl_m": fl_fb,
            "eff_df_m": round(gl_fb - fl_fb, 2),
            "fnd_top_rl_m": fnd_top_fb,
            "shaft_h_m": round(max(1.2, z_cap_bot_fb - fnd_top_fb), 3),
            "pile_len_m": round(
                max(3.0, (fnd_top_fb - pier_cap_fnd_h_mm / 1000.0) - fl_fb)
                if is_man_fb
                else (pier_pile_len_mm / 1000.0 if pier_found_kind == "pile" else pier_well_len_mm / 1000.0),
                3,
            ),
            "well_len_m": round(
                max(3.0, (fnd_top_fb - pier_cap_fnd_h_mm / 1000.0) - fl_fb)
                if is_man_fb
                else (pier_well_len_mm / 1000.0),
                3,
            ),
            "scour_rl_m": pier_scour_rl_m if is_river else None,
            "is_manual_depth": is_man_fb,
            "pier_depth_source": src_fb,
            "is_manual_pier_h": is_man_h_fb,
            "pier_h_source": src_h_fb,
        }
    # K-249 / v6.93.0: Wire canonical `resolve_bridge_span_specs` & `resolve_unique_span_groups`
    # so `P["spanType0..N"]` / `res.spanDetails` / `geometry_3d.spans` populate `ctx.span_specs`,
    # `ctx.span_specs_meta` & `ctx.span_groups` reliably, and enrich `pier_site_meta` with stepped seats!
    from app.bridge_drawing_manifest import resolve_bridge_span_specs, resolve_unique_span_groups

    _P_manifest = dict(P)
    if (
        "spans" not in _P_manifest
        and not g_spans
        and not (isinstance(res.get("spanDetails"), list) and res.get("spanDetails"))
        and not (isinstance(res.get("spans"), list) and res.get("spans"))
        and not any(P.get(f"spanLen{k}") is not None for k in range(n_spans))
    ):
        _P_manifest["spans"] = [round(float(s) / 1000.0, 3) for s in spans_mm]
    if "W" not in _P_manifest and "deckW" not in _P_manifest:
        _P_manifest["W"] = round(deck_w_mm / 1000.0, 3)

    _canon_span_specs = resolve_bridge_span_specs(
        app_P=_P_manifest,
        app_res=res,
        geometry_3d=geo if has_geo else None,
    )
    span_groups_meta = resolve_unique_span_groups(
        app_P=_P_manifest,
        app_res=res,
        geometry_3d=geo if has_geo else None,
    )

    r_spans_ctx = res.get("spans") if isinstance(res.get("spans"), list) else []
    r_details_ctx = res.get("spanDetails") if isinstance(res.get("spanDetails"), list) else []
    span_specs_meta: list[dict[str, Any]] = []
    for _si in range(n_spans):
        _cs = dict(_canon_span_specs[_si]) if (_si < len(_canon_span_specs) and isinstance(_canon_span_specs[_si], dict)) else {}
        _gs = g_spans[_si] if (_si < len(g_spans) and isinstance(g_spans[_si], dict)) else {}
        _rs = (
            r_details_ctx[_si]
            if (_si < len(r_details_ctx) and isinstance(r_details_ctx[_si], dict))
            else (r_spans_ctx[_si] if (_si < len(r_spans_ctx) and isinstance(r_spans_ctx[_si], dict)) else {})
        )
        _lm = round(float(_cs.get("span_m") or (spans_mm[_si] / 1000.0)), 3)
        _bt_i = str(_cs.get("type") or _gs.get("type") or _rs.get("type") or btype).strip().lower()
        _ds_i = float(_cs.get("ds_mm") or slab_thk_mm)
        _d_i_mm = float(_cs.get("D_tot_mm") or super_depth_mm)
        _ng_i = int(_cs.get("n_girders") if _cs.get("n_girders") is not None else (0 if _bt_i in ("slab", "boxb") else (n_girders or 4)))
        _gys_i = list(_cs.get("girder_y_mm") or (girder_y_mm if _bt_i == btype else []))
        _zs_i = _num(
            _gs.get("z_soffit_m") if _gs.get("z_soffit_m") is not None else (_gs.get("z_soffit") if _gs.get("z_soffit") is not None else _rs.get("z_soffit_m")),
            round(frl_m - (_d_i_mm + (0.0 if family == "box_culvert" else wc_thk_mm)) / 1000.0, 3),
        )
        _entry_sp = dict(_cs)
        _entry_sp.update({
            "index": _si,
            "span_idx": _si,
            "span_no": _si + 1,
            "type": _bt_i,
            "L_m": _lm,
            "span_m": _lm,
            "L_mm": round(float(spans_mm[_si])),
            "D_total_m": round(_d_i_mm / 1000.0, 3),
            "D_tot_mm": float(_d_i_mm),
            "ds_mm": float(_ds_i),
            "n_girders": _ng_i,
            "girder_y_mm": _gys_i,
            "bw_mm": float(_cs.get("bw_mm") or web_thk_mm),
            "z_soffit_m": round(_zs_i, 3),
        })
        span_specs_meta.append(_entry_sp)

    for _pi in range(1, n_spans):
        _pnm = f"P{_pi}"
        _rec = pier_site_meta.setdefault(_pnm, {})
        _gp = g_piers[_pi - 1] if ((_pi - 1) < len(g_piers) and isinstance(g_piers[_pi - 1], dict)) else {}
        _z_sl = _num(_gp.get("z_soffit_left_m"), span_specs_meta[_pi - 1]["z_soffit_m"])
        _z_sr = _num(_gp.get("z_soffit_right_m"), span_specs_meta[_pi]["z_soffit_m"])
        _bm = brg_thk_mm / 1000.0
        _pm_base = ped_thk_mm / 1000.0
        _c_step_raw = _num(
            _gp.get("cap_step_mm") or _gp.get("cap_step_m") or P.get("cap_step_mm") or P.get("capStepMm"),
            0.0,
        )
        _c_step_in = _c_step_raw * 1000.0 if (0.0 < _c_step_raw < 10.0) else _c_step_raw
        if _gp.get("z_cap_top_left_m") is not None and _gp.get("z_cap_top_right_m") is not None:
            _z_cl = round(float(_gp["z_cap_top_left_m"]), 3)
            _z_cr = round(float(_gp["z_cap_top_right_m"]), 3)
            _c_step_mm = round(_c_step_in if _c_step_in > 10.0 else abs(_z_cl - _z_cr) * 1000.0)
            _is_st = bool(_gp.get("is_stepped_cap") or _c_step_mm > 10.0)
            _sside = str(_gp.get("step_side") or ("left" if _z_cl >= _z_cr else "right")).strip().lower()
            _pl_raw = _num(_gp.get("ped_h_left_mm") or _gp.get("ped_h_left_m"), 0.0)
            _pr_raw = _num(_gp.get("ped_h_right_mm") or _gp.get("ped_h_right_m"), 0.0)
            _ped_hl = round((_pl_raw * 1000.0 if 0.0 < _pl_raw < 10.0 else _pl_raw) if _pl_raw > 0.0 else max(150.0, (_z_sl - _bm - _z_cl) * 1000.0))
            _ped_hr = round((_pr_raw * 1000.0 if 0.0 < _pr_raw < 10.0 else _pr_raw) if _pr_raw > 0.0 else max(150.0, (_z_sr - _bm - _z_cr) * 1000.0))
        else:
            _diff_mm = abs(_z_sl - _z_sr) * 1000.0
            _z_lo_cap = round(min(_z_sl, _z_sr) - _bm - _pm_base, 3)
            if _diff_mm > 250.0 or _c_step_in > 10.0:
                _c_step_mm = round(_c_step_in if _c_step_in > 10.0 else (round(_diff_mm / 50.0) * 50.0))
                _sside = str(_gp.get("step_side") or ("left" if _z_sl >= _z_sr else "right")).strip().lower()
                _z_hi_cap = round(_z_lo_cap + _c_step_mm / 1000.0, 3)
                _z_cl = _z_hi_cap if _sside == "left" else _z_lo_cap
                _z_cr = _z_hi_cap if _sside == "right" else _z_lo_cap
                _is_st = bool(_c_step_mm > 10.0)
            else:
                _c_step_mm = 0.0
                _sside = "left"
                _z_cl = _z_cr = _z_lo_cap
                _is_st = False
            _ped_hl = round(max(150.0, (_z_sl - _bm - _z_cl) * 1000.0))
            _ped_hr = round(max(150.0, (_z_sr - _bm - _z_cr) * 1000.0))
        _rec.update({
            "z_soffit_left_m": round(_z_sl, 3),
            "z_soffit_right_m": round(_z_sr, 3),
            "z_cap_top_left_m": round(_z_cl, 3),
            "z_cap_top_right_m": round(_z_cr, 3),
            "cap_step_mm": float(_c_step_mm),
            "step_side": _sside if _sside in ("left", "right") else "left",
            "is_stepped_cap": _is_st,
            "ped_h_left_mm": float(_ped_hl),
            "ped_h_right_mm": float(_ped_hr),
        })
    has_stepped_pier_cap = any(bool(pm.get("is_stepped_cap")) for pm in pier_site_meta.values())

    if pier_site_meta:
        # Keep representative scalar pier_founding_rl_m, pier_fnd_top_rl_m & pier_shaft_h_mm synced with governing pier when manual overrides exist
        all_p_fls = [float(v["founding_rl_m"]) for v in pier_site_meta.values() if v.get("founding_rl_m") is not None]
        if all_p_fls and any(v.get("is_manual_depth") or v.get("is_manual_pier_h") for v in pier_site_meta.values()):
            pier_founding_rl_m = round(min(all_p_fls), 3)
            all_p_pl = [float(v["pile_len_m"]) for v in pier_site_meta.values() if v.get("pile_len_m") is not None]
            if all_p_pl and pier_found_kind == "pile":
                pier_pile_len_mm = round(max(3000.0, (sum(all_p_pl) / len(all_p_pl)) * 1000.0))
        if any(v.get("is_manual_pier_h") for v in pier_site_meta.values()):
            all_p_sh = [float(v["shaft_h_m"]) for v in pier_site_meta.values() if v.get("shaft_h_m") is not None]
            all_p_ct = [float(v["fnd_top_rl_m"]) for v in pier_site_meta.values() if v.get("fnd_top_rl_m") is not None]
            if all_p_sh:
                pier_shaft_h_mm = round(max(1200.0, max(all_p_sh) * 1000.0))
            if all_p_ct:
                pier_fnd_top_rl_m = round(min(all_p_ct), 3)

    # Materials & Titleblock Metadata (Consultancy Lane Strictly — Design Line Consultancy Services Pvt Ltd!)
    fck_super = int(_clamp(_num(
        (g_mat.get("fck_girder_mpa") if (has_geo and g_mat) else None) or P.get("fckG") or P.get("fckSuper") or P.get("fck"),
        45 if family in ("psc_box", "psc_igirder") else 35
    ), 25, 70))
    fck_sub = int(_clamp(_num(
        (g_mat.get("fck_sub_mpa") if (has_geo and g_mat) else None) or P.get("fckS") or P.get("fckSub"),
        35
    ), 25, 60))
    fck_found = int(_clamp(_num(
        (g_mat.get("fck_sub_mpa") if (has_geo and g_mat) else None) or P.get("fckFound") or P.get("fckS"),
        35
    ), 25, 50))
    rebar_grade = str((g_mat.get("rebar_grade") if (has_geo and g_mat) else None) or P.get("rebarGrade") or "Fe500D")
    steel_grade = str((g_mat.get("steel_grade") if (has_geo and g_mat) else None) or P.get("steelGrade") or "E350")
    _zone_map = {"2": "II", "3": "III", "4": "IV", "5": "V", "II": "II", "III": "III", "IV": "IV", "V": "V"}
    zone_src = (g_mat.get("seismic_zone") if (has_geo and g_mat and g_mat.get("seismic_zone") is not None) else None) or P.get("zone") or meta_in.get("seismic_zone") or "IV"
    zone_val = _zone_map.get(str(zone_src).upper().strip(), "IV")
    exp_raw = str(P.get("exp") or meta_in.get("exposure_class") or "Severe").title().strip()
    exp_val = exp_raw if exp_raw in ("Moderate", "Severe", "Very Severe", "Extreme") else "Severe"

    _span_arr_txt = (
        " + ".join(f"{s/1000.0:g}m" for s in spans_mm)
        if len({round(float(s)) for s in spans_mm}) > 1
        else f"{n_spans} x {spans_mm[0]/1000.0:.1f}m"
    )
    span_label = (
        f"{n_spans}-CELL {spans_mm[0]/1000.0:.1f}m x {box_culvert_mm['cell_h_mm']/1000.0:.1f}m RCC BOX BRIDGE"
        if family == "box_culvert"
        else f"{_span_arr_txt} ({total_len_mm/1000.0:.1f}m) {btype.upper()} BRIDGE"
    )
    skew_tag = f" (SKEW {skew_deg:+.0f} DEG)" if abs(skew_deg) >= 1.0 else ""
    ch_km_auto = f"Ch. {int(base_chainage_m // 1000)}+{int(round(base_chainage_m % 1000)):03d}"

    title_meta = ProjectTitleMeta(
        consultant_name=str(meta_in.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD"),
        client_name=str(meta_in.get("client_name") or "STATE PWD (B&R) / HIGHWAY INFRASTRUCTURE DIVISION"),
        project_title=str(meta_in.get("project_title") or f"CONSTRUCTION OF {span_label}{skew_tag}"),
        bridge_subtitle=str(meta_in.get("bridge_subtitle") or f"OVERALL WIDTH {deck_w_mm/1000.0:.2f}m | {'MIDAS NX VERIFIED' if midas_verified else '1:1 3D SYNCED GFC' if has_geo else 'IRC:112 / IRC:6 GFC'}"),
        chainage_km=str(meta_in.get("chainage_km") or ch_km_auto),
        drawing_prefix=str(meta_in.get("drawing_prefix") or f"AIC/{btype.upper()[:5]}/{int(round(total_len_mm/1000.0))}M"),
        designed_by="MIDAS CIVIL NX" if midas_verified else "IRC + 3D ENGINE",
        checked_by=str(meta_in.get("checked_by") or "SR. ENGR"),
        approved_by=str(meta_in.get("approved_by") or "AIC"),
        issue_date=str(meta_in.get("issue_date") or "NOV 2026"),
        seismic_zone=zone_val,      # type: ignore[arg-type]
        exposure_class=exp_val,     # type: ignore[arg-type]
    )

    # Sync Active / `★ Default` Rebar Templates from Live `P.rebarTplCfg` + Store + Payload (v6.23 K-93!)
    store_snap = rebar_template_store.get_store_snapshot()
    payload_tpls = payload.get("rebar_templates") if isinstance(payload.get("rebar_templates"), dict) else {}
    user_tpl_cfg = payload.get("rebar_tpl_cfg") if isinstance(payload.get("rebar_tpl_cfg"), dict) else (
        P.get("rebarTplCfg") if isinstance(P.get("rebarTplCfg"), dict) else None
    )

    rebar_cfgs = {
        "rcc_girder": _extract_rebar_component_cfg(
            "rcc_girder", payload_tpls, store_snap,
            {"id": "girder_irc112_std", "name": "IRC:112 Bulb-T Zoned Cage", "main_dia": 25, "main_spc": 110, "main_cnt": 14,
             "sec_dia": 20, "sec_spc": 150, "sec_cnt": 4, "st_dia": 12, "st_end": 120, "st_mid": 200, "st_legs": 4, "layers": 3, "cover": 45},
            user_tpl_cfg=user_tpl_cfg,
        ),
        "deck_slab": _extract_rebar_component_cfg(
            "deck_slab", payload_tpls, store_snap,
            {"id": "deck_irc112_2mat", "name": "IRC:112 Two-Way Cambered Deck Mat", "main_dia": 16, "main_spc": 150, "main_cnt": 40,
             "sec_dia": 12, "sec_spc": 160, "sec_cnt": 34, "st_dia": 12, "st_end": 200, "st_mid": 200, "st_legs": 2, "layers": 2, "cover": 45},
            user_tpl_cfg=user_tpl_cfg,
        ),
        "cross_girder": _extract_rebar_component_cfg(
            "cross_girder", payload_tpls, store_snap,
            {"id": "CG-01", "name": "IRC:112 End Diaphragm (100T Jacking)", "main_dia": 25, "main_spc": 125, "main_cnt": 6,
             "sec_dia": 20, "sec_spc": 150, "sec_cnt": 4, "st_dia": 12, "st_end": 125, "st_mid": 175, "st_legs": 4, "layers": 2, "cover": 45},
            user_tpl_cfg=user_tpl_cfg,
        ),
        "pier_cap": _extract_rebar_component_cfg(
            "pier_cap", payload_tpls, store_snap,
            {"id": "pier_cap_hogging", "name": "IRC:112 Cantilever Pier-Cap Cage", "main_dia": 25, "main_spc": 130, "main_cnt": 12,
             "sec_dia": 20, "sec_spc": 160, "sec_cnt": 8, "st_dia": 12, "st_end": 125, "st_mid": 175, "st_legs": 4, "layers": 2, "cover": 50},
            user_tpl_cfg=user_tpl_cfg,
        ),
        "pier_stem": _extract_rebar_component_cfg(
            "pier_stem", payload_tpls, store_snap,
            {"id": "pier_sp114_ductile", "name": "IRC:SP:114 Ductile Pier Cage", "main_dia": 25, "main_spc": 140, "main_cnt": 20,
             "sec_dia": 16, "sec_spc": 175, "sec_cnt": 12, "st_dia": 12, "st_end": 100, "st_mid": 150, "st_legs": 4, "layers": 1, "cover": 50},
            user_tpl_cfg=user_tpl_cfg,
        ),
        "abutment": _extract_rebar_component_cfg(
            "abutment", payload_tpls, store_snap,
            {"id": "abut_concentric_wall", "name": "IRC:112 Concentric Wall Abutment Cage", "main_dia": 20, "main_spc": 150, "main_cnt": 32,
             "sec_dia": 16, "sec_spc": 175, "sec_cnt": 24, "st_dia": 12, "st_end": 175, "st_mid": 200, "st_legs": 2, "layers": 2, "cover": 75},
            user_tpl_cfg=user_tpl_cfg,
        ),
        "foundation": _extract_rebar_component_cfg(
            "foundation", payload_tpls, store_snap,
            {"id": "found_irc78_pilecap", "name": "IRC:78 Pile-Cap & Bored Pile Cage", "main_dia": 20, "main_spc": 150, "main_cnt": 16,
             "sec_dia": 20, "sec_spc": 160, "sec_cnt": 14, "st_dia": 12, "st_end": 125, "st_mid": 175, "st_legs": 2, "layers": 2, "cover": 75},
            user_tpl_cfg=user_tpl_cfg,
        ),
        "box_culvert": _extract_rebar_component_cfg(
            "box_culvert", payload_tpls, store_snap,
            {"id": "box_sp34_monolithic", "name": "SP:34 Monolithic Box Culvert Cage", "main_dia": 16, "main_spc": 150, "main_cnt": 48,
             "sec_dia": 12, "sec_spc": 175, "sec_cnt": 36, "st_dia": 12, "st_end": 150, "st_mid": 150, "st_legs": 2, "layers": 2, "cover": 50},
            user_tpl_cfg=user_tpl_cfg,
        ),
    }

    # Compute consultant-grade tapered footing toe/heel & multi-stage PT cable specification
    abut_toe_w_mm = round(max(1200.0, 0.20 * abut_cap_fnd_w_mm))
    abut_heel_w_mm = round(max(1400.0, abut_cap_fnd_w_mm - abut_toe_w_mm - abut_stem_t_mm))
    abut_foot_edge_h_mm = round(max(600.0, 0.50 * abut_cap_fnd_h_mm)) if abut_found_kind in ("open", "raft") else abut_cap_fnd_h_mm

    pt_cables_spec: list[dict[str, Any]] = []
    if family in ("psc_igirder", "psc_box"):
        d_g_pt = max(1100.0, super_depth_mm - (slab_thk_mm if family == "psc_igirder" else 0.0))
        sc_pt = d_g_pt / 2800.0
        if avg_span_m >= 36.0:
            raw_cabs = [
                ("C1", 19, 2, round(250 * sc_pt), 140, +200, +120, 107, 124),
                ("C2", 19, 2, round(250 * sc_pt), 140, -200, -120, 107, 124),
                ("C3", 19, 2, round(1050 * sc_pt), 140, 0, 0, 107, 124),
                ("C4", 10, 1, round(1400 * sc_pt), round(340 * max(0.85, sc_pt)), 0, 0, 85, 97),
                ("C5", 12, 1, round(1750 * sc_pt), round(540 * max(0.85, sc_pt)), 0, 0, 90, 103),
                ("C6", 12, 1, round(min(d_g_pt - 280, 2100 * sc_pt)), round(740 * max(0.85, sc_pt)), 0, 0, 90, 103),
            ]
        elif avg_span_m >= 25.0:
            raw_cabs = [
                ("C1", 19, 2, round(0.18 * d_g_pt), 130, +150, +90, 100, 114),
                ("C2", 19, 2, round(0.18 * d_g_pt), 130, -150, -90, 100, 114),
                ("C3", 12, 1, round(0.52 * d_g_pt), 260, 0, 0, 85, 97),
                ("C4", 12, 1, round(0.76 * d_g_pt), 420, 0, 0, 85, 97),
            ]
        else:
            raw_cabs = [
                ("C1", 12, 1, round(0.22 * d_g_pt), 120, +110, +70, 85, 97),
                ("C2", 12, 1, round(0.50 * d_g_pt), 120, -110, -70, 85, 97),
                ("C3", 12, 2, round(0.76 * d_g_pt), 260, 0, 0, 85, 97),
            ]
        for cid, nstr, stg, y_e, y_m, z_m, z_e, d_id, d_od in raw_cabs:
            pt_cables_spec.append({
                "id": cid,
                "strands": nstr,
                "designation": f"{nstr}T15.2",
                "stage": stg,
                "stage_label": f"Stage-{'I (Day 14)' if stg == 1 else 'II (Day 28)'}",
                "y_end_mm": float(y_e),
                "y_mid_mm": float(y_m),
                "z_end_mm": float(z_e),
                "z_mid_mm": float(z_m),
                "duct_id_mm": d_id,
                "duct_od_mm": d_od,
                "area_mm2": round(nstr * 140.0, 1),
                "uts_kn": round(nstr * 260.7, 1),
                "p_jack_kn": round(nstr * 140.0 * 1422.9 / 1000.0, 1),
            })

    ctx = UnifiedBridgeGFCContext(
        title_meta=title_meta,
        bridge_type=btype,
        family=family,
        n_spans=n_spans,
        spans_mm=spans_mm,
        support_x_mm=support_x_mm,
        support_names=support_names,
        total_len_mm=total_len_mm,
        is_continuous=is_cont,
        exp_gap_mm=exp_gap_mm,
        skew_deg=skew_deg,
        tan_skew=tan_skew,
        sec_skew=sec_skew,
        lanes=lanes,
        cway_w_mm=cway_w_mm,
        foot_count=foot_cnt,
        foot_w_mm=foot_w_mm,
        barrier_w_mm=cb_w_mm,
        barrier_h_mm=cb_h_mm,
        deck_w_mm=deck_w_mm,
        slab_thk_mm=slab_thk_mm,
        wc_thk_mm=wc_thk_mm,
        super_depth_mm=super_depth_mm,
        n_girders=n_girders,
        girder_spacing_mm=girder_spacing_mm,
        girder_y_mm=girder_y_mm,
        web_thk_mm=web_thk_mm,
        bulb_w_mm=bulb_w_mm,
        bulb_h_mm=bulb_h_mm,
        end_block_w_mm=end_block_w_mm,
        steel_spec_mm=steel_spec_mm,
        psc_box_mm=psc_box_mm,
        box_culvert_mm=box_culvert_mm,
        truss_spec_mm=truss_spec_mm,
        longspan_spec_mm=longspan_spec_mm,
        pier_type=pier_type,
        pier_n_cols=pier_n_cols,
        pier_col_dia_mm=pier_col_dia_mm,
        pier_col_y_mm=pier_col_y_mm,
        pier_wall_t_mm=pier_wall_t_mm,
        pier_wall_w_mm=pier_wall_w_mm,
        pier_cap_w_long_mm=pier_cap_w_long_mm,
        pier_cap_l_trans_mm=pier_cap_l_trans_mm,
        pier_cap_h_mm=pier_cap_h_mm,
        pier_shaft_h_mm=pier_shaft_h_mm,
        pier_wall_cutwater=pier_wall_cutwater,
        pier_cap_profile=pier_cap_profile,
        pier_col_collar=pier_col_collar,
        abut_type=abut_type,
        abut_cap_profile=abut_cap_profile,
        footing_profile=footing_profile,
        wing_wall_type=wing_wall_type,
        deck_camber_type=deck_camber_type,
        deck_camber_pct=deck_camber_pct,
        bearing_style=bearing_style,
        component_shapes=eff_comp_shapes,
        abut_stem_t_mm=abut_stem_t_mm,
        abut_cap_w_mm=abut_cap_w_mm,
        abut_cap_h_mm=abut_cap_h_mm,
        abut_cap_front_proj_mm=abut_cap_front_proj_mm,
        abut_cap_back_proj_mm=abut_cap_back_proj_mm,
        dirt_wall_t_mm=dirt_wall_t_mm,
        dirt_wall_h_mm=dirt_wall_h_mm,
        return_wall_t_mm=return_wall_t_mm,
        return_wall_len_mm=return_wall_len_mm,
        approach_slab_len_mm=approach_slab_len_mm,
        approach_slab_thk_mm=approach_slab_thk_mm,
        abut_stem_h_mm=abut_stem_h_mm,
        found_kind=found_kind,
        pier_found_kind=pier_found_kind,
        abut_found_kind=abut_found_kind,
        pier_pile_dia_mm=pier_pile_dia_mm,
        pier_pile_n_long=pier_pile_n_long,
        pier_pile_n_trans=pier_pile_n_trans,
        pier_pile_pitch_long_mm=pier_pile_pitch_long_mm,
        pier_pile_pitch_trans_mm=pier_pile_pitch_trans_mm,
        pier_pile_len_mm=pier_pile_len_mm,
        pier_cap_fnd_w_mm=pier_cap_fnd_w_mm,
        pier_cap_fnd_l_mm=pier_cap_fnd_l_mm,
        pier_cap_fnd_h_mm=pier_cap_fnd_h_mm,
        pier_fnd_top_rl_m=pier_fnd_top_rl_m,
        abut_pile_dia_mm=abut_pile_dia_mm,
        abut_pile_n_long=abut_pile_n_long,
        abut_pile_n_trans=abut_pile_n_trans,
        abut_pile_pitch_long_mm=abut_pile_pitch_long_mm,
        abut_pile_pitch_trans_mm=abut_pile_pitch_trans_mm,
        abut_pile_len_mm=abut_pile_len_mm,
        abut_cap_fnd_w_mm=abut_cap_fnd_w_mm,
        abut_cap_fnd_l_mm=abut_cap_fnd_l_mm,
        abut_cap_fnd_h_mm=abut_cap_fnd_h_mm,
        abut_fnd_top_rl_m=abut_fnd_top_rl_m,
        well_outer_d_mm=well_outer_d_mm,
        well_inner_d_mm=well_inner_d_mm,
        pier_n_wells=pier_n_wells,
        abut_n_wells=abut_n_wells,
        pier_well_len_mm=pier_well_len_mm,
        abut_well_len_mm=abut_well_len_mm,
        abut_well_outer_d_mm=abut_well_outer_d_mm,
        abut_well_inner_d_mm=abut_well_inner_d_mm,
        is_river=is_river,
        frl_m=frl_m,
        soffit_rl_m=soffit_rl_m,
        hfl_m=hfl_m,
        freeboard_m=freeboard_m,
        lowest_bed_rl_m=lowest_bed_rl_m,
        bank_gl_m=bank_gl_m,
        pier_scour_rl_m=pier_scour_rl_m,
        abut_scour_rl_m=abut_scour_rl_m,
        scour_breaks_m=scour_breaks_m,
        pier_founding_rl_m=pier_founding_rl_m,
        abut_founding_rl_m=abut_founding_rl_m,
        discharge_m3s=_num((res.get("siteCtx") or {}).get("qEff") if isinstance(res.get("siteCtx"), dict) else None, _num(P.get("dischargeQ") or P.get("Q"), 380.0)),
        # Stage-1 velocity V = Q / A of the surveyed section (the value the app checks); the typed flood velocity is
        # only used by the engine in "from velocity" mode or when no section is surveyed.
        velocity_ms=_num((res.get("siteCtx") or {}).get("vEff") if isinstance(res.get("siteCtx"), dict) else None, _num(P.get("floodV") or P.get("vel"), 2.40)),
        base_chainage_m=base_chainage_m,
        fck_super=fck_super,
        fck_sub=fck_sub,
        fck_found=fck_found,
        rebar_grade=rebar_grade,
        steel_grade=steel_grade,
        midas_verified=midas_verified,
        midas_run_id=midas_run_id,
        midas_worst_dc=midas_worst_dc,
        brg_vmax_kn=brg_vmax_kn,
        brg_hmax_kn=brg_hmax_kn,
        brg_size_mm=brg_size_mm,
        brg_thk_mm=brg_thk_mm,
        ped_size_mm=ped_size_mm,
        ped_thk_mm=ped_thk_mm,
        pier_twin_offset_mm=pier_twin_offset_mm,
        bearing_y_mm=bearing_y_mm,
        geometry_3d_synced=has_geo,
        rebar_cfgs=rebar_cfgs,
        top_flange_w_mm=top_flange_w_mm,
        end_block_len_mm=end_block_len_mm,
        taper_len_mm=taper_len_mm,
        brg_edge_offset_mm=brg_edge_offset_mm,
        end_xg_w_mm=end_xg_w_mm,
        end_xg_h_mm=end_xg_h_mm,
        int_xg_w_mm=int_xg_w_mm,
        int_xg_h_mm=int_xg_h_mm,
        int_xg_count=int_xg_count,
        abut_toe_w_mm=abut_toe_w_mm,
        abut_heel_w_mm=abut_heel_w_mm,
        abut_foot_edge_h_mm=abut_foot_edge_h_mm,
        pt_cables_spec=pt_cables_spec,
        psc_live_verification=psc_live_verification,
        bearing_schedule_full=bearing_schedule_full,
        abut_site_meta=abut_site_meta,
        pier_site_meta=pier_site_meta,
        span_specs_meta=span_specs_meta,
        span_specs=list(span_specs_meta),
        span_groups=span_groups_meta,
        has_stepped_pier_cap=has_stepped_pier_cap,
        pile_overhang_mm=_ovh_min_ctx,
        midas_envelopes=midas_envelopes,
        steel_verification=steel_verification,
        bearings_by_support=bearings_by_support,
        slab_design=_slab_design_from_res(btype, S_res),
        cad_settings=__import__("app.cad_2d_settings", fromlist=["resolve_cad_2d_settings"]).resolve_cad_2d_settings(
            payload.get("cad_settings") if isinstance(payload.get("cad_settings"), dict) else None
        ),
    )
    if not skip_live_rebar_eval:
        try:
            from .gfc_live_rebar_overlay import evaluate_bridge_active_rebar_for_gfc
            ctx.live_rebar_eval = evaluate_bridge_active_rebar_for_gfc(
                ctx, user_tpl_cfg=user_tpl_cfg, payload_tpls=payload_tpls
            )
            for ck, le in ctx.live_rebar_eval.items():
                if ck in ctx.rebar_cfgs and isinstance(le, dict):
                    lbl = str(le.get("tpl_label") or "").strip()
                    if lbl:
                        ctx.rebar_cfgs[ck].template_name = lbl
                    if le.get("cover_mm"):
                        ctx.rebar_cfgs[ck].cover_mm = float(le["cover_mm"])
        except Exception:
            ctx.live_rebar_eval = {}
    _populate_parametric_bbs_schedules(ctx)
    if ctx.live_rebar_eval:
        _sync_live_bbs_from_active_templates(ctx)
    return ctx


def _pier_stem_bbs_num_members(
    ctx: UnifiedBridgeGFCContext,
    ps_le: dict[str, Any] | None,
    n_piers: int,
) -> int:
    """Compute exact `num_members` for live `pier_stem` BBS without undercounting or double-counting multi-column piers.

    - `pier_circ` in `rebar_spray_engine.py` ALREADY sprays one 3D domain per entry in `params_mm["colYmm"]`,
      so `groups_eval` already contains all `len(colYmm)` columns of a pier!
    - `pier_rect` (used by `pylon` dual legs, `wall`, `hammer`) sprays ONLY 1 domain per call, so `pylon`
      needs `n_piers * pier_col_count` (2 legs/pier), and any `multi` pier whose eval only sprayed 1 column
      needs `n_piers * pier_col_count`.
    """
    n_p = max(0, int(n_piers))
    if n_p <= 0:
        return 0
    if ctx.pier_type not in ("multi", "pylon"):
        return n_p
    n_cols_ctx = max(1, int(ctx.pier_col_count), len(ctx.pier_col_y_mm or []))
    if isinstance(ps_le, dict) and str(ps_le.get("studio_comp") or "").strip().lower() == "pier_circ":
        col_ys_eval = (ps_le.get("params_mm") or {}).get("colYmm")
        n_eval_cols = len(col_ys_eval) if (isinstance(col_ys_eval, list) and len(col_ys_eval) >= 1) else 1
        if n_eval_cols >= n_cols_ctx:
            return n_p  # pier_circ already sprayed all columns per pier — NEVER double-count!
        return n_p * max(1, int(round(float(n_cols_ctx) / float(n_eval_cols))))
    return n_p * n_cols_ctx


def _sync_live_bbs_from_active_templates(ctx: UnifiedBridgeGFCContext) -> None:
    """Replace component BBS schedules on SH03..SH07 with 1:1 live evaluated active-template bar groups (incl. custom mouse bars & auto-stirrups)."""
    from .gfc_live_rebar_overlay import build_live_bbs_rows_from_eval

    gr = ctx.rebar_grade
    lre = ctx.live_rebar_eval or {}

    # SH03: Superstructure + Deck Slab (preserve Crash Barrier CB1 & PSC End-Block Bursting EB1!)
    cb_rows = [r for r in ctx.bbs_sh03 if r.bar_mark.upper().startswith("CB")]
    eb_rows = [r for r in ctx.bbs_sh03 if r.bar_mark.upper().startswith("EB")]
    if ctx.family == "box_culvert" and "box_culvert" in lre:
        bx_rows = build_live_bbs_rows_from_eval(lre["box_culvert"], "SUPERSTRUCTURE", num_members=1, steel_grade=gr, exclude_subdomains={"crash_barrier"}, max_rows=7)
        if bx_rows:
            ctx.bbs_sh03 = bx_rows + cb_rows[:1]
    elif ctx.family != "steel_composite" and ("rcc_girder" in lre or "deck_slab" in lre):
        sup_rows: list[BBSRow] = []
        if "rcc_girder" in lre:
            excl_sd = {"crash_barrier"} if ctx.family == "rcc_slab" else {"deck_slab", "crash_barrier"}
            sup_rows = build_live_bbs_rows_from_eval(
                lre["rcc_girder"], "SUPERSTRUCTURE", num_members=ctx.n_spans, steel_grade=gr,
                exclude_subdomains=excl_sd, max_rows=5 if not eb_rows else 4,
            )
        dk_rows: list[BBSRow] = []
        if ctx.family != "rcc_slab" and "deck_slab" in lre:
            dk_rows = build_live_bbs_rows_from_eval(
                lre["deck_slab"], "DECK_SLAB", num_members=ctx.n_spans, steel_grade=gr,
                exclude_subdomains={"crash_barrier"}, max_rows=2, mark_prefix="D",
            )
        combined_03 = sup_rows + eb_rows[:1] + dk_rows + cb_rows[:1]
        if combined_03:
            ctx.bbs_sh03 = combined_03
    elif ctx.family == "steel_composite" and "deck_slab" in lre:
        dk_rows = build_live_bbs_rows_from_eval(
            lre["deck_slab"], "DECK_SLAB", num_members=ctx.n_spans, steel_grade=gr,
            exclude_subdomains={"crash_barrier"}, max_rows=5, mark_prefix="D",
        )
        if dk_rows:
            ctx.bbs_sh03 = dk_rows + cb_rows[:1]

    def _disambiguate_mark(mk: str, used: set[str], prefix_ch: str = "A") -> str:
        mu = str(mk or "B1").strip().upper()[:3]
        if mu not in used:
            return mu
        cand = f"{prefix_ch}{mu}"[:3]
        if cand not in used:
            return cand
        # Compact 3-char form e.g. PP1 -> AP1, WL1 -> AW1
        if len(mu) >= 3:
            cand2 = f"{prefix_ch}{mu[0]}{mu[-1]}"[:3]
            if cand2 not in used:
                return cand2
        for k in range(1, 10):
            cand3 = f"{prefix_ch}{mu[0]}{k}"[:3]
            if cand3 not in used:
                return cand3
        return f"{prefix_ch}9"

    # SH04: Pier Cap + Pier Stem + Pier Foundation primary mat (multi-span bridges; preserve Pedestal PD1!)
    if ctx.n_spans >= 2 and ctx.family != "box_culvert":
        n_piers = max(1, ctx.n_spans - 1)
        pd_rows = [r for r in ctx.bbs_sh04 if r.bar_mark.upper().startswith("PD")]
        pc_rows = build_live_bbs_rows_from_eval(lre.get("pier_cap"), "SUBSTRUCTURE", num_members=n_piers, steel_grade=gr, max_rows=14)
        n_ps_mem = _pier_stem_bbs_num_members(ctx, lre.get("pier_stem"), n_piers)
        ps_rows = build_live_bbs_rows_from_eval(lre.get("pier_stem"), "SUBSTRUCTURE", num_members=n_ps_mem, steel_grade=gr, max_rows=10)
        n_pf_mem = n_piers * (max(1, int(ctx.pier_n_wells)) if ctx.pier_found_kind == "well" else 1)
        pf_all_04 = build_live_bbs_rows_from_eval(lre.get("foundation"), "FOUNDATION", num_members=n_pf_mem, steel_grade=gr, max_rows=14)
        pf_mat_04 = [r for r in pf_all_04 if any(w in r.member_location.lower() for w in ("mat", "cap", "foot", "bottom", "top"))]
        pf_pick_04 = (pf_mat_04[:2] if pf_mat_04 else pf_all_04[:2])
        if pc_rows or ps_rows:
            comb_04 = pc_rows + ps_rows + pd_rows[:1]
            used_04 = {r.bar_mark.upper() for r in comb_04}
            for fr in pf_pick_04:
                fr.bar_mark = _disambiguate_mark(fr.bar_mark, used_04, "F")
                used_04.add(fr.bar_mark.upper())
                comb_04.append(fr)
            ctx.bbs_sh04 = comb_04

    # SH05: Abutment (2 Nos) + Abutment Foundation ONLY (2 Nos; NEVER multiply Pier foundation by 2 + n_piers!)
    if ctx.family != "box_culvert":
        dw_rows = [r for r in ctx.bbs_sh05 if r.bar_mark.upper().startswith("DW")]
        rw_rows = [r for r in ctx.bbs_sh05 if r.bar_mark.upper().startswith("RW")]
        ab_rows = build_live_bbs_rows_from_eval(
            lre.get("abutment"),
            "SUBSTRUCTURE",
            num_members=2,
            steel_grade=gr,
            exclude_subdomains={"pedestal", "stopper"},
            max_rows=10,
        )
        ab_fnd_le = lre.get("abut_foundation") or (lre.get("foundation") if ctx.n_spans < 2 else None)
        n_ab_fnd_mem = 2 * (max(1, int(ctx.abut_n_wells)) if ctx.abut_found_kind == "well" else 1)
        fn_ab_rows = build_live_bbs_rows_from_eval(
            ab_fnd_le,
            "FOUNDATION",
            num_members=n_ab_fnd_mem,
            steel_grade=gr,
            max_rows=14,
        )
        if ab_rows or fn_ab_rows:
            has_dw_live = any("dirt" in r.member_location.lower() or r.bar_mark.upper().startswith("D") for r in ab_rows)
            has_rw_live = any("return" in r.member_location.lower() or r.bar_mark.upper().startswith("R") for r in ab_rows)
            comb_05: list[BBSRow] = list(ab_rows)
            if not has_dw_live:
                comb_05.extend(dw_rows[:1])
            if not has_rw_live:
                comb_05.extend(rw_rows[:1])
            used_05 = {r.bar_mark.upper() for r in comb_05}
            for fr in fn_ab_rows:
                fr.bar_mark = _disambiguate_mark(fr.bar_mark, used_05, "F")
                used_05.add(fr.bar_mark.upper())
                comb_05.append(fr)
            ctx.bbs_sh05 = comb_05

    # SH06: Foundation Dedicated BBS — Pier Foundations (`n_piers`) & Abutment Foundations (`2`) billed SEPARATELY!
    n_piers_06 = max(0, ctx.n_spans - 1) if ctx.family != "box_culvert" else 0
    n_pf_mem_06 = n_piers_06 * (max(1, int(ctx.pier_n_wells)) if ctx.pier_found_kind == "well" else 1)
    n_af_mem_06 = 2 * (max(1, int(ctx.abut_n_wells)) if ctx.abut_found_kind == "well" else 1)
    if n_piers_06 >= 1 and ("foundation" in lre or "abut_foundation" in lre):
        p_rows_06 = build_live_bbs_rows_from_eval(lre.get("foundation"), "FOUNDATION", num_members=n_pf_mem_06, steel_grade=gr, max_rows=14)
        a_rows_06 = build_live_bbs_rows_from_eval(lre.get("abut_foundation"), "FOUNDATION", num_members=n_af_mem_06, steel_grade=gr, max_rows=14)
        if p_rows_06 or a_rows_06:
            comb_06: list[BBSRow] = []
            used_06: set[str] = set()
            for pr in p_rows_06:
                if a_rows_06 and not pr.member_location.lower().startswith("pier"):
                    pr.member_location = f"Pier {pr.member_location}"[:27].rstrip(" -/,(")
                used_06.add(pr.bar_mark.upper())
                comb_06.append(pr)
            for ar in a_rows_06:
                if p_rows_06 and not ar.member_location.lower().startswith("abut"):
                    ar.member_location = f"Abut {ar.member_location}"[:27].rstrip(" -/,(")
                ar.bar_mark = _disambiguate_mark(ar.bar_mark, used_06, "A")
                used_06.add(ar.bar_mark.upper())
                comb_06.append(ar)
            ctx.bbs_sh06 = comb_06
    elif "abut_foundation" in lre or "foundation" in lre:
        fn6 = build_live_bbs_rows_from_eval(
            lre.get("abut_foundation") or lre.get("foundation"),
            "FOUNDATION",
            num_members=n_af_mem_06,
            steel_grade=gr,
            max_rows=14,
        )
        if fn6:
            ctx.bbs_sh06 = fn6

    # SH07: Deck Slab + Cross-Girder BBS
    dk7 = build_live_bbs_rows_from_eval(lre.get("deck_slab"), "DECK_SLAB", num_members=ctx.n_spans, steel_grade=gr, exclude_subdomains={"crash_barrier"}, max_rows=5, mark_prefix="D")  # 5 rows: SL-06 lists both transverse main mats (d1 top, d3 bottom) after the two distribution mats
    cg7 = build_live_bbs_rows_from_eval(lre.get("cross_girder"), "SUPERSTRUCTURE", num_members=2 * ctx.n_spans, steel_grade=gr, max_rows=4)
    if dk7 or cg7:
        ctx.bbs_sh07 = (dk7 or [r for r in ctx.bbs_sh07 if r.sheet_group == "DECK_SLAB"][:2]) + (cg7 or [r for r in ctx.bbs_sh07 if r.sheet_group == "SUPERSTRUCTURE"][:4])


def _populate_parametric_bbs_schedules(ctx: UnifiedBridgeGFCContext) -> None:
    """Compute genuine 1:1 IS:2502 Vector BBS rows synced with Active/`★ Default` Rebar Templates."""
    gr = ctx.rebar_groove = ctx.rebar_grade  # Fe500D
    L_sp = ctx.spans_mm[0]
    L_g = L_sp - ctx.exp_gap_mm if not ctx.is_continuous else ctx.total_len_mm - 100.0
    n_tot_girders = ctx.n_girders * (1 if ctx.is_continuous else ctx.n_spans)

    g_cfg = ctx.rebar_cfgs["rcc_girder"]
    d_cfg = ctx.rebar_cfgs["deck_slab"]
    bx_cfg = ctx.rebar_cfgs["box_culvert"]
    pc_cfg = ctx.rebar_cfgs["pier_cap"]
    ps_cfg = ctx.rebar_cfgs["pier_stem"]
    ab_cfg = ctx.rebar_cfgs["abutment"]
    fn_cfg = ctx.rebar_cfgs["foundation"]

    # ---------------- SH03: SUPERSTRUCTURE + DECK SLAB + CRASH BARRIER ----------------
    if ctx.family == "box_culvert":
        bc = ctx.box_culvert_mm
        w_tot = ctx.total_len_mm + 2.0 * bc["tw_mm"]
        h_tot = bc["ts_mm"] + bc["cell_h_mm"] + bc["tb_mm"]
        n_trans_bars = max(10, int(math.ceil(ctx.deck_w_mm / bx_cfg.main_spacing_mm)) + 1)
        n_dist_bars = max(8, int(math.ceil(w_tot / bx_cfg.sec_spacing_mm)) + 1)
        ctx.bbs_sh03 = [
            make_double_l_bar(
                sheet_group="SUPERSTRUCTURE", bar_mark="B1", member_location="Top/Bot Outer Main Mat",
                dia_mm=bx_cfg.main_dia_mm, main_span_b_mm=w_tot - 100.0, hook_a_mm=450.0,
                bars_per_member=n_trans_bars, num_members=2, spacing_mm=bx_cfg.main_spacing_mm, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="SUPERSTRUCTURE", bar_mark="B2", member_location="Top/Bot Inner Face Mat",
                dia_mm=bx_cfg.main_dia_mm, main_span_b_mm=w_tot - 100.0, hook_a_mm=350.0, invert_u=True,
                bars_per_member=n_trans_bars, num_members=2, spacing_mm=bx_cfg.main_spacing_mm, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="SUPERSTRUCTURE", bar_mark="W1", member_location="Outer/Inner Wall Vert.",
                dia_mm=bx_cfg.main_dia_mm, main_span_b_mm=h_tot - 100.0, hook_a_mm=420.0,
                bars_per_member=n_trans_bars * 2, num_members=ctx.n_spans + 1, spacing_mm=bx_cfg.main_spacing_mm, steel_grade=gr,
            ),
            make_cranked_curtailed_bar(
                sheet_group="SUPERSTRUCTURE", bar_mark="H1", member_location="45-Deg Corner Haunch",
                dia_mm=max(12, bx_cfg.sec_dia_mm), flat_len_b_mm=round(bc["haunch_mm"] * 1.42),
                crank_height_h_mm=320.0, end_tail_mm=220.0,
                bars_per_member=n_trans_bars, num_members=4 * ctx.n_spans, steel_grade=gr,
            ),
            make_straight_bar(
                sheet_group="SUPERSTRUCTURE", bar_mark="D1", member_location="Longitudinal Dist. Bars",
                dia_mm=bx_cfg.sec_dia_mm, straight_len_mm=ctx.deck_w_mm - 100.0,
                bars_per_member=n_dist_bars * 4, num_members=1, spacing_mm=bx_cfg.sec_spacing_mm, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="DECK_SLAB", bar_mark="CB1", member_location="M40 Crash Barrier Loops",
                dia_mm=16, main_span_b_mm=2100.0, hook_a_mm=450.0, invert_u=True,
                bars_per_member=max(10, int(ctx.total_len_mm / 150.0)), num_members=2, spacing_mm=150.0, steel_grade=gr,
            ),
        ]
    else:
        thru_cnt = max(4, int(math.ceil(g_cfg.main_count * 0.58)))
        curt_cnt = max(2, g_cfg.main_count - thru_cnt)
        end_zone_mm = min(0.22 * L_sp, 4200.0)
        n_st_end = max(8, int(math.ceil((2.0 * end_zone_mm) / g_cfg.stirrup_spc_end_mm)))
        n_st_mid = max(8, int(math.ceil(max(1000.0, L_sp - 2.0 * end_zone_mm) / g_cfg.stirrup_spc_mid_mm)))
        n_deck_trans = max(20, int(math.ceil(ctx.total_len_mm / d_cfg.main_spacing_mm)))
        n_deck_long = max(16, int(math.ceil(ctx.deck_w_mm / d_cfg.sec_spacing_mm)))

        super_rows = []
        if ctx.family == "psc_igirder":
            # Authentic Precast PSC I-Girder Untensioned Reinforcement + Anchorage Bursting Cage (matches Kapil Sir's 03/05/07 DXFs!)
            n_eb_rings = max(16, int(math.ceil(1500.0 / 90.0)) * 2)
            super_rows = [
                make_double_l_bar(
                    sheet_group="SUPERSTRUCTURE", bar_mark="P1",
                    member_location="Untensioned Bulb Bars",
                    dia_mm=max(16, min(25, g_cfg.main_dia_mm)), main_span_b_mm=L_g - 110.0, hook_a_mm=320.0,
                    bars_per_member=6, num_members=n_tot_girders, steel_grade=gr,
                ),
                make_straight_bar(
                    sheet_group="SUPERSTRUCTURE", bar_mark="P2",
                    member_location="Top Flange Hanger Bars",
                    dia_mm=16, straight_len_mm=L_g - 110.0,
                    bars_per_member=4, num_members=n_tot_girders, steel_grade=gr,
                ),
                make_closed_stirrup_135(
                    sheet_group="SUPERSTRUCTURE", bar_mark="PS1", member_location="End-Zone Web Stirrups",
                    dia_mm=max(12, g_cfg.stirrup_dia_mm), width_a_mm=max(180.0, ctx.web_thk_mm - 75.0),
                    depth_b_mm=max(600.0, ctx.super_depth_mm - 95.0),
                    bars_per_member=n_st_end, num_members=n_tot_girders,
                    spacing_mm=g_cfg.stirrup_spc_end_mm, legs=2, steel_grade=gr,
                ),
                make_closed_stirrup_135(
                    sheet_group="SUPERSTRUCTURE", bar_mark="PS2", member_location="Midspan Web Stirrups",
                    dia_mm=max(12, g_cfg.stirrup_dia_mm), width_a_mm=max(180.0, ctx.web_thk_mm - 75.0),
                    depth_b_mm=max(600.0, ctx.super_depth_mm - 95.0),
                    bars_per_member=n_st_mid, num_members=n_tot_girders,
                    spacing_mm=g_cfg.stirrup_spc_mid_mm, legs=2, steel_grade=gr,
                ),
                make_helical_spiral_bar(
                    sheet_group="SUPERSTRUCTURE", bar_mark="EB1", member_location="End-Block Bursting Helices",
                    dia_mm=16, core_dia_mm=260.0, pitch_mm=50.0, zone_height_mm=540.0,
                    num_members=n_tot_girders * 8, steel_grade=gr,
                ),
            ]
        elif ctx.family != "steel_composite":
            super_rows = [
                make_double_l_bar(
                    sheet_group="SUPERSTRUCTURE", bar_mark="G1",
                    member_location="Box/Web Bot Main" if ctx.family == "psc_box" else "Girder Bot Thru",
                    dia_mm=g_cfg.main_dia_mm, main_span_b_mm=L_g - 110.0, hook_a_mm=420.0,
                    bars_per_member=thru_cnt, num_members=n_tot_girders, steel_grade=gr,
                ),
                make_cranked_curtailed_bar(
                    sheet_group="SUPERSTRUCTURE", bar_mark="G2",
                    member_location="Web Hogging/Curt." if ctx.family == "psc_box" else "Girder Cranked Bars",
                    dia_mm=g_cfg.main_dia_mm, flat_len_b_mm=round(0.68 * L_sp),
                    crank_height_h_mm=max(350.0, ctx.super_depth_mm - 520.0), end_tail_mm=350.0,
                    bars_per_member=curt_cnt, num_members=n_tot_girders, steel_grade=gr,
                ),
                make_closed_stirrup_135(
                    sheet_group="SUPERSTRUCTURE", bar_mark="GS1", member_location="End Shear Stirrups",
                    dia_mm=g_cfg.stirrup_dia_mm, width_a_mm=max(240.0, ctx.web_thk_mm - 90.0),
                    depth_b_mm=max(420.0, ctx.super_depth_mm - 110.0),
                    bars_per_member=n_st_end, num_members=n_tot_girders,
                    spacing_mm=g_cfg.stirrup_spc_end_mm, legs=g_cfg.stirrup_legs, steel_grade=gr,
                ),
                make_closed_stirrup_135(
                    sheet_group="SUPERSTRUCTURE", bar_mark="GS2", member_location="Midspan Shear Stirrups",
                    dia_mm=g_cfg.stirrup_dia_mm, width_a_mm=max(240.0, ctx.web_thk_mm - 90.0),
                    depth_b_mm=max(420.0, ctx.super_depth_mm - 110.0),
                    bars_per_member=n_st_mid, num_members=n_tot_girders,
                    spacing_mm=g_cfg.stirrup_spc_mid_mm, legs=max(2, g_cfg.stirrup_legs // 2 * 2), steel_grade=gr,
                ),
            ]

        ctx.bbs_sh03 = super_rows + [
            make_double_l_bar(
                sheet_group="DECK_SLAB", bar_mark="D1", member_location="Deck Slab Top Trans.",
                dia_mm=d_cfg.main_dia_mm, main_span_b_mm=ctx.deck_w_mm - 90.0, hook_a_mm=160.0, invert_u=True,
                bars_per_member=n_deck_trans, num_members=1, spacing_mm=d_cfg.main_spacing_mm, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="DECK_SLAB", bar_mark="D2", member_location="Deck Slab Bot Trans.",
                dia_mm=d_cfg.sec_dia_mm, main_span_b_mm=ctx.deck_w_mm - 90.0, hook_a_mm=160.0,
                bars_per_member=n_deck_trans, num_members=1, spacing_mm=d_cfg.sec_spacing_mm, steel_grade=gr,
            ),
            make_straight_bar(
                sheet_group="DECK_SLAB", bar_mark="D3", member_location="Deck Long. Dist. Top/Bot",
                dia_mm=12, straight_len_mm=ctx.total_len_mm - 120.0,
                bars_per_member=n_deck_long * 2, num_members=1, spacing_mm=d_cfg.sec_spacing_mm, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="DECK_SLAB", bar_mark="CB1", member_location="M40 Crash Barrier Loops",
                dia_mm=16, main_span_b_mm=2150.0, hook_a_mm=460.0, invert_u=True,
                bars_per_member=max(12, int(ctx.total_len_mm / 150.0)), num_members=2, spacing_mm=150.0, steel_grade=gr,
            ),
        ]

    # ---------------- SH04: PIER & PIER-CAP (OR DIAPHRAGM & APPROACH SLAB FOR 1-SPAN) ----------------
    n_piers = max(1, ctx.n_spans - 1)
    if ctx.n_spans >= 2 and ctx.family != "box_culvert":
        n_cap_st = max(14, int(math.ceil(ctx.pier_cap_l_trans_mm / pc_cfg.stirrup_spc_end_mm)))
        ctx.bbs_sh04 = [
            make_double_l_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="PC1", member_location="Pier Cap Top Hogging",
                dia_mm=pc_cfg.main_dia_mm, main_span_b_mm=ctx.pier_cap_l_trans_mm - 110.0,
                hook_a_mm=max(450.0, ctx.pier_cap_h_mm - 200.0), invert_u=True,
                bars_per_member=pc_cfg.main_count, num_members=n_piers, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="PC2", member_location="Pier Cap Bot Main",
                dia_mm=pc_cfg.sec_dia_mm, main_span_b_mm=ctx.pier_cap_l_trans_mm - 110.0,
                hook_a_mm=420.0, bars_per_member=pc_cfg.sec_count, num_members=n_piers, steel_grade=gr,
            ),
            make_closed_stirrup_135(
                sheet_group="SUBSTRUCTURE", bar_mark="PC3", member_location="Pier Cap Shear Stirrups",
                dia_mm=pc_cfg.stirrup_dia_mm, width_a_mm=ctx.pier_cap_w_long_mm - 110.0,
                depth_b_mm=ctx.pier_cap_h_mm - 110.0, bars_per_member=n_cap_st,
                num_members=n_piers, spacing_mm=pc_cfg.stirrup_spc_end_mm, legs=pc_cfg.stirrup_legs, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="P1",
                member_location="Wall Pier Verticals" if ctx.pier_type == "wall" else "Pier Col Main Vert.",
                dia_mm=ps_cfg.main_dia_mm,
                main_span_b_mm=ctx.pier_shaft_h_mm + ctx.pier_cap_h_mm + ctx.pier_cap_fnd_h_mm - 320.0,
                hook_a_mm=420.0, hook_c_mm=450.0,
                bars_per_member=(max(28, int(2.0 * ctx.pier_wall_w_mm / ps_cfg.main_spacing_mm)) if ctx.pier_type == "wall" else ps_cfg.main_count * ctx.pier_n_cols),
                num_members=n_piers, spacing_mm=(ps_cfg.main_spacing_mm if ctx.pier_type == "wall" else None), steel_grade=gr,
            ),
            (
                make_closed_stirrup_135(
                    sheet_group="SUBSTRUCTURE", bar_mark="P2", member_location="Wall Pier Closed Ties",
                    dia_mm=ps_cfg.stirrup_dia_mm, width_a_mm=ctx.pier_wall_t_mm - 110.0,
                    depth_b_mm=min(1800.0, ctx.pier_wall_w_mm - 120.0),
                    bars_per_member=max(18, int(ctx.pier_shaft_h_mm / ps_cfg.stirrup_spc_end_mm)) * max(2, int(ctx.pier_wall_w_mm / 1600.0)),
                    num_members=n_piers, spacing_mm=ps_cfg.stirrup_spc_end_mm, legs=4, steel_grade=gr,
                )
                if ctx.pier_type == "wall"
                else make_helical_spiral_bar(
                    sheet_group="SUBSTRUCTURE", bar_mark="P2", member_location="Pier Hinge Spiral (SP:114)",
                    dia_mm=ps_cfg.stirrup_dia_mm, core_dia_mm=ctx.pier_col_dia_mm - 110.0,
                    pitch_mm=ps_cfg.stirrup_spc_end_mm, zone_height_mm=ctx.pier_shaft_h_mm,
                    num_members=n_piers * ctx.pier_n_cols, steel_grade=gr,
                )
            ),
            make_straight_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="PD1", member_location="Pedestal 8ø Bursting Mesh",
                dia_mm=10, straight_len_mm=ctx.ped_size_mm - 80.0,
                bars_per_member=14, num_members=n_piers * max(2, ctx.n_girders) * 2, spacing_mm=100.0, steel_grade=gr,
            ),
            (
                make_double_l_bar(
                    sheet_group="FOUNDATION", bar_mark="WL5", member_location="Pier Well Cap 2-Way Mat",
                    dia_mm=max(20, fn_cfg.main_dia_mm), main_span_b_mm=max(1000.0, ctx.well_outer_d_mm - 150.0),
                    hook_a_mm=min(520.0, max(180.0, ctx.pier_cap_fnd_h_mm - 200.0)),
                    bars_per_member=max(12, int(math.ceil(ctx.well_outer_d_mm / fn_cfg.main_spacing_mm))) * 2,
                    num_members=n_piers * max(1, int(ctx.pier_n_wells)), spacing_mm=fn_cfg.main_spacing_mm, steel_grade=gr,
                )
                if ctx.pier_found_kind == "well"
                else make_double_l_bar(
                    sheet_group="FOUNDATION", bar_mark="F1", member_location="Pier Fnd Cap/Ftg Main Mat",
                    dia_mm=max(20, fn_cfg.main_dia_mm), main_span_b_mm=max(1000.0, ctx.pier_cap_fnd_w_mm - 150.0),
                    hook_a_mm=min(520.0, max(180.0, ctx.pier_cap_fnd_h_mm - 200.0)),
                    bars_per_member=max(14, int(math.ceil(ctx.pier_cap_fnd_l_mm / fn_cfg.main_spacing_mm))),
                    num_members=n_piers, spacing_mm=fn_cfg.main_spacing_mm, steel_grade=gr,
                )
            ),
        ]
    else:
        # 1-Span Bridge / Box Culvert: Approach Slab, Curtain/Toe Wall & Diaphragm R/F Schedule
        n_ap_main = max(16, int(math.ceil(ctx.cway_w_mm / 150.0)))
        n_ap_dist = max(14, int(math.ceil(ctx.approach_slab_len_mm / 175.0)))
        ctx.bbs_sh04 = [
            make_double_l_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="AP1", member_location="3.5m Approach Slab Bot",
                dia_mm=16, main_span_b_mm=ctx.approach_slab_len_mm - 100.0, hook_a_mm=200.0,
                bars_per_member=n_ap_main, num_members=2, spacing_mm=150.0, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="AP2", member_location="3.5m Approach Slab Top",
                dia_mm=12, main_span_b_mm=ctx.approach_slab_len_mm - 100.0, hook_a_mm=180.0, invert_u=True,
                bars_per_member=n_ap_main, num_members=2, spacing_mm=150.0, steel_grade=gr,
            ),
            make_straight_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="AP3", member_location="Approach Slab Trans. Bars",
                dia_mm=12, straight_len_mm=ctx.cway_w_mm - 100.0,
                bars_per_member=n_ap_dist * 2, num_members=2, spacing_mm=175.0, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="SUBSTRUCTURE", bar_mark="XG1", member_location="End Cross-Girder / Curtain",
                dia_mm=20, main_span_b_mm=ctx.deck_w_mm - 400.0, hook_a_mm=350.0,
                bars_per_member=10, num_members=2, steel_grade=gr,
            ),
            make_closed_stirrup_135(
                sheet_group="SUBSTRUCTURE", bar_mark="XG2", member_location="Cross-Girder 2L Stirrups",
                dia_mm=12, width_a_mm=240.0, depth_b_mm=max(600.0, ctx.super_depth_mm - 320.0),
                bars_per_member=max(16, int(ctx.deck_w_mm / 200.0)), num_members=2, spacing_mm=200.0, legs=2, steel_grade=gr,
            ),
        ]

    # ---------------- HELPER: PARAMETRIC FOUNDATION BBS (100% SEPARATE PIER vs ABUTMENT) ----------------
    def _build_param_foundation_rows(
        fkind_in: str,
        cap_w: float,
        cap_l: float,
        cap_h: float,
        pile_dia: float,
        pile_nl: int,
        pile_nt: int,
        pile_len: float,
        well_od: float,
        well_id: float,
        well_len: float,
        n_wells_per_sup: int,
        n_supports: int,
        loc_prefix: str = "",
        mark_pfx: str = "",
        compact: bool = False,
    ) -> list[BBSRow]:
        fk_l = str(fkind_in or "open").lower()
        n_sup = max(1, int(n_supports))
        lp = f"{loc_prefix} " if loc_prefix else ""

        def _mk(base: str) -> str:
            if not mark_pfx:
                return base[:3]
            if len(base) >= 3:
                return f"{mark_pfx}{base[0]}{base[-1]}"[:3]
            return f"{mark_pfx}{base}"[:3]

        if fk_l == "well":
            d_o = max(2500.0, float(well_od or 6000.0))
            d_i = float(well_id) if (0.0 < float(well_id or 0.0) < d_o - 300.0) else max(1200.0, d_o - 2.0 * max(650.0, 0.14 * d_o))
            st_t = max(450.0, 0.5 * (d_o - d_i))
            w_l = max(4000.0, float(well_len or 12000.0))
            nw_tot = n_sup * max(1, int(n_wells_per_sup or 1))
            curb_h = min(2000.0, max(1200.0, round(0.28 * d_o), min(2000.0, 0.22 * w_l)))
            n_out_v = max(24, int(round(math.pi * (d_o - 150.0) / 300.0)))
            n_in_v = max(20, int(round(math.pi * (d_i + 150.0) / 300.0)))
            n_diag = max(16, int(round(math.pi * (d_o - st_t) / 450.0)))
            diag_leg = max(1200.0, round(math.hypot(max(300.0, st_t - 150.0), max(800.0, curb_h - 150.0))))
            w_rows: list[BBSRow] = [
                make_l_bend_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("WL1"), member_location=f"{lp}Well Outer Steining Vert"[:27],
                    dia_mm=25, leg_a_mm=round(w_l + cap_h - 150.0), leg_b_mm=260.0,
                    bars_per_member=n_out_v, num_members=nw_tot, steel_grade=gr,
                ),
                make_l_bend_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("WL2"), member_location=f"{lp}Well Inner Steining Vert"[:27],
                    dia_mm=20, leg_a_mm=round(max(1200.0, w_l - curb_h + cap_h - 150.0)), leg_b_mm=260.0,
                    bars_per_member=n_in_v, num_members=nw_tot, steel_grade=gr,
                ),
                make_helical_spiral_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("WL3"), member_location=f"{lp}Well Outer Steining Hoops"[:27],
                    dia_mm=16, core_dia_mm=max(1000.0, d_o - 150.0), pitch_mm=125.0,
                    zone_height_mm=max(1500.0, w_l - 150.0), num_members=nw_tot, steel_grade=gr,
                ),
                make_double_l_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("WL5"), member_location=f"{lp}Well Cap 2-Way Mat"[:27],
                    dia_mm=max(20, fn_cfg.main_dia_mm), main_span_b_mm=max(1000.0, d_o - 150.0),
                    hook_a_mm=min(520.0, max(180.0, cap_h - 200.0)),
                    bars_per_member=max(12, int(math.ceil(d_o / max(100.0, fn_cfg.main_spacing_mm)))) * 2,
                    num_members=nw_tot, spacing_mm=fn_cfg.main_spacing_mm, steel_grade=gr,
                ),
                make_l_bend_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("WL7"), member_location=f"{lp}37-Deg Curb Cutting Diags"[:27],
                    dia_mm=16, leg_a_mm=diag_leg, leg_b_mm=450.0,
                    bars_per_member=n_diag, num_members=nw_tot, steel_grade=gr,
                ),
            ]
            return w_rows

        hk_bot = min(520.0, max(180.0, cap_h - 200.0))
        hk_top = min(480.0, max(160.0, cap_h - 220.0))
        n_fx = max(14, int(math.ceil(cap_l / max(100.0, fn_cfg.main_spacing_mm))))
        n_fy = max(10, int(math.ceil(cap_w / max(100.0, fn_cfg.main_spacing_mm))))
        n_ft = max(12, int(math.ceil(cap_l / max(100.0, fn_cfg.sec_spacing_mm))))
        mat_rows: list[BBSRow] = [
            make_double_l_bar(
                sheet_group="FOUNDATION", bar_mark=_mk("F1"), member_location=f"{lp}{fk_l.title()} Bot X-Dir U-Mat"[:27],
                dia_mm=max(20, fn_cfg.main_dia_mm), main_span_b_mm=max(800.0, cap_w - 150.0),
                hook_a_mm=hk_bot, bars_per_member=n_fx, num_members=n_sup, spacing_mm=fn_cfg.main_spacing_mm, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="FOUNDATION", bar_mark=_mk("F2"), member_location=f"{lp}{fk_l.title()} Bot Y-Dir U-Mat"[:27],
                dia_mm=max(20, fn_cfg.main_dia_mm), main_span_b_mm=max(800.0, cap_l - 150.0),
                hook_a_mm=hk_bot, bars_per_member=n_fy, num_members=n_sup, spacing_mm=fn_cfg.main_spacing_mm, steel_grade=gr,
            ),
            make_double_l_bar(
                sheet_group="FOUNDATION", bar_mark=_mk("F3"), member_location=f"{lp}{fk_l.title()} Top Uplift Mat"[:27],
                dia_mm=max(16, fn_cfg.sec_dia_mm), main_span_b_mm=max(800.0, cap_w - 150.0),
                hook_a_mm=hk_top, invert_u=True, bars_per_member=n_ft, num_members=n_sup, spacing_mm=fn_cfg.sec_spacing_mm, steel_grade=gr,
            ),
        ]
        if not compact:
            mat_rows.extend([
                make_closed_stirrup_135(
                    sheet_group="FOUNDATION", bar_mark=_mk("F5"), member_location=f"{lp}Side-Face Binders"[:27],
                    dia_mm=16, width_a_mm=max(600.0, cap_w - 150.0), depth_b_mm=max(600.0, cap_l - 150.0),
                    bars_per_member=max(4, int(cap_h / 180.0)), num_members=n_sup, spacing_mm=180.0, steel_grade=gr,
                ),
                make_straight_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("F6"), member_location=f"{lp}Vertical Mat Chairs"[:27],
                    dia_mm=12, straight_len_mm=max(700.0, cap_h + 150.0),
                    bars_per_member=20, num_members=n_sup, spacing_mm=300.0, steel_grade=gr,
                ),
            ])
        if fk_l == "pile":
            tot_p = n_sup * max(1, int(pile_nl)) * max(1, int(pile_nt))
            mat_rows.extend([
                make_l_bend_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("PP1"), member_location=f"{lp}Pile Main ({fn_cfg.main_count}N)"[:27],
                    dia_mm=max(20, fn_cfg.main_dia_mm), leg_a_mm=round(pile_len + 750.0), leg_b_mm=450.0,
                    bars_per_member=fn_cfg.main_count, num_members=tot_p, steel_grade=gr,
                ),
                make_helical_spiral_bar(
                    sheet_group="FOUNDATION", bar_mark=_mk("PP2"), member_location=f"{lp}Pile Helical Spiral"[:27],
                    dia_mm=max(10, fn_cfg.stirrup_dia_mm), core_dia_mm=max(400.0, pile_dia - 150.0),
                    pitch_mm=fn_cfg.stirrup_spc_end_mm, zone_height_mm=pile_len,
                    num_members=tot_p, steel_grade=gr,
                ),
            ])
        return mat_rows

    # ---------------- SH05: ABUTMENTS (2 Nos), DIRT WALL, RETURN WALLS & ABUTMENT FOUNDATIONS ONLY ----------------
    ab_len_trans = ctx.abut_cap_fnd_l_mm
    n_ab_vert = max(20, int(math.ceil(ab_len_trans / ab_cfg.main_spacing_mm)))
    n_ab_hz = max(14, int(math.ceil((ctx.abut_stem_h_mm + ctx.abut_cap_h_mm) / ab_cfg.sec_spacing_mm)))

    ctx.bbs_sh05 = [
        make_double_l_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="AS1", member_location="Abutment Earth-Face Vert.",
            dia_mm=ab_cfg.main_dia_mm,
            main_span_b_mm=ctx.abut_stem_h_mm + ctx.abut_cap_h_mm + ctx.abut_cap_fnd_h_mm - 220.0,
            hook_a_mm=550.0, hook_c_mm=380.0,
            bars_per_member=n_ab_vert, num_members=2, spacing_mm=ab_cfg.main_spacing_mm, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="AS2", member_location="Abutment River-Face Vert.",
            dia_mm=ab_cfg.sec_dia_mm,
            main_span_b_mm=ctx.abut_stem_h_mm + ctx.abut_cap_h_mm + ctx.abut_cap_fnd_h_mm - 220.0,
            hook_a_mm=450.0, hook_c_mm=350.0,
            bars_per_member=n_ab_vert, num_members=2, spacing_mm=ab_cfg.sec_spacing_mm, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="DW1", member_location="Dirt-Wall Corbel U-Bars",
            dia_mm=16, main_span_b_mm=max(1600.0, ctx.dirt_wall_h_mm + 200.0), hook_a_mm=420.0, invert_u=True,
            bars_per_member=n_ab_vert, num_members=2, spacing_mm=150.0, steel_grade=gr,
        ),
        make_l_bend_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="RW1", member_location="Return-Wall Corner L-Bars",
            dia_mm=16, leg_a_mm=1450.0, leg_b_mm=1450.0,
            bars_per_member=n_ab_hz * 2, num_members=4, spacing_mm=150.0, steel_grade=gr,
        ),
    ] + _build_param_foundation_rows(
        ctx.abut_found_kind,
        ctx.abut_cap_fnd_w_mm,
        ctx.abut_cap_fnd_l_mm,
        ctx.abut_cap_fnd_h_mm,
        ctx.abut_pile_dia_mm,
        ctx.abut_pile_n_long,
        ctx.abut_pile_n_trans,
        ctx.abut_pile_len_mm,
        ctx.abut_well_outer_d_mm,
        ctx.abut_well_inner_d_mm,
        ctx.abut_well_len_mm,
        ctx.abut_n_wells,
        n_supports=2,
        loc_prefix="Abut",
        mark_pfx="",
        compact=True,
    )

    # ---------------- SH06: DEDICATED FOUNDATION SETTING-OUT & R/F BBS (PIER + ABUTMENT SEPARATE!) ----------------
    if ctx.n_spans >= 2 and ctx.family != "box_culvert":
        p_rows_fb = _build_param_foundation_rows(
            ctx.pier_found_kind,
            ctx.pier_cap_fnd_w_mm,
            ctx.pier_cap_fnd_l_mm,
            ctx.pier_cap_fnd_h_mm,
            ctx.pier_pile_dia_mm,
            ctx.pier_pile_n_long,
            ctx.pier_pile_n_trans,
            ctx.pier_pile_len_mm,
            ctx.well_outer_d_mm,
            ctx.well_inner_d_mm,
            ctx.pier_well_len_mm,
            ctx.pier_n_wells,
            n_supports=max(1, ctx.n_spans - 1),
            loc_prefix="Pier",
            mark_pfx="",
            compact=False,
        )
        a_rows_fb = _build_param_foundation_rows(
            ctx.abut_found_kind,
            ctx.abut_cap_fnd_w_mm,
            ctx.abut_cap_fnd_l_mm,
            ctx.abut_cap_fnd_h_mm,
            ctx.abut_pile_dia_mm,
            ctx.abut_pile_n_long,
            ctx.abut_pile_n_trans,
            ctx.abut_pile_len_mm,
            ctx.abut_well_outer_d_mm,
            ctx.abut_well_inner_d_mm,
            ctx.abut_well_len_mm,
            ctx.abut_n_wells,
            n_supports=2,
            loc_prefix="Abut",
            mark_pfx="A",
            compact=True,
        )
        ctx.bbs_sh06 = p_rows_fb + a_rows_fb
    else:
        ctx.bbs_sh06 = _build_param_foundation_rows(
            ctx.abut_found_kind,
            ctx.abut_cap_fnd_w_mm,
            ctx.abut_cap_fnd_l_mm,
            ctx.abut_cap_fnd_h_mm,
            ctx.abut_pile_dia_mm,
            ctx.abut_pile_n_long,
            ctx.abut_pile_n_trans,
            ctx.abut_pile_len_mm,
            ctx.abut_well_outer_d_mm,
            ctx.abut_well_inner_d_mm,
            ctx.abut_well_len_mm,
            ctx.abut_n_wells,
            n_supports=2,
            loc_prefix="",
            mark_pfx="",
            compact=False,
        )

    # ---------------- SH07: DECK SLAB (SPLIT PLAN) & END/INT CROSS-GIRDER (100T JACKING) BBS ----------------
    n_dk_tr = max(24, int(math.ceil(L_g / d_cfg.main_spacing_mm)))
    n_dk_ln = max(20, int(math.ceil(ctx.deck_w_mm / d_cfg.sec_spacing_mm)))
    cg_len = max(4200.0, ctx.deck_w_mm - 1200.0)
    cg_depth = max(850.0, ctx.super_depth_mm - ctx.slab_thk_mm - 200.0)
    n_end_cgs = 2 * ctx.n_spans
    ctx.bbs_sh07 = [
        make_double_l_bar(
            sheet_group="DECK_SLAB", bar_mark="D1", member_location="Deck Trans. Top & Bot U-Mat",
            dia_mm=d_cfg.main_dia_mm, main_span_b_mm=ctx.deck_w_mm - 90.0,
            hook_a_mm=max(140.0, ctx.slab_thk_mm - 80.0),
            bars_per_member=n_dk_tr * 2, num_members=ctx.n_spans, spacing_mm=d_cfg.main_spacing_mm, steel_grade=gr,
        ),
        make_straight_bar(
            sheet_group="DECK_SLAB", bar_mark="D2", member_location="Deck Long. Dist. 2-Mat",
            dia_mm=d_cfg.sec_dia_mm, straight_len_mm=L_g - 100.0,
            bars_per_member=n_dk_ln * 2, num_members=ctx.n_spans, spacing_mm=d_cfg.sec_spacing_mm, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="CG1", member_location="End Diaph. Bot 100T Jacking",
            dia_mm=25, main_span_b_mm=cg_len - 100.0, hook_a_mm=380.0,
            bars_per_member=6, num_members=n_end_cgs, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="CG2", member_location="End Diaph. Top Continuity",
            dia_mm=20, main_span_b_mm=cg_len - 100.0, hook_a_mm=350.0, invert_u=True,
            bars_per_member=4, num_members=n_end_cgs, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUPERSTRUCTURE", bar_mark="CG3", member_location="End Diaph. 4L Zoned Stirrup",
            dia_mm=12, width_a_mm=260.0, depth_b_mm=cg_depth - 90.0,
            bars_per_member=max(24, int(cg_len / 125.0)), num_members=n_end_cgs, spacing_mm=125.0, legs=4, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUPERSTRUCTURE", bar_mark="CG6", member_location="100T Jacking Pad Burst Mesh",
            dia_mm=10, width_a_mm=380.0, depth_b_mm=380.0,
            bars_per_member=12, num_members=n_end_cgs * 2, spacing_mm=75.0, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="DECK_SLAB", bar_mark="CG7", member_location="Exp-Joint Deck Edge U-Bars",
            dia_mm=16, main_span_b_mm=850.0, hook_a_mm=max(140.0, ctx.slab_thk_mm - 80.0),
            bars_per_member=max(30, int(ctx.deck_w_mm / 150.0)), num_members=n_end_cgs, spacing_mm=150.0, steel_grade=gr,
        ),
    ]

    # ---------------- SH08: MISC DETAILS (CRASH BARRIER, APPROACH SLAB, PEDESTAL MESH) BBS ----------------
    n_cb_loops = max(40, int(math.ceil(ctx.total_len_mm / 125.0)))
    n_ap_m = max(24, int(math.ceil(ctx.cway_w_mm / 150.0)))
    n_ap_d = max(18, int(math.ceil(ctx.approach_slab_len_mm / 175.0)))
    n_peds_tot = ctx.n_girders * (2 + max(0, ctx.n_spans - 1) * (1 if ctx.is_continuous else 2))
    ctx.bbs_sh08 = [
        make_double_l_bar(
            sheet_group="DECK_SLAB", bar_mark="CB1", member_location="IRC:5 M40 Crash Barrier Loop",
            dia_mm=16, main_span_b_mm=1950.0, hook_a_mm=520.0,
            bars_per_member=n_cb_loops, num_members=2, spacing_mm=125.0, steel_grade=gr,
        ),
        make_straight_bar(
            sheet_group="DECK_SLAB", bar_mark="CB2", member_location="Crash Barrier Long. (6/Side)",
            dia_mm=12, straight_len_mm=ctx.total_len_mm - 100.0,
            bars_per_member=6, num_members=2, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="AP1", member_location="3.5m Approach Slab Bot Main",
            dia_mm=16, main_span_b_mm=ctx.approach_slab_len_mm - 100.0, hook_a_mm=200.0,
            bars_per_member=n_ap_m, num_members=2, spacing_mm=150.0, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="AP2", member_location="3.5m Approach Slab Top Mat",
            dia_mm=12, main_span_b_mm=ctx.approach_slab_len_mm - 100.0, hook_a_mm=180.0, invert_u=True,
            bars_per_member=n_ap_m, num_members=2, spacing_mm=150.0, steel_grade=gr,
        ),
        make_straight_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="AP3", member_location="Approach Slab Trans. Dist.",
            dia_mm=12, straight_len_mm=ctx.cway_w_mm - 100.0,
            bars_per_member=n_ap_d * 2, num_members=2, spacing_mm=175.0, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUBSTRUCTURE", bar_mark="BM1", member_location="575x575 Pedestal T8 Mesh (007)",
            dia_mm=8, width_a_mm=575.0, depth_b_mm=575.0,
            bars_per_member=6, num_members=n_peds_tot, spacing_mm=75.0, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUBSTRUCTURE", bar_mark="PC7", member_location="Pedestal Closed Bursting Cage",
            dia_mm=12, width_a_mm=max(480.0, ctx.ped_size_mm - 90.0), depth_b_mm=max(480.0, ctx.ped_size_mm - 90.0),
            bars_per_member=4, num_members=n_peds_tot, spacing_mm=100.0, steel_grade=gr,
        ),
    ]

    # ---------------- SH11: END-BLOCK ANCHORAGE SPIRALS, M1 & m1 BURSTING MESHES BBS ----------------
    n_eb_ends = 2 * ctx.n_spans * max(1, ctx.n_girders)
    n_cabs = max(4, len(ctx.pt_cables_spec)) if ctx.family in ("psc_igirder", "psc_box") else 2
    ctx.bbs_sh11 = [
        make_helical_spiral_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="SP1", member_location="Anchorage 9-Turn Spiral (SP:105)",
            dia_mm=20 if ctx.family in ("psc_igirder", "psc_box") else 16,
            core_dia_mm=280.0, pitch_mm=60.0, zone_height_mm=540.0,
            num_members=n_eb_ends * n_cabs, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUPERSTRUCTURE", bar_mark="M1", member_location="End-Block 3-Layer Bursting Grid",
            dia_mm=12, width_a_mm=max(520.0, ctx.bulb_w_mm - 120.0), depth_b_mm=max(900.0, ctx.super_depth_mm - 450.0),
            bars_per_member=15, num_members=n_eb_ends, spacing_mm=100.0, legs=4, steel_grade=gr,
        ),
        make_straight_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="m1", member_location="675x675 Bearing Seat 2-Layer Mesh",
            dia_mm=8, straight_len_mm=675.0,
            bars_per_member=40, num_members=n_eb_ends, spacing_mm=75.0, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUPERSTRUCTURE", bar_mark="EB1", member_location="End-Block 4L Closed Stirrups",
            dia_mm=16, width_a_mm=max(520.0, ctx.bulb_w_mm - 100.0), depth_b_mm=max(950.0, ctx.super_depth_mm - 320.0),
            bars_per_member=max(16, int(ctx.end_block_len_mm / 90.0)), num_members=n_eb_ends, spacing_mm=90.0, legs=4, steel_grade=gr,
        ),
        make_straight_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="SK1", member_location="Girder Web Side-Face Skin Bars",
            dia_mm=12, straight_len_mm=L_g - 120.0,
            bars_per_member=10, num_members=ctx.n_spans * max(1, ctx.n_girders), spacing_mm=150.0, steel_grade=gr,
        ),
    ]

    # ---------------- SH12: END (JACK-UP DEEP-BEAM) & INTERMEDIATE CROSS-GIRDERS SHOP BBS ----------------
    xg_len_full = max(4200.0, ctx.deck_w_mm - 900.0)
    n_int_xgs = max(1, ctx.int_xg_count) * ctx.n_spans
    ctx.bbs_sh12 = [
        make_double_l_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="XG1", member_location="End XG Top Jack-Up Hogging",
            dia_mm=25, main_span_b_mm=xg_len_full - 100.0, hook_a_mm=450.0, invert_u=True,
            bars_per_member=8, num_members=n_end_cgs, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="XG2", member_location="End XG Bot Deep-Beam Tie",
            dia_mm=25, main_span_b_mm=xg_len_full - 100.0, hook_a_mm=450.0,
            bars_per_member=6, num_members=n_end_cgs, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUPERSTRUCTURE", bar_mark="XG3", member_location="End XG 4L Deep-Beam Stirrups",
            dia_mm=12, width_a_mm=max(260.0, ctx.end_xg_w_mm - 90.0), depth_b_mm=max(750.0, ctx.end_xg_h_mm - 100.0),
            bars_per_member=max(28, int(xg_len_full / 100.0)), num_members=n_end_cgs, spacing_mm=100.0, legs=4, steel_grade=gr,
        ),
        make_straight_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="m2", member_location="325x325 Hydraulic Jack Pad Mesh",
            dia_mm=8, straight_len_mm=325.0,
            bars_per_member=24, num_members=n_end_cgs * max(2, ctx.n_girders - 1), spacing_mm=65.0, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUPERSTRUCTURE", bar_mark="IX1", member_location="Int. Cross-Girder Top & Bot",
            dia_mm=25, main_span_b_mm=xg_len_full - 100.0, hook_a_mm=420.0,
            bars_per_member=12, num_members=n_int_xgs, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUPERSTRUCTURE", bar_mark="IX2", member_location="Int. XG 2L Torsion Stirrups",
            dia_mm=12, width_a_mm=max(200.0, ctx.int_xg_w_mm - 90.0), depth_b_mm=max(750.0, ctx.int_xg_h_mm - 100.0),
            bars_per_member=max(24, int(xg_len_full / 125.0)), num_members=n_int_xgs, spacing_mm=125.0, legs=2, steel_grade=gr,
        ),
    ]

    # ---------------- SH15 (ctx.bbs_sh13): 2D RETURN WALL & SEISMIC STOPPERS SHOP BBS ----------------
    rw_h_tot = max(3500.0, ctx.abut_stem_h_mm + ctx.abut_cap_h_mm + ctx.dirt_wall_h_mm)
    n_rw_v = max(22, int(math.ceil(ctx.return_wall_len_mm / 125.0)))
    n_rw_h = max(24, int(math.ceil(rw_h_tot / 125.0)))
    n_sups_stop = 2 + max(0, ctx.n_spans - 1)
    ctx.bbs_sh13 = [
        make_l_bend_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="RW1", member_location="Return Wall Earth-Face Vert.",
            dia_mm=20, leg_a_mm=rw_h_tot + 450.0, leg_b_mm=650.0,
            bars_per_member=n_rw_v, num_members=4, spacing_mm=125.0, steel_grade=gr,
        ),
        make_l_bend_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="RW2", member_location="Return Wall Outer-Face Vert.",
            dia_mm=16, leg_a_mm=rw_h_tot + 380.0, leg_b_mm=500.0,
            bars_per_member=n_rw_v, num_members=4, spacing_mm=150.0, steel_grade=gr,
        ),
        make_l_bend_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="RW3", member_location="Return-Stem Corner Loop (Sec E-E)",
            dia_mm=20, leg_a_mm=ctx.return_wall_len_mm + 350.0, leg_b_mm=950.0,
            bars_per_member=n_rw_h, num_members=4, spacing_mm=125.0, steel_grade=gr,
        ),
        make_double_l_bar(
            sheet_group="SUBSTRUCTURE", bar_mark="ST1", member_location="Seismic Stopper 16-T20 Dowels",
            dia_mm=20, main_span_b_mm=780.0, hook_a_mm=980.0, invert_u=True,
            bars_per_member=16, num_members=n_sups_stop * 4, steel_grade=gr,
        ),
        make_closed_stirrup_135(
            sheet_group="SUBSTRUCTURE", bar_mark="ST2", member_location="Seismic Stopper Closed Hoops",
            dia_mm=12, width_a_mm=780.0, depth_b_mm=780.0,
            bars_per_member=7, num_members=n_sups_stop * 4, spacing_mm=100.0, legs=4, steel_grade=gr,
        ),
    ]


def complete_bbs_rows(ctx: UnifiedBridgeGFCContext) -> list[BBSRow]:
    """Every bar group of the bridge exactly once, for steel totals (estimate, report, BBS CSV totals).

    The per-sheet schedules (`bbs_sh03..07`) are trimmed with `max_rows` to fit the drawing table, repeat the same
    component on two sheets (deck slab on SH03 and SH07, foundation on SH05 and SH06) and keep the crash barrier on
    SH03 and SH08. Summing them dropped trimmed groups (e.g. cross girders, F4..F6, pile cage) and double-counted others.
    Here each live template component is expanded in full once; parametric-only rows (end block, pedestal, dirt/return
    wall, misc SH08 items) are added once. Without a live evaluation the old sheet sum is kept, minus duplicate marks.
    """
    from .gfc_live_rebar_overlay import build_live_bbs_rows_from_eval

    lre = ctx.live_rebar_eval or {}
    if not lre:
        seen: set[tuple[str, str]] = set()
        out_fb: list[BBSRow] = []
        src_fb = (
            list(ctx.bbs_sh03)
            + [r for r in ctx.bbs_sh04 if r.sheet_group != "FOUNDATION"]
            + [r for r in ctx.bbs_sh05 if r.sheet_group != "FOUNDATION"]
            + (list(ctx.bbs_sh06) if ctx.family != "box_culvert" else [])
            + list(ctx.bbs_sh08)
        )
        for r in src_fb:
            key = (r.bar_mark.upper(), r.member_location.strip().lower()[:12])
            if r.bar_mark.upper().startswith("CB"):
                key = (r.bar_mark.upper(), "cb")
            if key in seen:
                continue
            seen.add(key)
            out_fb.append(r)
        return out_fb

    gr = ctx.rebar_grade
    n_sp = max(1, int(ctx.n_spans or 1))
    n_piers = max(0, n_sp - 1) if ctx.family != "box_culvert" else 0
    n_pf_mem = n_piers * (max(1, int(ctx.pier_n_wells)) if ctx.pier_found_kind == "well" else 1)
    n_af_mem = (2 * (max(1, int(ctx.abut_n_wells)) if ctx.abut_found_kind == "well" else 1)) if ctx.family != "box_culvert" else 0
    big = 10 ** 6
    # component -> (members, sheet group); separate Pier vs Abutment foundations accurately!
    members = {
        "box_culvert": (1, "SUPERSTRUCTURE"),
        "rcc_girder": (n_sp, "SUPERSTRUCTURE"),
        "deck_slab": (n_sp, "DECK_SLAB"),
        "cross_girder": (2 * n_sp, "SUPERSTRUCTURE"),
        "pier_cap": (n_piers, "SUBSTRUCTURE"),
        "pier_stem": (_pier_stem_bbs_num_members(ctx, lre.get("pier_stem"), n_piers), "SUBSTRUCTURE"),
        "abutment": (2 if ctx.family != "box_culvert" else 0, "SUBSTRUCTURE"),
        "foundation": (n_pf_mem if n_piers > 0 else (0 if "abut_foundation" in lre else n_af_mem), "FOUNDATION"),
        "abut_foundation": (n_af_mem, "FOUNDATION"),
    }
    rows: list[BBSRow] = []
    live_ab_fnd_has_pile = False
    for comp, (n_mem, grp) in members.items():
        if comp not in lre or n_mem <= 0:
            continue
        if comp == "deck_slab" and ctx.family == "rcc_slab":
            continue  # the solid slab IS the superstructure: the same template is evaluated twice
        if ctx.family == "box_culvert" and comp != "box_culvert":
            continue  # a monolithic box has no separate abutments, piers, foundations or girders: the box template holds all its steel
        # As on the drawing sheets: the girder's own deck-slab sub-domain (e.g. TB-01 D1/D2) is NOT counted with the
        # girder when a separate deck-slab component is evaluated, so the deck mats are counted exactly once.
        excl = {"deck_slab", "crash_barrier"} if (comp == "rcc_girder" and ctx.family != "rcc_slab" and "deck_slab" in lre) else None
        comp_rows = build_live_bbs_rows_from_eval(
            lre[comp], grp, num_members=n_mem, steel_grade=gr, max_rows=big,
            mark_prefix="D" if comp == "deck_slab" else ("A" if (comp == "abut_foundation" and n_piers > 0) else ""),
            exclude_subdomains=excl,
        )
        if comp == "abut_foundation" or (comp == "foundation" and n_piers == 0):
            live_ab_fnd_has_pile = live_ab_fnd_has_pile or any(("pile" in r.member_location.lower()) or r.shape_code == "SH_77_HELICAL_SPIRAL" for r in comp_rows)
        # Crash barrier is counted once, from the parametric SH08 rows below.
        rows.extend(r for r in comp_rows if not r.bar_mark.upper().startswith("CB") and "crash barrier" not in r.member_location.lower())

    # Parametric-only groups that have no live template equivalent.
    extra_prefixes_03 = ("EB",)
    extra_prefixes_04 = ("PD",)
    extra_prefixes_05 = ("DW", "RW") + (("PL",) if (ctx.abut_found_kind == "pile" and not live_ab_fnd_has_pile) else ())
    if "rcc_girder" not in lre and "deck_slab" not in lre and "box_culvert" not in lre:
        rows.extend(r for r in ctx.bbs_sh03 if not r.bar_mark.upper().startswith("CB"))
    else:
        rows.extend(r for r in ctx.bbs_sh03 if r.bar_mark.upper().startswith(extra_prefixes_03))
    extras: list[BBSRow] = []
    if ctx.family == "box_culvert":
        # Box bridge: only crash barrier / approach slab / drainage rows from SH08 (no bearing pedestals, abutments or piers).
        extras.extend(r for r in ctx.bbs_sh08 if "pedestal" not in r.member_location.lower() and "bearing" not in r.member_location.lower())
    elif n_piers == 0 or not ("pier_cap" in lre or "pier_stem" in lre):
        # 1-span bridges: SH04 holds parametric approach slab / diaphragm rows, not the pier templates.
        extras.extend(ctx.bbs_sh04)
    else:
        extras.extend(r for r in ctx.bbs_sh04 if r.bar_mark.upper().startswith(extra_prefixes_04))
    if ctx.family == "box_culvert":
        pass  # box walls & bottom slab are in the box template; SH05 abutment / raft rows would double count them
    elif not ("abutment" in lre or "foundation" in lre):
        extras.extend(ctx.bbs_sh05)
    else:
        extras.extend(r for r in ctx.bbs_sh05 if r.bar_mark.upper().startswith(extra_prefixes_05))
    if ctx.family != "box_culvert":
        extras.extend(ctx.bbs_sh08)
    seen: set[tuple[str, str]] = set()
    for r in extras:
        key = (r.bar_mark.upper(), "cb" if r.bar_mark.upper().startswith("CB") else r.member_location.strip().lower()[:12])
        if key in seen:
            continue
        seen.add(key)
        rows.append(r)
    return rows


def summarize_context_steel(ctx: UnifiedBridgeGFCContext) -> dict[str, Any]:
    all_rows = complete_bbs_rows(ctx)
    by_dia, tot_kg, tot_mt = summarize_bbs_by_diameter(all_rows)
    _, sh03_kg, sh03_mt = summarize_bbs_by_diameter(ctx.bbs_sh03)
    _, sh04_kg, sh04_mt = summarize_bbs_by_diameter(ctx.bbs_sh04)
    _, sh05_kg, sh05_mt = summarize_bbs_by_diameter(ctx.bbs_sh05)
    _, sh06_kg, sh06_mt = summarize_bbs_by_diameter(ctx.bbs_sh06)
    _, sh07_kg, sh07_mt = summarize_bbs_by_diameter(ctx.bbs_sh07)
    _, sh08_kg, sh08_mt = summarize_bbs_by_diameter(ctx.bbs_sh08)
    _, _, sh11_mt = summarize_bbs_by_diameter(ctx.bbs_sh11)
    _, _, sh12_mt = summarize_bbs_by_diameter(ctx.bbs_sh12)
    _, _, sh13_mt = summarize_bbs_by_diameter(ctx.bbs_sh13)
    grp_kg = {"super": 0.0, "sub": 0.0, "fnd": 0.0, "misc": 0.0}
    for r in all_rows:
        g = str(r.sheet_group or "").upper()
        k = "super" if g in ("SUPERSTRUCTURE", "DECK_SLAB") else ("sub" if g == "SUBSTRUCTURE" else ("fnd" if g == "FOUNDATION" else "misc"))
        grp_kg[k] += float(r.total_wt_kg)
    return {
        "complete_rows": len(all_rows),
        "super_mt": round(grp_kg["super"] / 1000.0, 3),
        "sub_mt": round(grp_kg["sub"] / 1000.0, 3),
        "fnd_mt": round(grp_kg["fnd"] / 1000.0, 3),
        "misc_mt": round(grp_kg["misc"] / 1000.0, 3),
        "by_diameter_kg": by_dia,
        "sh03_mt": sh03_mt,
        "sh04_mt": sh04_mt,
        "sh05_mt": sh05_mt,
        "sh06_mt": sh06_mt,
        "sh07_mt": sh07_mt,
        "sh08_mt": sh08_mt,
        "sh11_mt": sh11_mt,
        "sh12_mt": sh12_mt,
        "sh15_mt": sh13_mt,
        "total_kg": tot_kg,
        "total_mt": tot_mt,
    }


def auto_deoverlap_sheet_texts(sh: FormalCadSheet) -> None:
    """Safety-net pass ensuring zero `TEXT` entities collide with `DIMENSION` texts or other `TEXT` boxes."""
    dim_boxes: list[tuple[float, float, float, float, str]] = []
    for ent in sh.msp:
        if ent.dxftype() in ("DIMENSION", "INSERT"):
            try:
                for ve in ent.virtual_entities():
                    if ve.dxftype() in ("TEXT", "MTEXT"):
                        ve_ext = ez_bbox.extents([ve])
                        if ve_ext.has_data:
                            tv = ve.dxf.text if ve.dxftype() == "TEXT" else ve.text
                            dim_boxes.append((ve_ext.extmin.x, ve_ext.extmin.y, ve_ext.extmax.x, ve_ext.extmax.y, f"[DIM:{tv}]"))
            except Exception:
                pass

    text_ents = [ent for ent in sh.msp if ent.dxftype() == "TEXT"]
    if not text_ents:
        return

    pad = sh.p(0.24)
    placed: list[tuple[float, float, float, float, str]] = list(dim_boxes)
    rebuilt_text_boxes: list[tuple[float, float, float, float, str]] = []

    def _bbox_of_text_ent(tent) -> tuple[float, float, float, float, str]:
        ext = ez_bbox.extents([tent])
        s = str(tent.dxf.text)
        if ext.has_data:
            return (ext.extmin.x, ext.extmin.y, ext.extmax.x, ext.extmax.y, s)
        ins = tent.dxf.insert
        h = float(tent.dxf.height)
        w = len(s) * h * 0.58
        return (ins.x, ins.y, ins.x + w, ins.y + h, s)

    def _collides(box: tuple[float, float, float, float, str]) -> bool:
        ax0, ay0, ax1, ay1, sa = box
        for bx0, by0, bx1, by1, sb in placed:
            if sa == sb:
                continue
            if (ax0 + pad < bx1 - pad and ax1 - pad > bx0 + pad and
                    ay0 + pad < by1 - pad and ay1 - pad > by0 + pad):
                return True
        return False

    y_min_safe = sh.p(8.2)
    y_max_safe = sh.p(288.0)

    for tent in text_ents:
        # Never shift fixed Titleblock / BBS table cell labels unless colliding with a dimension
        lyr = str(tent.dxf.layer)
        b0 = _bbox_of_text_ent(tent)
        if lyr in ("TITLE_TEXT", "BBS_FRAME") and not any(
            (b0[0] + pad < db[2] - pad and b0[2] - pad > db[0] + pad and b0[1] + pad < db[3] - pad and b0[3] - pad > db[1] + pad)
            for db in dim_boxes
        ):
            placed.append(b0)
            rebuilt_text_boxes.append(b0)
            continue

        if _collides(b0):
            # Try clean vertical nudges (+up / -down) keeping inside drawing bounds
            p_align = tent.get_placement()
            orig_align = p_align[0]
            base_pt = p_align[1] if p_align[1] is not None else tent.dxf.insert
            bx_orig, by_orig = float(base_pt[0]), float(base_pt[1])
            step = sh.p(2.1)
            solved_box = b0
            for mult in (1, -1, 2, -2, 3, -3, 4, -4):
                cand_y = by_orig + mult * step
                if cand_y < y_min_safe or cand_y > y_max_safe:
                    continue
                if orig_align == TextEntityAlignment.LEFT:
                    tent.dxf.insert = (bx_orig, cand_y, 0.0)
                else:
                    tent.set_placement((bx_orig, cand_y), align=orig_align)
                cb = _bbox_of_text_ent(tent)
                if not _collides(cb):
                    solved_box = cb
                    break
            b0 = solved_box

        placed.append(b0)
        rebuilt_text_boxes.append(b0)

    sh.text_boxes = rebuilt_text_boxes
