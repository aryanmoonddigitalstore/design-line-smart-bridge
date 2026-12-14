"""Raw 3D -> 2D Orthographic Views Exporter (K-176, v6.55.0).

Kapil Sir's directive (2026-12-08): build the drawing from plan view, top view and elevation of
the ACTUAL 3D concrete only (hidden/dotted lines allowed), plus sectional views, and let the app
give ALL of them raw so an internal AI can arrange them per user requirement -- or the user gets
all raw views in a single DXF file.

Source of truth = the SAME watertight 1:1 mm concrete MESH model that the app exports as
Bridge_3D_Concrete_Only.dxf / shows in Main 3D (built by app.bridge_3d_pure_dxf_exporter).
Multi-span, skew, real RL levels, all bridge families are therefore supported exactly.

Views produced:
  * LONGITUDINAL ELEVATION   (Y-Z, looking along X)
  * TOP PLAN / TOP VIEW      (Y-X, looking down -Z)
  * TRANSVERSE END ELEVATION (X-Z, looking along Y)
  * Cross-sections at user station ratios (real 3D mesh slice + concrete hatch)
  * Longitudinal section (through web) + horizontal plan cut (through deck)

Hidden-line removal is a real per-view Z-BUFFER over the mesh triangles: every projected edge is
sampled, its depth compared with the nearest concrete surface at that pixel. Visible edges ->
CONC_OUTLINE, occluded edges -> CONC_HIDDEN (DASHED / dotted). Each view is written as its own
AutoCAD BLOCK so an AI (or the user) can insert, move, scale, crop and arrange views inside any
A1/A2/A3 title block without re-drawing anything.

Output: ONE AutoCAD R2018 DXF (all raw views, 1:1 mm) + RAW_3D_VIEWS manifest JSON (machine
readable view index for the arranging AI) + PNG/PDF preview.
"""

from __future__ import annotations

import json
import math
import time
import uuid
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

from app.bridge_drawing_manifest import resolve_unique_span_groups
from app.cad_style_ssot import enforce_cad_dxf_standards
from app.parametric_gfc_context import choose_clean_scale, extract_unified_gfc_context
from app.rebar_section_slicer_dxf import (
    _add_hatch_poly,
    _render_dxf_directly_to_png_and_pdf,
    _safe_cad_text,
    _setup_professional_dxf_doc,
)

PI = math.pi
_TOL_MM = 2.0

# Logical bridge component groups -> DXF layer prefixes of the 1:1 mm concrete MESH model.
COMPONENT_GROUPS: dict[str, tuple[str, ...]] = {
    "superstructure": ("CONC_GIRDER", "CONC_DECK"),
    "cross_girder": ("CONC_DIAPHRAGM",),
    "deck_furniture": ("CONC_BARRIER", "WEARING_COAT"),
    "bearings": ("BEARINGS", "CONC_PEDESTAL"),
    "pier": ("CONC_PIER_CAP", "CONC_PIER"),
    "foundation": ("CONC_FOUNDATION", "CONC_PILES", "CONC_PCC"),
    "abutment": ("CONC_ABUTMENT", "CONC_TOE_WALL"),
    "pitching": ("EARTH_PITCHING",),
}
GROUP_LABELS = {
    "superstructure": "Superstructure (Girder + Deck Slab)",
    "cross_girder": "Cross Girders / Diaphragms",
    "deck_furniture": "Deck Furniture (Crash Barrier, Wearing Coat)",
    "bearings": "Bearings + Pedestals",
    "pier": "Pier Cap + Pier Shaft",
    "foundation": "Foundation (Piles / Raft / PCC)",
    "abutment": "Abutment + Return / Toe Walls",
    "pitching": "Quarter-Cone Pitching / Apron",
}


def _layer_group(layer: str) -> str:
    lay = str(layer or "").upper()
    for grp, prefixes in COMPONENT_GROUPS.items():
        for pfx in prefixes:
            if lay.startswith(pfx):
                return grp
    return "other"


# =============================================================================
# 1. ACTUAL 3D CONCRETE MESH SCENE (same source as Bridge_3D_Concrete_Only.dxf)
# =============================================================================
def build_concrete_mesh_scene(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build the real 1:1 mm concrete MESH model of the complete bridge and return its triangle soup."""
    payload = payload if isinstance(payload, dict) else {}
    norm = dict(payload)
    s1 = payload.get("stage1_result")
    if isinstance(s1, dict):
        if "P" not in norm and isinstance(s1.get("P"), dict):
            norm["P"] = s1["P"]
        if "res" not in norm:
            norm["res"] = s1

    from app.bridge_3d_pure_dxf_exporter import _SceneCollector, _build_3d_concrete_bridge, _enrich_ctx_span_specs
    from app.component_shape_settings import normalize_component_shape_settings
    from app.user_settings import load_component_shape_settings

    ctx = extract_unified_gfc_context(norm, skip_live_rebar_eval=True)
    _enrich_ctx_span_specs(ctx, norm)
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    sc = _SceneCollector(doc, msp)

    raw_shapes = norm.get("component_shapes")
    if not isinstance(raw_shapes, dict):
        _g3_sh = norm.get("geometry_3d") if isinstance(norm.get("geometry_3d"), dict) else {}
        _p_sh = norm.get("P") if isinstance(norm.get("P"), dict) else {}
        raw_shapes = _g3_sh.get("component_shapes") if isinstance(_g3_sh.get("component_shapes"), dict) else (
            _p_sh.get("componentShapes") if isinstance(_p_sh.get("componentShapes"), dict) else None
        )
    eff_shapes = normalize_component_shape_settings(raw_shapes) if isinstance(raw_shapes, dict) else load_component_shape_settings()
    z_ref_m = float(getattr(ctx, "lowest_bed_rl_m", 0.0) or 0.0)
    geom_meta = _build_3d_concrete_bridge(sc, ctx, z_ref_m=z_ref_m, component_shapes=eff_shapes)

    include_groups_in = payload.get("include_components")
    include_groups = None
    if isinstance(include_groups_in, list) and include_groups_in:
        include_groups = {str(g).strip().lower() for g in include_groups_in if str(g).strip()}
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    layer_groups_seen: dict[str, int] = {}
    excluded_groups: dict[str, int] = {}
    v_index: dict[tuple[float, float, float], int] = {}

    def _vidx(p: tuple[float, float, float]) -> int:
        key = (round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2))
        if key not in v_index:
            v_index[key] = len(verts)
            verts.append(key)
        return v_index[key]

    for mesh in msp.query("MESH"):
        _grp = _layer_group(getattr(mesh.dxf, "layer", ""))
        layer_groups_seen[_grp] = layer_groups_seen.get(_grp, 0) + 1
        if include_groups is not None and _grp not in include_groups:
            excluded_groups[_grp] = excluded_groups.get(_grp, 0) + 1
            continue
        mverts = []
        mfaces = []
        try:
            with mesh.edit_data() as md:
                mverts = [tuple(float(c) for c in v) for v in (md.vertices or [])]
                mfaces = [list(fc) for fc in (md.faces or [])]
        except Exception:
            continue
        for fc in mfaces:
            idxs = [_vidx(mverts[i]) for i in fc if 0 <= int(i) < len(mverts)]
            if len(idxs) >= 3:
                faces.append(idxs)
    for face in msp.query("3DFACE"):
        try:
            pts = [face.dxf.vtx0, face.dxf.vtx1, face.dxf.vtx2, face.dxf.vtx3]
            idxs = []
            for p in pts:
                t = (float(p[0]), float(p[1]), float(p[2]))
                if t not in [(verts[i]) for i in idxs]:
                    idxs.append(_vidx(t))
            if len(idxs) >= 3:
                faces.append(idxs)
        except Exception:
            continue

    if not verts or not faces:
        raise RuntimeError("no concrete mesh geometry could be built for this bridge payload")

    xs = [v[0] for v in verts]; ys = [v[1] for v in verts]; zs = [v[2] for v in verts]
    bbox = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

    edges: set[tuple[int, int]] = set()
    for f in faces:
        n = len(f)
        for i in range(n):
            a, b = f[i], f[(i + 1) % n]
            if a != b:
                edges.add((a, b) if a < b else (b, a))

    return {
        "verts": verts,
        "faces": faces,
        "edges": sorted(edges),
        "bbox": bbox,
        "z_ref_m": z_ref_m,
        "bridge_type": ctx.bridge_type,
        "family": ctx.family,
        "n_spans": ctx.n_spans,
        "total_len_m": round(float(ctx.total_len_mm) / 1000.0, 2),
        "deck_w_m": round(float(ctx.deck_w_mm) / 1000.0, 2),
        "n_girders": int(getattr(ctx, "n_girders", 0) or 0),
        "girder_spacing_mm": float(getattr(ctx, "girder_spacing_mm", 0.0) or 0.0),
        "frl_m": getattr(ctx, "frl_m", None),
        "soffit_m": getattr(ctx, "soffit_rl_m", None),
        "component_groups_present": sorted(layer_groups_seen.keys()),
        "component_groups_included": sorted(include_groups) if include_groups is not None else sorted(layer_groups_seen.keys()),
        "component_groups_excluded": sorted(excluded_groups.keys()),
        "component_group_mesh_counts": layer_groups_seen,
        "support_x_mm": [float(x) for x in (getattr(ctx, "support_x_mm", None) or [])],
        "bridge_x0_mm": float(min(getattr(ctx, "support_x_mm", [0.0]) or [0.0])),
        "bridge_x1_mm": float(max(getattr(ctx, "support_x_mm", [0.0]) or [0.0])),
        "pier_type": str(getattr(ctx, "pier_type", "wall") or "wall"),
        "pier_n_cols": int(getattr(ctx, "pier_n_cols", 2) or 2),
        "abut_type": str(getattr(ctx, "abut_type", "wall") or "wall"),
        "foot_count": int(getattr(ctx, "foot_count", 0) or 0),
        "deck_camber_type": str(getattr(ctx, "deck_camber_type", "two_way") or "two_way"),
        "min_fnd_cap_bot_z_mm": float((geom_meta or {}).get("min_fnd_cap_bot_z_mm", -2000.0)),
        "pier_found_kind": str(getattr(ctx, "pier_found_kind", "pile") or "pile"),
        "abut_found_kind": str(getattr(ctx, "abut_found_kind", "open") or "open"),
        "component_shapes": eff_shapes,
        "span_specs_meta": list(getattr(ctx, "span_specs_meta", None) or []),
    }


# =============================================================================
# 2. ORTHOGRAPHIC PROJECTION WITH REAL Z-BUFFER HIDDEN-LINE REMOVAL
# =============================================================================
VIEW_SPECS = {
    # The 1:1 mm concrete MESH model uses X = longitudinal (along spans), Y = transverse
    # (across deck width), Z = vertical (up). Projections below follow that real convention.
    "elevation_long": {"u": 0, "v": 2, "d": 1, "front": "min",
                       "label": "LONGITUDINAL ELEVATION (ACTUAL 3D CONCRETE MESH)"},
    "top_plan": {"u": 0, "v": 1, "d": 2, "front": "max",
                 "label": "TOP PLAN / TOP VIEW (ACTUAL 3D CONCRETE MESH)"},
    "end_elevation": {"u": 1, "v": 2, "d": 0, "front": "min",
                      "label": "TRANSVERSE / END ELEVATION (ACTUAL 3D CONCRETE MESH)"},
}


def _raster_depth_buffer(proj_verts, faces, u_ax, v_ax, d_ax, umin, umax, vmin, vmax, front_min, res_mm):
    """Rasterize triangle depth per cell: nearest concrete surface depth for the view."""
    nx = max(2, int(math.ceil((umax - umin) / res_mm)) + 1)
    ny = max(2, int(math.ceil((vmax - vmin) / res_mm)) + 1)
    big = 1.0e18
    buf = [big] * (nx * ny)
    for f in faces:
        if len(f) < 3:
            continue
        v0 = f[0]
        for k in range(1, len(f) - 1):
            tri = (v0, f[k], f[k + 1])
            p0, p1, p2 = proj_verts[tri[0]], proj_verts[tri[1]], proj_verts[tri[2]]
            tu0, tv0 = p0[0], p0[1]
            tu1, tv1 = p1[0], p1[1]
            tu2, tv2 = p2[0], p2[1]
            tmin_u, tmax_u = min(tu0, tu1, tu2), max(tu0, tu1, tu2)
            tmin_v, tmax_v = min(tv0, tv1, tv2), max(tv0, tv1, tv2)
            i0 = max(0, int((tmin_u - umin) / res_mm))
            i1 = min(nx - 1, int((tmax_u - umin) / res_mm) + 1)
            j0 = max(0, int((tmin_v - vmin) / res_mm))
            j1 = min(ny - 1, int((tmax_v - vmin) / res_mm) + 1)
            if i1 < i0 or j1 < j0:
                continue
            den = (tv1 - tv2) * (tu0 - tu2) + (tu2 - tu1) * (tv0 - tv2)
            if abs(den) < 1e-9:
                continue
            inv = 1.0 / den
            for j in range(j0, j1 + 1):
                cv = vmin + j * res_mm
                row = j * nx
                for i in range(i0, i1 + 1):
                    cu = umin + i * res_mm
                    w0 = ((tv1 - tv2) * (cu - tu2) + (tu2 - tu1) * (cv - tv2)) * inv
                    if w0 < -1e-9:
                        continue
                    w1 = ((tv2 - tv0) * (cu - tu2) + (tu0 - tu2) * (cv - tv2)) * inv
                    if w1 < -1e-9:
                        continue
                    w2 = 1.0 - w0 - w1
                    if w2 < -1e-9:
                        continue
                    dd = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]
                    idx = row + i
                    if front_min:
                        if dd < buf[idx]:
                            buf[idx] = dd
                    else:
                        if -dd < -buf[idx]:
                            buf[idx] = dd
    return buf, nx, ny


def _project_view(scene, view_id, include_hidden=True, res_mm=55.0, clip_z_mm=None):
    """Project the actual concrete mesh into one view with z-buffer hidden-line removal."""
    spec = VIEW_SPECS[view_id]
    u_ax, v_ax, d_ax = int(spec["u"]), int(spec["v"]), int(spec["d"])
    front_min = str(spec["front"]) == "min"

    verts = scene["verts"]
    proj = []
    for (x, y, z) in verts:
        p = [x, y, z]
        u = p[u_ax]
        v = p[v_ax]
        if clip_z_mm is not None and v_ax == 2 and v < clip_z_mm:
            v = clip_z_mm
        proj.append((u, v, p[d_ax]))

    us = [p[0] for p in proj]
    vs = [p[1] for p in proj]
    umin, umax = min(us), max(us)
    vmin, vmax = min(vs), max(vs)
    if umax - umin < 1.0:
        umax = umin + 1.0
    if vmax - vmin < 1.0:
        vmax = vmin + 1.0

    buf, nx, ny = _raster_depth_buffer(proj, scene["faces"], u_ax, v_ax, d_ax, umin, umax, vmin, vmax, front_min, res_mm)

    def hidden_at(u, v, d):
        i = int((u - umin) / res_mm)
        j = int((v - vmin) / res_mm)
        if i < 0 or i >= nx or j < 0 or j >= ny:
            return False
        buf_d = buf[j * nx + i]
        if buf_d > 1.0e17:
            return False
        if front_min:
            return buf_d < d - _TOL_MM
        return buf_d > d + _TOL_MM

    vis = set()
    hid = set()
    step = max(25.0, res_mm * 0.9)
    for (ia, ib) in scene["edges"]:
        ua, va, da = proj[ia]
        ub, vb, db = proj[ib]
        du, dv = ub - ua, vb - va
        seg_len = math.hypot(du, dv)
        if seg_len < 2.0:
            continue
        n = max(2, min(1600, int(seg_len / step) + 2))
        states = []
        for k in range(n + 1):
            t = k / float(n)
            states.append(hidden_at(ua + du * t, va + dv * t, da + (db - da) * t))
        k0 = 0
        for k in range(1, n + 2):
            if k == n + 1 or states[k] != states[k0]:
                t0, t1 = k0 / float(n), k / float(n)
                u0, v0 = ua + du * t0, va + dv * t0
                u1, v1 = ua + du * t1, va + dv * t1
                if math.hypot(u1 - u0, v1 - v0) >= 2.0:
                    key = (round(u0, 1), round(v0, 1), round(u1, 1), round(v1, 1))
                    rev = (key[2], key[3], key[0], key[1])
                    if states[k0]:
                        if include_hidden and rev not in vis:
                            hid.add(key)
                    else:
                        if key not in hid:
                            vis.add(key)
                k0 = k

    return {
        "view_id": view_id,
        "label": _safe_cad_text(spec["label"]),
        "u_axis": u_ax, "v_axis": v_ax, "depth_axis": d_ax,
        "visible": sorted(vis),
        "hidden": sorted(hid),
        "bbox_2d": (umin, umax, vmin, vmax),
        "grid": [nx, ny],
        "clip_z_mm": clip_z_mm,
    }


def _project_pier_transverse_view(scene, x_pier_mm, half_window_mm=3400.0, include_hidden=True, res_mm=55.0, clip_z_mm=None):
    """Project an UNOCCLUDED 3D->2D Transverse Elevation sliced cleanly around Pier P1 (K-231).

    Standard full-bridge `end_elevation` looks from behind Abutment A1 + Wing Walls, which completely
    hides intermediate piers. Filtering the 3D concrete mesh to `|x - x_pier| <= half_window_mm` shows
    the EXACT 3D Wall Pier + Cutwater / Multi-Col / Single Col / Hammerhead + Pier Cap + Foundation!
    """
    verts = scene["verts"]
    x_lo = float(x_pier_mm) - float(half_window_mm)
    x_hi = float(x_pier_mm) + float(half_window_mm)
    sub_faces = []
    sub_edges: set[tuple[int, int]] = set()
    used_v: set[int] = set()
    for f in scene["faces"]:
        if len(f) < 3:
            continue
        xs_f = [verts[i][0] for i in f]
        cx_f = sum(xs_f) / float(len(xs_f))
        if (x_lo <= cx_f <= x_hi) or (min(xs_f) <= x_pier_mm <= max(xs_f)):
            sub_faces.append(f)
            nf = len(f)
            for i in range(nf):
                a, b = f[i], f[(i + 1) % nf]
                used_v.add(a)
                if a != b:
                    sub_edges.add((a, b) if a < b else (b, a))
    if not sub_faces or not used_v:
        return None
    idx_map = {old_i: new_i for new_i, old_i in enumerate(sorted(used_v))}
    sub_scene = {
        "verts": [verts[old_i] for old_i in sorted(used_v)],
        "faces": [[idx_map[i] for i in f] for f in sub_faces],
        "edges": sorted((idx_map[a], idx_map[b]) for (a, b) in sub_edges),
    }
    vw = _project_view(sub_scene, "end_elevation", include_hidden=include_hidden, res_mm=res_mm, clip_z_mm=clip_z_mm)
    vw["view_id"] = "pier_transverse_elevation"
    vw["label"] = _safe_cad_text("PIER TRANSVERSE ELEVATION (3D->2D AT P1)")
    return vw


# =============================================================================
# 3. REAL 3D MESH SECTION SLICER (concrete-only cut loops + hatch)
# =============================================================================
def _mesh_section(scene, axis, coord, u_ax, v_ax, tol=1.5):
    """Slice the concrete mesh with a plane axis=coord and return closed 2D loops in (u, v)."""
    verts = scene["verts"]
    faces = scene["faces"]
    segs = []
    for f in faces:
        if len(f) < 3:
            continue
        v0 = f[0]
        for k in range(1, len(f) - 1):
            tri = (v0, f[k], f[k + 1])
            pts = []
            for (ia, ib) in ((0, 1), (1, 2), (2, 0)):
                p = verts[tri[ia]]
                q = verts[tri[ib]]
                dp = p[axis] - coord
                dq = q[axis] - coord
                if abs(dp) < tol:
                    pts.append(p)
                if dp * dq < 0.0:
                    t = dp / (dp - dq)
                    pts.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] + (q[2] - p[2]) * t))
            uniq = []
            for pt in pts:
                if not any(abs(pt[0] - q[0]) < tol and abs(pt[1] - q[1]) < tol and abs(pt[2] - q[2]) < tol for q in uniq):
                    uniq.append(pt)
            if len(uniq) >= 2:
                a = (uniq[0][u_ax], uniq[0][v_ax])
                b = (uniq[-1][u_ax], uniq[-1][v_ax])
                if math.hypot(a[0] - b[0], a[1] - b[1]) >= tol:
                    segs.append((a, b))

    def key(p):
        return (round(p[0] / 2.0) * 2.0, round(p[1] / 2.0) * 2.0)

    adj = {}
    for (a, b) in segs:
        ka, kb = key(a), key(b)
        if ka == kb:
            continue
        adj.setdefault(ka, []).append((kb, b))
        adj.setdefault(kb, []).append((ka, a))

    unused = set()
    for k, lst in adj.items():
        for (kb, _) in lst:
            unused.add((k, kb) if k < kb else (kb, k))

    loops = []
    guard = 0
    while unused and guard < 200000:
        guard += 1
        (start, nxt) = sorted(unused)[0]
        unused.discard((start, nxt))
        loop = [start, nxt]
        cur = nxt
        while True:
            cand = None
            for (nb, _) in adj.get(cur, []):
                e = (cur, nb) if cur < nb else (nb, cur)
                if e in unused:
                    cand = nb
                    unused.discard(e)
                    break
            if cand is None:
                break
            loop.append(cand)
            cur = cand
            if cur == start:
                break
        if len(loop) >= 4:
            loops.append([(float(p[0]), float(p[1])) for p in loop[:-1]])
        elif len(loop) == 3:
            loops.append([(float(p[0]), float(p[1])) for p in loop])
    return loops


def _poly_area(poly):
    a = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def _point_in_poly(px, py, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            xin = (x2 - x1) * (py - y1) / (y2 - y1 + 1e-12) + x1
            if px < xin:
                inside = not inside
    return inside


def _build_section_view(scene, view_id, label, axis, coord, u_ax, v_ax):
    loops = _mesh_section(scene, axis, coord, u_ax, v_ax)
    if not loops:
        return None
    us = [p[0] for lp in loops for p in lp]
    vs = [p[1] for lp in loops for p in lp]
    return {
        "view_id": view_id,
        "label": _safe_cad_text(label),
        "kind": "section",
        "u_axis": u_ax, "v_axis": v_ax,
        "loops": loops,
        "bbox_2d": (min(us), max(us), min(vs), max(vs)),
    }


def _draw_section_into_block(blk, view, ox, oy):
    loops = view["loops"]
    items = sorted(loops, key=lambda lp: abs(_poly_area(lp)), reverse=True)
    used = [False] * len(items)
    n_hatch = 0
    for i, lp in enumerate(items):
        if used[i]:
            continue
        cx = sum(p[0] for p in lp) / len(lp)
        cy = sum(p[1] for p in lp) / len(lp)
        holes = []
        for j in range(i + 1, len(items)):
            if used[j]:
                continue
            if _point_in_poly(cx, cy, items[j]):
                holes.append(items[j])
                used[j] = True
        pts = [(p[0] - ox, p[1] - oy) for p in lp]
        try:
            blk.add_lwpolyline(pts, close=True, dxfattribs={"layer": "CONC_CUT"})
            hpts = [[(p[0] - ox, p[1] - oy) for p in hp] for hp in holes]
            _add_hatch_poly(blk, pts, scale=22.0, layer="CONC_HATCH", void_polys=hpts)
            n_hatch += 1
        except Exception:
            continue
    return len(items), n_hatch


def _dim_(msp, p1, p2, base, txt_h, angle=0.0):
    try:
        d = msp.add_linear_dim(base=base, p1=p1, p2=p2, dimstyle="PRO_DIM", angle=angle)
        d.render()
        return True
    except Exception:
        return False


def _level_flag_(msp, x, y, label, txt_h, sgn=1.0):
    try:
        msp.add_lwpolyline([(x, y), (x - txt_h * 1.1, y + txt_h * 1.5 * sgn), (x + txt_h * 1.1, y + txt_h * 1.5 * sgn)], close=True, dxfattribs={"layer": "LEVEL_FLAG"})
        msp.add_text(_safe_cad_text(label), dxfattribs={"height": txt_h * 0.55, "style": "ENG_ARIAL", "layer": "LEVEL_FLAG"}).set_placement((x + txt_h * 1.6, y + txt_h * 0.2), align=TextEntityAlignment.MIDDLE_LEFT)
    except Exception:
        pass


def _add_professional_dims(msp, vm, scene, txt_h):
    """Add real associative dimensions + RL level flags around one projected view."""
    x, y = float(vm["insert_xy"][0]), float(vm["insert_xy"][1])
    w, h = float(vm["width_mm"]), float(vm["height_mm"])
    bb = vm.get("bbox_2d") or [0, 0, 0, 0]
    u0, v0 = float(bb[0]), float(bb[2])
    off = txt_h * 2.8
    vid = vm["id"]
    # overall width (below view) + overall height (left of view)
    _dim_(msp, (x, y - off), (x + w, y - off), (x + w / 2.0, y - off * 1.75), txt_h)
    _dim_(msp, (x - off, y), (x - off, y + h), (x - off * 1.8, y + h / 2.0), txt_h, angle=90.0)
    # span / support chain on top for longitudinal views
    sx = scene.get("support_x_mm") or []
    if vid in ("elevation_long", "top_plan") and len(sx) >= 2:
        top = y + h + off
        for i in range(len(sx) - 1):
            p1x = x + (float(sx[i]) - u0)
            p2x = x + (float(sx[i + 1]) - u0)
            _dim_(msp, (p1x, top), (p2x, top), ((p1x + p2x) / 2.0, top + off * 0.95), txt_h)
        tx0 = x + (float(sx[0]) - u0)
        tx1 = x + (float(sx[-1]) - u0)
        _dim_(msp, (tx0, top + off * 2.4), (tx1, top + off * 2.4), ((tx0 + tx1) / 2.0, top + off * 3.3), txt_h)
    # deck width on plan
    if vid == "top_plan" and scene.get("deck_w_m"):
        hw = float(scene["deck_w_m"]) * 500.0
        xr = x + w + off
        _dim_(msp, (xr, y + h / 2.0 - hw), (xr, y + h / 2.0 + hw), (xr + off * 1.6, y + h / 2.0), txt_h, angle=90.0)
    # RL level flags on elevation
    if vid == "elevation_long":
        try:
            zs = float(scene.get("z_ref_m") or 0.0)
            zmin = float((scene.get("bbox") or [0, 0, 0, 0, 0, 0])[4])
            zmax = float((scene.get("bbox") or [0, 0, 0, 0, 0, 0])[5])
            xf = x + w + off * 3.2
            for rl_m, lbl in ((scene.get("frl_m"), "F.R.L."), (scene.get("soffit_m"), "SOFFIT"), (None, "BED / FDN")):
                z_mm = ((float(rl_m) - zs) * 1000.0) if rl_m is not None else zmin
                yy = y + (z_mm - v0)
                if z_mm < zmin - 1 or z_mm > zmax + 1:
                    continue
                _level_flag_(msp, xf, yy, "%s %.3f" % (lbl, (float(rl_m) if rl_m is not None else (zs + zmin / 1000.0))), txt_h)
                msp.add_line((x + w + txt_h * 0.4, yy), (xf, yy), dxfattribs={"layer": "LEVEL_FLAG"})
        except Exception:
            pass


# =============================================================================
# 4. COMPOSER - ONE DXF WITH ALL RAW VIEWS AS BLOCKS + MANIFEST
# =============================================================================
def _suggest_scale(w_mm, h_mm, paper_w, paper_h, margin):
    usable_w = paper_w - 2.0 * margin - 40.0
    usable_h = paper_h - 2.0 * margin - 90.0
    raw = max(w_mm / max(1.0, usable_w), h_mm / max(1.0, usable_h))
    return float(choose_clean_scale(raw, min_scale=5.0, max_scale=2000.0))


def _add_break_zigzag(blk, u0, u1, v, amp):
    n = max(3, int(abs(u1 - u0) / max(60.0, amp * 2.0)))
    pts = []
    for i in range(n + 1):
        u = u0 + (u1 - u0) * i / float(n)
        pts.append((u, v + (amp if i % 2 else -amp)))
    try:
        blk.add_lwpolyline(pts, close=False, dxfattribs={"layer": "BREAK_LINE"})
    except Exception:
        pass


def export_raw_3d_views_dxf(payload=None, out_dir=None, dpi=160):
    """Export ALL raw 3D->2D orthographic + section views of the actual 3D concrete into ONE DXF."""
    payload = payload if isinstance(payload, dict) else {}
    out_dir = Path(out_dir) if out_dir else (Path(__file__).resolve().parent.parent / "generated_gfc_sheets")
    out_dir.mkdir(parents=True, exist_ok=True)

    include_hidden = bool(payload.get("include_hidden", True))
    ratios_in = payload.get("sections")
    ratios = [float(x) for x in ratios_in] if isinstance(ratios_in, list) and ratios_in else [0.08, 0.25, 0.50, 0.75]
    wanted = payload.get("views") if isinstance(payload.get("views"), list) else None
    clip_z = payload.get("clip_deep_below_mm")
    clip_z = float(clip_z) if clip_z is not None else -6000.0

    scene = build_concrete_mesh_scene(payload)
    title_meta = payload.get("title_meta") if isinstance(payload.get("title_meta"), dict) else {}
    cad_cfg = payload.get("cad_settings") if isinstance(payload.get("cad_settings"), dict) else None

    views = []
    for vid in ("elevation_long", "top_plan", "end_elevation"):
        if wanted is not None and vid not in wanted:
            continue
        vw = _project_view(scene, vid, include_hidden=include_hidden, res_mm=55.0, clip_z_mm=(clip_z if vid != "top_plan" else None))
        if vw:
            views.append(vw)
    include_sections = wanted is None or ("sections" in (wanted or [])) or any(str(w).startswith("section") for w in (wanted or []))
    if include_sections:
        xmin = float(scene.get("bridge_x0_mm", scene["bbox"][0]))
        xmax = float(scene.get("bridge_x1_mm", scene["bbox"][1]))
        span_len = max(1000.0, xmax - xmin)
        supp_xs_raw = [float(x) for x in (scene.get("support_x_mm") or [xmin, xmax])]
        if len(supp_xs_raw) < 2:
            supp_xs_raw = [xmin, xmax]
        span_mids = [
            0.5 * (supp_xs_raw[i] + supp_xs_raw[i + 1])
            for i in range(len(supp_xs_raw) - 1)
        ]

        _s1_raw = payload.get("stage1_result") if isinstance(payload.get("stage1_result"), dict) else {}
        _p_raw = payload.get("P") if isinstance(payload.get("P"), dict) else (_s1_raw.get("P") if isinstance(_s1_raw.get("P"), dict) else {})
        _r_raw = payload.get("res") if isinstance(payload.get("res"), dict) else (_s1_raw if _s1_raw else {})
        _g3_raw = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else None
        raw_span_groups = resolve_unique_span_groups(app_P=_p_raw, app_res=_r_raw, geometry_3d=_g3_raw)

        if isinstance(ratios_in, list) and ratios_in:
            pier_xs = supp_xs_raw[1:-1] if len(supp_xs_raw) >= 3 else []
            seen_x: list[float] = []
            for r in ratios:
                x_cut = xmin + float(r) * span_len
                # Never slice straight through an intermediate pier axis (e.g. 0.50 L on a 2-span bridge!)
                if pier_xs and any(abs(x_cut - px) < 1200.0 for px in pier_xs):
                    x_cut = min(span_mids, key=lambda xm: abs(xm - x_cut))
                if any(abs(x_cut - sx) < 250.0 for sx in seen_x):
                    continue
                seen_x.append(x_cut)
                vw = _build_section_view(
                    scene,
                    "section_" + str(int(round(float(r) * 100))).zfill(2),
                    "CONCRETE CROSS-SECTION @ %.2f L (X = %.0f mm)" % (float(r), x_cut),
                    0,
                    x_cut,
                    1,
                    2,
                )
                if vw:
                    views.append(vw)
        else:
            # Default: slice true clear-span midpoints for EVERY unique span group + Span 1 near-support & quarter-span!
            sp0_len = max(1000.0, supp_xs_raw[1] - supp_xs_raw[0])
            cut_plan: list[tuple[str, str, float]] = [
                ("section_08", f"CONCRETE CROSS-SECTION NEAR SUPPORT (X = {supp_xs_raw[0] + 0.08 * sp0_len:.0f} mm)", supp_xs_raw[0] + 0.08 * sp0_len),
                ("section_25", f"CONCRETE CROSS-SECTION @ SPAN 1 QUARTER (X = {supp_xs_raw[0] + 0.25 * sp0_len:.0f} mm)", supp_xs_raw[0] + 0.25 * sp0_len),
            ]
            if raw_span_groups:
                for g_i, grp in enumerate(raw_span_groups):
                    si = max(0, min(len(span_mids) - 1, int(grp.get("sample_span_idx", 0))))
                    xm_g = span_mids[si]
                    fam_u = str(grp.get("family_label") or grp.get("type") or "SPAN").upper()
                    cut_plan.append((
                        f"section_span_{si + 1}" if len(raw_span_groups) > 1 else "section_50",
                        f"SECTION AT SPAN {si + 1} ({fam_u}) (X = {xm_g:.0f} mm)",
                        xm_g,
                    ))
            else:
                cut_plan.append(("section_50", f"CONCRETE CROSS-SECTION @ MID-SPAN (X = {span_mids[0]:.0f} mm)", span_mids[0]))
            for sid, slbl, x_cut in cut_plan:
                vw = _build_section_view(scene, sid, slbl, 0, x_cut, 1, 2)
                if vw:
                    views.append(vw)
        try:
            vw = _build_section_view(scene, "long_section",
                                     "CONCRETE LONGITUDINAL SECTION THROUGH CENTRE (Y = 0 mm)",
                                     1, 0.0, 0, 2)
            if vw:
                views.append(vw)
        except Exception:
            pass
        try:
            z_soffit_mm = None
            try:
                z_soffit_mm = (float(scene.get("soffit_m")) - float(scene.get("z_ref_m"))) * 1000.0
            except Exception:
                z_soffit_mm = None
            if z_soffit_mm is None:
                z_soffit_mm = scene["bbox"][5] - 600.0
            vw = _build_section_view(scene, "plan_cut",
                                     "HORIZONTAL PLAN CUT AT DECK SOFFIT (Z = %.0f mm)" % z_soffit_mm,
                                     2, z_soffit_mm, 0, 1)
            if vw:
                views.append(vw)
        except Exception:
            pass

    if not views:
        return {"ok": False, "error": "no views could be built for this bridge"}

    bbox_all = scene["bbox"]
    ref_dim = max(3200.0, float(bbox_all[1] - bbox_all[0]), float(bbox_all[3] - bbox_all[2]))
    doc, msp, txt_h = _setup_professional_dxf_doc(ref_scale_mm=min(ref_dim, 24000.0), cad_settings=cad_cfg)

    view_meta = []
    for vw in views:
        vid = str(vw.get("view_id"))
        blk_name = "RAWVIEW_" + "".join(ch if ch.isalnum() else "_" for ch in vid.upper())[:28]
        try:
            blk = doc.blocks.new(name=blk_name)
        except Exception:
            continue
        bb = vw.get("bbox_2d") or (0.0, 1.0, 0.0, 1.0)
        u0, v0 = float(bb[0]), float(bb[2])
        if vw.get("kind") == "section":
            n_poly, n_hatch = _draw_section_into_block(blk, vw, u0, v0)
            meta = {"segments_visible": 0, "segments_hidden": 0, "polys": n_poly, "hatches": n_hatch}
        else:
            nv = nh = 0
            for (a0, b0, a1, b1) in vw["visible"]:
                blk.add_line((a0 - u0, b0 - v0), (a1 - u0, b1 - v0), dxfattribs={"layer": "CONC_OUTLINE"})
                nv += 1
            for (a0, b0, a1, b1) in vw["hidden"]:
                blk.add_line((a0 - u0, b0 - v0), (a1 - u0, b1 - v0), dxfattribs={"layer": "CONC_HIDDEN"})
                nh += 1
            if vw.get("clip_z_mm") is not None:
                _add_break_zigzag(blk, 0.0, float(bb[1] - bb[0]), float(vw["clip_z_mm"]) - v0, max(60.0, (bb[1] - bb[0]) * 0.01))
            meta = {"segments_visible": nv, "segments_hidden": nh, "polys": 0, "hatches": 0}
        w_mm = max(50.0, float(bb[1] - bb[0]))
        h_mm = max(50.0, float(bb[3] - bb[2]))
        view_meta.append({
            "id": vid, "label": vw.get("label") or vid, "block": blk_name,
            "width_mm": round(w_mm, 1), "height_mm": round(h_mm, 1),
            "bbox_2d": [round(float(x), 1) for x in bb],
            "scale_hint_A3": _suggest_scale(w_mm, h_mm, 420.0, 297.0, 12.0),
            "scale_hint_A1": _suggest_scale(w_mm, h_mm, 841.0, 594.0, 20.0),
            "segments_visible": meta["segments_visible"],
            "segments_hidden": meta["segments_hidden"],
            "polys": meta["polys"], "hatches": meta["hatches"],
        })

    explode_views = bool(payload.get("explode_views", True))
    gap_u = txt_h * 24.0
    gap_v = txt_h * 18.0
    placed_boxes = []
    col_w = [0.0, 0.0]
    for idx, vm in enumerate(view_meta):
        col_w[idx % 2] = max(col_w[idx % 2], float(vm["width_mm"]))
    col_x = [0.0, col_w[0] + gap_u]
    y_cursor = [0.0, 0.0]
    for idx, vm in enumerate(view_meta):
        col = idx % 2
        w = float(vm["width_mm"])
        h = float(vm["height_mm"])
        x = col_x[col]
        y = y_cursor[col] - h
        ins_ref = msp.add_blockref(vm["block"], (x, y), dxfattribs={"layer": "0"})
        if explode_views:
            try:
                ins_ref.explode()
                vm["exploded"] = True
            except Exception:
                vm["exploded"] = False
        else:
            vm["exploded"] = False
        vm["insert_xy"] = [round(x, 1), round(y, 1)]
        _ty = y + h + txt_h * 9.0
        while any(abs((_ty) - _b[1]) < txt_h * 2.2 and not (_b[2] < x - 50 or _b[0] > x + w + 50) for _b in placed_boxes):
            _ty += txt_h * 2.4
        placed_boxes.append((x, _ty, x + w, _ty + txt_h * 0.9))
        msp.add_text(
            _safe_cad_text(str(vm["label"])),
            dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"},
        ).set_placement((x + w / 2.0, _ty), align=TextEntityAlignment.BOTTOM_CENTER)
        msp.add_text(
            _safe_cad_text("SCALE 1:%d (A1) / 1:%d (A3)" % (int(vm["scale_hint_A1"]), int(vm["scale_hint_A3"]))),
            dxfattribs={"height": txt_h * 0.40, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"},
        ).set_placement((x + w / 2.0, y - txt_h * 6.2), align=TextEntityAlignment.TOP_CENTER)
        try:
            _add_professional_dims(msp, vm, scene, txt_h)
        except Exception:
            pass
        _txt_top = y + h + txt_h * 7.5
        _txt_bot = y - txt_h * 6.5
        for _box_y, _is_top in ((_txt_top, True), (_txt_bot, False), ((x, y), None)):
            pass
        y_cursor[col] = y - h - gap_v - txt_h * 3.0

    top_y = txt_h * 2.4
    msp.add_text(
        _safe_cad_text("RAW 3D TO 2D ORTHOGRAPHIC + SECTION VIEWS (ACTUAL 3D CONCRETE) - NO TITLE BLOCK"),
        dxfattribs={"height": txt_h * 1.15, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"},
    ).set_placement((0.0, top_y), align=TextEntityAlignment.BOTTOM_LEFT)
    meta_lines = [
        "BRIDGE TYPE: " + str(scene.get("bridge_type")).upper() + "  |  SPANS: " + str(scene.get("n_spans")) +
        "  |  TOTAL LENGTH: %.2f m  |  DECK WIDTH: %.2f m" % (float(scene.get("total_len_m") or 0), float(scene.get("deck_w_m") or 0)),
        "PROJECT: " + str(title_meta.get("project_title") or "BRIDGE") +
        "   |   CONSULTANT: " + str(title_meta.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD"),
        "VISIBLE = CONC_OUTLINE (continuous)   |   HIDDEN = CONC_HIDDEN (dashed/dotted)   |   CUT CONCRETE = CONC_CUT + CONC_HATCH",
        "UNITS: 1:1 MILLIMETRES   |   EACH VIEW IS A NAMED BLOCK - RE-ARRANGE / SCALE / CROP FREELY   |   Z-BUFFER HLR ON REAL 3D MESH",
    ]
    for i, ln in enumerate(meta_lines):
        msp.add_text(_safe_cad_text(ln), dxfattribs={"height": txt_h * 0.50, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
            (0.0, top_y - txt_h * (0.9 + 0.66 * i)), align=TextEntityAlignment.TOP_LEFT)

    idx_top = min((vm["insert_xy"][1] for vm in view_meta), default=0.0) - txt_h * 9.0
    row_h = txt_h * 1.05
    msp.add_text("RAW VIEW INDEX (for the arranging AI / consultant)",
                 dxfattribs={"height": txt_h * 0.72, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement(
        (0.0, idx_top), align=TextEntityAlignment.BOTTOM_LEFT)
    hdr = "ID | BLOCK NAME | SIZE (mm) | A3 SCALE | A1 SCALE | VISIBLE | HIDDEN | CUT POLYS"
    msp.add_text(_safe_cad_text(hdr), dxfattribs={"height": txt_h * 0.44, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
        (0.0, idx_top - row_h * 1.2), align=TextEntityAlignment.TOP_LEFT)
    for i, vm in enumerate(view_meta):
        row = "%s | %s | %.0f x %.0f | 1:%.0f | 1:%.0f | %d | %d | %d" % (
            vm["id"], vm["block"], vm["width_mm"], vm["height_mm"],
            vm["scale_hint_A3"], vm["scale_hint_A1"], vm["segments_visible"], vm["segments_hidden"], vm["polys"])
        msp.add_text(_safe_cad_text(row), dxfattribs={"height": txt_h * 0.42, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
            (0.0, idx_top - row_h * (2.15 + i)), align=TextEntityAlignment.TOP_LEFT)

    enforce_cad_dxf_standards(doc)
    aud = doc.audit()
    uid = "%d_%s" % (int(time.time()), uuid.uuid4().hex[:5])
    stem = "RAW_3D_VIEWS_" + str(scene.get("bridge_type") or "bridge") + "_" + uid
    dxf_path = out_dir / (stem + ".dxf")
    png_path = out_dir / (stem + ".png")
    pdf_path = out_dir / (stem + ".pdf")
    doc.saveas(str(dxf_path))
    render_info = {}
    if bool(payload.get("preview", True)):
        try:
            render_info = _render_dxf_directly_to_png_and_pdf(doc, png_path, pdf_path, dpi=dpi)
        except Exception:
            pass

    manifest = {
        "schema": "raw_3d_views/v2",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "component_filter": {
            "available_groups": {k: GROUP_LABELS[k] for k in COMPONENT_GROUPS},
            "included": scene.get("component_groups_included"),
            "excluded": scene.get("component_groups_excluded"),
            "mesh_counts": scene.get("component_group_mesh_counts"),
        },
        "bridge": {
            "bridge_type": scene.get("bridge_type"),
            "family": scene.get("family"),
            "n_spans": scene.get("n_spans"),
            "total_len_m": scene.get("total_len_m"),
            "deck_w_m": scene.get("deck_w_m"),
            "bbox_mm": [round(float(x), 1) for x in scene["bbox"]],
            "mesh_vertices": len(scene["verts"]),
            "mesh_faces": len(scene["faces"]),
        },
        "units": "millimetre_1_to_1",
        "hidden_line_method": "per_view_z_buffer_over_actual_3d_concrete_mesh_triangles",
        "layers": {"visible": "CONC_OUTLINE", "hidden": "CONC_HIDDEN", "cut": "CONC_CUT",
                   "hatch": "CONC_HATCH", "break": "BREAK_LINE"},
        "views": view_meta,
        "dxf_filename": dxf_path.name,
        "note": ("Each view is a named AutoCAD BLOCK. Insert, move, scale (clean scales only), crop and compose into any "
                 "A1/A2/A3 title block. Hidden lines are pre-classified from the real 3D concrete mesh."),
    }
    manifest_path = out_dir / (stem + "_MANIFEST.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "ok": True,
        "dxf_path": str(dxf_path),
        "dxf_filename": dxf_path.name,
        "png_path": str(png_path) if png_path.exists() else "",
        "png_filename": png_path.name if png_path.exists() else "",
        "pdf_path": str(pdf_path) if pdf_path.exists() else "",
        "pdf_filename": pdf_path.name if pdf_path.exists() else "",
        "manifest_path": str(manifest_path),
        "manifest_filename": manifest_path.name,
        "views": view_meta,
        "bridge": manifest["bridge"],
        "component_filter": manifest["component_filter"],
        "view_count": len(view_meta),
        "segments_visible": sum(int(v.get("segments_visible") or 0) for v in view_meta),
        "segments_hidden": sum(int(v.get("segments_hidden") or 0) for v in view_meta),
        "render": render_info,
        "audit": {
            "dxf_version": "R2018",
            "insunits": 4,
            "dxf_audit_errors": len(aud.errors),
            "blocks": [vm["block"] for vm in view_meta],
            "hidden_line_layer_present": "CONC_HIDDEN" in [ly.dxf.name for ly in doc.layers],
        },
    }


# =============================================================================
# 5. A1 CONSULTANT-FORMATTED 3D -> 2D PROJECTED GAD SHEET (K-222, v6.72.0)
# =============================================================================
def _map_gad_components_to_3d_groups(gad_components: dict[str, Any] | None) -> list[str] | None:
    """Translate 14 user-facing Standard GAD toggles into 3D concrete mesh COMPONENT_GROUPS."""
    if not isinstance(gad_components, dict) or not gad_components:
        return None
    out: list[str] = []
    if gad_components.get("superstructure", True):
        out.append("superstructure")
    if gad_components.get("cross_girders", True):
        out.append("cross_girder")
    if gad_components.get("crash_barrier", True) or gad_components.get("footpath", False):
        out.append("deck_furniture")
    if gad_components.get("bearings", True) or gad_components.get("seismic_stoppers", True):
        out.append("bearings")
    if gad_components.get("superstructure", True) or gad_components.get("foundation", True):
        out.append("pier")
    if gad_components.get("foundation", True):
        out.append("foundation")
    if gad_components.get("return_walls", True) or gad_components.get("approach_slab", True) or gad_components.get("foundation", True):
        out.append("abutment")
    if gad_components.get("stone_pitching", True):
        out.append("pitching")
    return out or ["superstructure"]


def _place_projected_view_in_box(
    msp,
    vw: dict[str, Any],
    x0: float,
    y0: float,
    box_w: float,
    box_h: float,
    fixed_scale: float | None = None,
) -> dict[str, Any]:
    """Scale & draw a projected 3D->2D view or section slice cleanly inside an A1 paper zone."""
    from app.components.cad_native_primitives import cad_line, cad_pl
    from app.components.psc_abutment_parametric import cad_hatch_polygon

    bb = vw.get("bbox_2d") or (0.0, 1000.0, 0.0, 1000.0)
    u0, u1, v0, v1 = float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])
    w_mm = max(100.0, u1 - u0)
    h_mm = max(100.0, v1 - v0)
    sc = fixed_scale if fixed_scale is not None else min(box_w / w_mm, box_h / h_mm)
    sc = min(sc, box_w / w_mm, box_h / h_mm)
    draw_w = w_mm * sc
    draw_h = h_mm * sc
    ox = x0 + 0.5 * (box_w - draw_w)
    oy = y0 + 0.5 * (box_h - draw_h)

    n_vis = n_hid = n_poly = 0
    if vw.get("kind") == "section":
        sec_loops = vw.get("loops") or vw.get("polys") or []
        for poly in sec_loops:
            pts = [(ox + (float(p[0]) - u0) * sc, oy + (float(p[1]) - v0) * sc) for p in poly]
            if len(pts) >= 3:
                cad_pl(msp, pts, layer="CONC_OUTLINE", close=True)
                try:
                    cad_hatch_polygon(msp, pts, pattern="ANSI31", scale=2.6, layer="CONC_HATCH")
                except Exception:
                    pass
                n_poly += 1
        for (a0, b0, a1, b1) in (vw.get("segments") or []):
            cad_line(msp, ox + (a0 - u0) * sc, oy + (b0 - v0) * sc, ox + (a1 - u0) * sc, oy + (b1 - v0) * sc, layer="CONC_OUTLINE")
            n_vis += 1
    else:
        for (a0, b0, a1, b1) in (vw.get("hidden") or []):
            cad_line(msp, ox + (a0 - u0) * sc, oy + (b0 - v0) * sc, ox + (a1 - u0) * sc, oy + (b1 - v0) * sc, layer="CONC_HIDDEN")
            n_hid += 1
        for (a0, b0, a1, b1) in (vw.get("visible") or []):
            cad_line(msp, ox + (a0 - u0) * sc, oy + (b0 - v0) * sc, ox + (a1 - u0) * sc, oy + (b1 - v0) * sc, layer="CONC_OUTLINE")
            n_vis += 1

    return {
        "ox": ox,
        "oy": oy,
        "draw_w": draw_w,
        "draw_h": draw_h,
        "scale": sc,
        "scale_inv": max(1, int(round(1.0 / max(1e-6, sc)))),
        "w_mm": w_mm,
        "h_mm": h_mm,
        "u0": u0,
        "v0": v0,
        "segments_visible": n_vis,
        "segments_hidden": n_hid,
        "polys": n_poly,
    }


def export_3d_to_2d_formatted_gad(
    payload: dict[str, Any] | None = None,
    out_dir: Path | str | None = None,
    dpi: int = 180,
) -> dict[str, Any]:
    """Build a Consultant A1-Formatted 2D GAD directly by projecting the LIVE 3D Concrete Model (K-222).

    Arranges 3D->2D Elevation, Top Plan, End Elevation and Mid-Span Concrete Slice cleanly inside
    an A1 Border & Title Block with native dimensions, RL datum flags, Salient Data table,
    AutoCAD R2018 .dxf, White Vector .pdf, and Preview .png.
    """
    from app.components.cad_native_primitives import (
        cad_dim_h,
        cad_dim_v,
        cad_line,
        cad_rect,
        cad_solid_tri,
        cad_text,
        cad_title_underlined,
        new_consultant_dxf,
    )
    from app.components.psc_abutment_parametric import draw_a1_border_and_titleblock
    from app.components.tbeam_girder_parametric import _audit_sheet_stats

    payload = dict(payload) if isinstance(payload, dict) else {}
    out_dir = Path(out_dir) if out_dir else (Path(__file__).resolve().parent.parent / "generated_gfc_sheets")
    out_dir.mkdir(parents=True, exist_ok=True)

    gad_comps = payload.get("gad_components")
    if isinstance(gad_comps, dict) and "include_components" not in payload:
        payload["include_components"] = _map_gad_components_to_3d_groups(gad_comps)

    include_hidden = bool(payload.get("include_hidden", True))
    clip_z_in = payload.get("clip_deep_below_mm")

    scene = build_concrete_mesh_scene(payload)
    clip_z = (
        float(clip_z_in)
        if clip_z_in is not None
        else min(-7500.0, float(scene.get("min_fnd_cap_bot_z_mm", -2000.0)) - 5500.0)
    )
    title_meta = payload.get("title_meta") if isinstance(payload.get("title_meta"), dict) else {}
    project_title = str(title_meta.get("project_title") or "BRIDGE GENERAL ARRANGEMENT (3D -> 2D PROJECTED)").strip()
    client_name = str(title_meta.get("client_name") or "NHAI / PWD / STATE HIGHWAY AUTHORITY").strip()
    dwg_prefix = str(title_meta.get("dwg_no_prefix") or "AIC/BRG/2026").strip()

    vw_elev = _project_view(scene, "elevation_long", include_hidden=include_hidden, res_mm=65.0, clip_z_mm=clip_z)
    vw_plan = _project_view(scene, "top_plan", include_hidden=include_hidden, res_mm=65.0, clip_z_mm=None)

    xmin = float(scene.get("bridge_x0_mm", scene["bbox"][0]))
    xmax = float(scene.get("bridge_x1_mm", scene["bbox"][1]))
    # Resolve unique span groups and slice at the EXACT clear-span midpoint of EACH unique group!
    supp_xs = [float(x) for x in (scene.get("support_x_mm") or [xmin, xmax])]
    if len(supp_xs) < 2:
        supp_xs = [xmin, xmax]
    _s1_fmt = payload.get("stage1_result") if isinstance(payload.get("stage1_result"), dict) else {}
    _p_fmt = payload.get("P") if isinstance(payload.get("P"), dict) else (_s1_fmt.get("P") if isinstance(_s1_fmt.get("P"), dict) else {})
    _r_fmt = payload.get("res") if isinstance(payload.get("res"), dict) else (_s1_fmt if _s1_fmt else {})
    _g3_fmt = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else None
    span_groups = resolve_unique_span_groups(app_P=_p_fmt, app_res=_r_fmt, geometry_3d=_g3_fmt)

    is_multi_span = int(scene.get("n_spans") or 1) >= 2 and str(scene.get("family") or "") != "box_culvert" and len(supp_xs) >= 3
    vw_end = None
    end_view_title = "END / TRANSVERSE ELEVATION"
    if is_multi_span:
        min_sp = min(abs(float(supp_xs[i + 1]) - float(supp_xs[i])) for i in range(len(supp_xs) - 1))
        hw_pier = max(2400.0, min(3800.0, 0.25 * min_sp))
        vw_end = _project_pier_transverse_view(scene, float(supp_xs[1]), half_window_mm=hw_pier, include_hidden=include_hidden, res_mm=55.0, clip_z_mm=clip_z)
        if vw_end:
            end_view_title = f"PIER P1 TRANSVERSE ELEVATION ({str(scene.get('pier_type') or 'PIER').upper()})"
    if not vw_end:
        vw_end = _project_view(scene, "end_elevation", include_hidden=include_hidden, res_mm=55.0, clip_z_mm=clip_z)

    section_slices: list[dict[str, Any]] = []
    if span_groups and len(span_groups) >= 2:
        for grp in span_groups[:3]:
            si = max(0, min(len(supp_xs) - 2, int(grp.get("sample_span_idx", 0))))
            x_mid_g = 0.5 * (float(supp_xs[si]) + float(supp_xs[si + 1]))
            fam_short_map = {
                "tbeam": "RCC T-BEAM",
                "psci": "PSC I-GIRDER",
                "splate": "STEEL PLATE",
                "sbox": "STEEL BOX",
                "box": "PSC BOX",
                "slab": "RCC SLAB",
                "boxb": "BOX CULVERT",
                "truss": "STEEL TRUSS",
                "arch": "TIED ARCH",
                "cs": "CABLE-STAYED",
                "extra": "EXTRADOSED",
                "susp": "SUSPENSION",
            }
            fam_lbl_g = fam_short_map.get(str(grp.get("type") or "").lower(), str(grp.get("family_label") or grp.get("type") or "SPAN").upper())
            sec_id_g = f"section_span_{si + 1}"
            sec_title_g = f"SECTION AT SPAN {si + 1} ({fam_lbl_g})"
            try:
                vw_s = _build_section_view(scene, sec_id_g, sec_title_g, 0, x_mid_g, 1, 2)
                if vw_s and (vw_s.get("loops") or vw_s.get("polys") or vw_s.get("segments")):
                    section_slices.append({
                        "id": sec_id_g,
                        "title": sec_title_g,
                        "span_idx": si,
                        "span_no": si + 1,
                        "type": str(grp.get("type") or ""),
                        "family_label": fam_lbl_g,
                        "x_cut_mm": round(x_mid_g, 1),
                        "view": vw_s,
                    })
            except Exception:
                pass
    if not section_slices:
        x_mid = 0.5 * (float(supp_xs[0]) + float(supp_xs[1])) if len(supp_xs) >= 2 else 0.5 * (xmin + xmax)
        try:
            vw_sec = _build_section_view(scene, "section_50", "MID-SPAN 3D CONCRETE SLICE (0.50 L)", 0, x_mid, 1, 2)
            if vw_sec and (vw_sec.get("loops") or vw_sec.get("polys") or vw_sec.get("segments")):
                section_slices.append({
                    "id": "section_50",
                    "title": "MID-SPAN 3D CONCRETE SLICE (0.50 L)",
                    "span_idx": 0,
                    "span_no": 1,
                    "type": str(scene.get("bridge_type") or ""),
                    "family_label": str(scene.get("bridge_type") or "").upper(),
                    "x_cut_mm": round(x_mid, 1),
                    "view": vw_sec,
                })
        except Exception:
            pass

    doc, msp = new_consultant_dxf()
    bt_lbl = str(scene.get("bridge_type") or "BRIDGE").upper()
    n_sp = int(scene.get("n_spans") or 1)
    tot_l = float(scene.get("total_len_m") or 0.0)
    dk_w = float(scene.get("deck_w_m") or 0.0)

    draw_a1_border_and_titleblock(
        msp,
        title=f"LIVE 3D -> 2D PROJECTED GAD — {bt_lbl} BRIDGE",
        subtitle=f"SPANS: {n_sp} | TOTAL LENGTH: {tot_l:.2f}m | DECK WIDTH: {dk_w:.2f}m | Z-BUFFER HLR",
        dwg_no=f"{dwg_prefix}/GAD-3D2D-01",
        scale_txt="AUTO-FIT A1",
        sheet_meta=f"ACTUAL 3D CONCRETE PROJECTION | VISIBLE + HIDDEN LINES | {client_name}",
        project_title=project_title,
    )

    placed: dict[str, Any] = {}
    shared_sc = None
    if vw_elev and vw_plan:
        bb_e = vw_elev["bbox_2d"]
        bb_p = vw_plan["bbox_2d"]
        sc_e = min(465.0 / max(1000.0, bb_e[1] - bb_e[0]), 162.0 / max(1000.0, bb_e[3] - bb_e[2]))
        sc_p = min(465.0 / max(1000.0, bb_p[1] - bb_p[0]), 138.0 / max(1000.0, bb_p[3] - bb_p[2]))
        shared_sc = min(sc_e, sc_p)

    # Zone A (Top-Left): Longitudinal Elevation
    if vw_elev:
        pe = _place_projected_view_in_box(msp, vw_elev, 48.0, 365.0, 465.0, 162.0, fixed_scale=shared_sc)
        placed["elevation_long"] = pe
        cad_dim_h(msp, pe["ox"], pe["ox"] + pe["draw_w"], pe["oy"] + pe["draw_h"] + 13.0, pe["oy"] + pe["draw_h"], f"{int(round(pe['w_mm']))} OVERALL LENGTH", h=1.7)
        cad_dim_v(msp, pe["oy"], pe["oy"] + pe["draw_h"], pe["ox"] - 12.0, pe["ox"], f"{int(round(pe['h_mm']))} HT.", h=1.55)
        # RL Markers on Right of Elevation
        z_ref_m = float(scene.get("z_ref_m") or 0.0)
        rx_rl = pe["ox"] + pe["draw_w"] + 6.0
        prev_rl_y = 9999.0
        for rl_val, tag in ((scene.get("frl_m"), "F.R.L."), (scene.get("soffit_m"), "SOFFIT")):
            if rl_val is None:
                continue
            z_mm = (float(rl_val) - z_ref_m) * 1000.0
            yy = min(prev_rl_y - 6.0, pe["oy"] + (z_mm - pe["v0"]) * pe["scale"])
            if pe["oy"] - 8.0 <= yy <= pe["oy"] + pe["draw_h"] + 8.0:
                cad_solid_tri(msp, [(rx_rl, yy), (rx_rl - 1.5, yy + 2.4), (rx_rl + 1.5, yy + 2.4)], layer="CONC_OUTLINE")
                cad_line(msp, rx_rl - 4.0, yy, rx_rl + 32.0, yy, layer="DIMENSIONS")
                cad_text(msp, f"{tag}={float(rl_val):.3f}m", rx_rl + 2.5, yy + 1.0, h=1.48, layer="TEXT_NOTE", align=TextEntityAlignment.BOTTOM_LEFT)
                prev_rl_y = yy
        cad_title_underlined(msp, "LONGITUDINAL ELEVATION (3D CONCRETE MESH)", f"(SCALE 1:{pe['scale_inv']})", pe["ox"] + 0.5 * pe["draw_w"], pe["oy"] - 12.0, h=2.3)

    # Zone B (Bottom-Left): Top Plan View
    if vw_plan:
        pp = _place_projected_view_in_box(msp, vw_plan, 48.0, 128.0, 465.0, 140.0, fixed_scale=shared_sc)
        placed["top_plan"] = pp
        cad_dim_h(msp, pp["ox"], pp["ox"] + pp["draw_w"], pp["oy"] + pp["draw_h"] + 12.0, pp["oy"] + pp["draw_h"], f"{int(round(pp['w_mm']))} OVERALL PLAN LENGTH", h=1.65)
        cad_dim_v(msp, pp["oy"], pp["oy"] + pp["draw_h"], pp["ox"] - 12.0, pp["ox"], f"{int(round(pp['h_mm']))} W", h=1.55)
        cad_title_underlined(msp, "TOP PLAN VIEW (3D CONCRETE MESH)", f"(SCALE 1:{pp['scale_inv']})", pp["ox"] + 0.5 * pp["draw_w"], pp["oy"] - 14.0, h=2.3)

    # Zone C (Top-Right): Unoccluded Pier P1 Transverse Elevation (multi-span) or End Elevation (1-span)
    if vw_end:
        pd = _place_projected_view_in_box(msp, vw_end, 592.0, 365.0, 210.0, 162.0)
        placed["end_elevation"] = pd
        if is_multi_span:
            placed["pier_transverse_elevation"] = pd
        cad_dim_h(msp, pd["ox"], pd["ox"] + pd["draw_w"], pd["oy"] + pd["draw_h"] + 13.0, pd["oy"] + pd["draw_h"], f"{int(round(pd['w_mm']))} WIDTH", h=1.6)
        cad_dim_v(msp, pd["oy"], pd["oy"] + pd["draw_h"], pd["ox"] - 11.0, pd["ox"], f"{int(round(pd['h_mm']))}", h=1.5)
        cad_title_underlined(msp, end_view_title, f"(SCALE 1:{pd['scale_inv']})", pd["ox"] + 0.5 * pd["draw_w"], pd["oy"] - 12.0, h=2.05)

    # Zone D1 (Middle-Right): Per-Group Mid-Span 3D Concrete Cross-Section Slice(s)
    if len(section_slices) == 1:
        sl0 = section_slices[0]
        ps = _place_projected_view_in_box(msp, sl0["view"], 592.0, 198.0, 210.0, 108.0)
        placed[sl0["id"]] = ps
        placed["section_50"] = ps
        placed["span_sections"] = [{**ps, "id": sl0["id"], "title": sl0["title"], "span_no": sl0["span_no"], "type": sl0["type"], "x_cut_mm": sl0["x_cut_mm"]}]
        cad_dim_h(msp, ps["ox"], ps["ox"] + ps["draw_w"], ps["oy"] + ps["draw_h"] + 10.0, ps["oy"] + ps["draw_h"], f"{int(round(ps['w_mm']))} DECK W", h=1.5)
        cad_title_underlined(msp, sl0["title"], f"(SCALE 1:{ps['scale_inv']})", ps["ox"] + 0.5 * ps["draw_w"], ps["oy"] - 11.0, h=2.0)
    elif len(section_slices) >= 2:
        n_sl = len(section_slices)
        zone_x0, zone_w = 582.0, 234.0
        gap_sl = 12.0 if n_sl == 2 else 8.0
        box_w_sl = (zone_w - (n_sl - 1) * gap_sl) / float(n_sl)
        span_sec_placed: list[dict[str, Any]] = []
        for idx_sl, sl in enumerate(section_slices):
            bx_sl = zone_x0 + idx_sl * (box_w_sl + gap_sl)
            ps = _place_projected_view_in_box(msp, sl["view"], bx_sl, 198.0, box_w_sl, 102.0)
            placed[sl["id"]] = ps
            if idx_sl == 0:
                placed["section_50"] = ps
            span_sec_placed.append({
                **ps,
                "id": sl["id"],
                "title": sl["title"],
                "span_no": sl["span_no"],
                "type": sl["type"],
                "x_cut_mm": sl["x_cut_mm"],
            })
            cad_dim_h(msp, ps["ox"], ps["ox"] + ps["draw_w"], ps["oy"] + ps["draw_h"] + 8.5, ps["oy"] + ps["draw_h"], f"{int(round(ps['w_mm']))} W", h=1.22)
            cad_title_underlined(
                msp,
                sl["title"],
                f"(SCALE 1:{ps['scale_inv']})",
                bx_sl + 0.5 * box_w_sl,
                ps["oy"] - 10.5,
                h=1.42 if n_sl == 2 else 1.18,
            )
        placed["span_sections"] = span_sec_placed

    # Zone D2 (Bottom-Right above Titleblock): 3D Projection Salient Metadata Box
    bx0, by0, bw, bh = 588.0, 74.0, 224.0, 96.0
    cad_rect(msp, bx0, by0, bw, bh, layer="TABLE_GRID")
    cad_text(msp, "3D -> 2D PROJECTION SUMMARY", bx0 + bw * 0.5, by0 + bh - 5.5, h=1.95, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_line(msp, bx0, by0 + bh - 11.0, bx0 + bw, by0 + bh - 11.0, layer="TABLE_GRID")
    incl_grps = ", ".join(scene.get("component_groups_included") or [])
    pt_lbl = str(scene.get("pier_type") or "wall").upper()
    ab_lbl = str(scene.get("abut_type") or "wall").upper()
    cm_lbl = str(scene.get("deck_camber_type") or "two_way").upper()
    fam_row_val = (
        ("MIXED (" + " + ".join(str(g.get("type") or "").upper() for g in span_groups[:3]) + ")")
        if len(span_groups) >= 2
        else f"{bt_lbl} ({scene.get('family') or ''})"
    )
    rows_3d = [
        ("BRIDGE FAMILY", fam_row_val[:38]),
        ("SPANS / LENGTH", f"{n_sp} SPAN(S) | L = {tot_l:.2f} m"),
        ("DECK / FOOTPATH", f"W={dk_w:.2f}m | FP:{scene.get('foot_count', 0)} | {cm_lbl}"),
        ("PIER / ABUTMENT", f"PIER:{pt_lbl} | ABUT:{ab_lbl}"),
        ("F.R.L. / SOFFIT", f"{scene.get('frl_m') or '-'} m / {scene.get('soffit_m') or '-'} m"),
        ("3D MESH ENGINE", f"{len(scene['verts'])} VERTS | {len(scene['faces'])} FACES"),
        ("ACTIVE GROUPS", incl_grps[:38].upper() or "ALL CONCRETE"),
        ("UNITS / FORMAT", "A1 AUTOCAD R2018 + WHITE PDF"),
    ]
    for idx_r, (rk, rv) in enumerate(rows_3d):
        yr = by0 + bh - 16.5 - idx_r * 9.5
        cad_text(msp, rk, bx0 + 4.0, yr, h=1.42, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)
        cad_text(msp, f": {rv}", bx0 + 68.0, yr, h=1.38, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)

    uid = "%d_%s" % (int(time.time()), uuid.uuid4().hex[:5])
    stem = f"GAD_3D_TO_2D_{str(scene.get('bridge_type') or 'bridge').upper()}_{uid}"
    dxf_path = out_dir / f"{stem}.dxf"
    png_path = out_dir / f"{stem}.png"
    pdf_path = out_dir / f"{stem}.pdf"
    enforce_cad_dxf_standards(doc)
    doc.saveas(str(dxf_path))
    stats = _audit_sheet_stats(doc, dxf_path)

    render_info = {}
    try:
        render_info = _render_dxf_directly_to_png_and_pdf(doc, png_path, pdf_path, dpi=dpi)
    except Exception as exc:
        render_info = {"error": str(exc)}

    return {
        "ok": True,
        "mode": "3d_to_2d_formatted_gad",
        "dxf_path": str(dxf_path),
        "dxf_filename": dxf_path.name,
        "png_path": str(png_path) if png_path.exists() else "",
        "png_filename": png_path.name if png_path.exists() else "",
        "pdf_path": str(pdf_path) if pdf_path.exists() else "",
        "pdf_filename": pdf_path.name if pdf_path.exists() else "",
        "bridge": {
            "bridge_type": scene.get("bridge_type"),
            "family": scene.get("family"),
            "n_spans": n_sp,
            "total_len_m": tot_l,
            "deck_w_m": dk_w,
        },
        "component_groups_included": scene.get("component_groups_included") or [],
        "placed_views": placed,
        "audit": stats,
        "render": render_info,
    }
