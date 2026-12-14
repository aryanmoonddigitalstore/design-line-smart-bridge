"""Unified 2D CAD Drawing Settings & Presets (v6.24.0 / K-94).

Single source of truth for ALL 2D drafting engines in Design Line Smart Bridge:
  1. Stage-3 1:1 3D-Synced Slicer (`app/rebar_section_slicer_dxf.py`)
  2. Stage-3 Formal 9-Sheet Consultant GFC (`gfc_engine/formal_cad.py` + `app/gfc_live_rebar_overlay.py`)
  3. Rebar Studio 2D Multi-View DXF (`app/rebar_2d_gfc_dxf.py`)
  4. Rebar Studio Live 2D SVG (`frontend/rebar_2d_gfc_engine.js`)

Key K-94 Consultant Standards:
  - Constant crisp rebar lineweight across all bar diameters (`0.18 mm` default) — color differentiates bar roles only.
  - Sleek narrow closed-filled arrowheads (`narrow_arrow`, aspect `0.20`) on bar-mark callout leaders instead of oversized label dots.
  - Constant crisp cut-bar dot sizing (with configurable diameter, scale, fill & color-by-role mode).
  - Full `DIMSTYLE` controls (arrow style, arrow size, text height, units, precision, text placement, colors).
  - Template-driven `drafting_2d` view-representation toggle + SP:34 stirrup elevation modes.
"""

from __future__ import annotations

import copy
import re
from typing import Any

# Valid ISO / AutoCAD DXF lineweight steps (in hundredths of mm)
VALID_DXF_LINEWEIGHTS_100MM: tuple[int, ...] = (5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 60, 70)

# Approximate dual-background-safe AutoCAD ACI palette for clean HEX -> ACI fallback mapping
# (Excludes ACI 5 dark blue & ACI 2 yellow so labels/bars remain legible on BOTH dark AutoCAD & white PDF!)
_ACI_REF_RGB: dict[int, tuple[int, int, int]] = {
    1: (210, 30, 30),    # Red
    3: (15, 145, 65),    # Green
    4: (14, 155, 175),   # Cyan / Teal
    6: (155, 45, 185),   # Magenta / Purple
    7: (20, 24, 34),     # Black / White (auto-inverting ACI 7)
    30: (215, 95, 20),   # Orange
    140: (15, 130, 210), # Bright Sky Blue
}

DEFAULT_CAD_2D_SETTINGS: dict[str, Any] = {
    "preset": "irc_pwd_clean",
    # Global Plot Style
    "plot_theme": "color_white",         # "color_white" | "monochrome_ctb"
    "show_lineweights": False,           # DXF $LWDISPLAY (0 = crisp screen default; plotting uses layer lineweights!)
    # 1. Rebar Lines & Colors (K-94: Constant crisp thickness; color differentiates roles!)
    "bar_lineweight_mode": "constant",   # "constant" | "by_role"
    "bar_lineweight_mm": 0.18,           # Uniform DXF bar lineweight (mm), default 0.18 mm
    "bar_svg_stroke_px": 1.35,           # Uniform SVG stroke width (px) in live 2D preview
    "concrete_lineweight_mm": 0.30,      # Concrete outline DXF lineweight (mm)
    "bar_color_main": "#C81E1E",         # Main flexural / tension bars (Crimson Red)
    "bar_color_sec": "#0F8A43",          # Secondary / curtailed / distribution bars (Emerald Green)
    "bar_color_stirrup": "#1D4ED8",      # Stirrups / ties / spirals (Royal Blue)
    "bar_color_skin": "#9333EA",         # Skin / side-face / links (Violet)
    "bar_color_top_dash": "#0E7490",     # Top / far-face bars (Teal Cyan)
    "bar_color_dot": "#C81E1E",          # Uniform cut-bar dot color (used when bar_dot_color_mode='uniform')
    "top_bar_linetype": "DASHED",        # "DASHED" | "CONTINUOUS"
    # 2. Cut-Bar Dots (Section Piercing Bars)
    "bar_dot_mode": "constant",          # "constant" | "proportional"
    "bar_dot_dia_mm": 22.0,              # Constant 1:1 model-space dot diameter (mm)
    "bar_dot_paper_mm": 0.62,            # Constant paper-space dot diameter (mm) on Formal A3 GFC sheets
    "bar_dot_scale": 1.0,                # Global scale multiplier (0.4 .. 2.0)
    "bar_dot_fill": "solid",             # "solid" | "hollow"
    "bar_dot_color_mode": "by_role",     # "by_role" | "uniform"
    # 3. Callout Leaders, Narrow Arrowheads & Bar-Mark Bubbles (K-94)
    "callout_leader_tip": "narrow_arrow",  # "narrow_arrow" | "open_arrow" | "arch_tick" | "micro_dot" | "none"
    "callout_arrow_length_scale": 1.0,     # Multiplier on leader arrowhead length (0.5 .. 2.0)
    "callout_arrow_aspect": 0.20,          # Half-width / length ratio (0.12 .. 0.38) -> ~22 deg sleek narrow arrow
    "callout_bubble_shape": "circle",      # "circle" | "hexagon" | "none"
    "callout_bubble_scale": 0.88,          # Bubble radius scale (0.55 .. 1.50)
    "callout_text_scale": 0.95,            # Callout spec text height scale (0.65 .. 1.50)
    "callout_color": "#1E293B",            # White-paper SVG color (auto-sanitized to pure ACI 7 in DXF; never dark TrueColor!)
    "callout_show_shape_tag": True,        # Append template drafting_2d shape tag (e.g. [U-Bar], [135° Tie])
    # 4. Dimension Styles (DIMSTYLE)
    "dim_arrow_style": "narrow_arrow",   # "narrow_arrow" | "arch_tick" | "closed_arrow" | "small_dot"
    "dim_text_scale": 1.0,               # Dimension text height multiplier (0.65 .. 1.60)
    "dim_arrow_scale": 0.85,             # Dimension tick / arrow size multiplier (0.45 .. 1.80)
    "dim_color": "#0369A1",              # Dimension lines & ticks (auto-sanitized to crisp ACI 4/3/140 in DXF)
    "dim_text_color": "#0F172A",         # Dimension numeral text (auto-sanitized to pure ACI 7 in DXF; never dark TrueColor!)
    "dim_text_pos": "above",             # "above" (dimtad=1) | "centered" (dimtad=0)
    "dim_units": "mm",                   # "mm" | "m"
    "dim_precision": 0,                  # Decimal places (0 .. 3)
    "dim_ext_scale": 1.0,                # Extension line offset/overshoot scale (0.5 .. 1.8)
    # 5. Template Drafting Intelligence & Visibility
    "use_template_drafting_2d": True,    # Use template `drafting_2d` per-view dot/profile/zone rules
    "stirrup_elev_mode": "sp34_representative",  # "sp34_representative" | "all_stirrups" | "range_arrow_only"
    "show_concrete_hatch": False,        # False default on reinforcement drawings (SP:34)
    "show_centerlines": True,
    "show_level_flags": True,
    "show_ast_stamp": True,
}

CAD_2D_PRESETS: dict[str, dict[str, Any]] = {
    "irc_pwd_clean": {
        "label": "IRC / PWD Clean Standard (Default)",
        "desc": "Constant 0.18 mm color-coded bars, sleek narrow arrowheads, crisp constant cut-bar dots & clean SP:34 dimensions.",
        "overrides": {
            "preset": "irc_pwd_clean",
            "plot_theme": "color_white",
            "bar_lineweight_mode": "constant",
            "bar_lineweight_mm": 0.18,
            "bar_svg_stroke_px": 1.35,
            "concrete_lineweight_mm": 0.30,
            "bar_dot_mode": "constant",
            "bar_dot_dia_mm": 22.0,
            "bar_dot_paper_mm": 0.62,
            "bar_dot_scale": 1.0,
            "bar_dot_fill": "solid",
            "bar_dot_color_mode": "by_role",
            "callout_leader_tip": "narrow_arrow",
            "callout_arrow_length_scale": 1.0,
            "callout_arrow_aspect": 0.20,
            "callout_bubble_shape": "circle",
            "callout_bubble_scale": 0.88,
            "callout_text_scale": 0.95,
            "dim_arrow_style": "narrow_arrow",
            "dim_text_scale": 1.0,
            "dim_arrow_scale": 0.85,
            "use_template_drafting_2d": True,
            "stirrup_elev_mode": "sp34_representative",
            "show_concrete_hatch": False,
        },
    },
    "ultra_fine_cad": {
        "label": "Ultra-Fine Dense Cage CAD (0.13 mm)",
        "desc": "Razor-thin 0.13 mm bars, smaller cut-bar dots & ultra-narrow arrowheads for congested pier-caps & PSC anchorages.",
        "overrides": {
            "preset": "ultra_fine_cad",
            "plot_theme": "color_white",
            "bar_lineweight_mode": "constant",
            "bar_lineweight_mm": 0.13,
            "bar_svg_stroke_px": 1.05,
            "concrete_lineweight_mm": 0.25,
            "bar_dot_mode": "constant",
            "bar_dot_dia_mm": 16.0,
            "bar_dot_paper_mm": 0.48,
            "bar_dot_scale": 0.82,
            "bar_dot_fill": "solid",
            "bar_dot_color_mode": "by_role",
            "callout_leader_tip": "narrow_arrow",
            "callout_arrow_length_scale": 0.88,
            "callout_arrow_aspect": 0.16,
            "callout_bubble_shape": "circle",
            "callout_bubble_scale": 0.78,
            "callout_text_scale": 0.88,
            "dim_arrow_style": "arch_tick",
            "dim_text_scale": 0.92,
            "dim_arrow_scale": 0.78,
            "use_template_drafting_2d": True,
            "stirrup_elev_mode": "sp34_representative",
            "show_concrete_hatch": False,
        },
    },
    "presentation_bold": {
        "label": "Presentation / Review Print (0.25 mm)",
        "desc": "Slightly bolder 0.25 mm bars, larger text & bubbles for A3 review plots and client walkthroughs.",
        "overrides": {
            "preset": "presentation_bold",
            "plot_theme": "color_white",
            "bar_lineweight_mode": "constant",
            "bar_lineweight_mm": 0.25,
            "bar_svg_stroke_px": 1.75,
            "concrete_lineweight_mm": 0.35,
            "bar_dot_mode": "constant",
            "bar_dot_dia_mm": 26.0,
            "bar_dot_paper_mm": 0.78,
            "bar_dot_scale": 1.15,
            "bar_dot_fill": "solid",
            "bar_dot_color_mode": "by_role",
            "callout_leader_tip": "narrow_arrow",
            "callout_arrow_length_scale": 1.15,
            "callout_arrow_aspect": 0.22,
            "callout_bubble_shape": "circle",
            "callout_bubble_scale": 1.0,
            "callout_text_scale": 1.08,
            "dim_arrow_style": "closed_arrow",
            "dim_text_scale": 1.10,
            "dim_arrow_scale": 1.0,
            "use_template_drafting_2d": True,
            "stirrup_elev_mode": "sp34_representative",
            "show_concrete_hatch": False,
        },
    },
    "monochrome_print": {
        "label": "Monochrome Black CTB (Tender Print)",
        "desc": "Black-ink AutoCAD CTB plot style on white paper with constant 0.18 mm bars & crisp narrow arrows.",
        "overrides": {
            "preset": "monochrome_print",
            "plot_theme": "monochrome_ctb",
            "bar_lineweight_mode": "constant",
            "bar_lineweight_mm": 0.18,
            "bar_svg_stroke_px": 1.35,
            "concrete_lineweight_mm": 0.30,
            "bar_dot_mode": "constant",
            "bar_dot_dia_mm": 22.0,
            "bar_dot_paper_mm": 0.60,
            "bar_dot_scale": 1.0,
            "bar_dot_fill": "solid",
            "bar_dot_color_mode": "uniform",
            "callout_leader_tip": "narrow_arrow",
            "callout_arrow_length_scale": 1.0,
            "callout_arrow_aspect": 0.19,
            "callout_bubble_shape": "circle",
            "callout_bubble_scale": 0.88,
            "callout_text_scale": 0.95,
            "dim_arrow_style": "narrow_arrow",
            "dim_text_scale": 1.0,
            "dim_arrow_scale": 0.85,
            "use_template_drafting_2d": True,
            "stirrup_elev_mode": "sp34_representative",
            "show_concrete_hatch": False,
        },
    },
}


def _clamp_f(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        v = float(val)
        if v != v:  # NaN
            return default
        return max(lo, min(hi, v))
    except Exception:
        return default


def _clamp_i(val: Any, lo: int, hi: int, default: int) -> int:
    try:
        return max(lo, min(hi, int(round(float(val)))))
    except Exception:
        return default


def _norm_hex(val: Any, default: str) -> str:
    s = str(val or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return s.upper()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", s):
        return ("#" + "".join(ch * 2 for ch in s[1:])).upper()
    return default


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = _norm_hex(hex_color, "#1E293B").lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def hex_to_aci(hex_color: str, fallback: int = 7) -> int:
    """Map any CSS `#RRGGBB` color to the nearest standard AutoCAD ACI index."""
    r, g, b = hex_to_rgb(hex_color)
    best_aci = fallback
    best_d2 = 1e12
    for aci, (ar, ag, ab) in _ACI_REF_RGB.items():
        d2 = (r - ar) ** 2 + (g - ag) ** 2 + (b - ab) ** 2
        if d2 < best_d2:
            best_d2 = d2
            best_aci = aci
    return best_aci


def mm_to_dxf_lineweight(lw_mm: float) -> int:
    """Convert lineweight in mm (e.g. 0.18) to nearest valid AutoCAD DXF lineweight int (e.g. 18)."""
    target = int(round(max(0.05, min(0.70, float(lw_mm))) * 100.0))
    return min(VALID_DXF_LINEWEIGHTS_100MM, key=lambda step: abs(step - target))


def apply_layer_color_and_lw(
    layer_obj: Any,
    hex_color: str,
    lw_mm: float,
    monochrome: bool = False,
    role: str | None = None,
) -> None:
    """Set dual-background-safe AutoCAD layer ACI + ISO DXF lineweight (NEVER dark TrueColor RGB!)."""
    from app.cad_style_ssot import infer_cad_role_from_layer_name, sanitize_hex_for_autocad_aci

    if monochrome:
        layer_obj.dxf.color = 7
        try:
            layer_obj.dxf.discard("true_color")
        except Exception:
            pass
    else:
        lyr_name = str(getattr(getattr(layer_obj, "dxf", None), "name", "") or "")
        eff_role = role or infer_cad_role_from_layer_name(lyr_name)
        layer_obj.dxf.color = sanitize_hex_for_autocad_aci(hex_color, role=eff_role)
        try:
            layer_obj.dxf.discard("true_color")
        except Exception:
            pass
    layer_obj.dxf.lineweight = mm_to_dxf_lineweight(lw_mm)


def normalize_cad_2d_settings(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate, clamp and normalize a 2D CAD drawing settings dict with full defaults."""
    out = copy.deepcopy(DEFAULT_CAD_2D_SETTINGS)
    if not isinstance(raw, dict):
        return out

    # If a named preset is requested without explicit field overrides, seed from preset first
    req_preset = str(raw.get("preset") or "").strip().lower()
    if req_preset in CAD_2D_PRESETS:
        out.update(CAD_2D_PRESETS[req_preset]["overrides"])
        out["preset"] = req_preset
    elif req_preset == "custom":
        out["preset"] = "custom"

    def _pick(key: str, allowed: tuple[str, ...]) -> None:
        if key in raw and raw[key] is not None:
            v = str(raw[key]).strip().lower()
            for a in allowed:
                if v == a.lower():
                    out[key] = a
                    break

    _pick("plot_theme", ("color_white", "monochrome_ctb"))
    _pick("bar_lineweight_mode", ("constant", "by_role"))
    _pick("top_bar_linetype", ("DASHED", "CONTINUOUS"))
    _pick("bar_dot_mode", ("constant", "proportional"))
    _pick("bar_dot_fill", ("solid", "hollow"))
    _pick("bar_dot_color_mode", ("by_role", "uniform"))
    _pick("callout_leader_tip", ("narrow_arrow", "open_arrow", "arch_tick", "micro_dot", "none"))
    _pick("callout_bubble_shape", ("circle", "hexagon", "none"))
    _pick("dim_arrow_style", ("narrow_arrow", "arch_tick", "closed_arrow", "small_dot"))
    _pick("dim_text_pos", ("above", "centered"))
    _pick("dim_units", ("mm", "m"))
    _pick("stirrup_elev_mode", ("sp34_representative", "all_stirrups", "range_arrow_only"))

    for bk in (
        "show_lineweights",
        "callout_show_shape_tag",
        "use_template_drafting_2d",
        "show_concrete_hatch",
        "show_centerlines",
        "show_level_flags",
        "show_ast_stamp",
    ):
        if bk in raw and raw[bk] is not None:
            out[bk] = bool(raw[bk])

    float_bounds: dict[str, tuple[float, float]] = {
        "bar_lineweight_mm": (0.05, 0.60),
        "bar_svg_stroke_px": (0.60, 3.20),
        "concrete_lineweight_mm": (0.13, 0.60),
        "bar_dot_dia_mm": (8.0, 50.0),
        "bar_dot_paper_mm": (0.25, 1.80),
        "bar_dot_scale": (0.40, 2.20),
        "callout_arrow_length_scale": (0.45, 2.20),
        "callout_arrow_aspect": (0.10, 0.42),
        "callout_bubble_scale": (0.55, 1.60),
        "callout_text_scale": (0.65, 1.60),
        "dim_text_scale": (0.60, 1.70),
        "dim_arrow_scale": (0.40, 1.90),
        "dim_ext_scale": (0.45, 1.90),
    }
    for fk, (lo, hi) in float_bounds.items():
        if fk in raw and raw[fk] is not None:
            out[fk] = round(_clamp_f(raw[fk], lo, hi, float(out[fk])), 3)

    if "dim_precision" in raw and raw["dim_precision"] is not None:
        out["dim_precision"] = _clamp_i(raw["dim_precision"], 0, 3, int(out["dim_precision"]))

    for ck in (
        "bar_color_main",
        "bar_color_sec",
        "bar_color_stirrup",
        "bar_color_skin",
        "bar_color_top_dash",
        "bar_color_dot",
        "callout_color",
        "dim_color",
        "dim_text_color",
    ):
        if ck in raw and raw[ck] is not None:
            out[ck] = _norm_hex(raw[ck], str(out[ck]))

    return out


def resolve_cad_2d_settings(request_override: dict[str, Any] | None = None) -> dict[str, Any]:
    """Merge persisted user `cad_2d_settings` from `settings.json` with optional per-request `cad_settings`."""
    saved: dict[str, Any] = {}
    try:
        from app.user_settings import load_cad_2d_settings
        saved = load_cad_2d_settings()
    except Exception:
        saved = {}
    merged = normalize_cad_2d_settings(saved)
    if isinstance(request_override, dict) and request_override:
        combined = dict(merged)
        combined.update(request_override)
        merged = normalize_cad_2d_settings(combined)
    return merged


def rebar_role_lineweight_mm(cfg: dict[str, Any], role_layer: str) -> float:
    """Return DXF lineweight (mm) for a rebar layer — CONSTANT across all roles by default (K-94)!"""
    base = float(cfg.get("bar_lineweight_mm") or 0.18)
    if str(cfg.get("bar_lineweight_mode") or "constant") == "constant":
        return base
    # Optional 'by_role' subtle hierarchy if user explicitly selects it
    mults = {
        "REBAR_MAIN": 1.25,
        "REBAR_TOP_DASH": 1.05,
        "REBAR_SEC": 1.00,
        "REBAR_DIST": 0.95,
        "REBAR_STIRRUP": 0.85,
        "REBAR_SKIN": 0.80,
        "REBAR_DOT": 1.00,
    }
    return round(max(0.09, min(0.50, base * mults.get(role_layer, 1.0))), 2)


def rebar_role_hex_color(cfg: dict[str, Any], role_layer: str) -> str:
    """Return user-configured hex color for a given rebar layer name."""
    if str(cfg.get("plot_theme") or "color_white") == "monochrome_ctb":
        return "#111827"
    mapping = {
        "REBAR_MAIN": cfg.get("bar_color_main", "#C81E1E"),
        "REBAR_SEC": cfg.get("bar_color_sec", "#0F8A43"),
        "REBAR_DIST": cfg.get("bar_color_sec", "#0F8A43"),
        "REBAR_STIRRUP": cfg.get("bar_color_stirrup", "#1D4ED8"),
        "REBAR_SKIN": cfg.get("bar_color_skin", "#9333EA"),
        "REBAR_TOP_DASH": cfg.get("bar_color_top_dash", "#0E7490"),
        "REBAR_DOT": cfg.get("bar_color_dot", "#C81E1E"),
    }
    return str(mapping.get(role_layer, cfg.get("bar_color_main", "#C81E1E")))


def format_dim_value_text(mm_val: float, cfg: dict[str, Any]) -> str:
    """Format a linear measurement in mm according to `dim_units` (`mm` vs `m`) and `dim_precision`."""
    units = str(cfg.get("dim_units") or "mm").lower()
    prec = int(cfg.get("dim_precision") or 0)
    if units == "m":
        p_use = max(2, prec) if prec == 0 else prec
        return f"{float(mm_val) / 1000.0:.{p_use}f} m"
    if prec <= 0:
        return f"{int(round(float(mm_val)))}"
    return f"{float(mm_val):.{prec}f}"
