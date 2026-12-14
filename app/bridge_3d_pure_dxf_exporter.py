"""Pure 3D Bridge AutoCAD R2018 `.dxf` Exporter (Hybrid AutoCAD Workflow — K-68 / v6.2).

Generates a lightweight, zero-error, 1:1 millimeter (`$INSUNITS = 4`) AutoCAD R2018 `.dxf`
containing the complete 3D Bridge Concrete (`MESH` prisms/cylinders — convertible to 3DSOLID
and ready for `3DORBIT`, `SECTIONPLANE`, `FLATSHOT`, and `VIEWBASE` in AutoCAD) PLUS exact
layered 3D wireframe rebar (`POLYLINE3D`) sourced directly from `rebar_spray_engine` (using
active/default/applied templates with IRC:112 multi-row stacking and 0 cover defects).

Layer Organization (Cleanly toggleable in AutoCAD Layer Properties Manager):
  - Concrete 3D Meshes: CONC_DECK, CONC_GIRDER, CONC_BARRIER, CONC_DIAPHRAGM,
    CONC_PIER_CAP, CONC_PIER, CONC_ABUTMENT, CONC_FOUNDATION, CONC_PILES, CONC_PCC, BEARINGS
  - 3D Rebar Wireframes: REBAR_GIRDER_MAIN, REBAR_GIRDER_CURT, REBAR_GIRDER_STIRRUP,
    REBAR_DECK_SLAB, REBAR_PIER_CAP, REBAR_PIER_SHAFT, REBAR_FOUNDATION, REBAR_PILES,
    REBAR_ABUTMENT
  - Reference Aids: CENTERLINES, TEXT_3D_LABELS
"""
from __future__ import annotations

import math
import re
import time
import uuid
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

import ezdxf

from app.parametric_gfc_context import UnifiedBridgeGFCContext, extract_unified_gfc_context
from app.rebar_spray_engine import evaluate_spray_groups_3d
from app.segment_ast_checker import _resolve_active_spray_groups_for_component

PI = math.pi


# =============================================================================
# 1. AUTOCAD R2018 LAYER TABLE (ISO Lineweights, ACI Colors, $LWDISPLAY = 0)
# =============================================================================
LAYER_SPECS: list[tuple[str, int, int, str]] = [
    # (layer_name, aci_color, lineweight_hundredths_mm, linetype)
    ("CONC_DECK", 8, 15, "Continuous"),
    ("CONC_GIRDER", 9, 15, "Continuous"),
    ("CONC_BARRIER", 252, 13, "Continuous"),
    ("CONC_DIAPHRAGM", 9, 13, "Continuous"),
    ("CONC_PIER_CAP", 8, 15, "Continuous"),
    ("CONC_PIER", 9, 15, "Continuous"),
    ("CONC_ABUTMENT", 8, 15, "Continuous"),
    ("CONC_FOUNDATION", 251, 15, "Continuous"),
    ("CONC_PILES", 253, 13, "Continuous"),
    ("CONC_PCC", 254, 9, "Continuous"),
    ("CONC_TOE_WALL", 8, 13, "Continuous"),
    ("EARTH_PITCHING", 32, 9, "Continuous"),
    ("BEARINGS", 30, 15, "Continuous"),
    ("PT_CABLES", 40, 20, "Continuous"),
    ("REBAR_GIRDER_MAIN", 1, 18, "Continuous"),
    ("REBAR_GIRDER_CURT", 6, 15, "Continuous"),
    ("REBAR_GIRDER_STIRRUP", 3, 13, "Continuous"),
    ("REBAR_CROSS_GIRDER", 210, 13, "Continuous"),
    ("REBAR_DECK_SLAB", 4, 13, "Continuous"),
    ("REBAR_CRASH_BARRIER", 160, 13, "Continuous"),
    ("REBAR_PIER_CAP", 1, 15, "Continuous"),
    ("REBAR_PIER_SHAFT", 5, 15, "Continuous"),
    ("REBAR_FOUNDATION", 2, 15, "Continuous"),
    ("REBAR_PILES", 30, 13, "Continuous"),
    ("REBAR_ABUTMENT", 140, 15, "Continuous"),
    ("CENTERLINES", 1, 9, "CENTER2"),
    ("TEXT_3D_LABELS", 7, 13, "Continuous"),
]

# Preview colors matching AutoCAD layer meanings on crisp white background
PREVIEW_LAYER_COLORS: dict[str, str] = {
    "PT_CABLES": "#a21caf",
    "REBAR_GIRDER_MAIN": "#dc2626",
    "REBAR_GIRDER_CURT": "#9333ea",
    "REBAR_GIRDER_STIRRUP": "#16a34a",
    "REBAR_CROSS_GIRDER": "#be185d",
    "REBAR_DECK_SLAB": "#0284c7",
    "REBAR_CRASH_BARRIER": "#059669",
    "REBAR_PIER_CAP": "#ea580c",
    "REBAR_PIER_SHAFT": "#2563eb",
    "REBAR_FOUNDATION": "#ca8a04",
    "REBAR_PILES": "#d97706",
    "REBAR_ABUTMENT": "#0f766e",
}


def _safe_filename(name: str) -> str:
    cleaned = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in str(name or "Bridge"))
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_")[:48] or "Bridge"


# =============================================================================
# 2. WATERTIGHT 3D AUTOCAD MESH PRIMITIVES (0 Audit Errors, CONVTOSOLID-Ready)
# =============================================================================
class _SceneCollector:
    """Collects DXF entities plus lightweight preview geometry in parallel."""

    def __init__(self, doc: ezdxf.document.Drawing, msp) -> None:
        self.doc = doc
        self.msp = msp
        self.concrete_meshes = 0
        self.rebar_polylines = 0
        self.rebar_vertices = 0
        self.layer_counts: dict[str, int] = {}
        self.preview_quads: list[tuple[str, list[tuple[float, float, float]]]] = []
        self.preview_rebar: list[tuple[str, list[tuple[float, float, float]]]] = []
        self.total_rebar_kg = 0.0
        self.total_hysd_kg = 0.0
        self.total_pt_kg = 0.0
        self.bbs_by_component: dict[str, list[dict[str, Any]]] = {}

    def _bump(self, layer: str) -> None:
        self.layer_counts[layer] = self.layer_counts.get(layer, 0) + 1

    def add_box(
        self,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        z0: float,
        z1: float,
        layer: str,
        skew_tan: float = 0.0,
        record_preview: bool = True,
    ) -> None:
        if x1 <= x0 + 1e-3 or y1 <= y0 + 1e-3 or z1 <= z0 + 1e-3:
            return
        # Apply skew: x_skew(x, y) = x + y * skew_tan
        verts = [
            (x0 + y0 * skew_tan, y0, z0),  # 0
            (x1 + y0 * skew_tan, y0, z0),  # 1
            (x1 + y1 * skew_tan, y1, z0),  # 2
            (x0 + y1 * skew_tan, y1, z0),  # 3
            (x0 + y0 * skew_tan, y0, z1),  # 4
            (x1 + y0 * skew_tan, y0, z1),  # 5
            (x1 + y1 * skew_tan, y1, z1),  # 6
            (x0 + y1 * skew_tan, y1, z1),  # 7
        ]
        faces = [
            (0, 3, 2, 1),  # bottom
            (4, 5, 6, 7),  # top
            (0, 1, 5, 4),  # front (y0)
            (2, 3, 7, 6),  # back  (y1)
            (0, 4, 7, 3),  # left  (x0)
            (1, 2, 6, 5),  # right (x1)
        ]
        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            for f in faces:
                self.preview_quads.append((layer, [verts[i] for i in f]))

    def add_extruded_yz_along_x(
        self,
        x0: float,
        x1: float,
        yz_profile: list[tuple[float, float]],
        layer: str,
        skew_tan: float = 0.0,
        record_preview: bool = True,
    ) -> None:
        """Extrude a closed 2D `(y, z)` polygon from `x0` to `x1` as a watertight 3D MESH."""
        n = len(yz_profile)
        if n < 3 or x1 <= x0 + 1e-3:
            return
        verts: list[tuple[float, float, float]] = []
        for y, z in yz_profile:
            verts.append((x0 + y * skew_tan, y, z))
        for y, z in yz_profile:
            verts.append((x1 + y * skew_tan, y, z))

        faces: list[tuple[int, ...]] = []
        # Side quads
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, n + i, n + j, j))
        # End caps (n-gon faces are legal in AutoCAD MESH; keep CCW/CW consistent)
        faces.append(tuple(range(n - 1, -1, -1)))
        faces.append(tuple(range(n, 2 * n)))

        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            for i in range(n):
                j = (i + 1) % n
                self.preview_quads.append((layer, [verts[i], verts[n + i], verts[n + j], verts[j]]))

    def add_cylinder_z(
        self,
        cx: float,
        cy: float,
        z0: float,
        z1: float,
        radius: float,
        layer: str,
        segs: int = 16,
        record_preview: bool = True,
    ) -> None:
        if radius <= 1.0 or z1 <= z0 + 1e-3:
            return
        segs = max(8, int(segs))
        verts: list[tuple[float, float, float]] = []
        for k in range(segs):
            ang = 2.0 * PI * k / segs
            verts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang), z0))
        for k in range(segs):
            ang = 2.0 * PI * k / segs
            verts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang), z1))
        faces: list[tuple[int, ...]] = []
        for k in range(segs):
            kn = (k + 1) % segs
            faces.append((k, kn, segs + kn, segs + k))
        faces.append(tuple(range(segs - 1, -1, -1)))
        faces.append(tuple(range(segs, 2 * segs)))

        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            step = max(1, segs // 8)
            for k in range(0, segs, step):
                kn = (k + step) % segs
                self.preview_quads.append((layer, [verts[k], verts[kn], verts[segs + kn], verts[segs + k]]))

    def add_hollow_well_z(
        self,
        cx: float,
        cy: float,
        z_toe: float,
        z_top: float,
        r_outer: float,
        r_inner: float,
        curb_h: float,
        layer: str,
        segs: int = 18,
        record_preview: bool = True,
    ) -> None:
        """Watertight SINGLE-MESH hollow well caisson with vertical outer wall, hollow dredge bore & 37-deg inner beveled curb (F-23)."""
        if r_outer <= 10.0 or z_top <= z_toe + 10.0:
            return
        segs = max(12, int(segs))
        r_in = max(250.0, min(r_outer - 250.0, float(r_inner)))
        c_h = min(max(400.0, float(curb_h)), max(400.0, (z_top - z_toe) * 0.40))
        z_curb = z_toe + c_h
        r_shoe_in = max(r_in + 80.0, r_outer - 140.0)

        # 6 circular rings: outer toe -> outer curb -> outer top -> inner top -> inner curb -> inner cutting-edge toe
        ring_specs = [
            (r_outer, z_toe),    # 0
            (r_outer, z_curb),   # 1
            (r_outer, z_top),    # 2
            (r_in, z_top),       # 3
            (r_in, z_curb),      # 4
            (r_shoe_in, z_toe),  # 5
        ]
        verts: list[tuple[float, float, float]] = []
        for rad, zv in ring_specs:
            for k in range(segs):
                ang = 2.0 * PI * k / segs
                verts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang), zv))

        faces: list[tuple[int, ...]] = []
        n_rings = len(ring_specs)
        for ri in range(n_rings):
            a0 = ri * segs
            b0 = ((ri + 1) % n_rings) * segs
            for k in range(segs):
                kn = (k + 1) % segs
                faces.append((a0 + k, a0 + kn, b0 + kn, b0 + k))

        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            step = max(1, segs // 8)
            for k in range(0, segs, step):
                kn = (k + step) % segs
                self.preview_quads.append((layer, [verts[k], verts[kn], verts[2 * segs + kn], verts[2 * segs + k]]))

    def add_frustum_z(
        self,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        tx0: float,
        tx1: float,
        ty0: float,
        ty1: float,
        z0: float,
        z_sh: float,
        z1: float,
        layer: str,
        skew_tan: float = 0.0,
        record_preview: bool = True,
    ) -> None:
        """Watertight 3D sloped-top frustum MESH (skirt [z0..z_sh] + sloped upper frustum [z_sh..z1])."""
        if x1 <= x0 + 1e-3 or y1 <= y0 + 1e-3 or z1 <= z0 + 1e-3:
            return

        def _ring(ax0: float, ax1: float, ay0: float, ay1: float, zv: float) -> list[tuple[float, float, float]]:
            return [
                (ax0 + ay0 * skew_tan, ay0, zv),
                (ax1 + ay0 * skew_tan, ay0, zv),
                (ax1 + ay1 * skew_tan, ay1, zv),
                (ax0 + ay1 * skew_tan, ay1, zv),
            ]

        rings: list[list[tuple[float, float, float]]] = [_ring(x0, x1, y0, y1, z0)]
        if z_sh > z0 + 1.0:
            rings.append(_ring(x0, x1, y0, y1, z_sh))
        if z1 > z_sh + 1.0:
            rings.append(_ring(tx0, tx1, ty0, ty1, z1))
        elif len(rings) == 1:
            rings.append(_ring(x0, x1, y0, y1, z1))

        verts = [p for r in rings for p in r]
        faces: list[tuple[int, ...]] = [(0, 3, 2, 1)]
        for ri in range(len(rings) - 1):
            a0, b0 = ri * 4, (ri + 1) * 4
            for k in range(4):
                kn = (k + 1) % 4
                faces.append((a0 + k, a0 + kn, b0 + kn, b0 + k))
        t0 = (len(rings) - 1) * 4
        faces.append((t0, t0 + 1, t0 + 2, t0 + 3))

        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            for f in faces:
                self.preview_quads.append((layer, [verts[idx] for idx in f]))

    def add_extruded_xz_along_y(
        self,
        y0: float,
        y1: float,
        xz_profile: list[tuple[float, float]],
        layer: str,
        skew_tan: float = 0.0,
        record_preview: bool = True,
    ) -> None:
        """Extrude a closed 2D `(x, z)` longitudinal polygon across transverse `[y0..y1]` as a watertight 3D MESH."""
        n = len(xz_profile)
        if n < 3 or y1 <= y0 + 1e-3:
            return
        # Ensure consistent CCW orientation in (x, z)
        area2 = sum(
            xz_profile[i][0] * xz_profile[(i + 1) % n][1] - xz_profile[(i + 1) % n][0] * xz_profile[i][1]
            for i in range(n)
        )
        prof = list(xz_profile) if area2 >= 0 else list(reversed(xz_profile))
        verts: list[tuple[float, float, float]] = []
        for x, z in prof:
            verts.append((x + y0 * skew_tan, y0, z))
        for x, z in prof:
            verts.append((x + y1 * skew_tan, y1, z))

        faces: list[tuple[int, ...]] = []
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, n + j, n + i))
        faces.append(tuple(range(n - 1, -1, -1)))
        faces.append(tuple(range(n, 2 * n)))

        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            for i in range(n):
                j = (i + 1) % n
                self.preview_quads.append((layer, [verts[i], verts[j], verts[n + j], verts[n + i]]))

    def add_lofted_yz_along_x(
        self,
        x_stations: list[float],
        rings_yz: list[list[tuple[float, float]]],
        layer: str,
        skew_tan: float = 0.0,
        record_preview: bool = True,
    ) -> None:
        """Loft multiple equal-length `(y, z)` profiles along X stations (used for 3-zone PSC I-Girders)."""
        ns = len(x_stations)
        if ns < 2 or len(rings_yz) != ns:
            return
        n = len(rings_yz[0])
        if n < 3:
            return
        verts: list[tuple[float, float, float]] = []
        for xs, ring in zip(x_stations, rings_yz):
            for y, z in ring:
                verts.append((xs + y * skew_tan, y, z))
        faces: list[tuple[int, ...]] = []
        for si in range(ns - 1):
            a0, b0 = si * n, (si + 1) * n
            for i in range(n):
                j = (i + 1) % n
                faces.append((a0 + i, b0 + i, b0 + j, a0 + j))
        faces.append(tuple(range(n - 1, -1, -1)))
        last0 = (ns - 1) * n
        faces.append(tuple(range(last0, last0 + n)))

        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            for si in range(ns - 1):
                a0, b0 = si * n, (si + 1) * n
                for i in range(n):
                    j = (i + 1) % n
                    self.preview_quads.append((layer, [verts[a0 + i], verts[b0 + i], verts[b0 + j], verts[a0 + j]]))

    def add_plan_prism_z(
        self,
        xy_profile: list[tuple[float, float]],
        z0: float,
        z1: float,
        layer: str,
        record_preview: bool = True,
    ) -> None:
        """Extrude a closed 2D `(x, y)` horizontal polygon vertically from `z0` to `z1` (pointed cutwaters)."""
        n = len(xy_profile)
        if n < 3 or z1 <= z0 + 1e-3:
            return
        verts = [(x, y, z0) for x, y in xy_profile] + [(x, y, z1) for x, y in xy_profile]
        faces: list[tuple[int, ...]] = []
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, n + j, n + i))
        faces.append(tuple(range(n - 1, -1, -1)))
        faces.append(tuple(range(n, 2 * n)))
        mesh = self.msp.add_mesh(dxfattribs={"layer": layer})
        with mesh.edit_data() as md:
            md.vertices = verts
            md.faces = faces
        self.concrete_meshes += 1
        self._bump(layer)
        if record_preview:
            for i in range(n):
                j = (i + 1) % n
                self.preview_quads.append((layer, [verts[i], verts[j], verts[n + j], verts[n + i]]))

    def add_member_prism_xz(
        self,
        x0: float,
        z0: float,
        x1: float,
        z1: float,
        y_center: float,
        width_y: float,
        depth_xz: float,
        layer: str,
        skew_tan: float = 0.0,
        record_preview: bool = True,
    ) -> None:
        """Watertight 3D inclined structural member prism connecting `(x0, z0)` to `(x1, z1)` across `width_y`."""
        dx = float(x1) - float(x0)
        dz = float(z1) - float(z0)
        seg_l = math.hypot(dx, dz)
        if seg_l < 20.0 or width_y < 10.0 or depth_xz < 10.0:
            return
        nx = -dz / seg_l
        nz = dx / seg_l
        hd = 0.5 * float(depth_xz)
        xz_prof = [
            (x0 - nx * hd, z0 - nz * hd),
            (x1 - nx * hd, z1 - nz * hd),
            (x1 + nx * hd, z1 + nz * hd),
            (x0 + nx * hd, z0 + nz * hd),
        ]
        self.add_extruded_xz_along_y(
            y_center - 0.5 * float(width_y),
            y_center + 0.5 * float(width_y),
            xz_prof,
            layer,
            skew_tan=skew_tan,
            record_preview=record_preview,
        )

    def add_rebar_polyline3d(
        self,
        pts_xyz: list[tuple[float, float, float]],
        layer: str,
        record_preview: bool = True,
    ) -> None:
        if not pts_xyz or len(pts_xyz) < 2:
            return
        clean_pts = [(round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2)) for p in pts_xyz]
        self.msp.add_polyline3d(clean_pts, dxfattribs={"layer": layer})
        self.rebar_polylines += 1
        self.rebar_vertices += len(clean_pts)
        self._bump(layer)
        if record_preview:
            self.preview_rebar.append((layer, clean_pts))


# =============================================================================
# 3. 3D CONCRETE BRIDGE BUILDER (ALL 12 BRIDGE TYPES — 1:1 MM)
# =============================================================================
def _enrich_ctx_span_specs(ctx: UnifiedBridgeGFCContext, norm_payload: dict[str, Any] | None) -> None:
    """Sync per-span `span_specs_meta` (and mixed span lengths/supports) from canonical manifest resolver."""
    if not isinstance(norm_payload, dict):
        return
    try:
        from app.bridge_drawing_manifest import resolve_bridge_span_specs
    except Exception:
        return
    p_in = norm_payload.get("P") if isinstance(norm_payload.get("P"), dict) else {}
    r_in = norm_payload.get("res") if isinstance(norm_payload.get("res"), dict) else {}
    g3_in = norm_payload.get("geometry_3d") if isinstance(norm_payload.get("geometry_3d"), dict) else None
    ms_list = resolve_bridge_span_specs(app_P=p_in, app_res=r_in, geometry_3d=g3_in)
    if not ms_list:
        return

    existing_meta = list(getattr(ctx, "span_specs_meta", None) or [])
    g3_spans = g3_in.get("spans") if (isinstance(g3_in, dict) and isinstance(g3_in.get("spans"), list)) else []
    has_explicit_vary = (
        str(p_in.get("typeMode") or "").strip().lower() == "vary"
        or any(p_in.get(f"spanType{i}") or p_in.get(f"spanLen{i}") for i in range(len(ms_list)))
        or bool(r_in.get("spanDetails"))
        or bool(g3_spans)
        or len({m["type"] for m in ms_list}) > 1
        or len({round(float(m["span_m"]), 2) for m in ms_list}) > 1
    )

    if has_explicit_vary and len(ms_list) >= 1:
        new_spans_mm = [round(max(2000.0, float(m["span_m"]) * 1000.0), 1) for m in ms_list]
        cur_spans_mm = [float(s) for s in (getattr(ctx, "spans_mm", None) or [])]
        if len(new_spans_mm) != len(cur_spans_mm) or any(
            abs(a - b) > 50.0 for a, b in zip(new_spans_mm, cur_spans_mm)
        ):
            ctx.spans_mm = new_spans_mm
            ctx.n_spans = len(new_spans_mm)
            ctx.total_len_mm = round(sum(new_spans_mm), 1)
            acc = 0.0
            sup_xs = [0.0]
            for sm in new_spans_mm:
                acc += sm
                sup_xs.append(round(acc, 1))
            ctx.support_x_mm = sup_xs
            ctx.support_names = ["A1"] + [f"P{k}" for k in range(1, ctx.n_spans)] + ["A2"]

    frl_m = float(getattr(ctx, "frl_m", 0.0) or 0.0)
    wc_m = float(getattr(ctx, "wc_thk_mm", 65.0) or 65.0) / 1000.0
    enriched: list[dict[str, Any]] = []
    for si, ms in enumerate(ms_list):
        prev = existing_meta[si] if (si < len(existing_meta) and isinstance(existing_meta[si], dict)) else {}
        g_sp = g3_spans[si] if (si < len(g3_spans) and isinstance(g3_spans[si], dict)) else {}
        bt_i = str(ms["type"])
        d_tot_mm = float(ms["D_tot_mm"])
        ds_mm = float(ms["ds_mm"])
        # Preserve exact existing ctx depth on uniform single-type spans unless manifest explicitly varied
        if not has_explicit_vary and bt_i == str(ctx.bridge_type or "").lower() and prev.get("D_tot_mm"):
            d_tot_mm = float(prev["D_tot_mm"])
            ds_mm = float(prev.get("ds_mm") or ds_mm)
        raw_g_sof = g_sp.get("z_soffit_m")
        if raw_g_sof is not None and (frl_m - 15.0) <= float(raw_g_sof) <= (frl_m - 0.25):
            z_sof_m = round(float(raw_g_sof), 3)
        elif not has_explicit_vary and prev.get("z_soffit_m") is not None and (frl_m - 15.0) <= float(prev["z_soffit_m"]) <= (frl_m - 0.25):
            z_sof_m = round(float(prev["z_soffit_m"]), 3)
        else:
            z_sof_m = round(frl_m - (d_tot_mm / 1000.0) - (0.0 if bt_i == "boxb" else wc_m), 3)
        enriched.append({
            **prev,
            "index": si,
            "span_idx": si,
            "type": bt_i,
            "L_m": float(ms["span_m"]),
            "L_mm": round(float(ms["span_m"]) * 1000.0, 1),
            "D_total_m": round(d_tot_mm / 1000.0, 3),
            "D_tot_mm": d_tot_mm,
            "ds_mm": ds_mm,
            "D_girder_mm": float(ms["D_girder_mm"]),
            "n_girders": int(ms["n_girders"]),
            "g_sp_mm": float(ms["g_sp_mm"]),
            "girder_y_mm": list(ms["girder_y_mm"]),
            "bw_mm": float(ms["bw_mm"]),
            "z_soffit_m": z_sof_m,
        })
    ctx.span_specs_meta = enriched

    # Sync stepped pier seat soffits (and sanitize any out-of-datum pier soffit RLs relative to ctx.frl_m!)
    if len(enriched) >= 2 and isinstance(getattr(ctx, "pier_site_meta", None), dict):
        brg_m = float(getattr(ctx, "brg_thk_mm", 150.0) or 150.0) / 1000.0
        ped_m = float(getattr(ctx, "ped_thk_mm", 350.0) or 350.0) / 1000.0
        for pi in range(1, len(enriched)):
            pnm = f"P{pi}"
            rec = ctx.pier_site_meta.setdefault(pnm, {})
            z_sl = float(enriched[pi - 1]["z_soffit_m"])
            z_sr = float(enriched[pi]["z_soffit_m"])
            old_sl = rec.get("z_soffit_left_m")
            old_sr = rec.get("z_soffit_right_m")
            bad_datum = (
                (old_sl is not None and not ((frl_m - 15.0) <= float(old_sl) <= (frl_m - 0.25)))
                or (old_sr is not None and not ((frl_m - 15.0) <= float(old_sr) <= (frl_m - 0.25)))
            )
            if bad_datum or abs(z_sl - z_sr) > 0.05:
                rec["z_soffit_left_m"] = z_sl
                rec["z_soffit_right_m"] = z_sr
                diff_mm = abs(z_sl - z_sr) * 1000.0
                if diff_mm > 250.0:
                    step_mm = round(diff_mm / 50.0) * 50.0
                    z_cap_lo = round(min(z_sl, z_sr) - brg_m - ped_m, 3)
                    z_cap_hi = round(z_cap_lo + step_mm / 1000.0, 3)
                    s_side = "left" if z_sl >= z_sr else "right"
                    rec["z_cap_top_left_m"] = z_cap_hi if s_side == "left" else z_cap_lo
                    rec["z_cap_top_right_m"] = z_cap_hi if s_side == "right" else z_cap_lo
                    rec["cap_step_mm"] = float(step_mm)
                    rec["is_stepped_cap"] = True
                    rec["step_side"] = s_side
                    ctx.has_stepped_pier_cap = True
                elif bad_datum:
                    z_cap_eq = round(min(z_sl, z_sr) - brg_m - ped_m, 3)
                    rec["z_cap_top_left_m"] = z_cap_eq
                    rec["z_cap_top_right_m"] = z_cap_eq
                    rec["cap_step_mm"] = 0.0
                    rec["is_stepped_cap"] = False


def _build_3d_concrete_bridge(
    sc: _SceneCollector,
    ctx: UnifiedBridgeGFCContext,
    z_ref_m: float,
    component_shapes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build watertight 3D concrete prisms/meshes in 1:1 mm for the complete bridge."""
    from app.component_shape_settings import normalize_component_shape_settings

    shp = normalize_component_shape_settings(component_shapes)
    max_span_m = max([s / 1000.0 for s in (ctx.spans_mm or [15000.0])])

    def z_mm(rl_m: float) -> float:
        return round((float(rl_m) - float(z_ref_m)) * 1000.0, 2)

    W = float(ctx.deck_w_mm)
    hW = 0.5 * W
    ds = float(ctx.slab_thk_mm)
    wc = float(ctx.wc_thk_mm)
    # `super_depth_mm` is the designed concrete depth D; the soffit lies D below the deck top, i.e. FRL - wc - D.
    D_sup = float(ctx.super_depth_mm) + (0.0 if str(ctx.bridge_type or "").lower() in ("boxb", "truss", "arch", "cs", "extra", "susp") else wc)
    skew_tan = float(ctx.tan_skew)
    btype = str(ctx.bridge_type or "tbeam").lower()

    z_frl = z_mm(ctx.frl_m)
    z_deck_top = z_frl - wc
    z_soffit = z_frl - D_sup
    brg_h = float(ctx.brg_thk_mm or 150.0)
    ped_h = float(ctx.ped_thk_mm or 350.0)
    z_cap_top = z_soffit - brg_h - ped_h

    # Crash barrier YZ cross-section (New Jersey / IRC:5 profile, 450mm base x 900mm height)
    bw_cb = max(350.0, float(ctx.barrier_w_mm or 450.0))
    bh_cb = max(750.0, float(ctx.barrier_h_mm or 900.0))
    fp_cnt = max(0, min(2, int(getattr(ctx, "foot_count", 0) or 0)))
    fp_w = max(900.0, float(getattr(ctx, "foot_w_mm", 1500.0) or 1500.0)) if fp_cnt > 0 else 0.0
    camber_type = str(getattr(ctx, "deck_camber_type", "") or shp.get("deck_camber_type") or "two_way").lower()
    camber_pct = max(0.0, min(6.0, float(getattr(ctx, "deck_camber_pct", 0.0) or shp.get("deck_camber_pct") or 2.5)))
    cam_slope = camber_pct / 100.0
    use_camber_dk = shp["deck_overhang_profile"] != "flat_uniform"

    def _deck_top_z(y_mm: float) -> float:
        if not use_camber_dk:
            return z_deck_top
        if camber_type == "one_way_left":
            # HIGH on Right (+hW), slopes continuously DOWN toward Left (-hW)
            return z_deck_top - cam_slope * max(0.0, hW - float(y_mm))
        if camber_type == "one_way_right":
            # HIGH on Left (-hW), slopes continuously DOWN toward Right (+hW)
            return z_deck_top - cam_slope * max(0.0, float(y_mm) + hW)
        return z_deck_top - cam_slope * abs(float(y_mm))

    def _barrier_profile(side_sgn: float, y_outer_edge: float | None = None) -> list[tuple[float, float]]:
        y_out = (side_sgn * hW) if y_outer_edge is None else float(y_outer_edge)
        y_in = y_out - side_sgn * bw_cb
        y_top_in = y_out - side_sgn * (bw_cb * 0.48)
        y_knee = y_out - side_sgn * (bw_cb * 0.78)
        z_b0 = _deck_top_z(y_out)
        z_b1 = _deck_top_z(y_in)
        z_bm = 0.5 * (z_b0 + z_b1)
        pts = [
            (y_out, z_b0),
            (y_in, z_b1),
            (y_in, z_b1 + 100.0),
            (y_knee, z_bm + 320.0),
            (y_top_in, z_bm + bh_cb),
            (y_out, z_b0 + bh_cb),
        ]
        return pts if side_sgn > 0 else list(reversed(pts))

    def _add_deck_furniture(xa_s: float, xb_s: float) -> None:
        # Canonical 3D side rule: 1 footpath = LEFT (-hW) side ONLY; 2 footpaths = BOTH sides; 0 = NO footpath
        for side_sgn in (-1.0, +1.0):
            has_fp_side = (fp_cnt >= 2) or (fp_cnt == 1 and side_sgn < 0.0)
            if has_fp_side and fp_w > 200.0:
                rail_w = 200.0
                y_out = side_sgn * hW
                y_rail_in = y_out - side_sgn * rail_w
                y_fp_in = y_rail_in - side_sgn * fp_w
                z_out = _deck_top_z(y_out)
                z_fpi = _deck_top_z(y_fp_in)
                # Raised footpath slab (225mm kerb height)
                fp_pts = [
                    (min(y_rail_in, y_fp_in), min(z_out, z_fpi)),
                    (max(y_rail_in, y_fp_in), min(z_out, z_fpi)),
                    (max(y_rail_in, y_fp_in), max(z_out, z_fpi) + 225.0),
                    (min(y_rail_in, y_fp_in), max(z_out, z_fpi) + 225.0),
                ]
                sc.add_extruded_yz_along_x(xa_s, xb_s, fp_pts, "CONC_BARRIER", skew_tan)
                # Outer pedestrian parapet / railing kerb (1100mm tall)
                rl_pts = [
                    (min(y_out, y_rail_in), z_out),
                    (max(y_out, y_rail_in), z_out),
                    (max(y_out, y_rail_in), z_out + 1100.0),
                    (min(y_out, y_rail_in), z_out + 1100.0),
                ]
                sc.add_extruded_yz_along_x(xa_s, xb_s, rl_pts, "CONC_BARRIER", skew_tan)
                # Inner crash barrier separating carriageway & footpath
                sc.add_extruded_yz_along_x(xa_s, xb_s, _barrier_profile(side_sgn, y_outer_edge=y_fp_in), "CONC_BARRIER", skew_tan)
            else:
                sc.add_extruded_yz_along_x(xa_s, xb_s, _barrier_profile(side_sgn), "CONC_BARRIER", skew_tan)

    def _add_cambered_deck_slab(xa_s: float, xb_s: float, outer_gy_v: float, edge_ratio: float = 0.78, ds_override: float | None = None) -> None:
        ds_use = float(ds_override) if (ds_override is not None and float(ds_override) > 50.0) else ds
        if use_camber_dk:
            edge_thk = max(180.0, ds_use * edge_ratio)
            z_tl = _deck_top_z(-hW)
            z_tc = _deck_top_z(0.0)
            z_tr = _deck_top_z(+hW)
            z_bl_e = z_tl - edge_thk
            z_br_e = z_tr - edge_thk
            z_bl_g = _deck_top_z(-outer_gy_v) - ds_use
            z_bc_g = z_tc - ds_use
            z_br_g = _deck_top_z(+outer_gy_v) - ds_use
            if camber_type in ("one_way_left", "one_way_right"):
                dk_prof = [
                    (-hW, z_bl_e), (-outer_gy_v, z_bl_g), (+outer_gy_v, z_br_g),
                    (+hW, z_br_e), (+hW, z_tr), (-hW, z_tl),
                ]
            else:
                dk_prof = [
                    (-hW, z_bl_e), (-outer_gy_v, z_bl_g), (0.0, z_bc_g), (+outer_gy_v, z_br_g),
                    (+hW, z_br_e), (+hW, z_tr), (0.0, z_tc), (-hW, z_tl),
                ]
            sc.add_extruded_yz_along_x(xa_s, xb_s, dk_prof, "CONC_DECK", skew_tan)
        else:
            sc.add_box(xa_s, xb_s, -hW, hW, z_deck_top - ds_use, z_deck_top, "CONC_DECK", skew_tan)

    # Reference centerlines
    sc.msp.add_line(
        (-2500.0, 0.0, z_frl + 1200.0),
        (ctx.total_len_mm + 2500.0, 0.0, z_frl + 1200.0),
        dxfattribs={"layer": "CENTERLINES"},
    )
    sc._bump("CENTERLINES")
    for idx_s, sx in enumerate(ctx.support_x_mm):
        nm = ctx.support_names[idx_s] if idx_s < len(ctx.support_names) else f"S{idx_s}"
        sc.msp.add_line(
            (sx - hW * 1.15 * skew_tan, -hW * 1.15, z_frl + 1200.0),
            (sx + hW * 1.15 * skew_tan, +hW * 1.15, z_frl + 1200.0),
            dxfattribs={"layer": "CENTERLINES"},
        )
        sc._bump("CENTERLINES")
        sc.msp.add_text(
            f"{nm} (X={sx/1000.0:.2f}m)",
            height=350.0,
            dxfattribs={"layer": "TEXT_3D_LABELS", "insert": (sx, hW + 900.0, z_frl + 1200.0)},
        )
        sc._bump("TEXT_3D_LABELS")

    # -------------------------------------------------------------------------
    # A. BOX CULVERT SPECIAL CASE (`boxb`)
    # -------------------------------------------------------------------------
    if btype == "boxb":
        bc = ctx.box_culvert_mm or {}
        n_cells = max(1, int(round(bc.get("n_cells", ctx.n_spans or 2))))
        ts = float(bc.get("ts_mm", 450.0))
        tb = float(bc.get("tb_mm", ts))
        tw = float(bc.get("tw_mm", 400.0))
        Hc = float(bc.get("Hc_mm", 3500.0))
        cov_soil = float(bc.get("cover_mm", 0.0))
        z_top_box = z_frl - cov_soil - (wc if cov_soil < 50.0 else 0.0)
        z_bot_box = z_top_box - ts - Hc - tb
        x0_b, x1_b = 0.0, float(ctx.total_len_mm)
        # Top slab, Bottom raft, and Walls
        sc.add_box(x0_b, x1_b, -hW, hW, z_top_box - ts, z_top_box, "CONC_DECK", skew_tan)
        sc.add_box(x0_b, x1_b, -hW, hW, z_bot_box, z_bot_box + tb, "CONC_FOUNDATION", skew_tan)
        cell_pitch = (ctx.total_len_mm - tw) / float(n_cells)
        for wi in range(n_cells + 1):
            wx0 = wi * cell_pitch
            sc.add_box(wx0, wx0 + tw, -hW, hW, z_bot_box + tb, z_top_box - ts, "CONC_GIRDER", skew_tan)
        # PCC Bed
        sc.add_box(x0_b - 300.0, x1_b + 300.0, -hW - 300.0, hW + 300.0, z_bot_box - 150.0, z_bot_box, "CONC_PCC", skew_tan, record_preview=False)
        # Crash barriers
        sc.add_extruded_yz_along_x(x0_b, x1_b, _barrier_profile(+1.0), "CONC_BARRIER", skew_tan)
        sc.add_extruded_yz_along_x(x0_b, x1_b, _barrier_profile(-1.0), "CONC_BARRIER", skew_tan)
        return {
            "z_ref_m": z_ref_m,
            "z_frl": z_frl,
            "z_soffit": z_bot_box,
            "z_cap_top": z_bot_box,
            "z_box_top": z_top_box,
            "z_box_bot": z_bot_box,
            "spans_geom": [(x0_b, x1_b)],
            "piers_geom": [],
            "abuts_geom": [],
        }

    # -------------------------------------------------------------------------
    # B. SUPERSTRUCTURE SPANS (T-Beam / Slab / PSCI / PSC Box / Steel / Long-Span)
    # -------------------------------------------------------------------------
    ej_gap = 0.0 if ctx.is_continuous else float(ctx.exp_gap_mm or 50.0)
    ovh_abut = 420.0
    spans_geom: list[tuple[float, float]] = []
    span_specs_list = list(getattr(ctx, "span_specs_meta", None) or [])
    span_z_soffits: list[float] = []
    spans_meta_out: list[dict[str, Any]] = []

    for si in range(ctx.n_spans):
        ch1 = ctx.support_x_mm[si]
        ch2 = ctx.support_x_mm[si + 1]
        xs0 = (ch1 - ovh_abut) if si == 0 else (ch1 if ctx.is_continuous else ch1 + 0.5 * ej_gap)
        xs1 = (ch2 + ovh_abut) if si == ctx.n_spans - 1 else (ch2 if ctx.is_continuous else ch2 - 0.5 * ej_gap)
        spans_geom.append((xs0, xs1))

        # K-249 + v6.93.0: Per-span true depth, deck thickness, soffit RL, girder count/y-coords & superstructure type
        sp_spec_i = span_specs_list[si] if (si < len(span_specs_list) and isinstance(span_specs_list[si], dict)) else {}
        btype_s = str(sp_spec_i.get("type") or btype).strip().lower()
        ds_s = float(sp_spec_i.get("ds_mm") or ds)
        d_tot_s_mm = float(
            sp_spec_i.get("D_tot_mm")
            or (float(sp_spec_i["D_total_m"]) * 1000.0 if sp_spec_i.get("D_total_m") else 0.0)
            or 0.0
        )
        if sp_spec_i.get("z_soffit_m") is not None:
            z_soffit_s = z_mm(float(sp_spec_i["z_soffit_m"]))
        elif d_tot_s_mm > 100.0:
            z_soffit_s = z_deck_top - d_tot_s_mm
        else:
            z_soffit_s = z_soffit
        span_z_soffits.append(z_soffit_s)

        # Resolve per-span girder y-coordinates (honor per-span n_girders & girder_y_mm, NOT global ctx!)
        raw_gys_i = sp_spec_i.get("girder_y_mm")
        ng_s = int(sp_spec_i.get("n_girders") or 0)
        if isinstance(raw_gys_i, list) and len(raw_gys_i) >= 2:
            g_ys_s = [float(y) for y in raw_gys_i]
        elif ng_s >= 2 and ng_s != len(ctx.girder_y_mm or []):
            g_sp_i = float(sp_spec_i.get("g_sp_mm") or 0.0)
            if g_sp_i < 800.0:
                cant_i = 1200.0 if (ng_s == 3 and 8000.0 <= W <= 9200.0) else 950.0
                g_sp_i = max(1200.0, (W - 2.0 * cant_i) / float(ng_s - 1))
            g_ys_s = [round(-0.5 * (ng_s - 1) * g_sp_i + k * g_sp_i, 1) for k in range(ng_s)]
        elif isinstance(raw_gys_i, list) and len(raw_gys_i) == 1 and btype_s in ("slab", "box", "boxb", "cs", "extra", "susp"):
            g_ys_s = [float(raw_gys_i[0])]
        else:
            g_ys_s = list(ctx.girder_y_mm or [-2400.0, 0.0, 2400.0])

        bw_s_override = float(sp_spec_i.get("bw_mm") or 0.0)
        L_sp = xs1 - xs0

        # Resolve effective bearing seat y-coordinates for this span (for piers & abutments!)
        if btype_s in ("box", "cs", "extra", "susp"):
            w_bot_brg = max(W * 0.42, float((ctx.psc_box_mm or {}).get("w_bot_box_mm", W - 3800.0)))
            brg_ys_s = [round(-0.42 * w_bot_brg, 1), round(+0.42 * w_bot_brg, 1)]
        elif btype_s in ("truss", "arch"):
            y_out_tr = max(2200.0, hW - 550.0)
            brg_ys_s = [-y_out_tr, +y_out_tr]
        elif len(g_ys_s) >= 2:
            brg_ys_s = list(g_ys_s)
        else:
            brg_ys_s = list(ctx.bearing_y_mm or ctx.girder_y_mm or [-2400.0, 0.0, 2400.0])

        spans_meta_out.append({
            "xs0": xs0,
            "xs1": xs1,
            "btype": btype_s,
            "ds_mm": ds_s,
            "D_sup_mm": max(200.0, z_deck_top - z_soffit_s),
            "z_soffit": z_soffit_s,
            "n_girders": len(g_ys_s),
            "girder_y_mm": g_ys_s,
            "bearing_y_mm": brg_ys_s,
        })

        # Crash barriers & raised footpath(s) synced 1:1 with Stage-1 foot_count (0/1/2) & camber!
        _add_deck_furniture(xs0, xs1)

        if btype_s == "slab":
            # Solid RCC Slab Deck
            sc.add_box(xs0, xs1, -hW, hW, z_soffit_s, z_deck_top, "CONC_DECK", skew_tan)
        elif btype_s == "box":
            # PSC Box Girder (Top cantilever deck + vertical-web hollow box with 45-deg haunches,
            # matching `psc_box_1cell` spray core at ±(0.5*w_bot - 0.5*wt) with 0 cover violations!)
            pb = ctx.psc_box_mm or {}
            top_t = max(240.0, float(pb.get("top_slab_mm", ds_s)))
            bot_t = max(220.0, float(pb.get("bot_slab_mm", 260.0)))
            wt = max(320.0, float(pb.get("web_thk_mm", bw_s_override or 400.0)))
            w_bot = max(W * 0.44, float(pb.get("w_bot_box_mm", W - 3800.0)))
            # Top cantilever deck slab
            sc.add_box(xs0, xs1, -hW, hW, z_deck_top - top_t, z_deck_top, "CONC_DECK", skew_tan)
            # Bottom flange slab
            sc.add_box(xs0, xs1, -0.5 * w_bot, 0.5 * w_bot, z_soffit_s, z_soffit_s + bot_t, "CONC_GIRDER", skew_tan)
            # Left & Right vertical webs with authentic 45-deg interior corner haunches
            hn = 220.0
            for sgn in (-1.0, 1.0):
                y_o = sgn * 0.5 * w_bot
                y_i = sgn * (0.5 * w_bot - wt)
                y_hi = sgn * (0.5 * w_bot - wt - hn)
                prof_w = [
                    (y_o, z_soffit_s + bot_t),
                    (y_o, z_deck_top - top_t),
                    (y_hi, z_deck_top - top_t),
                    (y_i, z_deck_top - top_t - hn),
                    (y_i, z_soffit_s + bot_t + hn),
                    (y_hi, z_soffit_s + bot_t),
                ]
                if sgn < 0:
                    prof_w = list(reversed(prof_w))
                sc.add_extruded_yz_along_x(xs0, xs1, prof_w, "CONC_GIRDER", skew_tan)
        elif btype_s == "psci":
            # Crowned 2-Way OR 1-Way Cambered & Tapered Cantilever Deck Slab (or flat uniform)
            g_ys = g_ys_s if len(g_ys_s) >= 2 else (ctx.girder_y_mm or [-2400.0, 0.0, 2400.0])
            outer_gy = max(abs(float(y)) for y in g_ys) if len(g_ys) > 1 else hW * 0.58
            _add_cambered_deck_slab(xs0, xs1, outer_gy, edge_ratio=0.78, ds_override=ds_s)

            bw = max(240.0, float(bw_s_override if bw_s_override >= 180.0 else (ctx.web_thk_mm or 300.0)))
            bulb_w = max(bw + 240.0, float(ctx.bulb_w_mm or 850.0))
            bulb_h = max(220.0, float(ctx.bulb_h_mm or 250.0))
            splay_h = min(240.0, max(120.0, 0.42 * (bulb_w - bw)))
            top_fw = max(bw + 300.0, min(1100.0, bulb_w + 100.0))
            top_fh = 160.0
            z_gtop = z_deck_top - ds_s
            use_3zone = shp["psc_girder_profile"] != "uniform"
            leb = min(2300.0, max(1200.0, L_sp * 0.055))
            ltap = min(2000.0, max(1000.0, L_sp * 0.048))

            def _psc_ring(yg_v: float, is_eb: bool, z_sf_v: float = z_soffit_s) -> list[tuple[float, float]]:
                tw = bulb_w if is_eb else bw
                bs = 0.0 if is_eb else splay_h
                ts_v = 0.0 if is_eb else min(160.0, 0.28 * (top_fw - bw))
                return [
                    (yg_v - 0.5 * bulb_w, z_sf_v),
                    (yg_v + 0.5 * bulb_w, z_sf_v),
                    (yg_v + 0.5 * bulb_w, z_sf_v + bulb_h),
                    (yg_v + 0.5 * tw, z_sf_v + bulb_h + bs),
                    (yg_v + 0.5 * tw, z_gtop - top_fh - ts_v),
                    (yg_v + 0.5 * top_fw, z_gtop - top_fh),
                    (yg_v + 0.5 * top_fw, z_gtop),
                    (yg_v - 0.5 * top_fw, z_gtop),
                    (yg_v - 0.5 * top_fw, z_gtop - top_fh),
                    (yg_v - 0.5 * tw, z_gtop - top_fh - ts_v),
                    (yg_v - 0.5 * tw, z_sf_v + bulb_h + bs),
                    (yg_v - 0.5 * bulb_w, z_sf_v + bulb_h),
                ]

            for yg in g_ys:
                if use_3zone and L_sp > 2.0 * (leb + ltap) + 1000.0:
                    x_sts = [xs0, xs0 + leb, xs0 + leb + ltap, xs1 - leb - ltap, xs1 - leb, xs1]
                    rings = [
                        _psc_ring(yg, True), _psc_ring(yg, True), _psc_ring(yg, False),
                        _psc_ring(yg, False), _psc_ring(yg, True), _psc_ring(yg, True),
                    ]
                    sc.add_lofted_yz_along_x(x_sts, rings, "CONC_GIRDER", skew_tan)
                else:
                    sc.add_extruded_yz_along_x(xs0, xs1, _psc_ring(yg, False), "CONC_GIRDER", skew_tan)
            # End + Intermediate Cross Diaphragms (+ Integral End Jacking Pedestals)
            if len(g_ys) >= 2:
                y_d0, y_d1 = min(g_ys), max(g_ys)
                n_int = 3 if L_sp >= 24000.0 else (2 if L_sp >= 15000.0 else 1)
                d_xs = [(xs0 + 450.0, True), (xs1 - 450.0, True)] + [
                    (xs0 + L_sp * (k / (n_int + 1)), False) for k in range(1, n_int + 1)
                ]
                for dx, is_end in d_xs:
                    h_half = 175.0 if is_end else 125.0
                    z_db = z_soffit_s + (200.0 if is_end else 320.0)
                    sc.add_box(dx - h_half, dx + h_half, y_d0, y_d1, z_db, z_deck_top - ds_s, "CONC_DIAPHRAGM", skew_tan, record_preview=False)
                    if is_end and shp["end_diaph_jack_pads"]:
                        for gi in range(len(g_ys) - 1):
                            ya, yb = g_ys[gi] + 0.5 * bw, g_ys[gi + 1] - 0.5 * bw
                            if yb - ya > 1100.0:
                                for yj in (ya + 360.0, yb - 360.0):
                                    sc.add_box(dx - h_half, dx + h_half, yj - 200.0, yj + 200.0, z_db - 120.0, z_db, "CONC_DIAPHRAGM", skew_tan, record_preview=False)
        elif btype_s == "splate":
            # Composite Steel Plate Girder (authentic I-section steel plate girders + haunch + cross frames!)
            g_ys = g_ys_s if len(g_ys_s) >= 2 else (ctx.girder_y_mm or [-2500.0, 0.0, 2500.0])
            outer_gy = max(abs(float(y)) for y in g_ys) if len(g_ys) > 1 else hW * 0.58
            _add_cambered_deck_slab(xs0, xs1, outer_gy, edge_ratio=0.80, ds_override=ds_s)
            st = getattr(ctx, "steel_spec_mm", None) or {}
            bft = max(300.0, float(st.get("bft_mm", 550.0)))
            bfb = max(350.0, float(st.get("bfb_mm", 650.0)))
            tft = max(20.0, float(st.get("tft_mm", 32.0)))
            tfb = max(25.0, float(st.get("tfb_mm", 40.0)))
            tw_s = max(14.0, float(bw_s_override if (8.0 <= bw_s_override <= 80.0) else st.get("tw_mm", 18.0)))
            haunch_h = max(40.0, float(st.get("haunch_mm", 75.0)))
            z_st_top = z_deck_top - ds_s - haunch_h
            for yg in g_ys:
                # Concrete haunch between deck slab soffit and top steel flange
                sc.add_box(xs0, xs1, yg - 0.5 * bft - 50.0, yg + 0.5 * bft + 50.0, z_st_top, z_deck_top - ds_s, "CONC_DECK", skew_tan, record_preview=False)
                # True I-section steel plate girder (Top flange + Steel web + Bottom flange)
                sc.add_box(xs0, xs1, yg - 0.5 * bft, yg + 0.5 * bft, z_st_top - tft, z_st_top, "CONC_GIRDER", skew_tan)
                sc.add_box(xs0, xs1, yg - 0.5 * tw_s, yg + 0.5 * tw_s, z_soffit_s + tfb, z_st_top - tft, "CONC_GIRDER", skew_tan)
                sc.add_box(xs0, xs1, yg - 0.5 * bfb, yg + 0.5 * bfb, z_soffit_s, z_soffit_s + tfb, "CONC_GIRDER", skew_tan)
            if len(g_ys) >= 2:
                y_d0, y_d1 = min(g_ys), max(g_ys)
                n_cf = max(2, int(round(L_sp / 6000.0)) - 1)
                cf_xs = [xs0 + 400.0, xs1 - 400.0] + [xs0 + L_sp * (k / (n_cf + 1)) for k in range(1, n_cf + 1)]
                for dx in cf_xs:
                    sc.add_box(dx - 80.0, dx + 80.0, y_d0, y_d1, z_soffit_s + tfb + 120.0, z_st_top - tft - 80.0, "CONC_DIAPHRAGM", skew_tan, record_preview=False)
        elif btype_s == "sbox":
            # Composite Steel Trapezoidal Box Tub Girder(s): twin sloped steel webs + bottom plate + top flanges + concrete haunches + internal cross-frames!
            g_ys = g_ys_s if len(g_ys_s) >= 1 else ([-0.26 * W, +0.26 * W] if W <= 13500.0 else [-0.32 * W, 0.0, +0.32 * W])
            outer_gy = max(abs(float(y)) for y in g_ys) if len(g_ys) > 1 else hW * 0.58
            _add_cambered_deck_slab(xs0, xs1, outer_gy, edge_ratio=0.80, ds_override=ds_s)
            st = getattr(ctx, "steel_spec_mm", None) or {}
            tft = max(24.0, float(st.get("tft_mm", 32.0)))
            tfb = max(26.0, float(st.get("tfb_mm", 36.0)))
            tw_s = max(18.0, float(bw_s_override if (10.0 <= bw_s_override <= 80.0) else st.get("tw_mm", 20.0)))
            haunch_h = max(50.0, float(st.get("haunch_mm", 75.0)))
            z_st_top = z_deck_top - ds_s - haunch_h
            pitch_tub = (abs(g_ys[1] - g_ys[0]) if len(g_ys) >= 2 else W * 0.70)
            w_top_tub = min(2800.0, max(1500.0, 0.52 * pitch_tub))
            w_bot_tub = round(0.72 * w_top_tub, 1)
            fl_w = min(520.0, max(340.0, 0.22 * w_top_tub))
            for yg in g_ys:
                # Bottom soffit steel plate
                sc.add_box(xs0, xs1, yg - 0.5 * w_bot_tub, yg + 0.5 * w_bot_tub, z_soffit_s, z_soffit_s + tfb, "CONC_GIRDER", skew_tan)
                # Left & Right sloped steel webs + top flanges + concrete deck haunches
                for sgn in (-1.0, +1.0):
                    y_bot_w = yg + sgn * (0.5 * w_bot_tub - 0.5 * tw_s)
                    y_top_w = yg + sgn * (0.5 * w_top_tub - 0.5 * tw_s)
                    web_prof = [
                        (y_bot_w - 0.5 * tw_s, z_soffit_s + tfb),
                        (y_bot_w + 0.5 * tw_s, z_soffit_s + tfb),
                        (y_top_w + 0.5 * tw_s, z_st_top - tft),
                        (y_top_w - 0.5 * tw_s, z_st_top - tft),
                    ]
                    sc.add_extruded_yz_along_x(xs0, xs1, web_prof, "CONC_GIRDER", skew_tan)
                    # Top flange plate
                    sc.add_box(xs0, xs1, y_top_w - 0.5 * fl_w, y_top_w + 0.5 * fl_w, z_st_top - tft, z_st_top, "CONC_GIRDER", skew_tan)
                    # Concrete haunch over top flange
                    sc.add_box(xs0, xs1, y_top_w - 0.5 * fl_w - 40.0, y_top_w + 0.5 * fl_w + 40.0, z_st_top, z_deck_top - ds_s, "CONC_DECK", skew_tan, record_preview=False)
                # Internal & end cross-frame diaphragms inside the trapezoidal tub
                n_cf = max(2, int(round(L_sp / 6500.0)) - 1)
                cf_xs = [xs0 + 420.0, xs1 - 420.0] + [xs0 + L_sp * (k / (n_cf + 1)) for k in range(1, n_cf + 1)]
                for dx in cf_xs:
                    sc.add_box(
                        dx - 75.0, dx + 75.0,
                        yg - 0.48 * w_bot_tub, yg + 0.48 * w_bot_tub,
                        z_soffit_s + tfb + 60.0, z_st_top - tft - 60.0,
                        "CONC_DIAPHRAGM", skew_tan, record_preview=False,
                    )
            # Inter-tub external cross-bracing struts
            if len(g_ys) >= 2:
                n_xb = max(2, int(round(L_sp / 8000.0)) - 1)
                xb_xs = [xs0 + 420.0, xs1 - 420.0] + [xs0 + L_sp * (k / (n_xb + 1)) for k in range(1, n_xb + 1)]
                for dx in xb_xs:
                    for gi in range(len(g_ys) - 1):
                        ya_t = g_ys[gi] + 0.5 * w_bot_tub
                        yb_t = g_ys[gi + 1] - 0.5 * w_bot_tub
                        if yb_t > ya_t + 250.0:
                            sc.add_box(dx - 70.0, dx + 70.0, ya_t, yb_t, z_soffit_s + 220.0, z_st_top - 220.0, "CONC_DIAPHRAGM", skew_tan, record_preview=False)
        elif btype_s == "truss":
            # Open-Web Pratt/Warren Steel Truss Bridge: twin outer trusses + overhead portal bracing + transverse floor beams + twin stringers!
            y_tr = max(2200.0, hW - 320.0)
            _add_cambered_deck_slab(xs0, xs1, y_tr, edge_ratio=0.88, ds_override=ds_s)
            ch_w = 420.0
            ch_h = 480.0
            h_truss = max(4800.0, min(11500.0, L_sp * 0.145))
            z_bc = z_soffit_s
            z_tc = z_deck_top + h_truss
            n_pan = max(6, min(14, int(round(L_sp / 5500.0))))
            if n_pan % 2 == 1:
                n_pan += 1
            pan_l = L_sp / float(n_pan)
            # Twin longitudinal steel stringers supporting deck slab
            for y_str in (-0.30 * y_tr, +0.30 * y_tr):
                sc.add_box(xs0, xs1, y_str - 180.0, y_str + 180.0, z_bc + 120.0, z_deck_top - ds_s, "CONC_GIRDER", skew_tan)
            # Twin outer truss planes (Bottom chords + Top chords + End rakers + Verticals + Diagonals)
            for sgn in (-1.0, +1.0):
                yc_t = sgn * y_tr
                # Bottom chord full span
                sc.add_box(xs0, xs1, yc_t - 0.5 * ch_w, yc_t + 0.5 * ch_w, z_bc, z_bc + ch_h, "CONC_GIRDER", skew_tan)
                # Top chord across interior panels
                sc.add_box(xs0 + pan_l, xs1 - pan_l, yc_t - 0.5 * ch_w, yc_t + 0.5 * ch_w, z_tc - ch_h, z_tc, "CONC_GIRDER", skew_tan)
                # Inclined end rakers (portals)
                sc.add_member_prism_xz(xs0, z_bc + 0.5 * ch_h, xs0 + pan_l, z_tc - 0.5 * ch_h, yc_t, ch_w, ch_h * 0.90, "CONC_GIRDER", skew_tan)
                sc.add_member_prism_xz(xs1, z_bc + 0.5 * ch_h, xs1 - pan_l, z_tc - 0.5 * ch_h, yc_t, ch_w, ch_h * 0.90, "CONC_GIRDER", skew_tan)
                for ip in range(1, n_pan):
                    xp_n = xs0 + ip * pan_l
                    # Vertical post
                    sc.add_box(xp_n - 160.0, xp_n + 160.0, yc_t - 180.0, yc_t + 180.0, z_bc + ch_h, z_tc - ch_h, "CONC_GIRDER", skew_tan)
                    # Pratt diagonals converging toward mid-span
                    if ip < n_pan - 1:
                        x_nxt = xs0 + (ip + 1) * pan_l
                        if ip < n_pan // 2:
                            sc.add_member_prism_xz(xp_n, z_tc - 0.5 * ch_h, x_nxt, z_bc + 0.5 * ch_h, yc_t, 320.0, 320.0, "CONC_GIRDER", skew_tan)
                        else:
                            sc.add_member_prism_xz(xp_n, z_bc + 0.5 * ch_h, x_nxt, z_tc - 0.5 * ch_h, yc_t, 320.0, 320.0, "CONC_GIRDER", skew_tan)
            # Transverse steel floor beams at every panel node + Overhead sway struts between top chords!
            for ip in range(n_pan + 1):
                xp_n = xs0 + ip * pan_l
                sc.add_box(xp_n - 160.0, xp_n + 160.0, -y_tr, +y_tr, z_bc, z_deck_top - ds_s, "CONC_DIAPHRAGM", skew_tan, record_preview=(ip in (0, n_pan // 2, n_pan)))
                if 1 <= ip <= n_pan - 1:
                    sc.add_box(xp_n - 150.0, xp_n + 150.0, -y_tr + 0.5 * ch_w, +y_tr - 0.5 * ch_w, z_tc - 360.0, z_tc, "CONC_DIAPHRAGM", skew_tan)
        elif btype_s == "arch":
            # Tied / Through Twin-Rib Arch Bridge: deck + tie girders + transverse floor beams + parabolic arch ribs + hangers + wind bracing!
            y_ar = max(2200.0, hW - 320.0)
            _add_cambered_deck_slab(xs0, xs1, y_ar, edge_ratio=0.88, ds_override=ds_s)
            tie_w = 550.0
            h_arch = max(5500.0, min(18000.0, L_sp * 0.18))
            rib_w = 520.0
            rib_d = 680.0
            n_seg = 12
            # Twin longitudinal tie-girders along deck edges
            for sgn in (-1.0, +1.0):
                yc_a = sgn * y_ar
                sc.add_box(xs0, xs1, yc_a - 0.5 * tie_w, yc_a + 0.5 * tie_w, z_soffit_s, z_deck_top - ds_s, "CONC_GIRDER", skew_tan)
                # Parabolic twin arch ribs
                pts_ar = [
                    (xs0 + (k / float(n_seg)) * L_sp, z_deck_top + h_arch * 4.0 * (k / float(n_seg)) * (1.0 - k / float(n_seg)))
                    for k in range(n_seg + 1)
                ]
                for k in range(n_seg):
                    sc.add_member_prism_xz(
                        pts_ar[k][0], pts_ar[k][1], pts_ar[k + 1][0], pts_ar[k + 1][1],
                        yc_a, rib_w, rib_d, "CONC_GIRDER", skew_tan,
                    )
                # Vertical hanger columns / rods at interior nodes
                for k in range(1, n_seg):
                    xh, zh = pts_ar[k]
                    if zh > z_deck_top + 400.0:
                        sc.add_cylinder_z(xh + yc_a * skew_tan, yc_a, z_deck_top, zh - 0.3 * rib_d, 95.0, "CONC_DIAPHRAGM", segs=10)
            # Transverse floor beams + overhead arch crown bracing struts
            for k in range(n_seg + 1):
                xk = xs0 + (k / float(n_seg)) * L_sp
                sc.add_box(xk - 150.0, xk + 150.0, -y_ar, +y_ar, z_soffit_s + 120.0, z_deck_top - ds_s, "CONC_DIAPHRAGM", skew_tan, record_preview=(k % 3 == 0))
                if 3 <= k <= n_seg - 3:
                    zk = z_deck_top + h_arch * 4.0 * (k / float(n_seg)) * (1.0 - k / float(n_seg))
                    sc.add_box(xk - 160.0, xk + 160.0, -y_ar + 0.5 * rib_w, +y_ar - 0.5 * rib_w, zk - 240.0, zk + 140.0, "CONC_DIAPHRAGM", skew_tan)
        elif btype_s in ("cs", "extra"):
            # Cable-Stayed / Extradosed Bridge: aerodynamic trapezoidal hollow box deck + twin pylon towers + fan stay cables!
            pb = ctx.psc_box_mm or {}
            top_t = max(240.0, float(pb.get("top_slab_mm", ds_s)))
            bot_t = max(220.0, float(pb.get("bot_slab_mm", 260.0)))
            wt = max(320.0, float(pb.get("web_thk_mm", 380.0)))
            w_bot = max(W * 0.48, W - 3600.0)
            # Aerodynamic deck top slab + winged bottom soffit + sloped outer webs
            sc.add_box(xs0, xs1, -hW, hW, z_deck_top - top_t, z_deck_top, "CONC_DECK", skew_tan)
            sc.add_box(xs0, xs1, -0.5 * w_bot, 0.5 * w_bot, z_soffit_s, z_soffit_s + bot_t, "CONC_GIRDER", skew_tan)
            for sgn in (-1.0, +1.0):
                y_bo = sgn * 0.5 * w_bot
                y_to = sgn * (hW - 600.0)
                w_prof = [
                    (y_bo - sgn * wt, z_soffit_s + bot_t),
                    (y_bo, z_soffit_s + bot_t),
                    (y_to, z_deck_top - top_t),
                    (y_to - sgn * wt, z_deck_top - top_t),
                ]
                if sgn < 0:
                    w_prof = list(reversed(w_prof))
                sc.add_extruded_yz_along_x(xs0, xs1, w_prof, "CONC_GIRDER", skew_tan)
            # Pylon Tower(s) + Upper Cross-Beam + Fan Stay Cables
            is_cs = (btype_s == "cs")
            h_py = max(7500.0 if is_cs else 5500.0, min(32000.0, L_sp * (0.24 if is_cs else 0.13)))
            py_w = max(1200.0, min(2200.0, L_sp * 0.024))
            y_py = hW + 450.0
            if ctx.n_spans == 1:
                py_xs = [xs0 + 0.16 * L_sp, xs1 - 0.16 * L_sp]
            elif si == 0:
                py_xs = [ch2]
            elif si == ctx.n_spans - 1:
                py_xs = [ch1]
            else:
                py_xs = [ch1, ch2]
            n_stays = 5 if is_cs else 4
            for xpy in py_xs:
                # Twin pylon legs flanking deck + upper portal tie beam
                for sgn in (-1.0, +1.0):
                    yc_p = sgn * y_py
                    sc.add_box(xpy - 0.5 * py_w, xpy + 0.5 * py_w, yc_p - 550.0, yc_p + 550.0, z_soffit_s, z_deck_top + h_py, "CONC_PIER", skew_tan)
                    # Fan stay cables anchored into deck edges within this span
                    for kc in range(1, n_stays + 1):
                        frac = kc / float(n_stays + 0.5)
                        z_anc = z_deck_top + (0.48 + 0.48 * frac) * h_py
                        dx_c = (0.09 + 0.34 * frac) * L_sp
                        for dir_x in (-1.0, +1.0):
                            x_deck_anc = xpy + dir_x * dx_c
                            if xs0 + 800.0 <= x_deck_anc <= xs1 - 800.0:
                                sc.add_member_prism_xz(
                                    xpy, z_anc, x_deck_anc, z_deck_top + 150.0,
                                    sgn * (hW - 220.0), 140.0, 140.0, "CONC_DIAPHRAGM", skew_tan,
                                )
                sc.add_box(xpy - 0.45 * py_w, xpy + 0.45 * py_w, -y_py, +y_py, z_deck_top + h_py - 1200.0, z_deck_top + h_py - 200.0, "CONC_PIER", skew_tan)
        elif btype_s == "susp":
            # Suspension Bridge: aerodynamic stiffening box deck + twin towers + catenary main cables + vertical hangers!
            top_t = max(220.0, ds_s)
            bot_t = 220.0
            wt = 340.0
            w_bot = max(W * 0.50, W - 3400.0)
            sc.add_box(xs0, xs1, -hW, hW, z_deck_top - top_t, z_deck_top, "CONC_DECK", skew_tan)
            sc.add_box(xs0, xs1, -0.5 * w_bot, 0.5 * w_bot, z_soffit_s, z_soffit_s + bot_t, "CONC_GIRDER", skew_tan)
            for sgn in (-1.0, +1.0):
                y_bo = sgn * 0.5 * w_bot
                y_to = sgn * (hW - 550.0)
                w_prof = [
                    (y_bo - sgn * wt, z_soffit_s + bot_t),
                    (y_bo, z_soffit_s + bot_t),
                    (y_to, z_deck_top - top_t),
                    (y_to - sgn * wt, z_deck_top - top_t),
                ]
                if sgn < 0:
                    w_prof = list(reversed(w_prof))
                sc.add_extruded_yz_along_x(xs0, xs1, w_prof, "CONC_GIRDER", skew_tan)
            h_tw = max(9000.0, min(26000.0, L_sp * 0.18))
            tw_w = max(1300.0, min(2400.0, L_sp * 0.025))
            y_tw = hW + 450.0
            x_t0 = xs0 + 0.5 * tw_w + 400.0
            x_t1 = xs1 - 0.5 * tw_w - 400.0
            for xtw in (x_t0, x_t1):
                for sgn in (-1.0, +1.0):
                    sc.add_box(xtw - 0.5 * tw_w, xtw + 0.5 * tw_w, sgn * y_tw - 550.0, sgn * y_tw + 550.0, z_soffit_s, z_deck_top + h_tw, "CONC_PIER", skew_tan)
                sc.add_box(xtw - 0.45 * tw_w, xtw + 0.45 * tw_w, -y_tw, +y_tw, z_deck_top + h_tw - 1300.0, z_deck_top + h_tw - 250.0, "CONC_PIER", skew_tan)
                sc.add_box(xtw - 0.40 * tw_w, xtw + 0.40 * tw_w, -y_tw, +y_tw, z_deck_top + 0.52 * h_tw - 500.0, z_deck_top + 0.52 * h_tw + 500.0, "CONC_PIER", skew_tan)
            n_cat = 14
            z_sag = z_deck_top + max(1800.0, 0.16 * h_tw)
            for sgn in (-1.0, +1.0):
                yc_c = sgn * (hW - 150.0)
                c_pts = [
                    (
                        x_t0 + (k / float(n_cat)) * (x_t1 - x_t0),
                        z_sag + (z_deck_top + h_tw - 300.0 - z_sag) * (2.0 * (k / float(n_cat)) - 1.0) ** 2,
                    )
                    for k in range(n_cat + 1)
                ]
                for k in range(n_cat):
                    sc.add_member_prism_xz(c_pts[k][0], c_pts[k][1], c_pts[k + 1][0], c_pts[k + 1][1], yc_c, 280.0, 280.0, "CONC_GIRDER", skew_tan)
                for k in range(1, n_cat):
                    xh, zh = c_pts[k]
                    sc.add_cylinder_z(xh + yc_c * skew_tan, yc_c, z_deck_top, zh, 80.0, "CONC_DIAPHRAGM", segs=8)
        else:
            # RCC T-Beam (with 2-way or 1-way cambered deck + 45 deg top fillet haunches + per-span girders)
            g_ys = g_ys_s if len(g_ys_s) >= 2 else (ctx.girder_y_mm or [-2500.0, 0.0, 2500.0])
            outer_gy = max(abs(float(y)) for y in g_ys) if len(g_ys) > 1 else hW * 0.58
            _add_cambered_deck_slab(xs0, xs1, outer_gy, edge_ratio=0.80, ds_override=ds_s)
            bw = max(280.0, float(bw_s_override if bw_s_override >= 200.0 else (ctx.web_thk_mm or 400.0)))
            hn = 160.0
            for yg in g_ys:
                t_prof = [
                    (yg - 0.5 * bw, z_soffit_s), (yg + 0.5 * bw, z_soffit_s),
                    (yg + 0.5 * bw, z_deck_top - ds_s - hn), (yg + 0.5 * bw + hn, z_deck_top - ds_s),
                    (yg - 0.5 * bw - hn, z_deck_top - ds_s), (yg - 0.5 * bw, z_deck_top - ds_s - hn),
                ]
                sc.add_extruded_yz_along_x(xs0, xs1, t_prof, "CONC_GIRDER", skew_tan)
            if len(g_ys) >= 2:
                y_d0, y_d1 = min(g_ys), max(g_ys)
                n_int = 2 if L_sp >= 15000.0 else 1
                d_xs = [xs0 + 420.0, xs1 - 420.0] + [xs0 + L_sp * (k / (n_int + 1)) for k in range(1, n_int + 1)]
                for dx in d_xs:
                    sc.add_box(dx - 150.0, dx + 150.0, y_d0, y_d1, z_soffit_s + 150.0, z_deck_top - ds_s, "CONC_DIAPHRAGM", skew_tan, record_preview=False)

    # -------------------------------------------------------------------------
    # C. BEARINGS, PIERS, PIER CAPS & PIER FOUNDATIONS (P1 .. P_{n-1})
    # -------------------------------------------------------------------------
    brg_ys = ctx.bearing_y_mm if ctx.bearing_y_mm else (ctx.girder_y_mm or [-2500.0, 0.0, 2500.0])
    brg_w = float(ctx.brg_size_mm or 450.0)
    ped_w = float(ctx.ped_size_mm or 680.0)
    twin_off = 0.0 if ctx.is_continuous else float(ctx.pier_twin_offset_mm or 450.0)
    b_style = shp["bearing_style"]
    ctx_brg_t = str(getattr(ctx, "bearing_type", "auto") or "auto").lower()
    resolved_brg = (
        b_style if b_style != "auto"
        else (ctx_brg_t if ctx_brg_t in ("elastomeric", "pot_ptfe", "spherical")
              else ("pot_ptfe" if (max_span_m >= 22.0 or btype in ("psci", "box", "splate", "sbox", "truss", "arch", "cs", "extra", "susp")) else "elastomeric"))
    )

    def _add_bearing_row(cx_sup: float, x_offsets: list[Any]) -> None:
        # K-249 + v6.93.0: Support per-row tuple `(dx_o, z_cap_row, ped_h_row, z_soffit_row[, row_brg_ys])` or legacy float `dx_o`
        for row_spec in x_offsets:
            row_brg_ys = brg_ys
            if isinstance(row_spec, (tuple, list)) and len(row_spec) >= 4:
                dx_o, z_cap_row, ped_h_row, z_soffit_row = (
                    float(row_spec[0]),
                    float(row_spec[1]),
                    float(row_spec[2]),
                    float(row_spec[3]),
                )
                if len(row_spec) >= 5 and isinstance(row_spec[4], (list, tuple)) and row_spec[4]:
                    row_brg_ys = [float(y) for y in row_spec[4]]
            else:
                dx_o = float(row_spec)
                z_cap_row = z_cap_top
                ped_h_row = ped_h
                z_soffit_row = z_soffit
            brg_h_row = max(40.0, z_soffit_row - (z_cap_row + ped_h_row))
            sole_t = min(35.0, brg_h_row * 0.22)
            bx = cx_sup + dx_o
            for by in row_brg_ys:
                # Chamfered or flat bearing pedestal
                if shp["pedestal_chamfer"] and ped_h_row > 80.0:
                    ch = min(45.0, ped_h_row * 0.25)
                    sc.add_frustum_z(
                        bx - 0.5 * ped_w, bx + 0.5 * ped_w, by - 0.5 * ped_w, by + 0.5 * ped_w,
                        bx - 0.5 * ped_w + ch, bx + 0.5 * ped_w - ch, by - 0.5 * ped_w + ch, by + 0.5 * ped_w - ch,
                        z_cap_row, z_cap_row + ped_h_row - ch, z_cap_row + ped_h_row, "BEARINGS", skew_tan, record_preview=False,
                    )
                else:
                    sc.add_box(bx - 0.5 * ped_w, bx + 0.5 * ped_w, by - 0.5 * ped_w, by + 0.5 * ped_w, z_cap_row, z_cap_row + ped_h_row, "BEARINGS", skew_tan, record_preview=False)
                # IRC:83 Part IV Spherical / Part III POT-PTFE / Part II Elastomeric bearing 3D geometry
                if resolved_brg == "spherical":
                    sc.add_box(bx - 0.60 * brg_w, bx + 0.60 * brg_w, by - 0.60 * brg_w, by + 0.60 * brg_w, z_cap_row + ped_h_row, z_cap_row + ped_h_row + sole_t, "BEARINGS", skew_tan, record_preview=False)
                    z_mid_s = z_cap_row + ped_h_row + sole_t + 0.52 * max(20.0, (z_soffit_row - sole_t) - (z_cap_row + ped_h_row + sole_t))
                    sc.add_cylinder_z(bx + by * skew_tan, by, z_cap_row + ped_h_row + sole_t, z_mid_s, 0.46 * brg_w, "BEARINGS", segs=18, record_preview=False)
                    sc.add_cylinder_z(bx + by * skew_tan, by, z_mid_s, z_soffit_row - sole_t, 0.36 * brg_w, "BEARINGS", segs=18, record_preview=False)
                    sc.add_box(bx - 0.60 * brg_w, bx + 0.60 * brg_w, by - 0.60 * brg_w, by + 0.60 * brg_w, z_soffit_row - sole_t, z_soffit_row, "BEARINGS", skew_tan, record_preview=False)
                elif resolved_brg == "pot_ptfe":
                    sc.add_box(bx - 0.56 * brg_w, bx + 0.56 * brg_w, by - 0.56 * brg_w, by + 0.56 * brg_w, z_cap_row + ped_h_row, z_cap_row + ped_h_row + sole_t, "BEARINGS", skew_tan, record_preview=False)
                    sc.add_cylinder_z(bx + by * skew_tan, by, z_cap_row + ped_h_row + sole_t, z_soffit_row - sole_t, 0.45 * brg_w, "BEARINGS", segs=16, record_preview=False)
                    sc.add_box(bx - 0.56 * brg_w, bx + 0.56 * brg_w, by - 0.56 * brg_w, by + 0.56 * brg_w, z_soffit_row - sole_t, z_soffit_row, "BEARINGS", skew_tan, record_preview=False)
                else:
                    sc.add_box(bx - 0.5 * brg_w, bx + 0.5 * brg_w, by - 0.36 * brg_w, by + 0.36 * brg_w, z_cap_row + ped_h_row, z_soffit_row, "BEARINGS", skew_tan, record_preview=False)

    ovh_min_mm = max(150.0, float(getattr(ctx, "pile_overhang_mm", 150.0) or 150.0))

    def _pile_grid_offsets_mm(
        cap_w: float,
        cap_l: float,
        p_dia: float,
        nx: int,
        ny: int,
        pitch_long_mm: float = 0.0,
        pitch_trans_mm: float = 0.0,
    ) -> tuple[list[float], list[float]]:
        nx_i = max(1, int(nx))
        ny_i = max(1, int(ny))
        p_dia_v = float(p_dia or 1000.0)
        # K-250 (IS:2911 Cl. 6.12.7 / IRC:78): >=150mm clear concrete overhang outside pile outer face; ZERO protrusion!
        edge_d = float(math.ceil((0.5 * p_dia_v + ovh_min_mm) / 50.0) * 50.0)
        min_edge_tot = p_dia_v + 2.0 * ovh_min_mm
        if nx_i == 1:
            xs_p = [0.0]
        else:
            max_span_x = max(0.0, cap_w - 2.0 * min(edge_d, 0.35 * cap_w))
            max_safe_x = max(0.0, cap_w - min_edge_tot)
            if pitch_long_mm > 100.0 and (nx_i - 1) * pitch_long_mm <= max_safe_x + 1e-6:
                px_span = (nx_i - 1) * pitch_long_mm
            else:
                px_span = min(max_span_x, max_safe_x) if max_safe_x > 0.0 else max_span_x
            xs_p = [-0.5 * px_span + i * (px_span / (nx_i - 1)) for i in range(nx_i)]
        if ny_i == 1:
            ys_p = [0.0]
        else:
            max_span_y = max(0.0, cap_l - 2.0 * min(edge_d, 0.35 * cap_l))
            max_safe_y = max(0.0, cap_l - min_edge_tot)
            if pitch_trans_mm > 100.0 and (ny_i - 1) * pitch_trans_mm <= max_safe_y + 1e-6:
                py_span = (ny_i - 1) * pitch_trans_mm
            else:
                py_span = min(max_span_y, max_safe_y) if max_safe_y > 0.0 else max_span_y
            ys_p = [-0.5 * py_span + j * (py_span / (ny_i - 1)) for j in range(ny_i)]
        return xs_p, ys_p

    def _well_y_offsets_mm(n_wells: int, wd: float, cap_l: float, stem_half_y: float) -> list[float]:
        nw = max(1, int(n_wells or 1))
        if nw == 1:
            return [0.0]
        target_span = max(cap_l - wd, 2.0 * stem_half_y - 0.4 * wd, (nw - 1) * (wd + 1000.0))
        max_span = max((nw - 1) * (wd + 600.0), cap_l - 0.5 * wd)
        sp_tot = min(target_span, max_span)
        return [-0.5 * sp_tot + i * (sp_tot / (nw - 1)) for i in range(nw)]

    def _add_foundation(
        cx: float,
        fnd_kind: str,
        cap_w: float,
        cap_l: float,
        cap_h: float,
        z_ftop: float,
        p_dia: float,
        p_nx: int,
        p_ny: int,
        p_len: float,
        is_abut: bool = False,
        stem_cx: float | None = None,
        stem_half_x: float = 500.0,
        stem_half_y: float = 3500.0,
        pitch_long_mm: float = 0.0,
        pitch_trans_mm: float = 0.0,
        n_wells: int = 1,
        well_d_mm: float = 0.0,
        well_inner_d_mm: float = 0.0,
        well_len_mm: float = 0.0,
    ) -> None:
        z_fbot = z_ftop - cap_h
        if "well" in fnd_kind:
            wd = max(3500.0, float(well_d_mm or ctx.well_outer_d_mm or 6000.0))
            w_id = float(well_inner_d_mm or ctx.well_inner_d_mm or 0.0)
            r_in = (0.5 * w_id) if (500.0 < w_id < wd - 500.0) else (0.5 * wd - max(350.0, round(wd * 0.16)))
            wlen = max(3000.0, float(well_len_mm or p_len or 12000.0))
            curb_h = min(2000.0, max(900.0, wlen * 0.16))
            wys = _well_y_offsets_mm(n_wells, wd, cap_l, stem_half_y)
            for wy in wys:
                sc.add_hollow_well_z(cx + wy * skew_tan, wy, z_fbot - wlen, z_fbot, 0.5 * wd, r_in, curb_h, "CONC_PILES", segs=18)
            # If Pier columns / wall or multiple wells extend wider than a single circular Well Steining,
            # seat them on a monolithic full-width Well Cap Tie-Beam so ZERO columns EVER overhang/float (K-231/K-236/F-23)!
            well_span_y = (max(abs(y) for y in wys) * 2.0 + wd + 400.0) if len(wys) > 1 else (wd + 400.0)
            req_wcap_l = max(well_span_y, 2.0 * stem_half_y + 700.0)
            if len(wys) > 1 or req_wcap_l > wd + 600.0:
                sec_skew = math.sqrt(1.0 + skew_tan * skew_tan)
                # F-23: Rectangular well cap MUST be wider than the well cylinder (+400 mm perpendicular cover at any skew!)
                wcap_x = max((wd + 400.0) * sec_skew, 2.0 * stem_half_x + 1000.0)
                sc.add_box(cx - 0.5 * wcap_x, cx + 0.5 * wcap_x, -0.5 * req_wcap_l, +0.5 * req_wcap_l, z_fbot, z_ftop, "CONC_FOUNDATION", skew_tan)
            else:
                sc.add_cylinder_z(cx, 0.0, z_fbot, z_ftop, 0.5 * wd * 1.06, "CONC_FOUNDATION", segs=18)
            return

        x0_f, x1_f = cx - 0.5 * cap_w, cx + 0.5 * cap_w
        y0_f, y1_f = -0.5 * cap_l, +0.5 * cap_l
        sc.add_box(x0_f - 150.0, x1_f + 150.0, y0_f - 150.0, y1_f + 150.0, z_fbot - 150.0, z_fbot, "CONC_PCC", skew_tan, record_preview=False)

        is_open = "pile" not in fnd_kind and "well" not in fnd_kind
        f_prof = shp["footing_profile"]
        edge_ratio = float(shp["footing_edge_ratio"])
        sx_c = cx if stem_cx is None else stem_cx

        if is_open and f_prof == "sloped":
            z_sh = z_fbot + max(350.0, cap_h * edge_ratio)
            collar = float(shp.get("footing_collar_mm", 220.0))
            tx0 = max(x0_f + 120.0, min(x1_f - 240.0, sx_c - stem_half_x - collar))
            tx1 = min(x1_f - 120.0, max(tx0 + 240.0, sx_c + stem_half_x + collar))
            if is_abut:
                end_in = min(350.0, max(0.0, (0.5 * cap_l - stem_half_y) * 0.85))
                ty0, ty1 = y0_f + end_in, y1_f - end_in
            else:
                py_h = min(0.5 * cap_l - 150.0, max(550.0, stem_half_y + collar))
                ty0, ty1 = -py_h, +py_h
            sc.add_frustum_z(x0_f, x1_f, y0_f, y1_f, tx0, tx1, ty0, ty1, z_fbot, z_sh, z_ftop, "CONC_FOUNDATION", skew_tan)
        elif is_open and f_prof == "stepped":
            z_step = z_fbot + max(350.0, cap_h * edge_ratio)
            sc.add_box(x0_f, x1_f, y0_f, y1_f, z_fbot, z_step, "CONC_FOUNDATION", skew_tan)
            tx0 = max(x0_f + 150.0, min(x1_f - 300.0, sx_c - stem_half_x - 550.0))
            tx1 = min(x1_f - 150.0, max(tx0 + 300.0, sx_c + stem_half_x + 550.0))
            py_h = (0.5 * cap_l - 200.0) if is_abut else min(0.5 * cap_l - 200.0, max(700.0, stem_half_y + 450.0))
            sc.add_box(tx0, tx1, -py_h, +py_h, z_step, z_ftop, "CONC_FOUNDATION", skew_tan)
        elif "pile" in fnd_kind and f_prof != "flat":
            ch = 75.0
            sc.add_frustum_z(x0_f, x1_f, y0_f, y1_f, x0_f + ch, x1_f - ch, y0_f + ch, y1_f - ch, z_fbot, z_ftop - ch, z_ftop, "CONC_FOUNDATION", skew_tan)
        else:
            sc.add_box(x0_f, x1_f, y0_f, y1_f, z_fbot, z_ftop, "CONC_FOUNDATION", skew_tan)

        if "pile" in fnd_kind:
            xs_p, ys_p = _pile_grid_offsets_mm(
                cap_w, cap_l, p_dia, p_nx, p_ny,
                pitch_long_mm=pitch_long_mm, pitch_trans_mm=pitch_trans_mm,
            )
            for dxp in xs_p:
                for dyp in ys_p:
                    px_world = cx + dxp + dyp * skew_tan
                    # K-250 (IS:2911 Cl. 6.12.7 / IRC:78 Cl. 709.5.2): 75 mm concrete embedment into pile cap
                    sc.add_cylinder_z(px_world, dyp, z_fbot - p_len, z_fbot + 75.0, 0.5 * p_dia, "CONC_PILES", segs=12)

    piers_geom: list[dict[str, Any]] = []
    cap_w_p = float(ctx.pier_cap_w_long_mm or 2100.0)
    cap_l_p = float(ctx.pier_cap_l_trans_mm or (W - 600.0))
    cap_h_p = float(ctx.pier_cap_h_mm or 1350.0)
    z_cap_bot_p = z_cap_top - cap_h_p
    z_pfnd_top = z_mm(ctx.pier_fnd_top_rl_m)
    if z_pfnd_top > z_cap_bot_p - 1800.0:
        z_pfnd_top = z_cap_bot_p - max(2500.0, float(ctx.pier_shaft_h_mm or 5000.0))

    for pi in range(1, ctx.n_spans):
        xp = ctx.support_x_mm[pi]
        p_meta_i = (ctx.pier_site_meta or {}).get(f"P{pi}") if isinstance(ctx.pier_site_meta, dict) else None
        p_meta_i = p_meta_i if isinstance(p_meta_i, dict) else {}

        # K-249: Per-pier seat & stepped-cap transition geometry
        z_sof_l_i = z_mm(float(p_meta_i["z_soffit_left_m"])) if p_meta_i.get("z_soffit_left_m") is not None else (span_z_soffits[pi - 1] if (pi - 1) < len(span_z_soffits) else z_soffit)
        z_sof_r_i = z_mm(float(p_meta_i["z_soffit_right_m"])) if p_meta_i.get("z_soffit_right_m") is not None else (span_z_soffits[pi] if pi < len(span_z_soffits) else z_soffit)
        z_cap_top_l_i = z_mm(float(p_meta_i["z_cap_top_left_m"])) if p_meta_i.get("z_cap_top_left_m") is not None else (z_sof_l_i - brg_h - ped_h)
        z_cap_top_r_i = z_mm(float(p_meta_i["z_cap_top_right_m"])) if p_meta_i.get("z_cap_top_right_m") is not None else (z_sof_r_i - brg_h - ped_h)
        cap_step_i = float(p_meta_i.get("cap_step_mm") or 0.0)
        if cap_step_i <= 10.0:
            cap_step_i = abs(z_cap_top_l_i - z_cap_top_r_i)
        is_stepped_i = bool(p_meta_i.get("is_stepped_cap") or cap_step_i > 10.0)
        if not is_stepped_i:
            z_cap_lo_i = min(z_cap_top_l_i, z_cap_top_r_i)
            z_cap_top_l_i = z_cap_top_r_i = z_cap_lo_i
            cap_step_i = 0.0
        step_side_i = str(p_meta_i.get("step_side") or ("left" if z_cap_top_l_i >= z_cap_top_r_i else "right")).strip().lower()
        if step_side_i not in ("left", "right"):
            step_side_i = "left" if z_cap_top_l_i >= z_cap_top_r_i else "right"
        z_cap_lo_i = min(z_cap_top_l_i, z_cap_top_r_i)
        z_cap_bot_p_i = z_cap_lo_i - cap_h_p
        ped_h_l_i = float(p_meta_i.get("ped_h_left_mm") or max(150.0, z_sof_l_i - brg_h - z_cap_top_l_i))
        ped_h_r_i = float(p_meta_i.get("ped_h_right_mm") or max(150.0, z_sof_r_i - brg_h - z_cap_top_r_i))

        z_pfnd_top_i = z_mm(float(p_meta_i["fnd_top_rl_m"])) if p_meta_i.get("fnd_top_rl_m") is not None else z_pfnd_top
        if z_pfnd_top_i > z_cap_bot_p_i - 1200.0:
            z_pfnd_top_i = z_cap_bot_p_i - max(2200.0, float(ctx.pier_shaft_h_mm or 5000.0))
        p_len_i = max(3000.0, float(p_meta_i["pile_len_m"]) * 1000.0) if p_meta_i.get("pile_len_m") is not None else float(ctx.pier_pile_len_mm or 14000.0)
        w_len_i = max(3000.0, float(p_meta_i.get("well_len_m") or p_meta_i.get("pile_len_m") or 0.0) * 1000.0) if (p_meta_i.get("well_len_m") is not None or p_meta_i.get("pile_len_m") is not None) else float(ctx.pier_well_len_mm or ctx.pier_pile_len_mm or 12000.0)

        brg_ys_l = spans_meta_out[pi - 1]["bearing_y_mm"] if (pi - 1) < len(spans_meta_out) else brg_ys
        brg_ys_r = spans_meta_out[pi]["bearing_y_mm"] if pi < len(spans_meta_out) else brg_ys
        if ctx.is_continuous and not is_stepped_i:
            _add_bearing_row(xp, [(0.0, z_cap_lo_i, min(ped_h_l_i, ped_h_r_i), min(z_sof_l_i, z_sof_r_i), brg_ys_l)])
        else:
            twin_off_i = twin_off if twin_off > 50.0 else float(ctx.pier_twin_offset_mm or 450.0)
            _add_bearing_row(xp, [
                (-twin_off_i, z_cap_top_l_i, ped_h_l_i, z_sof_l_i, brg_ys_l),
                (+twin_off_i, z_cap_top_r_i, ped_h_r_i, z_sof_r_i, brg_ys_r),
            ])
        # Pier Cap (Wall Pier -> longitudinal OT curve/haunch flush on full wall length; Multi/Hammer/Single -> transverse arch outside columns!)
        pc_prof_style = shp["pier_cap_profile"]
        p_type_low = str(ctx.pier_type).lower()
        is_wall = p_type_low in ("wall", "hammer")
        cw_style = shp["pier_wall_cutwater"]
        z_cant_bot_i = z_cap_lo_i - 0.45 * cap_h_p

        if p_type_low == "wall":
            wt_p_cap = float(ctx.pier_wall_t_mm or 1200.0)
            wl_p_cap = float(ctx.pier_wall_w_mm or cap_l_p)
            r_w_cap = 0.5 * wt_p_cap
            nose_cap = 0.0 if cw_style == "square" else (r_w_cap * 1.45 if cw_style == "pointed" else r_w_cap)
            hw_w_cap = max(500.0, 0.5 * wl_p_cap - nose_cap)
            v_wall_tip = hw_w_cap + nose_cap
            cap_l_eff = max(cap_l_p, 2.0 * v_wall_tip)
            u_core = min(0.5 * cap_w_p - 80.0, r_w_cap)
            top_pts_lr = (
                [(xp - 0.5 * cap_w_p, z_cap_top_l_i), (xp, z_cap_top_l_i), (xp, z_cap_top_r_i), (xp + 0.5 * cap_w_p, z_cap_top_r_i)]
                if is_stepped_i
                else [(xp - 0.5 * cap_w_p, z_cap_lo_i), (xp + 0.5 * cap_w_p, z_cap_lo_i)]
            )
            if pc_prof_style == "flat" or 0.5 * cap_w_p <= u_core + 80.0:
                wcap_xz = [
                    (xp - 0.5 * cap_w_p, z_cap_bot_p_i), (xp + 0.5 * cap_w_p, z_cap_bot_p_i),
                ] + list(reversed(top_pts_lr))
            elif pc_prof_style == "curved":
                n_arc = 7
                pts_wc: list[tuple[float, float]] = []
                for k in range(n_arc + 1):
                    t = k / float(n_arc)
                    xv = xp - u_core + (-0.5 * cap_w_p + u_core) * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
                    zv = z_cap_bot_p_i + (z_cant_bot_i - z_cap_bot_p_i) * t
                    pts_wc.append((xv, zv))
                pts_wc.extend(top_pts_lr + [(xp + 0.5 * cap_w_p, z_cant_bot_i)])
                for k in range(1, n_arc + 1):
                    t = 1.0 - k / float(n_arc)
                    xv = xp + u_core + (0.5 * cap_w_p - u_core) * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
                    zv = z_cap_bot_p_i + (z_cant_bot_i - z_cap_bot_p_i) * t
                    pts_wc.append((xv, zv))
                wcap_xz = pts_wc
            else:
                wcap_xz = [
                    (xp - u_core, z_cap_bot_p_i), (xp - 0.5 * cap_w_p, z_cant_bot_i),
                ] + top_pts_lr + [
                    (xp + 0.5 * cap_w_p, z_cant_bot_i), (xp + u_core, z_cap_bot_p_i),
                ]
            sc.add_extruded_xz_along_y(-0.5 * cap_l_eff, +0.5 * cap_l_eff, wcap_xz, "CONC_PIER_CAP", skew_tan)
        else:
            if p_type_low == "hammer":
                wt_h = float(ctx.pier_wall_t_mm or 1200.0)
                wl_h = float(ctx.pier_wall_w_mm or (2700.0 + wt_h))
                y_col_span = max(2400.0, min(cap_l_p - 300.0, wl_h + 120.0))
            else:
                col_ys_c = ctx.pier_col_y_mm if ctx.pier_col_y_mm else ([-2200.0, 2200.0] if ctx.pier_n_cols >= 2 else [0.0])
                col_d_c = float(ctx.pier_col_dia_mm or 1200.0)
                y_col_span = min(cap_l_p - 300.0, (max(abs(float(y)) for y in col_ys_c) * 2.0 + col_d_c + 120.0))

            def _build_cap_yz_prof(z_top_v: float) -> list[tuple[float, float]]:
                if pc_prof_style == "flat" or 0.5 * cap_l_p <= 0.5 * y_col_span + 150.0:
                    return [
                        (-0.5 * cap_l_p, z_top_v), (+0.5 * cap_l_p, z_top_v),
                        (+0.5 * cap_l_p, z_cap_bot_p_i), (-0.5 * cap_l_p, z_cap_bot_p_i),
                    ]
                if pc_prof_style == "curved":
                    n_arc = 6
                    pts_pc: list[tuple[float, float]] = [(-0.5 * cap_l_p, z_top_v), (+0.5 * cap_l_p, z_top_v)]
                    for k in range(n_arc + 1):
                        t = k / float(n_arc)
                        yv = 0.5 * cap_l_p - t * (0.5 * cap_l_p - 0.5 * y_col_span)
                        zv = z_cant_bot_i - (z_cant_bot_i - z_cap_bot_p_i) * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
                        pts_pc.append((yv, zv))
                    for k in range(n_arc + 1):
                        t = 1.0 - k / float(n_arc)
                        yv = -0.5 * cap_l_p + t * (0.5 * cap_l_p - 0.5 * y_col_span)
                        zv = z_cant_bot_i - (z_cant_bot_i - z_cap_bot_p_i) * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
                        pts_pc.append((yv, zv))
                    return pts_pc
                return [
                    (-0.5 * cap_l_p, z_top_v), (+0.5 * cap_l_p, z_top_v),
                    (+0.5 * cap_l_p, z_cant_bot_i), (+0.5 * y_col_span, z_cap_bot_p_i),
                    (-0.5 * y_col_span, z_cap_bot_p_i), (-0.5 * cap_l_p, z_cant_bot_i),
                ]

            if is_stepped_i:
                # K-249: Dual-half watertight YZ extrusions for stepped Multi/Hammer/Circ transition pier cap
                sc.add_extruded_yz_along_x(xp - 0.5 * cap_w_p, xp, _build_cap_yz_prof(z_cap_top_l_i), "CONC_PIER_CAP", skew_tan)
                sc.add_extruded_yz_along_x(xp, xp + 0.5 * cap_w_p, _build_cap_yz_prof(z_cap_top_r_i), "CONC_PIER_CAP", skew_tan)
            else:
                sc.add_extruded_yz_along_x(xp - 0.5 * cap_w_p, xp + 0.5 * cap_w_p, _build_cap_yz_prof(z_cap_lo_i), "CONC_PIER_CAP", skew_tan)

        # Pier Shaft(s) + Hydraulic Cutwaters + Column Collars (1:1 synced with Stage-1 3D!)
        pier_hx, pier_hy = 600.0, 2200.0
        if is_wall:
            wt_p = float(ctx.pier_wall_t_mm or 1200.0)
            wl_p = float(ctx.pier_wall_w_mm or (cap_l_p if p_type_low == "wall" else (5000.0 + wt_p)))
            r_w = 0.5 * wt_p
            nose = 0.0 if cw_style == "square" else (r_w * 1.45 if cw_style == "pointed" else r_w)
            hw_w = max(500.0, 0.5 * wl_p - nose)
            pier_hx, pier_hy = r_w, hw_w + nose
            if cw_style == "pointed":
                sc.add_plan_prism_z([
                    (xp - r_w - hw_w * skew_tan, -hw_w),
                    (xp - (hw_w + nose) * skew_tan, -hw_w - nose),
                    (xp + r_w - hw_w * skew_tan, -hw_w),
                    (xp + r_w + hw_w * skew_tan, +hw_w),
                    (xp + (hw_w + nose) * skew_tan, +hw_w + nose),
                    (xp - r_w + hw_w * skew_tan, +hw_w),
                ], z_pfnd_top_i, z_cap_bot_p_i, "CONC_PIER")
            elif cw_style == "square":
                sc.add_box(xp - r_w, xp + r_w, -0.5 * wl_p, 0.5 * wl_p, z_pfnd_top_i, z_cap_bot_p_i, "CONC_PIER", skew_tan)
            else:
                sc.add_box(xp - r_w, xp + r_w, -hw_w, hw_w, z_pfnd_top_i, z_cap_bot_p_i, "CONC_PIER", skew_tan)
                sc.add_cylinder_z(xp - hw_w * skew_tan, -hw_w, z_pfnd_top_i, z_cap_bot_p_i, r_w, "CONC_PIER", segs=16)
                sc.add_cylinder_z(xp + hw_w * skew_tan, +hw_w, z_pfnd_top_i, z_cap_bot_p_i, r_w, "CONC_PIER", segs=16)
        else:
            col_ys = ctx.pier_col_y_mm if ctx.pier_col_y_mm else ([-2200.0, 2200.0] if ctx.pier_n_cols >= 2 else [0.0])
            col_r = 0.5 * float(ctx.pier_col_dia_mm or 1200.0)
            pier_hx = col_r
            pier_hy = max(abs(float(y)) for y in col_ys) + col_r
            has_collar = bool(shp.get("pier_col_collar", True)) and (z_cap_bot_p_i - z_pfnd_top_i > 1200.0)
            for yc in col_ys:
                cx_c = xp + yc * skew_tan
                sc.add_cylinder_z(cx_c, yc, z_pfnd_top_i, z_cap_bot_p_i, col_r, "CONC_PIER", segs=16)
                if has_collar:
                    sc.add_cylinder_z(cx_c, yc, z_pfnd_top_i, z_pfnd_top_i + 280.0, col_r * 1.15, "CONC_PIER", segs=16, record_preview=False)
                    sc.add_cylinder_z(cx_c, yc, z_cap_bot_p_i - 280.0, z_cap_bot_p_i, col_r * 1.15, "CONC_PIER", segs=16, record_preview=False)

        # Pier Foundation (K-236: exact per-pier cap top RL, pile/well length, pitches & well count)
        p_fnd_h_i = float(ctx.pier_cap_fnd_h_mm or 1500.0)
        _add_foundation(
            xp,
            str(ctx.pier_found_kind or "pile").lower(),
            float(ctx.pier_cap_fnd_w_mm or 4200.0),
            float(ctx.pier_cap_fnd_l_mm or cap_l_p),
            p_fnd_h_i,
            z_pfnd_top_i,
            float(ctx.pier_pile_dia_mm or 1200.0),
            int(ctx.pier_pile_n_long or 2),
            int(ctx.pier_pile_n_trans or 3),
            p_len_i,
            is_abut=False,
            stem_cx=xp,
            stem_half_x=pier_hx,
            stem_half_y=pier_hy,
            pitch_long_mm=float(getattr(ctx, "pier_pile_pitch_long_mm", 0.0) or 0.0),
            pitch_trans_mm=float(getattr(ctx, "pier_pile_pitch_trans_mm", 0.0) or 0.0),
            n_wells=int(getattr(ctx, "pier_n_wells", 1) or 1),
            well_d_mm=float(ctx.well_outer_d_mm or 6000.0),
            well_inner_d_mm=float(getattr(ctx, "well_inner_d_mm", 0.0) or 0.0),
            well_len_mm=w_len_i,
        )
        piers_geom.append({
            "xp": xp,
            "is_wall": is_wall,
            "z_pfnd_top": z_pfnd_top_i,
            "z_pfnd_bot": z_pfnd_top_i - p_fnd_h_i,
            "z_cap_bot": z_cap_bot_p_i,
            "z_cap_top": z_cap_lo_i,
            "z_cap_top_left": z_cap_top_l_i,
            "z_cap_top_right": z_cap_top_r_i,
            "cap_step_mm": cap_step_i,
            "step_side": step_side_i,
            "is_stepped_cap": is_stepped_i,
            "ped_h_left_mm": ped_h_l_i,
            "ped_h_right_mm": ped_h_r_i,
            "p_len_mm": p_len_i,
            "w_len_mm": w_len_i,
            "stem_half_x": pier_hx,
            "stem_half_y": pier_hy,
            "fnd_w": float(ctx.pier_cap_fnd_w_mm or 4200.0),
            "fnd_l": float(ctx.pier_cap_fnd_l_mm or cap_l_p),
            "fnd_h": p_fnd_h_i,
        })

    # -------------------------------------------------------------------------
    # D. ABUTMENTS (A1 & A2: IRC Rule Auto-Sized Cap, Dirt Wall, Corbel, Stoppers, Return/Wing Walls, Approach Slab & Sloped Foundation)
    # -------------------------------------------------------------------------
    from app.component_shape_settings import compute_auto_abutment_wall_dims

    abuts_geom: list[dict[str, Any]] = []
    ab_t = float(ctx.abut_stem_t_mm or 950.0)
    ab_cap_style = shp["abut_cap_profile"]
    ab_cap_h = 680.0 if ab_cap_style == "flat" else max(850.0, float(ctx.abut_cap_h_mm or 880.0))
    ab_cap_b = max(0.5 * ab_t + 570.0, float(ctx.abut_cap_back_proj_mm or 880.0))
    dw_t = float(ctx.dirt_wall_t_mm or 350.0)
    z_ab_cap_bot = z_cap_top - ab_cap_h
    z_afnd_top = z_mm(ctx.abut_fnd_top_rl_m)
    if z_afnd_top > z_ab_cap_bot - 1500.0:
        z_afnd_top = z_ab_cap_bot - max(2400.0, float(ctx.abut_stem_h_mm or 3500.0))
    ab_fnd_w = float(ctx.abut_cap_fnd_w_mm or 4500.0)
    ab_fnd_h = float(ctx.abut_cap_fnd_h_mm or 1200.0)
    ab_fnd_kind = str(ctx.abut_found_kind or "open").lower()
    is_ab_open = "pile" not in ab_fnd_kind and "well" not in ab_fnd_kind
    is_box_u = shp["wing_wall_type"] == "return_parallel" and shp["return_wall_bottom"] == "full_depth"
    if is_ab_open and is_box_u and shp["auto_size_rules"]:
        ab_fnd_w = max(ab_fnd_w, ab_t + max(4200.0, min(7500.0, (z_frl - z_afnd_top) * 0.75)))

    for ai, (xa, sgn_back) in enumerate([(ctx.support_x_mm[0], -1.0), (ctx.support_x_mm[-1], +1.0)]):
        a_meta_i = (ctx.abut_site_meta or {}).get(f"A{ai + 1}") if isinstance(ctx.abut_site_meta, dict) else None
        a_meta_i = a_meta_i if isinstance(a_meta_i, dict) else {}
        # K-249: Align each abutment seat & bearings to its adjacent end span's true soffit!
        z_sof_a = span_z_soffits[0] if (ai == 0 and span_z_soffits) else (span_z_soffits[-1] if span_z_soffits else z_soffit)
        z_cap_top_a = z_sof_a - brg_h - ped_h
        z_ab_cap_bot_a = z_cap_top_a - ab_cap_h
        z_afnd_top_i = z_mm(float(a_meta_i["fnd_top_rl_m"])) if a_meta_i.get("fnd_top_rl_m") is not None else z_afnd_top
        if z_afnd_top_i > z_ab_cap_bot_a - 1200.0:
            z_afnd_top_i = z_ab_cap_bot_a - max(2200.0, float(ctx.abut_stem_h_mm or 3500.0))
        ap_len_i = max(3000.0, float(a_meta_i["pile_len_m"]) * 1000.0) if a_meta_i.get("pile_len_m") is not None else float(ctx.abut_pile_len_mm or 12000.0)
        aw_len_i = max(3000.0, float(a_meta_i.get("well_len_m") or a_meta_i.get("pile_len_m") or 0.0) * 1000.0) if (a_meta_i.get("well_len_m") is not None or a_meta_i.get("pile_len_m") is not None) else float(getattr(ctx, "abut_well_len_mm", 0.0) or ctx.abut_pile_len_mm or 12000.0)
        ecc_frac = 0.28 if is_box_u else 0.22
        fnd_u_off = (
            sgn_back * min(ab_fnd_w * ecc_frac, max(450.0, (ab_fnd_w - ab_t) * ecc_frac))
            if (is_ab_open and shp["footing_abut_symmetry"] != "symmetric")
            else 0.0
        )
        auto_d = compute_auto_abutment_wall_dims(
            frl_m=ctx.frl_m,
            gl_m=ctx.lowest_bed_rl_m + (z_afnd_top_i + 1500.0) / 1000.0,
            fnd_top_rl_m=z_ref_m + z_afnd_top_i / 1000.0,
            stem_thk_m=ab_t / 1000.0,
            fnd_w_long_m=ab_fnd_w / 1000.0,
            fnd_u_offset_m=fnd_u_off / 1000.0,
            sgn_back=sgn_back,
            dirt_wall_thk_m=dw_t / 1000.0,
            cap_back_proj_m=ab_cap_b / 1000.0,
            shapes=shp,
        )
        ab_cap_f = auto_d["cap_front_proj_m"] * 1000.0
        rw_len = auto_d["rw_len_m"] * 1000.0
        rw_t = auto_d["rw_t_top_m"] * 1000.0
        rw_t_bot = auto_d["rw_t_bot_m"] * 1000.0
        appr_len_mm = auto_d["approach_slab_len_m"] * 1000.0

        brg_ys_a = (
            spans_meta_out[0]["bearing_y_mm"]
            if (ai == 0 and spans_meta_out)
            else (spans_meta_out[-1]["bearing_y_mm"] if spans_meta_out else brg_ys)
        )
        _add_bearing_row(xa, [(0.0, z_cap_top_a, ped_h, z_sof_a, brg_ys_a)])
        # Abutment Seat Cap (Curved OT Concave Fillet / Linear 45 deg Haunch / Flat)
        x_cf = xa - sgn_back * ab_cap_f
        x_cb = xa + sgn_back * ab_cap_b
        x_sf = xa - sgn_back * (0.5 * ab_t)
        x_sb = xa + sgn_back * (0.5 * ab_t)
        cap_nose_h = min(ab_cap_h * 0.50, max(320.0, ab_cap_h * 0.44))
        z_nose_bot = z_cap_top_a - cap_nose_h
        cap_y_ovh = 0.0 if (ab_cap_style == "flat" or shp["wing_wall_type"] == "return_parallel") else 160.0

        if ab_cap_style == "curved":
            n_arc = 6
            pts_ab: list[tuple[float, float]] = []
            for k in range(n_arc + 1):
                t = k / float(n_arc)
                xv = x_sf + (x_cf - x_sf) * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
                zv = z_ab_cap_bot_a + (z_nose_bot - z_ab_cap_bot_a) * t
                pts_ab.append((xv, zv))
            pts_ab.extend([(x_cf, z_cap_top_a), (x_cb, z_cap_top_a), (x_cb, z_nose_bot)])
            for k in range(1, n_arc + 1):
                t = 1.0 - k / float(n_arc)
                xv = x_sb + (x_cb - x_sb) * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
                zv = z_ab_cap_bot_a + (z_nose_bot - z_ab_cap_bot_a) * t
                pts_ab.append((xv, zv))
            sc.add_extruded_xz_along_y(-hW - cap_y_ovh, hW + cap_y_ovh, pts_ab, "CONC_ABUTMENT", skew_tan)
        elif ab_cap_style == "chamfered":
            pts_ab = [
                (x_sf, z_ab_cap_bot_a), (x_cf, z_nose_bot), (x_cf, z_cap_top_a),
                (x_cb, z_cap_top_a), (x_cb, z_nose_bot), (x_sb, z_ab_cap_bot_a),
            ]
            sc.add_extruded_xz_along_y(-hW - cap_y_ovh, hW + cap_y_ovh, pts_ab, "CONC_ABUTMENT", skew_tan)
        else:
            sc.add_box(min(x_cf, x_cb), max(x_cf, x_cb), -hW, hW, z_ab_cap_bot_a, z_cap_top_a, "CONC_ABUTMENT", skew_tan)

        # Abutment Seismic Stoppers (Exact SUB01: 2 Outer Transverse 800x700x550 + Inter-Girder Longitudinal 520x750x1200 flush with Dirt Wall)
        if shp["abut_seismic_stoppers"]:
            stop_th = min(650.0, max(550.0, (z_sof_a - z_cap_top_a) + 160.0))
            stop_lh = min(1200.0, max(800.0, (z_deck_top - z_cap_top_a) * 0.42))
            x_dw_f_st = xa + sgn_back * (ab_cap_b - dw_t)
            # 1. Two Outer Transverse Stoppers (SUB01 700 mm wide) at BOTH outer ends, never closer than 150 mm to the outer pedestal
            max_brg_y = max([abs(float(v)) for v in brg_ys] or [0.0])
            y_ts_in = max(hW - 700.0, max_brg_y + 0.5 * ped_w + 150.0)
            for side_ts in ((-1.0, +1.0) if (hW - y_ts_in) >= 250.0 else ()):
                y_ts0 = min(side_ts * hW, side_ts * y_ts_in)
                y_ts1 = max(side_ts * hW, side_ts * y_ts_in)
                sc.add_box(xa - 400.0, xa + 400.0, y_ts0, y_ts1, z_cap_top_a, z_cap_top_a + stop_th, "CONC_ABUTMENT", skew_tan, record_preview=False)
            # 2. Inter-Girder Longitudinal Stoppers (520x750x1200) flush against Dirt Wall front face
            ys_sorted = sorted(brg_ys)
            x_ls_a, x_ls_b = sorted([x_dw_f_st, x_dw_f_st - sgn_back * 520.0])
            for ji in range(len(ys_sorted) - 1):
                if abs(ys_sorted[ji + 1] - ys_sorted[ji]) >= 1250.0:
                    y_lm = 0.5 * (ys_sorted[ji] + ys_sorted[ji + 1])
                    sc.add_box(x_ls_a, x_ls_b, y_lm - 375.0, y_lm + 375.0, z_cap_top_a, z_cap_top_a + stop_lh, "CONC_ABUTMENT", skew_tan, record_preview=False)

        # Dirt Wall (top flush at z_deck_top = FRL - wc) + 300x300 Approach Corbel + Approach Slab
        x_dw0 = xa + sgn_back * (ab_cap_b - dw_t)
        x_dw1 = xa + sgn_back * ab_cap_b
        sc.add_box(min(x_dw0, x_dw1), max(x_dw0, x_dw1), -hW, hW, z_cap_top_a, z_deck_top, "CONC_ABUTMENT", skew_tan)
        if shp["abut_approach_corbel"] and appr_len_mm > 200.0:
            z_ap_bot = z_frl - 300.0
            x_brk_out = x_dw1 + sgn_back * 320.0
            sc.add_extruded_xz_along_y(-hW, hW, [
                (x_dw1, z_ap_bot - 620.0), (x_brk_out, z_ap_bot - 300.0),
                (x_brk_out, z_ap_bot), (x_dw1, z_ap_bot),
            ], "CONC_ABUTMENT", skew_tan, record_preview=False)
        if appr_len_mm > 400.0:
            x_ap_end = x_dw1 + sgn_back * appr_len_mm
            sc.add_box(min(x_dw1, x_ap_end), max(x_dw1, x_ap_end), -hW, hW, z_frl - 300.0, z_frl, "CONC_DECK", skew_tan, record_preview=False)
            sc.add_box(min(x_dw1, x_ap_end), max(x_dw1, x_ap_end), -hW, hW, z_frl - 450.0, z_frl - 300.0, "CONC_PCC", skew_tan, record_preview=False)

        # Abutment Stem (Synced 1:1 with Stage-1 abut_type: "wall" | "spill" | "cfort")
        ab_t_kind = str(getattr(ctx, "abut_type", "wall") or "wall").lower()
        if ab_t_kind == "spill":
            sp_r = max(450.0, 0.55 * ab_t)
            for y_sp in (-0.68 * hW, 0.0, +0.68 * hW):
                sc.add_cylinder_z(xa + y_sp * skew_tan, y_sp, z_afnd_top_i, z_ab_cap_bot_a, sp_r, "CONC_ABUTMENT", segs=16)
        else:
            sc.add_box(xa - 0.5 * ab_t, xa + 0.5 * ab_t, -hW, hW, z_afnd_top_i, z_ab_cap_bot_a, "CONC_ABUTMENT", skew_tan)
            if ab_t_kind == "cfort":
                # 3 rear tapered counterfort buttress webs seated on the heel!
                x_cf_base = xa + sgn_back * min(0.5 * ab_t + 2400.0, max(0.5 * ab_t + 1200.0, 0.45 * ab_fnd_w))
                x_cf_top = xa + sgn_back * (0.5 * ab_t + 350.0)
                cf_prof = [
                    (xa + sgn_back * 0.5 * ab_t, z_afnd_top_i),
                    (x_cf_base, z_afnd_top_i),
                    (x_cf_top, z_ab_cap_bot_a),
                    (xa + sgn_back * 0.5 * ab_t, z_ab_cap_bot_a),
                ]
                for y_cf in (-0.58 * hW, 0.0, +0.58 * hW):
                    sc.add_extruded_xz_along_y(y_cf - 225.0, y_cf + 225.0, cf_prof, "CONC_ABUTMENT", skew_tan, record_preview=False)

        # Twin Wing Walls / Return Walls — Monolithic 0mm Attachment + IRC:78 Bottom Stepped Foundation + Exact 1:S_H Slope!
        ww_type = shp["wing_wall_type"]
        z_rw_top = z_deck_top + bh_cb
        z_fnd_sh = (z_afnd_top_i - ab_fnd_h) + max(350.0, ab_fnd_h * float(shp["footing_edge_ratio"]))
        x_fnd_heel_edge = xa + fnd_u_off + sgn_back * (0.5 * ab_fnd_w)
        rw_bot_style = shp["return_wall_bottom"]
        w_top_prof = str(shp.get("wing_top_profile") or "sloped")
        w_base_prof = str(shp.get("wing_base_profile") or "stepped")
        w_fnd_sec = str(shp.get("wing_footing_section") or "t_shaped")
        w_slope_ratio = max(1.25, min(2.50, float(shp.get("wing_slope_ratio") or 1.5)))
        if ww_type in ("splayed_30", "splayed_45", "straight_90", "l_shaped") and rw_len > 1000.0:
            is_90 = ww_type == "straight_90"
            is_l_sh = ww_type == "l_shaped"
            ang_rad = math.radians(30.0 if ww_type == "splayed_30" else (45.0 if ww_type == "splayed_45" else 90.0))
            w_len_mm = max(2500.0, min(12000.0, rw_len))
            x_root_w = x_dw1
            z_fnd_bot_ab = z_afnd_top_i - ab_fnd_h
            foot_h_w = max(550.0, min(850.0, ab_fnd_h * 0.65)) if is_ab_open else 600.0
            # K-151: Root footing FLUSH at Abutment Founding RL on open footings (0mm air gap), stepping UP <= 1V:2H toward bank!
            z_root_fnd_bot = z_fnd_bot_ab if (is_ab_open and w_base_prof != "bank_level") else -1550.0
            z_target_bank = max(z_root_fnd_bot, -1250.0)
            dz_rise = max(0.0, z_target_bank - z_root_fnd_bot) if w_base_prof == "stepped" else 0.0
            n_fnd_steps = max(2, min(4, int(math.ceil(dz_rise / 800.0)) + 1)) if dz_rise > 350.0 else 1
            step_rise_mm = min(dz_rise / (n_fnd_steps - 1), 0.50 * (w_len_mm / n_fnd_steps)) if n_fnd_steps > 1 else 0.0
            foot_toe_out = 0.0 if w_fnd_sec == "l_shaped" else 500.0
            foot_heel_in = 1050.0 if w_fnd_sec == "l_shaped" else 600.0
            f_w = rw_t_bot + foot_toe_out + foot_heel_in
            z_wbase0 = z_root_fnd_bot + foot_h_w
            h_root_w = max(1200.0, z_rw_top - z_wbase0)

            def _thk_bot_loc(z_t: float, z_b: float) -> float:
                if shp["return_wall_section"] == "uniform":
                    return rw_t
                h_loc = max(800.0, z_t - z_b)
                return rw_t + (rw_t_bot - rw_t) * max(0.30, min(1.0, h_loc / h_root_w))

            def _add_wing_seg(xa0: float, ya0: float, za_t: float, xb0: float, yb0: float, zb_t: float, tb_a: float, tb_b: float, tt_s: float, zb_s: float, lay_s: str, nx_s: float, ny_s: float) -> None:
                if math.hypot(xb0 - xa0, yb0 - ya0) < 30.0 or max(za_t, zb_t) <= zb_s + 20.0:
                    return
                v_s = [
                    (xa0 + ya0 * skew_tan, ya0, zb_s),
                    (xb0 + yb0 * skew_tan, yb0, zb_s),
                    ((xb0 + nx_s * tb_b) + (yb0 + ny_s * tb_b) * skew_tan, yb0 + ny_s * tb_b, zb_s),
                    ((xa0 + nx_s * tb_a) + (ya0 + ny_s * tb_a) * skew_tan, ya0 + ny_s * tb_a, zb_s),
                    (xa0 + ya0 * skew_tan, ya0, za_t),
                    (xb0 + yb0 * skew_tan, yb0, zb_t),
                    ((xb0 + nx_s * tt_s) + (yb0 + ny_s * tt_s) * skew_tan, yb0 + ny_s * tt_s, zb_t),
                    ((xa0 + nx_s * tt_s) + (ya0 + ny_s * tt_s) * skew_tan, ya0 + ny_s * tt_s, za_t),
                ]
                det2 = (xb0 - xa0) * ny_s - (yb0 - ya0) * nx_s
                faces_base = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
                faces_use = faces_base if det2 >= 0.0 else [tuple(reversed(f)) for f in faces_base]
                m_s = sc.msp.add_mesh(dxfattribs={"layer": lay_s})
                with m_s.edit_data() as md_s:
                    md_s.vertices = v_s
                    md_s.faces = faces_use
                sc.concrete_meshes += 1
                sc._bump(lay_s)

            for y_side in (-1.0, 1.0):
                y_rt = y_side * hW
                # Monolithic transition stub bridging Stem to Dirt Wall outer corner — seated FLUSH at z_wbase0 (0mm float!)
                y_s0 = y_side * (hW - rw_t) if y_side > 0 else -hW
                y_s1 = hW if y_side > 0 else -(hW - rw_t)
                x_sa, x_sb_stub = min(x_sb - sgn_back * 250.0, x_dw1), max(x_sb - sgn_back * 250.0, x_dw1)
                if x_sb_stub - x_sa > 50.0:
                    sc.add_box(x_sa, x_sb_stub, y_s0, y_s1, z_wbase0, z_rw_top, "CONC_ABUTMENT", skew_tan, record_preview=False)

                arms_w: list[dict[str, Any]] = []
                if is_l_sh:
                    l_arm1 = max(2500.0, min(max(2800.0, w_len_mm * 0.55), max(3500.0, appr_len_mm)))
                    l_arm2 = max(2000.0, w_len_mm - l_arm1)
                    x_cor = x_root_w + sgn_back * l_arm1
                    arms_w.append({"s0": 0.0, "s1": l_arm1, "x0": x_root_w, "y0": y_rt, "dx": sgn_back, "dy": 0.0, "nx": 0.0, "ny": -y_side, "lvl": True})
                    arms_w.append({"s0": l_arm1, "s1": l_arm1 + l_arm2, "x0": x_cor, "y0": y_rt, "dx": 0.0, "dy": y_side, "nx": -sgn_back, "ny": 0.0, "lvl": False})
                else:
                    dx_u = 0.0 if is_90 else (sgn_back * math.cos(ang_rad))
                    dy_v = y_side * math.sin(ang_rad)
                    nx_u = (-sgn_back) if is_90 else (sgn_back * math.sin(ang_rad))
                    ny_v = 0.0 if is_90 else (-y_side * math.cos(ang_rad))
                    arms_w.append({"s0": 0.0, "s1": w_len_mm, "x0": x_root_w, "y0": y_rt, "dx": dx_u, "dy": dy_v, "nx": nx_u, "ny": ny_v, "lvl": False})

                tot_path = arms_w[-1]["s1"]
                top_flat_mm = arms_w[0]["s1"] if is_l_sh else min(850.0, tot_path * 0.18)
                z_tip_fnd_final = z_root_fnd_bot + (n_fnd_steps - 1) * step_rise_mm
                z_tip_min = max(550.0, z_tip_fnd_final + foot_h_w + 950.0)
                z_tip_sloped = max(z_tip_min, z_rw_top - max(0.0, tot_path - top_flat_mm) / w_slope_ratio)

                def _z_top_at_s(sv: float) -> float:
                    if w_top_prof == "level" or sv <= top_flat_mm:
                        return z_rw_top
                    uf = max(0.0, min(1.0, (sv - top_flat_mm) / max(250.0, tot_path - top_flat_mm)))
                    if w_top_prof == "stepped":
                        kst = min(3, int(uf * 4.0))
                        return z_rw_top - ((kst + 0.5) / 4.0) * (z_rw_top - z_tip_sloped)
                    return z_rw_top - uf * (z_rw_top - z_tip_sloped)

                for arm_i, arm in enumerate(arms_w):
                    bps = {arm["s0"], arm["s1"]}
                    if arm["s0"] + 80.0 < top_flat_mm < arm["s1"] - 80.0:
                        bps.add(top_flat_mm)
                    for ti in range(1, n_fnd_steps):
                        st_s = (ti / n_fnd_steps) * tot_path
                        if arm["s0"] + 80.0 < st_s < arm["s1"] - 80.0:
                            bps.add(st_s)
                    if w_top_prof == "stepped" and not arm["lvl"]:
                        for ks in range(1, 4):
                            st_t = top_flat_mm + (ks / 4.0) * max(200.0, tot_path - top_flat_mm)
                            if arm["s0"] + 80.0 < st_t < arm["s1"] - 80.0:
                                bps.add(st_t)
                    bp_list = sorted(bps)
                    prev_fb: float | None = None
                    for bi in range(len(bp_list) - 1):
                        s_a, s_b = bp_list[bi], bp_list[bi + 1]
                        s_m = 0.5 * (s_a + s_b)
                        la, lb = s_a - arm["s0"], s_b - arm["s0"]
                        xa0, ya0 = arm["x0"] + arm["dx"] * la, arm["y0"] + arm["dy"] * la
                        xb0, yb0 = arm["x0"] + arm["dx"] * lb, arm["y0"] + arm["dy"] * lb
                        st_idx = min(n_fnd_steps - 1, int((s_m / max(100.0, tot_path)) * n_fnd_steps))
                        z_fb = z_root_fnd_bot + st_idx * step_rise_mm
                        z_bs = z_fb + foot_h_w
                        za_t = z_rw_top if arm["lvl"] else (_z_top_at_s(s_m) if w_top_prof == "stepped" else _z_top_at_s(s_a))
                        zb_t = z_rw_top if arm["lvl"] else (_z_top_at_s(s_m) if w_top_prof == "stepped" else _z_top_at_s(s_b))
                        _add_wing_seg(xa0, ya0, za_t, xb0, yb0, zb_t, _thk_bot_loc(za_t, z_bs), _thk_bot_loc(zb_t, z_bs), rw_t, z_bs, "CONC_ABUTMENT", arm["nx"], arm["ny"])
                        is_last_seg = (arm_i == len(arms_w) - 1) and (bi == len(bp_list) - 2)
                        ext0 = (-foot_heel_in * 0.55) if (bi == 0 and arm_i > 0) else (-350.0 if (prev_fb is not None and z_fb > prev_fb + 50.0) else 0.0)
                        ext1 = 350.0 if is_last_seg else 0.0
                        xf0 = xa0 + arm["dx"] * ext0 - arm["nx"] * foot_toe_out
                        yf0 = ya0 + arm["dy"] * ext0 - arm["ny"] * foot_toe_out
                        xf1 = xb0 + arm["dx"] * ext1 - arm["nx"] * foot_toe_out
                        yf1 = yb0 + arm["dy"] * ext1 - arm["ny"] * foot_toe_out
                        _add_wing_seg(xf0, yf0, z_bs, xf1, yf1, z_bs, f_w, f_w, f_w, z_fb, "CONC_FOUNDATION", arm["nx"], arm["ny"])
                        if prev_fb is not None and z_fb > prev_fb + 50.0:
                            _add_wing_seg(xa0 - arm["dx"] * 350.0 - arm["nx"] * foot_toe_out, ya0 - arm["dy"] * 350.0 - arm["ny"] * foot_toe_out, z_fb + 50.0, xa0 + arm["dx"] * 150.0 - arm["nx"] * foot_toe_out, ya0 + arm["dy"] * 150.0 - arm["ny"] * foot_toe_out, z_fb + 50.0, f_w, f_w, f_w, prev_fb, "CONC_FOUNDATION", arm["nx"], arm["ny"])
                        _add_wing_seg(xf0 - arm["nx"] * 150.0, yf0 - arm["ny"] * 150.0, z_fb, xf1 - arm["nx"] * 150.0, yf1 - arm["ny"] * 150.0, z_fb, f_w + 300.0, f_w + 300.0, f_w + 300.0, z_fb - 150.0, "CONC_PCC", arm["nx"], arm["ny"])
                        prev_fb = z_fb
        elif ww_type != "none" and rw_len > 1000.0:
            x_ret_end_mm = x_dw1 + sgn_back * rw_len
            for y_side in (-1.0, 1.0):
                y_r0 = y_side * (hW - rw_t) if y_side > 0 else -hW
                y_r1 = hW if y_side > 0 else -(hW - rw_t)
                if rw_bot_style == "full_depth":
                    x_by_len = x_dw1 + sgn_back * rw_len
                    x_end_fd = (min(x_fnd_heel_edge, x_by_len) if sgn_back < 0 else max(x_fnd_heel_edge, x_by_len)) if (is_ab_open and abs(x_fnd_heel_edge - x_sb) > 1200.0) else x_by_len
                    x_ret_end_mm = x_end_fd
                    z_base_fd = min(z_afnd_top_i, z_fnd_sh + 50.0) if is_ab_open else min(z_afnd_top_i, -850.0)
                    sc.add_box(min(x_sf, x_end_fd), max(x_sf, x_end_fd), y_r0, y_r1, z_base_fd, z_rw_top, "CONC_ABUTMENT", skew_tan, record_preview=False)
                elif rw_bot_style == "stepped":
                    x_anc = x_sb - sgn_back * 250.0
                    x_end_c = x_dw1 + sgn_back * rw_len
                    x_mid_rw = x_dw1 + sgn_back * (rw_len * 0.50)
                    z_t1 = max(z_afnd_top_i + 250.0, z_ab_cap_bot - 750.0)
                    z_t2 = max(z_t1 + 450.0, min(z_rw_top - 1150.0, z_t1 + (rw_len * 0.50) / w_slope_ratio))
                    sc.add_box(min(x_anc, x_mid_rw), max(x_anc, x_mid_rw), y_r0, y_r1, z_t1, z_rw_top, "CONC_ABUTMENT", skew_tan, record_preview=False)
                    sc.add_box(min(x_mid_rw, x_end_c), max(x_mid_rw, x_end_c), y_r0, y_r1, z_t2, z_rw_top, "CONC_ABUTMENT", skew_tan, record_preview=False)
                else:
                    x_anc = x_sb - sgn_back * 250.0
                    x_end_c = x_dw1 + sgn_back * rw_len
                    z_b_rt = max(z_afnd_top_i + 200.0, min(z_rw_top - 1650.0, z_ab_cap_bot - 750.0))
                    z_b_tip = max(z_b_rt + 350.0, min(z_rw_top - 1000.0, z_b_rt + rw_len / w_slope_ratio))
                    sc.add_extruded_xz_along_y(y_r0, y_r1, [
                        (x_anc, z_b_rt), (x_dw1, z_b_rt), (x_end_c, z_b_tip), (x_end_c, z_rw_top), (x_anc, z_rw_top),
                    ], "CONC_ABUTMENT", skew_tan, record_preview=False)

            # K-152: Quarter-Cone Stone Pitching (1:1.5 long / 1:2.0 trans) + Curved RCC Toe Wall & Cobblestone Apron in 3D DXF!
            if shp.get("wing_stone_pitching"):
                z_top_cone = z_frl - 120.0
                z_bot_cone = 0.0
                h_cone = max(1200.0, z_top_cone - z_bot_cone)
                r_long = min(1.5 * h_cone, max(2200.0, abs(x_ret_end_mm - x_sf) + 300.0))
                r_trans = min(2.0 * h_cone, 14000.0)
                n_q = 16
                for y_side in (-1.0, 1.0):
                    y_piv = y_side * hW
                    # Quarter-cone pitching mesh on EARTH_PITCHING
                    v_p = [(x_ret_end_mm + y_piv * skew_tan, y_piv, z_top_cone)]
                    for kq in range(n_q + 1):
                        th = (kq / n_q) * (0.5 * PI)
                        xr = x_ret_end_mm - sgn_back * r_long * math.sin(th)
                        yr = y_piv + y_side * r_trans * math.cos(th)
                        v_p.append((xr + yr * skew_tan, yr, z_bot_cone + 80.0))
                    f_p = [(0, 1 + kq, 2 + kq) for kq in range(n_q)]
                    mp = sc.msp.add_mesh(dxfattribs={"layer": "EARTH_PITCHING"})
                    with mp.edit_data() as mdp:
                        mdp.vertices = v_p
                        mdp.faces = f_p
                    sc._bump("EARTH_PITCHING")
                    # Curved RCC Toe Wall + Launching Boulder Apron band on CONC_TOE_WALL
                    v_t: list[tuple[float, float, float]] = []
                    f_t: list[tuple[int, ...]] = []
                    for kq in range(n_q + 1):
                        th = (kq / n_q) * (0.5 * PI)
                        s_t, c_t = math.sin(th), math.cos(th)
                        xi = x_ret_end_mm - sgn_back * max(400.0, r_long - 200.0) * s_t
                        yi = y_piv + y_side * max(400.0, r_trans - 200.0) * c_t
                        xo = x_ret_end_mm - sgn_back * (r_long + 1450.0) * s_t
                        yo = y_piv + y_side * (r_trans + 1450.0) * c_t
                        v_t.extend([
                            (xi + yi * skew_tan, yi, z_bot_cone - 450.0),
                            (xo + yo * skew_tan, yo, z_bot_cone - 450.0),
                            (xo + yo * skew_tan, yo, z_bot_cone + 150.0),
                            (xi + yi * skew_tan, yi, z_bot_cone + 150.0),
                        ])
                        if kq < n_q:
                            a0, b0 = kq * 4, (kq + 1) * 4
                            f_t.extend([(a0 + 3, a0 + 2, b0 + 2, b0 + 3), (a0 + 1, b0 + 1, b0 + 2, a0 + 2), (a0, b0, b0 + 1, a0 + 1), (a0, a0 + 3, b0 + 3, b0)])
                    mt = sc.msp.add_mesh(dxfattribs={"layer": "CONC_TOE_WALL"})
                    with mt.edit_data() as mdt:
                        mdt.vertices = v_t
                        mdt.faces = f_t
                    sc._bump("CONC_TOE_WALL")

        # Abutment Foundation (K-236: exact per-side cap top RL, pile/well length, pitches & well count!)
        _add_foundation(
            xa + fnd_u_off,
            ab_fnd_kind,
            ab_fnd_w,
            float(ctx.abut_cap_fnd_l_mm or W),
            ab_fnd_h,
            z_afnd_top_i,
            float(ctx.abut_pile_dia_mm or 1000.0),
            int(ctx.abut_pile_n_long or 2),
            int(ctx.abut_pile_n_trans or 3),
            ap_len_i,
            is_abut=True,
            stem_cx=xa,
            stem_half_x=0.5 * ab_t,
            stem_half_y=hW,
            pitch_long_mm=float(getattr(ctx, "abut_pile_pitch_long_mm", 0.0) or 0.0),
            pitch_trans_mm=float(getattr(ctx, "abut_pile_pitch_trans_mm", 0.0) or 0.0),
            n_wells=int(getattr(ctx, "abut_n_wells", 1) or 1),
            well_d_mm=float(getattr(ctx, "abut_well_outer_d_mm", 0.0) or ctx.well_outer_d_mm or 6000.0),
            well_inner_d_mm=float(getattr(ctx, "abut_well_inner_d_mm", 0.0) or getattr(ctx, "well_inner_d_mm", 0.0) or 0.0),
            well_len_mm=aw_len_i,
        )
        abuts_geom.append({
            "xa": xa,
            "sgn_back": sgn_back,
            "z_afnd_top": z_afnd_top_i,
            "z_afnd_bot": z_afnd_top_i - ab_fnd_h,
            "z_ab_cap_bot": z_ab_cap_bot_a,
            "z_ab_cap_top": z_cap_top_a,
            "ab_t": ab_t,
            "ab_cap_h": ab_cap_h,
            "ab_cap_f": ab_cap_f,
            "ab_cap_b": ab_cap_b,
            "dw_t": dw_t,
            "dw_h": max(600.0, z_deck_top - z_cap_top_a),
            "rw_len": rw_len,
            "rw_t": rw_t,
            "rw_t_bot": rw_t_bot,
            "ab_fnd_w": ab_fnd_w,
            "ab_fnd_l": float(ctx.abut_cap_fnd_l_mm or W),
            "ab_fnd_h": ab_fnd_h,
            "fnd_u_off": fnd_u_off,
            "p_len_mm": ap_len_i,
            "w_len_mm": aw_len_i,
            "stem_half_y": hW,
        })

    fnd_cap_bots = [float(p["z_pfnd_bot"]) for p in piers_geom] + [float(a["z_afnd_bot"]) for a in abuts_geom]
    min_fnd_cap_bot_z_mm = min(fnd_cap_bots) if fnd_cap_bots else -2000.0

    return {
        "z_ref_m": z_ref_m,
        "z_frl": z_frl,
        "z_soffit": z_soffit,
        "z_cap_top": z_cap_top,
        "min_fnd_cap_bot_z_mm": min_fnd_cap_bot_z_mm,
        "spans_geom": spans_geom,
        "spans_meta": spans_meta_out,
        "piers_geom": piers_geom,
        "abuts_geom": abuts_geom,
    }


# =============================================================================
# 4. 3D LAYERED REBAR CAGE GENERATOR (100% FROM UNIFIED `rebar_spray_engine`)
# =============================================================================
def _layer_for_spray_group(comp_id: str, group_eval: dict[str, Any]) -> str:
    role = str(group_eval.get("role") or "").lower()
    desc = str(group_eval.get("desc") or "").lower()
    mark = str(group_eval.get("mark") or "").upper()
    s_cls = str(group_eval.get("steel_class") or "").upper()
    spec = group_eval.get("spray_spec") or {}
    sd = str(((spec.get("bar_line") or {}).get("sub_domain")) or spec.get("sub_domain") or "").lower()

    if role == "pt_tendon" or s_cls == "PRESTRESSED_HTS":
        return "PT_CABLES"
    if sd == "crash_barrier" or role == "cb_long" or mark.startswith("CB"):
        return "REBAR_CRASH_BARRIER"
    if comp_id == "cross_girder":
        return "REBAR_CROSS_GIRDER"
    if comp_id in ("tbeam_3g", "psci_girder", "psc_box_1cell"):
        if sd == "deck_slab" or "deck" in desc:
            return "REBAR_DECK_SLAB"
        if role in ("tie", "diamond_tie", "link") or "stirrup" in desc or "link" in desc:
            return "REBAR_GIRDER_STIRRUP"
        if "curtail" in desc or "crank" in desc or "bent" in desc:
            return "REBAR_GIRDER_CURT"
        return "REBAR_GIRDER_MAIN"
    if comp_id == "solid_slab":
        return "REBAR_DECK_SLAB"
    if comp_id == "box_2cell":
        return "REBAR_GIRDER_STIRRUP" if role in ("tie", "link") else "REBAR_GIRDER_MAIN"
    if comp_id == "pier_cap":
        return "REBAR_PIER_CAP"
    if comp_id in ("pier_circ", "pier_rect"):
        return "REBAR_PIER_SHAFT"
    if comp_id in ("pile_cap", "open_footing", "well_caisson"):
        if sd == "pile_shaft" or "pile" in desc or "steining" in desc:
            return "REBAR_PILES"
        return "REBAR_FOUNDATION"
    if comp_id == "abutment":
        return "REBAR_ABUTMENT"
    return "REBAR_GIRDER_MAIN"


def _build_3d_rebar_cages(
    sc: _SceneCollector,
    ctx: UnifiedBridgeGFCContext,
    geom_meta: dict[str, Any],
    rebar_filters: dict[str, bool],
    user_tpl_cfg: dict[str, Any] | None = None,
    payload_rebar_templates: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate active/default spray templates with multi-row stacking & map 1:1 into DXF 3D space."""
    skew_tan = float(ctx.tan_skew)
    btype = str(ctx.bridge_type or "tbeam").lower()
    W = float(ctx.deck_w_mm)
    ds = float(ctx.slab_thk_mm)
    # Designed concrete depth D (`super_depth_mm` excludes the wearing coat for girder / slab decks).
    D_sup = float(ctx.super_depth_mm) - (float(ctx.wc_thk_mm) if btype in ("boxb", "truss", "arch", "cs", "extra", "susp") else 0.0)
    z_soffit = float(geom_meta["z_soffit"])
    used_templates: dict[str, str] = {}
    used_templates_meta: dict[str, dict[str, Any]] = {}

    COMP_KEY_MAP = {
        "tbeam_3g": "rcc_girder",
        "psci_girder": "rcc_girder",
        "psc_box_1cell": "rcc_girder",
        "cross_girder": "cross_girder",
        "solid_slab": "deck_slab",
        "box_2cell": "box_culvert",
        "pier_cap": "pier_cap",
        "pier_circ": "pier_stem",
        "pier_rect": "pier_stem",
        "pile_cap": "foundation",
        "open_footing": "foundation",
        "well_caisson": "foundation",
        "abutment": "abutment",
    }

    from app.segment_ast_checker import get_store_snapshot
    _store_defs_top = (get_store_snapshot() or {}).get("default_templates") or {}

    def _has_explicit_override(ckey: str) -> bool:
        return bool(
            (isinstance(user_tpl_cfg, dict) and user_tpl_cfg.get(ckey))
            or (
                isinstance(payload_rebar_templates, dict)
                and isinstance(payload_rebar_templates.get(ckey), dict)
                and str((payload_rebar_templates.get(ckey) or {}).get("mode") or "auto") != "auto"
            )
            or bool(_store_defs_top.get(ckey))
        )

    explicit_deck_override = _has_explicit_override("deck_slab")
    explicit_cg_override = _has_explicit_override("cross_girder")

    def _emit_component(
        comp_id: str,
        params_mm: dict[str, Any],
        map_pt_fn,
        bucket_key: str,
        max_draw_per_group: int = 64,
        group_filter=None,
        girder_deck_slab_mode: bool = False,
        default_template_id_override: str | None = None,
        template_slot_key: str | None = None,
        comp_key_override: str | None = None,
        map_poly_fn=None,
    ) -> None:
        if not rebar_filters.get(bucket_key, True):
            return
        comp_key = comp_key_override or COMP_KEY_MAP.get(comp_id, comp_id)
        is_user_ov = _has_explicit_override(comp_key)
        eff_payload_tpls = payload_rebar_templates
        if default_template_id_override and not is_user_ov:
            eff_payload_tpls = dict(payload_rebar_templates or {})
            eff_payload_tpls[comp_key] = {"mode": "manual", "templateId": default_template_id_override}
        prms, cover_mm, spray_groups, tpl_lbl = _resolve_active_spray_groups_for_component(
            comp_id,
            comp_key,
            params_mm,
            user_tpl_cfg=user_tpl_cfg,
            payload_rebar_templates=eff_payload_tpls,
        )
        if not spray_groups:
            return
        if girder_deck_slab_mode and not explicit_deck_override and not default_template_id_override:
            tuned_sg = []
            for sg_raw in spray_groups:
                sg_c = dict(sg_raw)
                if str(sg_c.get("mark") or "").upper() == "SL1" and float(sg_c.get("dia_mm") or 0) >= 20:
                    sg_c["dia_mm"] = 12
                    sg_c["desc"] = "Deck Longitudinal Distribution Bars (T12 @ 150 c/c)"
                    gp = dict(sg_c.get("gap") or {})
                    gp["gap_mm"] = 150
                    gp["end_gap_mm"] = 150
                    gp["mid_gap_mm"] = 150
                    sg_c["gap"] = gp
                tuned_sg.append(sg_c)
            spray_groups = tuned_sg
        if group_filter is not None:
            spray_groups = [sg_i for sg_i in spray_groups if group_filter(sg_i)]
            if not spray_groups:
                return

        slot_key = str(template_slot_key or comp_id)
        used_templates[slot_key] = str(tpl_lbl or comp_id)
        if slot_key not in used_templates_meta:
            from app.rebar_builtin_catalog import get_builtin_by_id, get_default_builtin_for_component
            from app.segment_ast_checker import get_store_snapshot
            snap_meta = get_store_snapshot() or {}
            store_defs = snap_meta.get("default_templates") or {}
            store_customs = snap_meta.get("custom_templates") or []
            store_auto = snap_meta.get("auto_optimized") or {}
            store_def_id = str(store_defs.get(comp_key) or "")
            tpl_id_guess = ""
            eff_user_ov = bool(is_user_ov)
            if is_user_ov:
                if isinstance(payload_rebar_templates, dict) and isinstance(payload_rebar_templates.get(comp_key), dict):
                    tpl_id_guess = str((payload_rebar_templates.get(comp_key) or {}).get("templateId") or "")
                elif isinstance(user_tpl_cfg, dict) and user_tpl_cfg.get(comp_key):
                    _uc = user_tpl_cfg.get(comp_key)
                    tpl_id_guess = str(_uc.get("templateId") if isinstance(_uc, dict) else (_uc or ""))
            elif store_def_id:
                tpl_id_guess = store_def_id
                eff_user_ov = True
            elif default_template_id_override:
                tpl_id_guess = default_template_id_override
            b_rec = None
            if tpl_id_guess:
                b_rec = next((t for t in store_customs if str(t.get("id") or "") == tpl_id_guess), None) or get_builtin_by_id(tpl_id_guess)
                if b_rec:
                    _st_ac = str((b_rec.get("studioState") or {}).get("activeComp") or b_rec.get("studioComp") or "")
                    if _st_ac and _st_ac != comp_id:
                        b_rec = None
                        eff_user_ov = False
            if b_rec is None and isinstance(store_auto.get(comp_key), dict):
                _ao = store_auto[comp_key]
                _ao_ac = str(_ao.get("studioComp") or (_ao.get("studioState") or {}).get("activeComp") or "")
                if _ao_ac == comp_id:
                    b_rec = _ao
                    eff_user_ov = True
            if b_rec is None:
                b_rec = get_builtin_by_id(default_template_id_override) if default_template_id_override else get_default_builtin_for_component(comp_id)
            rec_id = str((b_rec or {}).get("id") or tpl_id_guess or "CUSTOM")
            rec_name = str(tpl_lbl or (b_rec or {}).get("name") or rec_id)
            if b_rec and not eff_user_ov:
                rec_name = str(b_rec.get("name") or rec_name)
            expected_def_id = default_template_id_override or str((get_default_builtin_for_component(comp_id) or {}).get("id") or "")
            used_templates_meta[slot_key] = {
                "studio_comp": comp_id,
                "bridge_key": comp_key,
                "template_id": rec_id,
                "template_name": rec_name,
                "linked_lsp_templates": list((b_rec or {}).get("linkedLspTemplates") or []),
                "lsp_sheet_ids": list((b_rec or {}).get("lspSheetIds") or []),
                "consultant_pack_id": str((b_rec or {}).get("consultantPackId") or ""),
                "is_consultant_default": bool(b_rec and rec_id == expected_def_id),
                "user_overridden": bool(eff_user_ov and rec_id != expected_def_id),
                "expected_default_template_id": expected_def_id,
                "bar_marks_active": [str(sg_x.get("mark") or "") for sg_x in spray_groups],
            }
        ev = evaluate_spray_groups_3d(
            comp_id,
            prms,
            cover_mm,
            spray_groups,
            max_vis_per_instance=max_draw_per_group,
        )
        comp_rows = sc.bbs_by_component.setdefault(slot_key, [])
        # F-24: Key BBS rows by (mark, cut_length_m, dia_mm) so heterogeneous elements (e.g. P1=24m vs P2=12m)
        # NEVER merge conflicting cut lengths and `nos * cut_length_m * unit_wt_kg_m == total_wt_kg` ALWAYS holds!
        row_by_key = {
            (r["mark"], round(float(r.get("cut_length_m") or 0.0), 3), round(float(r.get("dia_mm") or 0.0), 1)): r
            for r in comp_rows
        }

        for ge in (ev.get("groups_eval") or []):
            layer = _layer_for_spray_group(comp_id, ge)
            if layer in ("REBAR_DECK_SLAB", "REBAR_CRASH_BARRIER") and not rebar_filters.get("deck", True):
                continue
            s_cls = str(ge.get("steel_class") or "UNTENSIONED_HYSD").upper()
            wt_g = float(ge.get("total_wt_kg") or 0.0)
            if layer == "PT_CABLES" or s_cls == "PRESTRESSED_HTS":
                sc.total_pt_kg += wt_g
            else:
                sc.total_hysd_kg += wt_g
                sc.total_rebar_kg += wt_g

            mk = str(ge.get("mark") or "B1")
            cnt_g = int(ge.get("sprayed_count") or 0)
            cut_len_g = round(float(ge.get("cut_length_m") or 0.0), 3)
            dia_g = round(float(ge.get("dia_mm") or 0.0), 1)
            uwt_g = round(float(ge.get("unit_wt_kg_m") or 0.0), 3)
            r_key = (mk, cut_len_g, dia_g)
            if r_key in row_by_key:
                row_by_key[r_key]["nos"] += cnt_g
                row_by_key[r_key]["total_wt_kg"] = round(row_by_key[r_key]["total_wt_kg"] + wt_g, 2)
            else:
                new_r = {
                    "mark": mk,
                    "role": str(ge.get("role") or ""),
                    "desc": str(ge.get("desc") or mk),
                    "dia_mm": float(ge.get("dia_mm") or 0.0),
                    "shape": str(ge.get("shape") or ""),
                    "steel_class": s_cls,
                    "zone_tag": str(ge.get("zone_tag") or ""),
                    "gap_label": str(ge.get("gap_label") or ""),
                    "nos": cnt_g,
                    "cut_length_m": cut_len_g,
                    "unit_wt_kg_m": uwt_g,
                    "total_wt_kg": round(wt_g, 2),
                    "dxf_layer": layer,
                }
                comp_rows.append(new_r)
                row_by_key[r_key] = new_r

            polys = ge.get("polylines_3d_mm") or []
            for p_idx, poly in enumerate(polys):
                mapped = map_poly_fn(ge, poly) if map_poly_fn is not None else [map_pt_fn(pt[0], pt[1], pt[2]) for pt in poly]
                rec_prev = (p_idx % 2 == 0) if len(polys) > 22 else True
                sc.add_rebar_polyline3d(mapped, layer=layer, record_preview=rec_prev)

    # 1. SUPERSTRUCTURE CAGES (per span)
    if btype == "boxb":
        bc = ctx.box_culvert_mm or {}
        n_cells = max(1, int(round(bc.get("n_cells", ctx.n_spans or 2))))
        tw = float(bc.get("tw_mm", 400.0))
        Hc = float(bc.get("Hc_mm", 3500.0))
        cell_w = max(1500.0, (ctx.total_len_mm - (n_cells + 1) * tw) / float(n_cells))
        x_mid = 0.5 * ctx.total_len_mm
        z_bot_b = float(geom_meta.get("z_box_bot", z_soffit))
        _emit_component(
            "box_2cell",
            {"nCells": n_cells, "cellW": cell_w, "cellH": Hc, "wallT": tw, "barrel": W},
            lambda xm, ym, zm: (x_mid + xm + ym * skew_tan, ym, z_bot_b + zm),
            bucket_key="super",
        )
        return {
            "templates_used": used_templates,
            "total_rebar_kg": round(sc.total_hysd_kg, 1),
            "total_pt_strand_kg": round(sc.total_pt_kg, 1),
            "bbs_by_component": sc.bbs_by_component,
        }

    cb_w_mm = max(350.0, float(ctx.barrier_w_mm or 450.0))
    cb_h_mm = max(750.0, float(ctx.barrier_h_mm or 900.0))
    cw_mm = float(getattr(ctx, "carriageway_mm", 0.0) or max(4000.0, W - 2.0 * cb_w_mm))
    camber_drop_mm = round(0.025 * 0.5 * cw_mm, 1)
    z_deck_bot = float(geom_meta["z_frl"]) - float(ctx.wc_thk_mm) - ds

    spans_meta_r = geom_meta.get("spans_meta") if isinstance(geom_meta.get("spans_meta"), list) else []

    for si_r, (xs0, xs1) in enumerate(geom_meta["spans_geom"]):
        sm_r = spans_meta_r[si_r] if (si_r < len(spans_meta_r) and isinstance(spans_meta_r[si_r], dict)) else {}
        btype_r = str(sm_r.get("btype") or btype).strip().lower()
        ds_r = float(sm_r.get("ds_mm") or ds)
        D_sup_r = float(sm_r.get("D_sup_mm") or D_sup)
        z_soffit_r = float(sm_r.get("z_soffit") if sm_r.get("z_soffit") is not None else z_soffit)
        z_deck_bot_r = float(geom_meta["z_frl"]) - float(ctx.wc_thk_mm) - ds_r
        x_mid = 0.5 * (xs0 + xs1)
        L_sp = max(2000.0, xs1 - xs0 - 100.0)
        if btype_r == "slab":
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": D_sup_r, "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zsr=z_soffit_r: (xmc + ym + xm * skew_tan, xm, zsr + zm),
                bucket_key="deck",
            )
        elif btype_r in ("box", "extra"):
            pb = ctx.psc_box_mm or {}
            _emit_component(
                "psc_box_1cell",
                {
                    "deckW": W,
                    "boxD": D_sup_r,
                    "botW": max(W * 0.44, float(pb.get("w_bot_box_mm", W - 3800.0))),
                    "webT": max(320.0, float(pb.get("web_thk_mm", 400.0))),
                    "topT": max(240.0, float(pb.get("top_slab_mm", ds_r))),
                    "botT": max(220.0, float(pb.get("bot_slab_mm", 260.0))),
                    "span": L_sp,
                },
                lambda xm, ym, zm, xmc=x_mid, zsr=z_soffit_r: (xmc + ym + xm * skew_tan, xm, zsr + zm),
                bucket_key="super",
                group_filter=(lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() not in ("deck_slab", "box_top_slab", "crash_barrier")) if explicit_deck_override else None,
            )
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds_r), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot_r: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=32,
                group_filter=None if explicit_deck_override else (lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() == "crash_barrier" or str(sg_i.get("mark") or "").upper().startswith("CB")),
                girder_deck_slab_mode=True,
            )
        elif btype_r == "psci":
            _emit_component(
                "psci_girder",
                {
                    "deckW": W,
                    "girderD": D_sup_r,
                    "webB": float(ctx.web_thk_mm or 280.0),
                    "bulbW": float(ctx.bulb_w_mm or 650.0),
                    "slabT": ds_r,
                    "span": L_sp,
                    "nGirders": int(ctx.n_girders or 4),
                    "girderYmm": list(ctx.girder_y_mm or []),
                },
                lambda xm, ym, zm, xmc=x_mid, zsr=z_soffit_r: (xmc + ym + xm * skew_tan, xm, zsr + zm),
                bucket_key="super",
            )
            # Cast-in-Situ Deck Slab (Consultant S07 SL-06 default for PSC) + Crash Barrier (`CB1` + `CB2`)
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds_r), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot_r: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=36,
                girder_deck_slab_mode=True,
                default_template_id_override="SL-06",
                template_slot_key="solid_slab",
            )
        elif btype_r == "tbeam":
            _emit_component(
                "tbeam_3g",
                {
                    "deckW": W,
                    "girderD": D_sup_r,
                    "webB": float(ctx.web_thk_mm or 400.0),
                    "slabT": ds_r,
                    "span": L_sp,
                    "nGirders": int(ctx.n_girders or 3),
                    "girderYmm": list(ctx.girder_y_mm or []),
                },
                lambda xm, ym, zm, xmc=x_mid, zsr=z_soffit_r: (xmc + ym + xm * skew_tan, xm, zsr + zm),
                bucket_key="super",
                group_filter=(lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() not in ("deck_slab", "crash_barrier")) if explicit_deck_override else None,
            )
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds_r), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot_r: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=32,
                group_filter=None if explicit_deck_override else (lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() == "crash_barrier" or str(sg_i.get("mark") or "").upper().startswith("CB")),
                girder_deck_slab_mode=True,
            )
        elif btype_r != "susp":
            # Steel Composite / Truss / Arch / Cable-Stayed RCC Deck Slab + Crash Barriers
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds_r), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot_r: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=36,
                girder_deck_slab_mode=True,
                # Steel plate / box girder decks span transversely between girders: transverse-main SL-06 by default.
                default_template_id_override="SL-06" if btype_r in ("splate", "sbox") else None,
            )

        # End & Intermediate Cross-Girders / Diaphragms on `psci` and `tbeam`
        if btype_r in ("psci", "tbeam") and ctx.girder_y_mm and len(ctx.girder_y_mm) >= 2:
            y_min_g = float(min(ctx.girder_y_mm))
            y_max_g = float(max(ctx.girder_y_mm))
            y_mid_g = 0.5 * (y_min_g + y_max_g)
            cg_l_mm = max(1800.0, y_max_g - y_min_g)
            h_xg_mm = max(500.0, D_sup_r - ds_r - 140.0)
            z_bot_xg = z_deck_bot_r - h_xg_mm
            brg_off = 750.0 if L_sp >= 25000.0 else 500.0
            x_brg0 = xs0 + brg_off
            x_brg1 = xs1 - brg_off
            xg_stations: list[tuple[float, bool]] = [(x_brg0, True), (x_brg1, True)]
            n_int_d = int(getattr(ctx, "n_int_diaph", 0) or (1 if L_sp >= 28000.0 else 0))
            for d_i in range(1, n_int_d + 1):
                xg_stations.append((x_brg0 + (x_brg1 - x_brg0) * d_i / float(n_int_d + 1), False))
            for xd, is_end in xg_stations:
                bw_xg = (400.0 if btype_r == "psci" else 350.0) if is_end else (300.0 if btype_r == "psci" else 280.0)
                _emit_component(
                    "cross_girder",
                    {"cgL": cg_l_mm, "cgW": bw_xg, "cgB": bw_xg, "cgD": h_xg_mm},
                    lambda xm, ym, zm, xdc=xd, ymc=y_mid_g, zbx=z_bot_xg: (xdc + ym + (ymc + xm) * skew_tan, ymc + xm, zbx + zm),
                    bucket_key="super",
                    max_draw_per_group=20,
                    default_template_id_override=("CG-01" if is_end else "CG-03") if btype_r == "psci" else None,
                    template_slot_key=("cross_girder" if is_end else "cross_girder_int") if btype_r == "psci" else "cross_girder",
                )

    # 2. PIER CAPS, PIER SHAFTS & PIER FOUNDATIONS (F-10, F-20, F-22, F-23, F-24)
    shp_r = geom_meta.get("component_shapes") if isinstance(geom_meta.get("component_shapes"), dict) else {}
    f_prof_r = str(shp_r.get("footing_profile") or "sloped").lower()
    edge_ratio_r = max(0.35, min(0.80, float(shp_r.get("footing_edge_ratio") or 0.50)))
    collar_r = float(shp_r.get("footing_collar_mm") or 220.0)
    sec_skew_r = math.sqrt(1.0 + skew_tan * skew_tan)

    def _embed_starter_poly(
        ge: dict[str, Any],
        poly: list[Any],
        embed_mm: float,
        max_drop_mm: float,
        cov_mm: float = 60.0,
    ) -> list[tuple[float, float, float]]:
        """F-10: Extend vertical main bars downward into foundation cap (or clamp if spray engine already did)."""
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in poly]
        if len(pts) < 2 or embed_mm <= 0.0:
            return pts
        rl = str(ge.get("role") or "").lower()
        spec_g = ge.get("spray_spec") or {}
        sd_g = str(((spec_g.get("bar_line") or {}).get("sub_domain")) or spec_g.get("sub_domain") or "").lower()
        if rl not in ("main", "curtailed") or (sd_g and sd_g != "full"):
            return pts
        zs = [p[2] for p in pts]
        min_z, max_z = min(zs), max(zs)
        if max_z - min_z < 400.0:
            return pts
        drop_c = max(150.0, min(embed_mm, max_drop_mm))
        if min_z < -10.0:
            return [(px, py, max(-max_drop_mm, pz)) for px, py, pz in pts]
        if min_z <= cov_mm + 45.0:
            return [(px, py, -drop_c if pz <= cov_mm + 45.0 else pz) for px, py, pz in pts]
        return pts

    def _map_open_footing_poly(
        ge: dict[str, Any],
        poly: list[Any],
        cx_fnd: float,
        sgn_u: float,
        is_sloped_abut: bool,
        cap_w: float,
        cap_l: float,
        cap_h: float,
        z_fbot: float,
        sx_c: float,
        stem_hx: float,
        stem_hy: float,
        is_abut: bool,
        cov_mm: float = 75.0,
    ) -> list[tuple[float, float, float]]:
        """F-22: Mirror abutment sloped raft by sgn_b, align starters on stem, and clip top bars inside 4-way frustum!"""
        rl = str(ge.get("role") or "").lower()
        spec_g = ge.get("spray_spec") or {}
        sd_g = str(((spec_g.get("bar_line") or {}).get("sub_domain")) or spec_g.get("sub_domain") or ge.get("sub_domain") or "").lower()
        desc_g = str(ge.get("desc") or "").lower()
        mark_g = str(ge.get("mark") or "").lower()
        is_starter_grp = (
            rl in ("starter", "ped_tie")
            or sd_g in ("starter_zone", "footing_ped")
            or bool(
                re.search(
                    r"\b(?:starter|dowel|ped|pedestal|stem_starter)\b|starter|dowel|pedestal|ped_tie|footing_ped|stem_starter",
                    f"{desc_g} {rl} {mark_g} {sd_g}",
                )
            )
        )
        is_slab_shear = is_sloped_abut and rl == "ped_tie" and ("shear" in desc_g or "mat-tie" in desc_g)
        is_true_starter = is_starter_grp and not is_slab_shear

        x0_f, x1_f = cx_fnd - 0.5 * cap_w, cx_fnd + 0.5 * cap_w
        y0_f, y1_f = -0.5 * cap_l, +0.5 * cap_l
        z_ftop = z_fbot + cap_h
        z_sh = z_fbot + max(350.0, cap_h * edge_ratio_r)
        tx0 = max(x0_f + 120.0, min(x1_f - 240.0, sx_c - stem_hx - collar_r))
        tx1 = min(x1_f - 120.0, max(tx0 + 240.0, sx_c + stem_hx + collar_r))
        if is_abut:
            end_in = min(350.0, max(0.0, (0.5 * cap_l - stem_hy) * 0.85))
            ty0, ty1 = y0_f + end_in, y1_f - end_in
        else:
            py_h = min(0.5 * cap_l - 150.0, max(550.0, stem_hy + collar_r))
            ty0, ty1 = -py_h, +py_h

        def _max_z_at(xv: float, yv: float) -> float:
            if f_prof_r == "flat":
                return z_ftop - cov_mm
            if f_prof_r == "stepped":
                sx0_st = max(x0_f + 150.0, min(x1_f - 300.0, sx_c - stem_hx - 550.0))
                sx1_st = min(x1_f - 150.0, max(sx0_st + 300.0, sx_c + stem_hx + 550.0))
                py_st = (0.5 * cap_l - 200.0) if is_abut else min(0.5 * cap_l - 200.0, max(700.0, stem_hy + 450.0))
                in_top = (sx0_st <= xv <= sx1_st) and (-py_st <= yv <= py_st)
                return (z_ftop if in_top else z_sh) - cov_mm
            fx = 0.0
            if xv < tx0:
                fx = min(1.0, (tx0 - xv) / max(10.0, tx0 - x0_f))
            elif xv > tx1:
                fx = min(1.0, (xv - tx1) / max(10.0, x1_f - tx1))
            fy = 0.0
            if yv < ty0:
                fy = min(1.0, (ty0 - yv) / max(10.0, ty0 - y0_f))
            elif yv > ty1:
                fy = min(1.0, (yv - ty1) / max(10.0, y1_f - ty1))
            z_roof = z_ftop - max(fx, fy) * (z_ftop - z_sh)
            return max(z_fbot + cov_mm + 20.0, z_roof - cov_mm)

        raw_unskew: list[tuple[float, float, float]] = []
        for pt in poly:
            xm, ym, zm = float(pt[0]), float(pt[1]), float(pt[2])
            if is_true_starter and not is_sloped_abut:
                ux = sx_c + sgn_u * xm
            else:
                ux = cx_fnd + sgn_u * xm
            raw_unskew.append((ux, ym, z_fbot + zm))

        if (not is_true_starter) and f_prof_r != "flat" and len(raw_unskew) >= 2:
            dens: list[tuple[float, float, float]] = []
            z_edge_bar = z_sh - cov_mm
            for idx_p, pA in enumerate(raw_unskew):
                dens.append((pA[0], pA[1], min(pA[2], _max_z_at(pA[0], pA[1]))))
                if idx_p + 1 < len(raw_unskew):
                    pB = raw_unskew[idx_p + 1]
                    dx_s = pB[0] - pA[0]
                    dy_s = pB[1] - pA[1]
                    if max(pA[2], pB[2]) > z_edge_bar - 20.0:
                        t_cuts: list[float] = []
                        if abs(dx_s) > 150.0:
                            for xc in (tx0, tx1):
                                tc = (xc - pA[0]) / dx_s
                                if 0.02 < tc < 0.98:
                                    t_cuts.append(tc)
                        if abs(dy_s) > 150.0:
                            for yc in (ty0, ty1):
                                tc = (yc - pA[1]) / dy_s
                                if 0.02 < tc < 0.98:
                                    t_cuts.append(tc)
                        for tc in sorted(t_cuts):
                            xx = pA[0] + tc * dx_s
                            yy = pA[1] + tc * dy_s
                            zz = pA[2] + tc * (pB[2] - pA[2])
                            dens.append((xx, yy, min(zz, _max_z_at(xx, yy))))
            raw_unskew = dens

        return [(ux + uy * skew_tan, uy, uz) for ux, uy, uz in raw_unskew]

    def _emit_well_tiebeam_cap_rebar(
        cx_w: float,
        wys_w: list[float],
        wd_w: float,
        stem_hx_w: float,
        stem_hy_w: float,
        z_fbot_w: float,
        z_ftop_w: float,
        slot_key_w: str,
    ) -> None:
        """F-23: Emit tie-beam well cap longitudinal main bars (WT1) + closed shear stirrups (WT2) for twin/multi-wells!"""
        if not rebar_filters.get("found", True) or len(wys_w) < 2:
            return
        well_span_y = max(abs(y) for y in wys_w) * 2.0 + wd_w + 400.0
        req_wcap_l = max(well_span_y, 2.0 * stem_hy_w + 700.0)
        wcap_x = max((wd_w + 400.0) * sec_skew_r, 2.0 * stem_hx_w + 1000.0)
        cov_w = 75.0
        hx = max(350.0, 0.5 * wcap_x - cov_w)
        hy = max(800.0, 0.5 * req_wcap_l - cov_w)
        z_b = z_fbot_w + cov_w + 30.0
        z_t = z_ftop_w - cov_w - 30.0
        u_leg = min(max(180.0, (z_ftop_w - z_fbot_w) - 2.0 * cov_w - 120.0), 450.0)

        n_long_per_face = max(6, int(round((2.0 * hx) / 150.0)) + 1)
        n_long_tot = n_long_per_face * 2
        n_long_vis = min(16, max(6, int(round((2.0 * hx) / 380.0)) + 1))
        for iu in range(n_long_vis):
            xp_loc = -hx + (2.0 * hx * iu) / max(1, n_long_vis - 1)
            bot_pts = [
                (cx_w + xp_loc - hy * skew_tan, -hy, z_b + u_leg),
                (cx_w + xp_loc - hy * skew_tan, -hy, z_b),
                (cx_w + xp_loc + hy * skew_tan, +hy, z_b),
                (cx_w + xp_loc + hy * skew_tan, +hy, z_b + u_leg),
            ]
            top_pts = [
                (cx_w + xp_loc - hy * skew_tan, -hy, z_t - u_leg),
                (cx_w + xp_loc - hy * skew_tan, -hy, z_t),
                (cx_w + xp_loc + hy * skew_tan, +hy, z_t),
                (cx_w + xp_loc + hy * skew_tan, +hy, z_t - u_leg),
            ]
            sc.add_rebar_polyline3d(bot_pts, layer="REBAR_FOUNDATION", record_preview=(iu % 2 == 0))
            sc.add_rebar_polyline3d(top_pts, layer="REBAR_FOUNDATION", record_preview=(iu % 2 == 0))

        n_stir_tot = max(8, int(round((2.0 * hy) / 175.0)) + 1)
        n_stir_vis = min(22, max(8, int(round((2.0 * hy) / 550.0)) + 1))
        for iv in range(n_stir_vis):
            yv = (-hy + 150.0) + ((2.0 * hy - 300.0) * iv) / max(1, n_stir_vis - 1)
            x_sh = cx_w + yv * skew_tan
            stir_pts = [
                (x_sh - hx, yv, z_b),
                (x_sh + hx, yv, z_b),
                (x_sh + hx, yv, z_t),
                (x_sh - hx, yv, z_t),
                (x_sh - hx, yv, z_b),
            ]
            sc.add_rebar_polyline3d(stir_pts, layer="REBAR_FOUNDATION", record_preview=(iv % 2 == 0))

        cut_long_m = round((2.0 * hy * sec_skew_r + 2.0 * u_leg) / 1000.0, 3)
        uwt_28 = round((28.0 * 28.0) / 162.162, 3)
        wt_long = round(n_long_tot * cut_long_m * uwt_28, 2)

        cut_stir_m = round((2.0 * (2.0 * hx + max(200.0, z_t - z_b)) + 320.0) / 1000.0, 3)
        uwt_16 = round((16.0 * 16.0) / 162.162, 3)
        wt_stir = round(n_stir_tot * cut_stir_m * uwt_16, 2)

        sc.total_hysd_kg += wt_long + wt_stir
        sc.total_rebar_kg += wt_long + wt_stir
        comp_rows_w = sc.bbs_by_component.setdefault(slot_key_w, [])
        for mk_w, rl_w, desc_w, dia_w, shp_w, gap_w, nos_w, cl_w, uw_w, wt_w in (
            ("WT1", "main", "Twin-Well Tie-Beam Cap Top & Bottom Longitudinal Main U-Bars (T28 @ 150 c/c)", 28.0, "21 (U-Bar)", "150 c/c", n_long_tot, cut_long_m, uwt_28, wt_long),
            ("WT2", "tie", "Twin-Well Tie-Beam Cap Closed Shear Stirrups (T16 @ 175 c/c)", 16.0, "51 (135° Tie)", "175 c/c", n_stir_tot, cut_stir_m, uwt_16, wt_stir),
        ):
            existing = next((r for r in comp_rows_w if r["mark"] == mk_w and abs(float(r.get("cut_length_m", 0.0)) - cl_w) < 0.002), None)
            if existing is not None:
                existing["nos"] += nos_w
                existing["total_wt_kg"] = round(existing["total_wt_kg"] + wt_w, 2)
            else:
                comp_rows_w.append({
                    "mark": mk_w,
                    "role": rl_w,
                    "desc": desc_w,
                    "dia_mm": dia_w,
                    "shape": shp_w,
                    "steel_class": "UNTENSIONED_HYSD",
                    "zone_tag": "FOUNDATION",
                    "gap_label": gap_w,
                    "nos": nos_w,
                    "cut_length_m": cl_w,
                    "unit_wt_kg_m": uw_w,
                    "total_wt_kg": wt_w,
                    "dxf_layer": "REBAR_FOUNDATION",
                })

    cap_w_p = float(ctx.pier_cap_w_long_mm or 2100.0)
    cap_l_p = float(ctx.pier_cap_l_trans_mm or (W - 600.0))
    cap_h_p = float(ctx.pier_cap_h_mm or 1350.0)
    fnd_kind_p = str(ctx.pier_found_kind or "pile").lower()

    for pr in geom_meta["piers_geom"]:
        xp = float(pr["xp"])
        z_pfnd_top = float(pr["z_pfnd_top"])
        z_cap_bot = float(pr["z_cap_bot"])
        h_shaft = max(1200.0, z_cap_bot - z_pfnd_top)
        f_w = float(pr.get("fnd_w") or ctx.pier_cap_fnd_w_mm or 4200.0)
        f_l = float(pr.get("fnd_l") or ctx.pier_cap_fnd_l_mm or cap_l_p)
        f_h = float(pr.get("fnd_h") or ctx.pier_cap_fnd_h_mm or 1500.0)
        z_fbot = z_pfnd_top - f_h
        p_starter_embed = round(max(250.0, min(f_h - 150.0, 900.0)))
        p_max_drop = max(200.0, f_h - 100.0)

        # Pier Cap cage (K-249: forward stepped-seat transition cap parameters when present)
        _ped_h_def_r = float(ctx.ped_thk_mm or 350.0)
        _emit_component(
            "pier_cap",
            {
                "capL": cap_l_p,
                "capW": cap_w_p,
                "capD": cap_h_p,
                "capStepH": float(pr.get("cap_step_mm") or 0.0),
                "stepSide": str(pr.get("step_side") or "left"),
                "pedHL": float(pr.get("ped_h_left_mm") or _ped_h_def_r),
                "pedHR": float(pr.get("ped_h_right_mm") or _ped_h_def_r),
            },
            lambda xm, ym, zm, xpc=xp, zcb=z_cap_bot: (xpc + ym + xm * skew_tan, xm, zcb + zm),
            bucket_key="pier",
        )
        # Pier Shaft cage (F-10 cold-joint starter embed + F-20 un-sheared circular columns under skew!)
        if pr["is_wall"]:
            _emit_component(
                "pier_rect",
                {"bx": float(ctx.pier_wall_w_mm or cap_l_p * 0.80), "by": float(ctx.pier_wall_t_mm or 1200.0), "hz": h_shaft, "starterEmbedMm": p_starter_embed},
                lambda xm, ym, zm, xpc=xp, zpb=z_pfnd_top: (xpc + ym + xm * skew_tan, xm, zpb + zm),
                bucket_key="pier",
                map_poly_fn=lambda ge, poly, xpc=xp, zpb=z_pfnd_top, emb=p_starter_embed, mdr=p_max_drop: [
                    (xpc + py + px * skew_tan, px, zpb + pz)
                    for px, py, pz in _embed_starter_poly(ge, poly, emb, mdr, 50.0)
                ],
            )
        else:
            col_ys = list(ctx.pier_col_y_mm) if ctx.pier_col_y_mm else ([-2200.0, 2200.0] if ctx.pier_n_cols >= 2 else [0.0])

            def _map_pier_circ_poly(ge, poly, xpc=xp, zpb=z_pfnd_top, cys=col_ys, emb=p_starter_embed, mdr=p_max_drop):
                pts_e = _embed_starter_poly(ge, poly, emb, mdr, 50.0)
                if not pts_e:
                    return []
                mean_xm = sum(p[0] for p in pts_e) / len(pts_e)
                yc = min(cys, key=lambda c: abs(mean_xm - c))
                cx_col_skew = xpc + yc * skew_tan
                # F-20: Exact vertical circular column cage (skew ONLY column center, NEVER shear local radius!)
                return [(cx_col_skew + py, px, zpb + pz) for px, py, pz in pts_e]

            _emit_component(
                "pier_circ",
                {"dia": float(ctx.pier_col_dia_mm or 1200.0), "hz": h_shaft, "colYmm": col_ys, "starterEmbedMm": p_starter_embed},
                lambda xm, ym, zm, xpc=xp, zpb=z_pfnd_top: (xpc + ym, xm, zpb + zm),
                bucket_key="pier",
                map_poly_fn=_map_pier_circ_poly,
            )
        # Pier Foundation cage (K-236 + F-20/F-22/F-23/F-24)
        p_stem_hx = float(pr.get("stem_half_x") or (0.5 * float(ctx.pier_wall_t_mm or ctx.pier_col_dia_mm or 1200.0)))
        p_stem_hy = float(pr.get("stem_half_y") or 3500.0)
        if "well" in fnd_kind_p:
            wd = max(3500.0, float(ctx.well_outer_d_mm or 6000.0))
            wi_p = float(getattr(ctx, "well_inner_d_mm", 0.0) or 0.0)
            stein_t_p = round(max(350.0, 0.5 * (wd - wi_p))) if (500.0 < wi_p < wd - 500.0) else round(max(350.0, wd * 0.16))
            wh = float(pr.get("w_len_mm") or ctx.pier_well_len_mm or ctx.pier_pile_len_mm or 12000.0)
            nw_p = max(1, int(getattr(ctx, "pier_n_wells", 1) or 1))
            if nw_p == 1:
                wys_p = [0.0]
            else:
                t_sp = max(f_l - wd, 2.0 * p_stem_hy - 0.4 * wd, (nw_p - 1) * (wd + 1000.0))
                sp_tot = min(t_sp, max((nw_p - 1) * (wd + 600.0), f_l - 0.5 * wd))
                wys_p = [-0.5 * sp_tot + i * (sp_tot / (nw_p - 1)) for i in range(nw_p)]
            for wy_p in wys_p:
                # F-20: Skew ONLY the well cylinder center (xpc + wy0 * skew_tan, wy0), keep local (xm, ym) UN-SHEARED!
                _emit_component(
                    "well_caisson",
                    {"wellDia": wd, "steinT": stein_t_p, "wellH": wh, "capD": f_h},
                    lambda xm, ym, zm, xpc=xp, wy0=wy_p, zb=(z_fbot - wh): (xpc + wy0 * skew_tan + xm, wy0 + ym, zb + zm),
                    bucket_key="found",
                    max_draw_per_group=26,
                    template_slot_key="pier_well_caisson",
                )
            if len(wys_p) >= 2:
                _emit_well_tiebeam_cap_rebar(xp, wys_p, wd, p_stem_hx, p_stem_hy, z_fbot, z_pfnd_top, "pier_well_caisson")
        elif "open" in fnd_kind_p or "raft" in fnd_kind_p:
            p_edge_d = f_h if f_prof_r == "flat" else max(350.0, round(f_h * edge_ratio_r, 1))
            of_p_pier = {
                "ftX": f_w,
                "ftY": f_l,
                "ftD": f_h,
                "isSlopedRaft": False,
                "footing_profile": f_prof_r,
                "edgeD": p_edge_d,
                "toeL": max(200.0, round(0.5 * f_w - p_stem_hx, 1)),
                "stemT": round(2.0 * p_stem_hx, 1),
                "pedW": round(2.0 * p_stem_hx, 1),
                "hasPedestal": False,
            }
            _emit_component(
                "open_footing",
                of_p_pier,
                lambda xm, ym, zm, xpc=xp, zb=z_fbot: (xpc + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=28,
                default_template_id_override="OF-02",
                template_slot_key="pier_open_footing",
                group_filter=lambda sg_i: str(sg_i.get("role") or "").lower() != "ped_tie" and str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() != "footing_ped",
                map_poly_fn=lambda ge, poly, xpc=xp, fw=f_w, fl=f_l, fh=f_h, zb=z_fbot, shx=p_stem_hx, shy=p_stem_hy: _map_open_footing_poly(
                    ge, poly, xpc, 1.0, False, fw, fl, fh, zb, xpc, shx, shy, False, 75.0
                ),
            )
        else:
            p_dia = float(ctx.pier_pile_dia_mm or 1200.0)
            p_len = float(pr.get("p_len_mm") or ctx.pier_pile_len_mm or 14000.0)
            nx = max(1, int(ctx.pier_pile_n_long or 2))
            ny = max(1, int(ctx.pier_pile_n_trans or 3))
            ovh_min_r = max(150.0, float(getattr(ctx, "pile_overhang_mm", 150.0) or 150.0))
            edge_d = float(math.ceil((0.5 * p_dia + ovh_min_r) / 50.0) * 50.0)
            min_edge_tot_p = p_dia + 2.0 * ovh_min_r
            pl_mm = float(getattr(ctx, "pier_pile_pitch_long_mm", 0.0) or 0.0)
            pt_mm = float(getattr(ctx, "pier_pile_pitch_trans_mm", 0.0) or 0.0)
            max_safe_px = max(0.0, f_w - min_edge_tot_p)
            max_safe_py = max(0.0, f_l - min_edge_tot_p)
            max_span_px = max(0.0, f_w - 2.0 * min(edge_d, 0.35 * f_w))
            max_span_py = max(0.0, f_l - 2.0 * min(edge_d, 0.35 * f_l))
            px_s = ((nx - 1) * pl_mm) if (nx > 1 and pl_mm > 100.0 and (nx - 1) * pl_mm <= max_safe_px + 1e-6) else (min(max_span_px, max_safe_px) if max_safe_px > 0.0 else max_span_px)
            py_s = ((ny - 1) * pt_mm) if (ny > 1 and pt_mm > 100.0 and (ny - 1) * pt_mm <= max_safe_py + 1e-6) else (min(max_span_py, max_safe_py) if max_safe_py > 0.0 else max_span_py)
            xs_p = [0.0] if nx == 1 else [-0.5 * px_s + i * (px_s / (nx - 1)) for i in range(nx)]
            ys_p = [0.0] if ny == 1 else [-0.5 * py_s + j * (py_s / (ny - 1)) for j in range(ny)]
            p_centers = [[dxp, dyp] for dxp in xs_p for dyp in ys_p]

            def _map_pile_cap_poly(ge, poly, xpc=xp, zb=z_fbot, pcs=p_centers):
                spec_g = ge.get("spray_spec") or {}
                sd_g = str(((spec_g.get("bar_line") or {}).get("sub_domain")) or spec_g.get("sub_domain") or "").lower()
                if sd_g.startswith("pile") and pcs and poly:
                    # F-20: Circular pile shaft/spiral cages -> skew ONLY pile center, keep radial offsets UN-SHEARED!
                    mx = sum(float(p[0]) for p in poly) / len(poly)
                    my = sum(float(p[1]) for p in poly) / len(poly)
                    cx_p, cy_p = min(pcs, key=lambda c: (mx - c[0]) ** 2 + (my - c[1]) ** 2)
                    px_center_skew = xpc + cx_p + cy_p * skew_tan
                    return [(px_center_skew + (float(p[0]) - cx_p), cy_p + (float(p[1]) - cy_p), zb + float(p[2])) for p in poly]
                return [(xpc + float(p[0]) + float(p[1]) * skew_tan, float(p[1]), zb + float(p[2])) for p in poly]

            _emit_component(
                "pile_cap",
                {"pcX": f_w, "pcY": f_l, "pcD": f_h, "pileDia": p_dia, "pileLen": p_len, "nPiles": len(p_centers), "pileCentersMm": p_centers},
                lambda xm, ym, zm, xpc=xp, zb=z_fbot: (xpc + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=26,
                template_slot_key="pier_pile_cap",
                map_poly_fn=_map_pile_cap_poly,
            )

    # 3. ABUTMENTS & ABUTMENT FOUNDATIONS (A1 & A2 — F-10, F-20, F-21, F-22, F-23, F-24)
    fnd_kind_a = str(ctx.abut_found_kind or "pile").lower()
    ww_type_r = str(shp_r.get("wing_wall_type") or "return_parallel").lower()
    abut_fnd_comp_key = "abut_foundation" if (
        (isinstance(payload_rebar_templates, dict) and payload_rebar_templates.get("abut_foundation"))
        or (isinstance(user_tpl_cfg, dict) and user_tpl_cfg.get("abut_foundation"))
    ) else "foundation"

    for ab in geom_meta["abuts_geom"]:
        xa = float(ab["xa"])
        sgn_b = float(ab["sgn_back"])
        z_af_top = float(ab["z_afnd_top"])
        z_ab_cbot = float(ab["z_ab_cap_bot"])
        h_ab = max(1800.0, z_ab_cbot - z_af_top)
        ab_t_cur = float(ab.get("ab_t") or ctx.abut_stem_t_mm or 1000.0)
        ab_cap_h_cur = float(ab.get("ab_cap_h") or ctx.abut_cap_h_mm or (600.0 if btype == "psci" else 900.0))
        ab_cap_f_cur = float(ab.get("ab_cap_f") or (0.5 * ab_t_cur + 200.0))
        ab_cap_b_cur = float(ab.get("ab_cap_b") or ctx.abut_cap_back_proj_mm or (0.5 * ab_t_cur + 650.0))
        dw_t_cur = float(ab.get("dw_t") or ctx.dirt_wall_t_mm or 350.0)
        dw_h_cur = float(ab.get("dw_h") or max(1400.0, min(3200.0, D_sup + 200.0)))
        rw_len_cur = float(ab.get("rw_len") or 3800.0)
        rw_t_cur = float(ab.get("rw_t") or 450.0)
        rw_t_bot_cur = float(ab.get("rw_t_bot") or 720.0)
        af_w = float(ab.get("ab_fnd_w") or ctx.abut_cap_fnd_w_mm or 3600.0)
        af_l = float(ab.get("ab_fnd_l") or ctx.abut_cap_fnd_l_mm or W)
        af_h = float(ab.get("ab_fnd_h") or ctx.abut_cap_fnd_h_mm or 1200.0)
        z_af_bot = z_af_top - af_h
        fnd_u_off_cur = float(ab.get("fnd_u_off", 0.0))
        ab_fnd_cx = xa + fnd_u_off_cur
        ab_starter_embed = round(max(250.0, min(af_h - 150.0, 900.0)))
        ab_max_drop = max(200.0, af_h - 100.0)

        corb_b_mm = max(100.0, ab_cap_b_cur - 0.5 * ab_t_cur)
        ab_p_emit = {
            "abL": W,
            "abH": h_ab,
            "abT": ab_t_cur,
            "capH": ab_cap_h_cur,
            "frontProj": max(50.0, ab_cap_f_cur - 0.5 * ab_t_cur),
            "corbB": corb_b_mm,
            "dirtWallT": dw_t_cur,
            "dirtWallH": dw_h_cur,
            "returnWallL": max(1000.0, corb_b_mm + rw_len_cur),
            "rwTopT": rw_t_cur,
            "rwBotT": rw_t_bot_cur,
            "capProfile": str(shp_r.get("abut_cap_profile") or "curved"),
            "starterEmbedMm": ab_starter_embed,
        }
        if btype == "psci":
            ab_p_emit["hasSub01Details"] = True

        # F-21: `x = xac - sb * xm + ym * skew_tan` so -X (Dirt Wall & Return Walls) sits 100% on BACKFILL side on BOTH A1 & A2!
        _emit_component(
            "abutment",
            ab_p_emit,
            lambda xm, ym, zm, xac=xa, sb=sgn_b, z0a=z_af_top: (xac - sb * xm + ym * skew_tan, ym, z0a + zm),
            bucket_key="abut",
            max_draw_per_group=28,
            group_filter=(lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() != "return_wall") if ww_type_r != "return_parallel" else None,
            map_poly_fn=lambda ge, poly, xac=xa, sb=sgn_b, z0a=z_af_top, emb=ab_starter_embed, mdr=ab_max_drop: [
                (xac - sb * px + py * skew_tan, py, z0a + pz)
                for px, py, pz in _embed_starter_poly(ge, poly, emb, mdr, 60.0)
            ],
        )

        if "well" in fnd_kind_a:
            awd = max(3500.0, float(getattr(ctx, "abut_well_outer_d_mm", 0.0) or ctx.well_outer_d_mm or 6000.0))
            wi_a = float(getattr(ctx, "abut_well_inner_d_mm", 0.0) or getattr(ctx, "well_inner_d_mm", 0.0) or 0.0)
            stein_t_a = round(max(350.0, 0.5 * (awd - wi_a))) if (500.0 < wi_a < awd - 500.0) else round(max(350.0, awd * 0.16))
            awh = float(ab.get("w_len_mm") or getattr(ctx, "abut_well_len_mm", 0.0) or ctx.abut_pile_len_mm or 12000.0)
            nw_a = max(1, int(getattr(ctx, "abut_n_wells", 1) or 1))
            shy_a = float(ab.get("stem_half_y") or (0.5 * W))
            if nw_a == 1:
                wys_a = [0.0]
            else:
                t_sp = max(af_l - awd, 2.0 * shy_a - 0.4 * awd, (nw_a - 1) * (awd + 1000.0))
                sp_tot = min(t_sp, max((nw_a - 1) * (awd + 600.0), af_l - 0.5 * awd))
                wys_a = [-0.5 * sp_tot + i * (sp_tot / (nw_a - 1)) for i in range(nw_a)]
            for wy_a in wys_a:
                # F-20: Skew ONLY the well cylinder center, keep local (xm, ym) UN-SHEARED!
                _emit_component(
                    "well_caisson",
                    {"wellDia": awd, "steinT": stein_t_a, "wellH": awh, "capD": af_h},
                    lambda xm, ym, zm, xac=ab_fnd_cx, wy0=wy_a, zb=(z_af_bot - awh): (xac + wy0 * skew_tan + xm, wy0 + ym, zb + zm),
                    bucket_key="found",
                    max_draw_per_group=22,
                    template_slot_key="abut_well_caisson",
                    comp_key_override=abut_fnd_comp_key,
                )
            if len(wys_a) >= 2:
                _emit_well_tiebeam_cap_rebar(ab_fnd_cx, wys_a, awd, 0.5 * ab_t_cur, shy_a, z_af_bot, z_af_top, "abut_well_caisson")
        elif "open" in fnd_kind_a or "raft" in fnd_kind_a:
            # F-22: Pass sloped/flat params for ALL bridge types, use expanded `ab_fnd_w`, flip by `sgn_b`, and clip to frustum!
            is_sloped_ab = (f_prof_r == "sloped")
            ab_edge_d = af_h if f_prof_r == "flat" else max(350.0, round(af_h * edge_ratio_r, 1))
            toe_l_ab = max(200.0, round(0.5 * af_w - abs(fnd_u_off_cur) - 0.5 * ab_t_cur, 1))
            of_p_emit = {
                "ftX": af_w,
                "ftY": af_l,
                "ftD": af_h,
                "isSlopedRaft": is_sloped_ab,
                "footing_profile": f_prof_r,
                "edgeD": ab_edge_d,
                "toeL": toe_l_ab,
                "stemT": ab_t_cur,
                "hasPedestal": False,
            }
            shy_ab = float(ab.get("stem_half_y") or (0.5 * W))
            _emit_component(
                "open_footing",
                of_p_emit,
                lambda xm, ym, zm, xac=ab_fnd_cx, sb=sgn_b, zb=z_af_bot: (xac + sb * xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=24,
                template_slot_key="abut_open_footing",
                comp_key_override=abut_fnd_comp_key,
                map_poly_fn=lambda ge, poly, xac=ab_fnd_cx, sb=sgn_b, is_sl=is_sloped_ab, fw=af_w, fl=af_l, fh=af_h, zb=z_af_bot, xst=xa, shx=(0.5 * ab_t_cur), shy=shy_ab: _map_open_footing_poly(
                    ge, poly, xac, sb, is_sl, fw, fl, fh, zb, xst, shx, shy, True, 75.0
                ),
            )
        elif "pile" in fnd_kind_a:
            ap_dia = float(ctx.abut_pile_dia_mm or 1000.0)
            ap_len = float(ab.get("p_len_mm") or ctx.abut_pile_len_mm or 12000.0)
            nx = max(1, int(ctx.abut_pile_n_long or 2))
            ny = max(1, int(ctx.abut_pile_n_trans or 3))
            ovh_min_a = max(150.0, float(getattr(ctx, "pile_overhang_mm", 150.0) or 150.0))
            edge_a = float(math.ceil((0.5 * ap_dia + ovh_min_a) / 50.0) * 50.0)
            min_edge_tot_a = ap_dia + 2.0 * ovh_min_a
            apl_mm = float(getattr(ctx, "abut_pile_pitch_long_mm", 0.0) or 0.0)
            apt_mm = float(getattr(ctx, "abut_pile_pitch_trans_mm", 0.0) or 0.0)
            max_safe_ax = max(0.0, af_w - min_edge_tot_a)
            max_safe_ay = max(0.0, af_l - min_edge_tot_a)
            max_span_ax = max(0.0, af_w - 2.0 * min(edge_a, 0.35 * af_w))
            max_span_ay = max(0.0, af_l - 2.0 * min(edge_a, 0.35 * af_l))
            px_s = ((nx - 1) * apl_mm) if (nx > 1 and apl_mm > 100.0 and (nx - 1) * apl_mm <= max_safe_ax + 1e-6) else (min(max_span_ax, max_safe_ax) if max_safe_ax > 0.0 else max_span_ax)
            py_s = ((ny - 1) * apt_mm) if (ny > 1 and apt_mm > 100.0 and (ny - 1) * apt_mm <= max_safe_ay + 1e-6) else (min(max_span_ay, max_safe_ay) if max_safe_ay > 0.0 else max_span_ay)
            xs_p = [0.0] if nx == 1 else [-0.5 * px_s + i * (px_s / (nx - 1)) for i in range(nx)]
            ys_p = [0.0] if ny == 1 else [-0.5 * py_s + j * (py_s / (ny - 1)) for j in range(ny)]
            p_centers = [[dxp, dyp] for dxp in xs_p for dyp in ys_p]

            def _map_abut_pile_cap_poly(ge, poly, xac=ab_fnd_cx, zb=z_af_bot, pcs=p_centers):
                spec_g = ge.get("spray_spec") or {}
                sd_g = str(((spec_g.get("bar_line") or {}).get("sub_domain")) or spec_g.get("sub_domain") or "").lower()
                if sd_g.startswith("pile") and pcs and poly:
                    # F-20: Circular pile shaft/spiral cages -> skew ONLY pile center, keep radial offsets UN-SHEARED!
                    mx = sum(float(p[0]) for p in poly) / len(poly)
                    my = sum(float(p[1]) for p in poly) / len(poly)
                    cx_p, cy_p = min(pcs, key=lambda c: (mx - c[0]) ** 2 + (my - c[1]) ** 2)
                    px_center_skew = xac + cx_p + cy_p * skew_tan
                    return [(px_center_skew + (float(p[0]) - cx_p), cy_p + (float(p[1]) - cy_p), zb + float(p[2])) for p in poly]
                return [(xac + float(p[0]) + float(p[1]) * skew_tan, float(p[1]), zb + float(p[2])) for p in poly]

            _emit_component(
                "pile_cap",
                {"pcX": af_w, "pcY": af_l, "pcD": af_h, "pileDia": ap_dia, "pileLen": ap_len, "nPiles": len(p_centers), "pileCentersMm": p_centers},
                lambda xm, ym, zm, xac=ab_fnd_cx, zb=z_af_bot: (xac + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=22,
                template_slot_key="abut_pile_cap",
                comp_key_override=abut_fnd_comp_key,
                map_poly_fn=_map_abut_pile_cap_poly,
            )

    return {
        "templates_used": used_templates,
        "active_component_templates": used_templates_meta,
        "total_rebar_kg": round(sc.total_hysd_kg, 1),
        "total_pt_strand_kg": round(sc.total_pt_kg, 1),
        "bbs_by_component": sc.bbs_by_component,
    }


# =============================================================================
# 5. CRISP 3-PANEL WHITE-BACKGROUND 3D DXF VERIFICATION PREVIEW PNG
# =============================================================================
def _render_3d_dxf_preview_png(
    sc: _SceneCollector,
    ctx: UnifiedBridgeGFCContext,
    png_path: Path,
    dpi: int = 160,
    include_rebar: bool = True,
) -> None:
    fig = plt.figure(figsize=(15.5, 6.2), facecolor="#ffffff")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.55, 1.15, 0.95], wspace=0.14)

    # Convert mm -> m for clean matplotlib axis scaling
    quads_m = [([(p[0] / 1000.0, p[1] / 1000.0, p[2] / 1000.0) for p in q], lyr) for lyr, q in sc.preview_quads]
    rebar_by_color: dict[str, list[list[tuple[float, float, float]]]] = {}
    for lyr, pts in sc.preview_rebar:
        col = PREVIEW_LAYER_COLORS.get(lyr, "#dc2626")
        rebar_by_color.setdefault(col, []).append([(p[0] / 1000.0, p[1] / 1000.0, p[2] / 1000.0) for p in pts])

    # Bounding box
    all_x, all_y, all_z = [], [], []
    for q, _ in quads_m:
        for px, py, pz in q:
            all_x.append(px)
            all_y.append(py)
            all_z.append(pz)
    if not all_x:
        all_x, all_y, all_z = [0.0, 20.0], [-5.0, 5.0], [-10.0, 10.0]
    xmin, xmax = min(all_x), max(all_x)
    ymin, ymax = min(all_y), max(all_y)
    zmin, zmax = min(all_z), max(all_z)

    # Panel 1: 3D Isometric Concrete (+ Multi-Row Rebar Cages if include_rebar)
    ax1 = fig.add_subplot(gs[0, 0], projection="3d", facecolor="#f8fafc")
    poly_verts = [q for q, _ in quads_m]
    if poly_verts:
        face_col = (0.82, 0.87, 0.93, 0.16) if include_rebar else (0.76, 0.83, 0.91, 0.42)
        edge_col = (0.30, 0.38, 0.48, 0.45) if include_rebar else (0.15, 0.25, 0.38, 0.72)
        pc = Poly3DCollection(poly_verts, facecolors=face_col, edgecolors=edge_col, linewidths=0.55 if not include_rebar else 0.45)
        ax1.add_collection3d(pc)
    for col, segs in rebar_by_color.items():
        lc = Line3DCollection(segs, colors=col, linewidths=0.72, alpha=0.88)
        ax1.add_collection3d(lc)
    cx, cy, cz = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax), 0.5 * (zmin + zmax)
    half_r = 0.42 * max(xmax - xmin, ymax - ymin, zmax - zmin, 10.0)
    ax1.set_xlim(cx - half_r, cx + half_r)
    ax1.set_ylim(cy - half_r, cy + half_r)
    ax1.set_zlim(cz - half_r * 0.62, cz + half_r * 0.62)
    ax1.view_init(elev=22, azim=-52)
    ax1.set_axis_off()
    ax1.set_title(
        "1. Pure 3D Bridge DXF — Isometric (X-Ray Concrete + Layered Rebar)" if include_rebar
        else "1. Pure 3D Concrete-Only DXF — Isometric (Lightweight Non-Rebar)",
        fontsize=9.5, fontweight="bold", color="#0f172a", pad=4,
    )

    # Panel 2: Longitudinal Elevation (X-Z)
    ax2 = fig.add_subplot(gs[0, 1], facecolor="#ffffff")
    for q, lyr in quads_m:
        xs = [p[0] for p in q] + [q[0][0]]
        zs = [p[2] for p in q] + [q[0][2]]
        ax2.plot(xs, zs, color="#475569" if not include_rebar else "#64748b", linewidth=0.72 if not include_rebar else 0.55, alpha=0.75 if not include_rebar else 0.55)
    for col, segs in rebar_by_color.items():
        for pts in segs:
            ax2.plot([p[0] for p in pts], [p[2] for p in pts], color=col, linewidth=0.65, alpha=0.85)
    ax2.set_aspect("equal", adjustable="box")
    ax2.set_xlim(xmin - 3.0, xmax + 3.0)
    ax2.set_ylim(zmin - 2.5, zmax + 4.0)
    ax2.grid(True, linestyle=":", alpha=0.35, color="#94a3b8")
    ax2.set_xlabel("Bridge Chainage X (m)", fontsize=8)
    ax2.set_ylabel("Elevation Z (m)", fontsize=8)
    ax2.tick_params(labelsize=7.5)
    ax2.set_title("2. Elevation View (X-Z) — Ready for AutoCAD", fontsize=9.5, fontweight="bold", color="#0f172a")

    # Panel 3: Cross-Section Projection (Y-Z at Mid-Span)
    ax3 = fig.add_subplot(gs[0, 2], facecolor="#ffffff")
    x_span_mid = 0.5 * (ctx.support_x_mm[0] + ctx.support_x_mm[1]) / 1000.0 if len(ctx.support_x_mm) >= 2 else cx
    x_tol = max(1.8, (ctx.spans_mm[0] / 1000.0) * 0.14) if ctx.spans_mm else 2.5
    for q, lyr in quads_m:
        q_mx = sum(p[0] for p in q) / len(q)
        if abs(q_mx - x_span_mid) <= x_tol or "GIRDER" in lyr or "DECK" in lyr or "BARRIER" in lyr:
            ys = [p[1] for p in q] + [q[0][1]]
            zs = [p[2] for p in q] + [q[0][2]]
            ax3.plot(ys, zs, color="#334155" if not include_rebar else "#475569", linewidth=0.80 if not include_rebar else 0.65, alpha=0.78 if not include_rebar else 0.65)
    for col, segs in rebar_by_color.items():
        for pts in segs:
            if any(abs(p[0] - x_span_mid) <= x_tol for p in pts):
                ax3.plot([p[1] for p in pts], [p[2] for p in pts], color=col, linewidth=0.72, alpha=0.88)
    ax3.set_aspect("equal", adjustable="datalim")
    ax3.grid(True, linestyle=":", alpha=0.35, color="#94a3b8")
    ax3.set_xlabel("Transverse Y (m)", fontsize=8)
    ax3.set_ylabel("Elevation Z (m)", fontsize=8)
    ax3.tick_params(labelsize=7.5)
    ax3.set_title("3. Mid-Span Cross-Section (Y-Z)", fontsize=9.5, fontweight="bold", color="#0f172a")

    if include_rebar:
        supt = (
            f"PURE 3D BRIDGE DXF (CONCRETE + ACTIVE REBAR) | {ctx.bridge_type.upper()} ({ctx.n_spans} Span{'s' if ctx.n_spans != 1 else ''}, "
            f"L={ctx.total_len_mm/1000.0:.1f}m, W={ctx.deck_w_mm/1000.0:.2f}m) | "
            f"{sc.concrete_meshes} 3D Concrete Meshes + {sc.rebar_polylines} 3D Rebar Polylines ({sc.total_rebar_kg:,.0f} kg)"
        )
    else:
        supt = (
            f"PURE 3D CONCRETE-ONLY DXF (NON-REBAR · LIGHTWEIGHT) | {ctx.bridge_type.upper()} ({ctx.n_spans} Span{'s' if ctx.n_spans != 1 else ''}, "
            f"L={ctx.total_len_mm/1000.0:.1f}m, W={ctx.deck_w_mm/1000.0:.2f}m) | "
            f"{sc.concrete_meshes} Watertight 3D Concrete Meshes (0 Rebar Entities)"
        )
    fig.suptitle(supt, fontsize=10.2, fontweight="bold", color="#0f172a", y=0.98)
    plt.savefig(png_path, dpi=dpi, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)


def build_autocad_3d_helper_lisp(ctx: UnifiedBridgeGFCContext, include_rebar: bool = True) -> str:
    """Generate clean, non-fragile AutoCAD AutoLISP helper for 3D Concrete Meshes & Active Rebar DXFs (K-93)."""
    x_mid = round(0.5 * ctx.spans_mm[0], 1) if ctx.spans_mm else round(0.5 * ctx.total_len_mm, 1)
    y_span = round(0.65 * ctx.deck_w_mm, 1)
    mode_lbl = "CONCRETE + ACTIVE REBAR" if include_rebar else "CONCRETE-ONLY (NON-REBAR)"
    return f""";; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES PVT LTD — DESIGN LINE SMART BRIDGE 3D AUTOCAD HELPER (.LSP)
;; Bridge : {ctx.bridge_type.upper()} ({ctx.n_spans} Span(s), L={ctx.total_len_mm/1000.0:.2f} m, W={ctx.deck_w_mm/1000.0:.2f} m)
;; DXF Mode: {mode_lbl}  |  Units: 1:1 Millimeters ($INSUNITS = 4)
;; ============================================================================
;; How to Use in AutoCAD:
;;   1. Open the exported Pure 3D Bridge .DXF in AutoCAD.
;;   2. Type APPLOAD (or drag-and-drop this .LSP file into AutoCAD).
;;   3. Run any helper command below:
;;      - DL_SOLID        : Convert all 3D Concrete MESHes to watertight 3DSOLIDs
;;                          (ready for SECTIONPLANE, FLATSHOT, VIEWBASE, MASSPROP).
;;      - DL_VIEWS        : Set clean 3D Isometric view + X-Ray / Conceptual style.
;;      - DL_CUT          : Place a live transverse SECTIONPLANE at Mid-Span (X={x_mid:.0f} mm).
;;      - DL_REBAR_TOGGLE : Toggle all REBAR_* layers ON / OFF cleanly.
;; ============================================================================

(defun c:DL_SOLID (/ ss old_smc)
  (setq old_smc (getvar "SMOOTHMESHCONVERT"))
  (setvar "SMOOTHMESHCONVERT" 3)
  (setq ss (ssget "X" '((0 . "MESH") (8 . "CONC_*,BEARINGS"))))
  (if ss
    (progn
      (princ (strcat "\\n[Design Line] Converting " (itoa (sslength ss)) " concrete 3D MESH objects to watertight 3DSOLIDs..."))
      (command "_.CONVTOSOLID" ss "")
      (princ "\\n[Design Line] Done! Concrete is now 3DSOLID — ready for SECTIONPLANE, FLATSHOT, VIEWBASE & MASSPROP.")
    )
    (princ "\\n[Design Line] No concrete MESH entities found (already 3DSOLID or empty).")
  )
  (if old_smc (setvar "SMOOTHMESHCONVERT" old_smc))
  (princ)
)

(defun c:DL_VIEWS ()
  (command "_.-VIEW" "_SEISO")
  (command "_.ZOOM" "_E")
  (command "_.VSCURRENT" "{'_X' if include_rebar else '_C'}")
  (princ "\\n[Design Line] 3D SE-Isometric View + {'X-Ray' if include_rebar else 'Conceptual'} Visual Style applied.")
  (princ)
)

(defun c:DL_CUT (/ p1 p2)
  (setq p1 (list {x_mid:.1f} {-y_span:.1f} 0.0))
  (setq p2 (list {x_mid:.1f} {y_span:.1f} 0.0))
  (command "_.SECTIONPLANE" p1 p2)
  (princ "\\n[Design Line] Live transverse SECTIONPLANE placed at Mid-Span X = {x_mid:.0f} mm. Select plane -> Live Section to drag.")
  (princ)
)

(defun c:DL_REBAR_TOGGLE (/ tbl lyr lname is_off)
  (setq is_off nil)
  (setq lyr (tblnext "LAYER" T))
  (while lyr
    (setq lname (strcase (cdr (assoc 2 lyr))))
    (if (wcmatch lname "REBAR_*")
      (if (< (cdr (assoc 62 lyr)) 0) (setq is_off T))
    )
    (setq lyr (tblnext "LAYER"))
  )
  (if is_off
    (progn
      (command "_.-LAYER" "_ON" "REBAR_*" "")
      (princ "\\n[Design Line] All REBAR_* layers turned ON.")
    )
    (progn
      (command "_.-LAYER" "_OFF" "REBAR_*" "")
      (princ "\\n[Design Line] All REBAR_* layers turned OFF (Concrete-Only View).")
    )
  )
  (princ)
)

(princ "\\n==================================================================")
(princ "\\n Design Line Smart Bridge 3D AutoCAD Helper Loaded ({mode_lbl})")
(princ "\\n Commands: DL_SOLID | DL_VIEWS | DL_CUT | DL_REBAR_TOGGLE")
(princ "\\n==================================================================")
(princ)
"""


# =============================================================================
# 6. PUBLIC API ENTRYPOINT
# =============================================================================
def export_pure_3d_bridge_dxf(
    payload: dict[str, Any] | None = None,
    out_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Build complete Pure 3D Bridge AutoCAD R2018 `.dxf` (`Concrete-Only` OR `Concrete + Active Rebar`) + preview PNG + AutoLISP helper.

    Returns `{ok, include_rebar, dxf_mode, dxf_path, dxf_filename, preview_png_path, preview_png_filename,
              lisp_path, lisp_filename, entity_counts, layer_summary, total_rebar_kg, audit_errors, autocad_tips}`.
    """
    payload = payload if isinstance(payload, dict) else {}
    # Normalize `stage1_result` -> `P` / `res` for `extract_unified_gfc_context`
    norm_payload = dict(payload)
    s1 = payload.get("stage1_result")
    if isinstance(s1, dict):
        if "P" not in norm_payload and isinstance(s1.get("P"), dict):
            norm_payload["P"] = s1["P"]
        if "res" not in norm_payload:
            norm_payload["res"] = s1

    raw_mode = str(payload.get("dxf_mode") or "").strip().lower()
    if raw_mode in ("concrete_only", "non_rebar", "no_rebar", "concrete"):
        include_rebar = False
    elif raw_mode in ("concrete_and_rebar", "with_rebar", "rebar"):
        include_rebar = True
    else:
        include_rebar = bool(payload.get("include_rebar", True))
    dxf_mode = "concrete_and_rebar" if include_rebar else "concrete_only"

    ctx = extract_unified_gfc_context(norm_payload, skip_live_rebar_eval=True)
    _enrich_ctx_span_specs(ctx, norm_payload)
    rebar_filters_in = payload.get("rebar_filters") if isinstance(payload.get("rebar_filters"), dict) else {}
    rebar_filters = {
        "super": bool(rebar_filters_in.get("super", True)),
        "deck": bool(rebar_filters_in.get("deck", True)),
        "pier": bool(rebar_filters_in.get("pier", True)),
        "found": bool(rebar_filters_in.get("found", True)),
        "abut": bool(rebar_filters_in.get("abut", True)),
    }

    # Create AutoCAD R2018 document (millimeters, ISO lineweights, zero display blobs)
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4        # Millimeters
    doc.header["$MEASUREMENT"] = 1     # Metric
    doc.header["$LWDISPLAY"] = 0       # Crisp thin lines on open
    doc.header["$PDMODE"] = 0

    for lyr_name, aci, lw, ltype in LAYER_SPECS:
        if not include_rebar and (lyr_name.startswith("REBAR_") or lyr_name == "PT_CABLES"):
            continue
        lt_use = ltype if ltype in doc.linetypes else "Continuous"
        if lyr_name not in doc.layers:
            doc.layers.add(lyr_name, color=aci, linetype=lt_use, lineweight=lw)

    msp = doc.modelspace()
    sc = _SceneCollector(doc, msp)

    # Datum Z=0 at lowest bed level so all superstructure elevations are positive & readable
    z_ref_m = float(ctx.lowest_bed_rl_m)
    from app.component_shape_settings import normalize_component_shape_settings
    from app.user_settings import load_component_shape_settings

    raw_shapes = norm_payload.get("component_shapes")
    if not isinstance(raw_shapes, dict):
        _g3_sh = norm_payload.get("geometry_3d") if isinstance(norm_payload.get("geometry_3d"), dict) else {}
        _p_sh = norm_payload.get("P") if isinstance(norm_payload.get("P"), dict) else {}
        raw_shapes = _g3_sh.get("component_shapes") if isinstance(_g3_sh.get("component_shapes"), dict) else (
            _p_sh.get("componentShapes") if isinstance(_p_sh.get("componentShapes"), dict) else None
        )
    eff_shapes = normalize_component_shape_settings(raw_shapes) if isinstance(raw_shapes, dict) else load_component_shape_settings()
    geom_meta = _build_3d_concrete_bridge(sc, ctx, z_ref_m=z_ref_m, component_shapes=eff_shapes)
    geom_meta["component_shapes"] = eff_shapes
    user_tpl_cfg = norm_payload.get("rebar_tpl_cfg") if isinstance(norm_payload.get("rebar_tpl_cfg"), dict) else (
        (norm_payload.get("P") or {}).get("rebarTplCfg") if isinstance(norm_payload.get("P"), dict) else None
    )
    payload_rebar_templates = norm_payload.get("rebar_templates") if isinstance(norm_payload.get("rebar_templates"), dict) else None
    if include_rebar:
        rebar_meta = _build_3d_rebar_cages(
            sc, ctx, geom_meta, rebar_filters=rebar_filters,
            user_tpl_cfg=user_tpl_cfg, payload_rebar_templates=payload_rebar_templates,
        )
    else:
        rebar_meta = {"templates_used": {}, "active_component_templates": {}, "total_rebar_kg": 0.0, "total_pt_strand_kg": 0.0, "bbs_by_component": {}}

    # Named 3D views (ISO_SE, ELEV_FRONT, PLAN_TOP) for 1-click AutoCAD View Manager
    cx_m = 0.5 * ctx.total_len_mm
    cz_m = 0.5 * (geom_meta["z_frl"] + geom_meta["z_soffit"])
    span_h = max(12000.0, ctx.total_len_mm * 0.55)
    try:
        for v_name, v_dir in [
            ("ISO_SE", (1.0, -1.2, 0.75)),
            ("ELEV_FRONT", (0.0, -1.0, 0.0)),
            ("PLAN_TOP", (0.0, 0.0, 1.0)),
            ("SEC_MIDSPAN", (1.0, 0.0, 0.0)),
        ]:
            if v_name not in doc.views:
                v = doc.views.new(v_name)
                v.dxf.target = (cx_m, 0.0, cz_m)
                v.dxf.direction = v_dir
                v.dxf.height = span_h
                v.dxf.width = span_h * 1.6
    except Exception:
        pass

    # Verify zero DXF audit errors before saving
    auditor = doc.audit()
    audit_errors = len(auditor.errors)

    out_path_dir = Path(out_dir) if out_dir else (Path(__file__).resolve().parent.parent / "generated_gfc")
    out_path_dir.mkdir(parents=True, exist_ok=True)
    tag = _safe_filename(payload.get("bridge_name") or f"{ctx.bridge_type}_{ctx.n_spans}x{int(round(ctx.spans_mm[0]/1000.0))}m")
    uid = f"{int(time.time())}_{uuid.uuid4().hex[:5]}"
    mode_pfx = "Pure3D_WithRebar" if include_rebar else "Pure3D_ConcreteOnly"
    dxf_filename = f"{mode_pfx}_{tag}_{uid}.dxf"
    png_filename = f"{mode_pfx}_{tag}_{uid}_preview.png"
    lisp_filename = f"DesignLine_3D_Helper_{tag}_{uid}.lsp"
    dxf_path = out_path_dir / dxf_filename
    png_path = out_path_dir / png_filename
    lisp_path = out_path_dir / lisp_filename

    doc.saveas(dxf_path)
    lisp_path.write_text(build_autocad_3d_helper_lisp(ctx, include_rebar=include_rebar), encoding="utf-8")
    _render_3d_dxf_preview_png(sc, ctx, png_path, dpi=160, include_rebar=include_rebar)

    tips = (
        [
            "Open in AutoCAD -> type VSCURRENT -> X-Ray or Shaded to inspect 3D Concrete + Active-Template Rebar.",
            "Load companion .LSP via APPLOAD: run DL_SOLID (Mesh->3DSOLID), DL_REBAR_TOGGLE (hide/show bars), or DL_CUT.",
            "For full Indian GAD & 2D Rebar GFC Drawings + BBS, use the app's 1-click 9-Sheet Formal GFC & 1:1 2D Slicer below.",
        ]
        if include_rebar
        else [
            "Ultra-lightweight Concrete-Only 3D DXF (0 rebar entities) — ideal for fast 3DORBIT, client review & custom cuts.",
            "Load companion .LSP via APPLOAD -> run DL_SOLID to convert all concrete MESHes to watertight 3DSOLIDs, then DL_CUT for live SECTIONPLANE.",
            "For submission GAD sheets (Datum Band, HFL, Scour, Hydraulic Tables & Titleblock), use the app's SH01/SH02 GAD generator below.",
        ]
    )

    return {
        "ok": True,
        "include_rebar": include_rebar,
        "dxf_mode": dxf_mode,
        "bridge_type": ctx.bridge_type,
        "n_spans": ctx.n_spans,
        "total_length_m": round(ctx.total_len_mm / 1000.0, 2),
        "deck_width_m": round(ctx.deck_w_mm / 1000.0, 2),
        "dxf_version": "AutoCAD R2018 ($INSUNITS=4 mm)",
        "dxf_path": str(dxf_path),
        "dxf_filename": dxf_filename,
        "dxf_size_kb": round(dxf_path.stat().st_size / 1024.0, 1),
        "preview_png_path": str(png_path),
        "preview_png_filename": png_filename,
        "lisp_path": str(lisp_path),
        "lisp_filename": lisp_filename,
        "audit_errors": audit_errors,
        "total_rebar_kg": rebar_meta["total_rebar_kg"],
        "total_pt_strand_kg": rebar_meta.get("total_pt_strand_kg", 0.0),
        "bbs_by_component": rebar_meta.get("bbs_by_component", {}),
        "templates_used": rebar_meta["templates_used"],
        "active_component_templates": rebar_meta.get("active_component_templates", {}),
        "entity_counts": {
            "concrete_meshes": sc.concrete_meshes,
            "rebar_polylines": sc.rebar_polylines,
            "rebar_vertices": sc.rebar_vertices,
            "total_entities": sc.concrete_meshes + sc.rebar_polylines,
        },
        "layer_summary": sc.layer_counts,
        "autocad_tips": tips,
    }
