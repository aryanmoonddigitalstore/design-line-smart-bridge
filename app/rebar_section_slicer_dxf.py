"""Professional Submission-Grade AutoCAD R2018 Bridge Drawing & 1:1 Section/View Slicer Engine (K-51 & K-54).

Built to Indian PWD / NHAI / MoRTH / IRC:112 / IRC:78 / IS:2502 / SP:34 Structural Consultant CAD Standards:
  1. 100% TRUE AUTOCAD ENTITIES ONLY — Preview PNG and Vector PDF are rendered DIRECTLY from the generated
     AutoCAD R2018 `.dxf` via `ezdxf.addons.drawing` (White Plot Style, `ax.axis('off')`, ZERO matplotlib
     axes/grids/chart frames!). What you preview is pixel-for-pixel what opens in AutoCAD & prints on site!
  2. COMPLETE AUTHENTIC CIVIL DETAILING — All 13 bridge components include real concrete geometry:
     monolithic deck slabs on PSC I-girders & T-beams, 2.5% cross-camber, 65mm wearing coat, M40 New Jersey
     crash barriers, 45-deg internal box/web haunches, PT cable ducts, bearing pedestals & POT-PTFE/elastomeric
     bearings, 150mm M15 PCC levelling beds, zig-zag break-lines on long piles, C/L dash-dot axes, and
     architectural RL triangles (F.R.L., SOFFIT, H.F.L., BED LVL, SCOUR M.S.L.).
  3. SMART REBAR DRAFTING FROM LIVE 3D SPRAYED ARRAY (`Bar Line + Array Path + Gap`):
     - Section Cuts: true-diameter solid rebar dots (`REBAR_DOT`) + clean single-plane bent stirrups/links.
     - Elevations & Plans: crisp longitudinal/curtailed bars with hooks + SP:34 zone distribution range arrows
       (`|<-- T12 @ 100 c/c (END ZONE) -->|`) with representative zone bars (ZERO unreadable solid ink blobs!).
  4. ORTHOGONAL CIRCLED BAR-MARK CALLOUTS `(B1)` + MULTI-TIER ASSOCIATIVE DIMENSIONS (`AcDbDimension`) +
     IS:2502 VECTOR BAR-SHAPE BBS SCHEDULE + GENERAL SITE NOTES (ZERO tofu glyphs, ZERO crossing leaders!).
  5. TWO PACKAGING MODES:
     - `modular_1to1`: Pure `1:1 mm` ModelSpace (`$INSUNITS = 4`, NO fixed sheet border) ready to arrange
       freely in AutoCAD PaperSpace viewports at any scale.
     - `formal_sheet`: Ready-to-Print Consultant Titleblock Sheet (`DESIGN LINE CONSULTANCY SERVICES PVT LTD`, Revision Box,
       Client, Project, Drg No., Scale, Sign-Offs) downloadable as `.dxf` AND Vector `.pdf`!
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

import ezdxf
from ezdxf import bbox as ez_bbox
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.enums import TextEntityAlignment

from app.branding import FIRM_ADDRESS_UPPER, is_firm
from app.cad_2d_settings import (
    apply_layer_color_and_lw,
    format_dim_value_text,
    hex_to_aci,
    hex_to_rgb,
    mm_to_dxf_lineweight,
    rebar_role_hex_color,
    rebar_role_lineweight_mm,
    resolve_cad_2d_settings,
)
from app.cad_style_ssot import enforce_cad_dxf_standards
from app.component_shape_settings import (
    resolve_bridge_3d_to_2d_state,
    resolve_live_foundation_dims,
    resolve_pile_code_geometry,
)
from app.rebar_spray_engine import (
    compile_layers_to_spray_groups,
    concrete_volume_m3,
    evaluate_spray_groups_3d,
    get_sub_domain_instances_mm,
)
from app.rebar_studio_engine import ALL_COMPONENTS, default_spec_for_component
from app.segment_ast_checker import (
    _resolve_active_spray_groups_for_component,
    evaluate_studio_segment_ast,
)

PI = math.pi


# =============================================================================
# 1. CATALOG OF PRESET ASSEMBLIES, COMPONENTS & VIEWS
# =============================================================================
ASSEMBLY_PRESETS: dict[str, dict[str, Any]] = {
    "single_component": {
        "title": "Single Component (Any of 13 Bridge Components)",
        "components": [],
        "default_view": "cross_section",
    },
    "pier_assembly": {
        "title": "Complete Pier Assembly (Bearings + Pier Cap + Shaft + Pile Cap + Piles)",
        "components": ["pier_cap", "pier_circ", "pile_cap"],
        "default_view": "elevation",
    },
    "super_pier_assembly": {
        "title": "Superstructure + Pier Junction (Twin Bearings + Exp. Joint + Pier Cap + Shaft)",
        "components": ["tbeam_3g", "pier_cap", "pier_circ"],
        "default_view": "elevation",
    },
    "abutment_assembly": {
        "title": "Abutment + Foundation Assembly (Stem + Seat Cap + Dirt Wall + Piles)",
        "components": ["abutment", "pile_cap"],
        "default_view": "side_view",
    },
    "full_bridge_assembly": {
        "title": "Full Bridge Assembly (Deck + Pier Cap + Pier + Foundation + Abutment)",
        "components": ["tbeam_3g", "pier_cap", "pier_circ", "pile_cap", "abutment"],
        "default_view": "elevation",
    },
}

VIEW_CATALOG: list[dict[str, Any]] = [
    {"id": "cross_section", "label": "Cross-Section (Cut along Span Y)", "has_station": True, "default_ratio": 0.50, "desc": "Transverse X-Z structural section at any x/L (Mid-Span 0.50, Quarter 0.25, Support 0.08)"},
    {"id": "longitudinal_section", "label": "Longitudinal Section (Cut along Width X)", "has_station": True, "default_ratio": 0.50, "desc": "Longitudinal Y-Z structural section through girder web / pier center"},
    {"id": "horizontal_plan_section", "label": "Horizontal Plan Cut (Cut at Height Z)", "has_station": True, "default_ratio": 0.35, "desc": "Horizontal X-Y cut at any z/H (Pier hinge, Pile cap, Well steining)"},
    {"id": "elevation", "label": "Longitudinal / Front Elevation (1:1 CAD)", "has_station": False, "default_ratio": 0.50, "desc": "Clean consultant elevation with zone stirrup range arrows, bearings, levels & multi-tier dims"},
    {"id": "side_view", "label": "End / Transverse View (1:1 CAD)", "has_station": False, "default_ratio": 0.50, "desc": "Complete end/transverse orthographic CAD view"},
    {"id": "plan", "label": "Top Plan View (1:1 CAD)", "has_station": False, "default_ratio": 0.50, "desc": "Complete top-down X-Y orthographic CAD plan"},
    {"id": "multi_view_bundle", "label": "Multi-View Complete Drawing Set (Section + Elevation + Plan + IS:2502 BBS)", "has_station": True, "default_ratio": 0.50, "desc": "All 3 coordinated 1:1 CAD views + IS:2502 Vector BBS + General Notes in one DXF/PDF"},
]


def get_slicer_catalog() -> dict[str, Any]:
    return {
        "ok": True,
        "components": ALL_COMPONENTS,
        "assemblies": ASSEMBLY_PRESETS,
        "views": VIEW_CATALOG,
    }


def _safe_cad_text(s: str) -> str:
    """Replace glyphs that ezdxf MatplotlibBackend fills improperly (Ø/ø/%%c) with crisp IS:2502 ASCII."""
    return (
        str(s or "")
        .replace("Ø", "DIA ")
        .replace("ø", "T")
        .replace("%%c", "DIA ")
        .replace("mm²", "mm2")
        .replace("²", "2")
        .replace("×", "x")
        .replace("≥", ">=")
        .replace("≤", "<=")
        .replace("°", " deg")
        .replace("—", "-")
        .replace("–", "-")
        .replace("·", "|")
    )


def _clean_desc(s: str, max_len: int = 28) -> str:
    """Trim engineering description cleanly at word boundary without dangling fragments or unclosed parens."""
    txt = " ".join(_safe_cad_text(s).split())
    if len(txt) <= max_len:
        return txt
    cut = txt[:max_len].rstrip(" -/,(&")
    if " " in cut and len(cut) > 10:
        cut = cut.rsplit(" ", 1)[0].rstrip(" -/,(&")
    if "(" in cut and ")" not in cut:
        cut = cut.split("(", 1)[0].rstrip(" -/,&")
    return cut


def _wrap_lines(s: str, max_chars: int = 34, max_lines: int = 2) -> list[str]:
    """Word-wrap text into at most `max_lines` clean lines without slicing mid-word."""
    words = _safe_cad_text(s).split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
                if len(lines) >= max_lines - 1:
                    rem = " ".join([w] + words[words.index(w) + 1:]) if False else ""
                    cur = w
                else:
                    cur = w
            else:
                lines.append(w[:max_chars])
                cur = ""
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines - 1] + [" ".join(lines[max_lines - 1:])[:max_chars]]
    return lines or [""]


# =============================================================================
# 2. PROFESSIONAL AUTOCAD LAYER SYSTEM & DRAFTING HELPERS
# =============================================================================
CAD_LAYERS: list[tuple[str, int, str, int]] = [
    ("CONC_OUTLINE",   7, "CONTINUOUS", 35),  # Crisp black concrete outline
    ("CONC_CUT",       7, "CONTINUOUS", 35),  # Cut concrete perimeter
    ("CONC_VOID",      8, "CONTINUOUS", 20),  # Inner hollow cell / void
    ("CONC_HIDDEN",    8, "DASHED",     15),  # Hidden concrete edges / diaphragms
    ("CONC_HATCH",     9, "CONTINUOUS",  9),  # Subtle light-gray section hatch
    ("WEARING_COAT",   6, "DASHED",     15),  # 65mm wearing coat & camber
    ("CRASH_BARRIER",  7, "CONTINUOUS", 25),  # M40 New Jersey crash barrier
    ("PT_DUCT",        6, "DASHED",     25),  # Post-tensioning cable ducts (magenta)
    ("BEARING_PED",    4, "CONTINUOUS", 20),  # POT-PTFE / Elastomeric bearings & pedestals
    ("PCC_BED",        8, "CONTINUOUS", 15),  # 150mm M15 PCC levelling course
    ("EARTH_GROUND",   8, "CONTINUOUS", 15),  # Ground / backfill / slopes
    ("WATER_LEVEL",    4, "DASHED",     15),  # HFL dashed cyan (bright on dark CAD)
    ("SCOUR_LINE",     1, "DASHED",     15),  # IRC:78 Max Scour Level dashed red
    ("CENTERLINE",     1, "CENTER",     13),  # C/L dash-dot axis
    ("BREAK_LINE",     8, "CONTINUOUS", 18),  # AutoCAD zig-zag break line
    ("REBAR_MAIN",     1, "CONTINUOUS", 18),  # Main steel — constant crisp weight, color distinguishes role (K-94)
    ("REBAR_SEC",      3, "CONTINUOUS", 18),  # Secondary / curtailed steel (green)
    ("REBAR_STIRRUP",  4, "CONTINUOUS", 18),  # Stirrups / ties / spirals (bright cyan on dark CAD)
    ("REBAR_SKIN",     6, "CONTINUOUS", 18),  # Skin / links / lacers (violet)
    ("REBAR_TOP_DASH", 4, "DASHED",     18),  # Top / far-face steel (cyan dashed)
    ("REBAR_DOT",      1, "CONTINUOUS", 18),  # Cut-bar piercing dots
    ("BAR_MARK",       7, "CONTINUOUS", 15),  # Bar mark callouts & narrow-arrow leaders
    ("DIM_LINE",       3, "CONTINUOUS", 13),  # Multi-tier associative dimensions (ACI 3 Green)
    ("RANGE_ARROW",    3, "CONTINUOUS", 15),  # Zone stirrup/distribution range lines (ACI 3 Green)
    ("LEVEL_FLAG",     3, "CONTINUOUS", 15),  # RL level triangles
    ("TEXT_TITLE",     7, "CONTINUOUS", 25),  # Drawing view titles & headers
    ("TEXT_NOTE",      7, "CONTINUOUS", 15),  # Notes & schedule text
    ("BBS_FRAME",      7, "CONTINUOUS", 18),  # BBS table grid
    ("BBS_SHAPE",      4, "CONTINUOUS", 18),  # Vector IS:2502 bent bar shapes
    ("SECTION_CUT",    1, "PHANTOM",    35),  # Named mouse-drawn cutting planes, viewing arrows & section tags (K-95)
    ("TITLEBLOCK",     7, "CONTINUOUS", 25),  # Optional formal border/titleblock
]


def _role_to_rebar_layer(role: str, color_role: str = "") -> str:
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
    r = str(role or "main").lower()
    if r == "pt_tendon":
        return "PT_DUCT"
    if r in ("tie", "diamond_tie", "bulb_link", "end_burst", "deck_tr", "stirrup"):
        return "REBAR_STIRRUP"
    if r in ("top_bar", "deck_cont"):
        return "REBAR_TOP_DASH"
    if r in ("curtailed", "inner_ring"):
        return "REBAR_SEC"
    if r in ("skin", "link", "haunch", "cb_loop"):
        return "REBAR_SKIN"
    return "REBAR_MAIN"


def _setup_professional_dxf_doc(
    ref_scale_mm: float = 10000.0,
    cad_settings: dict[str, Any] | None = None,
) -> tuple[ezdxf.document.Drawing, Any, float]:
    """Create AutoCAD R2018 1:1 mm DXF with K-94 constant bar lineweights, custom colors, & DIMSTYLE settings."""
    cfg = resolve_cad_2d_settings(cad_settings)
    is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"

    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4        # Millimeters (pure 1:1 mm ModelSpace!)
    doc.header["$MEASUREMENT"] = 1     # Metric
    doc.header["$LWDISPLAY"] = 1 if cfg.get("show_lineweights", False) else 0

    # Calibrated unit text height (in 1:1 mm) proportional to actual member size (~1:50 to 1:100 plot feel)
    u_txt = max(85.0, min(280.0, round(ref_scale_mm * 0.0175, 0)))
    doc.header["$LTSCALE"] = round(u_txt * 1.4, 1)

    for lt, pat in (
        ("DASHED", [0.6, 0.4, -0.2]),
        ("CENTER", [1.0, 0.6, -0.15, 0.15, -0.15]),
        ("PHANTOM", [1.25, 0.70, -0.15, 0.12, -0.15, 0.12, -0.15]),
    ):
        if lt not in doc.linetypes:
            doc.linetypes.add(lt, pattern=pat)

    rebar_layers = {"REBAR_MAIN", "REBAR_SEC", "REBAR_STIRRUP", "REBAR_SKIN", "REBAR_TOP_DASH", "REBAR_DOT"}
    conc_lw = float(cfg.get("concrete_lineweight_mm") or 0.30)
    top_lt = str(cfg.get("top_bar_linetype") or "DASHED").upper()
    if top_lt not in doc.linetypes:
        top_lt = "CONTINUOUS"

    for lname, col, ltype, lw in CAD_LAYERS:
        if lname not in doc.layers:
            lt_use = top_lt if lname == "REBAR_TOP_DASH" else (ltype if ltype in doc.linetypes else "CONTINUOUS")
            lyr = doc.layers.add(lname, color=(7 if is_mono else col), linetype=lt_use, lineweight=lw)
        else:
            lyr = doc.layers.get(lname)
        if lname in rebar_layers:
            apply_layer_color_and_lw(
                lyr,
                rebar_role_hex_color(cfg, lname),
                rebar_role_lineweight_mm(cfg, lname),
                monochrome=is_mono,
            )
        elif lname in ("CONC_OUTLINE", "CONC_CUT"):
            lyr.dxf.lineweight = mm_to_dxf_lineweight(conc_lw)
            if is_mono:
                lyr.dxf.color = 7
        elif lname == "SECTION_CUT":
            lyr.dxf.color = 7 if is_mono else 1
            lyr.dxf.discard("true_color")
            lyr.dxf.lineweight = mm_to_dxf_lineweight(0.35)
        elif lname == "BAR_MARK":
            co_hex = str(cfg.get("callout_color") or "#1E293B")
            cr, cg, cb = hex_to_rgb(co_hex)
            # Prevent dark-on-dark unreadable mark bubbles in AutoCAD dark viewports:
            # dark/neutral callout colors use pure adaptive ACI 7 (auto White on dark bg, Black on white print)!
            if is_mono or (0.2126 * cr + 0.7152 * cg + 0.0722 * cb) < 110.0:
                lyr.dxf.color = 7
                lyr.dxf.discard("true_color")
                lyr.dxf.lineweight = mm_to_dxf_lineweight(0.18)
            else:
                apply_layer_color_and_lw(lyr, co_hex, 0.16, monochrome=False)
        elif lname == "DIM_LINE":
            lyr.dxf.color = 7 if is_mono else 3
            lyr.dxf.discard("true_color")
            lyr.dxf.lineweight = mm_to_dxf_lineweight(0.13)
        elif lname == "RANGE_ARROW":
            lyr.dxf.color = 7 if is_mono else 3
            lyr.dxf.discard("true_color")
            lyr.dxf.lineweight = mm_to_dxf_lineweight(0.15)
        elif is_mono:
            lyr.dxf.color = 7

    if "ENG_ARIAL" not in doc.styles:
        doc.styles.add("ENG_ARIAL", font="arial.ttf")

    d_txt_sc = float(cfg.get("dim_text_scale") or 1.0)
    d_arr_sc = float(cfg.get("dim_arrow_scale") or 0.85)
    d_ext_sc = float(cfg.get("dim_ext_scale") or 1.0)
    d_col_aci = 7 if is_mono else 3
    d_txt_aci = 7
    d_style = str(cfg.get("dim_arrow_style") or "narrow_arrow").lower()

    if "PRO_DIM" not in doc.dimstyles:
        ds = doc.dimstyles.new("PRO_DIM")
        ds.dxf.dimtxsty = "ENG_ARIAL"
        ds.dxf.dimtxt = u_txt * d_txt_sc
        ds.dxf.dimasz = u_txt * 0.68 * d_arr_sc
        ds.dxf.dimexo = u_txt * 0.55 * d_ext_sc
        ds.dxf.dimexe = u_txt * 0.45 * d_ext_sc
        ds.dxf.dimgap = u_txt * 0.35 * d_txt_sc
        ds.dxf.dimtad = 1 if str(cfg.get("dim_text_pos") or "above") == "above" else 0
        ds.dxf.dimtih = 0
        ds.dxf.dimtoh = 0
        ds.dxf.dimdec = int(cfg.get("dim_precision") or 0)
        ds.dxf.dimclrd = d_col_aci
        ds.dxf.dimclre = d_col_aci
        ds.dxf.dimclrt = d_txt_aci
        if d_style == "arch_tick":
            ds.dxf.dimtsz = u_txt * 0.42 * d_arr_sc
        elif d_style == "small_dot":
            try:
                ds.set_arrows(blk="_DOTSMALL", size=u_txt * 0.52 * d_arr_sc)
            except Exception:
                pass

    return doc, doc.modelspace(), u_txt


def _add_solid_circle(msp: Any, cx: float, cy: float, radius: float, layer: str = "REBAR_DOT") -> None:
    msp.add_circle((cx, cy), radius=radius, dxfattribs={"layer": layer})
    pts = [(cx + radius * math.cos(2 * PI * k / 16), cy + radius * math.sin(2 * PI * k / 16)) for k in range(16)]
    try:
        h = msp.add_hatch(dxfattribs={"layer": layer})
        h.set_solid_fill(color=256)
        h.paths.add_polyline_path(pts, is_closed=True)
    except Exception:
        pass


def _point_in_poly_2d(px: float, py: float, poly: list[tuple[float, float]]) -> bool:
    if len(poly) < 3:
        return False
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def _poly_signed_area_2d(poly: list[tuple[float, float]]) -> float:
    a = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def _add_hatch_poly(
    msp: Any,
    pts: list[tuple[float, float]],
    scale: float = 18.0,
    angle: float = 0.0,
    layer: str = "CONC_HATCH",
    void_polys: list[list[tuple[float, float]]] | None = None,
    pattern_name: str = "ANSI31",
) -> None:
    """Void-aware CAD section hatch (outer CCW EXTERNAL + enclosed CW OUTERMOST void islands — K-95).
    Note: ANSI31 is inherently 45° diagonal at angle=0.0 (passing angle=45 rotates it to 90° vertical!).
    """
    if len(pts) < 3:
        return
    try:
        from ezdxf import const as ez_const

        eff_angle = 0.0 if (pattern_name.upper() == "ANSI31" and abs(angle - 45.0) < 1e-3) else angle
        outer_ccw = list(pts) if _poly_signed_area_2d(pts) >= 0.0 else list(reversed(pts))

        h = msp.add_hatch(dxfattribs={"layer": layer})
        h.dxf.hatch_style = ez_const.HATCH_STYLE_NORMAL
        h.set_pattern_fill(pattern_name, color=256, scale=max(6.0, scale), angle=eff_angle)
        h.paths.add_polyline_path(outer_ccw, is_closed=True, flags=ez_const.BOUNDARY_PATH_EXTERNAL)
        if void_polys:
            for vp in void_polys:
                if len(vp) < 3:
                    continue
                cx = sum(q[0] for q in vp) / len(vp)
                cy = sum(q[1] for q in vp) / len(vp)
                if _point_in_poly_2d(cx, cy, outer_ccw):
                    void_cw = list(vp) if _poly_signed_area_2d(vp) <= 0.0 else list(reversed(vp))
                    h.paths.add_polyline_path(void_cw, is_closed=True, flags=ez_const.BOUNDARY_PATH_OUTERMOST)
    except Exception:
        pass


def _add_concrete_aggregate_stipple(
    msp: Any,
    outer_pts: list[tuple[float, float]],
    void_polys: list[list[tuple[float, float]]] | None,
    step_mm: float,
    layer: str = "CONC_HATCH",
) -> None:
    """Add crisp architectural IS/IRC concrete aggregate triangles + dots on Concrete-Only (No Rebar) sections (K-95)."""
    if len(outer_pts) < 3:
        return
    xs = [q[0] for q in outer_pts]
    ys = [q[1] for q in outer_pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = x1 - x0, y1 - y0
    if w < 60.0 or h < 60.0:
        return
    step = max(95.0, min(680.0, float(step_mm)))
    tri = max(16.0, min(55.0, step * 0.14))
    v_list = void_polys or []
    nx = max(1, min(28, int(w / step)))
    ny = max(1, min(28, int(h / step)))
    dx = w / (nx + 1)
    dy = h / (ny + 1)
    placed = 0
    for ix in range(nx):
        for iy in range(ny):
            if placed >= 140:
                return
            jitter_x = ((ix * 37 + iy * 19) % 7 - 3) * 0.05 * dx
            jitter_y = ((ix * 23 + iy * 41) % 7 - 3) * 0.05 * dy
            px = x0 + (ix + 1) * dx + jitter_x
            py = y0 + (iy + 1) * dy + jitter_y
            if not _point_in_poly_2d(px, py, outer_pts):
                continue
            if any(_point_in_poly_2d(px, py, vp) for vp in v_list):
                continue
            if (ix + iy) % 2 == 0:
                ang = ((ix * 47 + iy * 29) % 360) * PI / 180.0
                tpts = [
                    (px + tri * math.cos(ang + k * 2.0 * PI / 3.0), py + tri * math.sin(ang + k * 2.0 * PI / 3.0))
                    for k in range(3)
                ]
                msp.add_lwpolyline(tpts, close=True, dxfattribs={"layer": layer})
            else:
                msp.add_circle((px, py), radius=max(6.0, tri * 0.24), dxfattribs={"layer": layer})
            placed += 1


def _cut_badge_letter(name: str) -> str:
    """Extract crisp short letter/code for cutting-plane end bubbles (e.g. 'SECTION A-A' -> 'A', 'MID-SPAN' -> 'M1')."""
    raw = str(name or "A-A").strip().upper()
    raw = re.sub(r"^SECTION\s+", "", raw).strip()
    m = re.match(r"^([A-Z0-9]{1,3})\s*[-–—]\s*\1$", raw)
    if m:
        return m.group(1)
    m2 = re.match(r"^([A-Z0-9]{1,3})", raw)
    return m2.group(1) if m2 else "A"


def _format_section_title(name: str, include_rebar: bool = True) -> str:
    """Format canonical section title printed prominently BELOW the drawing."""
    clean = " ".join(_safe_cad_text(str(name or "A-A")).upper().split())
    if not clean:
        clean = "A-A"
    if not clean.startswith("SECTION"):
        clean = f"SECTION {clean}"
    if not include_rebar and "CONCRETE" not in clean and "GAD" not in clean:
        clean = f"{clean} (CONCRETE / GAD)"
    return clean


def _draw_parent_cut_planes(
    msp: Any,
    parent_cut_planes: list[dict[str, Any]],
    view: dict[str, Any],
    du: float,
    dv: float,
    txt_h: float,
) -> tuple[float, float, float, float]:
    """Draw ALL named mouse-drawn cutting planes (dash-dot line + viewing arrows + section letter bubbles) on the parent view (K-95)."""
    if not parent_cut_planes:
        return (1e18, -1e18, 1e18, -1e18)
    umin, umax, vmin, vmax = view["bbox_2d"]
    ex_l, ex_r, ex_b, ex_t = 1e18, -1e18, 1e18, -1e18
    for cp in parent_cut_planes:
        if not isinstance(cp, dict):
            continue
        p1 = cp.get("p1_mm")
        p2 = cp.get("p2_mm")
        if not (isinstance(p1, (list, tuple)) and len(p1) >= 2 and isinstance(p2, (list, tuple)) and len(p2) >= 2):
            continue
        # Only draw cuts belonging to this parent view's plane axes (if specified)
        cp_pv = str(cp.get("parent_view") or "").strip().lower()
        if cp_pv and cp_pv != str(view.get("view_type") or "").strip().lower():
            continue
        x1, y1 = float(p1[0]) + du, float(p1[1]) + dv
        x2, y2 = float(p2[0]) + du, float(p2[1]) + dv
        dx, dy = x2 - x1, y2 - y1
        seg_l = math.hypot(dx, dy)
        if seg_l < 40.0:
            continue
        tx, ty = dx / seg_l, dy / seg_l
        look = 1.0 if float(cp.get("look_dir", 1)) >= 0 else -1.0
        nx, ny = look * (-ty), look * tx  # Viewing direction arrow vector

        ext = max(txt_h * 2.8, 320.0)
        q1 = (x1 - tx * ext, y1 - ty * ext)
        q2 = (x2 + tx * ext, y2 + ty * ext)

        # 1. Main phantom cutting plane line
        msp.add_line(q1, q2, dxfattribs={"layer": "SECTION_CUT"})

        # 2. Heavy solid end-bars + directional viewing arrows + circled section tag at BOTH ends!
        end_bar = txt_h * 2.2
        arr_shaft = txt_h * 2.8
        arr_len = txt_h * 1.45
        arr_hw = arr_len * 0.28
        bub_r = txt_h * 1.25
        tag_ltr = _cut_badge_letter(str(cp.get("name") or cp.get("label") or "A-A"))
        tag_h = txt_h * (0.92 if len(tag_ltr) <= 1 else (0.76 if len(tag_ltr) == 2 else 0.60))

        for end_pt, out_sgn in ((q1, -1.0), (q2, +1.0)):
            ex, ey = end_pt
            # Crisp ISO 0.35mm BYLAYER end tick along cut line (never 18-62mm wide ribbon!)
            bar_a = (ex, ey)
            bar_b = (ex - out_sgn * tx * end_bar, ey - out_sgn * ty * end_bar)
            msp.add_lwpolyline([bar_a, bar_b], dxfattribs={"layer": "SECTION_CUT", "const_width": 0.0})
            # Arrow shaft pointing in viewing direction `look_dir`
            tip = (ex + nx * arr_shaft, ey + ny * arr_shaft)
            msp.add_line((ex, ey), tip, dxfattribs={"layer": "SECTION_CUT"})
            # Solid narrow-bold viewing arrowhead at `tip`
            b1 = (tip[0] - nx * arr_len + tx * arr_hw, tip[1] - ny * arr_len + ty * arr_hw)
            b2 = (tip[0] - nx * arr_len - tx * arr_hw, tip[1] - ny * arr_len - ty * arr_hw)
            try:
                msp.add_solid([tip, b1, b2], dxfattribs={"layer": "SECTION_CUT"})
                hh = msp.add_hatch(dxfattribs={"layer": "SECTION_CUT"})
                hh.set_solid_fill(color=256)
                hh.paths.add_polyline_path([tip, b1, b2], is_closed=True)
            except Exception:
                pass
            msp.add_lwpolyline([tip, b1, b2], close=True, dxfattribs={"layer": "SECTION_CUT"})

            # Circled Section Letter Badge right outside the end bar
            bx = ex + out_sgn * tx * (bub_r * 1.35) + nx * (arr_shaft * 0.55)
            by = ey + out_sgn * ty * (bub_r * 1.35) + ny * (arr_shaft * 0.55)
            msp.add_circle((bx, by), radius=bub_r, dxfattribs={"layer": "SECTION_CUT"})
            msp.add_text(tag_ltr, dxfattribs={"height": tag_h, "style": "ENG_ARIAL", "layer": "SECTION_CUT"}).set_placement(
                (bx, by), align=TextEntityAlignment.MIDDLE_CENTER
            )
            for px_e, py_e in (q1, q2, tip, (bx - bub_r, by - bub_r), (bx + bub_r, by + bub_r)):
                ex_l = min(ex_l, px_e); ex_r = max(ex_r, px_e)
                ex_b = min(ex_b, py_e); ex_t = max(ex_t, py_e)

        # Explicit stored section name label right next to end-2 badge so ANY cut name (A-A, MID-SPAN, SKEW-1) is clearly shown on the parent view!
        full_nm = _safe_cad_text(str(cp.get("name") or "")).strip().upper()
        if full_nm:
            lx = q2[0] + tx * (bub_r * 2.8) + nx * (arr_shaft * 0.55)
            ly = q2[1] + ty * (bub_r * 2.8) + ny * (arr_shaft * 0.55)
            msp.add_text(f"SEC {full_nm}", dxfattribs={"height": txt_h * 0.72, "style": "ENG_ARIAL", "layer": "SECTION_CUT"}).set_placement(
                (lx, ly), align=TextEntityAlignment.MIDDLE_LEFT if tx >= 0 else TextEntityAlignment.MIDDLE_RIGHT
            )
            ex_l = min(ex_l, lx - txt_h * 6.0); ex_r = max(ex_r, lx + txt_h * 6.0)
            ex_b = min(ex_b, ly - txt_h); ex_t = max(ex_t, ly + txt_h)

    return (ex_l, ex_r, ex_b, ex_t)


def _add_pcc_bed(msp: Any, x0: float, x1: float, y_bot: float, y_top: float) -> None:
    """Draw 150 mm M15 PCC levelling course with clean aggregate triangles."""
    msp.add_lwpolyline([(x0, y_bot), (x1, y_bot), (x1, y_top), (x0, y_top)], close=True, dxfattribs={"layer": "PCC_BED"})
    h = abs(y_top - y_bot)
    w = abs(x1 - x0)
    if h < 20.0 or w < 200.0:
        return
    step = max(h * 2.4, w / 18.0)
    tri = min(0.32 * h, step * 0.22)
    ym = 0.5 * (y_bot + y_top)
    xc = min(x0, x1) + 0.5 * step
    while xc < max(x0, x1) - 0.4 * step:
        msp.add_lwpolyline([(xc - tri, ym - 0.5 * tri), (xc + tri, ym - 0.5 * tri), (xc, ym + 0.7 * tri)], close=True, dxfattribs={"layer": "PCC_BED"})
        xc += step


def _add_zigzag_break_h(msp: Any, x0: float, x1: float, y: float, amp: float = 95.0) -> None:
    """Horizontal AutoCAD break-line across a truncated pile / shaft."""
    xm = 0.5 * (x0 + x1)
    dx = max(40.0, min(140.0, abs(x1 - x0) * 0.14))
    pts = [(x0 - 80.0, y), (xm - dx, y), (xm - 0.35 * dx, y + amp), (xm + 0.35 * dx, y - amp), (xm + dx, y), (x1 + 80.0, y)]
    msp.add_lwpolyline(pts, dxfattribs={"layer": "BREAK_LINE"})


def _add_zigzag_break_v(msp: Any, x: float, y0: float, y1: float, amp: float = 110.0) -> None:
    """Vertical AutoCAD break-line across a truncated girder span."""
    ym = 0.5 * (y0 + y1)
    dy = max(50.0, min(160.0, abs(y1 - y0) * 0.14))
    pts = [(x, y0 - 90.0), (x, ym - dy), (x + amp, ym - 0.35 * dy), (x - amp, ym + 0.35 * dy), (x, ym + dy), (x, y1 + 90.0)]
    msp.add_lwpolyline(pts, dxfattribs={"layer": "BREAK_LINE"})


def _add_centerline_v(msp: Any, x: float, y0: float, y1: float, label: str, txt_h: float) -> None:
    msp.add_line((x, y0), (x, y1), dxfattribs={"layer": "CENTERLINE"})
    if label:
        msp.add_text(_safe_cad_text(label), dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "CENTERLINE"}).set_placement(
            (x, y1 + txt_h * 0.35), align=TextEntityAlignment.BOTTOM_CENTER
        )


def _add_level_flag(msp: Any, x_edge: float, x_flag: float, y: float, label: str, txt_h: float, side: str = "left") -> None:
    """Architectural RL inverted triangle marker (`▽ TOP LVL +100.00m`) placed cleanly outside vertical dim line."""
    s = txt_h * 0.80
    sgn = 1.0 if side == "right" else -1.0
    # Subtle dashed datum projection tick from concrete edge to flag apex
    msp.add_line((x_edge, y), (x_flag, y), dxfattribs={"layer": "CONC_HIDDEN"})
    msp.add_lwpolyline([(x_flag, y), (x_flag + sgn * s * 0.65, y + s), (x_flag - sgn * s * 0.65, y + s)], close=True, dxfattribs={"layer": "LEVEL_FLAG"})
    msp.add_line((x_flag, y), (x_flag + sgn * s * 2.6, y), dxfattribs={"layer": "LEVEL_FLAG"})
    align = TextEntityAlignment.BOTTOM_LEFT if side == "right" else TextEntityAlignment.BOTTOM_RIGHT
    msp.add_text(_safe_cad_text(label), dxfattribs={"height": txt_h * 0.74, "style": "ENG_ARIAL", "layer": "LEVEL_FLAG"}).set_placement(
        (x_flag + sgn * s * 0.95, y + s * 0.12), align=align
    )


def _dim_override_dict(txt_h: float, cad_settings: dict[str, Any] | None) -> dict[str, Any]:
    cfg = resolve_cad_2d_settings(cad_settings)
    is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"
    t_sc = float(cfg.get("dim_text_scale") or 1.0)
    a_sc = float(cfg.get("dim_arrow_scale") or 0.85)
    e_sc = float(cfg.get("dim_ext_scale") or 1.0)
    d_col = 7 if is_mono else 3
    t_col = 7
    d_style = str(cfg.get("dim_arrow_style") or "narrow_arrow").lower()
    ov: dict[str, Any] = {
        "dimtxt": txt_h * 0.82 * t_sc,
        "dimasz": txt_h * (0.62 if d_style == "narrow_arrow" else 0.68) * a_sc,
        "dimexo": txt_h * 0.45 * e_sc,
        "dimexe": txt_h * 0.40 * e_sc,
        "dimgap": txt_h * 0.30 * t_sc,
        "dimtad": 1 if str(cfg.get("dim_text_pos") or "above") == "above" else 0,
        "dimdec": int(cfg.get("dim_precision") or 0),
        "dimclrd": d_col,
        "dimclre": d_col,
        "dimclrt": t_col,
    }
    if d_style == "arch_tick":
        ov["dimtsz"] = txt_h * 0.38 * a_sc
    return ov


def _add_dim_h(
    msp: Any,
    x1: float,
    y_ref: float,
    x2: float,
    y_line: float,
    txt_h: float,
    override_txt: str | None = None,
    cad_settings: dict[str, Any] | None = None,
) -> None:
    if abs(x2 - x1) < 15.0:
        return
    try:
        cfg = resolve_cad_2d_settings(cad_settings)
        ov = _dim_override_dict(txt_h, cfg)
        txt_use = override_txt
        if not txt_use and (str(cfg.get("dim_units") or "mm") == "m" or int(cfg.get("dim_precision") or 0) > 0):
            txt_use = format_dim_value_text(abs(x2 - x1), cfg)
        dim = msp.add_linear_dim(
            base=(0.5 * (x1 + x2), y_line),
            p1=(x1, y_ref),
            p2=(x2, y_ref),
            dimstyle="PRO_DIM",
            override=ov,
            text=txt_use if txt_use else "<>",
            dxfattribs={"layer": "DIM_LINE"},
        )
        dim.render()
    except Exception:
        pass


def _add_dim_v(
    msp: Any,
    x_ref: float,
    y1: float,
    y2: float,
    x_line: float,
    txt_h: float,
    override_txt: str | None = None,
    cad_settings: dict[str, Any] | None = None,
) -> None:
    if abs(y2 - y1) < 15.0:
        return
    try:
        cfg = resolve_cad_2d_settings(cad_settings)
        ov = _dim_override_dict(txt_h, cfg)
        txt_use = override_txt
        if not txt_use and (str(cfg.get("dim_units") or "mm") == "m" or int(cfg.get("dim_precision") or 0) > 0):
            txt_use = format_dim_value_text(abs(y2 - y1), cfg)
        dim = msp.add_linear_dim(
            base=(x_line, 0.5 * (y1 + y2)),
            p1=(x_ref, y1),
            p2=(x_ref, y2),
            angle=90,
            dimstyle="PRO_DIM",
            override=ov,
            text=txt_use if txt_use else "<>",
            dxfattribs={"layer": "DIM_LINE"},
        )
        dim.render()
    except Exception:
        pass


def _add_range_arrow_h(
    msp: Any,
    x0: float,
    x1: float,
    y: float,
    label: str,
    txt_h: float,
    rep_x: float | None = None,
) -> None:
    """Crisp IS:2502 / SP:34 horizontal bar distribution range arrow (`|<---●--->|` + ACI 7 label)."""
    if abs(x1 - x0) < 180.0:
        return
    xa, xb = min(x0, x1), max(x0, x1)
    span = xb - xa
    tk = txt_h * 0.55
    arr_l = min(txt_h * 0.95, span * 0.18)
    arr_hw = arr_l * 0.30
    msp.add_line((xa, y), (xb, y), dxfattribs={"layer": "RANGE_ARROW"})
    for xp, sgn in ((xa, 1.0), (xb, -1.0)):
        msp.add_line((xp, y - tk), (xp, y + tk), dxfattribs={"layer": "RANGE_ARROW"})
        tri = [(xp, y), (xp + sgn * arr_l, y + arr_hw), (xp + sgn * arr_l, y - arr_hw)]
        try:
            msp.add_solid(tri, dxfattribs={"layer": "RANGE_ARROW", "color": 256})
            hh = msp.add_hatch(dxfattribs={"layer": "RANGE_ARROW"})
            hh.set_solid_fill(color=256)
            hh.paths.add_polyline_path(tri, is_closed=True)
        except Exception:
            pass
    rx = rep_x if (rep_x is not None and (xa + arr_l * 1.1) < rep_x < (xb - arr_l * 1.1)) else 0.5 * (xa + xb)
    _add_solid_circle(msp, rx, y, radius=max(22.0, txt_h * 0.24), layer="RANGE_ARROW")
    if label:
        msp.add_text(_safe_cad_text(label), dxfattribs={"height": txt_h * 0.70, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
            (0.5 * (xa + xb), y + txt_h * 0.32), align=TextEntityAlignment.BOTTOM_CENTER
        )


def _add_range_arrow_v(
    msp: Any,
    x: float,
    y0: float,
    y1: float,
    label: str,
    txt_h: float,
    side: str = "right",
    rep_y: float | None = None,
) -> None:
    """Crisp IS:2502 / SP:34 vertical bar distribution range arrow (filled arrowheads + ● dot + ACI 7 rotated label)."""
    if abs(y1 - y0) < 180.0:
        return
    ya, yb = min(y0, y1), max(y0, y1)
    span = yb - ya
    tk = txt_h * 0.55
    arr_l = min(txt_h * 0.95, span * 0.18)
    arr_hw = arr_l * 0.30
    msp.add_line((x, ya), (x, yb), dxfattribs={"layer": "RANGE_ARROW"})
    for yp, sgn in ((ya, 1.0), (yb, -1.0)):
        msp.add_line((x - tk, yp), (x + tk, yp), dxfattribs={"layer": "RANGE_ARROW"})
        tri = [(x, yp), (x + arr_hw, yp + sgn * arr_l), (x - arr_hw, yp + sgn * arr_l)]
        try:
            msp.add_solid(tri, dxfattribs={"layer": "RANGE_ARROW", "color": 256})
            hh = msp.add_hatch(dxfattribs={"layer": "RANGE_ARROW"})
            hh.set_solid_fill(color=256)
            hh.paths.add_polyline_path(tri, is_closed=True)
        except Exception:
            pass
    ry = rep_y if (rep_y is not None and (ya + arr_l * 1.1) < rep_y < (yb - arr_l * 1.1)) else 0.5 * (ya + yb)
    _add_solid_circle(msp, x, ry, radius=max(22.0, txt_h * 0.24), layer="RANGE_ARROW")
    if label:
        sgn = -1.0 if side == "left" else 1.0
        msp.add_text(
            _safe_cad_text(label),
            dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_NOTE", "rotation": 90.0},
        ).set_placement((x + sgn * txt_h * 0.55, 0.5 * (ya + yb)), align=TextEntityAlignment.MIDDLE_CENTER)


def _add_leader_tip_marker(
    msp: Any,
    tip_pt: tuple[float, float],
    from_pt: tuple[float, float],
    txt_h: float,
    cad_settings: dict[str, Any] | None = None,
    layer: str = "BAR_MARK",
) -> None:
    """Draw sleek narrow closed-filled CAD arrowhead (or configured tip style) at callout leader tip (K-94)."""
    cfg = resolve_cad_2d_settings(cad_settings)
    tip_style = str(cfg.get("callout_leader_tip") or "narrow_arrow").lower()
    if tip_style == "none":
        return
    tx, ty = float(tip_pt[0]), float(tip_pt[1])
    fx, fy = float(from_pt[0]), float(from_pt[1])
    dx, dy = fx - tx, fy - ty  # Points FROM tip BACK along leader shaft
    dist = math.hypot(dx, dy)
    if dist < 1e-4:
        ux, uy = 1.0, 0.0
    else:
        ux, uy = dx / dist, dy / dist
    px, py = -uy, ux

    len_sc = float(cfg.get("callout_arrow_length_scale") or 1.0)
    aspect = float(cfg.get("callout_arrow_aspect") or 0.20)
    arr_len = max(18.0, txt_h * 1.15 * len_sc)
    half_w = max(4.0, arr_len * aspect)

    if tip_style == "micro_dot":
        _add_solid_circle(msp, tx, ty, radius=max(8.0, txt_h * 0.10 * len_sc), layer=layer)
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

    # Default `"narrow_arrow"`: razor-sharp closed-filled CAD triangle (SOLID + HATCH for universal DXF/matplotlib fidelity!)
    try:
        msp.add_solid([(tx, ty), b1, b2], dxfattribs={"layer": layer})
    except Exception:
        pass
    try:
        h = msp.add_hatch(dxfattribs={"layer": layer})
        h.set_solid_fill(color=256)
        h.paths.add_polyline_path([(tx, ty), b1, b2], is_closed=True)
    except Exception:
        pass
    msp.add_lwpolyline([(tx, ty), b1, b2], close=True, dxfattribs={"layer": layer})


def _add_circled_bar_callout(
    msp: Any,
    tip_pt: tuple[float, float],
    knee_x: float,
    slot_y: float,
    mark: str,
    spec_text: str,
    txt_h: float,
    side: str = "right",
    elbow_offset: float = 0.0,
    cad_settings: dict[str, Any] | None = None,
) -> None:
    """Draw consultant-grade orthogonal Bar Mark `(B1)` with sleek narrow CAD arrowhead + compact bubble (K-94)."""
    cfg = resolve_cad_2d_settings(cad_settings)
    is_mono = str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb"
    tx, ty = tip_pt
    sgn = 1.0 if side == "right" else -1.0
    bub_scale = float(cfg.get("callout_bubble_scale") or 0.88)
    txt_scale = float(cfg.get("callout_text_scale") or 0.95)
    bub_shape = str(cfg.get("callout_bubble_shape") or "circle").lower()
    bub_r = txt_h * 1.02 * bub_scale

    # Crisp staggered orthogonal routing so adjacent leaders never stack on top of each other!
    elbow_x = knee_x - sgn * (txt_h * 1.8 + elbow_offset)
    if abs(ty - slot_y) < txt_h * 0.35:
        pts = [(tx, ty), (knee_x, slot_y)]
    else:
        pts = [(tx, ty), (elbow_x, ty), (elbow_x, slot_y), (knee_x, slot_y)]
    msp.add_lwpolyline(pts, dxfattribs={"layer": "BAR_MARK"})
    try:
        # Native AutoCAD LEADER following the EXACT same orthogonal elbow (ZERO diagonal chords!)
        c_aci = 7 if is_mono else hex_to_aci(str(cfg.get("callout_color") or "#1E293B"), fallback=7)
        msp.add_leader(pts, override={"dimasz": 0.0, "dimclrd": c_aci}, dxfattribs={"layer": "BAR_MARK"})
    except Exception:
        pass
    _add_leader_tip_marker(msp, tip_pt=pts[0], from_pt=pts[1], txt_h=txt_h, cad_settings=cfg, layer="BAR_MARK")

    # Bar Mark Bubble (circle / hexagon / none)
    bx = knee_x + sgn * bub_r
    mk_s = _safe_cad_text(mark[:4])
    mk_h = txt_h * txt_scale * (0.68 if len(mk_s) <= 2 else (0.54 if len(mk_s) == 3 else 0.46))
    if bub_shape == "hexagon":
        hex_pts = [(bx + bub_r * 1.08 * math.cos(k * PI / 3.0), slot_y + bub_r * 1.08 * math.sin(k * PI / 3.0)) for k in range(6)]
        msp.add_lwpolyline(hex_pts, close=True, dxfattribs={"layer": "BAR_MARK"})
        msp.add_text(mk_s, dxfattribs={"height": mk_h, "style": "ENG_ARIAL", "layer": "BAR_MARK"}).set_placement(
            (bx, slot_y), align=TextEntityAlignment.MIDDLE_CENTER
        )
        spec_x = bx + sgn * (bub_r * 1.12 + txt_h * 0.65)
    elif bub_shape == "none":
        spec_text = f"[{mk_s}] {spec_text}"
        spec_x = knee_x + sgn * (txt_h * 0.45)
    else:
        msp.add_circle((bx, slot_y), radius=bub_r, dxfattribs={"layer": "BAR_MARK"})
        msp.add_text(mk_s, dxfattribs={"height": mk_h, "style": "ENG_ARIAL", "layer": "BAR_MARK"}).set_placement(
            (bx, slot_y), align=TextEntityAlignment.MIDDLE_CENTER
        )
        spec_x = bx + sgn * (bub_r + txt_h * 0.65)

    align = TextEntityAlignment.MIDDLE_LEFT if side == "right" else TextEntityAlignment.MIDDLE_RIGHT
    msp.add_text(_safe_cad_text(spec_text), dxfattribs={"height": txt_h * 0.74 * txt_scale, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
        (spec_x, slot_y), align=align
    )


# =============================================================================
# 3. COMPLETE AUTHENTIC 3D CONCRETE PRISMS (ZERO MISSING SLABS OR BEARINGS!)
# =============================================================================
def _crash_barrier_poly(x_edge: float, z_deck: float, sign_inward: float, cb_w: float = 500.0, cb_h: float = 950.0) -> list[tuple[float, float]]:
    """M40 IRC:5-2015 Fig. 7 / MoRTH Type-A New Jersey Crash Barrier profile matching live 3D bridge."""
    s = sign_inward
    w = max(350.0, float(cb_w))
    h = max(750.0, float(cb_h))
    curb_h = min(75.0, 0.10 * h)
    knee_h = min(330.0, 0.36 * h)
    return [
        (x_edge, z_deck),
        (x_edge + s * w, z_deck),
        (x_edge + s * w, z_deck + curb_h),
        (x_edge + s * (0.52 * w), z_deck + knee_h),
        (x_edge + s * (0.38 * w), z_deck + h),
        (x_edge, z_deck + h),
    ]


def _append_deck_furniture_prisms(
    prisms: list[dict[str, Any]],
    hw: float,
    z_deck_top: float,
    hy: float,
    p: dict[str, Any],
) -> None:
    """Append 65mm wearing coat, M40 New Jersey crash barriers & optional raised footpaths matching live 3D."""
    cb_w = float(p.get("cbW", 500.0))
    cb_h = float(p.get("cbH", 950.0))
    wc_t = float(p.get("wcT", 65.0))
    foot_cnt = max(0, min(2, int(round(float(p.get("footCount", 0))))))
    foot_w = float(p.get("footW", 1500.0)) if foot_cnt > 0 else 0.0
    left_fp = foot_w if foot_cnt >= 1 else 0.0
    right_fp = foot_w if foot_cnt >= 2 else 0.0
    x_cw_l = -hw + cb_w + left_fp
    x_cw_r = +hw - cb_w - right_fp
    camber = min(140.0, round(0.025 * max(500.0, 0.5 * (x_cw_r - x_cw_l)), 0))
    wc_poly = [
        (x_cw_l, z_deck_top), (0.0, z_deck_top + camber), (x_cw_r, z_deck_top),
        (x_cw_r, z_deck_top + wc_t), (0.0, z_deck_top + camber + wc_t), (x_cw_l, z_deck_top + wc_t),
    ]
    prisms.append({"kind": "extrude_y", "poly_xz": wc_poly, "y0": -hy, "y1": hy, "void": False, "layer": "WEARING_COAT", "tag": "wc"})
    if left_fp > 100.0:
        prisms.append({"kind": "box", "x0": -hw + cb_w, "x1": -hw + cb_w + left_fp, "y0": -hy, "y1": hy, "z0": z_deck_top, "z1": z_deck_top + 225.0, "void": False, "layer": "CONC_OUTLINE", "tag": "fp"})
    if right_fp > 100.0:
        prisms.append({"kind": "box", "x0": hw - cb_w - right_fp, "x1": hw - cb_w, "y0": -hy, "y1": hy, "z0": z_deck_top, "z1": z_deck_top + 225.0, "void": False, "layer": "CONC_OUTLINE", "tag": "fp"})
    prisms.append({"kind": "extrude_y", "poly_xz": _crash_barrier_poly(-hw, z_deck_top, +1.0, cb_w, cb_h), "y0": -hy, "y1": hy, "void": False, "layer": "CRASH_BARRIER", "tag": "cb"})
    prisms.append({"kind": "extrude_y", "poly_xz": _crash_barrier_poly(+hw, z_deck_top, -1.0, cb_w, cb_h), "y0": -hy, "y1": hy, "void": False, "layer": "CRASH_BARRIER", "tag": "cb"})


def _component_concrete_prisms_mm(cid: str, p: dict[str, Any]) -> list[dict[str, Any]]:
    """Return 100% authentic civil structural 3D concrete/steel prisms synchronized 1:1 with live 3D bridge."""
    prisms: list[dict[str, Any]] = []
    if cid == "tbeam_3g":
        span = float(p.get("span", 18000))
        deck_w = float(p.get("deckW", 8500))
        slab_t = float(p.get("slabT", 225))
        gd = float(p.get("girderD", 1600))
        wb = float(p.get("webB", 400))
        hy = 0.5 * span
        hw = 0.5 * deck_w
        cb_w = float(p.get("cbW", 500.0))
        camber = min(140.0, round(0.025 * max(500.0, hw - cb_w), 0))
        deck_poly = [(-hw, gd - slab_t), (hw, gd - slab_t), (hw, gd), (0.0, gd + camber), (-hw, gd)]
        prisms.append({"kind": "extrude_y", "poly_xz": deck_poly, "y0": -hy, "y1": hy, "void": False, "tag": "deck"})
        _append_deck_furniture_prisms(prisms, hw, gd, hy, p)
        if p.get("isSteelComposite"):
            # Authentic Composite Steel Plate/Box Girder matching live 3D steel_spec & Kapil Sir's 01/02 ASTRA DXFs!
            bft = float(p.get("stTopFlgW", 420.0))
            tft = float(p.get("stTopFlgT", 25.0))
            bfb = float(p.get("stBotFlgW", 520.0))
            tfb = float(p.get("stBotFlgT", 32.0))
            tws = max(12.0, float(p.get("stWebT", 16.0)))
            ha_s = float(p.get("stHaunch", 60.0))
            z_tf = gd - slab_t - ha_s
            g_doms = get_sub_domain_instances_mm("tbeam_3g", p, 45.0, "girder_web")
            g_xs_st = [float(d["cx"]) for d in g_doms]
            for gx in g_xs_st:
                # Concrete deck haunch above top flange
                ha_poly = [(gx - 0.5 * bft - 60.0, gd - slab_t), (gx + 0.5 * bft + 60.0, gd - slab_t), (gx + 0.5 * bft, z_tf), (gx - 0.5 * bft, z_tf)]
                prisms.append({"kind": "extrude_y", "poly_xz": ha_poly, "y0": -hy, "y1": hy, "void": False, "layer": "CONC_OUTLINE", "tag": "haunch"})
                # Steel I-Girder exact real thickness (Top Flange, Web, Bottom Flange)
                st_poly = [
                    (gx - 0.5 * bfb, 0.0), (gx + 0.5 * bfb, 0.0), (gx + 0.5 * bfb, tfb),
                    (gx + 0.5 * tws, tfb), (gx + 0.5 * tws, z_tf - tft),
                    (gx + 0.5 * bft, z_tf - tft), (gx + 0.5 * bft, z_tf),
                    (gx - 0.5 * bft, z_tf), (gx - 0.5 * bft, z_tf - tft),
                    (gx - 0.5 * tws, z_tf - tft), (gx - 0.5 * tws, tfb),
                    (gx - 0.5 * bfb, tfb),
                ]
                prisms.append({"kind": "extrude_y", "poly_xz": st_poly, "y0": -hy, "y1": hy, "void": False, "layer": "BEARING_PED", "tag": "steel_girder"})
                # Regular Vertical Web Stiffeners (@ ~2000mm panels) + Bearing Stiffeners at girder ends!
                n_stf = max(4, min(14, int(round(span / 2000.0))))
                for isf in range(n_stf + 1):
                    ysf = -hy + 350.0 + isf * (span - 700.0) / float(n_stf)
                    stf_w = 0.45 * bfb
                    prisms.append({"kind": "box", "x0": gx - stf_w, "x1": gx + stf_w, "y0": ysf - 10.0, "y1": ysf + 10.0, "z0": tfb, "z1": z_tf - tft, "void": False, "layer": "BEARING_PED", "tag": "web_stiffener"})
            # K-Bracing Cross-Frames between adjacent steel plate girders (at mid-span & quarter-points so visible in Section & Elev!)
            if len(g_xs_st) >= 2:
                br_ys = [0.0, -0.25 * span, +0.25 * span, -hy + 400.0, +hy - 400.0]
                for y_br in br_ys:
                    for ig in range(len(g_xs_st) - 1):
                        gL, gR = g_xs_st[ig], g_xs_st[ig + 1]
                        gM = 0.5 * (gL + gR)
                        z_bt = tfb + 120.0
                        z_tp = z_tf - tft - 120.0
                        # Horizontal bottom tie + K-diagonals
                        prisms.append({"kind": "box", "x0": gL + 20.0, "x1": gR - 20.0, "y0": y_br - 40.0, "y1": y_br + 40.0, "z0": z_bt - 35.0, "z1": z_bt + 35.0, "void": False, "layer": "CENTERLINE", "tag": "k_brace"})
                        k_left = [(gL + 20.0, z_tp - 35.0), (gL + 20.0, z_tp + 35.0), (gM, z_bt + 35.0), (gM, z_bt - 35.0)]
                        k_right = [(gR - 20.0, z_tp - 35.0), (gR - 20.0, z_tp + 35.0), (gM, z_bt + 35.0), (gM, z_bt - 35.0)]
                        prisms.append({"kind": "extrude_y", "poly_xz": k_left, "y0": y_br - 35.0, "y1": y_br + 35.0, "void": False, "layer": "CENTERLINE", "tag": "k_brace"})
                        prisms.append({"kind": "extrude_y", "poly_xz": k_right, "y0": y_br - 35.0, "y1": y_br + 35.0, "void": False, "layer": "CENTERLINE", "tag": "k_brace"})
        else:
            # All RCC T-Beam Webs + 150×150 top haunches aligned 0.00mm with live 3D & rebar_spray_engine!
            for dom in get_sub_domain_instances_mm("tbeam_3g", p, 45.0, "girder_web"):
                gx = float(dom["cx"])
                web_poly = [
                    (gx - 0.5 * wb, 0.0), (gx + 0.5 * wb, 0.0),
                    (gx + 0.5 * wb, gd - slab_t - 150.0), (gx + 0.5 * wb + 150.0, gd - slab_t),
                    (gx - 0.5 * wb - 150.0, gd - slab_t), (gx - 0.5 * wb, gd - slab_t - 150.0),
                ]
                prisms.append({"kind": "extrude_y", "poly_xz": web_poly, "y0": -hy, "y1": hy, "void": False, "tag": "web"})
    elif cid == "psci_girder":
        span = float(p.get("span", 28000))
        deck_w = float(p.get("deckW", 8500))
        slab_t = float(p.get("slabT", 240))
        gd = float(p.get("girderD", 1850))
        wb = float(p.get("webB", 260))
        bf_t = float(p.get("topFlangeW", 1050))
        tf_t = float(p.get("topFlangeT", 160))
        bf_b = float(p.get("botBulbW", p.get("bulbW", 680)))
        tf_b = float(p.get("botBulbT", 280))
        hy = 0.5 * span
        hw = 0.5 * deck_w
        cb_w = float(p.get("cbW", 500.0))
        z_ig_top = gd - slab_t  # Precast I-Girder top flange meets cast-in-situ deck slab soffit cleanly!
        # 1. Monolithic Cast-in-Situ RCC Deck Slab + 2.5% Camber + Wearing Coat + M40 Crash Barriers + Footpaths!
        camber = min(140.0, round(0.025 * max(500.0, hw - cb_w), 0))
        deck_poly = [(-hw, z_ig_top), (hw, z_ig_top), (hw, gd), (0.0, gd + camber), (-hw, gd)]
        prisms.append({"kind": "extrude_y", "poly_xz": deck_poly, "y0": -hy, "y1": hy, "void": False, "tag": "deck"})
        _append_deck_furniture_prisms(prisms, hw, gd, hy, p)
        # 2. All Precast PSC I-Girders + PT Tendon Ducts aligned 0.00mm with live 3D & rebar_spray_engine!
        for dom in get_sub_domain_instances_mm("psci_girder", p, 45.0, "girder_web"):
            gx = float(dom["cx"])
            poly = [
                (gx - 0.5 * bf_b, 0.0), (gx + 0.5 * bf_b, 0.0),
                (gx + 0.5 * bf_b, tf_b), (gx + 0.5 * wb, tf_b + 150.0),
                (gx + 0.5 * wb, z_ig_top - tf_t - 110.0), (gx + 0.5 * bf_t, z_ig_top - tf_t),
                (gx + 0.5 * bf_t, z_ig_top), (gx - 0.5 * bf_t, z_ig_top),
                (gx - 0.5 * bf_t, z_ig_top - tf_t), (gx - 0.5 * wb, z_ig_top - tf_t - 110.0),
                (gx - 0.5 * wb, tf_b + 150.0), (gx - 0.5 * bf_b, tf_b),
            ]
            prisms.append({"kind": "extrude_y", "poly_xz": poly, "y0": -hy, "y1": hy, "void": False, "tag": "web"})
            # 4 Parabolic PT Tendon Ducts matching Kapil Sir's 05 PSC Cable Profiles.dxf (1,3,2 lower row + 4 upper!)
            for idx_d, (dx_d, dz_mid) in enumerate([(-160.0, 140.0), (0.0, 140.0), (+160.0, 140.0), (0.0, 300.0)]):
                prisms.append({"kind": "pt_duct_y", "cx": gx + dx_d, "cz_mid": dz_mid, "cz_end": 280.0 + idx_d * max(240.0, (z_ig_top - 480.0) / 3.0), "r": 42.5, "y0": -hy, "y1": hy, "void": False, "layer": "PT_DUCT"})
    elif cid == "psc_box_1cell":
        span = float(p.get("span", 35000))
        deck_w = float(p.get("deckW", 10500))
        bot_w = float(p.get("botW", 5200))
        box_d = float(p.get("boxD", 2100))
        tt = float(p.get("topT", p.get("topSlabT", 260)))
        bt = float(p.get("botT", p.get("botSlabT", 260)))
        wt = float(p.get("webT", 420))
        hy = 0.5 * span
        hw, hbw = 0.5 * deck_w, 0.5 * bot_w
        cb_w = float(p.get("cbW", 500.0))
        camber = min(140.0, round(0.025 * max(500.0, hw - cb_w), 0))
        outer = [
            (-hbw, 0.0), (hbw, 0.0), (hbw + 260.0, box_d - tt - 160.0),
            (hw, box_d - tt), (hw, box_d), (0.0, box_d + camber), (-hw, box_d), (-hw, box_d - tt),
            (-hbw - 260.0, box_d - tt - 160.0),
        ]
        ha = 280.0
        inner = [
            (-hbw + wt + ha, bt), (hbw - wt - ha, bt), (hbw - wt, bt + ha),
            (hbw - wt, box_d - tt - ha), (hbw - wt - ha, box_d - tt),
            (-hbw + wt + ha, box_d - tt), (-hbw + wt, box_d - tt - ha), (-hbw + wt, bt + ha),
        ]
        prisms.append({"kind": "extrude_y", "poly_xz": outer, "y0": -hy, "y1": hy, "void": False, "tag": "box"})
        prisms.append({"kind": "extrude_y", "poly_xz": inner, "y0": -hy, "y1": hy, "void": True, "tag": "void"})
        _append_deck_furniture_prisms(prisms, hw, box_d, hy, p)
        for sgn in (-1.0, 1.0):
            wx = sgn * (hbw - 0.5 * wt)
            for iz in (0, 1, 2):
                prisms.append({"kind": "pt_duct_y", "cx": wx, "cz_mid": bt + 180.0 + iz * 170.0, "cz_end": 0.45 * box_d + iz * 210.0, "r": 45.0, "y0": -hy, "y1": hy, "void": False, "layer": "PT_DUCT"})
    elif cid == "cross_girder":
        cl = float(p.get("cgL", 6200))
        cw = float(p.get("cgB", p.get("cgW", 350)))
        cd = float(p.get("cgD", 1350))
        prisms.append({"kind": "box", "x0": -0.5 * cl, "x1": 0.5 * cl, "y0": -0.5 * cw, "y1": 0.5 * cw, "z0": 0.0, "z1": cd, "void": False, "tag": "beam"})
        # Twin 100T Jacking Locations & Bearing Pads under End Diaphragm (Matches Kapil Sir's 005 Cross Girder.dxf!)
        for jx in (-0.32 * cl, +0.32 * cl):
            prisms.append({"kind": "box", "x0": jx - 220.0, "x1": jx + 220.0, "y0": -0.5 * cw, "y1": 0.5 * cw, "z0": -120.0, "z1": 0.0, "void": False, "layer": "BEARING_PED", "tag": "jack_pad"})
    elif cid == "solid_slab":
        w = float(p.get("slW", 8500))
        d = float(p.get("slD", 750))
        l = float(p.get("slL", 10000))
        hw, hy = 0.5 * w, 0.5 * l
        cb_w = float(p.get("cbW", 500.0))
        camber = min(110.0, round(0.025 * max(500.0, hw - cb_w), 0))
        sl_poly = [(-hw, 0.0), (hw, 0.0), (hw, d), (0.0, d + camber), (-hw, d)]
        prisms.append({"kind": "extrude_y", "poly_xz": sl_poly, "y0": -hy, "y1": hy, "void": False, "tag": "deck"})
        _append_deck_furniture_prisms(prisms, hw, d, hy, p)
    elif cid == "box_2cell":
        n_cells = max(1, int(round(float(p.get("nCells", 2)))))
        cw = float(p.get("cellW", 4000))
        ch = float(p.get("cellH", 3500))
        wt = float(p.get("wallT", 450))
        bar = float(p.get("barrel", 12000))
        tw = n_cells * cw + (n_cells + 1) * wt
        th = ch + 2.0 * wt
        hy = 0.5 * bar
        ha = min(300.0, 0.68 * wt)
        prisms.append({"kind": "box", "x0": -0.5 * tw, "x1": 0.5 * tw, "y0": -hy, "y1": hy, "z0": 0.0, "z1": th, "void": False, "tag": "box"})
        for ci in range(n_cells):
            cx0 = -0.5 * tw + wt + ci * (cw + wt)
            cx1 = cx0 + cw
            cell_p = [
                (cx0 + ha, wt), (cx1 - ha, wt), (cx1, wt + ha), (cx1, wt + ch - ha),
                (cx1 - ha, wt + ch), (cx0 + ha, wt + ch), (cx0, wt + ch - ha), (cx0, wt + ha),
            ]
            prisms.append({"kind": "extrude_y", "poly_xz": cell_p, "y0": -hy, "y1": hy, "void": True, "tag": "void"})
        prisms.append({"kind": "box", "x0": -0.5 * tw - 150.0, "x1": 0.5 * tw + 150.0, "y0": -hy, "y1": hy, "z0": -150.0, "z1": 0.0, "void": False, "layer": "PCC_BED", "tag": "pcc"})
    elif cid == "pier_cap":
        cl = float(p.get("capL", 8500))
        cw = float(p.get("capW", 2100))
        cd = float(p.get("capD", 1600))
        step_h = max(0.0, float(p.get("capStepH", 0) or 0))
        is_stepped = step_h > 10.0
        is_left_step = str(p.get("stepSide") or "right").strip().lower() == "left"
        d_high = cd + (step_h if is_stepped else 0.0)
        d_left = d_high if is_left_step else cd
        d_right = cd if is_left_step else d_high
        d_tip = max(750.0, 0.52 * cd)
        r_half = 0.22 * cl
        if is_stepped:
            poly_l = [
                (-0.5 * cl, cd - d_tip), (-r_half, 0.0), (r_half, 0.0),
                (0.5 * cl, cd - d_tip), (0.5 * cl, d_left), (-0.5 * cl, d_left),
            ]
            poly_r = [
                (-0.5 * cl, cd - d_tip), (-r_half, 0.0), (r_half, 0.0),
                (0.5 * cl, cd - d_tip), (0.5 * cl, d_right), (-0.5 * cl, d_right),
            ]
            prisms.append({"kind": "extrude_y", "poly_xz": poly_l, "y0": -0.5 * cw, "y1": 0.0, "void": False, "tag": "cap_left"})
            prisms.append({"kind": "extrude_y", "poly_xz": poly_r, "y0": 0.0, "y1": 0.5 * cw, "void": False, "tag": "cap_right"})
        else:
            poly = [
                (-0.5 * cl, cd - d_tip), (-r_half, 0.0), (r_half, 0.0),
                (0.5 * cl, cd - d_tip), (0.5 * cl, cd), (-0.5 * cl, cd),
            ]
            prisms.append({"kind": "extrude_y", "poly_xz": poly, "y0": -0.5 * cw, "y1": 0.5 * cw, "void": False, "tag": "cap"})
        # Bearing Pedestals & Bearings aligned 1:1 with live 3D bearings.y_positions_m!
        ped_hw = 0.5 * float(p.get("pedW", 680.0))
        ped_hl_y = 0.5 * min(float(p.get("pedL", 680.0)), max(280.0, 0.44 * cw - 120.0) if is_stepped else float(p.get("pedL", 680.0)))
        ped_h_def = float(p.get("pedH", 350.0))
        ped_hl_h = max(120.0, float(p.get("pedHL") or ped_h_def))
        ped_hr_h = max(120.0, float(p.get("pedHR") or ped_h_def))
        brg_hw = 0.5 * float(p.get("brgW", 450.0))
        brg_hl = 0.5 * float(p.get("brgL", 450.0))
        brg_h = float(p.get("brgH", 150.0))
        raw_bys = p.get("brgYmm")
        if isinstance(raw_bys, list) and raw_bys:
            ped_xs = [float(v) for v in raw_bys]
        else:
            n_ped = 4 if cl >= 7500.0 else 3
            sp_p = (cl - 1500.0) / max(1, n_ped - 1)
            ped_xs = [-0.5 * (n_ped - 1) * sp_p + i * sp_p for i in range(n_ped)]
        twin_off = float(p.get("pierTwinOff", 650.0 if is_stepped else 450.0))
        if is_stepped:
            eff_twin = twin_off if twin_off > 50.0 else min(0.28 * cw, max(350.0, 0.25 * cw))
            eff_twin = min(eff_twin, max(ped_hl_y + 40.0, 0.5 * cw - ped_hl_y - 60.0))
            for px in ped_xs:
                for by_c, z_seat, ph_v in ((-eff_twin, d_left, ped_hl_h), (+eff_twin, d_right, ped_hr_h)):
                    prisms.append({"kind": "box", "x0": px - ped_hw, "x1": px + ped_hw, "y0": by_c - ped_hl_y, "y1": by_c + ped_hl_y, "z0": z_seat, "z1": z_seat + ph_v, "void": False, "layer": "BEARING_PED", "tag": "ped"})
                    prisms.append({"kind": "box", "x0": px - brg_hw, "x1": px + brg_hw, "y0": by_c - brg_hl, "y1": by_c + brg_hl, "z0": z_seat + ph_v, "z1": z_seat + ph_v + brg_h, "void": False, "layer": "BEARING_PED", "tag": "brg"})
        else:
            brg_ys = (0.0,) if (p.get("isContinuous") or twin_off < 10.0 or cw < 1500.0) else (-twin_off, +twin_off)
            for px in ped_xs:
                for by_c in brg_ys:
                    prisms.append({"kind": "box", "x0": px - ped_hw, "x1": px + ped_hw, "y0": by_c - ped_hl_y, "y1": by_c + ped_hl_y, "z0": cd, "z1": cd + ped_h_def, "void": False, "layer": "BEARING_PED", "tag": "ped"})
                    prisms.append({"kind": "box", "x0": px - brg_hw, "x1": px + brg_hw, "y0": by_c - brg_hl, "y1": by_c + brg_hl, "z0": cd + ped_h_def, "z1": cd + ped_h_def + brg_h, "void": False, "layer": "BEARING_PED", "tag": "brg"})
    elif cid == "pier_rect":
        bx = float(p.get("bx", 1400))
        by = float(p.get("by", 1000))
        hz = float(p.get("hz", 6000))
        prisms.append({"kind": "box", "x0": -0.5 * bx, "x1": 0.5 * bx, "y0": -0.5 * by, "y1": 0.5 * by, "z0": 0.0, "z1": hz, "void": False, "tag": "pier"})
    elif cid == "pier_circ":
        dia = float(p.get("dia", 1400))
        hz = float(p.get("hz", 6500))
        col_ys = [float(v) for v in p["colYmm"]] if (isinstance(p.get("colYmm"), list) and p["colYmm"]) else [0.0]
        for cx_col in col_ys:
            prisms.append({"kind": "cyl_z", "cx": cx_col, "cy": 0.0, "r": 0.5 * dia, "z0": 0.0, "z1": hz, "void": False, "tag": "pier"})
    elif cid == "pile_cap":
        px = float(p.get("pcX", 5100))
        py = float(p.get("pcY", 5100))
        pd = float(p.get("pcD", 1800))
        pdia = float(p.get("pileDia", 1200))
        p_len_full = max(3000.0, float(p.get("pileLen", 12000.0)))
        z_toe = -p_len_full
        z_embed = min(75.0, 0.25 * pd)
        prisms.append({"kind": "box", "x0": -0.5 * px, "x1": 0.5 * px, "y0": -0.5 * py, "y1": 0.5 * py, "z0": 0.0, "z1": pd, "void": False, "tag": "pcap"})
        prisms.append({"kind": "box", "x0": -0.5 * px - 150.0, "x1": 0.5 * px + 150.0, "y0": -0.5 * py - 150.0, "y1": 0.5 * py + 150.0, "z0": -150.0, "z1": 0.0, "void": False, "layer": "PCC_BED", "tag": "pcc"})
        for pdom in get_sub_domain_instances_mm("pile_cap", p, 75.0, "pile_shaft"):
            prisms.append({"kind": "cyl_z", "cx": float(pdom["cx"]), "cy": float(pdom["cy"]), "r": 0.5 * pdia, "z0": z_toe, "z1": z_embed, "void": False, "tag": "pile"})
    elif cid == "open_footing":
        fx = float(p.get("ftX", 4800))
        fy = float(p.get("ftY", 8200))
        fd = float(p.get("ftD", 1200))
        ped_w = float(p.get("pedW", 1600))
        prof_rf = str(p.get("footing_profile") or "").strip().lower()
        if prof_rf in ("flat", "sloped", "stepped"):
            prof = prof_rf
        else:
            prof = "sloped" if bool(p.get("isSlopedRaft")) else "flat"
        is_sloped = prof == "sloped"
        is_stepped = prof == "stepped"
        has_ped = bool(p.get("hasPedestal"))
        ed = max(250.0, min(fd, float(p.get("edgeD", 0.5 * fd)))) if (is_sloped or is_stepped) else fd
        toe_l = max(100.0, min(fx - 200.0, float(p.get("toeL", 0.20 * fx)))) if (is_sloped or is_stepped) else 0.5 * max(0.0, fx - ped_w)
        stem_t = max(200.0, min(fx - toe_l - 100.0, float(p.get("stemT", 1000.0)))) if (is_sloped or is_stepped) else ped_w
        x_st0 = -0.5 * fx + toe_l
        x_st1 = x_st0 + stem_t
        if is_sloped and ed < fd - 5.0:
            ftg_poly = [(-0.5 * fx, 0.0), (0.5 * fx, 0.0), (0.5 * fx, ed), (x_st1, fd), (x_st0, fd), (-0.5 * fx, ed)]
            prisms.append({"kind": "extrude_y", "poly_xz": ftg_poly, "y0": -0.5 * fy, "y1": 0.5 * fy, "void": False, "tag": "footing"})
        elif is_stepped and ed < fd - 5.0:
            x_s0 = -0.5 * fx + 0.5 * toe_l
            x_s1 = x_st1 + 0.5 * max(100.0, fx - toe_l - stem_t)
            ftg_poly = [(-0.5 * fx, 0.0), (0.5 * fx, 0.0), (0.5 * fx, ed), (x_s1, ed), (x_s1, fd), (x_s0, fd), (x_s0, ed), (-0.5 * fx, ed)]
            prisms.append({"kind": "extrude_y", "poly_xz": ftg_poly, "y0": -0.5 * fy, "y1": 0.5 * fy, "void": False, "tag": "footing"})
        else:
            prisms.append({"kind": "box", "x0": -0.5 * fx, "x1": 0.5 * fx, "y0": -0.5 * fy, "y1": 0.5 * fy, "z0": 0.0, "z1": fd, "void": False, "tag": "footing"})
        if has_ped:
            prisms.append({"kind": "box", "x0": -0.5 * ped_w, "x1": 0.5 * ped_w, "y0": -0.325 * fy, "y1": 0.325 * fy, "z0": fd, "z1": fd + 550.0, "void": False, "tag": "ped_stub"})
        prisms.append({"kind": "box", "x0": -0.5 * fx - 150.0, "x1": 0.5 * fx + 150.0, "y0": -0.5 * fy - 150.0, "y1": 0.5 * fy + 150.0, "z0": -150.0, "z1": 0.0, "void": False, "layer": "PCC_BED", "tag": "pcc"})
    elif cid == "well_caisson":
        wd = float(p.get("wellDia", 7000))
        st = float(p.get("steinT", p.get("steiningT", 1100)))
        wh = float(p.get("wellH", 14000))
        cd = float(p.get("capD", 1800))
        n_wells = max(1, int(round(float(p.get("nWells") or p.get("n_wells") or 1))))
        well_sp = float(p.get("wellSp") or p.get("wellSpacing") or (wd + 1200.0))
        well_xs = [(-0.5 * (n_wells - 1) + i) * well_sp for i in range(n_wells)]
        ro = 0.5 * wd
        ri = max(500.0, ro - st)
        cap_dia = max(wd + 400.0, float(p.get("capDia") or (wd + 400.0)))
        r_cap = 0.5 * cap_dia
        curb_h = min(2000.0, max(1200.0, float(int(math.floor(0.28 * wd + 0.5))), min(2000.0, 0.22 * wh)))
        curb_h = min(curb_h, max(900.0, 0.35 * wh))
        r_cut = max(ri + 200.0, ro - 180.0)
        bot_plug_h = min(wh * 0.25, max(curb_h + 400.0, 1800.0))
        top_plug_h = min(400.0, max(300.0, 0.03 * wh))
        if n_wells == 1:
            prisms.append({"kind": "cyl_z", "cx": 0.0, "cy": 0.0, "r": r_cap, "z0": wh, "z1": wh + cd, "void": False, "tag": "well_cap"})
        else:
            prisms.append({"kind": "box", "x0": well_xs[0] - r_cap, "x1": well_xs[-1] + r_cap, "y0": -r_cap, "y1": r_cap, "z0": wh, "z1": wh + cd, "void": False, "tag": "well_cap"})
        for wx in well_xs:
            prisms.append({"kind": "cyl_z", "cx": wx, "cy": 0.0, "r": ro, "z0": 0.0, "z1": wh, "void": False, "tag": "well"})
            # 37-deg tapered inner well curb void (r_cut at z=0 -> ri at z=curb_h) so WL7 diagonals sit 100% INSIDE concrete!
            prisms.append({"kind": "cyl_z", "cx": wx, "cy": 0.0, "r": ri, "r_bot": r_cut, "z0": 0.0, "z1": curb_h, "void": True, "tag": "void"})
            prisms.append({"kind": "cyl_z", "cx": wx, "cy": 0.0, "r": ri, "z0": curb_h, "z1": wh, "void": True, "tag": "void"})
            # Bottom plug & Top plug (dashed outlines inside dredge hole)
            prisms.append({"kind": "cyl_z", "cx": wx, "cy": 0.0, "r": ri, "z0": curb_h, "z1": bot_plug_h, "void": False, "is_plug": True, "layer": "CONC_HIDDEN", "tag": "bot_plug"})
            prisms.append({"kind": "cyl_z", "cx": wx, "cy": 0.0, "r": ri, "z0": wh - top_plug_h, "z1": wh, "void": False, "is_plug": True, "layer": "CONC_HIDDEN", "tag": "top_plug"})
    else:  # abutment synchronized 1:1 with live 3D abutment dimensions!
        al = float(p.get("abL", 8500))
        ah = float(p.get("abH", 5000))
        at = float(p.get("abT", 1000))
        cap_h = float(p.get("capH", 900.0))
        dw_h = float(p.get("dirtWallH", 1800.0))
        dw_t = float(p.get("dirtWallT", 350.0))
        corb_b = float(p.get("corbB", 420.0))
        front_p = float(p.get("frontProj", 150.0))
        hy = 0.5 * al
        prisms.append({"kind": "box", "x0": -0.5 * at, "x1": 0.5 * at, "y0": -hy, "y1": hy, "z0": 0.0, "z1": ah, "void": False, "tag": "stem"})
        prisms.append({"kind": "box", "x0": -0.5 * at - corb_b, "x1": 0.5 * at + front_p, "y0": -hy, "y1": hy, "z0": ah, "z1": ah + cap_h, "void": False, "tag": "cap"})
        prisms.append({"kind": "box", "x0": -0.5 * at - corb_b, "x1": -0.5 * at - corb_b + dw_t, "y0": -hy, "y1": hy, "z0": ah + cap_h, "z1": ah + cap_h + dw_h, "void": False, "tag": "dw"})
        ped_h = float(p.get("pedH", 350.0))
        brg_h = float(p.get("brgH", 150.0))
        raw_bys = p.get("brgYmm")
        brg_ys_ab = [float(v) for v in raw_bys] if (isinstance(raw_bys, list) and raw_bys) else [0.0]
        for by_ab in brg_ys_ab:
            prisms.append({"kind": "box", "x0": -340.0, "x1": 340.0, "y0": by_ab - 340.0, "y1": by_ab + 340.0, "z0": ah + cap_h, "z1": ah + cap_h + ped_h, "void": False, "layer": "BEARING_PED", "tag": "ped"})
            prisms.append({"kind": "box", "x0": -225.0, "x1": 225.0, "y0": by_ab - 225.0, "y1": by_ab + 225.0, "z0": ah + cap_h + ped_h, "z1": ah + cap_h + ped_h + brg_h, "void": False, "layer": "BEARING_PED", "tag": "brg"})
    return prisms


def _rotate_pt_z_neg90(pt: tuple[float, float, float]) -> tuple[float, float, float]:
    """Rotate 3D point -90 deg about Z: (x, y, z) -> (y, -x, z) so abutment width aligns with bridge X & stem thickness aligns with span Y."""
    return (float(pt[1]), -float(pt[0]), float(pt[2]))


def _rotate_prism_z_neg90(pr: dict[str, Any]) -> dict[str, Any]:
    """Rotate a 3D prism -90 deg about Z: (x, y, z) -> (y, -x, z) for aligned multi-component bridge assemblies (K-95)."""
    out = dict(pr)
    k = pr["kind"]
    if k == "box":
        nx0, nx1 = float(pr["y0"]), float(pr["y1"])
        ny0, ny1 = -float(pr["x1"]), -float(pr["x0"])
        out["x0"], out["x1"] = min(nx0, nx1), max(nx0, nx1)
        out["y0"], out["y1"] = min(ny0, ny1), max(ny0, ny1)
    elif k == "cyl_z":
        out["cx"] = float(pr["cy"])
        out["cy"] = -float(pr["cx"])
    elif k == "extrude_y":
        out["kind"] = "extrude_x"
        out["poly_yz"] = [(-x, z) for x, z in pr["poly_xz"]]
        out["x0"], out["x1"] = min(float(pr["y0"]), float(pr["y1"])), max(float(pr["y0"]), float(pr["y1"]))
        out.pop("poly_xz", None)
        out.pop("y0", None)
        out.pop("y1", None)
    elif k == "extrude_x":
        out["kind"] = "extrude_y"
        out["poly_xz"] = [(y, z) for y, z in pr["poly_yz"]]
        out["y0"], out["y1"] = min(-float(pr["x1"]), -float(pr["x0"])), max(-float(pr["x1"]), -float(pr["x0"]))
        out.pop("poly_yz", None)
        out.pop("x0", None)
        out.pop("x1", None)
    return out


def _translate_prism(pr: dict[str, Any], dx: float, dy: float, dz: float) -> dict[str, Any]:
    out = dict(pr)
    k = pr["kind"]
    if k == "box":
        out["x0"] += dx; out["x1"] += dx
        out["y0"] += dy; out["y1"] += dy
        out["z0"] += dz; out["z1"] += dz
    elif k == "cyl_z":
        out["cx"] += dx; out["cy"] += dy
        out["z0"] += dz; out["z1"] += dz
    elif k == "extrude_y":
        out["poly_xz"] = [(x + dx, z + dz) for x, z in pr["poly_xz"]]
        out["y0"] += dy; out["y1"] += dy
    elif k == "pt_duct_y":
        out["cx"] += dx; out["cz_mid"] += dz; out["cz_end"] += dz
        out["y0"] += dy; out["y1"] += dy
    elif k == "extrude_x":
        out["poly_yz"] = [(y + dy, z + dz) for y, z in pr["poly_yz"]]
        out["x0"] += dx; out["x1"] += dx
    return out


def _prism_bbox(pr: dict[str, Any]) -> tuple[float, float, float, float, float, float]:
    k = pr["kind"]
    if k == "box":
        return pr["x0"], pr["x1"], pr["y0"], pr["y1"], pr["z0"], pr["z1"]
    if k == "cyl_z":
        r_eff = max(float(pr["r"]), float(pr.get("r_bot", pr["r"])))
        return pr["cx"] - r_eff, pr["cx"] + r_eff, pr["cy"] - r_eff, pr["cy"] + r_eff, pr["z0"], pr["z1"]
    if k == "extrude_y":
        xs = [pt[0] for pt in pr["poly_xz"]]
        zs = [pt[1] for pt in pr["poly_xz"]]
        return min(xs), max(xs), pr["y0"], pr["y1"], min(zs), max(zs)
    if k == "pt_duct_y":
        return pr["cx"] - pr["r"], pr["cx"] + pr["r"], pr["y0"], pr["y1"], min(pr["cz_mid"], pr["cz_end"]) - pr["r"], max(pr["cz_mid"], pr["cz_end"]) + pr["r"]
    ys = [pt[0] for pt in pr["poly_yz"]]
    zs = [pt[1] for pt in pr["poly_yz"]]
    return pr["x0"], pr["x1"], min(ys), max(ys), min(zs), max(zs)


# =============================================================================
# 4. ASSEMBLY SCENE BUILDER (WITH REAL PIER EXPANSION-JOINT SEATING!)
# =============================================================================
def _default_stack_offsets(comp_list: list[str], params_by_comp: dict[str, dict[str, Any]]) -> dict[str, tuple[float, float, float]]:
    if len(comp_list) <= 1:
        return {c: (0.0, 0.0, 0.0) for c in comp_list}

    offsets: dict[str, tuple[float, float, float]] = {}
    z_cursor = 0.0
    for fnd in ("pile_cap", "open_footing", "well_caisson"):
        if fnd in comp_list:
            offsets[fnd] = (0.0, 0.0, 0.0)
            p = params_by_comp[fnd]
            if fnd == "pile_cap":
                z_cursor = float(p.get("pcD", 1800))
            elif fnd == "open_footing":
                z_cursor = float(p.get("ftD", 1200))
            else:
                z_cursor = float(p.get("wellH", 14000)) + float(p.get("capD", 1800))

    for pier in ("pier_circ", "pier_rect"):
        if pier in comp_list:
            offsets[pier] = (0.0, 0.0, z_cursor)
            z_cursor += float(params_by_comp[pier].get("hz", 6500))

    if "pier_cap" in comp_list:
        pc_p = params_by_comp["pier_cap"]
        offsets["pier_cap"] = (0.0, 0.0, z_cursor)
        ped_brg_h = float(pc_p.get("pedH", 350.0)) + float(pc_p.get("brgH", 150.0))
        z_cursor += float(pc_p.get("capD", 1600)) + ped_brg_h

    sup_span = 18000.0
    sup_main = None
    for sup in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab", "box_2cell"):
        if sup in comp_list:
            offsets[sup] = (0.0, 0.0, z_cursor)
            sup_main = sup
            p = params_by_comp[sup]
            sup_span = float(p.get("span", p.get("slL", 18000)))

    if "cross_girder" in comp_list:
        if sup_main:
            ps = params_by_comp[sup_main]
            cg_p = params_by_comp["cross_girder"]
            gd_s = float(ps.get("girderD", ps.get("boxD", 1600)))
            st_s = float(ps.get("slabT", ps.get("topT", 225)))
            cg_d = float(cg_p.get("cgD", 1350))
            cg_w = float(cg_p.get("cgW", 350))
            z_cg = z_cursor + max(0.0, gd_s - st_s - cg_d)
            offsets["cross_girder"] = (0.0, 0.5 * sup_span - 0.5 * cg_w - 150.0, z_cg)
        else:
            offsets["cross_girder"] = (0.0, 0.0, z_cursor)

    if "abutment" in comp_list:
        ab_p = params_by_comp["abutment"]
        ab_h = float(ab_p.get("abH", 5000))
        ab_t = float(ab_p.get("abT", 1000))
        cap_h = float(ab_p.get("capH", 900))
        ped_h = float(ab_p.get("pedH", 350))
        brg_h = float(ab_p.get("brgH", 150))
        if sup_main in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab"):
            # Seat rotated abutment directly below span end so bearing top meets girder soffit `z_cursor` exactly!
            ab_z = z_cursor - (ab_h + cap_h + ped_h + brg_h)
            ab_y = 0.5 * sup_span + 0.5 * ab_t - 120.0
            offsets["abutment"] = (0.0, ab_y, ab_z)
        elif "pile_cap" in comp_list or "open_footing" in comp_list or "well_caisson" in comp_list:
            offsets["abutment"] = (0.0, 0.0, z_cursor)
        else:
            offsets["abutment"] = (0.0, 0.0, 0.0)

    for c in comp_list:
        offsets.setdefault(c, (0.0, 0.0, 0.0))
    return offsets


def _compute_pile_centers_mm(fnd: dict[str, Any]) -> list[list[float]]:
    """Build exact 1:1 3D pile-center grid in Slicer (X=transverse, Y=longitudinal) mm from `geometry_3d` foundation."""
    nt = max(1, int(round(float(fnd.get("n_trans") or 2))))
    nl = max(1, int(round(float(fnd.get("n_long") or 2))))
    dp = max(600.0, float(fnd.get("Dp") or 1.2) * 1000.0)
    pcg = resolve_pile_code_geometry(dp, n_long=nl, n_trans=nt)
    edge_d = float(pcg["edge_mm"])
    pt = float(fnd.get("pitch_trans_m") or 0.0) * 1000.0
    pl = float(fnd.get("pitch_long_m") or 0.0) * 1000.0
    cap_x = float(fnd.get("cap_l_trans_m") or (pcg["cap_l_min_mm"] / 1000.0)) * 1000.0
    cap_y = float(fnd.get("cap_w_long_m") or (pcg["cap_w_min_mm"] / 1000.0)) * 1000.0
    if nt > 1 and pt <= 10.0:
        pt = (cap_x - 2.0 * edge_d) / (nt - 1)
    if nl > 1 and pl <= 10.0:
        pl = (cap_y - 2.0 * edge_d) / (nl - 1)
    xs = [round(-0.5 * (nt - 1) * pt + ix * pt, 1) for ix in range(nt)] if nt > 1 else [0.0]
    ys = [round(-0.5 * (nl - 1) * pl + iy * pl, 1) for iy in range(nl)] if nl > 1 else [0.0]
    return [[x, y] for iy, y in enumerate(ys) for x in xs]


def _map_bridge_params_to_studio(
    cid: str,
    bridge_p: dict[str, Any],
    geo3d: dict[str, Any] | None = None,
    use_abut_fnd: bool = False,
    pier_index: int | None = None,
) -> dict[str, Any]:
    """Map actual live 3D bridge (`geometry_3d` + Stage-1 `P`) 1:1 in millimeters to Studio/Slicer parameters."""
    base = dict(default_spec_for_component(cid)["params"])
    g = geo3d if isinstance(geo3d, dict) and geo3d.get("deck") else {}

    if g:
        btype = str(g.get("bridge_type") or (bridge_p or {}).get("type") or "tbeam").lower()
        deck = g.get("deck") or {}
        tb = g.get("tbeam_girder") or {}
        st_sp = g.get("steel_spec") or {}
        pb_sp = g.get("psc_box_spec") or {}
        bc_sp = g.get("box_culvert_spec") or {}
        brg = g.get("bearings") or {}
        spans = g.get("spans") if isinstance(g.get("spans"), list) and g["spans"] else []
        piers = g.get("piers") if isinstance(g.get("piers"), list) and g["piers"] else []
        abuts = g.get("abutments") if isinstance(g.get("abutments"), list) and g["abutments"] else []

        sp0 = spans[0] if spans else {}
        pier0 = piers[0] if piers else {}
        abut0 = abuts[0] if abuts else {}

        Ls = round(max(3.0, float(sp0.get("L_c2c_m") or (float(g.get("total_length_m") or 30.0) / max(1, int(g.get("num_spans") or 1))))) * 1000.0)
        W = round(max(4.5, float(deck.get("overall_width_m") or 8.5)) * 1000.0)
        cway_w = round(float(deck.get("carriageway_width_m") or 7.5) * 1000.0)
        cb_w = round(float(deck.get("crash_barrier_w_m") or 0.50) * 1000.0)
        cb_h = round(float(deck.get("crash_barrier_h_m") or 0.95) * 1000.0)
        wc_t = round(float(deck.get("wearing_coat_m") or 0.065) * 1000.0)
        slab_t = round(float(deck.get("slab_thk_m") or 0.22) * 1000.0)
        d_sup = round(float(sp0.get("D_total_m") or deck.get("D_super_m") or 1.90) * 1000.0)
        foot_cnt = int(deck.get("footpath_count") or 0)
        foot_w = round(float(deck.get("footpath_width_m") or 1.50) * 1000.0)
        brg_ys_mm = [round(float(y) * 1000.0, 1) for y in (brg.get("y_positions_m") or [])]

        if cid in ("tbeam_3g", "psci_girder"):
            n_g = max(2, int(round(float(tb.get("num_girders") or (4 if cid == "psci_girder" else 3)))))
            g_ys = [round(float(y) * 1000.0, 1) for y in (tb.get("girder_y_m") or [])]
            g_sp = round(float(tb.get("girder_spacing_m") or 2.20) * 1000.0, 1)
            bw_mm = round(float(tb.get("web_bw_m") or (0.30 if cid == "psci_girder" else 0.40)) * 1000.0)
            bulb_w = round(float(tb.get("bulb_w_m") or max(bw_mm / 1000.0 + 0.18, 0.48)) * 1000.0)
            bulb_h = round(float(tb.get("bulb_h_m") or 0.28) * 1000.0)
            base.update({
                "span": Ls, "deckW": W, "cwayW": cway_w, "cbW": cb_w, "cbH": cb_h, "wcT": wc_t,
                "footCount": foot_cnt, "footW": foot_w,
                "slabT": slab_t, "girderD": d_sup, "nGirders": n_g, "girderSp": g_sp,
                "webB": bw_mm, "bulbW": bulb_w, "botBulbW": bulb_w, "botBulbT": bulb_h,
                "topFlangeW": round(min(max(bulb_w + 200.0, 850.0), max(750.0, g_sp - 450.0))),
            })
            if len(g_ys) >= 2:
                base["girderYmm"] = g_ys
            if cid == "tbeam_3g" and btype in ("splate", "sbox", "truss", "arch", "susp"):
                base["isSteelComposite"] = True
                base["stTopFlgW"] = round(float(st_sp.get("bft_m") or 0.42) * 1000.0)
                base["stTopFlgT"] = round(float(st_sp.get("tft_m") or 0.025) * 1000.0)
                base["stBotFlgW"] = round(float(st_sp.get("bfb_m") or 0.52) * 1000.0)
                base["stBotFlgT"] = round(float(st_sp.get("tfb_m") or 0.032) * 1000.0)
                base["stWebT"] = round(float(st_sp.get("tw_m") or 0.016) * 1000.0)
                base["stHaunch"] = round(float(st_sp.get("haunch_m") or 0.06) * 1000.0)
        elif cid == "psc_box_1cell":
            base.update({
                "span": Ls, "deckW": W, "cwayW": cway_w, "cbW": cb_w, "cbH": cb_h, "wcT": wc_t,
                "footCount": foot_cnt, "footW": foot_w,
                "boxD": d_sup,
                "botW": round(float(pb_sp.get("w_bot_box_m") or max(W / 1000.0 * 0.44, W / 1000.0 - 4.2)) * 1000.0),
                "topT": round(float(pb_sp.get("top_slab_m") or max(0.24, slab_t / 1000.0)) * 1000.0),
                "botT": round(float(pb_sp.get("bot_slab_m") or 0.26) * 1000.0),
                "webT": round(float(pb_sp.get("web_thk_m") or 0.40) * 1000.0),
            })
        elif cid == "solid_slab":
            base.update({
                "slL": Ls, "slW": W, "slD": d_sup,
                "cwayW": cway_w, "cbW": cb_w, "cbH": cb_h, "wcT": wc_t,
                "footCount": foot_cnt, "footW": foot_w,
            })
        elif cid == "cross_girder":
            base.update({
                "cgL": round(max(3000.0, W - 1800.0)),
                "cgD": round(max(650.0, d_sup - slab_t - 150.0)),
                "cgW": round(float(tb.get("end_xg_bw_m") or 0.30) * 1000.0),
            })
        elif cid == "box_2cell":
            n_c = max(1, int(round(float(bc_sp.get("n_cells") or g.get("num_spans") or 2))))
            base.update({
                "nCells": n_c,
                "cellW": Ls,
                "cellH": round(float(bc_sp.get("Hc_m") or 3.0) * 1000.0),
                "wallT": round(float(bc_sp.get("tw_m") or bc_sp.get("ts_m") or 0.45) * 1000.0),
                "barrel": W,
            })
        elif cid == "pier_cap":
            pier_sel = pier0
            if piers:
                if pier_index is not None and 0 <= int(pier_index) < len(piers):
                    pier_sel = piers[int(pier_index)]
                else:
                    stepped_pier = next((pr for pr in piers if isinstance(pr, dict) and float(pr.get("cap_step_m") or 0.0) > 0.01), None)
                    if stepped_pier is not None:
                        pier_sel = stepped_pier
            cap_step_m = max(0.0, float(pier_sel.get("cap_step_m") or 0.0))
            step_side_s = str(pier_sel.get("step_side") or "right").strip().lower()
            if step_side_s not in ("left", "right"):
                step_side_s = "right"
            ped_h_m = float(brg.get("ped_h_m") or 0.35)
            ped_hl_m = float(pier_sel.get("ped_h_left_m") if pier_sel.get("ped_h_left_m") is not None else ped_h_m)
            ped_hr_m = float(pier_sel.get("ped_h_right_m") if pier_sel.get("ped_h_right_m") is not None else ped_h_m)
            twin_off_m = float(
                pier_sel.get("pier_twin_offset_m")
                if pier_sel.get("pier_twin_offset_m") is not None
                else (brg.get("pier_twin_offset_m") or (0.65 if cap_step_m > 0.01 else 0.45))
            )
            base.update({
                "capL": round(float(pier_sel.get("cap_l_trans_m") or max(6.4, W / 1000.0 - 0.6)) * 1000.0),
                "capW": round(float(pier_sel.get("cap_w_long_m") or (2.60 if cap_step_m > 0.01 else 2.20)) * 1000.0),
                "capD": round(float(pier_sel.get("cap_h_m") or 1.40) * 1000.0),
                "capStepH": round(cap_step_m * 1000.0),
                "stepSide": step_side_s,
                "pedW": round(float(brg.get("ped_w_m") or 0.68) * 1000.0),
                "pedL": round(float(brg.get("ped_l_m") or 0.68) * 1000.0),
                "pedH": round(ped_h_m * 1000.0),
                "pedHL": round(ped_hl_m * 1000.0),
                "pedHR": round(ped_hr_m * 1000.0),
                "brgW": round(float(brg.get("brg_w_m") or 0.45) * 1000.0),
                "brgL": round(float(brg.get("brg_l_m") or 0.45) * 1000.0),
                "brgH": round(float(brg.get("brg_h_m") or 0.15) * 1000.0),
                "pierTwinOff": round(twin_off_m * 1000.0),
                "isContinuous": bool(g.get("continuous")),
            })
            if brg_ys_mm:
                base["brgYmm"] = brg_ys_mm
        elif cid == "pier_circ":
            col_ys = [round(float(y) * 1000.0, 1) for y in (pier0.get("col_y_m") or [])]
            base.update({
                "dia": round(float(pier0.get("col_dia_m") or 1.20) * 1000.0),
                "hz": round(max(1800.0, float(pier0.get("shaft_h_m") or 5.0) * 1000.0)),
                "nCols": len(col_ys) if col_ys else 1,
            })
            if col_ys:
                base["colYmm"] = col_ys
        elif cid == "pier_rect":
            base.update({
                "bx": round(float(pier0.get("wall_len_trans_m") or max(4.0, W / 1000.0 - 0.8)) * 1000.0),
                "by": round(float(pier0.get("col_dia_m") or 1.20) * 1000.0),
                "hz": round(max(1800.0, float(pier0.get("shaft_h_m") or 5.0) * 1000.0)),
            })
        elif cid == "pile_cap":
            fd_live = resolve_live_foundation_dims(app_P=bridge_p, geometry_3d=g, is_abut=use_abut_fnd)
            fnd = (abut0.get("foundation") if (use_abut_fnd or not pier0) else pier0.get("foundation")) or {}
            if fd_live.get("kind") == "pile" or fnd.get("kind") == "pile":
                dp_mm = max(600.0, float(fd_live.get("pile_dia_mm") or (float(fnd.get("Dp") or 1.2) * 1000.0)))
                nt = int(fd_live.get("n_trans") or fnd.get("n_trans") or 2)
                nl = int(fd_live.get("n_long") or fnd.get("n_long") or 2)
                nt = max(1, nt); nl = max(1, nl)
                pcg = resolve_pile_code_geometry(dp_mm, n_long=nl, n_trans=nt)
                edge_d = float(pcg["edge_mm"])
                pt_mm = float(fd_live.get("pitch_trans_mm") or 0.0) or (float(fnd.get("pitch_trans_m") or 0.0) * 1000.0) or float(pcg["s_code_mm"])
                pl_mm = float(fd_live.get("pitch_long_mm") or 0.0) or (float(fnd.get("pitch_long_m") or 0.0) * 1000.0) or float(pcg["s_code_mm"])
                cap_x = float(fd_live.get("cap_l_trans_mm") or 0.0) or (float(fnd.get("cap_l_trans_m") or 0.0) * 1000.0) or ((nt - 1) * pt_mm + 2.0 * edge_d)
                cap_y = float(fd_live.get("cap_w_long_mm") or 0.0) or (float(fnd.get("cap_w_long_m") or 0.0) * 1000.0) or ((nl - 1) * pl_mm + 2.0 * edge_d)
                cap_h = float(fd_live.get("cap_h_mm") or 0.0) or (float(fnd.get("cap_h_m") or 0.0) * 1000.0) or float(pcg["tc_min_mm"])
                p_len_m = float(fd_live.get("pile_len_mm") or 0.0) or (float(fnd.get("pile_len_m") or 12.0) * 1000.0)
                if nt > 1 and ((nt - 1) * pt_mm + 2.0 * edge_d > cap_x + 1.0):
                    pt_mm = max(2.0 * dp_mm, (cap_x - 2.0 * edge_d) / (nt - 1))
                if nl > 1 and ((nl - 1) * pl_mm + 2.0 * edge_d > cap_y + 1.0):
                    pl_mm = max(2.0 * dp_mm, (cap_y - 2.0 * edge_d) / (nl - 1))
                xs_c = [round(-0.5 * (nt - 1) * pt_mm + ix * pt_mm, 1) for ix in range(nt)] if nt > 1 else [0.0]
                ys_c = [round(-0.5 * (nl - 1) * pl_mm + iy * pl_mm, 1) for iy in range(nl)] if nl > 1 else [0.0]
                centers = [[x, y] for y in ys_c for x in xs_c]
                base.update({
                    "pcX": round(cap_x),
                    "pcY": round(cap_y),
                    "pcD": round(cap_h),
                    "pileDia": round(dp_mm),
                    "pileLen": round(max(4000.0, p_len_m)),
                    "nPiles": len(centers),
                    "pileCentersMm": centers,
                })
        elif cid == "open_footing":
            fd_live = resolve_live_foundation_dims(app_P=bridge_p, geometry_3d=g, is_abut=use_abut_fnd)
            st_live = resolve_bridge_3d_to_2d_state(app_P=bridge_p, geometry_3d=g)
            fnd = (abut0.get("foundation") if (use_abut_fnd or not pier0) else pier0.get("foundation")) or {}
            # Exact rebar_spray_engine.py convention: ftX = longitudinal width (toe+stemT+heel), ftY = transverse length (stem runs along Y)!
            ftx = float(fd_live.get("cap_w_long_mm") or 0.0) or (float(fnd.get("cap_w_long_m") or 4.8) * 1000.0)
            fty = float(fd_live.get("cap_l_trans_mm") or 0.0) or (float(fnd.get("cap_l_trans_m") or (W / 1000.0)) * 1000.0)
            ftd = float(fd_live.get("cap_h_mm") or 0.0) or (float(fnd.get("cap_h_m") or 1.2) * 1000.0)
            prof = str(fnd.get("footing_profile") or st_live.get("footing_profile") or "sloped").strip().lower()
            if prof not in ("flat", "sloped", "stepped"):
                prof = "sloped"
            edge_ratio = float(fnd.get("footing_edge_ratio") or st_live.get("footing_edge_ratio") or 0.50)
            is_sloped = (prof == "sloped")
            edge_d = round(max(250.0, min(ftd, ftd * edge_ratio))) if prof in ("sloped", "stepped") else round(ftd)
            stem_t = round(float(abut0.get("stem_thk_m") or 1.0) * 1000.0) if use_abut_fnd else round(float(pier0.get("col_dia_m") or 1.2) * 1000.0)
            stem_t = max(400.0, min(ftx - 400.0, stem_t))
            if fnd.get("toe_l_m") is not None:
                toe_l = round(float(fnd["toe_l_m"]) * 1000.0)
            else:
                toe_l = round(0.20 * ftx) if use_abut_fnd else round(0.5 * max(200.0, ftx - stem_t))
            base.update({
                "ftX": round(ftx),
                "ftY": round(fty),
                "ftD": round(ftd),
                "footing_profile": prof,
                "isSlopedRaft": is_sloped,
                "edgeD": edge_d,
                "toeL": max(150.0, min(ftx - stem_t - 150.0, toe_l)),
                "stemT": stem_t,
                "hasPedestal": bool(fnd.get("hasPedestal", False)),
            })
        elif cid == "well_caisson":
            fd_live = resolve_live_foundation_dims(app_P=bridge_p, geometry_3d=g, is_abut=use_abut_fnd)
            fnd = (abut0.get("foundation") if (use_abut_fnd or not pier0) else pier0.get("foundation")) or {}
            if fd_live.get("kind") == "well" or fnd.get("kind") == "well":
                d_out = float(fd_live.get("well_outer_d_mm") or 0.0) or (float(fnd.get("D_outer_m") or 6.0) * 1000.0)
                d_in = float(fd_live.get("well_inner_d_mm") or 0.0) or (float(fnd.get("D_inner_m") or 4.4) * 1000.0)
                wh_mm = float(fd_live.get("well_len_mm") or 0.0) or (float(fnd.get("well_len_m") or 12.0) * 1000.0)
                cd_mm = float(fd_live.get("cap_h_mm") or 0.0) or (float(fnd.get("cap_h_m") or 1.6) * 1000.0)
                n_w = max(1, int(fd_live.get("n_wells") or fnd.get("n_wells") or 1))
                cap_d_ov = max(d_out + 400.0, float(fd_live.get("cap_w_long_mm") or 0.0))
                base.update({
                    "wellDia": round(d_out),
                    "steinT": round(max(500.0, 0.5 * (d_out - d_in))),
                    "wellH": round(max(4000.0, wh_mm)),
                    "capD": round(cd_mm),
                    "capDia": round(cap_d_ov),
                    "nWells": n_w,
                    "wellSp": round(float(fnd.get("well_sp_m") or 0.0) * 1000.0 or (d_out + 1200.0)),
                })
        elif cid == "abutment":
            if abut0:
                ab_t = round(float(abut0.get("stem_thk_m") or 1.0) * 1000.0)
                cap_back = round(float(abut0.get("cap_back_proj_m") or 0.83) * 1000.0)
                cap_front = round(float(abut0.get("cap_front_proj_m") or 0.55) * 1000.0)
                base.update({
                    "abL": round(float(abut0.get("seat_width_trans_m") or W / 1000.0) * 1000.0),
                    "abH": round(max(1800.0, float(abut0.get("stem_h_m") or 4.7) * 1000.0)),
                    "abT": ab_t,
                    "capH": round(float(abut0.get("cap_h_m") or 0.90) * 1000.0),
                    "dirtWallH": round(float(abut0.get("dirt_wall_h_m") or 2.40) * 1000.0),
                    "dirtWallT": round(float(abut0.get("dirt_wall_thk_m") or 0.35) * 1000.0),
                    "corbB": max(350.0, round(cap_back - 0.5 * ab_t)),
                    "frontProj": max(150.0, round(cap_front - 0.5 * ab_t)),
                    "pedH": round(float(brg.get("ped_h_m") or 0.35) * 1000.0),
                    "brgH": round(float(brg.get("brg_h_m") or 0.15) * 1000.0),
                })
                if brg_ys_mm:
                    base["brgYmm"] = brg_ys_mm
        return base

    # Fallback when `geometry_3d` is not supplied (standalone API / unit tests)
    if not bridge_p:
        return base
    n_s = max(1, int(bridge_p.get("spans") or 1))
    tot = float(bridge_p.get("total") or 30.0)
    Ls = max(6.0, tot / n_s) * 1000.0
    lanes = max(1, int(bridge_p.get("lanes") or 2))
    wc_default = {1: 4.25, 2: 7.5, 3: 11.0, 4: 14.5}.get(lanes, 7.5)
    cway_m = float(bridge_p.get("wcOv") or bridge_p.get("Wc") or wc_default)
    foot_cnt = int(bridge_p.get("foot") or 0)
    W_m = float(bridge_p.get("W") or (cway_m + 1.0 + foot_cnt * float(bridge_p.get("footWOv") or 1.5)))
    W = max(5.5, W_m) * 1000.0
    H = max(3.5, float(bridge_p.get("H") or 7.5)) * 1000.0
    if cid in ("tbeam_3g", "psci_girder", "psc_box_1cell"):
        base["span"] = round(Ls); base["deckW"] = round(W)
        btype_fb = str(bridge_p.get("type") or "").lower().strip()
        if cid == "tbeam_3g" and btype_fb in ("splate", "sbox", "truss", "arch", "susp"):
            base["isSteelComposite"] = True
            base["girderD"] = round(max(1350.0, Ls / 14.5))
            base["slabT"] = 250.0
            base["stTopFlgW"] = 420.0
            base["stTopFlgT"] = 25.0
            base["stBotFlgW"] = 520.0
            base["stBotFlgT"] = 32.0
            base["stWebT"] = 16.0
            base["stHaunch"] = 60.0
    elif cid == "solid_slab":
        base["slL"] = round(Ls); base["slW"] = round(W)
    elif cid == "pier_cap":
        base["capL"] = round(W * 0.92)
    elif cid in ("pier_circ", "pier_rect"):
        base["hz"] = round(H)
    elif cid == "abutment":
        base["abL"] = round(W); base["abH"] = round(H)
    elif cid == "pile_cap":
        fd_fb = resolve_live_foundation_dims(app_P=bridge_p, geometry_3d=None, is_abut=use_abut_fnd)
        dp_mm = max(600.0, float(fd_fb.get("pile_dia_mm") or (1000.0 if use_abut_fnd else 1200.0)))
        nt = int(fd_fb.get("n_trans") or 0)
        nl = int(fd_fb.get("n_long") or 0)
        if nt <= 0 or nl <= 0:
            nt = max(2, min(5, int(round((W - 1000.0) / max(2400.0, 3.0 * dp_mm))) + 1))
            nl = 2
        pcg_fb = resolve_pile_code_geometry(dp_mm, n_long=nl, n_trans=nt)
        edge_d = float(pcg_fb["edge_mm"])
        pt_mm = float(fd_fb.get("pitch_trans_mm") or 0.0) or float(pcg_fb["s_code_mm"])
        pl_mm = float(fd_fb.get("pitch_long_mm") or 0.0) or float(pcg_fb["s_code_mm"])
        cap_x = float(fd_fb.get("cap_l_trans_mm") or 0.0) or ((nt - 1) * pt_mm + 2.0 * edge_d)
        cap_y = float(fd_fb.get("cap_w_long_mm") or 0.0) or ((nl - 1) * pl_mm + 2.0 * edge_d)
        cap_h = float(fd_fb.get("cap_h_mm") or 0.0) or float(pcg_fb["tc_min_mm"])
        p_len_mm = float(fd_fb.get("pile_len_mm") or 0.0) or 12000.0
        if nt > 1 and ((nt - 1) * pt_mm + 2.0 * edge_d > cap_x + 1.0):
            pt_mm = max(2.0 * dp_mm, (cap_x - 2.0 * edge_d) / (nt - 1))
        if nl > 1 and ((nl - 1) * pl_mm + 2.0 * edge_d > cap_y + 1.0):
            pl_mm = max(2.0 * dp_mm, (cap_y - 2.0 * edge_d) / (nl - 1))
        xs_c = [round(-0.5 * (nt - 1) * pt_mm + ix * pt_mm, 1) for ix in range(nt)] if nt > 1 else [0.0]
        ys_c = [round(-0.5 * (nl - 1) * pl_mm + iy * pl_mm, 1) for iy in range(nl)] if nl > 1 else [0.0]
        centers = [[x, y] for y in ys_c for x in xs_c]
        base.update({
            "pcX": round(cap_x),
            "pcY": round(cap_y),
            "pcD": round(cap_h),
            "pileDia": round(dp_mm),
            "pileLen": round(max(4000.0, p_len_mm)),
            "nPiles": len(centers),
            "pileCentersMm": centers,
        })
    elif cid == "open_footing":
        fd_fb = resolve_live_foundation_dims(app_P=bridge_p, geometry_3d=None, is_abut=use_abut_fnd)
        st_fb = resolve_bridge_3d_to_2d_state(app_P=bridge_p, geometry_3d=None)
        ftx = float(fd_fb.get("cap_w_long_mm") or 0.0) or float(base.get("ftX", 4800.0))
        fty = float(fd_fb.get("cap_l_trans_mm") or 0.0) or round(W)
        ftd = float(fd_fb.get("cap_h_mm") or 0.0) or float(base.get("ftD", 1200.0))
        prof = str(st_fb.get("footing_profile") or "sloped").strip().lower()
        if prof not in ("flat", "sloped", "stepped"):
            prof = "sloped"
        edge_ratio = float(st_fb.get("footing_edge_ratio") or 0.50)
        raw_st = float(bridge_p.get("abT") or bridge_p.get("pierT") or 1.0)
        stem_t = round(raw_st * 1000.0 if raw_st < 20.0 else raw_st)
        stem_t = max(400.0, min(ftx - 400.0, stem_t))
        toe_l = round(0.20 * ftx) if use_abut_fnd else round(0.5 * max(200.0, ftx - stem_t))
        base.update({
            "ftX": round(ftx),
            "ftY": round(fty),
            "ftD": round(ftd),
            "footing_profile": prof,
            "isSlopedRaft": (prof == "sloped"),
            "edgeD": round(max(250.0, min(ftd, ftd * edge_ratio))) if prof in ("sloped", "stepped") else round(ftd),
            "toeL": max(150.0, min(ftx - stem_t - 150.0, toe_l)),
            "stemT": stem_t,
            "hasPedestal": bool(bridge_p.get("hasPedestal", False)),
        })
    elif cid == "well_caisson":
        fd_fb = resolve_live_foundation_dims(app_P=bridge_p, geometry_3d=None, is_abut=use_abut_fnd)
        wd = float(fd_fb.get("well_outer_d_mm") or 0.0) or float(base.get("wellDia", 7000.0))
        wid = float(fd_fb.get("well_inner_d_mm") or 0.0) or round(max(2000.0, wd * 0.72))
        st_t = round(max(500.0, 0.5 * (wd - wid)))
        wh_mm = float(fd_fb.get("well_len_mm") or 0.0) or float(base.get("wellH", 14000.0))
        cd_mm = float(fd_fb.get("cap_h_mm") or 0.0) or float(base.get("capD", 1800.0))
        n_w = max(1, int(fd_fb.get("n_wells") or 1))
        cap_d_ov = max(wd + 400.0, float(fd_fb.get("cap_w_long_mm") or 0.0))
        base.update({
            "wellDia": round(wd),
            "steinT": st_t,
            "wellH": round(max(4000.0, wh_mm)),
            "capD": round(cd_mm),
            "capDia": round(cap_d_ov),
            "nWells": n_w,
            "wellSp": round(wd + 1200.0),
        })
    return base


def _compute_scene_rl_origin_m(
    comp_list: list[str],
    params_by_comp: dict[str, dict[str, Any]],
    offsets: dict[str, tuple[float, float, float]],
    geo3d: dict[str, Any] | None,
    bridge_p: dict[str, Any],
    use_abut_fnd: bool = False,
) -> float | None:
    """Return true 3D Reduced Level (in meters) at scene Z = 0.0 mm so every CAD RL flag matches 3D exactly!"""
    g = geo3d if isinstance(geo3d, dict) and geo3d.get("deck") else {}
    if not g:
        return None
    spans = g.get("spans") or []
    piers = g.get("piers") or []
    abuts = g.get("abutments") or []
    sp0 = spans[0] if spans else {}
    pier0 = piers[0] if piers else {}
    abut0 = abuts[0] if abuts else {}

    frl_m = float(sp0.get("frl_start_m") if sp0.get("frl_start_m") is not None else (bridge_p.get("H") or 8.0))
    d_sup_m = float(sp0.get("D_total_m") or (g.get("deck") or {}).get("D_super_m") or 1.90)
    soffit_m = frl_m - d_sup_m

    # Anchor RL to the most specific physical component present in `comp_list`
    for sup in ("psci_girder", "tbeam_3g", "psc_box_1cell", "solid_slab", "box_2cell"):
        if sup in comp_list:
            z_off_m = offsets[sup][2] / 1000.0
            return round(soffit_m - z_off_m, 3)
    if "pier_cap" in comp_list and pier0:
        return round(float(pier0.get("z_cap_bot_m", soffit_m - 1.9)) - offsets["pier_cap"][2] / 1000.0, 3)
    for pc in ("pier_circ", "pier_rect"):
        if pc in comp_list and pier0:
            f_top = float((pier0.get("foundation") or {}).get("cap_top_rl_m", 0.0))
            return round(f_top - offsets[pc][2] / 1000.0, 3)
    if "abutment" in comp_list and abut0:
        f_top = float((abut0.get("foundation") or {}).get("cap_top_rl_m", 0.0))
        return round(f_top - offsets["abutment"][2] / 1000.0, 3)
    for fn in ("pile_cap", "open_footing", "well_caisson"):
        if fn in comp_list:
            if use_abut_fnd:
                fnd = (abut0.get("foundation") if abut0 else None) or (pier0.get("foundation") if pier0 else None) or {}
            else:
                fnd = (pier0.get("foundation") if pier0 else None) or (abut0.get("foundation") if abut0 else None) or {}
            f_bot = float(fnd.get("cap_bot_rl_m", -1.5))
            if fn == "well_caisson":
                f_bot = float(fnd.get("toe_rl_m", -14.0))
            return round(f_bot - offsets[fn][2] / 1000.0, 3)
    return round(soffit_m, 3)


def build_3d_assembly_scene(payload: dict[str, Any]) -> dict[str, Any]:
    """Assemble 1 or more bridge components into ONE unified 3D concrete + Sprayed Rebar Array scene synced 1:1 with live 3D."""
    preset = str(payload.get("assembly") or "single_component").strip()
    comps_in = payload.get("components") if isinstance(payload.get("components"), list) else []
    single_c = str(payload.get("component") or "").strip()
    bridge_p = payload.get("bridge_params") if isinstance(payload.get("bridge_params"), dict) else {}
    geo3d = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else {}
    rebar_tpls_in = payload.get("rebar_templates") if isinstance(payload.get("rebar_templates"), dict) else {}

    g_piers = geo3d.get("piers") if isinstance(geo3d.get("piers"), list) else []
    g_abuts = geo3d.get("abutments") if isinstance(geo3d.get("abutments"), list) else []
    g_pier0 = g_piers[0] if g_piers else {}
    g_abut0 = g_abuts[0] if g_abuts else {}

    if comps_in:
        comp_list = [str(c) for c in comps_in if str(c) in ALL_COMPONENTS]
    elif preset in ASSEMBLY_PRESETS and ASSEMBLY_PRESETS[preset]["components"]:
        comp_list = list(ASSEMBLY_PRESETS[preset]["components"])
        bt = str(geo3d.get("bridge_type") or bridge_p.get("type") or "tbeam").lower()
        pt = str(g_pier0.get("pier_type") or bridge_p.get("pier") or "circ").lower()
        n_spans_eff = int(geo3d.get("num_spans") or bridge_p.get("spans") or (len(g_piers) + 1 if g_piers else 2))
        has_pier_eff = (bt != "boxb") and (len(g_piers) > 0 or n_spans_eff >= 2)
        use_ab_f = (preset == "abutment_assembly") or (not has_pier_eff)
        fnd_obj = (g_abut0.get("foundation") if use_ab_f else g_pier0.get("foundation")) or g_abut0.get("foundation") or {}
        ft = str(fnd_obj.get("kind") or (bridge_p.get("afnd") if use_ab_f else bridge_p.get("fnd")) or bridge_p.get("fnd") or "pile").lower()
        if bt == "boxb":
            comp_list = ["box_2cell"]
        else:
            mapped: list[str] = []
            for c in comp_list:
                if not has_pier_eff and c in ("pier_cap", "pier_circ", "pier_rect"):
                    continue
                if c == "tbeam_3g":
                    c = "psci_girder" if bt == "psci" else ("psc_box_1cell" if bt in ("box", "extra") else ("solid_slab" if bt == "slab" else "tbeam_3g"))
                elif c == "pier_circ" and any(k in pt for k in ("wall", "hammer", "rect", "pylon", "solid", "portal")):
                    c = "pier_rect"
                elif c == "pile_cap":
                    c = "open_footing" if any(k in ft for k in ("open", "raft", "spread", "shallow")) else ("well_caisson" if ("well" in ft or "caisson" in ft) else "pile_cap")
                if c not in mapped:
                    mapped.append(c)
            comp_list = mapped
    elif single_c in ALL_COMPONENTS:
        comp_list = [single_c]
    else:
        comp_list = ["tbeam_3g"]

    if not comp_list:
        comp_list = ["tbeam_3g"]

    params_override_map = payload.get("params_by_component") if isinstance(payload.get("params_by_component"), dict) else {}
    single_params_ov = payload.get("params") if isinstance(payload.get("params"), dict) else None
    single_spray_ov = payload.get("spray_groups") if isinstance(payload.get("spray_groups"), list) else None
    single_layers_ov = payload.get("layers") if isinstance(payload.get("layers"), list) else None
    single_tpl_id = str(payload.get("template_id") or payload.get("templateId") or "").strip() or None
    single_cover_ov = payload.get("cover_mm") if payload.get("cover_mm") is not None else payload.get("cover")

    use_abut_fnd = bool(
        payload.get("use_abut_fnd")
        or payload.get("is_abut")
        or (preset == "abutment_assembly")
        or ("abutment" in comp_list and "pier_cap" not in comp_list and "pier_circ" not in comp_list and "pier_rect" not in comp_list)
    )
    pier_idx_in = payload.get("pier_index") if payload.get("pier_index") is not None else payload.get("pierIndex")
    params_by_comp: dict[str, dict[str, Any]] = {}
    for cid in comp_list:
        base_p = _map_bridge_params_to_studio(cid, bridge_p, geo3d=geo3d, use_abut_fnd=use_abut_fnd, pier_index=pier_idx_in)
        if len(comp_list) == 1 and single_params_ov:
            base_p.update({k: v for k, v in single_params_ov.items() if v is not None})
        elif isinstance(params_override_map.get(cid), dict):
            base_p.update(params_override_map[cid])
        params_by_comp[cid] = base_p

    offsets = _default_stack_offsets(comp_list, params_by_comp)
    # Align abutment stem directly onto sloped open_footing stem seat in `abutment_assembly`!
    if "abutment" in comp_list and "open_footing" in comp_list and not any(
        s in comp_list for s in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab")
    ):
        ofp = params_by_comp["open_footing"]
        prof_a = str(ofp.get("footing_profile") or "").strip().lower()
        is_sl_a = (prof_a == "sloped") if prof_a in ("flat", "sloped", "stepped") else bool(ofp.get("isSlopedRaft"))
        if is_sl_a:
            fx_a = float(ofp.get("ftX", 4800.0))
            toe_a = float(ofp.get("toeL", 0.20 * fx_a))
            stm_a = float(ofp.get("stemT", 1000.0))
            cx_stem_a = -0.5 * fx_a + toe_a + 0.5 * stm_a
            ax_0, ay_0, az_0 = offsets["abutment"]
            offsets["abutment"] = (ax_0, ay_0 - cx_stem_a, az_0)

    rl_origin_m = _compute_scene_rl_origin_m(comp_list, params_by_comp, offsets, geo3d, bridge_p, use_abut_fnd=use_abut_fnd)

    all_prisms: list[dict[str, Any]] = []
    all_bar_groups: list[dict[str, Any]] = []
    bbs_rows: list[dict[str, Any]] = []
    total_conc_m3 = 0.0
    total_steel_kg = 0.0

    from app.rebar_spec_v2 import STUDIO_TO_BRIDGE_KEY
    _COMP_LETTER = {
        "tbeam_3g": "G", "psci_girder": "G", "psc_box_1cell": "G", "cross_girder": "D",
        "solid_slab": "G", "box_2cell": "B", "pier_cap": "C", "pier_rect": "P",
        "pier_circ": "P", "pile_cap": "F", "open_footing": "F", "well_caisson": "W", "abutment": "A",
    }
    _letter_seq: dict[str, int] = {}

    is_super_pier_junc = (
        len(comp_list) >= 2
        and any(c in comp_list for c in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab"))
        and ("pier_cap" in comp_list)
        and ("abutment" not in comp_list)
    )

    user_tpl_cfg = payload.get("rebar_tpl_cfg") if isinstance(payload.get("rebar_tpl_cfg"), dict) else None
    if user_tpl_cfg is None and isinstance(bridge_p, dict) and isinstance(bridge_p.get("rebarTplCfg"), dict):
        user_tpl_cfg = bridge_p["rebarTplCfg"]
    resolved_sgroups_by_comp: dict[str, list[dict[str, Any]]] = {}
    resolved_tpl_labels: dict[str, str] = {}

    def _resolve_explicit_single_template(
        cid_loc: str,
        prms_loc: dict[str, Any],
        cov_ov: float | None,
    ) -> tuple[dict[str, Any], float, list[dict[str, Any]], str] | None:
        """Honor explicit user `layers` or explicit `template_id` (e.g. OF-04) passed into Slicer payload."""
        base_d = default_spec_for_component(cid_loc)
        p_out = dict(prms_loc)
        cov_out = float(cov_ov if cov_ov is not None else base_d.get("cover_mm", base_d.get("cover", 50.0)))
        if single_layers_ov is not None:
            vis_ly = [ly for ly in single_layers_ov if isinstance(ly, dict) and ly.get("visible", True) is not False]
            pat = str(payload.get("activePattern") or payload.get("pattern") or base_d.get("activePattern", "uniform_straight"))
            cut_r = float(payload.get("cutRatio") if payload.get("cutRatio") is not None else base_d.get("cutRatio", 0.20))
            sz = str(payload.get("stirrupZone") or base_d.get("stirrupZone", "zoned_3"))
            compiled = compile_layers_to_spray_groups(cid_loc, p_out, cov_out, vis_ly, pat, cut_r, sz)
            lbl = f"Explicit Template ({single_tpl_id})" if single_tpl_id else f"Explicit Layers ({cid_loc})"
            return p_out, cov_out, compiled, lbl
        if single_tpl_id:
            try:
                from app.rebar_builtin_catalog import get_builtin_by_id
                from app.rebar_template_store import get_store_snapshot
                snap = get_store_snapshot()
                matched = next((t for t in (snap.get("custom_templates") or []) if str(t.get("id") or "") == single_tpl_id), None)
                if not matched:
                    matched = get_builtin_by_id(single_tpl_id)
                if isinstance(matched, dict):
                    st = matched.get("studioState") if isinstance(matched.get("studioState"), dict) else {}
                    ac = str(st.get("activeComp") or matched.get("studioComp") or "")
                    if not ac or ac == cid_loc:
                        if cov_ov is None and (st.get("cover") or matched.get("cover")):
                            cov_out = float(st.get("cover") or matched.get("cover"))
                        # Merge template params without overwriting caller's explicit `params` overrides!
                        tpl_p = st.get("params") if isinstance(st.get("params"), dict) else {}
                        user_keys = set(single_params_ov.keys()) if isinstance(single_params_ov, dict) else set()
                        for tk, tv in tpl_p.items():
                            if tk not in user_keys and tv is not None:
                                p_out[tk] = tv
                        # Built-in open_footing templates other than OF-01 default to flat unless user explicitly requested sloped/stepped!
                        if cid_loc == "open_footing" and single_tpl_id.upper() != "OF-01" and not tpl_p.get("isSlopedRaft"):
                            if "isSlopedRaft" not in user_keys and "footing_profile" not in user_keys:
                                p_out["isSlopedRaft"] = False
                                p_out["footing_profile"] = "flat"
                        layers_src = st.get("layers") if isinstance(st.get("layers"), list) else matched.get("layers")
                        if isinstance(layers_src, list):
                            vis_ly = [ly for ly in layers_src if isinstance(ly, dict) and ly.get("visible", True) is not False]
                            pat = str(st.get("activePattern") or matched.get("pattern") or base_d.get("activePattern", "uniform_straight"))
                            cut_r = float(st.get("cutRatio") if st.get("cutRatio") is not None else matched.get("cutRatio", base_d.get("cutRatio", 0.20)))
                            sz = str(st.get("stirrupZone") or matched.get("stirrupZone") or base_d.get("stirrupZone", "zoned_3"))
                            compiled = compile_layers_to_spray_groups(cid_loc, p_out, cov_out, vis_ly, pat, cut_r, sz)
                            extra_sg = st.get("customSprayGroups") or []
                            if extra_sg:
                                compiled = compiled + list(extra_sg)
                            return p_out, cov_out, compiled, f"Explicit Template ({single_tpl_id}: {matched.get('name', cid_loc)})"
            except Exception:
                pass
        return None

    def _emit_component_into_scene(
        cid_e: str,
        prms_e: dict[str, Any],
        cov_e: float,
        sgroups_e: list[dict[str, Any]],
        tpl_lbl_e: str,
        offset_xyz: tuple[float, float, float],
        rotate_90: bool,
        mark_prefix_override: str | None = None,
        comp_tag_override: str | None = None,
    ) -> None:
        nonlocal total_conc_m3, total_steel_kg
        dx, dy, dz = offset_xyz
        ev = evaluate_spray_groups_3d(cid_e, prms_e, cov_e, sgroups_e, max_vis_per_instance=420)
        n_wells_e = max(1, int(round(float(prms_e.get("nWells") or prms_e.get("n_wells") or 1)))) if cid_e == "well_caisson" else 1
        well_sp_e = float(prms_e.get("wellSp") or prms_e.get("wellSpacing") or (float(prms_e.get("wellDia", 7000)) + 1200.0)) if cid_e == "well_caisson" else 0.0
        well_xs_e = [(-0.5 * (n_wells_e - 1) + i) * well_sp_e for i in range(n_wells_e)] if n_wells_e >= 2 else [0.0]

        conc_one = float(ev.get("concrete_m3") or concrete_volume_m3(cid_e, prms_e))
        total_conc_m3 += conc_one * n_wells_e
        has_tpl_pt = any(str(ge.get("role") or "").lower() == "pt_tendon" for ge in (ev.get("groups_eval") or []))

        for pr in _component_concrete_prisms_mm(cid_e, prms_e):
            if has_tpl_pt and pr.get("kind") == "pt_duct_y":
                continue
            pr_use = _rotate_prism_z_neg90(pr) if rotate_90 else pr
            tp = _translate_prism(pr_use, dx, dy, dz)
            tp["component"] = comp_tag_override or cid_e
            all_prisms.append(tp)

        ltr = mark_prefix_override or _COMP_LETTER.get(cid_e, "M")
        for ge in ev.get("groups_eval") or []:
            ge_mult = n_wells_e if (cid_e == "well_caisson" and n_wells_e >= 2 and str(((ge.get("spray_spec") or {}).get("bar_line") or {}).get("sub_domain") or "") != "well_cap") else 1
            shifted_polys = []
            x_shifts = well_xs_e if ge_mult > 1 else [0.0]
            for wx_s in x_shifts:
                for poly in (ge.get("polylines_3d_mm") or []):
                    if len(poly) < 2:
                        continue
                    if rotate_90:
                        shifted_polys.append([(pt[1] + dx, -(pt[0] + wx_s) + dy, pt[2] + dz) for pt in poly])
                    else:
                        shifted_polys.append([(pt[0] + wx_s + dx, pt[1] + dy, pt[2] + dz) for pt in poly])
            if len(comp_list) == 1 and mark_prefix_override is None:
                mark_full = str(ge["mark"])[:4]
            else:
                if str(ge.get("role") or "").lower() == "pt_tendon":
                    _letter_seq["PT"] = _letter_seq.get("PT", 0) + 1
                    mark_full = f"PT{_letter_seq['PT']}"
                else:
                    _letter_seq[ltr] = _letter_seq.get(ltr, 0) + 1
                    mark_full = f"{ltr}{_letter_seq[ltr]}"
            raw_desc = str(ge.get("desc") or "Rebar")
            if cid_e == "pile_cap" and re.search(r"4\s*[xX×]\s*(?:DIA|Ø|ø)\s*\d+", raw_desc, flags=re.IGNORECASE):
                n_pl_lbl = int(prms_e.get("nPiles") or len(prms_e.get("pileCentersMm") or []) or 4)
                d_pl_lbl = int(round(float(prms_e.get("pileDia") or 1200)))
                raw_desc = re.sub(r"4\s*[xX×]\s*(?:DIA|Ø|ø)\s*\d+", f"{n_pl_lbl}xDIA {d_pl_lbl}", raw_desc, flags=re.IGNORECASE)
            ge_wt = float(ge.get("total_wt_kg") or 0.0) * ge_mult
            ge_cnt = int(ge.get("sprayed_count") or len(shifted_polys)) * ge_mult
            total_steel_kg += ge_wt
            ap_kind = str((((ge.get("spray_spec") or {}).get("array_path") or {}).get("kind")) or "")
            all_bar_groups.append({
                "component": comp_tag_override or cid_e,
                "mark": mark_full,
                "role": str(ge.get("role") or "main"),
                "desc": raw_desc,
                "shape": str(ge.get("shape") or "00"),
                "array_kind": ap_kind,
                "dia_mm": float(ge.get("dia_mm") or 16.0),
                "alt_dia_mm": float(ge.get("alt_dia_mm") or 0.0),
                "steel_class": str(ge.get("steel_class") or "UNTENSIONED_HYSD"),
                "zone_tag": str(ge.get("zone_tag") or ""),
                "pt_spec_label": str(ge.get("pt_spec_label") or ""),
                "duct_dia_mm": int(ge.get("duct_dia_mm") or 0),
                "count": ge_cnt,
                "gap_label": str(ge.get("gap_label") or ""),
                "cut_length_m": float(ge.get("cut_length_m") or 0.0),
                "unit_wt_kg_m": float(ge.get("unit_wt_kg_m") or 0.0),
                "total_wt_kg": ge_wt,
                "drafting_2d": dict(ge.get("drafting_2d") or {}) if isinstance(ge.get("drafting_2d"), dict) else {},
                "polylines_3d": shifted_polys,
            })
            bbs_rows.append({
                "component": comp_tag_override or cid_e,
                "template": tpl_lbl_e,
                "mark": mark_full,
                "role": str(ge.get("role") or "main"),
                "desc": raw_desc,
                "shape": str(ge.get("shape") or "00"),
                "dia_mm": float(ge.get("dia_mm") or 16.0),
                "steel_class": str(ge.get("steel_class") or "UNTENSIONED_HYSD"),
                "zone_tag": str(ge.get("zone_tag") or ""),
                "pt_spec_label": str(ge.get("pt_spec_label") or ""),
                "count": ge_cnt,
                "gap_label": str(ge.get("gap_label") or ""),
                "cut_length_m": float(ge.get("cut_length_m") or 0.0),
                "unit_wt_kg_m": float(ge.get("unit_wt_kg_m") or 0.0),
                "total_wt_kg": ge_wt,
            })

    for cid in comp_list:
        b_key = STUDIO_TO_BRIDGE_KEY.get(cid, "rcc_girder")
        ov_sg = single_spray_ov if (len(comp_list) == 1 and single_spray_ov) else None
        ov_cov = float(single_cover_ov) if (len(comp_list) == 1 and single_cover_ov is not None) else None
        explicit_res = (
            _resolve_explicit_single_template(cid, params_by_comp[cid], ov_cov)
            if (len(comp_list) == 1 and ov_sg is None and (single_layers_ov is not None or single_tpl_id is not None))
            else None
        )
        if explicit_res is not None:
            prms, cov, sgroups, tpl_lbl = explicit_res
            params_by_comp[cid] = prms
        else:
            prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
                cid,
                b_key,
                params_by_comp[cid],
                ov_cov,
                ov_sg,
                user_tpl_cfg=user_tpl_cfg,
                payload_rebar_templates=rebar_tpls_in,
            )
        # For steel composite deck, suppress phantom RCC girder web bars — keep ONLY cast-in-situ deck slab rebar!
        if cid == "tbeam_3g" and prms.get("isSteelComposite"):
            sgroups = [sg for sg in sgroups if str((sg.get("bar_line") or {}).get("sub_domain") or "").lower() == "deck_slab" or str(sg.get("role") or "").lower() in ("deck_tr", "deck_long")]
        resolved_sgroups_by_comp[cid] = list(sgroups)
        resolved_tpl_labels[cid] = str(tpl_lbl or cid)
        rotate_90_local = (cid in ("abutment", "open_footing") and len(comp_list) >= 2)
        _emit_component_into_scene(cid, prms, cov, sgroups, tpl_lbl, offsets[cid], rotate_90_local)

    # Fix #48: In `full_bridge_assembly`, NEVER leave `abutment` floating with zero foundation!
    # Place the actual Abutment Foundation (`pile_cap` / `open_footing` / `well_caisson`) directly beneath the abutment!
    is_full_bridge_with_abut = (
        "abutment" in comp_list
        and "abutment" in offsets
        and any(p_c in comp_list for p_c in ("pier_cap", "pier_circ", "pier_rect"))
        and any(s_c in comp_list for s_c in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab"))
    )
    if is_full_bridge_with_abut:
        st_ab = resolve_bridge_3d_to_2d_state(app_P=bridge_p, geometry_3d=geo3d)
        ab_fk = str(st_ab.get("found_abut") or (g_abut0.get("foundation") or {}).get("kind") or bridge_p.get("afnd") or "pile").lower()
        ab_fnd_cid = (
            "open_footing" if any(k in ab_fk for k in ("open", "raft", "spread", "shallow"))
            else ("well_caisson" if ("well" in ab_fk or "caisson" in ab_fk) else "pile_cap")
        )
        ab_fnd_p = _map_bridge_params_to_studio(ab_fnd_cid, bridge_p, geo3d=geo3d, use_abut_fnd=True)
        if ab_fnd_cid == "pile_cap":
            ab_fnd_h = float(ab_fnd_p.get("pcD", 1500.0))
        elif ab_fnd_cid == "open_footing":
            ab_fnd_h = float(ab_fnd_p.get("ftD", 1200.0))
        else:
            ab_fnd_h = float(ab_fnd_p.get("wellH", 12000.0)) + float(ab_fnd_p.get("capD", 1600.0))
        ab_x, ab_y, ab_z = offsets["abutment"]
        af_dy = ab_y
        if ab_fnd_cid == "open_footing":
            prof_af = str(ab_fnd_p.get("footing_profile") or "").strip().lower()
            is_sl_af = (prof_af == "sloped") if prof_af in ("flat", "sloped", "stepped") else bool(ab_fnd_p.get("isSlopedRaft"))
            if is_sl_af:
                fx_af = float(ab_fnd_p.get("ftX", 4800.0))
                toe_af = float(ab_fnd_p.get("toeL", 0.20 * fx_af))
                stm_af = float(ab_fnd_p.get("stemT", 1000.0))
                cx_stem_af = -0.5 * fx_af + toe_af + 0.5 * stm_af
                af_dy = ab_y + cx_stem_af
        af_offset = (ab_x, af_dy, ab_z - ab_fnd_h)
        af_prms, af_cov, af_sg, af_lbl = _resolve_active_spray_groups_for_component(
            ab_fnd_cid,
            "abut_foundation" if ab_fnd_cid == "open_footing" else STUDIO_TO_BRIDGE_KEY.get(ab_fnd_cid, "foundation"),
            ab_fnd_p,
            None,
            None,
            user_tpl_cfg=user_tpl_cfg,
            payload_rebar_templates=rebar_tpls_in,
        )
        _emit_component_into_scene(
            ab_fnd_cid,
            af_prms,
            af_cov,
            af_sg,
            f"Abutment {af_lbl}",
            af_offset,
            rotate_90=(ab_fnd_cid == "open_footing"),
            mark_prefix_override="AF",
            comp_tag_override=f"abut_{ab_fnd_cid}",
        )
        offsets[f"abut_{ab_fnd_cid}"] = af_offset

    bboxes = [_prism_bbox(pr) for pr in all_prisms]
    if bboxes:
        xmin = min(b[0] for b in bboxes); xmax = max(b[1] for b in bboxes)
        ymin = min(b[2] for b in bboxes); ymax = max(b[3] for b in bboxes)
        zmin = min(b[4] for b in bboxes); zmax = max(b[5] for b in bboxes)
    else:
        xmin, xmax, ymin, ymax, zmin, zmax = -3000.0, 3000.0, -5000.0, 5000.0, 0.0, 2000.0

    return {
        "components": comp_list,
        "params_by_comp": params_by_comp,
        "offsets": offsets,
        "rl_origin_m": rl_origin_m,
        "geometry_3d": geo3d,
        "is_super_pier_junc": is_super_pier_junc,
        "bridge_params": bridge_p,
        "prisms": all_prisms,
        "bar_groups": all_bar_groups,
        "bbs_rows": bbs_rows,
        "resolved_sgroups_by_comp": resolved_sgroups_by_comp,
        "resolved_tpl_labels": resolved_tpl_labels,
        "conc_vol_m3": round(total_conc_m3, 2),
        "hysd_steel_kg": round(sum(float(r.get("total_wt_kg") or 0.0) for r in bbs_rows if r.get("steel_class") != "PRESTRESSED_HTS"), 1),
        "pt_strand_kg": round(sum(float(r.get("total_wt_kg") or 0.0) for r in bbs_rows if r.get("steel_class") == "PRESTRESSED_HTS"), 1),
        "total_steel_kg": round(total_steel_kg, 1),
        "bbox": (xmin, xmax, ymin, ymax, zmin, zmax),
    }


# =============================================================================
# 5. SMART STRUCTURAL SECTION SLICER & ZERO-BLOB ORTHOGRAPHIC PROJECTOR
# =============================================================================
def _clip_poly_x_range(poly: list[tuple[float, float]], x_lo: float, x_hi: float) -> list[tuple[float, float]]:
    """Sutherland-Hodgman clip of 2D polygon [(x, z)] to x_lo <= x <= x_hi (preserves concave haunches & I-girders!)."""
    def _clip_half(pts: list[tuple[float, float]], keep_fn: Any, x_bound: float) -> list[tuple[float, float]]:
        if len(pts) < 3:
            return []
        out: list[tuple[float, float]] = []
        n = len(pts)
        for i in range(n):
            a = pts[i]
            b = pts[(i + 1) % n]
            ka = keep_fn(a[0])
            kb = keep_fn(b[0])
            if ka and kb:
                out.append(b)
            elif ka and not kb:
                dx = b[0] - a[0]
                t = (x_bound - a[0]) / dx if abs(dx) > 1e-9 else 0.0
                out.append((x_bound, a[1] + t * (b[1] - a[1])))
            elif not ka and kb:
                dx = b[0] - a[0]
                t = (x_bound - a[0]) / dx if abs(dx) > 1e-9 else 0.0
                out.append((x_bound, a[1] + t * (b[1] - a[1])))
                out.append(b)
        return out

    p1 = _clip_half(poly, lambda x: x >= x_lo - 1e-6, x_lo)
    return _clip_half(p1, lambda x: x <= x_hi + 1e-6, x_hi)


def _clip_poly_3d_halfspace(
    poly: list[tuple[float, float, float]],
    axis: int,
    bound: float,
    keep_ge: bool = True,
) -> list[list[tuple[float, float, float]]]:
    """Linearly clip a 3D polyline against `pt[axis] >= bound` (or `<= bound`), preserving vertical shafts down to break-line."""
    if len(poly) < 2:
        return []
    runs: list[list[tuple[float, float, float]]] = []
    cur: list[tuple[float, float, float]] = []

    def _inside(v: float) -> bool:
        return (v >= bound - 1e-6) if keep_ge else (v <= bound + 1e-6)

    for k in range(len(poly) - 1):
        pa = poly[k]
        pb = poly[k + 1]
        va, vb = float(pa[axis]), float(pb[axis])
        ia, ib = _inside(va), _inside(vb)
        if ia and ib:
            if not cur:
                cur.append((float(pa[0]), float(pa[1]), float(pa[2])))
            cur.append((float(pb[0]), float(pb[1]), float(pb[2])))
        elif ia and not ib:
            denom = vb - va
            t = max(0.0, min(1.0, (bound - va) / denom)) if abs(denom) > 1e-9 else 0.0
            hit = (pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1]), pa[2] + t * (pb[2] - pa[2]))
            if not cur:
                cur.append((float(pa[0]), float(pa[1]), float(pa[2])))
            if math.sqrt((hit[0] - cur[-1][0]) ** 2 + (hit[1] - cur[-1][1]) ** 2 + (hit[2] - cur[-1][2]) ** 2) > 0.2:
                cur.append(hit)
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
        elif not ia and ib:
            denom = vb - va
            t = max(0.0, min(1.0, (bound - va) / denom)) if abs(denom) > 1e-9 else 1.0
            hit = (pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1]), pa[2] + t * (pb[2] - pa[2]))
            cur = [hit]
            pb_f = (float(pb[0]), float(pb[1]), float(pb[2]))
            if math.sqrt((pb_f[0] - hit[0]) ** 2 + (pb_f[1] - hit[1]) ** 2 + (pb_f[2] - hit[2]) ** 2) > 0.2:
                cur.append(pb_f)
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def _clip_poly_3d_for_view(
    poly: list[tuple[float, float, float]],
    pile_trunc_z: float | None,
    junc_half_y: float | None,
    u_i: int,
    v_i: int,
) -> list[list[tuple[float, float]]]:
    """Clip a 3D rebar polyline cleanly against pile truncation Z & junction crop Y, then project to 2D (u_i, v_i)."""
    runs_3d: list[list[tuple[float, float, float]]] = [list(poly)]
    if pile_trunc_z is not None and v_i == 2:
        nxt: list[list[tuple[float, float, float]]] = []
        for r3 in runs_3d:
            nxt.extend(_clip_poly_3d_halfspace(r3, 2, float(pile_trunc_z), keep_ge=True))
        runs_3d = nxt
    if junc_half_y is not None and u_i == 1:
        nxt = []
        for r3 in runs_3d:
            for r_lo in _clip_poly_3d_halfspace(r3, 1, -float(junc_half_y), keep_ge=True):
                nxt.extend(_clip_poly_3d_halfspace(r_lo, 1, float(junc_half_y), keep_ge=False))
        runs_3d = nxt
    out_2d: list[list[tuple[float, float]]] = []
    for r3 in runs_3d:
        pts_2d = [(round(float(pt[u_i]), 1), round(float(pt[v_i]), 1)) for pt in r3]
        if len(pts_2d) >= 2:
            out_2d.append(pts_2d)
    return out_2d


def _is_helix_group(grp: dict[str, Any], d2d: dict[str, Any]) -> bool:
    ak = str(grp.get("array_kind") or "").lower()
    b_ax = str(d2d.get("bar_axis") or "").lower()
    sh = str(grp.get("shape") or "").lower()
    return (ak == "helix") or (b_ax == "3d_helix") or ("spiral" in sh) or ("77" in sh) or ("helical" in sh)


def _extract_inplane_run_3d(
    poly: list[tuple[float, float, float]],
    c_ax: int,
    u_i: int,
    v_i: int,
    tol_c: float = 15.0,
) -> tuple[float, float, list[tuple[float, float]]] | None:
    """Extract dominant in-plane run of a bent U/L bar whose return hooks run perpendicular to cut axis `c_ax`."""
    if len(poly) < 2:
        return None
    best_len = 0.0
    best_pts: list[tuple[float, float]] = []
    best_cs: list[float] = []
    cur_pts: list[tuple[float, float]] = []
    cur_cs: list[float] = []
    cur_len = 0.0
    for k in range(len(poly) - 1):
        p0, p1 = poly[k], poly[k + 1]
        c0, c1 = float(p0[c_ax]), float(p1[c_ax])
        if abs(c1 - c0) <= tol_c:
            u0, v0 = float(p0[u_i]), float(p0[v_i])
            u1, v1 = float(p1[u_i]), float(p1[v_i])
            if not cur_pts:
                cur_pts = [(round(u0, 1), round(v0, 1))]
                cur_cs = [c0]
            cur_pts.append((round(u1, 1), round(v1, 1)))
            cur_cs.append(c1)
            cur_len += math.hypot(u1 - u0, v1 - v0)
        else:
            if cur_len > best_len and len(cur_pts) >= 2:
                best_len, best_pts, best_cs = cur_len, cur_pts, cur_cs
            cur_pts, cur_cs, cur_len = [], [], 0.0
    if cur_len > best_len and len(cur_pts) >= 2:
        best_len, best_pts, best_cs = cur_len, cur_pts, cur_cs
    if best_len < 250.0 or len(best_pts) < 2:
        return None
    return (best_len, 0.5 * (min(best_cs) + max(best_cs)), best_pts)


def _subtract_intervals_1d(lo: float, hi: float, holes: list[tuple[float, float]], min_w: float = 20.0) -> list[tuple[float, float]]:
    """Subtract 1D obstacle intervals (e.g. pile shafts) from [lo, hi] so PCC beds NEVER cut across piles."""
    if hi - lo < min_w:
        return []
    segs = [(lo, hi)]
    for h0, h1 in sorted(holes):
        if h1 <= h0:
            continue
        nxt: list[tuple[float, float]] = []
        for s0, s1 in segs:
            if h1 <= s0 or h0 >= s1:
                nxt.append((s0, s1))
            else:
                if h0 > s0 + min_w:
                    nxt.append((s0, h0))
                if h1 < s1 - min_w:
                    nxt.append((h1, s1))
        segs = nxt
    return [(round(a, 1), round(b, 1)) for a, b in segs if (b - a) >= min_w]


def _slice_scene_with_custom_plane(
    scene: dict[str, Any],
    cut_spec: dict[str, Any],
    slice_tol_mm: float = 260.0,
    cad_settings: dict[str, Any] | None = None,
    include_rebar: bool = True,
) -> dict[str, Any]:
    """Slice ANY 3D scene using a mouse-drawn named cutting plane (Axis-Aligned OR Oblique/Angled — K-95)."""
    name_raw = str(cut_spec.get("name") or cut_spec.get("label") or "A-A").strip()
    p1_raw = cut_spec.get("p1_mm") or [0.0, -3000.0]
    p2_raw = cut_spec.get("p2_mm") or [0.0, 3000.0]
    u_parent = int(cut_spec.get("u_axis") if cut_spec.get("u_axis") is not None else 1)
    v_parent = int(cut_spec.get("v_axis") if cut_spec.get("v_axis") is not None else 0)
    w_parent = int(cut_spec.get("w_axis") if cut_spec.get("w_axis") is not None else ([ax for ax in (0, 1, 2) if ax not in (u_parent, v_parent)] or [2])[0])
    look_dir = 1.0 if float(cut_spec.get("look_dir", 1)) >= 0 else -1.0

    u1, v1 = float(p1_raw[0]), float(p1_raw[1])
    u2, v2 = float(p2_raw[0]), float(p2_raw[1])
    du_c, dv_c = u2 - u1, v2 - v1
    seg_len = math.hypot(du_c, dv_c)
    if seg_len < 20.0:
        du_c, dv_c, seg_len = 0.0, 1000.0, 1000.0
    tu, tv = du_c / seg_len, dv_c / seg_len
    sec_title = _format_section_title(name_raw, include_rebar=include_rebar)

    # Case 1: Axis-aligned mouse cut (within ~2 deg of horizontal or vertical on parent view) -> exact canonical cut!
    if abs(tu) >= 0.999 or abs(tv) >= 0.999:
        if abs(tu) >= 0.999:
            # Cut line runs along `u_parent`, so plane has constant `v_parent = 0.5*(v1+v2)`!
            c_axis = v_parent
            c_coord = 0.5 * (v1 + v2)
        else:
            # Cut line runs along `v_parent`, so plane has constant `u_parent = 0.5*(u1+u2)`!
            c_axis = u_parent
            c_coord = 0.5 * (u1 + u2)
        if c_axis == 1:
            vt_canon = "cross_section"
        elif c_axis == 0:
            vt_canon = "longitudinal_section"
        else:
            vt_canon = "horizontal_plan_section"
        vw = _slice_or_project_view(
            scene,
            vt_canon,
            station_ratio=0.50,
            slice_tol_mm=slice_tol_mm,
            cad_settings=cad_settings,
            include_rebar=include_rebar,
            cut_coord_override=c_coord,
            custom_title=sec_title,
        )
        vw["custom_cut_name"] = name_raw
        vw["is_custom_cut"] = True
        return vw

    # Case 2: True Oblique / Angled Mouse Cutting Plane at ANY angle in 3D!
    cfg = resolve_cad_2d_settings(cad_settings)
    p_mid_u, p_mid_v = 0.5 * (u1 + u2), 0.5 * (v1 + v2)
    xmin, xmax, ymin, ymax, zmin, zmax = scene["bbox"]
    pile_trunc_z = -4800.0 if zmin < -5500.0 else None

    p0_3d = [0.0, 0.0, 0.0]
    p0_3d[u_parent] = p_mid_u
    p0_3d[v_parent] = p_mid_v
    p0_3d[w_parent] = 0.5 * ([xmin, ymin, zmin][w_parent] + [xmax, ymax, zmax][w_parent])

    t_3d = [0.0, 0.0, 0.0]
    t_3d[u_parent] = tu
    t_3d[v_parent] = tv

    n_3d = [0.0, 0.0, 0.0]
    n_3d[u_parent] = look_dir * (-tv)
    n_3d[v_parent] = look_dir * tu

    w_3d = [0.0, 0.0, 0.0]
    w_3d[w_parent] = 1.0

    def _dot3(a: tuple[float, float, float] | list[float], b: list[float]) -> float:
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def _signed_dist(pt: tuple[float, float, float]) -> float:
        return (pt[0] - p0_3d[0]) * n_3d[0] + (pt[1] - p0_3d[1]) * n_3d[1] + (pt[2] - p0_3d[2]) * n_3d[2]

    def _proj_sw(pt: tuple[float, float, float]) -> tuple[float, float]:
        s = (pt[0] - p0_3d[0]) * t_3d[0] + (pt[1] - p0_3d[1]) * t_3d[1] + (pt[2] - p0_3d[2]) * t_3d[2]
        w_val = pt[w_parent]
        if pile_trunc_z is not None and w_parent == 2:
            w_val = max(pile_trunc_z, w_val)
        return (round(s, 1), round(w_val, 1))

    def _slice_box_3d(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> list[tuple[float, float]]:
        corners = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]
        ds = [_signed_dist(c) for c in corners]
        hits: list[tuple[float, float]] = []
        for i, j in edges:
            di, dj = ds[i], ds[j]
            if (di <= 1e-4 and dj >= -1e-4) or (dj <= 1e-4 and di >= -1e-4):
                if abs(dj - di) < 1e-7:
                    hits.append(_proj_sw(corners[i]))
                    hits.append(_proj_sw(corners[j]))
                else:
                    tt = max(0.0, min(1.0, -di / (dj - di)))
                    ca, cb = corners[i], corners[j]
                    hp = (ca[0] + tt * (cb[0] - ca[0]), ca[1] + tt * (cb[1] - ca[1]), ca[2] + tt * (cb[2] - ca[2]))
                    hits.append(_proj_sw(hp))
        uniq: list[tuple[float, float]] = []
        for h in hits:
            if not any(math.hypot(h[0] - q[0], h[1] - q[1]) < 2.0 for q in uniq):
                uniq.append(h)
        if len(uniq) < 3:
            return []
        cs = sum(q[0] for q in uniq) / len(uniq)
        cw = sum(q[1] for q in uniq) / len(uniq)
        uniq.sort(key=lambda q: math.atan2(q[1] - cw, q[0] - cs))
        return uniq

    conc_polys: list[dict[str, Any]] = []
    pt_ducts_2d: list[dict[str, Any]] = []
    pcc_rects_raw: list[tuple[float, float, float, float]] = []
    pile_hole_u: list[tuple[float, float]] = []
    break_lines_h: list[tuple[float, float, float]] = []
    break_lines_v: list[tuple[float, float, float]] = []

    is_vertical_plane = abs(n_3d[2]) < 1e-5
    for pr in scene["prisms"]:
        k = pr["kind"]
        is_void = bool(pr.get("void", False))
        lay = str(pr.get("layer") or ("CONC_VOID" if is_void else "CONC_CUT"))
        tag = str(pr.get("tag") or "")
        if k == "pt_duct_y":
            if is_vertical_plane and abs(n_3d[1]) > 0.05:
                cx_d = float(pr["cx"])
                y_hit = p0_3d[1] - (n_3d[0] / n_3d[1]) * (cx_d - p0_3d[0])
                if pr["y0"] - 5.0 <= y_hit <= pr["y1"] + 5.0:
                    y_sh = max(100.0, 0.5 * (pr["y1"] - pr["y0"]))
                    un = min(1.0, abs(y_hit - 0.5 * (pr["y0"] + pr["y1"])) / y_sh)
                    cz_d = pr["cz_mid"] + (un ** 2) * (pr["cz_end"] - pr["cz_mid"])
                    su, sw = _proj_sw((cx_d, y_hit, cz_d))
                    pt_ducts_2d.append({"kind": "circle", "u": su, "v": sw, "r": pr["r"]})
            continue
        if k == "box":
            poly2 = _slice_box_3d(pr["x0"], pr["x1"], pr["y0"], pr["y1"], pr["z0"], pr["z1"])
            if len(poly2) >= 3:
                if tag == "pcc" and w_parent == 2:
                    us = [q[0] for q in poly2]; vs = [q[1] for q in poly2]
                    pcc_rects_raw.append((min(us), max(us), min(vs), max(vs)))
                else:
                    conc_polys.append({"pts": poly2, "void": is_void, "is_cut": tag not in ("wc", "cb", "ped", "brg"), "layer": lay, "tag": tag})
        elif k == "extrude_y":
            if is_vertical_plane and abs(n_3d[1]) > 0.05:
                # Exact concave-preserving oblique slice of Y-extrusion!
                y0_p, y1_p = float(pr["y0"]), float(pr["y1"])
                if abs(n_3d[0]) > 1e-6:
                    xa = p0_3d[0] - (n_3d[1] / n_3d[0]) * (y0_p - p0_3d[1])
                    xb = p0_3d[0] - (n_3d[1] / n_3d[0]) * (y1_p - p0_3d[1])
                    clipped = _clip_poly_x_range(list(pr["poly_xz"]), min(xa, xb), max(xa, xb))
                else:
                    clipped = list(pr["poly_xz"]) if (y0_p - 5.0 <= p0_3d[1] <= y1_p + 5.0) else []
                if len(clipped) >= 3:
                    pts2 = []
                    for xx, zz in clipped:
                        yy = p0_3d[1] - (n_3d[0] / n_3d[1]) * (xx - p0_3d[0])
                        pts2.append(_proj_sw((xx, yy, zz)))
                    conc_polys.append({"pts": pts2, "void": is_void, "is_cut": tag not in ("wc",), "layer": lay, "tag": tag})
            else:
                bx0, bx1, by0, by1, bz0, bz1 = _prism_bbox(pr)
                poly2 = _slice_box_3d(bx0, bx1, by0, by1, bz0, bz1)
                if len(poly2) >= 3:
                    conc_polys.append({"pts": poly2, "void": is_void, "is_cut": tag not in ("wc",), "layer": lay, "tag": tag})
        elif k == "cyl_z":
            cx, cy, r = float(pr["cx"]), float(pr["cy"]), float(pr["r"])
            r_bot = float(pr.get("r_bot", r))
            is_plug = bool(pr.get("is_plug", False))
            z0_raw = float(pr["z0"])
            z0 = max(pile_trunc_z, z0_raw) if (pile_trunc_z is not None and w_parent == 2) else z0_raw
            z1 = float(pr["z1"])
            r_bot_eff = r_bot if abs(z0 - z0_raw) < 1e-3 else (r_bot + (r - r_bot) * max(0.0, min(1.0, (z0 - z0_raw) / max(1.0, z1 - z0_raw))))
            if is_vertical_plane:
                dist_c = abs((cx - p0_3d[0]) * n_3d[0] + (cy - p0_3d[1]) * n_3d[1])
                if dist_c < max(r, r_bot_eff) - 2.0:
                    hw_top = math.sqrt(max(0.0, r * r - dist_c * dist_c))
                    hw_bot = math.sqrt(max(0.0, r_bot_eff * r_bot_eff - dist_c * dist_c))
                    s_c = (cx - p0_3d[0]) * t_3d[0] + (cy - p0_3d[1]) * t_3d[1]
                    conc_polys.append({
                        "pts": [(round(s_c - hw_bot, 1), round(z0, 1)), (round(s_c + hw_bot, 1), round(z0, 1)), (round(s_c + hw_top, 1), round(z1, 1)), (round(s_c - hw_top, 1), round(z1, 1))],
                        "void": is_void, "is_cut": not is_plug, "layer": lay, "tag": tag,
                    })
                    if tag in ("pile", "well") and not is_void and z0_raw < -150.0 and z1 > -150.0:
                        pile_hole_u.append((round(s_c - max(hw_top, hw_bot), 1), round(s_c + max(hw_top, hw_bot), 1)))
                    if pile_trunc_z is not None and z0_raw < pile_trunc_z and tag == "pile":
                        break_lines_h.append((round(s_c - hw_bot, 1), round(s_c + hw_bot, 1), pile_trunc_z))
            elif abs(n_3d[2]) > 0.05:
                # Oblique ellipse cut across vertical cylinder / frustum!
                e_pts: list[tuple[float, float]] = []
                for step_i in range(48):
                    ang = 2.0 * PI * step_i / 48.0
                    px_c = cx + r * math.cos(ang)
                    py_c = cy + r * math.sin(ang)
                    pz_c = p0_3d[2] - ((px_c - p0_3d[0]) * n_3d[0] + (py_c - p0_3d[1]) * n_3d[1]) / n_3d[2]
                    if z0 - 2.0 <= pz_c <= z1 + 2.0:
                        if abs(r_bot - r) > 1.0:
                            tf = max(0.0, min(1.0, (pz_c - z0_raw) / max(1.0, z1 - z0_raw)))
                            r_loc = r_bot + tf * (r - r_bot)
                            px_c = cx + r_loc * math.cos(ang)
                            py_c = cy + r_loc * math.sin(ang)
                        e_pts.append(_proj_sw((px_c, py_c, pz_c)))
                if len(e_pts) >= 3:
                    conc_polys.append({"pts": e_pts, "void": is_void, "is_cut": not is_plug, "layer": lay, "tag": tag})
        else:
            bx0, bx1, by0, by1, bz0, bz1 = _prism_bbox(pr)
            poly2 = _slice_box_3d(bx0, bx1, by0, by1, bz0, bz1)
            if len(poly2) >= 3:
                conc_polys.append({"pts": poly2, "void": is_void, "is_cut": True, "layer": lay, "tag": tag})

    pcc_rects: list[tuple[float, float, float, float]] = []
    for u0_p, u1_p, v0_p, v1_p in pcc_rects_raw:
        if pile_hole_u and w_parent == 2:
            for su0, su1 in _subtract_intervals_1d(u0_p, u1_p, pile_hole_u):
                pcc_rects.append((su0, su1, v0_p, v1_p))
        else:
            pcc_rects.append((u0_p, u1_p, v0_p, v1_p))

    cut_dots: list[dict[str, Any]] = []
    inplane_bars: list[dict[str, Any]] = []
    callouts_anchor: dict[str, dict[str, Any]] = {}

    if include_rebar:
        for grp in scene["bar_groups"]:
            mark = grp["mark"]
            role = grp["role"]
            dia = float(grp["dia_mm"])
            d2d = grp.get("drafting_2d") if isinstance(grp.get("drafting_2d"), dict) else {}
            c_role = str(d2d.get("color_role") or "")
            shape_tag = str(d2d.get("shape_tag") or "")
            seen_dots: set[tuple[int, int]] = set()
            inplane_cands: list[tuple[float, list[tuple[float, float]]]] = []
            is_helix_grp = _is_helix_group(grp, d2d)
            for poly in grp["polylines_3d"]:
                if len(poly) < 2:
                    continue
                # Fix #45 (Oblique Horizontal/Tilted Cuts): detect helical spiral crossing the plane & extract exact circular/elliptical ring!
                if is_helix_grp and len(poly) >= 12:
                    dists_h = [_signed_dist(pt) for pt in poly]
                    d_min_h, d_max_h = min(dists_h), max(dists_h)
                    d_span_h = d_max_h - d_min_h
                    if d_span_h > 45.0 and abs(dists_h[-1] - dists_h[0]) >= 0.45 * d_span_h and (d_min_h - slice_tol_mm <= 0.0 <= d_max_h + slice_tol_mm):
                        c_idx = min(range(len(poly)), key=lambda idx_h: abs(dists_h[idx_h]))
                        win = min(len(poly), 28)
                        i0 = max(0, c_idx - win // 2)
                        i1 = min(len(poly) - 1, i0 + win)
                        sub_h = poly[i0:i1 + 1]
                        if len(sub_h) >= 6:
                            if abs(n_3d[2]) > 0.05:
                                cx_h = sum(q[0] for q in sub_h) / len(sub_h)
                                cy_h = sum(q[1] for q in sub_h) / len(sub_h)
                                r_h = sum(math.hypot(q[0] - cx_h, q[1] - cy_h) for q in sub_h) / len(sub_h)
                                if r_h >= 35.0:
                                    ring_pts = []
                                    for st_i in range(49):
                                        ang = 2.0 * PI * st_i / 48.0
                                        px_h = cx_h + r_h * math.cos(ang)
                                        py_h = cy_h + r_h * math.sin(ang)
                                        pz_h = p0_3d[2] - ((px_h - p0_3d[0]) * n_3d[0] + (py_h - p0_3d[1]) * n_3d[1]) / n_3d[2]
                                        ring_pts.append(_proj_sw((px_h, py_h, pz_h)))
                                    inplane_cands.append((0.0, ring_pts))
                                    continue
                            else:
                                sw_pts = [_proj_sw(q) for q in sub_h]
                                cu_h = sum(q[0] for q in sw_pts) / len(sw_pts)
                                cv_h = sum(q[1] for q in sw_pts) / len(sw_pts)
                                r_h = sum(math.hypot(q[0] - cu_h, q[1] - cv_h) for q in sw_pts) / len(sw_pts)
                                if r_h >= 35.0:
                                    ring_pts = [(round(cu_h + r_h * math.cos(2.0 * PI * st_i / 48.0), 1), round(cv_h + r_h * math.sin(2.0 * PI * st_i / 48.0), 1)) for st_i in range(49)]
                                    inplane_cands.append((0.0, ring_pts))
                                    continue
                pierced = False
                for k in range(len(poly) - 1):
                    p0, p1 = poly[k], poly[k + 1]
                    d0, d1 = _signed_dist(p0), _signed_dist(p1)
                    seg_l = math.sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 + (p1[2] - p0[2]) ** 2)
                    if seg_l < 1e-3:
                        continue
                    if (abs(d1 - d0) / seg_l) > 0.22 and ((d0 <= 0.0 <= d1) or (d1 <= 0.0 <= d0)):
                        tt = -d0 / (d1 - d0) if abs(d1 - d0) > 1e-9 else 0.5
                        hit = (p0[0] + tt * (p1[0] - p0[0]), p0[1] + tt * (p1[1] - p0[1]), p0[2] + tt * (p1[2] - p0[2]))
                        if pile_trunc_z is not None and w_parent == 2 and hit[2] < pile_trunc_z - 1.0:
                            continue
                        su, sw = _proj_sw(hit)
                        key = (int(round(su / 5.0)), int(round(sw / 5.0)))
                        if key not in seen_dots:
                            seen_dots.add(key)
                            cut_dots.append({"u": su, "v": sw, "dia_mm": dia, "duct_dia_mm": int(grp.get("duct_dia_mm") or 0), "mark": mark, "role": role, "color_role": c_role})
                            if mark not in callouts_anchor or su > callouts_anchor[mark]["u"]:
                                callouts_anchor[mark] = {"u": su, "v": sw, "grp": grp, "kind": "dot", "shape_tag": shape_tag}
                        pierced = True
                if not pierced:
                    dists = [_signed_dist(pt) for pt in poly]
                    d_mid = 0.5 * (min(dists) + max(dists))
                    d_sp = max(dists) - min(dists)
                    if abs(d_mid) <= slice_tol_mm and d_sp <= max(320.0, slice_tol_mm * 1.4):
                        clipped_runs = _clip_poly_3d_halfspace(poly, 2, pile_trunc_z) if (pile_trunc_z is not None and w_parent == 2) else [poly]
                        for r3 in clipped_runs:
                            pts2 = [_proj_sw(pt) for pt in r3]
                            if len(pts2) >= 2:
                                inplane_cands.append((abs(d_mid), pts2))
            if inplane_cands:
                min_d = min(x[0] for x in inplane_cands)
                for dc_i, pts2 in inplane_cands:
                    if dc_i <= min_d + 45.0:
                        inplane_bars.append({"pts": pts2, "dia_mm": dia, "mark": mark, "role": role, "color_role": c_role})
                        rpt = max(pts2, key=lambda q: q[0])
                        if mark not in callouts_anchor or rpt[0] > callouts_anchor[mark]["u"]:
                            callouts_anchor[mark] = {"u": rpt[0], "v": rpt[1], "grp": grp, "kind": "line", "shape_tag": shape_tag}

    all_u = [pt[0] for cp in conc_polys for pt in cp["pts"]] + [d["u"] for d in cut_dots]
    all_v = [pt[1] for cp in conc_polys for pt in cp["pts"]] + [d["v"] for d in cut_dots]
    for rp in pcc_rects:
        all_u.extend([rp[0], rp[1]]); all_v.extend([rp[2], rp[3]])
    umin, umax, vmin, vmax = (min(all_u), max(all_u), min(all_v), max(all_v)) if (all_u and all_v) else (-2000.0, 2000.0, 0.0, 2000.0)

    return {
        "view_type": "custom_section",
        "title": sec_title,
        "custom_cut_name": name_raw,
        "is_custom_cut": True,
        "include_rebar": include_rebar,
        "is_section": True,
        "u_i": -1,  # Oblique cut coordinate `s`
        "v_i": w_parent,
        "c_ax": -1,
        "cut_coord_mm": 0.0,
        "station_ratio": 0.5,
        "concrete_polys": conc_polys,
        "pt_ducts_2d": pt_ducts_2d,
        "pcc_rects": pcc_rects,
        "break_lines_h": break_lines_h,
        "break_lines_v": break_lines_v,
        "cut_dots": cut_dots,
        "inplane_bars": inplane_bars,
        "zone_ranges": [],
        "callouts": list(callouts_anchor.values()),
        "pile_trunc_z": pile_trunc_z,
        "snapped_pile_cl": False,
        "bbox_2d": (umin, umax, vmin, vmax),
    }


def _slice_or_project_view(
    scene: dict[str, Any],
    view_type: str,
    station_ratio: float = 0.50,
    slice_tol_mm: float = 260.0,
    cad_settings: dict[str, Any] | None = None,
    include_rebar: bool = True,
    cut_coord_override: float | None = None,
    custom_title: str | None = None,
) -> dict[str, Any]:
    """Produce crisp consultant-grade 2D CAD primitives using template `drafting_2d` metadata, K-94 CAD settings & K-95 Concrete/Rebar toggle."""
    cfg = resolve_cad_2d_settings(cad_settings)
    use_d2d = bool(cfg.get("use_template_drafting_2d", True))
    stirrup_elev_mode = str(cfg.get("stirrup_elev_mode") or "sp34_representative").lower()
    d2d_vkey = (
        "cross_section" if view_type in ("cross_section", "side_view")
        else ("plan" if view_type in ("plan", "horizontal_plan_section") else "elevation")
    )
    xmin, xmax, ymin, ymax, zmin, zmax = scene["bbox"]
    ratio = max(0.02, min(0.98, float(station_ratio)))

    # Truncate deep bored piles cleanly at -4800 mm with a zig-zag break-line so elevations remain well-proportioned!
    pile_trunc_z = -4800.0 if zmin < -5500.0 else None

    # For super+pier elevation junction, crop long span symmetrically at +/-5500 mm from C/L PIER with break-lines!
    junc_half_y = 5800.0 if (scene.get("is_super_pier_junc") and view_type in ("elevation", "longitudinal_section") and (ymax - ymin) > 13000.0) else None

    # Fix #49: Auto-snap default `station_ratio == 0.50` to nearest pile row C/L when even pile rows leave Y=0 or X=0 empty!
    snapped_pile_cl = False
    pile_prisms_scene = [pr for pr in scene["prisms"] if pr.get("kind") == "cyl_z" and pr.get("tag") == "pile"]

    if view_type == "cross_section":
        is_sec, c_ax, u_i, v_i = True, 1, 0, 2
        c_val = float(cut_coord_override) if cut_coord_override is not None else (ymin + ratio * (ymax - ymin))
        if cut_coord_override is None and abs(ratio - 0.50) < 0.015 and pile_prisms_scene:
            if all(abs(c_val - float(pr["cy"])) >= float(pr["r"]) - 5.0 for pr in pile_prisms_scene):
                uniq_pys = sorted({round(float(pr["cy"]), 1) for pr in pile_prisms_scene})
                c_val = min(uniq_pys, key=lambda py_c: (abs(py_c - c_val), py_c))
                snapped_pile_cl = True
        v_title = custom_title or (
            (f"CROSS-SECTION A-A @ PILE ROW C/L (Y = {c_val:.0f} mm)" if snapped_pile_cl else f"CROSS-SECTION A-A @ {ratio:.2f} L (Y = {c_val:.0f} mm)")
            if include_rebar
            else (f"CONCRETE CROSS-SECTION A-A @ PILE ROW C/L (Y = {c_val:.0f} mm)" if snapped_pile_cl else f"CONCRETE CROSS-SECTION A-A @ {ratio:.2f} L (Y = {c_val:.0f} mm)")
        )
    elif view_type == "longitudinal_section":
        is_sec, c_ax, u_i, v_i = True, 0, 1, 2
        c_val = float(cut_coord_override) if cut_coord_override is not None else (xmin + ratio * (xmax - xmin))
        if cut_coord_override is None and abs(ratio - 0.50) < 0.015 and pile_prisms_scene:
            if all(abs(c_val - float(pr["cx"])) >= float(pr["r"]) - 5.0 for pr in pile_prisms_scene):
                uniq_pxs = sorted({round(float(pr["cx"]), 1) for pr in pile_prisms_scene})
                c_val = min(uniq_pxs, key=lambda px_c: (abs(px_c - c_val), px_c))
                snapped_pile_cl = True
        v_title = custom_title or (
            (f"LONGITUDINAL SECTION B-B @ PILE ROW C/L (X = {c_val:.0f} mm)" if snapped_pile_cl else f"LONGITUDINAL SECTION B-B @ {ratio:.2f} W (X = {c_val:.0f} mm)")
            if include_rebar
            else (f"CONCRETE LONGITUDINAL SECTION B-B @ PILE ROW C/L (X = {c_val:.0f} mm)" if snapped_pile_cl else f"CONCRETE LONGITUDINAL SECTION B-B @ {ratio:.2f} W (X = {c_val:.0f} mm)")
        )
    elif view_type == "horizontal_plan_section":
        # Standard bridge CAD: orient long bridge span horizontally (u=Y, v=X) so plans align cleanly below elevation!
        long_span_horiz = (ymax - ymin) > 1.35 * max(1.0, xmax - xmin)
        is_sec, c_ax, u_i, v_i = True, 2, (1 if long_span_horiz else 0), (0 if long_span_horiz else 1)
        eff_zmin = max(zmin, pile_trunc_z) if pile_trunc_z else zmin
        c_val = float(cut_coord_override) if cut_coord_override is not None else (eff_zmin + ratio * (zmax - eff_zmin))
        v_title = custom_title or (
            f"HORIZONTAL SECTIONAL PLAN @ {ratio:.2f} H (Z = {c_val:.0f} mm)"
            if include_rebar
            else f"CONCRETE HORIZONTAL SECTIONAL PLAN @ {ratio:.2f} H (Z = {c_val:.0f} mm)"
        )
    elif view_type == "elevation":
        is_sec, c_ax, u_i, v_i = False, 0, 1, 2
        c_val = 0.5 * (xmin + xmax)
        v_title = custom_title or (
            "LONGITUDINAL ELEVATION & REINFORCEMENT ARRANGEMENT"
            if include_rebar
            else "GENERAL ARRANGEMENT — LONGITUDINAL ELEVATION"
        )
    elif view_type == "plan":
        long_span_horiz = (ymax - ymin) > 1.35 * max(1.0, xmax - xmin)
        is_sec, c_ax, u_i, v_i = False, 2, (1 if long_span_horiz else 0), (0 if long_span_horiz else 1)
        c_val = 0.5 * (zmin + zmax)
        v_title = custom_title or (
            "STRUCTURAL PLAN & REINFORCEMENT LAYOUT"
            if include_rebar
            else "GENERAL ARRANGEMENT — STRUCTURAL TOP PLAN"
        )
    else:  # side_view
        is_sec, c_ax, u_i, v_i = False, 1, 0, 2
        c_val = 0.5 * (ymin + ymax)
        v_title = custom_title or (
            "TRANSVERSE / END ELEVATION VIEW"
            if include_rebar
            else "GENERAL ARRANGEMENT — TRANSVERSE / END VIEW"
        )

    def _clip_z(z: float) -> float:
        return max(pile_trunc_z, z) if (pile_trunc_z is not None and v_i == 2) else z

    def _clip_y(y: float) -> float:
        if junc_half_y is not None and u_i == 1:
            return max(-junc_half_y, min(junc_half_y, y))
        return y

    conc_polys: list[dict[str, Any]] = []
    pt_ducts_2d: list[dict[str, Any]] = []
    break_lines_h: list[tuple[float, float, float]] = []
    break_lines_v: list[tuple[float, float, float]] = []
    raw_pcc_rects: list[tuple[float, float, float, float]] = []

    for pr in scene["prisms"]:
        k = pr["kind"]
        is_void = bool(pr.get("void", False))
        lay = str(pr.get("layer") or ("CONC_VOID" if is_void else ("CONC_CUT" if is_sec else "CONC_OUTLINE")))
        tag = str(pr.get("tag") or "")
        bx0, bx1, by0, by1, bz0, bz1 = _prism_bbox(pr)
        b_lo = [bx0, by0, bz0][c_ax]
        b_hi = [bx1, by1, bz1][c_ax]
        if is_sec and not (b_lo - 5.0 <= c_val <= b_hi + 5.0):
            continue

        if k == "pt_duct_y":
            if u_i == 0 and v_i == 2:
                # Parabolic height at cut y = c_val!
                y_span_h = max(100.0, 0.5 * (pr["y1"] - pr["y0"]))
                u_norm = min(1.0, abs(c_val - 0.5 * (pr["y0"] + pr["y1"])) / y_span_h)
                cz_at_cut = pr["cz_mid"] + (u_norm ** 2) * (pr["cz_end"] - pr["cz_mid"])
                pt_ducts_2d.append({"kind": "circle", "u": pr["cx"], "v": cz_at_cut, "r": pr["r"]})
            elif u_i == 1 and v_i == 2:
                # Full parabolic curve in elevation (or twin end-anchor sweep on pier junction!)
                y0_d, y1_d = _clip_y(pr["y0"]), _clip_y(pr["y1"])
                if junc_half_y is not None:
                    # Two abutting span ends rising smoothly toward anchorage blocks on each side of the 50mm expansion joint!
                    for side_s in (-1.0, 1.0):
                        ya_s = -junc_half_y if side_s < 0 else 60.0
                        yb_s = -60.0 if side_s < 0 else junc_half_y
                        pts_par = []
                        for step_k in range(15):
                            yy = ya_s + step_k * (yb_s - ya_s) / 14.0
                            # Rising from mid-tendon level at outer cut toward anchor level near pier end
                            dist_end = abs(yy) / junc_half_y
                            un = max(0.0, 1.0 - dist_end)
                            zz = pr["cz_mid"] + (un ** 1.6) * (pr["cz_end"] - pr["cz_mid"])
                            pts_par.append((yy, zz))
                        pt_ducts_2d.append({"kind": "poly", "pts": pts_par})
                else:
                    ym_d = 0.5 * (pr["y0"] + pr["y1"])
                    hy_d = max(100.0, 0.5 * (pr["y1"] - pr["y0"]))
                    pts_par = []
                    for step_k in range(25):
                        yy = y0_d + step_k * (y1_d - y0_d) / 24.0
                        un = min(1.0, abs(yy - ym_d) / hy_d)
                        zz = pr["cz_mid"] + (un ** 2) * (pr["cz_end"] - pr["cz_mid"])
                        pts_par.append((yy, zz))
                    pt_ducts_2d.append({"kind": "poly", "pts": pts_par})
            continue

        if k == "box":
            if tag == "pcc" and v_i == 2:
                u0, u1 = [bx0, _clip_y(by0), bz0][u_i], [bx1, _clip_y(by1), bz1][u_i]
                raw_pcc_rects.append((u0, u1, bz0, bz1))
                continue
            u0, u1 = [bx0, _clip_y(by0), bz0][u_i], [bx1, _clip_y(by1), bz1][u_i]
            v0, v1 = [bx0, by0, _clip_z(bz0)][v_i], [bx1, by1, _clip_z(bz1)][v_i]
            conc_polys.append({"pts": [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], "void": is_void, "is_cut": is_sec and tag not in ("wc", "cb", "ped", "brg"), "layer": lay, "tag": tag})
        elif k == "cyl_z":
            cx, cy, r = float(pr["cx"]), float(pr["cy"]), float(pr["r"])
            r_bot = float(pr.get("r_bot", r))
            is_plug = bool(pr.get("is_plug", False))
            z0_raw, z1_raw = float(pr["z0"]), float(pr["z1"])
            z0, z1 = _clip_z(z0_raw), _clip_z(z1_raw)
            r_bot_eff = r_bot if abs(z0 - z0_raw) < 1e-3 else (r_bot + (r - r_bot) * max(0.0, min(1.0, (z0 - z0_raw) / max(1.0, z1_raw - z0_raw))))
            if {u_i, v_i} == {0, 1}:
                cu, cv = (cx, cy) if u_i == 0 else (cy, cx)
                if is_sec and abs(r_bot - r) > 1.0:
                    tf_z = max(0.0, min(1.0, (c_val - z0_raw) / max(1.0, z1_raw - z0_raw)))
                    r_use = r_bot + tf_z * (r - r_bot)
                else:
                    r_use = r
                pts = [(cu + r_use * math.cos(2 * PI * i / 48), cv + r_use * math.sin(2 * PI * i / 48)) for i in range(48)]
                conc_polys.append({"pts": pts, "void": is_void, "is_cut": is_sec and not is_plug, "circle": (cu, cv, r_use), "layer": lay, "tag": tag})
            else:
                c_perp = cy if c_ax == 1 else cx
                u_ctr = cx if u_i == 0 else cy
                if is_sec:
                    dist = abs(c_val - c_perp)
                    if dist >= max(r, r_bot_eff) - 2.0:
                        continue
                    hw_top = math.sqrt(max(0.0, r * r - dist * dist))
                    hw_bot = math.sqrt(max(0.0, r_bot_eff * r_bot_eff - dist * dist))
                else:
                    hw_top = r
                    hw_bot = r_bot_eff
                conc_polys.append({"pts": [(u_ctr - hw_bot, z0), (u_ctr + hw_bot, z0), (u_ctr + hw_top, z1), (u_ctr - hw_top, z1)], "void": is_void, "is_cut": is_sec and not is_plug, "layer": lay, "tag": tag})
                if pile_trunc_z is not None and z0_raw < pile_trunc_z and tag == "pile":
                    break_lines_h.append((u_ctr - hw_bot, u_ctr + hw_bot, pile_trunc_z))
        elif k == "extrude_y":
            if u_i == 0 and v_i == 2:
                conc_polys.append({"pts": list(pr["poly_xz"]), "void": is_void, "is_cut": is_sec and tag not in ("wc",), "layer": lay, "tag": tag})
            else:
                u0, u1 = [bx0, _clip_y(by0), bz0][u_i], [bx1, _clip_y(by1), bz1][u_i]
                v0, v1 = [bx0, by0, _clip_z(bz0)][v_i], [bx1, by1, _clip_z(bz1)][v_i]
                if junc_half_y is not None and u_i == 1 and tag in ("deck", "web", "box", "wc", "cb") and u0 < -35.0 and u1 > 35.0:
                    # Crisp 50mm Expansion Joint splitting Left Span & Right Span directly above C/L PIER!
                    conc_polys.append({"pts": [(u0, v0), (-25.0, v0), (-25.0, v1), (u0, v1)], "void": is_void, "is_cut": False, "layer": lay, "tag": tag})
                    conc_polys.append({"pts": [(25.0, v0), (u1, v0), (u1, v1), (25.0, v1)], "void": is_void, "is_cut": False, "layer": lay, "tag": tag})
                else:
                    conc_polys.append({"pts": [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], "void": is_void, "is_cut": False, "layer": lay, "tag": tag})
                if junc_half_y is not None and u_i == 1 and tag in ("deck", "web", "box"):
                    break_lines_v.append((-junc_half_y, v0, v1))
                    break_lines_v.append((+junc_half_y, v0, v1))
        elif k == "extrude_x":
            if u_i == 1 and v_i == 2:
                conc_polys.append({"pts": list(pr["poly_yz"]), "void": is_void, "is_cut": is_sec and tag not in ("wc",), "layer": lay, "tag": tag})
            else:
                u0, u1 = [bx0, _clip_y(by0), bz0][u_i], [bx1, _clip_y(by1), bz1][u_i]
                v0, v1 = [bx0, by0, _clip_z(bz0)][v_i], [bx1, by1, _clip_z(bz1)][v_i]
                conc_polys.append({"pts": [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], "void": is_void, "is_cut": is_sec, "layer": lay, "tag": tag})
        else:
            u0, u1 = [bx0, _clip_y(by0), bz0][u_i], [bx1, _clip_y(by1), bz1][u_i]
            v0, v1 = [bx0, by0, _clip_z(bz0)][v_i], [bx1, by1, _clip_z(bz1)][v_i]
            conc_polys.append({"pts": [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], "void": is_void, "is_cut": is_sec, "layer": lay, "tag": tag})

    # Fix #49: Break PCC levelling bed around every intersecting pile/well shaft so PCC NEVER cuts through piles!
    pcc_rects: list[tuple[float, float, float, float]] = []
    for u0_p, u1_p, v0_p, v1_p in raw_pcc_rects:
        holes_pcc: list[tuple[float, float]] = []
        for cp in conc_polys:
            if cp.get("tag") not in ("pile", "well"):
                continue
            cpts = cp.get("pts") or []
            if len(cpts) < 3:
                continue
            cv_lo = min(q[1] for q in cpts)
            cv_hi = max(q[1] for q in cpts)
            if cv_lo <= v1_p + 10.0 and cv_hi >= v0_p - 10.0:
                holes_pcc.append((min(q[0] for q in cpts), max(q[0] for q in cpts)))
        if holes_pcc:
            for su0, su1 in _subtract_intervals_1d(u0_p, u1_p, holes_pcc, min_w=25.0):
                pcc_rects.append((su0, su1, v0_p, v1_p))
        else:
            pcc_rects.append((u0_p, u1_p, v0_p, v1_p))

    # Smart Rebar Slicing & Clean Zero-Blob Elevation Detailing! (Skipped cleanly when `include_rebar=False` Concrete/GAD mode)
    cut_dots: list[dict[str, Any]] = []
    inplane_bars: list[dict[str, Any]] = []
    zone_ranges: list[dict[str, Any]] = []
    callouts_anchor: dict[str, dict[str, Any]] = {}

    for grp in (scene["bar_groups"] if include_rebar else []):
        mark = grp["mark"]
        role = grp["role"]
        dia = float(grp["dia_mm"])
        polys_3d = grp["polylines_3d"]
        if not polys_3d:
            continue

        d2d = grp.get("drafting_2d") if isinstance(grp.get("drafting_2d"), dict) else {}
        d2d_v = ((d2d.get("views") or {}).get(d2d_vkey) or {}) if use_d2d else {}
        d2d_repr = str(d2d_v.get("repr") or "").lower()
        c_role = str(d2d.get("color_role") or "")
        shape_tag = str(d2d_v.get("shape_label") or d2d.get("shape_tag") or "")
        show_co = d2d_v.get("show_callout", d2d.get("show_callout", True)) is not False
        if use_d2d and d2d_repr == "hidden":
            continue

        if is_sec:
            # --- SECTION CUT MODE: Template-aware piercing dots + SINGLE clean closest in-plane bar + Helical Ring Extraction (#45)! ---
            seen_dots: set[tuple[int, int]] = set()
            inplane_candidates: list[tuple[float, list[tuple[float, float]]]] = []
            duct_d_mm = int(grp.get("duct_dia_mm") or 0)
            is_helix_grp = _is_helix_group(grp, d2d)

            def _scan_section_polys(ignore_d2d_filter: bool = False) -> None:
                for poly in polys_3d:
                    if len(poly) < 2:
                        continue
                    # Fix #45: Extract complete 360-deg circular confinement ring for helical pile/column spirals in horizontal plan cuts!
                    if is_helix_grp and len(poly) >= 12:
                        c_vals_h = [float(pt[c_ax]) for pt in poly]
                        c_min_h, c_max_h = min(c_vals_h), max(c_vals_h)
                        c_span_h = c_max_h - c_min_h
                        if (
                            c_span_h > 45.0
                            and abs(c_vals_h[-1] - c_vals_h[0]) >= 0.45 * c_span_h
                            and (c_min_h - max(slice_tol_mm, 200.0) <= c_val <= c_max_h + max(slice_tol_mm, 200.0))
                        ):
                            c_idx = min(range(len(poly)), key=lambda idx_h: abs(c_vals_h[idx_h] - c_val))
                            win = min(len(poly), 28)
                            i0 = max(0, c_idx - win // 2)
                            i1 = min(len(poly) - 1, i0 + win)
                            near_pts = [(float(poly[k][u_i]), float(poly[k][v_i])) for k in range(i0, i1 + 1)]
                            if len(near_pts) >= 6:
                                cu_h = sum(q[0] for q in near_pts) / len(near_pts)
                                cv_h = sum(q[1] for q in near_pts) / len(near_pts)
                                avg_r = sum(math.hypot(q[0] - cu_h, q[1] - cv_h) for q in near_pts) / len(near_pts)
                                if avg_r >= 35.0:
                                    ring_pts = [
                                        (round(cu_h + avg_r * math.cos(2.0 * PI * st_i / 48.0), 1), round(cv_h + avg_r * math.sin(2.0 * PI * st_i / 48.0), 1))
                                        for st_i in range(49)
                                    ]
                                    inplane_candidates.append((0.0, ring_pts))
                                    continue

                    # Check for bent U/L mat bars whose main horizontal run lies in-plane (ignoring 340-420mm vertical hooks!)
                    c_vals_p = [float(pt[c_ax]) for pt in poly]
                    c_span_p = max(c_vals_p) - min(c_vals_p)
                    if c_span_p > 45.0 and (ignore_d2d_filter or not (use_d2d and d2d_repr == "dot")):
                        inpl_r = _extract_inplane_run_3d(poly, c_ax, u_i, v_i, tol_c=15.0)
                        if inpl_r is not None:
                            run_len, run_c, run_pts = inpl_r
                            if run_len >= max(250.0, 2.0 * c_span_p) and abs(run_c - c_val) <= max(slice_tol_mm, 320.0):
                                inplane_candidates.append((abs(run_c - c_val), run_pts))
                                continue

                    pierced = False
                    if ignore_d2d_filter or not (use_d2d and d2d_repr == "profile"):
                        for k in range(len(poly) - 1):
                            p0, p1 = poly[k], poly[k + 1]
                            c0, c1 = p0[c_ax], p1[c_ax]
                            dc = c1 - c0
                            seg_len = math.sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 + (p1[2] - p0[2]) ** 2)
                            if seg_len < 1e-3:
                                continue
                            if (abs(dc) / seg_len) > 0.25 and ((c0 <= c_val <= c1) or (c1 <= c_val <= c0)):
                                t = (c_val - c0) / dc
                                pz_hit = p0[2] + t * (p1[2] - p0[2])
                                if pile_trunc_z is not None and v_i == 2 and pz_hit < pile_trunc_z - 1.0:
                                    continue
                                pu = _clip_y(p0[u_i] + t * (p1[u_i] - p0[u_i])) if u_i == 1 else (p0[u_i] + t * (p1[u_i] - p0[u_i]))
                                pv = _clip_z(p0[v_i] + t * (p1[v_i] - p0[v_i]))
                                key = (int(round(pu / 5.0)), int(round(pv / 5.0)))
                                if key not in seen_dots:
                                    seen_dots.add(key)
                                    cut_dots.append({"u": round(pu, 1), "v": round(pv, 1), "dia_mm": dia, "duct_dia_mm": duct_d_mm, "mark": mark, "role": role, "color_role": c_role})
                                    if show_co and (mark not in callouts_anchor or pu > callouts_anchor[mark]["u"]):
                                        callouts_anchor[mark] = {"u": pu, "v": pv, "grp": grp, "kind": "dot", "shape_tag": shape_tag}
                                pierced = True
                    if not pierced and (ignore_d2d_filter or not (use_d2d and d2d_repr == "dot")):
                        c_mid = 0.5 * (min(c_vals_p) + max(c_vals_p))
                        dist_c = abs(c_mid - c_val)
                        if dist_c <= slice_tol_mm and c_span_p <= max(320.0, slice_tol_mm * 1.4):
                            for pts_2d in _clip_poly_3d_for_view(poly, pile_trunc_z, junc_half_y, u_i, v_i):
                                inplane_candidates.append((dist_c, pts_2d))

            _scan_section_polys(ignore_d2d_filter=False)
            if not seen_dots and not inplane_candidates and use_d2d and d2d_repr in ("dot", "profile"):
                # Safety net (K-99): never lose a bar or its Bar Mark if template view axis differs from slice cut!
                _scan_section_polys(ignore_d2d_filter=True)

            # Also extract IS:2502 section-cut bar array paths from collinear piercing dots (slabs, mats, pier walls, abutments)!
            if role != "pt_tendon":
                mk_dots = [d for d in cut_dots if d.get("mark") == mark]
                if len(mk_dots) >= 4:
                    du_min, du_max = min(d["u"] for d in mk_dots), max(d["u"] for d in mk_dots)
                    dv_min, dv_max = min(d["v"] for d in mk_dots), max(d["v"] for d in mk_dots)
                    sp_du, sp_dv = du_max - du_min, dv_max - dv_min
                    if sp_du >= 450.0 and sp_du >= 1.4 * max(1.0, sp_dv):
                        u_sorted = sorted(d["u"] for d in mk_dots)
                        zone_ranges.append({
                            "horiz": True,
                            "u0": du_min, "u1": du_max, "v0": dv_min, "v1": dv_max,
                            "u_rep": u_sorted[len(u_sorted) // 2], "v_rep": 0.5 * (dv_min + dv_max),
                            "label": f"[{mark}] T{int(dia)} {grp['gap_label']} (N={grp['count']})",
                        })
                    elif sp_dv >= 450.0 and sp_dv >= 1.4 * max(1.0, sp_du):
                        v_sorted = sorted(d["v"] for d in mk_dots)
                        zone_ranges.append({
                            "horiz": False,
                            "u0": du_min, "u1": du_max, "v0": dv_min, "v1": dv_max,
                            "u_rep": 0.5 * (du_min + du_max), "v_rep": v_sorted[len(v_sorted) // 2],
                            "label": f"[{mark}] T{int(dia)} {grp['gap_label']} (N={grp['count']})",
                        })

            # Pick ONLY the single closest slice layer (within +45mm of closest distance) so multi-girder stirrups ALL show cleanly!
            if inplane_candidates:
                min_d = min(x[0] for x in inplane_candidates)
                seen_inpl: set[tuple[int, int, int, int]] = set()
                for dc_i, pts_2d in inplane_candidates:
                    if dc_i <= min_d + 45.0:
                        sig = (int(pts_2d[0][0] // 15), int(pts_2d[0][1] // 15), int(pts_2d[-1][0] // 15), int(pts_2d[-1][1] // 15))
                        if sig not in seen_inpl:
                            seen_inpl.add(sig)
                            inplane_bars.append({"pts": pts_2d, "dia_mm": dia, "mark": mark, "role": role, "color_role": c_role})
                            rpt = max(pts_2d, key=lambda q: q[0])
                            if show_co and (mark not in callouts_anchor or rpt[0] > callouts_anchor[mark]["u"]):
                                callouts_anchor[mark] = {"u": rpt[0], "v": rpt[1], "grp": grp, "kind": "line", "shape_tag": shape_tag}
        else:
            # --- FULL ORTHOGRAPHIC ELEVATION / PLAN MODE: Linearly clip 3D segments against `pile_trunc_z` (#44)! ---
            proj_bars: list[list[tuple[float, float]]] = []
            seen_sig: set[tuple[int, int, int, int]] = set()
            for poly in polys_3d:
                if len(poly) < 2:
                    continue
                for pts_2d in _clip_poly_3d_for_view(poly, pile_trunc_z, junc_half_y, u_i, v_i):
                    if len(pts_2d) < 2:
                        continue
                    sig = (int(pts_2d[0][0] // 22), int(pts_2d[0][1] // 22), int(pts_2d[-1][0] // 22), int(pts_2d[-1][1] // 22))
                    if sig not in seen_sig:
                        seen_sig.add(sig)
                        proj_bars.append(pts_2d)

            if not proj_bars:
                continue

            # Template-driven `zone_range` OR dense transverse stirrup array handling
            is_dense_array = (
                (use_d2d and d2d_repr == "zone_range" and len(proj_bars) > 6)
                or ((role in ("tie", "diamond_tie", "deck_tr", "link", "haunch")) and (len(proj_bars) > 10))
            )
            if is_dense_array:
                u_centers = [0.5 * (min(p[0] for p in b) + max(p[0] for p in b)) for b in proj_bars]
                v_centers = [0.5 * (min(p[1] for p in b) + max(p[1] for p in b)) for b in proj_bars]
                spread_u = max(u_centers) - min(u_centers)
                spread_v = max(v_centers) - min(v_centers)
                horiz_spread = spread_u >= spread_v

                paired = sorted(zip(u_centers if horiz_spread else v_centers, proj_bars), key=lambda x: x[0])
                n_tot = len(paired)
                if stirrup_elev_mode == "all_stirrups":
                    step_st = max(1, n_tot // 40)
                    keep_idx = list(range(0, n_tot, step_st))
                    if (n_tot - 1) not in keep_idx:
                        keep_idx.append(n_tot - 1)
                elif stirrup_elev_mode == "range_arrow_only":
                    keep_idx = sorted(set([0, n_tot // 2, n_tot - 1]))
                else:
                    # Standard SP:34: 3 at start, 2 at mid, 3 at end!
                    keep_idx = sorted(set([0, 1, 2, n_tot // 2 - 1, n_tot // 2, n_tot - 3, n_tot - 2, n_tot - 1]))
                keep_idx = [i for i in keep_idx if 0 <= i < n_tot]
                for ki in keep_idx:
                    pts_b = paired[ki][1]
                    inplane_bars.append({"pts": pts_b, "dia_mm": dia, "mark": mark, "role": role, "color_role": c_role})

                p_first = paired[0][1]
                p_mid = paired[n_tot // 2][1]
                p_last = paired[-1][1]
                u_min_a = min(min(p[0] for p in p_first), min(p[0] for p in p_last))
                u_max_a = max(max(p[0] for p in p_first), max(p[0] for p in p_last))
                v_min_a = min(min(p[1] for p in p_first), min(p[1] for p in p_last))
                v_max_a = max(max(p[1] for p in p_first), max(p[1] for p in p_last))
                zone_ranges.append({
                    "horiz": horiz_spread,
                    "u0": u_min_a, "u1": u_max_a, "v0": v_min_a, "v1": v_max_a,
                    "u_rep": 0.5 * (min(p[0] for p in p_mid) + max(p[0] for p in p_mid)),
                    "v_rep": 0.5 * (min(p[1] for p in p_mid) + max(p[1] for p in p_mid)),
                    "label": f"[{mark}] T{int(dia)} {grp['gap_label']} (N={grp['count']})",
                })
                anchor_bar = paired[-1][1]
                rpt = max(anchor_bar, key=lambda q: q[0])
                if show_co:
                    callouts_anchor[mark] = {"u": rpt[0], "v": rpt[1], "grp": grp, "kind": "line", "shape_tag": shape_tag}
            else:
                # Longitudinal / main / curtailed / vertical bars -> draw cleanly (cap to 24 unique visible lines)
                step_b = max(1, len(proj_bars) // 24)
                for pts_b in proj_bars[::step_b]:
                    u_sp = max(p[0] for p in pts_b) - min(p[0] for p in pts_b)
                    v_sp = max(p[1] for p in pts_b) - min(p[1] for p in pts_b)
                    if (use_d2d and d2d_repr == "dot") or (u_sp < 25.0 and v_sp < 25.0):
                        cut_dots.append({"u": pts_b[0][0], "v": pts_b[0][1], "dia_mm": dia, "mark": mark, "role": role, "color_role": c_role})
                        if show_co and (mark not in callouts_anchor or pts_b[0][0] > callouts_anchor[mark]["u"]):
                            callouts_anchor[mark] = {"u": pts_b[0][0], "v": pts_b[0][1], "grp": grp, "kind": "dot", "shape_tag": shape_tag}
                    else:
                        inplane_bars.append({"pts": pts_b, "dia_mm": dia, "mark": mark, "role": role, "color_role": c_role})
                        rpt = max(pts_b, key=lambda q: q[0])
                        if show_co and (mark not in callouts_anchor or rpt[0] > callouts_anchor[mark]["u"]):
                            callouts_anchor[mark] = {"u": rpt[0], "v": rpt[1], "grp": grp, "kind": "line", "shape_tag": shape_tag}
                # Emit IS:2502 distribution range arrow for distributed non-dense arrays too (mats, slabs, piers, walls, footings)!
                if role != "pt_tendon" and len(proj_bars) >= 4:
                    u_cs = [0.5 * (min(p[0] for p in b) + max(p[0] for p in b)) for b in proj_bars]
                    v_cs = [0.5 * (min(p[1] for p in b) + max(p[1] for p in b)) for b in proj_bars]
                    sp_u_b = max(u_cs) - min(u_cs)
                    sp_v_b = max(v_cs) - min(v_cs)
                    if max(sp_u_b, sp_v_b) >= 450.0:
                        is_hz_b = sp_u_b >= sp_v_b
                        u_cs_s = sorted(u_cs)
                        v_cs_s = sorted(v_cs)
                        zone_ranges.append({
                            "horiz": is_hz_b,
                            "u0": min(u_cs), "u1": max(u_cs), "v0": min(v_cs), "v1": max(v_cs),
                            "u_rep": u_cs_s[len(u_cs_s) // 2], "v_rep": v_cs_s[len(v_cs_s) // 2],
                            "label": f"[{mark}] T{int(dia)} {grp['gap_label']} (N={grp['count']})",
                        })

    all_u: list[float] = []
    all_v: list[float] = []
    for cp in conc_polys:
        for pu, pv in cp["pts"]:
            all_u.append(pu); all_v.append(pv)
    for r_pcc in pcc_rects:
        all_u.extend([r_pcc[0], r_pcc[1]]); all_v.extend([r_pcc[2], r_pcc[3]])
    for d in cut_dots:
        all_u.append(d["u"]); all_v.append(d["v"])
    if all_u and all_v:
        umin, umax, vmin, vmax = min(all_u), max(all_u), min(all_v), max(all_v)
    else:
        umin, umax, vmin, vmax = -2000.0, 2000.0, 0.0, 2000.0

    return {
        "view_type": view_type,
        "title": v_title,
        "include_rebar": include_rebar,
        "is_section": is_sec,
        "u_i": u_i,
        "v_i": v_i,
        "c_ax": c_ax,
        "cut_coord_mm": round(c_val, 1),
        "station_ratio": round(ratio, 3),
        "concrete_polys": conc_polys,
        "pt_ducts_2d": pt_ducts_2d,
        "pcc_rects": pcc_rects,
        "break_lines_h": break_lines_h,
        "break_lines_v": break_lines_v,
        "cut_dots": cut_dots,
        "inplane_bars": inplane_bars,
        "zone_ranges": zone_ranges,
        "callouts": list(callouts_anchor.values()),
        "pile_trunc_z": pile_trunc_z,
        "snapped_pile_cl": snapped_pile_cl,
        "bbox_2d": (umin, umax, vmin, vmax),
    }


# =============================================================================
# 6. IS:2502 VECTOR BAR SHAPE GENERATOR FOR SCHEDULE OF REINFORCEMENT TABLE
# =============================================================================
def _is2502_shape_poly(shape_str: str, role: str) -> list[tuple[float, float]]:
    """Return normalized [(nx, ny)] in [0..1]x[0..1] crisp vector bent-bar polyline per IS:2502."""
    sc = str(shape_str or "00").upper()
    rl = str(role or "main").lower()
    if rl == "pt_tendon" or sc.startswith("PT") or "PARABOL" in sc:
        # Draped parabolic post-tensioned tendon profile
        return [(0.06 + 0.88 * (k / 12.0), 0.22 + 0.64 * (((-1.0 + 2.0 * k / 12.0) ** 2))) for k in range(13)]
    if rl == "bulb_link":
        # 6-vertex splayed bottom-bulb confinement stirrup
        return [(0.62, 0.72), (0.68, 0.85), (0.32, 0.85), (0.14, 0.50), (0.14, 0.16), (0.86, 0.16), (0.86, 0.50), (0.68, 0.85), (0.58, 0.72)]
    if "77" in sc or "SPIRAL" in sc or "HELICAL" in sc:
        # Helical / circular hoop sketch
        return [(0.15 + 0.70 * i / 12.0, 0.50 + 0.36 * math.sin(i * 1.65)) for i in range(13)]
    if "51" in sc or rl in ("tie", "diamond_tie"):
        if rl == "diamond_tie":
            return [(0.50, 0.12), (0.86, 0.50), (0.50, 0.88), (0.14, 0.50), (0.50, 0.12), (0.62, 0.28)]
        # Closed 135-deg seismic stirrup
        return [(0.68, 0.64), (0.82, 0.85), (0.18, 0.85), (0.18, 0.15), (0.82, 0.15), (0.82, 0.85), (0.64, 0.70)]
    if "41" in sc or "CRANK" in sc:
        # 45-deg cranked bar
        return [(0.08, 0.35), (0.08, 0.78), (0.28, 0.78), (0.40, 0.22), (0.60, 0.22), (0.72, 0.78), (0.92, 0.78), (0.92, 0.35)]
    if "31" in sc or rl == "link":
        # 135-deg seismic cross-link
        return [(0.24, 0.25), (0.10, 0.52), (0.90, 0.52), (0.76, 0.78)]
    if "21" in sc or "U-BAR" in sc:
        # 90-deg U-bar
        return [(0.10, 0.78), (0.10, 0.24), (0.90, 0.24), (0.90, 0.78)]
    if "11" in sc or "L-HOOK" in sc:
        # 90-deg L-bar
        return [(0.12, 0.82), (0.12, 0.24), (0.90, 0.24)]
    # Straight bar (Shape 00)
    return [(0.08, 0.50), (0.92, 0.50)]


# =============================================================================
# 7. PROFESSIONAL CAD VIEW RENDERER INTO MODELSPACE (1:1 mm)
# =============================================================================
def _draw_professional_view_into_msp(
    msp: Any,
    view: dict[str, Any],
    scene: dict[str, Any],
    origin_u: float,
    origin_v: float,
    txt_h: float,
    ast_stamp_lines: list[str] | None = None,
    cad_settings: dict[str, Any] | None = None,
    parent_cut_planes: list[dict[str, Any]] | None = None,
    show_dims: bool = True,
    show_callouts: bool = True,
    show_view_title: bool = True,
) -> tuple[float, float, float, float]:
    """Emit ONE complete consultant-grade 1:1 mm CAD view into ModelSpace honoring K-94 CAD settings & K-95 Concrete/Cut Planes."""
    cfg = resolve_cad_2d_settings(cad_settings)
    umin, umax, vmin, vmax = view["bbox_2d"]
    du = origin_u - umin
    dv = origin_v - vmin
    view["_render_du"] = du
    view["_render_dv"] = dv
    true_w_v = max(100.0, umax - umin)
    true_h_v = max(100.0, vmax - vmin)
    w_v = max(500.0, true_w_v)
    h_v = max(500.0, true_h_v)
    include_rebar = bool(view.get("include_rebar", True))

    # 1. PCC Levelling Course (150 mm M15)
    for u0, u1, v0, v1 in view["pcc_rects"]:
        _add_pcc_bed(msp, u0 + du, u1 + du, v0 + dv, v1 + dv)

    # 2. Concrete Solids, Voids, Crash Barriers & Wearing Coat (Void-Aware Hatching + Stipple on Concrete-Only Sections!)
    has_rebar_in_view = include_rebar and bool(view.get("inplane_bars") or view.get("cut_dots"))
    show_hatch = bool(cfg.get("show_concrete_hatch", False)) or (not include_rebar)
    hatch_sc = max(14.0, round(max(w_v, h_v) * 0.0042, 1))
    void_polys_2d = [
        [(pt[0] + du, pt[1] + dv) for pt in cp["pts"]]
        for cp in view["concrete_polys"]
        if cp.get("void") and len(cp.get("pts") or []) >= 3
    ]
    for cp in view["concrete_polys"]:
        pts = [(pt[0] + du, pt[1] + dv) for pt in cp["pts"]]
        if len(pts) < 3:
            continue
        lay = cp.get("layer") or ("CONC_VOID" if cp["void"] else "CONC_OUTLINE")
        if "circle" in cp:
            cx, cy, r = cp["circle"]
            msp.add_circle((cx + du, cy + dv), radius=r, dxfattribs={"layer": lay})
        else:
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": lay})
        if cp["is_cut"] and not cp["void"] and (show_hatch or not has_rebar_in_view):
            _add_hatch_poly(msp, pts, scale=hatch_sc, angle=45.0, layer="CONC_HATCH", void_polys=void_polys_2d)
            if not include_rebar:
                _add_concrete_aggregate_stipple(msp, pts, void_polys_2d, step_mm=max(140.0, txt_h * 2.2), layer="CONC_HATCH")

    # 3. Post-Tensioning Cable Ducts (Magenta Dashed / Concentric Sheaths)
    for pd in view["pt_ducts_2d"]:
        if pd["kind"] == "circle":
            msp.add_circle((pd["u"] + du, pd["v"] + dv), radius=pd["r"], dxfattribs={"layer": "PT_DUCT"})
            msp.add_circle((pd["u"] + du, pd["v"] + dv), radius=pd["r"] * 0.55, dxfattribs={"layer": "PT_DUCT"})
        elif pd["kind"] == "poly" and len(pd["pts"]) >= 2:
            msp.add_lwpolyline([(pt[0] + du, pt[1] + dv) for pt in pd["pts"]], dxfattribs={"layer": "PT_DUCT"})

    # 4. In-Plane / Representative Rebar Polylines (Constant Crisp Weight — Color Distinguishes Role!)
    for b in view["inplane_bars"]:
        pts = [(pt[0] + du, pt[1] + dv) for pt in b["pts"]]
        if len(pts) >= 2:
            msp.add_lwpolyline(pts, dxfattribs={"layer": _role_to_rebar_layer(b["role"], b.get("color_role", ""))})

    # 5. Cut-Plane Piercing Bars -> Configurable Constant or Proportional Dots (Solid / Hollow, Role-Colored or Uniform!)
    dot_mode = str(cfg.get("bar_dot_mode") or "constant").lower()
    dot_dia = float(cfg.get("bar_dot_dia_mm") or 22.0)
    dot_scale = float(cfg.get("bar_dot_scale") or 1.0)
    dot_fill = str(cfg.get("bar_dot_fill") or "solid").lower()
    dot_col_mode = str(cfg.get("bar_dot_color_mode") or "by_role").lower()
    for d in view["cut_dots"]:
        if str(d.get("role") or "").lower() == "pt_tendon":
            # Authentic concentric magenta HDPE Post-Tensioning Duct Sheath in cross-section!
            rad_pt = max(28.0, min(55.0, 0.50 * float(d.get("duct_dia_mm") or 75.0)))
            msp.add_circle((d["u"] + du, d["v"] + dv), radius=rad_pt, dxfattribs={"layer": "PT_DUCT"})
            msp.add_circle((d["u"] + du, d["v"] + dv), radius=rad_pt * 0.55, dxfattribs={"layer": "PT_DUCT"})
            continue
        if dot_mode == "proportional":
            rad = max(6.0, min(42.0, 0.50 * float(d["dia_mm"]) * dot_scale))
        else:
            rad = max(5.0, min(42.0, 0.50 * dot_dia * dot_scale))
        d_lyr = _role_to_rebar_layer(d.get("role", "main"), d.get("color_role", "")) if dot_col_mode == "by_role" else "REBAR_DOT"
        if dot_fill == "hollow":
            msp.add_circle((d["u"] + du, d["v"] + dv), radius=rad, dxfattribs={"layer": d_lyr})
        else:
            _add_solid_circle(msp, d["u"] + du, d["v"] + dv, radius=rad, layer=d_lyr)

    # 6. AutoCAD Break-Lines on Truncated Piles / Spans
    for x0, x1, y in view["break_lines_h"]:
        _add_zigzag_break_h(msp, x0 + du, x1 + du, y + dv, amp=max(70.0, txt_h * 0.65))
    for x, y0, y1 in view["break_lines_v"]:
        _add_zigzag_break_v(msp, x + du, y0 + dv, y1 + dv, amp=max(80.0, txt_h * 0.70))

    # 7. SP:34 / IS:2502 Horizontal & Vertical Bar Distribution Range Arrows (ALL 13 Components!)
    top_range_y = origin_v + h_v + txt_h * 2.2
    v_range_x = origin_u + w_v + txt_h * 1.45
    drawn_h_ranges = 0
    drawn_v_ranges = 0
    if include_rebar:
        seen_zr_lbl: set[str] = set()
        for zr in view["zone_ranges"]:
            lbl_z = str(zr.get("label") or "")
            if lbl_z in seen_zr_lbl:
                continue
            if zr.get("horiz") and drawn_h_ranges < 3:
                rep_u_z = (float(zr["u_rep"]) + du) if zr.get("u_rep") is not None else None
                _add_range_arrow_h(msp, zr["u0"] + du, zr["u1"] + du, top_range_y, lbl_z, txt_h, rep_x=rep_u_z)
                top_range_y += txt_h * 2.2
                drawn_h_ranges += 1
                seen_zr_lbl.add(lbl_z)
            elif (not zr.get("horiz")) and drawn_v_ranges < 2:
                rep_v_z = (float(zr["v_rep"]) + dv) if zr.get("v_rep") is not None else None
                _add_range_arrow_v(msp, v_range_x, zr["v0"] + dv, zr["v1"] + dv, lbl_z, txt_h, side="right", rep_y=rep_v_z)
                v_range_x += txt_h * 2.15
                drawn_v_ranges += 1
                seen_zr_lbl.add(lbl_z)

    # Explicit IS:2502 Fallback Range Arrows covering ALL Bridge Components (Girders, Piers, Abutments, Pile Caps, Footings, Wells, Slabs, Box Culverts!)
    if include_rebar:
        cid_rng = scene["components"][0]
        grps_rng = scene.get("groups_flat") or []
        tie_grp = next((g for g in grps_rng if str(g.get("role") or "") in ("tie", "diamond_tie", "stirrup", "link")), None)
        main_grp = next((g for g in grps_rng if str(g.get("role") or "") in ("main", "top_bar", "deck_tr")), None) or (grps_rng[0] if grps_rng else None)
        # 7A. Superstructure 3-Zone Stirrup Brackets on Longitudinal Elevation
        if (
            drawn_h_ranges == 0
            and view["u_i"] == 1
            and view["v_i"] == 2
            and len(scene["components"]) == 1
            and cid_rng in ("tbeam_3g", "psci_girder", "psc_box_1cell")
            and w_v >= 6000.0
            and tie_grp
        ):
            gp_d = int(tie_grp.get("dia_mm") or 12)
            g_lbl = str(tie_grp.get("gap_label") or "@100/175 c/c")
            u_q1 = origin_u + 0.25 * w_v
            u_q3 = origin_u + 0.75 * w_v
            _add_range_arrow_h(msp, origin_u, u_q1, top_range_y, f"0.25L END T{gp_d} {g_lbl}", txt_h * 0.90)
            _add_range_arrow_h(msp, u_q1, u_q3, top_range_y, "0.50L MID ZONE", txt_h * 0.90)
            _add_range_arrow_h(msp, u_q3, origin_u + w_v, top_range_y, f"0.25L END T{gp_d} {g_lbl}", txt_h * 0.90)
            top_range_y += txt_h * 2.4
            drawn_h_ranges += 1
        # 7B. Universal Horizontal Range Arrow for ALL other components (pile_cap, open_footing, pier_rect/circ, abutment, well, solid_slab, box_2cell, pier_cap, cross_girder)
        if drawn_h_ranges == 0 and w_v >= 600.0 and (main_grp or tie_grp):
            g_use = tie_grp if (cid_rng in ("pier_cap", "cross_girder") and tie_grp) else (main_grp or tie_grp)
            g_mk = str(g_use.get("mark") or "B1")
            g_d = int(g_use.get("dia_mm") or 16)
            g_sp = str(g_use.get("gap_label") or "@150 c/c")
            ins_u = min(150.0, 0.08 * w_v)
            _add_range_arrow_h(msp, origin_u + ins_u, origin_u + w_v - ins_u, top_range_y, f"[{g_mk}] T{g_d} {g_sp}", txt_h * 0.92)
            top_range_y += txt_h * 2.3
            drawn_h_ranges += 1
        # 7C. Universal Vertical Range Arrow (`_add_range_arrow_v`) for Piers, Abutments, Wells, Pile Caps, Footings, Culverts & Tall Views!
        if (
            drawn_v_ranges == 0
            and view["v_i"] == 2
            and h_v >= 600.0
            and cid_rng in ("pier_rect", "pier_circ", "abutment", "well_caisson", "pile_cap", "open_footing", "box_2cell", "pier_cap", "cross_girder")
        ):
            gv_use = tie_grp or main_grp
            if gv_use:
                gv_mk = str(gv_use.get("mark") or "T1")
                gv_d = int(gv_use.get("dia_mm") or 12)
                gv_sp = str(gv_use.get("gap_label") or "@150 c/c")
                ins_v = min(150.0, 0.08 * h_v)
                _add_range_arrow_v(msp, v_range_x, origin_v + ins_v, origin_v + h_v - ins_v, f"[{gv_mk}] T{gv_d} {gv_sp}", txt_h * 0.92, side="right")
                v_range_x += txt_h * 2.15
                drawn_v_ranges += 1

    # 8. Multi-Tier Associative AutoCAD Dimensions (Tier 1 Inner Bays + Tier 2 Overall — ALL 13 Components!)
    dim_t1 = max(txt_h * 3.0, 380.0)
    dim_t2 = dim_t1 + max(txt_h * 2.6, 320.0)

    # Bottom Horizontal Multi-Tier Dimensions
    cid0 = scene["components"][0]
    p0 = scene["params_by_comp"][cid0]
    sub_xs: list[float] = []
    if view["u_i"] == 0 and cid0 in ("tbeam_3g", "psci_girder") and len(scene["components"]) == 1:
        g_xs = sorted(float(d["cx"]) for d in get_sub_domain_instances_mm(cid0, p0, 45.0, "girder_web"))
        sub_xs = [umin, *g_xs, umax]
    elif view["u_i"] == 0 and cid0 == "psc_box_1cell" and len(scene["components"]) == 1:
        hbw = 0.5 * float(p0.get("botW", 5200))
        wt = float(p0.get("webT", 420))
        sub_xs = [umin, -hbw, -hbw + wt, hbw - wt, hbw, umax]
    elif view["u_i"] == 0 and cid0 == "pier_cap" and len(scene["components"]) == 1:
        cl_c = float(p0.get("capL", 8500))
        r_half = 0.22 * cl_c
        sub_xs = [umin, -r_half, r_half, umax]
    elif view["u_i"] in (0, 1) and "pile_cap" in scene["components"]:
        u_key = "cx" if view["u_i"] == 0 else "cy"
        pxs = sorted({round(float(pr[u_key]), 0) for pr in scene["prisms"] if pr.get("kind") == "cyl_z" and pr.get("tag") == "pile"})
        if len(pxs) >= 2:
            sub_xs = [umin, *pxs, umax]
    elif view["u_i"] == 0 and cid0 == "open_footing" and len(scene["components"]) == 1:
        prof_of = str(p0.get("footing_profile") or "").strip().lower()
        is_sl_of = (prof_of in ("sloped", "stepped")) if prof_of in ("flat", "sloped", "stepped") else bool(p0.get("isSlopedRaft"))
        if is_sl_of:
            fx_of = float(p0.get("ftX", 4800.0))
            toe_of = float(p0.get("toeL", 0.20 * fx_of))
            stm_of = float(p0.get("stemT", 1000.0))
            x_st0_of = -0.5 * fx_of + toe_of
            x_st1_of = x_st0_of + stm_of
            sub_xs = [umin, x_st0_of, x_st1_of, umax]
        else:
            hp = 0.5 * float(p0.get("pedW", 1600))
            if umin < -hp - 120.0 and umax > hp + 120.0:
                sub_xs = [umin, -hp, hp, umax]
    elif view["u_i"] in (0, 1) and "well_caisson" in scene["components"]:
        u_key = "cx" if view["u_i"] == 0 else "cy"
        well_prs = [pr for pr in scene["prisms"] if pr.get("kind") == "cyl_z" and pr.get("tag") == "well"]
        if len(well_prs) >= 2:
            w_ctrs = sorted({round(float(pr[u_key]), 0) for pr in well_prs})
            sub_xs = [umin, *w_ctrs, umax]
        elif len(well_prs) == 1:
            wc0 = float(well_prs[0][u_key])
            ro_w = float(well_prs[0]["r"])
            p_wc = scene["params_by_comp"].get("well_caisson") or p0
            st_w = float(p_wc.get("steinT", p_wc.get("steiningT", 1100)))
            ri_w = max(500.0, ro_w - st_w)
            sub_xs = sorted({umin, wc0 - ro_w, wc0 - ri_w, wc0 + ri_w, wc0 + ro_w, umax})
    elif view["u_i"] == 0 and cid0 == "abutment" and len(scene["components"]) == 1:
        at_a = float(p0.get("abT", 1000))
        cb_a = float(p0.get("corbB", 420.0))
        dw_a = float(p0.get("dirtWallT", 350.0))
        sub_xs = [umin, -0.5 * at_a - cb_a + dw_a, -0.5 * at_a, 0.5 * at_a, umax]
    elif view["u_i"] == 0 and cid0 == "cross_girder" and len(scene["components"]) == 1:
        cl_cg = float(p0.get("cgL", 6200))
        sub_xs = [umin, -0.32 * cl_cg, 0.32 * cl_cg, umax]
    elif view["u_i"] == 0 and cid0 == "box_2cell":
        n_c_b = max(1, int(round(float(p0.get("nCells", 2)))))
        cw_b = float(p0.get("cellW", 4000)); wt_b = float(p0.get("wallT", 450))
        tw_b = n_c_b * cw_b + (n_c_b + 1) * wt_b
        sub_xs = [-0.5 * tw_b]
        cur_xb = -0.5 * tw_b
        for _ci in range(n_c_b):
            cur_xb += wt_b
            sub_xs.append(cur_xb)
            cur_xb += cw_b
            sub_xs.append(cur_xb)
        sub_xs.append(0.5 * tw_b)
    elif scene.get("is_super_pier_junc") and view["u_i"] == 1:
        sub_xs = [umin, 0.0, umax]

    # Filter out overlapping closely-spaced stops so dimension text NEVER collides!
    clean_sub_xs: list[float] = []
    min_dim_sep = max(120.0, txt_h * 1.4)
    for xv in sub_xs:
        if umin - 5.0 <= xv <= umax + 5.0:
            if not clean_sub_xs or (xv - clean_sub_xs[-1]) >= min_dim_sep:
                clean_sub_xs.append(xv)
    if len(clean_sub_xs) >= 2 and abs(clean_sub_xs[-1] - umax) > 40.0:
        clean_sub_xs[-1] = umax

    if show_dims and len(clean_sub_xs) >= 3:
        for i in range(len(clean_sub_xs) - 1):
            _add_dim_h(msp, clean_sub_xs[i] + du, origin_v, clean_sub_xs[i + 1] + du, origin_v - dim_t1, txt_h, cad_settings=cfg)
        _add_dim_h(msp, origin_u, origin_v, origin_u + true_w_v, origin_v - dim_t2, txt_h, cad_settings=cfg)
        bot_dim_ext = origin_v - dim_t2 - txt_h * 1.8
    elif show_dims:
        _add_dim_h(msp, origin_u, origin_v, origin_u + true_w_v, origin_v - dim_t1, txt_h, cad_settings=cfg)
        bot_dim_ext = origin_v - dim_t1 - txt_h * 1.8
    else:
        bot_dim_ext = origin_v - txt_h * 1.4

    # Top Horizontal Carriageway Breakdown for Bridge Deck Cross-Sections (exact 3D Crash Barrier + Footpath + Carriageway!)
    top_dim_ext = max(top_range_y, origin_v + h_v + txt_h * 2.4)
    if view["u_i"] == 0 and cid0 in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab") and w_v > 3000.0:
        cb_w_d = float(p0.get("cbW", 500.0))
        foot_c_d = max(0, min(2, int(round(float(p0.get("footCount", 0))))))
        foot_w_d = float(p0.get("footW", 1500.0)) if foot_c_d > 0 else 0.0
        top_stops = [origin_u, origin_u + cb_w_d]
        if foot_c_d >= 1 and foot_w_d > 100.0:
            top_stops.append(origin_u + cb_w_d + foot_w_d)
        if foot_c_d >= 2 and foot_w_d > 100.0:
            top_stops.append(origin_u + w_v - cb_w_d - foot_w_d)
        top_stops.extend([origin_u + w_v - cb_w_d, origin_u + w_v])
        for ti in range(len(top_stops) - 1):
            _add_dim_h(msp, top_stops[ti], origin_v + h_v, top_stops[ti + 1], top_dim_ext, txt_h, cad_settings=cfg)
        top_dim_ext += txt_h * 2.5

    # 9. Centerline Axis (`C/L BRIDGE` / `C/L PIER`) — stops above PCC note so ZERO text collision!
    cl_bot_v = origin_v if view["pcc_rects"] else (origin_v - txt_h * 1.2)
    if bool(cfg.get("show_centerlines", True)):
        if view["u_i"] == 0 and umin < 0 < umax:
            _add_centerline_v(msp, du, cl_bot_v, top_dim_ext + txt_h * 1.0, "C/L BRIDGE", txt_h)
            top_dim_ext += txt_h * 2.4
        elif view["u_i"] == 1 and umin < 0 < umax:
            cl_lbl = (
                "C/L PIER (50mm EXP. JOINT)" if scene.get("is_super_pier_junc")
                else ("C/L PIER" if "pier_cap" in scene["components"]
                else ("C/L BRIDGE" if cid0 in ("abutment", "open_footing", "pile_cap") else "C/L SPAN"))
            )
            _add_centerline_v(msp, du, cl_bot_v, top_dim_ext + txt_h * 1.0, cl_lbl, txt_h)
            top_dim_ext += txt_h * 2.4

    # Left Multi-Tier Vertical Dimensions (ALL 13 components + Multi-Component Assemblies!) + RL Level Flags OUTSIDE dim line!
    z_stops: list[float] = []
    if view["v_i"] == 2 and len(scene["components"]) >= 2:
        raw_zs = sorted(set([round(vmin, 0), round(vmax, 0)] + [round(scene["offsets"][c][2], 0) for c in scene["components"] if vmin + 250.0 < scene["offsets"][c][2] < vmax - 250.0]))
        for zv in raw_zs:
            if not z_stops or (zv - z_stops[-1]) > 450.0:
                z_stops.append(zv)
    elif view["v_i"] == 2 and len(scene["components"]) == 1:
        z_off0 = float(scene["offsets"][cid0][2])
        cand_zs = [round(vmin, 0)]
        if cid0 in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab"):
            d_girder = float(p0.get("girderD") or p0.get("boxD") or p0.get("slD") or 0.0)
            t_slab = float(p0.get("slabT") or p0.get("topT") or 0.0)
            t_bot = float(p0.get("botT") or 0.0)
            if cid0 == "psc_box_1cell" and t_bot >= 180.0:
                cand_zs.append(round(z_off0 + t_bot, 0))
            if d_girder > 300.0 and t_slab >= 180.0 and cid0 != "solid_slab":
                cand_zs.append(round(z_off0 + d_girder - t_slab, 0))
            if d_girder > 300.0:
                cand_zs.append(round(z_off0 + d_girder, 0))
        elif cid0 == "box_2cell":
            wt_b = float(p0.get("wallT", 450))
            ch_b = float(p0.get("cellH", 3500))
            cand_zs.extend([round(z_off0, 0), round(z_off0 + wt_b, 0), round(z_off0 + wt_b + ch_b, 0)])
        elif cid0 == "abutment":
            ah_a = float(p0.get("abH", 5000))
            ch_a = float(p0.get("capH", 900))
            cand_zs.extend([round(z_off0 + ah_a, 0), round(z_off0 + ah_a + ch_a, 0)])
        elif cid0 == "pier_cap":
            cd_c = float(p0.get("capD", 1600))
            d_tip_c = max(750.0, 0.52 * cd_c)
            cand_zs.extend([round(z_off0 + cd_c - d_tip_c, 0), round(z_off0 + cd_c, 0)])
        elif cid0 == "pile_cap":
            cand_zs.extend([round(z_off0, 0), round(z_off0 + float(p0.get("pcD", 1600)), 0)])
        elif cid0 == "open_footing":
            fd_of = float(p0.get("ftD", 1200))
            cand_zs.extend([round(z_off0, 0), round(z_off0 + fd_of, 0)])
            prof_ofv = str(p0.get("footing_profile") or "").strip().lower()
            if (prof_ofv in ("sloped", "stepped")) or bool(p0.get("isSlopedRaft")):
                ed_of = float(p0.get("edgeD", 0.5 * fd_of))
                if 200.0 < ed_of < fd_of - 150.0:
                    cand_zs.append(round(z_off0 + ed_of, 0))
        elif cid0 == "well_caisson":
            cand_zs.append(round(z_off0 + float(p0.get("wellH", 14000)), 0))
        cand_zs.append(round(vmax, 0))
        for zv in sorted(set(z for z in cand_zs if vmin - 2.0 <= z <= vmax + 2.0)):
            if not z_stops or (zv - z_stops[-1]) > max(180.0, txt_h * 1.4):
                z_stops.append(zv)
        if len(z_stops) >= 2 and abs(z_stops[-1] - vmax) > 40.0:
            z_stops[-1] = round(vmax, 0)

    is_pile_trunc_view = (view.get("pile_trunc_z") is not None) and bool(view.get("break_lines_h"))
    real_zmin_scene = float(scene["bbox"][4])
    real_pile_len_mm = float((scene["params_by_comp"].get("pile_cap") or {}).get("pileLen") or abs(real_zmin_scene))
    real_pile_len_m = real_pile_len_mm / 1000.0

    if len(z_stops) >= 3:
        inner_dim_x = origin_u - max(txt_h * 2.4, 340.0)
        left_dim_x = inner_dim_x - max(txt_h * 2.6, 360.0)
        for zi in range(len(z_stops) - 1):
            ov_v = f"L={int(round(real_pile_len_mm))} (TRUNC)" if (is_pile_trunc_view and zi == 0 and z_stops[0] <= float(view["pile_trunc_z"]) + 20.0) else None
            _add_dim_v(msp, origin_u, z_stops[zi] + dv, z_stops[zi + 1] + dv, inner_dim_x, txt_h, override_txt=ov_v, cad_settings=cfg)
        ov_tot = f"{int(round(vmax - real_zmin_scene))} (REAL)" if is_pile_trunc_view else None
        _add_dim_v(msp, origin_u, origin_v, origin_v + true_h_v, left_dim_x, txt_h, override_txt=ov_tot, cad_settings=cfg)
    else:
        left_dim_x = origin_u - max(txt_h * 3.8, 460.0)
        ov_tot = f"{int(round(vmax - real_zmin_scene))} (REAL)" if is_pile_trunc_view else None
        _add_dim_v(msp, origin_u, origin_v, origin_v + true_h_v, left_dim_x, txt_h, override_txt=ov_tot, cad_settings=cfg)

    flag_x = left_dim_x - txt_h * 1.9
    if view["v_i"] == 2 and bool(cfg.get("show_level_flags", True)):
        rl_orig = scene.get("rl_origin_m")
        if rl_orig is not None:
            # Exact true 3D Reduced Levels matching live 3D bridge (`FRL`, `Soffit`, `Cap`, `Pile Toe`)!
            top_rl = float(rl_orig) + vmax / 1000.0
            bot_rl = float(rl_orig) + vmin / 1000.0
            real_toe_rl = float(rl_orig) + real_zmin_scene / 1000.0
            top_lbl = "TOP LVL"
            bot_lbl = "SOFFIT RL" if (len(scene["components"]) == 1 and cid0 in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab")) else "BASE LVL"
            drew_frl = False
            if cid0 in ("tbeam_3g", "psci_girder", "psc_box_1cell", "solid_slab") and ("girderD" in p0 or "boxD" in p0 or "slD" in p0):
                deck_z = float(p0.get("girderD") or p0.get("boxD") or p0.get("slD") or 0.0) + scene["offsets"][cid0][2]
                if vmin + txt_h * 1.6 < deck_z < vmax - 100.0:
                    frl_true = float(rl_orig) + deck_z / 1000.0
                    _add_level_flag(msp, origin_u, flag_x, deck_z + dv, f"F.R.L. ({frl_true:+.2f}m)", txt_h, side="left")
                    drew_frl = True
                    top_lbl = "C.B. TOP"
                    if (vmax - deck_z) >= txt_h * 1.9:
                        _add_level_flag(msp, origin_u, flag_x, origin_v + h_v, f"{top_lbl} ({top_rl:+.2f}m)", txt_h, side="left")
            if not drew_frl:
                _add_level_flag(msp, origin_u, flag_x, origin_v + h_v, f"{top_lbl} ({top_rl:+.2f}m)", txt_h, side="left")
            if is_pile_trunc_view:
                # Fix #50: NEVER stamp false `BASE LVL` at -4.80m break-line — print real Toe RL & full Pile Length!
                _add_level_flag(msp, origin_u, flag_x, origin_v, f"PILE CONTINUED TO TOE RL {real_toe_rl:+.3f} (L={real_pile_len_m:.1f}m)", txt_h, side="left")
            else:
                _add_level_flag(msp, origin_u, flag_x, origin_v, f"{bot_lbl} ({bot_rl:+.2f}m)", txt_h, side="left")
        else:
            # FRL from the live 3D geometry (what the GAD/GFC sheets use), then the Stage-1 input, never a fixed datum.
            _g3 = scene.get("geometry_3d") or {}
            _ab = [a for a in (_g3.get("abutments") or []) if isinstance(a, dict) and a.get("frl_m") is not None]
            _sp = [s for s in (_g3.get("spans") or []) if isinstance(s, dict) and s.get("frl_start_m") is not None]
            _frl_src = _ab[0].get("frl_m") if _ab else (_sp[0].get("frl_start_m") if _sp else (scene.get("bridge_params") or {}).get("frl"))
            try:
                frl_m = float(_frl_src)
            except (TypeError, ValueError):
                frl_m = float(scene.get("rl_origin_m") or 0.0) + h_v / 1000.0
            _add_level_flag(msp, origin_u, flag_x, origin_v + h_v, f"TOP LVL ({frl_m:+.2f}m)", txt_h, side="left")
            if is_pile_trunc_view:
                real_toe_rl_fb = frl_m - (vmax - real_zmin_scene) / 1000.0
                _add_level_flag(msp, origin_u, flag_x, origin_v, f"PILE CONTINUED TO TOE RL {real_toe_rl_fb:+.3f} (L={real_pile_len_m:.1f}m)", txt_h, side="left")
            else:
                _add_level_flag(msp, origin_u, flag_x, origin_v, f"BASE LVL ({(frl_m - h_v/1000.0):+.2f}m)", txt_h, side="left")

    # Subtle Concrete Architectural Callouts (PCC Bed / Twin Bearings / Wearing Coat)
    if view["pcc_rects"]:
        u0_p, u1_p, v0_p, v1_p = view["pcc_rects"][0]
        # Keep PCC label cleanly clear of piles (zero vertical bar clash!) and box center wall ticks
        has_piles_below = ("pile_cap" in scene["components"]) and (vmin < v0_p - 500.0)
        pcc_u_mid = (u0_p + 0.27 * (u1_p - u0_p) + du) if "box_2cell" in scene["components"] else (0.5 * (u0_p + u1_p) + du)
        if has_piles_below:
            pcc_txt = "150 M15 PCC"
            pcc_h = min(txt_h * 0.42, max(95.0, (u1_p - u0_p) * 0.024))
            msp.add_text(pcc_txt, dxfattribs={"height": pcc_h, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
                (pcc_u_mid, v0_p + dv - txt_h * 0.45), align=TextEntityAlignment.TOP_CENTER
            )
        else:
            pcc_txt = "150 THK M15 PCC LEVELLING BED"
            pcc_h = txt_h * 0.62
            msp.add_text(pcc_txt, dxfattribs={"height": pcc_h, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
                (pcc_u_mid, v0_p + dv - txt_h * 0.35), align=TextEntityAlignment.TOP_CENTER
            )
    if scene.get("is_super_pier_junc") and view["u_i"] == 1 and view["v_i"] == 2 and "pier_cap" in scene["offsets"]:
        z_brg = scene["offsets"]["pier_cap"][2] + float(scene["params_by_comp"]["pier_cap"].get("capD", 1600)) + 300.0
        msp.add_text("TWIN POT-PTFE BEARINGS", dxfattribs={"height": txt_h * 0.62, "style": "ENG_ARIAL", "layer": "BEARING_PED"}).set_placement(
            (du - 1800.0, z_brg + dv), align=TextEntityAlignment.MIDDLE_RIGHT
        )
        msp.add_line((du - 1700.0, z_brg + dv), (du - 520.0, z_brg + dv), dxfattribs={"layer": "BEARING_PED"})

    # 10. Orthogonal Circled Bar-Mark Callouts along Right Clear Margin — Component-Stratified so EVERY active component shows its Bar Marks (K-99)!
    raw_callouts = list(view["callouts"]) if show_callouts else []
    n_comps_active = len(scene["components"])
    if n_comps_active >= 2 and len(raw_callouts) > 16:
        # Stratified fair allocation across ALL active bridge components (Superstructure + Cross-Girder + Pier Cap + Pier + Pile Cap + Abutment)
        # so the top girder NEVER starves the substructure/foundation of Bar Marks!
        role_prio = {"pt_tendon": 0, "main": 1, "top_bar": 2, "tie": 3, "deck_tr": 4, "bulb_link": 5, "haunch": 6, "curtailed": 7, "skin": 8}
        by_comp_co: dict[str, list[dict[str, Any]]] = {}
        for c_it in raw_callouts:
            c_cid = str((c_it.get("grp") or {}).get("component") or "other")
            by_comp_co.setdefault(c_cid, []).append(c_it)
        per_comp_cap = max(3, min(6, 26 // max(1, len(by_comp_co))))
        picked: list[dict[str, Any]] = []
        picked_marks: set[str] = set()
        for c_cid in scene["components"]:
            bucket = by_comp_co.get(c_cid) or []
            bucket_sorted = sorted(bucket, key=lambda c: (role_prio.get(str((c.get("grp") or {}).get("role") or ""), 20), -float(c["v"])))
            for c_it in bucket_sorted[:per_comp_cap]:
                mk_c = str((c_it.get("grp") or {}).get("mark") or "")
                if mk_c not in picked_marks:
                    picked.append(c_it)
                    picked_marks.add(mk_c)
        # Fill remaining slots up to 26 cleanly
        for c_it in sorted(raw_callouts, key=lambda c: -float(c["v"])):
            if len(picked) >= 26:
                break
            mk_c = str((c_it.get("grp") or {}).get("mark") or "")
            if mk_c not in picked_marks:
                picked.append(c_it)
                picked_marks.add(mk_c)
        callouts = sorted(picked, key=lambda c: -float(c["v"]))
    else:
        callouts = sorted(raw_callouts, key=lambda c: -float(c["v"]))[:24]

    ldr_knee_x = max(
        origin_u + w_v + max(txt_h * 4.0, 480.0),
        (v_range_x + txt_h * 2.2) if drawn_v_ranges > 0 else (origin_u + w_v),
    )
    n_c = len(callouts)
    min_slot_gap = txt_h * (2.65 if n_c <= 14 else (2.25 if n_c <= 20 else 2.05))
    slot_ys: list[float] = []
    if n_c > 0:
        top_s = origin_v + h_v + txt_h * 0.8
        for i, c_it in enumerate(callouts):
            ideal_y = c_it["v"] + dv
            y_cur = min(top_s, ideal_y) if i == 0 else min(slot_ys[-1] - min_slot_gap, ideal_y)
            slot_ys.append(y_cur)
        if slot_ys[-1] < bot_dim_ext - txt_h * 2.0:
            span_need = (n_c - 1) * min_slot_gap
            start_y = max(origin_v + h_v + txt_h * 0.8, origin_v + 0.5 * h_v + 0.5 * span_need)
            slot_ys = [start_y - i * min_slot_gap for i in range(n_c)]

    max_spec_chars = 18
    show_sh_tag = bool(cfg.get("callout_show_shape_tag", True))
    for idx_c, (c_it, sy) in enumerate(zip(callouts, slot_ys)):
        grp = c_it["grp"]
        cdesc = _clean_desc(grp["desc"], 22)
        stag = _safe_cad_text(str(c_it.get("shape_tag") or "").replace("°", " deg"))
        tag_suffix = f" [{stag}]" if (show_sh_tag and stag and stag.lower() not in cdesc.lower() and stag.lower() != "straight") else ""
        is_pt_c = str(grp.get("role") or "").lower() == "pt_tendon" or grp.get("steel_class") == "PRESTRESSED_HTS"
        dia_hdr = str(grp.get("pt_spec_label") or "12T15.2") if is_pt_c else f"T{int(grp['dia_mm'])}"
        spec_txt = f"{dia_hdr} | {grp['gap_label']} ({cdesc}){tag_suffix}"
        max_spec_chars = max(max_spec_chars, len(spec_txt))
        _add_circled_bar_callout(
            msp,
            tip_pt=(c_it["u"] + du, c_it["v"] + dv),
            knee_x=ldr_knee_x,
            slot_y=sy,
            mark=grp["mark"],
            spec_text=spec_txt,
            txt_h=txt_h * (0.92 if n_c > 16 else 1.0),
            side="right",
            elbow_offset=(idx_c % 5) * txt_h * 0.44,
            cad_settings=cfg,
        )

    # 10B. Named Mouse-Drawn Cutting Plane Symbols ON the Parent View (`SECTION_CUT` layer — K-95!)
    cut_ext_l, cut_ext_r, cut_ext_b, cut_ext_t = _draw_parent_cut_planes(
        msp, parent_cut_planes or [], view, du, dv, txt_h
    )

    # 11. View Title + Crisp Double-Underline BELOW View (True PWD/NHAI Consultant Convention!)
    title_y = min(bot_dim_ext, (slot_ys[-1] - txt_h * 2.4) if slot_ys else bot_dim_ext, cut_ext_b - txt_h * 1.2) - txt_h * 1.4
    view_center_u = origin_u + 0.5 * w_v
    t_half = min(0.5 * w_v + txt_h * 6.0, max(txt_h * 16.0, len(view["title"]) * txt_h * 0.42))
    sub_y = title_y
    if show_view_title:
        msp.add_text(
            _safe_cad_text(view["title"]),
            dxfattribs={"height": txt_h * 1.15, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"},
        ).set_placement((view_center_u, title_y), align=TextEntityAlignment.TOP_CENTER)
        msp.add_line((view_center_u - t_half, title_y - txt_h * 1.45), (view_center_u + t_half, title_y - txt_h * 1.45), dxfattribs={"layer": "TEXT_TITLE"})
        msp.add_line((view_center_u - t_half, title_y - txt_h * 1.72), (view_center_u + t_half, title_y - txt_h * 1.72), dxfattribs={"layer": "DIM_LINE"})

        sub_y = title_y - txt_h * 2.2
        sub_lbl = (
            "(1:1 mm MODELSPACE | ALL DIMS IN mm)"
            if include_rebar
            else "(CONCRETE / GAD SECTION - NO REINFORCEMENT | 1:1 mm MODELSPACE | ALL DIMS IN mm)"
        )
        if include_rebar and ast_stamp_lines:
            sub_lbl = f"{ast_stamp_lines[0]}"
        msp.add_text(
            _safe_cad_text(sub_lbl),
            dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"},
        ).set_placement((view_center_u, sub_y), align=TextEntityAlignment.TOP_CENTER)

    right_ext = max(
        (ldr_knee_x + txt_h * (3.2 + max_spec_chars * 0.46)) if callouts else (origin_u + w_v + txt_h * 4.0),
        cut_ext_r + txt_h * 1.6,
    )
    title_text_half = max(t_half, len(view["title"]) * txt_h * 0.56)
    left_ext = min(flag_x - txt_h * 10.5, view_center_u - title_text_half - txt_h * 1.6, cut_ext_l - txt_h * 1.6)
    bot_ext = min(sub_y - txt_h * 2.2, cut_ext_b - txt_h * 1.5)
    top_ext = max(top_dim_ext + txt_h * 1.2, cut_ext_t + txt_h * 1.5)
    return (left_ext, right_ext, bot_ext, top_ext)


# =============================================================================
# 8. PROFESSIONAL IS:2502 SCHEDULE OF REINFORCEMENT (WITH VECTOR BAR SHAPES!) + GENERAL NOTES
# =============================================================================
def _draw_professional_bbs_and_notes(
    msp: Any,
    bbs_rows: list[dict[str, Any]],
    origin_u: float,
    top_v: float,
    conc_m3: float,
    total_kg: float,
    txt_h: float,
    bridge_p: dict[str, Any],
) -> tuple[float, float, float, float]:
    """Emit NHAI/PWD Consultant `SCHEDULE OF REINFORCEMENT (IS:2502)` with circled marks, vector bent-bar sketches & General Notes."""
    row_h = txt_h * 3.1
    hdr_h = txt_h * 2.5
    # Columns: [MARK | DIA | DESCRIPTION & SPACING | VECTOR SHAPE (IS:2502) | NOS | CUT (m) | WT (kg)]
    cols = [
        ("MARK", txt_h * 6.5),
        ("DIA", txt_h * 5.2),
        ("LOCATION / SPACING", txt_h * 20.5),
        ("SHAPE OF BAR (IS:2502)", txt_h * 17.5),
        ("NOS", txt_h * 5.5),
        ("CUT (m)", txt_h * 6.8),
        ("WT (kg)", txt_h * 7.8),
    ]
    tot_w = sum(w for _, w in cols)

    # Render ALL BBS rows (NEVER silently truncate > 48 rows — auto-split into as many side-by-side panels as needed!)
    max_per_col = 24
    chunks = [bbs_rows[i:i + max_per_col] for i in range(0, len(bbs_rows), max_per_col)] or [[]]
    col_gap = txt_h * 3.0
    bbs_right_max = origin_u + tot_w
    bbs_bot_min = top_v - hdr_h

    for ch_i, ch_rows in enumerate(chunks):
        ox_c = origin_u + ch_i * (tot_w + col_gap)
        bbs_right_max = max(bbs_right_max, ox_c + tot_w)
        y_c = top_v
        if ch_i == 0:
            msp.add_text(
                "SCHEDULE OF REINFORCEMENT (IS:2502 / IRC:112-2020)",
                dxfattribs={"height": txt_h * 1.05, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"},
            ).set_placement((ox_c + 0.5 * tot_w, top_v + txt_h * 0.55), align=TextEntityAlignment.BOTTOM_CENTER)
        else:
            msp.add_text(
                "SCHEDULE OF REINFORCEMENT (CONT.)",
                dxfattribs={"height": txt_h * 1.05, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"},
            ).set_placement((ox_c + 0.5 * tot_w, top_v + txt_h * 0.55), align=TextEntityAlignment.BOTTOM_CENTER)
        msp.add_line((ox_c, top_v + txt_h * 0.25), (ox_c + tot_w, top_v + txt_h * 0.25), dxfattribs={"layer": "DIM_LINE"})

        msp.add_lwpolyline([(ox_c, y_c), (ox_c + tot_w, y_c), (ox_c + tot_w, y_c - hdr_h), (ox_c, y_c - hdr_h)], close=True, dxfattribs={"layer": "BBS_FRAME"})
        cx = ox_c
        for idx, (cname, cw) in enumerate(cols):
            if idx > 0:
                msp.add_line((cx, y_c), (cx, y_c - hdr_h), dxfattribs={"layer": "BBS_FRAME"})
            msp.add_text(cname, dxfattribs={"height": txt_h * 0.72, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement(
                (cx + 0.5 * cw, y_c - 0.5 * hdr_h), align=TextEntityAlignment.MIDDLE_CENTER
            )
            cx += cw
        y_c -= hdr_h

        for r in ch_rows:
            msp.add_lwpolyline([(ox_c, y_c), (ox_c + tot_w, y_c), (ox_c + tot_w, y_c - row_h), (ox_c, y_c - row_h)], close=True, dxfattribs={"layer": "BBS_FRAME"})
            cx = ox_c
            ym = y_c - 0.5 * row_h
            is_pt_r = str(r.get("role") or "").lower() == "pt_tendon" or r.get("steel_class") == "PRESTRESSED_HTS"
            for idx, (_, cw) in enumerate(cols):
                if idx > 0:
                    msp.add_line((cx, y_c), (cx, y_c - row_h), dxfattribs={"layer": "BBS_FRAME"})
                if idx == 0:
                    rad_b = min(txt_h * 1.02, 0.38 * row_h)
                    mk_t = _safe_cad_text(str(r["mark"])[:5])
                    mk_th = txt_h * (0.64 if len(mk_t) <= 2 else (0.52 if len(mk_t) == 3 else 0.44))
                    msp.add_circle((cx + 0.5 * cw, ym), radius=rad_b, dxfattribs={"layer": "PT_DUCT" if is_pt_r else "BAR_MARK"})
                    msp.add_text(mk_t, dxfattribs={"height": mk_th, "style": "ENG_ARIAL", "layer": "PT_DUCT" if is_pt_r else "BAR_MARK"}).set_placement(
                        (cx + 0.5 * cw, ym), align=TextEntityAlignment.MIDDLE_CENTER
                    )
                elif idx == 1:
                    dia_s = str(r.get("pt_spec_label") or "12T15.2") if is_pt_r else f"T{int(r['dia_mm'])}"
                    dia_h = txt_h * (0.54 if len(dia_s) > 4 else 0.72)
                    msp.add_text(dia_s, dxfattribs={"height": dia_h, "style": "ENG_ARIAL", "layer": "PT_DUCT" if is_pt_r else "TEXT_NOTE"}).set_placement(
                        (cx + 0.5 * cw, ym), align=TextEntityAlignment.MIDDLE_CENTER
                    )
                elif idx == 2:
                    msp.add_text(_clean_desc(str(r["desc"]), 26), dxfattribs={"height": txt_h * 0.65, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
                        (cx + txt_h * 0.5, y_c - 0.32 * row_h), align=TextEntityAlignment.MIDDLE_LEFT
                    )
                    msp.add_text(_safe_cad_text(str(r["gap_label"])[:24]), dxfattribs={"height": txt_h * 0.62, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
                        (cx + txt_h * 0.5, y_c - 0.72 * row_h), align=TextEntityAlignment.MIDDLE_LEFT
                    )
                elif idx == 3:
                    poly_n = _is2502_shape_poly(r["shape"], r.get("role", "main"))
                    sx0 = cx + txt_h * 1.4
                    sw = cw - txt_h * 2.8
                    sy0 = y_c - 0.68 * row_h
                    sh = 0.50 * row_h
                    msp.add_lwpolyline([(sx0 + nx * sw, sy0 + ny * sh) for nx, ny in poly_n], dxfattribs={"layer": "PT_DUCT" if is_pt_r else "BBS_SHAPE"})
                    msp.add_text(_safe_cad_text(f"L={r['cut_length_m']:.2f}m"), dxfattribs={"height": txt_h * 0.55, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
                        (cx + 0.5 * cw, y_c - 0.85 * row_h), align=TextEntityAlignment.MIDDLE_CENTER
                    )
                elif idx == 4:
                    msp.add_text(str(r["count"]), dxfattribs={"height": txt_h * 0.70, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
                        (cx + 0.5 * cw, ym), align=TextEntityAlignment.MIDDLE_CENTER
                    )
                elif idx == 5:
                    msp.add_text(f"{r['cut_length_m']:.2f}", dxfattribs={"height": txt_h * 0.70, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement(
                        (cx + cw - txt_h * 0.5, ym), align=TextEntityAlignment.MIDDLE_RIGHT
                    )
                elif idx == 6:
                    msp.add_text(f"{r['total_wt_kg']:,.1f}", dxfattribs={"height": txt_h * 0.72, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement(
                        (cx + cw - txt_h * 0.5, ym), align=TextEntityAlignment.MIDDLE_RIGHT
                    )
                cx += cw
            y_c -= row_h
        bbs_bot_min = min(bbs_bot_min, y_c)

    y = bbs_bot_min
    tot_bar_w = bbs_right_max - origin_u
    pt_kg_tot = sum(float(r.get("total_wt_kg") or 0.0) for r in bbs_rows if r.get("steel_class") == "PRESTRESSED_HTS" or str(r.get("role") or "") == "pt_tendon")
    hysd_kg_tot = max(0.0, total_kg - pt_kg_tot)

    # Total Footer Row (with HYSD vs Prestressed HTS LRPC split when PT tendons exist!)
    ftr_h = txt_h * 2.6
    msp.add_lwpolyline([(origin_u, y), (origin_u + tot_bar_w, y), (origin_u + tot_bar_w, y - ftr_h), (origin_u, y - ftr_h)], close=True, dxfattribs={"layer": "TITLEBLOCK"})
    ratio_kg_m3 = total_kg / max(0.1, conc_m3)
    left_ftr = (
        f"CONC: {conc_m3:.2f} m3 | HYSD: {hysd_kg_tot:,.1f} kg | PT LRPC: {pt_kg_tot:,.1f} kg ({ratio_kg_m3:.1f} kg/m3)"
        if pt_kg_tot > 0.1
        else f"TOTAL CONC: {conc_m3:.2f} m3  |  STEEL RATIO: {ratio_kg_m3:.1f} kg/m3"
    )
    msp.add_text(
        left_ftr,
        dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"},
    ).set_placement((origin_u + txt_h * 0.8, y - 0.5 * ftr_h), align=TextEntityAlignment.MIDDLE_LEFT)
    msp.add_text(
        f"TOTAL: {total_kg:,.1f} kg ({total_kg / 1000.0:.3f} MT)",
        dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"},
    ).set_placement((origin_u + tot_bar_w - txt_h * 0.8, y - 0.5 * ftr_h), align=TextEntityAlignment.MIDDLE_RIGHT)
    y -= (ftr_h + txt_h * 2.2)

    # GENERAL SITE NOTES (IRC:112 / IRC:78 / IS:2502 / IS:14268)
    fck_g = int(bridge_p.get("fckG") or 40)
    fck_s = int(bridge_p.get("fckS") or 35)
    steel_g = str(bridge_p.get("rebarGrade") or "Fe500D")
    notes = [
        "1. ALL DIMENSIONS ARE IN MILLIMETERS (1:1 MODELSPACE) AND LEVELS IN METERS UNLESS NOTED OTHERWISE.",
        f"2. CONCRETE: SUPERSTRUCTURE M{fck_g} / SUBSTRUCTURE & FOUNDATION M{fck_s} (M15 PCC 150 THK BELOW FOOTINGS).",
        f"3. REINFORCEMENT: HYSD TMT {steel_g} CONFORMING TO IS:1786; BAR BENDING & HOOKS AS PER IS:2502 & IRC:112-2020.",
        "4. CLEAR COVER: SUPERSTRUCTURE 45mm, PIER/ABUTMENT 50mm, EARTH/FOUNDATION/PILES 75mm (IRC:112 TABLE 14.2).",
        "5. LAP LENGTH = 50xDIA (STAGGERED <= 50% AT ANY SECTION); CLOSED STIRRUPS TO HAVE 135 deg SEISMIC HOOKS (10d).",
        "6. THIS DRAWING SHALL BE READ IN CONJUNCTION WITH GAD & APPROVED MIDAS CIVIL NX DESIGN CALCULATIONS.",
    ]
    if pt_kg_tot > 0.1:
        notes.insert(3, "3A. PRESTRESSING: 15.2mm 7-WIRE LOW-RELAXATION (LRPC) CLASS-II STRANDS (f_pk=1860 MPa) PER IS:14268 & IRC:112; HDPE DUCTS GROUTED.")
    msp.add_text("GENERAL NOTES:-", dxfattribs={"height": txt_h * 0.85, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((origin_u, y), align=TextEntityAlignment.TOP_LEFT)
    msp.add_line((origin_u, y - txt_h * 1.15), (origin_u + txt_h * 11.0, y - txt_h * 1.15), dxfattribs={"layer": "DIM_LINE"})
    y -= txt_h * 1.75
    for nt in notes:
        msp.add_text(_safe_cad_text(nt), dxfattribs={"height": txt_h * 0.62, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((origin_u, y), align=TextEntityAlignment.TOP_LEFT)
        y -= txt_h * 1.35

    return (origin_u, bbs_right_max, y - txt_h, top_v + txt_h * 2.0)


def _draw_optional_formal_titleblock(
    msp: Any,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    txt_h: float,
    title_str: str,
    drg_no: str,
    meta: dict[str, Any],
) -> None:
    """Wrap the entire 1:1 CAD canvas inside a clean NHAI / PWD Consultant Outer Border + Bottom Titleblock Strip."""
    pad = txt_h * 3.2
    tb_h = txt_h * 12.5
    bx0, bx1 = x0 - pad, x1 + pad
    by0, by1 = y0 - pad - tb_h, y1 + pad

    # Double Outer Frame
    msp.add_lwpolyline([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], close=True, dxfattribs={"layer": "TITLEBLOCK"})
    msp.add_lwpolyline([(bx0 - txt_h * 0.6, by0 - txt_h * 0.6), (bx1 + txt_h * 0.6, by0 - txt_h * 0.6), (bx1 + txt_h * 0.6, by1 + txt_h * 0.6), (bx0 - txt_h * 0.6, by1 + txt_h * 0.6)], close=True, dxfattribs={"layer": "BBS_FRAME"})

    # Full-Width Bottom Titleblock Strip
    ty1 = by0 + tb_h
    msp.add_line((bx0, ty1), (bx1, ty1), dxfattribs={"layer": "TITLEBLOCK"})
    w_tot = bx1 - bx0
    splits = [0.0, 0.14, 0.34, 0.54, 0.78, 1.0]
    xs = [bx0 + f * w_tot for f in splits]
    for sx in xs[1:-1]:
        msp.add_line((sx, by0), (sx, ty1), dxfattribs={"layer": "TITLEBLOCK"})

    cons = str(meta.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD").upper()
    client = str(meta.get("client_name") or "STATE PWD (B&R) / HIGHWAY DIVISION").upper()
    proj = str(meta.get("project_title") or "CONSTRUCTION OF ROAD BRIDGE (IRC:6 / IRC:112 / IS:2502)").upper()

    # Cell 1: Revision
    msp.add_text("REV | DATE | ISSUE", dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[0] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    msp.add_line((xs[0], ty1 - txt_h * 3.0), (xs[1], ty1 - txt_h * 3.0), dxfattribs={"layer": "BBS_FRAME"})
    msp.add_text("R0  | NOV 2026 | FOR GFC", dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[0] + txt_h * 0.8, ty1 - txt_h * 4.2), align=TextEntityAlignment.TOP_LEFT)

    # Cell 2: Client (clean 2-line wrap, zero mid-word cutoff!)
    msp.add_text("CLIENT / AUTHORITY:", dxfattribs={"height": txt_h * 0.66, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[1] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    for li, ln in enumerate(_wrap_lines(client, max_chars=28, max_lines=2)):
        msp.add_text(ln, dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[1] + txt_h * 0.8, ty1 - txt_h * (3.9 + li * 2.2)), align=TextEntityAlignment.TOP_LEFT)

    # Cell 3: Design Consultant
    msp.add_text("DESIGN CONSULTANT:", dxfattribs={"height": txt_h * 0.66, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[2] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    for li, ln in enumerate(_wrap_lines(cons, max_chars=28, max_lines=2)):
        msp.add_text(ln, dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[2] + txt_h * 0.8, ty1 - txt_h * (3.9 + li * 1.6)), align=TextEntityAlignment.TOP_LEFT)
    msp.add_text(FIRM_ADDRESS_UPPER if is_firm(cons) else "CIVIL & BRIDGE CONSULTANTS", dxfattribs={"height": txt_h * 0.64, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[2] + txt_h * 0.8, ty1 - txt_h * 7.2), align=TextEntityAlignment.TOP_LEFT)

    # Cell 4: Project & Drawing Title (clean 2-line wrap, zero truncation!)
    msp.add_text("PROJECT & DRAWING TITLE:", dxfattribs={"height": txt_h * 0.66, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[3] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    msp.add_text(_clean_desc(proj, 52), dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[3] + txt_h * 0.8, ty1 - txt_h * 3.6), align=TextEntityAlignment.TOP_LEFT)
    for li, ln in enumerate(_wrap_lines(title_str, max_chars=48, max_lines=2)):
        msp.add_text(ln, dxfattribs={"height": txt_h * 0.76, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[3] + txt_h * 0.8, ty1 - txt_h * (6.1 + li * 2.1)), align=TextEntityAlignment.TOP_LEFT)

    # Cell 5: Drg No, Scale & Sign-off
    msp.add_text(f"DRG NO: {_safe_cad_text(drg_no)}", dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[4] + txt_h * 0.8, ty1 - txt_h * 1.6), align=TextEntityAlignment.TOP_LEFT)
    msp.add_line((xs[4], ty1 - txt_h * 4.0), (xs[5], ty1 - txt_h * 4.0), dxfattribs={"layer": "BBS_FRAME"})
    msp.add_text("SCALE: 1:1 mm MODELSPACE  |  REV: R0", dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[4] + txt_h * 0.8, ty1 - txt_h * 5.2), align=TextEntityAlignment.TOP_LEFT)
    msp.add_line((xs[4], ty1 - txt_h * 7.5), (xs[5], ty1 - txt_h * 7.5), dxfattribs={"layer": "BBS_FRAME"})
    msp.add_text("DESIGNED: CIVIL NX  |  CHK: SR. ENGR  |  APP: AIC", dxfattribs={"height": txt_h * 0.64, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[4] + txt_h * 0.8, ty1 - txt_h * 9.2), align=TextEntityAlignment.TOP_LEFT)


# =============================================================================
# 9. DIRECT DXF-TO-PNG & DXF-TO-PDF RENDERER (ZERO MATPLOTLIB CHART AXES!)
# =============================================================================
def _render_dxf_directly_to_png_and_pdf(
    doc: ezdxf.document.Drawing,
    out_png: Path,
    out_pdf: Path,
    dpi: int = 210,
) -> dict[str, Any]:
    """Render the ACTUAL AutoCAD DXF entities via `ezdxf.addons.drawing` and return exact PNG world bounds for Mouse Cut calibration!"""
    msp = doc.modelspace()
    ext = ez_bbox.extents(msp)
    if ext.has_data:
        x0, y0 = float(ext.extmin.x), float(ext.extmin.y)
        x1, y1 = float(ext.extmax.x), float(ext.extmax.y)
    else:
        x0, y0, x1, y1 = -5000.0, -3000.0, 10000.0, 5000.0

    w_m = max(1000.0, x1 - x0)
    h_m = max(1000.0, y1 - y0)
    pad_x = 0.032 * w_m
    pad_y = 0.045 * h_m
    aspect = (w_m + 2 * pad_x) / max(1.0, (h_m + 2 * pad_y))
    fig_w = 16.5
    fig_h = max(6.8, min(12.2, fig_w / max(0.85, min(2.45, aspect))))

    cfg = Configuration.defaults().with_changes(background_policy=BackgroundPolicy.WHITE)
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=dpi)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_facecolor("white")
    ctx = RenderContext(doc)
    backend = MatplotlibBackend(ax)
    Frontend(ctx, backend, config=cfg).draw_layout(msp, finalize=True)

    fig.set_size_inches(fig_w, fig_h)
    ax.set_position([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(x0 - pad_x, x1 + pad_x)
    ax.set_ylim(y0 - pad_y, y1 + pad_y)
    ax.set_aspect("equal", adjustable="datalim")
    ax.axis("off")

    fig.canvas.draw()
    final_xl = ax.get_xlim()
    final_yl = ax.get_ylim()
    fig.savefig(str(out_png), format="png", dpi=dpi, facecolor="white")
    fig.savefig(str(out_pdf), format="pdf", facecolor="white")
    plt.close(fig)
    return {
        "dxf_xlim": [round(float(final_xl[0]), 2), round(float(final_xl[1]), 2)],
        "dxf_ylim": [round(float(final_yl[0]), 2), round(float(final_yl[1]), 2)],
    }


# =============================================================================
# 10. MAIN ENTRYPOINT (`generate_on_demand_section_or_view_dxf`)
# =============================================================================
def generate_on_demand_section_or_view_dxf(
    payload: dict[str, Any],
    out_dir: Path,
    dpi: int = 200,
) -> dict[str, Any]:
    """Generate submission-grade AutoCAD R2018 `.dxf` + Vector `.pdf` + True-CAD `.png` (With/Without Rebar + Named Mouse Cuts — K-95)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cad_cfg = resolve_cad_2d_settings(payload.get("cad_settings") if isinstance(payload.get("cad_settings"), dict) else None)
    view_type = str(payload.get("view_type") or "cross_section").strip().lower()
    station_ratio = float(payload.get("station_ratio") if payload.get("station_ratio") is not None else 0.50)
    include_rebar = bool(payload.get("include_rebar", True))
    include_bbs = bool(payload.get("include_bbs", True)) and include_rebar
    include_ast_stamp = bool(payload.get("include_ast_stamp", True)) and bool(cad_cfg.get("show_ast_stamp", True)) and include_rebar
    sheet_mode = str(payload.get("sheet_mode") or "modular_1to1").strip().lower()  # "modular_1to1" or "formal_sheet"
    slice_tol_mm = max(80.0, float(payload.get("slice_tol_mm") or 260.0))
    title_meta = payload.get("title_meta") if isinstance(payload.get("title_meta"), dict) else {}
    custom_cut_plane = payload.get("custom_cut_plane") if isinstance(payload.get("custom_cut_plane"), dict) else None
    parent_cut_planes = payload.get("parent_cut_planes") if isinstance(payload.get("parent_cut_planes"), list) else []
    saved_cuts_sheet = payload.get("saved_cuts") if isinstance(payload.get("saved_cuts"), list) else []

    scene = build_3d_assembly_scene(payload)

    is_steel_comp_scene = (
        len(scene["components"]) == 1
        and scene["components"][0] == "tbeam_3g"
        and bool((scene["params_by_comp"].get("tbeam_3g") or {}).get("isSteelComposite"))
    )

    ast_stamp_lines: list[str] = []
    if include_rebar and is_steel_comp_scene:
        st_p = scene["params_by_comp"]["tbeam_3g"]
        ast_stamp_lines.append(
            f"IRC:22 COMPOSITE STEEL PLATE GIRDER (TOP {int(st_p.get('stTopFlgW',420))}x{int(st_p.get('stTopFlgT',25))}, WEB t={int(st_p.get('stWebT',16))}, BOT {int(st_p.get('stBotFlgW',520))}x{int(st_p.get('stBotFlgT',32))}mm) + RCC DECK"
        )
    elif include_ast_stamp and len(scene["components"]) == 1:
        try:
            cid0 = scene["components"][0]
            ast_res = evaluate_studio_segment_ast({
                "component": cid0,
                "params": scene["params_by_comp"][cid0],
                "spray_groups": (scene.get("resolved_sgroups_by_comp") or {}).get(cid0) or payload.get("spray_groups"),
            })
            nearest = min(ast_res["stations"], key=lambda s: abs(s["ratio"] - station_ratio))
            req_b = float(nearest.get("ast_req_bot") or 0.0)
            prov_b = float(nearest.get("ast_prov_bot") or 0.0)
            req_t = float(nearest.get("ast_req_top") or 0.0)
            prov_t = float(nearest.get("ast_prov_top") or 0.0)
            dc_b = (req_b / max(1.0, prov_b)) if req_b > 1.0 else 0.0
            dc_t = (req_t / max(1.0, prov_t)) if req_t > 1.0 else 0.0
            dc_sh = float(nearest.get("dc_shear") or 0.0)
            dc_tot = float(nearest.get("dc") or 0.0)
            unit_s = str(ast_res.get("unit") or "mm2/m")
            if req_t > 1.0 and (req_b <= 1.0 or dc_t > dc_b):
                face_tag, req_show, prov_show, dc_flex_show = "TOP ", req_t, prov_t, dc_t
            else:
                face_tag, req_show, prov_show, dc_flex_show = ("BOT " if req_t > 1.0 else ""), req_b, prov_b, dc_b
            if dc_sh > max(dc_flex_show, 0.01) + 0.02 and dc_sh >= dc_tot - 0.01:
                if req_show > 1.0:
                    ast_stamp_lines.append(
                        f"IRC:112 CHECK @ {nearest['station_label']}: {face_tag}Ast_req={req_show:.0f} vs Ast_prov={prov_show:.0f} {unit_s} (Flex D/C={dc_flex_show:.2f}, Shear D/C={dc_sh:.2f} {nearest['status']})"
                    )
                else:
                    ast_stamp_lines.append(
                        f"IRC:112 SHEAR CHECK @ {nearest['station_label']}: Vu={float(nearest.get('Vu_kN') or 0.0):.0f} kN (Shear D/C={dc_sh:.2f} {nearest['status']})"
                    )
            elif req_show > 1.0:
                ast_stamp_lines.append(
                    f"IRC:112 CHECK @ {nearest['station_label']}: {face_tag}Ast_req={req_show:.0f} vs Ast_prov={prov_show:.0f} {unit_s} (D/C={dc_tot:.2f} {nearest['status']})"
                )
            else:
                gov = max(ast_res["stations"], key=lambda s: max(float(s.get("ast_req_bot") or 0.0), float(s.get("ast_req_top") or 0.0)))
                g_rb, g_pb = float(gov.get("ast_req_bot") or 0.0), float(gov.get("ast_prov_bot") or 0.0)
                g_rt, g_pt = float(gov.get("ast_req_top") or 0.0), float(gov.get("ast_prov_top") or 0.0)
                if g_rt > g_rb:
                    ast_stamp_lines.append(
                        f"IRC:112 CHECK @ {gov['station_label']}: TOP Ast_req={g_rt:.0f} vs Ast_prov={g_pt:.0f} {unit_s} (D/C={float(gov.get('dc') or 0.0):.2f} {gov['status']})"
                    )
                else:
                    ast_stamp_lines.append(
                        f"IRC:112 CHECK @ {gov['station_label']}: Ast_req={g_rb:.0f} vs Ast_prov={g_pb:.0f} {unit_s} (D/C={float(gov.get('dc') or 0.0):.2f} {gov['status']})"
                    )
        except Exception:
            pass

    if custom_cut_plane or view_type == "custom_section":
        cut_rebar = bool(custom_cut_plane.get("with_rebar", include_rebar)) if custom_cut_plane else include_rebar
        include_rebar = cut_rebar
        include_bbs = include_bbs and cut_rebar
        views_to_build = [
            _slice_scene_with_custom_plane(
                scene, custom_cut_plane or {}, slice_tol_mm=slice_tol_mm, cad_settings=cad_cfg, include_rebar=cut_rebar
            )
        ]
    elif view_type == "parent_with_cuts_sheet" and saved_cuts_sheet:
        parent_vt = str(payload.get("parent_view_type") or "plan").strip().lower()
        if parent_vt not in ("plan", "elevation", "side_view"):
            parent_vt = "plan"
        vw_parent = _slice_or_project_view(scene, parent_vt, station_ratio, slice_tol_mm, cad_settings=cad_cfg, include_rebar=include_rebar)
        views_to_build = [vw_parent]
        for sc in saved_cuts_sheet[:6]:
            if isinstance(sc, dict):
                sc_reb = bool(sc.get("with_rebar", include_rebar))
                views_to_build.append(
                    _slice_scene_with_custom_plane(scene, sc, slice_tol_mm=slice_tol_mm, cad_settings=cad_cfg, include_rebar=sc_reb)
                )
    elif view_type == "multi_view_bundle":
        # Standard Indian Bridge GFC 2x2 Layout: [Elevation | Cross-Section] over [Horizontal Plan | IS:2502 BBS + Notes]!
        plan_z_ratio = 0.88 if is_steel_comp_scene else 0.35
        views_to_build = [
            _slice_or_project_view(scene, "elevation", station_ratio, slice_tol_mm, cad_settings=cad_cfg, include_rebar=include_rebar),
            _slice_or_project_view(scene, "cross_section", station_ratio, slice_tol_mm, cad_settings=cad_cfg, include_rebar=include_rebar),
            _slice_or_project_view(scene, "horizontal_plan_section", plan_z_ratio, slice_tol_mm, cad_settings=cad_cfg, include_rebar=include_rebar),
        ]
    else:
        views_to_build = [
            _slice_or_project_view(scene, view_type, station_ratio, slice_tol_mm, cad_settings=cad_cfg, include_rebar=include_rebar)
        ]

    # Calibrate text size from the primary view dimensions so every view looks crisp at plot scale!
    v0_bb = views_to_build[0]["bbox_2d"]
    ref_dim = max(v0_bb[1] - v0_bb[0], v0_bb[3] - v0_bb[2], 3200.0)
    if view_type in ("multi_view_bundle", "parent_with_cuts_sheet"):
        ref_dim = min(ref_dim, 18000.0)
    doc, msp, txt_h = _setup_professional_dxf_doc(ref_scale_mm=ref_dim, cad_settings=cad_cfg)

    all_bounds: list[tuple[float, float, float, float]] = []
    if view_type == "multi_view_bundle" and len(views_to_build) == 3:
        vw_el, vw_xs, vw_pl = views_to_build
        # Row 1 Left: Longitudinal Elevation
        b_el = _draw_professional_view_into_msp(msp, vw_el, scene, origin_u=0.0, origin_v=0.0, txt_h=txt_h, ast_stamp_lines=None, cad_settings=cad_cfg, parent_cut_planes=parent_cut_planes)
        all_bounds.append(b_el)
        # Row 1 Right: Cross-Section A-A (aligned right of Elevation with clean left margin for RL flags + vertical dim!)
        xs_u = b_el[1] + txt_h * 21.0
        b_xs = _draw_professional_view_into_msp(msp, vw_xs, scene, origin_u=xs_u, origin_v=0.0, txt_h=txt_h, ast_stamp_lines=ast_stamp_lines, cad_settings=cad_cfg)
        all_bounds.append(b_xs)
        # Row 2 Left: Horizontal Plan aligned directly BELOW Elevation!
        pl_bb = vw_pl["bbox_2d"]
        pl_h = max(500.0, pl_bb[3] - pl_bb[2])
        pl_v = min(b_el[2], b_xs[2]) - txt_h * 9.0 - pl_h
        b_pl = _draw_professional_view_into_msp(msp, vw_pl, scene, origin_u=0.0, origin_v=pl_v, txt_h=txt_h, ast_stamp_lines=None, cad_settings=cad_cfg, parent_cut_planes=parent_cut_planes)
        all_bounds.append(b_pl)
        # Row 2 Right: IS:2502 BBS + General Notes neatly beside Horizontal Plan!
        if include_bbs and scene["bbs_rows"]:
            bbs_u = max(b_xs[0] + txt_h * 4.0, b_pl[1] + txt_h * 5.0)
            bbs_top = b_pl[3] - txt_h * 1.0
            b_bbs = _draw_professional_bbs_and_notes(
                msp, scene["bbs_rows"], origin_u=bbs_u, top_v=bbs_top,
                conc_m3=scene["conc_vol_m3"], total_kg=scene["total_steel_kg"],
                txt_h=txt_h * 0.92, bridge_p=scene.get("bridge_params") or {},
            )
            all_bounds.append(b_bbs)
    else:
        cursor_u = 0.0
        for idx_v, vw in enumerate(views_to_build):
            stamp = ast_stamp_lines if idx_v == 0 else None
            cuts_for_vw = (saved_cuts_sheet if view_type == "parent_with_cuts_sheet" else parent_cut_planes) if idx_v == 0 else []
            b_l, b_r, b_b, b_t = _draw_professional_view_into_msp(
                msp, vw, scene, origin_u=cursor_u, origin_v=0.0, txt_h=txt_h,
                ast_stamp_lines=stamp, cad_settings=cad_cfg, parent_cut_planes=cuts_for_vw,
            )
            all_bounds.append((b_l, b_r, b_b, b_t))
            cursor_u = b_r + txt_h * 14.0

        # Place Schedule of Reinforcement (IS:2502 Vector BBS) + General Notes cleanly on Right!
        if include_bbs and scene["bbs_rows"]:
            g_l = min(b[0] for b in all_bounds)
            g_r = max(b[1] for b in all_bounds)
            g_b = min(b[2] for b in all_bounds)
            g_t = max(b[3] for b in all_bounds)
            bbs_u = g_r + txt_h * 3.2
            bbs_top = g_t - txt_h * 1.0
            b_bbs = _draw_professional_bbs_and_notes(
                msp, scene["bbs_rows"], origin_u=bbs_u, top_v=bbs_top,
                conc_m3=scene["conc_vol_m3"], total_kg=scene["total_steel_kg"],
                txt_h=txt_h * 0.92, bridge_p=scene.get("bridge_params") or {},
            )
            all_bounds.append(b_bbs)

    fixed_border = sheet_mode == "formal_sheet"
    if fixed_border and all_bounds:
        g_l = min(b[0] for b in all_bounds)
        g_r = max(b[1] for b in all_bounds)
        g_b = min(b[2] for b in all_bounds)
        g_t = max(b[3] for b in all_bounds)
        comp_lbl = "COMPOSITE STEEL PLATE GIRDER & RCC DECK" if is_steel_comp_scene else " + ".join(c.replace("_", " ").upper() for c in scene["components"])
        drg_pfx = str(title_meta.get("drawing_prefix") or "AIC/BRG/2026").strip()
        c_code = "STCP" if is_steel_comp_scene else scene["components"][0].replace("_", "")[:4].upper()
        drg_no = f"{drg_pfx}/{c_code}-R0"
        short_vt = views_to_build[0]["title"].replace("LONGITUDINAL ELEVATION & REINFORCEMENT ARRANGEMENT", "LONGITUDINAL ELEVATION & REBAR")
        _draw_optional_formal_titleblock(
            msp, g_l, g_b, g_r, g_t, txt_h,
            title_str=f"{comp_lbl} - {short_vt}",
            drg_no=drg_no,
            meta=title_meta,
        )

    enforce_cad_dxf_standards(doc)
    aud = doc.audit()
    dxf_errors = len(aud.errors)

    tag = "_".join(scene["components"][:3])
    uid = f"{int(time.time())}_{uuid.uuid4().hex[:5]}"
    cut_slug = ""
    if custom_cut_plane and custom_cut_plane.get("name"):
        cut_slug = "_" + re.sub(r"[^A-Za-z0-9]+", "", str(custom_cut_plane.get("name")))[:14]
    rebar_slug = "" if include_rebar else "_CONC"
    stem = f"PRO_CAD_{tag}_{view_type}{cut_slug}{rebar_slug}_r{int(round(station_ratio * 100)):02d}_{uid}"
    dxf_path = out_dir / f"{stem}.dxf"
    png_path = out_dir / f"{stem}.png"
    pdf_path = out_dir / f"{stem}.pdf"
    doc.saveas(str(dxf_path))

    # Render PNG + Vector PDF DIRECTLY FROM THE ACTUAL AUTOCAD DXF & capture exact pixel-to-mm calibration!
    render_bounds = _render_dxf_directly_to_png_and_pdf(doc, png_path, pdf_path, dpi=dpi)

    v0 = views_to_build[0]
    u0_ax = int(v0.get("u_i", 0))
    v0_ax = int(v0.get("v_i", 2))
    w0_ax = ([ax for ax in (0, 1, 2) if ax not in (u0_ax, v0_ax)] or [1])[0]
    can_draw_cut = (u0_ax in (0, 1, 2) and v0_ax in (0, 1, 2) and u0_ax != v0_ax and view_type not in ("custom_section",))
    view_mapping = {
        "dxf_xlim": render_bounds["dxf_xlim"],
        "dxf_ylim": render_bounds["dxf_ylim"],
        "view_du": round(float(v0.get("_render_du", 0.0)), 2),
        "view_dv": round(float(v0.get("_render_dv", 0.0)), 2),
        "view_bbox_model": [round(float(x), 1) for x in v0["bbox_2d"]],
        "u_axis": u0_ax,
        "v_axis": v0_ax,
        "w_axis": w0_ax,
        "view_type": str(v0.get("view_type") or view_type),
        "can_draw_cut": can_draw_cut,
    }

    total_dots = sum(len(v["cut_dots"]) for v in views_to_build)
    total_lines = sum(len(v["inplane_bars"]) for v in views_to_build)
    return {
        "ok": True,
        "mode": "formal_consultant_sheet" if fixed_border else "1to1_mm_modelspace_no_fixed_border",
        "sheet_mode": sheet_mode,
        "include_rebar": include_rebar,
        "components": scene["components"],
        "view_type": view_type,
        "station_ratio": round(station_ratio, 3),
        "view_titles": [v["title"] for v in views_to_build],
        "view_mapping": view_mapping,
        "dxf_path": str(dxf_path),
        "dxf_filename": dxf_path.name,
        "png_path": str(png_path),
        "png_filename": png_path.name,
        "pdf_path": str(pdf_path),
        "pdf_filename": pdf_path.name,
        "conc_vol_m3": scene["conc_vol_m3"],
        "total_steel_kg": scene["total_steel_kg"] if include_rebar else 0.0,
        "bbs_rows": scene["bbs_rows"] if include_rebar else [],
        "templates_used": scene.get("resolved_tpl_labels") or {},
        "ast_stamp_lines": ast_stamp_lines,
        "cad_settings_applied": cad_cfg,
        "audit": {
            "dxf_version": "R2018",
            "insunits": 4,
            "fixed_sheet_border": fixed_border,
            "dxf_audit_errors": dxf_errors,
            "cut_bar_dots_count": total_dots,
            "inplane_bar_polylines_count": total_lines,
            "concrete_polygons_count": sum(len(v["concrete_polys"]) for v in views_to_build),
            "concrete_hatches_count": len([h for h in msp.query("HATCH") if h.dxf.layer == "CONC_HATCH"]),
            "section_cut_entities": len([e for e in msp if e.dxf.layer == "SECTION_CUT"]),
            "bbs_items_count": len(scene["bbs_rows"]) if include_rebar else 0,
            "associative_dims": len(list(msp.query("DIMENSION"))),
            "circled_callouts": sum(len(v["callouts"]) for v in views_to_build),
        },
    }
