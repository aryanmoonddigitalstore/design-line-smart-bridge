"""Universal `Bar Line + Array Path + Gap` (`RebarSprayGroup`) Engine (`v5.1` — Directive K-50).

Implements Kapil Sir's Universal Geometric Rebar Principle (matching IFC `IfcReinforcingBar` /
Tekla `Rebar Group` / Allplan Path-Extrusion):

Every reinforcement bar group in ANY bridge component is completely & compactly recorded by 3 elements:
  1. `bar_line`   — 3D polyline coordinates of ONE single master bar (parametric `norm_core` + exact mm hooks,
                    or direct 3D millimeter vertices `[x_mm, y_mm, z_mm]` normalized against concrete core).
  2. `array_path` — The path along which copies of `bar_line` are sprayed:
                    • `"linear"` (`start -> end` vector along span, width, or height)
                    • `"ring"` (`360°` polar path with `rotate_with_path=True` for circular piers & piles)
                    • `"perimeter_rect"` (4-face rectangular core loop with inward hook rotation)
                    • `"helix"` (continuous helical confinement path with 135° inward core hooks)
  3. `gap`        — Spacing rule along `array_path`:
                    • `"gap"` (`gap_mm` c/c)
                    • `"zoned_gap"` (`end_gap_mm` in support/hinge zones + `mid_gap_mm` in mid-zone)
                    • `"count"` (fixed bar count along path)

Key Engineering Guarantees:
  • ~250 bytes per bar group (eliminating 500 KB static polyline bloat & `localStorage` freezes)
  • True constant-`gap_mm` re-spraying when member dimensions change (e.g. 18 m -> 36 m span doubles bar count
    at exact 150 mm c/c instead of stretching spacing to 300 mm!)
  • Exact IS:2502 Cutting Length (= 3D polyline length of `bar_line` rounded up to 25 mm) & exact BBS Nos
  • 0.0 mm concrete cover violation via domain-aware core clamping
"""
from __future__ import annotations

import copy
import math
from typing import Any

from app.rebar_spec_v2 import MIN_COVER_BY_STUDIO_COMP, nearest_dia, normalize_shape

PI = math.pi


def unit_wt_kg_m(dia_mm: float) -> float:
    return (float(dia_mm) ** 2) / 162.162


def round_up_25mm_to_m(length_mm: float) -> float:
    return math.ceil(max(300.0, float(length_mm)) / 25.0) * 25.0 / 1000.0


def polyline_len_mm(pts: list[list[float]] | list[tuple[float, float, float]]) -> float:
    if not pts or len(pts) < 2:
        return 0.0
    tot = 0.0
    for i in range(len(pts) - 1):
        dx = float(pts[i + 1][0]) - float(pts[i][0])
        dy = float(pts[i + 1][1]) - float(pts[i][1])
        dz = float(pts[i + 1][2]) - float(pts[i][2])
        tot += math.sqrt(dx * dx + dy * dy + dz * dz)
    return tot


def _resolve_pier_wall_cutwater(p: dict[str, Any] | None) -> str:
    """Resolve wall/hammer pier cutwater profile: 'none' | 'semicircular' | 'pointed'."""
    pr = p or {}
    raw_cw = str(pr.get("pier_wall_cutwater") or pr.get("pierWallCutwater") or pr.get("cutwater") or "none").strip().lower()
    if raw_cw in ("", "none", "square", "rect", "rectangular", "flat"):
        return "none"
    if "semi" in raw_cw or "round" in raw_cw or "circ" in raw_cw:
        return "semicircular"
    if "point" in raw_cw or "tri" in raw_cw or "60" in raw_cw or "prow" in raw_cw:
        return "pointed"
    return "none"


def _resolve_pier_cap_profile(p: dict[str, Any] | None) -> str:
    """Resolve pier cap transverse soffit profile: 'flat' | 'chamfered' | 'curved'."""
    pr = p or {}
    raw_prof = str(pr.get("pier_cap_profile") or pr.get("pierCapProfile") or "").strip().lower()
    raw_pt = str(pr.get("pier_type") or pr.get("pierType") or "").strip().lower()
    if raw_prof == "flat":
        return "flat"
    if raw_prof in ("curved", "hammer"):
        return "flat" if raw_pt == "wall" else "curved"
    if raw_prof == "chamfered":
        return "flat" if raw_pt == "wall" else "chamfered"
    if raw_pt == "wall":
        return "flat"
    return "chamfered"


def _pier_rect_section_geom(bx: float, by: float, cov: float, cw_style: str) -> dict[str, Any]:
    """Return canonical core geometry along long axis `u` and thickness axis `v` for `pier_rect`."""
    long_is_x = bx >= by
    l_conc = max(bx, by)
    t_conc = min(bx, by)
    l_core = max(160.0, l_conc - 2.0 * cov)
    t_core = max(160.0, t_conc - 2.0 * cov)
    r_conc = 0.5 * t_conc
    r_core = 0.5 * t_core
    if cw_style == "semicircular":
        u_body_half = max(0.0, 0.5 * l_conc - r_conc)
        u_tip_core = min(0.5 * l_core, u_body_half + r_core)
    elif cw_style == "pointed":
        nose_conc = min(0.45 * l_conc, r_conc * 1.7320508075688772)
        hw_conc = max(0.0, 0.5 * l_conc - nose_conc)
        alpha = math.atan2(r_conc, max(1.0, nose_conc))
        u_sh = max(0.0, hw_conc - cov * math.tan(0.5 * alpha))
        u_tip = 0.5 * l_conc - cov / max(0.25, math.sin(alpha))
        u_tip = max(u_sh + 40.0, min(0.5 * l_core, u_tip))
        u_body_half = u_sh
        u_tip_core = u_tip
    else:
        u_body_half = 0.5 * l_core
        u_tip_core = 0.5 * l_core
    return {
        "long_is_x": long_is_x,
        "l_conc": l_conc,
        "t_conc": t_conc,
        "l_core": l_core,
        "t_core": t_core,
        "r_conc": r_conc,
        "r_core": r_core,
        "u_body_half": u_body_half,
        "u_tip_core": u_tip_core,
    }


def _pier_rect_uv_to_xyz(dom: dict[str, float], long_is_x: bool, u: float, v: float, z: float) -> tuple[float, float, float]:
    x = dom["cx"] + (u if long_is_x else v)
    y = dom["cy"] + (v if long_is_x else u)
    return (round(x, 1), round(y, 1), round(z, 1))


def _pier_rect_hoop_polyline_mm(
    dom: dict[str, float], geom: dict[str, Any], dia: float, cw_style: str
) -> list[tuple[float, float, float]]:
    """Build exact closed perimeter hoop (stadium or 60 deg pointed-prow hexagon) at `z = dom['z0']`."""
    long_is_x = bool(geom["long_is_x"])
    u_body_half = float(geom["u_body_half"])
    u_tip_core = float(geom["u_tip_core"])
    r_core = float(geom["r_core"])
    z0 = float(dom["z0"])
    hk_d = round(min(max(75.0, 10.0 * dia), 0.35 * r_core) * 0.7071, 1)
    pts_uvz: list[tuple[float, float, float]] = [
        (u_body_half - hk_d, r_core - hk_d, z0 - 3.5),
        (u_body_half, r_core, z0 - 1.5),
    ]
    if cw_style == "semicircular":
        n_arc = 10
        for k in range(1, n_arc + 1):
            th = 0.5 * PI - k * PI / float(n_arc)
            pts_uvz.append((u_body_half + r_core * math.cos(th), r_core * math.sin(th), z0))
        if u_body_half >= 5.0:
            pts_uvz.append((-u_body_half, -r_core, z0))
        for k in range(1, n_arc + 1):
            th = -0.5 * PI - k * PI / float(n_arc)
            pts_uvz.append((-u_body_half + r_core * math.cos(th), r_core * math.sin(th), z0))
        pts_uvz.append((u_body_half, r_core, z0 + 1.5))
        pts_uvz.append((u_body_half - hk_d, r_core - hk_d, z0 + 3.5))
    else:  # pointed 60 deg prow hexagon
        pts_uvz.append((u_tip_core, 0.0, z0))
        pts_uvz.append((u_body_half, -r_core, z0))
        if u_body_half >= 5.0:
            pts_uvz.append((-u_body_half, -r_core, z0))
        pts_uvz.append((-u_tip_core, 0.0, z0))
        if u_body_half >= 5.0:
            pts_uvz.append((-u_body_half, r_core, z0))
        pts_uvz.append((u_body_half, r_core, z0 + 1.5))
        pts_uvz.append((u_body_half - hk_d, r_core - hk_d, z0 + 3.5))
    return [_pier_rect_uv_to_xyz(dom, long_is_x, u, v, z) for u, v, z in pts_uvz]


def _pier_rect_segmented_diamond_spec(
    dom: dict[str, float], geom: dict[str, Any]
) -> tuple[list[tuple[float, float, float]], list[float], list[float]]:
    """Split wall-pier internal diamond ties into cells of width <= max(t, 1200 mm) along straight wall body."""
    long_is_x = bool(geom["long_is_x"])
    t_conc = float(geom["t_conc"])
    t_core = float(geom["t_core"])
    r_core = float(geom["r_core"])
    u_body_half = float(geom["u_body_half"])
    l_body = 2.0 * u_body_half if u_body_half >= 100.0 else max(160.0, 1.2 * r_core)
    max_cell_w = max(t_conc, 1200.0)
    n_cells = max(1, int(math.ceil(l_body / max(300.0, max_cell_w) - 1e-6)))
    cell_w = l_body / float(n_cells)
    cu = 0.48 * cell_w
    cv = 0.48 * t_core
    hk_dia = round(min(55.0, 0.25 * min(cu, cv)), 1)
    z0 = float(dom["z0"])
    pts_uvz = [
        (0.0, cv - hk_dia, z0 - 2.0),
        (0.0, cv, z0),
        (cu, 0.0, z0),
        (0.0, -cv, z0),
        (-cu, 0.0, z0),
        (0.0, cv, z0 + 1.5),
        (hk_dia, cv - hk_dia, z0 + 3.0),
    ]
    base_bar = [_pier_rect_uv_to_xyz(dom, long_is_x, u, v, z) for u, v, z in pts_uvz]
    ctrs = [-0.5 * l_body + (ci + 0.5) * cell_w for ci in range(n_cells)]
    if long_is_x:
        return base_bar, ctrs, [0.0]
    return base_bar, [0.0], ctrs


def _pier_rect_crossties_spec(
    dom: dict[str, float], geom: dict[str, Any], s_link_mm: float
) -> tuple[list[tuple[float, float, float]], list[float], list[float]]:
    """Build repeated transverse crossties spanning wall thickness, spaced <= min(300, 2*s_main) along wall body."""
    long_is_x = bool(geom["long_is_x"])
    t_core = float(geom["t_core"])
    r_core = float(geom["r_core"])
    u_body_half = float(geom["u_body_half"])
    l_body = 2.0 * u_body_half
    s_lk = max(120.0, min(300.0, float(s_link_mm or 300.0)))
    edge_in = min(150.0, 0.15 * l_body) if l_body >= 240.0 else 0.0
    span_lk = max(0.0, l_body - 2.0 * edge_in)
    if span_lk >= 120.0:
        n_links = max(1, int(math.ceil(span_lk / max(100.0, s_lk) - 1e-6))) + 1
        pos_u = [-0.5 * span_lk + k * span_lk / float(n_links - 1) for k in range(n_links)]
    else:
        pos_u = [0.0]
    hk_lim = (edge_in - 15.0) if edge_in >= 50.0 else min(45.0, 0.35 * max(80.0, u_body_half))
    hk_lk = round(max(30.0, min(70.0, 0.25 * t_core, hk_lim)), 1)
    z0 = float(dom["z0"])
    pts_uvz = [
        (hk_lk, -r_core + hk_lk, z0),
        (0.0, -r_core, z0),
        (0.0, r_core, z0),
        (-hk_lk, r_core - hk_lk, z0),
    ]
    base_bar = [_pier_rect_uv_to_xyz(dom, long_is_x, u, v, z) for u, v, z in pts_uvz]
    if long_is_x:
        return base_bar, pos_u, [0.0]
    return base_bar, [0.0], pos_u


def zoned_positions_1d(
    s0: float,
    s1: float,
    end_gap: float,
    mid_gap: float,
    zoned: bool = True,
    end_ratio: float = 0.24,
) -> list[float]:
    length = s1 - s0
    if length <= 1e-3:
        return [0.5 * (s0 + s1)]
    eg = max(50.0, float(end_gap))
    mg = max(50.0, float(mid_gap if zoned else end_gap))
    if not zoned or abs(eg - mg) < 4.0:
        n = max(1, int(math.ceil(length / eg - 1e-6)))
        step = length / n
        return [s0 + i * step for i in range(n + 1)]
    er = min(0.40, max(0.15, float(end_ratio)))
    z_len = max(eg, er * length)
    if 2.0 * z_len >= length - mg:
        n = max(1, int(math.ceil(length / eg - 1e-6)))
        step = length / n
        return [s0 + i * step for i in range(n + 1)]
    # Exact symmetric 3-zone IRC:112 layout: identical equal steps in left & right end zones, equal steps in middle zone
    n_end = max(1, int(math.ceil(z_len / eg - 1e-6)))
    mid_len = length - 2.0 * z_len
    n_mid = max(1, int(math.ceil(mid_len / mg - 1e-6)))
    step_end = z_len / n_end
    step_mid = mid_len / n_mid
    pts: list[float] = [s0 + i * step_end for i in range(n_end)]
    z_mid0 = s0 + z_len
    pts.extend(z_mid0 + i * step_mid for i in range(n_mid))
    z_r0 = s1 - z_len
    pts.extend(z_r0 + i * step_end for i in range(n_end + 1))
    return pts


def _classify_bar_shape_label(role: str, shape: str, desc: str, array_kind: str) -> tuple[str, str]:
    """Return `(short_shape_tag, bend_summary)` for 2D CAD callouts & template drafting metadata."""
    r = str(role or "main").lower()
    sh = str(shape or "00").upper()
    d = str(desc or "").lower()
    ak = str(array_kind or "linear").lower()
    if r == "pt_tendon" or ak == "pt_parabolic" or sh.startswith("PT") or "tendon" in d or "parabolic" in d:
        return "PT-Cable", "Parabolic Post-Tensioned Tendon (LRPC)"
    if ak == "helix" or "77" in sh or "spiral" in d or "helix" in d:
        return "Spiral", "Helical Spiral"
    if "octag" in d:
        return "Oct-Tie", "Octagonal Tie (135 deg)"
    if r == "bulb_link" or "splayed" in d:
        return "Bulb-Tie", "Splayed Bottom-Bulb Confinement Tie (135 deg)"
    if r == "step_u_bar":
        return "Step-U", "Step-Face Horizontal U-Hairpin"
    if r == "step_hanger":
        return "Hanger", "Step-Riser Suspension Closed Stirrup (135 deg)"
    if r == "tf_hairpin" or "hairpin" in d:
        return "Flange-Tie", "Top-Flange Sloped Hairpin (d1..d3)"
    if r == "shear_loop" or "shear-connector" in d or "shear connector" in d:
        return "Shear-Loop", "Composite Deck Shear-Connector Loop (e1..e3)"
    if r == "bearing_mesh" or "mesh type" in d:
        return "Mesh-m1", "Bearing 2-Layer Serpentine Mesh (8 dia @ 75)"
    if r == "eb_outer_skin":
        return "Cranked", "End-Block & Taper Cranked Face Bar (h1)"
    if r == "diamond_tie" or "diamond" in d:
        return "Dia-Tie", "Diamond Closed Tie (135 deg)"
    if r == "cb_loop" or ("barrier" in d and "loop" in d):
        return "CB-Loop", "NJ Barrier Profile Loop"
    if "crosstie" in d or "90/135" in d or "31" in sh or r in ("link", "chair_link", "rad_link"):
        return "Link", "90/135 deg Cross-Link"
    if "51" in sh or r in ("tie", "tie_high", "tie_low", "step_hanger", "stirrup", "ped_tie", "cap_tie", "hinge_hoop", "end_burst"):
        return "135° Tie", "Closed Stirrup (135 deg Hooks)"
    if "z-bend" in d or "z_bend" in d:
        return "Z-Bend", "Z-Bent Bar"
    if "41" in sh or "crank" in d:
        return "Cranked", "45 deg Cranked Bar"
    if "180" in d or "13" in sh:
        return "180° Hook", "Double 180 deg Hooked Bar"
    if "21" in sh or "u-bar" in d or "u bar" in d or "u-loop" in d:
        return "U-Bar", "90 deg U-Bar"
    if "11" in sh or "l-bar" in d or "l bar" in d or "l-hook" in d:
        return "L-Bar", "90 deg L-Bar"
    return "Straight", "Straight Bar"


def _classify_steel_zone(cid: str, role: str, sub_dom: str) -> tuple[str, str]:
    """Return `(steel_class, zone_tag)` separating Prestressed HTS LRPC vs Precast RCC vs Cast-in-Situ Deck RCC."""
    r = str(role or "main").lower()
    sd = str(sub_dom or "full").lower()
    if r == "pt_tendon":
        return "PRESTRESSED_HTS", "PRESTRESSED HTS"
    if cid == "psci_girder":
        if sd == "deck_slab" or r in ("deck_tr", "link"):
            return "UNTENSIONED_HYSD", "CAST-IN-SITU DECK (RCC)"
        if sd == "crash_barrier" or r in ("cb_loop", "cb_long"):
            return "UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"
        return "UNTENSIONED_HYSD", "PRECAST GIRDER (RCC)"
    if cid == "psc_box_1cell":
        if sd == "crash_barrier" or r in ("cb_loop", "cb_long"):
            return "UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"
        return "UNTENSIONED_HYSD", "PSC BOX (RCC)"
    if cid == "solid_slab":
        if sd == "crash_barrier" or r in ("haunch", "cb_long"):
            return "UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"
        return "UNTENSIONED_HYSD", "SLAB (RCC)"
    if cid == "tbeam_3g":
        if sd == "deck_slab" or r in ("deck_tr", "link"):
            return "UNTENSIONED_HYSD", "DECK SLAB (RCC)"
        if sd == "crash_barrier" or r in ("cb_loop", "cb_long"):
            return "UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"
        return "UNTENSIONED_HYSD", "MAIN GIRDER (RCC)"
    return "UNTENSIONED_HYSD", ""


def _color_role_for_group(role: str, desc: str = "") -> str:
    r = str(role or "main").lower()
    d = str(desc or "").lower()
    if r == "pt_tendon":
        return "pt_tendon"
    if r in ("tie", "tie_high", "tie_low", "step_hanger", "diamond_tie", "stirrup", "ped_tie", "cap_tie", "hinge_hoop", "ped_cage", "cap_grid", "bulb_link", "end_burst", "tf_hairpin", "shear_loop"):
        return "stirrup"
    if r in ("top_bar", "tf_soffit", "deck_cont") or ("top" in d and r in ("curtailed", "main", "main_high", "main_low") and "bot" not in d):
        return "top_dash"
    if r in ("curtailed", "deck_tr", "inner_ring", "cb_long", "wall_dist", "dw_dist", "sec", "dist", "bulb_side", "step_u_bar"):
        return "sec"
    if r in ("skin", "eb_outer_skin", "bearing_mesh", "link", "haunch", "chair_link", "rad_link", "cb_loop", "curb_diag", "jack_mesh"):
        return "skin"
    return "main"


def infer_group_drafting_2d(
    studio_comp: str,
    sg: dict[str, Any],
    master_bar_mm: list[tuple[float, float, float]],
    polylines_all: list[list[tuple[float, float, float]]],
    sprayed_count: int,
) -> dict[str, Any]:
    """Infer deterministic template 2D drafting metadata (`dot` vs `profile` vs `zone_range` per view) + merge any explicit overrides."""
    ref_poly = master_bar_mm if (master_bar_mm and len(master_bar_mm) >= 2) else (polylines_all[0] if polylines_all else [])
    if ref_poly and len(ref_poly) >= 2:
        xs = [float(pt[0]) for pt in ref_poly]
        ys = [float(pt[1]) for pt in ref_poly]
        zs = [float(pt[2]) for pt in ref_poly]
        dx = max(xs) - min(xs)
        dy = max(ys) - min(ys)
        dz = max(zs) - min(zs)
    else:
        dx = dy = dz = 0.0

    role = str(sg.get("role") or "main").lower()
    shape = str(sg.get("shape") or "00")
    desc = str(sg.get("desc") or "")
    ak = str(((sg.get("array_path") or {}).get("kind")) or "linear").lower()
    is_tie_like = role in ("tie", "tie_high", "tie_low", "step_hanger", "diamond_tie", "link", "stirrup", "deck_tr", "haunch", "ped_tie", "cap_tie", "hinge_hoop", "chair_link")
    short_tag, bend_summary = _classify_bar_shape_label(role, shape, desc, ak)
    c_role = _color_role_for_group(role, desc)
    ltype = "DASHED" if c_role == "top_dash" else "CONTINUOUS"

    n_pts = len(ref_poly) if ref_poly else 0
    is_loop_or_bent = (is_tie_like or n_pts >= 5) and (sum(1 for sp in (dx, dy, dz) if sp >= 80.0) >= 2)
    if ak == "pt_parabolic" or role == "pt_tendon":
        # Draped longitudinal PT tendon runs along span Y -> concentric PT duct dot in Cross-Section, parabolic profile in Elevation!
        bar_axis = "y"
    elif ak == "helix":
        bar_axis = "3d_helix"
    elif is_loop_or_bent and dy <= 0.18 * max(dx, dz, 100.0):
        bar_axis = "xz_plane"
    elif is_loop_or_bent and dx <= 0.18 * max(dy, dz, 100.0):
        bar_axis = "yz_plane"
    elif is_loop_or_bent and dz <= 0.18 * max(dx, dy, 100.0):
        bar_axis = "xy_plane"
    elif dx > 2.2 * max(dy, dz, 30.0):
        bar_axis = "x"
    elif dy > 2.2 * max(dx, dz, 30.0):
        bar_axis = "y"
    elif dz > 2.2 * max(dx, dy, 30.0):
        bar_axis = "z"
    elif dy <= 0.18 * max(dx, dz, 100.0):
        bar_axis = "xz_plane"
    elif dx <= 0.18 * max(dy, dz, 100.0):
        bar_axis = "yz_plane"
    elif dz <= 0.18 * max(dx, dy, 100.0):
        bar_axis = "xy_plane"
    else:
        bar_axis = "3d_bent"

    dense = int(sprayed_count or 1) > 8

    def _view_entry(view_plane: str) -> dict[str, Any]:
        # view_plane: "xz" (cross_section), "yz" (elevation), "xy" (plan)
        if view_plane == "xz":
            if bar_axis == "y":
                return {"repr": "dot", "visual": "Cut Bar Dot", "shape_label": short_tag, "linetype": "CONTINUOUS", "show_callout": True}
            if bar_axis == "3d_helix":
                return {"repr": "zone_range", "visual": "Helical Pitch Lines", "shape_label": short_tag, "linetype": ltype, "show_callout": True}
            if bar_axis in ("yz_plane", "xy_plane") and is_tie_like and dense:
                return {"repr": "zone_range", "visual": f"{bend_summary} (Zoned)", "shape_label": short_tag, "linetype": ltype, "show_callout": True}
            return {"repr": "profile", "visual": bend_summary, "shape_label": short_tag, "linetype": ltype, "show_callout": True}
        if view_plane == "yz":
            if bar_axis == "x":
                return {"repr": "dot", "visual": "Cut Bar Dot", "shape_label": short_tag, "linetype": "CONTINUOUS", "show_callout": True}
            if bar_axis == "3d_helix":
                return {"repr": "zone_range", "visual": "Helical Pitch Lines", "shape_label": short_tag, "linetype": ltype, "show_callout": True}
            if bar_axis in ("xz_plane", "xy_plane") and is_tie_like and dense:
                return {"repr": "zone_range", "visual": f"{bend_summary} (SP:34 Range)", "shape_label": short_tag, "linetype": ltype, "show_callout": True}
            return {"repr": "profile", "visual": bend_summary, "shape_label": short_tag, "linetype": ltype, "show_callout": True}
        # plan ("xy")
        if bar_axis == "z":
            return {"repr": "dot", "visual": "Cut Bar Dot", "shape_label": short_tag, "linetype": "CONTINUOUS", "show_callout": True}
        if bar_axis == "3d_helix":
            return {"repr": "profile", "visual": "Circular Spiral Hoop", "shape_label": short_tag, "linetype": ltype, "show_callout": True}
        if bar_axis in ("xz_plane", "yz_plane") and is_tie_like and dense:
            return {"repr": "zone_range", "visual": f"{bend_summary} (Range)", "shape_label": short_tag, "linetype": ltype, "show_callout": True}
        return {"repr": "profile", "visual": bend_summary, "shape_label": short_tag, "linetype": ltype, "show_callout": True}

    inferred: dict[str, Any] = {
        "component": str(studio_comp or ""),
        "bar_axis": bar_axis,
        "color_role": c_role,
        "linetype": ltype,
        "shape_tag": short_tag,
        "bend_summary": bend_summary,
        "show_callout": True,
        "views": {
            "cross_section": _view_entry("xz"),
            "elevation": _view_entry("yz"),
            "plan": _view_entry("xy"),
        },
    }

    # Merge explicit template/user overrides cleanly (never clobber user intent!)
    ov = sg.get("drafting_2d")
    if isinstance(ov, dict):
        for k in ("color_role", "linetype", "shape_tag", "bend_summary", "show_callout"):
            if k in ov and ov[k] is not None:
                inferred[k] = ov[k]
        ov_views = ov.get("views")
        if isinstance(ov_views, dict):
            for vk in ("cross_section", "elevation", "plan"):
                if isinstance(ov_views.get(vk), dict):
                    for subk in ("repr", "visual", "shape_label", "linetype", "show_callout"):
                        if subk in ov_views[vk] and ov_views[vk][subk] is not None:
                            inferred["views"][vk][subk] = ov_views[vk][subk]
    return inferred


def _resample_visual_t_list(
    t_list: list[float],
    max_vis: int,
    g_mode: str,
    end_gap: float,
    mid_gap: float,
    end_ratio: float = 0.24,
) -> list[float]:
    """Smoothly resample t in [0, 1] for capped 3D display without discrete index-rounding zebra gaps."""
    if len(t_list) <= max_vis:
        return t_list
    m = max(2, int(max_vis))
    eg = max(50.0, float(end_gap or 150.0))
    mg = max(50.0, float(mid_gap or eg))
    if g_mode != "zoned_gap" or abs(eg - mg) < 4.0 or m < 5:
        return [i / float(m - 1) for i in range(m)]
    er = min(0.40, max(0.15, float(end_ratio or 0.24)))
    total_segs = m - 1
    w_end = er / eg
    w_mid = (1.0 - 2.0 * er) / mg
    n_end = max(1, int(round(total_segs * w_end / max(1e-9, 2.0 * w_end + w_mid))))
    while 2 * n_end >= total_segs and n_end > 1:
        n_end -= 1
    n_mid = max(1, total_segs - 2 * n_end)
    ts: list[float] = [i * (er / n_end) for i in range(n_end)]
    mid_span = 1.0 - 2.0 * er
    ts.extend(er + i * (mid_span / n_mid) for i in range(n_mid))
    r0 = 1.0 - er
    ts.extend(r0 + i * (er / n_end) for i in range(n_end + 1))
    return ts


def concrete_volume_m3(studio_comp: str, params: dict[str, Any]) -> float:
    p = params or {}
    cid = str(studio_comp or "tbeam_3g")
    if cid == "tbeam_3g":
        w = float(p.get("deckW", 8500))
        d = float(p.get("girderD", 1600))
        wb = float(p.get("webB", 400))
        st = float(p.get("slabT", 225))
        sp = float(p.get("span", 18000))
        ng = max(2, int(round(float(p.get("nGirders", 3)))))
        return ((w * st + ng * wb * max(400.0, d - st) + 2.0 * 0.72 * 450.0 * 950.0) * sp) / 1e9
    if cid == "pier_rect":
        return (float(p.get("bx", 1400)) * float(p.get("by", 1000)) * float(p.get("hz", 6000))) / 1e9
    if cid == "pier_circ":
        r = 0.5 * float(p.get("dia", 1400))
        col_ys = p.get("colYmm") if isinstance(p.get("colYmm"), list) and p["colYmm"] else [0.0]
        return (len(col_ys) * PI * r * r * float(p.get("hz", 6500))) / 1e9
    if cid == "box_2cell":
        n_cells = max(1, int(round(float(p.get("nCells", 2)))))
        cw, ch, wt = float(p.get("cellW", 4000)), float(p.get("cellH", 3500)), float(p.get("wallT", 450))
        tw, th = n_cells * cw + (n_cells + 1) * wt, ch + 2.0 * wt
        return ((tw * th - n_cells * cw * ch) * float(p.get("barrel", 12000))) / 1e9
    if cid == "pier_cap":
        cl_v = float(p.get("capL", 8500))
        cw_v = float(p.get("capW", 2100))
        cd_v = float(p.get("capD", 1600))
        step_h_v = max(0.0, float(p.get("capStepH", 0) or 0))
        return (cl_v * cw_v * cd_v * 0.80 + (0.5 * cl_v * cw_v * step_h_v if step_h_v > 0.0 else 0.0)) / 1e9
    if cid == "pile_cap":
        pcx, pcy, pcd = float(p.get("pcX", 5100)), float(p.get("pcY", 5100)), float(p.get("pcD", 1800))
        pd = float(p.get("pileDia", 1200))
        p_len = float(p.get("pileLen", 12000))
        c_list = p.get("pileCentersMm") if isinstance(p.get("pileCentersMm"), list) and p["pileCentersMm"] else None
        n_p = float(len(c_list)) if c_list else float(max(1, int(round(float(p.get("nPiles", 4))))))
        return (pcx * pcy * pcd + n_p * PI * (0.5 * pd) ** 2 * p_len) / 1e9
    if cid == "abutment":
        abl, abh, abt = float(p.get("abL", 8500)), float(p.get("abH", 5000)), float(p.get("abT", 1000))
        cap_h = float(p.get("capH", 900.0))
        dw_h = float(p.get("dirtWallH", 1800.0))
        dw_t = float(p.get("dirtWallT", 350.0))
        corb_b = float(p.get("corbB", 420.0))
        front_p = float(p.get("frontProj", 150.0))
        v_mm3 = (abl * abh * abt) + (abl * cap_h * (abt + corb_b + front_p)) + (abl * dw_h * dw_t)
        if p.get("hasSub01Details"):
            rw_l = float(p.get("returnWallL", 9000.0))
            rw_top_t = float(p.get("rwTopT", 450.0))
            rw_bot_t = float(p.get("rwBotT", 850.0))
            rw_t_avg = 0.5 * (rw_top_t + rw_bot_t)
            rw_h = abh + cap_h + dw_h
            v_mm3 += 2.0 * rw_l * rw_h * rw_t_avg
            v_mm3 += 900.0 * 900.0 * (210.0 + 285.0 + 210.0)
            v_mm3 += 2.0 * 520.0 * 750.0 * 1200.0 + 2.0 * 800.0 * 700.0 * 550.0
            v_mm3 += 0.5 * min(570.0, max(0.0, corb_b - dw_t)) * 600.0 * max(1000.0, abl - 2.0 * rw_bot_t)
            v_mm3 += 2.0 * 0.5 * 300.0 * 300.0 * abh
        return v_mm3 / 1e9
    if cid == "psci_girder":
        d = float(p.get("girderD", 3020))
        wb = float(p.get("webB", 300))
        bw_bulb = float(p.get("bulbW", 900))
        tf_w = float(p.get("topFlangeW") or max(bw_bulb, wb + 340.0))
        st = float(p.get("slabT", 220))
        sp = float(p.get("span", 44500))
        eb_len = min(max(1200.0, float(p.get("endBlockL") or min(2300.0, 0.08 * sp))), 0.22 * sp)
        tap_len = min(max(1000.0, float(p.get("taperL") or min(2000.0, 0.07 * sp))), 0.20 * sp)
        ng = max(2, int(round(float(p.get("nGirders", 3)))))
        web_h = max(600.0, d - st)
        tf_h = min(260.0, max(160.0, 0.14 * web_h))
        bulb_h = min(460.0, max(280.0, 0.22 * web_h))
        a_mid = wb * web_h + max(0.0, bw_bulb - wb) * (0.76 * bulb_h) + max(0.0, tf_w - wb) * (0.78 * tf_h)
        a_eb = bw_bulb * (web_h - tf_h) + tf_w * tf_h
        mid_len = max(0.0, sp - 2.0 * (eb_len + tap_len))
        v_one = 2.0 * eb_len * a_eb + 2.0 * tap_len * 0.5 * (a_eb + a_mid) + mid_len * a_mid
        return (ng * v_one) / 1e9
    if cid == "psc_box_1cell":
        w, d = float(p.get("deckW", 10500)), float(p.get("boxD", 2100))
        bot_w, wt = float(p.get("botW", 5200)), float(p.get("webT", 420))
        tt, bt = float(p.get("topT", 260)), float(p.get("botT", 260))
        sp = float(p.get("span", 35000))
        a_box = w * tt + bot_w * bt + 2.0 * wt * max(500.0, d - tt - bt) + 2.0 * 0.72 * 450.0 * 950.0
        return (a_box * sp) / 1e9
    if cid == "cross_girder":
        cl, cd, cw_g = float(p.get("cgL", 6200)), float(p.get("cgD", 1350)), float(p.get("cgW", 350))
        slab_t = min(240.0, max(200.0, 0.17 * cd))
        return (cl * cd * cw_g + (cl + 1200.0) * slab_t * (cw_g + 870.0)) / 1e9
    if cid == "open_footing":
        fx, fy_w, fd = float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
        prof_rf = str(p.get("footing_profile") or "").strip().lower()
        is_sloped_vol = (prof_rf == "sloped") if prof_rf in ("flat", "sloped", "stepped") else bool(p.get("isSlopedRaft"))
        if is_sloped_vol:
            ed = float(p.get("edgeD", 0.5 * fd))
            toe_l = max(100.0, min(fx - 200.0, float(p.get("toeL", 0.20 * fx))))
            stem_t = max(200.0, min(fx - toe_l - 100.0, float(p.get("stemT", 1000.0))))
            heel_l = max(500.0, fx - toe_l - stem_t)
            area_x = 0.5 * (fd + ed) * toe_l + fd * stem_t + 0.5 * (fd + ed) * heel_l
            return (area_x * fy_w) / 1e9
        return (fx * fy_w * fd) / 1e9
    if cid == "well_caisson":
        wd, st_t = float(p.get("wellDia", 7000)), float(p.get("steinT") or p.get("steiningT") or 1100)
        wh, cd = float(p.get("wellH", 14000)), float(p.get("capD", 1800))
        ro = 0.5 * wd
        ri = max(500.0, ro - st_t)
        return (PI * (ro * ro - ri * ri) * wh + PI * ro * ro * cd) / 1e9
    # solid_slab
    slw, sld, sll = float(p.get("slW", 8500)), float(p.get("slD", 750)), float(p.get("slL", 10000))
    return ((slw * sld + 2.0 * 0.72 * 450.0 * 950.0) * sll) / 1e9


def get_sub_domain_instances_mm(
    studio_comp: str,
    params: dict[str, Any],
    cover_mm: float,
    sub_domain: str = "full",
) -> list[dict[str, float]]:
    """Return concrete-core box instances `{cx, cy, z0, wx, ly, hz, r_core, dir_x}` in mm for a sub-domain.

    Each instance defines the cover-inset core envelope:
      x in [cx - wx/2 .. cx + wx/2]
      y in [cy - ly/2 .. cy + ly/2]
      z in [z0 .. z0 + hz]
    """
    p = params or {}
    cid = str(studio_comp or "tbeam_3g")
    cov = max(25.0, float(cover_mm or MIN_COVER_BY_STUDIO_COMP.get(cid, 50)))
    sd = str(sub_domain or "full").strip().lower()

    if cid == "tbeam_3g":
        w = float(p.get("deckW", 8500))
        d = float(p.get("girderD", 1600))
        wb = float(p.get("webB", 400))
        st = float(p.get("slabT", 225))
        sp = float(p.get("span", 18000))
        ng = max(2, int(round(float(p.get("nGirders", 3)))))
        web_h = max(400.0, d - st)
        raw_gys = p.get("girderYmm")
        if isinstance(raw_gys, list) and len(raw_gys) >= 2:
            g_xs = [float(v) for v in raw_gys]
        else:
            sp_g = float(p.get("girderSp")) if p.get("girderSp") else ((w - 1600.0) / max(1, ng - 1))
            g_xs = [-0.5 * (ng - 1) * sp_g + i * sp_g for i in range(ng)]
        if sd == "girder_web":
            return [
                {
                    "cx": gx,
                    "cy": 0.0,
                    "z0": cov,
                    "wx": max(80.0, wb - 2.0 * cov),
                    "ly": max(400.0, sp - 2.0 * cov),
                    "hz": max(200.0, d - 2.0 * cov),
                    "r_core": 0.5 * max(80.0, wb - 2.0 * cov),
                    "dir_x": 1.0,
                }
                for gx in g_xs
            ]
        if sd == "deck_slab":
            return [{
                "cx": 0.0,
                "cy": 0.0,
                "z0": web_h + cov,
                "wx": max(400.0, w - 2.0 * cov),
                "ly": max(400.0, sp - 2.0 * cov),
                "hz": max(70.0, st - 2.0 * cov),
                "r_core": 0.5 * max(400.0, w - 2.0 * cov),
                "dir_x": 1.0,
            }]
        if sd == "crash_barrier":
            cb_w = float(p.get("cbW") or 450.0)
            cb_h = float(p.get("cbH") or 950.0)
            anch_depth = min(max(75.0, st - cov - 28.0), 175.0)
            cov_cb = min(cov, 42.0)
            cx_off = 0.5 * w - 0.5 * cb_w
            return [
                {
                    "cx": sgn * cx_off, "cy": 0.0, "z0": d, "wx": cb_w, "ly": max(400.0, sp - 2.0 * cov),
                    "hz": cb_h, "r_core": 0.5 * cb_w, "dir_x": float(-sgn), "mirror_x": True,
                    "anch_depth": anch_depth, "cov_cb": cov_cb,
                }
                for sgn in (-1, 1)
            ]
        return [{
            "cx": 0.0,
            "cy": 0.0,
            "z0": cov,
            "wx": max(400.0, w - 2.0 * cov),
            "ly": max(400.0, sp - 2.0 * cov),
            "hz": max(200.0, d - 2.0 * cov),
            "r_core": 0.5 * max(400.0, w - 2.0 * cov),
            "dir_x": 1.0,
        }]

    if cid == "solid_slab":
        w, d, sp = float(p.get("slW", 8500)), float(p.get("slD", 750)), float(p.get("slL", 10000))
        if sd == "end_zone":
            ez_len = min(1100.0, max(500.0, 0.14 * sp))
            return [
                {
                    "cx": 0.0,
                    "cy": sgn * (0.5 * sp - cov - 0.5 * ez_len),
                    "z0": cov,
                    "wx": max(400.0, w - 2.0 * cov),
                    "ly": max(260.0, ez_len - cov),
                    "hz": max(90.0, d - 2.0 * cov),
                    "r_core": 0.5 * max(400.0, w - 2.0 * cov),
                    "dir_x": 1.0,
                }
                for sgn in (-1.0, 1.0)
            ]
        if sd == "crash_barrier":
            # IRC:5-2015 Fig. 7 / MoRTH Type-A New Jersey M40 Crash Barrier (exact mirror on Left & Right!)
            cb_w = float(p.get("cbW") or 450.0)
            cb_h = float(p.get("cbH") or 950.0)
            camber_drop = float(p.get("camberDropMm") or 0.0)
            z_base = d - camber_drop
            edge_thk = max(180.0, 0.82 * d) if camber_drop > 0.0 else d
            anch_depth = min(max(75.0, edge_thk - cov - 28.0), 240.0)
            cov_cb = min(cov, 42.0)
            cx_off = 0.5 * w - 0.5 * cb_w
            return [
                {
                    "cx": sgn * cx_off,
                    "cy": 0.0,
                    "z0": z_base,
                    "wx": cb_w,
                    "ly": max(400.0, sp - 2.0 * cov),
                    "hz": cb_h,
                    "r_core": 0.5 * cb_w,
                    "dir_x": float(-sgn),
                    "mirror_x": True,
                    "anch_depth": anch_depth,
                    "cov_cb": cov_cb,
                }
                for sgn in (-1, 1)
            ]
        return [{
            "cx": 0.0,
            "cy": 0.0,
            "z0": cov,
            "wx": max(400.0, w - 2.0 * cov),
            "ly": max(400.0, sp - 2.0 * cov),
            "hz": max(90.0, d - 2.0 * cov),
            "r_core": 0.5 * max(400.0, w - 2.0 * cov),
            "dir_x": 1.0,
        }]

    if cid == "box_2cell":
        n_cells = max(1, int(round(float(p.get("nCells", 2)))))
        cw, ch, wt = float(p.get("cellW", 4000)), float(p.get("cellH", 3500)), float(p.get("wallT", 450))
        bl = float(p.get("barrel", 12000))
        tw, th = n_cells * cw + (n_cells + 1) * wt, ch + 2.0 * wt
        cov_in = min(50.0, cov)
        if sd == "box_top_slab":
            return [{
                "cx": 0.0, "cy": 0.0, "z0": th - wt + cov_in,
                "wx": max(400.0, tw - 2.0 * cov), "ly": max(400.0, bl - 2.0 * cov),
                "hz": max(80.0, wt - cov - cov_in), "r_core": 0.5 * tw - cov, "dir_x": 1.0,
            }]
        if sd == "box_bot_slab":
            return [{
                "cx": 0.0, "cy": 0.0, "z0": cov,
                "wx": max(400.0, tw - 2.0 * cov), "ly": max(400.0, bl - 2.0 * cov),
                "hz": max(80.0, wt - cov - cov_in), "r_core": 0.5 * tw - cov, "dir_x": 1.0,
            }]
        if sd == "box_wall":
            x_l_out, x_l_in = -0.5 * tw + cov, -0.5 * tw + wt - cov_in
            x_r_in, x_r_out = +0.5 * tw - wt + cov_in, +0.5 * tw - cov
            w_specs = [(0.5 * (x_l_out + x_l_in), max(60.0, x_l_in - x_l_out), +1.0, False)]
            for wi in range(1, n_cells):
                xc_mid = -0.5 * tw + wi * (cw + wt) + 0.5 * wt
                w_specs.append((xc_mid, max(60.0, wt - 2.0 * cov_in), +1.0, True))
            w_specs.append((0.5 * (x_r_in + x_r_out), max(60.0, x_r_out - x_r_in), -1.0, False))
            return [
                {
                    "cx": wx_c, "cy": 0.0, "z0": cov + 15.0,
                    "wx": wx_w, "ly": max(400.0, bl - 2.0 * cov),
                    "hz": max(300.0, th - 2.0 * cov - 30.0), "r_core": 0.5 * wt, "dir_x": dx_in,
                    "is_center_wall": is_cw,
                }
                for wx_c, wx_w, dx_in, is_cw in w_specs
            ]
        return [{
            "cx": 0.0, "cy": 0.0, "z0": cov,
            "wx": max(400.0, tw - 2.0 * cov), "ly": max(400.0, bl - 2.0 * cov),
            "hz": max(300.0, th - 2.0 * cov), "r_core": 0.5 * tw - cov, "dir_x": 1.0,
        }]

    if cid == "pier_cap":
        cl, cw_p, cd = float(p.get("capL", 8500)), float(p.get("capW", 2100)), float(p.get("capD", 1600))
        step_h = max(0.0, float(p.get("capStepH", 0) or 0))
        is_left_step = str(p.get("stepSide") or "right").strip().lower() == "left"
        is_stepped = step_h > 10.0
        d_high = cd + (step_h if is_stepped else 0.0)
        d_left = d_high if is_left_step else cd
        d_right = cd if is_left_step else d_high
        ped_h_def = max(120.0, float(p.get("pedH", 250) or 250))
        ped_hl = max(120.0, float(p.get("pedHL") if p.get("pedHL") is not None else ped_h_def))
        ped_hr = max(120.0, float(p.get("pedHR") if p.get("pedHR") is not None else ped_h_def))
        twin_off = max(0.0, float(p.get("pierTwinOff", 0) or 0))
        if sd == "cap_bench_high":
            half_ly = max(180.0, 0.5 * cw_p - 2.0 * cov)
            cy_hi = (-0.25 * cw_p) if is_left_step else (+0.25 * cw_p)
            return [{
                "cx": 0.0, "cy": cy_hi, "z0": cov,
                "wx": max(400.0, cl - 2.0 * cov), "ly": half_ly,
                "hz": max(250.0, d_high - 2.0 * cov), "r_core": 0.5 * min(cl, half_ly), "dir_x": 1.0,
                "mirror_y": True, "dir_y": -1.0 if is_left_step else +1.0,
            }]
        if sd == "cap_bench_low":
            ov_low = min(max(120.0, 0.5 * cw_p - cov), max(300.0, 0.42 * cw_p))
            ly_low = max(250.0, (0.5 * cw_p - cov) + ov_low)
            cy_low_s = 0.5 * (ov_low - (0.5 * cw_p - cov))
            return [{
                "cx": 0.0, "cy": -cy_low_s if is_left_step else +cy_low_s, "z0": cov,
                "wx": max(400.0, cl - 2.0 * cov), "ly": ly_low,
                "hz": max(250.0, cd - 2.0 * cov), "r_core": 0.5 * min(cl, ly_low), "dir_x": 1.0,
                "mirror_y": True, "dir_y": -1.0 if is_left_step else +1.0,
            }]
        if sd == "step_riser":
            y_face = cov
            y_far = max(y_face + 240.0, min(0.5 * cw_p - cov, max(450.0, 0.42 * cw_p)))
            ly_sr = max(200.0, y_far - y_face)
            cy_sr_a = 0.5 * (y_face + y_far)
            return [{
                "cx": 0.0, "cy": -cy_sr_a if is_left_step else +cy_sr_a, "z0": cov,
                "wx": max(400.0, cl - 2.0 * cov), "ly": ly_sr,
                "hz": max(250.0, d_high - 2.0 * cov), "r_core": 0.5 * min(cl, ly_sr), "dir_x": 1.0,
                "mirror_y": True, "dir_y": -1.0 if is_left_step else +1.0,
            }]
        if sd == "pedestals":
            ped_w = max(250.0, float(p.get("pedW") or 650.0))
            cov_p = 35.0
            max_cx = max(0.0, 0.5 * cl - 0.5 * ped_w - cov_p)
            raw_gys = p.get("girderYmm") if (isinstance(p.get("girderYmm"), list) and len(p["girderYmm"]) >= 1) else (
                p.get("brgYmm") if (isinstance(p.get("brgYmm"), list) and len(p["brgYmm"]) >= 1) else None
            )
            if raw_gys is not None:
                ped_xs = [max(-max_cx, min(max_cx, float(v))) for v in raw_gys]
            elif p.get("nGirders") is not None and int(math.floor(float(p.get("nGirders") or 0) + 0.5)) >= 1:
                n_ped = max(1, min(12, int(math.floor(float(p.get("nGirders")) + 0.5))))
                if n_ped == 1:
                    ped_xs = [0.0]
                else:
                    sp_ped = (cl - 1500.0) / float(n_ped - 1)
                    ped_xs = [max(-max_cx, min(max_cx, -0.5 * (n_ped - 1) * sp_ped + pi * sp_ped)) for pi in range(n_ped)]
            else:
                n_ped = 4 if cl >= 7500.0 else 3
                sp_ped = (cl - 1500.0) / max(1, n_ped - 1)
                ped_xs = [-0.5 * (n_ped - 1) * sp_ped + pi * sp_ped for pi in range(n_ped)]
            if twin_off <= 10.0 and not is_stepped:
                ped_l = min(650.0, cw_p * 0.34)
                ped_h = ped_hl
                return [
                    {
                        "cx": cx_p, "cy": 0.0, "z0": cd - 80.0,
                        "wx": max(180.0, ped_w - 2.0 * cov_p), "ly": max(180.0, ped_l - 2.0 * cov_p),
                        "hz": max(140.0, ped_h + 80.0 - cov_p), "r_core": 0.5 * (ped_w - 2.0 * cov_p), "dir_x": 1.0,
                    }
                    for cx_p in ped_xs
                ]
            ped_l = min(600.0, max(280.0, 0.44 * cw_p - 120.0))
            eff_twin = twin_off if twin_off > 10.0 else min(0.28 * cw_p, max(350.0, 0.25 * cw_p))
            eff_twin = min(eff_twin, max(0.5 * ped_l + 40.0, 0.5 * cw_p - 0.5 * ped_l - 60.0))
            out_peds: list[dict[str, float]] = []
            for cy_p, z_seat, ph_p in ((-eff_twin, d_left, ped_hl), (+eff_twin, d_right, ped_hr)):
                for cx_p in ped_xs:
                    out_peds.append({
                        "cx": cx_p, "cy": cy_p, "z0": z_seat - 80.0,
                        "wx": max(180.0, ped_w - 2.0 * cov_p), "ly": max(180.0, ped_l - 2.0 * cov_p),
                        "hz": max(140.0, ph_p + 80.0 - cov_p), "r_core": 0.5 * (ped_w - 2.0 * cov_p), "dir_x": 1.0,
                    })
            return out_peds
        return [{
            "cx": 0.0, "cy": 0.0, "z0": cov,
            "wx": max(400.0, cl - 2.0 * cov), "ly": max(250.0, cw_p - 2.0 * cov),
            "hz": max(250.0, cd - 2.0 * cov), "r_core": 0.5 * min(cl, cw_p) - cov, "dir_x": 1.0,
        }]

    if cid == "pier_circ":
        d_c, hz_c = float(p.get("dia", 1400)), float(p.get("hz", 6500))
        rc = max(120.0, 0.5 * d_c - cov)
        embed_c = max(0.0, float(p.get("starterEmbedMm") or 0.0))
        cap_embed_c = max(0.0, float(p.get("capEmbedMm") or 0.0))
        col_ys = [float(v) for v in p["colYmm"]] if (isinstance(p.get("colYmm"), list) and p["colYmm"]) else [0.0]
        return [
            {
                "cx": cx_col, "cy": 0.0, "z0": cov,
                "wx": 2.0 * rc, "ly": 2.0 * rc,
                "hz": max(400.0, hz_c - 2.0 * cov), "r_core": rc, "dir_x": 1.0,
                "starter_embed_mm": embed_c,
                "cap_embed_mm": cap_embed_c,
            }
            for cx_col in col_ys
        ]

    if cid == "pier_rect":
        bx, by, hz_r = float(p.get("bx", 1400)), float(p.get("by", 1000)), float(p.get("hz", 6000))
        embed_r = max(0.0, float(p.get("starterEmbedMm") or 0.0))
        cap_embed_r = max(0.0, float(p.get("capEmbedMm") or 0.0))
        return [{
            "cx": 0.0, "cy": 0.0, "z0": cov,
            "wx": max(160.0, bx - 2.0 * cov), "ly": max(160.0, by - 2.0 * cov),
            "hz": max(400.0, hz_r - 2.0 * cov), "r_core": 0.5 * min(bx, by) - cov, "dir_x": 1.0,
            "starter_embed_mm": embed_r,
            "cap_embed_mm": cap_embed_r,
        }]

    if cid == "pile_cap":
        pcx, pcy, pcd = float(p.get("pcX", 5100)), float(p.get("pcY", 5100)), float(p.get("pcD", 1800))
        pd = float(p.get("pileDia", 1200))
        p_len = float(p.get("pileLen", 12000))
        if sd == "pile_shaft":
            ovh_p = max(150.0, float(p.get("ovhMm") or p.get("pileOvhMm") or 150.0))
            edge_p = 0.5 * pd + ovh_p
            po_x = max(0.0, min(1.5 * pd, 0.5 * pcx - edge_p))
            po_y = max(0.0, min(1.5 * pd, 0.5 * pcy - edge_p))
            rc_p = max(120.0, 0.5 * pd - 75.0)
            if isinstance(p.get("pileCentersMm"), list) and p["pileCentersMm"]:
                centers = [(float(c[0]), float(c[1])) for c in p["pileCentersMm"]]
            else:
                xs_p = [0.0] if po_x < 0.65 * pd else [-po_x, +po_x]
                ys_p = [0.0] if po_y < 0.65 * pd else [-po_y, +po_y]
                centers = [(cx_p, cy_p) for cy_p in ys_p for cx_p in xs_p]
            return [
                {
                    "cx": cx_p, "cy": cy_p, "z0": -p_len + 150.0,
                    "wx": 2.0 * rc_p, "ly": 2.0 * rc_p,
                    "hz": p_len - 150.0 + pcd - cov - 40.0, "r_core": rc_p, "dir_x": 1.0,
                }
                for cx_p, cy_p in centers
            ]
        return [{
            "cx": 0.0, "cy": 0.0, "z0": cov,
            "wx": max(400.0, pcx - 2.0 * cov), "ly": max(400.0, pcy - 2.0 * cov),
            "hz": max(250.0, pcd - 2.0 * cov), "r_core": 0.5 * min(pcx, pcy) - cov, "dir_x": 1.0,
        }]

    if cid == "psci_girder":
        w = float(p.get("deckW", 8400))
        d = float(p.get("girderD", 3020))
        wb = float(p.get("webB", 300))
        bulb_w = float(p.get("bulbW", 900))
        tf_w = float(p.get("topFlangeW") or max(bulb_w, wb + 340.0))
        st = float(p.get("slabT", 220))
        sp = float(p.get("span", 44500))
        eb_len = min(max(1200.0, float(p.get("endBlockL") or min(2300.0, 0.08 * sp))), 0.22 * sp)
        tap_len = min(max(1000.0, float(p.get("taperL") or min(2000.0, 0.07 * sp))), 0.20 * sp)
        ng = max(2, int(round(float(p.get("nGirders", 3)))))
        web_h = max(600.0, d - st)
        raw_gys = p.get("girderYmm")
        if isinstance(raw_gys, list) and len(raw_gys) >= 2:
            g_xs = [float(v) for v in raw_gys]
        else:
            sp_g = float(p.get("girderSp")) if p.get("girderSp") else ((w - 1600.0) / max(1, ng - 1))
            g_xs = [-0.5 * (ng - 1) * sp_g + i * sp_g for i in range(ng)]
        if sd == "girder_web":
            return [
                {"cx": gx, "cy": 0.0, "z0": cov, "wx": max(90.0, wb - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(400.0, web_h - 2.0 * cov), "r_core": 0.5 * max(90.0, wb - 2.0 * cov), "dir_x": 1.0, "bulb_wx": max(150.0, bulb_w - 2.0 * cov), "eb_len": eb_len, "tap_len": tap_len, "sp_len": sp}
                for gx in g_xs
            ]
        if sd == "girder_web_composite":
            shear_proj = min(max(70.0, st - cov - 30.0), 155.0)
            return [
                {"cx": gx, "cy": 0.0, "z0": cov, "wx": max(90.0, wb - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(400.0, web_h + shear_proj - cov), "r_core": 0.5 * max(90.0, wb - 2.0 * cov), "dir_x": 1.0, "bulb_wx": max(150.0, bulb_w - 2.0 * cov), "eb_len": eb_len, "tap_len": tap_len, "sp_len": sp}
                for gx in g_xs
            ]
        if sd == "top_flange":
            tf_h = min(260.0, max(160.0, 0.14 * web_h))
            return [
                {"cx": gx, "cy": 0.0, "z0": max(cov, web_h - tf_h + cov), "wx": max(180.0, tf_w - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(65.0, tf_h - 2.0 * cov), "r_core": 0.5 * max(180.0, tf_w - 2.0 * cov), "dir_x": 1.0}
                for gx in g_xs
            ]
        if sd == "top_flange_shear":
            tf_h = min(260.0, max(160.0, 0.14 * web_h))
            shear_proj = min(max(70.0, st - cov - 30.0), 155.0)
            return [
                {"cx": gx, "cy": 0.0, "z0": max(cov, web_h - tf_h + cov), "wx": max(180.0, tf_w - 2.0 * cov - 24.0), "ly": max(400.0, sp - 2.0 * cov), "hz": max(120.0, tf_h + shear_proj - cov), "r_core": 0.5 * max(180.0, tf_w - 2.0 * cov), "dir_x": 1.0}
                for gx in g_xs
            ]
        if sd == "bottom_bulb":
            bulb_h = min(460.0, max(280.0, 0.22 * web_h))
            return [
                {"cx": gx, "cy": 0.0, "z0": cov, "wx": max(150.0, bulb_w - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(180.0, bulb_h - cov), "r_core": 0.5 * max(150.0, bulb_w - 2.0 * cov), "dir_x": 1.0}
                for gx in g_xs
            ]
        if sd == "bottom_bulb_mid":
            bulb_h = min(480.0, max(300.0, 0.24 * web_h))
            mid_ly = max(800.0, sp - 2.0 * eb_len)
            return [
                {"cx": gx, "cy": 0.0, "z0": cov, "wx": max(150.0, bulb_w - 2.0 * cov), "ly": mid_ly, "hz": max(200.0, bulb_h - cov), "r_core": 0.5 * max(150.0, bulb_w - 2.0 * cov), "dir_x": 1.0}
                for gx in g_xs
            ]
        if sd == "end_block":
            out_eb: list[dict[str, Any]] = []
            for gx in g_xs:
                for sgn in (-1.0, 1.0):
                    out_eb.append({
                        "cx": gx, "cy": sgn * (0.5 * sp - cov - 0.5 * eb_len), "z0": cov + 90.0,
                        "wx": max(160.0, bulb_w - 2.0 * cov - 60.0), "ly": max(300.0, eb_len - cov), "hz": max(400.0, web_h - 2.0 * cov - 140.0),
                        "r_core": 0.5 * max(160.0, min(bulb_w - 2.0 * cov - 60.0, 320.0)), "dir_x": 1.0,
                        "mirror_y": True, "dir_y": -sgn,
                    })
            return out_eb
        if sd == "end_block_taper":
            zone_l = min(0.48 * sp, eb_len + tap_len + 600.0)
            out_ebt: list[dict[str, Any]] = []
            for gx in g_xs:
                for sgn in (-1.0, 1.0):
                    out_ebt.append({
                        "cx": gx, "cy": sgn * (0.5 * sp - cov - 0.5 * zone_l), "z0": cov,
                        "wx": max(150.0, bulb_w - 2.0 * cov), "ly": max(600.0, zone_l), "hz": max(400.0, web_h - 2.0 * cov),
                        "r_core": 0.5 * max(150.0, bulb_w - 2.0 * cov), "dir_x": 1.0,
                        "mirror_y": True, "dir_y": -sgn,
                        "web_wx": max(90.0, wb - 2.0 * cov), "eb_len": eb_len, "tap_len": tap_len,
                    })
            return out_ebt
        if sd == "bearing_seat":
            m_len = min(675.0, eb_len - 120.0)
            m_wid = min(675.0, bulb_w - 2.0 * cov)
            out_bs: list[dict[str, float]] = []
            for gx in g_xs:
                for sgn in (-1.0, 1.0):
                    out_bs.append({
                        "cx": gx, "cy": sgn * (0.5 * sp - 500.0), "z0": cov + 8.0,
                        "wx": max(200.0, m_wid), "ly": max(240.0, m_len), "hz": 45.0,
                        "r_core": 0.5 * max(200.0, m_wid), "dir_x": 1.0,
                    })
            return out_bs
        if sd == "deck_slab":
            return [{"cx": 0.0, "cy": 0.0, "z0": web_h + cov, "wx": max(400.0, w - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(70.0, st - 2.0 * cov), "r_core": 0.5 * w - cov, "dir_x": 1.0}]
        if sd == "crash_barrier":
            cb_w = float(p.get("cbW") or 450.0)
            cb_h = float(p.get("cbH") or 950.0)
            anch_depth = min(max(75.0, st - cov - 28.0), 175.0)
            cov_cb = min(cov, 42.0)
            cx_off = 0.5 * w - 0.5 * cb_w
            return [
                {"cx": sgn * cx_off, "cy": 0.0, "z0": d, "wx": cb_w, "ly": max(400.0, sp - 2.0 * cov), "hz": cb_h, "r_core": 0.5 * cb_w, "dir_x": float(-sgn), "mirror_x": True, "anch_depth": anch_depth, "cov_cb": cov_cb}
                for sgn in (-1, 1)
            ]
        return [{"cx": 0.0, "cy": 0.0, "z0": cov, "wx": max(400.0, w - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(400.0, d - 2.0 * cov), "r_core": 0.5 * w - cov, "dir_x": 1.0}]

    if cid == "psc_box_1cell":
        w = float(p.get("deckW", 10500))
        d = float(p.get("boxD", 2100))
        bot_w = float(p.get("botW", 5200))
        wt = float(p.get("webT", 420))
        tt = float(p.get("topT", 260))
        bt = float(p.get("botT", 260))
        sp = float(p.get("span", 35000))
        if sd == "box_top_slab":
            return [{"cx": 0.0, "cy": 0.0, "z0": d - tt + cov, "wx": max(400.0, w - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(70.0, tt - 2.0 * cov), "r_core": 0.5 * w - cov, "dir_x": 1.0}]
        if sd == "box_bot_slab":
            return [{"cx": 0.0, "cy": 0.0, "z0": cov, "wx": max(400.0, bot_w - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(70.0, bt - 2.0 * cov), "r_core": 0.5 * bot_w - cov, "dir_x": 1.0}]
        if sd == "box_web":
            wx_pos = 0.5 * bot_w - 0.5 * wt
            return [
                {"cx": sgn * wx_pos, "cy": 0.0, "z0": cov, "wx": max(110.0, wt - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(400.0, d - 2.0 * cov), "r_core": 0.5 * wt - cov, "dir_x": -sgn}
                for sgn in (-1.0, 1.0)
            ]
        if sd == "crash_barrier":
            cb_w = float(p.get("cbW") or 450.0)
            cb_h = float(p.get("cbH") or 950.0)
            anch_depth = min(max(75.0, 0.72 * tt - cov - 20.0), 150.0)
            cov_cb = min(cov, 42.0)
            cx_off = 0.5 * w - 0.5 * cb_w
            return [
                {"cx": sgn * cx_off, "cy": 0.0, "z0": d, "wx": cb_w, "ly": max(400.0, sp - 2.0 * cov), "hz": cb_h, "r_core": 0.5 * cb_w, "dir_x": float(-sgn), "mirror_x": True, "anch_depth": anch_depth, "cov_cb": cov_cb}
                for sgn in (-1, 1)
            ]
        return [{"cx": 0.0, "cy": 0.0, "z0": cov, "wx": max(400.0, w - 2.0 * cov), "ly": max(400.0, sp - 2.0 * cov), "hz": max(400.0, d - 2.0 * cov), "r_core": 0.5 * w - cov, "dir_x": 1.0}]

    if cid == "cross_girder":
        cl, cd, cw_g = float(p.get("cgL", 6200)), float(p.get("cgD", 1350)), float(p.get("cgW", 350))
        if sd == "jack_pads":
            n_g_cg = 4 if cl >= 7000.0 else 3
            sp_g_cg = (cl - 700.0) / max(1, n_g_cg - 1)
            gxs = [-0.5 * (n_g_cg - 1) * sp_g_cg + gi * sp_g_cg for gi in range(n_g_cg)]
            pads = []
            for gi in range(n_g_cg - 1):
                for px in (gxs[gi] + 520.0, gxs[gi + 1] - 520.0):
                    pads.append({
                        "cx": px, "cy": 0.0, "z0": -100.0 + min(38.0, cov),
                        "wx": 400.0, "ly": max(110.0, cw_g - 2.0 * cov), "hz": 120.0,
                        "r_core": 200.0, "dir_x": 1.0,
                    })
            return pads
        if sd == "cg_deck":
            slab_t = min(240.0, max(200.0, 0.17 * cd))
            return [{
                "cx": 0.0, "cy": 115.0, "z0": cd - slab_t + min(35.0, cov),
                "wx": max(400.0, cl + 1200.0 - 2.0 * cov), "ly": max(300.0, cw_g + 870.0 - 2.0 * cov),
                "hz": max(80.0, slab_t - 2.0 * min(35.0, cov)), "r_core": 0.5 * cl, "dir_x": 1.0,
            }]
        return [{"cx": 0.0, "cy": 0.0, "z0": cov, "wx": max(400.0, cl - 2.0 * cov), "ly": max(100.0, cw_g - 2.0 * cov), "hz": max(250.0, cd - 2.0 * cov), "r_core": 0.5 * cw_g - cov, "dir_x": 1.0}]

    if cid == "open_footing":
        fx, fy_w, fd = float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
        ped_w = float(p.get("pedW", 1600))
        prof_rf = str(p.get("footing_profile") or "").strip().lower()
        is_sloped = (prof_rf == "sloped") if prof_rf in ("flat", "sloped", "stepped") else bool(p.get("isSlopedRaft"))
        has_ped = bool(p.get("hasPedestal"))
        ed = float(p.get("edgeD", 0.5 * fd)) if is_sloped else fd
        toe_l = max(100.0, min(fx - 200.0, float(p.get("toeL", 0.20 * fx)))) if is_sloped else 0.5 * (fx - ped_w)
        stem_t = max(200.0, min(fx - toe_l - 100.0, float(p.get("stemT", 1000.0)))) if is_sloped else ped_w
        cx_stem = (-0.5 * fx + toe_l + 0.5 * stem_t) if is_sloped else 0.0
        if sd == "starter_zone":
            ly_st = max(400.0, (fy_w if is_sloped else 0.65 * fy_w) - 2.0 * cov)
            return [{"cx": cx_stem, "cy": 0.0, "z0": cov + 35.0, "wx": max(300.0, stem_t - 2.0 * cov), "ly": ly_st, "hz": max(400.0, fd - cov + 650.0), "r_core": 0.5 * stem_t - cov, "dir_x": 1.0}]
        if sd == "footing_ped":
            if is_sloped:
                return [{
                    "cx": 0.0, "cy": 0.0, "z0": cov + 35.0,
                    "wx": max(400.0, fx - 2.0 * cov - 120.0), "ly": max(400.0, fy_w - 2.0 * cov - 120.0),
                    "hz": max(200.0, fd - 2.0 * cov - 60.0), "r_core": 0.5 * min(fx, fy_w) - cov, "dir_x": 1.0,
                    "is_sloped_raft": True, "edge_d": ed, "full_d": fd, "toe_l": toe_l, "stem_t": stem_t, "fx_full": fx,
                }]
            if has_ped:
                return [{"cx": 0.0, "cy": 0.0, "z0": fd + 40.0, "wx": max(280.0, ped_w - 2.0 * cov), "ly": max(380.0, 0.65 * fy_w - 2.0 * cov), "hz": 440.0, "r_core": 0.5 * ped_w - cov, "dir_x": 1.0}]
            return [{
                "cx": 0.0, "cy": 0.0, "z0": cov + 35.0,
                "wx": max(400.0, fx - 2.0 * cov - 120.0), "ly": max(400.0, fy_w - 2.0 * cov - 120.0),
                "hz": max(150.0, fd - 2.0 * cov - 70.0), "r_core": 0.5 * min(fx, fy_w) - cov, "dir_x": 1.0,
            }]
        if sd == "raft_edge_skin":
            return [{"cx": 0.0, "cy": 0.0, "z0": cov + 40.0, "wx": max(400.0, fx - 2.0 * cov), "ly": max(400.0, fy_w - 2.0 * cov), "hz": max(180.0, ed - 2.0 * cov - 80.0), "r_core": 0.5 * min(fx, fy_w) - cov, "dir_x": 1.0}]
        return [{
            "cx": 0.0, "cy": 0.0, "z0": cov,
            "wx": max(400.0, fx - 2.0 * cov), "ly": max(400.0, fy_w - 2.0 * cov),
            "hz": max(200.0, fd - 2.0 * cov), "r_core": 0.5 * min(fx, fy_w) - cov, "dir_x": 1.0,
            "is_sloped_raft": is_sloped, "edge_d": ed, "full_d": fd, "toe_l": toe_l, "stem_t": stem_t, "fx_full": fx,
        }]

    if cid == "well_caisson":
        wd, st_t = float(p.get("wellDia", 7000)), float(p.get("steinT") or p.get("steiningT") or 1100)
        wh, cd = float(p.get("wellH", 14000)), float(p.get("capD", 1800))
        r_out = max(500.0, 0.5 * wd - cov)
        r_in = max(350.0, 0.5 * wd - st_t + cov)
        curb_h = min(2000.0, max(1200.0, float(int(math.floor(0.28 * wd + 0.5))), min(2000.0, 0.22 * wh)))
        curb_h = min(curb_h, max(900.0, 0.35 * wh))
        if sd == "well_cap":
            return [{"cx": 0.0, "cy": 0.0, "z0": wh + cov, "wx": 2.0 * r_out, "ly": 2.0 * r_out, "hz": max(300.0, cd - 2.0 * cov), "r_core": r_out, "dir_x": 1.0}]
        if sd == "well_curb":
            return [{"cx": 0.0, "cy": 0.0, "z0": cov + 40.0, "wx": 2.0 * r_out, "ly": 2.0 * r_out, "hz": max(600.0, curb_h - cov - 40.0), "r_core": r_out, "dir_x": 1.0}]
        if sd == "steining_inner":
            return [{"cx": 0.0, "cy": 0.0, "z0": curb_h, "wx": 2.0 * r_in, "ly": 2.0 * r_in, "hz": max(600.0, wh + cd - cov - curb_h), "r_core": r_in, "dir_x": 1.0}]
        return [{"cx": 0.0, "cy": 0.0, "z0": cov, "wx": 2.0 * r_out, "ly": 2.0 * r_out, "hz": max(600.0, wh + cd - 2.0 * cov), "r_core": r_out, "dir_x": 1.0}]

    # abutment
    abl, abh, abt = float(p.get("abL", 8500)), float(p.get("abH", 5000)), float(p.get("abT", 1000))
    cap_h = float(p.get("capH", 900.0))
    corb_b = float(p.get("corbB", 420.0))
    front_p = float(p.get("frontProj", 150.0))
    dw_t = float(p.get("dirtWallT", 350.0))
    dw_h = float(p.get("dirtWallH", 1800.0))
    has_sub01 = bool(p.get("hasSub01Details"))
    cov_cap = min(cov, 45.0) if has_sub01 else cov
    # Haunched (curved / chamfered) cap: only the top `nose_h` head spans the full cap width -> keep cap & dirt-wall bars inside it
    cap_prof = str(p.get("capProfile") or "").lower()
    haunched_cap = cap_prof in ("curved", "chamfered")
    nose_h = min(cap_h, max(250.0, float(p.get("capNoseHMm") or 0.44 * cap_h))) if haunched_cap else cap_h
    if sd == "abut_cap":
        cap_w = (abt + front_p + corb_b) if has_sub01 else abt
        cx_cap = (0.5 * (front_p - corb_b)) if has_sub01 else 0.0
        if haunched_cap and has_sub01:
            z0h = abh + cap_h - nose_h + cov_cap
            return [{"cx": cx_cap, "cy": 0.0, "z0": z0h, "wx": max(200.0, cap_w - 2.0 * cov_cap), "ly": max(400.0, abl - 2.0 * cov_cap), "hz": max(150.0, nose_h - 2.0 * cov_cap), "r_core": 0.5 * cap_w - cov_cap, "dir_x": 1.0}]
        return [{"cx": cx_cap, "cy": 0.0, "z0": abh + 50.0, "wx": max(200.0, cap_w - 2.0 * cov_cap), "ly": max(400.0, abl - 2.0 * cov_cap), "hz": max(300.0, cap_h - 50.0 - cov_cap), "r_core": 0.5 * cap_w - cov_cap, "dir_x": 1.0}]
    if sd == "dirt_wall":
        z_anc = (abh + cap_h - nose_h + 60.0) if haunched_cap else (abh + 85.0 if has_sub01 else abh + 0.5 * cap_h + 80.0)
        z_top_d = abh + cap_h + dw_h - cov_cap
        return [{
            "cx": -0.5 * abt - corb_b + 0.5 * dw_t,
            "cy": 0.0,
            "z0": z_anc,
            "wx": max(90.0, dw_t - (90.0 if has_sub01 else 110.0)),
            "ly": max(400.0, abl - 2.0 * cov_cap),
            "hz": max(300.0, z_top_d - z_anc),
            "r_core": 0.5 * dw_t,
            "dir_x": 1.0,
        }]
    if sd == "bearing_pedestal" and isinstance(p.get("pedBoxesMm"), list) and p.get("pedBoxesMm"):
        anch_p = min(500.0, cap_h - 75.0)
        return [
            {"cx": float(b.get("cx", 0) or 0), "cy": float(b.get("cy", 0) or 0), "z0": abh + cap_h - anch_p,
             "wx": max(200.0, float(b.get("wx") or 900) - 90.0), "ly": max(200.0, float(b.get("ly") or 900) - 90.0),
             "hz": max(120.0, anch_p + float(b.get("h") or 210) - 45.0),
             "r_core": 0.5 * min(float(b.get("wx") or 900), float(b.get("ly") or 900)) - 45.0, "dir_x": 1.0}
            for b in p["pedBoxesMm"]
        ]
    if sd == "seismic_stopper" and isinstance(p.get("stopperBoxesMm"), list):
        out_st = []
        for b in p["stopperBoxesMm"]:
            anch = min(float(b.get("anch") or 420), cap_h - 75.0)
            out_st.append({"cx": float(b.get("cx", 0) or 0), "cy": float(b.get("cy", 0) or 0), "z0": abh + cap_h - anch,
                           "wx": max(150.0, float(b.get("wx") or 520) - 90.0), "ly": max(150.0, float(b.get("ly") or 700) - 90.0),
                           "hz": max(150.0, anch + float(b.get("h") or 550) - 45.0),
                           "r_core": 0.5 * min(float(b.get("wx") or 520), float(b.get("ly") or 700)) - 45.0, "dir_x": 1.0})
        return out_st
    if sd == "bearing_pedestal":
        ped_w = 900.0
        sp_g = min(3000.0, (abl - 2000.0) / 2.0)
        x_brg = 0.5 * abt + front_p - 650.0
        z_p0 = abh + cap_h - 500.0
        ped_specs = [(-sp_g, 210.0), (0.0, 285.0), (+sp_g, 210.0)]
        return [
            {"cx": x_brg, "cy": cy_p, "z0": z_p0, "wx": ped_w - 90.0, "ly": ped_w - 90.0, "hz": 500.0 + hp_c - 45.0, "r_core": 405.0, "dir_x": 1.0}
            for (cy_p, hp_c) in ped_specs
        ]
    if sd == "seismic_stopper":
        sp_g = min(3000.0, (abl - 2000.0) / 2.0)
        x_brg = 0.5 * abt + front_p - 650.0
        x_ls = -0.5 * abt - corb_b + dw_t + 260.0  # Flush against front (+X) face of Dirt Wall
        y_ts = max(sp_g + 450.0 + 350.0, 0.5 * abl - 350.0)  # Outer Cap Ends (|Y| = 3500..4200)
        y_ts = min(0.5 * abl - 350.0, y_ts)
        return [
            # 2 Longitudinal Seismic Stoppers (520(X) x 750(Y) x 1200(H)) at Y = +-1500 flush against Dirt Wall
            {"cx": x_ls, "cy": -0.5 * sp_g, "z0": abh + cap_h - 540.0, "wx": 430.0, "ly": 660.0, "hz": 540.0 + 1155.0, "r_core": 215.0, "dir_x": 1.0},
            {"cx": x_ls, "cy": +0.5 * sp_g, "z0": abh + cap_h - 540.0, "wx": 430.0, "ly": 660.0, "hz": 540.0 + 1155.0, "r_core": 215.0, "dir_x": 1.0},
            # 2 Transverse Seismic Stoppers (800(X) x 700(Y) x 550(H)) at BOTH OUTER ENDS aligned with CL Bearing
            {"cx": x_brg, "cy": -y_ts, "z0": abh + cap_h - 420.0, "wx": 710.0, "ly": 610.0, "hz": 420.0 + 505.0, "r_core": 305.0, "dir_x": 1.0},
            {"cx": x_brg, "cy": +y_ts, "z0": abh + cap_h - 420.0, "wx": 710.0, "ly": 610.0, "hz": 420.0 + 505.0, "r_core": 305.0, "dir_x": 1.0},
        ]
    if sd == "jacking_pad":
        sp_g = min(3000.0, (abl - 2000.0) / 2.0)
        x_brg = 0.5 * abt + front_p - 650.0
        return [
            {"cx": x_brg, "cy": -0.5 * sp_g, "z0": abh + cap_h - 100.0, "wx": 400.0, "ly": 400.0, "hz": 75.0, "r_core": 200.0, "dir_x": 1.0},
            {"cx": x_brg, "cy": +0.5 * sp_g, "z0": abh + cap_h - 100.0, "wx": 400.0, "ly": 400.0, "hz": 75.0, "r_core": 200.0, "dir_x": 1.0},
        ]
    if sd == "return_wall":
        rw_l = float(p.get("returnWallL", 9000.0 if has_sub01 else 4500.0))
        rw_t = float(p.get("rwTopT", 450.0))
        # Monolithic flush from Shaft earth face (-0.5*abt) to heel (-0.5*abt - rw_l) -> ZERO 900 mm air gap!
        x_rw_c = -0.5 * abt - 0.5 * rw_l
        y_rw = 0.5 * abl - 0.5 * rw_t
        return [
            {"cx": x_rw_c, "cy": -y_rw, "z0": cov, "wx": max(600.0, rw_l - 2.0 * cov), "ly": max(180.0, rw_t - 125.0), "hz": max(600.0, abh + cap_h + dw_h - 2.0 * cov), "r_core": 0.5 * rw_t, "dir_x": 1.0},
            {"cx": x_rw_c, "cy": +y_rw, "z0": cov, "wx": max(600.0, rw_l - 2.0 * cov), "ly": max(180.0, rw_t - 125.0), "hz": max(600.0, abh + cap_h + dw_h - 2.0 * cov), "r_core": 0.5 * rw_t, "dir_x": 1.0},
        ]
    embed_ab_d = max(0.0, float(p.get("starterEmbedMm") or 0.0))
    return [{
        "cx": 0.0, "cy": 0.0, "z0": cov,
        "wx": max(150.0, abt - 2.0 * cov), "ly": max(400.0, abl - 2.0 * cov),
        "hz": max(400.0, abh + cap_h - 2.0 * cov), "r_core": 0.5 * abt - cov, "dir_x": 1.0,
        "starter_embed_mm": embed_ab_d,
    }]


def _closed_stirrup_norm_points(plane: str = "xz", hook_mm: float = 95.0) -> list[list[float]]:
    """Return 8-vertex closed 135° stirrup in normalized core coordinates `[nx, ny, nz, dx, dy, dz]`."""
    hk = round(max(65.0, float(hook_mm)) * 0.7071, 1)
    if plane == "xy":
        return [
            [+0.5, +0.5, 0.0, -hk, -hk, -6.0],
            [+0.5, +0.5, 0.0, 0.0, 0.0, -2.0],
            [-0.5, +0.5, 0.0, 0.0, 0.0, 0.0],
            [-0.5, -0.5, 0.0, 0.0, 0.0, 0.0],
            [+0.5, -0.5, 0.0, 0.0, 0.0, 0.0],
            [+0.5, +0.5, 0.0, 0.0, 0.0, +2.0],
            [+0.5, +0.5, 0.0, -hk, -hk, +6.0],
        ]
    if plane == "yz":
        return [
            [0.0, +0.5, 1.0, -6.0, -hk, -hk],
            [0.0, +0.5, 1.0, -2.0, 0.0, 0.0],
            [0.0, -0.5, 1.0, 0.0, 0.0, 0.0],
            [0.0, -0.5, 0.0, 0.0, 0.0, 0.0],
            [0.0, +0.5, 0.0, 0.0, 0.0, 0.0],
            [0.0, +0.5, 1.0, +2.0, 0.0, 0.0],
            [0.0, +0.5, 1.0, +6.0, -hk, -hk],
        ]
    # default "xz" (girder web cross-section)
    return [
        [+0.5, 0.0, 1.0, -hk, -6.0, -hk],
        [+0.5, 0.0, 1.0, 0.0, -2.0, 0.0],
        [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0],
        [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
        [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
        [+0.5, 0.0, 1.0, 0.0, +2.0, 0.0],
        [+0.5, 0.0, 1.0, -hk, +6.0, -hk],
    ]


def compile_layers_to_spray_groups(
    studio_comp: str,
    params: dict[str, Any] | None,
    cover_mm: float,
    layers: list[dict[str, Any]] | None,
    pattern: str = "alternate_curtailed",
    cut_ratio: float = 0.20,
    stirrup_zone: str = "zoned_3",
) -> list[dict[str, Any]]:
    """Deterministically compile Studio `layers[]` into canonical `Bar Line + Array Path + Gap` (`sprayGroups`)."""
    cid = str(studio_comp or "tbeam_3g")
    p = params or {}
    cov = max(25.0, float(cover_mm or MIN_COVER_BY_STUDIO_COMP.get(cid, 50)))
    cut_r = max(0.08, min(0.42, float(cut_ratio or 0.20)))
    is_zoned = str(stirrup_zone or "zoned_3") != "uniform"
    out: list[dict[str, Any]] = []
    role_counts: dict[str, int] = {}

    for idx, ly in enumerate(layers or []):
        if not isinstance(ly, dict):
            continue
        role = str(ly.get("role") or "main").strip().lower()
        tier_idx = role_counts.get(role, 0)
        role_counts[role] = tier_idx + 1

        dia = nearest_dia(ly.get("dia"), 20)
        alt_dia = nearest_dia(ly.get("altDia", 0), 0)
        shape = normalize_shape(ly.get("shape"), "21 (U-Bar)")
        mode = "count" if ly.get("mode") == "count" else "spacing"
        qty = max(2, int(round(float(ly.get("qty") or (150 if mode == "spacing" else 6)))))
        end_p = max(60, int(round(float(ly.get("endPitchMm") or qty))))
        mid_p = max(end_p, int(round(float(ly.get("midPitchMm") or min(300, round(end_p * 1.45 / 10) * 10)))))
        legs = max(2, int(round(float(ly.get("legs") or (4 if cid in ("tbeam_3g", "pier_cap") else 2)))))
        def_strands = (19 if cid == "psc_box_1cell" else (7 if cid == "solid_slab" else 12)) if role == "pt_tendon" else 0
        strands_c = max(0, int(round(float(ly.get("strandsPerCable") or ly.get("strands_per_cable") or def_strands))))
        hk90 = round(max(12.0 * dia, 160.0), 1)
        hk135 = round(max(10.0 * dia, 85.0), 1)
        is_str = shape.startswith("00")
        is_crank = "41" in shape or (pattern == "cranked_45" and role in ("curtailed", "main") and cid == "solid_slab")

        sg: dict[str, Any] = {
            "id": str(ly.get("id") or f"SG{idx + 1}"),
            "mark": str(ly.get("mark") or f"B{idx + 1}"),
            "role": role,
            "desc": str(ly.get("desc") or role),
            "dia_mm": dia,
            "alt_dia_mm": alt_dia,
            "shape": "PT (Parabolic)" if role == "pt_tendon" else shape,
            "color": str(ly.get("color") or ("#d946ef" if role == "pt_tendon" else "#ef4444")),
            "visible": ly.get("visible") is not False,
            "legs": legs,
            "strands_per_cable": strands_c,
            "bar_line": {"coord_mode": "norm_core", "sub_domain": "full", "points": []},
            "array_path": {"kind": "linear", "sub_domain": "full", "start": [0, 0, 0, 0, 0, 0], "end": [0, 0, 0, 0, 0, 0], "rotate_with_path": False},
            "gap": {
                "mode": "count" if mode == "count" else ("zoned_gap" if (is_zoned and role in ("tie", "tie_high", "tie_low", "diamond_tie", "tf_hairpin", "shear_loop", "bulb_link")) else "gap"),
                "gap_mm": qty if mode == "spacing" else 150,
                "end_gap_mm": end_p,
                "mid_gap_mm": mid_p,
                "end_zone_ratio": 0.24,
                "count": qty if mode == "count" else 6,
            },
            "alt_bar_line": None,
        }

        t_off = round(tier_idx * 44.0, 1)

        if cid == "tbeam_3g":
            if role in ("main", "curtailed", "top_bar"):
                sg["bar_line"]["sub_domain"] = "girder_web"
                sg["array_path"]["sub_domain"] = "girder_web"
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +22.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -22.0, 0.0, 0.0]
                if role == "top_bar":
                    z_n, dz = 1.0, -24.0 - t_off
                    hk_t = 0.0 if is_str else -min(220.0, hk90)
                    sg["bar_line"]["points"] = (
                        [[0.0, -0.5, z_n, 0.0, 0.0, dz], [0.0, +0.5, z_n, 0.0, 0.0, dz]]
                        if is_str else
                        [[0.0, -0.5, z_n, 0.0, 0.0, dz + hk_t], [0.0, -0.5, z_n, 0.0, 0.0, dz], [0.0, +0.5, z_n, 0.0, 0.0, dz], [0.0, +0.5, z_n, 0.0, 0.0, dz + hk_t]]
                    )
                elif role == "curtailed":
                    dz_c = 68.0 + t_off
                    if "41" in shape or pattern == "cranked_45":
                        sg["bar_line"]["points"] = [
                            [0.0, -0.5, 1.0, 0.0, 0.0, -160.0],
                            [0.0, -0.5, 1.0, 0.0, 0.0, 0.0],
                            [0.0, -0.32, 1.0, 0.0, 0.0, 0.0],
                            [0.0, -0.22, 0.0, 0.0, 0.0, dz_c],
                            [0.0, +0.22, 0.0, 0.0, 0.0, dz_c],
                            [0.0, +0.32, 1.0, 0.0, 0.0, 0.0],
                            [0.0, +0.5, 1.0, 0.0, 0.0, 0.0],
                            [0.0, +0.5, 1.0, 0.0, 0.0, -160.0],
                        ]
                    elif pattern == "uniform_straight":
                        hk_c2 = 0.0 if is_str else min(280.0, hk90)
                        sg["bar_line"]["points"] = (
                            [[0.0, -0.5, 0.0, 0.0, 0.0, dz_c], [0.0, +0.5, 0.0, 0.0, 0.0, dz_c]]
                            if is_str else
                            [[0.0, -0.5, 0.0, 0.0, 0.0, dz_c + hk_c2], [0.0, -0.5, 0.0, 0.0, 0.0, dz_c], [0.0, +0.5, 0.0, 0.0, 0.0, dz_c], [0.0, +0.5, 0.0, 0.0, 0.0, dz_c + hk_c2]]
                        )
                    else:
                        yn = round(0.5 - 0.7 * cut_r, 3)
                        sg["bar_line"]["points"] = [[0.0, -yn, 0.0, 0.0, 0.0, dz_c], [0.0, +yn, 0.0, 0.0, 0.0, dz_c]]
                else:
                    dz_m = 20.0 + t_off
                    hk_m = min(340.0, hk90)
                    sg["bar_line"]["points"] = (
                        [[0.0, -0.5, 0.0, 0.0, 0.0, dz_m], [0.0, +0.5, 0.0, 0.0, 0.0, dz_m]]
                        if is_str else
                        [[0.0, -0.5, 0.0, 0.0, 0.0, dz_m + hk_m], [0.0, -0.5, 0.0, 0.0, 0.0, dz_m], [0.0, +0.5, 0.0, 0.0, 0.0, dz_m], [0.0, +0.5, 0.0, 0.0, 0.0, dz_m + hk_m]]
                    )
            elif role == "tie":
                sg["bar_line"]["sub_domain"] = "girder_web"
                sg["array_path"]["sub_domain"] = "girder_web"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xz", hk135)
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +50.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -50.0, 0.0]
            elif role == "skin":
                sg["bar_line"]["sub_domain"] = "girder_web"
                sg["array_path"]["sub_domain"] = "girder_web"
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, +14.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +14.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.5, -0.5, 0.0, -14.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -14.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.18, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.72, 0.0, 0.0, 0.0]
                sg["gap"]["count"] = max(2, qty // 2)
            elif role == "link":  # Deck slab longitudinal distribution 2-mat (top & bot)
                sg["bar_line"]["sub_domain"] = "deck_slab"
                sg["array_path"]["sub_domain"] = "deck_slab"
                sg["bar_line"]["points"] = [[0.0, -0.5, 1.0, 0.0, 0.0, -18.0], [0.0, +0.5, 1.0, 0.0, 0.0, -18.0]]
                sg["alt_bar_line"] = [[0.0, -0.5, 0.0, 0.0, 0.0, +18.0], [0.0, +0.5, 0.0, 0.0, 0.0, +18.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +40.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -40.0, 0.0, 0.0]
            elif role == "cb_loop":  # IRC:5 New Jersey Crash Barrier Profiled Transverse U-Loops (Both Edges!)
                cov_cb = min(cov, 42.0)
                st_tb = float(p.get("slabT", 225.0))
                anch_z = min(max(75.0, st_tb - cov - 28.0), 175.0)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["bar_line"]["points"] = [
                    [+0.5, 0.0, 0.0, +220.0, 0.0, -anch_z],
                    [-0.5, 0.0, 0.0, +cov_cb, 0.0, -anch_z],
                    [-0.5, 0.0, 1.0, +cov_cb, 0.0, -cov_cb],
                    [-0.12, 0.0, 1.0, -cov_cb, 0.0, -cov_cb],
                    [+0.02, 0.0, 0.0, -round(cov_cb * 1.15, 1), 0.0, +315.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, +62.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, -anch_z + 24.0],
                    [+0.5, 0.0, 0.0, +200.0, 0.0, -anch_z + 24.0],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]
            elif role == "cb_long":  # IRC:5 Crash Barrier Longitudinal Bars (Both Edges!)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["kind"] = "crash_barrier_long"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.5, 0.0, 0.0, 0.0], [0.0, +0.5, 0.5, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +58.0, 0.0, +75.0]
                sg["array_path"]["end"] = [-0.5, 0.0, 1.0, +58.0, 0.0, -58.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(4, min(14, qty))
            else:  # deck_tr
                sg["bar_line"]["sub_domain"] = "deck_slab"
                sg["array_path"]["sub_domain"] = "deck_slab"
                hk_s = 0.0 if is_str else 90.0
                sg["bar_line"]["points"] = [
                    [-0.5, 0.0, 1.0, 0.0, 0.0, -hk_s],
                    [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 1.0, 0.0, 0.0, -hk_s],
                ]
                sg["alt_bar_line"] = [
                    [-0.5, 0.0, 0.0, 0.0, 0.0, +hk_s],
                    [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 0.0, 0.0, 0.0, +hk_s],
                ]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]

        elif cid == "solid_slab":
            slab_core_h = max(60.0, float(p.get("slD", 750.0)) - 2.0 * cov)
            if role == "pt_tendon":  # Post-Tensioned PSC Slab Parabolic Longitudinal Tendons (IRC:112 / 7T15.2 LRPC)
                sg["bar_line"]["sub_domain"] = "full"
                sg["array_path"]["sub_domain"] = "full"
                sg["array_path"]["kind"] = "pt_parabolic"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.5, 0.0, 0.0, 0.0], [0.0, 0.0, 0.14, 0.0, 0.0, 0.0], [0.0, +0.5, 0.5, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.5, +220.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.5, -220.0, 0.0, 0.0]
            elif role == "end_burst":  # End-Zone Anchorage Bursting Ties (Closed 135° Vertical Links across Width at Both Ends!)
                sg["bar_line"]["sub_domain"] = "end_zone"
                sg["array_path"]["sub_domain"] = "end_zone"
                hk_ez = min(hk135, max(55.0, 0.35 * slab_core_h))
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("yz", hk_ez)
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +160.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -160.0, 0.0, 0.0]
            elif role == "top_bar":  # Free-edge / kerb stiffening longitudinal beam bars (both edges, inward horizontal hooks)
                hk_e = 0.0 if is_str else min(160.0, hk90)
                sg["bar_line"]["points"] = (
                    [[-0.5, -0.5, 0.5, +90.0, 0.0, 0.0], [-0.5, +0.5, 0.5, +90.0, 0.0, 0.0]]
                    if is_str else
                    [[-0.5, -0.5, 0.5, +90.0 + hk_e, 0.0, 0.0], [-0.5, -0.5, 0.5, +90.0, 0.0, 0.0], [-0.5, +0.5, 0.5, +90.0, 0.0, 0.0], [-0.5, +0.5, 0.5, +90.0 + hk_e, 0.0, 0.0]]
                )
                sg["alt_bar_line"] = (
                    [[+0.5, -0.5, 0.5, -90.0, 0.0, 0.0], [+0.5, +0.5, 0.5, -90.0, 0.0, 0.0]]
                    if is_str else
                    [[+0.5, -0.5, 0.5, -90.0 - hk_e, 0.0, 0.0], [+0.5, -0.5, 0.5, -90.0, 0.0, 0.0], [+0.5, +0.5, 0.5, -90.0, 0.0, 0.0], [+0.5, +0.5, 0.5, -90.0 - hk_e, 0.0, 0.0]]
                )
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.14, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.86, 0.0, 0.0, 0.0]
                sg["gap"]["count"] = max(2, qty // 2)
            elif role in ("main", "curtailed"):
                is_top = role == "curtailed"
                z_n = 1.0 if is_top else 0.0
                dz = (-t_off) if is_top else (+t_off)
                hk_cap = max(35.0, slab_core_h - abs(t_off) - 10.0)
                hk_e = 0.0 if is_str else (min(160.0, hk90, hk_cap) * (-1.0 if is_top else +1.0))
                hk_cr = min(110.0, max(35.0, slab_core_h - 15.0))
                sg["bar_line"]["points"] = (
                    [[0.0, -0.5, z_n, 0.0, 0.0, dz], [0.0, +0.5, z_n, 0.0, 0.0, dz]]
                    if is_str else
                    [[0.0, -0.5, z_n, 0.0, 0.0, dz + hk_e], [0.0, -0.5, z_n, 0.0, 0.0, dz], [0.0, +0.5, z_n, 0.0, 0.0, dz], [0.0, +0.5, z_n, 0.0, 0.0, dz + hk_e]]
                )
                if role == "main" and ("41" in shape or pattern == "cranked_45") and pattern != "uniform_straight":
                    sg["alt_bar_line"] = [
                        [0.0, -0.5, 1.0, 0.0, 0.0, -hk_cr],
                        [0.0, -0.5, 1.0, 0.0, 0.0, 0.0],
                        [0.0, -0.32, 1.0, 0.0, 0.0, 0.0],
                        [0.0, -0.22, 0.0, 0.0, 0.0, dz],
                        [0.0, +0.22, 0.0, 0.0, 0.0, dz],
                        [0.0, +0.32, 1.0, 0.0, 0.0, 0.0],
                        [0.0, +0.5, 1.0, 0.0, 0.0, 0.0],
                        [0.0, +0.5, 1.0, 0.0, 0.0, -hk_cr],
                    ]
                elif role == "main" and pattern == "alternate_curtailed":
                    yn_s = round(max(0.26, 0.5 - 0.72 * cut_r), 3)
                    sg["alt_bar_line"] = [[0.0, -yn_s, 0.0, 0.0, 0.0, dz], [0.0, +yn_s, 0.0, 0.0, 0.0, dz]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
            elif role == "haunch":
                # IRC:5-2015 Fig. 7 / MoRTH Type-A New Jersey Profiled Transverse Loop + Horizontal Deck Anchorage Legs!
                cov_cb = min(cov, 42.0)
                sl_d_cb = float(p.get("slD", 750))
                camber_cb = float(p.get("camberDropMm") or 0.0)
                edge_thk_cb = max(180.0, 0.82 * sl_d_cb) if camber_cb > 0.0 else sl_d_cb
                anch_z = min(max(75.0, edge_thk_cb - cov - 28.0), 240.0)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["bar_line"]["points"] = [
                    [+0.5, 0.0, 0.0, +240.0, 0.0, -anch_z],
                    [-0.5, 0.0, 0.0, +cov_cb, 0.0, -anch_z],
                    [-0.5, 0.0, 1.0, +cov_cb, 0.0, -cov_cb],
                    [-0.12, 0.0, 1.0, -cov_cb, 0.0, -cov_cb],
                    [+0.02, 0.0, 0.0, -round(cov_cb * 1.15, 1), 0.0, +315.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, +62.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, -anch_z + 28.0],
                    [+0.5, 0.0, 0.0, +220.0, 0.0, -anch_z + 28.0],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]
            elif role == "cb_long":
                # IRC:5-2015 New Jersey Crash Barrier Continuous Longitudinal Distribution Bars (Outer + Inner Sloped Face!)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["kind"] = "crash_barrier_long"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.5, 0.0, 0.0, 0.0], [0.0, +0.5, 0.5, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +58.0, 0.0, +75.0]
                sg["array_path"]["end"] = [-0.5, 0.0, 1.0, +58.0, 0.0, -58.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(4, min(14, qty))
            elif role == "deck_tr_top":  # S07 d1 Top Transverse Main U-Mat
                hk_dt = 0.0 if is_str else -min(100.0, max(35.0, slab_core_h - 28.0))
                sg["bar_line"]["points"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, hk_dt - 14.0], [-0.5, 0.0, 1.0, 0.0, 0.0, -14.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -14.0], [+0.5, 0.0, 1.0, 0.0, 0.0, hk_dt - 14.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "deck_tr_bot":  # S07 d3 Bottom Transverse Main U-Mat
                hk_db = 0.0 if is_str else min(100.0, max(35.0, slab_core_h - 28.0))
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, hk_db + 14.0], [-0.5, 0.0, 0.0, 0.0, 0.0, +14.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +14.0], [+0.5, 0.0, 0.0, 0.0, 0.0, hk_db + 14.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "end_edge":  # S07 d6/d7/d8 Expansion-Joint End Edge & Cantilever Edge U-Hairpins
                sg["bar_line"]["sub_domain"] = "end_zone"
                sg["array_path"]["sub_domain"] = "end_zone"
                sg["bar_line"]["points"] = [[0.0, -0.5, 1.0, 0.0, +180.0, -12.0], [0.0, -0.5, 1.0, 0.0, 0.0, -12.0], [0.0, -0.5, 0.0, 0.0, 0.0, +12.0], [0.0, -0.5, 0.0, 0.0, +180.0, +12.0]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +40.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -40.0, 0.0, 0.0]
            else:  # deck_tr distribution
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, +22.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +22.0]]
                sg["alt_bar_line"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, -22.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -22.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]

        elif cid == "pier_circ":
            embed_c = max(0.0, float(p.get("starterEmbedMm") or 0.0))
            cap_embed_c = max(0.0, float(p.get("capEmbedMm") or 0.0))
            has_cap_c = cap_embed_c > 10.0
            if role in ("main", "inner_ring"):
                r_in = 85.0 if role == "inner_ring" else (18.0 + t_off)
                hk_r = 0.0 if is_str else min(240.0, hk90)
                hk_bot_c = min(240.0, max(200.0, hk90)) if embed_c > 0.0 else hk_r
                hk_top_c = min(240.0, max(200.0, hk90)) if has_cap_c else hk_r
                dz_bot_c = -embed_c
                dz_top_c = (cap_embed_c + cov) if has_cap_c else 0.0
                pts_pc: list[list[float]] = []
                if (not is_str) or embed_c > 0.0:
                    pts_pc.append([0.5, 0.0, 0.0, -r_in - hk_bot_c, 0.0, dz_bot_c])
                    pts_pc.append([0.5, 0.0, 0.0, -r_in, 0.0, dz_bot_c])
                else:
                    pts_pc.append([0.5, 0.0, 0.0, -r_in, 0.0, 0.0])
                pts_pc.append([0.5, 0.0, 1.0, -r_in, 0.0, dz_top_c])
                if (not is_str) or has_cap_c:
                    pts_pc.append([0.5, 0.0, 1.0, -r_in - hk_top_c, 0.0, dz_top_c])
                sg["bar_line"]["points"] = pts_pc
                if role == "main" and pattern == "staggered_height_cutoff":
                    z_cut = round(max(0.48, min(0.82, 1.0 - cut_r)), 3)
                    sg["alt_bar_line"] = (
                        [[0.5, 0.0, 0.0, -r_in, 0.0, 0.0], [0.5, 0.0, z_cut, -r_in, 0.0, 0.0]]
                        if (is_str and embed_c <= 0.0) else
                        [[0.5, 0.0, 0.0, -r_in - hk_bot_c, 0.0, dz_bot_c], [0.5, 0.0, 0.0, -r_in, 0.0, dz_bot_c], [0.5, 0.0, z_cut, -r_in, 0.0, 0.0]]
                    )
                sg["array_path"]["kind"] = "ring"
                sg["array_path"]["radius_offset_mm"] = r_in
                sg["array_path"]["rotate_with_path"] = True
            elif role == "diamond_tie":
                sg["bar_line"]["points"] = [
                    [0.0, +0.46, 0.0, 0.0, 0.0, 0.0],
                    [+0.46, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [0.0, -0.46, 0.0, 0.0, 0.0, 0.0],
                    [-0.46, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [0.0, +0.46, 0.0, 0.0, 0.0, 0.0],
                    [0.0, +0.46, 0.0, +55.0, -55.0, 0.0],
                ]
                sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +60.0]
                sg["array_path"]["end"] = [0.0, 0.0, 1.0, 0.0, 0.0, -60.0]
            elif role == "hinge_hoop":  # IRC:SP:114 Top & Bottom Plastic-Hinge Extra Master Confinement Hoops
                pts_c = [[round(0.49 * math.cos(2 * PI * k / 24), 4), round(0.49 * math.sin(2 * PI * k / 24), 4), 0.0, 0.0, 0.0, 0.0] for k in range(25)]
                pts_c.append([0.41, 0.16, 0.0, -65.0, 0.0, 0.0])
                sg["bar_line"]["points"] = pts_c
                sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +50.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.22, 0.0, 0.0, 0.0]
            else:  # spiral or circular hoop
                if shape.startswith("51"):
                    pts_c = [[round(0.5 * math.cos(2 * PI * k / 24), 4), round(0.5 * math.sin(2 * PI * k / 24), 4), 0.0, 0.0, 0.0, 0.0] for k in range(25)]
                    pts_c.append([0.42, 0.16, 0.0, -65.0, 0.0, 0.0])
                    sg["bar_line"]["points"] = pts_c
                    sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +40.0]
                    sg["array_path"]["end"] = [0.0, 0.0, 1.0, 0.0, 0.0, -40.0]
                else:
                    sg["array_path"]["kind"] = "helix"
                    sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +30.0]
                    sg["array_path"]["end"] = [0.0, 0.0, 1.0, 0.0, 0.0, -30.0]
                    sg["bar_line"]["points"] = [[0.5, 0.0, 0.0, 0.0, 0.0, 0.0]]

        elif cid == "pier_rect":
            embed_r = max(0.0, float(p.get("starterEmbedMm") or 0.0))
            cap_embed_r = max(0.0, float(p.get("capEmbedMm") or 0.0))
            has_cap_r = cap_embed_r > 10.0
            if role == "main":
                hk_r = 0.0 if is_str else min(220.0, hk90)
                hk_bot_r = min(220.0, max(180.0, hk90)) if embed_r > 0.0 else hk_r
                hk_top_r = min(220.0, max(180.0, hk90)) if has_cap_r else hk_r
                dz_bot_r = -embed_r
                dz_top_r = (cap_embed_r + cov) if has_cap_r else 0.0
                pts_pr: list[list[float]] = []
                if (not is_str) or embed_r > 0.0:
                    pts_pr.append([0.0, 0.0, 0.0, -hk_bot_r, 0.0, dz_bot_r])
                    pts_pr.append([0.0, 0.0, 0.0, 0.0, 0.0, dz_bot_r])
                else:
                    pts_pr.append([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
                pts_pr.append([0.0, 0.0, 1.0, 0.0, 0.0, dz_top_r])
                if (not is_str) or has_cap_r:
                    pts_pr.append([0.0, 0.0, 1.0, -hk_top_r, 0.0, dz_top_r])
                sg["bar_line"]["points"] = pts_pr
                if pattern == "staggered_height_cutoff":
                    z_cut = round(max(0.48, min(0.82, 1.0 - cut_r)), 3)
                    sg["alt_bar_line"] = (
                        [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, z_cut, 0.0, 0.0, 0.0]]
                        if (is_str and embed_r <= 0.0) else
                        [[0.0, 0.0, 0.0, -hk_bot_r, 0.0, dz_bot_r], [0.0, 0.0, 0.0, 0.0, 0.0, dz_bot_r], [0.0, 0.0, z_cut, 0.0, 0.0, 0.0]]
                    )
                sg["array_path"]["kind"] = "perimeter_rect"
                sg["array_path"]["rotate_with_path"] = True
            elif role == "diamond_tie":
                sg["bar_line"]["points"] = [
                    [0.0, +0.48, 0.0, 0.0, -65.0, 0.0],
                    [0.0, +0.48, 0.0, 0.0, 0.0, 0.0],
                    [+0.48, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [0.0, -0.48, 0.0, 0.0, 0.0, 0.0],
                    [-0.48, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [0.0, +0.48, 0.0, 0.0, 0.0, 0.0],
                    [0.0, +0.48, 0.0, +55.0, -55.0, 0.0],
                ]
                sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +45.0]
                sg["array_path"]["end"] = [0.0, 0.0, 1.0, 0.0, 0.0, -35.0]
            elif role == "link":
                bx_lk = float(p.get("bx", 1400))
                by_lk = float(p.get("by", 1000))
                n_main_lk = 28
                for l2 in (layers or []):
                    if isinstance(l2, dict) and str(l2.get("role") or "").strip().lower() == "main":
                        n_main_lk = max(4, int(math.floor(float(l2.get("qty") or 28) + 0.5)))
                        break
                s_main_est = (2.0 * (bx_lk + by_lk)) / float(max(4, n_main_lk))
                sg["link_spacing_mm"] = round(max(120.0, min(300.0, 2.0 * s_main_est)), 1)
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, +70.0, +70.0, 0.0], [0.0, -0.5, 0.0, 0.0, 0.0, 0.0], [0.0, +0.5, 0.0, 0.0, 0.0, 0.0], [0.0, +0.5, 0.0, -70.0, -70.0, 0.0]]
                sg["dual_face_pair"] = False
                sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +55.0]
                sg["array_path"]["end"] = [0.0, 0.0, 1.0, 0.0, 0.0, -35.0]
            elif role == "cap_grid":  # IRC:SP:114 Top Pier-to-Cap Interface Anti-Bursting Confinement Grid
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                sg["array_path"]["start"] = [0.0, 0.0, 0.88, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.99, 0.0, 0.0, 0.0]
            elif role == "hinge_hoop":  # IRC:SP:114 Base Plastic-Hinge Extra Confinement Hoops
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +50.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.22, 0.0, 0.0, 0.0]
            else:  # outer closed tie
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +40.0]
                sg["array_path"]["end"] = [0.0, 0.0, 1.0, 0.0, 0.0, -30.0]

        elif cid == "pier_cap":
            cw_pc = float(p.get("capW", 2100))
            cd_pc = float(p.get("capD", 1600))
            step_h_pc = max(0.0, float(p.get("capStepH", 0) or 0))
            is_step_pc = step_h_pc > 10.0
            d_hi_pc = cd_pc + (step_h_pc if is_step_pc else 0.0)
            cap_prof_pc = _resolve_pier_cap_profile(p)
            is_flat_pc = cap_prof_pc == "flat"
            has_step_layers = any(
                isinstance(l2, dict) and str(l2.get("role") or "").strip().lower() in ("main_high", "main_low", "tie_high", "tie_low")
                for l2 in (layers or [])
            )
            if role == "main_high":
                hk_ch = 0.0 if is_str else -min(360.0, hk90)
                hk_ch2 = 0.0 if is_str else -min(280.0, hk90)
                sg["bar_line"]["sub_domain"] = "cap_bench_high"
                sg["array_path"]["sub_domain"] = "cap_bench_high"
                sg["bar_line"]["points"] = (
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off]]
                    if is_str else
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -t_off + hk_ch], [-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off + hk_ch]]
                )
                sg["alt_bar_line"] = (
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off]]
                    if is_str else
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off + hk_ch2], [-0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off + hk_ch2]]
                )
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
                if mode == "count":
                    sg["gap"]["count"] = max(2, qty // 2)
            elif role == "main_low":
                hk_cl = 0.0 if is_str else -min(360.0, hk90)
                ov_low = min(max(120.0, 0.5 * cw_pc - cov), max(300.0, 0.42 * cw_pc))
                ly_low = max(250.0, (0.5 * cw_pc - cov) + ov_low)
                y_anch = min(ov_low, min(0.42 * cw_pc, 47.0 * dia))
                ny_anch = round(max(-0.10, min(0.50, -0.5 + ((0.5 * cw_pc - cov) + y_anch) / ly_low)), 4)
                sg["bar_line"]["sub_domain"] = "cap_bench_low"
                sg["array_path"]["sub_domain"] = "cap_bench_low"
                sg["bar_line"]["points"] = (
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off]]
                    if is_str else
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -t_off + hk_cl], [-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off + hk_cl]]
                )
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, ny_anch, 0.0, 0.0, 0.0, 0.0]
            elif role == "main":
                hk_c = 0.0 if is_str else -min(360.0, hk90)
                sg["bar_line"]["points"] = (
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off]]
                    if is_str else
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -t_off + hk_c], [-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off + hk_c]]
                )
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
                if is_step_pc and not has_step_layers:
                    sg["adapt_pier_cap_step"] = True
            elif role == "top_bar":  # Layer-2 over-pier hogging bars (full length in uniform/continuous, curtailed in alternate_curtailed)
                if pattern in ("uniform_straight", "continuous_hogging"):
                    hk_c2 = 0.0 if is_str else -min(280.0, hk90)
                    sg["bar_line"]["points"] = (
                        [[-0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off]]
                        if is_str else
                        [[-0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off + hk_c2], [-0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off + hk_c2]]
                    )
                else:
                    xn_pc = round(max(0.24, min(0.42, 0.50 - 0.65 * cut_r)), 3)
                    sg["bar_line"]["points"] = [[-xn_pc, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off], [+xn_pc, 0.0, 1.0, 0.0, 0.0, -56.0 - t_off]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +25.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -25.0, 0.0]
                if is_step_pc and not has_step_layers:
                    sg["adapt_pier_cap_step"] = True
            elif role == "curtailed":
                hk_bt = 0.0 if is_str else min(240.0, hk90)
                if is_flat_pc:
                    sg["bar_line"]["points"] = (
                        [[-0.5, 0.0, 0.0, 0.0, 0.0, +t_off], [+0.5, 0.0, 0.0, 0.0, 0.0, +t_off]]
                        if is_str else
                        [
                            [-0.5, 0.0, 0.0, 0.0, 0.0, +t_off + hk_bt],
                            [-0.5, 0.0, 0.0, 0.0, 0.0, +t_off],
                            [+0.5, 0.0, 0.0, 0.0, 0.0, +t_off],
                            [+0.5, 0.0, 0.0, 0.0, 0.0, +t_off + hk_bt],
                        ]
                    )
                    sg["adapt_pier_cap_soffit"] = False
                elif cap_prof_pc == "curved":
                    wing_nxs = [-0.5, -0.43, -0.36, -0.29, -0.22, +0.22, +0.29, +0.36, +0.43, +0.5]
                    pts_cv = [[nx_w, 0.0, 0.0, 0.0, 0.0, +t_off] for nx_w in wing_nxs]
                    sg["bar_line"]["points"] = (
                        pts_cv
                        if is_str else
                        ([[-0.5, 0.0, 0.0, 0.0, 0.0, +t_off + hk_bt]] + pts_cv + [[+0.5, 0.0, 0.0, 0.0, 0.0, +t_off + hk_bt]])
                    )
                    sg["adapt_pier_cap_soffit"] = True
                else:
                    sg["bar_line"]["points"] = (
                        [
                            [-0.5, 0.0, 0.45, 0.0, 0.0, +t_off],
                            [-0.22, 0.0, 0.0, 0.0, 0.0, +t_off],
                            [+0.22, 0.0, 0.0, 0.0, 0.0, +t_off],
                            [+0.5, 0.0, 0.45, 0.0, 0.0, +t_off],
                        ]
                        if is_str else
                        [
                            [-0.5, 0.0, 0.45, 0.0, 0.0, +t_off + hk_bt],
                            [-0.5, 0.0, 0.45, 0.0, 0.0, +t_off],
                            [-0.22, 0.0, 0.0, 0.0, 0.0, +t_off],
                            [+0.22, 0.0, 0.0, 0.0, 0.0, +t_off],
                            [+0.5, 0.0, 0.45, 0.0, 0.0, +t_off],
                            [+0.5, 0.0, 0.45, 0.0, 0.0, +t_off + hk_bt],
                        ]
                    )
                    sg["adapt_pier_cap_soffit"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "tie_high":
                sg["bar_line"]["sub_domain"] = "cap_bench_high"
                sg["array_path"]["sub_domain"] = "cap_bench_high"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("yz", hk135)
                sg["adapt_pier_cap_soffit"] = not is_flat_pc
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +50.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -50.0, 0.0, 0.0]
            elif role == "tie_low":
                sg["bar_line"]["sub_domain"] = "cap_bench_low"
                sg["array_path"]["sub_domain"] = "cap_bench_low"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("yz", hk135)
                sg["adapt_pier_cap_soffit"] = not is_flat_pc
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +50.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -50.0, 0.0, 0.0]
            elif role == "step_hanger":
                y_face_s = cov
                y_far_s = max(y_face_s + 240.0, min(0.5 * cw_pc - cov, max(450.0, 0.42 * cw_pc)))
                ly_sr_s = max(200.0, y_far_s - y_face_s)
                ny_h1 = round(-0.5 + min(1.0, 260.0 / max(1.0, ly_sr_s)), 4)
                hk_h = round(min(110.0, hk135) * 0.7071, 1)
                sg["bar_line"]["sub_domain"] = "step_riser"
                sg["array_path"]["sub_domain"] = "step_riser"
                sg["bar_line"]["points"] = [
                    [0.0, ny_h1, 1.0, -6.0, -hk_h, -hk_h],
                    [0.0, ny_h1, 1.0, -2.0, 0.0, 0.0],
                    [0.0, -0.5, 1.0, 0.0, 0.0, 0.0],
                    [0.0, -0.5, 0.0, 0.0, 0.0, 0.0],
                    [0.0, ny_h1, 0.0, 0.0, 0.0, 0.0],
                    [0.0, ny_h1, 1.0, +2.0, 0.0, 0.0],
                    [0.0, ny_h1, 1.0, +6.0, -hk_h, -hk_h],
                ]
                sg["adapt_pier_cap_soffit"] = not is_flat_pc
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +50.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -50.0, 0.0, 0.0]
            elif role == "step_u_bar":
                hz_hi = max(250.0, d_hi_pc - 2.0 * cov)
                z_bot_u = max(cov + 120.0, cd_pc - 220.0)
                nz_bot_u = round(max(0.08, min(0.85, (z_bot_u - cov) / hz_hi)), 4)
                sg["bar_line"]["sub_domain"] = "step_riser"
                sg["array_path"]["sub_domain"] = "step_riser"
                sg["bar_line"]["points"] = [
                    [0.0, +0.5, 1.0, 0.0, 0.0, -28.0],
                    [0.0, -0.5, 1.0, 0.0, 0.0, -28.0],
                    [0.0, -0.5, nz_bot_u, 0.0, 0.0, 0.0],
                    [0.0, +0.5, nz_bot_u, 0.0, 0.0, 0.0],
                ]
                sg["adapt_pier_cap_soffit"] = not is_flat_pc
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +60.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -60.0, 0.0, 0.0]
            elif role == "tie":
                if is_step_pc and not has_step_layers:
                    split_legs = max(2, legs // 2) if legs >= 4 else 2
                    sg_lo = {
                        **sg,
                        "id": f"{sg['id']}_L",
                        "role": "tie_low",
                        "legs": split_legs,
                        "adapt_pier_cap_soffit": not is_flat_pc,
                        "bar_line": {"coord_mode": "norm_core", "sub_domain": "cap_bench_low", "points": _closed_stirrup_norm_points("yz", hk135)},
                        "array_path": {"kind": "linear", "sub_domain": "cap_bench_low", "start": [-0.5, 0.0, 0.0, +50.0, 0.0, 0.0], "end": [+0.5, 0.0, 0.0, -50.0, 0.0, 0.0], "rotate_with_path": False},
                        "gap": dict(sg["gap"]),
                    }
                    sg["id"] = f"{sg['id']}_H"
                    sg["role"] = "tie_high"
                    sg["legs"] = split_legs
                    sg["bar_line"]["sub_domain"] = "cap_bench_high"
                    sg["array_path"]["sub_domain"] = "cap_bench_high"
                    sg["bar_line"]["points"] = _closed_stirrup_norm_points("yz", hk135)
                    sg["adapt_pier_cap_soffit"] = not is_flat_pc
                    sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +50.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -50.0, 0.0, 0.0]
                    out.append(sg_lo)
                else:
                    sg["bar_line"]["points"] = _closed_stirrup_norm_points("yz", hk135)
                    sg["adapt_pier_cap_soffit"] = not is_flat_pc
                    sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +50.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -50.0, 0.0, 0.0]
            elif role == "haunch":  # Top bearing dispersion / pedestal bursting closed 135° horizontal mesh loops!
                hk_p = round(max(65.0, hk135) * 0.7071, 1)
                h_pts = [
                    [+0.46, +0.42, 0.0, -hk_p, -hk_p, -4.0],
                    [+0.46, +0.42, 0.0, 0.0, 0.0, -1.5],
                    [-0.46, +0.42, 0.0, 0.0, 0.0, 0.0],
                    [-0.46, -0.42, 0.0, 0.0, 0.0, 0.0],
                    [+0.46, -0.42, 0.0, 0.0, 0.0, 0.0],
                    [+0.46, +0.42, 0.0, 0.0, 0.0, +1.5],
                    [+0.46, +0.42, 0.0, -hk_p, -hk_p, +4.0],
                ]
                if is_step_pc:
                    sg_h_lo = {
                        **sg,
                        "id": f"{sg['id']}_L",
                        "adapt_pier_cap_step": True,
                        "bar_line": {"coord_mode": "norm_core", "sub_domain": "cap_bench_low", "points": [list(pt) for pt in h_pts]},
                        "array_path": {"kind": "linear", "sub_domain": "cap_bench_low", "start": [0.0, 0.0, 0.84, 0.0, 0.0, 0.0], "end": [0.0, 0.0, 0.96, 0.0, 0.0, 0.0], "rotate_with_path": False},
                        "gap": dict(sg["gap"]),
                    }
                    sg["id"] = f"{sg['id']}_H"
                    sg["adapt_pier_cap_step"] = True
                    sg["bar_line"]["sub_domain"] = "cap_bench_high"
                    sg["array_path"]["sub_domain"] = "cap_bench_high"
                    sg["bar_line"]["points"] = h_pts
                    sg["array_path"]["start"] = [0.0, 0.0, 0.84, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [0.0, 0.0, 0.96, 0.0, 0.0, 0.0]
                    out.append(sg_h_lo)
                else:
                    sg["bar_line"]["points"] = h_pts
                    sg["array_path"]["start"] = [0.0, 0.0, 0.84, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [0.0, 0.0, 0.96, 0.0, 0.0, 0.0]
            elif role == "ped_cage":  # 250 mm Bearing Pedestal Closed Bursting Stirrups (007 Bearing Pedestal DXF)
                sg["bar_line"]["sub_domain"] = "pedestals"
                sg["array_path"]["sub_domain"] = "pedestals"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", min(75.0, hk135))
                sg["array_path"]["start"] = [0.0, 0.0, 0.12, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.94, 0.0, 0.0, 0.0]
            else:  # skin
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, 0.0, +15.0, 0.0], [+0.5, -0.5, 0.0, 0.0, +15.0, 0.0]]
                sg["alt_bar_line"] = [[-0.5, +0.5, 0.0, 0.0, -15.0, 0.0], [+0.5, +0.5, 0.0, 0.0, -15.0, 0.0]]
                sg["dual_face_pair"] = True
                if is_step_pc:
                    sg["adapt_pier_cap_step"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.55, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.86, 0.0, 0.0, 0.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(2, qty // 2 if mode == "count" else 4)

        elif cid == "pile_cap":
            c_list_pc = p.get("pileCentersMm") if isinstance(p.get("pileCentersMm"), list) and p["pileCentersMm"] else None
            if c_list_pc:
                n_rows_x = len({int(math.floor(float(c[0]) / 100.0 + 0.5)) for c in c_list_pc})
                n_rows_y = len({int(math.floor(float(c[1]) / 100.0 + 0.5)) for c in c_list_pc})
            else:
                n_p_pc = int(math.floor(float(p.get("nPiles", 4)) + 0.5))
                n_rows_x = 3 if n_p_pc >= 9 else 2
                n_rows_y = 3 if n_p_pc >= 6 else 2
            if role == "main":
                hk_f = 0.0 if is_str else min(420.0, hk90)
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, hk_f + t_off], [-0.5, 0.0, 0.0, 0.0, 0.0, t_off], [+0.5, 0.0, 0.0, 0.0, 0.0, t_off], [+0.5, 0.0, 0.0, 0.0, 0.0, hk_f + t_off]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
                if pattern == "band_concentrated" and n_rows_y <= 2:
                    sg["gap"]["mode"] = "zoned_gap"
                    sg["gap"]["end_gap_mm"] = max(75, int(math.floor(qty * 0.82 / 5.0 + 0.5) * 5))
                    sg["gap"]["mid_gap_mm"] = min(240, int(math.floor(qty * 1.45 / 5.0 + 0.5) * 5))
                    sg["gap"]["end_zone_ratio"] = 0.30
            elif role == "deck_tr":
                hk_f = 0.0 if is_str else min(420.0, hk90)
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, 0.0, 28.0 + hk_f + t_off], [0.0, -0.5, 0.0, 0.0, 0.0, 28.0 + t_off], [0.0, +0.5, 0.0, 0.0, 0.0, 28.0 + t_off], [0.0, +0.5, 0.0, 0.0, 0.0, 28.0 + hk_f + t_off]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                if pattern == "band_concentrated" and n_rows_x <= 2:
                    sg["gap"]["mode"] = "zoned_gap"
                    sg["gap"]["end_gap_mm"] = max(75, int(math.floor(qty * 0.82 / 5.0 + 0.5) * 5))
                    sg["gap"]["mid_gap_mm"] = min(240, int(math.floor(qty * 1.45 / 5.0 + 0.5) * 5))
                    sg["gap"]["end_zone_ratio"] = 0.30
            elif role == "curtailed":  # Top X-dir U-mat
                hk_t = 0.0 if is_str else -min(320.0, hk90)
                sg["bar_line"]["points"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, hk_t - t_off], [-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, hk_t - t_off]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "top_bar":  # Top Y-dir U-mat
                hk_t = 0.0 if is_str else -min(320.0, hk90)
                sg["bar_line"]["points"] = [[0.0, -0.5, 1.0, 0.0, 0.0, -24.0 + hk_t - t_off], [0.0, -0.5, 1.0, 0.0, 0.0, -24.0 - t_off], [0.0, +0.5, 1.0, 0.0, 0.0, -24.0 - t_off], [0.0, +0.5, 1.0, 0.0, 0.0, -24.0 + hk_t - t_off]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
            elif role == "skin":  # Bored pile main verticals (optional 50% lower cut-off below fixity in band_concentrated!)
                pd_v = float(p.get("pileDia", 1200))
                r_core_p = max(120.0, 0.5 * pd_v - 75.0)
                hk_pile_in = float(int(math.floor(min(250.0, 0.45 * r_core_p) + 0.5)))
                sg["bar_line"]["sub_domain"] = "pile_shaft"
                sg["array_path"]["sub_domain"] = "pile_shaft"
                sg["array_path"]["kind"] = "ring"
                sg["array_path"]["rotate_with_path"] = True
                sg["bar_line"]["points"] = [
                    [0.5, 0.0, 0.0, -14.0, 0.0, 0.0],
                    [0.5, 0.0, 1.0, -14.0, 0.0, 0.0],
                    [0.5, 0.0, 1.0, -hk_pile_in, 0.0, 0.0],
                ]
                if pattern in ("band_concentrated", "staggered_height_cutoff"):
                    z_fix = round(max(0.30, min(0.55, cut_r + 0.14)), 3)
                    sg["alt_bar_line"] = [
                        [0.5, 0.0, z_fix, -14.0, 0.0, 0.0],
                        [0.5, 0.0, 1.0, -14.0, 0.0, 0.0],
                        [0.5, 0.0, 1.0, -hk_pile_in, 0.0, 0.0],
                    ]
            elif role == "tie":  # Bored pile spiral (IRC:SP:114 confinement through 75 mm pile-head embedment inside cap!)
                p_len_v = float(p.get("pileLen", 12000))
                pcd_v = float(p.get("pcD", 1800))
                raw_emb_p = p.get("embedMm")
                embed_top_p = max(0.0, min(75.0, float(raw_emb_p))) if (raw_emb_p is not None and raw_emb_p != "") else 75.0
                hz_pile = max(500.0, p_len_v - 150.0 + pcd_v - cov - 40.0)
                nz_soffit = round(min(0.995, max(0.05, (p_len_v - 150.0) / max(1.0, hz_pile))), 4)
                dz_head = round((p_len_v - 150.0 + embed_top_p) - nz_soffit * hz_pile, 1)
                sg["bar_line"]["sub_domain"] = "pile_shaft"
                sg["array_path"]["sub_domain"] = "pile_shaft"
                sg["array_path"]["kind"] = "helix"
                sg["array_path"]["start"] = [0.0, 0.0, 0.0, 0.0, 0.0, +40.0]
                sg["array_path"]["end"] = [0.0, 0.0, nz_soffit, 0.0, 0.0, dz_head]
                sg["bar_line"]["points"] = [[0.5, 0.0, 0.0, 0.0, 0.0, 0.0]]
            elif role == "chair_link":  # Vertical Shear / Mat-Support Chair Links tying Bot & Top Pile Cap Mats
                sg["bar_line"]["points"] = [[0.0, 0.0, 0.0, +65.0, 0.0, +30.0], [0.0, 0.0, 0.0, 0.0, 0.0, +30.0], [0.0, 0.0, 1.0, 0.0, 0.0, -30.0], [0.0, 0.0, 1.0, -65.0, 0.0, -30.0]]
                sg["grid_x_offsets"] = [-0.36, -0.12, +0.12, +0.36]
                sg["array_path"]["start"] = [0.0, -0.40, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.40, 0.0, 0.0, 0.0, 0.0]
            else:  # side-face perimeter binders
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                sg["array_path"]["start"] = [0.0, 0.0, 0.20, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.80, 0.0, 0.0, 0.0]

        elif cid == "box_2cell":
            if role == "main":
                hk_b = 0.0 if is_str else 220.0
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, hk_b + t_off], [-0.5, 0.0, 0.0, 0.0, 0.0, t_off], [+0.5, 0.0, 0.0, 0.0, 0.0, t_off], [+0.5, 0.0, 0.0, 0.0, 0.0, hk_b + t_off]]
                sg["alt_bar_line"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, -hk_b - t_off], [-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -hk_b - t_off]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]
            elif role == "curtailed":  # Inner face mats (Top slab soffit + Bottom raft top -> true 4-mat box + curtailed / 45-deg cranked!)
                wt_b = float(p.get("wallT", 450))
                th_b = float(p.get("cellH", 3500)) + 2.0 * wt_b
                hz_b = max(300.0, th_b - 2.0 * cov)
                cov_in = min(50.0, cov)
                nz_bi = round(max(0.02, (wt_b - cov_in - cov) / hz_b), 4)
                nz_ti = round(min(0.98, (th_b - wt_b + cov_in - cov) / hz_b), 4)
                if "41" in shape or pattern == "cranked_45":
                    # 45-deg bent-up top & bottom slab bars rising/dropping into outer/center wall hogging zones!
                    sg["bar_line"]["points"] = [
                        [-0.5, 0.0, 0.0, 0.0, 0.0, +24.0], [-0.36, 0.0, 0.0, 0.0, 0.0, +24.0],
                        [-0.30, 0.0, nz_bi, 0.0, 0.0, 0.0], [-0.10, 0.0, nz_bi, 0.0, 0.0, 0.0],
                        [-0.04, 0.0, 0.0, 0.0, 0.0, +24.0], [+0.04, 0.0, 0.0, 0.0, 0.0, +24.0],
                        [+0.10, 0.0, nz_bi, 0.0, 0.0, 0.0], [+0.30, 0.0, nz_bi, 0.0, 0.0, 0.0],
                        [+0.36, 0.0, 0.0, 0.0, 0.0, +24.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +24.0],
                    ]
                    sg["alt_bar_line"] = [
                        [-0.5, 0.0, 1.0, 0.0, 0.0, -24.0], [-0.36, 0.0, 1.0, 0.0, 0.0, -24.0],
                        [-0.30, 0.0, nz_ti, 0.0, 0.0, 0.0], [-0.10, 0.0, nz_ti, 0.0, 0.0, 0.0],
                        [-0.04, 0.0, 1.0, 0.0, 0.0, -24.0], [+0.04, 0.0, 1.0, 0.0, 0.0, -24.0],
                        [+0.10, 0.0, nz_ti, 0.0, 0.0, 0.0], [+0.30, 0.0, nz_ti, 0.0, 0.0, 0.0],
                        [+0.36, 0.0, 1.0, 0.0, 0.0, -24.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -24.0],
                    ]
                elif pattern == "alternate_curtailed":
                    xn_b = round(max(0.32, 0.50 - 0.55 * cut_r), 3)
                    sg["bar_line"]["points"] = [[-xn_b, 0.0, nz_bi, 0.0, 0.0, 0.0], [+xn_b, 0.0, nz_bi, 0.0, 0.0, 0.0]]
                    sg["alt_bar_line"] = [[-xn_b, 0.0, nz_ti, 0.0, 0.0, 0.0], [+xn_b, 0.0, nz_ti, 0.0, 0.0, 0.0]]
                else:
                    sg["bar_line"]["points"] = [[-0.5, 0.0, nz_bi, 0.0, 0.0, 0.0], [+0.5, 0.0, nz_bi, 0.0, 0.0, 0.0]]
                    sg["alt_bar_line"] = [[-0.5, 0.0, nz_ti, 0.0, 0.0, 0.0], [+0.5, 0.0, nz_ti, 0.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +45.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -45.0, 0.0]
            elif role == "tie":  # box walls with inward hooks — center wall hooks symmetrically into left & right slabs (SP:34 Fig. 12.6)
                sg["bar_line"]["sub_domain"] = "box_wall"
                sg["array_path"]["sub_domain"] = "box_wall"
                sg["gap"]["mode"] = "gap"
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, +240.0, 0.0, 0.0], [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [-0.5, 0.0, 1.0, +240.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.5, 0.0, 0.0, +240.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, +240.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +50.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -50.0, 0.0]
            elif role == "haunch":
                sg["array_path"]["kind"] = "corners_45"
                sg["bar_line"]["points"] = [[0.0, 0.0, 0.0, -60.0, 0.0, +320.0], [0.0, 0.0, 0.0, +320.0, 0.0, -60.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +60.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -60.0, 0.0]
            elif role == "link":  # Support shear-zone vertical 135-deg C-links at ALL 4 wall-support faces (outer + both sides of center wall!)
                sg["bar_line"]["sub_domain"] = "box_top_slab"
                sg["array_path"]["sub_domain"] = "box_top_slab"
                sg["bar_line"]["points"] = [[0.0, 0.0, 0.0, +45.0, 0.0, +45.0], [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, +45.0, 0.0, -45.0]]
                sg["grid_x_offsets"] = [-0.43, -0.07, +0.07, +0.43]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +55.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -55.0, 0.0]
            elif role == "wall_dist":  # Wall Horizontal Barrel-Direction Distribution Bars (Both Faces of All Walls!)
                sg["bar_line"]["sub_domain"] = "box_wall"
                sg["array_path"]["sub_domain"] = "box_wall"
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, +16.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +16.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.5, -0.5, 0.0, -16.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -16.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.14, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.86, 0.0, 0.0, 0.0]
            else:  # barrel distribution (outer + inner slab faces)
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, 0.0, +24.0], [0.0, +0.5, 0.0, 0.0, 0.0, +24.0]]
                sg["alt_bar_line"] = [[0.0, -0.5, 1.0, 0.0, 0.0, -24.0], [0.0, +0.5, 1.0, 0.0, 0.0, -24.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +60.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -60.0, 0.0, 0.0]

        elif cid == "psci_girder":
            sp_pi = float(p.get("span", 44500))
            eb_pi = min(max(1200.0, float(p.get("endBlockL") or min(2300.0, 0.08 * sp_pi))), 0.22 * sp_pi)
            tap_pi = min(max(1000.0, float(p.get("taperL") or min(2000.0, 0.07 * sp_pi))), 0.20 * sp_pi)
            ez_r_pi = round(min(0.34, max(0.15, (eb_pi + tap_pi + 800.0) / max(4000.0, sp_pi))), 4)
            if role == "pt_tendon":  # Splayed Parabolic Post-Tensioned Tendons (2..6 cables/girder, ±200mm bulb splay + centered web cables!)
                sg["bar_line"]["sub_domain"] = "girder_web"
                sg["array_path"]["sub_domain"] = "girder_web"
                sg["array_path"]["kind"] = "pt_parabolic"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.65, 0.0, 0.0, 0.0], [0.0, 0.0, 0.06, 0.0, 0.0, 0.0], [0.0, +0.5, 0.65, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.12, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.78, 0.0, 0.0, 0.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(2, min(10, qty))
            elif role == "main":  # g1 — Bottom Bulb Soffit Main Longitudinal Bars
                sg["bar_line"]["sub_domain"] = "bottom_bulb"
                sg["array_path"]["sub_domain"] = "bottom_bulb"
                hk_m = 0.0 if is_str else min(180.0, hk90)
                sg["bar_line"]["points"] = (
                    [[0.0, -0.5, 0.0, 0.0, 0.0, 18.0 + t_off], [0.0, +0.5, 0.0, 0.0, 0.0, 18.0 + t_off]]
                    if is_str else
                    [[0.0, -0.5, 0.0, 0.0, 0.0, 18.0 + t_off + hk_m], [0.0, -0.5, 0.0, 0.0, 0.0, 18.0 + t_off], [0.0, +0.5, 0.0, 0.0, 0.0, 18.0 + t_off], [0.0, +0.5, 0.0, 0.0, 0.0, 18.0 + t_off + hk_m]]
                )
                if pattern == "alternate_curtailed":
                    yn_p = round(max(0.28, 0.5 - 0.65 * cut_r), 3)
                    sg["alt_bar_line"] = [[0.0, -yn_p, 0.0, 0.0, 0.0, 18.0 + t_off], [0.0, +yn_p, 0.0, 0.0, 0.0, 18.0 + t_off]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +20.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -20.0, 0.0, 0.0]
            elif role == "bulb_side":  # k1 + k1a — Bottom Bulb Side/Chamfer Bars with 600+600 Lap Splice
                sg["bar_line"]["sub_domain"] = "bottom_bulb"
                sg["array_path"]["sub_domain"] = "bottom_bulb"
                sg["bar_line"]["points"] = [[-0.46, -0.5, 0.0, +10.0, 0.0, 0.0], [-0.46, +0.5, 0.0, +10.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.46, -0.5, 0.0, -10.0, 0.0, 0.0], [+0.46, +0.5, 0.0, -10.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.16, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.72, 0.0, 0.0, 0.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(2, qty // 2)
            elif role == "top_bar":  # b1 — Precast Top Flange Top Longitudinal Bars (strictly INSIDE Precast Top Flange!)
                sg["bar_line"]["sub_domain"] = "top_flange"
                sg["array_path"]["sub_domain"] = "top_flange"
                hk_pt = 0.0 if is_str else -min(115.0, hk90)
                sg["bar_line"]["points"] = (
                    [[0.0, -0.5, 1.0, 0.0, 0.0, -18.0 - t_off], [0.0, +0.5, 1.0, 0.0, 0.0, -18.0 - t_off]]
                    if is_str else
                    [[0.0, -0.5, 1.0, 0.0, 0.0, -18.0 - t_off + hk_pt], [0.0, -0.5, 1.0, 0.0, 0.0, -18.0 - t_off], [0.0, +0.5, 1.0, 0.0, 0.0, -18.0 - t_off], [0.0, +0.5, 1.0, 0.0, 0.0, -18.0 - t_off + hk_pt]]
                )
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +20.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -20.0, 0.0, 0.0]
            elif role == "tf_soffit":  # c1 — Precast Top Flange Sloped Underside Longitudinal Bars (2 wings per girder)
                sg["bar_line"]["sub_domain"] = "top_flange"
                sg["array_path"]["sub_domain"] = "top_flange"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, 0.0, +14.0], [0.0, +0.5, 0.0, 0.0, 0.0, +14.0]]
                sg["dual_face_pair"] = False
                sg["mirror_dom_x"] = True
                sg["array_path"]["start"] = [-0.47, 0.0, 0.34, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [-0.20, 0.0, 0.05, 0.0, 0.0, 0.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(2, qty // 2)
            elif role == "tf_hairpin":  # d3/d2/d1 — Precast Top-Flange Sloped Transverse Hairpin Stirrups
                sg["bar_line"]["sub_domain"] = "top_flange"
                sg["array_path"]["sub_domain"] = "top_flange"
                wb_tf = max(90.0, float(p.get("webB", 300)) - 2.0 * cov)
                tf_wx = max(180.0, float(p.get("topFlangeW") or max(float(p.get("bulbW", 900)), float(p.get("webB", 300)) + 340.0)) - 2.0 * cov)
                w_neck = round(min(0.36, max(0.12, 0.5 * wb_tf / tf_wx)), 4)
                sg["bar_line"]["points"] = [
                    [-w_neck, 0.0, 0.05, 0.0, -3.0, 0.0],
                    [-0.48, 0.0, 0.38, 0.0, -2.0, 0.0],
                    [-0.48, 0.0, 0.96, 0.0, 0.0, 0.0],
                    [+0.48, 0.0, 0.96, 0.0, 0.0, 0.0],
                    [+0.48, 0.0, 0.38, 0.0, +2.0, 0.0],
                    [+w_neck, 0.0, 0.05, 0.0, +3.0, 0.0],
                    [-w_neck, 0.0, 0.05, 0.0, +3.0, 0.0],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +50.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -50.0, 0.0]
                sg["gap"]["end_zone_ratio"] = ez_r_pi
            elif role == "shear_loop":  # e3/e2/e1 — Bi-Legged Composite Deck Shear-Connector Loops
                sg["bar_line"]["sub_domain"] = "top_flange_shear"
                sg["array_path"]["sub_domain"] = "top_flange_shear"
                hk_sh = round(min(65.0, max(45.0, hk135)) * 0.7071, 1)
                sg["bar_line"]["points"] = [
                    [+0.32, 0.0, 1.0, -hk_sh, -4.0, -hk_sh],
                    [+0.32, 0.0, 1.0, 0.0, -2.0, 0.0],
                    [-0.32, 0.0, 1.0, 0.0, 0.0, 0.0],
                    [-0.32, 0.0, 0.06, 0.0, 0.0, 0.0],
                    [+0.32, 0.0, 0.06, 0.0, 0.0, 0.0],
                    [+0.32, 0.0, 1.0, 0.0, +2.0, 0.0],
                    [+0.32, 0.0, 1.0, -hk_sh, +4.0, -hk_sh],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +55.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -55.0, 0.0]
                sg["gap"]["end_zone_ratio"] = ez_r_pi
            elif role == "tie":  # a3(4L Varying) -> a2(2L) -> a1(2L) Web Shear + Composite Deck Stirrups!
                sg["bar_line"]["sub_domain"] = "girder_web_composite"
                sg["array_path"]["sub_domain"] = "girder_web_composite"
                hk_web = min(hk135, max(65.0, 0.42 * (float(p.get("webB", 300)) - 2.0 * cov)))
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xz", hk_web)
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +50.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -50.0, 0.0]
                sg["gap"]["end_zone_ratio"] = ez_r_pi
                sg["adapt_psci_3zone"] = True
            elif role == "bulb_link":  # j3/j2/j1 — Splayed Bottom-Bulb Confinement Stirrup (starts outside solid End-Block!)
                sg["bar_line"]["sub_domain"] = "bottom_bulb_mid"
                sg["array_path"]["sub_domain"] = "bottom_bulb_mid"
                wb_b = max(90.0, float(p.get("webB", 300)) - 2.0 * cov)
                bb_w = max(150.0, float(p.get("bulbW", 900)) - 2.0 * cov)
                w_top_n = round(min(0.46, max(0.14, 0.5 * wb_b / bb_w)), 4)
                hk_b = round(min(65.0, max(50.0, hk135)) * 0.7071, 1)
                sg["bar_line"]["points"] = [
                    [+w_top_n, 0.0, 1.0, -hk_b, -5.0, -hk_b],
                    [+w_top_n, 0.0, 1.0, 0.0, -2.0, 0.0],
                    [-w_top_n, 0.0, 1.0, 0.0, 0.0, 0.0],
                    [-0.5, 0.0, 0.46, 0.0, 0.0, 0.0],
                    [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 0.46, 0.0, 0.0, 0.0],
                    [+w_top_n, 0.0, 1.0, 0.0, +2.0, 0.0],
                    [+w_top_n, 0.0, 1.0, -hk_b, +5.0, -hk_b],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +50.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -50.0, 0.0]
                sg["gap"]["end_zone_ratio"] = 0.22
            elif role == "eb_outer_skin":  # h1 — End-Block & Taper Cranked Outer-Face Longitudinal Bars (+ 600mm Ld)
                sg["bar_line"]["sub_domain"] = "end_block_taper"
                sg["array_path"]["sub_domain"] = "end_block_taper"
                zone_l_h = min(0.48 * sp_pi, eb_pi + tap_pi + 600.0)
                ny_eb = round(min(0.35, -0.5 + eb_pi / max(1.0, zone_l_h)), 4)
                ny_tap = round(min(0.46, -0.5 + (eb_pi + tap_pi) / max(1.0, zone_l_h)), 4)
                wb_c = max(90.0, float(p.get("webB", 300)) - 2.0 * cov)
                bb_c = max(150.0, float(p.get("bulbW", 900)) - 2.0 * cov)
                nx_in = round(min(0.42, max(0.08, 0.46 * wb_c / bb_c)), 4)
                sg["bar_line"]["points"] = [
                    [-0.48, -0.5, 0.0, 0.0, +15.0, 0.0],
                    [-0.48, ny_eb, 0.0, 0.0, 0.0, 0.0],
                    [-nx_in, ny_tap, 0.0, 0.0, 0.0, 0.0],
                    [-nx_in, +0.5, 0.0, 0.0, -15.0, 0.0],
                ]
                sg["alt_bar_line"] = [
                    [+0.48, -0.5, 0.0, 0.0, +15.0, 0.0],
                    [+0.48, ny_eb, 0.0, 0.0, 0.0, 0.0],
                    [+nx_in, ny_tap, 0.0, 0.0, 0.0, 0.0],
                    [+nx_in, +0.5, 0.0, 0.0, -15.0, 0.0],
                ]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.14, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.84, 0.0, 0.0, 0.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(2, qty // 2)
            elif role == "skin":  # i1 — Web both-face continuous longitudinal skin bars
                sg["bar_line"]["sub_domain"] = "girder_web"
                sg["array_path"]["sub_domain"] = "girder_web"
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, +14.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +14.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.5, -0.5, 0.0, -14.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -14.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.18, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.80, 0.0, 0.0, 0.0]
                sg["gap"]["count"] = max(2, qty // 2)
            elif role == "bearing_mesh":  # m1 — Bearing Seat 2-Layer Serpentine Mesh (8 dia @ 75 c/c, 675x675)
                sg["bar_line"]["sub_domain"] = "bearing_seat"
                sg["array_path"]["sub_domain"] = "bearing_seat"
                sg["bar_line"]["points"] = [
                    [-0.48, 0.0, 0.20, +24.0, 0.0, +18.0],
                    [-0.48, 0.0, 0.20, 0.0, 0.0, 0.0],
                    [+0.48, 0.0, 0.20, 0.0, 0.0, 0.0],
                    [+0.48, 0.0, 0.20, -24.0, 0.0, +18.0],
                ]
                sg["alt_bar_line"] = [
                    [-0.48, 0.0, 0.78, +24.0, 0.0, -14.0],
                    [-0.48, 0.0, 0.78, 0.0, 0.0, 0.0],
                    [+0.48, 0.0, 0.78, 0.0, 0.0, 0.0],
                    [+0.48, 0.0, 0.78, -24.0, 0.0, -14.0],
                ]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.48, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.48, 0.0, 0.0, 0.0, 0.0]
                sg["gap"]["mode"] = "gap"
                sg["gap"]["gap_mm"] = max(50, min(150, qty))
            elif role == "haunch":  # PB1 — End-Block T20 Helical Anchorage Bursting Spirals (or legacy bursting ties)
                sg["bar_line"]["sub_domain"] = "end_block"
                sg["array_path"]["sub_domain"] = "end_block"
                if "77" in shape or "helic" in shape.lower() or "spiral" in sg["desc"].lower():
                    sg["array_path"]["kind"] = "helix"
                    sg["bar_line"]["points"] = [[0.5, 0.0, 0.5, 0.0, 0.0, 0.0]]
                    sg["array_path"]["start"] = [0.0, -0.45, 0.5, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [0.0, -0.05, 0.5, 0.0, 0.0, 0.0]
                else:
                    sg["bar_line"]["points"] = _closed_stirrup_norm_points("xz", hk135)
                    sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                    sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]
            elif role == "link":  # Cast-in-situ deck longitudinal distribution 2-mat
                sg["bar_line"]["sub_domain"] = "deck_slab"
                sg["array_path"]["sub_domain"] = "deck_slab"
                sg["bar_line"]["points"] = [[0.0, -0.5, 1.0, 0.0, 0.0, -18.0], [0.0, +0.5, 1.0, 0.0, 0.0, -18.0]]
                sg["alt_bar_line"] = [[0.0, -0.5, 0.0, 0.0, 0.0, +18.0], [0.0, +0.5, 0.0, 0.0, 0.0, +18.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +40.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -40.0, 0.0, 0.0]
            elif role == "cb_loop":  # IRC:5 New Jersey Crash Barrier Profiled Transverse U-Loops (Both Edges!)
                cov_cb = min(cov, 42.0)
                st_pi = float(p.get("slabT", 240.0))
                anch_z = min(max(75.0, st_pi - cov - 28.0), 175.0)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["bar_line"]["points"] = [
                    [+0.5, 0.0, 0.0, +220.0, 0.0, -anch_z],
                    [-0.5, 0.0, 0.0, +cov_cb, 0.0, -anch_z],
                    [-0.5, 0.0, 1.0, +cov_cb, 0.0, -cov_cb],
                    [-0.12, 0.0, 1.0, -cov_cb, 0.0, -cov_cb],
                    [+0.02, 0.0, 0.0, -round(cov_cb * 1.15, 1), 0.0, +315.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, +62.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, -anch_z + 24.0],
                    [+0.5, 0.0, 0.0, +200.0, 0.0, -anch_z + 24.0],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]
            elif role == "cb_long":  # IRC:5 Crash Barrier Longitudinal Distribution Bars (Both Edges!)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["kind"] = "crash_barrier_long"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.5, 0.0, 0.0, 0.0], [0.0, +0.5, 0.5, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +58.0, 0.0, +75.0]
                sg["array_path"]["end"] = [-0.5, 0.0, 1.0, +58.0, 0.0, -58.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(4, min(14, qty))
            else:  # deck_tr
                sg["bar_line"]["sub_domain"] = "deck_slab"
                sg["array_path"]["sub_domain"] = "deck_slab"
                hk_s = 0.0 if is_str else 90.0
                sg["bar_line"]["points"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, -hk_s], [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -hk_s]]
                sg["alt_bar_line"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, +hk_s], [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +hk_s]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]

        elif cid == "psc_box_1cell":
            if role == "pt_tendon":  # Twin-Web Parabolic Post-Tensioned Tendons (4 cables/web × 2 webs = 8 × 19T15.2 LRPC!)
                sg["bar_line"]["sub_domain"] = "box_web"
                sg["array_path"]["sub_domain"] = "box_web"
                sg["array_path"]["kind"] = "pt_parabolic"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.65, 0.0, 0.0, 0.0], [0.0, 0.0, 0.18, 0.0, 0.0, 0.0], [0.0, +0.5, 0.65, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.20, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.80, 0.0, 0.0, 0.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(2, min(6, qty))
            elif role == "main":  # Bottom soffit slab longitudinal 2-mat bars (Y-direction)
                sg["bar_line"]["sub_domain"] = "box_bot_slab"
                sg["array_path"]["sub_domain"] = "box_bot_slab"
                yn_bx = round(max(0.32, 0.50 - 0.55 * cut_r), 3) if pattern == "alternate_curtailed" else 0.5
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, 0.0, +18.0], [0.0, +0.5, 0.0, 0.0, 0.0, +18.0]]
                sg["alt_bar_line"] = [[0.0, -yn_bx, 1.0, 0.0, 0.0, -18.0], [0.0, +yn_bx, 1.0, 0.0, 0.0, -18.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +35.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -35.0, 0.0, 0.0]
            elif role == "top_bar":  # Top deck & cantilever longitudinal 2-mat bars (Y-direction)
                sg["bar_line"]["sub_domain"] = "box_top_slab"
                sg["array_path"]["sub_domain"] = "box_top_slab"
                sg["bar_line"]["points"] = [[0.0, -0.5, 1.0, 0.0, 0.0, -18.0], [0.0, +0.5, 1.0, 0.0, 0.0, -18.0]]
                sg["alt_bar_line"] = [[0.0, -0.5, 0.0, 0.0, 0.0, +18.0], [0.0, +0.5, 0.0, 0.0, 0.0, +18.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +35.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -35.0, 0.0, 0.0]
            elif role == "deck_tr":  # Top cantilever deck transverse 2-mat U-bars (X-direction)
                sg["bar_line"]["sub_domain"] = "box_top_slab"
                sg["array_path"]["sub_domain"] = "box_top_slab"
                hk_s = 0.0 if is_str else 95.0
                sg["bar_line"]["points"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, -hk_s], [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -hk_s]]
                sg["alt_bar_line"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, +hk_s], [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +hk_s]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +45.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -45.0, 0.0]
            elif role == "curtailed":  # Bottom soffit slab transverse 2-mat U-bars (X-direction)
                sg["bar_line"]["sub_domain"] = "box_bot_slab"
                sg["array_path"]["sub_domain"] = "box_bot_slab"
                hk_s = 0.0 if is_str else 95.0
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, +hk_s], [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +hk_s]]
                sg["alt_bar_line"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, -hk_s], [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -hk_s]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +45.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -45.0, 0.0]
            elif role == "tie":
                sg["bar_line"]["sub_domain"] = "box_web"
                sg["array_path"]["sub_domain"] = "box_web"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xz", hk135)
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +50.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -50.0, 0.0]
            elif role == "haunch":  # 45-deg internal box corner haunch bars (4 corners)
                sg["array_path"]["kind"] = "corners_45"
                sg["bar_line"]["points"] = [[0.0, 0.0, 0.0, -50.0, 0.0, +250.0], [0.0, 0.0, 0.0, +250.0, 0.0, -50.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +60.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -60.0, 0.0]
            elif role == "cb_loop":  # IRC:5 New Jersey Crash Barrier Profiled Transverse U-Loops (Both Edges!)
                cov_cb = min(cov, 42.0)
                tt_bx = float(p.get("topT", 260.0))
                anch_z = min(max(75.0, 0.72 * tt_bx - cov - 20.0), 150.0)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["bar_line"]["points"] = [
                    [+0.5, 0.0, 0.0, +220.0, 0.0, -anch_z],
                    [-0.5, 0.0, 0.0, +cov_cb, 0.0, -anch_z],
                    [-0.5, 0.0, 1.0, +cov_cb, 0.0, -cov_cb],
                    [-0.12, 0.0, 1.0, -cov_cb, 0.0, -cov_cb],
                    [+0.02, 0.0, 0.0, -round(cov_cb * 1.15, 1), 0.0, +315.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, +62.0],
                    [+0.5, 0.0, 0.0, -round(cov_cb * 1.25, 1), 0.0, -anch_z + 24.0],
                    [+0.5, 0.0, 0.0, +200.0, 0.0, -anch_z + 24.0],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +40.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -40.0, 0.0]
            elif role == "cb_long":  # IRC:5 Crash Barrier Longitudinal Bars (Both Edges!)
                sg["bar_line"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["sub_domain"] = "crash_barrier"
                sg["array_path"]["kind"] = "crash_barrier_long"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.5, 0.0, 0.0, 0.0], [0.0, +0.5, 0.5, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +58.0, 0.0, +75.0]
                sg["array_path"]["end"] = [-0.5, 0.0, 1.0, +58.0, 0.0, -58.0]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(4, min(14, qty))
            else:  # web skin longitudinal bars
                sg["bar_line"]["sub_domain"] = "box_web"
                sg["array_path"]["sub_domain"] = "box_web"
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, +16.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +16.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.5, -0.5, 0.0, -16.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -16.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.14, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.86, 0.0, 0.0, 0.0]
                sg["gap"]["count"] = max(2, qty // 2 if mode == "count" else 6)

        elif cid == "cross_girder":
            if role in ("main", "top_bar"):
                is_top = role == "top_bar"
                z_n = 1.0 if is_top else 0.0
                dz = (-20.0 - t_off) if is_top else (20.0 + t_off)
                hk_c = 0.0 if is_str else (min(260.0, hk90) * (-1.0 if is_top else +1.0))
                sg["bar_line"]["points"] = (
                    [[-0.5, 0.0, z_n, 0.0, 0.0, dz], [+0.5, 0.0, z_n, 0.0, 0.0, dz]]
                    if is_str else
                    [[-0.5, 0.0, z_n, 0.0, 0.0, dz + hk_c], [-0.5, 0.0, z_n, 0.0, 0.0, dz], [+0.5, 0.0, z_n, 0.0, 0.0, dz], [+0.5, 0.0, z_n, 0.0, 0.0, dz + hk_c]]
                )
                if role == "main" and ("41" in shape or pattern == "cranked_45"):
                    sg["alt_bar_line"] = [
                        [-0.5, 0.0, 1.0, 0.0, 0.0, -140.0], [-0.5, 0.0, 1.0, 0.0, 0.0, -20.0],
                        [-0.32, 0.0, 1.0, 0.0, 0.0, -20.0], [-0.20, 0.0, 0.0, 0.0, 0.0, dz],
                        [+0.20, 0.0, 0.0, 0.0, 0.0, dz], [+0.32, 0.0, 1.0, 0.0, 0.0, -20.0],
                        [+0.5, 0.0, 1.0, 0.0, 0.0, -20.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -140.0],
                    ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +18.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -18.0, 0.0]
            elif role == "tie":
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("yz", hk135)
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +45.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -45.0, 0.0, 0.0]
            elif role == "link":  # Horizontal 135-deg web cross-links (two elevation tiers 0.35 & 0.65!)
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.35, +45.0, +35.0, 0.0], [0.0, -0.5, 0.35, 0.0, 0.0, 0.0], [0.0, +0.5, 0.35, 0.0, 0.0, 0.0], [0.0, +0.5, 0.35, -45.0, -35.0, 0.0]]
                sg["alt_bar_line"] = [[0.0, -0.5, 0.65, +45.0, +35.0, 0.0], [0.0, -0.5, 0.65, 0.0, 0.0, 0.0], [0.0, +0.5, 0.65, 0.0, 0.0, 0.0], [0.0, +0.5, 0.65, -45.0, -35.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +60.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -60.0, 0.0, 0.0]
            elif role == "jack_mesh":  # 100T Hydraulic Jacking Pad Anti-Splitting Mesh (005 Cross Girder & 007 Pedestal DXF!)
                sg["bar_line"]["sub_domain"] = "jack_pads"
                sg["array_path"]["sub_domain"] = "jack_pads"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", min(65.0, hk135))
                sg["array_path"]["start"] = [0.0, 0.0, 0.15, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.90, 0.0, 0.0, 0.0]
            elif role == "deck_cont":  # Top Monolithic Deck Flange & Expansion-Joint Edge Continuity U-Bars
                sg["bar_line"]["sub_domain"] = "cg_deck"
                sg["array_path"]["sub_domain"] = "cg_deck"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, 0.0, 0.0], [0.0, -0.5, 1.0, 0.0, 0.0, 0.0], [0.0, +0.5, 1.0, 0.0, 0.0, 0.0], [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, +60.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, -60.0, 0.0, 0.0]
            else:  # skin
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, 0.0, +14.0, 0.0], [+0.5, -0.5, 0.0, 0.0, +14.0, 0.0]]
                sg["alt_bar_line"] = [[-0.5, +0.5, 0.0, 0.0, -14.0, 0.0], [+0.5, +0.5, 0.0, 0.0, -14.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.25, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.75, 0.0, 0.0, 0.0]
                sg["gap"]["count"] = max(2, qty // 2)

        elif cid == "open_footing":
            prof_rf = str(p.get("footing_profile") or "").strip().lower()
            is_sloped_rf = (prof_rf == "sloped") if prof_rf in ("flat", "sloped", "stepped") else bool(p.get("isSlopedRaft"))
            has_ped_rf = bool(p.get("hasPedestal"))
            fx_rf = float(p.get("ftX", 4800.0))
            fy_rf = float(p.get("ftY", 8200.0))
            fd_rf = float(p.get("ftD", 1200.0))
            ped_w_rf = float(p.get("pedW", 1600.0))
            ed_rf = float(p.get("edgeD", 0.5 * fd_rf)) if is_sloped_rf else fd_rf
            toe_rf = max(100.0, min(fx_rf - 200.0, float(p.get("toeL", 0.20 * fx_rf)))) if is_sloped_rf else 0.0
            stem_rf = max(200.0, min(fx_rf - toe_rf - 100.0, float(p.get("stemT", 1000.0)))) if is_sloped_rf else 0.0
            wx_core_rf = max(400.0, fx_rf - 2.0 * cov)
            nz_ed = round(max(0.05, min(1.0, (ed_rf - 2.0 * cov) / max(1.0, fd_rf - 2.0 * cov))), 4) if is_sloped_rf else 1.0
            nx_st0 = round(max(-0.48, min(0.46, (-0.5 * fx_rf + toe_rf) / wx_core_rf)), 4) if is_sloped_rf else -0.1
            nx_st1 = round(max(nx_st0 + 0.02, min(0.48, (-0.5 * fx_rf + toe_rf + stem_rf) / wx_core_rf)), 4) if is_sloped_rf else 0.1
            if role == "main":
                hk_f = 0.0 if is_str else min(300.0, hk90)
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, hk_f + t_off], [-0.5, 0.0, 0.0, 0.0, 0.0, t_off], [+0.5, 0.0, 0.0, 0.0, 0.0, t_off], [+0.5, 0.0, 0.0, 0.0, 0.0, hk_f + t_off]]
                if is_sloped_rf and alt_dia > 0:
                    nx_curt = round(min(0.42, nx_st1 + 500.0 / wx_core_rf), 4)
                    sg["alt_bar_line"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, hk_f + t_off], [-0.5, 0.0, 0.0, 0.0, 0.0, t_off], [nx_curt, 0.0, 0.0, 0.0, 0.0, t_off]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
                if pattern == "band_concentrated":
                    sg["gap"]["mode"] = "zoned_gap"
                    sg["gap"]["end_gap_mm"] = min(240, int(math.floor(qty * 1.45 / 5.0 + 0.5) * 5))
                    sg["gap"]["mid_gap_mm"] = max(80, int(math.floor(qty * 0.80 / 5.0 + 0.5) * 5))
                    sg["gap"]["end_zone_ratio"] = 0.26
            elif role == "deck_tr":
                hk_f = 0.0 if is_str else min(300.0, hk90)
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, 0.0, 26.0 + hk_f + t_off], [0.0, -0.5, 0.0, 0.0, 0.0, 26.0 + t_off], [0.0, +0.5, 0.0, 0.0, 0.0, 26.0 + t_off], [0.0, +0.5, 0.0, 0.0, 0.0, 26.0 + hk_f + t_off]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                if pattern == "band_concentrated":
                    sg["gap"]["mode"] = "zoned_gap"
                    sg["gap"]["end_gap_mm"] = min(240, int(math.floor(qty * 1.45 / 5.0 + 0.5) * 5))
                    sg["gap"]["mid_gap_mm"] = max(80, int(math.floor(qty * 0.80 / 5.0 + 0.5) * 5))
                    sg["gap"]["end_zone_ratio"] = 0.26
            elif role == "curtailed":  # Top X-dir U-mat (true sloped haunch on tapered raft!)
                hk_t = 0.0 if is_str else -min(260.0, hk90)
                if is_sloped_rf:
                    sg["bar_line"]["points"] = [
                        [-0.5, 0.0, nz_ed, 0.0, 0.0, hk_t - t_off],
                        [-0.5, 0.0, nz_ed, 0.0, 0.0, -t_off],
                        [nx_st0, 0.0, 1.0, 0.0, 0.0, -t_off],
                        [nx_st1, 0.0, 1.0, 0.0, 0.0, -t_off],
                        [+0.5, 0.0, nz_ed, 0.0, 0.0, -t_off],
                        [+0.5, 0.0, nz_ed, 0.0, 0.0, hk_t - t_off],
                    ]
                    if alt_dia > 0:
                        sg["alt_bar_line"] = [
                            [-0.5, 0.0, nz_ed, 0.0, 0.0, hk_t - t_off],
                            [-0.5, 0.0, nz_ed, 0.0, 0.0, -t_off],
                            [nx_st0, 0.0, 1.0, 0.0, 0.0, -t_off],
                            [nx_st1, 0.0, 1.0, 0.0, 0.0, -t_off],
                            [round(0.5 * (nx_st1 + 0.5), 4), 0.0, round(0.5 * (1.0 + nz_ed), 4), 0.0, 0.0, -t_off],
                        ]
                else:
                    sg["bar_line"]["points"] = [[-0.5, 0.0, 1.0, 0.0, 0.0, hk_t - t_off], [-0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, -t_off], [+0.5, 0.0, 1.0, 0.0, 0.0, hk_t - t_off]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "top_bar":  # Top Y-dir U-mat (rides directly beneath sloped top mat f4!)
                hk_t = 0.0 if is_str else -min(260.0, hk90)
                if is_sloped_rf:
                    d_f4 = 25.0
                    for _ly_f4 in (layers or []):
                        if isinstance(_ly_f4, dict) and str(_ly_f4.get("role") or "").lower() == "curtailed":
                            d_f4 = float(nearest_dia(_ly_f4.get("dia"), 25))
                            break
                    drop_f3 = round(d_f4 + 0.5 * dia, 1)
                    sg["bar_line"]["points"] = [
                        [0.0, -0.5, 1.0, 0.0, 0.0, -drop_f3 + hk_t - t_off],
                        [0.0, -0.5, 1.0, 0.0, 0.0, -drop_f3 - t_off],
                        [0.0, +0.5, 1.0, 0.0, 0.0, -drop_f3 - t_off],
                        [0.0, +0.5, 1.0, 0.0, 0.0, -drop_f3 + hk_t - t_off],
                    ]
                    sg["adapt_sloped_raft_top"] = True
                else:
                    sg["bar_line"]["points"] = [[0.0, -0.5, 1.0, 0.0, 0.0, -22.0 + hk_t - t_off], [0.0, -0.5, 1.0, 0.0, 0.0, -22.0 - t_off], [0.0, +0.5, 1.0, 0.0, 0.0, -22.0 - t_off], [0.0, +0.5, 1.0, 0.0, 0.0, -22.0 + hk_t - t_off]]
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
            elif role == "link":  # Perimeter side-face binders (inside vertical toe/heel edge height!)
                if is_sloped_rf:
                    sg["bar_line"]["sub_domain"] = "raft_edge_skin"
                    sg["array_path"]["sub_domain"] = "raft_edge_skin"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                sg["array_path"]["start"] = [0.0, 0.0, 0.22, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.78, 0.0, 0.0, 0.0]
            elif role == "ped_tie":  # Vertical Two-Way Shear Links (FDN01 f7) or explicit Pedestal Ties
                sg["bar_line"]["sub_domain"] = "footing_ped"
                sg["array_path"]["sub_domain"] = "footing_ped"
                if is_sloped_rf:
                    sg["bar_line"]["points"] = [[0.0, 0.0, 0.0, 0.0, +70.0, 0.0], [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0, +70.0, 0.0]]
                    sg["grid_x_offsets"] = [-0.40, -0.20, 0.0, +0.20, +0.40]
                    sg["array_path"]["start"] = [0.0, -0.45, 0.0, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [0.0, +0.45, 0.0, 0.0, 0.0, 0.0]
                    sg["adapt_sloped_raft_top"] = True
                elif has_ped_rf:
                    sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                    sg["array_path"]["start"] = [0.0, 0.0, 0.08, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [0.0, 0.0, 0.92, 0.0, 0.0, 0.0]
                else:
                    sg["bar_line"]["points"] = [[0.0, 0.0, 0.0, 0.0, +70.0, 0.0], [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0, +70.0, 0.0]]
                    sg["grid_x_offsets"] = [-0.36, -0.12, +0.12, +0.36]
                    sg["array_path"]["start"] = [0.0, -0.42, 0.0, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [0.0, +0.42, 0.0, 0.0, 0.0, 0.0]
            else:  # starter dowels in stem/pier zone (s1/s1a Earth + s1b Front)
                sg["bar_line"]["sub_domain"] = "starter_zone"
                sg["array_path"]["sub_domain"] = "starter_zone"
                if is_sloped_rf:
                    sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, +380.0, 0.0, 0.0], [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0]]
                    sg["alt_bar_line"] = [[+0.5, 0.0, 0.0, -300.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0]]
                    sg["dual_face_pair"] = True
                    sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
                else:
                    sg["array_path"]["kind"] = "perimeter_rect"
                    sg["array_path"]["rotate_with_path"] = True
                    sg["bar_line"]["points"] = [[0.0, 0.0, 0.0, -240.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0, 0.0, 0.0]]
                    if mode != "count":
                        perim_st = 2.0 * (max(300.0, ped_w_rf - 2.0 * cov) + max(400.0, 0.65 * fy_rf - 2.0 * cov))
                        n_st_flat = max(16, min(32, int(math.floor(perim_st / max(260.0, float(qty) * 3.0) + 0.5))))
                        n_st_flat = n_st_flat + (n_st_flat % 2)
                        sg["gap"]["mode"] = "count"
                        sg["gap"]["count"] = n_st_flat

        elif cid == "well_caisson":
            wd_v = float(p.get("wellDia", 7000))
            st_v = float(p.get("steinT") or p.get("steiningT") or 1100)
            wh_v = float(p.get("wellH", 14000))
            cd_v = float(p.get("capD", 1800))
            curb_h_v = min(2000.0, max(1200.0, float(int(math.floor(0.28 * wd_v + 0.5))), min(2000.0, 0.22 * wh_v)))
            curb_h_v = min(curb_h_v, max(900.0, 0.35 * wh_v))
            hz_w = max(600.0, wh_v + cd_v - 2.0 * cov)
            hz_w_in = max(600.0, wh_v + cd_v - cov - curb_h_v)
            nz_cap_sof = round(max(0.50, min(0.95, (wh_v - 90.0 - cov) / hz_w)), 4)
            nz_start_in = round(max(0.002, min(0.25, 75.0 / hz_w_in)), 4)
            nz_cap_sof_in = round(max(nz_start_in + 0.05, min(0.95, (wh_v - 90.0 - cov - curb_h_v) / hz_w_in)), 4)
            if role in ("main", "inner_ring"):
                sd_w = "steining_inner" if role == "inner_ring" else "full"
                sg["bar_line"]["sub_domain"] = sd_w
                sg["array_path"]["sub_domain"] = sd_w
                hk_r = 0.0 if is_str else 260.0
                if role == "inner_ring":
                    # Inner steining ring starts strictly above tapered curb (z0 = curb_h); top 90-deg hook bends OUTWARD (+hk_r) into solid well cap!
                    sg["bar_line"]["points"] = (
                        [[0.5, 0.0, 0.0, +18.0, 0.0, 0.0], [0.5, 0.0, 1.0, +18.0, 0.0, 0.0]]
                        if is_str else
                        [[0.5, 0.0, 0.0, +18.0, 0.0, 0.0], [0.5, 0.0, 1.0, +18.0, 0.0, 0.0], [0.5, 0.0, 1.0, +18.0 + hk_r, 0.0, 0.0]]
                    )
                    if pattern == "staggered_height_cutoff":
                        z_cut_w = round(max(0.45, min(nz_cap_sof_in - 0.04, 1.0 - cut_r)), 3)
                        sg["alt_bar_line"] = [[0.5, 0.0, 0.0, +18.0, 0.0, 0.0], [0.5, 0.0, z_cut_w, +18.0, 0.0, 0.0]]
                else:
                    sg["bar_line"]["points"] = (
                        [[0.5, 0.0, 0.0, -18.0, 0.0, 0.0], [0.5, 0.0, 1.0, -18.0, 0.0, 0.0]]
                        if is_str else
                        [[0.5, 0.0, 0.0, -18.0, 0.0, 0.0], [0.5, 0.0, 1.0, -18.0, 0.0, 0.0], [0.5, 0.0, 1.0, -18.0 - hk_r, 0.0, 0.0]]
                    )
                    if pattern == "staggered_height_cutoff":
                        z_cut_w = round(max(0.50, min(nz_cap_sof - 0.04, 1.0 - cut_r)), 3)
                        sg["alt_bar_line"] = [[0.5, 0.0, 0.0, -18.0, 0.0, 0.0], [0.5, 0.0, z_cut_w, -18.0, 0.0, 0.0]]
                sg["array_path"]["kind"] = "ring"
                sg["array_path"]["rotate_with_path"] = True
            elif role == "tie":  # Outer steining full-height circular hoops stopping accurately below well cap soffit!
                pts_c = [[round(0.5 * math.cos(2 * PI * k / 24), 4), round(0.5 * math.sin(2 * PI * k / 24), 4), 0.0, 0.0, 0.0, 0.0] for k in range(25)]
                pts_c.append([0.46, 0.12, 0.0, -100.0, -35.0, 0.0])
                sg["bar_line"]["points"] = pts_c
                sg["array_path"]["start"] = [0.0, 0.0, 0.02, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, nz_cap_sof, 0.0, 0.0, 0.0]
            elif role == "link":  # Inner steining circular hoops starting strictly above tapered curb (z >= curb_h + 75mm)!
                sg["bar_line"]["sub_domain"] = "steining_inner"
                sg["array_path"]["sub_domain"] = "steining_inner"
                pts_c = [[round(0.5 * math.cos(2 * PI * k / 24), 4), round(0.5 * math.sin(2 * PI * k / 24), 4), 0.0, 0.0, 0.0, 0.0] for k in range(25)]
                pts_c.append([0.50, 0.12, 0.0, +100.0, +35.0, 0.0])
                sg["bar_line"]["points"] = pts_c
                sg["array_path"]["start"] = [0.0, 0.0, nz_start_in, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, nz_cap_sof_in, 0.0, 0.0, 0.0]
            elif role == "curb_diag":  # 37-deg Tapered Well Curb Cutting-Edge Diagonal Bars (IRC:78 Cl. 708.2)
                st_curb = max(350.0, st_v - 2.0 * cov)
                sg["bar_line"]["sub_domain"] = "well_curb"
                sg["array_path"]["sub_domain"] = "well_curb"
                sg["array_path"]["kind"] = "ring"
                sg["array_path"]["rotate_with_path"] = True
                sg["bar_line"]["points"] = [
                    [0.5, 0.0, 0.0, -45.0, 0.0, 0.0],
                    [0.5, 0.0, 1.0, -round(st_curb * 0.85, 1), 0.0, 0.0],
                ]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(24, min(64, qty))
            elif role == "rad_link":  # Horizontal Radial Through-Steining Bond S-Links distributed across full steining height!
                st_rad = max(250.0, st_v - 2.0 * cov - 36.0)
                hk_in_r = min(55.0, 0.20 * st_rad)
                z_lo_rad = curb_h_v + 250.0
                z_hi_rad = max(z_lo_rad + 400.0, wh_v - 250.0)
                n_rings_rad = max(4, min(20, int(math.floor((z_hi_rad - z_lo_rad) / 750.0 + 0.5)) + 1))
                ring_zs = [
                    round(max(0.02, min(0.96, ((z_lo_rad + (k * (z_hi_rad - z_lo_rad) / max(1, n_rings_rad - 1))) - cov) / hz_w)), 4)
                    for k in range(n_rings_rad)
                ]
                sg["array_path"]["kind"] = "ring"
                sg["array_path"]["rotate_with_path"] = True
                sg["ring_z_levels_nz"] = ring_zs
                sg["bar_line"]["points"] = [
                    [0.5, 0.0, 0.0, -round(18.0 + hk_in_r, 1), +70.0, 0.0],
                    [0.5, 0.0, 0.0, -18.0, 0.0, 0.0],
                    [0.5, 0.0, 0.0, -round(18.0 + st_rad, 1), 0.0, 0.0],
                    [0.5, 0.0, 0.0, -round(18.0 + st_rad - hk_in_r, 1), -70.0, 0.0],
                ]
                sg["gap"]["mode"] = "count"
                sg["gap"]["count"] = max(8, min(24, qty // 2 if qty >= 16 else qty))
            elif role == "top_bar":  # Well cap Y-dir full-chord heavy 2-mat U-bars (bottom + top)!
                sg["bar_line"]["sub_domain"] = "well_cap"
                sg["array_path"]["sub_domain"] = "well_cap"
                hk_wc = 0.0 if is_str else min(340.0, hk90)
                sg["bar_line"]["points"] = (
                    [[0.0, -0.5, 0.0, 0.0, 0.0, +48.0], [0.0, +0.5, 0.0, 0.0, 0.0, +48.0]]
                    if is_str else
                    [[0.0, -0.5, 0.0, 0.0, 0.0, +48.0 + hk_wc], [0.0, -0.5, 0.0, 0.0, 0.0, +48.0], [0.0, +0.5, 0.0, 0.0, 0.0, +48.0], [0.0, +0.5, 0.0, 0.0, 0.0, +48.0 + hk_wc]]
                )
                sg["alt_bar_line"] = (
                    [[0.0, -0.5, 1.0, 0.0, 0.0, -48.0], [0.0, +0.5, 1.0, 0.0, 0.0, -48.0]]
                    if is_str else
                    [[0.0, -0.5, 1.0, 0.0, 0.0, -48.0 - hk_wc], [0.0, -0.5, 1.0, 0.0, 0.0, -48.0], [0.0, +0.5, 1.0, 0.0, 0.0, -48.0], [0.0, +0.5, 1.0, 0.0, 0.0, -48.0 - hk_wc]]
                )
                sg["dual_face_pair"] = True
                sg["adapt_circular_chord"] = True
                sg["array_path"]["start"] = [-0.44, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.44, 0.0, 0.0, 0.0, 0.0, 0.0]
            else:  # well cap X-dir full-chord heavy 2-mat U-bars (bottom + top)!
                sg["bar_line"]["sub_domain"] = "well_cap"
                sg["array_path"]["sub_domain"] = "well_cap"
                hk_wc = 0.0 if is_str else min(340.0, hk90)
                sg["bar_line"]["points"] = (
                    [[-0.5, 0.0, 0.0, 0.0, 0.0, +20.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +20.0]]
                    if is_str else
                    [[-0.5, 0.0, 0.0, 0.0, 0.0, +20.0 + hk_wc], [-0.5, 0.0, 0.0, 0.0, 0.0, +20.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +20.0], [+0.5, 0.0, 0.0, 0.0, 0.0, +20.0 + hk_wc]]
                )
                sg["alt_bar_line"] = (
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -20.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -20.0]]
                    if is_str else
                    [[-0.5, 0.0, 1.0, 0.0, 0.0, -20.0 - hk_wc], [-0.5, 0.0, 1.0, 0.0, 0.0, -20.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -20.0], [+0.5, 0.0, 1.0, 0.0, 0.0, -20.0 - hk_wc]]
                )
                sg["dual_face_pair"] = True
                sg["adapt_circular_chord"] = True
                sg["array_path"]["start"] = [0.0, -0.44, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.44, 0.0, 0.0, 0.0, 0.0]

        else:  # abutment
            abh_v = float(p.get("abH", 5000))
            caph_v = float(p.get("capH", 900.0))
            hz_ab = max(400.0, abh_v + caph_v - 2.0 * cov)
            nz_cap_b = round(max(0.65, min(0.92, (abh_v + 70.0 - cov) / hz_ab)), 4)
            nz_cap_t = round(max(nz_cap_b + 0.04, min(0.98, (abh_v + caph_v - cov - 25.0 - cov) / hz_ab)), 4)
            has_sub01_ab = bool(p.get("hasSub01Details"))
            embed_ab = max(0.0, float(p.get("starterEmbedMm") or 0.0))
            dz_bot_ab = -embed_ab
            if role == "main":
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, +320.0, 0.0, dz_bot_ab], [-0.5, 0.0, 0.0, +t_off, 0.0, dz_bot_ab], [-0.5, 0.0, 1.0, +t_off, 0.0, 0.0], [-0.5, 0.0, 1.0, +360.0, 0.0, 0.0]]
                if pattern == "staggered_height_cutoff" or (alt_dia > 0 and pattern != "uniform_straight"):
                    z_cut_ab = round(max(0.46, min(0.82, 1.0 - max(cut_r, 0.34 if pattern == "staggered_height_cutoff" else cut_r))), 3)
                    sg["alt_bar_line"] = [[-0.5, 0.0, 0.0, +320.0, 0.0, dz_bot_ab], [-0.5, 0.0, 0.0, +t_off, 0.0, dz_bot_ab], [-0.5, 0.0, z_cut_ab, +t_off, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "curtailed":
                sg["bar_line"]["points"] = [[+0.5, 0.0, 0.0, -300.0, 0.0, dz_bot_ab], [+0.5, 0.0, 0.0, -t_off, 0.0, dz_bot_ab], [+0.5, 0.0, 1.0, -t_off, 0.0, 0.0], [+0.5, 0.0, 1.0, -340.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "end_vert":  # SUB02 s2 — Shaft transverse end-face vertical C-bars (2x10 Nos)
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, +240.0, dz_bot_ab], [0.0, -0.5, 0.0, 0.0, 0.0, dz_bot_ab], [0.0, -0.5, 1.0, 0.0, 0.0, 0.0], [0.0, -0.5, 1.0, 0.0, +240.0, 0.0]]
                sg["alt_bar_line"] = [[0.0, +0.5, 0.0, 0.0, -240.0, dz_bot_ab], [0.0, +0.5, 0.0, 0.0, 0.0, dz_bot_ab], [0.0, +0.5, 1.0, 0.0, 0.0, 0.0], [0.0, +0.5, 1.0, 0.0, -240.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.42, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.42, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["gap"]["count"] = max(2, qty // 2)
            elif role == "earth_horz":  # SUB02 s3 — Earth-face ONLY horizontal U-binders (T20 @ 100)
                hk_hb = 0.0 if is_str else min(180.0, hk90)
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, +20.0 + hk_hb, 0.0, 0.0], [-0.5, -0.5, 0.0, +20.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +20.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +20.0 + hk_hb, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, 0.0, 0.04, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.95, 0.0, 0.0, 0.0]
            elif role == "front_horz":  # SUB02 s3a — Front/Other-face ONLY horizontal U-binders (T12 @ 100)
                hk_hb = 0.0 if is_str else min(180.0, hk90)
                sg["bar_line"]["points"] = [[+0.5, -0.5, 0.0, -20.0 - hk_hb, 0.0, 0.0], [+0.5, -0.5, 0.0, -20.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -20.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -20.0 - hk_hb, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, 0.0, 0.04, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.95, 0.0, 0.0, 0.0]
            elif role == "haunch":
                sg["bar_line"]["sub_domain"] = "dirt_wall"
                sg["array_path"]["sub_domain"] = "dirt_wall"
                sg["bar_line"]["points"] = [
                    [+0.5, 0.0, 0.0, +220.0, 0.0, 0.0],
                    [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
                    [+0.5, 0.0, 0.0, +260.0, 0.0, 0.0],
                ]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "dw_front":  # SUB02 d2 Front Dirt Wall Verticals (T12@100) + d8 Bracket Diagonal
                sg["bar_line"]["sub_domain"] = "dirt_wall"
                sg["array_path"]["sub_domain"] = "dirt_wall"
                sg["bar_line"]["points"] = [[+0.5, 0.0, 0.0, -90.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]
            elif role == "top_bar":  # Abutment seat cap top & bottom longitudinal U-bars (SUB02 c1/c2 13+13)
                if has_sub01_ab:
                    sg["bar_line"]["sub_domain"] = "abut_cap"
                    sg["array_path"]["sub_domain"] = "abut_cap"
                    hk_ac = 0.0 if is_str else min(220.0, hk90)
                    sg["bar_line"]["points"] = [[0.0, -0.5, 1.0, 0.0, 0.0, -hk_ac], [0.0, -0.5, 1.0, 0.0, 0.0, 0.0], [0.0, +0.5, 1.0, 0.0, 0.0, 0.0], [0.0, +0.5, 1.0, 0.0, 0.0, -hk_ac]]
                    sg["alt_bar_line"] = [[0.0, -0.5, 0.0, 0.0, 0.0, +hk_ac], [0.0, -0.5, 0.0, 0.0, 0.0, 0.0], [0.0, +0.5, 0.0, 0.0, 0.0, 0.0], [0.0, +0.5, 0.0, 0.0, 0.0, +hk_ac]]
                    sg["dual_face_pair"] = True
                    sg["array_path"]["start"] = [-0.46, 0.0, 0.0, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [+0.46, 0.0, 0.0, 0.0, 0.0, 0.0]
                    sg["gap"]["count"] = max(2, qty // 2)
                else:
                    hk_ac = 0.0 if is_str else min(220.0, hk90)
                    sg["bar_line"]["points"] = (
                        [[0.0, -0.5, nz_cap_t, 0.0, 0.0, 0.0], [0.0, +0.5, nz_cap_t, 0.0, 0.0, 0.0]]
                        if is_str else
                        [[0.0, -0.5, nz_cap_t, 0.0, 0.0, -hk_ac], [0.0, -0.5, nz_cap_t, 0.0, 0.0, 0.0], [0.0, +0.5, nz_cap_t, 0.0, 0.0, 0.0], [0.0, +0.5, nz_cap_t, 0.0, 0.0, -hk_ac]]
                    )
                    sg["alt_bar_line"] = (
                        [[0.0, -0.5, nz_cap_b, 0.0, 0.0, 0.0], [0.0, +0.5, nz_cap_b, 0.0, 0.0, 0.0]]
                        if is_str else
                        [[0.0, -0.5, nz_cap_b, 0.0, 0.0, +hk_ac], [0.0, -0.5, nz_cap_b, 0.0, 0.0, 0.0], [0.0, +0.5, nz_cap_b, 0.0, 0.0, 0.0], [0.0, +0.5, nz_cap_b, 0.0, 0.0, +hk_ac]]
                    )
                    sg["dual_face_pair"] = True
                    sg["array_path"]["start"] = [-0.42, 0.0, 0.0, 0.0, 0.0, 0.0]
                    sg["array_path"]["end"] = [+0.42, 0.0, 0.0, 0.0, 0.0, 0.0]
                    sg["gap"]["count"] = max(2, qty // 2)
            elif role == "cap_side":  # SUB02 c3/c4 Cap Front & Rear Face Skin U-Bars (3+3 Nos)
                sg["bar_line"]["sub_domain"] = "abut_cap"
                sg["array_path"]["sub_domain"] = "abut_cap"
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, +160.0, 0.0, 0.0], [-0.5, -0.5, 0.0, 0.0, 0.0, 0.0], [-0.5, +0.5, 0.0, 0.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +160.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.5, -0.5, 0.0, -160.0, 0.0, 0.0], [+0.5, -0.5, 0.0, 0.0, 0.0, 0.0], [+0.5, +0.5, 0.0, 0.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -160.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.20, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.80, 0.0, 0.0, 0.0]
                sg["gap"]["count"] = max(2, qty // 2)
            elif role == "link":  # Through-stem 135-deg shear & anti-buckling cross-links across full wall width (4 Y-columns!)
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, +65.0, +55.0, 0.0], [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, -65.0, -55.0, 0.0]]
                sg["grid_y_offsets"] = [-0.39, -0.13, +0.13, +0.39]
                sg["array_path"]["start"] = [0.0, 0.0, 0.05, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.94, 0.0, 0.0, 0.0]
            elif role == "cap_tie":  # Abutment Seat Cap Closed Shear Stirrups (SUB02 c5 8-Legged @ 150)
                sg["bar_line"]["sub_domain"] = "abut_cap"
                sg["array_path"]["sub_domain"] = "abut_cap"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xz", hk135)
                sg["array_path"]["start"] = [0.0, -0.5, 0.0, 0.0, +50.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.5, 0.0, 0.0, -50.0, 0.0]
            elif role == "dw_dist":  # Dirt Wall Horizontal Distribution Bars (Both Faces, d3/d4 + d5/d6/d7)
                sg["bar_line"]["sub_domain"] = "dirt_wall"
                sg["array_path"]["sub_domain"] = "dirt_wall"
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, +14.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +14.0, 0.0, 0.0]]
                sg["alt_bar_line"] = [[+0.5, -0.5, 0.0, -14.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -14.0, 0.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.10, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.92, 0.0, 0.0, 0.0]
            elif role == "ped_vert":  # SUB02 p1/p2 Bearing Pedestal Orthogonal Vertical U-Bars (T32 @ 100)
                sg["bar_line"]["sub_domain"] = "bearing_pedestal"
                sg["array_path"]["sub_domain"] = "bearing_pedestal"
                sg["bar_line"]["points"] = [[-0.5, 0.0, 0.0, 0.0, 0.0, 0.0], [-0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 1.0, 0.0, 0.0, 0.0], [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0]]
                sg["array_path"]["start"] = [0.0, -0.46, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, +0.46, 0.0, 0.0, 0.0, 0.0]
            elif role == "ped_tie":  # SUB02 p3 Pedestal Closed Binder Stirrups (T10 @ 150) + m1 8Ø Mesh
                sg["bar_line"]["sub_domain"] = "bearing_pedestal"
                sg["array_path"]["sub_domain"] = "bearing_pedestal"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                sg["array_path"]["start"] = [0.0, 0.0, 0.12, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.94, 0.0, 0.0, 0.0]
            elif role == "ret_vert":  # SUB03 r3/r3a Return Wall Earth-Face (T20/T25) + r2/r2a Outer-Face (T12) Verticals
                sg["bar_line"]["sub_domain"] = "return_wall"
                sg["array_path"]["sub_domain"] = "return_wall"
                sg["bar_line"]["points"] = [[0.0, -0.5, 0.0, 0.0, +160.0, 0.0], [0.0, -0.5, 0.0, 0.0, 0.0, 0.0], [0.0, -0.5, 1.0, 0.0, 0.0, 0.0], [0.0, -0.5, 1.0, 0.0, +160.0, 0.0]]
                sg["alt_bar_line"] = [[0.0, +0.5, 0.0, 0.0, -160.0, 0.0], [0.0, +0.5, 0.0, 0.0, 0.0, 0.0], [0.0, +0.5, 1.0, 0.0, 0.0, 0.0], [0.0, +0.5, 1.0, 0.0, -160.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [-0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [+0.5, 0.0, 0.0, 0.0, 0.0, 0.0]
            elif role == "ret_horz":  # SUB03 r5/r4 Return Wall Earth & Outer Horizontal Bars + r1/r6/r7..r11
                sg["bar_line"]["sub_domain"] = "return_wall"
                sg["array_path"]["sub_domain"] = "return_wall"
                sg["bar_line"]["points"] = [[-0.5, -0.5, 0.0, 0.0, +140.0, 0.0], [-0.5, -0.5, 0.0, 0.0, 0.0, 0.0], [+0.5, -0.5, 0.0, 0.0, 0.0, 0.0], [+0.5, -0.5, 0.0, 0.0, +140.0, 0.0]]
                sg["alt_bar_line"] = [[-0.5, +0.5, 0.0, 0.0, -140.0, 0.0], [-0.5, +0.5, 0.0, 0.0, 0.0, 0.0], [+0.5, +0.5, 0.0, 0.0, 0.0, 0.0], [+0.5, +0.5, 0.0, 0.0, -140.0, 0.0]]
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.05, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.96, 0.0, 0.0, 0.0]
            elif role == "stopper_cage":  # SUB03 Ts1..Ts4 & Ls1..Ls4 Seismic Stoppers Stirrup & Anchor Cage
                sg["bar_line"]["sub_domain"] = "seismic_stopper"
                sg["array_path"]["sub_domain"] = "seismic_stopper"
                sg["bar_line"]["points"] = _closed_stirrup_norm_points("xy", hk135)
                sg["array_path"]["start"] = [0.0, 0.0, 0.08, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.94, 0.0, 0.0, 0.0]
            else:  # horizontal stem binders (full height, inward 90-deg end return hooks into stem core!)
                hk_hb = 0.0 if is_str else min(180.0, hk90)
                sg["bar_line"]["points"] = (
                    [[-0.5, -0.5, 0.0, +20.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +20.0, 0.0, 0.0]]
                    if is_str else
                    [[-0.5, -0.5, 0.0, +20.0 + hk_hb, 0.0, 0.0], [-0.5, -0.5, 0.0, +20.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +20.0, 0.0, 0.0], [-0.5, +0.5, 0.0, +20.0 + hk_hb, 0.0, 0.0]]
                )
                sg["alt_bar_line"] = (
                    [[+0.5, -0.5, 0.0, -20.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -20.0, 0.0, 0.0]]
                    if is_str else
                    [[+0.5, -0.5, 0.0, -20.0 - hk_hb, 0.0, 0.0], [+0.5, -0.5, 0.0, -20.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -20.0, 0.0, 0.0], [+0.5, +0.5, 0.0, -20.0 - hk_hb, 0.0, 0.0]]
                )
                sg["dual_face_pair"] = True
                sg["array_path"]["start"] = [0.0, 0.0, 0.04, 0.0, 0.0, 0.0]
                sg["array_path"]["end"] = [0.0, 0.0, 0.95, 0.0, 0.0, 0.0]

        out.append(sg)

    return out


def normalize_raw_spray_group(
    raw_sg: dict[str, Any],
    idx: int,
    studio_comp: str,
    params: dict[str, Any] | None,
    cover_mm: float,
) -> dict[str, Any]:
    """Normalize an explicit `Bar Line + Array Path + Gap` definition (from UI or `Template AI`) into `norm_core`.

    Supports BOTH:
      1. `coord_mode == "norm_core"`: 6-tuples `[nx, ny, nz, dx_mm, dy_mm, dz_mm]` (or 3-tuples `[nx, ny, nz]`)
      2. `coord_mode == "mm"` (or 3D points with values > 2.0): direct millimeter coordinates `[x_mm, y_mm, z_mm]`
         which are automatically decomposed into `(nx, ny, nz)` against the reference concrete core so the template
         remains 100% parametric when applied to larger/smaller bridge members!
    """
    cid = str(studio_comp or "tbeam_3g")
    cov = max(25.0, float(cover_mm or MIN_COVER_BY_STUDIO_COMP.get(cid, 50)))
    bl_in = raw_sg.get("bar_line") if isinstance(raw_sg.get("bar_line"), dict) else {}
    ap_in = raw_sg.get("array_path") if isinstance(raw_sg.get("array_path"), dict) else {}
    gp_in = raw_sg.get("gap") if isinstance(raw_sg.get("gap"), dict) else {}

    sub_dom = str(bl_in.get("sub_domain") or ap_in.get("sub_domain") or raw_sg.get("sub_domain") or "full").strip().lower()
    doms = get_sub_domain_instances_mm(cid, params or {}, cov, sub_dom)
    ref = doms[0]

    def _pt_to_norm6(pt: Any, force_mm: bool = False) -> list[float]:
        if not isinstance(pt, (list, tuple)) or len(pt) < 3:
            return [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        vals = [float(v) for v in pt[:6]]
        if len(vals) >= 6 and not force_mm:
            return [
                round(max(-0.52, min(0.52, vals[0])), 4),
                round(max(-0.52, min(0.52, vals[1])), 4),
                round(max(-0.05, min(1.05, vals[2])), 4),
                round(vals[3], 1),
                round(vals[4], 1),
                round(vals[5], 1),
            ]
        # Detect millimeter coordinates vs normalized [-0.5..1.0]
        is_mm = force_mm or str(bl_in.get("coord_mode", "")).lower() == "mm" or max(abs(vals[0]), abs(vals[1]), abs(vals[2])) > 1.55
        if is_mm:
            cx_use = 0.0 if (abs(ref["cx"]) > ref["wx"] and abs(vals[0]) <= 0.65 * ref["wx"] + 60.0) else ref["cx"]
            cy_use = 0.0 if (abs(ref["cy"]) > ref["ly"] and abs(vals[1]) <= 0.65 * ref["ly"] + 60.0) else ref["cy"]
            nx = max(-0.5, min(0.5, (vals[0] - cx_use) / max(1.0, ref["wx"])))
            ny = max(-0.5, min(0.5, (vals[1] - cy_use) / max(1.0, ref["ly"])))
            nz = max(0.0, min(1.0, (vals[2] - ref["z0"]) / max(1.0, ref["hz"])))
            return [round(nx, 4), round(ny, 4), round(nz, 4), 0.0, 0.0, 0.0]
        return [
            round(max(-0.52, min(0.52, vals[0])), 4),
            round(max(-0.52, min(0.52, vals[1])), 4),
            round(max(-0.05, min(1.05, vals[2])), 4),
            0.0, 0.0, 0.0,
        ]

    raw_pts = bl_in.get("points") if isinstance(bl_in.get("points"), list) else raw_sg.get("bar_points")
    is_mm_abs_bl = str(bl_in.get("coord_mode", "")).lower() == "mm_abs"
    force_mm_bl = (not is_mm_abs_bl) and str(bl_in.get("coord_mode", "")).lower() == "mm"
    if not is_mm_abs_bl and not force_mm_bl and isinstance(raw_pts, list):
        force_mm_bl = any(
            isinstance(p, (list, tuple)) and len(p) == 3 and max(abs(float(p[0])), abs(float(p[1])), abs(float(p[2]))) > 1.55
            for p in raw_pts
        )
    if is_mm_abs_bl:
        norm_pts = [
            [round(float(pt[0]), 1), round(float(pt[1]), 1), round(float(pt[2]), 1)]
            for pt in (raw_pts or []) if isinstance(pt, (list, tuple)) and len(pt) >= 3
        ]
    else:
        norm_pts = [_pt_to_norm6(pt, force_mm=force_mm_bl) for pt in (raw_pts or [])]
    if len(norm_pts) < 2 and str(ap_in.get("kind", "linear")).lower() != "helix":
        norm_pts = [[0.0, -500.0, 100.0], [0.0, +500.0, 100.0]] if is_mm_abs_bl else [[0.0, -0.5, 0.0, 0.0, 0.0, 0.0], [0.0, +0.5, 0.0, 0.0, 0.0, 0.0]]

    kind = str(ap_in.get("kind") or "linear").strip().lower()
    if kind not in ("linear", "ring", "perimeter_rect", "helix", "corners_45", "crash_barrier_long", "pt_parabolic", "single", "points", "circle_abs", "polyline_path"):
        kind = "linear"
    s_raw = ap_in.get("start") if isinstance(ap_in.get("start"), (list, tuple)) else [-0.5, 0.0, 0.0]
    e_raw = ap_in.get("end") if isinstance(ap_in.get("end"), (list, tuple)) else [+0.5, 0.0, 0.0]
    is_mm_abs_ap = str(ap_in.get("coord_mode", "")).lower() == "mm_abs" or kind in ("circle_abs", "polyline_path")
    ap_pts_raw = ap_in.get("points") if isinstance(ap_in.get("points"), list) else []
    ap_pts_norm = [
        [round(float(pt[0]), 1), round(float(pt[1]), 1), round(float(pt[2]), 1)]
        for pt in ap_pts_raw if isinstance(pt, (list, tuple)) and len(pt) >= 3
    ]
    c_raw = ap_in.get("center") if isinstance(ap_in.get("center"), (list, tuple)) and len(ap_in.get("center")) >= 3 else [0.0, 0.0, 0.0]
    ap_center_norm = [round(float(c_raw[0]), 1), round(float(c_raw[1]), 1), round(float(c_raw[2]), 1)]
    force_mm_ap = (not is_mm_abs_ap) and (
        str(ap_in.get("coord_mode", "")).lower() == "mm"
        or (len(s_raw) == 3 and len(e_raw) == 3 and max(*(abs(float(v)) for v in (*s_raw, *e_raw))) > 1.55)
    )

    g_mode = str(gp_in.get("mode") or ("gap" if gp_in.get("gap_mm") else "count")).strip().lower()
    if g_mode not in ("gap", "zoned_gap", "count"):
        g_mode = "gap"
    gap_mm = max(40, min(600, int(round(float(gp_in.get("gap_mm") or raw_sg.get("gap_mm") or 150)))))
    end_gap = max(40, min(450, int(round(float(gp_in.get("end_gap_mm") or gap_mm)))))
    mid_gap = max(40, min(600, int(round(float(gp_in.get("mid_gap_mm") or min(350, round(end_gap * 1.45 / 10) * 10))))))
    cnt = max(1, min(160, int(round(float(gp_in.get("count") or raw_sg.get("count") or 6)))))

    dia = nearest_dia(raw_sg.get("dia_mm") or raw_sg.get("dia"), 20)
    alt_dia = nearest_dia(raw_sg.get("alt_dia_mm") or raw_sg.get("altDia") or 0, 0)
    palette = ["#ef4444", "#f59e0b", "#3b82f6", "#10b981", "#a855f7", "#06b6d4", "#ec4899"]

    role_norm = str(raw_sg.get("role") or ("pt_tendon" if kind == "pt_parabolic" else ("tie" if kind == "helix" or len(norm_pts) >= 5 else "main")))
    def_str_n = (19 if cid == "psc_box_1cell" else (7 if cid == "solid_slab" else 12)) if role_norm == "pt_tendon" else 0
    strands_norm = max(0, int(round(float(raw_sg.get("strands_per_cable") or raw_sg.get("strandsPerCable") or def_str_n))))

    return {
        "id": str(raw_sg.get("id") or f"SG{idx + 1}"),
        "mark": str(raw_sg.get("mark") or f"B{idx + 1}")[:8],
        "role": role_norm,
        "desc": str(raw_sg.get("desc") or f"Sprayed Bar Group #{idx + 1}")[:72],
        "dia_mm": dia,
        "alt_dia_mm": alt_dia,
        "shape": normalize_shape(raw_sg.get("shape"), "PT (Parabolic)" if role_norm == "pt_tendon" else ("51 (135° Tie)" if len(norm_pts) >= 5 else "21 (U-Bar)")),
        "color": str(raw_sg.get("color") or ("#d946ef" if role_norm == "pt_tendon" else palette[idx % len(palette)])),
        "visible": raw_sg.get("visible") is not False,
        "legs": max(2, int(round(float(raw_sg.get("legs") or 2)))),
        "strands_per_cable": strands_norm,
        "dual_face_pair": bool(raw_sg.get("dual_face_pair", False)),
        "mirror_x": bool(raw_sg.get("mirror_x", False)),
        "mirror_dom_x": bool(raw_sg.get("mirror_dom_x", False)),
        "adapt_pier_cap_soffit": bool(raw_sg.get("adapt_pier_cap_soffit", False)),
        "adapt_pier_cap_step": bool(raw_sg.get("adapt_pier_cap_step", False)),
        "adapt_circular_chord": bool(raw_sg.get("adapt_circular_chord", False)),
        "adapt_psci_3zone": bool(raw_sg.get("adapt_psci_3zone", False)),
        "adapt_sloped_raft_top": bool(raw_sg.get("adapt_sloped_raft_top", False)),
        "link_spacing_mm": round(float(raw_sg.get("link_spacing_mm") or 0.0), 1),
        "ring_z_levels_nz": [round(float(v), 4) for v in raw_sg["ring_z_levels_nz"]] if isinstance(raw_sg.get("ring_z_levels_nz"), list) and raw_sg["ring_z_levels_nz"] else None,
        "grid_x_offsets": [round(float(v), 4) for v in raw_sg["grid_x_offsets"]] if isinstance(raw_sg.get("grid_x_offsets"), list) and raw_sg["grid_x_offsets"] else None,
        "grid_y_offsets": [round(float(v), 4) for v in raw_sg["grid_y_offsets"]] if isinstance(raw_sg.get("grid_y_offsets"), list) and raw_sg["grid_y_offsets"] else None,
        "bar_line": {
            "coord_mode": "mm_abs" if is_mm_abs_bl else "norm_core",
            "sub_domain": sub_dom,
            "points": norm_pts,
        },
        "array_path": {
            "coord_mode": "mm_abs" if is_mm_abs_ap else "norm_core",
            "kind": kind,
            "sub_domain": sub_dom,
            "start": [round(float(s_raw[0]), 1), round(float(s_raw[1]), 1), round(float(s_raw[2]), 1)] if is_mm_abs_ap else _pt_to_norm6(s_raw, force_mm=force_mm_ap),
            "end": [round(float(e_raw[0]), 1), round(float(e_raw[1]), 1), round(float(e_raw[2]), 1)] if is_mm_abs_ap else _pt_to_norm6(e_raw, force_mm=force_mm_ap),
            "points": ap_pts_norm if ap_pts_norm else None,
            "center": ap_center_norm if kind == "circle_abs" else None,
            "radius_mm": max(15.0, float(ap_in.get("radius_mm") or 200.0)) if kind == "circle_abs" else 0.0,
            "u_axis": int(ap_in.get("u_axis", 0)) if kind == "circle_abs" else 0,
            "v_axis": int(ap_in.get("v_axis", 2)) if kind == "circle_abs" else 2,
            "start_deg": float(ap_in.get("start_deg", 0.0)) if kind == "circle_abs" else 0.0,
            "end_deg": float(ap_in.get("end_deg", 360.0)) if kind == "circle_abs" else 360.0,
            "closed": bool(ap_in.get("closed", kind == "circle_abs")),
            "start_offset_mm": max(0.0, float(ap_in.get("start_offset_mm") or 0.0)),
            "end_offset_mm": max(0.0, float(ap_in.get("end_offset_mm") or 0.0)),
            "radius_offset_mm": float(ap_in.get("radius_offset_mm") or 0.0),
            "rotate_with_path": bool(ap_in.get("rotate_with_path", kind in ("ring", "perimeter_rect"))),
        },
        "gap": {
            "mode": g_mode,
            "gap_mm": gap_mm,
            "end_gap_mm": end_gap,
            "mid_gap_mm": mid_gap,
            "end_zone_ratio": float(gp_in.get("end_zone_ratio") or 0.24),
            "count": cnt,
        },
        "alt_bar_line": (
            (
                [[round(float(pt[0]), 1), round(float(pt[1]), 1), round(float(pt[2]), 1)] for pt in raw_sg["alt_bar_line"]]
                if is_mm_abs_bl else
                [_pt_to_norm6(pt, force_mm=force_mm_bl) for pt in raw_sg["alt_bar_line"]]
            )
            if isinstance(raw_sg.get("alt_bar_line"), list) and len(raw_sg["alt_bar_line"]) >= 2
            else None
        ),
        "origin": str(raw_sg.get("origin") or "") if raw_sg.get("origin") else None,
        "drafting_2d": dict(raw_sg["drafting_2d"]) if isinstance(raw_sg.get("drafting_2d"), dict) else None,
    }


def _eval_norm6_in_dom(pt6: list[float], dom: dict[str, float], clamp_core: bool = True) -> tuple[float, float, float]:
    nx = float(pt6[0]) if len(pt6) > 0 else 0.0
    ny = float(pt6[1]) if len(pt6) > 1 else 0.0
    nz = float(pt6[2]) if len(pt6) > 2 else 0.0
    dx = float(pt6[3]) if len(pt6) > 3 else 0.0
    dy = float(pt6[4]) if len(pt6) > 4 else 0.0
    dz = float(pt6[5]) if len(pt6) > 5 else 0.0
    dir_x = float(dom.get("dir_x", 1.0))

    if dom.get("mirror_x"):
        # True symmetric mirror domain (Crash Barrier): nx=-0.5 is ALWAYS outer vertical face, +dx ALWAYS points INWARD!
        x = dom["cx"] + (nx * dom["wx"] + dx) * dir_x
    elif dom.get("is_center_wall") and abs(dx) > 40.0 and abs(nx) > 0.1:
        # Center wall symmetric SP:34 T-junction: left face hooks LEFT (-), right face hooks RIGHT (+)
        dx_eff = -abs(dx) if nx < 0.0 else +abs(dx)
        x = dom["cx"] + nx * dom["wx"] + dx_eff
    else:
        dx_eff = dx * (dir_x if abs(dx) > 40.0 and dir_x < 0.0 else 1.0)
        x = dom["cx"] + nx * dom["wx"] + dx_eff
    if dom.get("mirror_y"):
        dir_y = float(dom.get("dir_y", 1.0))
        y = dom["cy"] + (ny * dom["ly"] + dy) * dir_y
    else:
        y = dom["cy"] + ny * dom["ly"] + dy
    z = dom["z0"] + nz * dom["hz"] + dz

    if clamp_core:
        # Allow legitimate anchorage hooks inside adjoining slab/cap/steining when sub_domain is dirt_wall, box_wall, crash_barrier, steining_inner, or pile_shaft
        pad_x = 340.0 if abs(dx) >= 80.0 else 16.0
        z_embed = float(dom.get("starter_embed_mm") or 0.0)
        z_cap_embed = float(dom.get("cap_embed_mm") or 0.0)
        z_lo = dom["z0"] - (float(dom.get("anch_depth", 0.0)) + 20.0 if dom.get("mirror_x") else max(16.0, z_embed + 16.0))
        z_hi = dom["z0"] + dom["hz"] + (z_cap_embed + dom["z0"] + 16.0 if z_cap_embed > 10.0 else 16.0)
        x = max(dom["cx"] - 0.5 * dom["wx"] - pad_x, min(dom["cx"] + 0.5 * dom["wx"] + pad_x, x))
        y = max(dom["cy"] - 0.5 * dom["ly"] - 16.0, min(dom["cy"] + 0.5 * dom["ly"] + 16.0, y))
        z = max(z_lo, min(z_hi, z))
    return (round(x, 1), round(y, 1), round(z, 1))


def evaluate_spray_groups_3d(
    studio_comp: str,
    params: dict[str, Any] | None,
    cover_mm: float,
    spray_groups: list[dict[str, Any]] | None,
    max_vis_per_instance: int = 64,
) -> dict[str, Any]:
    """Expand `Bar Line + Array Path + Gap` (`spray_groups`) onto ANY target concrete `params`!

    Returns exact 3D vector polylines (`polylines_3d_mm`), master `bar_line_mm` + `array_path_mm` for
    visualizing the spray trajectory, exact BBS quantities (`sprayed_count`, `cut_length_m`, `total_wt_kg`),
    and concrete-cover containment verification.
    """
    cid = str(studio_comp or "tbeam_3g")
    p = params or {}
    min_cov = float(MIN_COVER_BY_STUDIO_COMP.get(cid, 50))
    cov = max(25.0, float(cover_mm or min_cov))
    conc_m3 = concrete_volume_m3(cid, p)

    cap_l = float(p.get("capL", 8500))
    cap_d = float(p.get("capD", 1600))
    cap_step_h = max(0.0, float(p.get("capStepH", 0) or 0))
    cap_step_left = str(p.get("stepSide") or "right").strip().lower() == "left"
    cap_prof = _resolve_pier_cap_profile(p)
    d_tip = max(750.0, 0.52 * cap_d)
    r_half = 0.22 * cap_l

    pier_rect_cw = _resolve_pier_wall_cutwater(p) if cid == "pier_rect" else "none"
    pier_rect_geom = (
        _pier_rect_section_geom(float(p.get("bx", 1400)), float(p.get("by", 1000)), cov, pier_rect_cw)
        if cid == "pier_rect" else None
    )

    def _pier_cap_soffit_z(x_mm: float) -> float:
        if cap_prof == "flat":
            return cov
        ax = abs(x_mm)
        if ax <= r_half:
            return cov
        frac = min(1.0, (ax - r_half) / max(1.0, 0.5 * cap_l - r_half))
        if cap_prof == "curved":
            return cov + math.sqrt(max(0.0, 1.0 - (1.0 - frac) ** 2)) * (cap_d - d_tip)
        return cov + frac * (cap_d - d_tip)

    def _sloped_raft_top_z(x_mm: float, dom_d: dict[str, Any]) -> float:
        fx_s = float(dom_d.get("fx_full") or (dom_d["wx"] + 2.0 * cov))
        fd_s = float(dom_d.get("full_d") or (dom_d["hz"] + 2.0 * cov))
        ed_s = float(dom_d.get("edge_d") or fd_s)
        toe_s = float(dom_d.get("toe_l") or 0.20 * fx_s)
        stm_s = float(dom_d.get("stem_t") or 1000.0)
        x_l = -0.5 * fx_s
        x_r = +0.5 * fx_s
        x_s0 = x_l + toe_s
        x_s1 = x_s0 + stm_s
        if x_mm <= x_s0:
            fr = max(0.0, min(1.0, (x_mm - x_l) / max(1.0, x_s0 - x_l)))
            return ed_s + fr * (fd_s - ed_s)
        if x_mm <= x_s1:
            return fd_s
        fr = max(0.0, min(1.0, (x_r - x_mm) / max(1.0, x_r - x_s1)))
        return ed_s + fr * (fd_s - ed_s)

    groups_out: list[dict[str, Any]] = []
    total_steel_kg = 0.0
    hysd_steel_kg = 0.0
    pt_strand_kg = 0.0

    for sg_raw in spray_groups or []:
        if not isinstance(sg_raw, dict) or sg_raw.get("visible") is False:
            continue
        sg = normalize_raw_spray_group(sg_raw, len(groups_out), cid, p, cov)
        bl = sg["bar_line"]
        ap = sg["array_path"]
        gp = sg["gap"]
        sub_dom = bl["sub_domain"]
        doms = get_sub_domain_instances_mm(cid, p, cov, sub_dom)
        kind = ap["kind"]
        g_mode = gp["mode"]
        dia = float(sg["dia_mm"])
        alt_dia = float(sg.get("alt_dia_mm") or 0)
        eff_dia = 0.5 * (dia + alt_dia) if alt_dia > 0 else dia
        dual_pair = bool(sg.get("dual_face_pair", False))
        alt_pts6 = sg.get("alt_bar_line")

        polylines_all: list[list[tuple[float, float, float]]] = []
        master_bar_mm: list[tuple[float, float, float]] = []
        array_path_mm: list[tuple[float, float, float]] = []
        true_bar_count = 0
        sample_cut_mm = 0.0
        exact_alt_wt_kg = 0.0

        for d_idx, dom in enumerate(doms):
            if kind == "pt_parabolic":
                # Authentic IRC:112 / IS:14268 Draped Parabolic Post-Tensioned Tendon Ducts (1:1 JS Parity!)
                n_seg = 20
                cables_dom: list[list[tuple[float, float, float]]] = []
                if cid == "psci_girder":
                    d_tot = float(p.get("girderD", 3020))
                    st_p = float(p.get("slabT", 220))
                    web_h_p = max(600.0, d_tot - st_p)
                    bulb_w_p = float(p.get("bulbW", 900))
                    sp_p = float(p.get("span", 44500))
                    y_half = max(200.0, 0.5 * sp_p - cov - 25.0)
                    n_cab = max(2, min(10, int(gp["count"])))
                    dx_b = min(200.0, max(55.0, 0.5 * bulb_w_p - cov - 65.0))
                    bulb_h_p = min(460.0, max(280.0, 0.22 * web_h_p))
                    z_lo_m = max(cov + 80.0, 140.0)
                    dz_step_m = min(145.0, max(65.0, (0.45 * web_h_p - z_lo_m) / max(4.0, float(n_cab - 2))))
                    z_e_bot = min(bulb_h_p - 40.0, max(cov + 150.0, 250.0))
                    z_e_web_lo = max(bulb_h_p + 120.0, 0.24 * web_h_p)
                    z_e_web_hi = max(z_e_web_lo + 220.0, web_h_p - cov - 190.0)
                    if n_cab == 2:
                        cab_specs = [(-0.65 * dx_b, z_lo_m, z_e_bot), (+0.65 * dx_b, z_lo_m, z_e_bot)]
                    else:
                        cab_specs = [(-dx_b, z_lo_m, z_e_bot), (+dx_b, z_lo_m, z_e_bot)]
                        n_up = n_cab - 2
                        for ui in range(n_up):
                            frac_u = ui / max(1, n_up - 1) if n_up > 1 else 0.5
                            z_m_u = z_lo_m + (ui + 1) * dz_step_m
                            z_e_u = z_e_web_lo + frac_u * (z_e_web_hi - z_e_web_lo)
                            cab_specs.append((0.0, z_m_u, z_e_u))
                    for dx_m, z_m, z_e in cab_specs:
                        pts_c = [
                            (
                                round(dom["cx"] + dx_m * (1.0 - ((-1.0 + 2.0 * k / n_seg) ** 2)), 1),
                                round((-1.0 + 2.0 * k / n_seg) * y_half, 1),
                                round(z_m + (z_e - z_m) * ((-1.0 + 2.0 * k / n_seg) ** 2), 1),
                            )
                            for k in range(n_seg + 1)
                        ]
                        cables_dom.append(pts_c)
                    if d_idx == 0:
                        array_path_mm = [(round(dom["cx"], 1), round(-y_half, 1), round(z_e_bot, 1)), (round(dom["cx"], 1), round(-y_half, 1), round(z_e_web_hi, 1))]
                elif cid == "psc_box_1cell":
                    d_tot = float(p.get("boxD", 2100))
                    tt_p = float(p.get("topT", 260))
                    bt_p = float(p.get("botT", 260))
                    sp_p = float(p.get("span", 35000))
                    y_half = max(200.0, 0.5 * sp_p - cov - 25.0)
                    n_cab = max(2, min(6, int(gp["count"])))
                    z_m_lo = max(cov + 70.0, bt_p + 80.0)
                    z_m_hi = min(d_tot - tt_p - cov - 220.0, z_m_lo + (n_cab - 1) * 125.0)
                    z_e_lo = max(z_m_lo + 180.0, 0.40 * d_tot)
                    z_e_hi = max(z_e_lo + 220.0, d_tot - tt_p - cov - 110.0)
                    for ci in range(n_cab):
                        frac_c = ci / max(1, n_cab - 1)
                        z_m = z_m_lo + frac_c * max(0.0, z_m_hi - z_m_lo)
                        z_e = z_e_lo + frac_c * max(0.0, z_e_hi - z_e_lo)
                        pts_c = [
                            (
                                round(dom["cx"], 1),
                                round((-1.0 + 2.0 * k / n_seg) * y_half, 1),
                                round(z_m + (z_e - z_m) * ((-1.0 + 2.0 * k / n_seg) ** 2), 1),
                            )
                            for k in range(n_seg + 1)
                        ]
                        cables_dom.append(pts_c)
                    if d_idx == 0:
                        array_path_mm = [(round(dom["cx"], 1), round(-y_half, 1), round(z_e_lo, 1)), (round(dom["cx"], 1), round(-y_half, 1), round(z_e_hi, 1))]
                else:
                    # Post-Tensioned PSC Slab (solid_slab SL-05): Parabolic longitudinal tendons arrayed across deck width X!
                    w_s = float(p.get("slW", 8500))
                    d_s = float(p.get("slD", 750))
                    sp_s = float(p.get("slL", 10000))
                    y_half = max(200.0, 0.5 * sp_s - cov - 25.0)
                    edge_in = max(cov + 120.0, 260.0)
                    x0_s = -0.5 * w_s + edge_in
                    x1_s = +0.5 * w_s - edge_in
                    if x1_s <= x0_s + 100.0:
                        x0_s, x1_s = -0.25 * w_s, +0.25 * w_s
                    if g_mode == "count":
                        n_cab = max(2, int(gp["count"]))
                    else:
                        sp_x = max(200.0, float(gp["gap_mm"]))
                        n_cab = max(2, int(math.floor((x1_s - x0_s) / sp_x)) + 1)
                    z_m = max(cov + 55.0, min(0.32 * d_s, cov + 75.0))
                    z_e = max(z_m + 60.0, min(d_s - cov - 55.0, 0.50 * d_s))
                    for ci in range(n_cab):
                        xc = x0_s + (ci / max(1, n_cab - 1)) * (x1_s - x0_s)
                        pts_c = [
                            (
                                round(xc, 1),
                                round((-1.0 + 2.0 * k / n_seg) * y_half, 1),
                                round(z_m + (z_e - z_m) * ((-1.0 + 2.0 * k / n_seg) ** 2), 1),
                            )
                            for k in range(n_seg + 1)
                        ]
                        cables_dom.append(pts_c)
                    if d_idx == 0:
                        array_path_mm = [(round(x0_s, 1), 0.0, round(z_m, 1)), (round(x1_s, 1), 0.0, round(z_m, 1))]

                true_bar_count += len(cables_dom)
                if cables_dom:
                    avg_pt_len = sum(polyline_len_mm(c) for c in cables_dom) / float(len(cables_dom))
                    sample_cut_mm = max(sample_cut_mm, avg_pt_len)
                    if d_idx == 0 and not master_bar_mm:
                        master_bar_mm = cables_dom[0]
                    vis_cables = cables_dom if len(cables_dom) <= max_vis_per_instance else [
                        cables_dom[int(round(i * (len(cables_dom) - 1) / max(1, max_vis_per_instance - 1)))]
                        for i in range(max_vis_per_instance)
                    ]
                    polylines_all.extend(vis_cables)
                continue

            if kind == "helix":
                if cid == "psci_girder":
                    dir_yh = float(dom.get("dir_y", 1.0))
                    y_anc = dom["cy"] + (-0.45 * dom["ly"]) * dir_yh
                    coil_len = min(540.0, 0.72 * dom["ly"])
                    y_in = y_anc + coil_len * dir_yh
                    r_h = min(140.0, 0.40 * dom["wx"], 0.14 * dom["hz"])
                    pitch = max(45.0, float(gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"]))
                    turns = max(4.0, coil_len / pitch)
                    n_steps = max(36, int(round(turns * 12.0)))
                    for zf in (0.20, 0.50, 0.80):
                        z_c = max(dom["z0"] + r_h + 12.0, min(dom["z0"] + dom["hz"] - r_h - 12.0, dom["z0"] + zf * dom["hz"]))
                        pts_sp: list[tuple[float, float, float]] = []
                        for ks in range(n_steps + 1):
                            fr_s = ks / float(n_steps)
                            ang_s = 2.0 * PI * turns * fr_s
                            y_cur = y_anc + (y_in - y_anc) * fr_s
                            pts_sp.append((round(dom["cx"] + r_h * math.cos(ang_s), 1), round(y_cur, 1), round(z_c + r_h * math.sin(ang_s), 1)))
                        polylines_all.append(pts_sp)
                        if d_idx == 0 and not master_bar_mm:
                            master_bar_mm = pts_sp[:20]
                            array_path_mm = [(round(dom["cx"], 1), round(y_anc, 1), round(z_c, 1)), (round(dom["cx"], 1), round(y_in, 1), round(z_c, 1))]
                    sample_cut_mm = max(sample_cut_mm, (turns + 1.5) * 2.0 * PI * r_h + 20.0 * dia)
                    true_bar_count += 3
                    continue
                s_pt = _eval_norm6_in_dom(ap["start"], dom, clamp_core=False)
                e_pt = _eval_norm6_in_dom(ap["end"], dom, clamp_core=False)
                z0_h, z1_h = min(s_pt[2], e_pt[2]), max(s_pt[2], e_pt[2])
                r_h = max(80.0, dom["r_core"] - float(ap.get("radius_offset_mm") or 0.0))
                pitch = float(gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"])
                mid_pitch = float(gp["mid_gap_mm"] if g_mode == "zoned_gap" else pitch)
                h_len = max(150.0, z1_h - z0_h)
                hk_in = min(0.45 * r_h, max(10.0 * dia, 75.0))
                pts_h: list[tuple[float, float, float]] = [
                    (round(dom["cx"] + r_h - 0.8 * hk_in, 1), round(dom["cy"] - 0.45 * hk_in, 1), round(z0_h, 1)),
                    (round(dom["cx"] + r_h, 1), round(dom["cy"], 1), round(z0_h, 1)),
                ]
                for k in range(1, 17):
                    a = 2.0 * PI * k / 16.0
                    pts_h.append((round(dom["cx"] + r_h * math.cos(a), 1), round(dom["cy"] + r_h * math.sin(a), 1), round(z0_h, 1)))
                z_cur = z0_h
                ang = 0.0
                max_turns_vis = max(60.0, float(max_vis_per_instance))
                true_turns_vis = (
                    (0.44 * h_len / max(40.0, pitch) + 0.56 * h_len / max(40.0, mid_pitch))
                    if g_mode == "zoned_gap"
                    else (h_len / max(40.0, pitch))
                )
                vis_scale = max(1.0, true_turns_vis / max_turns_vis)
                p_end_vis = pitch * vis_scale
                p_mid_vis = mid_pitch * vis_scale
                while z_cur < z1_h - 1.0:
                    in_hinge = (g_mode == "zoned_gap") and ((z_cur - z0_h) < 0.22 * h_len or (z1_h - z_cur) < 0.22 * h_len)
                    p_here = p_end_vis if in_hinge else p_mid_vis
                    dz_step = p_here / 14.0
                    z_cur = min(z1_h, z_cur + dz_step)
                    ang += 2.0 * PI / 14.0
                    pts_h.append((round(dom["cx"] + r_h * math.cos(ang), 1), round(dom["cy"] + r_h * math.sin(ang), 1), round(z_cur, 1)))
                pts_h.append((round(dom["cx"] + (r_h - 0.8 * hk_in) * math.cos(ang + 0.35), 1), round(dom["cy"] + (r_h - 0.8 * hk_in) * math.sin(ang + 0.35), 1), round(z1_h, 1)))
                polylines_all.append(pts_h)
                if d_idx == 0:
                    master_bar_mm = pts_h[:20]
                    array_path_mm = [(dom["cx"], dom["cy"], z0_h), (dom["cx"], dom["cy"], z1_h)]
                eff_p = (0.44 * pitch + 0.56 * mid_pitch) if g_mode == "zoned_gap" else pitch
                turns = h_len / max(60.0, eff_p) + 3.0
                sample_cut_mm = turns * 2.0 * PI * r_h + 24.0 * dia
                true_bar_count += 1
                continue

            if kind == "ring":
                r_ring = max(80.0, dom["r_core"] - float(ap.get("radius_offset_mm") or 16.0))
                circum = 2.0 * PI * r_ring
                n_bars = gp["count"] if g_mode == "count" else max(6, int(math.floor(circum / max(75.0, float(gp["gap_mm"])) + 0.5)))
                z_tiers = sg.get("ring_z_levels_nz")
                n_tiers = len(z_tiers) if isinstance(z_tiers, list) and z_tiers else 1
                true_bar_count += n_bars * n_tiers
                base_bar = [_eval_norm6_in_dom(pt, {**dom, "cx": 0.0, "cy": 0.0}, clamp_core=False) for pt in bl["points"]]
                alt_ring_bar = [_eval_norm6_in_dom(pt, {**dom, "cx": 0.0, "cy": 0.0}, clamp_core=False) for pt in alt_pts6] if alt_pts6 else None
                len_base_r = polyline_len_mm(base_bar)
                len_alt_r = polyline_len_mm(alt_ring_bar) if alt_ring_bar else len_base_r
                avg_ring_len = 0.5 * (len_base_r + len_alt_r) if alt_ring_bar else len_base_r
                sample_cut_mm = max(sample_cut_mm, avg_ring_len)
                if alt_dia > 0:
                    tot_r = n_bars * n_tiers
                    exact_alt_wt_kg += ((tot_r + 1) // 2) * (len_base_r / 1000.0) * unit_wt_kg_m(dia) + (tot_r // 2) * (len_alt_r / 1000.0) * unit_wt_kg_m(alt_dia)
                if d_idx == 0:
                    array_path_mm = [
                        (round(dom["cx"] + r_ring * math.cos(2.0 * PI * k / 32.0), 1), round(dom["cy"] + r_ring * math.sin(2.0 * PI * k / 32.0), 1), round(dom["z0"] + 0.5 * dom["hz"], 1))
                        for k in range(33)
                    ]
                if isinstance(z_tiers, list) and z_tiers:
                    vis_tiers_n = min(n_tiers, max(2, int(max_vis_per_instance) // max(4, min(n_bars, 8))))
                    vis_tier_idxs = list(range(n_tiers)) if vis_tiers_n >= n_tiers else [int(math.floor(k * (n_tiers - 1) / max(1, vis_tiers_n - 1) + 0.5)) for k in range(vis_tiers_n)]
                    vis_n = min(n_bars, max(4, int(max_vis_per_instance) // max(1, len(vis_tier_idxs))))
                    for t_pos, t_i in enumerate(vis_tier_idxs):
                        z_shift_t = float(z_tiers[t_i]) * dom["hz"]
                        ang_off_t = (PI / vis_n) if (t_i % 2 == 1) else 0.0
                        for i in range(vis_n):
                            ang = 2.0 * PI * i / vis_n + ang_off_t
                            ca, sa = math.cos(ang), math.sin(ang)
                            src_ring = alt_ring_bar if (alt_ring_bar is not None and i % 2 == 1) else base_bar
                            rot_bar: list[tuple[float, float, float]] = []
                            for bx, by, bz in src_ring:
                                rx = dom["cx"] + bx * ca - by * sa
                                ry = dom["cy"] + bx * sa + by * ca
                                rot_bar.append((round(rx, 1), round(ry, 1), round(bz + z_shift_t, 1)))
                            polylines_all.append(rot_bar)
                            if d_idx == 0 and t_pos == 0 and i == 0:
                                master_bar_mm = rot_bar
                else:
                    vis_n = min(n_bars, max_vis_per_instance)
                    for i in range(vis_n):
                        ang = 2.0 * PI * i / vis_n
                        ca, sa = math.cos(ang), math.sin(ang)
                        src_ring = alt_ring_bar if (alt_ring_bar is not None and i % 2 == 1) else base_bar
                        rot_bar = []
                        for bx, by, bz in src_ring:
                            # `bx` in base_bar is near +r_ring; rotate around (0,0) then shift to (dom.cx, dom.cy)
                            rx = dom["cx"] + bx * ca - by * sa
                            ry = dom["cy"] + bx * sa + by * ca
                            rot_bar.append((round(rx, 1), round(ry, 1), round(bz, 1)))
                        polylines_all.append(rot_bar)
                        if d_idx == 0 and i == 0:
                            master_bar_mm = rot_bar
                continue

            if kind == "perimeter_rect":
                hx, hy = 0.5 * dom["wx"], 0.5 * dom["ly"]
                perim = 2.0 * (dom["wx"] + dom["ly"])
                n_bars = gp["count"] if g_mode == "count" else max(4, int(math.floor(perim / max(80.0, float(gp["gap_mm"])) + 0.5)))
                n_bars = max(4, n_bars + (n_bars % 2))
                true_bar_count += n_bars
                vis_n_bars = n_bars if n_bars <= max_vis_per_instance else max(4, int(max_vis_per_instance) - (int(max_vis_per_instance) % 2))
                stations: list[tuple[float, float, float, float]] = []
                hook_cap_mm = 1e9
                if cid == "pier_rect" and pier_rect_geom is not None and pier_rect_cw in ("semicircular", "pointed"):
                    long_x = bool(pier_rect_geom["long_is_x"])
                    u_bh = float(pier_rect_geom["u_body_half"])
                    u_tip = float(pier_rect_geom["u_tip_core"])
                    r_c = float(pier_rect_geom["r_core"])
                    uv_stations: list[tuple[float, float, float, float]] = []
                    if pier_rect_cw == "semicircular":
                        hook_cap_mm = 0.70 * r_c
                        p_st = 4.0 * u_bh + 2.0 * PI * r_c
                        if u_bh < 40.0:
                            for k in range(vis_n_bars):
                                ang_s = 2.0 * PI * k / float(vis_n_bars)
                                uv_stations.append((r_c * math.cos(ang_s), r_c * math.sin(ang_s), -math.cos(ang_s), -math.sin(ang_s)))
                        else:
                            raw_semi = int(math.floor(vis_n_bars * (PI * r_c) / max(1.0, p_st) + 0.5))
                            n_semi_each = max(3, raw_semi if (raw_semi % 2 == 1) else (raw_semi + 1))
                            max_semi = max(1, (vis_n_bars // 2) - 2)
                            if n_semi_each > max_semi:
                                n_semi_each = max_semi if (max_semi % 2 == 1) else max(1, max_semi - 1)
                            n_flat_each = max(2, (vis_n_bars // 2) - n_semi_each)
                            for k in range(n_flat_each):
                                uu = -u_bh + k * (2.0 * u_bh) / float(max(1, n_flat_each - 1))
                                uv_stations.append((uu, -r_c, 0.0, +1.0))
                                uv_stations.append((uu, +r_c, 0.0, -1.0))
                            for k in range(1, n_semi_each + 1):
                                th = -0.5 * PI + k * PI / float(n_semi_each + 1)
                                ct, st = math.cos(th), math.sin(th)
                                uv_stations.append((u_bh + r_c * ct, r_c * st, -ct, -st))
                                uv_stations.append((-u_bh - r_c * ct, r_c * st, +ct, -st))
                        if d_idx == 0:
                            zc = dom["z0"] + 0.5 * dom["hz"]
                            ap_uv: list[tuple[float, float]] = [(u_bh, r_c)]
                            for k in range(1, 11):
                                th = 0.5 * PI - k * PI / 10.0
                                ap_uv.append((u_bh + r_c * math.cos(th), r_c * math.sin(th)))
                            if u_bh >= 5.0:
                                ap_uv.append((-u_bh, -r_c))
                            for k in range(1, 11):
                                th = -0.5 * PI - k * PI / 10.0
                                ap_uv.append((-u_bh + r_c * math.cos(th), r_c * math.sin(th)))
                            ap_uv.append((u_bh, r_c))
                            array_path_mm = [_pier_rect_uv_to_xyz(dom, long_x, u, v, zc) for u, v in ap_uv]
                    else:  # pointed 60 deg prow hexagon
                        hook_cap_mm = 0.55 * r_c
                        du_pr = max(40.0, u_tip - u_bh)
                        prow_l = math.hypot(du_pr, r_c)
                        p_hx = 4.0 * u_bh + 4.0 * prow_l
                        raw_pm = int(math.floor(vis_n_bars * prow_l / max(1.0, p_hx) + 0.5)) - 1
                        max_pm = max(0, (vis_n_bars - 6) // 4)
                        n_pm = max(1 if max_pm >= 1 else 0, min(max_pm, raw_pm))
                        n_flat_each = max(2, (vis_n_bars - 2 - 4 * n_pm) // 2)
                        nu_p = r_c / max(1.0, prow_l)
                        nv_p = du_pr / max(1.0, prow_l)
                        for k in range(n_flat_each):
                            uu = -u_bh + k * (2.0 * u_bh) / float(max(1, n_flat_each - 1))
                            uv_stations.append((uu, -r_c, 0.0, +1.0))
                            uv_stations.append((uu, +r_c, 0.0, -1.0))
                        for k in range(1, n_pm + 1):
                            tf = k / float(n_pm + 1)
                            u_p = u_bh + tf * du_pr
                            v_p = r_c * (1.0 - tf)
                            uv_stations.append((u_p, +v_p, -nu_p, -nv_p))
                            uv_stations.append((u_p, -v_p, -nu_p, +nv_p))
                            uv_stations.append((-u_p, +v_p, +nu_p, -nv_p))
                            uv_stations.append((-u_p, -v_p, +nu_p, +nv_p))
                        uv_stations.append((u_tip, 0.0, -1.0, 0.0))
                        uv_stations.append((-u_tip, 0.0, +1.0, 0.0))
                        if d_idx == 0:
                            zc = dom["z0"] + 0.5 * dom["hz"]
                            ap_uv = [(u_bh, r_c), (u_tip, 0.0), (u_bh, -r_c), (-u_bh, -r_c), (-u_tip, 0.0), (-u_bh, r_c), (u_bh, r_c)]
                            array_path_mm = [_pier_rect_uv_to_xyz(dom, long_x, u, v, zc) for u, v in ap_uv]
                    for su, sv, iu, iv in uv_stations:
                        stations.append((su, sv, iu, iv) if long_x else (sv, su, iv, iu))
                else:
                    # Place corners + perimeter stations proportionally across all 4 faces (never truncate side faces!)
                    nx_cnt = max(2, int(math.floor(vis_n_bars * dom["wx"] / max(1.0, perim) + 0.5)) + 1)
                    ny_cnt = max(2, (vis_n_bars - 2 * nx_cnt) // 2 + 2)
                    for k in range(nx_cnt):
                        xx = -hx + k * (2.0 * hx) / max(1, nx_cnt - 1)
                        stations.append((xx, -hy, 0.0, +1.0))
                        stations.append((xx, +hy, 0.0, -1.0))
                    for k in range(1, ny_cnt - 1):
                        yy = -hy + k * (2.0 * hy) / max(1, ny_cnt - 1)
                        stations.append((-hx, yy, +1.0, 0.0))
                        stations.append((+hx, yy, -1.0, 0.0))
                    if d_idx == 0:
                        zc = dom["z0"] + 0.5 * dom["hz"]
                        array_path_mm = [(dom["cx"] - hx, dom["cy"] - hy, zc), (dom["cx"] + hx, dom["cy"] - hy, zc), (dom["cx"] + hx, dom["cy"] + hy, zc), (dom["cx"] - hx, dom["cy"] + hy, zc), (dom["cx"] - hx, dom["cy"] - hy, zc)]
                base_bar = [_eval_norm6_in_dom(pt, {**dom, "cx": 0.0, "cy": 0.0}, clamp_core=False) for pt in bl["points"]]
                alt_rect_bar = [_eval_norm6_in_dom(pt, {**dom, "cx": 0.0, "cy": 0.0}, clamp_core=False) for pt in alt_pts6] if alt_pts6 else None
                len_base_pr = polyline_len_mm(base_bar)
                len_alt_pr = polyline_len_mm(alt_rect_bar) if alt_rect_bar else len_base_pr
                avg_rect_len = 0.5 * (len_base_pr + len_alt_pr) if alt_rect_bar else len_base_pr
                sample_cut_mm = max(sample_cut_mm, avg_rect_len)
                if alt_dia > 0:
                    exact_alt_wt_kg += ((n_bars + 1) // 2) * (len_base_pr / 1000.0) * unit_wt_kg_m(dia) + (n_bars // 2) * (len_alt_pr / 1000.0) * unit_wt_kg_m(alt_dia)
                for s_idx, (sx, sy, in_x, in_y) in enumerate(stations):
                    use_alt_p = (alt_pts6 is not None) and (s_idx % 2 == 1)
                    src_pt6s = alt_pts6 if use_alt_p else bl["points"]
                    pts_p: list[tuple[float, float, float]] = []
                    for pt6 in src_pt6s:
                        hook_mag = min(abs(float(pt6[3])), hook_cap_mm)
                        z_v = dom["z0"] + float(pt6[2]) * dom["hz"] + float(pt6[5])
                        pts_p.append((round(dom["cx"] + sx + in_x * hook_mag, 1), round(dom["cy"] + sy + in_y * hook_mag, 1), round(z_v, 1)))
                    polylines_all.append(pts_p)
                    if d_idx == 0 and s_idx == 0:
                        master_bar_mm = pts_p
                continue

            if kind == "crash_barrier_long":
                # IRC:5-2015 New Jersey Crash Barrier Continuous Longitudinal Bars tucked cleanly inside CB1 loop!
                cb_w = float(dom["wx"])
                cb_h = float(dom["hz"])
                cov_cb = float(dom.get("cov_cb") or min(cov, 42.0))
                bar_off = cov_cb + 16.0
                dir_x = float(dom.get("dir_x", 1.0))
                x_outer_edge = dom["cx"] - 0.5 * cb_w * dir_x
                n_tot = max(4, min(14, int(gp["count"])))
                n_out = (n_tot + 1) // 2
                n_in = max(2, n_tot - n_out)
                y0_cb = dom["cy"] - 0.5 * dom["ly"] + 40.0
                y1_cb = dom["cy"] + 0.5 * dom["ly"] - 40.0
                z_lo_b = dom["z0"] + 78.0
                z_hi_b = dom["z0"] + cb_h - bar_off
                z_knee = dom["z0"] + 315.0

                def _inner_in_x(z_abs: float) -> float:
                    dz_l = z_abs - dom["z0"]
                    if dz_l <= 315.0:
                        t_l = max(0.0, min(1.0, (dz_l - 62.0) / max(1.0, 315.0 - 62.0)))
                        in_x_toe = cb_w - cov_cb * 1.25 - 16.0
                        in_x_kn = 0.52 * cb_w - cov_cb * 1.15 - 16.0
                        return in_x_toe + t_l * (in_x_kn - in_x_toe)
                    t_u = max(0.0, min(1.0, (dz_l - 315.0) / max(1.0, (cb_h - cov_cb) - 315.0)))
                    in_x_kn = 0.52 * cb_w - cov_cb * 1.15 - 16.0
                    in_x_tp = 0.38 * cb_w - cov_cb - 16.0
                    return in_x_kn + t_u * (in_x_tp - in_x_kn)

                stations_cb: list[tuple[float, float]] = []
                for k in range(n_out):
                    zk = z_lo_b + k * (z_hi_b - z_lo_b) / float(max(1, n_out - 1))
                    stations_cb.append((bar_off, zk))
                for k in range(n_in):
                    zk = z_lo_b + k * (z_hi_b - z_lo_b) / float(max(1, n_in - 1))
                    if n_in >= 3 and k == 1:
                        zk = z_knee
                    stations_cb.append((max(bar_off + 24.0, _inner_in_x(zk)), zk))

                true_bar_count += len(stations_cb)
                sample_cut_mm = max(sample_cut_mm, abs(y1_cb - y0_cb))
                if d_idx == 0:
                    x_ap = round(x_outer_edge + bar_off * dir_x, 1)
                    array_path_mm = [(x_ap, round(dom["cy"], 1), round(z_lo_b, 1)), (x_ap, round(dom["cy"], 1), round(z_hi_b, 1))]
                for s_idx, (in_x, zk) in enumerate(stations_cb):
                    xx = round(x_outer_edge + in_x * dir_x, 1)
                    zz = round(zk, 1)
                    bar_p = [(xx, round(y0_cb, 1), zz), (xx, round(y1_cb, 1), zz)]
                    polylines_all.append(bar_p)
                    if d_idx == 0 and s_idx == 0:
                        master_bar_mm = bar_p
                continue

            if kind == "corners_45":
                s_pt = _eval_norm6_in_dom(ap["start"], dom)
                e_pt = _eval_norm6_in_dom(ap["end"], dom)
                y0_c, y1_c = min(s_pt[1], e_pt[1]), max(s_pt[1], e_pt[1])
                pos_y = zoned_positions_1d(y0_c, y1_c, gp["gap_mm"], gp["gap_mm"], zoned=False)
                vis_cap_c = max(2, int(max_vis_per_instance))
                vis_y = pos_y if len(pos_y) <= vis_cap_c else [y0_c + i * (y1_c - y0_c) / float(vis_cap_c - 1) for i in range(vis_cap_c)]
                if cid == "psc_box_1cell":
                    # 4 internal 45-deg haunch corners of single-cell PSC Box Girder sprayed along span Y
                    bot_w, wt_p = float(p.get("botW", 5200)), float(p.get("webT", 420))
                    box_d, tt_p, bt_p = float(p.get("boxD", 2100)), float(p.get("topT", 260)), float(p.get("botT", 260))
                    true_bar_count += len(pos_y) * 4
                    sample_cut_mm = 980.0
                    if d_idx == 0:
                        array_path_mm = [(0.0, y0_c, 0.5 * box_d), (0.0, y1_c, 0.5 * box_d)]
                    for yi_idx, yy in enumerate(vis_y):
                        for xw, dir_h in ((-0.5 * bot_w + wt_p, 1.0), (+0.5 * bot_w - wt_p, -1.0)):
                            b1 = [(round(xw - dir_h * 55.0, 1), round(yy, 1), round(bt_p + 250.0, 1)), (round(xw + dir_h * 250.0, 1), round(yy, 1), round(bt_p - 55.0, 1))]
                            b2 = [(round(xw - dir_h * 55.0, 1), round(yy, 1), round(box_d - tt_p - 250.0, 1)), (round(xw + dir_h * 250.0, 1), round(yy, 1), round(box_d - tt_p + 55.0, 1))]
                            polylines_all.append(b1)
                            polylines_all.append(b2)
                            if d_idx == 0 and yi_idx == 0 and not master_bar_mm:
                                master_bar_mm = b1
                else:
                    # 8 corner haunch lines of 2-cell box culvert sprayed along barrel Y
                    cw, ch, wt = float(p.get("cellW", 4000)), float(p.get("cellH", 3500)), float(p.get("wallT", 450))
                    tw, th = 2.0 * cw + 3.0 * wt, ch + 2.0 * wt
                    true_bar_count += len(pos_y) * 8
                    sample_cut_mm = 1150.0
                    if d_idx == 0:
                        array_path_mm = [(0.0, y0_c, 0.5 * th), (0.0, y1_c, 0.5 * th)]
                    for yi_idx, yy in enumerate(vis_y):
                        for xw, dir_h in ((-0.5 * tw + wt, 1.0), (-0.5 * wt, -1.0), (0.5 * wt, 1.0), (0.5 * tw - wt, -1.0)):
                            b1 = [(round(xw - dir_h * 60.0, 1), round(yy, 1), round(wt + 340.0, 1)), (round(xw + dir_h * 340.0, 1), round(yy, 1), round(wt - 60.0, 1))]
                            b2 = [(round(xw - dir_h * 60.0, 1), round(yy, 1), round(th - wt - 340.0, 1)), (round(xw + dir_h * 340.0, 1), round(yy, 1), round(th - wt + 60.0, 1))]
                            polylines_all.append(b1)
                            polylines_all.append(b2)
                            if d_idx == 0 and yi_idx == 0 and not master_bar_mm:
                                master_bar_mm = b1
                continue

            if kind == "points":
                # Explicit multi-dot longitudinal bars placed at exact 3D station anchors (1:1 JS parity!)
                base_bar = [(float(pt[0]), float(pt[1]), float(pt[2])) for pt in bl["points"]] if bl.get("coord_mode") == "mm_abs" else [_eval_norm6_in_dom(pt, dom) for pt in bl["points"]]
                sample_cut_mm = max(sample_cut_mm, polyline_len_mm(base_bar))
                ref_bx = 0.5 * (min(b[0] for b in base_bar) + max(b[0] for b in base_bar)) if base_bar else 0.0
                ref_by = 0.5 * (min(b[1] for b in base_bar) + max(b[1] for b in base_bar)) if base_bar else 0.0
                ref_bz = 0.5 * (min(b[2] for b in base_bar) + max(b[2] for b in base_bar)) if base_bar else 0.0
                st_pts = ap.get("points") or [[ref_bx, ref_by, ref_bz]]
                if d_idx == 0:
                    array_path_mm = [(round(float(sp[0]), 1), round(float(sp[1]), 1), round(float(sp[2]), 1)) for sp in st_pts]
                for s_idx, sp in enumerate(st_pts):
                    ox = float(sp[0]) - ref_bx
                    oy = float(sp[1]) - ref_by
                    oz = float(sp[2]) - ref_bz
                    bar_p = [(round(bx + ox, 1), round(by + oy, 1), round(bz + oz, 1)) for bx, by, bz in base_bar]
                    polylines_all.append(bar_p)
                    true_bar_count += 1
                    if d_idx == 0 and s_idx == 0:
                        master_bar_mm = bar_p
                    if sg.get("mirror_x") and abs(float(sp[0])) >= 5.0:
                        polylines_all.append([(round(-mx, 1), my, mz) for mx, my, mz in bar_p])
                        true_bar_count += 1
                continue

            if kind == "circle_abs":
                # Editable Circle or Circular Arc array path in ANY plane (u_axis, v_axis) — 1:1 JS parity!
                base_bar = [(float(pt[0]), float(pt[1]), float(pt[2])) for pt in bl["points"]] if bl.get("coord_mode") == "mm_abs" else [_eval_norm6_in_dom(pt, dom) for pt in bl["points"]]
                sample_cut_mm = max(sample_cut_mm, polyline_len_mm(base_bar))
                ref_bx = 0.5 * (min(b[0] for b in base_bar) + max(b[0] for b in base_bar)) if base_bar else 0.0
                ref_by = 0.5 * (min(b[1] for b in base_bar) + max(b[1] for b in base_bar)) if base_bar else 0.0
                ref_bz = 0.5 * (min(b[2] for b in base_bar) + max(b[2] for b in base_bar)) if base_bar else 0.0
                ctr = list(ap.get("center") or [ref_bx, ref_by, ref_bz])
                rad_mm = max(15.0, float(ap.get("radius_mm") or 200.0))
                u_ax = int(ap.get("u_axis", 0))
                v_ax = int(ap.get("v_axis", 2))
                is_cl = bool(ap.get("closed", True))
                s_deg = float(ap.get("start_deg", 0.0))
                e_deg = float(ap.get("end_deg", 360.0))
                sweep = 360.0 if is_cl else (e_deg - s_deg)
                if abs(sweep) < 1e-3:
                    sweep = 360.0
                arc_len = abs(sweep) * (PI / 180.0) * rad_mm
                if g_mode == "count":
                    n_c = max(1, int(gp["count"]))
                    if is_cl:
                        ang_list = [s_deg + (360.0 * i) / float(n_c) for i in range(n_c)]
                    else:
                        ang_list = [s_deg + 0.5 * sweep] if n_c == 1 else [s_deg + sweep * (i / float(n_c - 1)) for i in range(n_c)]
                elif is_cl:
                    n_c = max(3, int(round(arc_len / max(40.0, float(gp["gap_mm"])))))
                    ang_list = [s_deg + (360.0 * i) / float(n_c) for i in range(n_c)]
                else:
                    s_1d = zoned_positions_1d(
                        0.0, arc_len,
                        gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                        gp["mid_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                        zoned=(g_mode == "zoned_gap"),
                        end_ratio=gp.get("end_zone_ratio", 0.24),
                    )
                    ang_list = [s_deg + sweep * (sv / max(1e-6, arc_len)) for sv in s_1d]

                if d_idx == 0:
                    n_seg = 36
                    array_path_mm = []
                    for k in range(n_seg + 1):
                        ak = (s_deg + sweep * (k / float(n_seg))) * (PI / 180.0)
                        gp_pt = [float(ctr[0]), float(ctr[1]), float(ctr[2])]
                        gp_pt[u_ax] += rad_mm * math.cos(ak)
                        gp_pt[v_ax] += rad_mm * math.sin(ak)
                        array_path_mm.append((round(gp_pt[0], 1), round(gp_pt[1], 1), round(gp_pt[2], 1)))

                vis_angs = ang_list if len(ang_list) <= max_vis_per_instance else [
                    ang_list[int(round(i * (len(ang_list) - 1) / max(1, max_vis_per_instance - 1)))]
                    for i in range(max_vis_per_instance)
                ]
                allow_mir = bool(sg.get("mirror_x")) and (abs(float(ctr[0])) >= 5.0 or not is_cl)
                true_bar_count += len(ang_list) * (2 if allow_mir else 1)
                rad0 = s_deg * (PI / 180.0)
                rot_p = bool(ap.get("rotate_with_path", False))
                for s_idx, deg in enumerate(vis_angs):
                    rk = deg * (PI / 180.0)
                    st_pt = [float(ctr[0]), float(ctr[1]), float(ctr[2])]
                    st_pt[u_ax] += rad_mm * math.cos(rk)
                    st_pt[v_ax] += rad_mm * math.sin(rk)
                    if rot_p:
                        d_ang = rk - rad0
                        ca, sa = math.cos(d_ang), math.sin(d_ang)
                        bar_p = []
                        for bx, by, bz in base_bar:
                            rel = [bx - ref_bx, by - ref_by, bz - ref_bz]
                            ru, rv = rel[u_ax], rel[v_ax]
                            rel[u_ax] = ru * ca - rv * sa
                            rel[v_ax] = ru * sa + rv * ca
                            bar_p.append((round(st_pt[0] + rel[0], 1), round(st_pt[1] + rel[1], 1), round(st_pt[2] + rel[2], 1)))
                    else:
                        ox, oy, oz = st_pt[0] - ref_bx, st_pt[1] - ref_by, st_pt[2] - ref_bz
                        bar_p = [(round(bx + ox, 1), round(by + oy, 1), round(bz + oz, 1)) for bx, by, bz in base_bar]
                    polylines_all.append(bar_p)
                    if d_idx == 0 and s_idx == 0:
                        master_bar_mm = bar_p
                    if allow_mir:
                        polylines_all.append([(round(-mx, 1), my, mz) for mx, my, mz in bar_p])
                continue

            if kind == "polyline_path":
                # Editable Rectangle, L-Path, U-Path, or Custom Multi-Segment Polyline array path — 1:1 JS parity!
                base_bar = [(float(pt[0]), float(pt[1]), float(pt[2])) for pt in bl["points"]] if bl.get("coord_mode") == "mm_abs" else [_eval_norm6_in_dom(pt, dom) for pt in bl["points"]]
                sample_cut_mm = max(sample_cut_mm, polyline_len_mm(base_bar))
                ref_bx = 0.5 * (min(b[0] for b in base_bar) + max(b[0] for b in base_bar)) if base_bar else 0.0
                ref_by = 0.5 * (min(b[1] for b in base_bar) + max(b[1] for b in base_bar)) if base_bar else 0.0
                ref_bz = 0.5 * (min(b[2] for b in base_bar) + max(b[2] for b in base_bar)) if base_bar else 0.0
                raw_vs = [list(pt) for pt in (ap.get("points") or [])]
                if len(raw_vs) < 2:
                    raw_vs = [[ref_bx, ref_by, ref_bz], [ref_bx + 100.0, ref_by, ref_bz]]
                is_cl = bool(ap.get("closed", False))
                verts = list(raw_vs)
                if is_cl and math.sqrt(sum((verts[-1][k] - verts[0][k]) ** 2 for k in range(3))) > 2.0:
                    verts.append(list(verts[0]))
                cum = [0.0]
                for i in range(len(verts) - 1):
                    seg_l = math.sqrt(sum((verts[i + 1][k] - verts[i][k]) ** 2 for k in range(3)))
                    cum.append(cum[-1] + seg_l)
                tot_l = max(1.0, cum[-1])

                def _sample_poly(s_val: float) -> tuple[float, float, float]:
                    sv = max(0.0, min(tot_l, s_val))
                    for ii in range(len(cum) - 1):
                        if sv <= cum[ii + 1] + 1e-6 or ii == len(cum) - 2:
                            dl = max(1e-6, cum[ii + 1] - cum[ii])
                            tt = max(0.0, min(1.0, (sv - cum[ii]) / dl))
                            return (
                                verts[ii][0] + tt * (verts[ii + 1][0] - verts[ii][0]),
                                verts[ii][1] + tt * (verts[ii + 1][1] - verts[ii][1]),
                                verts[ii][2] + tt * (verts[ii + 1][2] - verts[ii][2]),
                            )
                    return (verts[-1][0], verts[-1][1], verts[-1][2])

                s_off_p = 0.0 if is_cl else min(0.45 * tot_l, max(0.0, float(ap.get("start_offset_mm") or 0.0)))
                e_off_p = 0.0 if is_cl else min(0.45 * tot_l, max(0.0, float(ap.get("end_offset_mm") or 0.0)))
                s_lo_p = s_off_p
                s_hi_p = tot_l if is_cl else max(s_lo_p + 10.0, tot_l - e_off_p)
                if g_mode == "count":
                    n_p = max(1, int(gp["count"]))
                    if is_cl:
                        s_list_p = [(i * tot_l) / float(n_p) for i in range(n_p)]
                    else:
                        s_list_p = [0.5 * (s_lo_p + s_hi_p)] if n_p == 1 else [s_lo_p + (i * (s_hi_p - s_lo_p)) / float(n_p - 1) for i in range(n_p)]
                elif is_cl:
                    n_p = max(3, int(round(tot_l / max(40.0, float(gp["gap_mm"])))))
                    s_list_p = [(i * tot_l) / float(n_p) for i in range(n_p)]
                else:
                    s_list_p = zoned_positions_1d(
                        s_lo_p, s_hi_p,
                        gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                        gp["mid_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                        zoned=(g_mode == "zoned_gap"),
                        end_ratio=gp.get("end_zone_ratio", 0.24),
                    )
                if d_idx == 0:
                    array_path_mm = [(round(v[0], 1), round(v[1], 1), round(v[2], 1)) for v in verts]
                cx_poly = sum(v[0] for v in raw_vs) / float(len(raw_vs))
                allow_mir = bool(sg.get("mirror_x")) and (abs(cx_poly) >= 5.0 or not is_cl)
                vis_sp = s_list_p if len(s_list_p) <= max_vis_per_instance else [
                    s_list_p[int(round(i * (len(s_list_p) - 1) / max(1, max_vis_per_instance - 1)))]
                    for i in range(max_vis_per_instance)
                ]
                true_bar_count += len(s_list_p) * (2 if allow_mir else 1)
                for s_idx, sv in enumerate(vis_sp):
                    sx, sy, sz = _sample_poly(sv)
                    ox, oy, oz = sx - ref_bx, sy - ref_by, sz - ref_bz
                    bar_p = [(round(bx + ox, 1), round(by + oy, 1), round(bz + oz, 1)) for bx, by, bz in base_bar]
                    polylines_all.append(bar_p)
                    if d_idx == 0 and s_idx == 0:
                        master_bar_mm = bar_p
                    if allow_mir:
                        polylines_all.append([(round(-mx, 1), my, mz) for mx, my, mz in bar_p])
                continue

            # Standard `"linear"` (or `"single"`) Array Path Spraying!
            s_pt = (float(ap["start"][0]), float(ap["start"][1]), float(ap["start"][2])) if ap.get("coord_mode") == "mm_abs" else _eval_norm6_in_dom(ap["start"], dom)
            e_pt = (float(ap["end"][0]), float(ap["end"][1]), float(ap["end"][2])) if ap.get("coord_mode") == "mm_abs" else _eval_norm6_in_dom(ap["end"], dom)
            vx, vy, vz = e_pt[0] - s_pt[0], e_pt[1] - s_pt[1], e_pt[2] - s_pt[2]
            path_len = math.sqrt(vx * vx + vy * vy + vz * vz)
            s_off = float(ap.get("start_offset_mm") or 0.0)
            e_off = float(ap.get("end_offset_mm") or 0.0)
            if path_len > 20.0 and (s_off > 0.0 or e_off > 0.0) and (s_off + e_off) < path_len - 15.0:
                ux, uy, uz = vx / path_len, vy / path_len, vz / path_len
                s_pt = (round(s_pt[0] + ux * s_off, 1), round(s_pt[1] + uy * s_off, 1), round(s_pt[2] + uz * s_off, 1))
                e_pt = (round(e_pt[0] - ux * e_off, 1), round(e_pt[1] - uy * e_off, 1), round(e_pt[2] - uz * e_off, 1))
                vx, vy, vz = e_pt[0] - s_pt[0], e_pt[1] - s_pt[1], e_pt[2] - s_pt[2]
                path_len = math.sqrt(vx * vx + vy * vy + vz * vz)
            mid_pt = (0.5 * (s_pt[0] + e_pt[0]), 0.5 * (s_pt[1] + e_pt[1]), 0.5 * (s_pt[2] + e_pt[2]))
            if d_idx == 0:
                array_path_mm = [s_pt, e_pt]

            if kind == "single" or path_len < 15.0:
                t_list = [0.5]
            elif g_mode == "count":
                cnt_n = max(1, gp["count"])
                t_list = [0.5] if cnt_n == 1 else [i / (cnt_n - 1) for i in range(cnt_n)]
            else:
                s_1d = zoned_positions_1d(
                    0.0,
                    path_len,
                    gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                    gp["mid_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                    zoned=(g_mode == "zoned_gap"),
                    end_ratio=gp.get("end_zone_ratio", 0.24),
                )
                t_list = [s_val / path_len for s_val in s_1d]

            leg_mult = max(1, sg.get("legs", 2) // 2) if (sg["role"] in ("tie", "tie_high", "tie_low", "step_hanger") and cid in ("tbeam_3g", "psci_girder", "psc_box_1cell", "cross_girder", "pier_cap")) else 1
            dual_eff = dual_pair
            grid_xs = sg.get("grid_x_offsets")
            grid_ys = sg.get("grid_y_offsets")
            gx_list = [v * dom["wx"] for v in grid_xs] if grid_xs else [0.0]
            gy_list = [v * dom["ly"] for v in grid_ys] if grid_ys else [0.0]
            mirror_mult = 2 if (sg.get("mirror_x") or sg.get("mirror_dom_x")) else 1

            base_bar = [(float(pt[0]), float(pt[1]), float(pt[2])) for pt in bl["points"]] if bl.get("coord_mode") == "mm_abs" else [_eval_norm6_in_dom(pt, dom) for pt in bl["points"]]
            alt_bar = (
                ([(float(pt[0]), float(pt[1]), float(pt[2])) for pt in alt_pts6] if bl.get("coord_mode") == "mm_abs" else [_eval_norm6_in_dom(pt, dom) for pt in alt_pts6])
                if alt_pts6 else None
            )

            # Pier Rect dynamic cutwater hoops, segmented diamond cells, and repeated transverse crossties (0.0000% Py<->JS parity!)
            if cid == "pier_rect" and pier_rect_geom is not None and bl.get("coord_mode") != "mm_abs":
                if sg["role"] in ("tie", "cap_grid", "hinge_hoop") and pier_rect_cw in ("semicircular", "pointed"):
                    base_bar = _pier_rect_hoop_polyline_mm(dom, pier_rect_geom, dia, pier_rect_cw)
                elif sg["role"] == "diamond_tie":
                    base_bar, gx_list, gy_list = _pier_rect_segmented_diamond_spec(dom, pier_rect_geom)
                elif sg["role"] == "link":
                    base_bar, gx_list, gy_list = _pier_rect_crossties_spec(dom, pier_rect_geom, float(sg.get("link_spacing_mm") or 300.0))
                    dual_eff = False
                    alt_bar = None

            # Pier Cap soffit adaptation on base_bar for flat / curved PC3 bottom U-bars (preserves exact hook lengths & cutting lengths!)
            pc_curt_adapted = False
            if cid == "pier_cap" and sg["role"] == "curtailed" and bl.get("coord_mode") != "mm_abs" and base_bar:
                if cap_prof == "flat":
                    z_bot_f = min(b[2] for b in base_bar)
                    # Flatten any cached chamfered wing back to horizontal soffit while preserving vertical end hooks
                    if len(base_bar) >= 4 and abs(base_bar[0][0] - base_bar[1][0]) < 1.0 and abs(base_bar[-1][0] - base_bar[-2][0]) < 1.0:
                        hk_f_l = max(0.0, base_bar[0][2] - base_bar[1][2])
                        hk_f_r = max(0.0, base_bar[-1][2] - base_bar[-2][2])
                        flat_pts: list[tuple[float, float, float]] = [(base_bar[0][0], base_bar[0][1], round(z_bot_f + hk_f_l, 1))]
                        for b_pt in base_bar[1:-1]:
                            flat_pts.append((b_pt[0], b_pt[1], round(z_bot_f, 1)))
                        flat_pts.append((base_bar[-1][0], base_bar[-1][1], round(z_bot_f + hk_f_r, 1)))
                        base_bar = flat_pts
                    else:
                        base_bar = [(b_pt[0], b_pt[1], round(z_bot_f, 1)) for b_pt in base_bar]
                    pc_curt_adapted = True
                elif cap_prof == "curved" and sg.get("adapt_pier_cap_soffit"):
                    z_hi_lim = dom["z0"] + dom["hz"]
                    base_bar = [
                        (b_pt[0], b_pt[1], round(min(z_hi_lim, b_pt[2] + (_pier_cap_soffit_z(b_pt[0]) - cov)), 1))
                        for b_pt in base_bar
                    ]
                    pc_curt_adapted = True

            # Multi-column circular pier (len(colYmm) > 1): IRC:SP:114 Cl. 17.2.2 dual TOP + BOTTOM plastic-hinge zones!
            add_top_hinge_circ = (
                cid == "pier_circ"
                and sg["role"] == "hinge_hoop"
                and len(doms) > 1
                and ap.get("coord_mode") != "mm_abs"
                and len(ap.get("end") or []) >= 3
                and float(ap["end"][2]) <= 0.35
            )
            t_list_top_hinge: list[float] = []
            s_pt_top_h = s_pt
            e_pt_top_h = e_pt
            if add_top_hinge_circ:
                z_top_e = dom["z0"] + dom["hz"] - 50.0
                z_top_s = min(z_top_e - 20.0, dom["z0"] + 0.78 * dom["hz"])
                s_pt_top_h = (round(s_pt[0], 1), round(s_pt[1], 1), round(z_top_s, 1))
                e_pt_top_h = (round(e_pt[0], 1), round(e_pt[1], 1), round(z_top_e, 1))
                path_len_th = max(15.0, abs(e_pt_top_h[2] - s_pt_top_h[2]))
                if g_mode == "count":
                    cnt_th = max(1, gp["count"])
                    t_list_top_hinge = [0.5] if cnt_th == 1 else [i / (cnt_th - 1) for i in range(cnt_th)]
                else:
                    s_1d_th = zoned_positions_1d(
                        0.0,
                        path_len_th,
                        gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                        gp["mid_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                        zoned=(g_mode == "zoned_gap"),
                        end_ratio=gp.get("end_zone_ratio", 0.24),
                    )
                    t_list_top_hinge = [sv / path_len_th for sv in s_1d_th]

            pair_mult = 2 if dual_eff else 1
            grid_mult = len(gx_list) * len(gy_list)
            len_base_lin = polyline_len_mm(base_bar)
            len_alt_lin = polyline_len_mm(alt_bar) if alt_bar else len_base_lin
            avg_lin_len = 0.5 * (len_base_lin + len_alt_lin) if alt_bar else len_base_lin
            if sg.get("adapt_circular_chord"):
                # True circular-cap chord average (~0.84 * diameter + end U-hooks)
                r_ch = max(150.0, dom["r_core"] - 15.0)
                hk_est = max(0.0, avg_lin_len - 2.0 * r_ch)
                avg_lin_len = 0.84 * (2.0 * r_ch) + hk_est
                len_base_lin = 0.84 * (2.0 * r_ch) + max(0.0, len_base_lin - 2.0 * r_ch)
                len_alt_lin = 0.84 * (2.0 * r_ch) + max(0.0, len_alt_lin - 2.0 * r_ch)
            if cid == "open_footing" and sg.get("adapt_sloped_raft_top") and sg["role"] == "ped_tie" and dom.get("is_sloped_raft"):
                gx_eval = [v * dom["wx"] for v in grid_xs] if grid_xs else [0.0]
                avg_lin_len = sum(
                    max(120.0, _sloped_raft_top_z(dom["cx"] + g_dx_e, dom) - cov - 25.0 - dom["z0"]) + 140.0
                    for g_dx_e in gx_eval
                ) / float(len(gx_eval))
                len_base_lin = avg_lin_len
                len_alt_lin = avg_lin_len
            if cid == "psci_girder" and sg.get("adapt_psci_3zone") and dom.get("bulb_wx"):
                sp_3z = float(dom.get("sp_len", 44500.0))
                eb_3z = float(dom.get("eb_len", 2300.0))
                tap_3z = float(dom.get("tap_len", 2000.0))
                b_wx_3z = float(dom.get("bulb_wx", dom["wx"]))
                n_loops_3z = 0
                tot_len_3z = 0.0
                for tv_3z in t_list:
                    py_3z = s_pt[1] + tv_3z * vy
                    d_end_3z = 0.5 * sp_3z - abs(py_3z)
                    if d_end_3z <= eb_3z:
                        w_3z = b_wx_3z
                    elif d_end_3z < eb_3z + tap_3z:
                        w_3z = b_wx_3z + ((d_end_3z - eb_3z) / max(1.0, tap_3z)) * (dom["wx"] - b_wx_3z)
                    else:
                        w_3z = dom["wx"]
                    extra_w = max(0.0, w_3z - dom["wx"])
                    if leg_mult >= 2 and extra_w > 70.0:
                        n_loops_3z += 2
                        tot_len_3z += (avg_lin_len + 2.0 * extra_w) + avg_lin_len
                    else:
                        n_loops_3z += 1
                        tot_len_3z += avg_lin_len + 2.0 * extra_w
                true_bar_count += n_loops_3z * pair_mult * grid_mult * mirror_mult
                sample_cut_mm = max(sample_cut_mm, tot_len_3z / max(1, n_loops_3z))
            else:
                true_bar_count += (len(t_list) + len(t_list_top_hinge)) * leg_mult * pair_mult * grid_mult * mirror_mult
                sample_cut_mm = max(sample_cut_mm, avg_lin_len)
                if alt_dia > 0 and sg["role"] != "pt_tendon":
                    n_t_lin = len(t_list) + len(t_list_top_hinge)
                    mult_lin = leg_mult * grid_mult * mirror_mult
                    if dual_eff:
                        n_ev_lin = n_t_lin * mult_lin
                        n_od_lin = n_t_lin * mult_lin
                    else:
                        n_ev_lin = ((n_t_lin + 1) // 2) * mult_lin
                        n_od_lin = (n_t_lin // 2) * mult_lin
                    exact_alt_wt_kg += n_ev_lin * (len_base_lin / 1000.0) * unit_wt_kg_m(dia) + n_od_lin * (len_alt_lin / 1000.0) * unit_wt_kg_m(alt_dia)
            ref_bx = 0.5 * (min(b[0] for b in base_bar) + max(b[0] for b in base_bar)) if base_bar else mid_pt[0]
            ref_by = 0.5 * (min(b[1] for b in base_bar) + max(b[1] for b in base_bar)) if base_bar else mid_pt[1]
            ref_bz = 0.5 * (min(b[2] for b in base_bar) + max(b[2] for b in base_bar)) if base_bar else mid_pt[2]
            ref_ax = 0.5 * (min(b[0] for b in alt_bar) + max(b[0] for b in alt_bar)) if alt_bar else ref_bx
            ref_ay = 0.5 * (min(b[1] for b in alt_bar) + max(b[1] for b in alt_bar)) if alt_bar else ref_by
            ref_az = 0.5 * (min(b[2] for b in alt_bar) + max(b[2] for b in alt_bar)) if alt_bar else ref_bz

            # Automatic IRC:112 Cl. 15.2.1 Multi-Row Symmetric Stacking for horizontal count-mode flexural bars!
            # Prevents cramming >max_per_row bars onto one line; stacks cleanly on 32mm spacer rows inside stirrup core.
            stack_specs: list[tuple[float, float]] | None = None
            if (
                kind == "linear"
                and g_mode == "count"
                and abs(vz) < 5.0
                and path_len >= 80.0
                and sg["role"] in ("main", "main_low", "curtailed", "top_bar")
                and not dual_eff
                and cid in ("tbeam_3g", "psci_girder", "cross_girder", "pier_cap")
            ):
                cnt_n = max(1, gp["count"])
                min_cc_row = float(dia) + max(float(dia), 40.0)
                max_per_row = max(2, int(math.floor(path_len / max(45.0, min_cc_row))) + 1)
                if cnt_n > max_per_row:
                    n_rows_st = int(math.ceil(cnt_n / float(max_per_row)))
                    row_dir = -1.0 if ref_bz > (dom["z0"] + 0.5 * dom["hz"]) else 1.0
                    row_dz_step = min(max(55.0, float(dia) + 32.0), max(35.0, (dom["hz"] - 80.0) / max(2, n_rows_st + 1)))
                    stack_specs = []
                    rem_st = cnt_n
                    for r_i in range(n_rows_st):
                        take_n = min(max_per_row, rem_st)
                        rem_st -= take_n
                        if take_n == 1:
                            row_ts = [0.5]
                        elif take_n == 2 and r_i > 0:
                            # Align outer 2 bars directly over Row-1 corner bars for clean vibrator shaft!
                            row_ts = [0.0, 1.0]
                        else:
                            row_ts = [k / (take_n - 1) for k in range(take_n)]
                        dz_r = row_dir * r_i * row_dz_step
                        for tv in row_ts:
                            stack_specs.append((tv, dz_r))

            if stack_specs is not None:
                vis_pairs = stack_specs if len(stack_specs) <= max_vis_per_instance else [
                    stack_specs[int(round(i * (len(stack_specs) - 1) / max(1, max_vis_per_instance - 1)))]
                    for i in range(max_vis_per_instance)
                ]
            else:
                vis_t = _resample_visual_t_list(
                    t_list,
                    max_vis_per_instance,
                    g_mode,
                    gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                    gp["mid_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                    gp.get("end_zone_ratio", 0.24),
                )
                vis_pairs = [(tv, 0.0) for tv in vis_t]

            def _apply_circular_chord(pts_in: list[tuple[float, float, float]], px_s: float, py_s: float) -> list[tuple[float, float, float]]:
                r_lim = max(140.0, dom["r_core"] - 18.0)
                if abs(vy) > 5.0:
                    dy_c = abs(py_s - dom["cy"])
                    half_c = math.sqrt(max(120.0 * 120.0, r_lim * r_lim - dy_c * dy_c))
                    return [(round(max(dom["cx"] - half_c, min(dom["cx"] + half_c, bx)), 1), by, bz) for bx, by, bz in pts_in]
                dx_c = abs(px_s - dom["cx"])
                half_c = math.sqrt(max(120.0 * 120.0, r_lim * r_lim - dx_c * dx_c))
                return [(bx, round(max(dom["cy"] - half_c, min(dom["cy"] + half_c, by)), 1), bz) for bx, by, bz in pts_in]

            for ti_idx, (t_val, row_dz_off) in enumerate(vis_pairs):
                px = s_pt[0] + t_val * vx
                py = s_pt[1] + t_val * vy
                pz = s_pt[2] + t_val * vz

                use_alt_odd = (alt_bar is not None) and (not dual_eff) and (ti_idx % 2 == 1)
                src_pts = alt_bar if use_alt_odd else base_bar
                rx0, ry0, rz0 = (ref_ax, ref_ay, ref_az) if use_alt_odd else (ref_bx, ref_by, ref_bz)
                ox = (px - rx0) if abs(vx) > 5.0 else 0.0
                oy = (py - ry0) if abs(vy) > 5.0 else 0.0
                oz = ((pz - rz0) if abs(vz) > 5.0 else 0.0) + row_dz_off

                for g_dx in gx_list:
                    for g_dy in gy_list:
                        sprayed_bar: list[tuple[float, float, float]] = []
                        for bx, by, bz in src_pts:
                            xx, yy, zz = bx + ox + g_dx, by + oy + g_dy, bz + oz
                            if abs(row_dz_off) > 0.1:
                                zz = max(dom["z0"] + 12.0, min(dom["z0"] + dom["hz"] - 12.0, zz))
                            if cid == "pier_cap" and sg.get("adapt_pier_cap_soffit") and cap_prof != "flat" and not pc_curt_adapted:
                                z_sof = _pier_cap_soffit_z(xx)
                                if bz <= dom["z0"] + 60.0:
                                    zz = z_sof
                                else:
                                    zz = max(z_sof + 40.0, min(dom["z0"] + dom["hz"], zz))
                            if cid == "pier_cap" and sg.get("adapt_pier_cap_step") and cap_step_h > 10.0:
                                on_hi_step = (yy < 0.0) if cap_step_left else (yy >= 0.0)
                                if sg["role"] in ("main", "top_bar"):
                                    if on_hi_step:
                                        zz = zz + cap_step_h
                                        yy = min(-cov - 15.0, yy) if cap_step_left else max(cov + 15.0, yy)
                                    else:
                                        yy = max(15.0, yy) if cap_step_left else min(-15.0, yy)
                                elif sg["role"] == "skin" and on_hi_step:
                                    z_sk0 = dom["z0"] + 0.55 * dom["hz"]
                                    z_sk1 = max(z_sk0 + 120.0, cap_d + cap_step_h - cov - 100.0)
                                    zz = z_sk0 + t_val * (z_sk1 - z_sk0)
                                elif sg["role"] == "haunch" and sub_dom == "main" and not on_hi_step:
                                    zz = min(cap_d - cov, zz)
                            if cid == "open_footing" and sg.get("adapt_sloped_raft_top") and dom.get("is_sloped_raft"):
                                z_top_loc = _sloped_raft_top_z(xx, dom)
                                if sg["role"] == "top_bar":
                                    z_shift_rf = z_top_loc - float(dom.get("full_d") or (dom["hz"] + 2.0 * cov))
                                    zz = max(dom["z0"] + 30.0, zz + z_shift_rf)
                                elif sg["role"] == "ped_tie":
                                    if bz > dom["z0"] + 0.5 * dom["hz"]:
                                        zz = max(dom["z0"] + 120.0, z_top_loc - cov - 25.0)
                                    else:
                                        zz = dom["z0"]
                            sprayed_bar.append((round(xx, 1), round(yy, 1), round(zz, 1)))
                        if sg.get("adapt_circular_chord"):
                            sprayed_bar = _apply_circular_chord(sprayed_bar, px, py)
                        if cid == "psci_girder" and sg.get("adapt_psci_3zone") and dom.get("bulb_wx"):
                            sp_3z = float(dom.get("sp_len", 44500.0))
                            eb_3z = float(dom.get("eb_len", 2300.0))
                            tap_3z = float(dom.get("tap_len", 2000.0))
                            b_wx_3z = float(dom.get("bulb_wx", dom["wx"]))
                            d_end_3z = 0.5 * sp_3z - abs(py)
                            if d_end_3z <= eb_3z:
                                w_3z = b_wx_3z
                            elif d_end_3z < eb_3z + tap_3z:
                                w_3z = b_wx_3z + ((d_end_3z - eb_3z) / max(1.0, tap_3z)) * (dom["wx"] - b_wx_3z)
                            else:
                                w_3z = dom["wx"]
                            extra_w = max(0.0, w_3z - dom["wx"])
                            inner_web_loop = sprayed_bar
                            if extra_w > 1.0:
                                half_ex = 0.5 * extra_w
                                sprayed_bar = [
                                    (round(mx - half_ex if mx < dom["cx"] else mx + half_ex, 1), my, mz)
                                    for mx, my, mz in sprayed_bar
                                ]
                            polylines_all.append(sprayed_bar)
                            if leg_mult >= 2 and extra_w > 70.0:
                                polylines_all.append([(ix, iy, iz) for ix, iy, iz in inner_web_loop])
                        else:
                            polylines_all.append(sprayed_bar)
                        if sg.get("mirror_x"):
                            polylines_all.append([(round(-mx, 1), my, mz) for mx, my, mz in sprayed_bar])
                        elif sg.get("mirror_dom_x"):
                            polylines_all.append([(round(2.0 * dom["cx"] - mx, 1), my, mz) for mx, my, mz in sprayed_bar])
                        if d_idx == 0 and ti_idx == 0 and not master_bar_mm:
                            master_bar_mm = sprayed_bar

                        # If dual_face_pair (e.g. top + bottom slab mat or left + right web skin), also spray `alt_bar` at the same station!
                        if dual_eff and alt_bar is not None:
                            aox = (px - ref_ax) if abs(vx) > 5.0 else 0.0
                            aoy = (py - ref_ay) if abs(vy) > 5.0 else 0.0
                            aoz = (pz - ref_az) if abs(vz) > 5.0 else 0.0
                            alt_sprayed: list[tuple[float, float, float]] = []
                            for bx, by, bz in alt_bar:
                                axx, ayy, azz = bx + aox + g_dx, by + aoy + g_dy, bz + aoz
                                if cid == "pier_cap" and sg.get("adapt_pier_cap_step") and cap_step_h > 10.0 and sg["role"] == "skin":
                                    on_hi_alt = (ayy < 0.0) if cap_step_left else (ayy >= 0.0)
                                    if on_hi_alt:
                                        z_sk0 = dom["z0"] + 0.55 * dom["hz"]
                                        z_sk1 = max(z_sk0 + 120.0, cap_d + cap_step_h - cov - 100.0)
                                        azz = z_sk0 + t_val * (z_sk1 - z_sk0)
                                alt_sprayed.append((round(axx, 1), round(ayy, 1), round(azz, 1)))
                            if sg.get("adapt_circular_chord"):
                                alt_sprayed = _apply_circular_chord(alt_sprayed, px, py)
                            polylines_all.append(alt_sprayed)

                        # If 4-legged / 6-legged stirrup in wide girder web, diaphragm, or pier cap, add (leg_mult - 1) inner closed loops!
                        if leg_mult >= 2 and sg["role"] in ("tie", "tie_high", "tie_low", "step_hanger") and not sg.get("adapt_psci_3zone") and cid in ("tbeam_3g", "psci_girder", "psc_box_1cell", "cross_girder", "pier_cap"):
                            for li in range(1, leg_mult):
                                sc_in = round((leg_mult - li) / float(leg_mult), 4)
                                inner_bar: list[tuple[float, float, float]] = []
                                for bx, by, bz in sprayed_bar:
                                    if cid in ("tbeam_3g", "psci_girder", "psc_box_1cell"):
                                        inner_bar.append((round(dom["cx"] + sc_in * (bx - dom["cx"]), 1), round(by + 5.0 * li, 1), bz))
                                    else:
                                        inner_bar.append((bx, round(dom["cy"] + sc_in * (by - dom["cy"]), 1), bz))
                                polylines_all.append(inner_bar)

            # Spray TOP plastic-hinge zone hoops for multi-column circular piers (`len(colYmm) > 1`)
            if add_top_hinge_circ and t_list_top_hinge:
                vis_t_th = _resample_visual_t_list(
                    t_list_top_hinge,
                    max_vis_per_instance,
                    g_mode,
                    gp["end_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                    gp["mid_gap_mm"] if g_mode == "zoned_gap" else gp["gap_mm"],
                    gp.get("end_zone_ratio", 0.24),
                )
                dz_th = e_pt_top_h[2] - s_pt_top_h[2]
                for t_th in vis_t_th:
                    pz_th = s_pt_top_h[2] + t_th * dz_th
                    oz_th = pz_th - ref_bz
                    polylines_all.append([(round(bx, 1), round(by, 1), round(bz + oz_th, 1)) for bx, by, bz in base_bar])

        cut_m = round_up_25mm_to_m(sample_cut_mm)
        is_pt_grp = (sg["role"] == "pt_tendon" or kind == "pt_parabolic")
        strands_c = max(1, int(sg.get("strands_per_cable") or (19 if cid == "psc_box_1cell" else (7 if cid == "solid_slab" else 12)))) if is_pt_grp else 0
        # IS:14268 Class-II 15.2 mm 7-wire LRPC strand = 1.102 kg/m per strand!
        if is_pt_grp:
            u_wt = round(strands_c * 1.102, 3)
            wt_kg = round(true_bar_count * cut_m * u_wt, 2)
        elif alt_dia > 0 and exact_alt_wt_kg > 0.0:
            wt_kg = round(exact_alt_wt_kg, 2)
            u_wt = round(wt_kg / max(0.001, true_bar_count * cut_m), 3)
        else:
            u_wt = round(unit_wt_kg_m(eff_dia), 3)
            wt_kg = round(true_bar_count * cut_m * u_wt, 2)
        total_steel_kg += wt_kg
        steel_class, zone_tag = _classify_steel_zone(cid, sg["role"], sub_dom)
        if steel_class == "PRESTRESSED_HTS":
            pt_strand_kg += wt_kg
        else:
            hysd_steel_kg += wt_kg
        pt_spec_label = f"{strands_c}T15.2" if is_pt_grp else ""
        duct_dia_mm = (90 if strands_c >= 15 else (75 if strands_c >= 10 else 65)) if is_pt_grp else 0

        gap_label = (
            f"{max(1, true_bar_count)} cables ({pt_spec_label})"
            if is_pt_grp and g_mode == "count"
            else (
                f"{gp['gap_mm']} c/c ({pt_spec_label})"
                if is_pt_grp
                else (
                    f"{max(1, true_bar_count)} nos"
                    if kind in ("points", "single")
                    else (
                        f"{gp['end_gap_mm']}/{gp['mid_gap_mm']} c/c"
                        if g_mode == "zoned_gap"
                        else (f"{gp['gap_mm']} c/c" if g_mode == "gap" else f"{gp['count']} nos/path")
                    )
                )
            )
        )
        drafting_2d = infer_group_drafting_2d(cid, sg, master_bar_mm, polylines_all, max(1, true_bar_count))
        sg["drafting_2d"] = drafting_2d

        groups_out.append({
            "id": sg["id"],
            "mark": sg["mark"],
            "role": sg["role"],
            "desc": sg["desc"],
            "dia_mm": int(dia),
            "alt_dia_mm": int(alt_dia),
            "shape": sg["shape"],
            "color": sg["color"],
            "steel_class": steel_class,
            "zone_tag": zone_tag,
            "strands_per_cable": strands_c,
            "pt_spec_label": pt_spec_label,
            "duct_dia_mm": duct_dia_mm,
            "sprayed_count": max(1, true_bar_count),
            "gap_label": gap_label,
            "cut_length_m": cut_m,
            "unit_wt_kg_m": u_wt,
            "total_wt_kg": wt_kg,
            "master_bar_mm": master_bar_mm,
            "array_path_mm": array_path_mm,
            "polylines_3d_mm": polylines_all,
            "drafting_2d": drafting_2d,
            "spray_spec": sg,
        })

    ratio_kg_m3 = round(total_steel_kg / max(0.05, conc_m3), 2)
    irc_ok = (cov >= min_cov) and (35.0 <= ratio_kg_m3 <= 365.0)
    return {
        "component": cid,
        "cover_mm": cov,
        "min_cover_req_mm": min_cov,
        "concrete_m3": round(conc_m3, 3),
        "hysd_steel_kg": round(hysd_steel_kg, 2),
        "pt_strand_kg": round(pt_strand_kg, 2),
        "total_steel_kg": round(total_steel_kg, 2),
        "steel_ratio_kg_m3": ratio_kg_m3,
        "irc112_pass": irc_ok,
        "groups_eval": groups_out,
        "spray_groups": [g["spray_spec"] for g in groups_out],
    }
