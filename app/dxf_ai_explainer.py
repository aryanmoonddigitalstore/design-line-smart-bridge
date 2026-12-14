"""Self-Describing & Deterministically AI-Editable DXF Output Engine (v6.93.0 — K-259).

Enriches EVERY exported AutoCAD R2018 `.dxf` and `.zip` bundle in Design Line Smart Bridge
so that ANY external AI (Claude, Gemini, ChatGPT, Codex) OR our in-app Export AI can inspect
and surgically edit the drawing using `ezdxf` with:
  - ZERO guesswork (self-documenting `layer.description` + `$CUSTOMPROPERTY` metadata)
  - ZERO handle hunting (exact DXF handles for Titleblock fields, Views, Bar Marks, BBS rows,
    Dimensions, RL markers & General Notes)
  - ZERO coordinate collisions (`paper_bbox`, per-view `paper_bbox`, `titleblock_forbidden_bbox`)
  - ZERO AutoCAD contrast/lineweight regressions (explicit machine-readable guardrails +
    copy-paste `ezdxf` recipes + `audit_dxf_quality()` verification gate).

Performance & Safety Guarantees:
  - Single-pass O(N) ModelSpace scan (`< 150 ms` on typical A1 engineering sheets).
  - 100% idempotent (re-running cleanly replaces prior `DL_*` header vars & `DL_AI_MAP` XDATA).
  - 100% non-visual metadata (never adds visible geometry, never alters layer colors/lineweights,
    never breaks `audit_dxf_quality(doc)["ok"] == True` or `doc.audit().has_errors == False`).
  - Strictly ASCII-safe `layer.description` (`<= 240` chars) and XDATA group-1000 strings (`<= 240` chars).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import io
import json
import logging
import math
import os
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Optional, Union

import ezdxf

from app.app_paths import APP_VERSION
from app.cad_style_ssot import (
    CANONICAL_ACI_PEN_TABLE,
    infer_cad_role_from_layer_name,
)

logger = logging.getLogger(__name__)

DL_AI_MAP_APPID = "DL_AI_MAP"
_MAX_DESC_LEN = 240
_MAX_XDATA_STR_LEN = 240
_MAX_XDATA_GEOM_ENTITIES = 6000
_MAX_HANDLES_PER_VIEW_LAYER = 50
_MAX_TEXT_HANDLES_PER_VIEW = 40
_MAX_DIM_HANDLES_EXPORT = 120


# =============================================================================
# 1. CANONICAL & LEGACY CAD LAYER SEMANTIC DESCRIPTIONS
# =============================================================================
LAYER_AI_DESCRIPTIONS: dict[str, str] = {
    # Concrete / Structural Geometry
    "CONCRETE":       "Concrete outline & structural cut boundaries | ACI 7 (auto-invert) | LW 0.25mm | const_width=0 | Edit geometry only inside view bbox; never use dark TrueColor",
    "CONC_OUTLINE":   "Primary concrete outline & edges | ACI 7 (auto-invert) | LW 0.25mm | const_width=0 | Keep closed polylines crisp; preserve scale & titleblock clearance",
    "CONC_CUT":       "Section-cut concrete boundary | ACI 7 (auto-invert) | LW 0.25mm | const_width=0 | Keep aligned with view projection planes",
    "CONC_HIDDEN":    "Hidden concrete edges, PCC & earth outlines | ACI 8 (gray) | LW 0.13mm DASHED | const_width=0 | Never place readable TEXT/MTEXT on this layer",
    "CONC_HATCH":     "Fine concrete/soil hatch fill | ACI 9 (light gray) | LW 0.09mm | const_width=0 | Never place TEXT/MTEXT on this layer; keep inside concrete boundary",
    "CONC_3D":        "3D concrete solid/wireframe faces (1:1 mm) | ACI 7 | LW 0.25mm | const_width=0 | 3D model coordinates in mm; do not flatten Z",
    "SUBSTRUCTURE":   "Bridge substructure concrete (piers/abutments/caps) | ACI 7 | LW 0.25mm | const_width=0 | Maintain concentric bearing/stem alignment",
    "FOUNDATION":     "Bridge foundation (piles/pile-cap/open-footing/well) | ACI 7 | LW 0.25mm | const_width=0 | Preserve IRC:78 grip/embedment levels",
    "PILE":           "Bored cast-in-situ piles & pile shaft outlines | ACI 7 | LW 0.25mm | const_width=0 | Keep pile dia & 3.0D pitch synced with schedule",
    "DECK":           "Bridge deck slab & wearing coat concrete | ACI 7 | LW 0.25mm | const_width=0 | Keep FRL & cross-camber consistent",
    "GIRDER":         "Main longitudinal girder concrete/profile | ACI 7 | LW 0.25mm | const_width=0 | Sync depth & spacing across elevation and cross-section",
    "BEARING":        "Elastomeric / POT-PTFE / Spherical bearings & pedestals | ACI 4/7 | LW 0.20mm | const_width=0 | Keep centered under girder soffit & pier/abutment cap",

    # Rebar / Reinforcement / PT / Structural Steel
    "REBAR_MAIN":     "Main flexural & longitudinal HYSD rebar | ACI 1 (Red) | LW 0.30mm | const_width=0 (BYLAYER LW only, <=0.35mm) | Update BBS & callouts when editing bars",
    "REBAR_STIR":     "Stirrups, closed links & shear ties | ACI 4 (Cyan) | LW 0.20mm | const_width=0 (BYLAYER LW only) | Maintain 135-deg hooks & zoned pitch sync with BBS",
    "REBAR_STIRRUP":  "Stirrups, seismic ties & helical spirals | ACI 4 (Cyan) | LW 0.20mm | const_width=0 (BYLAYER LW only) | Maintain IS:2502 hook geometry & BBS sync",
    "REBAR_DIST":     "Distribution, transverse & temperature rebar | ACI 4 (Cyan) | LW 0.20mm | const_width=0 (BYLAYER LW only) | Keep spacing synced with callout & BBS",
    "REBAR_SEC":      "Secondary / cross-link reinforcement bars | ACI 30 (Orange) | LW 0.20mm | const_width=0 | Keep bar mark & spacing synced with BBS",
    "REBAR_SKIN":     "Side-face / web skin reinforcement bars | ACI 30 (Orange) | LW 0.20mm | const_width=0 | Sync with IRC:112 crack-control spacing",
    "REBAR_MESH":     "Bursting / pedestal / end-block mesh rebar | ACI 3 (Green) | LW 0.20mm | const_width=0 | Keep grid layers synced with bearing/jack schedule",
    "REBAR_LINK":     "Cross-links & secondary shear ties | ACI 30 (Orange) | LW 0.20mm | const_width=0 | Keep aligned with main bar intersections",
    "REBAR_LINKS":    "Cross-links & secondary shear ties | ACI 30 (Orange) | LW 0.20mm | const_width=0 | Keep aligned with main bar intersections",
    "REBAR_DOT":      "Cut cross-section rebar dots (crisp circles/dots <=0.50mm) | ACI 1 (Red) | LW 0.25mm | Keep inside clear cover boundary",
    "REBAR_TOP":      "Top flexural / negative-moment rebar | ACI 1/4 | LW 0.30mm | const_width=0 | Sync curtailment & BBS cut length",
    "REBAR_BOT":      "Bottom flexural / positive-moment rebar | ACI 1 (Red) | LW 0.30mm | const_width=0 | Sync curtailment & BBS cut length",
    "REBAR_TOP_DASH": "Far-face / dashed top distribution bars | ACI 4 (Cyan) | LW 0.20mm DASHED | const_width=0 | Sync with plan/section callouts",
    "REBAR_3D":       "3D reinforcement cage polylines (1:1 mm) | ACI 1/4 | LW 0.25mm | const_width=0 | Preserve 3D coordinates & clear cover",
    "STEEL_MAIN":     "Main structural steel girders/flanges/webs | ACI 1 or 140 | LW 0.30mm | const_width=0 | Keep true plate thicknesses (never inflate for hatch)",
    "STEEL_DIST":     "Secondary steel bracing, purlins & cross-frames | ACI 4 (Cyan) | LW 0.20mm | const_width=0 | Sync member section labels with BOQ",
    "STEEL_STIFF":    "Web stiffeners, gussets & splice plates | ACI 140 (Sky Blue) | LW 0.20mm | const_width=0 | Keep true plate dimensions & bolt pitch",
    "STEEL_BOLT":     "HSFG bolts & shear stud connectors | ACI 3 (Green) | LW 0.15mm | const_width=0 | Maintain edge distance & pitch rules",
    "STEEL_WELD":     "Fillet/butt weld symbols & callouts | ACI 7 | LW 0.15mm | const_width=0 | Use ACI 7 for weld text labels",
    "PT_CABLE":       "Post-tensioning parabolic tendons/cables | ACI 6 (Magenta) | LW 0.30mm | const_width=0 | Never alter cable profile without IRC:112 check",
    "PT_TENDON":      "Post-tensioning parabolic tendons/cables | ACI 6 (Magenta) | LW 0.30mm | const_width=0 | Keep ordinates synced with cable profile table",
    "PT_ANCHOR":      "PT anchorage cones, trumpets & bearing plates | ACI 140 (Sky Blue) | LW 0.20mm | const_width=0 | Keep centered on end-block face",

    # Dimensions, Range Arrows, Callouts & Bubbles
    "RANGE_ARROW":    "IS:2502/SP:34 bar distribution range extent & ticks | ACI 3 (Green) | LW 0.15mm | const_width=0 | Keep synced with rebar spacing zone",
    "DIMENSIONS":     "Associative native AutoCAD DIMENSION entities | ACI 3 (Green) | LW 0.15mm | const_width=0 | Edit via DIMSTYLE/defpoints; never explode into fake lines",
    "DIM":            "Associative native AutoCAD DIMENSION entities | ACI 3 (Green) | LW 0.15mm | const_width=0 | Keep text readable on dark & white backgrounds",
    "DIMS":           "Associative native AutoCAD DIMENSION entities | ACI 3 (Green) | LW 0.15mm | const_width=0 | Never use dark ACI 5 or dark TrueColor",
    "DIM_LINE":       "Dimension & extension lines | ACI 3 (Green) | LW 0.15mm | const_width=0 | Keep aligned with geometry defpoints",
    "DIM_TEXT":       "Dimension value text | ACI 7 (auto-invert) or ACI 3 | LW 0.15mm | const_width=0 | Never use dark TrueColor or ACI 5/8",
    "CALLOUT":        "Bar mark leaders & engineering callout arrows | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Keep leader tip anchored to target bar/feature",
    "CALLOUT_BUBBLE": "Circular bar-mark callout bubbles & leaders | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Sync bubble mark text with BBS schedule row",
    "BAR_BUBBLE":     "Circular bar-mark bubble rings | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Keep paired text centered inside circle",
    "BAR_MARK":       "Bar mark identifiers & callout annotations | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Keep 1:1 synced with BBS table",
    "LEADER":         "Annotation leader lines & arrowheads | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Keep text outside concrete & rebar congestion",

    # Text, Titles & Notes
    "TEXT":           "General drawing text & labels | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Always ACI 7 without dark TrueColor; keep inside sheet & outside titleblock",
    "TITLE_TEXT":     "View headings, section titles & sheet headings | ACI 7 (auto-invert) | LW 0.20mm | const_width=0 | Always ACI 7; keep synced with scale labels",
    "TEXT_TITLE":     "View headings, table headers & titleblock main titles | ACI 7 (auto-invert) | LW 0.20mm | const_width=0 | Always ACI 7; edit cleanly via exact handle",
    "TEXT_NOTE":      "Engineering notes, specs, RL labels & table values | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Always ACI 7; avoid overlapping nearby lines",
    "NOTES":          "General design & construction notes | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Always ACI 7; maintain vertical line spacing",
    "LEVEL_TEXT":     "Reduced Level (FRL/HFL/BL/Scour/RL) elevation labels | ACI 7 (auto-invert) | LW 0.15mm | const_width=0 | Keep RL values synced across views & datum band",
    "SECTION_MARK":   "Section cut markers (A-A, 1-1) & directional arrows | ACI 7 (auto-invert) | LW 0.20mm | const_width=0 | Match corresponding SECTION view heading",

    # Centerlines, Hydraulics, Terrain
    "CENTER":         "Centerlines & symmetry axes | ACI 4 (Cyan) | LW 0.13mm CENTER | const_width=0 | Never use dark ACI 5 blue",
    "CENTERLINE":     "Centerlines, pier/abutment axes & CL roadway | ACI 4 (Cyan) | LW 0.13mm CENTER | const_width=0 | Never use dark ACI 5 blue",
    "CL":             "Bridge centerline & reference axes | ACI 4 (Cyan) | LW 0.13mm CENTER | const_width=0 | Preserve symmetry anchor",
    "WATER_LEVEL":    "Hydraulic HFL / LWL / water surface lines | ACI 4 (Cyan) | LW 0.13mm DASHED | const_width=0 | Never use dark ACI 5; sync with RL labels",
    "HFL":            "High Flood Level (HFL) indicator line | ACI 4 (Cyan) | LW 0.13mm DASHED | const_width=0 | Sync elevation with hydraulics table",
    "LWL":            "Low Water Level (LWL) indicator line | ACI 4 (Cyan) | LW 0.13mm DASHED | const_width=0 | Sync elevation with hydraulics table",
    "GROUND_LINE":    "Natural ground level (NGL) & river bed profile | ACI 3/8 | LW 0.15mm | const_width=0 | Keep earth slope & bed profile continuous",
    "SCOUR_LINE":     "IRC:78 maximum scour level envelope (1.27/2.0 dsm) | ACI 6/30 | LW 0.15mm DASHED | const_width=0 | Never place above natural ground",
    "NORTH_ARROW":    "Plan orientation north arrow | ACI 4/7 | LW 0.15mm | const_width=0 | Keep in clear plan corner",

    # Hatch / Hidden / Break
    "HATCH":          "Section/concrete/soil hatch fills | ACI 9 (light gray) | LW 0.09mm | const_width=0 | Never place TEXT/MTEXT on this layer",
    "HIDDEN":         "Hidden lines & buried outlines | ACI 8 (gray) | LW 0.13mm DASHED | const_width=0 | Never place TEXT/MTEXT on this layer",
    "BREAK_LINE":     "Jagged section/view break lines | ACI 8 (gray) | LW 0.13mm | const_width=0 | Use to terminate truncated views cleanly",

    # Borders, Titleblock & Tables
    "BORDER":         "Outer A1/A3 drawing sheet border | ACI 7 (auto-invert) | LW 0.25mm | const_width=0 | Keep all drawing geometry inside inner border",
    "SHEET_BORDER":   "Outer & inner A1 drawing sheet frame | ACI 7 (auto-invert) | LW 0.25mm | const_width=0 | Do not move border; keep entities strictly inside",
    "TITLEBLOCK":     "Consultant titleblock frame & dividers (FORBIDDEN zone for views) | ACI 7 | LW 0.20mm | const_width=0 | Edit text fields via titleblock_fields handles only",
    "TITLE_BLOCK":    "Consultant titleblock frame & dividers (FORBIDDEN zone for views) | ACI 7 | LW 0.20mm | const_width=0 | Never place view geometry inside titleblock_forbidden_bbox",
    "BBS_TABLE":      "IS:2502 Bar Bending Schedule table & grid | ACI 7/8 | LW 0.15mm | const_width=0 | Update cut length & weight totals when modifying any bar mark",
    "TABLE":          "Schedule / Salient Data / Hydraulics table grid | ACI 7/8 | LW 0.13mm | const_width=0 | Keep text centered inside cell boundaries",
    "TABLE_GRID":     "Schedule & titleblock interior grid lines | ACI 8 (gray) | LW 0.13mm | const_width=0 | Never place main readable text on ACI 8 grid layer",
    "0":              "AutoCAD default base layer (0) | ACI 7 | LW default | Prefer placing new entities on semantic named layers",
    "DEFPOINTS":      "AutoCAD non-plotting dimension definition points layer | Do not place visible drawing geometry here",
}


def _ascii_clean(text: Any, max_len: int = _MAX_DESC_LEN) -> str:
    """Return strictly printable ASCII string cleanly truncated to `max_len` chars."""
    s = str(text or "")
    s = (
        s.replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u00d8", "DIA ")
        .replace("\u2300", "DIA ")
        .replace("\u00b0", " deg")
        .replace("\u00b7", "|")
        .replace("\u00d7", "x")
        .replace("\u2206", "d=")
        .replace("\u0394", "d=")
        .replace("\r", " ")
        .replace("\n", " ")
    )
    out = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in s)
    out = re.sub(r"\s+", " ", out).strip()
    if len(out) > max_len:
        out = out[: max(1, max_len - 3)].rstrip() + "..."
    return out


def describe_layer_for_ai(layer_name: str, aci_color: int = 7, lineweight_100mm: int = -3) -> str:
    """Resolve a crisp, AutoCAD-safe ASCII semantic description (`<= 240` chars) for any DXF layer."""
    raw = str(layer_name or "0").strip()
    u = raw.upper()
    lw_mm = round(float(lineweight_100mm) / 100.0, 2) if int(lineweight_100mm or -3) >= 0 else 0.0
    lw_tag = f"{lw_mm:.2f}mm" if lw_mm > 0 else "default"

    base = LAYER_AI_DESCRIPTIONS.get(u)
    if not base:
        # Try normalized key without hyphens/spaces
        norm_u = re.sub(r"[^A-Z0-9]+", "_", u).strip("_")
        base = LAYER_AI_DESCRIPTIONS.get(norm_u)
    if not base:
        # Prefix / role fallback via canonical SSOT role classifier
        role = infer_cad_role_from_layer_name(raw)
        pen = CANONICAL_ACI_PEN_TABLE.get(role) or CANONICAL_ACI_PEN_TABLE.get("text", {})
        role_desc = str(pen.get("desc") or f"Bridge CAD layer ({role})")
        is_rebar = u.startswith(("REBAR_", "STEEL_", "PT_"))
        rule = "const_width=0 (BYLAYER LW<=0.35mm); sync with BBS" if is_rebar else (
            "Never place TEXT/MTEXT here" if role in ("hatch", "hidden", "break_line")
            else "Use ACI 7 for text; keep outside titleblock"
        )
        base = f"{role_desc} | ACI {abs(int(aci_color or 7))} | LW {lw_tag} | {rule}"
    else:
        # Keep description faithful while noting actual ACI/LW if noticeably different
        if f"ACI {abs(int(aci_color or 7))}" not in base and u not in ("0", "DEFPOINTS"):
            base = f"{base} [Live: ACI {abs(int(aci_color or 7))}, LW {lw_tag}]"

    return _ascii_clean(base, _MAX_DESC_LEN)


# =============================================================================
# 2. FAST SINGLE-PASS GEOMETRY, VIEW, BAR MARK & TITLEBLOCK INSPECTOR
# =============================================================================
_VIEW_TITLE_RE = re.compile(
    r"^(?:"
    r"(?:TYPICAL\s+|HALF\s+|SPLIT\s+|LONGITUDINAL\s+|TRANSVERSE\s+|GENERAL\s+|KEY\s+|FOUNDATION\s+|REINFORCEMENT\s+|TOP\s+|BOTTOM\s+|END\s+|SIDE\s+|FRONT\s+|REAR\s+|CROSS[\s-]*)?"
    r"(?:PLAN|ELEVATION|SECTION|DETAIL|VIEW|BAR\s+BENDING\s+SCHEDULE|REINFORCEMENT\s+SCHEDULE|SCHEDULE\s+OF|GENERAL\s+NOTES|SALIENT\s+DATA|LEGEND|SCOUR\s+TABLE|BEARING\s+SCHEDULE|BEARING\s+FORCES|ISOMETRIC|3D\s+VIEW|GIRDER\s+SECTION|CROSS[\s-]*SECTION|CABLE\s+PROFILE|ABUTMENT\s+PLAN|PIER\s+PLAN|PILE\s+LAYOUT)"
    r")\b",
    re.IGNORECASE,
)
_VIEW_TITLE_CONTAINS_RE = re.compile(
    r"\b(?:SECTION\s+[A-Z0-9]{1,3}\s*[-–]\s*[A-Z0-9]{1,3}|DETAIL\s*[-'\"]?\s*[A-Z0-9]{1,3}['\"]?|LONGITUDINAL\s+ELEVATION|GENERAL\s+NOTES|BAR\s+BENDING\s+SCHEDULE|REINFORCEMENT\s+SCHEDULE|SALIENT\s+(?:FEATURES|DATA)|SCOUR\s+(?:LEVELS?|TABLE)|KEY\s+PLAN|CROSS\s+SECTION)\b",
    re.IGNORECASE,
)
_SCALE_RE = re.compile(r"\bSCALE\s*[:=]?\s*(1\s*[:/]\s*\d+(?:\.\d+)?|\d+(?:\.\d+)?\s*[:/]\s*1|N\.?T\.?S\.?|AS\s+SHOWN)\b", re.IGNORECASE)
_SCALE_NUM_RE = re.compile(r"1\s*[:/]\s*(\d+(?:\.\d+)?)")
_RL_MARKER_RE = re.compile(
    r"\b(F\.?R\.?L\.?|H\.?F\.?L\.?|L\.?W\.?L\.?|M\.?S\.?L\.?|N\.?G\.?L\.?|G\.?L\.?|B\.?L\.?|BED\s*LEVEL|SCOUR\s*LEVEL|FOUNDING\s*LEVEL|SOFFIT\s*LEVEL|CAP\s*TOP|R\.?L\.?|E\.?L\.?)\s*[:=@]?\s*([+-]?\d{1,4}\.\d{1,3})\b",
    re.IGNORECASE,
)
_NUMBERED_NOTE_RE = re.compile(r"^\s*(\d{1,2})\s*[.)]\s+(.{6,})")

# Comprehensive bridge bar mark pattern:
# Covers PP1/PP2a/PP2b, F1..F9, P1..P9, PC1..PC9, A1..A9, W1..W9, B1..B9, G1..G9, CG1..CG9,
# S1..S9, D1..D9, DS1..DS9, T1..T9, WL1..WL9, C1..C9, ST1..ST9, E1..E9, M1..M9, PT1..PT9,
# CB1..CB9, RW1..RW9, DW1..DW9, SP1..SP9, PG1..PG9, R1..R9, L1..L9, H1..H9, K1a, a1..a9, d1..d9, e1..e9, j1..j9, m1..m9
_BAR_MARK_EXACT_RE = re.compile(
    r"^(?:PP|PC|CG|DS|WL|ST|PT|CB|RW|DW|SP|PG|AB|PR|CR|PL|OF|SL|TB|PI|PB|BX|"
    r"F|P|A|W|B|G|S|D|T|C|E|M|R|L|H|K|N|U|V|X|a|b|c|d|e|f|g|h|j|k|m|p|s|t)\d{1,2}[a-zA-Z]?$"
)
_BAR_MARK_NUMERIC_BUBBLE_RE = re.compile(r"^\d{1,2}[a-zA-Z]?$")
_BAR_MARK_PREFIX_RE = re.compile(
    r"^(?:MARK\s*[:#-]?\s*)?"
    r"((?:PP|PC|CG|DS|WL|ST|PT|CB|RW|DW|SP|PG|F|P|A|W|B|G|S|D|T|C|E|M|R|L|H|K|a|d|e|j|m|h|k)\d{1,2}[a-zA-Z]?)"
    r"(?:\s*[-:=–]\s*|\s+(?=\d))",
)
_DIA_RE = re.compile(
    r"(?:(?:\b[TYØ#]|DIA\.?\s*)(\d{1,2})\b|\b(\d{1,2})\s*(?:mm\s*)?(?:DIA|Ø|T|#|Y|TOR|HYSD)\b)",
    re.IGNORECASE,
)
_SPACING_RE = re.compile(r"@\s*(\d{2,3})\s*(?:mm\s*)?(?:c/c|C/C|c\.c\.|CC|CRS)?", re.IGNORECASE)
_COUNT_RE = re.compile(r"\b(\d{1,4})\s*(?:NOS\.?|NO\.?|BARS?|PCS|EA)\b", re.IGNORECASE)
_LEN_MM_RE = re.compile(r"\b(?:L\s*=\s*|LEN\s*=\s*)?(\d{3,5})\s*mm\b", re.IGNORECASE)
_WT_KG_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*kg\b", re.IGNORECASE)

_NON_BAR_SHORT_TOKENS = frozenset({
    "R0", "R1", "R2", "R3", "A0",
    "M15", "M20", "M25", "M30", "M35", "M40", "M45", "M50", "M55", "M60",
    "FE500", "FE500D", "FE550", "FE550D", "SH1", "SH2", "SH3",
})
_CONCRETE_GRADES_RE = re.compile(r"^M(?:15|20|25|30|35|40|45|50|55|60|65|70|75|80)$", re.IGNORECASE)


def _extract_entity_text(ent: Any, etype: str) -> str:
    if etype == "TEXT":
        return str(ent.dxf.get("text", "") or "").strip()
    if etype == "MTEXT":
        try:
            return str(ent.plain_text() or "").strip()
        except Exception:
            raw = str(getattr(ent, "text", "") or "")
            return re.sub(r"\\[A-Za-z][^;]*;|[{}]", "", raw).strip()
    if etype == "DIMENSION":
        txt = str(ent.dxf.get("text", "") or "").strip()
        if txt and txt != "<>":
            return txt
        try:
            m = ent.get_measurement()
            if isinstance(m, (int, float)) and math.isfinite(float(m)):
                return f"{float(m):.0f}"
        except Exception:
            pass
        return txt
    return ""


def _fast_entity_geom(ent: Any, etype: str) -> tuple[float, float, float, float, float, float, float, float] | None:
    """Fast O(1)/O(V) coordinate extractor returning `(cx, cy, x0, y0, x1, y1, zmin, zmax)` or None."""
    try:
        if etype == "LINE":
            s = ent.dxf.start
            e = ent.dxf.end
            x0, x1 = (s.x, e.x) if s.x <= e.x else (e.x, s.x)
            y0, y1 = (s.y, e.y) if s.y <= e.y else (e.y, s.y)
            z0, z1 = (s.z, e.z) if s.z <= e.z else (e.z, s.z)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, z0, z1)

        if etype == "LWPOLYLINE":
            pts = list(ent.get_points("xy"))
            if not pts:
                return None
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            elev = float(ent.dxf.get("elevation", 0.0) or 0.0)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, elev, elev)

        if etype in ("TEXT", "MTEXT"):
            if etype == "TEXT":
                halign = int(ent.dxf.get("halign", 0) or 0)
                valign = int(ent.dxf.get("valign", 0) or 0)
                ap = ent.dxf.get("align_point", None)
                pt = ap if ((halign != 0 or valign != 0) and ap is not None) else ent.dxf.insert
                h = max(0.5, float(ent.dxf.get("height", 2.0) or 2.0))
                tlen = max(1, len(str(ent.dxf.get("text", "") or "")))
                w = tlen * h * 0.62
                cx, cy, cz = float(pt.x), float(pt.y), float(pt.z)
                return (cx, cy, cx - 0.5 * w, cy - 0.5 * h, cx + 0.5 * w, cy + 0.5 * h, cz, cz)
            pt = ent.dxf.insert
            h = max(0.5, float(ent.dxf.get("char_height", 2.0) or 2.0))
            cx, cy, cz = float(pt.x), float(pt.y), float(pt.z)
            w = max(h * 3.0, float(ent.dxf.get("width", 0.0) or 0.0))
            return (cx, cy, cx, cy - h, cx + w, cy + h, cz, cz)

        if etype in ("CIRCLE", "ARC"):
            c = ent.dxf.center
            r = abs(float(ent.dxf.radius))
            return (c.x, c.y, c.x - r, c.y - r, c.x + r, c.y + r, c.z, c.z)

        if etype == "DIMENSION":
            pts = []
            for attr in ("defpoint", "defpoint2", "defpoint3", "text_midpoint"):
                v = ent.dxf.get(attr, None)
                if v is not None:
                    pts.append((float(v.x), float(v.y), float(v.z)))
            if not pts:
                return None
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            zs = [p[2] for p in pts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, min(zs), max(zs))

        if etype in ("SOLID", "3DFACE", "TRACE"):
            pts = []
            for attr in ("vtx0", "vtx1", "vtx2", "vtx3"):
                v = ent.dxf.get(attr, None)
                if v is not None:
                    pts.append((float(v.x), float(v.y), float(v.z)))
            if not pts:
                return None
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            zs = [p[2] for p in pts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, min(zs), max(zs))

        if etype == "POLYLINE":
            pts = list(ent.points())
            if not pts:
                return None
            xs = [float(p[0]) for p in pts]
            ys = [float(p[1]) for p in pts]
            zs = [float(p[2]) if len(p) > 2 else 0.0 for p in pts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, min(zs), max(zs))

        if etype == "INSERT":
            p = ent.dxf.insert
            return (p.x, p.y, p.x, p.y, p.x, p.y, p.z, p.z)

        if etype == "POINT":
            p = ent.dxf.location
            return (p.x, p.y, p.x, p.y, p.x, p.y, p.z, p.z)

        if etype == "LEADER":
            pts = list(ent.vertices)
            if not pts:
                return None
            xs = [float(p.x) for p in pts]
            ys = [float(p.y) for p in pts]
            zs = [float(p.z) for p in pts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, min(zs), max(zs))

        if etype == "HATCH":
            xs, ys = [], []
            for path in ent.paths:
                verts = getattr(path, "vertices", None)
                if verts:
                    for v in verts:
                        xs.append(float(v[0]))
                        ys.append(float(v[1]))
                else:
                    for edge in getattr(path, "edges", []) or []:
                        for attr in ("start", "end", "center"):
                            pt = getattr(edge, attr, None)
                            if pt is not None:
                                xs.append(float(pt[0]))
                                ys.append(float(pt[1]))
            if not xs:
                return None
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, 0.0, 0.0)

        if etype == "SPLINE":
            pts = list(ent.control_points) or list(ent.fit_points)
            if not pts:
                return None
            xs = [float(p[0]) for p in pts]
            ys = [float(p[1]) for p in pts]
            zs = [float(p[2]) if len(p) > 2 else 0.0 for p in pts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            return (0.5 * (x0 + x1), 0.5 * (y0 + y1), x0, y0, x1, y1, min(zs), max(zs))

        if etype == "ELLIPSE":
            c = ent.dxf.center
            ma = ent.dxf.major_axis
            r = math.hypot(ma.x, ma.y)
            return (c.x, c.y, c.x - r, c.y - r, c.x + r, c.y + r, c.z, c.z)
    except Exception:
        return None
    return None


def _bbox_contains(bbox: list[float] | None, x: float, y: float, pad: float = 1.0) -> bool:
    if not bbox or len(bbox) != 4:
        return False
    return (bbox[0] - pad) <= x <= (bbox[2] + pad) and (bbox[1] - pad) <= y <= (bbox[3] + pad)


def _round_bbox(b: list[float] | None) -> list[float] | None:
    if not b or len(b) != 4:
        return None
    return [round(float(v), 2) for v in b]


def _detect_titleblock_bbox(
    ent_records: list[dict[str, Any]],
    paper_bbox: list[float],
    is_3d_model: bool,
) -> list[float] | None:
    """Detect the titleblock forbidden rectangle `[xmin, ymin, xmax, ymax]` cleanly."""
    if is_3d_model:
        return None
    pw = max(1.0, paper_bbox[2] - paper_bbox[0])
    ph = max(1.0, paper_bbox[3] - paper_bbox[1])

    # 1. Look for explicit TITLE_BLOCK / TITLEBLOCK frame rectangles (excluding outer full-sheet border)
    tb_candidates: list[list[float]] = []
    for rec in ent_records:
        lu = rec["layer_u"]
        if "TITLE_BLOCK" in lu or "TITLEBLOCK" in lu:
            if rec["etype"] in ("LWPOLYLINE", "LINE"):
                w = rec["x1"] - rec["x0"]
                h = rec["y1"] - rec["y0"]
                # Skip full-sheet outer frame
                if w > 0.85 * pw and h > 0.70 * ph:
                    continue
                if w > 0.10 * pw or h > 0.04 * ph:
                    tb_candidates.append([rec["x0"], rec["y0"], rec["x1"], rec["y1"]])

    # Check if there is a classic A1 bottom strip (y in [paper_y0, paper_y0 + 0.14*ph], width > 0.6*pw)
    bottom_boxes = [
        b for b in tb_candidates
        if (b[3] - paper_bbox[1]) <= 0.16 * ph and (b[2] - b[0]) >= 0.45 * pw
    ]
    if bottom_boxes:
        bx0 = min(b[0] for b in bottom_boxes)
        by0 = min(b[1] for b in bottom_boxes)
        bx1 = max(b[2] for b in bottom_boxes)
        by1 = max(b[3] for b in bottom_boxes)
        return _round_bbox([bx0, by0, bx1, by1])

    # Check for bottom-right or right-strip titleblock (FOB / Rebar Studio / Parametric GFC)
    br_boxes = [
        b for b in tb_candidates
        if b[0] >= paper_bbox[0] + 0.55 * pw and (b[3] - paper_bbox[1]) <= 0.35 * ph
    ]
    if br_boxes:
        bx0 = min(b[0] for b in br_boxes)
        by0 = min(b[1] for b in br_boxes)
        bx1 = max(b[2] for b in br_boxes)
        by1 = max(b[3] for b in br_boxes)
        if (bx1 - bx0) >= 0.12 * pw and (by1 - by0) >= 0.04 * ph:
            return _round_bbox([bx0, by0, bx1, by1])

    # 2. Fallback: detect titleblock from anchor keywords (`DRG. NO.`, `DRAWING TITLE`, `CONSULTANT`, `PROJECT:`)
    anchor_pts: list[tuple[float, float]] = []
    for rec in ent_records:
        if rec["etype"] in ("TEXT", "MTEXT"):
            tu = rec["text"].upper()
            if any(k in tu for k in ("DRG. NO", "DRG NO", "DRAWING TITLE", "CONSULTANT:", "AAKLAN INFRA", "DESIGNED BY", "CHECKED BY")):
                anchor_pts.append((rec["cx"], rec["cy"]))
    if len(anchor_pts) >= 2:
        ax0 = min(p[0] for p in anchor_pts)
        ay0 = min(p[1] for p in anchor_pts)
        ax1 = max(p[0] for p in anchor_pts)
        ay1 = max(p[1] for p in anchor_pts)
        # If clustered near bottom strip
        if (ay1 - paper_bbox[1]) <= 0.18 * ph:
            return _round_bbox([
                max(paper_bbox[0], ax0 - 15.0),
                paper_bbox[1],
                min(paper_bbox[2], max(ax1 + 80.0, paper_bbox[2] - 10.0)),
                min(paper_bbox[3], ay1 + 10.0),
            ])
        return _round_bbox([max(paper_bbox[0], ax0 - 10.0), max(paper_bbox[1], ay0 - 8.0), min(paper_bbox[2], ax1 + 40.0), min(paper_bbox[3], ay1 + 10.0)])

    return None


def _extract_titleblock_fields(
    text_recs: list[dict[str, Any]],
    tb_bbox: list[float] | None,
) -> dict[str, dict[str, Any]]:
    """Extract exact editable `TEXT`/`MTEXT` handles for titleblock fields."""
    if not tb_bbox:
        return {}
    tb_texts = [r for r in text_recs if _bbox_contains(tb_bbox, r["cx"], r["cy"], pad=1.5) and r["text"]]
    if not tb_texts:
        return {}

    fields: dict[str, dict[str, Any]] = {}

    def _rec_entry(r: dict[str, Any]) -> dict[str, Any]:
        return {
            "handle": r["handle"],
            "text": r["text"],
            "pos": [round(r["cx"], 2), round(r["cy"], 2)],
            "layer": r["layer"],
            "dxftype": r["etype"],
        }

    # Pass 1: inline `KEY: VALUE` fields (e.g. `DRG. NO.: AIC/BRG/01`, `SCALE: 1:75`, `CLIENT: ...`, `SHEET: 1 OF 2`)
    inline_patterns: list[tuple[str, str]] = [
        ("DRG_NO", r"^(?:DRG\.?\s*NO\.?|DWG\.?\s*NO\.?|DRAWING\s*NO\.?)\s*[:=-]\s*(.+)$"),
        ("CLIENT", r"^CLIENT\s*[:=-]\s*(.+)$"),
        ("PROJECT", r"^PROJECT(?:\s+NAME|\s+TITLE)?\s*[:=-]\s*(.+)$"),
        ("CONSULTANT", r"^CONSULTANT\s*[:=-]\s*(.+)$"),
        ("SCALE", r"^SCALE\s*[:=-]\s*(.+)$"),
        ("DATE", r"^DATE\s*[:=-]\s*(.+)$"),
        ("REV", r"^REV(?:ISION)?\s*[:=-]\s*(.+)$"),
        ("SHEET", r"^SHEET(?:\s*NO\.?)?\s*[:=-]\s*(.+)$"),
        ("DRAWING_TITLE", r"^(?:DRAWING\s+TITLE|TITLE)\s*[:=-]\s*(.+)$"),
    ]
    for r in tb_texts:
        t = r["text"].strip()
        for fkey, pat in inline_patterns:
            m = re.match(pat, t, flags=re.IGNORECASE)
            if m and m.group(1).strip() and fkey not in fields:
                fields[fkey] = _rec_entry(r)
                break

    # Pass 2: label -> adjacent value lookup (standard A1 consultant titleblock!)
    def _nearest_below(lbl_r: dict[str, Any], max_dy: float = 18.0, max_dx: float = 115.0) -> list[dict[str, Any]]:
        cands = []
        for r in tb_texts:
            if r["handle"] == lbl_r["handle"]:
                continue
            dy = lbl_r["cy"] - r["cy"]
            dx = r["cx"] - lbl_r["cx"]
            if 2.0 <= dy <= max_dy and -20.0 <= dx <= max_dx:
                cands.append((dy, abs(dx), r))
        cands.sort(key=lambda it: (it[0], it[1]))
        return [it[2] for it in cands]

    def _nearest_right(lbl_r: dict[str, Any], max_dx: float = 110.0, max_dy: float = 3.5) -> dict[str, Any] | None:
        cands = []
        for r in tb_texts:
            if r["handle"] == lbl_r["handle"]:
                continue
            dx = r["cx"] - lbl_r["cx"]
            dy = abs(r["cy"] - lbl_r["cy"])
            if 10.0 <= dx <= max_dx and dy <= max_dy:
                cands.append((dx, dy, r))
        cands.sort(key=lambda it: (it[0], it[1]))
        return cands[0][2] if cands else None

    for r in tb_texts:
        tu = r["text"].strip().rstrip(":").upper()
        if tu == "PROJECT" and "PROJECT" not in fields:
            below = _nearest_below(r, max_dy=34.0, max_dx=40.0)
            if below:
                fields["PROJECT"] = _rec_entry(below[0])
            if len(below) >= 2 and "SUBTITLE" not in fields:
                fields["SUBTITLE"] = _rec_entry(below[1])
            if len(below) >= 3 and "SHEET_META" not in fields:
                fields["SHEET_META"] = _rec_entry(below[2])
        elif tu in ("DRAWING TITLE", "TITLE") and "DRAWING_TITLE" not in fields:
            below = [
                c for c in _nearest_below(r, max_dy=24.0, max_dx=125.0)
                if not c["text"].upper().startswith(("DRG", "DWG"))
            ]
            if below:
                fields["DRAWING_TITLE"] = _rec_entry(below[0])
            if len(below) >= 2 and "DRAWING_TITLE_LINE2" not in fields:
                fields["DRAWING_TITLE_LINE2"] = _rec_entry(below[1])
        elif tu == "CONSULTANT" and "CONSULTANT" not in fields:
            below = _nearest_below(r, max_dy=24.0, max_dx=115.0)
            if below:
                fields["CONSULTANT"] = _rec_entry(below[0])
        elif tu == "CLIENT" and "CLIENT" not in fields:
            val = _nearest_right(r) or (_nearest_below(r, max_dy=15.0, max_dx=60.0) or [None])[0]
            if val:
                fields["CLIENT"] = _rec_entry(val)
        elif tu == "SCALE" and "SCALE" not in fields:
            val = _nearest_right(r) or (_nearest_below(r, max_dy=12.0, max_dx=40.0) or [None])[0]
            if val:
                fields["SCALE"] = _rec_entry(val)
        elif tu == "DESIGNED BY" and "DESIGNED_BY" not in fields:
            val = _nearest_right(r)
            if val:
                fields["DESIGNED_BY"] = _rec_entry(val)
        elif tu == "CHECKED BY" and "CHECKED_BY" not in fields:
            val = _nearest_right(r)
            if val:
                fields["CHECKED_BY"] = _rec_entry(val)
        elif tu == "APPROVED BY" and "APPROVED_BY" not in fields:
            val = _nearest_right(r)
            if val:
                fields["APPROVED_BY"] = _rec_entry(val)
        elif tu == "REV" and "REV" not in fields:
            # In A1 bottom strip, R0 sits directly ABOVE header row `REV` (y=22 vs y=14) or below it!
            cands = [
                c for c in tb_texts
                if c["handle"] != r["handle"]
                and abs(c["cx"] - r["cx"]) <= 6.0
                and 3.0 <= abs(c["cy"] - r["cy"]) <= 12.0
            ]
            cands.sort(key=lambda c: abs(c["cy"] - r["cy"]))
            if cands:
                fields["REV"] = _rec_entry(cands[0])
        elif tu == "DATE" and "DATE" not in fields:
            val = _nearest_right(r, max_dx=50.0)
            if val is None:
                cands = [
                    c for c in tb_texts
                    if c["handle"] != r["handle"]
                    and abs(c["cx"] - r["cx"]) <= 8.0
                    and 3.0 <= abs(c["cy"] - r["cy"]) <= 12.0
                ]
                cands.sort(key=lambda c: abs(c["cy"] - r["cy"]))
                val = cands[0] if cands else None
            if val:
                fields["DATE"] = _rec_entry(val)
        elif tu == "DESCRIPTION OF REVISIONS" and "REVISION_DESC" not in fields:
            cands = [
                c for c in tb_texts
                if c["handle"] != r["handle"]
                and abs(c["cx"] - r["cx"]) <= 20.0
                and 3.0 <= abs(c["cy"] - r["cy"]) <= 12.0
            ]
            cands.sort(key=lambda c: abs(c["cy"] - r["cy"]))
            if cands:
                fields["REVISION_DESC"] = _rec_entry(cands[0])

    # Pass 3: recognize Aaklan / Design Line consultant text if label wasn't present
    if "CONSULTANT" not in fields:
        for r in tb_texts:
            if any(k in r["text"].upper() for k in ("AAKLAN INFRA", "DESIGN LINE")):
                fields["CONSULTANT"] = _rec_entry(r)
                break

    return fields


def _slug_view_id(idx: int, title: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "_", title.upper()).strip("_")
    clean = re.sub(r"_+", "_", clean)[:36].strip("_")
    return f"V{idx:02d}_{clean or 'VIEW'}"


def _parse_scale_from_text(txt: str) -> tuple[str, float | None]:
    m = _SCALE_RE.search(txt or "")
    if not m:
        return "", None
    lbl = re.sub(r"\s+", "", m.group(1).upper())
    m_num = _SCALE_NUM_RE.search(lbl)
    if m_num:
        try:
            return lbl, float(m_num.group(1))
        except Exception:
            return lbl, None
    return lbl, None


def _detect_views_and_assign_entities(
    ent_records: list[dict[str, Any]],
    text_recs: list[dict[str, Any]],
    tb_bbox: list[float] | None,
    paper_bbox: list[float],
    is_3d_model: bool,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Detect drawing views & cluster ModelSpace entities into view bounding boxes."""
    if is_3d_model:
        layer_counts: dict[str, int] = {}
        handles_by_layer: dict[str, list[str]] = {}
        for rec in ent_records:
            ln = rec["layer"]
            layer_counts[ln] = layer_counts.get(ln, 0) + 1
            lst = handles_by_layer.setdefault(ln, [])
            if len(lst) < _MAX_HANDLES_PER_VIEW_LAYER:
                lst.append(rec["handle"])
        v0 = {
            "view_id": "V01_3D_BRIDGE_MODEL",
            "title": "3D BRIDGE MODELSPACE (1:1 mm)",
            "title_handle": "",
            "scale_label": "1:1",
            "scale_factor": 1.0,
            "scale_handle": "",
            "paper_bbox": _round_bbox(paper_bbox),
            "entity_count": len(ent_records),
            "layer_counts": layer_counts,
            "handles_by_layer": handles_by_layer,
            "text_handles": [
                {"handle": r["handle"], "text": r["text"], "pos": [round(r["cx"], 2), round(r["cy"], 2)]}
                for r in text_recs[:_MAX_TEXT_HANDLES_PER_VIEW]
            ],
        }
        return [v0], {rec["handle"]: "V01_3D_BRIDGE_MODEL" for rec in ent_records}

    # 1. Find candidate view headings outside the titleblock
    heading_recs: list[dict[str, Any]] = []
    scale_only_recs: list[dict[str, Any]] = []
    for r in text_recs:
        if _bbox_contains(tb_bbox, r["cx"], r["cy"], pad=1.5):
            continue
        txt = r["text"].strip()
        if not txt:
            continue
        if re.fullmatch(r"(?:\(?SCALE\s*[:=]?\s*(?:1\s*[:/]\s*\d+(?:\.\d+)?|N\.?T\.?S\.?|AS\s+SHOWN)\)?)", txt, flags=re.IGNORECASE):
            scale_only_recs.append(r)
            continue
        if len(txt) > 125 or _NUMBERED_NOTE_RE.match(txt):
            continue
        is_title_layer = any(k in r["layer_u"] for k in ("TITLE", "HEAD", "VIEW"))
        is_heading_match = bool(_VIEW_TITLE_RE.match(txt) or _VIEW_TITLE_CONTAINS_RE.search(txt))
        if not is_heading_match:
            continue
        # Exclude tiny interior labels like "PLAN VIEW" inside a tiny callout unless height >= 1.55 or on title layer
        if not is_title_layer and r.get("text_h", 2.0) < 1.55:
            continue
        # Avoid duplicate stacked sub-lines very close (< 4.5 mm vertically & < 35 mm horizontally)
        dup = False
        for prev in heading_recs:
            if abs(prev["cx"] - r["cx"]) < 35.0 and abs(prev["cy"] - r["cy"]) < 5.0:
                dup = True
                break
        if not dup:
            heading_recs.append(r)

    # Sort top-to-bottom, left-to-right for deterministic view IDs
    heading_recs.sort(key=lambda r: (-round(r["cy"] / 40.0), r["cx"]))

    if not heading_recs:
        # Single-view fallback
        layer_counts = {}
        handles_by_layer = {}
        active_ents = [
            r for r in ent_records
            if not _bbox_contains(tb_bbox, r["cx"], r["cy"], pad=0.5)
            and "BORDER" not in r["layer_u"]
            and "TITLE_BLOCK" not in r["layer_u"]
            and "TITLEBLOCK" not in r["layer_u"]
        ]
        if active_ents:
            vb = [
                min(r["x0"] for r in active_ents),
                min(r["y0"] for r in active_ents),
                max(r["x1"] for r in active_ents),
                max(r["y1"] for r in active_ents),
            ]
        else:
            vb = list(paper_bbox)
        for rec in active_ents:
            ln = rec["layer"]
            layer_counts[ln] = layer_counts.get(ln, 0) + 1
            lst = handles_by_layer.setdefault(ln, [])
            if len(lst) < _MAX_HANDLES_PER_VIEW_LAYER:
                lst.append(rec["handle"])
        v0 = {
            "view_id": "V01_MAIN_SHEET",
            "title": "MAIN DRAWING SHEET",
            "title_handle": "",
            "scale_label": "",
            "scale_factor": None,
            "scale_handle": "",
            "paper_bbox": _round_bbox(vb),
            "entity_count": len(active_ents),
            "layer_counts": layer_counts,
            "handles_by_layer": handles_by_layer,
            "text_handles": [
                {"handle": r["handle"], "text": r["text"], "pos": [round(r["cx"], 2), round(r["cy"], 2)]}
                for r in text_recs
                if not _bbox_contains(tb_bbox, r["cx"], r["cy"], pad=1.5)
            ][:_MAX_TEXT_HANDLES_PER_VIEW],
        }
        return [v0], {rec["handle"]: "V01_MAIN_SHEET" for rec in active_ents}

    # 2. Pair each heading with any adjacent SCALE label and infer anchor center
    used_scale_handles: set[str] = set()
    view_seeds: list[dict[str, Any]] = []
    # Pre-sample non-text geometry points for fast above-vs-below title direction check
    geom_pts = [
        (r["cx"], r["cy"]) for r in ent_records
        if r["etype"] not in ("TEXT", "MTEXT")
        and "BORDER" not in r["layer_u"]
        and "TITLE_BLOCK" not in r["layer_u"]
        and "TITLEBLOCK" not in r["layer_u"]
        and not _bbox_contains(tb_bbox, r["cx"], r["cy"], pad=1.0)
    ]
    step_g = max(1, len(geom_pts) // 800)
    geom_sample = geom_pts[::step_g]

    for idx, hr in enumerate(heading_recs, start=1):
        vid = _slug_view_id(idx, hr["text"])
        sc_lbl, sc_fac = _parse_scale_from_text(hr["text"])
        sc_handle = ""
        if not sc_lbl:
            best_sc = None
            best_d = 1e9
            for sr in scale_only_recs:
                if sr["handle"] in used_scale_handles:
                    continue
                dy = sr["cy"] - hr["cy"]
                dx = abs(sr["cx"] - hr["cx"])
                if -18.0 <= dy <= 10.0 and dx <= 75.0:
                    d = math.hypot(dx, dy * 2.0)
                    if d < best_d:
                        best_d = d
                        best_sc = sr
            if best_sc is not None:
                sc_lbl, sc_fac = _parse_scale_from_text(best_sc["text"])
                sc_handle = best_sc["handle"]
                used_scale_handles.add(sc_handle)

        tu = hr["text"].upper()
        is_top_header_box = any(k in tu for k in ("SCHEDULE", "GENERAL NOTES", "SALIENT", "LEGEND", "SCOUR TABLE", "BEARING FORCES"))
        if is_top_header_box:
            anchor_y = hr["cy"] - 42.0
        else:
            above_cnt = sum(1 for gx, gy in geom_sample if abs(gx - hr["cx"]) <= 110.0 and 4.0 <= (gy - hr["cy"]) <= 150.0)
            below_cnt = sum(1 for gx, gy in geom_sample if abs(gx - hr["cx"]) <= 110.0 and 4.0 <= (hr["cy"] - gy) <= 150.0)
            anchor_y = hr["cy"] + 50.0 if above_cnt >= below_cnt else hr["cy"] - 50.0

        view_seeds.append({
            "view_id": vid,
            "title": hr["text"],
            "title_handle": hr["handle"],
            "title_x": hr["cx"],
            "title_y": hr["cy"],
            "anchor_x": hr["cx"],
            "anchor_y": anchor_y,
            "scale_label": sc_lbl,
            "scale_factor": sc_fac,
            "scale_handle": sc_handle,
            "bbox": [hr["x0"], hr["y0"], hr["x1"], hr["y1"]],
            "entity_count": 0,
            "layer_counts": {},
            "handles_by_layer": {},
            "text_handles": [],
        })

    # 3. Assign every drawing entity (excluding border & titleblock) to its nearest view anchor
    ent_to_view: dict[str, str] = {}
    title_handle_map = {vs["title_handle"]: vs for vs in view_seeds}
    scale_handle_map = {vs["scale_handle"]: vs for vs in view_seeds if vs["scale_handle"]}

    for rec in ent_records:
        if "BORDER" in rec["layer_u"] or "TITLE_BLOCK" in rec["layer_u"] or "TITLEBLOCK" in rec["layer_u"]:
            if not (rec["handle"] in title_handle_map or rec["handle"] in scale_handle_map):
                continue
        if _bbox_contains(tb_bbox, rec["cx"], rec["cy"], pad=0.5):
            continue

        h = rec["handle"]
        chosen = title_handle_map.get(h) or scale_handle_map.get(h)
        if chosen is None:
            cx, cy = rec["cx"], rec["cy"]
            best_vs = view_seeds[0]
            best_d2 = 1e18
            for vs in view_seeds:
                dx = cx - vs["anchor_x"]
                dy = cy - vs["anchor_y"]
                # Slight horizontal generosity because wide plans/elevations stretch in X
                d2 = (dx * 0.72) ** 2 + (dy * 1.05) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best_vs = vs
            chosen = best_vs

        ent_to_view[h] = chosen["view_id"]
        chosen["entity_count"] += 1
        bb = chosen["bbox"]
        if rec["x0"] < bb[0]:
            bb[0] = rec["x0"]
        if rec["y0"] < bb[1]:
            bb[1] = rec["y0"]
        if rec["x1"] > bb[2]:
            bb[2] = rec["x1"]
        if rec["y1"] > bb[3]:
            bb[3] = rec["y1"]
        ln = rec["layer"]
        lc = chosen["layer_counts"]
        lc[ln] = lc.get(ln, 0) + 1
        hbl = chosen["handles_by_layer"].setdefault(ln, [])
        if len(hbl) < _MAX_HANDLES_PER_VIEW_LAYER:
            hbl.append(h)
        if rec["etype"] in ("TEXT", "MTEXT") and rec["text"] and len(chosen["text_handles"]) < _MAX_TEXT_HANDLES_PER_VIEW:
            chosen["text_handles"].append({
                "handle": h,
                "text": rec["text"],
                "pos": [round(rec["cx"], 2), round(rec["cy"], 2)],
            })

    views_out: list[dict[str, Any]] = []
    for vs in view_seeds:
        views_out.append({
            "view_id": vs["view_id"],
            "title": vs["title"],
            "title_handle": vs["title_handle"],
            "scale_label": vs["scale_label"],
            "scale_factor": vs["scale_factor"],
            "scale_handle": vs["scale_handle"],
            "paper_bbox": _round_bbox(vs["bbox"]),
            "entity_count": vs["entity_count"],
            "layer_counts": vs["layer_counts"],
            "handles_by_layer": vs["handles_by_layer"],
            "text_handles": vs["text_handles"],
        })
    return views_out, ent_to_view


def _parse_dia_mm(txt: str) -> int | None:
    m = _DIA_RE.search(txt or "")
    if m:
        val = int(m.group(1) or m.group(2))
        if val in (6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 28, 32, 36, 40):
            return val
    # Standalone dia column like "16" or "20" or "25"
    s = (txt or "").strip()
    if s.isdigit():
        val = int(s)
        if val in (8, 10, 12, 16, 20, 25, 28, 32, 36, 40):
            return val
    return None


def _extract_bar_marks(
    ent_records: list[dict[str, Any]],
    text_recs: list[dict[str, Any]],
    tb_bbox: list[float] | None,
    ent_to_view: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[str, tuple[str, str]]]:
    """Detect all bridge bar mark bubbles, callouts, and BBS schedule rows.

    Returns `(bar_marks_list, entity_mark_roles)` where `entity_mark_roles` maps
    `handle -> (role, mark)` for fast XDATA tagging.
    """
    # Collect candidate bubble circles (r in [1.2, 10.5] mm)
    bubble_circles = [
        r for r in ent_records
        if r["etype"] == "CIRCLE"
        and not _bbox_contains(tb_bbox, r["cx"], r["cy"], pad=1.0)
        and 1.2 <= (0.5 * (r["x1"] - r["x0"])) <= 10.5
    ]

    marks_map: dict[str, dict[str, Any]] = {}
    ent_mark_roles: dict[str, tuple[str, str]] = {}

    def _ensure_mark(mk: str) -> dict[str, Any]:
        if mk not in marks_map:
            marks_map[mk] = {
                "mark": mk,
                "bubble_handles": [],
                "callout_text_handles": [],
                "schedule_row_handles": [],
                "dia_mm": None,
                "spacing_or_count": "",
                "cut_len_mm": None,
                "qty": None,
                "weight_kg": None,
                "bbs_check_formula": "weight_kg = qty * (cut_len_mm / 1000.0) * (dia_mm ** 2 / 162.2)",
                "views": [],
            }
        return marks_map[mk]

    def _add_unique(lst: list[str], val: str) -> None:
        if val and val not in lst:
            lst.append(val)

    # Identify schedule/BBS views & check whether sheet actually contains rebar entities
    bbs_view_ids = {
        vid for vid in ent_to_view.values()
        if any(k in vid for k in ("SCHEDULE", "BBS", "BAR_BENDING"))
    }
    sheet_has_rebar = any(r["layer_u"].startswith(("REBAR_", "PT_")) for r in ent_records) or bool(bbs_view_ids)
    _SUPPORT_AXIS_BUBBLE_RE = re.compile(r"^(?:A[12]|P\d{1,2})$")

    bubble_centers: list[tuple[str, float, float, bool]] = []
    # 1. Detect bubble marks (TEXT centered inside a small CIRCLE)
    for tr in text_recs:
        if _bbox_contains(tb_bbox, tr["cx"], tr["cy"], pad=1.0):
            continue
        t = tr["text"].strip()
        if not t or len(t) > 6 or _CONCRETE_GRADES_RE.match(t):
            continue
        is_explicit_mark = bool(_BAR_MARK_EXACT_RE.match(t)) and t.upper() not in _NON_BAR_SHORT_TOKENS
        is_num_mark = bool(_BAR_MARK_NUMERIC_BUBBLE_RE.match(t))
        if not (is_explicit_mark or is_num_mark):
            continue
        # On pure concrete GAD sheets (zero rebar/BBS), circled A1/A2/P1..Pn are support axes, not bar marks!
        if not sheet_has_rebar and (_SUPPORT_AXIS_BUBBLE_RE.match(t) or is_num_mark):
            continue

        # Check if inside a small circle
        hit_circle = None
        for cr in bubble_circles:
            rad = 0.5 * (cr["x1"] - cr["x0"])
            if math.hypot(tr["cx"] - cr["cx"], tr["cy"] - cr["cy"]) <= max(1.6, rad * 0.95):
                hit_circle = cr
                break
        if hit_circle is None:
            continue

        # Skip pure numeric circle if it's clearly a grid/axis bubble far from rebar or on BORDER
        if is_num_mark and not is_explicit_mark:
            lu_c = hit_circle["layer_u"]
            if not any(k in lu_c for k in ("BUBBLE", "CALLOUT", "BAR_MARK", "REBAR", "TABLE", "TEXT", "TITLE")):
                continue

        vid = ent_to_view.get(tr["handle"], "")
        in_bbs = vid in bbs_view_ids
        entry = _ensure_mark(t)
        if in_bbs:
            _add_unique(entry["schedule_row_handles"], tr["handle"])
            _add_unique(entry["schedule_row_handles"], hit_circle["handle"])
            ent_mark_roles[tr["handle"]] = ("bbs_row", t)
            ent_mark_roles[hit_circle["handle"]] = ("bbs_row", t)
        else:
            _add_unique(entry["bubble_handles"], hit_circle["handle"])
            _add_unique(entry["bubble_handles"], tr["handle"])
            ent_mark_roles[hit_circle["handle"]] = ("bar_bubble", t)
            ent_mark_roles[tr["handle"]] = ("bar_bubble", t)
        if vid:
            _add_unique(entry["views"], vid)
        bubble_centers.append((t, tr["cx"], tr["cy"], in_bbs))

    # 2. Match BBS schedule row sibling cells (same Y within ±3.2 mm to the right of a BBS mark cell)
    bbs_marks_pos = [(mk, bx, by) for (mk, bx, by, in_bbs) in bubble_centers if in_bbs]
    # Also detect non-circled BBS table marks inside BBS views
    for tr in text_recs:
        vid = ent_to_view.get(tr["handle"], "")
        if vid not in bbs_view_ids or tr["handle"] in ent_mark_roles:
            continue
        t = tr["text"].strip()
        if _BAR_MARK_EXACT_RE.match(t) and t.upper() not in _NON_BAR_SHORT_TOKENS and not _CONCRETE_GRADES_RE.match(t):
            entry = _ensure_mark(t)
            _add_unique(entry["schedule_row_handles"], tr["handle"])
            _add_unique(entry["views"], vid)
            ent_mark_roles[tr["handle"]] = ("bbs_row", t)
            bbs_marks_pos.append((t, tr["cx"], tr["cy"]))

    for mk, bx, by in bbs_marks_pos:
        entry = marks_map[mk]
        row_cells = [
            tr for tr in text_recs
            if abs(tr["cy"] - by) <= 3.2 and 4.0 <= (tr["cx"] - bx) <= 210.0
            and tr["text"].strip()
        ]
        row_cells.sort(key=lambda r: r["cx"])
        for cell in row_cells:
            ct = cell["text"].strip()
            _add_unique(entry["schedule_row_handles"], cell["handle"])
            ent_mark_roles.setdefault(cell["handle"], ("bbs_row", mk))
            if entry["dia_mm"] is None:
                d_val = _parse_dia_mm(ct)
                if d_val is not None:
                    entry["dia_mm"] = d_val
            if not entry["spacing_or_count"]:
                ms = _SPACING_RE.search(ct)
                mc = _COUNT_RE.search(ct)
                if ms:
                    entry["spacing_or_count"] = f"@ {ms.group(1)} c/c"
                elif mc:
                    entry["spacing_or_count"] = f"{mc.group(1)} NOS."
                    if entry["qty"] is None:
                        entry["qty"] = int(mc.group(1))
            if entry["cut_len_mm"] is None:
                ml = _LEN_MM_RE.search(ct)
                if ml:
                    entry["cut_len_mm"] = float(ml.group(1))
                elif ct.isdigit() and 300 <= int(ct) <= 45000 and entry["dia_mm"] is not None and int(ct) != entry["dia_mm"]:
                    entry["cut_len_mm"] = float(ct)
            if entry["weight_kg"] is None:
                mw = _WT_KG_RE.search(ct)
                if mw:
                    entry["weight_kg"] = round(float(mw.group(1)), 2)

    # 3. Detect explicit bar callout texts (e.g., `PP1 - 20 DIA @ 150 c/c`, `16T @ 150 c/c` near bubble)
    drawing_bubbles = [(mk, bx, by) for (mk, bx, by, in_bbs) in bubble_centers if not in_bbs]
    for tr in text_recs:
        if _bbox_contains(tb_bbox, tr["cx"], tr["cy"], pad=1.0):
            continue
        if tr["handle"] in ent_mark_roles:
            continue
        txt = tr["text"].strip()
        if not txt or len(txt) > 95:
            continue
        d_val = _parse_dia_mm(txt)
        ms = _SPACING_RE.search(txt)
        mc = _COUNT_RE.search(txt)
        has_rebar_spec = bool(d_val is not None and (ms or mc or "DIA" in txt.upper() or "Ø" in txt or "T" in txt))
        if not has_rebar_spec:
            continue

        matched_mk = None
        mp = _BAR_MARK_PREFIX_RE.match(txt)
        if mp:
            cand = mp.group(1)
            if cand.upper() not in _NON_BAR_SHORT_TOKENS and not _CONCRETE_GRADES_RE.match(cand):
                matched_mk = cand

        if matched_mk is None and drawing_bubbles:
            best_d = 26.0
            for mk, bx, by in drawing_bubbles:
                d = math.hypot(tr["cx"] - bx, tr["cy"] - by)
                if d < best_d:
                    best_d = d
                    matched_mk = mk

        if matched_mk:
            entry = _ensure_mark(matched_mk)
            _add_unique(entry["callout_text_handles"], tr["handle"])
            ent_mark_roles[tr["handle"]] = ("bar_callout", matched_mk)
            vid = ent_to_view.get(tr["handle"], "")
            if vid:
                _add_unique(entry["views"], vid)
            if entry["dia_mm"] is None and d_val is not None:
                entry["dia_mm"] = d_val
            if not entry["spacing_or_count"]:
                if ms:
                    entry["spacing_or_count"] = f"@ {ms.group(1)} c/c"
                elif mc:
                    entry["spacing_or_count"] = f"{mc.group(1)} NOS."
                    if entry["qty"] is None:
                        entry["qty"] = int(mc.group(1))

    # Finalize computed weight check if qty, cut_len_mm & dia_mm all parsed
    bar_marks_out: list[dict[str, Any]] = []
    for mk in sorted(marks_map.keys(), key=lambda s: (re.sub(r"\d.*", "", s), int(re.sub(r"\D+", "", s) or 0), s)):
        e = marks_map[mk]
        if e["weight_kg"] is None and e["qty"] and e["cut_len_mm"] and e["dia_mm"]:
            e["weight_kg"] = round(float(e["qty"]) * (float(e["cut_len_mm"]) / 1000.0) * (float(e["dia_mm"]) ** 2 / 162.2), 2)
        bar_marks_out.append(e)

    return bar_marks_out, ent_mark_roles


def _extract_dimensions_and_notes(
    ent_records: list[dict[str, Any]],
    text_recs: list[dict[str, Any]],
    tb_bbox: list[float] | None,
    ent_to_view: dict[str, str],
) -> tuple[dict[str, Any], dict[str, tuple[str, str]]]:
    """Extract native DIMENSION handles, RL elevation markers, and GENERAL NOTES items."""
    dim_handles: list[dict[str, Any]] = []
    dim_total = 0
    rl_markers: list[dict[str, Any]] = []
    general_notes: list[dict[str, Any]] = []
    extra_roles: dict[str, tuple[str, str]] = {}

    for rec in ent_records:
        if rec["etype"] == "DIMENSION":
            dim_total += 1
            if len(dim_handles) < _MAX_DIM_HANDLES_EXPORT:
                dim_handles.append({
                    "handle": rec["handle"],
                    "text": rec["text"],
                    "pos": [round(rec["cx"], 2), round(rec["cy"], 2)],
                    "layer": rec["layer"],
                    "view_id": ent_to_view.get(rec["handle"], ""),
                })

    for tr in text_recs:
        if _bbox_contains(tb_bbox, tr["cx"], tr["cy"], pad=1.0):
            continue
        txt = tr["text"].strip()
        if not txt:
            continue
        vid = ent_to_view.get(tr["handle"], "")

        m_rl = _RL_MARKER_RE.search(txt)
        if m_rl and len(rl_markers) < 80:
            lbl = re.sub(r"\s+", "_", m_rl.group(1).upper().replace(".", "")).strip("_")
            rl_markers.append({
                "handle": tr["handle"],
                "label": lbl,
                "rl_value": m_rl.group(2),
                "text": txt,
                "pos": [round(tr["cx"], 2), round(tr["cy"], 2)],
                "view_id": vid,
            })
            extra_roles[tr["handle"]] = ("rl_marker", lbl)
            continue

        m_note = _NUMBERED_NOTE_RE.match(txt)
        in_notes_view = "NOTE" in vid.upper()
        if (m_note or (in_notes_view and len(txt) >= 12 and "GENERAL NOTES" not in txt.upper())) and len(general_notes) < 80:
            general_notes.append({
                "handle": tr["handle"],
                "index": int(m_note.group(1)) if m_note else len(general_notes) + 1,
                "text": txt,
                "pos": [round(tr["cx"], 2), round(tr["cy"], 2)],
                "view_id": vid,
            })
            extra_roles[tr["handle"]] = ("general_note", f"N{m_note.group(1) if m_note else len(general_notes)}")

    return (
        {
            "dimension_count": dim_total,
            "dimension_handles": dim_handles,
            "rl_markers": rl_markers,
            "general_notes": general_notes,
        },
        extra_roles,
    )


def _sanitize_parametric_inputs(raw: Optional[dict[str, Any]], _depth: int = 0) -> dict[str, Any]:
    """Produce a compact, JSON-safe snapshot of `parametric_inputs` (strips binary/base64 & giant blobs)."""
    if not isinstance(raw, dict):
        return {}
    if _depth >= 4:
        return {"_truncated": True}

    skip_keys = {
        "dxf_base64", "pdf_base64", "png_base64", "content_b64", "raw_bytes",
        "svg", "svg_text", "dxf_text", "lsp_text", "html", "image", "meshes", "triangles",
    }
    out: dict[str, Any] = {}
    for k, v in raw.items():
        ks = str(k)
        if ks in skip_keys or ks.endswith(("_b64", "_base64", "_bytes", "_svg")):
            continue
        if v is None or isinstance(v, (bool, int, float)):
            if isinstance(v, float) and not math.isfinite(v):
                continue
            out[ks] = v
        elif isinstance(v, str):
            if len(v) > 400 or v.startswith("data:image/"):
                out[ks] = f"<{len(v)} chars>"
            else:
                out[ks] = v
        elif isinstance(v, dict):
            sub = _sanitize_parametric_inputs(v, _depth + 1)
            if sub:
                out[ks] = sub
        elif isinstance(v, (list, tuple)):
            if len(v) <= 24:
                cleaned_list = []
                for item in v:
                    if isinstance(item, (bool, int, float)) or item is None:
                        cleaned_list.append(item)
                    elif isinstance(item, str):
                        cleaned_list.append(item[:160])
                    elif isinstance(item, dict) and _depth < 3:
                        cleaned_list.append(_sanitize_parametric_inputs(item, _depth + 1))
                out[ks] = cleaned_list
            else:
                out[ks] = {"_count": len(v), "_sample": [str(x)[:80] for x in v[:4]]}
    return out


def _infer_bridge_summary(
    bridge_summary: str,
    parametric_inputs: Optional[dict[str, Any]],
    titleblock_fields: dict[str, dict[str, Any]],
) -> str:
    if bridge_summary and str(bridge_summary).strip():
        return _ascii_clean(bridge_summary, 220)
    if isinstance(parametric_inputs, dict) and parametric_inputs:
        P = parametric_inputs.get("P") if isinstance(parametric_inputs.get("P"), dict) else parametric_inputs
        btype = str(P.get("type") or P.get("bridgeType") or P.get("bridge_type") or "").strip()
        n_sp = P.get("spans") or P.get("nSpans") or P.get("n_spans")
        tot = P.get("total") or P.get("L")
        w = P.get("W") or P.get("deckW")
        fnd = P.get("foundPier") or P.get("found") or P.get("foundAbut")
        parts = []
        if n_sp and tot:
            parts.append(f"{n_sp}-Span (L={tot}m)")
        elif tot:
            parts.append(f"L={tot}m")
        if btype:
            parts.append(btype.upper())
        if w:
            parts.append(f"W={w}m")
        if fnd:
            parts.append(f"Fnd={fnd}")
        if parts:
            return _ascii_clean(", ".join(parts), 220)
    proj = (titleblock_fields.get("PROJECT") or {}).get("text", "")
    sub = (titleblock_fields.get("SUBTITLE") or {}).get("text", "")
    comb = " - ".join(x for x in (proj, sub) if x)
    return _ascii_clean(comb or "Design Line Smart Bridge CAD Drawing", 220)


def _build_ezdxf_recipes(
    dxf_filename: str,
    titleblock_fields: dict[str, dict[str, Any]],
    bar_marks: list[dict[str, Any]],
    views: list[dict[str, Any]],
    dims_notes: dict[str, Any],
) -> dict[str, str]:
    """Generate copy-paste-ready Python `ezdxf` surgical editing snippets pre-filled with REAL handles."""
    fname = dxf_filename or "sheet.dxf"
    tb_key, tb_info = next(iter(titleblock_fields.items()), ("PROJECT", {"handle": "<HANDLE>"}))
    tb_h = tb_info.get("handle", "<HANDLE>")

    bm_sample = bar_marks[0] if bar_marks else None
    bm_mk = bm_sample["mark"] if bm_sample else "PP1"
    bm_h = (
        (bm_sample.get("callout_text_handles") or bm_sample.get("schedule_row_handles") or bm_sample.get("bubble_handles") or ["<HANDLE>"])[0]
        if bm_sample
        else "<HANDLE>"
    )

    v_id = views[0]["view_id"] if views else "V01_MAIN_SHEET"
    rl_list = dims_notes.get("rl_markers") or []
    rl_h = rl_list[0]["handle"] if rl_list else ((dims_notes.get("dimension_handles") or [{"handle": "<HANDLE>"}])[0]["handle"])

    return {
        "edit_titleblock_field": (
            f'import ezdxf\n'
            f'doc = ezdxf.readfile("{fname}")\n'
            f'ent = doc.entitydb.get("{tb_h}")  # {tb_key}\n'
            f'ent.dxf.text = "NEW {tb_key} TEXT"\n'
            f'doc.saveas("{fname}")'
        ),
        "update_bar_mark_callout": (
            f'import ezdxf\n'
            f'doc = ezdxf.readfile("{fname}")\n'
            f'ent = doc.entitydb.get("{bm_h}")  # Bar mark {bm_mk}\n'
            f'ent.dxf.text = "{bm_mk} - 20 DIA @ 125 c/c"\n'
            f'# Reminder: recompute BBS weight_kg = qty * (cut_len_mm/1000) * (dia_mm**2 / 162.2)\n'
            f'doc.saveas("{fname}")'
        ),
        "shift_view_entities": (
            f'import ezdxf\n'
            f'doc = ezdxf.readfile("{fname}")\n'
            f'dx, dy = 10.0, 0.0\n'
            f'for ent in doc.modelspace():\n'
            f'    if ent.has_xdata("DL_AI_MAP"):\n'
            f'        tag = " ".join(str(v) for c, v in ent.get_xdata("DL_AI_MAP") if c == 1000)\n'
            f'        if "view={v_id}" in tag:\n'
            f'            ent.translate(dx, dy, 0.0)\n'
            f'doc.saveas("{fname}")'
        ),
        "edit_dimension_or_rl": (
            f'import ezdxf\n'
            f'doc = ezdxf.readfile("{fname}")\n'
            f'ent = doc.entitydb.get("{rl_h}")\n'
            f'if ent.dxftype() == "TEXT":\n'
            f'    ent.dxf.text = "FRL = 109.500"\n'
            f'elif ent.dxftype() == "DIMENSION":\n'
            f'    ent.dxf.text = "2500"\n'
            f'doc.saveas("{fname}")'
        ),
        "query_entities_by_dl_ai_map_xdata": (
            f'import ezdxf\n'
            f'doc = ezdxf.readfile("{fname}")\n'
            f'hits = []\n'
            f'for ent in doc.modelspace():\n'
            f'    if ent.has_xdata("DL_AI_MAP"):\n'
            f'        meta = " ".join(str(v) for c, v in ent.get_xdata("DL_AI_MAP") if c == 1000)\n'
            f'        if "role=bar_" in meta or "role=titleblock_field" in meta:\n'
            f'            hits.append((ent.dxf.handle, ent.dxftype(), meta))\n'
            f'print(f"Found {{len(hits)}} tagged semantic entities")'
        ),
        "reverify_dxf": (
            f'from app.cad_style_ssot import enforce_cad_dxf_standards, audit_dxf_quality\n'
            f'import ezdxf\n'
            f'doc = ezdxf.readfile("{fname}")\n'
            f'enforce_cad_dxf_standards(doc)\n'
            f'doc.saveas("{fname}")\n'
            f'res = audit_dxf_quality("{fname}")\n'
            f'assert res["ok"], f"CAD quality audit failed: {{res}}"'
        ),
    }


# =============================================================================
# 3. MAIN PUBLIC ENTRYPOINT: enrich_dxf_for_ai(...)
# =============================================================================
def enrich_dxf_for_ai(
    doc_or_path: Union[str, Path, Any],
    *,
    sheet_id: str = "",
    generator: str = "",
    bridge_summary: str = "",
    parametric_inputs: Optional[dict[str, Any]] = None,
    write_sidecars: bool = False,
    save_dxf: bool = False,
) -> dict[str, Any]:
    """Enrich an AutoCAD DXF (in-memory `ezdxf.Drawing` or on-disk `.dxf`) with AI-explanatory metadata.

    Performs:
      - Step A: Self-documenting `layer.description` on every layer (`<= 240` ASCII chars).
      - Step B: AutoCAD `$CUSTOMPROPERTY` metadata (`DL_APP`, `DL_VERSION`, `DL_SHEET_ID`,
        `DL_GENERATOR`, `DL_BRIDGE_SUMMARY`, `DL_UNITS`, `DL_PAPER_BBOX`, `DL_TITLEBLOCK_BBOX`,
        `DL_AI_GUIDE_SIDECAR`, `DL_AI_EDIT_RULES`).
      - Step C: Fast single-pass semantic sheet inspection + non-visual `DL_AI_MAP` XDATA tagging.
      - Step D: Complete `ai_guide` dict + optional `<stem>.ai_guide.json` & `<stem>.ai_edit_readme.md`.
    """
    dxf_path: Path | None = None
    if isinstance(doc_or_path, (str, Path)):
        dxf_path = Path(doc_or_path)
        doc = ezdxf.readfile(str(dxf_path))
    else:
        doc = doc_or_path

    dxf_filename = dxf_path.name if dxf_path is not None else f"{sheet_id or 'drawing'}.dxf"
    stem = dxf_path.stem if dxf_path is not None else (sheet_id or "drawing")
    eff_sheet_id = _ascii_clean(sheet_id or stem, 80)
    eff_generator = _ascii_clean(generator or "design_line_smart_bridge", 80)

    # ---- Step C (Part 1): Fast single-pass scan of ModelSpace entities
    msp = doc.modelspace()
    ent_records: list[dict[str, Any]] = []
    text_recs: list[dict[str, Any]] = []
    layer_entity_counts: dict[str, int] = {}

    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")

    for ent in msp:
        etype = ent.dxftype()
        lname = str(ent.dxf.get("layer", "0") or "0")
        layer_entity_counts[lname] = layer_entity_counts.get(lname, 0) + 1
        geom = _fast_entity_geom(ent, etype)
        if geom is None:
            continue
        cx, cy, x0, y0, x1, y1, z0, z1 = geom
        if x0 < min_x:
            min_x = x0
        if y0 < min_y:
            min_y = y0
        if x1 > max_x:
            max_x = x1
        if y1 > max_y:
            max_y = y1
        if z0 < min_z:
            min_z = z0
        if z1 > max_z:
            max_z = z1

        handle = str(ent.dxf.get("handle", "") or "")
        txt = _extract_entity_text(ent, etype) if etype in ("TEXT", "MTEXT", "DIMENSION") else ""
        rec = {
            "ent": ent,
            "handle": handle,
            "etype": etype,
            "layer": lname,
            "layer_u": lname.upper(),
            "cx": cx,
            "cy": cy,
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "y1": y1,
            "text": txt,
            "text_h": (
                float(ent.dxf.get("height", 2.0) or 2.0)
                if etype == "TEXT"
                else (float(ent.dxf.get("char_height", 2.0) or 2.0) if etype == "MTEXT" else 0.0)
            ),
        }
        ent_records.append(rec)
        if etype in ("TEXT", "MTEXT") and txt:
            text_recs.append(rec)

    if not math.isfinite(min_x):
        paper_bbox = [0.0, 0.0, 841.0, 594.0]
        is_3d_model = False
    else:
        paper_bbox = _round_bbox([min_x, min_y, max_x, max_y]) or [0.0, 0.0, 841.0, 594.0]
        z_span = max_z - min_z
        has_tb_layer = any(("TITLE_BLOCK" in r["layer_u"] or "TITLEBLOCK" in r["layer_u"]) for r in ent_records)
        is_3d_model = bool(z_span > 50.0 and not has_tb_layer)

    # Detect Titleblock + Fields
    tb_bbox = _detect_titleblock_bbox(ent_records, paper_bbox, is_3d_model)
    titleblock_fields = _extract_titleblock_fields(text_recs, tb_bbox)

    # Detect Views & Cluster Entities
    views, ent_to_view = _detect_views_and_assign_entities(ent_records, text_recs, tb_bbox, paper_bbox, is_3d_model)

    # Detect Bar Marks, Bubbles, Callouts & BBS Rows
    bar_marks, bar_mark_roles = _extract_bar_marks(ent_records, text_recs, tb_bbox, ent_to_view)

    # Detect Dimensions, RL Markers & General Notes
    dims_notes, dim_note_roles = _extract_dimensions_and_notes(ent_records, text_recs, tb_bbox, ent_to_view)

    # ---- Step A: Self-Documenting Layer Table (`layer.description`)
    layers_guide: list[dict[str, Any]] = []
    for lyr in doc.layers:
        lname = str(lyr.dxf.name)
        aci = abs(int(lyr.dxf.get("color", 7) or 7))
        lw_raw = int(lyr.dxf.get("lineweight", -3) or -3)
        lw_mm = round(lw_raw / 100.0, 2) if lw_raw >= 0 else 0.0
        lt = str(lyr.dxf.get("linetype", "CONTINUOUS") or "CONTINUOUS")
        desc = describe_layer_for_ai(lname, aci_color=aci, lineweight_100mm=lw_raw)
        try:
            lyr.description = desc
        except Exception:
            pass
        layers_guide.append({
            "name": lname,
            "aci_color": aci,
            "plot_lineweight_mm": lw_mm,
            "linetype": lt,
            "entity_count": int(layer_entity_counts.get(lname, 0)),
            "description": desc,
        })
    layers_guide.sort(key=lambda item: (-item["entity_count"], item["name"]))

    # ---- Step B: AutoCAD Header `$CUSTOMPROPERTY` Metadata (idempotent)
    eff_summary = _infer_bridge_summary(bridge_summary, parametric_inputs, titleblock_fields)
    sidecar_json_name = f"{stem}.ai_guide.json"
    sidecar_md_name = f"{stem}.ai_edit_readme.md"
    custom_props: list[tuple[str, str]] = [
        ("DL_APP", "Design Line Smart Bridge"),
        ("DL_VERSION", str(APP_VERSION)),
        ("DL_SHEET_ID", eff_sheet_id),
        ("DL_GENERATOR", eff_generator),
        ("DL_BRIDGE_SUMMARY", eff_summary),
        ("DL_UNITS", "mm"),
        ("DL_PAPER_BBOX", json.dumps(paper_bbox)),
        ("DL_TITLEBLOCK_BBOX", json.dumps(tb_bbox) if tb_bbox else "none"),
        ("DL_AI_GUIDE_SIDECAR", _ascii_clean(sidecar_json_name, 160)),
        ("DL_AI_EDIT_RULES", "ACI7_TEXT; LWDISPLAY=0; REBAR_CONST_WIDTH=0; KEEP_OUTSIDE_TITLEBLOCK"),
    ]
    try:
        cv = doc.header.custom_vars
        existing_dl_keys = [k for (k, _v) in list(cv) if str(k).startswith("DL_")]
        for old_k in existing_dl_keys:
            try:
                cv.remove(old_k)
            except Exception:
                pass
        for ck, cv_val in custom_props:
            cv.append(ck, _ascii_clean(cv_val, 240))
    except Exception as exc:
        logger.debug("Could not write $CUSTOMPROPERTY vars on %s: %s", dxf_filename, exc)

    # ---- Step C (Part 2): Attach Non-Visual AutoCAD XDATA (`APPID="DL_AI_MAP"`)
    tagged_count = 0
    try:
        if DL_AI_MAP_APPID not in doc.appids:
            doc.appids.add(DL_AI_MAP_APPID)

        tb_handle_to_field = {info["handle"]: fkey for fkey, info in titleblock_fields.items() if info.get("handle")}
        view_title_handles = {v["title_handle"]: v for v in views if v.get("title_handle")}
        view_scale_handles = {v["scale_handle"]: v for v in views if v.get("scale_handle")}

        def _set_map_xdata(ent: Any, payload_str: str) -> None:
            nonlocal tagged_count
            try:
                ent.set_xdata(DL_AI_MAP_APPID, [(1000, _ascii_clean(payload_str, _MAX_XDATA_STR_LEN))])
                tagged_count += 1
            except Exception:
                pass

        # Priority 1: High-value semantic entities (titleblock fields, view titles/scales, bar marks, dims, RLs, notes)
        tagged_handles: set[str] = set()
        for rec in ent_records:
            h = rec["handle"]
            ent = rec["ent"]
            vid = ent_to_view.get(h, "")
            if h in tb_handle_to_field:
                _set_map_xdata(ent, f"role=titleblock_field;field={tb_handle_to_field[h]}")
                tagged_handles.add(h)
            elif h in view_title_handles:
                v = view_title_handles[h]
                sc_part = f";scale={v['scale_label']}" if v.get("scale_label") else ""
                _set_map_xdata(ent, f"role=view_title;view={v['view_id']}{sc_part}")
                tagged_handles.add(h)
            elif h in view_scale_handles:
                v = view_scale_handles[h]
                _set_map_xdata(ent, f"role=view_scale;view={v['view_id']};scale={v['scale_label']}")
                tagged_handles.add(h)
            elif h in bar_mark_roles:
                role_m, mk_m = bar_mark_roles[h]
                _set_map_xdata(ent, f"role={role_m};view={vid};mark={mk_m}")
                tagged_handles.add(h)
            elif rec["etype"] == "DIMENSION":
                _set_map_xdata(ent, f"role=dimension;view={vid}")
                tagged_handles.add(h)
            elif h in dim_note_roles:
                role_d, fld_d = dim_note_roles[h]
                _set_map_xdata(ent, f"role={role_d};view={vid};field={fld_d}")
                tagged_handles.add(h)

        # Priority 2: Key drawing geometry (rebar, concrete, steel, PT, range arrows) tagged with view & role
        geom_tagged = 0
        for rec in ent_records:
            if geom_tagged >= _MAX_XDATA_GEOM_ENTITIES:
                break
            h = rec["handle"]
            if h in tagged_handles:
                continue
            vid = ent_to_view.get(h, "")
            if not vid:
                continue
            lu = rec["layer_u"]
            if lu.startswith("REBAR_"):
                role_g = "rebar"
            elif lu.startswith("PT_"):
                role_g = "pt_cable"
            elif lu.startswith("STEEL_"):
                role_g = "steel"
            elif "RANGE" in lu:
                role_g = "range_arrow"
            elif "CONC" in lu or "SUBSTRUCTURE" in lu or "FOUNDATION" in lu or "PILE" in lu or "GIRDER" in lu or "DECK" in lu:
                role_g = "concrete"
            elif rec["etype"] in ("TEXT", "MTEXT"):
                role_g = "annotation"
            else:
                continue
            _set_map_xdata(rec["ent"], f"role={role_g};view={vid}")
            geom_tagged += 1
    except Exception as exc:
        logger.debug("XDATA DL_AI_MAP tagging warning on %s: %s", dxf_filename, exc)

    # Save enriched DXF back to disk BEFORE hashing so sha256 matches the enriched file!
    if save_dxf and dxf_path is not None:
        doc.saveas(str(dxf_path))

    sha256_hex = ""
    if dxf_path is not None and dxf_path.is_file():
        try:
            sha256_hex = hashlib.sha256(dxf_path.read_bytes()).hexdigest()
        except Exception:
            sha256_hex = ""

    # ---- Step D: Build Complete `ai_guide` Dictionary
    ai_edit_guardrails: dict[str, Any] = {
        "never_use_dark_truecolor_rgb": {
            "enforced": True,
            "luminance_threshold": 110.0,
            "rule": "Never assign dark TrueColor RGB (luminance < 110) to layers or entities; dark RGB becomes invisible on AutoCAD dark modelspace.",
        },
        "text_must_use_aci_7": {
            "enforced": True,
            "forbidden_aci": [5, 8, 250, 251, 252],
            "rule": "All readable TEXT/MTEXT, titles, notes, bar marks, and titleblock values must use pure ACI 7 (auto-inverts White on dark CAD and Black on white PDF).",
        },
        "keep_lwdisplay_0": {
            "enforced": True,
            "header_var": "$LWDISPLAY",
            "expected_value": 0,
            "rule": "Keep $LWDISPLAY = 0 so zoomed-out modelspace never blobs rebar; ISO plot lineweights remain stored on layers.",
        },
        "rebar_const_width_0": {
            "enforced": True,
            "max_const_width": 0.45,
            "max_layer_lineweight_mm": 0.35,
            "rule": "Never set const_width > 0.45 on rebar LWPOLYLINEs (except crisp circular cut-bar dots <= 0.50); control rebar thickness strictly via ISO BYLAYER lineweight <= 0.35 mm.",
        },
        "keep_entities_outside_titleblock_forbidden_bbox": {
            "enforced": bool(tb_bbox is not None),
            "titleblock_forbidden_bbox": tb_bbox,
            "rule": "Never draw or shift drawing geometry/annotations inside titleblock_forbidden_bbox; edit titleblock fields only via titleblock_fields handles.",
        },
        "update_bbs_totals_when_editing_bar_marks": {
            "enforced": True,
            "formula": "weight_kg = qty * (cut_len_mm / 1000.0) * (dia_mm ** 2 / 162.2)",
            "rule": "Whenever modifying any bar mark diameter, spacing, count, or cut length, update bubble callouts, BBS row text, and total steel weight consistently.",
        },
        "reverify_with_audit_dxf_quality": {
            "enforced": True,
            "command": "from app.cad_style_ssot import audit_dxf_quality; assert audit_dxf_quality(path)['ok']",
            "rule": "After every programmatic DXF edit, re-open with ezdxf and verify audit_dxf_quality(path)['ok'] == True.",
        },
    }

    recipes = _build_ezdxf_recipes(dxf_filename, titleblock_fields, bar_marks, views, dims_notes)

    ai_guide: dict[str, Any] = {
        "schema": "design_line_dxf_ai_guide_v1",
        "meta": {
            "dxf_filename": dxf_filename,
            "sha256": sha256_hex,
            "sheet_id": eff_sheet_id,
            "generator": eff_generator,
            "app_version": str(APP_VERSION),
            "bridge_summary": eff_summary,
            "units": "mm",
            "is_3d_model": is_3d_model,
            "paper_bbox": paper_bbox,
            "titleblock_forbidden_bbox": tb_bbox,
            "total_entities": len(ent_records),
            "tagged_xdata_entities": tagged_count,
            "sidecar_json": sidecar_json_name,
            "sidecar_readme_md": sidecar_md_name,
            "generated_at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "parametric_inputs": _sanitize_parametric_inputs(parametric_inputs),
        "layers": layers_guide,
        "views": views,
        "bar_marks": bar_marks,
        "titleblock_fields": titleblock_fields,
        "dimensions_and_notes": dims_notes,
        "ai_edit_guardrails": ai_edit_guardrails,
        "ezdxf_recipes": recipes,
    }

    if write_sidecars and dxf_path is not None:
        json_p = dxf_path.with_name(sidecar_json_name)
        md_p = dxf_path.with_name(sidecar_md_name)
        json_p.write_text(json.dumps(ai_guide, ensure_ascii=False, indent=2), encoding="utf-8")
        md_p.write_text(render_ai_edit_readme_md(ai_guide), encoding="utf-8")

    return ai_guide


# =============================================================================
# 4. HUMAN + AI READABLE MARKDOWN COMPANION CHEAT-SHEET
# =============================================================================
def render_ai_edit_readme_md(guide: dict[str, Any]) -> str:
    """Render a crisp, scannable Markdown cheat-sheet companion for any enriched DXF."""
    meta = guide.get("meta") or {}
    layers = guide.get("layers") or []
    views = guide.get("views") or []
    tb_fields = guide.get("titleblock_fields") or {}
    bar_marks = guide.get("bar_marks") or []
    dn = guide.get("dimensions_and_notes") or {}
    recipes = guide.get("ezdxf_recipes") or {}

    def _esc(val: Any, limit: int = 80) -> str:
        s = str(val if val is not None else "").replace("|", "/").replace("\n", " ").strip()
        return (s[: limit - 3] + "...") if len(s) > limit else s

    lines: list[str] = [
        f"# AI DXF Editing Guide — `{meta.get('dxf_filename', 'sheet.dxf')}`",
        "",
        "> **Self-Describing CAD Output (`Design Line Smart Bridge v" + str(meta.get("app_version", APP_VERSION)) + "`, K-259)**",
        "> This DXF contains embedded `layer.description`, `$CUSTOMPROPERTY` (`DL_*`) metadata, and non-visual `DL_AI_MAP` XDATA.",
        f"> Full machine-readable handle map: `{meta.get('sidecar_json', '')}`",
        "",
        "## 1. Sheet Summary & Coordinate Bounds",
        f"- **Sheet ID:** `{meta.get('sheet_id', '')}` | **Generator:** `{meta.get('generator', '')}`",
        f"- **Bridge Summary:** {meta.get('bridge_summary', '')}",
        f"- **Units:** `{meta.get('units', 'mm')}` | **3D Model:** `{bool(meta.get('is_3d_model'))}` | **Total Entities:** `{meta.get('total_entities', 0)}` (XDATA-tagged: `{meta.get('tagged_xdata_entities', 0)}`)",
        f"- **Paper BBox `[xmin, ymin, xmax, ymax]`:** `{meta.get('paper_bbox')}`",
        f"- **Titleblock Forbidden Zone `[xmin, ymin, xmax, ymax]`:** `{meta.get('titleblock_forbidden_bbox') or 'none'}` *(NEVER place/shift view geometry here!)*",
        "",
    ]

    # Layers table
    lines.append("## 2. CAD Layers & Pen Rules")
    lines.append("| Layer | ACI | Plot LW (mm) | Entities | Role & AI Edit Rule |")
    lines.append("|---|---:|---:|---:|---|")
    for lyr in layers:
        if lyr.get("entity_count", 0) == 0 and lyr.get("name") in ("0", "Defpoints"):
            continue
        lines.append(
            f"| `{_esc(lyr.get('name'), 32)}` | {lyr.get('aci_color', 7)} | {lyr.get('plot_lineweight_mm', 0.0):.2f} | "
            f"{lyr.get('entity_count', 0)} | {_esc(lyr.get('description'), 120)} |"
        )
    lines.append("")

    # Views table
    lines.append("## 3. Detected Views & Scales")
    lines.append("| View ID | Title | Scale | Title Handle | Paper BBox | Entities |")
    lines.append("|---|---|---|---|---|---:|")
    for v in views:
        lines.append(
            f"| `{_esc(v.get('view_id'), 36)}` | {_esc(v.get('title'), 52)} | `{_esc(v.get('scale_label') or '-', 14)}` | "
            f"`{v.get('title_handle') or '-'}` | `{v.get('paper_bbox')}` | {v.get('entity_count', 0)} |"
        )
    lines.append("")

    # Titleblock fields table
    if tb_fields:
        lines.append("## 4. Titleblock Field Handles (Direct Surgical Edit)")
        lines.append("| Field | Handle | Current Text | Position (x, y) |")
        lines.append("|---|---|---|---|")
        for fkey, info in tb_fields.items():
            lines.append(
                f"| `{fkey}` | `{info.get('handle', '')}` | {_esc(info.get('text', ''), 64)} | `{info.get('pos')}` |"
            )
        lines.append("")

    # Bar marks table
    if bar_marks:
        lines.append("## 5. Bar Marks, Callouts & BBS Schedule Handles")
        lines.append("> **IS:2502 BBS Check Formula:** `weight_kg = qty * (cut_len_mm / 1000.0) * (dia_mm ** 2 / 162.2)`")
        lines.append("")
        lines.append("| Mark | Dia (mm) | Spacing / Count | Bubble Handles | Callout Handles | BBS Row Handles |")
        lines.append("|---|---:|---|---|---|---|")
        for bm in bar_marks[:60]:
            bh = ", ".join(f"`{h}`" for h in (bm.get("bubble_handles") or [])[:4]) or "-"
            ch = ", ".join(f"`{h}`" for h in (bm.get("callout_text_handles") or [])[:4]) or "-"
            sh = ", ".join(f"`{h}`" for h in (bm.get("schedule_row_handles") or [])[:4]) or "-"
            lines.append(
                f"| `{bm.get('mark')}` | {bm.get('dia_mm') or '-'} | {_esc(bm.get('spacing_or_count') or '-', 24)} | {bh} | {ch} | {sh} |"
            )
        lines.append("")

    # Dimensions & RL markers summary
    rl_list = dn.get("rl_markers") or []
    notes_list = dn.get("general_notes") or []
    lines.append("## 6. Dimensions, RL Elevation Markers & Notes")
    lines.append(f"- **Native `DIMENSION` Entities:** `{dn.get('dimension_count', 0)}`")
    lines.append(f"- **RL Elevation Markers:** `{len(rl_list)}` | **General Notes:** `{len(notes_list)}`")
    if rl_list:
        lines.append("")
        lines.append("| RL Label | Value | Handle | Full Text |")
        lines.append("|---|---|---|---|")
        for rl in rl_list[:20]:
            lines.append(f"| `{rl.get('label')}` | `{rl.get('rl_value')}` | `{rl.get('handle')}` | {_esc(rl.get('text'), 54)} |")
    lines.append("")

    # Guardrails
    lines.extend([
        "## 7. Mandatory AutoCAD & IRC AI Edit Guardrails",
        "1. **NEVER use dark TrueColor RGB** (`luminance < 110`) on layers or entities — invisible on AutoCAD dark modelspace.",
        "2. **ALL readable TEXT/MTEXT must use pure `ACI 7`** (auto-inverts White on dark screen & Black on white PDF; never `ACI 5, 8, 250, 251, 252`).",
        "3. **Keep `$LWDISPLAY = 0`** so zoomed-out modelspace never renders thick rebar blobs.",
        "4. **Keep rebar `LWPOLYLINE` `const_width = 0.0`** (`<= 0.45`); control thickness strictly via ISO BYLAYER lineweight `<= 0.35 mm`.",
        f"5. **Keep all drawing geometry outside `titleblock_forbidden_bbox` (`{meta.get('titleblock_forbidden_bbox') or 'none'}`)**.",
        "6. **Re-sync BBS totals** whenever editing any bar diameter, spacing, or count (`weight_kg = qty * (cut_len_mm/1000) * (dia_mm^2 / 162.2)`).",
        "7. **Always verify after editing:** `from app.cad_style_ssot import audit_dxf_quality; assert audit_dxf_quality(path)['ok']`.",
        "",
        "## 8. Quick `ezdxf` Surgical Edit Recipes",
    ])
    for rname, code in recipes.items():
        lines.append(f"### `{rname}`")
        lines.append("```python")
        lines.append(code)
        lines.append("```")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# =============================================================================
# 5. IN-MEMORY DXF BYTES & ZIP BUNDLE ENRICHMENT HELPERS
# =============================================================================
def enrich_dxf_bytes_for_ai(
    dxf_bytes: bytes,
    *,
    filename: str = "drawing.dxf",
    sheet_id: str = "",
    generator: str = "",
    bridge_summary: str = "",
    parametric_inputs: Optional[dict[str, Any]] = None,
) -> tuple[bytes, dict[str, Any]]:
    """Enrich raw in-memory `.dxf` bytes cleanly, returning `(enriched_bytes, ai_guide)`."""
    if not dxf_bytes:
        return dxf_bytes, {}
    with tempfile.TemporaryDirectory(prefix="dl_ai_dxf_") as td:
        fname = Path(filename or "drawing.dxf").name
        if not fname.lower().endswith(".dxf"):
            fname = f"{fname}.dxf"
        fp = Path(td) / fname
        fp.write_bytes(dxf_bytes)
        guide = enrich_dxf_for_ai(
            fp,
            sheet_id=sheet_id or fp.stem,
            generator=generator,
            bridge_summary=bridge_summary,
            parametric_inputs=parametric_inputs,
            write_sidecars=False,
            save_dxf=True,
        )
        return fp.read_bytes(), guide


def _render_zip_master_readme(master_index: dict[str, Any]) -> str:
    sheets = master_index.get("sheets") or []
    lines = [
        f"# AI DXF Editing Master Guide — `{master_index.get('zip_filename', 'Bridge_CAD_Pack.zip')}`",
        "",
        f"> **Design Line Smart Bridge v{master_index.get('app_version', APP_VERSION)} (K-259 Self-Describing DXF Bundle)**",
        f"> **Bridge Summary:** {master_index.get('bridge_summary', '')}",
        f"> **Total Enriched DXF Sheets:** `{len(sheets)}` | **Machine Index:** `AI_DXF_EDITING_MASTER_INDEX.json`",
        "",
        "Every `.dxf` inside this ZIP has been enriched with:",
        "1. Self-documenting AutoCAD `layer.description` on every layer.",
        "2. AutoCAD `$CUSTOMPROPERTY` (`DL_*`) metadata (`DL_APP`, `DL_VERSION`, `DL_SHEET_ID`, `DL_PAPER_BBOX`, `DL_TITLEBLOCK_BBOX`, `DL_AI_GUIDE_SIDECAR`).",
        "3. Non-visual `DL_AI_MAP` XDATA (`role=...;view=...;mark=...;field=...`) on semantic entities.",
        "4. Side-by-side companion `<sheet>.ai_guide.json` + `<sheet>.ai_edit_readme.md` files right next to each `.dxf`!",
        "",
        "## Included DXF Sheets",
        "| Sheet DXF Path | Sheet ID | Views | Bar Marks | Entities | Companion Guide |",
        "|---|---|---:|---:|---:|---|",
    ]
    for sh in sheets:
        lines.append(
            f"| `{sh.get('dxf_arcname')}` | `{sh.get('sheet_id')}` | {sh.get('view_count', 0)} | "
            f"{sh.get('bar_mark_count', 0)} | {sh.get('total_entities', 0)} | `{sh.get('ai_guide_arcname')}` |"
        )
    lines.extend([
        "",
        "## Quick AI Workflow",
        "1. Open `AI_DXF_EDITING_MASTER_INDEX.json` (or any sheet's `<stem>.ai_guide.json`) to locate exact DXF handles, view bounding boxes, scales, and bar marks.",
        "2. Edit target entities surgically via `doc.entitydb.get(handle)` or query by `ent.get_xdata('DL_AI_MAP')`.",
        "3. Preserve mandatory guardrails: pure `ACI 7` text, `$LWDISPLAY = 0`, rebar `const_width = 0.0`, stay outside `titleblock_forbidden_bbox`, and re-sync IS:2502 BBS totals.",
        "4. Verify with `audit_dxf_quality(dxf_path)['ok'] == True`.",
        "",
    ])
    return "\n".join(lines)


def bundle_ai_guides_into_zip(
    zip_path: Union[str, Path],
    *,
    bridge_summary: str = "",
    parametric_inputs: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Enrich every `.dxf` inside an exported `.zip`, add sidecar `.ai_guide.json` + `.ai_edit_readme.md`,
    and append root-level `AI_DXF_EDITING_MASTER_INDEX.json` + `AI_DXF_EDITING_README.md`.

    Atomically replaces `zip_path` (`os.replace`) and never fails the export if a single exotic DXF errors.
    """
    zp = Path(zip_path)
    if not zp.is_file():
        raise FileNotFoundError(f"ZIP file not found: {zp}")

    sheets_index: list[dict[str, Any]] = []
    warnings: list[str] = []
    inferred_summary = bridge_summary

    tmp_zip_path = zp.with_name(f".{zp.name}.{os.getpid()}.ai_tmp.zip")
    try:
        with tempfile.TemporaryDirectory(prefix="dl_ai_zip_") as td:
            td_p = Path(td)
            with zipfile.ZipFile(zp, "r") as zin, zipfile.ZipFile(
                tmp_zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
            ) as zout:
                dxf_sidecar_arcnames: set[str] = set()
                # Pre-collect DXF arcnames so any pre-existing sidecars are cleanly replaced (idempotent)
                in_infos = zin.infolist()
                for info in in_infos:
                    nm = info.filename
                    if nm.startswith("__MACOSX/") or info.is_dir():
                        continue
                    if nm.lower().endswith(".dxf"):
                        base_arc = nm[:-4]
                        dxf_sidecar_arcnames.add(f"{base_arc}.ai_guide.json")
                        dxf_sidecar_arcnames.add(f"{base_arc}.ai_edit_readme.md")

                for idx_i, info in enumerate(in_infos):
                    arc = info.filename
                    if info.is_dir():
                        continue
                    if arc.startswith("__MACOSX/"):
                        zout.writestr(info, zin.read(arc))
                        continue
                    if arc in (
                        "AI_DXF_EDITING_MASTER_INDEX.json",
                        "AI_DXF_EDITING_README.md",
                    ) or arc in dxf_sidecar_arcnames:
                        continue

                    raw_entry = zin.read(arc)
                    if not arc.lower().endswith(".dxf"):
                        zout.writestr(info, raw_entry)
                        continue

                    # Enrich DXF inside isolated per-entry subfolder so filename & stem match arcname 1:1
                    arc_p = Path(arc)
                    entry_dir = td_p / f"s{idx_i:03d}"
                    entry_dir.mkdir(parents=True, exist_ok=True)
                    local_dxf = entry_dir / arc_p.name
                    local_dxf.write_bytes(raw_entry)
                    try:
                        guide = enrich_dxf_for_ai(
                            local_dxf,
                            sheet_id=arc_p.stem,
                            generator="design_line_smart_bridge_zip",
                            bridge_summary=bridge_summary,
                            parametric_inputs=parametric_inputs,
                            write_sidecars=False,
                            save_dxf=True,
                        )
                        enriched_bytes = local_dxf.read_bytes()
                        # Keep sidecar filename metadata aligned with original arcname stem
                        guide["meta"]["dxf_filename"] = arc_p.name
                        guide["meta"]["sidecar_json"] = f"{arc_p.stem}.ai_guide.json"
                        guide["meta"]["sidecar_readme_md"] = f"{arc_p.stem}.ai_edit_readme.md"
                        if not inferred_summary and guide["meta"].get("bridge_summary"):
                            inferred_summary = str(guide["meta"]["bridge_summary"])

                        readme_md = render_ai_edit_readme_md(guide)
                        guide_arc = f"{arc[:-4]}.ai_guide.json"
                        readme_arc = f"{arc[:-4]}.ai_edit_readme.md"

                        zout.writestr(arc, enriched_bytes)
                        zout.writestr(guide_arc, json.dumps(guide, ensure_ascii=False, indent=2).encode("utf-8"))
                        zout.writestr(readme_arc, readme_md.encode("utf-8"))

                        sheets_index.append({
                            "dxf_arcname": arc,
                            "ai_guide_arcname": guide_arc,
                            "ai_readme_arcname": readme_arc,
                            "sheet_id": guide["meta"].get("sheet_id", arc_p.stem),
                            "is_3d_model": bool(guide["meta"].get("is_3d_model")),
                            "paper_bbox": guide["meta"].get("paper_bbox"),
                            "titleblock_forbidden_bbox": guide["meta"].get("titleblock_forbidden_bbox"),
                            "total_entities": int(guide["meta"].get("total_entities", 0)),
                            "view_count": len(guide.get("views") or []),
                            "views": [
                                {
                                    "view_id": v.get("view_id"),
                                    "title": v.get("title"),
                                    "scale_label": v.get("scale_label"),
                                }
                                for v in (guide.get("views") or [])
                            ],
                            "bar_mark_count": len(guide.get("bar_marks") or []),
                            "bar_marks": [b.get("mark") for b in (guide.get("bar_marks") or [])[:40]],
                            "titleblock_field_keys": sorted((guide.get("titleblock_fields") or {}).keys()),
                        })
                    except Exception as exc:
                        logger.warning("Skipping AI DXF enrichment for %s in %s: %s", arc, zp.name, exc)
                        warnings.append(f"{arc}: {exc}")
                        zout.writestr(arc, raw_entry)

                master_index: dict[str, Any] = {
                    "schema": "design_line_dxf_ai_master_index_v1",
                    "app": "Design Line Smart Bridge",
                    "app_version": str(APP_VERSION),
                    "zip_filename": zp.name,
                    "bridge_summary": _ascii_clean(inferred_summary or "Design Line Smart Bridge CAD Pack", 220),
                    "generated_at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "dxf_count": len(sheets_index),
                    "sheets": sheets_index,
                    "warnings": warnings,
                    "global_ai_edit_rules": [
                        "Use exact handles from each sheet's <stem>.ai_guide.json (or query DL_AI_MAP XDATA).",
                        "All readable TEXT/MTEXT must use pure ACI 7 (zero dark TrueColor RGB luminance < 110).",
                        "Keep $LWDISPLAY = 0 and rebar LWPOLYLINE const_width = 0.0 (ISO BYLAYER LW <= 0.35 mm).",
                        "Never place geometry inside titleblock_forbidden_bbox.",
                        "Verify every edited DXF with audit_dxf_quality(path)['ok'] == True.",
                    ],
                }
                zout.writestr(
                    "AI_DXF_EDITING_MASTER_INDEX.json",
                    json.dumps(master_index, ensure_ascii=False, indent=2).encode("utf-8"),
                )
                zout.writestr(
                    "AI_DXF_EDITING_README.md",
                    _render_zip_master_readme(master_index).encode("utf-8"),
                )

        os.replace(tmp_zip_path, zp)
        return master_index
    except Exception:
        try:
            tmp_zip_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def bundle_ai_guides_into_zip_bytes(
    zip_bytes: bytes,
    *,
    zip_filename: str = "Bridge_CAD_Pack.zip",
    bridge_summary: str = "",
    parametric_inputs: Optional[dict[str, Any]] = None,
) -> tuple[bytes, dict[str, Any]]:
    """Enrich an in-memory `.zip` byte payload cleanly via `bundle_ai_guides_into_zip`."""
    if not zip_bytes:
        return zip_bytes, {}
    with tempfile.TemporaryDirectory(prefix="dl_ai_zipb_") as td:
        zp = Path(td) / (Path(zip_filename or "Bridge_CAD_Pack.zip").name)
        zp.write_bytes(zip_bytes)
        idx = bundle_ai_guides_into_zip(
            zp,
            bridge_summary=bridge_summary,
            parametric_inputs=parametric_inputs,
        )
        return zp.read_bytes(), idx
