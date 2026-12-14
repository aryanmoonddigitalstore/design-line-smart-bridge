"""Single Canonical Consulting CAD Style & DXF Quality Auditor (v6.93.0 — SSOT).

Lightweight, ezdxf-only source of truth for dual-background-safe AutoCAD ACI pens,
ISO/IRC/IS:2502/SP:34 lineweights, dark TrueColor RGB sanitization, header/layer
enforcement, and post-save DXF quality auditing across ALL drawing engines in
Design Line Smart Bridge.

Core Dual-Background Guarantees (AutoCAD Dark Modelspace + White Paper PDF):
  1. Text, Titles, Notes, Bar Marks, Borders & Titleblock ALWAYS use pure `ACI 7`
     with NO TrueColor `.rgb` override (auto-inverts White on dark AutoCAD screen
     and Black on white paper/PDF plots!).
  2. `$LWDISPLAY = 0` so zoomed-out modelspace views never render rebar as thick blobs;
     ISO lineweights remain cleanly stored on layers for plotting.
  3. Zero dark TrueColor (`luminance < 110`) and zero dark `ACI 5` blue or dark gray
     `ACI 8/250/251/252` on text, labels, water levels, or dimensions.
  4. Zero `const_width > 0.45` ribbons on rebar `LWPOLYLINE`s; rebar thickness is
     governed strictly by ISO BYLAYER lineweight (`<= 0.35 mm`).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf.colors import int2rgb

DARK_RGB_LUMINANCE_THRESHOLD: float = 110.0
FORBIDDEN_TEXT_ACI: frozenset[int] = frozenset({5, 8, 250, 251, 252})
REBAR_LAYER_PREFIXES: tuple[str, ...] = ("REBAR_", "STEEL_", "PT_")
MAX_REBAR_LINEWEIGHT_100MM: int = 35
MAX_REBAR_CONST_WIDTH: float = 0.45
MAX_CRISP_DOT_WIDTH: float = 0.50

# Dual-background-safe AutoCAD ACI pen & ISO lineweight table (hundredths of mm)
# Inspired by structural-drafter/pens.py + IRC / IS:2502 / SP:34 standards.
CANONICAL_ACI_PEN_TABLE: dict[str, dict[str, Any]] = {
    # Text / Titles / Notes / Bar Marks / Borders / Titleblock: pure ACI 7 (auto-inverts!)
    "text":             {"aci": 7,   "lw": 15, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "General text & labels (auto-inverting ACI 7)"},
    "title":            {"aci": 7,   "lw": 20, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "View & sheet titles (ACI 7)"},
    "note":             {"aci": 7,   "lw": 15, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Notes & annotations (ACI 7)"},
    "bar_mark":         {"aci": 7,   "lw": 15, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Bar mark bubbles & callout leaders (ACI 7)"},
    "border":           {"aci": 7,   "lw": 25, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Outer drawing sheet border (ACI 7)"},
    "titleblock":       {"aci": 7,   "lw": 20, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Titleblock frame & table grid (ACI 7)"},
    # Concrete Cut / Outline
    "concrete_outline": {"aci": 7,   "lw": 25, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Concrete cut & outline (ACI 7)"},
    "concrete_cut":     {"aci": 7,   "lw": 25, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Section cut concrete boundary (ACI 7)"},
    # Rebar Main / Steel Main
    "rebar_main":       {"aci": 1,   "lw": 30, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Main flexural/longitudinal rebar (Red ACI 1)"},
    "steel_main":       {"aci": 1,   "lw": 30, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Main structural steel members (Red ACI 1)"},
    # Rebar Stirrup / Links / Distribution / Mesh
    "rebar_stirrup":    {"aci": 4,   "lw": 20, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Stirrups, ties & spirals (Cyan ACI 4)"},
    "rebar_links":      {"aci": 30,  "lw": 20, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Cross-links & secondary shear ties (Orange ACI 30)"},
    "rebar_dist":       {"aci": 4,   "lw": 20, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Distribution / transverse rebar (Cyan ACI 4)"},
    "rebar_mesh":       {"aci": 3,   "lw": 20, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Bursting / end-block mesh rebar (Green ACI 3)"},
    # PT Cable / Tendon
    "pt_cable":         {"aci": 6,   "lw": 30, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Post-tensioning cables & tendons (Magenta ACI 6)"},
    # Dimensions & Range Arrows / Distribution Paths
    "dimension":        {"aci": 3,   "lw": 15, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Associative dimensions & extension lines (Green ACI 3)"},
    "range_arrow":      {"aci": 3,   "lw": 15, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "IS:2502/SP:34 bar distribution range extent (Green ACI 3)"},
    # Centerlines / Water Levels (HFL/LWL) — NEVER dark ACI 5 blue!
    "centerline":       {"aci": 4,   "lw": 13, "linetype": "CENTER",     "const_width": 0.0, "desc": "Centerlines & symmetry axes (Cyan ACI 4)"},
    "water_level":      {"aci": 4,   "lw": 13, "linetype": "DASHED",     "const_width": 0.0, "desc": "HFL / LWL / water levels (Cyan ACI 4)"},
    # Hatch / Hidden / Break Lines — NEVER place text on ACI 8/9!
    "hatch":            {"aci": 9,   "lw": 9,  "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Fine concrete/soil hatch (Light Gray ACI 9)"},
    "hidden":           {"aci": 8,   "lw": 13, "linetype": "DASHED",     "const_width": 0.0, "desc": "Hidden edges & PCC/earth outlines (Gray ACI 8)"},
    "break_line":       {"aci": 8,   "lw": 13, "linetype": "CONTINUOUS", "const_width": 0.0, "desc": "Section break lines (Gray ACI 8)"},
}

# Dual-background-safe ACI reference palette (deliberately excludes ACI 2 yellow & ACI 5 dark blue)
_SAFE_ACI_RGB: dict[int, tuple[int, int, int]] = {
    1:   (210, 35, 35),    # Red
    3:   (20, 155, 70),    # Green
    4:   (15, 165, 185),   # Cyan
    6:   (175, 50, 195),   # Magenta
    7:   (24, 28, 38),     # White/Black auto-inverting
    30:  (225, 110, 25),   # Orange
    140: (20, 145, 225),   # Bright Sky Blue
}

_TEXT_LIKE_ROLES: frozenset[str] = frozenset({
    "text", "title", "note", "notes", "bar_mark", "callout", "leader",
    "border", "titleblock", "dim_text", "concrete", "concrete_outline",
    "concrete_cut", "level_text", "section_mark", "viewport",
})
_DIM_LIKE_ROLES: frozenset[str] = frozenset({
    "dim", "dimension", "dimensions", "dim_line", "range_arrow",
})
_CYAN_LIKE_ROLES: frozenset[str] = frozenset({
    "stirrup", "rebar_stirrup", "rebar_tie", "rebar_dist", "rebar_top_dash",
    "steel_dist", "water", "water_level", "centerline", "north_arrow",
})
_HATCH_LIKE_ROLES: frozenset[str] = frozenset({
    "hatch", "hidden", "break_line", "conc_hatch", "conc_hidden", "table_grid",
})


def rgb_luminance(r: int, g: int, b: int) -> float:
    """Compute ITU-R BT.709 perceptual luminance in [0, 255]."""
    return 0.2126 * float(r) + 0.7152 * float(g) + 0.0722 * float(b)


def parse_hex_rgb(hex_color: str, default: tuple[int, int, int] = (30, 41, 59)) -> tuple[int, int, int]:
    """Parse `#RRGGBB` or `#RGB` hex string into `(r, g, b)` tuple."""
    s = str(hex_color or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))
    if re.fullmatch(r"#[0-9a-fA-F]{3}", s):
        return (int(s[1] * 2, 16), int(s[2] * 2, 16), int(s[3] * 2, 16))
    return default


def infer_cad_role_from_layer_name(layer_name: str) -> str:
    """Infer canonical CAD pen role from an AutoCAD layer name."""
    u = str(layer_name or "").strip().upper()
    if not u or u == "0":
        return "text"
    if "HATCH" in u:
        return "hatch"
    if "HIDDEN" in u or "PCC" in u or "EARTH" in u or "FILTER" in u:
        return "hidden"
    if "BREAK" in u:
        return "break_line"
    if "WATER" in u or "HFL" in u or "LWL" in u:
        return "water_level"
    if "CENTER" in u or u == "CL":
        return "centerline"
    if "RANGE" in u:
        return "range_arrow"
    if u in ("DIM", "DIMS", "DIM_LINE", "DIMENSIONS") or u.startswith("DIM_"):
        return "dim"
    if "PT_" in u or "TENDON" in u or "CABLE" in u:
        return "pt_cable"
    if "STIRRUP" in u or "REBAR_TIE" in u or "TIE" in u:
        return "rebar_stirrup"
    if "TOP_DASH" in u or "DIST" in u:
        return "rebar_dist"
    if "REBAR_SKIN" in u:
        return "rebar_skin"
    if "REBAR_SEC" in u or "REBAR_MESH" in u or "REBAR_LINK" in u:
        return "rebar_sec"
    if "REBAR_" in u:
        return "rebar_main"
    if "STEEL_MAIN" in u:
        return "steel_main"
    if "STEEL_" in u:
        return "rebar_dist"
    if "BAR_MARK" in u or "CALLOUT" in u or "LEADER" in u:
        return "bar_mark"
    if "TITLE" in u:
        return "title"
    if "BORDER" in u:
        return "border"
    if "TEXT" in u or "NOTE" in u or "LEVEL_TEXT" in u:
        return "text"
    if "NORTH" in u:
        return "north_arrow"
    if "CONC" in u or "SUBSTRUCTURE" in u or "FOUNDATION" in u or "PILE" in u:
        return "concrete_outline"
    return "text"


def sanitize_hex_for_autocad_aci(hex_color: str, role: str = "text") -> int:
    """Map any CSS hex color to a dual-background-safe pure AutoCAD ACI index.

    Guarantees:
      - Dark hexes (`#0F172A`, `#1E293B`, `#0369A1`, luminance < 110) map to
        pure auto-inverting `ACI 7` (for text/border/callout/concrete) or crisp
        `ACI 3` / `ACI 4` / `ACI 140` (for dims/stirrups/water) or semantic
        saturated rebar ACI (`1`, `3`, `4`, `6`, `30`).
      - NEVER returns `ACI 5` (dark blue), `ACI 2` (yellow), or dark TrueColor RGB.
      - NEVER returns `ACI 8`/`9` unless `role` is explicitly hatch/hidden/break_line.
    """
    r, g, b = parse_hex_rgb(hex_color)
    lum = rgb_luminance(r, g, b)
    cmax = max(r, g, b)
    cmin = min(r, g, b)
    delta = cmax - cmin
    role_l = str(role or "text").strip().lower()

    if role_l in _HATCH_LIKE_ROLES:
        return 9 if "hatch" in role_l else 8

    # Text, borders, titleblock, callouts, bar marks, concrete: dark or neutral -> pure ACI 7!
    if role_l in _TEXT_LIKE_ROLES:
        if lum < DARK_RGB_LUMINANCE_THRESHOLD or delta < 45:
            return 7

    # Dimensions & range arrows: always crisp Green (3), Cyan (4), or Bright Sky Blue (140)
    if role_l in _DIM_LIKE_ROLES:
        if lum < DARK_RGB_LUMINANCE_THRESHOLD or delta < 45:
            if g >= r + 20 and g >= b:
                return 3
            if b >= r + 20 and g >= 70:
                return 4
            if b >= r + 25 and b >= g + 25:
                return 140
            return 3

    # Stirrups, links, distribution bars, water levels, centerlines: Cyan (4) / Orange (30) / Green (3)
    if role_l in _CYAN_LIKE_ROLES:
        if lum < DARK_RGB_LUMINANCE_THRESHOLD or delta < 45:
            if r >= 160 and g >= 60 and b < 90:
                return 30
            if g >= r + 25 and g >= b + 10:
                return 3
            return 4

    # Saturated semantic hue classification for rebar / PT / steel / bright colors
    if delta >= 40:
        # Red-dominant (e.g. #C81E1E, #B91C1C)
        if r >= g + 35 and r >= b + 35:
            if g >= 85 and b < 80:
                return 30  # Orange
            return 1       # Red
        # Green-dominant (e.g. #0F8A43)
        if g >= r + 25 and g >= b + 15:
            return 3       # Green
        # Purple / Magenta (e.g. #9333EA)
        if r >= 90 and b >= 120 and g < min(r, b):
            return 6       # Magenta
        # Cyan / Teal (e.g. #0E7490, #0369A1)
        if g >= 80 and b >= 80 and r < 85:
            return 4       # Cyan
        # Blue-dominant (e.g. #1D4ED8): map to Bright Sky Blue (140) or Cyan (4) — NEVER dark ACI 5!
        if b >= r + 35 and b >= g + 20:
            return 4 if role_l in _CYAN_LIKE_ROLES else 140

    # Neutral dark or monochrome fallback
    if lum < DARK_RGB_LUMINANCE_THRESHOLD or delta < 40:
        return 7

    # Bright general color -> nearest safe ACI in _SAFE_ACI_RGB
    best_aci = 7
    best_d2 = 1e12
    for aci, (ar, ag, ab) in _SAFE_ACI_RGB.items():
        d2 = (r - ar) ** 2 + (g - ag) ** 2 + (b - ab) ** 2
        if d2 < best_d2:
            best_d2 = d2
            best_aci = aci
    return best_aci


def _safe_aci_for_layer(layer_name: str, rgb: tuple[int, int, int] | None = None, cur_aci: int = 7) -> int:
    """Resolve a dual-background-safe ACI for an existing layer during enforcement."""
    role = infer_cad_role_from_layer_name(layer_name)
    if rgb is not None:
        r, g, b = rgb
        hex_str = f"#{r:02X}{g:02X}{b:02X}"
        return sanitize_hex_for_autocad_aci(hex_str, role=role)
    if role in _DIM_LIKE_ROLES:
        return cur_aci if cur_aci in (3, 4, 140, 150) else 3
    if role in _CYAN_LIKE_ROLES:
        return cur_aci if cur_aci in (3, 4, 30, 140) else 4
    if role in _HATCH_LIKE_ROLES:
        return 9 if role == "hatch" else 8
    pen = CANONICAL_ACI_PEN_TABLE.get(role)
    if pen:
        return int(pen["aci"])
    return 7


def _is_crisp_cut_bar_dot(ent: Any, cw: float) -> bool:
    """Return True if LWPOLYLINE is a crisp 2-vertex closed circular cut-bar dot (bulge=±1, width<=0.50)."""
    if cw > MAX_CRISP_DOT_WIDTH:
        return False
    try:
        if not bool(ent.closed):
            return False
        pts = list(ent.get_points("xyb"))
        if len(pts) != 2:
            return False
        return abs(float(pts[0][2])) >= 0.99 and abs(float(pts[1][2])) >= 0.99
    except Exception:
        return False


def enforce_cad_dxf_standards(
    doc: Any,
    *,
    enrich_for_ai: bool = False,
    ai_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Enforce dual-background consulting CAD standards on an in-memory ezdxf Document.

    Actions:
      1. Sets `doc.header["$LWDISPLAY"] = 0`.
      2. Strips dark TrueColor (`luminance < 110`) from every layer and assigns pure safe ACI.
      3. Upgrades any dark `ACI 5` / `8` / `250..252` layer holding `TEXT`/`MTEXT` to pure `ACI 7`.
      4. Ensures all entity layers in modelspace are declared in `doc.layers`.
      5. Caps any `REBAR_*` / `STEEL_*` / `PT_*` layer lineweight to `<= 35` (0.35 mm).
    """
    doc.header["$LWDISPLAY"] = 0

    stripped_dark_rgb: list[str] = []
    upgraded_text_layers: list[str] = []
    capped_rebar_lw: list[str] = []
    declared_missing: list[str] = []

    # 1. Ensure all modelspace entity layers exist in doc.layers and collect text-bearing layers
    declared_lc: dict[str, Any] = {lyr.dxf.name.lower(): lyr for lyr in doc.layers}
    text_layers_lc: set[str] = set()
    msp = doc.modelspace()
    for ent in msp:
        lname = str(ent.dxf.get("layer", "0") or "0")
        ll = lname.lower()
        if ll not in declared_lc:
            role = infer_cad_role_from_layer_name(lname)
            pen = CANONICAL_ACI_PEN_TABLE.get(role, CANONICAL_ACI_PEN_TABLE["text"])
            new_lyr = doc.layers.add(lname, color=int(pen["aci"]), lineweight=int(pen["lw"]))
            declared_lc[ll] = new_lyr
            declared_missing.append(lname)
        if ent.dxftype() in ("TEXT", "MTEXT"):
            text_layers_lc.add(ll)

    # 2. Audit and sanitize every layer
    for lyr in doc.layers:
        lname = str(lyr.dxf.name)
        ll = lname.lower()
        lu = lname.upper()

        # Strip dark TrueColor (luminance < 110)
        if lyr.dxf.hasattr("true_color"):
            try:
                rgb = int2rgb(int(lyr.dxf.true_color))
                lum = rgb_luminance(rgb[0], rgb[1], rgb[2])
            except Exception:
                rgb = (0, 0, 0)
                lum = 0.0
            if lum < DARK_RGB_LUMINANCE_THRESHOLD:
                lyr.dxf.discard("true_color")
                cur_aci = abs(int(lyr.dxf.get("color", 7)))
                lyr.dxf.color = _safe_aci_for_layer(lname, rgb=rgb, cur_aci=cur_aci)
                stripped_dark_rgb.append(lname)

        # Ensure text-bearing layers never sit on dark/unreadable ACI (5, 8, 250, 251, 252)
        cur_aci = abs(int(lyr.dxf.get("color", 7)))
        if ll in text_layers_lc and cur_aci in FORBIDDEN_TEXT_ACI:
            lyr.dxf.color = 7
            lyr.dxf.discard("true_color")
            upgraded_text_layers.append(lname)
        elif cur_aci == 5 and any(k in lu for k in ("WATER", "CENTER", "DIM", "TITLE", "TEXT", "NORTH", "STEEL", "REBAR")):
            lyr.dxf.color = _safe_aci_for_layer(lname, rgb=None, cur_aci=7)
            lyr.dxf.discard("true_color")

        # Cap REBAR_* / STEEL_* / PT_* layer lineweight to <= 35 (0.35 mm)
        if lu.startswith(REBAR_LAYER_PREFIXES):
            lw = int(lyr.dxf.get("lineweight", -3))
            if lw > MAX_REBAR_LINEWEIGHT_100MM:
                lyr.dxf.lineweight = MAX_REBAR_LINEWEIGHT_100MM
                capped_rebar_lw.append(lname)

    result: dict[str, Any] = {
        "lwdisplay": int(doc.header.get("$LWDISPLAY", 0)),
        "stripped_dark_rgb_layers": sorted(stripped_dark_rgb),
        "upgraded_text_layers": sorted(upgraded_text_layers),
        "capped_rebar_lw_layers": sorted(capped_rebar_lw),
        "declared_missing_layers": sorted(declared_missing),
    }
    if enrich_for_ai:
        try:
            from app.dxf_ai_explainer import enrich_dxf_for_ai

            meta_in = ai_meta if isinstance(ai_meta, dict) else {}
            guide = enrich_dxf_for_ai(
                doc,
                sheet_id=str(meta_in.get("sheet_id") or ""),
                generator=str(meta_in.get("generator") or ""),
                bridge_summary=str(meta_in.get("bridge_summary") or ""),
                parametric_inputs=meta_in.get("parametric_inputs") if isinstance(meta_in.get("parametric_inputs"), dict) else None,
                write_sidecars=False,
                save_dxf=False,
            )
            result["ai_guide_meta"] = guide.get("meta") or {}
        except Exception:
            pass
    return result


def finalize_dxf_for_export(
    doc: Any,
    *,
    sheet_id: str = "",
    generator: str = "",
    bridge_summary: str = "",
    parametric_inputs: dict[str, Any] | None = None,
    enrich_for_ai: bool = True,
) -> dict[str, Any]:
    """Run canonical dual-background CAD standard enforcement followed by K-259 AI DXF enrichment."""
    cad_res = enforce_cad_dxf_standards(doc, enrich_for_ai=False)
    ai_guide: dict[str, Any] | None = None
    if enrich_for_ai:
        from app.dxf_ai_explainer import enrich_dxf_for_ai

        ai_guide = enrich_dxf_for_ai(
            doc,
            sheet_id=sheet_id,
            generator=generator,
            bridge_summary=bridge_summary,
            parametric_inputs=parametric_inputs,
            write_sidecars=False,
            save_dxf=False,
        )
    return {"cad_standards": cad_res, "ai_guide": ai_guide}


def audit_dxf_quality(dxf_path: str | Path | Any) -> dict[str, Any]:
    """Re-open a saved DXF via `ezdxf.readfile` (or inspect an open `ezdxf.Drawing`) and run the 5 canonical CAD quality checks.

    Checks:
      1. `lwdisplay`: `$LWDISPLAY` header value (expected `0`)
      2. `dark_rgb_layers`: layers carrying dark TrueColor (`luminance < 110`)
      3. `dark_text_layers`: layers holding `TEXT`/`MTEXT` with `ACI in (5, 8, 250, 251, 252)` or dark TrueColor
      4. `undeclared_layers`: modelspace entity layers missing from `doc.layers`
      5. `thick_rebar_polylines`: rebar `LWPOLYLINE`s with `const_width > 0.45`
      6. `ok`: `True` ONLY when all 5 checks pass cleanly!
    """
    if hasattr(dxf_path, "modelspace") and hasattr(dxf_path, "layers") and hasattr(dxf_path, "header"):
        doc = dxf_path
    else:
        doc = ezdxf.readfile(str(dxf_path))
    lwdisplay = int(doc.header.get("$LWDISPLAY", 0))

    layer_map: dict[str, Any] = {}
    dark_rgb_layers: list[str] = []
    for lyr in doc.layers:
        lname = str(lyr.dxf.name)
        layer_map[lname.lower()] = lyr
        if lyr.dxf.hasattr("true_color"):
            try:
                rgb = int2rgb(int(lyr.dxf.true_color))
                if rgb_luminance(rgb[0], rgb[1], rgb[2]) < DARK_RGB_LUMINANCE_THRESHOLD:
                    dark_rgb_layers.append(lname)
            except Exception:
                dark_rgb_layers.append(lname)

    dark_text_layers_set: set[str] = set()
    undeclared_layers_set: set[str] = set()
    thick_rebar_polylines = 0

    msp = doc.modelspace()
    for ent in msp:
        etype = ent.dxftype()
        lname = str(ent.dxf.get("layer", "0") or "0")
        ll = lname.lower()

        if ll not in layer_map:
            undeclared_layers_set.add(lname)

        if etype in ("TEXT", "MTEXT"):
            is_dark = False
            # Entity-level TrueColor override
            if ent.dxf.hasattr("true_color"):
                try:
                    rgb = int2rgb(int(ent.dxf.true_color))
                    if rgb_luminance(rgb[0], rgb[1], rgb[2]) < DARK_RGB_LUMINANCE_THRESHOLD:
                        is_dark = True
                except Exception:
                    is_dark = True
            ec = int(ent.dxf.get("color", 256))
            if ec not in (0, 256):
                if abs(ec) in FORBIDDEN_TEXT_ACI:
                    is_dark = True
            else:
                lyr = layer_map.get(ll)
                if lyr is not None:
                    if lyr.dxf.hasattr("true_color"):
                        try:
                            rgb = int2rgb(int(lyr.dxf.true_color))
                            if rgb_luminance(rgb[0], rgb[1], rgb[2]) < DARK_RGB_LUMINANCE_THRESHOLD:
                                is_dark = True
                        except Exception:
                            is_dark = True
                    l_aci = abs(int(lyr.dxf.get("color", 7)))
                    if l_aci in FORBIDDEN_TEXT_ACI:
                        is_dark = True
            if is_dark:
                dark_text_layers_set.add(lname)

        if etype == "LWPOLYLINE" and lname.upper().startswith(REBAR_LAYER_PREFIXES):
            cw = float(ent.dxf.get("const_width", 0.0) or 0.0)
            if cw > MAX_REBAR_CONST_WIDTH and not _is_crisp_cut_bar_dot(ent, cw):
                thick_rebar_polylines += 1

    dark_rgb_sorted = sorted(set(dark_rgb_layers))
    dark_text_sorted = sorted(dark_text_layers_set)
    undeclared_sorted = sorted(undeclared_layers_set)

    ok = (
        lwdisplay == 0
        and len(dark_rgb_sorted) == 0
        and len(dark_text_sorted) == 0
        and len(undeclared_sorted) == 0
        and thick_rebar_polylines == 0
    )

    return {
        "ok": ok,
        "lwdisplay": lwdisplay,
        "dark_rgb_layers": dark_rgb_sorted,
        "dark_text_layers": dark_text_sorted,
        "undeclared_layers": undeclared_sorted,
        "thick_rebar_polylines": thick_rebar_polylines,
    }
