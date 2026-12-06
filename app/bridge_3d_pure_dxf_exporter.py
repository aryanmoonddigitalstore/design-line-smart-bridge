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
def _build_3d_concrete_bridge(sc: _SceneCollector, ctx: UnifiedBridgeGFCContext, z_ref_m: float) -> dict[str, Any]:
    """Build watertight 3D concrete prisms/meshes in 1:1 mm for the complete bridge."""

    def z_mm(rl_m: float) -> float:
        return round((float(rl_m) - float(z_ref_m)) * 1000.0, 2)

    W = float(ctx.deck_w_mm)
    hW = 0.5 * W
    ds = float(ctx.slab_thk_mm)
    wc = float(ctx.wc_thk_mm)
    D_sup = float(ctx.super_depth_mm)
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

    def _barrier_profile(side_sgn: float) -> list[tuple[float, float]]:
        y_out = side_sgn * hW
        y_in = side_sgn * (hW - bw_cb)
        y_top_in = side_sgn * (hW - bw_cb * 0.48)
        y_knee = side_sgn * (hW - bw_cb * 0.78)
        pts = [
            (y_out, z_deck_top),
            (y_in, z_deck_top),
            (y_in, z_deck_top + 100.0),
            (y_knee, z_deck_top + 320.0),
            (y_top_in, z_deck_top + bh_cb),
            (y_out, z_deck_top + bh_cb),
        ]
        return pts if side_sgn > 0 else list(reversed(pts))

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

    for si in range(ctx.n_spans):
        ch1 = ctx.support_x_mm[si]
        ch2 = ctx.support_x_mm[si + 1]
        xs0 = (ch1 - ovh_abut) if si == 0 else (ch1 if ctx.is_continuous else ch1 + 0.5 * ej_gap)
        xs1 = (ch2 + ovh_abut) if si == ctx.n_spans - 1 else (ch2 if ctx.is_continuous else ch2 - 0.5 * ej_gap)
        spans_geom.append((xs0, xs1))

        # Crash barriers (left & right)
        sc.add_extruded_yz_along_x(xs0, xs1, _barrier_profile(+1.0), "CONC_BARRIER", skew_tan)
        sc.add_extruded_yz_along_x(xs0, xs1, _barrier_profile(-1.0), "CONC_BARRIER", skew_tan)

        if btype == "slab":
            # Solid RCC Slab Deck
            sc.add_box(xs0, xs1, -hW, hW, z_soffit, z_deck_top, "CONC_DECK", skew_tan)
        elif btype in ("box", "extra"):
            # PSC Box Girder (Top cantilever deck + vertical-web hollow box with 45-deg haunches,
            # matching `psc_box_1cell` spray core at ±(0.5*w_bot - 0.5*wt) with 0 cover violations!)
            pb = ctx.psc_box_mm or {}
            top_t = max(240.0, float(pb.get("top_slab_mm", ds)))
            bot_t = max(220.0, float(pb.get("bot_slab_mm", 260.0)))
            wt = max(320.0, float(pb.get("web_thk_mm", 400.0)))
            w_bot = max(W * 0.44, float(pb.get("w_bot_box_mm", W - 3800.0)))
            # Top cantilever deck slab
            sc.add_box(xs0, xs1, -hW, hW, z_deck_top - top_t, z_deck_top, "CONC_DECK", skew_tan)
            # Bottom flange slab
            sc.add_box(xs0, xs1, -0.5 * w_bot, 0.5 * w_bot, z_soffit, z_soffit + bot_t, "CONC_GIRDER", skew_tan)
            # Left & Right vertical webs with authentic 45-deg interior corner haunches
            hn = 220.0
            for sgn in (-1.0, 1.0):
                y_o = sgn * 0.5 * w_bot
                y_i = sgn * (0.5 * w_bot - wt)
                y_hi = sgn * (0.5 * w_bot - wt - hn)
                prof_w = [
                    (y_o, z_soffit + bot_t),
                    (y_o, z_deck_top - top_t),
                    (y_hi, z_deck_top - top_t),
                    (y_i, z_deck_top - top_t - hn),
                    (y_i, z_soffit + bot_t + hn),
                    (y_hi, z_soffit + bot_t),
                ]
                if sgn < 0:
                    prof_w = list(reversed(prof_w))
                sc.add_extruded_yz_along_x(xs0, xs1, prof_w, "CONC_GIRDER", skew_tan)
        elif btype == "psci":
            # PSC I-Girder with authentic bottom bulb + top flange + cast-in-situ deck slab
            sc.add_box(xs0, xs1, -hW, hW, z_deck_top - ds, z_deck_top, "CONC_DECK", skew_tan)
            bw = max(240.0, float(ctx.web_thk_mm or 280.0))
            bulb_w = max(bw + 200.0, float(ctx.bulb_w_mm or 650.0))
            bulb_h = max(200.0, float(ctx.bulb_h_mm or 260.0))
            splay_h = min(180.0, max(100.0, 0.45 * (bulb_w - bw)))
            top_fw = max(bw + 240.0, min(950.0, bulb_w + 120.0))
            top_fh = 150.0
            z_gtop = z_deck_top - ds
            for yg in (ctx.girder_y_mm or [-2400.0, 0.0, 2400.0]):
                prof_i = [
                    (yg - 0.5 * bulb_w, z_soffit),
                    (yg + 0.5 * bulb_w, z_soffit),
                    (yg + 0.5 * bulb_w, z_soffit + bulb_h),
                    (yg + 0.5 * bw, z_soffit + bulb_h + splay_h),
                    (yg + 0.5 * bw, z_gtop - top_fh - 90.0),
                    (yg + 0.5 * top_fw, z_gtop - top_fh),
                    (yg + 0.5 * top_fw, z_gtop),
                    (yg - 0.5 * top_fw, z_gtop),
                    (yg - 0.5 * top_fw, z_gtop - top_fh),
                    (yg - 0.5 * bw, z_gtop - top_fh - 90.0),
                    (yg - 0.5 * bw, z_soffit + bulb_h + splay_h),
                    (yg - 0.5 * bulb_w, z_soffit + bulb_h),
                ]
                sc.add_extruded_yz_along_x(xs0, xs1, prof_i, "CONC_GIRDER", skew_tan)
            # End + Intermediate Cross Diaphragms
            g_ys = ctx.girder_y_mm or [-2400.0, 0.0, 2400.0]
            if len(g_ys) >= 2:
                y_d0, y_d1 = min(g_ys), max(g_ys)
                L_sp = xs1 - xs0
                n_int = 3 if L_sp >= 24000.0 else (2 if L_sp >= 15000.0 else 1)
                d_xs = [xs0 + 450.0, xs1 - 450.0] + [xs0 + L_sp * (k / (n_int + 1)) for k in range(1, n_int + 1)]
                for dx in d_xs:
                    sc.add_box(dx - 150.0, dx + 150.0, y_d0, y_d1, z_soffit + 200.0, z_deck_top - ds, "CONC_DIAPHRAGM", skew_tan, record_preview=False)
        else:
            # RCC T-Beam (and Steel Plate / Box / Truss / Arch / Cable-Stayed deck+girders)
            sc.add_box(xs0, xs1, -hW, hW, z_deck_top - ds, z_deck_top, "CONC_DECK", skew_tan)
            bw = max(280.0, float(ctx.web_thk_mm or 400.0))
            g_ys = ctx.girder_y_mm or [-2500.0, 0.0, 2500.0]
            for yg in g_ys:
                sc.add_box(xs0, xs1, yg - 0.5 * bw, yg + 0.5 * bw, z_soffit, z_deck_top - ds, "CONC_GIRDER", skew_tan)
            if len(g_ys) >= 2:
                y_d0, y_d1 = min(g_ys), max(g_ys)
                L_sp = xs1 - xs0
                n_int = 2 if L_sp >= 15000.0 else 1
                d_xs = [xs0 + 420.0, xs1 - 420.0] + [xs0 + L_sp * (k / (n_int + 1)) for k in range(1, n_int + 1)]
                for dx in d_xs:
                    sc.add_box(dx - 150.0, dx + 150.0, y_d0, y_d1, z_soffit + 150.0, z_deck_top - ds, "CONC_DIAPHRAGM", skew_tan, record_preview=False)

    # -------------------------------------------------------------------------
    # C. BEARINGS, PIERS, PIER CAPS & PIER FOUNDATIONS (P1 .. P_{n-1})
    # -------------------------------------------------------------------------
    brg_ys = ctx.bearing_y_mm if ctx.bearing_y_mm else (ctx.girder_y_mm or [-2500.0, 0.0, 2500.0])
    brg_w = float(ctx.brg_size_mm or 450.0)
    ped_w = float(ctx.ped_size_mm or 680.0)
    twin_off = 0.0 if ctx.is_continuous else float(ctx.pier_twin_offset_mm or 450.0)

    def _add_bearing_row(cx_sup: float, x_offsets: list[float]) -> None:
        for dx_o in x_offsets:
            bx = cx_sup + dx_o
            for by in brg_ys:
                # Pedestal
                sc.add_box(bx - 0.5 * ped_w, bx + 0.5 * ped_w, by - 0.5 * ped_w, by + 0.5 * ped_w, z_cap_top, z_cap_top + ped_h, "BEARINGS", skew_tan, record_preview=False)
                # Elastomeric / POT-PTFE bearing
                sc.add_box(bx - 0.5 * brg_w, bx + 0.5 * brg_w, by - 0.5 * brg_w, by + 0.5 * brg_w, z_cap_top + ped_h, z_soffit, "BEARINGS", skew_tan, record_preview=False)

    def _add_foundation(cx: float, fnd_kind: str, cap_w: float, cap_l: float, cap_h: float, z_ftop: float, p_dia: float, p_nx: int, p_ny: int, p_len: float) -> None:
        z_fbot = z_ftop - cap_h
        if "well" in fnd_kind:
            wd = max(3500.0, float(ctx.well_outer_d_mm or 6000.0))
            sc.add_cylinder_z(cx, 0.0, z_fbot, z_ftop, 0.5 * wd, "CONC_FOUNDATION", segs=18)
            sc.add_cylinder_z(cx, 0.0, z_fbot - p_len, z_fbot, 0.5 * wd, "CONC_PILES", segs=18)
            return
        # Pile Cap / Open Footing
        sc.add_box(cx - 0.5 * cap_w, cx + 0.5 * cap_w, -0.5 * cap_l, 0.5 * cap_l, z_fbot, z_ftop, "CONC_FOUNDATION", skew_tan)
        sc.add_box(cx - 0.5 * cap_w - 150.0, cx + 0.5 * cap_w + 150.0, -0.5 * cap_l - 150.0, 0.5 * cap_l + 150.0, z_fbot - 150.0, z_fbot, "CONC_PCC", skew_tan, record_preview=False)
        if "pile" in fnd_kind:
            nx = max(1, int(p_nx))
            ny = max(1, int(p_ny))
            px_span = max(0.0, cap_w - 2.0 * p_dia)
            py_span = max(0.0, cap_l - 2.0 * p_dia)
            xs_p = [0.0] if nx == 1 else [-0.5 * px_span + i * (px_span / (nx - 1)) for i in range(nx)]
            ys_p = [0.0] if ny == 1 else [-0.5 * py_span + j * (py_span / (ny - 1)) for j in range(ny)]
            for dxp in xs_p:
                for dyp in ys_p:
                    px_world = cx + dxp + dyp * skew_tan
                    sc.add_cylinder_z(px_world, dyp, z_fbot - p_len, z_fbot + 100.0, 0.5 * p_dia, "CONC_PILES", segs=12)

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
        _add_bearing_row(xp, [0.0] if ctx.is_continuous else [-twin_off, +twin_off])
        # Pier Cap (tapered outer cantilevers for authentic highway pier look)
        z_cant_bot = z_cap_bot_p + 0.35 * cap_h_p
        y_col_span = max(2400.0, min(cap_l_p * 0.58, (max(ctx.pier_col_y_mm) - min(ctx.pier_col_y_mm) + ctx.pier_col_dia_mm) if ctx.pier_col_y_mm else cap_l_p * 0.55))
        cap_prof_yz = [
            (-0.5 * cap_l_p, z_cap_top),
            (+0.5 * cap_l_p, z_cap_top),
            (+0.5 * cap_l_p, z_cant_bot),
            (+0.5 * y_col_span, z_cap_bot_p),
            (-0.5 * y_col_span, z_cap_bot_p),
            (-0.5 * cap_l_p, z_cant_bot),
        ]
        sc.add_extruded_yz_along_x(xp - 0.5 * cap_w_p, xp + 0.5 * cap_w_p, cap_prof_yz, "CONC_PIER_CAP", skew_tan)

        # Pier Shaft(s)
        is_wall = str(ctx.pier_type).lower() in ("wall", "hammer")
        if is_wall:
            wt_p = float(ctx.pier_wall_t_mm or 1200.0)
            wl_p = float(ctx.pier_wall_w_mm or cap_l_p * 0.80)
            sc.add_box(xp - 0.5 * wt_p, xp + 0.5 * wt_p, -0.5 * wl_p, 0.5 * wl_p, z_pfnd_top, z_cap_bot_p, "CONC_PIER", skew_tan)
        else:
            col_ys = ctx.pier_col_y_mm if ctx.pier_col_y_mm else ([-2200.0, 2200.0] if ctx.pier_n_cols >= 2 else [0.0])
            col_r = 0.5 * float(ctx.pier_col_dia_mm or 1200.0)
            for yc in col_ys:
                sc.add_cylinder_z(xp + yc * skew_tan, yc, z_pfnd_top, z_cap_bot_p, col_r, "CONC_PIER", segs=16)

        # Pier Foundation
        _add_foundation(
            xp,
            str(ctx.pier_found_kind or "pile").lower(),
            float(ctx.pier_cap_fnd_w_mm or 4200.0),
            float(ctx.pier_cap_fnd_l_mm or cap_l_p),
            float(ctx.pier_cap_fnd_h_mm or 1500.0),
            z_pfnd_top,
            float(ctx.pier_pile_dia_mm or 1200.0),
            int(ctx.pier_pile_n_long or 2),
            int(ctx.pier_pile_n_trans or 3),
            float(ctx.pier_pile_len_mm or 14000.0),
        )
        piers_geom.append({
            "xp": xp,
            "is_wall": is_wall,
            "z_pfnd_top": z_pfnd_top,
            "z_cap_bot": z_cap_bot_p,
            "z_cap_top": z_cap_top,
        })

    # -------------------------------------------------------------------------
    # D. ABUTMENTS (A1 & A2: Seat Cap, Dirt Wall, Stem, Twin Return Walls & Foundation)
    # -------------------------------------------------------------------------
    abuts_geom: list[dict[str, Any]] = []
    ab_t = float(ctx.abut_stem_t_mm or 900.0)
    ab_cap_h = float(ctx.abut_cap_h_mm or 900.0)
    ab_cap_f = float(ctx.abut_cap_front_proj_mm or 550.0)
    ab_cap_b = float(ctx.abut_cap_back_proj_mm or 830.0)
    dw_t = float(ctx.dirt_wall_t_mm or 350.0)
    rw_t = float(ctx.return_wall_t_mm or 400.0)
    rw_len = float(ctx.return_wall_len_mm or 3600.0)
    z_ab_cap_bot = z_cap_top - ab_cap_h
    z_afnd_top = z_mm(ctx.abut_fnd_top_rl_m)
    if z_afnd_top > z_ab_cap_bot - 1500.0:
        z_afnd_top = z_ab_cap_bot - max(2400.0, float(ctx.abut_stem_h_mm or 3500.0))

    for ai, (xa, sgn_back) in enumerate([(ctx.support_x_mm[0], -1.0), (ctx.support_x_mm[-1], +1.0)]):
        _add_bearing_row(xa, [0.0])
        # Abutment Seat Cap
        x_cf = xa - sgn_back * ab_cap_f
        x_cb = xa + sgn_back * ab_cap_b
        sc.add_box(min(x_cf, x_cb), max(x_cf, x_cb), -hW, hW, z_ab_cap_bot, z_cap_top, "CONC_ABUTMENT", skew_tan)
        # Dirt Wall behind girder ends up to FRL
        x_dw0 = xa + sgn_back * (ab_cap_b - dw_t)
        x_dw1 = xa + sgn_back * ab_cap_b
        sc.add_box(min(x_dw0, x_dw1), max(x_dw0, x_dw1), -hW, hW, z_cap_top, z_frl - 50.0, "CONC_ABUTMENT", skew_tan)
        # Abutment Stem Wall
        sc.add_box(xa - 0.5 * ab_t, xa + 0.5 * ab_t, -hW, hW, z_afnd_top, z_ab_cap_bot, "CONC_ABUTMENT", skew_tan)
        # Twin Return Walls extending into embankment
        x_rw0 = xa + sgn_back * (0.5 * ab_t)
        x_rw1 = xa + sgn_back * (0.5 * ab_t + rw_len)
        for y_side in (-1.0, 1.0):
            y_r0 = y_side * (hW - rw_t) if y_side > 0 else -hW
            y_r1 = hW if y_side > 0 else -(hW - rw_t)
            sc.add_box(min(x_rw0, x_rw1), max(x_rw0, x_rw1), y_r0, y_r1, z_ab_cap_bot - 800.0, z_frl - 50.0, "CONC_ABUTMENT", skew_tan, record_preview=False)
        # Abutment Foundation
        _add_foundation(
            xa + sgn_back * 200.0,
            str(ctx.abut_found_kind or "pile").lower(),
            float(ctx.abut_cap_fnd_w_mm or 3600.0),
            float(ctx.abut_cap_fnd_l_mm or W),
            float(ctx.abut_cap_fnd_h_mm or 1200.0),
            z_afnd_top,
            float(ctx.abut_pile_dia_mm or 1000.0),
            int(ctx.abut_pile_n_long or 2),
            int(ctx.abut_pile_n_trans or 3),
            float(ctx.abut_pile_len_mm or 12000.0),
        )
        abuts_geom.append({
            "xa": xa,
            "sgn_back": sgn_back,
            "z_afnd_top": z_afnd_top,
            "z_ab_cap_bot": z_ab_cap_bot,
        })

    return {
        "z_ref_m": z_ref_m,
        "z_frl": z_frl,
        "z_soffit": z_soffit,
        "z_cap_top": z_cap_top,
        "spans_geom": spans_geom,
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
    D_sup = float(ctx.super_depth_mm - ctx.wc_thk_mm)
    z_soffit = float(geom_meta["z_soffit"])
    used_templates: dict[str, str] = {}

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

    explicit_deck_override = bool(
        (isinstance(user_tpl_cfg, dict) and user_tpl_cfg.get("deck_slab"))
        or (
            isinstance(payload_rebar_templates, dict)
            and isinstance(payload_rebar_templates.get("deck_slab"), dict)
            and str((payload_rebar_templates.get("deck_slab") or {}).get("mode") or "auto") != "auto"
        )
    )

    def _emit_component(
        comp_id: str,
        params_mm: dict[str, Any],
        map_pt_fn,
        bucket_key: str,
        max_draw_per_group: int = 64,
        group_filter=None,
        girder_deck_slab_mode: bool = False,
    ) -> None:
        if not rebar_filters.get(bucket_key, True):
            return
        comp_key = COMP_KEY_MAP.get(comp_id, comp_id)
        prms, cover_mm, spray_groups, tpl_lbl = _resolve_active_spray_groups_for_component(
            comp_id,
            comp_key,
            params_mm,
            user_tpl_cfg=user_tpl_cfg,
            payload_rebar_templates=payload_rebar_templates,
        )
        if not spray_groups:
            return
        if girder_deck_slab_mode and not explicit_deck_override:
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

        used_templates[comp_id] = str(tpl_lbl or comp_id)
        ev = evaluate_spray_groups_3d(
            comp_id,
            prms,
            cover_mm,
            spray_groups,
            max_vis_per_instance=max_draw_per_group,
        )
        comp_rows = sc.bbs_by_component.setdefault(comp_id, [])
        row_by_mark = {r["mark"]: r for r in comp_rows}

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
            if mk in row_by_mark:
                row_by_mark[mk]["nos"] += cnt_g
                row_by_mark[mk]["total_wt_kg"] = round(row_by_mark[mk]["total_wt_kg"] + wt_g, 2)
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
                    "cut_length_m": round(float(ge.get("cut_length_m") or 0.0), 3),
                    "unit_wt_kg_m": round(float(ge.get("unit_wt_kg_m") or 0.0), 3),
                    "total_wt_kg": round(wt_g, 2),
                    "dxf_layer": layer,
                }
                comp_rows.append(new_r)
                row_by_mark[mk] = new_r

            polys = ge.get("polylines_3d_mm") or []
            for p_idx, poly in enumerate(polys):
                mapped = [map_pt_fn(pt[0], pt[1], pt[2]) for pt in poly]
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

    for (xs0, xs1) in geom_meta["spans_geom"]:
        x_mid = 0.5 * (xs0 + xs1)
        L_sp = max(2000.0, xs1 - xs0 - 100.0)
        if btype == "slab":
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": D_sup, "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid: (xmc + ym + xm * skew_tan, xm, z_soffit + zm),
                bucket_key="deck",
            )
        elif btype in ("box", "extra"):
            pb = ctx.psc_box_mm or {}
            _emit_component(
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
                lambda xm, ym, zm, xmc=x_mid: (xmc + ym + xm * skew_tan, xm, z_soffit + zm),
                bucket_key="super",
                group_filter=(lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() not in ("deck_slab", "box_top_slab", "crash_barrier")) if explicit_deck_override else None,
            )
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=32,
                group_filter=None if explicit_deck_override else (lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() == "crash_barrier" or str(sg_i.get("mark") or "").upper().startswith("CB")),
                girder_deck_slab_mode=True,
            )
        elif btype == "psci":
            _emit_component(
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
                lambda xm, ym, zm, xmc=x_mid: (xmc + ym + xm * skew_tan, xm, z_soffit + zm),
                bucket_key="super",
            )
            # Cast-in-Situ Deck Slab + Crash Barrier (`CB1` + `CB2`)
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=36,
                girder_deck_slab_mode=True,
            )
        elif btype == "tbeam":
            _emit_component(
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
                lambda xm, ym, zm, xmc=x_mid: (xmc + ym + xm * skew_tan, xm, z_soffit + zm),
                bucket_key="super",
                group_filter=(lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() not in ("deck_slab", "crash_barrier")) if explicit_deck_override else None,
            )
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=32,
                group_filter=None if explicit_deck_override else (lambda sg_i: str(((sg_i.get("bar_line") or {}).get("sub_domain")) or "").lower() == "crash_barrier" or str(sg_i.get("mark") or "").upper().startswith("CB")),
                girder_deck_slab_mode=True,
            )
        elif btype != "susp":
            # Steel Composite / Truss / Arch / Cable-Stayed RCC Deck Slab + Crash Barriers
            _emit_component(
                "solid_slab",
                {"slW": W, "slD": max(180.0, ds), "slL": L_sp, "cbW": cb_w_mm, "cbH": cb_h_mm, "camberDropMm": camber_drop_mm},
                lambda xm, ym, zm, xmc=x_mid, zdb=z_deck_bot: (xmc + ym + xm * skew_tan, xm, zdb + zm),
                bucket_key="deck",
                max_draw_per_group=36,
                girder_deck_slab_mode=True,
            )

        # End & Intermediate Cross-Girders / Diaphragms on `psci` and `tbeam`
        if btype in ("psci", "tbeam") and ctx.girder_y_mm and len(ctx.girder_y_mm) >= 2:
            y_min_g = float(min(ctx.girder_y_mm))
            y_max_g = float(max(ctx.girder_y_mm))
            y_mid_g = 0.5 * (y_min_g + y_max_g)
            cg_l_mm = max(1800.0, y_max_g - y_min_g)
            h_xg_mm = max(500.0, D_sup - ds - 140.0)
            z_bot_xg = z_deck_bot - h_xg_mm
            brg_off = 750.0 if L_sp >= 25000.0 else 500.0
            x_brg0 = xs0 + brg_off
            x_brg1 = xs1 - brg_off
            xg_stations: list[tuple[float, bool]] = [(x_brg0, True), (x_brg1, True)]
            n_int_d = int(getattr(ctx, "n_int_diaph", 0) or (1 if L_sp >= 28000.0 else 0))
            for d_i in range(1, n_int_d + 1):
                xg_stations.append((x_brg0 + (x_brg1 - x_brg0) * d_i / float(n_int_d + 1), False))
            for xd, is_end in xg_stations:
                bw_xg = (320.0 if btype == "psci" else 350.0) if is_end else (250.0 if btype == "psci" else 280.0)
                _emit_component(
                    "cross_girder",
                    {"cgL": cg_l_mm, "cgB": bw_xg, "cgD": h_xg_mm},
                    lambda xm, ym, zm, xdc=xd, ymc=y_mid_g, zbx=z_bot_xg: (xdc + ym + (ymc + xm) * skew_tan, ymc + xm, zbx + zm),
                    bucket_key="super",
                    max_draw_per_group=20,
                )

    # 2. PIER CAPS, PIER SHAFTS & PIER FOUNDATIONS
    cap_w_p = float(ctx.pier_cap_w_long_mm or 2100.0)
    cap_l_p = float(ctx.pier_cap_l_trans_mm or (W - 600.0))
    cap_h_p = float(ctx.pier_cap_h_mm or 1350.0)
    fnd_kind_p = str(ctx.pier_found_kind or "pile").lower()

    for pr in geom_meta["piers_geom"]:
        xp = float(pr["xp"])
        z_pfnd_top = float(pr["z_pfnd_top"])
        z_cap_bot = float(pr["z_cap_bot"])
        h_shaft = max(1200.0, z_cap_bot - z_pfnd_top)

        # Pier Cap cage
        _emit_component(
            "pier_cap",
            {"capL": cap_l_p, "capW": cap_w_p, "capD": cap_h_p},
            lambda xm, ym, zm, xpc=xp, zcb=z_cap_bot: (xpc + ym + xm * skew_tan, xm, zcb + zm),
            bucket_key="pier",
        )
        # Pier Shaft cage
        if pr["is_wall"]:
            _emit_component(
                "pier_rect",
                {"bx": float(ctx.pier_wall_w_mm or cap_l_p * 0.80), "by": float(ctx.pier_wall_t_mm or 1200.0), "hz": h_shaft},
                lambda xm, ym, zm, xpc=xp, zpb=z_pfnd_top: (xpc + ym + xm * skew_tan, xm, zpb + zm),
                bucket_key="pier",
            )
        else:
            col_ys = list(ctx.pier_col_y_mm) if ctx.pier_col_y_mm else ([-2200.0, 2200.0] if ctx.pier_n_cols >= 2 else [0.0])
            _emit_component(
                "pier_circ",
                {"dia": float(ctx.pier_col_dia_mm or 1200.0), "hz": h_shaft, "colYmm": col_ys},
                lambda xm, ym, zm, xpc=xp, zpb=z_pfnd_top: (xpc + ym + xm * skew_tan, xm, zpb + zm),
                bucket_key="pier",
            )
        # Pier Foundation cage
        f_w = float(ctx.pier_cap_fnd_w_mm or 4200.0)
        f_l = float(ctx.pier_cap_fnd_l_mm or cap_l_p)
        f_h = float(ctx.pier_cap_fnd_h_mm or 1500.0)
        z_fbot = z_pfnd_top - f_h
        if "well" in fnd_kind_p:
            wd = max(3500.0, float(ctx.well_outer_d_mm or 6000.0))
            wh = float(ctx.pier_pile_len_mm or 12000.0)
            _emit_component(
                "well_caisson",
                {"wellDia": wd, "steinT": round(wd * 0.16), "wellH": wh, "capD": f_h},
                lambda xm, ym, zm, xpc=xp, zb=(z_fbot - wh): (xpc + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=26,
            )
        elif "open" in fnd_kind_p or "raft" in fnd_kind_p:
            _emit_component(
                "open_footing",
                {"ftX": f_w, "ftY": f_l, "ftD": f_h},
                lambda xm, ym, zm, xpc=xp, zb=z_fbot: (xpc + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=28,
            )
        else:
            p_dia = float(ctx.pier_pile_dia_mm or 1200.0)
            p_len = float(ctx.pier_pile_len_mm or 14000.0)
            nx = max(1, int(ctx.pier_pile_n_long or 2))
            ny = max(1, int(ctx.pier_pile_n_trans or 3))
            px_s = max(0.0, f_w - 2.0 * p_dia)
            py_s = max(0.0, f_l - 2.0 * p_dia)
            xs_p = [0.0] if nx == 1 else [-0.5 * px_s + i * (px_s / (nx - 1)) for i in range(nx)]
            ys_p = [0.0] if ny == 1 else [-0.5 * py_s + j * (py_s / (ny - 1)) for j in range(ny)]
            p_centers = [[dxp, dyp] for dxp in xs_p for dyp in ys_p]
            _emit_component(
                "pile_cap",
                {"pcX": f_w, "pcY": f_l, "pcD": f_h, "pileDia": p_dia, "pileLen": p_len, "pileCentersMm": p_centers},
                lambda xm, ym, zm, xpc=xp, zb=z_fbot: (xpc + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=26,
            )

    # 3. ABUTMENTS & ABUTMENT FOUNDATIONS (A1 & A2)
    fnd_kind_a = str(ctx.abut_found_kind or "pile").lower()
    for ab in geom_meta["abuts_geom"]:
        xa = float(ab["xa"])
        sgn_b = float(ab["sgn_back"])
        z_af_top = float(ab["z_afnd_top"])
        z_ab_cbot = float(ab["z_ab_cap_bot"])
        h_ab = max(1800.0, z_ab_cbot - z_af_top)
        _emit_component(
            "abutment",
            {"abL": W, "abH": h_ab, "abT": float(ctx.abut_stem_t_mm or 900.0), "capH": float(ctx.abut_cap_h_mm or 900.0)},
            lambda xm, ym, zm, xac=xa, sb=sgn_b, z0a=z_af_top: (xac + sb * xm + ym * skew_tan, ym, z0a + zm),
            bucket_key="abut",
            max_draw_per_group=28,
        )
        af_w = float(ctx.abut_cap_fnd_w_mm or 3600.0)
        af_l = float(ctx.abut_cap_fnd_l_mm or W)
        af_h = float(ctx.abut_cap_fnd_h_mm or 1200.0)
        z_af_bot = z_af_top - af_h
        if "open" in fnd_kind_a or "raft" in fnd_kind_a:
            _emit_component(
                "open_footing",
                {"ftX": af_w, "ftY": af_l, "ftD": af_h},
                lambda xm, ym, zm, xac=(xa + sgn_b * 200.0), zb=z_af_bot: (xac + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=24,
            )
        elif "pile" in fnd_kind_a:
            ap_dia = float(ctx.abut_pile_dia_mm or 1000.0)
            ap_len = float(ctx.abut_pile_len_mm or 12000.0)
            nx = max(1, int(ctx.abut_pile_n_long or 2))
            ny = max(1, int(ctx.abut_pile_n_trans or 3))
            px_s = max(0.0, af_w - 2.0 * ap_dia)
            py_s = max(0.0, af_l - 2.0 * ap_dia)
            xs_p = [0.0] if nx == 1 else [-0.5 * px_s + i * (px_s / (nx - 1)) for i in range(nx)]
            ys_p = [0.0] if ny == 1 else [-0.5 * py_s + j * (py_s / (ny - 1)) for j in range(ny)]
            p_centers = [[dxp, dyp] for dxp in xs_p for dyp in ys_p]
            _emit_component(
                "pile_cap",
                {"pcX": af_w, "pcY": af_l, "pcD": af_h, "pileDia": ap_dia, "pileLen": ap_len, "pileCentersMm": p_centers},
                lambda xm, ym, zm, xac=(xa + sgn_b * 200.0), zb=z_af_bot: (xac + xm + ym * skew_tan, ym, zb + zm),
                bucket_key="found",
                max_draw_per_group=22,
            )

    return {
        "templates_used": used_templates,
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
    geom_meta = _build_3d_concrete_bridge(sc, ctx, z_ref_m=z_ref_m)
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
        rebar_meta = {"templates_used": {}, "total_rebar_kg": 0.0, "total_pt_strand_kg": 0.0, "bbs_by_component": {}}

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
        "entity_counts": {
            "concrete_meshes": sc.concrete_meshes,
            "rebar_polylines": sc.rebar_polylines,
            "rebar_vertices": sc.rebar_vertices,
            "total_entities": sc.concrete_meshes + sc.rebar_polylines,
        },
        "layer_summary": sc.layer_counts,
        "autocad_tips": tips,
    }
