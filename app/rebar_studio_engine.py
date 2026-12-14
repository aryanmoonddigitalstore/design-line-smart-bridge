"""Design Line Smart Bridge v4.14 — 8-Component 3D Rebar Studio & AutoCAD R2018 2D GFC DXF Engine.

Integrates & expands the Google Drive Research Blueprint (`02_COMPLETE_RESEARCH_MIDAS_NX_3D_REBAR.md`
& `bridge_rebar_studio_engine.py`, Directive K-35) across ALL 8 Indian IRC:112-2020 / IS:2502 / SP:34
bridge reinforcement components while strictly enforcing:
  - K-26.3: 3D Rebar is ALWAYS pure wireframe 3DPOLYLINE / THREE.LineSegments (ZERO solid cylinders).
  - K-34:   Exact IS:2502 bar shapes — true 135° closed seismic stirrup hooks, 135° helical spirals,
            radially inward 90° pile/pier top cap hooks, inward-bent box culvert end-wall verticals,
            tapered-corbel-safe Dirt-Wall U-bars, straight Shape-A internal cut-offs, 0 protrusions.
  - D-24:   AutoCAD R2018 2D GFC `.dxf` ($INSUNITS = 4 mm) with native `LEADER` arrowheads + circular
            Bar-Mark bubbles, chained & overall `LINEAR` `DIMENSION`s (`dimlfac = 1/scale`), `AR-CONC`
            hatching, AND a Vector Bent-Bar Shape Sketch inside every row of the `IS:2502` BBS table!
"""
from __future__ import annotations

import io
import math
import zipfile
from dataclasses import asdict, dataclass
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

ALL_COMPONENTS: dict[str, str] = {
    "tbeam_3g": "Multi-Girder RCC T-Beam Deck (Girders + Slab + Skin + 135° Stirrups)",
    "psci_girder": "Precast PSC I-Girder / Bulb-T + Deck Slab (End-Block Bursting + PT Ducts)",
    "psc_box_1cell": "Hollow Single-Cell PSC Box Girder (Top/Bot Slabs + Void-Safe Twin Webs)",
    "cross_girder": "RCC End / Intermediate Cross-Girder & Jacking Diaphragm",
    "pier_rect": "Rectangular / Wall RCC Pier Column (Inward L-Bars + 135° Ties + Cross-Links)",
    "pier_circ": "Circular RCC Pier Column (Radial Bars + 135° Helical Spiral)",
    "box_2cell": "Multi-Cell RCC Box Culvert (Slabs + Inward End-Walls + 45° Haunches)",
    "pier_cap": "Hammerhead / Multi-Column Tapered Pier Cap (Hogging + Soffit + 4L Stirrups)",
    "pile_cap": "RCC Pile Cap & Bored Piles (2-Way U-Mats + Inward Pile Top Hooks + Spiral)",
    "open_footing": "RCC Open Spread Footing / Raft + Pier Starter Dowels",
    "well_caisson": "Circular Hollow RCC Well Foundation (Steining + Cutting Curb + Well Cap)",
    "abutment": "Concentric Wall Abutment + Dirt Wall + Corbel Bracket + Return-Wall Corner",
    "solid_slab": "RCC Solid Slab Deck + M40 New Jersey Crash Barrier",
}


@dataclass
class StudioBarGroup:
    mark: str
    role: str
    member: str
    description: str
    shape_code: str
    dia_mm: float
    alt_dia_mm: float
    count: int
    spacing_mm: float
    cut_length_m: float
    unit_wt_kg_m: float
    total_wt_kg: float
    polylines_3d_mm: list[list[tuple[float, float, float]]]


def round_up_25mm(length_mm: float) -> float:
    return math.ceil(max(300.0, float(length_mm)) / 25.0) * 25.0 / 1000.0


def unit_wt(dia_mm: float) -> float:
    return round((float(dia_mm) ** 2) / 162.162, 3)


def poly_len_mm(pts: list[tuple[float, float, float]]) -> float:
    if len(pts) < 2:
        return 0.0
    tot = 0.0
    for i in range(len(pts) - 1):
        dx = pts[i + 1][0] - pts[i][0]
        dy = pts[i + 1][1] - pts[i][1]
        dz = pts[i + 1][2] - pts[i][2]
        tot += math.sqrt(dx * dx + dy * dy + dz * dz)
    return tot


def _closed_stirrup_yz_3d(x: float, y0: float, z0: float, y1: float, z1: float, dia_mm: float) -> list[tuple[float, float, float]]:
    """IS:2502 / IS:13920 closed stirrup in Y-Z plane with true 135° inward seismic hooks at top-right."""
    hk = max(10.0 * dia_mm, 75.0) * 0.7071
    r = min(max(2.0 * dia_mm, 24.0), 0.22 * min(abs(y1 - y0), abs(z1 - z0)))
    yc, zc = y1 - r, z1 - r
    pts: list[tuple[float, float, float]] = [
        (x - 0.6 * dia_mm, yc + r * 0.7071 - hk, zc + r * 0.7071 - hk),
        (x - 0.3 * dia_mm, yc + r * 0.7071, zc + r * 0.7071),
        (x, yc, z1),
        (x, y0 + r, z1),
        (x, y0, z1 - r),
        (x, y0, z0 + r),
        (x, y0 + r, z0),
        (x, y1 - r, z0),
        (x, y1, z0 + r),
        (x + 0.3 * dia_mm, y1, zc),
        (x + 0.6 * dia_mm, yc - r * 0.7071, zc + r * 0.7071),
        (x + 0.6 * dia_mm, yc - r * 0.7071 - hk, zc + r * 0.7071 - hk),
    ]
    return pts


def _closed_tie_xy_3d(x0: float, y0: float, x1: float, y1: float, z: float, dia_mm: float) -> list[tuple[float, float, float]]:
    """IS:2502 / IS:13920 closed column tie in X-Y plane with true 135° inward seismic hooks."""
    hk = max(10.0 * dia_mm, 75.0) * 0.7071
    r = min(max(2.0 * dia_mm, 24.0), 0.22 * min(abs(x1 - x0), abs(y1 - y0)))
    xc, yc = x1 - r, y1 - r
    return [
        (xc + r * 0.7071 - hk, yc + r * 0.7071 - hk, z - 0.5 * dia_mm),
        (xc + r * 0.7071, yc + r * 0.7071, z - 0.2 * dia_mm),
        (xc, y1, z),
        (x0 + r, y1, z),
        (x0, y1 - r, z),
        (x0, y0 + r, z),
        (x0 + r, y0, z),
        (x1 - r, y0, z),
        (x1, y0 + r, z),
        (x1, yc, z + 0.2 * dia_mm),
        (xc - r * 0.7071, yc + r * 0.7071, z + 0.5 * dia_mm),
        (xc - r * 0.7071 - hk, yc + r * 0.7071 - hk, z + 0.5 * dia_mm),
    ]


def _helical_spiral_3d(cx: float, cy: float, radius: float, z0: float, z1: float, pitch: float, dia_mm: float) -> list[tuple[float, float, float]]:
    """IRC:112 Cl. 16.2.3 helical spiral with 1.5 flat anchor turns & tangent 135° inward hooks."""
    hk = min(radius * 0.45, max(10.0 * dia_mm, 75.0))
    pts: list[tuple[float, float, float]] = [
        (cx + radius - hk * 0.85, cy - hk * 0.50, z0),
        (cx + radius - hk * 0.25, cy - hk * 0.20, z0),
    ]
    seg_per_turn = 20
    # Bottom 1.25 flat turns
    for k in range(int(1.25 * seg_per_turn)):
        a = 2.0 * math.pi * k / seg_per_turn
        pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z0))
    turns = max(2.0, (z1 - z0) / max(60.0, pitch))
    total_steps = min(480, int(turns * seg_per_turn))
    a0 = 2.0 * math.pi * 1.25
    for k in range(total_steps + 1):
        u = k / max(1, total_steps)
        a = a0 + u * turns * 2.0 * math.pi
        pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z0 + u * (z1 - z0)))
    af = a0 + turns * 2.0 * math.pi
    for k in range(1, int(1.25 * seg_per_turn) + 1):
        a = af + 2.0 * math.pi * k / seg_per_turn
        pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z1))
    ae = af + 2.0 * math.pi * 1.25
    tx, ty = -math.sin(ae), math.cos(ae)
    rx, ry = -math.cos(ae), -math.sin(ae)
    pts.append((cx + radius * math.cos(ae) + 0.35 * hk * tx + 0.35 * hk * rx, cy + radius * math.sin(ae) + 0.35 * hk * ty + 0.35 * hk * ry, z1))
    pts.append((cx + radius * math.cos(ae) + 0.65 * hk * tx + 0.85 * hk * rx, cy + radius * math.sin(ae) + 0.65 * hk * ty + 0.85 * hk * ry, z1))
    return pts


def _bbs_vector_shape_pts(shape_code: str, x0: float, y_mid: float, w: float, h: float) -> list[tuple[float, float]]:
    """Normalized 2D bent-bar polyline inside BBS cell [x0..x0+w, y_mid-h/2..y_mid+h/2] per D-24 / IS:2502."""
    sc = (shape_code or "00").upper()
    xl, xr = x0 + 0.08 * w, x0 + 0.92 * w
    yb, yt = y_mid - 0.34 * h, y_mid + 0.34 * h
    if sc.startswith("11"):  # 90° L-Hook
        return [(xl, yt), (xl, yb), (xr, yb)]
    if sc.startswith("21"):  # U-Bar / Double-L
        return [(xl, yt), (xl, yb), (xr, yb), (xr, yt)]
    if sc.startswith("41"):  # 45° Cranked / Bent-up
        xm1 = x0 + 0.24 * w
        xm2 = x0 + 0.34 * w
        xm3 = x0 + 0.66 * w
        xm4 = x0 + 0.76 * w
        return [(xl, yt - 0.22 * h), (xl, yt), (xm1, yt), (xm2, yb), (xm3, yb), (xm4, yt), (xr, yt), (xr, yt - 0.22 * h)]
    if sc.startswith("51"):  # Closed 135° Seismic Stirrup
        xs0, xs1 = x0 + 0.26 * w, x0 + 0.74 * w
        return [
            (xs1 - 0.12 * w, yt - 0.26 * h), (xs1, yt), (xs0, yt),
            (xs0, yb), (xs1, yb), (xs1, yt - 0.05 * h), (xs1 - 0.14 * w, yt - 0.30 * h),
        ]
    if sc.startswith("31"):  # Cross-link (135° + 90°/135°)
        return [(xl + 0.08 * w, yb + 0.05 * h), (xl, y_mid), (xr, y_mid), (xr - 0.08 * w, yt - 0.05 * h)]
    if sc.startswith("77"):  # Helical Spiral
        pts: list[tuple[float, float]] = []
        for k in range(25):
            u = k / 24.0
            xx = xl + u * (xr - xl)
            yy = y_mid + 0.32 * h * math.sin(u * 4.0 * math.pi)
            pts.append((xx, yy))
        return pts
    return [(xl, y_mid), (xr, y_mid)]  # 00 Straight


# =============================================================================
# AUTOCAD R2018 2D GFC DRAFTER (Native LEADERs, Associative DIMs & Vector BBS)
# =============================================================================
class StudioGFCDrafter:
    """AutoCAD R2018 GFC sheet builder ($INSUNITS = 4 mm, native LEADER + Vector BBS)."""

    def __init__(self, drawing_title: str, member_code: str, concrete_grade: str = "M35", steel_grade: str = "Fe500D") -> None:
        self.doc = ezdxf.new("R2018", setup=True)
        self.doc.header["$INSUNITS"] = 4
        self.doc.header["$MEASUREMENT"] = 1
        self.doc.header["$LWDISPLAY"] = 0
        self.msp = self.doc.modelspace()
        self.drawing_title = drawing_title
        self.member_code = member_code
        self.concrete_grade = concrete_grade
        self.steel_grade = steel_grade
        self._setup_layers_and_styles()

    def _setup_layers_and_styles(self) -> None:
        if "CENTER" not in self.doc.linetypes:
            self.doc.linetypes.add("CENTER", pattern=[1.0, 0.6, -0.15, 0.15, -0.15])
        if "DASHED" not in self.doc.linetypes:
            self.doc.linetypes.add("DASHED", pattern=[0.6, 0.4, -0.2])
        layer_defs = [
            ("CONCRETE", 7, "CONTINUOUS", 25),
            ("HATCH_CONC", 8, "CONTINUOUS", 9),
            ("CENTERLINE", 4, "CENTER", 13),
            ("REBAR_MAIN", 1, "CONTINUOUS", 30),
            ("REBAR_SEC", 6, "CONTINUOUS", 20),
            ("REBAR_TIE", 4, "CONTINUOUS", 20),
            ("REBAR_LINK", 3, "CONTINUOUS", 20),
            ("BBS_SHAPE", 4, "CONTINUOUS", 20),
            ("DIM", 3, "CONTINUOUS", 15),
            ("LEADER", 7, "CONTINUOUS", 15),
            ("TEXT", 7, "CONTINUOUS", 15),
            ("TITLEBLOCK", 7, "CONTINUOUS", 20),
        ]
        for name, color, lt, lw in layer_defs:
            if name not in self.doc.layers:
                self.doc.layers.add(name, color=color, linetype=lt, lineweight=lw)

        ds = self.doc.dimstyles.new("BRIDGE_MM")
        ds.dxf.dimtxt = 82.0
        ds.dxf.dimasz = 72.0
        ds.dxf.dimexe = 60.0
        ds.dxf.dimexo = 45.0
        ds.dxf.dimgap = 32.0
        ds.dxf.dimdec = 0
        ds.dxf.dimclrd = 3
        ds.dxf.dimclre = 3
        ds.dxf.dimclrt = 7

        ds_ldr = self.doc.dimstyles.new("BRIDGE_LEADER")
        ds_ldr.dxf.dimasz = 85.0
        ds_ldr.dxf.dimclrd = 7

    def add_concrete_poly(self, pts_2d: list[tuple[float, float]], hatch: bool = False, hatch_scale: float = 4.0) -> None:
        closed = pts_2d if pts_2d[0] == pts_2d[-1] else pts_2d + [pts_2d[0]]
        self.msp.add_lwpolyline(closed, dxfattribs={"layer": "CONCRETE"})
        if hatch:
            h = self.msp.add_hatch(color=8, dxfattribs={"layer": "HATCH_CONC"})
            h.set_pattern_fill("AR-CONC", scale=hatch_scale)
            h.paths.add_polyline_path(closed[:-1], is_closed=True)

    def add_dim_h(self, p1: tuple[float, float], p2: tuple[float, float], y_base: float, scale_factor: float = 1.0) -> None:
        if abs(p2[0] - p1[0]) < 1.0:
            return
        ov = {"dimlfac": round(1.0 / scale_factor, 6)} if abs(scale_factor - 1.0) > 1e-6 else {}
        d = self.msp.add_linear_dim(base=(0.5 * (p1[0] + p2[0]), y_base), p1=p1, p2=p2, angle=0, dimstyle="BRIDGE_MM", override=ov, dxfattribs={"layer": "DIM"})
        d.render()

    def add_dim_v(self, p1: tuple[float, float], p2: tuple[float, float], x_base: float, scale_factor: float = 1.0) -> None:
        if abs(p2[1] - p1[1]) < 1.0:
            return
        ov = {"dimlfac": round(1.0 / scale_factor, 6)} if abs(scale_factor - 1.0) > 1e-6 else {}
        d = self.msp.add_linear_dim(base=(x_base, 0.5 * (p1[1] + p2[1])), p1=p1, p2=p2, angle=90, dimstyle="BRIDGE_MM", override=ov, dxfattribs={"layer": "DIM"})
        d.render()

    def add_dim_chain_h(self, pts: list[tuple[float, float]], y_base: float, scale_factor: float = 1.0) -> None:
        for i in range(len(pts) - 1):
            self.add_dim_h(pts[i], pts[i + 1], y_base, scale_factor=scale_factor)

    def add_dim_chain_v(self, pts: list[tuple[float, float]], x_base: float, scale_factor: float = 1.0) -> None:
        for i in range(len(pts) - 1):
            self.add_dim_v(pts[i], pts[i + 1], x_base, scale_factor=scale_factor)

    def add_leader_callout(
        self,
        tip: tuple[float, float],
        elbow: tuple[float, float],
        mark: str,
        label: str,
        side: str = "right",
        shelf_len: float = 310.0,
        bubble_r: float = 105.0,
    ) -> None:
        sx = elbow[0] + shelf_len if side == "right" else elbow[0] - shelf_len
        shelf_end = (sx, elbow[1])
        ldr = self.msp.add_leader(vertices=[tip, elbow, shelf_end], dimstyle="BRIDGE_LEADER", dxfattribs={"layer": "LEADER"})
        ldr.dxf.has_arrowhead = 1
        bx = sx + bubble_r if side == "right" else sx - bubble_r
        self.msp.add_circle((bx, elbow[1]), radius=bubble_r, dxfattribs={"layer": "LEADER"})
        self.msp.add_text(mark, height=bubble_r * 0.78, dxfattribs={"layer": "TEXT"}).set_placement((bx, elbow[1]), align=TextEntityAlignment.MIDDLE_CENTER)
        tx = bx + bubble_r + 55.0 if side == "right" else bx - bubble_r - 55.0
        align = TextEntityAlignment.MIDDLE_LEFT if side == "right" else TextEntityAlignment.MIDDLE_RIGHT
        clean_lbl = str(label).replace("Ø", "T").replace("°", " deg")
        self.msp.add_text(clean_lbl, height=80.0, dxfattribs={"layer": "TEXT"}).set_placement((tx, elbow[1]), align=align)

    def add_bbs_table(self, origin: tuple[float, float], groups: list[StudioBarGroup]) -> float:
        """Draws formal IS:2502 BBS schedule WITH vector bent-bar sketches in the Shape column (D-24)."""
        tx0, ty0 = origin
        col_w = [400.0, 2150.0, 760.0, 820.0, 460.0, 420.0, 560.0, 500.0, 640.0]
        headers = ["MARK", "DESCRIPTION", "CODE", "VECTOR SHAPE", "DIA", "NOS", "CUT L(m)", "WT/m", "TOTAL(kg)"]
        row_h = 250.0
        total_w = sum(col_w)
        total_kg = round(sum(g.total_wt_kg for g in groups), 2)

        self.msp.add_text(
            "BAR BENDING SCHEDULE (BBS) — AS PER IS:2502 & IRC:112-2020 (WITH VECTOR BAR SHAPES)",
            height=115.0,
            dxfattribs={"layer": "TEXT"},
        ).set_placement((tx0, ty0 + 150.0))

        # Header row
        self.msp.add_line((tx0, ty0), (tx0 + total_w, ty0), dxfattribs={"layer": "TITLEBLOCK"})
        self.msp.add_line((tx0, ty0 - row_h), (tx0 + total_w, ty0 - row_h), dxfattribs={"layer": "TITLEBLOCK"})
        xc = tx0
        for c_idx, h_txt in enumerate(headers):
            self.msp.add_line((xc, ty0), (xc, ty0 - row_h), dxfattribs={"layer": "TITLEBLOCK"})
            self.msp.add_text(h_txt, height=64.0, dxfattribs={"layer": "TEXT"}).set_placement(
                (xc + 30.0, ty0 - 0.5 * row_h), align=TextEntityAlignment.MIDDLE_LEFT
            )
            xc += col_w[c_idx]
        self.msp.add_line((tx0 + total_w, ty0), (tx0 + total_w, ty0 - row_h), dxfattribs={"layer": "TITLEBLOCK"})

        for r_idx, g in enumerate(groups, start=1):
            y_top = ty0 - r_idx * row_h
            y_bot = y_top - row_h
            y_mid = 0.5 * (y_top + y_bot)
            self.msp.add_line((tx0, y_bot), (tx0 + total_w, y_bot), dxfattribs={"layer": "TITLEBLOCK"})
            dia_lbl = f"T{int(g.dia_mm)}/T{int(g.alt_dia_mm)}" if g.alt_dia_mm > 0 else f"T{int(g.dia_mm)}"
            vals = [
                g.mark,
                g.description.replace("°", " deg").replace("Ø", "T")[:36],
                g.shape_code[:14],
                "",  # Vector Shape drawn directly via LWPOLYLINE!
                dia_lbl,
                str(g.count),
                f"{g.cut_length_m:.3f}",
                f"{g.unit_wt_kg_m:.3f}",
                f"{g.total_wt_kg:.2f}",
            ]
            xc = tx0
            for c_idx, val in enumerate(vals):
                self.msp.add_line((xc, y_top), (xc, y_bot), dxfattribs={"layer": "TITLEBLOCK"})
                if c_idx == 3:
                    vpts = _bbs_vector_shape_pts(g.shape_code, xc + 40.0, y_mid, col_w[c_idx] - 80.0, row_h * 0.80)
                    self.msp.add_lwpolyline(vpts, dxfattribs={"layer": "BBS_SHAPE"})
                else:
                    self.msp.add_text(val, height=60.0, dxfattribs={"layer": "TEXT"}).set_placement(
                        (xc + 30.0, y_mid), align=TextEntityAlignment.MIDDLE_LEFT
                    )
                xc += col_w[c_idx]
            self.msp.add_line((tx0 + total_w, y_top), (tx0 + total_w, y_bot), dxfattribs={"layer": "TITLEBLOCK"})

        # Total row
        yt_f = ty0 - (len(groups) + 1) * row_h
        yb_f = yt_f - row_h
        self.msp.add_line((tx0, yb_f), (tx0 + total_w, yb_f), dxfattribs={"layer": "TITLEBLOCK"})
        self.msp.add_line((tx0, yt_f), (tx0, yb_f), dxfattribs={"layer": "TITLEBLOCK"})
        self.msp.add_line((tx0 + total_w - col_w[-1], yt_f), (tx0 + total_w - col_w[-1], yb_f), dxfattribs={"layer": "TITLEBLOCK"})
        self.msp.add_line((tx0 + total_w, yt_f), (tx0 + total_w, yb_f), dxfattribs={"layer": "TITLEBLOCK"})
        self.msp.add_text("TOTAL REINFORCEMENT STEEL WEIGHT (kg)", height=68.0, dxfattribs={"layer": "TEXT"}).set_placement(
            (tx0 + 430.0, 0.5 * (yt_f + yb_f)), align=TextEntityAlignment.MIDDLE_LEFT
        )
        self.msp.add_text(f"{total_kg:.2f}", height=70.0, dxfattribs={"layer": "TEXT"}).set_placement(
            (tx0 + total_w - col_w[-1] + 30.0, 0.5 * (yt_f + yb_f)), align=TextEntityAlignment.MIDDLE_LEFT
        )
        return total_kg

    def add_border_and_titleblock(
        self,
        xmin: float,
        ymin: float,
        xmax: float,
        ymax: float,
        conc_vol_m3: float,
        total_steel_kg: float,
        cover_note: str,
    ) -> None:
        self.msp.add_lwpolyline([(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax), (xmin, ymin)], dxfattribs={"layer": "TITLEBLOCK"})
        tb_w, tb_h = 5100.0, 1380.0
        tx0, ty0 = xmax - tb_w, ymin
        self.msp.add_lwpolyline([(tx0, ty0), (xmax, ty0), (xmax, ty0 + tb_h), (tx0, ty0 + tb_h), (tx0, ty0)], dxfattribs={"layer": "TITLEBLOCK"})
        ratio = total_steel_kg / max(conc_vol_m3, 0.01)
        self.msp.add_text("DESIGN LINE SMART BRIDGE STUDIO v4.14", height=118.0, dxfattribs={"layer": "TEXT"}).set_placement((tx0 + 140.0, ty0 + 1140.0))
        self.msp.add_text(f"DRAWING: {self.drawing_title}", height=80.0, dxfattribs={"layer": "TEXT"}).set_placement((tx0 + 140.0, ty0 + 880.0))
        self.msp.add_text(f"COMPONENT: {self.member_code} | CODE: IRC:112-2020, IS:2502 & SP:34", height=80.0, dxfattribs={"layer": "TEXT"}).set_placement((tx0 + 140.0, ty0 + 630.0))
        self.msp.add_text(f"CONCRETE: {self.concrete_grade} ({conc_vol_m3:.2f} m3) | STEEL: {self.steel_grade} ({total_steel_kg:.1f} kg = {ratio:.1f} kg/m3)", height=80.0, dxfattribs={"layer": "TEXT"}).set_placement((tx0 + 140.0, ty0 + 380.0))
        self.msp.add_text(f"CLEAR COVER: {cover_note} | ALL DIMENSIONS IN MILLIMETERS", height=76.0, dxfattribs={"layer": "TEXT"}).set_placement((tx0 + 140.0, ty0 + 140.0))

        nx, ny = xmin + 260.0, ymin + 1160.0
        notes = [
            "GENERAL REINFORCEMENT NOTES (IRC:112-2020 / IS:2502 / SP:34):",
            "1. ALL DIMENSIONS ARE IN MILLIMETERS; DO NOT SCALE FROM DRAWING.",
            f"2. TMT REINFORCEMENT: {self.steel_grade} CONFORMING TO IS:1786.",
            "3. CLOSED STIRRUPS & TIES: 135-DEG SEISMIC INWARD HOOKS (TAIL >= MAX(10d, 75mm)).",
            "4. FREE-END PILE / PIER / END-WALL 90-DEG HOOKS BENT STRICTLY INWARD INTO CORE.",
            "5. CUTTING LENGTHS ROUNDED UP TO NEAREST 25 mm PER IS:2502 CL. 5.1.",
        ]
        for idx, line in enumerate(notes):
            self.msp.add_text(line, height=82.0 if idx == 0 else 70.0, dxfattribs={"layer": "TEXT"}).set_placement((nx, ny - idx * 190.0))

    def to_dxf_string(self) -> str:
        buf = io.StringIO()
        self.doc.write(buf)
        return buf.getvalue()


# =============================================================================
# DEFAULT TEMPLATES & DYNAMIC LAYER RESOLVER FOR ALL 8 COMPONENTS
# =============================================================================
def default_spec_for_component(component: str) -> dict[str, Any]:
    """IRC:112-2020 / IRC:78-2014 / IRC:SP:114-2018 / IS:2502 / MoRTH Verified Default Template for ALL 13 Bridge Components (K-64 single-sourced from rebar_builtin_catalog)."""
    from app.rebar_builtin_catalog import default_studio_spec_from_catalog
    return default_studio_spec_from_catalog(component)


def _find_layer(layers: list[dict[str, Any]], role: str, fallback: dict[str, Any]) -> dict[str, Any]:
    for ly in layers:
        if ly.get("role") == role and ly.get("visible", True):
            return ly
    return fallback


def build_component_gfc_and_3d(req: dict[str, Any]) -> dict[str, Any]:
    """Builds 3D IS:2502 wireframe polylines + 2D AutoCAD R2018 GFC DXF + Vector BBS for any of the 8 components."""
    cid = str(req.get("component") or req.get("activeComp") or "tbeam_3g")
    if cid not in ALL_COMPONENTS:
        cid = "tbeam_3g"
    base = default_spec_for_component(cid)
    c_grade = str(req.get("concreteGrade") or base["concreteGrade"])
    s_grade = str(req.get("steelGrade") or base["steelGrade"])
    cov = float(req.get("cover") or base["cover"])
    p = {**base["params"], **(req.get("params") or {})}
    raw_in = req.get("layers")
    if isinstance(raw_in, list) and req.get("allow_empty_layers"):
        raw_layers = [ly for ly in raw_in if ly.get("visible", True)]
    else:
        raw_layers = [ly for ly in (raw_in or base["layers"]) if ly.get("visible", True)]
        if not raw_layers:
            raw_layers = base["layers"]

    groups: list[StudioBarGroup] = []
    conc_vol_m3 = 6.0

    # =========================================================================
    # 1. tbeam_3g: Multi-Girder RCC T-Beam Superstructure
    # =========================================================================
    if cid == "tbeam_3g":
        W = float(p.get("deckW", 8500))
        D = float(p.get("girderD", 1600))
        wb = float(p.get("webB", 400))
        st = float(p.get("slabT", 225))
        L = float(p.get("span", 18000))
        nG = max(2, int(p.get("nGirders", 3)))
        web_h = max(400.0, D - st)
        sp_g = (W - 1900.0) / max(1, nG - 1) if nG > 1 else 0.0
        g_xs = [-0.5 * (nG - 1) * sp_g + i * sp_g for i in range(nG)]
        conc_vol_m3 = round(((W * st + nG * wb * web_h) * L) / 1e9, 2)

        dxf = StudioGFCDrafter(f"{nG}-GIRDER RCC T-BEAM DECK — CROSS-SECTION & VECTOR BBS", f"TBEAM_{nG}G_{int(L/1000)}M", c_grade, s_grade)
        hw = 0.5 * W
        sec_pts: list[tuple[float, float]] = [(-hw, D), (hw, D), (hw, web_h)]
        for gx in reversed(g_xs):
            sec_pts.extend([(gx + 0.5 * wb, web_h), (gx + 0.5 * wb, 0.0), (gx - 0.5 * wb, 0.0), (gx - 0.5 * wb, web_h)])
        sec_pts.append((-hw, web_h))
        dxf.add_concrete_poly(sec_pts, hatch=True, hatch_scale=5.0)
        for gx in g_xs:
            dxf.msp.add_line((gx, -220), (gx, D + 220), dxfattribs={"layer": "CENTERLINE"})

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 25))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 150))
            mode = str(ly.get("mode", "count"))
            mark = str(ly.get("mark", "B1"))
            desc = str(ly.get("desc", "Reinforcement Layer"))
            shape = str(ly.get("shape", "21 (U-Bar)"))
            polys: list[list[tuple[float, float, float]]] = []

            if role == "main":
                cnt_g = max(2, int(qty)) if mode == "count" else 4
                hk = min(web_h - 120.0, max(12.0 * dia, 300.0))
                z1 = cov + 12.0 + 0.5 * dia
                for gx in g_xs:
                    for k in range(cnt_g):
                        xx = gx - 0.5 * wb + cov + 24.0 + k * max(0.0, wb - 2 * cov - 48.0) / max(1, cnt_g - 1)
                        polys.append([(xx, cov, z1 + hk), (xx, cov, z1), (xx, L - cov, z1), (xx, L - cov, z1 + hk)])
                        dxf.msp.add_circle((xx, z1), radius=0.5 * dia * 1.2, dxfattribs={"layer": "REBAR_MAIN"})
                cut_m = round_up_25mm(poly_len_mm(polys[0]))
                cnt = len(polys)
                sp_out = 0.0
            elif role == "curtailed":
                cnt_g = max(2, int(qty)) if mode == "count" else 4
                z2 = cov + 12.0 + dia + 32.0 + 0.5 * dia
                for gx in g_xs:
                    for k in range(cnt_g):
                        xx = gx - 0.5 * wb + cov + 24.0 + k * max(0.0, wb - 2 * cov - 48.0) / max(1, cnt_g - 1)
                        polys.append([(xx, 0.14 * L, z2), (xx, 0.86 * L, z2)])
                        dxf.msp.add_circle((xx, z2), radius=0.5 * dia * 1.15, dxfattribs={"layer": "REBAR_SEC"})
                cut_m = round_up_25mm(0.72 * L)
                cnt = len(polys)
                sp_out = 0.0
            elif role == "tie":
                sp_out = max(75.0, qty if mode == "spacing" else 150.0)
                n_st = int((L - 2 * cov) // sp_out) + 1
                for gx in g_xs:
                    xl, xr = gx - 0.5 * wb + cov, gx + 0.5 * wb - cov
                    dxf.msp.add_lwpolyline([(xl, D - cov), (xl, cov), (xr, cov), (xr, D - cov), (xl, D - cov)], dxfattribs={"layer": "REBAR_TIE"})
                    dxf.msp.add_line((xr, D - cov), (xr - 55.0, D - cov - 55.0), dxfattribs={"layer": "REBAR_TIE"})
                    for k in range(min(n_st, 28)):
                        yy = cov + k * (L - 2 * cov) / max(1, min(n_st, 28) - 1)
                        polys.append(_closed_stirrup_yz_3d(yy, xl, cov, xr, D - cov, dia))
                cut_m = round_up_25mm(2.0 * ((wb - 2 * cov) + (D - 2 * cov)) + 20.0 * dia)
                cnt = n_st * nG
            elif role == "skin":
                cnt_g = max(2, int(qty)) if mode == "count" else 6
                pairs = max(1, cnt_g // 2)
                for gx in g_xs:
                    for r_i in range(pairs):
                        zz = cov + 200.0 + r_i * max(120.0, (web_h - 340.0) / max(1, pairs))
                        for side_s in (-1.0, 1.0):
                            xx = gx + side_s * (0.5 * wb - cov - 18.0)
                            polys.append([(xx, cov, zz), (xx, L - cov, zz)])
                            dxf.msp.add_circle((xx, zz), radius=10.0, dxfattribs={"layer": "REBAR_LINK"})
                cut_m = round_up_25mm(L - 2 * cov)
                cnt = len(polys)
                sp_out = 0.0
            else:
                sp_out = max(75.0, qty if mode == "spacing" else 150.0)
                n_tr = int((L - 2 * cov) // sp_out) + 1
                zt, zb = D - cov, web_h + cov
                hk_s = min(st - 2 * cov, 130.0)
                dxf.msp.add_lwpolyline([(-hw + cov, zt - hk_s), (-hw + cov, zt), (hw - cov, zt), (hw - cov, zt - hk_s)], dxfattribs={"layer": "REBAR_MAIN"})
                dxf.msp.add_lwpolyline([(-hw + cov, zb + hk_s), (-hw + cov, zb), (hw - cov, zb), (hw - cov, zb + hk_s)], dxfattribs={"layer": "REBAR_SEC"})
                for k in range(min(n_tr, 24)):
                    yy = cov + k * (L - 2 * cov) / max(1, min(n_tr, 24) - 1)
                    polys.append([(-hw + cov, yy, zt - hk_s), (-hw + cov, yy, zt), (hw - cov, yy, zt), (hw - cov, yy, zt - hk_s)])
                    polys.append([(-hw + cov, yy, zb + hk_s), (-hw + cov, yy, zb), (hw - cov, yy, zb), (hw - cov, yy, zb + hk_s)])
                cut_m = round_up_25mm((W - 2 * cov) + 2.0 * hk_s)
                cnt = 2 * n_tr

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "T-Beam Superstructure", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        dxf.add_dim_h((-hw, D), (hw, D), y_base=D + 620.0)
        chain_x = [(-hw, D)] + [(gx, D) for gx in g_xs] + [(hw, D)]
        dxf.add_dim_chain_h(chain_x, y_base=D + 330.0)
        dxf.add_dim_v((hw, 0.0), (hw, D), x_base=hw + 640.0)
        dxf.add_dim_chain_v([(hw, 0.0), (hw, web_h), (hw, D)], x_base=hw + 330.0)
        dxf.add_dim_h((-0.5 * wb, 0.0), (0.5 * wb, 0.0), y_base=-260.0)
        for idx, g in enumerate(groups[:6]):
            side = "left" if idx % 2 == 0 else "right"
            tip_x = (g_xs[0] if side == "left" else g_xs[-1])
            tip_y = D - cov if "deck" in g.role else (cov + 60.0 + idx * 180.0)
            elb_x = -hw - 420.0 if side == "left" else hw + 920.0
            elb_y = D - idx * 240.0
            dxf.add_leader_callout((tip_x, min(D - cov, tip_y)), (elb_x, elb_y), g.mark, f"T{int(g.dia_mm)} ({g.count} NOS) — {g.description[:28]}", side=side)

        total_kg = dxf.add_bbs_table((-3400.0, -1100.0), groups)
        dxf.add_border_and_titleblock(-8800.0, -4900.0, 9600.0, D + 1300.0, conc_vol_m3, total_kg, f"{int(cov)} mm SUPERSTRUCTURE (IRC:112)")

    # =========================================================================
    # 2. pier_rect: Rectangular / Wall RCC Pier Column
    # =========================================================================
    elif cid == "pier_rect":
        bx = float(p.get("bx", 1200))
        by = float(p.get("by", 1000))
        hz = float(p.get("hz", 6000))
        conc_vol_m3 = round((bx * by * hz) / 1e9, 2)
        dxf = StudioGFCDrafter("RECTANGULAR PIER COLUMN — ELEVATION, SECTION A-A & VECTOR BBS", f"PIER_{int(bx)}x{int(by)}", c_grade, s_grade)
        dxf.add_concrete_poly([(0, 0), (bx, 0), (bx, hz), (0, hz)], hatch=False)
        dxf.msp.add_line((0.5 * bx, -220), (0.5 * bx, hz + 220), dxfattribs={"layer": "CENTERLINE"})

        sx, sy, sc = 4400.0, 3600.0, 2.0
        dxf.add_concrete_poly([(sx, sy), (sx + bx * sc, sy), (sx + bx * sc, sy + by * sc), (sx, sy + by * sc)], hatch=True, hatch_scale=3.5)

        l_main = _find_layer(raw_layers, "main", base["layers"][0])
        dm = float(l_main.get("dia", 25))
        n_tot = max(8, int(l_main.get("qty", 16)))
        n_side = max(3, int(round(n_tot / 4.0)) + 1)
        tx, ty = 0.5 * bx - cov - 6.0, 0.5 * by - cov - 6.0
        mx, my = tx - 6.0 - 0.5 * dm, ty - 6.0 - 0.5 * dm
        xs = [-mx + 2.0 * mx * i / (n_side - 1) for i in range(n_side)]
        ys = [-my + 2.0 * my * i / (n_side - 1) for i in range(n_side)]
        bar_xy = [(x, -my) for x in xs] + [(mx, y) for y in ys[1:]] + [(x, my) for x in reversed(xs[:-1])] + [(-mx, y) for y in reversed(ys[1:-1])]

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 25))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 150))
            mode = str(ly.get("mode", "count"))
            mark = str(ly.get("mark", "M1"))
            desc = str(ly.get("desc", "Pier Bar"))
            shape = str(ly.get("shape", "11 (L-Hook)"))
            polys = []

            if role == "main":
                hk = min(0.38 * min(bx, by), max(12.0 * dia, 260.0))
                for (x, y) in bar_xy:
                    nrm = math.hypot(x, y) or 1.0
                    # Strict INWARD 90° hooks into confined column core (K-34!)
                    hx, hy = x - (x / nrm) * hk, y - (y / nrm) * hk
                    polys.append([(hx, hy, cov), (x, y, cov), (x, y, hz - cov), (hx, hy, hz - cov)])
                    dxf.msp.add_circle((sx + (x + 0.5 * bx) * sc, sy + (y + 0.5 * by) * sc), radius=0.5 * dia * sc, dxfattribs={"layer": "REBAR_MAIN"})
                for x in xs:
                    xv = x + 0.5 * bx
                    bnd = -200.0 if x > 0 else 200.0
                    dxf.msp.add_lwpolyline([(xv + bnd, cov), (xv, cov), (xv, hz - cov), (xv + bnd, hz - cov)], dxfattribs={"layer": "REBAR_MAIN"})
                cut_m = round_up_25mm((hz - 2 * cov) + 2.0 * hk)
                cnt = len(bar_xy)
                sp_out = 0.0
            elif role == "tie":
                sp_out = max(75.0, qty if mode == "spacing" else 150.0)
                n_ties = int((hz - 2 * cov - 60.0) // sp_out) + 1
                for k in range(n_ties):
                    zz = cov + 30.0 + k * (hz - 2 * cov - 60.0) / max(1, n_ties - 1)
                    if k % max(1, n_ties // 24) == 0:
                        polys.append(_closed_tie_xy_3d(-tx, -ty, tx, ty, zz, dia))
                    dxf.msp.add_line((cov, zz), (bx - cov, zz), dxfattribs={"layer": "REBAR_TIE"})
                t_pts = [(sx + (px + 0.5 * bx) * sc, sy + (py + 0.5 * by) * sc) for px, py, _ in _closed_tie_xy_3d(-tx, -ty, tx, ty, 0.0, dia)]
                dxf.msp.add_lwpolyline(t_pts, dxfattribs={"layer": "REBAR_TIE"})
                cut_m = round_up_25mm(2.0 * (2 * tx + 2 * ty) + 20.0 * dia)
                cnt = n_ties
            else:
                sp_out = max(75.0, qty if mode == "spacing" else 150.0)
                n_ties = int((hz - 2 * cov - 60.0) // sp_out) + 1
                hk_c = max(10.0 * dia, 75.0) * 0.6
                for k in range(0, n_ties, max(1, n_ties // 20)):
                    zz = cov + 42.0 + k * (hz - 2 * cov - 60.0) / max(1, n_ties - 1)
                    polys.append([(-tx + hk_c, hk_c, zz), (-tx, 0.0, zz), (tx, 0.0, zz), (tx - hk_c, -hk_c, zz)])
                    polys.append([(hk_c, -ty + hk_c, zz + dia), (0.0, -ty, zz + dia), (0.0, ty, zz + dia), (-hk_c, ty - hk_c, zz + dia)])
                dxf.msp.add_line((sx + (-tx + 0.5 * bx) * sc, sy + 0.5 * by * sc), (sx + (tx + 0.5 * bx) * sc, sy + 0.5 * by * sc), dxfattribs={"layer": "REBAR_LINK"})
                dxf.msp.add_line((sx + 0.5 * bx * sc, sy + (-ty + 0.5 * by) * sc), (sx + 0.5 * bx * sc, sy + (ty + 0.5 * by) * sc), dxfattribs={"layer": "REBAR_LINK"})
                cut_m = round_up_25mm(2.0 * min(tx, ty) + 20.0 * dia)
                cnt = 2 * n_ties

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "Rect. Pier Column", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        dxf.add_dim_v((0, 0), (0, hz), x_base=-420.0)
        dxf.add_dim_h((0, 0), (bx, 0), y_base=-320.0)
        dxf.add_dim_h((sx, sy), (sx + bx * sc, sy), y_base=sy - 280.0, scale_factor=sc)
        dxf.add_dim_v((sx, sy), (sx, sy + by * sc), x_base=sx - 280.0, scale_factor=sc)
        for idx, g in enumerate(groups[:4]):
            dxf.add_leader_callout((bx - cov, hz * (0.52 - 0.11 * idx)), (bx + 360.0, hz * (0.52 - 0.11 * idx)), g.mark, f"T{int(g.dia_mm)} ({g.count} NOS) — {g.description[:28]}", side="right")
        total_kg = dxf.add_bbs_table((3100.0, 1200.0), groups)
        dxf.add_border_and_titleblock(-1100.0, -2400.0, 11400.0, max(hz + 800.0, 6800.0), conc_vol_m3, total_kg, f"{int(cov)} mm SUBSTRUCTURE (IRC:112)")

    # =========================================================================
    # 3. pier_circ: Circular RCC Pier Column
    # =========================================================================
    elif cid == "pier_circ":
        D_c = float(p.get("dia", 1200))
        hz = float(p.get("hz", 6500))
        R_c = 0.5 * D_c
        conc_vol_m3 = round((math.pi * R_c * R_c * hz) / 1e9, 2)
        dxf = StudioGFCDrafter("CIRCULAR PIER COLUMN — ELEVATION, CAGE SECTION & VECTOR BBS", f"PIER_CIRC_D{int(D_c)}", c_grade, s_grade)
        dxf.add_concrete_poly([(0, 0), (D_c, 0), (D_c, hz), (0, hz)], hatch=False)
        dxf.msp.add_line((R_c, -220), (R_c, hz + 220), dxfattribs={"layer": "CENTERLINE"})

        sx, sy, sc = 4600.0, 4400.0, 2.0
        dxf.msp.add_circle((sx, sy), radius=R_c * sc, dxfattribs={"layer": "CONCRETE"})
        r_sp = R_c - cov - 6.0

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 25))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 20))
            mode = str(ly.get("mode", "count"))
            mark = str(ly.get("mark", "M1"))
            desc = str(ly.get("desc", "Circular Pier Rebar"))
            shape = str(ly.get("shape", "11 (L-Hook)"))
            polys = []

            if role == "main":
                nb = max(8, int(qty))
                rm = r_sp - 8.0 - 0.5 * dia
                hk = min(rm * 0.65, max(12.0 * dia, 280.0))
                for k in range(nb):
                    a = 2.0 * math.pi * k / nb
                    xx, yy = rm * math.cos(a), rm * math.sin(a)
                    # Radially INWARD top & bottom 90° hooks inside core!
                    hx, hy = (rm - hk) * math.cos(a), (rm - hk) * math.sin(a)
                    polys.append([(hx, hy, cov), (xx, yy, cov), (xx, yy, hz - cov), (hx, hy, hz - cov)])
                    dxf.msp.add_circle((sx + xx * sc, sy + yy * sc), radius=0.5 * dia * sc, dxfattribs={"layer": "REBAR_MAIN"})
                for frac in (-0.85, -0.45, 0.0, 0.45, 0.85):
                    xv = R_c + frac * rm
                    bnd = -200.0 if frac > 0 else 200.0
                    dxf.msp.add_lwpolyline([(xv + bnd, cov), (xv, cov), (xv, hz - cov), (xv + bnd, hz - cov)], dxfattribs={"layer": "REBAR_MAIN"})
                cut_m = round_up_25mm((hz - 2 * cov) + 2.0 * hk)
                cnt = nb
                sp_out = 0.0
            else:
                sp_out = max(75.0, qty if mode == "spacing" else 125.0)
                polys.append(_helical_spiral_3d(0.0, 0.0, r_sp, cov + 30.0, hz - cov - 30.0, sp_out, dia))
                dxf.msp.add_circle((sx, sy), radius=r_sp * sc, dxfattribs={"layer": "REBAR_TIE"})
                for zz in range(int(cov + 60), int(hz - cov), int(max(120.0, sp_out * 1.5))):
                    dxf.msp.add_line((R_c - r_sp, zz), (R_c + r_sp, zz), dxfattribs={"layer": "REBAR_TIE"})
                turns = (hz - 2 * cov) / sp_out + 3.0
                cut_m = round_up_25mm(turns * 2.0 * math.pi * r_sp + 24.0 * dia)
                cnt = 1

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "Circular Pier Column", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        dxf.add_dim_v((0, 0), (0, hz), x_base=-420.0)
        dxf.add_dim_h((0, 0), (D_c, 0), y_base=-320.0)
        dxf.add_dim_h((sx - R_c * sc, sy - R_c * sc), (sx + R_c * sc, sy - R_c * sc), y_base=sy - R_c * sc - 280.0, scale_factor=sc)
        for idx, g in enumerate(groups[:4]):
            dxf.add_leader_callout((D_c - cov, hz * (0.40 - 0.14 * idx)), (D_c + 380.0, hz * (0.40 - 0.14 * idx)), g.mark, f"T{int(g.dia_mm)} — {g.description[:30]}", side="right")
        total_kg = dxf.add_bbs_table((3100.0, 1250.0), groups)
        dxf.add_border_and_titleblock(-1100.0, -2300.0, 11400.0, max(hz + 800.0, 7000.0), conc_vol_m3, total_kg, f"{int(cov)} mm CIRCULAR PIER (IRC:SP:114)")

    # =========================================================================
    # 4. box_2cell: Multi-Cell RCC Box Culvert (SP:34 Inward End-Walls + Haunches)
    # =========================================================================
    elif cid == "box_2cell":
        cw = float(p.get("cellW", 4000))
        ch = float(p.get("cellH", 3500))
        wt = float(p.get("wallT", 450))
        bl = float(p.get("barrel", 12000))
        hn = min(300.0, 0.65 * wt)
        tw = 2.0 * cw + 3.0 * wt
        th = ch + 2.0 * wt
        conc_vol_m3 = round(((tw * th - 2.0 * (cw * ch - 2.0 * hn * hn)) * bl) / 1e9, 2)
        cov_in = min(50.0, cov)

        dxf = StudioGFCDrafter("2-CELL RCC BOX CULVERT — SECTION & VECTOR BBS (SP:34 / IRC:112)", f"BOX_2x{int(cw)}x{int(ch)}", c_grade, s_grade)
        dxf.add_concrete_poly([(0, 0), (tw, 0), (tw, th), (0, th)], hatch=False)
        for ci in (0, 1):
            x0 = wt + ci * (cw + wt)
            x1 = x0 + cw
            y0, y1 = wt, wt + ch
            cpts = [(x0 + hn, y0), (x1 - hn, y0), (x1, y0 + hn), (x1, y1 - hn), (x1 - hn, y1), (x0 + hn, y1), (x0, y1 - hn), (x0, y0 + hn), (x0 + hn, y0)]
            dxf.msp.add_lwpolyline(cpts, dxfattribs={"layer": "CONCRETE"})

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 20))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 150))
            sp_out = max(75.0, qty)
            n_run = int((bl - 2 * cov) // sp_out) + 1
            mark = str(ly.get("mark", "C1"))
            desc = str(ly.get("desc", "Box Culvert Bar"))
            shape = str(ly.get("shape", "21 (U-Bar)"))
            polys = []

            if role == "main":
                hk = min(wt - cov - cov_in, 320.0)
                for y_sl, sgn in [(cov, 1.0), (wt - cov_in, -1.0), (wt + ch + cov_in, 1.0), (th - cov, -1.0)]:
                    dxf.msp.add_lwpolyline([(cov, y_sl + sgn * hk), (cov, y_sl), (tw - cov, y_sl), (tw - cov, y_sl + sgn * hk)], dxfattribs={"layer": "REBAR_MAIN"})
                for k in range(min(n_run, 18)):
                    yy = cov + k * (bl - 2 * cov) / max(1, min(n_run, 18) - 1)
                    polys.append([(cov, yy, cov + hk), (cov, yy, cov), (tw - cov, yy, cov), (tw - cov, yy, cov + hk)])
                    polys.append([(cov, yy, th - cov - hk), (cov, yy, th - cov), (tw - cov, yy, th - cov), (tw - cov, yy, th - cov - hk)])
                cut_m = round_up_25mm((tw - 2 * cov) + 2.0 * hk)
                cnt = 4 * n_run
            elif role == "tie":
                # SP:34 Fig. 12.6: BOTH faces of outer end-walls bend INWARD into slabs (ZERO outward soil protrusion!)
                hk_w = 300.0
                wall_defs = [
                    (cov, +hk_w), (wt - cov_in, +hk_w),
                    (wt + cw + cov_in, -hk_w), (wt + cw + wt - cov_in, +hk_w),
                    (tw - wt + cov_in, -hk_w), (tw - cov, -hk_w),
                ]
                for wx, bnd_in in wall_defs:
                    dxf.msp.add_lwpolyline([(wx + bnd_in, cov + 25.0), (wx, cov + 25.0), (wx, th - cov - 25.0), (wx + bnd_in, th - cov - 25.0)], dxfattribs={"layer": "REBAR_TIE"})
                for k in range(min(n_run, 16)):
                    yy = cov + k * (bl - 2 * cov) / max(1, min(n_run, 16) - 1)
                    for wx, bnd_in in wall_defs:
                        polys.append([(wx + bnd_in, yy, cov + 25.0), (wx, yy, cov + 25.0), (wx, yy, th - cov - 25.0), (wx + bnd_in, yy, th - cov - 25.0)])
                cut_m = round_up_25mm((th - 2 * cov) + 2.0 * hk_w)
                cnt = 6 * n_run
            elif role == "haunch":
                for ci in (0, 1):
                    x0 = wt + ci * (cw + wt)
                    x1 = x0 + cw
                    y0, y1 = wt, wt + ch
                    h_pts = [
                        ((x0 - 70, y0 + hn + 120), (x0 + hn + 120, y0 - 70)),
                        ((x1 - hn - 120, y0 - 70), (x1 + 70, y0 + hn + 120)),
                        ((x0 - 70, y1 - hn - 120), (x0 + hn + 120, y1 + 70)),
                        ((x1 - hn - 120, y1 + 70), (x1 + 70, y1 - hn - 120)),
                    ]
                    for p_a, p_b in h_pts:
                        dxf.msp.add_line(p_a, p_b, dxfattribs={"layer": "REBAR_LINK"})
                        for k in range(min(n_run, 12)):
                            yy = cov + k * (bl - 2 * cov) / max(1, min(n_run, 12) - 1)
                            polys.append([(p_a[0], yy, p_a[1]), (p_b[0], yy, p_b[1])])
                cut_m = round_up_25mm(hn * math.sqrt(2.0) + 700.0)
                cnt = 8 * n_run
            else:
                # Straight Shape A barrel distribution bars on slabs & walls
                n_dist = int((2.0 * tw + 6.0 * ch) // sp_out)
                for x_d in range(int(cov + 180), int(tw - cov), 360):
                    dxf.msp.add_circle((x_d, cov + 28.0), radius=10.0, dxfattribs={"layer": "REBAR_SEC"})
                    dxf.msp.add_circle((x_d, th - cov - 28.0), radius=10.0, dxfattribs={"layer": "REBAR_SEC"})
                for x_d in range(int(cov + 200), int(tw - cov), 650):
                    polys.append([(float(x_d), cov, cov + 28.0), (float(x_d), bl - cov, cov + 28.0)])
                    polys.append([(float(x_d), cov, th - cov - 28.0), (float(x_d), bl - cov, th - cov - 28.0)])
                cut_m = round_up_25mm(bl - 2 * cov)
                cnt = max(40, n_dist)

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "2-Cell Box Culvert", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        dxf.add_dim_h((0, th), (tw, th), y_base=th + 660.0)
        dxf.add_dim_chain_h([(0, th), (wt, th), (wt + cw, th), (2 * wt + cw, th), (2 * wt + 2 * cw, th), (tw, th)], y_base=th + 340.0)
        dxf.add_dim_v((0, 0), (0, th), x_base=-680.0)
        dxf.add_dim_chain_v([(0, 0), (0, wt), (0, wt + ch), (0, th)], x_base=-340.0)
        for idx, g in enumerate(groups[:4]):
            dxf.add_leader_callout((tw - cov, th - 120.0 - idx * 650.0), (tw + 420.0, th - 120.0 - idx * 650.0), g.mark, f"T{int(g.dia_mm)} @ {int(g.spacing_mm or 150)} — {g.description[:28]}", side="right")
        total_kg = dxf.add_bbs_table((800.0, -1050.0), groups)
        dxf.add_border_and_titleblock(-1400.0, -4700.0, tw + 5800.0, th + 1250.0, conc_vol_m3, total_kg, f"{int(cov)} mm EARTH / {int(cov_in)} mm INNER (IRC:112)")

    # =========================================================================
    # 5. pier_cap: Hammerhead / Multi-Column Tapered Pier Cap
    # =========================================================================
    elif cid == "pier_cap":
        L_c = float(p.get("capL", 8500))
        W_c = float(p.get("capW", 2100))
        D_c = float(p.get("capD", 1600))
        D_tip = max(750.0, 0.52 * D_c)
        root_half = 0.22 * L_c
        conc_vol_m3 = round((L_c * W_c * (0.62 * D_c + 0.38 * D_tip)) / 1e9, 2)

        def z_bot_at(x_val: float) -> float:
            ax = abs(x_val)
            if ax <= root_half:
                return 0.0
            u = min(1.0, (ax - root_half) / max(1.0, 0.5 * L_c - root_half))
            return u * (D_c - D_tip)

        dxf = StudioGFCDrafter("TAPERED HAMMERHEAD PIER CAP — ELEVATION, SECTION & VECTOR BBS", f"PIER_CAP_{int(L_c)}x{int(W_c)}", c_grade, s_grade)
        hl = 0.5 * L_c
        cap_poly = [(-hl, D_c), (hl, D_c), (hl, D_c - D_tip), (root_half, 0.0), (-root_half, 0.0), (-hl, D_c - D_tip)]
        dxf.add_concrete_poly(cap_poly, hatch=True, hatch_scale=4.5)

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 28))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 14))
            mode = str(ly.get("mode", "count"))
            mark = str(ly.get("mark", "PC1"))
            desc = str(ly.get("desc", "Pier Cap Bar"))
            shape = str(ly.get("shape", "21 (U-Bar)"))
            polys = []

            if role == "main":
                nb = max(4, int(qty))
                hk = min(D_tip - 2 * cov, 520.0)
                dxf.msp.add_lwpolyline([(-hl + cov, D_c - cov - hk), (-hl + cov, D_c - cov), (hl - cov, D_c - cov), (hl - cov, D_c - cov - hk)], dxfattribs={"layer": "REBAR_MAIN"})
                for k in range(nb):
                    yy = -0.5 * W_c + cov + k * (W_c - 2 * cov) / max(1, nb - 1)
                    polys.append([(-hl + cov, yy, D_c - cov - hk), (-hl + cov, yy, D_c - cov), (hl - cov, yy, D_c - cov), (hl - cov, yy, D_c - cov - hk)])
                cut_m = round_up_25mm((L_c - 2 * cov) + 2.0 * hk)
                cnt = nb
                sp_out = 0.0
            elif role == "curtailed":
                nb = max(4, int(qty))
                sof_pts_2d = [(-hl + cov, z_bot_at(-hl + cov) + cov), (-root_half, cov), (root_half, cov), (hl - cov, z_bot_at(hl - cov) + cov)]
                dxf.msp.add_lwpolyline(sof_pts_2d, dxfattribs={"layer": "REBAR_SEC"})
                for k in range(nb):
                    yy = -0.5 * W_c + cov + k * (W_c - 2 * cov) / max(1, nb - 1)
                    polys.append([(pt[0], yy, pt[1]) for pt in sof_pts_2d])
                cut_m = round_up_25mm(poly_len_mm(polys[0]))
                cnt = nb
                sp_out = 0.0
            elif role == "tie":
                sp_out = max(80.0, qty if mode == "spacing" else 150.0)
                n_st = int((L_c - 2 * cov) // sp_out) + 1
                for k in range(n_st):
                    xx = -hl + cov + k * (L_c - 2 * cov) / max(1, n_st - 1)
                    zb = z_bot_at(xx) + cov
                    dxf.msp.add_line((xx, zb), (xx, D_c - cov), dxfattribs={"layer": "REBAR_TIE"})
                    if k % max(1, n_st // 24) == 0:
                        polys.append(_closed_stirrup_yz_3d(xx, -0.5 * W_c + cov, zb, 0.5 * W_c - cov, D_c - cov, dia))
                cut_m = round_up_25mm(2.0 * ((W_c - 2 * cov) + (0.8 * D_c - 2 * cov)) + 20.0 * dia)
                cnt = 2 * n_st  # 4-legged = 2 overlapping closed loops per station
            else:
                sp_out = max(100.0, qty if mode == "spacing" else 200.0)
                n_sk = max(4, 2 * int((D_tip - 2 * cov) // sp_out))
                for r_i in range(max(2, n_sk // 2)):
                    zz = D_c - D_tip + 120.0 + r_i * 180.0
                    if zz < D_c - cov - 80.0:
                        dxf.msp.add_line((-hl + cov, zz), (hl - cov, zz), dxfattribs={"layer": "REBAR_LINK"})
                        for side_s in (-1.0, 1.0):
                            polys.append([(-hl + cov, side_s * (0.5 * W_c - cov - 14.0), zz), (hl - cov, side_s * (0.5 * W_c - cov - 14.0), zz)])
                cut_m = round_up_25mm(L_c - 2 * cov)
                cnt = max(4, len(polys))

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "Hammerhead Pier Cap", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        dxf.add_dim_h((-hl, D_c), (hl, D_c), y_base=D_c + 480.0)
        dxf.add_dim_v((hl, D_c - D_tip), (hl, D_c), x_base=hl + 360.0)
        dxf.add_dim_v((-root_half, 0.0), (-root_half, D_c), x_base=-hl - 380.0)
        for idx, g in enumerate(groups[:4]):
            dxf.add_leader_callout((hl - 600.0, D_c - cov - idx * 210.0), (hl + 580.0, D_c - idx * 280.0), g.mark, f"T{int(g.dia_mm)} ({g.count} NOS) — {g.description[:28]}", side="right")
        total_kg = dxf.add_bbs_table((-hl, -950.0), groups)
        dxf.add_border_and_titleblock(-hl - 1200.0, -4500.0, hl + 4800.0, D_c + 1100.0, conc_vol_m3, total_kg, f"{int(cov)} mm PIER CAP (IRC:112)")

    # =========================================================================
    # 6. pile_cap: RCC Pile Cap & Bored Piles (Radially Inward 90° Pile Hooks!)
    # =========================================================================
    elif cid == "pile_cap":
        lx = float(p.get("pcX", 5100))
        ly_w = float(p.get("pcY", 5100))
        d_pc = float(p.get("pcD", 1800))
        dp = float(p.get("pileDia", 1200))
        lp = float(p.get("pileLen", 12000))
        pile_embed = float(p.get("pileEmbedMm", 75.0))
        lp_draw = min(lp, 4200.0)
        hx, hy = 0.5 * lx, 0.5 * ly_w

        raw_pc = p.get("pileCentersMm")
        pile_centers: list[tuple[float, float]] = []
        if isinstance(raw_pc, list) and raw_pc:
            for c_pt in raw_pc:
                if isinstance(c_pt, (list, tuple)) and len(c_pt) >= 2:
                    pile_centers.append((float(c_pt[0]), float(c_pt[1])))
        if not pile_centers:
            pile_off = max(0.5 * dp, min(1.5 * dp, 0.5 * lx - 0.5 * dp - 150.0))
            pile_off_y = max(0.5 * dp, min(1.5 * dp, 0.5 * ly_w - 0.5 * dp - 150.0))
            pile_centers = [
                (-pile_off, -pile_off_y),
                (pile_off, -pile_off_y),
                (-pile_off, pile_off_y),
                (pile_off, pile_off_y),
            ]
        else:
            pile_off = max((abs(c[0]) for c in pile_centers), default=1.5 * dp)

        n_piles = len(pile_centers)
        pile_xs = sorted({round(c[0], 1) for c in pile_centers})
        conc_vol_m3 = round((lx * ly_w * d_pc + n_piles * math.pi * (0.5 * dp) ** 2 * lp) / 1e9, 2)

        dxf = StudioGFCDrafter(f"RCC PILE CAP & {n_piles}xBORED PILES — SECTION & VECTOR BBS (IRC:78/112)", f"PILECAP_{int(lx)}x{int(ly_w)}", c_grade, s_grade)
        dxf.add_concrete_poly([(-hx, 0), (hx, 0), (hx, d_pc), (-hx, d_pc)], hatch=True, hatch_scale=4.5)
        for px_c in pile_xs:
            dxf.msp.add_lwpolyline(
                [(px_c - 0.5 * dp, pile_embed), (px_c - 0.5 * dp, -lp_draw), (px_c + 0.5 * dp, -lp_draw), (px_c + 0.5 * dp, pile_embed)],
                dxfattribs={"layer": "CONCRETE"},
            )

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 25))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 150))
            mode = str(ly.get("mode", "spacing"))
            mark = str(ly.get("mark", "F1"))
            desc = str(ly.get("desc", "Pile Cap Rebar"))
            shape = str(ly.get("shape", "21 (U-Bar)"))
            polys = []

            if role == "main":
                sp_out = max(90.0, qty)
                n_b = int((ly_w - 2 * cov) // sp_out) + 1
                hk = min(d_pc - 2 * cov, 650.0)
                dxf.msp.add_lwpolyline([(-hx + cov, cov + hk), (-hx + cov, cov), (hx - cov, cov), (hx - cov, cov + hk)], dxfattribs={"layer": "REBAR_MAIN"})
                for k in range(min(n_b, 20)):
                    yy = -hy + cov + k * (ly_w - 2 * cov) / max(1, min(n_b, 20) - 1)
                    polys.append([(-hx + cov, yy, cov + hk), (-hx + cov, yy, cov), (hx - cov, yy, cov), (hx - cov, yy, cov + hk)])
                cut_m = round_up_25mm((lx - 2 * cov) + 2.0 * hk)
                cnt = n_b
            elif role == "deck_tr":
                sp_out = max(90.0, qty)
                n_b = int((lx - 2 * cov) // sp_out) + 1
                hk = min(d_pc - 2 * cov, 650.0)
                for x_d in range(int(-hx + cov + 80), int(hx - cov), 240):
                    dxf.msp.add_circle((x_d, cov + 28.0), radius=14.0, dxfattribs={"layer": "REBAR_SEC"})
                for k in range(min(n_b, 20)):
                    xx = -hx + cov + k * (lx - 2 * cov) / max(1, min(n_b, 20) - 1)
                    polys.append([(xx, -hy + cov, cov + 28.0 + hk), (xx, -hy + cov, cov + 28.0), (xx, hy - cov, cov + 28.0), (xx, hy - cov, cov + 28.0 + hk)])
                cut_m = round_up_25mm((ly_w - 2 * cov) + 2.0 * hk)
                cnt = n_b
            elif role == "curtailed":
                sp_out = max(100.0, qty)
                n_b = int((ly_w - 2 * cov) // sp_out) + 1
                hk = min(0.55 * d_pc, 500.0)
                dxf.msp.add_lwpolyline([(-hx + cov, d_pc - cov - hk), (-hx + cov, d_pc - cov), (hx - cov, d_pc - cov), (hx - cov, d_pc - cov - hk)], dxfattribs={"layer": "REBAR_SEC"})
                for k in range(min(n_b, 16)):
                    yy = -hy + cov + k * (ly_w - 2 * cov) / max(1, min(n_b, 16) - 1)
                    polys.append([(-hx + cov, yy, d_pc - cov - hk), (-hx + cov, yy, d_pc - cov), (hx - cov, yy, d_pc - cov), (hx - cov, yy, d_pc - cov - hk)])
                cut_m = round_up_25mm((lx - 2 * cov) + 2.0 * hk)
                cnt = 2 * n_b
            elif role == "skin":
                # Bored Piles longitudinal bars with RADIALLY INWARD 90° top cap hooks (K-34: 0 cap-face protrusion!)
                nb_p = max(8, int(qty)) if mode == "count" else 14
                rp = 0.5 * dp - 75.0 - 16.0
                hk_p = min(rp * 0.72, 320.0)
                z_anch = d_pc - cov - 55.0
                for px_c in pile_xs:
                    for frac in (-0.88, -0.35, 0.35, 0.88):
                        xb = px_c + frac * rp
                        bnd = -hk_p if frac > 0 else hk_p
                        dxf.msp.add_lwpolyline([(xb, -lp_draw + 120.0), (xb, z_anch), (xb + bnd, z_anch)], dxfattribs={"layer": "REBAR_MAIN"})
                for px_c, py_c in pile_centers:
                    for k in range(nb_p):
                        a = 2.0 * math.pi * k / nb_p
                        xx, yy = px_c + rp * math.cos(a), py_c + rp * math.sin(a)
                        hx_in, hy_in = px_c + (rp - hk_p) * math.cos(a), py_c + (rp - hk_p) * math.sin(a)
                        polys.append([(xx, yy, -lp_draw + 120.0), (xx, yy, z_anch), (hx_in, hy_in, z_anch)])
                cut_m = round_up_25mm(lp + z_anch + hk_p)
                cnt = n_piles * nb_p
                sp_out = 0.0
            else:
                sp_out = max(90.0, qty if mode == "spacing" else 150.0)
                rp_s = 0.5 * dp - 75.0
                for px_c in pile_xs:
                    for zs in range(int(-lp_draw + 220), int(pile_embed) + 1, 280):
                        dxf.msp.add_line((px_c - rp_s, zs), (px_c + rp_s, zs), dxfattribs={"layer": "REBAR_TIE"})
                for px_c, py_c in pile_centers:
                    polys.append(_helical_spiral_3d(px_c, py_c, rp_s, -lp_draw + 150.0, pile_embed, sp_out * 1.5, dia))
                turns = lp / sp_out + 3.0
                cut_m = round_up_25mm(turns * 2.0 * math.pi * rp_s + 24.0 * dia)
                cnt = n_piles

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "Pile Cap & Bored Piles", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        dxf.add_dim_h((-hx, d_pc), (hx, d_pc), y_base=d_pc + 420.0)
        dxf.add_dim_v((hx, 0.0), (hx, d_pc), x_base=hx + 360.0)
        if len(pile_xs) >= 2:
            dxf.add_dim_h((pile_xs[0], -lp_draw), (pile_xs[-1], -lp_draw), y_base=-lp_draw - 360.0)
        for idx, g in enumerate(groups[:5]):
            if g.role in ("skin", "tie"):
                tip_pt = (pile_xs[-1] + 0.5 * dp - 90.0, -700.0 if g.role == "skin" else -1350.0)
            else:
                tip_pt = (hx - cov, max(cov + 40.0, d_pc - 120.0 - idx * 450.0))
            dxf.add_leader_callout(tip_pt, (hx + 680.0, d_pc - idx * 430.0), g.mark, f"T{int(g.dia_mm)} — {g.description[:28]}", side="right")
        total_kg = dxf.add_bbs_table((hx + 680.0, -1950.0), groups)
        dxf.add_border_and_titleblock(-hx - 900.0, -lp_draw - 2100.0, hx + 8900.0, d_pc + 1050.0, conc_vol_m3, total_kg, f"{int(cov)} mm PILE CAP & PILES (IRC:78)")

    # =========================================================================
    # 7. abutment: Concentric Wall Abutment + Dirt Wall + Approach Corbel Bracket
    # =========================================================================
    elif cid == "abutment":
        L_a = float(p.get("abL", 8500))
        H_a = float(p.get("abH", 5000))
        T_a = float(p.get("abT", 1000))
        cap_h = 900.0
        dw_h = 1800.0
        dw_t = 350.0
        corbel_back = 420.0
        conc_vol_m3 = round(((L_a * H_a * T_a) + (L_a * cap_h * (T_a + corbel_back + 150.0)) + (L_a * dw_h * dw_t)) / 1e9, 2)

        dxf = StudioGFCDrafter("CONCENTRIC WALL ABUTMENT, DIRT WALL & CORBEL — SECTION & BBS", f"ABUT_{int(L_a)}x{int(H_a)}", c_grade, s_grade)
        # Stem [0..T_a, 0..H_a] + Tapered Double-Corbel Seat Cap [-corbel_back..T_a+150, H_a..H_a+cap_h] + Dirt Wall + Approach Bracket
        z_cap_mid = H_a + 0.50 * cap_h
        ab_poly = [
            (0.0, 0.0), (T_a, 0.0), (T_a, H_a), (T_a + 150.0, z_cap_mid), (T_a + 150.0, H_a + cap_h),
            (-corbel_back + dw_t, H_a + cap_h), (-corbel_back + dw_t, H_a + cap_h + dw_h),
            (-corbel_back, H_a + cap_h + dw_h), (-corbel_back, H_a + cap_h + dw_h - 300.0),
            (-corbel_back - 320.0, H_a + cap_h + dw_h - 300.0), (-corbel_back - 320.0, H_a + cap_h + dw_h - 520.0),
            (-corbel_back, H_a + cap_h + dw_h - 780.0), (-corbel_back, z_cap_mid), (0.0, H_a),
        ]
        dxf.add_concrete_poly(ab_poly, hatch=True, hatch_scale=4.5)

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 25))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 150))
            sp_out = max(85.0, qty)
            n_w = int((L_a - 2 * cov) // sp_out) + 1
            mark = str(ly.get("mark", "A1"))
            desc = str(ly.get("desc", "Abutment Bar"))
            shape = str(ly.get("shape", "11 (L-Hook)"))
            polys = []

            if role == "main":
                # Earth-face verticals anchored strictly inside stem & seat cap core (K-34: 0 outward protrusion)
                dxf.msp.add_lwpolyline([(cov + 420.0, cov), (cov, cov), (cov, H_a + cap_h - cov), (cov + 450.0, H_a + cap_h - cov)], dxfattribs={"layer": "REBAR_MAIN"})
                for k in range(min(n_w, 22)):
                    yy = -0.5 * L_a + cov + k * (L_a - 2 * cov) / max(1, min(n_w, 22) - 1)
                    z_top_b = (0.58 * H_a) if (alt > 0 and k % 2 == 1) else (H_a + cap_h - cov)
                    pts_b = [(cov + 420.0, yy, cov), (cov, yy, cov), (cov, yy, z_top_b)]
                    if z_top_b > H_a:
                        pts_b.append((cov + 450.0, yy, z_top_b))
                    polys.append(pts_b)
                cut_m = round_up_25mm(H_a + cap_h + 650.0)
                cnt = n_w
            elif role == "curtailed":
                dxf.msp.add_lwpolyline([(T_a - cov - 380.0, cov), (T_a - cov, cov), (T_a - cov, H_a + cap_h - cov), (T_a - cov - 380.0, H_a + cap_h - cov)], dxfattribs={"layer": "REBAR_SEC"})
                for k in range(min(n_w, 18)):
                    yy = -0.5 * L_a + cov + k * (L_a - 2 * cov) / max(1, min(n_w, 18) - 1)
                    polys.append([(T_a - cov - 380.0, yy, cov), (T_a - cov, yy, cov), (T_a - cov, yy, H_a + cap_h - cov), (T_a - cov - 380.0, yy, H_a + cap_h - cov)])
                cut_m = round_up_25mm(H_a + cap_h + 550.0)
                cnt = n_w
            elif role == "haunch":
                # K-34 CRITICAL: Dirt-Wall U-bar anchored FORWARD inside seat cap strictly ABOVE z_cap_mid tapered corbel!
                z_dw_anc = z_cap_mid + 80.0
                z_dw_top = H_a + cap_h + dw_h - 55.0
                dw_u = [
                    (220.0, z_dw_anc), (-corbel_back + 55.0, z_dw_anc), (-corbel_back + 55.0, z_dw_top),
                    (-corbel_back + dw_t - 55.0, z_dw_top), (-corbel_back + dw_t - 55.0, z_dw_anc), (350.0, z_dw_anc),
                ]
                dxf.msp.add_lwpolyline(dw_u, dxfattribs={"layer": "REBAR_LINK"})
                brk = [
                    (-corbel_back + dw_t - 55.0, H_a + cap_h + dw_h - 350.0),
                    (-corbel_back - 265.0, H_a + cap_h + dw_h - 350.0),
                    (-corbel_back - 265.0, H_a + cap_h + dw_h - 480.0),
                    (-corbel_back + dw_t - 55.0, H_a + cap_h + dw_h - 740.0),
                ]
                dxf.msp.add_lwpolyline(brk, dxfattribs={"layer": "REBAR_MAIN"})
                for k in range(min(n_w, 18)):
                    yy = -0.5 * L_a + cov + k * (L_a - 2 * cov) / max(1, min(n_w, 18) - 1)
                    polys.append([(pt[0], yy, pt[1]) for pt in dw_u])
                    polys.append([(pt[0], yy, pt[1]) for pt in brk])
                cut_m = round_up_25mm(2.0 * (z_dw_top - z_dw_anc) + 1200.0)
                cnt = 2 * n_w
            else:
                n_hz = int(H_a // sp_out) + 1
                for z_d in range(int(cov + 150), int(H_a), 320):
                    dxf.msp.add_circle((cov + 25.0, z_d), radius=12.0, dxfattribs={"layer": "REBAR_TIE"})
                    dxf.msp.add_circle((T_a - cov - 25.0, z_d), radius=12.0, dxfattribs={"layer": "REBAR_TIE"})
                    polys.append([(cov + 25.0, -0.5 * L_a + cov, float(z_d)), (cov + 25.0, 0.5 * L_a - cov, float(z_d))])
                    polys.append([(T_a - cov - 25.0, -0.5 * L_a + cov, float(z_d)), (T_a - cov - 25.0, 0.5 * L_a - cov, float(z_d))])
                cut_m = round_up_25mm(L_a - 2 * cov + 300.0)
                cnt = 2 * n_hz

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "Wall Abutment & Dirt Wall", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        z_tot = H_a + cap_h + dw_h
        dxf.add_dim_v((T_a + 150.0, 0.0), (T_a + 150.0, z_tot), x_base=T_a + 780.0)
        dxf.add_dim_chain_v([(T_a + 150.0, 0.0), (T_a + 150.0, H_a), (T_a + 150.0, H_a + cap_h), (T_a + 150.0, z_tot)], x_base=T_a + 440.0)
        dxf.add_dim_h((0.0, 0.0), (T_a, 0.0), y_base=-320.0)
        for idx, g in enumerate(groups[:4]):
            if g.role == "haunch":
                tip_pt = (-corbel_back + dw_t - 55.0, H_a + cap_h + 0.55 * dw_h)
                elb_pt = (T_a + 1150.0, z_tot - 220.0)
            else:
                tip_pt = (cov if g.role == "main" else T_a - cov, H_a * (0.82 - 0.24 * idx))
                elb_pt = (T_a + 1150.0, z_tot - 950.0 - idx * 680.0)
            dxf.add_leader_callout(tip_pt, elb_pt, g.mark, f"T{int(g.dia_mm)} @ {int(g.spacing_mm or 150)} — {g.description[:28]}", side="right")
        total_kg = dxf.add_bbs_table((2350.0, 1850.0), groups)
        dxf.add_border_and_titleblock(-1400.0, -2100.0, 10600.0, z_tot + 900.0, conc_vol_m3, total_kg, f"{int(cov)} mm EARTH / 50 mm FRONT (IRC:112)")

    # =========================================================================
    # 9-13. EXTENDED BRIDGE COMPONENTS (Spray-Engine Native — 1:1 3D & 2D Section!)
    #   psci_girder | psc_box_1cell | cross_girder | open_footing | well_caisson
    # =========================================================================
    elif cid in ("psci_girder", "psc_box_1cell", "cross_girder", "open_footing", "well_caisson"):
        from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d

        sgs = compile_layers_to_spray_groups(cid, p, cov, raw_layers)
        ev = evaluate_spray_groups_3d(cid, p, cov, sgs, max_vis_per_instance=120)
        conc_vol_m3 = round(float(ev["concrete_m3"]), 2)
        dxf = StudioGFCDrafter(f"{ALL_COMPONENTS[cid].upper()} — SECTION & BBS", cid.upper(), c_grade, s_grade)

        # Draw exact concrete cross-section contour (X-Z plane) & dimensions
        if cid == "psci_girder":
            W_i, D_i, wb_i, bulb_i, st_i = float(p.get("deckW", 8500)), float(p.get("girderD", 1850)), float(p.get("webB", 260)), float(p.get("bulbW", 680)), float(p.get("slabT", 240))
            nG_i = max(2, int(p.get("nGirders", 4)))
            wh_i = max(600.0, D_i - st_i)
            sp_g = (W_i - 1600.0) / max(1, nG_i - 1)
            g_xs = [-0.5 * (nG_i - 1) * sp_g + i * sp_g for i in range(nG_i)]
            hw_i = 0.5 * W_i
            sec_pts = [(-hw_i, D_i), (hw_i, D_i), (hw_i, wh_i)]
            for gx in reversed(g_xs):
                sec_pts.extend([
                    (gx + 0.5 * wb_i, wh_i), (gx + 0.5 * wb_i, 320.0), (gx + 0.5 * bulb_i, 190.0),
                    (gx + 0.5 * bulb_i, 0.0), (gx - 0.5 * bulb_i, 0.0), (gx - 0.5 * bulb_i, 190.0),
                    (gx - 0.5 * wb_i, 320.0), (gx - 0.5 * wb_i, wh_i),
                ])
            sec_pts.append((-hw_i, wh_i))
            dxf.add_concrete_poly(sec_pts, hatch=True, hatch_scale=5.0)
            dxf.add_dim_h((-hw_i, D_i), (hw_i, D_i), y_base=D_i + 420.0)
            dxf.add_dim_v((hw_i, 0.0), (hw_i, D_i), x_base=hw_i + 420.0)
            x_min_b, x_max_b, y_max_b = -hw_i - 900.0, hw_i + 4800.0, D_i + 950.0
            ldr_x, bbs_xy = hw_i + 900.0, (-3400.0, -850.0)
        elif cid == "psc_box_1cell":
            W_b, D_b, bw_b, wt_b = float(p.get("deckW", 10500)), float(p.get("boxD", 2100)), float(p.get("botW", 5200)), float(p.get("webT", 420))
            tt_b, bt_b = float(p.get("topT", 260)), float(p.get("botT", 260))
            hw_b, hbw_b = 0.5 * W_b, 0.5 * bw_b
            outer_b = [(-hw_b, D_b), (hw_b, D_b), (hw_b, D_b - tt_b), (hbw_b + 300.0, D_b - tt_b - 180.0), (hbw_b, 0.0), (-hbw_b, 0.0), (-hbw_b - 300.0, D_b - tt_b - 180.0), (-hw_b, D_b - tt_b)]
            inner_b = [(-hbw_b + wt_b, bt_b), (hbw_b - wt_b, bt_b), (hbw_b - wt_b, D_b - tt_b), (-hbw_b + wt_b, D_b - tt_b)]
            dxf.add_concrete_poly(outer_b, hatch=False)
            dxf.add_concrete_poly(inner_b, hatch=False)
            dxf.add_dim_h((-hw_b, D_b), (hw_b, D_b), y_base=D_b + 420.0)
            dxf.add_dim_h((-hbw_b, 0.0), (hbw_b, 0.0), y_base=-340.0)
            dxf.add_dim_v((hw_b, 0.0), (hw_b, D_b), x_base=hw_b + 420.0)
            x_min_b, x_max_b, y_max_b = -hw_b - 900.0, hw_b + 4800.0, D_b + 950.0
            ldr_x, bbs_xy = hw_b + 900.0, (-3400.0, -900.0)
        elif cid == "cross_girder":
            cl_c, cd_c, cw_c = float(p.get("cgL", 6200)), float(p.get("cgD", 1350)), float(p.get("cgW", 350))
            dxf.add_concrete_poly([(-0.5 * cl_c, 0.0), (0.5 * cl_c, 0.0), (0.5 * cl_c, cd_c), (-0.5 * cl_c, cd_c)], hatch=True, hatch_scale=4.0)
            dxf.add_dim_h((-0.5 * cl_c, cd_c), (0.5 * cl_c, cd_c), y_base=cd_c + 360.0)
            dxf.add_dim_v((0.5 * cl_c, 0.0), (0.5 * cl_c, cd_c), x_base=0.5 * cl_c + 360.0)
            x_min_b, x_max_b, y_max_b = -0.5 * cl_c - 800.0, 0.5 * cl_c + 4800.0, cd_c + 850.0
            ldr_x, bbs_xy = 0.5 * cl_c + 850.0, (-3000.0, -850.0)
        elif cid == "open_footing":
            fx_o, fy_o, fd_o = float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
            dxf.add_concrete_poly([(-0.5 * fx_o, 0.0), (0.5 * fx_o, 0.0), (0.5 * fx_o, fd_o), (-0.5 * fx_o, fd_o)], hatch=True, hatch_scale=4.5)
            dxf.add_dim_h((-0.5 * fx_o, 0.0), (0.5 * fx_o, 0.0), y_base=-340.0)
            dxf.add_dim_v((0.5 * fx_o, 0.0), (0.5 * fx_o, fd_o), x_base=0.5 * fx_o + 360.0)
            x_min_b, x_max_b, y_max_b = -0.5 * fx_o - 900.0, 0.5 * fx_o + 5200.0, fd_o + 1200.0
            ldr_x, bbs_xy = 0.5 * fx_o + 900.0, (-2400.0, -900.0)
        else:  # well_caisson
            wd_w, st_w = float(p.get("wellDia", 7000)), float(p.get("steinT", 1100))
            wh_w, cd_w = float(p.get("wellH", 14000)), float(p.get("capD", 1800))
            ro_w = 0.5 * wd_w
            ri_w = max(500.0, ro_w - st_w)
            dxf.add_concrete_poly([(-ro_w, 0.0), (ro_w, 0.0), (ro_w, wh_w + cd_w), (-ro_w, wh_w + cd_w)], hatch=False)
            dxf.add_concrete_poly([(-ri_w, 0.0), (ri_w, 0.0), (ri_w, wh_w), (-ri_w, wh_w)], hatch=False)
            dxf.add_dim_h((-ro_w, wh_w + cd_w), (ro_w, wh_w + cd_w), y_base=wh_w + cd_w + 480.0)
            dxf.add_dim_v((ro_w, 0.0), (ro_w, wh_w + cd_w), x_base=ro_w + 480.0)
            x_min_b, x_max_b, y_max_b = -ro_w - 1100.0, ro_w + 5600.0, wh_w + cd_w + 1100.0
            ldr_x, bbs_xy = ro_w + 1000.0, (-3400.0, -900.0)

        # Slice/project actual sprayed 3D bars directly onto X-Z section plane!
        role_layer_map = {"main": "REBAR_MAIN", "curtailed": "REBAR_SEC", "top_bar": "REBAR_SEC", "tie": "REBAR_TIE", "haunch": "REBAR_LINK", "skin": "REBAR_LINK", "deck_tr": "REBAR_TIE", "inner_ring": "REBAR_SEC"}
        for idx_g, ge in enumerate(ev["groups_eval"]):
            lay_n = role_layer_map.get(ge["role"], "REBAR_MAIN")
            polys_3d = [[(float(pt[0]), float(pt[1]), float(pt[2])) for pt in poly] for poly in ge["polylines_3d_mm"]]
            # Project representative bars / cut dots onto X-Z plane at y=0
            for poly in polys_3d[:28]:
                ys_p = [pt[1] for pt in poly]
                if len(poly) >= 2 and (max(ys_p) - min(ys_p)) > 350.0 and (min(ys_p) <= 0.0 <= max(ys_p)):
                    dxf.msp.add_circle((poly[0][0], poly[0][2]), radius=max(10.0, 0.55 * float(ge["dia_mm"])), dxfattribs={"layer": lay_n})
                elif len(poly) >= 2 and abs(sum(ys_p) / len(ys_p)) <= 450.0:
                    dxf.msp.add_lwpolyline([(pt[0], pt[2]) for pt in poly], dxfattribs={"layer": lay_n})
            groups.append(
                StudioBarGroup(
                    ge["mark"], ge["role"], ALL_COMPONENTS[cid].split("(")[0].strip(), ge["desc"], ge["shape"],
                    float(ge["dia_mm"]), float(ge.get("alt_dia_mm", 0) or 0), int(ge["sprayed_count"]),
                    float((ge.get("gap") or {}).get("gap_mm", 0) or ge.get("gap_mm", 0) or 0), float(ge["cut_length_m"]),
                    float(ge["unit_wt_kg_m"]), float(ge["total_wt_kg"]), polys_3d,
                )
            )
            if idx_g < 4 and polys_3d:
                p0_tip = (polys_3d[0][0][0], polys_3d[0][0][2])
                dxf.add_leader_callout(p0_tip, (ldr_x, max(350.0, y_max_b - 750.0 - idx_g * 520.0)), ge["mark"], f"T{int(ge['dia_mm'])} ({ge['gap_label']}) — {ge['desc'][:26]}", side="right")

        total_kg = dxf.add_bbs_table(bbs_xy, groups)
        dxf.add_border_and_titleblock(x_min_b, -4400.0, x_max_b, y_max_b, conc_vol_m3, total_kg, f"{int(cov)} mm NOMINAL (IRC:112)")

    # =========================================================================
    # 8. solid_slab: RCC Solid Slab Deck + M40 New Jersey Crash Barrier
    # =========================================================================
    else:
        W_s = float(p.get("slW", 8500))
        D_s = float(p.get("slD", 750))
        L_s = float(p.get("slL", 10000))
        hw = 0.5 * W_s
        cb_w, cb_h = 450.0, 950.0
        conc_vol_m3 = round(((W_s * D_s + 2.0 * 0.72 * cb_w * cb_h) * L_s) / 1e9, 2)

        dxf = StudioGFCDrafter("RCC SOLID SLAB BRIDGE & M40 CRASH BARRIER — SECTION & BBS", f"SLAB_{int(L_s/1000)}M", c_grade, s_grade)
        sl_poly = [
            (-hw, 0.0), (hw, 0.0), (hw, D_s + cb_h), (hw - 250.0, D_s + cb_h), (hw - 320.0, D_s + 420.0), (hw - cb_w, D_s + 180.0), (hw - cb_w, D_s),
            (-hw + cb_w, D_s), (-hw + cb_w, D_s + 180.0), (-hw + 320.0, D_s + 420.0), (-hw + 250.0, D_s + cb_h), (-hw, D_s + cb_h),
        ]
        dxf.add_concrete_poly(sl_poly, hatch=True, hatch_scale=4.5)

        for ly in raw_layers:
            role = str(ly.get("role", "main"))
            dia = float(ly.get("dia", 25))
            alt = float(ly.get("altDia", 0))
            eff_d = 0.5 * (dia + alt) if alt > 0 else dia
            qty = float(ly.get("qty", 125))
            sp_out = max(80.0, qty)
            mark = str(ly.get("mark", "SL1"))
            desc = str(ly.get("desc", "Solid Slab Bar"))
            shape = str(ly.get("shape", "41 (45° Crank)"))
            polys = []

            if role == "main":
                n_b = int((W_s - 2 * cov) // sp_out) + 1
                hk = min(D_s - 2 * cov, 380.0)
                for x_d in range(int(-hw + cov + 60), int(hw - cov), 200):
                    dxf.msp.add_circle((x_d, cov + 0.5 * dia), radius=14.0, dxfattribs={"layer": "REBAR_MAIN"})
                h_crank = max(120.0, D_s - 2 * cov - dia)
                x_c1 = min(0.22 * L_s, 0.42 * L_s - h_crank)
                for k in range(min(n_b, 24)):
                    xx = -hw + cov + k * (W_s - 2 * cov) / max(1, min(n_b, 24) - 1)
                    if "41" in shape and k % 2 == 1:
                        polys.append([
                            (xx, cov, D_s - cov - 0.5 * hk), (xx, cov, D_s - cov), (xx, x_c1, D_s - cov),
                            (xx, x_c1 + h_crank, cov), (xx, L_s - x_c1 - h_crank, cov),
                            (xx, L_s - x_c1, D_s - cov), (xx, L_s - cov, D_s - cov), (xx, L_s - cov, D_s - cov - 0.5 * hk),
                        ])
                    else:
                        polys.append([(xx, cov, cov + hk), (xx, cov, cov), (xx, L_s - cov, cov), (xx, L_s - cov, cov + hk)])
                cut_m = round_up_25mm((L_s - 2 * cov) + 2.0 * hk + (0.83 * h_crank if "41" in shape else 0.0))
                cnt = n_b
            elif role == "curtailed":
                n_b = int((W_s - 2 * cov) // sp_out) + 1
                for x_d in range(int(-hw + cov + 80), int(hw - cov), 260):
                    dxf.msp.add_circle((x_d, D_s - cov - 0.5 * dia), radius=11.0, dxfattribs={"layer": "REBAR_SEC"})
                for k in range(min(n_b, 20)):
                    xx = -hw + cov + k * (W_s - 2 * cov) / max(1, min(n_b, 20) - 1)
                    polys.append([(xx, cov, D_s - cov), (xx, L_s - cov, D_s - cov)])
                cut_m = round_up_25mm(L_s - 2 * cov)
                cnt = n_b
            elif role == "haunch":
                n_cb = int((L_s - 2 * cov) // sp_out) + 1
                for sgn in (-1.0, 1.0):
                    xe = sgn * hw
                    cb_loop = [
                        (xe - sgn * 620.0, cov + 35.0), (xe - sgn * 50.0, cov + 35.0), (xe - sgn * 50.0, D_s + cb_h - 45.0),
                        (xe - sgn * 220.0, D_s + cb_h - 45.0), (xe - sgn * 285.0, D_s + 410.0),
                        (xe - sgn * (cb_w - 45.0), D_s + 170.0), (xe - sgn * (cb_w - 45.0), cov + 80.0),
                    ]
                    dxf.msp.add_lwpolyline(cb_loop, dxfattribs={"layer": "REBAR_LINK"})
                    for k in range(min(n_cb, 16)):
                        yy = cov + k * (L_s - 2 * cov) / max(1, min(n_cb, 16) - 1)
                        polys.append([(pt[0], yy, pt[1]) for pt in cb_loop])
                cut_m = round_up_25mm(2.0 * cb_h + 1350.0)
                cnt = 2 * n_cb
            else:
                n_tr = int((L_s - 2 * cov) // sp_out) + 1
                dxf.msp.add_line((-hw + cov, cov + 28.0), (hw - cov, cov + 28.0), dxfattribs={"layer": "REBAR_TIE"})
                dxf.msp.add_line((-hw + cov, D_s - cov - 24.0), (hw - cov, D_s - cov - 24.0), dxfattribs={"layer": "REBAR_TIE"})
                for k in range(min(n_tr, 20)):
                    yy = cov + k * (L_s - 2 * cov) / max(1, min(n_tr, 20) - 1)
                    polys.append([(-hw + cov, yy, cov + 28.0), (hw - cov, yy, cov + 28.0)])
                    polys.append([(-hw + cov, yy, D_s - cov - 24.0), (hw - cov, yy, D_s - cov - 24.0)])
                cut_m = round_up_25mm(W_s - 2 * cov)
                cnt = 2 * n_tr

            uwt = unit_wt(eff_d)
            groups.append(StudioBarGroup(mark, role, "Solid Slab & Barrier", desc, shape, dia, alt, cnt, sp_out, cut_m, uwt, round(cnt * cut_m * uwt, 2), polys))

        dxf.add_dim_h((-hw, D_s + cb_h), (hw, D_s + cb_h), y_base=D_s + cb_h + 420.0)
        dxf.add_dim_v((hw, 0.0), (hw, D_s), x_base=hw + 360.0)
        dxf.add_dim_v((hw, D_s), (hw, D_s + cb_h), x_base=hw + 680.0)
        for idx, g in enumerate(groups[:4]):
            dxf.add_leader_callout((hw - 120.0, D_s - idx * 160.0), (hw + 920.0, D_s + cb_h - idx * 320.0), g.mark, f"T{int(g.dia_mm)} @ {int(g.spacing_mm or 150)} — {g.description[:28]}", side="right")
        total_kg = dxf.add_bbs_table((-3400.0, -850.0), groups)
        dxf.add_border_and_titleblock(-hw - 1100.0, -4400.0, hw + 4800.0, D_s + cb_h + 1000.0, conc_vol_m3, total_kg, f"{int(cov)} mm SLAB / 40 mm BARRIER (IRC:112)")

    total_steel_kg = round(sum(g.total_wt_kg for g in groups), 2)
    ratio_kg_m3 = round(total_steel_kg / max(conc_vol_m3, 0.01), 2)
    min_cov = 75 if cid in ("box_2cell", "pile_cap", "open_footing", "well_caisson", "abutment") else (45 if cid in ("tbeam_3g", "psci_girder", "psc_box_1cell", "cross_girder", "solid_slab") else 50)
    irc_ok = (cov >= min_cov) and (35.0 <= ratio_kg_m3 <= 360.0)

    return {
        "ok": True,
        "component": cid,
        "component_title": ALL_COMPONENTS[cid],
        "concrete_grade": c_grade,
        "steel_grade": s_grade,
        "cover_mm": cov,
        "min_cover_req_mm": min_cov,
        "concrete_m3": conc_vol_m3,
        "total_steel_kg": total_steel_kg,
        "steel_ratio_kg_m3": ratio_kg_m3,
        "irc112_pass": irc_ok,
        "dxf_text": dxf.to_dxf_string(),
        "bbs": [
            {k: v for k, v in asdict(g).items() if k != "polylines_3d_mm"}
            for g in groups
        ],
        "groups_3d": groups,
    }


def export_3d_wireframe_dxf(res: dict[str, Any]) -> str:
    """Exports pure 3D AutoCAD R2018 DXF with wireframe 3DPOLYLINE rebar (K-26.3: ZERO solid tubes)."""
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.header["$LWDISPLAY"] = 0
    msp = doc.modelspace()
    colors = {"main": 1, "curtailed": 30, "tie": 4, "link": 3, "skin": 4, "deck_tr": 6, "haunch": 3}
    for role, col in colors.items():
        lname = f"REBAR_3D_{role.upper()}"
        if lname not in doc.layers:
            doc.layers.add(lname, color=col, lineweight=15)
    for g in res.get("groups_3d", []):
        lname = f"REBAR_3D_{g.role.upper()}" if g.role in colors else "REBAR_3D_MAIN"
        for poly in g.polylines_3d_mm:
            if len(poly) >= 2:
                msp.add_polyline3d(poly, dxfattribs={"layer": lname})
    buf = io.StringIO()
    doc.write(buf)
    return buf.getvalue()


def export_all_8_components_zip(overrides_by_comp: dict[str, Any] | None = None) -> bytes:
    """Generates a complete ZIP containing all 13 AutoCAD R2018 2D GFC `.dxf` drawings + 3D wireframes + master BBS JSON."""
    ov = overrides_by_comp or {}
    mem = io.BytesIO()
    manifest: list[dict[str, Any]] = []
    with zipfile.ZipFile(mem, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, cid in enumerate(ALL_COMPONENTS.keys(), start=1):
            req = {"component": cid, **(ov.get(cid) or {})}
            res = build_component_gfc_and_3d(req)
            fname = f"GFC_{idx:02d}_{cid}_2d_rebar_and_bbs.dxf"
            zf.writestr(fname, res["dxf_text"])
            zf.writestr(f"3D_WIREFRAME_{idx:02d}_{cid}_rebar.dxf", export_3d_wireframe_dxf(res))
            manifest.append({
                "sheet": fname,
                "component": cid,
                "title": res["component_title"],
                "concrete_m3": res["concrete_m3"],
                "total_steel_kg": res["total_steel_kg"],
                "steel_ratio_kg_m3": res["steel_ratio_kg_m3"],
                "irc112_pass": res["irc112_pass"],
                "bbs": res["bbs"],
            })
        import json
        zf.writestr("00_MASTER_13_COMPONENT_BBS_SUMMARY.json", json.dumps(manifest, indent=2))
    mem.seek(0)
    return mem.read()
