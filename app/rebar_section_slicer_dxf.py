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
    mm_to_dxf_lineweight,
    rebar_role_hex_color,
    rebar_role_lineweight_mm,
    resolve_cad_2d_settings,
)
from app.rebar_spray_engine import (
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
    ("WATER_LEVEL",    5, "DASHED",     15),  # HFL dashed blue
    ("SCOUR_LINE",     1, "DASHED",     15),  # IRC:78 Max Scour Level dashed red
    ("CENTERLINE",     1, "CENTER",     13),  # C/L dash-dot axis
    ("BREAK_LINE",     8, "CONTINUOUS", 18),  # AutoCAD zig-zag break line
    ("REBAR_MAIN",     1, "CONTINUOUS", 18),  # Main steel — constant crisp weight, color distinguishes role (K-94)
    ("REBAR_SEC",      3, "CONTINUOUS", 18),  # Secondary / curtailed steel (green)
    ("REBAR_STIRRUP",  5, "CONTINUOUS", 18),  # Stirrups / ties / spirals (blue)
    ("REBAR_SKIN",     6, "CONTINUOUS", 18),  # Skin / links / lacers (violet)
    ("REBAR_TOP_DASH", 4, "DASHED",     18),  # Top / far-face steel (cyan dashed)
    ("REBAR_DOT",      1, "CONTINUOUS", 18),  # Cut-bar piercing dots
    ("BAR_MARK",       7, "CONTINUOUS", 15),  # Bar mark callouts & narrow-arrow leaders
    ("DIM_LINE",       4, "CONTINUOUS", 13),  # Multi-tier associative dimensions
    ("RANGE_ARROW",    5, "CONTINUOUS", 15),  # Zone stirrup/distribution range lines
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
    doc.header["$LWDISPLAY"] = 1 if cfg.get("show_lineweights", True) else 0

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
            apply_layer_color_and_lw(lyr, "#B91C1C", 0.35, monochrome=is_mono)
        elif lname == "BAR_MARK":
            apply_layer_color_and_lw(lyr, str(cfg.get("callout_color") or "#1E293B"), 0.15, monochrome=is_mono)
        elif lname == "DIM_LINE":
            apply_layer_color_and_lw(lyr, str(cfg.get("dim_color") or "#0369A1"), 0.13, monochrome=is_mono)
        elif is_mono:
            lyr.dxf.color = 7

    if "ENG_ARIAL" not in doc.styles:
        doc.styles.add("ENG_ARIAL", font="arial.ttf")

    d_txt_sc = float(cfg.get("dim_text_scale") or 1.0)
    d_arr_sc = float(cfg.get("dim_arrow_scale") or 0.85)
    d_ext_sc = float(cfg.get("dim_ext_scale") or 1.0)
    d_col_aci = 7 if is_mono else hex_to_aci(str(cfg.get("dim_color") or "#0369A1"), fallback=4)
    d_txt_aci = 7 if is_mono else hex_to_aci(str(cfg.get("dim_text_color") or "#0F172A"), fallback=7)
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
            # Heavy orthogonal end tick along cut line
            bar_a = (ex, ey)
            bar_b = (ex - out_sgn * tx * end_bar, ey - out_sgn * ty * end_bar)
            msp.add_lwpolyline([bar_a, bar_b], dxfattribs={"layer": "SECTION_CUT", "const_width": max(18.0, txt_h * 0.22)})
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
    d_col = 7 if is_mono else hex_to_aci(str(cfg.get("dim_color") or "#0369A1"), fallback=4)
    t_col = 7 if is_mono else hex_to_aci(str(cfg.get("dim_text_color") or "#0F172A"), fallback=7)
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


def _add_range_arrow_h(msp: Any, x0: float, x1: float, y: float, label: str, txt_h: float) -> None:
    """Crisp SP:34 bar distribution range arrow (`|<--- T12 @ 100 c/c (END ZONE) --->|`)."""
    if abs(x1 - x0) < 250.0:
        return
    xa, xb = min(x0, x1), max(x0, x1)
    tk = txt_h * 0.55
    msp.add_line((xa, y), (xb, y), dxfattribs={"layer": "RANGE_ARROW"})
    for xp in (xa, xb):
        msp.add_line((xp, y - tk), (xp, y + tk), dxfattribs={"layer": "RANGE_ARROW"})
        msp.add_line((xp - 0.55 * tk, y - 0.55 * tk), (xp + 0.55 * tk, y + 0.55 * tk), dxfattribs={"layer": "RANGE_ARROW"})
    msp.add_text(_safe_cad_text(label), dxfattribs={"height": txt_h * 0.72, "style": "ENG_ARIAL", "layer": "RANGE_ARROW"}).set_placement(
        (0.5 * (xa + xb), y + txt_h * 0.28), align=TextEntityAlignment.BOTTOM_CENTER
    )


def _add_range_arrow_v(msp: Any, x: float, y0: float, y1: float, label: str, txt_h: float, side: str = "left") -> None:
    if abs(y1 - y0) < 250.0:
        return
    ya, yb = min(y0, y1), max(y0, y1)
    tk = txt_h * 0.55
    msp.add_line((x, ya), (x, yb), dxfattribs={"layer": "RANGE_ARROW"})
    for yp in (ya, yb):
        msp.add_line((x - tk, yp), (x + tk, yp), dxfattribs={"layer": "RANGE_ARROW"})
        msp.add_line((x - 0.55 * tk, yp - 0.55 * tk), (x + 0.55 * tk, yp + 0.55 * tk), dxfattribs={"layer": "RANGE_ARROW"})
    sgn = -1.0 if side == "left" else 1.0
    align = TextEntityAlignment.MIDDLE_RIGHT if side == "left" else TextEntityAlignment.MIDDLE_LEFT
    msp.add_text(_safe_cad_text(label), dxfattribs={"height": txt_h * 0.72, "style": "ENG_ARIAL", "layer": "RANGE_ARROW"}).set_placement(
        (x + sgn * txt_h * 0.65, 0.5 * (ya + yb)), align=align
    )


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
        d_tip = max(750.0, 0.52 * cd)
        r_half = 0.22 * cl
        poly = [
            (-0.5 * cl, cd - d_tip), (-r_half, 0.0), (r_half, 0.0),
            (0.5 * cl, cd - d_tip), (0.5 * cl, cd), (-0.5 * cl, cd),
        ]
        prisms.append({"kind": "extrude_y", "poly_xz": poly, "y0": -0.5 * cw, "y1": 0.5 * cw, "void": False, "tag": "cap"})
        # Bearing Pedestals & Bearings aligned 1:1 with live 3D bearings.y_positions_m!
        ped_hw = 0.5 * float(p.get("pedW", 680.0))
        ped_hl = 0.5 * float(p.get("pedL", 680.0))
        ped_h = float(p.get("pedH", 350.0))
        brg_hw = 0.5 * float(p.get("brgW", 450.0))
        brg_hl = 0.5 * float(p.get("brgL", 450.0))
        brg_h = float(p.get("brgH", 150.0))
        raw_bys = p.get("brgYmm")
        if isinstance(raw_bys, list) and raw_bys:
            ped_xs = [float(v) for v in raw_bys]
        else:
            n_ped = 3 if cl < 9500 else 4
            sp_p = (cl - 1600.0) / max(1, n_ped - 1)
            ped_xs = [-0.5 * (n_ped - 1) * sp_p + i * sp_p for i in range(n_ped)]
        twin_off = float(p.get("pierTwinOff", 450.0))
        brg_ys = (0.0,) if (p.get("isContinuous") or twin_off < 10.0 or cw < 1500.0) else (-twin_off, +twin_off)
        for px in ped_xs:
            for by_c in brg_ys:
                prisms.append({"kind": "box", "x0": px - ped_hw, "x1": px + ped_hw, "y0": by_c - ped_hl, "y1": by_c + ped_hl, "z0": cd, "z1": cd + ped_h, "void": False, "layer": "BEARING_PED", "tag": "ped"})
                prisms.append({"kind": "box", "x0": px - brg_hw, "x1": px + brg_hw, "y0": by_c - brg_hl, "y1": by_c + brg_hl, "z0": cd + ped_h, "z1": cd + ped_h + brg_h, "void": False, "layer": "BEARING_PED", "tag": "brg"})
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
        px = float(p.get("pcX", 5400))
        py = float(p.get("pcY", 5400))
        pd = float(p.get("pcD", 1600))
        pdia = float(p.get("pileDia", 1200))
        prisms.append({"kind": "box", "x0": -0.5 * px, "x1": 0.5 * px, "y0": -0.5 * py, "y1": 0.5 * py, "z0": 0.0, "z1": pd, "void": False, "tag": "pcap"})
        prisms.append({"kind": "box", "x0": -0.5 * px - 150.0, "x1": 0.5 * px + 150.0, "y0": -0.5 * py - 150.0, "y1": 0.5 * py + 150.0, "z0": -150.0, "z1": 0.0, "void": False, "layer": "PCC_BED", "tag": "pcc"})
        for pdom in get_sub_domain_instances_mm("pile_cap", p, 75.0, "pile_shaft"):
            z_toe = min(-4200.0, float(pdom["z0"]) - 75.0)
            prisms.append({"kind": "cyl_z", "cx": float(pdom["cx"]), "cy": float(pdom["cy"]), "r": 0.5 * pdia, "z0": z_toe, "z1": 0.0, "void": False, "tag": "pile"})
    elif cid == "open_footing":
        fx = float(p.get("ftX", 4800))
        fy = float(p.get("ftY", 8200))
        fd = float(p.get("ftD", 1200))
        ped_w = float(p.get("pedW", 1600))
        prisms.append({"kind": "box", "x0": -0.5 * fx, "x1": 0.5 * fx, "y0": -0.5 * fy, "y1": 0.5 * fy, "z0": 0.0, "z1": fd, "void": False, "tag": "footing"})
        prisms.append({"kind": "box", "x0": -0.5 * ped_w, "x1": 0.5 * ped_w, "y0": -0.325 * fy, "y1": 0.325 * fy, "z0": fd, "z1": fd + 550.0, "void": False, "tag": "ped_stub"})
        prisms.append({"kind": "box", "x0": -0.5 * fx - 150.0, "x1": 0.5 * fx + 150.0, "y0": -0.5 * fy - 150.0, "y1": 0.5 * fy + 150.0, "z0": -150.0, "z1": 0.0, "void": False, "layer": "PCC_BED", "tag": "pcc"})
    elif cid == "well_caisson":
        wd = float(p.get("wellDia", 7000))
        st = float(p.get("steinT", p.get("steiningT", 1100)))
        wh = float(p.get("wellH", 14000))
        cd = float(p.get("capD", 1800))
        ro = 0.5 * wd
        ri = max(500.0, ro - st)
        prisms.append({"kind": "cyl_z", "cx": 0.0, "cy": 0.0, "r": ro, "z0": 0.0, "z1": wh + cd, "void": False, "tag": "well"})
        prisms.append({"kind": "cyl_z", "cx": 0.0, "cy": 0.0, "r": ri, "z0": 0.0, "z1": wh, "void": True, "tag": "void"})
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
        return pr["cx"] - pr["r"], pr["cx"] + pr["r"], pr["cy"] - pr["r"], pr["cy"] + pr["r"], pr["z0"], pr["z1"]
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
                z_cursor = float(p.get("pcD", 1600))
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
    dp = max(600.0, float(fnd.get("Dp") or 1.0) * 1000.0)
    pt = float(fnd.get("pitch_trans_m") or 0.0) * 1000.0
    pl = float(fnd.get("pitch_long_m") or 0.0) * 1000.0
    cap_x = float(fnd.get("cap_l_trans_m") or 5.4) * 1000.0
    cap_y = float(fnd.get("cap_w_long_m") or 5.4) * 1000.0
    if nt > 1 and pt <= 10.0:
        pt = (cap_x - dp - 800.0) / (nt - 1)
    if nl > 1 and pl <= 10.0:
        pl = (cap_y - dp - 800.0) / (nl - 1)
    xs = [round(-0.5 * (nt - 1) * pt + ix * pt, 1) for ix in range(nt)] if nt > 1 else [0.0]
    ys = [round(-0.5 * (nl - 1) * pl + iy * pl, 1) for iy in range(nl)] if nl > 1 else [0.0]
    return [[x, y] for iy, y in enumerate(ys) for x in xs]


def _map_bridge_params_to_studio(
    cid: str,
    bridge_p: dict[str, Any],
    geo3d: dict[str, Any] | None = None,
    use_abut_fnd: bool = False,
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
            base.update({
                "capL": round(float(pier0.get("cap_l_trans_m") or max(6.4, W / 1000.0 - 0.6)) * 1000.0),
                "capW": round(float(pier0.get("cap_w_long_m") or 2.20) * 1000.0),
                "capD": round(float(pier0.get("cap_h_m") or 1.40) * 1000.0),
                "pedW": round(float(brg.get("ped_w_m") or 0.68) * 1000.0),
                "pedL": round(float(brg.get("ped_l_m") or 0.68) * 1000.0),
                "pedH": round(float(brg.get("ped_h_m") or 0.35) * 1000.0),
                "brgW": round(float(brg.get("brg_w_m") or 0.45) * 1000.0),
                "brgL": round(float(brg.get("brg_l_m") or 0.45) * 1000.0),
                "brgH": round(float(brg.get("brg_h_m") or 0.15) * 1000.0),
                "pierTwinOff": round(float(brg.get("pier_twin_offset_m") or 0.45) * 1000.0),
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
            fnd = (abut0.get("foundation") if (use_abut_fnd or not pier0) else pier0.get("foundation")) or {}
            if fnd.get("kind") == "pile":
                centers = _compute_pile_centers_mm(fnd)
                base.update({
                    "pcX": round(float(fnd.get("cap_l_trans_m") or 5.4) * 1000.0),
                    "pcY": round(float(fnd.get("cap_w_long_m") or 5.0) * 1000.0),
                    "pcD": round(float(fnd.get("cap_h_m") or 1.5) * 1000.0),
                    "pileDia": round(float(fnd.get("Dp") or 1.0) * 1000.0),
                    "pileLen": round(max(4000.0, float(fnd.get("pile_len_m") or 12.0) * 1000.0)),
                    "nPiles": len(centers),
                    "pileCentersMm": centers,
                })
        elif cid == "open_footing":
            fnd = (abut0.get("foundation") if (use_abut_fnd or not pier0) else pier0.get("foundation")) or {}
            if fnd:
                base.update({
                    "ftX": round(float(fnd.get("cap_l_trans_m") or 8.0) * 1000.0),
                    "ftY": round(float(fnd.get("cap_w_long_m") or 4.8) * 1000.0),
                    "ftD": round(float(fnd.get("cap_h_m") or 1.2) * 1000.0),
                })
        elif cid == "well_caisson":
            fnd = (abut0.get("foundation") if (use_abut_fnd or not pier0) else pier0.get("foundation")) or {}
            if fnd.get("kind") == "well":
                d_out = float(fnd.get("D_outer_m") or 6.0) * 1000.0
                d_in = float(fnd.get("D_inner_m") or 4.4) * 1000.0
                base.update({
                    "wellDia": round(d_out),
                    "steinT": round(max(500.0, 0.5 * (d_out - d_in))),
                    "wellH": round(max(4000.0, float(fnd.get("well_len_m") or 12.0) * 1000.0)),
                    "capD": round(float(fnd.get("cap_h_m") or 1.6) * 1000.0),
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
    return base


def _compute_scene_rl_origin_m(
    comp_list: list[str],
    params_by_comp: dict[str, dict[str, Any]],
    offsets: dict[str, tuple[float, float, float]],
    geo3d: dict[str, Any] | None,
    bridge_p: dict[str, Any],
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
    single_cover_ov = payload.get("cover_mm")

    use_abut_fnd = (preset == "abutment_assembly") or ("abutment" in comp_list and "pier_cap" not in comp_list and "pier_circ" not in comp_list and "pier_rect" not in comp_list)
    params_by_comp: dict[str, dict[str, Any]] = {}
    for cid in comp_list:
        base_p = _map_bridge_params_to_studio(cid, bridge_p, geo3d=geo3d, use_abut_fnd=use_abut_fnd)
        if len(comp_list) == 1 and single_params_ov:
            base_p.update({k: v for k, v in single_params_ov.items() if v is not None})
        elif isinstance(params_override_map.get(cid), dict):
            base_p.update(params_override_map[cid])
        params_by_comp[cid] = base_p

    offsets = _default_stack_offsets(comp_list, params_by_comp)
    rl_origin_m = _compute_scene_rl_origin_m(comp_list, params_by_comp, offsets, geo3d, bridge_p)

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

    for cid in comp_list:
        dx, dy, dz = offsets[cid]
        b_key = STUDIO_TO_BRIDGE_KEY.get(cid, "rcc_girder")
        ov_sg = single_spray_ov if (len(comp_list) == 1 and single_spray_ov) else None
        ov_cov = float(single_cover_ov) if (len(comp_list) == 1 and single_cover_ov is not None) else None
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
        ev = evaluate_spray_groups_3d(cid, prms, cov, sgroups, max_vis_per_instance=420)
        total_conc_m3 += float(ev.get("concrete_m3") or concrete_volume_m3(cid, prms))
        total_steel_kg += float(ev.get("total_steel_kg") or 0.0)
        has_tpl_pt = any(str(ge.get("role") or "").lower() == "pt_tendon" for ge in (ev.get("groups_eval") or []))

        rotate_ab_90 = (cid == "abutment" and len(comp_list) >= 2)
        for pr in _component_concrete_prisms_mm(cid, prms):
            # When the active template already provides parametric `pt_tendon` cables, skip hardcoded `pt_duct_y` to avoid duplicates!
            if has_tpl_pt and pr.get("kind") == "pt_duct_y":
                continue
            pr_use = _rotate_prism_z_neg90(pr) if rotate_ab_90 else pr
            tp = _translate_prism(pr_use, dx, dy, dz)
            tp["component"] = cid
            all_prisms.append(tp)

        ltr = _COMP_LETTER.get(cid, "M")
        for ge in ev.get("groups_eval") or []:
            shifted_polys = []
            for poly in (ge.get("polylines_3d_mm") or []):
                if len(poly) < 2:
                    continue
                if rotate_ab_90:
                    shifted_polys.append([(pt[1] + dx, -pt[0] + dy, pt[2] + dz) for pt in poly])
                else:
                    shifted_polys.append([(pt[0] + dx, pt[1] + dy, pt[2] + dz) for pt in poly])
            if len(comp_list) == 1:
                mark_full = str(ge["mark"])[:4]
            else:
                if str(ge.get("role") or "").lower() == "pt_tendon":
                    _letter_seq["PT"] = _letter_seq.get("PT", 0) + 1
                    mark_full = f"PT{_letter_seq['PT']}"
                else:
                    _letter_seq[ltr] = _letter_seq.get(ltr, 0) + 1
                    mark_full = f"{ltr}{_letter_seq[ltr]}"
            raw_desc = str(ge.get("desc") or "Rebar")
            if cid == "pile_cap" and re.search(r"4\s*[xX×]\s*(?:DIA|Ø|ø)\s*\d+", raw_desc, flags=re.IGNORECASE):
                n_pl_lbl = int(prms.get("nPiles") or len(prms.get("pileCentersMm") or []) or 4)
                d_pl_lbl = int(round(float(prms.get("pileDia") or 1200)))
                raw_desc = re.sub(r"4\s*[xX×]\s*(?:DIA|Ø|ø)\s*\d+", f"{n_pl_lbl}xDIA {d_pl_lbl}", raw_desc, flags=re.IGNORECASE)
            all_bar_groups.append({
                "component": cid,
                "mark": mark_full,
                "role": str(ge.get("role") or "main"),
                "desc": raw_desc,
                "shape": str(ge.get("shape") or "00"),
                "dia_mm": float(ge.get("dia_mm") or 16.0),
                "alt_dia_mm": float(ge.get("alt_dia_mm") or 0.0),
                "steel_class": str(ge.get("steel_class") or "UNTENSIONED_HYSD"),
                "zone_tag": str(ge.get("zone_tag") or ""),
                "pt_spec_label": str(ge.get("pt_spec_label") or ""),
                "duct_dia_mm": int(ge.get("duct_dia_mm") or 0),
                "count": int(ge.get("sprayed_count") or len(shifted_polys)),
                "gap_label": str(ge.get("gap_label") or ""),
                "cut_length_m": float(ge.get("cut_length_m") or 0.0),
                "unit_wt_kg_m": float(ge.get("unit_wt_kg_m") or 0.0),
                "total_wt_kg": float(ge.get("total_wt_kg") or 0.0),
                "drafting_2d": dict(ge.get("drafting_2d") or {}) if isinstance(ge.get("drafting_2d"), dict) else {},
                "polylines_3d": shifted_polys,
            })
            bbs_rows.append({
                "component": cid,
                "template": tpl_lbl,
                "mark": mark_full,
                "role": str(ge.get("role") or "main"),
                "desc": raw_desc,
                "shape": str(ge.get("shape") or "00"),
                "dia_mm": float(ge.get("dia_mm") or 16.0),
                "steel_class": str(ge.get("steel_class") or "UNTENSIONED_HYSD"),
                "zone_tag": str(ge.get("zone_tag") or ""),
                "pt_spec_label": str(ge.get("pt_spec_label") or ""),
                "count": int(ge.get("sprayed_count") or 0),
                "gap_label": str(ge.get("gap_label") or ""),
                "cut_length_m": float(ge.get("cut_length_m") or 0.0),
                "unit_wt_kg_m": float(ge.get("unit_wt_kg_m") or 0.0),
                "total_wt_kg": float(ge.get("total_wt_kg") or 0.0),
            })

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
    pcc_rects: list[tuple[float, float, float, float]] = []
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
                    pcc_rects.append((min(us), max(us), min(vs), max(vs)))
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
            z0 = max(pile_trunc_z, float(pr["z0"])) if (pile_trunc_z is not None and w_parent == 2) else float(pr["z0"])
            z1 = float(pr["z1"])
            if is_vertical_plane:
                dist_c = abs((cx - p0_3d[0]) * n_3d[0] + (cy - p0_3d[1]) * n_3d[1])
                if dist_c < r - 2.0:
                    hw_c = math.sqrt(max(0.0, r * r - dist_c * dist_c))
                    s_c = (cx - p0_3d[0]) * t_3d[0] + (cy - p0_3d[1]) * t_3d[1]
                    conc_polys.append({
                        "pts": [(round(s_c - hw_c, 1), round(z0, 1)), (round(s_c + hw_c, 1), round(z0, 1)), (round(s_c + hw_c, 1), round(z1, 1)), (round(s_c - hw_c, 1), round(z1, 1))],
                        "void": is_void, "is_cut": True, "layer": lay, "tag": tag,
                    })
                    if pile_trunc_z is not None and float(pr["z0"]) < pile_trunc_z and tag == "pile":
                        break_lines_h.append((round(s_c - hw_c, 1), round(s_c + hw_c, 1), pile_trunc_z))
            elif abs(n_3d[2]) > 0.05:
                # Oblique ellipse cut across vertical cylinder!
                e_pts: list[tuple[float, float]] = []
                for step_i in range(48):
                    ang = 2.0 * PI * step_i / 48.0
                    px_c = cx + r * math.cos(ang)
                    py_c = cy + r * math.sin(ang)
                    pz_c = p0_3d[2] - ((px_c - p0_3d[0]) * n_3d[0] + (py_c - p0_3d[1]) * n_3d[1]) / n_3d[2]
                    if z0 - 2.0 <= pz_c <= z1 + 2.0:
                        e_pts.append(_proj_sw((px_c, py_c, pz_c)))
                if len(e_pts) >= 3:
                    conc_polys.append({"pts": e_pts, "void": is_void, "is_cut": True, "layer": lay, "tag": tag})
        else:
            bx0, bx1, by0, by1, bz0, bz1 = _prism_bbox(pr)
            poly2 = _slice_box_3d(bx0, bx1, by0, by1, bz0, bz1)
            if len(poly2) >= 3:
                conc_polys.append({"pts": poly2, "void": is_void, "is_cut": True, "layer": lay, "tag": tag})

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
            for poly in grp["polylines_3d"]:
                if len(poly) < 2:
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
                        pts2 = [_proj_sw(pt) for pt in poly]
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

    if view_type == "cross_section":
        is_sec, c_ax, u_i, v_i = True, 1, 0, 2
        c_val = float(cut_coord_override) if cut_coord_override is not None else (ymin + ratio * (ymax - ymin))
        v_title = custom_title or (
            f"CROSS-SECTION A-A @ {ratio:.2f} L (Y = {c_val:.0f} mm)"
            if include_rebar
            else f"CONCRETE CROSS-SECTION A-A @ {ratio:.2f} L (Y = {c_val:.0f} mm)"
        )
    elif view_type == "longitudinal_section":
        is_sec, c_ax, u_i, v_i = True, 0, 1, 2
        c_val = float(cut_coord_override) if cut_coord_override is not None else (xmin + ratio * (xmax - xmin))
        v_title = custom_title or (
            f"LONGITUDINAL SECTION B-B @ {ratio:.2f} W (X = {c_val:.0f} mm)"
            if include_rebar
            else f"CONCRETE LONGITUDINAL SECTION B-B @ {ratio:.2f} W (X = {c_val:.0f} mm)"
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
    pcc_rects: list[tuple[float, float, float, float]] = []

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
                pcc_rects.append((u0, u1, bz0, bz1))
                continue
            u0, u1 = [bx0, _clip_y(by0), bz0][u_i], [bx1, _clip_y(by1), bz1][u_i]
            v0, v1 = [bx0, by0, _clip_z(bz0)][v_i], [bx1, by1, _clip_z(bz1)][v_i]
            conc_polys.append({"pts": [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], "void": is_void, "is_cut": is_sec and tag not in ("wc", "cb", "ped", "brg"), "layer": lay, "tag": tag})
        elif k == "cyl_z":
            cx, cy, r, z0, z1 = pr["cx"], pr["cy"], pr["r"], _clip_z(pr["z0"]), _clip_z(pr["z1"])
            if {u_i, v_i} == {0, 1}:
                cu, cv = (cx, cy) if u_i == 0 else (cy, cx)
                pts = [(cu + r * math.cos(2 * PI * i / 48), cv + r * math.sin(2 * PI * i / 48)) for i in range(48)]
                conc_polys.append({"pts": pts, "void": is_void, "is_cut": is_sec, "circle": (cu, cv, r), "layer": lay, "tag": tag})
            else:
                c_perp = cy if c_ax == 1 else cx
                u_ctr = cx if u_i == 0 else cy
                if is_sec:
                    dist = abs(c_val - c_perp)
                    if dist >= r - 2.0:
                        continue
                    half_w = math.sqrt(max(0.0, r * r - dist * dist))
                else:
                    half_w = r
                conc_polys.append({"pts": [(u_ctr - half_w, z0), (u_ctr + half_w, z0), (u_ctr + half_w, z1), (u_ctr - half_w, z1)], "void": is_void, "is_cut": is_sec, "layer": lay, "tag": tag})
                if pile_trunc_z is not None and pr["z0"] < pile_trunc_z and tag == "pile":
                    break_lines_h.append((u_ctr - half_w, u_ctr + half_w, pile_trunc_z))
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
            # --- SECTION CUT MODE: Template-aware piercing dots + SINGLE clean closest in-plane bar! ---
            seen_dots: set[tuple[int, int]] = set()
            inplane_candidates: list[tuple[float, list[tuple[float, float]]]] = []
            duct_d_mm = int(grp.get("duct_dia_mm") or 0)

            def _scan_section_polys(ignore_d2d_filter: bool = False) -> None:
                for poly in polys_3d:
                    if len(poly) < 2:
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
                        c_vals = [pt[c_ax] for pt in poly]
                        c_mid = 0.5 * (min(c_vals) + max(c_vals))
                        c_span = max(c_vals) - min(c_vals)
                        dist_c = abs(c_mid - c_val)
                        if dist_c <= slice_tol_mm and c_span <= max(320.0, slice_tol_mm * 1.4):
                            pts_2d = [(round(_clip_y(pt[u_i]) if u_i == 1 else pt[u_i], 1), round(_clip_z(pt[v_i]), 1)) for pt in poly]
                            inplane_candidates.append((dist_c, pts_2d))

            _scan_section_polys(ignore_d2d_filter=False)
            if not seen_dots and not inplane_candidates and use_d2d and d2d_repr in ("dot", "profile"):
                # Safety net (K-99): never lose a bar or its Bar Mark if template view axis differs from slice cut!
                _scan_section_polys(ignore_d2d_filter=True)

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
            # --- FULL ORTHOGRAPHIC ELEVATION / PLAN MODE: Template drafting_2d + Clean SP:34 Drafting! ---
            proj_bars: list[list[tuple[float, float]]] = []
            seen_sig: set[tuple[int, int, int, int]] = set()
            for poly in polys_3d:
                if len(poly) < 2:
                    continue
                pts_2d = []
                for pt in poly:
                    pu = _clip_y(pt[u_i]) if u_i == 1 else pt[u_i]
                    pv = _clip_z(pt[v_i])
                    if pile_trunc_z is not None and v_i == 2 and pt[2] < pile_trunc_z - 50.0:
                        continue
                    if junc_half_y is not None and u_i == 1 and abs(pt[1]) > junc_half_y + 50.0:
                        continue
                    pts_2d.append((round(pu, 1), round(pv, 1)))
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
                p_last = paired[-1][1]
                u_min_a = min(min(p[0] for p in p_first), min(p[0] for p in p_last))
                u_max_a = max(max(p[0] for p in p_first), max(p[0] for p in p_last))
                v_min_a = min(min(p[1] for p in p_first), min(p[1] for p in p_last))
                v_max_a = max(max(p[1] for p in p_first), max(p[1] for p in p_last))
                zone_ranges.append({
                    "horiz": horiz_spread,
                    "u0": u_min_a, "u1": u_max_a, "v0": v_min_a, "v1": v_max_a,
                    "label": f"[{mark}] T{int(dia)} @ {grp['gap_label']} (N={grp['count']})",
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

    # 7. SP:34 Zone Distribution Range Arrows (ONLY when `include_rebar` is True!)
    top_range_y = origin_v + h_v + txt_h * 2.2
    drawn_zone_ranges = False
    if include_rebar:
        for zr in view["zone_ranges"][:3]:
            if zr["horiz"]:
                _add_range_arrow_h(msp, zr["u0"] + du, zr["u1"] + du, top_range_y, zr["label"], txt_h)
                top_range_y += txt_h * 2.2
                drawn_zone_ranges = True
    # Explicit 3-Zone Stirrup Spacing Brackets on Longitudinal Superstructure Elevations when not already drawn
    if (
        include_rebar
        and not drawn_zone_ranges
        and view["u_i"] == 1
        and view["v_i"] == 2
        and len(scene["components"]) == 1
        and scene["components"][0] in ("tbeam_3g", "psci_girder", "psc_box_1cell")
        and w_v >= 6000.0
    ):
        tie_grp = next((g for g in (scene.get("groups_flat") or []) if str(g.get("role") or "") == "tie"), None)
        if tie_grp:
            gp_d = int(tie_grp.get("dia_mm") or 12)
            g_lbl = str(tie_grp.get("gap_label") or "@100/175 c/c")
            u_q1 = origin_u + 0.25 * w_v
            u_q3 = origin_u + 0.75 * w_v
            _add_range_arrow_h(msp, origin_u, u_q1, top_range_y, f"0.25L END T{gp_d} {g_lbl}", txt_h * 0.90)
            _add_range_arrow_h(msp, u_q1, u_q3, top_range_y, f"0.50L MID ZONE", txt_h * 0.90)
            _add_range_arrow_h(msp, u_q3, origin_u + w_v, top_range_y, f"0.25L END T{gp_d} {g_lbl}", txt_h * 0.90)
            top_range_y += txt_h * 2.4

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
    elif view["u_i"] == 0 and cid0 == "pile_cap" and len(scene["components"]) == 1:
        pxs = sorted(set(round(float(d["cx"]), 0) for d in get_sub_domain_instances_mm("pile_cap", p0, 75.0, "pile_shaft")))
        if len(pxs) >= 2:
            sub_xs = [umin, *pxs, umax]
    elif view["u_i"] == 0 and cid0 == "open_footing" and len(scene["components"]) == 1:
        hp = 0.5 * float(p0.get("pedW", 1600))
        if umin < -hp - 120.0 and umax > hp + 120.0:
            sub_xs = [umin, -hp, hp, umax]
    elif view["u_i"] == 0 and cid0 == "well_caisson" and len(scene["components"]) == 1:
        ro_w = 0.5 * float(p0.get("wellDia", 7000))
        st_w = float(p0.get("steinT", p0.get("steiningT", 1100)))
        ri_w = max(500.0, ro_w - st_w)
        sub_xs = [-ro_w, -ri_w, ri_w, ro_w]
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
            cand_zs.extend([round(z_off0, 0), round(z_off0 + float(p0.get("ftD", 1200)), 0)])
        elif cid0 == "well_caisson":
            cand_zs.append(round(z_off0 + float(p0.get("wellH", 14000)), 0))
        cand_zs.append(round(vmax, 0))
        for zv in sorted(set(z for z in cand_zs if vmin - 2.0 <= z <= vmax + 2.0)):
            if not z_stops or (zv - z_stops[-1]) > max(180.0, txt_h * 1.4):
                z_stops.append(zv)
        if len(z_stops) >= 2 and abs(z_stops[-1] - vmax) > 40.0:
            z_stops[-1] = round(vmax, 0)

    if len(z_stops) >= 3:
        inner_dim_x = origin_u - max(txt_h * 2.4, 340.0)
        left_dim_x = inner_dim_x - max(txt_h * 2.6, 360.0)
        for zi in range(len(z_stops) - 1):
            _add_dim_v(msp, origin_u, z_stops[zi] + dv, z_stops[zi + 1] + dv, inner_dim_x, txt_h, cad_settings=cfg)
        _add_dim_v(msp, origin_u, origin_v, origin_v + true_h_v, left_dim_x, txt_h, cad_settings=cfg)
    else:
        left_dim_x = origin_u - max(txt_h * 3.8, 460.0)
        _add_dim_v(msp, origin_u, origin_v, origin_v + true_h_v, left_dim_x, txt_h, cad_settings=cfg)

    flag_x = left_dim_x - txt_h * 1.9
    if view["v_i"] == 2 and bool(cfg.get("show_level_flags", True)):
        rl_orig = scene.get("rl_origin_m")
        if rl_orig is not None:
            # Exact true 3D Reduced Levels matching live 3D bridge (`FRL`, `Soffit`, `Cap`, `Pile Toe`)!
            top_rl = float(rl_orig) + vmax / 1000.0
            bot_rl = float(rl_orig) + vmin / 1000.0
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

    ldr_knee_x = origin_u + w_v + max(txt_h * 4.0, 480.0)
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

    # Render ALL BBS rows (NEVER truncate Bar Marks on Full Assembly drawings — auto-split into 2 side-by-side panels if > 24 rows!)
    max_per_col = 24
    chunks = [bbs_rows[:max_per_col], bbs_rows[max_per_col:48]] if len(bbs_rows) > max_per_col else [bbs_rows]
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
            msp.add_text(cname, dxfattribs={"height": txt_h * 0.72, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement(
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
                    msp.add_text(_safe_cad_text(str(r["gap_label"])[:24]), dxfattribs={"height": txt_h * 0.62, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement(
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
        dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "DIM_LINE"},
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
    msp.add_text("GENERAL NOTES:-", dxfattribs={"height": txt_h * 0.85, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement((origin_u, y), align=TextEntityAlignment.TOP_LEFT)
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
    msp.add_text("REV | DATE | ISSUE", dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement((xs[0] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    msp.add_line((xs[0], ty1 - txt_h * 3.0), (xs[1], ty1 - txt_h * 3.0), dxfattribs={"layer": "BBS_FRAME"})
    msp.add_text("R0  | NOV 2026 | FOR GFC", dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[0] + txt_h * 0.8, ty1 - txt_h * 4.2), align=TextEntityAlignment.TOP_LEFT)

    # Cell 2: Client (clean 2-line wrap, zero mid-word cutoff!)
    msp.add_text("CLIENT / AUTHORITY:", dxfattribs={"height": txt_h * 0.66, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement((xs[1] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    for li, ln in enumerate(_wrap_lines(client, max_chars=28, max_lines=2)):
        msp.add_text(ln, dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[1] + txt_h * 0.8, ty1 - txt_h * (3.9 + li * 2.2)), align=TextEntityAlignment.TOP_LEFT)

    # Cell 3: Design Consultant
    msp.add_text("DESIGN CONSULTANT:", dxfattribs={"height": txt_h * 0.66, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement((xs[2] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    for li, ln in enumerate(_wrap_lines(cons, max_chars=28, max_lines=2)):
        msp.add_text(ln, dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[2] + txt_h * 0.8, ty1 - txt_h * (3.9 + li * 1.6)), align=TextEntityAlignment.TOP_LEFT)
    msp.add_text(FIRM_ADDRESS_UPPER if is_firm(cons) else "CIVIL & BRIDGE CONSULTANTS", dxfattribs={"height": txt_h * 0.64, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[2] + txt_h * 0.8, ty1 - txt_h * 7.2), align=TextEntityAlignment.TOP_LEFT)

    # Cell 4: Project & Drawing Title (clean 2-line wrap, zero truncation!)
    msp.add_text("PROJECT & DRAWING TITLE:", dxfattribs={"height": txt_h * 0.66, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement((xs[3] + txt_h * 0.8, ty1 - txt_h * 1.4), align=TextEntityAlignment.TOP_LEFT)
    msp.add_text(_clean_desc(proj, 52), dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[3] + txt_h * 0.8, ty1 - txt_h * 3.6), align=TextEntityAlignment.TOP_LEFT)
    for li, ln in enumerate(_wrap_lines(title_str, max_chars=48, max_lines=2)):
        msp.add_text(ln, dxfattribs={"height": txt_h * 0.76, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[3] + txt_h * 0.8, ty1 - txt_h * (6.1 + li * 2.1)), align=TextEntityAlignment.TOP_LEFT)

    # Cell 5: Drg No, Scale & Sign-off
    msp.add_text(f"DRG NO: {_safe_cad_text(drg_no)}", dxfattribs={"height": txt_h * 0.78, "style": "ENG_ARIAL", "layer": "TEXT_TITLE"}).set_placement((xs[4] + txt_h * 0.8, ty1 - txt_h * 1.6), align=TextEntityAlignment.TOP_LEFT)
    msp.add_line((xs[4], ty1 - txt_h * 4.0), (xs[5], ty1 - txt_h * 4.0), dxfattribs={"layer": "BBS_FRAME"})
    msp.add_text("SCALE: 1:1 mm MODELSPACE  |  REV: R0", dxfattribs={"height": txt_h * 0.68, "style": "ENG_ARIAL", "layer": "TEXT_NOTE"}).set_placement((xs[4] + txt_h * 0.8, ty1 - txt_h * 5.2), align=TextEntityAlignment.TOP_LEFT)
    msp.add_line((xs[4], ty1 - txt_h * 7.5), (xs[5], ty1 - txt_h * 7.5), dxfattribs={"layer": "BBS_FRAME"})
    msp.add_text("DESIGNED: CIVIL NX  |  CHK: SR. ENGR  |  APP: AIC", dxfattribs={"height": txt_h * 0.64, "style": "ENG_ARIAL", "layer": "DIM_LINE"}).set_placement((xs[4] + txt_h * 0.8, ty1 - txt_h * 9.2), align=TextEntityAlignment.TOP_LEFT)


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
                "spray_groups": payload.get("spray_groups") or (scene.get("resolved_sgroups_by_comp") or {}).get(cid0),
            })
            nearest = min(ast_res["stations"], key=lambda s: abs(s["ratio"] - station_ratio))
            ast_stamp_lines.append(
                f"IRC:112 CHECK @ {nearest['station_label']}: Ast_req={nearest['ast_req_bot']:.0f} vs Ast_prov={nearest['ast_prov_bot']:.0f} {ast_res['unit']} (D/C={nearest['dc']:.2f} {nearest['status']})"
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
