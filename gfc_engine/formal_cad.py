"""Formal NHAI / MoRTH / State PWD Consultant GFC CAD Framework (`FormalCadSheet`).

Modeled 1-to-1 on the verified reference drawings on this PC:
  • NH-354 Minor/Major Bridge Consultant GFC Set (`MNB-GAD-100`, `MNB-RC-200`, `201`, `400`, `401`, `402`, `500`)
  • ASTRA Native CAD Set (`001..008 RCC T-Girder.dxf`, `01_ASTRA..06_ASTRA.dxf`)

Key Formal Consultant Features:
  1. True 1:1 mm Modelspace (`$INSUNITS = 4`, AutoCAD R2018 `AC1032`) + A3 Landscape Layout (`420 x 297 mm`).
  2. 43 Standard Engineering Layers with crisp ISO thin lineweights (`0.09 mm .. 0.35 mm`) + `DASHED` & `CENTER` linetypes.
  3. Full-Width Bottom Formal Consultant Titleblock Strip (`y = 7..29 mm` paper: Revision Table | Client | Proof Consultant | Design Consultant | Project | Title/Scale/Sheet | Drg No/Date/Rev/Sign-off) leaving a wide `404 x 258 mm` (`x = 8..412`, `y = 31..289`) formal drawing & right-schedule canvas!
  4. Circled Bar-Mark Callouts (`bar_callout` with collector dot `•` + orthogonal leader + circle `(G1)`), Formal Section Cut Flags (`section_cut`), Multi-Tier Associative `AcDbDimension` (`dimlfac = 1/zoom`), `▽` RL Flags, and Vector `SCHEDULE OF REINFORCEMENT (BBS)` Table rendering genuine bent `LWPOLYLINE` bar shapes (`shape_poly_norm`) with leg dimensions!
  5. Built-in `ezdxf.bbox` + Virtual-Entity (`*D` Dimension & Block) strict zero-overlap and border-compliance auditor.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import ezdxf
from ezdxf import bbox as ez_bbox
from ezdxf.enums import TextEntityAlignment
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy

from .master_schema import BBSRow, ProjectTitleMeta


FORMAL_LAYERS: list[tuple[str, int, str, int]] = [
    # (LayerName, ACI_Color, Linetype, Lineweight_100th_mm)
    ("BORDER_OUTER", 7, "CONTINUOUS", 35),
    ("TITLEBLOCK", 7, "CONTINUOUS", 25),
    ("TITLE_TEXT", 7, "CONTINUOUS", 18),
    ("CONC_OUTLINE", 7, "CONTINUOUS", 25),
    ("CONC_SECTION", 3, "CONTINUOUS", 30),
    ("CONC_HIDDEN", 8, "DASHED", 13),
    ("SUBSTRUCTURE", 7, "CONTINUOUS", 25),
    ("FOUNDATION", 7, "CONTINUOUS", 25),
    ("PILE_OUTLINE", 7, "CONTINUOUS", 20),
    ("PCC_BED", 8, "CONTINUOUS", 13),
    ("EARTH_SLOPE", 8, "CONTINUOUS", 13),
    ("WATER_LEVEL", 4, "DASHED", 15),
    ("SCOUR_LINE", 1, "DASHED", 15),
    ("CENTERLINE", 4, "CENTER", 13),
    ("BEARING", 4, "CONTINUOUS", 20),
    ("PEDESTAL", 7, "CONTINUOUS", 20),
    ("EXP_JOINT", 6, "CONTINUOUS", 18),
    ("WEARING_COAT", 6, "CONTINUOUS", 15),
    ("CRASH_BARRIER", 7, "CONTINUOUS", 20),
    ("APPROACH_SLAB", 7, "CONTINUOUS", 20),
    ("FILTER_MEDIA", 8, "CONTINUOUS", 13),
    ("REBAR_MAIN", 1, "CONTINUOUS", 18),       # Main steel — constant crisp weight (K-94)
    ("REBAR_TOP_DASH", 4, "DASHED", 18),       # Top-face dashed rebar in plan
    ("REBAR_SEC", 3, "CONTINUOUS", 18),        # Green secondary / distribution rebar
    ("REBAR_STIRRUP", 4, "CONTINUOUS", 18),    # Stirrups / spirals / links (Cyan ACI 4 — never dark ACI 5!)
    ("REBAR_SKIN", 6, "CONTINUOUS", 18),       # Skin / side-face / links
    ("REBAR_DOT", 1, "CONTINUOUS", 18),        # Cut bar cross-section dots
    ("PT_CABLE", 6, "CONTINUOUS", 25),         # Magenta post-tensioning parabolic cables / anchorages
    ("STEEL_MAIN", 4, "CONTINUOUS", 25),       # Cyan structural steel main plates / chords (dual-bg safe!)
    ("STEEL_SEC", 4, "CONTINUOUS", 18),        # Cyan structural steel stiffeners / webs / bracing
    ("BAR_MARK", 7, "CONTINUOUS", 15),         # Sleek bar marks & narrow-arrow leaders (pure ACI 7!)
    ("DIM_LINE", 3, "CONTINUOUS", 15),         # Crisp thin dimension lines (Green ACI 3)
    ("RANGE_ARROW", 3, "CONTINUOUS", 15),      # IS:2502 / SP:34 bar distribution range extents (Green ACI 3)
    ("LEADER_LINE", 7, "CONTINUOUS", 15),
    ("SECTION_MARK", 7, "CONTINUOUS", 25),
    ("LEVEL_FLAG", 3, "CONTINUOUS", 15),
    ("LEVEL_TEXT", 7, "CONTINUOUS", 15),       # RL / level labels (pure auto-inverting ACI 7!)
    ("HATCH_FINE", 8, "CONTINUOUS", 9),
    ("BBS_FRAME", 7, "CONTINUOUS", 18),
    ("BBS_SHAPE", 4, "CONTINUOUS", 18),
    ("TEXT_MAIN", 7, "CONTINUOUS", 18),
    ("TEXT_NOTE", 7, "CONTINUOUS", 15),
]


def bar_range(
    msp: Any,
    p0: tuple[float, float],
    p1: tuple[float, float],
    rep_pt: tuple[float, float] | None,
    label: str,
    mark: str | None = None,
    is_crossing: bool = False,
    text_h: float = 2.0,
    offset_dir: Any = None,
) -> dict[str, Any]:
    """Canonical IS:2502 / SP:34 bar distribution extent helper for Formal GFC sheets (`SH03..SH15`).

    Draws on `msp`:
      - Distribution extent line `p0 -> p1` on layer `RANGE_ARROW` (`ACI 3`, `const_width = 0`)
      - Perpendicular boundary ticks at `p0` and `p1`
      - Crisp filled outward arrowheads `<--->` at `p0` and `p1` (`BYLAYER`)
      - Representative-bar intersection marker at projected `rep_pt`:
        solid dot `●` (`is_crossing=False`) or open ring `○` (`is_crossing=True`) on `BAR_MARK` (`ACI 7`)
      - Readable `ACI 7` label on `TEXT_NOTE` + optional circular `mark` bubble on `BAR_MARK`,
        cleanly offset perpendicular to the extent line without overlap!
    """
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return {"proj_pt": (x0, y0), "p0": (x0, y0), "p1": (x1, y1), "mark": mark, "label": label}

    doc = getattr(msp, "doc", None)
    text_style = "Standard"
    if doc is not None:
        layer_defaults = {
            "RANGE_ARROW": (3, "CONTINUOUS", 15),
            "BAR_MARK": (7, "CONTINUOUS", 15),
            "TEXT_NOTE": (7, "CONTINUOUS", 15),
        }
        for lname, (col, lt, lw) in layer_defaults.items():
            if lname not in doc.layers:
                doc.layers.add(lname, color=col, linetype=lt if lt in doc.linetypes else "CONTINUOUS", lineweight=lw)
        if "ENG_ARIAL" in doc.styles:
            text_style = "ENG_ARIAL"

    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux

    if offset_dir is None:
        if ny < -0.1 or (abs(ny) <= 0.1 and nx < 0.0):
            nx, ny = -nx, -ny
    elif isinstance(offset_dir, str):
        od = offset_dir.strip().lower()
        want = {"up": (0.0, 1.0), "down": (0.0, -1.0), "right": (1.0, 0.0), "left": (-1.0, 0.0)}.get(od)
        if want is not None and (nx * want[0] + ny * want[1]) < 0.0:
            nx, ny = -nx, -ny
    elif isinstance(offset_dir, (int, float)):
        if float(offset_dir) < 0.0:
            nx, ny = -nx, -ny
    elif isinstance(offset_dir, (tuple, list)) and len(offset_dir) >= 2:
        ox, oy = float(offset_dir[0]), float(offset_dir[1])
        if (nx * ox + ny * oy) < 0.0:
            nx, ny = -nx, -ny

    th = max(0.5, float(text_h))
    half_tk = 0.65 * th
    al = min(1.05 * th, 0.35 * L)
    aw = 0.20 * th

    # 1. Distribution extent line
    msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": "RANGE_ARROW"})

    # 2. Perpendicular boundary ticks at both ends
    msp.add_line((x0 - nx * half_tk, y0 - ny * half_tk), (x0 + nx * half_tk, y0 + ny * half_tk), dxfattribs={"layer": "RANGE_ARROW"})
    msp.add_line((x1 - nx * half_tk, y1 - ny * half_tk), (x1 + nx * half_tk, y1 + ny * half_tk), dxfattribs={"layer": "RANGE_ARROW"})

    # 3. Filled outward arrowheads (<--->)
    tri0 = [(x0, y0), (x0 + ux * al + nx * aw, y0 + uy * al + ny * aw), (x0 + ux * al - nx * aw, y0 + uy * al - ny * aw)]
    tri1 = [(x1, y1), (x1 - ux * al + nx * aw, y1 - uy * al + ny * aw), (x1 - ux * al - nx * aw, y1 - uy * al - ny * aw)]
    msp.add_solid([tri0[0], tri0[1], tri0[2], tri0[2]], dxfattribs={"layer": "RANGE_ARROW", "color": 256})
    msp.add_solid([tri1[0], tri1[1], tri1[2], tri1[2]], dxfattribs={"layer": "RANGE_ARROW", "color": 256})

    # 4. Projected representative bar point: solid dot ● or open ring ○
    if rep_pt is not None:
        rx, ry = float(rep_pt[0]), float(rep_pt[1])
        t_proj = max(0.0, min(L, (rx - x0) * ux + (ry - y0) * uy))
    else:
        t_proj = 0.5 * L
    px_p = x0 + t_proj * ux
    py_p = y0 + t_proj * uy

    if is_crossing:
        r_mark = 0.52 * th
        msp.add_circle((px_p, py_p), r_mark, dxfattribs={"layer": "BAR_MARK"})
    else:
        r_mark = 0.38 * th
        dot_pl = msp.add_lwpolyline(
            [(px_p - 0.5 * r_mark, py_p, 1.0), (px_p + 0.5 * r_mark, py_p, 1.0)],
            format="xyb",
            close=True,
            dxfattribs={"layer": "BAR_MARK"},
        )
        dot_pl.dxf.const_width = r_mark

    # 5. Readable ACI 7 label + optional circular bar-mark bubble (clear of extent line)
    mk_clean = str(mark).strip() if mark is not None else ""
    lbl_clean = (
        str(label or "")
        .replace("\u00d8", "T")
        .replace("\u00f8", "T")
        .replace("\u03a6", "T")
        .replace("\u00b0", " deg")
        .strip()
    )
    is_mostly_horiz = abs(ux) >= abs(uy)

    def _place_txt(txt: str, tx: float, ty: float, h: float, layer: str, align: TextEntityAlignment) -> Any:
        t = msp.add_text(txt, dxfattribs={"height": float(h), "layer": layer, "style": text_style})
        t.set_placement((float(tx), float(ty)), align=align)
        return t

    if mk_clean:
        r_bub = 1.15 * th
        off_d = max(2.4 * th, r_bub + half_tk + 0.65 * th)
        bx = px_p + nx * off_d
        by = py_p + ny * off_d
        msp.add_line(
            (px_p + nx * r_mark, py_p + ny * r_mark),
            (bx - nx * r_bub, by - ny * r_bub),
            dxfattribs={"layer": "BAR_MARK"},
        )
        msp.add_circle((bx, by), r_bub, dxfattribs={"layer": "BAR_MARK"})
        h_mk = th * (0.72 if len(mk_clean) >= 3 else 0.88)
        _place_txt(mk_clean, bx, by, h_mk, "BAR_MARK", TextEntityAlignment.MIDDLE_CENTER)
        if lbl_clean:
            if is_mostly_horiz or nx >= 0.0:
                _place_txt(lbl_clean, bx + r_bub + 0.55 * th, by, th, "TEXT_NOTE", TextEntityAlignment.MIDDLE_LEFT)
            else:
                _place_txt(lbl_clean, bx - r_bub - 0.55 * th, by, th, "TEXT_NOTE", TextEntityAlignment.MIDDLE_RIGHT)
    elif lbl_clean:
        off_d = half_tk + 0.55 * th
        tx = px_p + nx * off_d
        ty = py_p + ny * off_d
        if is_mostly_horiz:
            al_txt = TextEntityAlignment.BOTTOM_CENTER if ny >= 0.0 else TextEntityAlignment.TOP_CENTER
        else:
            al_txt = TextEntityAlignment.MIDDLE_LEFT if nx >= 0.0 else TextEntityAlignment.MIDDLE_RIGHT
        _place_txt(lbl_clean, tx, ty, th, "TEXT_NOTE", al_txt)

    return {
        "proj_pt": (px_p, py_p),
        "p0": (x0, y0),
        "p1": (x1, y1),
        "mark": mk_clean or None,
        "label": lbl_clean,
    }


class FormalCadSheet:
    """A3 Landscape (`420 x 297 mm` paper scaled by `S` in 1:1 mm Modelspace) Formal Consultant Sheet."""

    PAPER_W = 420.0
    PAPER_H = 297.0

    def __init__(
        self,
        sheet_scale: float,
        drg_no: str,
        sheet_no: str,
        cad_settings: dict[str, Any] | None = None,
    ) -> None:
        from app.cad_2d_settings import resolve_cad_2d_settings

        self.S = float(sheet_scale)
        self.drg_no = drg_no
        self.sheet_no = sheet_no
        self.cad_cfg: dict[str, Any] = resolve_cad_2d_settings(cad_settings)
        self.doc = ezdxf.new("R2018", setup=True)
        self.doc.header["$INSUNITS"] = 4        # Millimeters (1:1)
        self.doc.header["$MEASUREMENT"] = 1     # Metric
        self.doc.header["$LWDISPLAY"] = 1 if self.cad_cfg.get("show_lineweights", False) else 0
        self.msp = self.doc.modelspace()
        self.text_boxes: list[tuple[float, float, float, float, str]] = []
        self._registered_bar_callouts: list[dict[str, Any]] = []
        self._last_bbs_marks: list[str] = []
        self._init_layers_and_styles()

    def p(self, mm_paper: float) -> float:
        """Convert A3 paper millimeters to 1:1 Modelspace millimeters."""
        return float(mm_paper) * self.S

    def _init_layers_and_styles(self) -> None:
        from app.cad_2d_settings import (
            apply_layer_color_and_lw,
            hex_to_aci,
            mm_to_dxf_lineweight,
            rebar_role_hex_color,
            rebar_role_lineweight_mm,
        )

        cfg = self.cad_cfg
        is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"

        for lt in ("DASHED", "CENTER"):
            if lt not in self.doc.linetypes:
                self.doc.linetypes.add(lt, pattern=[0.6, 0.4, -0.2] if lt == "DASHED" else [1.0, 0.6, -0.15, 0.15, -0.15])
        self.doc.header["$LTSCALE"] = self.p(2.2)

        rebar_layers = {"REBAR_MAIN", "REBAR_TOP_DASH", "REBAR_SEC", "REBAR_STIRRUP", "REBAR_SKIN", "REBAR_DOT"}
        top_lt = str(cfg.get("top_bar_linetype") or "DASHED").upper()
        if top_lt not in self.doc.linetypes:
            top_lt = "CONTINUOUS"
        conc_lw = float(cfg.get("concrete_lineweight_mm") or 0.30)

        for name, col, ltype, lw in FORMAL_LAYERS:
            lt_use = top_lt if name == "REBAR_TOP_DASH" else (ltype if ltype in self.doc.linetypes else "CONTINUOUS")
            if name not in self.doc.layers:
                lyr = self.doc.layers.add(name, color=(7 if is_mono else col), linetype=lt_use, lineweight=lw)
            else:
                lyr = self.doc.layers.get(name)
            if name in rebar_layers:
                apply_layer_color_and_lw(
                    lyr,
                    rebar_role_hex_color(cfg, name),
                    rebar_role_lineweight_mm(cfg, name),
                    monochrome=is_mono,
                )
            elif name in ("CONC_OUTLINE", "CONC_SECTION"):
                lyr.dxf.lineweight = mm_to_dxf_lineweight(conc_lw)
                if is_mono:
                    lyr.dxf.color = 7
            elif name in ("BAR_MARK", "LEADER_LINE"):
                # Pure auto-inverting ACI 7 (NO dark TrueColor RGB — legible in both dark AutoCAD & white PDF!)
                lyr.dxf.color = 7
                lyr.dxf.discard("true_color")
                lyr.dxf.lineweight = mm_to_dxf_lineweight(0.15)
            elif name == "DIM_LINE":
                # Pure crisp ACI 3 Green (or ACI 7 monochrome) — NEVER dark #0369A1 TrueColor!
                lyr.dxf.color = 7 if is_mono else 3
                lyr.dxf.discard("true_color")
                lyr.dxf.lineweight = mm_to_dxf_lineweight(0.15)
            elif is_mono:
                lyr.dxf.color = 7
                lyr.dxf.discard("true_color")

        if "ENG_ARIAL" not in self.doc.styles:
            self.doc.styles.add("ENG_ARIAL", font="arial.ttf")

        from app.cad_style_ssot import sanitize_hex_for_autocad_aci

        d_txt_sc = float(cfg.get("dim_text_scale") or 1.0)
        d_arr_sc = float(cfg.get("dim_arrow_scale") or 0.85)
        d_ext_sc = float(cfg.get("dim_ext_scale") or 1.0)
        d_col_aci = 7 if is_mono else sanitize_hex_for_autocad_aci(str(cfg.get("dim_color") or "#0369A1"), role="dim")
        d_txt_aci = 7 if is_mono else sanitize_hex_for_autocad_aci(str(cfg.get("dim_text_color") or "#0F172A"), role="text")
        d_style = str(cfg.get("dim_arrow_style") or "narrow_arrow").lower()

        self.dimstyle_name = f"FORMAL_DIM_{int(round(self.S))}"
        if self.dimstyle_name not in self.doc.dimstyles:
            ds = self.doc.dimstyles.add(self.dimstyle_name)
            ds.dxf.dimtxsty = "ENG_ARIAL"
            ds.dxf.dimtxt = self.p(1.75 * d_txt_sc)
            ds.dxf.dimasz = self.p(1.45 * d_arr_sc)
            ds.dxf.dimexo = self.p(1.15 * d_ext_sc)
            ds.dxf.dimexe = self.p(0.85 * d_ext_sc)
            ds.dxf.dimgap = self.p(0.50 * d_txt_sc)
            ds.dxf.dimtad = 1 if str(cfg.get("dim_text_pos") or "above") == "above" else 0
            ds.dxf.dimtih = 0
            ds.dxf.dimtoh = 0
            ds.dxf.dimdec = int(cfg.get("dim_precision") or 0)
            ds.dxf.dimclrd = d_col_aci
            ds.dxf.dimclre = d_col_aci
            ds.dxf.dimclrt = d_txt_aci
            if d_style == "arch_tick":
                ds.dxf.dimtsz = self.p(0.82 * d_arr_sc)
            elif d_style == "small_dot":
                try:
                    ds.set_arrows(blk="_DOTSMALL", size=self.p(1.0 * d_arr_sc))
                except Exception:
                    pass

    # =========================================================================
    # Core 1:1 / Scaled Geometric Primitives
    # =========================================================================
    def line(self, p1: tuple[float, float], p2: tuple[float, float], layer: str = "CONC_OUTLINE"):
        return self.msp.add_line((float(p1[0]), float(p1[1])), (float(p2[0]), float(p2[1])), dxfattribs={"layer": layer})

    def poly(self, pts: list[tuple[float, float]], layer: str = "CONC_OUTLINE", closed: bool = False):
        return self.msp.add_lwpolyline([(float(x), float(y)) for x, y in pts], close=closed, dxfattribs={"layer": layer})

    def rect(self, x0: float, y0: float, x1: float, y1: float, layer: str = "CONC_OUTLINE"):
        return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer=layer, closed=True)

    def circle(self, center: tuple[float, float], radius: float, layer: str = "CONC_OUTLINE", solid_fill: bool = False):
        c = self.msp.add_circle((float(center[0]), float(center[1])), float(radius), dxfattribs={"layer": layer})
        if solid_fill:
            pts = [
                (center[0] + radius * math.cos(2.0 * math.pi * k / 18),
                 center[1] + radius * math.sin(2.0 * math.pi * k / 18))
                for k in range(18)
            ]
            self.hatch_poly(pts, pattern="SOLID", layer=layer)
        return c

    def arc(self, center: tuple[float, float], radius: float, start_deg: float, end_deg: float, layer: str = "CONC_OUTLINE"):
        return self.msp.add_arc((float(center[0]), float(center[1])), float(radius), float(start_deg), float(end_deg), dxfattribs={"layer": layer})

    def hatch_poly(self, pts: list[tuple[float, float]], pattern: str = "ANSI31", scale: float | None = None,
                   angle: float = 0.0, layer: str = "HATCH_FINE"):
        h = self.msp.add_hatch(dxfattribs={"layer": layer})
        pat = pattern.upper()
        if pat == "SOLID":
            h.set_solid_fill(color=256)
        else:
            sc = scale if scale is not None else (1.2 * self.S if pat == "ANSI31" else 0.04 * self.S)
            h.set_pattern_fill(pat, color=256, scale=float(sc), angle=float(angle))
        h.paths.add_polyline_path([(float(x), float(y)) for x, y in pts], is_closed=True)
        return h

    def hatch_rect(self, x0: float, y0: float, x1: float, y1: float, pattern: str = "ANSI31",
                   scale: float | None = None, angle: float = 0.0, layer: str = "HATCH_FINE"):
        return self.hatch_poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], pattern=pattern, scale=scale, angle=angle, layer=layer)

    def pcc_stipple_rect(self, x0: float, y0: float, x1: float, y1: float, zoom: float = 1.0):
        """Draw crisp formal M15 PCC leveling-course border + clean aggregate triangles & stipple dots (never oversized!)."""
        self.rect(x0, y0, x1, y1, layer="PCC_BED")
        xa, xb = min(x0, x1), max(x0, x1)
        ya, yb = min(y0, y1), max(y0, y1)
        h_box = yb - ya
        if h_box <= 1e-3:
            return
        step = max(h_box * 2.2, self.p(2.6))
        tri_s = min(0.36 * h_box, self.p(0.85))
        yc = 0.5 * (ya + yb)
        x_cur = xa + 0.55 * step
        idx = 0
        while x_cur < xb - 0.4 * step:
            ang_off = 0.4 * (idx % 3)
            pts = [
                (x_cur + tri_s * math.cos(ang_off + 2.094 * m),
                 yc + tri_s * math.sin(ang_off + 2.094 * m))
                for m in range(3)
            ]
            self.poly(pts, layer="HATCH_FINE", closed=True)
            if x_cur + 0.5 * step < xb - 0.3 * step:
                self.circle((x_cur + 0.5 * step, yc + (0.18 if idx % 2 == 0 else -0.18) * h_box),
                            0.12 * tri_s, layer="HATCH_FINE", solid_fill=True)
            x_cur += step
            idx += 1

    def break_line_h(self, cx: float, y: float, half_w: float, layer: str = "SECTION_MARK"):
        """Standard civil horizontal break symbol `──╱╲──` for truncated piles/shafts."""
        zig = 0.14 * half_w
        pts = [
            (cx - 1.18 * half_w, y),
            (cx - 0.18 * half_w, y),
            (cx - 0.08 * half_w, y + zig),
            (cx + 0.08 * half_w, y - zig),
            (cx + 0.18 * half_w, y),
            (cx + 1.18 * half_w, y),
        ]
        self.poly(pts, layer=layer, closed=False)

    def break_line_v(self, x: float, cy: float, half_h: float, layer: str = "SECTION_MARK"):
        """Standard civil vertical break symbol for truncated beams/slabs."""
        zig = 0.14 * half_h
        pts = [
            (x, cy - 1.15 * half_h),
            (x, cy - 0.18 * half_h),
            (x + zig, cy - 0.08 * half_h),
            (x - zig, cy + 0.08 * half_h),
            (x, cy + 0.18 * half_h),
            (x, cy + 1.15 * half_h),
        ]
        self.poly(pts, layer=layer, closed=False)

    # =========================================================================
    # Text, View Titles, Associative Dimensions, Circled Bar Marks & Section Cuts
    # =========================================================================
    def text(self, pos: tuple[float, float], txt: str, height_paper: float = 1.85, layer: str = "TEXT_MAIN",
             align: str = "LEFT", rotation: float = 0.0, record_bbox: bool = True):
        # Convert Ø/ø/%%c into crisp IS:2502 ASCII (T25 / DIA 1000) so ezdxf MatplotlibBackend never renders solid-filled tofu glyphs!
        import re as _re
        s_txt = str(txt)
        s_txt = _re.sub(r"x\s*[øØ](\d+)", r"x DIA \1", s_txt)
        s_txt = _re.sub(r"\b100[øØ]\b", "100mm DIA", s_txt)
        s_txt = _re.sub(r"\b(\d{1,2})[øØ]", r"T\1", s_txt)
        s_txt = _re.sub(r"[øØ](\d+)", r"DIA \1", s_txt)
        s_txt = s_txt.replace("Ø", "DIA ").replace("ø", "DIA ").replace("%%c", "DIA ")
        if not s_txt.strip():
            return None
        h = self.p(height_paper)
        amap = {
            "LEFT": TextEntityAlignment.LEFT,
            "CENTER": TextEntityAlignment.CENTER,
            "MIDDLE": TextEntityAlignment.MIDDLE_CENTER,
            "RIGHT": TextEntityAlignment.RIGHT,
            "TOP_LEFT": TextEntityAlignment.TOP_LEFT,
            "TOP_CENTER": TextEntityAlignment.TOP_CENTER,
            "BOTTOM_CENTER": TextEntityAlignment.BOTTOM_CENTER,
            "MIDDLE_LEFT": TextEntityAlignment.MIDDLE_LEFT,
            "MIDDLE_RIGHT": TextEntityAlignment.MIDDLE_RIGHT,
        }
        t = self.msp.add_text(s_txt, height=h, rotation=float(rotation), dxfattribs={"layer": layer, "style": "ENG_ARIAL"})
        t.set_placement((float(pos[0]), float(pos[1])), align=amap.get(align.upper(), TextEntityAlignment.LEFT))

        if record_bbox:
            w_est = len(s_txt) * h * 0.58
            x, y = float(pos[0]), float(pos[1])
            au = align.upper()
            if abs(rotation) < 10.0:
                bx0 = x - 0.5 * w_est if ("CENTER" in au or au == "MIDDLE") else (x - w_est if "RIGHT" in au else x)
                bx1 = bx0 + w_est
                by0 = y - 0.5 * h if "MIDDLE" in au else (y - h if "TOP" in au else y)
                by1 = by0 + h
            else:
                bx0, bx1 = x - 0.55 * h, x + 0.55 * h
                by0, by1 = y - 0.5 * w_est, y + 0.5 * w_est
            self.text_boxes.append((bx0, by0, bx1, by1, s_txt))
        return t

    def view_title(self, cx: float, y_paper_or_model: float, title: str, scale_str: str, in_paper: bool = False):
        """Double-underlined NH/PWD formal view title placed BELOW a view (matching MNB-GAD-100 & 001_GA)."""
        ym = self.p(y_paper_or_model) if in_paper else float(y_paper_or_model)
        self.text((cx, ym), title, height_paper=2.55, layer="TEXT_MAIN", align="CENTER")
        hw = max(self.p(12.0), len(title) * self.p(2.55) * 0.31)
        self.line((cx - hw, ym - self.p(0.55)), (cx + hw, ym - self.p(0.55)), layer="DIM_LINE")
        self.line((cx - hw, ym - self.p(1.05)), (cx + hw, ym - self.p(1.05)), layer="DIM_LINE")
        if scale_str:
            self.text((cx, ym - self.p(3.25)), f"({scale_str})", height_paper=1.70, layer="TEXT_NOTE", align="CENTER")

    def dim_linear(self, p1: tuple[float, float], p2: tuple[float, float], base_pos: float,
                   angle: float = 0.0, zoom: float = 1.0, text_override: str | None = None,
                   height_paper: float = 1.70):
        from app.cad_2d_settings import format_dim_value_text
        from app.cad_style_ssot import sanitize_hex_for_autocad_aci

        cfg = self.cad_cfg
        is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"
        t_sc = float(cfg.get("dim_text_scale") or 1.0)
        a_sc = float(cfg.get("dim_arrow_scale") or 0.85)
        e_sc = float(cfg.get("dim_ext_scale") or 1.0)
        d_style = str(cfg.get("dim_arrow_style") or "narrow_arrow").lower()
        d_col = 7 if is_mono else sanitize_hex_for_autocad_aci(str(cfg.get("dim_color") or "#0369A1"), role="dim")
        t_col = 7 if is_mono else sanitize_hex_for_autocad_aci(str(cfg.get("dim_text_color") or "#0F172A"), role="text")
        base = (0.5 * (p1[0] + p2[0]), float(base_pos)) if abs(angle) < 1e-3 else (float(base_pos), 0.5 * (p1[1] + p2[1]))
        overrides: dict[str, Any] = {
            "dimlfac": round(1.0 / float(zoom), 6),
            "dimtxt": self.p(height_paper * t_sc),
            "dimasz": self.p((1.35 if d_style == "narrow_arrow" else 1.50) * a_sc),
            "dimexo": self.p(1.05 * e_sc),
            "dimexe": self.p(0.82 * e_sc),
            "dimgap": self.p(0.48 * t_sc),
            "dimtad": 1 if str(cfg.get("dim_text_pos") or "above") == "above" else 0,
            "dimdec": int(cfg.get("dim_precision") or 0),
            "dimclrd": d_col,
            "dimclre": d_col,
            "dimclrt": t_col,
        }
        if d_style == "arch_tick":
            overrides["dimtsz"] = self.p(0.78 * a_sc)
        kw: dict[str, Any] = {
            "base": base,
            "p1": (float(p1[0]), float(p1[1])),
            "p2": (float(p2[0]), float(p2[1])),
            "angle": float(angle),
            "dimstyle": self.dimstyle_name,
            "dxfattribs": {"layer": "DIM_LINE"},
            "override": overrides,
        }
        if text_override is not None:
            kw["text"] = str(text_override)
        elif str(cfg.get("dim_units") or "mm") == "m":
            raw_mm = (abs(p2[0] - p1[0]) if abs(angle) < 1e-3 else abs(p2[1] - p1[1])) / max(1e-6, float(zoom))
            kw["text"] = format_dim_value_text(raw_mm, cfg)
        d = self.msp.add_linear_dim(**kw)
        d.render()
        return d

    def _draw_leader_tip_arrow(self, tip_pt: tuple[float, float], from_pt: tuple[float, float], layer: str = "BAR_MARK") -> None:
        """Draw sleek narrow closed-filled CAD arrowhead (or configured tip style) at bar-callout tip (K-94)."""
        cfg = self.cad_cfg
        tip_style = str(cfg.get("callout_leader_tip") or "narrow_arrow").lower()
        if tip_style == "none":
            return
        tx, ty = float(tip_pt[0]), float(tip_pt[1])
        fx, fy = float(from_pt[0]), float(from_pt[1])
        dx, dy = fx - tx, fy - ty
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            ux, uy = 1.0, 0.0
        else:
            ux, uy = dx / dist, dy / dist
        px, py = -uy, ux

        len_sc = float(cfg.get("callout_arrow_length_scale") or 1.0)
        aspect = float(cfg.get("callout_arrow_aspect") or 0.20)
        arr_len = self.p(1.85 * len_sc)
        half_w = max(self.p(0.18), arr_len * aspect)

        if tip_style == "micro_dot":
            self.circle((tx, ty), self.p(0.24 * len_sc), layer=layer, solid_fill=True)
            return
        if tip_style == "arch_tick":
            tl = arr_len * 0.42
            c45 = 0.7071
            rx, ry = ux * c45 - uy * c45, ux * c45 + uy * c45
            self.line((tx - rx * tl, ty - ry * tl), (tx + rx * tl, ty + ry * tl), layer=layer)
            return

        b1 = (tx + ux * arr_len + px * half_w, ty + uy * arr_len + py * half_w)
        b2 = (tx + ux * arr_len - px * half_w, ty + uy * arr_len - py * half_w)
        if tip_style == "open_arrow":
            self.poly([b1, (tx, ty), b2], layer=layer, closed=False)
            return

        # Default `"narrow_arrow"`: razor-sharp closed-filled CAD triangle (SOLID + HATCH)
        try:
            self.msp.add_solid([(tx, ty), b1, b2], dxfattribs={"layer": layer})
        except Exception:
            pass
        self.hatch_poly([(tx, ty), b1, b2], pattern="SOLID", layer=layer)
        self.poly([(tx, ty), b1, b2], layer=layer, closed=True)

    def rebar_dot(
        self,
        center: tuple[float, float],
        dia_mm: float = 20.0,
        zoom: float = 1.0,
        role_layer: str = "REBAR_MAIN",
    ):
        """Emit cut-bar dot honoring K-94 `bar_dot_mode`, `bar_dot_paper_mm`, `bar_dot_scale`, `bar_dot_fill`, & `bar_dot_color_mode`."""
        cfg = self.cad_cfg
        mode = str(cfg.get("bar_dot_mode") or "constant").lower()
        d_sc = float(cfg.get("bar_dot_scale") or 1.0)
        if mode == "proportional":
            rad = max(self.p(0.22), min(self.p(1.10), 0.50 * float(dia_mm) * float(zoom) * d_sc))
        else:
            rad = max(self.p(0.18), min(self.p(1.15), self.p(0.50 * float(cfg.get("bar_dot_paper_mm") or 0.62) * d_sc)))
        lyr = role_layer if str(cfg.get("bar_dot_color_mode") or "by_role").lower() == "by_role" else "REBAR_DOT"
        solid = str(cfg.get("bar_dot_fill") or "solid").lower() != "hollow"
        return self.circle(center, rad, layer=lyr, solid_fill=solid)

    def leader_note(self, tip: tuple[float, float], elbow: tuple[float, float], lines: list[str],
                    side: str = "right", height_paper: float = 1.55):
        sgn = 1.0 if side == "right" else -1.0
        end = (elbow[0] + sgn * self.p(2.6), elbow[1])
        self.poly([(float(tip[0]), float(tip[1])), (float(elbow[0]), float(elbow[1])), end], layer="LEADER_LINE", closed=False)
        self._draw_leader_tip_arrow(tip, elbow, layer="LEADER_LINE")
        align = "LEFT" if side == "right" else "RIGHT"
        t_sc = float(self.cad_cfg.get("callout_text_scale") or 0.95)
        hp = height_paper * t_sc
        lh = self.p(hp * 1.34)
        for idx, ln in enumerate(lines):
            ty = end[1] + (len(lines) - 1 - idx) * lh - 0.32 * self.p(hp)
            self.text((end[0] + sgn * self.p(0.65), ty), ln, height_paper=hp, layer="TEXT_NOTE", align=align)

    def bar_callout(self, bar_pt: tuple[float, float], circle_center: tuple[float, float],
                    mark: str, note: str = "", note_side: str = "right", radius_paper: float = 1.95):
        """Formal NH/PWD Rebar Callout with sleek narrow CAD arrowhead + compact bar-mark bubble (K-94)."""
        cfg = self.cad_cfg
        bub_sc = float(cfg.get("callout_bubble_scale") or 0.88)
        txt_sc = float(cfg.get("callout_text_scale") or 0.95)
        bub_shape = str(cfg.get("callout_bubble_shape") or "circle").lower()
        r = self.p(radius_paper * bub_sc)

        dx = circle_center[0] - bar_pt[0]
        dy = circle_center[1] - bar_pt[1]
        dist = math.hypot(dx, dy)
        if dist > r + 1e-3:
            edge_pt = (circle_center[0] - dx * (r / dist), circle_center[1] - dy * (r / dist)) if bub_shape != "none" else circle_center
            self.line(bar_pt, edge_pt, layer="BAR_MARK")
            self._draw_leader_tip_arrow(bar_pt, edge_pt, layer="BAR_MARK")
        else:
            self._draw_leader_tip_arrow(bar_pt, (bar_pt[0] + self.p(3.0), bar_pt[1]), layer="BAR_MARK")

        mk_txt = str(mark).strip()
        h_mk = min(1.48, radius_paper * bub_sc * txt_sc * (0.58 if len(mk_txt) >= 3 else 0.76))
        t_mk = None
        if bub_shape == "hexagon":
            hex_pts = [(circle_center[0] + r * 1.08 * math.cos(k * math.pi / 3.0), circle_center[1] + r * 1.08 * math.sin(k * math.pi / 3.0)) for k in range(6)]
            self.poly(hex_pts, layer="BAR_MARK", closed=True)
            t_mk = self.text(circle_center, mk_txt, height_paper=h_mk, layer="BAR_MARK", align="MIDDLE")
        elif bub_shape == "none":
            note = f"[{mk_txt}] {note}".strip()
        else:
            self.circle(circle_center, r, layer="BAR_MARK", solid_fill=False)
            t_mk = self.text(circle_center, mk_txt, height_paper=h_mk, layer="BAR_MARK", align="MIDDLE")

        t_note = None
        if note:
            sgn = 1.0 if note_side == "right" else -1.0
            tx = circle_center[0] + sgn * ((r + self.p(0.8)) if bub_shape != "none" else self.p(0.4))
            t_note = self.text((tx, circle_center[1]), note, height_paper=1.42 * txt_sc, layer="TEXT_NOTE",
                               align="MIDDLE_LEFT" if note_side == "right" else "MIDDLE_RIGHT")

        self._registered_bar_callouts.append({
            "orig_mark": mk_txt,
            "mark": mk_txt,
            "orig_note": note,
            "t_mk": t_mk,
            "t_note": t_note,
            "bub_shape": bub_shape,
        })

    def bar_range(
        self,
        p0: tuple[float, float],
        p1: tuple[float, float],
        rep_pt: tuple[float, float] | None,
        label: str,
        mark: str | None = None,
        is_crossing: bool = False,
        text_h_paper: float = 1.65,
        offset_dir: Any = None,
    ) -> dict[str, Any]:
        """Sheet-scaled convenience wrapper around canonical `bar_range(msp, ...)`."""
        res = bar_range(
            self.msp,
            p0,
            p1,
            rep_pt,
            label,
            mark=mark,
            is_crossing=is_crossing,
            text_h=self.p(text_h_paper),
            offset_dir=offset_dir,
        )
        if res.get("mark"):
            self._registered_bar_callouts.append({
                "orig_mark": res["mark"],
                "mark": res["mark"],
                "orig_note": res.get("label") or "",
                "t_mk": None,
                "t_note": None,
                "bub_shape": "circle",
            })
        return res

    def grid_bubble(self, x: float, y_center: float, label: str, radius_paper: float = 2.6):
        r = self.p(radius_paper)
        self.circle((x, y_center), r, layer="SECTION_MARK")
        self.text((x, y_center), label, height_paper=1.85, layer="TITLE_TEXT", align="MIDDLE")

    def section_cut_v(self, x: float, y_bot: float, y_top: float, label: str, look_dir: str = "left"):
        """Vertical section plane cut line with filled directional triangles at top & bottom (e.g. Section 1-1, B-B)."""
        sgn = -1.0 if look_dir == "left" else 1.0
        aw = self.p(2.6)
        ah = self.p(1.5)
        self.line((x, y_bot), (x, y_bot + self.p(3.2)), layer="SECTION_MARK")
        self.line((x, y_top - self.p(3.2)), (x, y_top), layer="SECTION_MARK")
        for yy in (y_bot, y_top):
            self.line((x, yy), (x + sgn * aw, yy), layer="SECTION_MARK")
            tri = [(x + sgn * aw, yy), (x + sgn * (aw - ah), yy + 0.55 * ah), (x + sgn * (aw - ah), yy - 0.55 * ah)]
            self.hatch_poly(tri, pattern="SOLID", layer="SECTION_MARK")
            self.text((x + sgn * (aw + self.p(1.2)), yy), label, height_paper=1.85, layer="SECTION_MARK", align="MIDDLE")

    def level_flag(self, x_anchor: float, y_lvl: float, label: str, rl_m: float, side: str = "right"):
        sgn = 1.0 if side == "right" else -1.0
        x_end = x_anchor + sgn * self.p(20.5)
        self.line((x_anchor, y_lvl), (x_end, y_lvl), layer="LEVEL_FLAG")
        tx = x_anchor + sgn * self.p(2.4)
        tw, th = self.p(1.9), self.p(2.3)
        self.poly([(tx, y_lvl), (tx - 0.5 * tw, y_lvl + th), (tx + 0.5 * tw, y_lvl + th)], layer="LEVEL_FLAG", closed=True)
        self.hatch_poly([(tx, y_lvl), (tx, y_lvl + th), (tx + 0.5 * tw * sgn, y_lvl + th)], pattern="SOLID", layer="LEVEL_FLAG")
        al = "RIGHT" if side == "right" else "LEFT"
        self.text((x_end, y_lvl + self.p(0.65)), label, height_paper=1.45, layer="TEXT_NOTE", align=al)
        self.text((x_end, y_lvl - self.p(2.05)), f"RL {rl_m:.3f}", height_paper=1.45, layer="TEXT_NOTE", align=al)

    # =========================================================================
    # Full-Width Bottom NH / State PWD Consultant Titleblock Strip (y = 7..29 mm)
    # =========================================================================
    def draw_formal_border_and_bottom_strip(self, meta: ProjectTitleMeta, drawing_title: str, scale_label: str = "AS SHOWN") -> None:
        """Draw double border + full-width bottom formal consultant strip matching NH-354 `MNB-GAD-100..500`."""
        self.rect(self.p(5.0), self.p(5.0), self.p(415.0), self.p(292.0), layer="BORDER_OUTER")
        self.rect(self.p(8.0), self.p(7.0), self.p(412.0), self.p(289.0), layer="TITLEBLOCK")

        y0, y1 = self.p(7.0), self.p(28.5)
        self.line((self.p(8.0), y1), (self.p(412.0), y1), layer="TITLEBLOCK")

        # Column X-dividers across [8 .. 412 mm] (Total width = 404 mm):
        # [8..58 Rev Table] | [58..116 Client] | [116..178 Design Consultant] | [178..264 Project] | [264..346 Drawing Title & Scale] | [346..412 Drg No / Date / Sign]
        x_cols = [8.0, 58.0, 116.0, 178.0, 264.0, 346.0, 412.0]
        for xc in x_cols[1:-1]:
            self.line((self.p(xc), y0), (self.p(xc), y1), layer="TITLEBLOCK")

        # Col 1 [8..58]: Formal Revision Table
        rx0, rx1 = self.p(8.0), self.p(58.0)
        rh = (y1 - y0) / 4.0
        for k in range(1, 4):
            self.line((rx0, y1 - k * rh), (rx1, y1 - k * rh), layer="TITLEBLOCK")
        for rvx in (15.0, 26.0, 48.0):
            self.line((self.p(rvx), y0), (self.p(rvx), y1), layer="TITLEBLOCK")
        for xp, hd in [(11.5, "REV"), (20.5, "DATE"), (37.0, "DESCRIPTION"), (53.0, "APPR")]:
            self.text((self.p(xp), y1 - 0.5 * rh), hd, height_paper=1.20, layer="TITLE_TEXT", align="MIDDLE")
        for xp, val in [(11.5, "R0"), (20.5, meta.issue_date), (37.0, "ISSUED FOR GFC"), (53.0, "AIC")]:
            self.text((self.p(xp), y1 - 1.5 * rh), val, height_paper=1.18, layer="TEXT_NOTE", align="MIDDLE")

        # Col 2 [58..116]: Client / Department
        self.text((self.p(59.8), y1 - self.p(2.6)), "CLIENT / AUTHORITY:", height_paper=1.22, layer="DIM_LINE")
        self._wrap_cell_text(59.8, 22.8, 54.0, meta.client_name, hp=1.28, max_lines=3)
        self.text((self.p(59.8), y0 + self.p(2.0)), f"SEISMIC: ZONE {meta.seismic_zone} | EXP: {meta.exposure_class.upper()}",
                  height_paper=1.15, layer="TEXT_NOTE")

        # Col 3 [116..178]: Design Consultant (Consultancy Lane Strictly!)
        self.text((self.p(117.8), y1 - self.p(2.6)), "DESIGN CONSULTANT:", height_paper=1.22, layer="DIM_LINE")
        self.text((self.p(117.8), y1 - self.p(6.2)), meta.consultant_name, height_paper=1.55, layer="TITLE_TEXT")
        self.text((self.p(117.8), y1 - self.p(9.6)), "CIVIL & BRIDGE CONSULTANTS", height_paper=1.20, layer="TEXT_NOTE")
        if "DESIGN LINE" in str(meta.consultant_name or "").upper():  # firm address only on Design Line sheets
            self.text((self.p(117.8), y0 + self.p(2.0)), "PLOT NO. 21, ADVOCATE COLONY, KAIMRI ROAD, HISAR", height_paper=1.15, layer="TEXT_NOTE")

        # Col 4 [178..264]: Project & Bridge Name
        self.text((self.p(179.8), y1 - self.p(2.6)), "PROJECT:", height_paper=1.22, layer="DIM_LINE")
        self._wrap_cell_text(179.8, 23.0, 81.0, f"{meta.project_title} - {meta.bridge_subtitle}", hp=1.22, max_lines=4)

        # Col 5 [264..346]: Drawing Title (Top) + Scale & Sheet (Bottom)
        ym5 = y0 + self.p(6.2)
        self.line((self.p(264.0), ym5), (self.p(346.0), ym5), layer="TITLEBLOCK")
        self.line((self.p(305.0), y0), (self.p(305.0), ym5), layer="TITLEBLOCK")
        self.text((self.p(265.8), y1 - self.p(2.4)), "DRAWING TITLE:", height_paper=1.18, layer="DIM_LINE")
        self._wrap_cell_text(265.8, 23.2, 77.5, drawing_title, hp=1.25, max_lines=3, layer="TITLE_TEXT")
        self.text((self.p(265.8), ym5 - self.p(2.1)), "SCALE:", height_paper=1.10, layer="DIM_LINE")
        self.text((self.p(281.0), y0 + self.p(1.4)), scale_label, height_paper=1.20, layer="TITLE_TEXT")
        self.text((self.p(306.8), ym5 - self.p(2.1)), "SHEET:", height_paper=1.10, layer="DIM_LINE")
        self.text((self.p(322.0), y0 + self.p(1.4)), self.sheet_no, height_paper=1.32, layer="TITLE_TEXT")

        # Col 6 [346..412]: Drawing No, Date, Rev & Sign-off Boxes
        ym6a = y1 - self.p(6.8)
        ym6b = y1 - self.p(13.2)
        self.line((self.p(346.0), ym6a), (self.p(412.0), ym6a), layer="TITLEBLOCK")
        self.line((self.p(346.0), ym6b), (self.p(412.0), ym6b), layer="TITLEBLOCK")
        self.line((self.p(388.0), ym6b), (self.p(388.0), ym6a), layer="TITLEBLOCK")
        for sx in (368.0, 390.0):
            self.line((self.p(sx), y0), (self.p(sx), ym6b), layer="TITLEBLOCK")

        self.text((self.p(347.5), y1 - self.p(2.2)), "DRG. NO.:", height_paper=1.12, layer="DIM_LINE")
        self.text((self.p(347.5), y1 - self.p(5.3)), self.drg_no, height_paper=1.40, layer="TITLE_TEXT")
        self.text((self.p(347.5), ym6a - self.p(2.2)), "DATE:", height_paper=1.15, layer="DIM_LINE")
        self.text((self.p(347.5), ym6a - self.p(5.0)), meta.issue_date, height_paper=1.35, layer="TEXT_MAIN")
        self.text((self.p(389.5), ym6a - self.p(2.2)), "REV:", height_paper=1.15, layer="DIM_LINE")
        self.text((self.p(398.0), ym6a - self.p(5.0)), "R0", height_paper=1.45, layer="TITLE_TEXT")

        for xp, hd, vl in [
            (357.0, "DESIGNED", "CIVIL NX"),
            (379.0, "CHECKED", "SR. ENGR"),
            (401.0, "APPROVED", "AIC"),
        ]:
            self.text((self.p(xp), ym6b - self.p(2.2)), hd, height_paper=1.10, layer="DIM_LINE", align="CENTER")
            self.text((self.p(xp), y0 + self.p(1.8)), vl, height_paper=1.22, layer="TEXT_MAIN", align="CENTER")

    def _wrap_cell_text(self, x_p: float, y_top_p: float, width_p: float, text_str: str,
                        hp: float = 1.35, max_lines: int = 4, layer: str = "TEXT_MAIN") -> float:
        # Uppercase Arial averages ~0.78*hp per glyph -> use 0.80*hp so zero text ever crosses cell borders!
        max_chars = max(12, int(width_p / (hp * 0.80)))
        words = text_str.split()
        lines: list[str] = []
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip()
            if len(cand) <= max_chars:
                cur = cand
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        yc = y_top_p
        for ln in lines[:max_lines]:
            self.text((self.p(x_p), self.p(yc)), ln, height_paper=hp, layer=layer)
            yc -= hp * 1.42
        return yc

    # =========================================================================
    # Right-Column Vector `SCHEDULE OF REINFORCEMENT (BBS)` + Notes + Legend
    # =========================================================================
    def _reconcile_callouts_with_bbs(self, bbs_rows: list[BBSRow]) -> None:
        """Guarantee 100% 1:1 Bar-Mark, Dia & NOS synchronization between View Callouts and the Sheet's Bar-Shape Schedule!"""
        self._last_bbs_marks = [str(r.bar_mark).strip() for r in (bbs_rows or []) if str(r.bar_mark).strip()]
        if not bbs_rows or not self._registered_bar_callouts:
            return

        by_upper: dict[str, BBSRow] = {str(r.bar_mark).strip().upper(): r for r in bbs_rows}
        sup_rows = [r for r in bbs_rows if r.sheet_group == "SUPERSTRUCTURE"]
        sup_flex = [r for r in sup_rows if r.shape_code not in ("SH_51_CLOSED_STIRRUP_135", "SH_77_HELICAL_SPIRAL")]
        sup_ties = [r for r in sup_rows if r.shape_code in ("SH_51_CLOSED_STIRRUP_135", "SH_77_HELICAL_SPIRAL") or "stirrup" in r.member_location.lower() or "tie" in r.member_location.lower()]
        dk_rows = [r for r in bbs_rows if r.sheet_group == "DECK_SLAB" and not str(r.bar_mark).upper().startswith("CB")]
        sub_rows = [r for r in bbs_rows if r.sheet_group == "SUBSTRUCTURE"]
        fnd_rows = [r for r in bbs_rows if r.sheet_group == "FOUNDATION"]
        fnd_mats = [r for r in fnd_rows if "pile" not in r.member_location.lower() and r.shape_code != "SH_77_HELICAL_SPIRAL"]
        fnd_pile_main = [r for r in fnd_rows if ("pile" in r.member_location.lower() or "steining" in r.member_location.lower()) and r.shape_code not in ("SH_51_CLOSED_STIRRUP_135", "SH_77_HELICAL_SPIRAL")]
        fnd_pile_ties = [r for r in fnd_rows if r.shape_code in ("SH_51_CLOSED_STIRRUP_135", "SH_77_HELICAL_SPIRAL") or "spiral" in r.member_location.lower() or "hoop" in r.member_location.lower()]

        def _pick_row_for_alias(mk_u: str) -> BBSRow:
            if mk_u in by_upper:
                return by_upper[mk_u]
            if mk_u in ("G1", "P1", "B1", "SC1") and sup_flex:
                return sup_flex[0]
            if mk_u in ("G2", "P2", "B2") and sup_flex:
                return sup_flex[min(1, len(sup_flex) - 1)]
            if mk_u == "W1" and sup_flex:
                return sup_flex[min(2, len(sup_flex) - 1)]
            if mk_u == "H1":
                cand_h = [r for r in sup_rows if "haunch" in r.member_location.lower() or r.shape_code == "SH_26_CRANKED_CURTAIL"]
                if cand_h:
                    return cand_h[0]
            if mk_u in ("GS1", "PS1") and sup_ties:
                return sup_ties[0]
            if mk_u in ("GS2", "PS2") and sup_ties:
                return sup_ties[min(1, len(sup_ties) - 1)]
            if mk_u == "D1" and dk_rows:
                return dk_rows[0]
            if mk_u == "D2" and dk_rows:
                return dk_rows[min(1, len(dk_rows) - 1)]
            if mk_u == "PC1" and sub_rows:
                return sub_rows[0]
            if mk_u == "PC2" and sub_rows:
                return sub_rows[min(1, len(sub_rows) - 1)]
            if mk_u == "PC3":
                cand_pc3 = [r for r in sub_rows if r.shape_code == "SH_51_CLOSED_STIRRUP_135"]
                if cand_pc3:
                    return cand_pc3[0]
            if mk_u == "P1" and sub_rows:
                cand_p1 = [r for r in sub_rows if ("pier" in r.member_location.lower() or "col" in r.member_location.lower() or "shaft" in r.member_location.lower() or "vert" in r.member_location.lower()) and r.shape_code not in ("SH_51_CLOSED_STIRRUP_135", "SH_77_HELICAL_SPIRAL")]
                return cand_p1[-1] if cand_p1 else sub_rows[min(2, len(sub_rows) - 1)]
            if mk_u == "P2" and sub_rows:
                cand_p2 = [r for r in sub_rows if r.shape_code in ("SH_77_HELICAL_SPIRAL", "SH_51_CLOSED_STIRRUP_135")]
                return cand_p2[-1] if cand_p2 else sub_rows[-1]
            if mk_u == "AS1" and sub_rows:
                return sub_rows[0]
            if mk_u == "AS2" and sub_rows:
                return sub_rows[min(1, len(sub_rows) - 1)]
            if mk_u in ("FC1", "F1") and (fnd_mats or fnd_rows):
                return (fnd_mats or fnd_rows)[0]
            if mk_u in ("FC2", "F3") and (fnd_mats or fnd_rows):
                pool_f = fnd_mats or fnd_rows
                return pool_f[min(1, len(pool_f) - 1)]
            if mk_u in ("PL1", "PP1") and (fnd_pile_main or fnd_rows):
                return (fnd_pile_main or fnd_rows)[-1]
            if mk_u in ("PL2", "PP2") and (fnd_pile_ties or fnd_rows):
                return (fnd_pile_ties or fnd_rows)[-1]
            if mk_u == "CG1" and sup_rows:
                return sup_flex[0] if sup_flex else sup_rows[0]
            if mk_u == "CG6" and sup_rows:
                return sup_ties[-1] if sup_ties else sup_rows[-1]
            return bbs_rows[0]

        for co in self._registered_bar_callouts:
            orig_u = str(co["orig_mark"]).strip().upper()
            row = _pick_row_for_alias(orig_u)
            new_mk = str(row.bar_mark).strip()[:4]
            co["mark"] = new_mk
            if co.get("t_mk") is not None:
                co["t_mk"].dxf.text = new_mk
            if co.get("t_note") is not None:
                if row.spacing_mm:
                    synced_note = f"T{int(row.dia_mm)}@{int(row.spacing_mm)} ({int(row.total_bars)}N)"
                else:
                    synced_note = f"{int(row.bars_per_member)}-T{int(row.dia_mm)} ({int(row.total_bars)}N)"
                orig_nt = str(co.get("orig_note") or "")
                if orig_u in by_upper and " / " in orig_nt:
                    co["t_note"].dxf.text = orig_nt
                elif co.get("bub_shape") == "none":
                    co["t_note"].dxf.text = f"[{new_mk}] {synced_note}"
                else:
                    co["t_note"].dxf.text = synced_note

    def draw_vector_bbs_schedule(
        self,
        x0_p: float,
        y_top_p: float,
        bbs_rows: list[BBSRow],
        title: str = "SCHEDULE OF REINFORCEMENT (IS:2502 / IRC:112)",
        row_h_p: float = 7.4,
    ) -> float:
        """Render NH/PWD Consultant BBS table WITH circled Bar Marks & genuine bent vector `SHAPE OF BAR` diagrams!
        Total default width = 112 mm paper (e.g. x0_p = 297 -> ends at 409 mm inside 412 mm border).
        """
        self._reconcile_callouts_with_bbs(bbs_rows)
        # Columns in paper mm: [Mark 10 | Dia 9 | Spacing/Loc 31 | Vector Shape 30 | Nos 9 | Cut(mm) 11.5 | Wt(kg) 11.5] = 112.0 mm!
        cols_p = [10.0, 9.0, 31.0, 30.0, 9.0, 11.5, 11.5]
        headers = ["MARK", "DIA", "LOCATION / SPC.", "SHAPE OF BAR (mm)", "NOS", "CUT", "WT(kg)"]
        tot_w = self.p(sum(cols_p))
        x0 = self.p(x0_p)
        yc = self.p(y_top_p)

        self.text((x0 + 0.5 * tot_w, yc), title, height_paper=2.15, layer="TITLE_TEXT", align="BOTTOM_CENTER")
        self.line((x0, yc - self.p(0.6)), (x0 + tot_w, yc - self.p(0.6)), layer="DIM_LINE")
        yc -= self.p(1.6)

        hdr_h = self.p(5.2)
        self.rect(x0, yc - hdr_h, x0 + tot_w, yc, layer="BBS_FRAME")
        cx = x0
        for idx, (wp, hd) in enumerate(zip(cols_p, headers)):
            cw = self.p(wp)
            if idx > 0:
                self.line((cx, yc - hdr_h), (cx, yc), layer="BBS_FRAME")
            self.text((cx + 0.5 * cw, yc - 0.5 * hdr_h), hd, height_paper=1.32, layer="DIM_LINE", align="MIDDLE")
            cx += cw
        yc -= hdr_h

        rh = self.p(row_h_p)
        tot_wt = 0.0
        for row in bbs_rows:
            tot_wt += row.total_wt_kg
            self.rect(x0, yc - rh, x0 + tot_w, yc, layer="BBS_FRAME")
            cx = x0
            for idx, wp in enumerate(cols_p):
                cw = self.p(wp)
                if idx > 0:
                    self.line((cx, yc - rh), (cx, yc), layer="BBS_FRAME")
                ym = yc - 0.5 * rh
                if idx == 0:
                    # Circled Bar Mark inside Column 1 (exact match to MNB-RC-401/402/201!)
                    self.circle((cx + 0.5 * cw, ym), self.p(2.25), layer="BAR_MARK")
                    self.text((cx + 0.5 * cw, ym), row.bar_mark[:3], height_paper=1.22, layer="BAR_MARK", align="MIDDLE")
                elif idx == 1:
                    self.text((cx + 0.5 * cw, ym), f"T{row.dia_mm}", height_paper=1.35, layer="TEXT_MAIN", align="MIDDLE")
                elif idx == 2:
                    loc_short = row.member_location[:26]
                    sp_txt = f"@ {int(row.spacing_mm)} c/c" if row.spacing_mm else f"{row.bars_per_member}x{row.num_members} Nos"
                    self.text((cx + self.p(0.8), yc - 0.33 * rh), loc_short, height_paper=1.04, layer="TEXT_MAIN", align="MIDDLE_LEFT")
                    self.text((cx + self.p(0.8), yc - 0.72 * rh), sp_txt, height_paper=1.06, layer="TEXT_NOTE", align="MIDDLE_LEFT")
                elif idx == 3:
                    # Vector Bent-Bar Polyline (`shape_poly_norm`) + Leg Dimension Label!
                    if len(row.shape_poly_norm) >= 2:
                        sx0 = cx + self.p(2.2)
                        sw = cw - self.p(4.4)
                        sy0 = yc - 0.62 * rh
                        sh_h = 0.46 * rh
                        pts_w = [(sx0 + nx * sw, sy0 + ny * sh_h) for nx, ny in row.shape_poly_norm]
                        self.poly(pts_w, layer="BBS_SHAPE", closed=False)
                    if row.shape_label_text:
                        self.text((cx + 0.5 * cw, yc - 0.83 * rh), row.shape_label_text[:22],
                                  height_paper=1.08, layer="TEXT_NOTE", align="MIDDLE")
                elif idx == 4:
                    self.text((cx + 0.5 * cw, ym), str(row.total_bars), height_paper=1.32, layer="TEXT_MAIN", align="MIDDLE")
                elif idx == 5:
                    self.text((cx + cw - self.p(0.8), ym), f"{int(row.cut_length_mm):,}", height_paper=1.30, layer="TEXT_MAIN", align="MIDDLE_RIGHT")
                elif idx == 6:
                    self.text((cx + cw - self.p(0.8), ym), f"{row.total_wt_kg:,.1f}", height_paper=1.32, layer="TITLE_TEXT", align="MIDDLE_RIGHT")
                cx += cw
            yc -= rh

        # Total Steel Summary Footer Row
        ftr_h = self.p(5.2)
        self.rect(x0, yc - ftr_h, x0 + tot_w, yc, layer="TITLEBLOCK")
        self.text((x0 + self.p(2.0), yc - 0.5 * ftr_h),
                  f"TOTAL SHEET REINFORCEMENT WEIGHT ({bbs_rows[0].steel_grade if bbs_rows else 'Fe500D'}):",
                  height_paper=1.38, layer="TITLE_TEXT", align="MIDDLE_LEFT")
        self.text((x0 + tot_w - self.p(1.2), yc - 0.5 * ftr_h),
                  f"{tot_wt:,.1f} kg ({tot_wt/1000.0:.3f} MT)",
                  height_paper=1.42, layer="DIM_LINE", align="MIDDLE_RIGHT")
        return (yc - ftr_h) / self.S

    def draw_notes_and_legend_box(
        self,
        x0_p: float,
        y_top_p: float,
        width_p: float,
        notes: list[str],
        include_rebar_legend: bool = False,
    ) -> float:
        """Render clean bordered NOTES:- & LEGEND:- block in the right column (matching MNB-RC-401/201)."""
        yc = y_top_p
        if include_rebar_legend:
            lh_box = 15.5
            self.rect(self.p(x0_p), self.p(yc - lh_box), self.p(x0_p + width_p), self.p(yc), layer="BBS_FRAME")
            self.text((self.p(x0_p + 2.0), self.p(yc - 3.2)), "LEGEND:-", height_paper=1.65, layer="DIM_LINE")
            self.text((self.p(x0_p + 2.0), self.p(yc - 7.5)), "TOP / FAR FACE BAR", height_paper=1.35, layer="TEXT_NOTE")
            self.line((self.p(x0_p + 48.0), self.p(yc - 6.8)), (self.p(x0_p + width_p - 4.0), self.p(yc - 6.8)), layer="REBAR_TOP_DASH")
            self.text((self.p(x0_p + 2.0), self.p(yc - 12.0)), "BOTTOM / EARTH FACE BAR", height_paper=1.35, layer="TEXT_NOTE")
            self.line((self.p(x0_p + 48.0), self.p(yc - 11.3)), (self.p(x0_p + width_p - 4.0), self.p(yc - 11.3)), layer="REBAR_MAIN")
            yc -= (lh_box + 3.5)

        self.text((self.p(x0_p), self.p(yc)), "NOTES:-", height_paper=1.85, layer="DIM_LINE")
        self.line((self.p(x0_p), self.p(yc - 0.6)), (self.p(x0_p + 16.0), self.p(yc - 0.6)), layer="DIM_LINE")
        yc -= 3.4
        for idx, nt in enumerate(notes, start=1):
            yc = self._wrap_cell_text(x0_p, yc, width_p, f"{idx}. {nt}", hp=1.32, max_lines=4, layer="TEXT_NOTE")
            yc -= 0.9
        return yc

    # =========================================================================
    # Strict Quality Gate: Audit + Border Check + Virtual Dimension Text Overlap Check + Render
    # =========================================================================
    def strict_audit(self) -> dict[str, Any]:
        dxf_errs = list(self.doc.audit().errors)
        ext = ez_bbox.extents(self.msp)
        if ext.has_data:
            px0, py0 = ext.extmin.x / self.S, ext.extmin.y / self.S
            px1, py1 = ext.extmax.x / self.S, ext.extmax.y / self.S
        else:
            px0 = py0 = px1 = py1 = 0.0

        border_ok = (px0 >= 4.8) and (py0 >= 4.8) and (px1 <= 415.2) and (py1 <= 292.2)

        all_boxes = list(self.text_boxes)
        for ent in self.msp:
            if ent.dxftype() in ("DIMENSION", "INSERT"):
                try:
                    for ve in ent.virtual_entities():
                        if ve.dxftype() in ("TEXT", "MTEXT"):
                            ve_ext = ez_bbox.extents([ve])
                            if ve_ext.has_data:
                                tv = ve.dxf.text if ve.dxftype() == "TEXT" else ve.text
                                all_boxes.append((
                                    ve_ext.extmin.x, ve_ext.extmin.y,
                                    ve_ext.extmax.x, ve_ext.extmax.y,
                                    f"[DIM:{tv}]",
                                ))
                except Exception:
                    pass

        pad = self.p(0.22)
        overlaps: list[tuple[str, str]] = []
        for i in range(len(all_boxes)):
            ax0, ay0, ax1, ay1, sa = all_boxes[i]
            for j in range(i + 1, len(all_boxes)):
                bx0, by0, bx1, by1, sb = all_boxes[j]
                if sa == sb:
                    continue
                if (ax0 + pad < bx1 - pad and ax1 - pad > bx0 + pad and
                        ay0 + pad < by1 - pad and ay1 - pad > by0 + pad):
                    overlaps.append((sa, sb))

        bbs_set_u = {m.upper() for m in self._last_bbs_marks}
        callout_mks = [str(c["mark"]) for c in self._registered_bar_callouts]
        unmatched_mks = [m for m in callout_mks if bbs_set_u and m.upper() not in bbs_set_u]

        return {
            "dxf_audit_errors": len(dxf_errs),
            "associative_dims": len(list(self.msp.query("DIMENSION"))),
            "paper_bbox_mm": [round(px0, 2), round(py0, 2), round(px1, 2), round(py1, 2)],
            "within_a3_border": border_ok,
            "text_and_dim_overlaps": len(overlaps),
            "overlap_samples": overlaps[:8],
            "callout_marks": callout_mks,
            "bbs_marks": list(self._last_bbs_marks),
            "unmatched_callout_marks": unmatched_mks,
        }

    def save_and_render(self, dxf_path: Path, pdf_path: Path, png_path: Path, dpi: int = 220) -> dict[str, Any]:
        dxf_path.parent.mkdir(parents=True, exist_ok=True)
        self.doc.saveas(str(dxf_path))

        cfg = Configuration.defaults().with_changes(background_policy=BackgroundPolicy.WHITE)
        fig = plt.figure(figsize=(16.535, 11.693), dpi=dpi)
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_facecolor("white")
        ctx = RenderContext(self.doc)
        backend = MatplotlibBackend(ax)
        Frontend(ctx, backend, config=cfg).draw_layout(self.msp, finalize=True)
        # Enforce exact A3 sheet window (Experience #15: never let finalize() or tight_bbox crop/pad)
        fig.set_size_inches(16.535, 11.693)
        ax.set_position([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0.0, self.p(self.PAPER_W))
        ax.set_ylim(0.0, self.p(self.PAPER_H))
        ax.set_aspect("equal")
        ax.axis("off")

        fig.savefig(str(pdf_path), format="pdf", facecolor="white")
        fig.savefig(str(png_path), format="png", dpi=dpi, facecolor="white")
        plt.close(fig)
        return self.strict_audit()
