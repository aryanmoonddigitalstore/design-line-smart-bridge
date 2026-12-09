# -*- coding: utf-8 -*-
"""Layer 1 of K-141/K-142 Architecture: Bridge-Domain 3D BIM Plane Slicer, Projector & Auto-BBS Extractor.

Strictly scoped to Bridge Engineering drawings ONLY (`K-142`):
  - GAD, Superstructure Girder, PT Cable Profile, Deck Slab, Cross-Girder/Diaphragm,
    Bearings & Pedestals, Substructure Abutment, Substructure Pier, Foundation,
    Bridge Appurtenances, and Custom Bridge Plane Sections.

Reads `Bridge_3D_BIM.dxf` (1:1 mm 3D Concrete MESHes + 3D POLYLINE Rebar Cages) + `bridge_3d_handover.json`
and extracts exact 2D engineering views + a 100% view-matched IS:2502 Bar Bending Schedule.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import re
import statistics
from pathlib import Path
from typing import Any

import ezdxf

AXIS_IDX = {"X": 0, "Y": 1, "Z": 2}
PLANE_UV = {
    "X": (1, 2),  # Cross-section at X = const -> (u=Y, v=Z)
    "Y": (0, 2),  # Longitudinal section / Elevation -> (u=X, v=Z)
    "Z": (0, 1),  # Plan cut / projection -> (u=X, v=Y)
}

# K-142 Hard Bridge-Engineering Scope Registry (Non-bridge requests are rejected!)
ALLOWED_BRIDGE_DRAWING_TYPES: dict[str, str] = {
    "gad": "Bridge General Arrangement Drawing (Plan, Longitudinal Elevation & Typical Cross-Section)",
    "superstructure_girder": "Bridge Superstructure Girder Dimension & Reinforcement Details (Mid-Span, End-Block & Elevation)",
    "pt_cable_profile": "Bridge Post-Tensioned Tendon Profile, Anchorage End-Block & Duct Ordinate Details",
    "deck_slab": "Bridge RCC Deck Slab & Crash Barrier Reinforcement Plan and Cross-Section",
    "cross_girder_diaphragm": "Bridge End / Intermediate Cross-Girder (Diaphragm) & Jacking Details",
    "bearings_and_pedestals": "Bridge Bearing Layout, Pedestal Reinforcement & Seismic Stopper Details",
    "substructure_abutment": "Bridge Abutment, Dirt-Wall, Return-Wall & Cap Reinforcement Details",
    "substructure_pier": "Bridge Pier Cap, Pier Shaft & Seismic Confinement Reinforcement Details",
    "foundation": "Bridge Foundation (Open Footing / Raft / Pile-Cap & Piles / Well) Plan & Section Details",
    "bridge_appurtenances": "Bridge Crash Barrier, Approach Slab, Expansion Joint & Wearing Coat Details",
    "custom_bridge_section": "Custom Bridge Engineering Section / Plan Cut through 3D Bridge BIM Model",
}

FORBIDDEN_NON_BRIDGE_KEYWORDS = (
    "bedroom", "kitchen", "toilet", "bathroom", "villa", "apartment", "bungalow",
    "house plan", "office floor", "shopfront", "furniture", "wardrobe", "logo",
    "visiting card", "pcb", "gearbox", "piston", "crankshaft",
)

LAYER_PREFIX = {
    "REBAR_GIRDER_MAIN": "G",
    "REBAR_GIRDER_CURT": "GC",
    "REBAR_GIRDER_STIRRUP": "GS",
    "REBAR_CROSS_GIRDER": "CG",
    "REBAR_DECK_SLAB": "D",
    "REBAR_CRASH_BARRIER": "CB",
    "REBAR_ABUTMENT": "AB",
    "REBAR_FOUNDATION": "F",
    "REBAR_PILES": "PL",
    "REBAR_PIER": "P",
    "REBAR_PIER_SHAFT": "P",
    "REBAR_PIER_CAP": "PC",
    "PT_CABLES": "C",
}

ALL_CONCRETE_AND_STEEL_LAYERS = [
    "CONC_DECK",
    "CONC_GIRDER",
    "CONC_BARRIER",
    "CONC_DIAPHRAGM",
    "CONC_PIER_CAP",
    "CONC_PIER",
    "CONC_ABUTMENT",
    "CONC_FOUNDATION",
    "CONC_PILES",
    "CONC_PCC",
    "BEARINGS",
    "STEEL_GIRDER",
    "STEEL_TRUSS",
    "STEEL_ARCH",
    "CABLES",
]


def _face_normal_newell(verts: list[tuple[float, float, float]], face: list[int]) -> tuple[float, float, float]:
    """Robust unit outward normal via Newell's method (works for triangles, quads & n-gons)."""
    nx = ny = nz = 0.0
    nf = len(face)
    for i in range(nf):
        x1, y1, z1 = verts[face[i]]
        x2, y2, z2 = verts[face[(i + 1) % nf]]
        nx += (y1 - y2) * (z1 + z2)
        ny += (z1 - z2) * (x1 + x2)
        nz += (x1 - x2) * (y1 + y2)
    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
    if mag < 1e-12:
        return (0.0, 0.0, 0.0)
    return (nx / mag, ny / mag, nz / mag)


def _extract_mesh_feature_edges_3d(
    mesh: dict[str, Any],
    view_dir: tuple[float, float, float],
    crease_deg: float = 18.0,
) -> list[tuple[tuple[float, float, float], tuple[float, float, float]]]:
    """Extract crisp CAD boundary, sharp-crease (>crease_deg), and curved-silhouette 3D edges from a MESH.

    Eliminates coplanar internal triangulation/tesselation noise while preserving 100% of
    sloped footings, curved OT caps, semicircular/pointed cutwaters, splayed wing walls,
    3-zone girders, circular piers/piles/wells, trusses & arches!
    """
    verts = mesh["verts"]
    faces = mesh["faces"]
    cos_thresh = math.cos(math.radians(crease_deg))
    vx, vy, vz = view_dir

    face_normals: list[tuple[float, float, float]] = []
    face_vdot: list[float] = []
    edge_adj: dict[tuple[int, int], list[int]] = collections.defaultdict(list)

    for fi, f in enumerate(faces):
        if len(f) < 3:
            face_normals.append((0.0, 0.0, 0.0))
            face_vdot.append(0.0)
            continue
        n = _face_normal_newell(verts, f)
        face_normals.append(n)
        face_vdot.append(n[0] * vx + n[1] * vy + n[2] * vz)
        nf = len(f)
        for i in range(nf):
            a, b = f[i], f[(i + 1) % nf]
            if a == b:
                continue
            ek = (a, b) if a < b else (b, a)
            edge_adj[ek].append(fi)

    kept: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    for (a, b), flist in edge_adj.items():
        keep = False
        if len(flist) == 1:
            keep = True
        else:
            f0, f1 = flist[0], flist[1]
            n0, n1 = face_normals[f0], face_normals[f1]
            dot_nn = n0[0] * n1[0] + n0[1] * n1[1] + n0[2] * n1[2]
            if dot_nn < cos_thresh:
                keep = True
            else:
                d0, d1 = face_vdot[f0], face_vdot[f1]
                # Silhouette / contour edge across smooth curved surfaces (circular piers, curved OT caps, arches)
                if (d0 * d1 < -1e-6) or ((abs(d0) < 1e-4) != (abs(d1) < 1e-4)):
                    keep = True
        if keep:
            kept.append((verts[a], verts[b]))
    return kept


def validate_bridge_drawing_scope(drawing_type: str, title_or_prompt: str = "") -> tuple[bool, str]:
    """Enforce K-142: Strictly allow ONLY bridge-related engineering drawings."""
    dt = (drawing_type or "").strip().lower()
    low_prompt = (title_or_prompt or "").strip().lower()
    for bad in FORBIDDEN_NON_BRIDGE_KEYWORDS:
        if bad in low_prompt:
            return (
                False,
                f"Rejected non-bridge drawing keyword '{bad}'. `bridge-gfc-suite` is strictly dedicated to Bridge Engineering drawings ({', '.join(ALLOWED_BRIDGE_DRAWING_TYPES.keys())}).",
            )
    if dt not in ALLOWED_BRIDGE_DRAWING_TYPES:
        return (
            False,
            f"Unsupported drawing_type '{drawing_type}'. Allowed bridge drawing types: {', '.join(ALLOWED_BRIDGE_DRAWING_TYPES.keys())}.",
        )
    return True, ALLOWED_BRIDGE_DRAWING_TYPES[dt]


def _seg_len_3d(pts: list[tuple[float, float, float]]) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def _parse_spc_from_text(txt: str, fallback: str) -> str:
    m = re.search(r"@\s*(\d+)\s*c/c", txt or "", flags=re.IGNORECASE)
    if m:
        return f"{m.group(1)} C/C"
    return fallback


def _classify_3d_bar(pts: list[tuple[float, float, float]], layer: str) -> tuple[str, list[int]]:
    n = len(pts)
    tot_l = _seg_len_3d(pts)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)

    if n >= 12 and dx > 3000.0:
        return "PT_CABLE", [int(round(tot_l / 5.0) * 5)]
    if n >= 24 and dx <= 1500.0:
        d_hel = int(round(max(dy, dz) / 5.0) * 5)
        pitch_zone = int(round(dx / 5.0) * 5)
        return "SPIRAL_HELIX", [d_hel, pitch_zone]
    if n >= 6 and math.dist(pts[0], pts[-1]) < 450.0:
        spans_sorted = sorted([dx, dy, dz], reverse=True)
        w = int(round(spans_sorted[1] / 5.0) * 5)
        h = int(round(spans_sorted[0] / 5.0) * 5)
        return "STIRRUP_CLOSED", [max(120, w), max(150, h)]

    segs = [
        int(round(math.dist(pts[i], pts[i + 1]) / 5.0) * 5)
        for i in range(n - 1)
        if math.dist(pts[i], pts[i + 1]) > 15.0
    ]
    if len(segs) <= 1:
        return "STRAIGHT", [int(round(tot_l / 5.0) * 5)]
    if len(segs) == 2:
        return "L_BAR", segs
    if len(segs) == 3:
        return "U_BAR", segs
    return "CRANKED_BAR", segs[:4]


def _infer_dia_spacing_and_role(
    layer: str,
    shape_type: str,
    dom_axis: str,
    cut_len_mm: int,
    fallback_spc: str,
    ho: dict[str, Any] | None,
) -> tuple[int, str, str]:
    reb = ((ho or {}).get("rebar_3d") or {}).get("components") or {}
    mg = reb.get("main_girder") or {}
    ds = reb.get("deck_slab") or {}
    ab = reb.get("abutment") or {}

    if shape_type == "PT_CABLE":
        return 15, "6 CABLES (19T15.2)", "Post-Tensioned Parabolic LRPC Tendon"
    if shape_type == "SPIRAL_HELIX":
        return 16, "50 PITCH", "End-Block Anchorage Bursting Helix"
    if "GIRDER_STIRRUP" in layer:
        spc = _parse_spc_from_text(str(mg.get("midspan_stirrups") or ""), fallback_spc)
        if cut_len_mm < 2600:
            return 12, spc, "Girder Bottom Bulb Closed Confinement Stirrup"
        return 12, spc, "Precast Girder Web & Top-Flange Shear Stirrup"
    if "GIRDER_MAIN" in layer:
        if cut_len_mm < 3500:
            return 12, "200 C/C", "Girder Top-Flange / Anchorage Confinement Link"
        dia = int(mg.get("main_dia_mm") or 20)
        return dia, fallback_spc, "Girder Longitudinal Untensioned Main / Skin Bar"
    if "GIRDER_CURT" in layer:
        return 16, "200 C/C", "Girder End-Block Bursting / Flare Reinforcement"
    if "DECK_SLAB" in layer:
        if dom_axis == "Y" or cut_len_mm < 15000:
            dia = int(ds.get("trans_dia_mm") or 16)
            spc = f"{int(ds.get('trans_spacing_mm') or 175)} C/C"
            return dia, spc, "Deck Slab Transverse Main Flexural Bar"
        spc = _parse_spc_from_text(str(ds.get("longitudinal_dist") or ""), "200 C/C")
        return 12, spc, "Deck Slab Longitudinal Distribution Bar"
    if "FOUNDATION" in layer:
        spc = _parse_spc_from_text(str(ab.get("pile_cap_mat") or ""), fallback_spc)
        if dom_axis == "X" or cut_len_mm > 9000:
            return 25, spc, "Foundation Raft / Footing Main Longitudinal U-Bar"
        return 20, spc, "Foundation Raft / Footing Transverse Distribution U-Bar"
    if "ABUTMENT" in layer:
        if shape_type == "STIRRUP_CLOSED":
            return 12, "150 C/C", "Abutment Cap / Seismic Stopper Closed Stirrup"
        if dom_axis == "Z" and cut_len_mm > 5000:
            spc = _parse_spc_from_text(str(ab.get("stem_vertical_earth") or ""), "150 C/C")
            return 25, spc, "Abutment Stem Vertical Main Flexural Bar"
        if dom_axis == "Y":
            return 16, "200 C/C", "Abutment Horizontal Face Distribution Bar"
        return 16, "150 C/C", "Dirt-Wall / Return-Wall / Pedestal Reinforcement"
    return 16, fallback_spc, "Bridge Structural Reinforcement Bar"


def _clip_seg_2d(
    p1: tuple[float, float],
    p2: tuple[float, float],
    ur: tuple[float, float] | None,
    vr: tuple[float, float] | None,
) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """Liang-Barsky 2D segment clipper so tributary slab/footing cuts stay cleanly bounded."""
    x0, y0 = p1
    x1, y1 = p2
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    bounds = []
    if ur:
        bounds.extend([(-dx, x0 - ur[0]), (dx, ur[1] - x0)])
    if vr:
        bounds.extend([(-dy, y0 - vr[0]), (dy, vr[1] - y0)])
    for p, q in bounds:
        if abs(p) < 1e-9:
            if q < 0.0:
                return None
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
    if t1 - t0 < 1e-5:
        return None
    a = (round(x0 + t0 * dx, 1), round(y0 + t0 * dy, 1))
    b = (round(x0 + t1 * dx, 1), round(y0 + t1 * dy, 1))
    return (a, b) if math.dist(a, b) >= 1.0 else None


class Bim3DModel:
    """Loaded 1:1 mm 3D Bridge BIM Model with clustered rebar groups & polygon mesh faces."""

    def __init__(self, dxf_path: Path, handover: dict[str, Any] | None = None) -> None:
        self.dxf_path = dxf_path
        self.ho = handover or {}
        self.doc = ezdxf.readfile(str(dxf_path))
        self.msp = self.doc.modelspace()
        self.meshes: list[dict[str, Any]] = []
        self.bars: list[dict[str, Any]] = []
        self.bar_groups: dict[str, dict[str, Any]] = {}
        self._bars_by_mark: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        self._load()

    def _load(self) -> None:
        for e in self.msp:
            tp = e.dxftype()
            lay = str(e.dxf.layer).upper()
            if tp == "MESH":
                verts = [tuple(float(c) for c in v) for v in e.vertices]
                faces = [[int(idx) for idx in f] for f in e.faces]
                xs = [v[0] for v in verts]
                ys = [v[1] for v in verts]
                zs = [v[2] for v in verts]
                self.meshes.append({
                    "layer": lay,
                    "verts": verts,
                    "faces": faces,
                    "bbox": (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)),
                })
            elif tp in ("POLYLINE", "LINE") and (lay.startswith("REBAR_") or lay == "PT_CABLES"):
                if tp == "POLYLINE":
                    pts = [tuple(float(c) for c in v) for v in e.points()]
                    if len(pts) >= 2 and e.is_closed and pts[0] != pts[-1]:
                        pts.append(pts[0])
                else:
                    pts = [tuple(float(c) for c in e.dxf.start), tuple(float(c) for c in e.dxf.end)]
                if len(pts) < 2:
                    continue
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                zs = [p[2] for p in pts]
                clen = int(round(_seg_len_3d(pts) / 5.0) * 5)
                stype, legs = _classify_3d_bar(pts, lay)
                spans = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
                dom_axis = ("X", "Y", "Z")[spans.index(max(spans))]
                z_band = int(round((0.5 * (min(zs) + max(zs))) / 1800.0))
                sig = (lay, stype, dom_axis, int(round(clen / 250.0) * 250), z_band if stype == "STRAIGHT" else 0)
                self.bars.append({
                    "layer": lay,
                    "pts": pts,
                    "bbox": (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)),
                    "centroid": (0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))),
                    "cut_len_mm": clen,
                    "shape_type": stype,
                    "leg_dims": legs,
                    "dom_axis": dom_axis,
                    "sig": sig,
                })

        grouped: dict[Any, list[dict[str, Any]]] = collections.defaultdict(list)
        for b in self.bars:
            grouped[b["sig"]].append(b)

        prefix_counters: dict[str, int] = collections.Counter()
        for sig in sorted(grouped.keys(), key=lambda s: (s[0], 0 if s[1] == "PT_CABLE" else 1, -s[3], s[4])):
            blist = grouped[sig]
            lay, stype, dom_axis, _, _ = sig
            if stype == "PT_CABLE":
                prefix_counters["C"] += 1
                mark = f"C{prefix_counters['C']}"
            elif stype == "SPIRAL_HELIX":
                prefix_counters["SP"] += 1
                mark = f"SP{prefix_counters['SP']}"
            else:
                pfx = next((v for k, v in LAYER_PREFIX.items() if lay.startswith(k)), "B")
                prefix_counters[pfx] += 1
                mark = f"{pfx}{prefix_counters[pfx]}"

            nos_vis = len(blist)
            avg_cut = int(round(statistics.median(b["cut_len_mm"] for b in blist) / 5.0) * 5)

            spc_fallback = f"{nos_vis} NOS."
            if nos_vis >= 4 and stype not in ("PT_CABLE", "SPIRAL_HELIX"):
                rep_ax = 0 if dom_axis != "X" else 1
                coords = sorted({round(b["centroid"][rep_ax], 0) for b in blist})
                if len(coords) >= 3:
                    diffs = [coords[i + 1] - coords[i] for i in range(len(coords) - 1) if 40.0 <= (coords[i + 1] - coords[i]) <= 750.0]
                    if diffs:
                        med_spc = int(round(statistics.median(diffs) / 5.0) * 5)
                        spc_fallback = f"{med_spc} C/C"

            dia_mm, spc_str, role = _infer_dia_spacing_and_role(lay, stype, dom_axis, avg_cut, spc_fallback, self.ho)

            # Estimate true engineering NOS when handover spacing is tighter than visual 3D spray cap
            true_nos = nos_vis
            m_spc = re.match(r"^(\d+)\s*C/C$", spc_str)
            if m_spc and 6 <= nos_vis <= 180:
                spc_val = max(75, int(m_spc.group(1)))
                rep_ax = 0 if dom_axis != "X" else 1
                g_span = max(b["centroid"][rep_ax] for b in blist) - min(b["centroid"][rep_ax] for b in blist)
                if spc_val * 2 < g_span <= 50000.0:
                    est_single = int(math.floor(g_span / spc_val) + 1)
                    true_nos = max(nos_vis, min(nos_vis * 3, est_single))

            g_bbox = (
                min(b["bbox"][0] for b in blist),
                min(b["bbox"][1] for b in blist),
                min(b["bbox"][2] for b in blist),
                max(b["bbox"][3] for b in blist),
                max(b["bbox"][4] for b in blist),
                max(b["bbox"][5] for b in blist),
            )

            for b in blist:
                b["mark"] = mark
                b["dia_mm"] = dia_mm
                self._bars_by_mark[mark].append(b)

            self.bar_groups[mark] = {
                "mark": mark,
                "layer": lay,
                "dia_mm": dia_mm,
                "spacing": spc_str,
                "nos": true_nos,
                "nos_3d_drawn": nos_vis,
                "cut_len_mm": avg_cut,
                "shape_type": stype,
                "leg_dims": blist[0]["leg_dims"],
                "role": role,
                "group_bbox": g_bbox,
            }

    def model_bounds(self) -> dict[str, float]:
        if not self.meshes:
            return {"xmin": 0.0, "xmax": 45000.0, "ymin": -4200.0, "ymax": 4200.0, "zmin": -4800.0, "zmax": 10300.0}
        return {
            "xmin": min(m["bbox"][0] for m in self.meshes),
            "ymin": min(m["bbox"][1] for m in self.meshes),
            "zmin": min(m["bbox"][2] for m in self.meshes),
            "xmax": max(m["bbox"][3] for m in self.meshes),
            "ymax": max(m["bbox"][4] for m in self.meshes),
            "zmax": max(m["bbox"][5] for m in self.meshes),
        }

    @staticmethod
    def _in_box(bb: tuple[float, ...], xr: tuple[float, float] | None, yr: tuple[float, float] | None, zr: tuple[float, float] | None) -> bool:
        if xr and (bb[3] < xr[0] or bb[0] > xr[1]):
            return False
        if yr and (bb[4] < yr[0] or bb[1] > yr[1]):
            return False
        if zr and (bb[5] < zr[0] or bb[2] > zr[1]):
            return False
        return True

    def slice_plane(
        self,
        axis: str,
        coord_mm: float,
        *,
        title: str = "",
        x_range: tuple[float, float] | None = None,
        y_range: tuple[float, float] | None = None,
        z_range: tuple[float, float] | None = None,
        conc_layers: list[str] | None = None,
        rebar_layers: list[str] | None = None,
        max_nearest_transverse_mm: float = 1200.0,
    ) -> dict[str, Any]:
        """Cut 3D Concrete MESHes & 3D POLYLINE Rebar Cages with plane `axis = coord_mm`.

        Includes Nearest-In-Group Transverse/Stirrup Capture so visual spray sub-sampling in
        `Bridge_3D_BIM.dxf` never drops stirrups (`GS*`) or transverse slab/raft bars (`D*`, `F*`)!
        """
        ax = AXIS_IDX[axis.upper()]
        ui, vi = PLANE_UV[axis.upper()]
        range_by_idx = {0: x_range, 1: y_range, 2: z_range}
        u_clip, v_clip = range_by_idx[ui], range_by_idx[vi]
        c_allow = {x.upper() for x in conc_layers} if conc_layers else None
        r_allow = {x.upper() for x in rebar_layers} if rebar_layers else None

        conc_segs: list[dict[str, Any]] = []
        seen_segs: set[tuple[Any, ...]] = set()

        for m in self.meshes:
            if c_allow and m["layer"] not in c_allow:
                continue
            if not self._in_box(m["bbox"], x_range, y_range, z_range):
                continue
            if not (m["bbox"][ax] - 1.0 <= coord_mm <= m["bbox"][ax + 3] + 1.0):
                continue
            verts = m["verts"]
            for f in m["faces"]:
                hits: list[tuple[float, float]] = []
                nf = len(f)
                for i in range(nf):
                    p1, p2 = verts[f[i]], verts[f[(i + 1) % nf]]
                    d1, d2 = p1[ax] - coord_mm, p2[ax] - coord_mm
                    if abs(d1) < 1e-4 and abs(d2) < 1e-4:
                        continue
                    if (d1 <= 0.0 <= d2) or (d2 <= 0.0 <= d1):
                        denom = d2 - d1
                        t = 0.0 if abs(denom) < 1e-9 else (-d1 / denom)
                        if -1e-4 <= t <= 1.0 + 1e-4:
                            u = p1[ui] + t * (p2[ui] - p1[ui])
                            v = p1[vi] + t * (p2[vi] - p1[vi])
                            pt2 = (round(u, 1), round(v, 1))
                            if not hits or math.dist(hits[-1], pt2) > 0.5:
                                hits.append(pt2)
                if len(hits) >= 2 and math.dist(hits[0], hits[1]) > 1.0:
                    clipped = _clip_seg_2d(hits[0], hits[1], u_clip, v_clip)
                    if not clipped:
                        continue
                    a, b = (clipped[0], clipped[1]) if clipped[0] <= clipped[1] else (clipped[1], clipped[0])
                    key = (m["layer"], a, b)
                    if key not in seen_segs:
                        seen_segs.add(key)
                        conc_segs.append({"layer": m["layer"], "p1": clipped[0], "p2": clipped[1]})

        rebar_dots: list[dict[str, Any]] = []
        inplane_loops: list[dict[str, Any]] = []
        seen_dots: set[tuple[str, int, int]] = set()

        # 1. Nearest-in-group capture for transverse bars / stirrups lying parallel to the cut plane
        for mk, blist in sorted(self._bars_by_mark.items()):
            if not blist:
                continue
            if r_allow and blist[0]["layer"] not in r_allow:
                continue
            g_bb = self.bar_groups[mk]["group_bbox"]
            if not (g_bb[ax] - 350.0 <= coord_mm <= g_bb[ax + 3] + 350.0):
                continue

            # Filter transverse candidates whose thickness along `ax` is < 450 mm
            cands = [
                b for b in blist
                if self._in_box(b["bbox"], x_range, y_range, z_range)
                and (b["bbox"][ax + 3] - b["bbox"][ax]) < 450.0
                and b["shape_type"] != "PT_CABLE"
            ]
            if not cands:
                continue

            min_dist = min(abs(b["centroid"][ax] - coord_mm) for b in cands)
            if min_dist > max_nearest_transverse_mm:
                continue

            # Keep all bars at that closest station (e.g. all 3 girders' stirrups at that station!)
            seen_loops_mk: set[tuple[int, int]] = set()
            for b in cands:
                if abs(abs(b["centroid"][ax] - coord_mm) - min_dist) <= 35.0:
                    raw_uv = [(round(p[ui], 1), round(p[vi], 1)) for p in b["pts"]]
                    uv_pts: list[tuple[float, float]] = []
                    for k_pt in range(len(raw_uv) - 1):
                        cseg = _clip_seg_2d(raw_uv[k_pt], raw_uv[k_pt + 1], u_clip, v_clip)
                        if cseg:
                            if not uv_pts or math.dist(uv_pts[-1], cseg[0]) > 0.5:
                                uv_pts.append(cseg[0])
                            uv_pts.append(cseg[1])
                    if len(uv_pts) < 2:
                        continue
                    cu = int(round(sum(p[0] for p in uv_pts) / len(uv_pts) / 30.0))
                    cv = int(round(sum(p[1] for p in uv_pts) / len(uv_pts) / 30.0))
                    if (cu, cv) not in seen_loops_mk:
                        seen_loops_mk.add((cu, cv))
                        inplane_loops.append({
                            "mark": mk,
                            "dia_mm": b["dia_mm"],
                            "shape_type": b["shape_type"],
                            "pts": uv_pts,
                        })

        # 2. Exact intersection dots for longitudinal / orthogonal bars & PT cables piercing `axis = coord_mm`
        for b in self.bars:
            if r_allow and b["layer"] not in r_allow:
                continue
            if not self._in_box(b["bbox"], x_range, y_range, z_range):
                continue
            bmin, bmax = b["bbox"][ax], b["bbox"][ax + 3]
            if (bmax - bmin) < 450.0 and b["shape_type"] != "PT_CABLE":
                continue
            if bmin - 1.0 <= coord_mm <= bmax + 1.0:
                pts = b["pts"]
                for i in range(len(pts) - 1):
                    p1, p2 = pts[i], pts[i + 1]
                    if abs(p2[ax] - p1[ax]) < 20.0:
                        continue
                    if (p1[ax] <= coord_mm <= p2[ax]) or (p2[ax] <= coord_mm <= p1[ax]):
                        t = (coord_mm - p1[ax]) / (p2[ax] - p1[ax])
                        u = round(p1[ui] + t * (p2[ui] - p1[ui]), 1)
                        v = round(p1[vi] + t * (p2[vi] - p1[vi]), 1)
                        dkey = (b["mark"], int(round(u / 10.0)), int(round(v / 10.0)))
                        if dkey not in seen_dots:
                            seen_dots.add(dkey)
                            rebar_dots.append({
                                "mark": b["mark"],
                                "dia_mm": b["dia_mm"],
                                "is_pt": b["shape_type"] == "PT_CABLE",
                                "u": u,
                                "v": v,
                            })
                        break

        all_u = [s["p1"][0] for s in conc_segs] + [s["p2"][0] for s in conc_segs]
        all_v = [s["p1"][1] for s in conc_segs] + [s["p2"][1] for s in conc_segs]
        if not all_u:
            all_u = [d["u"] for d in rebar_dots] + [p[0] for pl in inplane_loops for p in pl["pts"]]
            all_v = [d["v"] for d in rebar_dots] + [p[1] for pl in inplane_loops for p in pl["pts"]]
        return {
            "kind": "plane_slice",
            "title": title or f"SECTION AT {axis.upper()} = {int(round(coord_mm))} mm",
            "axis": axis.upper(),
            "coord_mm": coord_mm,
            "bbox_uv": [min(all_u), min(all_v), max(all_u), max(all_v)] if all_u else [0.0, 0.0, 1000.0, 1000.0],
            "concrete_segments": conc_segs,
            "rebar_dots": rebar_dots,
            "rebar_polylines": inplane_loops,
        }

    def project_ortho(
        self,
        plane: str = "XZ",
        *,
        title: str = "",
        x_range: tuple[float, float] | None = None,
        y_range: tuple[float, float] | None = None,
        z_range: tuple[float, float] | None = None,
        conc_layers: list[str] | None = None,
        rebar_layers: list[str] | None = None,
        max_bars_per_mark: int = 8,
    ) -> dict[str, Any]:
        """Orthographic projection (`XZ` Elevation, `XY` Plan, `YZ` End View) with sampled rebar arrays."""
        pmap = {"XZ": (0, 2), "XY": (0, 1), "YZ": (1, 2)}
        ui, vi = pmap[plane.upper()]
        range_by_idx = {0: x_range, 1: y_range, 2: z_range}
        u_clip, v_clip = range_by_idx[ui], range_by_idx[vi]
        c_allow = {x.upper() for x in conc_layers} if conc_layers else None
        r_allow = {x.upper() for x in rebar_layers} if rebar_layers else None

        conc_segs: list[dict[str, Any]] = []
        seen_e: set[tuple[Any, ...]] = set()
        vdir_map = {"XZ": (0.0, 1.0, 0.0), "XY": (0.0, 0.0, 1.0), "YZ": (1.0, 0.0, 0.0)}
        vdir = vdir_map[plane.upper()]
        for m in self.meshes:
            if c_allow and m["layer"] not in c_allow:
                continue
            if not self._in_box(m["bbox"], x_range, y_range, z_range):
                continue
            feat_edges = _extract_mesh_feature_edges_3d(m, vdir, crease_deg=18.0)
            for p1, p2 in feat_edges:
                # Optional 3D depth-range check along the non-projected axis
                if plane.upper() == "XY" and z_range is not None:
                    if max(p1[2], p2[2]) < z_range[0] - 1.0 or min(p1[2], p2[2]) > z_range[1] + 1.0:
                        continue
                elif plane.upper() == "XZ" and y_range is not None:
                    if max(p1[1], p2[1]) < y_range[0] - 1.0 or min(p1[1], p2[1]) > y_range[1] + 1.0:
                        continue
                elif plane.upper() == "YZ" and x_range is not None:
                    if max(p1[0], p2[0]) < x_range[0] - 1.0 or min(p1[0], p2[0]) > x_range[1] + 1.0:
                        continue
                a0 = (round(p1[ui], 1), round(p1[vi], 1))
                b0 = (round(p2[ui], 1), round(p2[vi], 1))
                clipped = _clip_seg_2d(a0, b0, u_clip, v_clip)
                if not clipped:
                    continue
                a, b = clipped
                if math.dist(a, b) < 2.0:
                    continue
                # Quantize to 2mm grid to cleanly merge coincident back-to-back girder/pier edges
                qa = (int(round(a[0] / 2.0)), int(round(a[1] / 2.0)))
                qb = (int(round(b[0] / 2.0)), int(round(b[1] / 2.0)))
                k = (m["layer"], min(qa, qb), max(qa, qb))
                if k not in seen_e:
                    seen_e.add(k)
                    conc_segs.append({"layer": m["layer"], "p1": a, "p2": b})

        by_mk: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for b in self.bars:
            if r_allow and b["layer"] not in r_allow:
                continue
            if not self._in_box(b["bbox"], x_range, y_range, z_range):
                continue
            by_mk[b["mark"]].append(b)

        rebar_polys: list[dict[str, Any]] = []
        for mk, blist in sorted(by_mk.items()):
            blist_s = sorted(blist, key=lambda x: (x["centroid"][0], x["centroid"][1], x["centroid"][2]))
            if len(blist_s) <= max_bars_per_mark:
                chosen = blist_s
            else:
                step = (len(blist_s) - 1) / max(1, max_bars_per_mark - 1)
                idxs = sorted({int(round(i * step)) for i in range(max_bars_per_mark)})
                chosen = [blist_s[i] for i in idxs]
            seen_uv: set[tuple[Any, ...]] = set()
            for b in chosen:
                raw_uv = [(round(p[ui], 1), round(p[vi], 1)) for p in b["pts"]]
                clipped_pts: list[tuple[float, float]] = []
                for k_pt in range(len(raw_uv) - 1):
                    cseg = _clip_seg_2d(raw_uv[k_pt], raw_uv[k_pt + 1], u_clip, v_clip)
                    if cseg:
                        if not clipped_pts or math.dist(clipped_pts[-1], cseg[0]) > 0.5:
                            clipped_pts.append(cseg[0])
                        clipped_pts.append(cseg[1])
                if len(clipped_pts) < 2:
                    continue
                uv = tuple(clipped_pts)
                span_uv = max(p[0] for p in uv) - min(p[0] for p in uv) + max(p[1] for p in uv) - min(p[1] for p in uv)
                if span_uv < 25.0 or uv in seen_uv:
                    continue
                seen_uv.add(uv)
                rebar_polys.append({
                    "mark": mk,
                    "dia_mm": b["dia_mm"],
                    "shape_type": b["shape_type"],
                    "pts": list(uv),
                })

        all_u = [s["p1"][0] for s in conc_segs] + [s["p2"][0] for s in conc_segs]
        all_v = [s["p1"][1] for s in conc_segs] + [s["p2"][1] for s in conc_segs]
        return {
            "kind": "ortho_projection",
            "title": title or f"ORTHOGRAPHIC VIEW ({plane.upper()})",
            "plane": plane.upper(),
            "bbox_uv": [min(all_u), min(all_v), max(all_u), max(all_v)] if all_u else [0.0, 0.0, 1000.0, 1000.0],
            "concrete_segments": conc_segs,
            "rebar_dots": [],
            "rebar_polylines": rebar_polys,
        }

    # --- Dynamic 3D Mesh Geometry Introspection Helpers (Works for ALL 12+ Bridge Types!) ---
    def layer_bbox(self, layers: list[str] | None = None) -> tuple[float, float, float, float, float, float] | None:
        allow = {x.upper() for x in layers} if layers else None
        bxs = [m["bbox"] for m in self.meshes if not allow or m["layer"] in allow]
        if not bxs:
            return None
        return (
            min(b[0] for b in bxs), min(b[1] for b in bxs), min(b[2] for b in bxs),
            max(b[3] for b in bxs), max(b[4] for b in bxs), max(b[5] for b in bxs),
        )

    def detect_outer_girder_y_range(self) -> tuple[float, float] | None:
        g_meshes = [m for m in self.meshes if m["layer"] in ("CONC_GIRDER", "STEEL_GIRDER")]
        if not g_meshes:
            return None
        # Cluster girder Y centers (tolerance 400mm) and select outermost negative-Y girder
        y_mids = sorted(0.5 * (m["bbox"][1] + m["bbox"][4]) for m in g_meshes)
        y_outer = y_mids[0]
        grp = [m["bbox"] for m in g_meshes if abs(0.5 * (m["bbox"][1] + m["bbox"][4]) - y_outer) <= 650.0]
        if not grp:
            return None
        return (min(b[1] for b in grp) - 180.0, max(b[4] for b in grp) + 180.0)

    def detect_abutment_a1_x_range(self) -> tuple[float, float]:
        ab_m = [m["bbox"] for m in self.meshes if m["layer"] in ("CONC_ABUTMENT", "CONC_FOUNDATION", "CONC_PCC")]
        if not ab_m:
            return (-6500.0, 6000.0)
        all_xmin = min(b[0] for b in ab_m)
        all_xmax = max(b[3] for b in ab_m)
        x_mid = 0.5 * (all_xmin + all_xmax)
        a1_m = [b for b in ab_m if 0.5 * (b[0] + b[3]) < x_mid - 500.0]
        if not a1_m:
            return (all_xmin - 400.0, min(all_xmax, all_xmin + 12000.0))
        return (min(b[0] for b in a1_m) - 400.0, max(b[3] for b in a1_m) + 600.0)

    def detect_pier_x_centers(self) -> list[float]:
        p_m = [m["bbox"] for m in self.meshes if m["layer"] in ("CONC_PIER", "CONC_PIER_CAP")]
        if not p_m:
            return []
        xs = sorted(0.5 * (b[0] + b[3]) for b in p_m)
        clusters: list[list[float]] = []
        for x in xs:
            if not clusters or abs(x - clusters[-1][-1]) > 2500.0:
                clusters.append([x])
            else:
                clusters[-1].append(x)
        return [round(sum(c) / len(c), 1) for c in clusters]

    def project_gad_elevation(self, title: str = "1. COMPLETE BRIDGE ELEVATION (FROM 3D CONCRETE DXF)") -> dict[str, Any]:
        """True 3D-Concrete-DXF Bridge Elevation (`XZ`) preserving exact sloped footings, curved caps, cutwaters & wing walls."""
        vw = self.project_ortho(
            "XZ",
            title=title,
            conc_layers=ALL_CONCRETE_AND_STEEL_LAYERS,
            rebar_layers=[],
        )
        # Classify hidden/secondary CAD layers cleanly (diaphragms hidden behind girders, bearings on BEARING)
        for seg in vw["concrete_segments"]:
            lay = seg["layer"]
            if lay == "CONC_DIAPHRAGM":
                seg["cad_layer"] = "CONCRETE_HIDDEN"
            elif lay == "BEARINGS":
                seg["cad_layer"] = "BEARING"
            else:
                seg["cad_layer"] = "CONCRETE"
        vw["kind"] = "gad_elevation_3d"
        return vw

    def project_gad_half_plan(self, title: str = "2. HALF TOP PLAN (Y >= 0) & HALF SECTIONAL PLAN BELOW SOFFIT (Y <= 0)") -> dict[str, Any]:
        """True IRC Split Half-Plan directly from 3D Concrete DXF:
          - Upper Half (Y >= 0): Deck, Crash Barrier, Approach, Top of Wing Walls
          - Lower Half (Y <= 0): Cut below deck soffit showing Girders, Diaphragms, Bearings,
            Pier Shaft/Cutwater, Abutment Stem, Sloped/Stepped Footing, Piles & PCC (dashed hidden).
        """
        full_bb = self.layer_bbox(ALL_CONCRETE_AND_STEEL_LAYERS)
        ymax_clip = (full_bb[4] + 2000.0) if full_bb else 25000.0
        ymin_clip = (full_bb[1] - 2000.0) if full_bb else -25000.0

        top_half = self.project_ortho(
            "XY",
            title="HALF TOP PLAN",
            y_range=(0.0, ymax_clip),
            conc_layers=["CONC_DECK", "CONC_BARRIER", "CONC_ABUTMENT", "STEEL_TRUSS", "STEEL_ARCH", "CABLES"],
            rebar_layers=[],
        )
        bot_half = self.project_ortho(
            "XY",
            title="HALF SECTIONAL PLAN",
            y_range=(ymin_clip, 0.0),
            conc_layers=[
                "CONC_GIRDER", "CONC_DIAPHRAGM", "BEARINGS",
                "CONC_PIER_CAP", "CONC_PIER", "CONC_ABUTMENT",
                "CONC_FOUNDATION", "CONC_PILES", "CONC_PCC",
                "STEEL_GIRDER", "STEEL_TRUSS", "STEEL_ARCH",
            ],
            rebar_layers=[],
        )
        # If bridge is a monolithic solid slab / box culvert without separate girders, include CONC_DECK in lower half too
        if not bot_half["concrete_segments"]:
            bot_half = self.project_ortho(
                "XY",
                title="HALF SECTIONAL PLAN",
                y_range=(ymin_clip, 0.0),
                conc_layers=ALL_CONCRETE_AND_STEEL_LAYERS,
                rebar_layers=[],
            )

        merged_segs: list[dict[str, Any]] = []
        for seg in top_half["concrete_segments"]:
            s2 = dict(seg)
            s2["half"] = "top"
            s2["cad_layer"] = "CONCRETE"
            merged_segs.append(s2)
        for seg in bot_half["concrete_segments"]:
            s2 = dict(seg)
            s2["half"] = "sectional"
            lay = s2["layer"]
            if lay in ("CONC_FOUNDATION", "CONC_PCC", "CONC_PILES"):
                s2["cad_layer"] = "CONCRETE_HIDDEN"
            elif lay == "BEARINGS":
                s2["cad_layer"] = "BEARING"
            else:
                s2["cad_layer"] = "CONCRETE"
            merged_segs.append(s2)

        all_u = [s["p1"][0] for s in merged_segs] + [s["p2"][0] for s in merged_segs]
        all_v = [s["p1"][1] for s in merged_segs] + [s["p2"][1] for s in merged_segs]
        return {
            "kind": "gad_half_plan_3d",
            "title": title,
            "plane": "XY",
            "bbox_uv": [min(all_u), min(all_v), max(all_u), max(all_v)] if all_u else [0.0, -5000.0, 10000.0, 5000.0],
            "concrete_segments": merged_segs,
            "rebar_dots": [],
            "rebar_polylines": [],
        }

    def extract_sheet_bbs(self, views: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Collect 100% view-synced IS:2502 Bar Bending Schedule rows for all rebar marks in `views`."""
        used_marks: set[str] = set()
        for vw in views:
            for d in vw.get("rebar_dots") or []:
                if not d.get("is_pt"):
                    used_marks.add(d["mark"])
            for pl in vw.get("rebar_polylines") or []:
                if pl.get("shape_type") != "PT_CABLE":
                    used_marks.add(pl["mark"])
        return [
            self.bar_groups[m]
            for m in sorted(used_marks, key=lambda x: (re_alpha(x), re_num(x)))
            if m in self.bar_groups
        ]


def get_bridge_preset_views(
    model: Bim3DModel,
    drawing_type: str,
    *,
    station_mm: float | None = None,
    cut_axis: str = "X",
) -> list[dict[str, Any]]:
    """Build standard multi-view Bridge Engineering layouts directly from 3D BIM."""
    ok, msg = validate_bridge_drawing_scope(drawing_type)
    if not ok:
        raise ValueError(msg)

    g = model.ho.get("geometry_3d") or model.ho.get("geometry") or {}
    span_mm = float(g.get("span_exp_m") or g.get("span_c2c_m") or 45.0) * 1000.0
    n_spans = int(g.get("n_spans") or 1)
    girder_bb = model.layer_bbox(["CONC_GIRDER", "STEEL_GIRDER", "STEEL_TRUSS", "STEEL_ARCH", "CONC_BARRIER"])
    deck_bb = girder_bb or model.layer_bbox(["CONC_DECK"])
    x_deck_0 = deck_bb[0] if deck_bb else 0.0
    mid_x = x_deck_0 + 0.5 * span_mm
    end_x = x_deck_0 + max(550.0, min(900.0, 0.05 * span_mm))
    qtr_x = x_deck_0 + 0.25 * span_mm
    dt = drawing_type.strip().lower()
    outer_y_rng = model.detect_outer_girder_y_range()
    a1_x_rng = model.detect_abutment_a1_x_range()
    pier_xs = model.detect_pier_x_centers()

    if dt == "superstructure_girder":
        v_elev = model.project_ortho(
            "XZ",
            title="LONGITUDINAL ELEVATION OF OUTER GIRDER (HALF SPAN)",
            x_range=(x_deck_0 - 600.0, mid_x + 500.0),
            y_range=outer_y_rng,
            conc_layers=["CONC_GIRDER", "CONC_DECK", "STEEL_GIRDER", "STEEL_TRUSS", "STEEL_ARCH"],
            rebar_layers=["REBAR_GIRDER_MAIN", "REBAR_GIRDER_CURT", "REBAR_GIRDER_STIRRUP", "PT_CABLES"],
            max_bars_per_mark=10,
        )
        v_mid = model.slice_plane(
            "X",
            station_mm if station_mm is not None else mid_x,
            title=f"TYPICAL CROSS-SECTION AT MID-SPAN (X = {int(round(station_mm if station_mm is not None else mid_x))} mm)",
            y_range=outer_y_rng,
            conc_layers=["CONC_GIRDER", "CONC_DECK", "STEEL_GIRDER"],
            rebar_layers=["REBAR_GIRDER_MAIN", "REBAR_GIRDER_STIRRUP", "REBAR_DECK_SLAB", "PT_CABLES"],
        )
        v_end = model.slice_plane(
            "X",
            end_x,
            title=f"CROSS-SECTION NEAR SUPPORT / END-BLOCK (X = {int(round(end_x))} mm)",
            y_range=outer_y_rng,
            conc_layers=["CONC_GIRDER", "CONC_DECK", "CONC_DIAPHRAGM", "STEEL_GIRDER"],
            rebar_layers=["REBAR_GIRDER_MAIN", "REBAR_GIRDER_CURT", "REBAR_GIRDER_STIRRUP", "REBAR_DECK_SLAB", "PT_CABLES"],
        )
        return [v_elev, v_mid, v_end]

    if dt == "deck_slab":
        v_sec = model.slice_plane(
            "X",
            station_mm if station_mm is not None else mid_x,
            title="TRANSVERSE DECK CROSS-SECTION WITH GIRDERS & CRASH BARRIERS",
            conc_layers=["CONC_GIRDER", "CONC_DECK", "CONC_BARRIER", "STEEL_GIRDER"],
            rebar_layers=["REBAR_DECK_SLAB", "REBAR_CRASH_BARRIER", "REBAR_GIRDER_STIRRUP", "REBAR_GIRDER_MAIN"],
        )
        v_plan = model.project_ortho(
            "XY",
            title="DECK SLAB REINFORCEMENT PLAN (TYPICAL BAY)",
            x_range=(qtr_x - min(3000.0, 0.20 * span_mm), qtr_x + min(3000.0, 0.20 * span_mm)),
            conc_layers=["CONC_DECK", "CONC_BARRIER", "CONC_GIRDER"],
            rebar_layers=["REBAR_DECK_SLAB"],
            max_bars_per_mark=14,
        )
        return [v_sec, v_plan]

    if dt == "substructure_abutment":
        v_sec = model.slice_plane(
            "Y",
            0.0,
            title="SECTIONAL ELEVATION OF ABUTMENT A1, DIRT-WALL & FOOTING",
            x_range=a1_x_rng,
            conc_layers=["CONC_ABUTMENT", "CONC_FOUNDATION", "CONC_PILES", "CONC_PCC", "BEARINGS"],
            rebar_layers=["REBAR_ABUTMENT", "REBAR_FOUNDATION"],
        )
        v_front = model.project_ortho(
            "YZ",
            title="TRANSVERSE ELEVATION OF ABUTMENT STEM, CAP & WING WALLS",
            x_range=a1_x_rng,
            conc_layers=["CONC_ABUTMENT", "CONC_FOUNDATION", "CONC_PILES", "BEARINGS"],
            rebar_layers=["REBAR_ABUTMENT"],
            max_bars_per_mark=10,
        )
        return [v_sec, v_front]

    if dt == "substructure_pier":
        px = station_mm if station_mm is not None else (pier_xs[0] if pier_xs else mid_x)
        pr_xr = (px - 5000.0, px + 5000.0)
        v_front = model.project_ortho(
            "YZ",
            title=f"TRANSVERSE ELEVATION OF PIER P1 (X = {int(round(px))} mm)",
            x_range=pr_xr,
            conc_layers=["CONC_PIER", "CONC_PIER_CAP", "CONC_FOUNDATION", "CONC_PILES", "CONC_PCC", "BEARINGS"],
            rebar_layers=["REBAR_PIER_CAP", "REBAR_PIER_SHAFT", "REBAR_FOUNDATION"],
            max_bars_per_mark=10,
        )
        v_side = model.project_ortho(
            "XZ",
            title=f"LONGITUDINAL ELEVATION OF PIER P1, CAP & FOOTING",
            x_range=pr_xr,
            conc_layers=["CONC_PIER", "CONC_PIER_CAP", "CONC_FOUNDATION", "CONC_PILES", "CONC_PCC", "BEARINGS"],
            rebar_layers=["REBAR_PIER_CAP", "REBAR_PIER_SHAFT", "REBAR_FOUNDATION"],
            max_bars_per_mark=10,
        )
        return [v_front, v_side]

    if dt == "foundation":
        f_bb = model.layer_bbox(["CONC_FOUNDATION", "CONC_PILES", "CONC_PCC"])
        z_f_rng = (f_bb[2] - 400.0, f_bb[5] + 2200.0) if f_bb else (-5200.0, 1500.0)
        v_plan = model.project_ortho(
            "XY",
            title="FOUNDATION FOOTING / PILE-CAP REINFORCEMENT PLAN (A1)",
            x_range=a1_x_rng,
            conc_layers=["CONC_FOUNDATION", "CONC_PILES", "CONC_PCC", "CONC_ABUTMENT"],
            rebar_layers=["REBAR_FOUNDATION", "REBAR_PILES"],
            max_bars_per_mark=14,
        )
        v_sec = model.slice_plane(
            "Y",
            0.0,
            title="LONGITUDINAL SECTION THROUGH FOUNDATION & ABUTMENT BASE",
            x_range=a1_x_rng,
            z_range=z_f_rng,
            conc_layers=["CONC_FOUNDATION", "CONC_PILES", "CONC_PCC", "CONC_ABUTMENT"],
            rebar_layers=["REBAR_FOUNDATION", "REBAR_PILES", "REBAR_ABUTMENT"],
        )
        return [v_plan, v_sec]

    if dt == "pt_cable_profile":
        v_prof = model.project_ortho(
            "XZ",
            title="POST-TENSIONED PARABOLIC CABLE PROFILE & END-BLOCK ANCHORAGE",
            x_range=(x_deck_0 - 600.0, mid_x + 500.0),
            y_range=outer_y_rng,
            conc_layers=["CONC_GIRDER"],
            rebar_layers=["PT_CABLES", "REBAR_GIRDER_MAIN", "REBAR_GIRDER_CURT"],
            max_bars_per_mark=12,
        )
        v_end = model.slice_plane(
            "X",
            x_deck_0 + 300.0,
            title="END-BLOCK ANCHORAGE & BURSTING REINFORCEMENT (X = 300 mm)",
            y_range=outer_y_rng,
            conc_layers=["CONC_GIRDER"],
            rebar_layers=["PT_CABLES", "REBAR_GIRDER_MAIN", "REBAR_GIRDER_CURT", "REBAR_GIRDER_STIRRUP"],
        )
        v_mid = model.slice_plane(
            "X",
            mid_x,
            title=f"DUCT ARRANGEMENT AT MID-SPAN (X = {int(round(mid_x))} mm)",
            y_range=outer_y_rng,
            conc_layers=["CONC_GIRDER"],
            rebar_layers=["PT_CABLES", "REBAR_GIRDER_MAIN", "REBAR_GIRDER_STIRRUP"],
        )
        return [v_prof, v_end, v_mid]

    if dt == "gad":
        v_elev = model.project_gad_elevation("1. GENERAL ARRANGEMENT — COMPLETE BRIDGE ELEVATION")
        v_plan = model.project_gad_half_plan("2. HALF TOP PLAN (ABOVE CL) / HALF SECTIONAL PLAN (BELOW CL)")
        v_xs = model.slice_plane(
            "X",
            station_mm if station_mm is not None else mid_x,
            title=f"3. TYPICAL CROSS-SECTION AT MID-SPAN (X = {int(round(station_mm if station_mm is not None else mid_x))} mm)",
            conc_layers=["CONC_GIRDER", "CONC_DECK", "CONC_BARRIER", "STEEL_GIRDER", "STEEL_TRUSS", "STEEL_ARCH"],
            rebar_layers=[],
        )
        return [v_elev, v_plan, v_xs]

    # Default for `cross_girder_diaphragm`, `bearings_and_pedestals`, `substructure_pier`, `bridge_appurtenances`, `custom_bridge_section`
    stn = station_mm if station_mm is not None else (0.0 if dt in ("cross_girder_diaphragm", "bearings_and_pedestals") else mid_x)
    v_cut = model.slice_plane(
        cut_axis,
        stn,
        title=f"BRIDGE {dt.upper().replace('_', ' ')} — SECTION AT {cut_axis.upper()} = {int(round(stn))} mm",
    )
    return [v_cut]


def re_alpha(s: str) -> str:
    return "".join(ch for ch in s if ch.isalpha())


def re_num(s: str) -> int:
    digits = "".join(ch for ch in s if ch.isdigit())
    return int(digits) if digits else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Bridge-only 3D BIM plane slicer & view-synced IS:2502 BBS extractor")
    ap.add_argument("dxf_3d", help="Path to Bridge_3D_BIM.dxf")
    ap.add_argument("--handover", default="", help="Optional bridge_3d_handover.json")
    ap.add_argument("--drawing-type", default="deck_slab", help=f"One of: {', '.join(ALLOWED_BRIDGE_DRAWING_TYPES.keys())}")
    ap.add_argument("--station-mm", type=float, default=None, help="Optional cut station (mm)")
    args = ap.parse_args()

    ok, msg = validate_bridge_drawing_scope(args.drawing_type)
    if not ok:
        raise SystemExit(f"[SCOPE_ERROR] {msg}")

    ho = json.loads(Path(args.handover).read_text(encoding="utf-8")) if args.handover else {}
    m = Bim3DModel(Path(args.dxf_3d), ho)
    views = get_bridge_preset_views(m, args.drawing_type, station_mm=args.station_mm)
    bbs = m.extract_sheet_bbs(views)
    print(f"Scope OK: {msg}")
    print(f"Loaded 3D BIM: {len(m.meshes)} meshes | {len(m.bars)} 3D bars | {len(m.bar_groups)} clustered bar marks")
    for idx, vw in enumerate(views, 1):
        print(
            f"  View {idx}: {vw['title']} -> {len(vw['concrete_segments'])} conc segs | "
            f"{len(vw['rebar_dots'])} rebar dots | {len(vw['rebar_polylines'])} rebar polylines"
        )
    print(f"Auto-Extracted View-Matched IS:2502 BBS ({len(bbs)} rows):")
    for r in bbs:
        print(
            f"  {r['mark']:5s} | {r['dia_mm']:2d}Ø | {r['spacing']:12s} | {r['nos']:4d} NOS | "
            f"L={r['cut_len_mm']:5d} mm | {r['shape_type']:14s} {r['leg_dims']} | {r['role']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
