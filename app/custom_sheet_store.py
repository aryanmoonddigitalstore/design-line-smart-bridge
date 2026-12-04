"""Bridge-Type-Scoped Custom Drawing Sheet & Sheet Group Store (v6.29.0 — K-100).

Design principles:
  1. Every Sheet Template and Sheet Group belongs strictly to ONE specific `bridge_type`
     (`psci`, `tbeam`, `box`, `slab`, `splate`, `sbox`, `truss`, `boxb`, `arch`, `extra`, `cable`, `susp`) —
     NEVER mixed as a generic common list across unrelated bridge types.
  2. Existing default GAD/GFC sheets (`SH01` GAD-1, `SH02` GAD-2, `SH03`..`SH08`) are pre-built as
     rich editable box-layout blueprints tailored specifically to each bridge type! Users can edit them
     directly (saved cleanly as overrides with 1-click Reset to Default) or clone them into new custom sheets.
  3. Any Sheet or entire Sheet Group can be explicitly cloned/remapped to ANOTHER bridge type
     (`clone_sheet_to_bridge_type` / `clone_group_to_bridge_type`) so engineers can reuse their layout
     styling across bridge types while keeping each bridge type's library clean and specific.
  4. Atomic JSON persistence into `CUSTOM_SHEETS_STORE_PATH` (`DATA_ROOT/knowledge_base/custom_sheets_store.json`).
"""

from __future__ import annotations

import copy
import json
import threading
import time
import uuid
from typing import Any

from app.app_paths import CUSTOM_SHEETS_STORE_PATH, ensure_runtime_dirs

_LOCK = threading.RLock()

# ISO Paper Sizes (Landscape mm: W x H)
PAPER_SIZES_MM: dict[str, tuple[float, float]] = {
    "A0": (1189.0, 841.0),
    "A1": (841.0, 594.0),
    "A2": (594.0, 420.0),
    "A3": (420.0, 297.0),
    "A4": (297.0, 210.0),
}

BRIDGE_TYPES_META: dict[str, dict[str, Any]] = {
    "psci": {
        "label": "PSC I-Girder Bridge",
        "short": "PSC I-Girder",
        "super_comp": "psci_girder",
        "has_xg": True,
        "is_culvert": False,
        "is_psc": True,
    },
    "tbeam": {
        "label": "RCC T-Beam Girder Bridge",
        "short": "RCC T-Beam",
        "super_comp": "tbeam_3g",
        "has_xg": True,
        "is_culvert": False,
        "is_psc": False,
    },
    "box": {
        "label": "PSC Single-Cell Box Girder",
        "short": "PSC Box Girder",
        "super_comp": "psc_box_1cell",
        "has_xg": False,
        "is_culvert": False,
        "is_psc": True,
    },
    "slab": {
        "label": "Solid / PSC Slab Bridge",
        "short": "Solid / PSC Slab",
        "super_comp": "solid_slab",
        "has_xg": False,
        "is_culvert": False,
        "is_psc": False,
    },
    "splate": {
        "label": "Steel Plate Girder Composite",
        "short": "Steel Plate Girder",
        "super_comp": "tbeam_3g",
        "has_xg": True,
        "is_culvert": False,
        "is_psc": False,
    },
    "sbox": {
        "label": "Steel Box Girder Composite",
        "short": "Steel Box Girder",
        "super_comp": "tbeam_3g",
        "has_xg": True,
        "is_culvert": False,
        "is_psc": False,
    },
    "truss": {
        "label": "Steel Truss Bridge",
        "short": "Steel Truss",
        "super_comp": "tbeam_3g",
        "has_xg": True,
        "is_culvert": False,
        "is_psc": False,
    },
    "boxb": {
        "label": "RCC Multi-Cell Box Culvert",
        "short": "RCC Box Culvert",
        "super_comp": "box_2cell",
        "has_xg": False,
        "is_culvert": True,
        "is_psc": False,
    },
    "arch": {
        "label": "Concrete / Steel Arch Bridge",
        "short": "Arch Bridge",
        "super_comp": "tbeam_3g",
        "has_xg": True,
        "is_culvert": False,
        "is_psc": False,
    },
    "extra": {
        "label": "Extradosed Bridge",
        "short": "Extradosed",
        "super_comp": "psc_box_1cell",
        "has_xg": False,
        "is_culvert": False,
        "is_psc": True,
    },
    "cable": {
        "label": "Cable-Stayed Bridge",
        "short": "Cable-Stayed",
        "super_comp": "psc_box_1cell",
        "has_xg": False,
        "is_culvert": False,
        "is_psc": True,
    },
    "susp": {
        "label": "Suspension Bridge",
        "short": "Suspension",
        "super_comp": "tbeam_3g",
        "has_xg": True,
        "is_culvert": False,
        "is_psc": False,
    },
}

VALID_BOX_KINDS = {
    "cad_view",
    "bbs_table",
    "boq_table",
    "salient_table",
    "general_notes",
    "ast_scorecard",
    "titleblock",
    "custom_text",
}

SUPER_COMP_SET = {"psci_girder", "tbeam_3g", "psc_box_1cell", "solid_slab", "box_2cell"}


def normalize_bridge_type(bt: str | None) -> str:
    s = str(bt or "psci").strip().lower()
    if s in BRIDGE_TYPES_META:
        return s
    # Friendly aliases
    if "psci" in s or "i-girder" in s or "psc i" in s:
        return "psci"
    if "boxb" in s or "culvert" in s:
        return "boxb"
    if "psc" in s and "box" in s:
        return "box"
    if "sbox" in s or ("steel" in s and "box" in s):
        return "sbox"
    if "splate" in s or "plate" in s:
        return "splate"
    if "truss" in s:
        return "truss"
    if "slab" in s:
        return "slab"
    if "tbeam" in s or "t-beam" in s:
        return "tbeam"
    if "extra" in s:
        return "extra"
    if "cable" in s:
        return "cable"
    if "arch" in s:
        return "arch"
    if "susp" in s:
        return "susp"
    return "psci"


def _default_notes_for_bridge(bt: str) -> list[str]:
    meta = BRIDGE_TYPES_META.get(bt, BRIDGE_TYPES_META["psci"])
    notes = [
        "1. ALL DIMENSIONS ARE IN MILLIMETERS AND LEVELS IN METERS UNLESS NOTED OTHERWISE.",
        "2. DESIGN CONFORMS TO IRC:6-2017, IRC:112-2020, IRC:78-2014, IRC:83 & MoRTH 5TH REV.",
        "3. REINFORCEMENT: HYSD TMT Fe500D CONFORMING TO IS:1786; BAR BENDING PER IS:2502 & SP:34.",
    ]
    if meta["is_psc"]:
        notes.append("3A. PRESTRESSING: 15.2mm 7-WIRE LRPC CLASS-II STRANDS (fpk=1860 MPa) PER IS:14268; GROUTED HDPE DUCTS.")
    notes.extend([
        "4. CLEAR COVER: SUPERSTRUCTURE 45mm, PIER/ABUTMENT 50mm, FOUNDATION/PILES 75mm (IRC:112 TABLE 14.2).",
        "5. LAP LENGTH = 50d (STAGGERED <= 50% AT ANY SECTION); CLOSED STIRRUPS TO HAVE 135 DEG SEISMIC HOOKS (10d).",
        "6. DO NOT SCALE DRAWING; FOLLOW WRITTEN DIMENSIONS ONLY. READ WITH APPROVED STRUCTURAL DESIGN REPORT.",
    ])
    return notes


def _mk_box(
    bid: str,
    kind: str,
    label: str,
    x: float,
    y: float,
    w: float,
    h: float,
    **extra: Any,
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": bid,
        "kind": kind if kind in VALID_BOX_KINDS else "cad_view",
        "label": label,
        "subtitle": str(extra.pop("subtitle", "") or ""),
        "x_mm": round(float(x), 1),
        "y_mm": round(float(y), 1),
        "w_mm": round(max(25.0, float(w)), 1),
        "h_mm": round(max(18.0, float(h)), 1),
        "show_frame": bool(extra.pop("show_frame", True)),
        "show_title": bool(extra.pop("show_title", kind != "titleblock")),
        "scope": str(extra.pop("scope", "full_bridge_assembly") or "full_bridge_assembly"),
        "components": list(extra.pop("components", []) or []),
        "view_type": str(extra.pop("view_type", "elevation") or "elevation"),
        "station_ratio": round(float(extra.pop("station_ratio", 0.50)), 3),
        "include_rebar": bool(extra.pop("include_rebar", True)),
        "scale_mode": str(extra.pop("scale_mode", "auto") or "auto"),
        "scale_denom": int(extra.pop("scale_denom", 50) or 50),
        "show_dims": bool(extra.pop("show_dims", True)),
        "show_callouts": bool(extra.pop("show_callouts", True)),
        "show_cut_planes": bool(extra.pop("show_cut_planes", True)),
        "saved_cut_id": str(extra.pop("saved_cut_id", "") or ""),
        "bbs_scope": str(extra.pop("bbs_scope", "active_bridge") or "active_bridge"),
        "bbs_max_cols": int(extra.pop("bbs_max_cols", 0) or 0),  # 0 = auto
        "notes_lines": list(extra.pop("notes_lines", []) or []),
        "custom_text": str(extra.pop("custom_text", "") or ""),
        "show_north_arrow": bool(extra.pop("show_north_arrow", False)),
    }
    return base


def _default_tb(bt: str, sheet_no: str, dwg_title: str) -> dict[str, str]:
    bshort = BRIDGE_TYPES_META.get(bt, BRIDGE_TYPES_META["psci"])["short"].upper()
    return {
        "consultant_name": "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
        "client_name": "STATE PWD (B&R) / HIGHWAY DIVISION",
        "project_title": f"CONSTRUCTION OF {bshort} ROAD BRIDGE",
        "drawing_title": dwg_title,
        "drawing_no": f"AIC/BRG/2026/{bt.upper()}-{sheet_no}",
        "scale_label": "AS SHOWN",
        "revision": "R0",
        "designed_by": "CIVIL NX",
        "checked_by": "SR. ENGR",
        "approved_by": "AIC",
    }


def _sheet_shell(
    bt: str,
    sheet_no: str,
    name: str,
    dwg_title: str,
    boxes: list[dict[str, Any]],
    paper: str = "A1",
    desc: str = "",
) -> dict[str, Any]:
    w_mm, h_mm = PAPER_SIZES_MM.get(paper, (841.0, 594.0))
    return {
        "id": f"builtin_{bt}_{sheet_no}",
        "sheet_no": sheet_no,
        "name": name,
        "description": desc,
        "bridge_type": bt,
        "source_builtin_id": sheet_no,
        "is_builtin": True,
        "is_customized": False,
        "paper_size": paper,
        "orientation": "landscape",
        "width_mm": w_mm,
        "height_mm": h_mm,
        "margin_mm": 12.0,
        "show_border": True,
        "show_zone_grid": True,
        "titleblock_meta": _default_tb(bt, sheet_no, dwg_title),
        "boxes": boxes,
        "updated_at": "",
    }


def build_default_sheets_for_bridge_type(bt_raw: str) -> list[dict[str, Any]]:
    """Generate the editable built-in GAD-1, GAD-2 & GFC blueprint sheets specifically tailored to `bt_raw`."""
    bt = normalize_bridge_type(bt_raw)
    meta = BRIDGE_TYPES_META[bt]
    sup = meta["super_comp"]
    bname = meta["short"]
    notes = _default_notes_for_bridge(bt)

    if meta["is_culvert"]:
        # RCC Multi-Cell Box Culvert specific sheets (NO Pier/Abutment clutter!)
        sh01 = _sheet_shell(
            bt, "SH01",
            f"GAD-1 · {bname} Elevation, Plan & Salient Features",
            f"{bname.upper()} — GENERAL ARRANGEMENT DRAWING (GAD-1)",
            [
                _mk_box("bx_elev", "cad_view", "LONGITUDINAL ELEVATION (GAD)", 18, 18, 560, 235, scope="single_component", components=["box_2cell"], view_type="elevation", include_rebar=False),
                _mk_box("bx_plan", "cad_view", "TOP PLAN VIEW (CARRIAGEWAY & WING WALLS)", 18, 260, 560, 225, scope="single_component", components=["box_2cell"], view_type="plan", include_rebar=False),
                _mk_box("bx_sal", "salient_table", "BRIDGE SALIENT FEATURES & DESIGN DATA", 585, 18, 238, 235),
                _mk_box("bx_notes", "general_notes", "GENERAL NOTES & IRC SPECIFICATIONS", 585, 260, 238, 225, notes_lines=notes),
                _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
            ],
            desc="Editable GAD-1 sheet for Multi-Cell Box Culvert (Concrete-only GAD views + Salient Features + Notes).",
        )
        sh02 = _sheet_shell(
            bt, "SH02",
            f"GAD-2 · {bname} Cross-Section, BOQ & Concrete Hatch",
            f"{bname.upper()} — TYPICAL CROSS-SECTION & QUANTITIES (GAD-2)",
            [
                _mk_box("bx_sec", "cad_view", "TYPICAL CROSS-SECTION A-A (CONCRETE & HAUNCHES)", 18, 18, 540, 467, scope="single_component", components=["box_2cell"], view_type="cross_section", station_ratio=0.50, include_rebar=False),
                _mk_box("bx_boq", "boq_table", "ABSTRACT OF QUANTITIES (CONCRETE & STEEL)", 565, 18, 258, 230),
                _mk_box("bx_ast", "ast_scorecard", "IRC:112 STRUCTURAL VERIFICATION SCORECARD", 565, 255, 258, 230),
                _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
            ],
            desc="Editable GAD-2 sheet with Concrete-Only hatched box section, BOQ summary & IRC:112 scorecard.",
        )
        sh03 = _sheet_shell(
            bt, "SH03",
            f"SH03 · {bname} Complete Reinforcement & IS:2502 BBS",
            f"{bname.upper()} — REINFORCEMENT DETAILS & BAR BENDING SCHEDULE",
            [
                _mk_box("bx_sec_rf", "cad_view", "CROSS-SECTION REINFORCEMENT (AT MID-BARREL)", 18, 18, 445, 235, scope="single_component", components=["box_2cell"], view_type="cross_section", station_ratio=0.50, include_rebar=True),
                _mk_box("bx_elev_rf", "cad_view", "LONGITUDINAL SECTION REINFORCEMENT", 18, 260, 445, 225, scope="single_component", components=["box_2cell"], view_type="longitudinal_section", station_ratio=0.50, include_rebar=True),
                _mk_box("bx_bbs", "bbs_table", "SCHEDULE OF REINFORCEMENT (IS:2502)", 470, 18, 353, 355, bbs_scope="box_2cell"),
                _mk_box("bx_notes", "general_notes", "GENERAL NOTES", 470, 380, 353, 105, notes_lines=notes[:5]),
                _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
            ],
            desc="Editable Box Culvert Reinforcement sheet with Cross-Section, Longitudinal Section & IS:2502 BBS.",
        )
        return [sh01, sh02, sh03]

    # Standard Bridge Types (Superstructure + Substructure + Foundation + Abutment)
    # SH01: GAD-1 (Elevation + Plan + Salient Data + Notes + Titleblock) — A1 Landscape (841 x 594 mm)
    sh01 = _sheet_shell(
        bt, "SH01",
        f"GAD-1 · {bname} Elevation, Plan & Salient Features",
        f"{bname.upper()} — GENERAL ARRANGEMENT DRAWING (GAD-1)",
        [
            _mk_box("bx_elev", "cad_view", "LONGITUDINAL ELEVATION (GENERAL ARRANGEMENT)", 18, 18, 565, 235, scope="full_bridge_assembly", view_type="elevation", include_rebar=False),
            _mk_box("bx_plan", "cad_view", "TOP PLAN VIEW (DECK, CARRIAGEWAY & SUBSTRUCTURE)", 18, 260, 565, 225, scope="full_bridge_assembly", view_type="plan", include_rebar=False),
            _mk_box("bx_sal", "salient_table", "BRIDGE SALIENT FEATURES & DESIGN PARAMETERS", 590, 18, 233, 235),
            _mk_box("bx_notes", "general_notes", "GENERAL NOTES & IRC SPECIFICATIONS", 590, 260, 233, 225, notes_lines=notes),
            _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
        ],
        desc=f"Editable default GAD-1 for {bname}: Full Bridge Concrete Elevation & Plan + Salient Data + General Notes.",
    )

    # SH02: GAD-2 (Cross-Section Mid-Span + Cross-Section Support + Pier/Junction Side View + BOQ)
    sh02 = _sheet_shell(
        bt, "SH02",
        f"GAD-2 · {bname} Cross-Sections, Pier Profile & Quantities",
        f"{bname.upper()} — CROSS-SECTIONS, SUBSTRUCTURE GAD & QUANTITIES (GAD-2)",
        [
            _mk_box("bx_sec_mid", "cad_view", f"TYPICAL CROSS-SECTION AT MID-SPAN ({bname.upper()})", 18, 18, 395, 235, scope="single_component", components=[sup], view_type="cross_section", station_ratio=0.50, include_rebar=False),
            _mk_box("bx_sec_sup", "cad_view", f"CROSS-SECTION AT SUPPORT / END-BLOCK (0.08L)", 420, 18, 403, 235, scope="single_component", components=[sup], view_type="cross_section", station_ratio=0.08, include_rebar=False),
            _mk_box("bx_pier_gad", "cad_view", "PIER, CAP & FOUNDATION ELEVATION (GAD)", 18, 260, 395, 225, scope="pier_assembly", view_type="elevation", include_rebar=False),
            _mk_box("bx_boq", "boq_table", "ABSTRACT OF QUANTITIES (CONCRETE & STEEL)", 420, 260, 200, 225),
            _mk_box("bx_ast", "ast_scorecard", "IRC:112 / MIDAS CHECK SCORECARD", 626, 260, 197, 225),
            _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
        ],
        desc=f"Editable default GAD-2 for {bname}: Mid-span & Support Concrete Sections + Pier GAD + BOQ + IRC Scorecard.",
    )

    # SH03: Superstructure Reinforcement + PT Cables (if PSC) + IS:2502 BBS
    sh03_title = f"{bname.upper()} — SUPERSTRUCTURE REINFORCEMENT" + (" & PT CABLES" if meta["is_psc"] else "") + " + BBS"
    sh03 = _sheet_shell(
        bt, "SH03",
        f"SH03 · {bname} Superstructure Rebar" + (" + PT Cables" if meta["is_psc"] else "") + " & BBS",
        sh03_title,
        [
            _mk_box("bx_sup_elev", "cad_view", f"LONGITUDINAL ELEVATION & {'PT CABLE PROFILE' if meta['is_psc'] else 'REINFORCEMENT'}", 18, 18, 465, 230, scope="single_component", components=[sup], view_type="elevation", include_rebar=True),
            _mk_box("bx_sup_mid", "cad_view", "CROSS-SECTION A-A (MID-SPAN 0.50L)", 18, 255, 230, 230, scope="single_component", components=[sup], view_type="cross_section", station_ratio=0.50, include_rebar=True),
            _mk_box("bx_sup_end", "cad_view", "CROSS-SECTION B-B (SUPPORT 0.08L)", 253, 255, 230, 230, scope="single_component", components=[sup], view_type="cross_section", station_ratio=0.08, include_rebar=True),
            _mk_box("bx_sup_bbs", "bbs_table", f"SUPERSTRUCTURE BAR BENDING SCHEDULE ({'HYSD + PT LRPC' if meta['is_psc'] else 'IS:2502'})", 490, 18, 333, 355, bbs_scope=sup),
            _mk_box("bx_sup_notes", "general_notes", "SUPERSTRUCTURE NOTES", 490, 380, 333, 105, notes_lines=notes[:5]),
            _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
        ],
        desc=f"Editable Superstructure Rebar sheet tailored to {bname} with Mid-Span & Support Sections + complete BBS.",
    )

    # SH04: Pier Cap & Pier Column Reinforcement + BBS
    sh04 = _sheet_shell(
        bt, "SH04",
        f"SH04 · {bname} Pier Cap & Pier Column Rebar + BBS",
        f"{bname.upper()} — PIER CAP & PIER COLUMN REINFORCEMENT + BBS",
        [
            _mk_box("bx_pcap_el", "cad_view", "PIER CAP & PIER ELEVATION (REINFORCEMENT)", 18, 18, 455, 235, scope="custom", components=["pier_cap", "pier_circ"], view_type="elevation", include_rebar=True),
            _mk_box("bx_pcap_sec", "cad_view", "PIER CAP CROSS-SECTION (CANTILEVER)", 18, 260, 224, 225, scope="single_component", components=["pier_cap"], view_type="cross_section", station_ratio=0.50, include_rebar=True),
            _mk_box("bx_pcol_sec", "cad_view", "PIER COLUMN HORIZONTAL SECTION", 249, 260, 224, 225, scope="single_component", components=["pier_circ"], view_type="horizontal_plan_section", station_ratio=0.50, include_rebar=True),
            _mk_box("bx_p_bbs", "bbs_table", "PIER CAP & COLUMN BBS (IS:2502)", 480, 18, 343, 360, bbs_scope="pier_cap"),
            _mk_box("bx_p_notes", "general_notes", "SUBSTRUCTURE NOTES", 480, 384, 343, 101, notes_lines=notes[:4]),
            _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
        ],
        desc=f"Editable Substructure sheet for {bname}: Pier Cap + Pier Column views & IS:2502 BBS.",
    )

    # SH05: Abutment & Dirt-Wall Reinforcement + BBS
    sh05 = _sheet_shell(
        bt, "SH05",
        f"SH05 · {bname} Abutment & Dirt-Wall Rebar + BBS",
        f"{bname.upper()} — ABUTMENT & DIRT-WALL REINFORCEMENT + BBS",
        [
            _mk_box("bx_ab_sec", "cad_view", "ABUTMENT CROSS-SECTION (STEM, SEAT & DIRT WALL)", 18, 18, 455, 235, scope="single_component", components=["abutment"], view_type="cross_section", station_ratio=0.50, include_rebar=True),
            _mk_box("bx_ab_el", "cad_view", "ABUTMENT FRONT ELEVATION (REINFORCEMENT)", 18, 260, 455, 225, scope="single_component", components=["abutment"], view_type="elevation", include_rebar=True),
            _mk_box("bx_ab_bbs", "bbs_table", "ABUTMENT BAR BENDING SCHEDULE (IS:2502)", 480, 18, 343, 360, bbs_scope="abutment"),
            _mk_box("bx_ab_notes", "general_notes", "ABUTMENT & BACKFILL NOTES", 480, 384, 343, 101, notes_lines=notes[:4]),
            _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
        ],
        desc=f"Editable Abutment & Dirt-Wall reinforcement sheet for {bname}.",
    )

    # SH06: Foundation (Pile Cap / Open Footing / Well) Reinforcement + BBS
    sh06 = _sheet_shell(
        bt, "SH06",
        f"SH06 · {bname} Foundation Setting-Out & Rebar + BBS",
        f"{bname.upper()} — FOUNDATION REINFORCEMENT & SETTING-OUT + BBS",
        [
            _mk_box("bx_fnd_plan", "cad_view", "FOUNDATION PLAN & PILE SETTING-OUT", 18, 18, 455, 235, scope="pier_assembly", view_type="plan", include_rebar=True),
            _mk_box("bx_fnd_el", "cad_view", "FOUNDATION & PILE SHAFT ELEVATION", 18, 260, 455, 225, scope="single_component", components=["pile_cap"], view_type="elevation", include_rebar=True),
            _mk_box("bx_fnd_bbs", "bbs_table", "FOUNDATION BAR BENDING SCHEDULE (IS:2502)", 480, 18, 343, 360, bbs_scope="pile_cap"),
            _mk_box("bx_fnd_notes", "general_notes", "FOUNDATION & PCC NOTES", 480, 384, 343, 101, notes_lines=notes[:4]),
            _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
        ],
        desc=f"Editable Foundation reinforcement & setting-out sheet for {bname}.",
    )

    # SH07: Full Active Bridge Combined Reinforcement Elevation + Master BBS Sheet
    sh07 = _sheet_shell(
        bt, "SH07",
        f"SH07 · {bname} Complete Bridge Rebar Overview & Master BBS",
        f"{bname.upper()} — COMPLETE BRIDGE REINFORCEMENT & MASTER BBS",
        [
            _mk_box("bx_full_el", "cad_view", "FULL ACTIVE BRIDGE ELEVATION & BAR MARKS", 18, 18, 425, 345, scope="full_bridge_assembly", view_type="elevation", include_rebar=True),
            _mk_box("bx_full_bbs", "bbs_table", "COMPLETE MASTER BAR BENDING SCHEDULE (ALL ACTIVE PARTS)", 450, 18, 373, 467, bbs_scope="active_bridge", bbs_max_cols=2),
            _mk_box("bx_full_boq", "boq_table", "SUMMARY OF CONCRETE & STEEL QUANTITIES", 18, 370, 425, 115),
            _mk_box("bx_tb", "titleblock", "TITLE BLOCK", 18, 492, 805, 84),
        ],
        desc=f"Complete single-sheet Master Overview for {bname}: Full Bridge Elevation + 2-Column Master BBS + BOQ.",
    )

    return [sh01, sh02, sh03, sh04, sh05, sh06, sh07]


def build_default_groups_for_bridge_type(bt_raw: str) -> list[dict[str, Any]]:
    bt = normalize_bridge_type(bt_raw)
    meta = BRIDGE_TYPES_META[bt]
    bname = meta["short"]
    if meta["is_culvert"]:
        return [
            {
                "id": f"grp_builtin_{bt}_gad",
                "name": f"{bname} — GAD Approval Pack (2 Sheets)",
                "bridge_type": bt,
                "description": "Collective GAD-1 + GAD-2 submission pack (Combined PDF + AutoCAD DXFs).",
                "sheet_ids": [f"builtin_{bt}_SH01", f"builtin_{bt}_SH02"],
                "is_builtin": True,
                "updated_at": "",
            },
            {
                "id": f"grp_builtin_{bt}_full",
                "name": f"{bname} — Complete GFC Submission Set (3 Sheets)",
                "bridge_type": bt,
                "description": "All Box Culvert GAD + Reinforcement + BBS sheets collectively.",
                "sheet_ids": [f"builtin_{bt}_SH01", f"builtin_{bt}_SH02", f"builtin_{bt}_SH03"],
                "is_builtin": True,
                "updated_at": "",
            },
        ]
    return [
        {
            "id": f"grp_builtin_{bt}_gad",
            "name": f"{bname} — PWD / NHAI GAD Approval Pack (GAD-1 + GAD-2)",
            "bridge_type": bt,
            "description": "Collective GAD-1 (Elevation & Plan) + GAD-2 (Cross-Sections, Pier & BOQ) pack.",
            "sheet_ids": [f"builtin_{bt}_SH01", f"builtin_{bt}_SH02"],
            "is_builtin": True,
            "updated_at": "",
        },
        {
            "id": f"grp_builtin_{bt}_gfc",
            "name": f"{bname} — Complete GFC Submission Pack (SH01–SH07)",
            "bridge_type": bt,
            "description": "Full 7-sheet collective pack: GAD-1, GAD-2, Superstructure, Pier, Abutment, Foundation & Master BBS.",
            "sheet_ids": [
                f"builtin_{bt}_SH01",
                f"builtin_{bt}_SH02",
                f"builtin_{bt}_SH03",
                f"builtin_{bt}_SH04",
                f"builtin_{bt}_SH05",
                f"builtin_{bt}_SH06",
                f"builtin_{bt}_SH07",
            ],
            "is_builtin": True,
            "updated_at": "",
        },
    ]


def _load_raw_store() -> dict[str, Any]:
    with _LOCK:
        if CUSTOM_SHEETS_STORE_PATH.is_file():
            try:
                data = json.loads(CUSTOM_SHEETS_STORE_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {
                        "custom_sheets": list(data.get("custom_sheets") or []),
                        "builtin_overrides": dict(data.get("builtin_overrides") or {}),
                        "custom_groups": list(data.get("custom_groups") or []),
                        "group_overrides": dict(data.get("group_overrides") or {}),
                    }
            except Exception:
                pass
        return {
            "custom_sheets": [],
            "builtin_overrides": {},
            "custom_groups": [],
            "group_overrides": {},
        }


def _save_raw_store(data: dict[str, Any]) -> None:
    with _LOCK:
        ensure_runtime_dirs()
        tmp = CUSTOM_SHEETS_STORE_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(CUSTOM_SHEETS_STORE_PATH)


def normalize_sheet_payload(raw: dict[str, Any], default_bt: str = "psci") -> dict[str, Any]:
    bt = normalize_bridge_type(raw.get("bridge_type") or default_bt)
    paper = str(raw.get("paper_size") or "A1").upper().strip()
    orient = "portrait" if str(raw.get("orientation") or "landscape").lower().strip() == "portrait" else "landscape"
    if paper in PAPER_SIZES_MM:
        pw, ph = PAPER_SIZES_MM[paper]
        if orient == "portrait":
            pw, ph = ph, pw
    else:
        paper = "CUSTOM"
        pw = max(210.0, min(2000.0, float(raw.get("width_mm") or 841.0)))
        ph = max(210.0, min(1500.0, float(raw.get("height_mm") or 594.0)))
    if paper == "CUSTOM":
        pw = max(210.0, min(2000.0, float(raw.get("width_mm") or pw)))
        ph = max(210.0, min(1500.0, float(raw.get("height_mm") or ph)))

    sid = str(raw.get("id") or f"cs_{bt}_{uuid.uuid4().hex[:8]}").strip()[:64]
    sheet_no = str(raw.get("sheet_no") or "CS01").strip().upper()[:16] or "CS01"
    name = " ".join(str(raw.get("name") or f"Custom Sheet {sheet_no}").strip().split())[:120]
    tb_raw = raw.get("titleblock_meta") if isinstance(raw.get("titleblock_meta"), dict) else {}
    tb_def = _default_tb(bt, sheet_no, name.upper())
    tb_clean = {k: str(tb_raw.get(k) if tb_raw.get(k) is not None else tb_def[k]).strip()[:140] for k in tb_def}

    boxes_out: list[dict[str, Any]] = []
    for idx, b in enumerate(raw.get("boxes") or []):
        if not isinstance(b, dict):
            continue
        bid = str(b.get("id") or f"bx_{idx + 1}_{uuid.uuid4().hex[:4]}").strip()[:40]
        kind = str(b.get("kind") or "cad_view").strip().lower()
        if kind not in VALID_BOX_KINDS:
            kind = "cad_view"
        x_mm = max(0.0, min(pw - 20.0, float(b.get("x_mm") or 18.0)))
        y_mm = max(0.0, min(ph - 18.0, float(b.get("y_mm") or 18.0)))
        w_mm = max(25.0, min(pw - x_mm, float(b.get("w_mm") or 200.0)))
        h_mm = max(18.0, min(ph - y_mm, float(b.get("h_mm") or 140.0)))
        boxes_out.append({
            "id": bid,
            "kind": kind,
            "label": str(b.get("label") or kind.replace("_", " ").upper()).strip()[:90],
            "subtitle": str(b.get("subtitle") or "").strip()[:90],
            "x_mm": round(x_mm, 1),
            "y_mm": round(y_mm, 1),
            "w_mm": round(w_mm, 1),
            "h_mm": round(h_mm, 1),
            "show_frame": bool(b.get("show_frame", True)),
            "show_title": bool(b.get("show_title", kind != "titleblock")),
            "scope": str(b.get("scope") or "full_bridge_assembly").strip()[:40],
            "components": [str(c).strip() for c in (b.get("components") or []) if str(c).strip()][:13],
            "view_type": str(b.get("view_type") or "elevation").strip().lower(),
            "station_ratio": round(max(0.02, min(0.98, float(b.get("station_ratio") if b.get("station_ratio") is not None else 0.50))), 3),
            "include_rebar": bool(b.get("include_rebar", True)),
            "scale_mode": "fixed" if str(b.get("scale_mode") or "auto").lower() == "fixed" else "auto",
            "scale_denom": max(5, min(1000, int(b.get("scale_denom") or 50))),
            "show_dims": bool(b.get("show_dims", True)),
            "show_callouts": bool(b.get("show_callouts", True)),
            "show_cut_planes": bool(b.get("show_cut_planes", True)),
            "saved_cut_id": str(b.get("saved_cut_id") or "").strip()[:48],
            "bbs_scope": str(b.get("bbs_scope") or "active_bridge").strip()[:40],
            "bbs_max_cols": max(0, min(4, int(b.get("bbs_max_cols") or 0))),
            "notes_lines": [str(x).strip()[:160] for x in (b.get("notes_lines") or []) if str(x).strip()][:30],
            "custom_text": str(b.get("custom_text") or "")[:2000],
            "show_north_arrow": bool(b.get("show_north_arrow", False)),
        })

    return {
        "id": sid,
        "sheet_no": sheet_no,
        "name": name,
        "description": str(raw.get("description") or "").strip()[:240],
        "bridge_type": bt,
        "source_builtin_id": str(raw.get("source_builtin_id") or "").strip()[:24],
        "is_builtin": bool(raw.get("is_builtin", sid.startswith("builtin_"))),
        "is_customized": bool(raw.get("is_customized", False)),
        "paper_size": paper,
        "orientation": orient,
        "width_mm": round(pw, 1),
        "height_mm": round(ph, 1),
        "margin_mm": round(max(5.0, min(30.0, float(raw.get("margin_mm") if raw.get("margin_mm") is not None else 12.0))), 1),
        "show_border": bool(raw.get("show_border", True)),
        "show_zone_grid": bool(raw.get("show_zone_grid", True)),
        "titleblock_meta": tb_clean,
        "boxes": boxes_out,
        "updated_at": str(raw.get("updated_at") or time.strftime("%Y-%m-%d %H:%M:%S")),
    }


def list_sheets_for_bridge_type(bt_raw: str) -> list[dict[str, Any]]:
    """Return ONLY the sheets belonging to `bt_raw` (Editable Built-ins with user overrides + Custom Sheets)."""
    bt = normalize_bridge_type(bt_raw)
    store = _load_raw_store()
    overrides = store.get("builtin_overrides") or {}
    out: list[dict[str, Any]] = []
    for sh in build_default_sheets_for_bridge_type(bt):
        if sh["id"] in overrides and isinstance(overrides[sh["id"]], dict):
            ov = normalize_sheet_payload(overrides[sh["id"]], default_bt=bt)
            ov["id"] = sh["id"]
            ov["bridge_type"] = bt
            ov["is_builtin"] = True
            ov["is_customized"] = True
            ov["source_builtin_id"] = sh["source_builtin_id"]
            out.append(ov)
        else:
            out.append(sh)
    for cs in store.get("custom_sheets") or []:
        if isinstance(cs, dict) and normalize_bridge_type(cs.get("bridge_type")) == bt:
            norm = normalize_sheet_payload(cs, default_bt=bt)
            norm["is_builtin"] = False
            out.append(norm)
    return out


def get_sheet_by_id(sheet_id: str, bt_hint: str | None = None) -> dict[str, Any] | None:
    sid = str(sheet_id or "").strip()
    if not sid:
        return None
    # Check hinted bridge type first, then scan all bridge types
    bts = [normalize_bridge_type(bt_hint)] if bt_hint else []
    for bt in BRIDGE_TYPES_META:
        if bt not in bts:
            bts.append(bt)
    for bt in bts:
        for sh in list_sheets_for_bridge_type(bt):
            if sh["id"] == sid:
                return sh
    return None


def save_sheet(raw_sheet: dict[str, Any]) -> dict[str, Any]:
    """Save a custom sheet OR save edits to a built-in GAD/GFC sheet cleanly (strictly scoped to its bridge_type)."""
    if not isinstance(raw_sheet, dict):
        raise ValueError("Sheet payload must be a JSON object.")
    sh = normalize_sheet_payload(raw_sheet)
    sh["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with _LOCK:
        store = _load_raw_store()
        if sh["id"].startswith("builtin_"):
            sh["is_builtin"] = True
            sh["is_customized"] = True
            store["builtin_overrides"][sh["id"]] = sh
        else:
            sh["is_builtin"] = False
            sh["is_customized"] = False
            custom = [c for c in (store.get("custom_sheets") or []) if isinstance(c, dict) and c.get("id") != sh["id"]]
            custom.append(sh)
            store["custom_sheets"] = custom
        _save_raw_store(store)
    return sh


def reset_builtin_sheet(sheet_id: str) -> dict[str, Any]:
    """Restore an edited built-in GAD/GFC sheet back to its factory layout."""
    sid = str(sheet_id or "").strip()
    if not sid.startswith("builtin_"):
        raise ValueError("Only built-in GAD/GFC sheets can be reset.")
    with _LOCK:
        store = _load_raw_store()
        store.get("builtin_overrides", {}).pop(sid, None)
        _save_raw_store(store)
    sh = get_sheet_by_id(sid)
    if not sh:
        raise ValueError(f"Built-in sheet not found: {sid}")
    return sh


def delete_custom_sheet(sheet_id: str) -> dict[str, Any]:
    """Delete a user custom sheet (or reset a built-in override) and detach it from groups."""
    sid = str(sheet_id or "").strip()
    with _LOCK:
        store = _load_raw_store()
        if sid.startswith("builtin_"):
            store.get("builtin_overrides", {}).pop(sid, None)
            _save_raw_store(store)
            return {"ok": True, "action": "reset_builtin", "sheet_id": sid}
        before = len(store.get("custom_sheets") or [])
        store["custom_sheets"] = [c for c in (store.get("custom_sheets") or []) if isinstance(c, dict) and c.get("id") != sid]
        # Cleanly remove deleted sheet from custom/overridden groups
        for g in store.get("custom_groups") or []:
            if isinstance(g, dict) and isinstance(g.get("sheet_ids"), list):
                g["sheet_ids"] = [x for x in g["sheet_ids"] if x != sid]
        for g in (store.get("group_overrides") or {}).values():
            if isinstance(g, dict) and isinstance(g.get("sheet_ids"), list):
                g["sheet_ids"] = [x for x in g["sheet_ids"] if x != sid]
        _save_raw_store(store)
        return {"ok": True, "deleted": len(store["custom_sheets"]) < before, "sheet_id": sid}


def _remap_sheet_boxes_for_bridge_type(sheet: dict[str, Any], target_bt: str) -> dict[str, Any]:
    """Remap superstructure components & labels cleanly when cloning a sheet to another bridge type."""
    t_bt = normalize_bridge_type(target_bt)
    t_meta = BRIDGE_TYPES_META[t_bt]
    t_sup = t_meta["super_comp"]
    cloned = copy.deepcopy(sheet)
    cloned["id"] = f"cs_{t_bt}_{uuid.uuid4().hex[:8]}"
    cloned["bridge_type"] = t_bt
    cloned["is_builtin"] = False
    cloned["is_customized"] = False
    cloned["source_builtin_id"] = ""
    cloned["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tb = cloned.get("titleblock_meta") or {}
    tb["drawing_no"] = f"AIC/BRG/2026/{t_bt.upper()}-{cloned.get('sheet_no', 'CS01')}"
    tb["project_title"] = f"CONSTRUCTION OF {t_meta['short'].upper()} ROAD BRIDGE"
    cloned["titleblock_meta"] = tb

    for bx in cloned.get("boxes") or []:
        comps = [t_sup if c in SUPER_COMP_SET else c for c in (bx.get("components") or [])]
        if t_meta["is_culvert"]:
            comps = ["box_2cell"]
            if bx.get("scope") in ("full_bridge_assembly", "pier_assembly", "abutment_assembly", "super_pier_assembly"):
                bx["scope"] = "single_component"
        bx["components"] = list(dict.fromkeys(comps))
        if bx.get("bbs_scope") in SUPER_COMP_SET:
            bx["bbs_scope"] = t_sup
        if bx.get("kind") == "general_notes" and not bx.get("notes_lines"):
            bx["notes_lines"] = _default_notes_for_bridge(t_bt)
    return cloned


def clone_sheet_to_bridge_type(
    source_sheet_id: str,
    target_bridge_type: str,
    new_name: str | None = None,
    new_sheet_no: str | None = None,
) -> dict[str, Any]:
    """Clone ANY existing sheet (built-in or custom) into a new customizable sheet strictly for `target_bridge_type`."""
    src = get_sheet_by_id(source_sheet_id)
    if not src:
        raise ValueError(f"Source sheet not found: {source_sheet_id}")
    t_bt = normalize_bridge_type(target_bridge_type)
    t_short = BRIDGE_TYPES_META[t_bt]["short"]
    cloned = _remap_sheet_boxes_for_bridge_type(src, t_bt)
    if new_name and new_name.strip():
        cloned["name"] = new_name.strip()[:120]
    else:
        cloned["name"] = f"{src['name']} ({t_short} Custom)"[:120]
    if new_sheet_no and new_sheet_no.strip():
        cloned["sheet_no"] = new_sheet_no.strip().upper()[:16]
    return save_sheet(cloned)


# =============================================================================
# SHEET GROUPS / COLLECTIVE DRAWING SETS (BRIDGE-TYPE SCOPED)
# =============================================================================
def _normalize_group(raw: dict[str, Any], default_bt: str = "psci") -> dict[str, Any]:
    bt = normalize_bridge_type(raw.get("bridge_type") or default_bt)
    gid = str(raw.get("id") or f"grp_{bt}_{uuid.uuid4().hex[:8]}").strip()[:64]
    name = " ".join(str(raw.get("name") or "Custom Drawing Group").strip().split())[:120]
    valid_ids = {s["id"] for s in list_sheets_for_bridge_type(bt)}
    sids = [str(x).strip() for x in (raw.get("sheet_ids") or []) if str(x).strip() in valid_ids]
    # Preserve user order, remove duplicates
    dedup_sids = list(dict.fromkeys(sids))
    return {
        "id": gid,
        "name": name,
        "bridge_type": bt,
        "description": str(raw.get("description") or "").strip()[:240],
        "sheet_ids": dedup_sids,
        "is_builtin": bool(raw.get("is_builtin", gid.startswith("grp_builtin_"))),
        "is_customized": bool(raw.get("is_customized", False)),
        "updated_at": str(raw.get("updated_at") or time.strftime("%Y-%m-%d %H:%M:%S")),
    }


def list_groups_for_bridge_type(bt_raw: str) -> list[dict[str, Any]]:
    bt = normalize_bridge_type(bt_raw)
    store = _load_raw_store()
    g_ov = store.get("group_overrides") or {}
    out: list[dict[str, Any]] = []
    for g in build_default_groups_for_bridge_type(bt):
        if g["id"] in g_ov and isinstance(g_ov[g["id"]], dict):
            ov = _normalize_group(g_ov[g["id"]], default_bt=bt)
            ov["id"] = g["id"]
            ov["bridge_type"] = bt
            ov["is_builtin"] = True
            ov["is_customized"] = True
            out.append(ov)
        else:
            out.append(g)
    for cg in store.get("custom_groups") or []:
        if isinstance(cg, dict) and normalize_bridge_type(cg.get("bridge_type")) == bt:
            norm = _normalize_group(cg, default_bt=bt)
            norm["is_builtin"] = False
            out.append(norm)
    return out


def get_group_by_id(group_id: str, bt_hint: str | None = None) -> dict[str, Any] | None:
    gid = str(group_id or "").strip()
    if not gid:
        return None
    bts = [normalize_bridge_type(bt_hint)] if bt_hint else []
    for bt in BRIDGE_TYPES_META:
        if bt not in bts:
            bts.append(bt)
    for bt in bts:
        for g in list_groups_for_bridge_type(bt):
            if g["id"] == gid:
                return g
    return None


def save_group(raw_group: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw_group, dict):
        raise ValueError("Group payload must be a JSON object.")
    grp = _normalize_group(raw_group)
    grp["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with _LOCK:
        store = _load_raw_store()
        if grp["id"].startswith("grp_builtin_"):
            grp["is_builtin"] = True
            grp["is_customized"] = True
            store["group_overrides"][grp["id"]] = grp
        else:
            grp["is_builtin"] = False
            custom = [g for g in (store.get("custom_groups") or []) if isinstance(g, dict) and g.get("id") != grp["id"]]
            custom.append(grp)
            store["custom_groups"] = custom
        _save_raw_store(store)
    return grp


def delete_custom_group(group_id: str) -> dict[str, Any]:
    gid = str(group_id or "").strip()
    with _LOCK:
        store = _load_raw_store()
        if gid.startswith("grp_builtin_"):
            store.get("group_overrides", {}).pop(gid, None)
            _save_raw_store(store)
            return {"ok": True, "action": "reset_builtin_group", "group_id": gid}
        before = len(store.get("custom_groups") or [])
        store["custom_groups"] = [g for g in (store.get("custom_groups") or []) if isinstance(g, dict) and g.get("id") != gid]
        _save_raw_store(store)
        return {"ok": True, "deleted": len(store["custom_groups"]) < before, "group_id": gid}


def clone_group_to_bridge_type(
    source_group_id: str,
    target_bridge_type: str,
    new_name: str | None = None,
) -> dict[str, Any]:
    """Clone an entire Sheet Group + all of its sheets cleanly into `target_bridge_type` (remapping superstructure boxes)."""
    src_g = get_group_by_id(source_group_id)
    if not src_g:
        raise ValueError(f"Source group not found: {source_group_id}")
    t_bt = normalize_bridge_type(target_bridge_type)
    t_short = BRIDGE_TYPES_META[t_bt]["short"]
    new_sids: list[str] = []
    for sid in src_g.get("sheet_ids") or []:
        cloned_sh = clone_sheet_to_bridge_type(sid, t_bt)
        new_sids.append(cloned_sh["id"])
    g_name = (new_name.strip() if new_name and new_name.strip() else f"{src_g['name']} ({t_short} Cloned)")[:120]
    return save_group({
        "id": f"grp_{t_bt}_{uuid.uuid4().hex[:8]}",
        "name": g_name,
        "bridge_type": t_bt,
        "description": f"Cloned from {src_g['bridge_type'].upper()} group '{src_g['name']}' and remapped for {t_short}.",
        "sheet_ids": new_sids,
        "is_builtin": False,
    })


def get_other_bridge_types_catalog(exclude_bt: str | None = None) -> list[dict[str, Any]]:
    """Return lightweight index of sheets & groups from OTHER bridge types strictly for optional Cloning/Customization."""
    ex = normalize_bridge_type(exclude_bt) if exclude_bt else ""
    out: list[dict[str, Any]] = []
    for bt, meta in BRIDGE_TYPES_META.items():
        if bt == ex:
            continue
        sheets = list_sheets_for_bridge_type(bt)
        groups = list_groups_for_bridge_type(bt)
        out.append({
            "bridge_type": bt,
            "label": meta["label"],
            "short": meta["short"],
            "sheets": [
                {"id": s["id"], "sheet_no": s["sheet_no"], "name": s["name"], "paper_size": s["paper_size"], "box_count": len(s["boxes"]), "is_builtin": s["is_builtin"]}
                for s in sheets
            ],
            "groups": [
                {"id": g["id"], "name": g["name"], "sheet_count": len(g["sheet_ids"]), "is_builtin": g["is_builtin"]}
                for g in groups
            ],
        })
    return out
