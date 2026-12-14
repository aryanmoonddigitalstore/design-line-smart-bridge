"""Paired 3D + 2–3 Parametric 2D Sheet Component Template Bundle Engine (v6.56.0 — K-181).

Implements Kapil Sir's Single-Source-of-Truth Paired Bundle Architecture:
  - Each bridge component template bundle combines:
      1. ONE Parametric 3D Template (`template_3d`: layers, concrete params, cover, pattern)
      2. TWO to THREE Paired Parametric 2D Sheet Templates (`sheets_2d`: e.g.,
         SH1 Concrete Dimensions & Framing, SH2 Main Rebar Elevation & Sections,
         SH3 Shear/Details & IS:2502 BBS)
  - Both 3D and all 2–3 Paired 2D sheets bind to the EXACT SAME live parameters & bar marks.
    Whenever the engineer edits Concrete dimensions/grades or Bar Dia/Spacing/Count
    (in Preliminary Check, Post-MIDAS Check, or 3D Studio), every paired 2D sheet updates
    automatically with 100% 1:1 sync.
  - Supports adding, editing, deleting, live-rendering (SVG & AutoCAD R2018 DXF),
    and exporting/importing complete paired bundles (.JSON / .ZIP + attached .DXF/.LSP).
"""

from __future__ import annotations

import base64
import copy
import inspect
import io
import json
import os
import re
import tempfile
import time
import zipfile
from html import escape as _hesc
from pathlib import Path
from typing import Any

from app.app_paths import KB_DATA_DIR
from app.bar_steel_decision_engine import COMP_DISPLAY_NAMES
from app.bridge_drawing_manifest import (
    build_bridge_drawing_manifest,
    resolve_abutment_drawing_engine,
    resolve_unique_span_groups,
)
from app.cloud_user_context import scoped_store_path
from app.components.composite_steel_girder_parametric import (
    COMPOSITE_STEEL_NAMED_SHEETS,
    build_complete_composite_steel_pack,
    build_composite_steel_3d_rebar_cage,
    build_composite_steel_registry,
    build_composite_steel_spec,
    generate_single_composite_steel_sheet,
)
from app.components.elastomeric_bearing_parametric import (
    ELASTOMERIC_BEARING_NAMED_SHEETS,
    build_complete_elastomeric_bearing_pack,
    build_elastomeric_bearing_registry,
    build_elastomeric_bearing_spec,
    build_elastomeric_pedestal_3d_rebar_cage,
    generate_sheet_01_elastomeric_bearing,
)
from app.components.pile_abutment_parametric import (
    PILE_ABUTMENT_NAMED_SHEETS,
    build_complete_pile_abutment_pack,
    build_pile_abutment_3d_rebar_cage,
    build_pile_abutment_bar_registry,
    build_pile_abutment_spec,
    generate_single_pile_abutment_sheet,
)
from app.components.pile_pier_parametric import (
    PILE_PIER_NAMED_SHEETS,
    build_complete_pile_pier_pack,
    build_pile_pier_3d_rebar_cage,
    build_pile_pier_bar_registry,
    build_pile_pier_spec,
    generate_single_pile_pier_sheet,
)
from app.components.psc_abutment_parametric import (
    ABUTMENT_NAMED_SHEETS,
    build_abutment_3d_rebar_cage,
    build_abutment_bar_registry,
    build_complete_abutment_pack,
    build_psc_abutment_spec,
    generate_single_abutment_sheet,
)
from app.components.psc_cross_girder_parametric import (
    CROSS_GIRDER_NAMED_SHEETS,
    build_complete_cross_girder_pack,
    build_cross_girder_3d_rebar_cage,
    build_cross_girder_bar_registry,
    build_psc_cross_girder_spec,
    generate_single_cross_girder_sheet,
)
from app.components.psc_deck_slab_parametric import (
    DECK_SLAB_NAMED_SHEETS,
    build_complete_deck_slab_pack,
    build_deck_slab_3d_rebar_cage,
    build_deck_slab_bar_registry,
    build_psc_deck_slab_spec,
    generate_single_deck_slab_sheet,
)
from app.components.psc_gad_bearing_parametric import (
    GAD_BEARING_NAMED_SHEETS,
    build_complete_gad_bearing_pack,
    build_gad_bearing_registry,
    build_psc_gad_bearing_spec,
    generate_single_gad_bearing_sheet,
)
from app.components.psc_l_girder_parametric import (
    PSC_LGIRDER_NAMED_SHEETS,
    build_complete_psc_lgirder_pack,
    build_lgirder_3d_rebar_cage,
    build_master_bar_registry,
    build_psc_lgirder_spec,
    generate_single_named_sheet,
    render_dxf_white_png_and_pdf,
)
from app.components.tbeam_girder_parametric import (
    TBEAM_NAMED_SHEETS,
    build_complete_tbeam_pack,
    build_tbeam_3d_rebar_cage,
    build_tbeam_bar_registry,
    build_tbeam_spec,
    generate_single_tbeam_sheet,
)
from app.rebar_3d_template_lsp import generate_component_3d_template_lsp
from app.rebar_builtin_catalog import COMPONENT_DEFAULT_PARAMS, get_default_builtin_for_component
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
from app.rebar_template_store import get_store_snapshot

BUNDLES_STORE_PATH = KB_DATA_DIR / "component_template_bundles.json"
BUNDLE_SCHEMA = "design_line_component_bundle_v1"

# Default named Engineering View/Section 2D sheets per component family (K-181 + K-182 + K-217: NO generic SH1/SH2/SH3!)
_DEFAULT_2D_SHEETS_BY_COMP: dict[str, list[dict[str, Any]]] = {
    # RCC Bulb-T / Precast Composite T-Girder Superstructure (Verified 100% Variable-Driven Native AutoCAD Engine — K-217!)
    "tbeam_3g": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": bool(sh.get("show_rebar", True)),
            "scale_hint": str(sh.get("scale_hint") or "1:50"),
            "native_engine": True,
        }
        for sh in TBEAM_NAMED_SHEETS
    ],
    # Component #1 (Verified 100% Variable-Driven Native AutoCAD Engine — K-185..K-191!)
    "psci_girder": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": bool(sh.get("show_rebar", False)),
            "scale_hint": str(sh.get("scale_hint") or "1:75"),
            "native_engine": True,
        }
        for sh in PSC_LGIRDER_NAMED_SHEETS
    ],
    # Component #2 (Verified 100% Variable-Driven Native AutoCAD Engine — K-200!)
    "cross_girder": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": bool(sh.get("show_rebar", False)),
            "scale_hint": str(sh.get("scale_hint") or "1:40"),
            "native_engine": True,
        }
        for sh in CROSS_GIRDER_NAMED_SHEETS
    ],
    "psc_box_1cell": [
        {"sheet_id": "01_PSC_Box_Concrete_Geometry_Haunches", "sheet_title": "PSC Box Girder Concrete Section & Haunch Geometry", "sheet_role": "concrete_dimensions", "view_mode": "all", "show_rebar": False, "scale_hint": "1:50"},
        {"sheet_id": "02_PSC_Box_Longitudinal_Rebar_Tendons", "sheet_title": "Box Girder Longitudinal Rebar & PT Tendons", "sheet_role": "main_rebar_sections", "view_mode": "elevation", "show_rebar": True, "scale_hint": "1:25"},
        {"sheet_id": "03_PSC_Box_Cross_Sections_BBS", "sheet_title": "Box Cross-Sections (Mid/Diaphragm) & IS:2502 BBS", "sheet_role": "shear_details_bbs", "view_mode": "secA", "show_rebar": True, "scale_hint": "1:20"},
    ],
    # Component #3 (Verified 100% Variable-Driven Native AutoCAD Engine — K-201!)
    "solid_slab": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": bool(sh.get("show_rebar", False)),
            "scale_hint": str(sh.get("scale_hint") or "1:50"),
            "native_engine": True,
        }
        for sh in DECK_SLAB_NAMED_SHEETS
    ],
    # Shared Wall Pier + Flared Pier Cap + Pile Cap (Verified 100% Native AutoCAD Engine for BOTH T-Girder & PSC — K-217!)
    "pier_cap": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": True,
            "scale_hint": str(sh.get("scale_hint") or "1:50"),
            "native_engine": True,
        }
        for sh in PILE_PIER_NAMED_SHEETS
    ],
    "pier_rect": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": True,
            "scale_hint": str(sh.get("scale_hint") or "1:50"),
            "native_engine": True,
        }
        for sh in PILE_PIER_NAMED_SHEETS
    ],
    "pier_circ": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": True,
            "scale_hint": str(sh.get("scale_hint") or "1:50"),
            "native_engine": True,
        }
        for sh in PILE_PIER_NAMED_SHEETS
    ],
    "pile_cap": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": True,
            "scale_hint": str(sh.get("scale_hint") or "1:75"),
            "native_engine": True,
        }
        for sh in [PILE_ABUTMENT_NAMED_SHEETS[0], PILE_PIER_NAMED_SHEETS[0]]
    ],
    # Component #4 (Verified 100% Variable-Driven Native AutoCAD Engine — Open/Raft AB-01 + Shared Pile Wall Abutment AB-02!)
    "abutment": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": bool(sh.get("show_rebar", False)),
            "scale_hint": str(sh.get("scale_hint") or "1:60"),
            "native_engine": True,
        }
        for sh in ABUTMENT_NAMED_SHEETS
    ],
    # Component #5 (Verified 100% Variable-Driven Full-Bridge GAD SH-1/SH-2 & Spherical Bearings — K-205!)
    "psc_gad_bearings": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": False,
            "scale_hint": str(sh.get("scale_hint") or "1:100"),
            "native_engine": True,
        }
        for sh in GAD_BEARING_NAMED_SHEETS
    ],
    # Shared Elastomeric Bearing (IRC:83 Part-II) & Pedestal (K-217 — Shared for T-Girder & PSC!)
    "elastomeric_bearing": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": True,
            "scale_hint": str(sh.get("scale_hint") or "1:10"),
            "native_engine": True,
        }
        for sh in ELASTOMERIC_BEARING_NAMED_SHEETS
    ],
    # Dedicated Shared Pile + Wall Abutment Assembly (AB-02 + PF-01 — Shared for T-Girder & PSC!)
    "pile_abutment": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": True,
            "scale_hint": str(sh.get("scale_hint") or "1:75"),
            "native_engine": True,
        }
        for sh in PILE_ABUTMENT_NAMED_SHEETS
    ],
    # Dedicated Shared Pile + Cutwater Wall Pier & Flared Cap Assembly (PR-01 + PF-02 — Shared for T-Girder, Composite Steel & PSC!)
    "pile_pier": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": True,
            "scale_hint": str(sh.get("scale_hint") or "1:50"),
            "native_engine": True,
        }
        for sh in PILE_PIER_NAMED_SHEETS
    ],
    # Composite Steel Plate Girder Superstructure (Verified 100% Variable-Driven Native AutoCAD Engine — K-218!)
    "composite_steel_girder": [
        {
            "sheet_id": sh["sheet_id"],
            "sheet_title": sh["sheet_title"],
            "sheet_role": sh["sheet_role"],
            "view_mode": "all",
            "show_rebar": bool(sh.get("show_rebar", False)),
            "scale_hint": str(sh.get("scale_hint") or "1:100"),
            "native_engine": True,
        }
        for sh in COMPOSITE_STEEL_NAMED_SHEETS
    ],
}

_EXTRA_ASSEMBLY_NAMES: dict[str, str] = {
    "psc_gad_bearings": "PSC Bridge GAD & Spherical Bearings",
    "elastomeric_bearing": "Elastomeric Bearing (IRC:83-II) & Pedestal",
    "pile_abutment": "Pile + Pile Cap + Wall Abutment & Solid Return Wall (AB-02)",
    "pile_pier": "Pile + Pile Cap + Cutwater Wall Pier & Flared Cap (PR-01)",
    "composite_steel_girder": "Composite Steel Plate Girder Bridge (GAD + Fabrication + Deck Rebar)",
}


def _default_2d_sheets_for(comp_id: str) -> list[dict[str, Any]]:
    base = _DEFAULT_2D_SHEETS_BY_COMP.get(comp_id)
    if base:
        out = copy.deepcopy(base)
    else:
        cname = COMP_DISPLAY_NAMES.get(comp_id, comp_id)
        out = [
            {"sheet_id": f"01_{comp_id}_Concrete_Dimensions", "sheet_title": f"{cname} — Concrete Dimensions & Layout", "sheet_role": "concrete_dimensions", "view_mode": "all", "show_rebar": False, "scale_hint": "1:50"},
            {"sheet_id": f"02_{comp_id}_Main_Reinforcement", "sheet_title": f"{cname} — Main Reinforcement (Elev + Plan)", "sheet_role": "main_rebar_sections", "view_mode": "elevation", "show_rebar": True, "scale_hint": "1:25"},
            {"sheet_id": f"03_{comp_id}_Sections_Ties_BBS", "sheet_title": f"{cname} — Cross-Sections, Ties & IS:2502 BBS", "sheet_role": "shear_details_bbs", "view_mode": "secA", "show_rebar": True, "scale_hint": "1:20"},
        ]
    for s in out:
        s.setdefault("source_file_name", "")
        s.setdefault("source_file_ext", "")
        s.setdefault("source_file_text", "")
        s.setdefault("notes", "Auto-synced 1:1 with live 3D concrete & rebar parameters.")
        s.setdefault("auto_sync_bindings", ["concrete_dims", "all_live_bars", "is2502_bbs"])
    return out


# =============================================================================
# K-213: STRICT SHAPE-BOUND 3D <-> 2D REGISTRY (Never force-fit bars into wrong concrete shape!)
# =============================================================================
NATIVE_2D_SHAPE_REGISTRY: dict[str, dict[str, Any]] = {
    "tbeam_3g": {
        "has_native_2d": True,
        "supported_bridge_types": ("tbeam",),
        "supported_template_ids": ("TB-01", "TB-02", "TB-03", "TB-04", "TB-05"),
        "supported_shape_label": "3-Zone Precast RCC Bulb-T Girder + End Diaphragm + Composite Deck Slab & M40 CB (TB-01..TB-05)",
    },
    "psci_girder": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci",),
        "supported_template_ids": ("PI-01", "PI-02", "PI-03", "PI-04"),
        "supported_shape_label": "3-Zone Bulb-I Precast PSC Longitudinal Girder (PI-01..PI-04)",
    },
    "cross_girder": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci",),
        "supported_template_ids": ("CG-01", "CG-02", "CG-03", "CG-04"),
        "supported_shape_label": "PSC End & Intermediate Cast-in-Situ Cross Girders (CG-01 + CG-03)",
    },
    "solid_slab": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "splate", "sbox"),
        "supported_template_ids": ("SL-06",),
        "supported_shape_label": "Composite Cast-in-Situ Deck Slab + M40 Crash Barrier (SL-06)",
    },
    "abutment": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("AB-01", "OF-01", "AB-02", "PF-01"),
        "supported_shape_label": "Wall Abutment — Open/Raft Sloped Footing (AB-01+OF-01) OR Shared Bored Pile + Pile Cap + Solid Return Wall + Flared Cap (AB-02+PF-01)",
    },
    "pile_abutment": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("AB-02", "PF-01"),
        "supported_shape_label": "Shared Bored Pile + Pile Cap (PG1) + Wall Abutment + Solid Return Wall + Dirt Wall + Flared Cap & Corbel (AB-02+PF-01)",
    },
    "pile_pier": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("PR-01", "PC-01", "PF-02"),
        "supported_shape_label": "Shared Bored Pile + Pile Cap (PG2) + Semicircular-Cutwater Wall Pier + Flared Pier Cap & Pedestals (PR-01+PF-02)",
    },
    "pier_rect": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("PR-01", "PR-02", "PR-03", "PR-04"),
        "supported_shape_label": "Shared Wall-Type Pier with Semicircular/Pointed/Square Cutwaters + Flared/Curved/Flat Pier Cap + Pile/Open/Well Foundation (PR-01..PR-04)",
    },
    "pier_circ": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("CR-01", "CR-02", "CR-03", "CR-04"),
        "supported_shape_label": "Shared Circular / Multi-Column Pier + Flared/Curved/Stepped Pier Cap + Pile/Open/Well Foundation (CR-01..CR-04)",
    },
    "pier_cap": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("PC-01", "PC-02", "PC-03", "PC-04", "PC-05"),
        "supported_shape_label": "Shared Flared / Curved / Flat / Stepped-Transition Pier Cap (PC-01..PC-05) + Pier Shaft + Foundation",
    },
    "pile_cap": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("PL-01", "PL-02", "PL-03", "PL-04", "PF-01", "PF-02"),
        "supported_shape_label": "Shared Bored Pile & Pile Cap — Abutment (PG1) & Pier (PG2) Native AutoCAD Engine (PF-01/PF-02)",
    },
    "open_footing": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("OF-01", "OF-02", "OF-03", "OF-04"),
        "supported_shape_label": "Open / Sloped / Stepped / Flat Spread Footing & Raft Foundation (OF-01..OF-04 / FDN01 / SUB02)",
    },
    "well_caisson": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci", "tbeam", "box", "splate", "sbox"),
        "supported_template_ids": ("WL-01", "WL-02", "WL-03", "WL-04"),
        "supported_shape_label": "IRC:78 Circular Hollow RCC Well Caisson Foundation + Cutting Curb + Well Cap (WL-01..WL-04)",
    },
    "elastomeric_bearing": {
        "has_native_2d": True,
        "supported_bridge_types": ("tbeam", "psci", "box", "splate", "sbox"),
        "supported_template_ids": ("BR-02",),
        "supported_shape_label": "Shared Chloroprene Elastomeric Bearing (IRC:83 Part-II) + Pedestal & 8Ø@75 Bearing/Jack Meshes (BR-02)",
    },
    "psc_gad_bearings": {
        "has_native_2d": True,
        "supported_bridge_types": ("psci",),
        "supported_template_ids": ("PSC_GAD_SPHERICAL",),
        "supported_shape_label": "PSC I-Girder Full-Bridge GAD & Spherical/Elastomeric Bearings",
    },
    "composite_steel_girder": {
        "has_native_2d": True,
        "supported_bridge_types": ("splate", "sbox", "composite"),
        "supported_template_ids": ("CSG-01", "SL-06"),
        "supported_shape_label": "Composite Steel Plate Girder (Welded I-Girder + HSFG Splices + K-Bracing + Shear Studs + M35 Deck Slab & M40 CB)",
    },
}


def check_component_shape_2d_compatibility(
    comp_id: str,
    P: dict[str, Any] | None = None,
    active_template_id: str | None = None,
    shape_cfg: dict[str, Any] | None = None,
    res: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify whether the current concrete/rebar shape has a 1:1 matched Native 2D AutoCAD engine (K-213 / K-228).

    Returns `{supported, coming_soon, component_id, active_shape_summary, supported_shape_label, mismatch_reasons}`.
    Guarantees bars are NEVER force-fitted onto an incompatible concrete shape while cleanly honoring ALL 3D
    substructure & foundation shape permutations (Open/Raft/Pile/Well, Sloped/Stepped/Flat, Wall/Circ/Multi/Hammer,
    Semicircular/Pointed/Square cutwaters, Curved/Chamfered/Flat caps)!
    """
    cid = str(comp_id or "").strip()
    reg = NATIVE_2D_SHAPE_REGISTRY.get(cid)
    p_d = P if isinstance(P, dict) else {}
    r_d = res if isinstance(res, dict) else {}
    ab_r = r_d.get("ab") if isinstance(r_d.get("ab"), dict) else {}
    pr_r = r_d.get("pier") if isinstance(r_d.get("pier"), dict) else {}
    s_cfg = shape_cfg if isinstance(shape_cfg, dict) else (p_d.get("componentShapes") if isinstance(p_d.get("componentShapes"), dict) else {})
    bt = str(p_d.get("type") or p_d.get("bridgeType") or "").strip().lower()
    tid = str(active_template_id or "").strip()
    # Normalize bar-decision derived custom IDs cleanly to their base shape family
    tid_upper = tid.upper()

    def _eff_fnd(pk: str, alt_k: str, res_sub: dict[str, Any], fallback: str = "") -> str:
        raw_v = str(p_d.get(pk) or p_d.get(alt_k) or "").strip().lower()
        if not raw_v or raw_v == "auto":
            raw_v = str(res_sub.get("kind") or (res_sub.get("f") or {}).get("kind") if isinstance(res_sub.get("f"), dict) else (res_sub.get("kind") or "")).strip().lower()
        if not raw_v or raw_v == "auto":
            raw_v = str(p_d.get("found") or fallback).strip().lower()
        return "" if raw_v == "auto" else raw_v

    if not reg:
        cname = COMP_DISPLAY_NAMES.get(cid, cid)
        return {
            "supported": False,
            "coming_soon": True,
            "has_native_2d_engine": False,
            "component_id": cid,
            "active_shape_summary": f"{cname}" + (f" ({tid})" if tid else ""),
            "supported_shape_label": "Native 2D AutoCAD R2018 Drawing — Coming Soon for this component shape",
            "mismatch_reasons": [f"Dedicated Native 2D AutoCAD R2018 sheets for '{cname}' are scheduled to be added soon."],
        }

    reasons: list[str] = []
    if cid == "tbeam_3g":
        if bt and bt not in reg["supported_bridge_types"]:
            reasons.append(f"Active bridge type is '{bt.upper()}', whereas this 2D engine is shape-locked to Precast RCC Bulb-T Girder Superstructure (TB-01..TB-05).")
        if tid and not (tid_upper.startswith("TB-") or "TBEAM" in tid_upper or "BAR_DEC_TBEAM" in tid_upper or "CUST-" in tid_upper):
            reasons.append(f"Selected 3D rebar shape '{tid}' does not match RCC Bulb-T Girder (TB-01..TB-05).")
    elif cid == "psci_girder":
        if bt and bt not in reg["supported_bridge_types"]:
            reasons.append(f"Active bridge type is '{bt.upper()}', whereas this 2D engine is shape-locked to PSC I-Girder (3-Zone Bulb-I).")
        if tid and not (tid_upper.startswith("PI-") or "PSCI_GIRDER" in tid_upper or "BAR_DEC_PSCI" in tid_upper):
            reasons.append(f"Selected 3D rebar shape '{tid}' does not match PSC Bulb-I Girder (PI-01..PI-04).")
        gp = str(s_cfg.get("psc_girder_profile") or "").strip().lower()
        if gp and gp not in ("3zone", "bulb_i"):
            reasons.append(f"Girder concrete profile '{gp}' does not match 3-Zone Precast Bulb-I Girder (End Block + Taper + Mid I).")
    elif cid == "cross_girder":
        if bt and bt not in reg["supported_bridge_types"]:
            reasons.append(f"Active bridge type is '{bt.upper()}', whereas this 2D engine is shape-locked to PSC End & Intermediate Cross Girders.")
        if tid and not (tid_upper.startswith("CG-") or "CROSS_GIRDER" in tid_upper):
            reasons.append(f"Selected 3D rebar shape '{tid}' does not match Cross Girder (CG-01/CG-03).")
    elif cid == "solid_slab":
        if bt == "slab":
            reasons.append("Active bridge type is Solid Slab Bridge (not Composite Deck Slab on Girders). Solid Slab Native 2D sheets are coming soon.")
        if tid_upper in ("SL-01", "SL-02", "SL-03", "SL-04", "SL-05"):
            reasons.append(f"Active 3D template '{tid}' is a Solid Slab Bridge shape, whereas Native 2D Sheet 01–02 is shape-locked to Composite Deck Slab (SL-06).")
    elif cid in ("abutment", "pile_abutment"):
        abut_type = str(p_d.get("abutType") or p_d.get("abut") or "").strip().lower()
        found_ab = _eff_fnd("foundAbut", "af", ab_r)
        wing_ab = str(s_cfg.get("wing_wall_type") or p_d.get("wingWallType") or "return_parallel").strip().lower()
        if abut_type and abut_type not in ("wall", "cantilever", "solid", "rcc_wall", "cfort", "counterfort", "spill", "spill_through"):
            reasons.append(f"Active abutment shape '{abut_type}' does not match Wall / Counterfort / Spill-Through Abutment + Dirt Wall + Return/Wing Walls (AB-01..AB-04).")
        # v6.93.0 SSOT: resolve_abutment_drawing_engine routes pile, well, counterfort, spill, and
        # splayed_30 / splayed_45 / straight_90 / l_shaped cleanly to pile_abutment_parametric.py,
        # and pure open/raft + wall + parallel/no return cleanly to psc_abutment_parametric.py!
        _ab_eng = resolve_abutment_drawing_engine(found_ab or "open", abut_type or "wall", wing_ab)
        if found_ab and not any(tok in found_ab for tok in ("open", "raft", "pile", "well")):
            reasons.append(f"Active foundation type '{found_ab.upper()}' is not a supported abutment foundation (Open / Raft / Pile / Well).")
        elif cid == "pile_abutment" and found_ab and _ab_eng != "pile_abutment":
            reasons.append(f"Active foundation '{found_ab.upper()}' with plain wall + parallel return uses Open/Raft Abutment AB-01 (psc_abutment) instead.")
    elif cid in ("pile_pier", "pier_rect", "pier_circ", "pier_cap"):
        # K-228/K-231: Universal 3D-Synced Pier Engine natively supports wall (semicircular/pointed/square), circ/single, multi, hammer + pile/open/raft/well + curved/chamfered/flat cap!
        pass
    elif cid == "pile_cap":
        found_any = " ".join(x for x in (_eff_fnd("foundAbut", "af", ab_r), _eff_fnd("foundPier", "pf", pr_r)) if x).strip()
        if found_any and "pile" not in found_any:
            reasons.append(f"Active bridge foundation '{found_any.upper()}' is not Pile Foundation (Pile Cap 2D sheets apply only to Pile-founded bridges).")
    elif cid == "open_footing":
        found_any = " ".join(x for x in (_eff_fnd("foundAbut", "af", ab_r), _eff_fnd("foundPier", "pf", pr_r)) if x).strip()
        if found_any and ("open" not in found_any and "raft" not in found_any):
            reasons.append(f"Active bridge foundation '{found_any.upper()}' is not Open/Raft Foundation (Open Footing 2D sheets apply to Open/Raft-founded bridges).")
    elif cid == "well_caisson":
        found_any = " ".join(x for x in (_eff_fnd("foundAbut", "af", ab_r), _eff_fnd("foundPier", "pf", pr_r)) if x).strip()
        if found_any and "well" not in found_any:
            reasons.append(f"Active bridge foundation '{found_any.upper()}' is not Well Foundation (Well Caisson 2D sheets apply to Well-founded bridges).")
    elif cid == "elastomeric_bearing":
        if bt and bt not in reg["supported_bridge_types"]:
            reasons.append(f"Active bridge type '{bt.upper()}' is not supported by IRC:83 Part-II Elastomeric Bearing sheet.")
    elif cid == "psc_gad_bearings":
        if bt and bt not in reg["supported_bridge_types"]:
            reasons.append(f"Active bridge type '{bt.upper()}' does not match PSC I-Girder GAD & Bearings (use Standard Variable GAD tab for {bt.upper()}).")
    elif cid == "composite_steel_girder":
        if bt and bt not in reg["supported_bridge_types"]:
            reasons.append(f"Active bridge type '{bt.upper()}' does not match Composite Steel Plate Girder Superstructure (splate/sbox).")

    active_parts = []
    if bt:
        active_parts.append(f"Bridge={bt.upper()}")
    if tid:
        active_parts.append(f"Template={tid}")
    if cid == "abutment":
        fa = str(p_d.get("foundAbut") or p_d.get("found") or "").strip()
        if fa:
            active_parts.append(f"Foundation={fa.upper()}")
        ww = str(s_cfg.get("wing_wall_type") or "").strip()
        if ww:
            active_parts.append(f"Wing={ww}")
        fp = str(s_cfg.get("footing_profile") or "").strip()
        if fp:
            active_parts.append(f"Footing={fp}")

    return {
        "supported": len(reasons) == 0,
        "coming_soon": len(reasons) > 0,
        "has_native_2d_engine": True,
        "component_id": cid,
        "active_shape_summary": " · ".join(active_parts) if active_parts else reg["supported_shape_label"],
        "supported_shape_label": reg["supported_shape_label"],
        "mismatch_reasons": reasons,
    }


def _resolve_saved_overlay_for_comp(
    comp_id: str,
    bridge_comp: str | None = None,
) -> tuple[list[dict[str, Any]] | None, float | None]:
    """Read any user-applied Steel Decision Board overlay OR pinned custom Studio template for `comp_id`."""
    try:
        snap = get_store_snapshot()
        if not isinstance(snap, dict):
            return None, None

        def _is_compatible_deck_overlay(tpl_obj: dict[str, Any]) -> bool:
            if comp_id != "solid_slab":
                return True
            base_id = str(tpl_obj.get("base_template_id") or tpl_obj.get("baseTemplateId") or tpl_obj.get("id") or "").upper()
            if base_id in ("SL-01", "SL-02", "SL-03", "SL-04", "SL-05"):
                return False
            return True

        # 1. Explicit Preliminary / Post-MIDAS Steel Decision Board overlay
        auto_map = snap.get("auto_optimized")
        if isinstance(auto_map, dict):
            # Exact bridge_comp slot match first (essential for cross_girder vs cross_girder_int!)
            if bridge_comp and isinstance(auto_map.get(bridge_comp), dict):
                ao = auto_map[bridge_comp]
                if str(ao.get("studioComp") or "") == comp_id and (ao.get("userExplicitDecision") or ao.get("midasOptimized")) and _is_compatible_deck_overlay(ao):
                    st = ao.get("studioState") if isinstance(ao.get("studioState"), dict) else {}
                    lys = st.get("layers")
                    if isinstance(lys, list) and lys:
                        cov = st.get("cover") if st.get("cover") is not None else ao.get("cover")
                        return copy.deepcopy(lys), (float(cov) if cov is not None else None)
            if not bridge_comp:
                for bk_k, ao in auto_map.items():
                    if bk_k == "cross_girder_int":
                        continue
                    if not isinstance(ao, dict) or str(ao.get("studioComp") or "") != comp_id:
                        continue
                    if not (ao.get("userExplicitDecision") or ao.get("midasOptimized")) or not _is_compatible_deck_overlay(ao):
                        continue
                    st = ao.get("studioState") if isinstance(ao.get("studioState"), dict) else {}
                    lys = st.get("layers")
                    if isinstance(lys, list) and lys:
                        cov = st.get("cover") if st.get("cover") is not None else ao.get("cover")
                        return copy.deepcopy(lys), (float(cov) if cov is not None else None)

        # 2. Pinned user-customized Rebar Studio default template (`default_templates` -> `custom_templates`)
        def_map = snap.get("default_templates")
        custom_list = snap.get("custom_templates")
        if isinstance(def_map, dict) and isinstance(custom_list, list):
            target_bks = [bridge_comp] if bridge_comp else [k for k in def_map.keys() if k != "cross_girder_int"]
            for bk_k in target_bks:
                pinned_id = def_map.get(bk_k)
                if not pinned_id:
                    continue
                for ct in custom_list:
                    if not isinstance(ct, dict) or str(ct.get("id")) != str(pinned_id):
                        continue
                    if str(ct.get("studioComp") or "") != comp_id or not _is_compatible_deck_overlay(ct):
                        continue
                    st = ct.get("studioState") if isinstance(ct.get("studioState"), dict) else {}
                    lys = st.get("layers")
                    if isinstance(lys, list) and lys:
                        cov = st.get("cover") if st.get("cover") is not None else ct.get("cover")
                        return copy.deepcopy(lys), (float(cov) if cov is not None else None)
    except Exception:
        pass
    return None, None


def _merge_psc_live_overrides(
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine live 3D Studio params, layers, cover & explicit Dual-Check bar overrides cleanly."""
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp("psci_girder")
        if saved_layers:
            merged["layers"] = saved_layers
        if live_cover is None and saved_cov is not None:
            merged["cover_mm"] = float(saved_cov)
    else:
        merged["layers"] = copy.deepcopy(live_layers)
    if live_cover is not None:
        merged["cover_mm"] = float(live_cover)
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if k == "bars" and isinstance(v, dict):
                merged.setdefault("bars", {}).update(v)
            else:
                merged[k] = v
    return merged


def get_psc_lgirder_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return live 29-Bar Master Bar Registry (K-186 + K-188) computed directly from App variables."""
    ov = _merge_psc_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_lgirder_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_master_bar_registry(spec)
    return {
        "ok": True,
        "component_id": "psci_girder",
        "named_sheets": copy.deepcopy(PSC_LGIRDER_NAMED_SHEETS),
        "registry": reg,
    }


def export_psc_lgirder_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D Model DXF) for Component #1."""
    ov = _merge_psc_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_lgirder_spec(app_P=app_P, app_res=app_res, overrides=ov)
    valid_ids = {s["sheet_id"] for s in PSC_LGIRDER_NAMED_SHEETS} | {"00_PSC_L_Girder_3D_Model"}
    sid = sheet_id if sheet_id in valid_ids else PSC_LGIRDER_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="psc_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_named_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    span_tag = f"{int(round(float(spec['span_m'])))}m"
    return raw, f"{sid}_{span_tag}.dxf"


def export_psc_lgirder_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export live 100% variable-driven 3D Model DXF + 4 Named 2D Native AutoCAD DXFs + 29-Bar Registry (.ZIP)."""
    ov = _merge_psc_live_overrides(live_params, live_layers, live_cover, overrides)
    with tempfile.TemporaryDirectory(prefix="psc_pack_") as td:
        td_p = Path(td)
        summary = build_complete_psc_lgirder_pack(
            td_p,
            app_P=app_P,
            app_res=app_res,
            overrides=ov,
            render_previews=include_white_pdfs,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            reg_p = Path(summary["master_bar_registry"])
            zf.write(reg_p, reg_p.name)
            f3d_p = Path(summary["3d_dxf"])
            zf.write(f3d_p, f3d_p.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        span_tag = f"{int(round(float(summary['span_m'])))}m_D{int(round(float(summary['D_mm'])))}"
        fname = f"PSC_L_Girder_Native_3D_and_4x2D_DXF_{span_tag}.zip"
        return buf.getvalue(), fname, summary


def _merge_cross_girder_live_overrides(
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine live 3D Studio params, layers, cover & Dual-Check overrides for BOTH End-XG (CG-01) & Int-XG (CG-03)."""
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    combined_layers: list[dict[str, Any]] = []
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_end, saved_cov = _resolve_saved_overlay_for_comp("cross_girder", bridge_comp="cross_girder")
        if saved_end:
            combined_layers.extend(saved_end)
        if live_cover is None and saved_cov is not None:
            merged["cover_mm"] = float(saved_cov)
    else:
        combined_layers.extend(copy.deepcopy(live_layers))
    # K-213: Always also merge saved Intermediate Cross Girder (CG-03, i1..i5) bar decisions if not already in live_layers!
    existing_mks = {str(ly.get("mark") or "").strip() for ly in combined_layers if isinstance(ly, dict)}
    saved_int, _ = _resolve_saved_overlay_for_comp("cross_girder", bridge_comp="cross_girder_int")
    if saved_int:
        for ly in saved_int:
            if isinstance(ly, dict) and str(ly.get("mark") or "").strip() not in existing_mks:
                combined_layers.append(ly)
    if combined_layers:
        merged["layers"] = combined_layers
    if live_cover is not None:
        merged["cover_mm"] = float(live_cover)
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if k == "bars" and isinstance(v, dict):
                merged.setdefault("bars", {}).update(v)
            else:
                merged[k] = v
    return merged


def get_cross_girder_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return live 26-Bar Master Bar Registry (K-200) for End Cross Girder & Intermediate Diaphragm."""
    ov = _merge_cross_girder_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_cross_girder_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_cross_girder_bar_registry(spec)
    return {
        "ok": True,
        "component_id": "cross_girder",
        "named_sheets": copy.deepcopy(CROSS_GIRDER_NAMED_SHEETS),
        "registry": reg,
    }


def export_cross_girder_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D BIM DXF) for Component #2."""
    ov = _merge_cross_girder_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_cross_girder_spec(app_P=app_P, app_res=app_res, overrides=ov)
    valid_ids = {s["sheet_id"] for s in CROSS_GIRDER_NAMED_SHEETS} | {"00_PSC_Cross_Girder_Diaphragm_3D_Model"}
    sid = sheet_id if sheet_id in valid_ids else CROSS_GIRDER_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="xg_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_cross_girder_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    tag = f"{int(round(float(spec['deck_w'])))}W_{int(spec['n_girders'])}G"
    return raw, f"{sid}_{tag}.dxf"


def export_cross_girder_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export live 100% variable-driven 3D Model DXF + 3 Named 2D Native AutoCAD DXFs + 26-Bar Registry (.ZIP)."""
    ov = _merge_cross_girder_live_overrides(live_params, live_layers, live_cover, overrides)
    with tempfile.TemporaryDirectory(prefix="xg_pack_") as td:
        td_p = Path(td)
        summary = build_complete_cross_girder_pack(
            td_p,
            app_P=app_P,
            app_res=app_res,
            overrides=ov,
            render_previews=include_white_pdfs,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            reg_p = Path(summary["master_bar_registry"])
            zf.write(reg_p, reg_p.name)
            f3d_p = Path(summary["3d_dxf"])
            zf.write(f3d_p, f3d_p.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        tag = f"{int(round(float(summary['deck_w_mm'])))}W_{int(summary['n_girders'])}G_D{int(round(float(summary['D_mm'])))}"
        fname = f"PSC_CrossGirder_Diaphragm_Native_3D_and_3x2D_DXF_{tag}.zip"
        return buf.getvalue(), fname, summary


def _merge_deck_slab_live_overrides(
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine live 3D Studio params, layers, cover & explicit Dual-Check bar overrides for Deck Slab & Crash Barrier."""
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp("solid_slab")
        if saved_layers:
            merged["layers"] = saved_layers
        if live_cover is None and saved_cov is not None:
            merged["cover_mm"] = float(saved_cov)
    else:
        merged["layers"] = copy.deepcopy(live_layers)
    if live_cover is not None:
        merged["cover_mm"] = float(live_cover)
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if k == "bars" and isinstance(v, dict):
                merged.setdefault("bars", {}).update(v)
            else:
                merged[k] = v
    return merged


def get_deck_slab_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return live 14-Bar Master Bar Registry (K-201) for Cast-in-Situ RCC Deck Slab & Crash Barrier."""
    ov = _merge_deck_slab_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_deck_slab_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_deck_slab_bar_registry(spec)
    return {
        "ok": True,
        "component_id": "solid_slab",
        "named_sheets": copy.deepcopy(DECK_SLAB_NAMED_SHEETS),
        "registry": reg,
    }


def export_deck_slab_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D BIM DXF) for Component #3 Deck Slab."""
    ov = _merge_deck_slab_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_deck_slab_spec(app_P=app_P, app_res=app_res, overrides=ov)
    valid_ids = {s["sheet_id"] for s in DECK_SLAB_NAMED_SHEETS} | {"00_PSC_Deck_Slab_Crash_Barrier_3D_Model"}
    sid = sheet_id if sheet_id in valid_ids else DECK_SLAB_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="deck_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_deck_slab_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    tag = f"{int(round(float(spec['span_m'])))}m_{int(round(float(spec['deck_w'])))}W"
    return raw, f"{sid}_{tag}.dxf"


def export_deck_slab_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export live 100% variable-driven 3D Model DXF + 2 Named 2D Native AutoCAD DXFs + 14-Bar Registry (.ZIP)."""
    ov = _merge_deck_slab_live_overrides(live_params, live_layers, live_cover, overrides)
    with tempfile.TemporaryDirectory(prefix="deck_pack_") as td:
        td_p = Path(td)
        summary = build_complete_deck_slab_pack(
            td_p,
            app_P=app_P,
            app_res=app_res,
            overrides=ov,
            render_previews=include_white_pdfs,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            reg_p = Path(summary["master_bar_registry"])
            zf.write(reg_p, reg_p.name)
            f3d_p = Path(summary["3d_dxf"])
            zf.write(f3d_p, f3d_p.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        tag = f"{int(round(float(summary['span_m'])))}m_{int(round(float(summary['deck_w_mm'])))}W_ds{int(round(float(summary['deck_t_mm'])))}"
        fname = f"PSC_DeckSlab_CrashBarrier_Native_3D_and_2x2D_DXF_{tag}.zip"
        return buf.getvalue(), fname, summary


_FOOTING_MARKS = frozenset({"f1", "f2", "f2a", "f3", "f4", "f4a", "f5", "f6", "f7"})


def _merge_abutment_live_overrides(
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine live 3D Studio params, layers, cover & Dual-Check overrides for Abutment (AB-01) + Open Footing (OF-01)."""
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    combined_layers: list[dict[str, Any]] = []
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp("abutment", bridge_comp="abutment")
        if saved_layers:
            combined_layers.extend(saved_layers)
        if live_cover is None and saved_cov is not None:
            merged["cover_mm"] = float(saved_cov)
    else:
        combined_layers.extend(copy.deepcopy(live_layers))
    # K-213: ALWAYS merge Open/Raft Footing (OF-01) bar decisions (f1..f7) into Abutment Sheet 2!
    # Exclude OF-01's `s1` starter mark so it never clobbers AB-01's `s1` earth-face shaft vertical.
    existing_mks = {str(ly.get("mark") or "").strip() for ly in combined_layers if isinstance(ly, dict)}
    ftg_layers, _ = _resolve_saved_overlay_for_comp("open_footing", bridge_comp="foundation")
    if ftg_layers:
        for ly in ftg_layers:
            if not isinstance(ly, dict):
                continue
            mk = str(ly.get("mark") or "").strip()
            if mk in _FOOTING_MARKS and mk not in existing_mks:
                combined_layers.append(ly)
    if combined_layers:
        merged["layers"] = combined_layers
    if live_cover is not None:
        merged["cover_mm"] = float(live_cover)
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if k == "bars" and isinstance(v, dict):
                merged.setdefault("bars", {}).update(v)
            else:
                merged[k] = v
    return merged


def get_abutment_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return live 55-Bar Master Bar Registry (Component #4: PSC Abutment, Dirt Wall, Return Wall, Raft & Stoppers)."""
    ov = _merge_abutment_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_abutment_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_abutment_bar_registry(spec)
    return {
        "ok": True,
        "component_id": "abutment",
        "named_sheets": copy.deepcopy(ABUTMENT_NAMED_SHEETS),
        "registry": reg,
    }


def _is_pile_foundation_P(
    app_P: dict[str, Any] | None,
    key: str = "foundAbut",
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
) -> bool:
    from app.component_shape_settings import resolve_bridge_3d_to_2d_state
    st = resolve_bridge_3d_to_2d_state(
        app_P=app_P,
        app_res=app_res,
        geometry_3d=geometry_3d,
        default_pier="wall",
        default_found="open",
    )
    resolved_k = st["found_abut"] if key == "foundAbut" else st["found_pier"]
    return "pile" in str(resolved_k or "").lower()


def _resolve_abutment_engine_for_P(
    app_P: dict[str, Any] | None,
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
    shape_cfg: dict[str, Any] | None = None,
    default_found: str = "open",
) -> str:
    """Canonical SSOT abutment engine routing via `bridge_drawing_manifest.resolve_abutment_drawing_engine`.

    Routes `pile`, `well`, `counterfort`/`cfort`, `spill`, and non-parallel wing walls
    (`splayed_30`, `splayed_45`, `straight_90`, `l_shaped`) to `"pile_abutment"` (`pile_abutment_parametric.py`),
    and pure open/raft solid wall + parallel/no return to `"psc_abutment"` (`psc_abutment_parametric.py`).
    """
    from app.component_shape_settings import resolve_bridge_3d_to_2d_state

    st = resolve_bridge_3d_to_2d_state(
        app_P=app_P,
        app_res=app_res,
        geometry_3d=geometry_3d,
        component_shapes=shape_cfg if isinstance(shape_cfg, dict) else None,
        default_pier="wall",
        default_found=default_found,
    )
    return resolve_abutment_drawing_engine(
        st.get("found_abut"),
        st.get("abut_type"),
        st.get("wing_wall_type"),
    )


def _map_abutment_sheet_id_for_pile(sheet_id: str | None) -> str:
    """Canonical SSOT sheet-id mapper for Shared Pile Abutment across Preview, Single DXF, PDF & Bundle Export.

    - `02_*` / `03_*` / wall / shaft / stem / return / dirt / wing / corbel / abutment_cap -> Sheet 02
    - `01_*` / pile / pilecap / footing / empty -> Sheet 01
    """
    sid = str(sheet_id or "").strip()
    valid = [s["sheet_id"] for s in PILE_ABUTMENT_NAMED_SHEETS]
    if sid in valid:
        return sid
    low = sid.lower()
    if any(tok in low for tok in ("02_", "03_", "return", "dirt", "shaft", "wall", "stem", "wing", "corbel", "abutment_cap", "cap_rebar")):
        return PILE_ABUTMENT_NAMED_SHEETS[1]["sheet_id"]
    if low.startswith("01_") or any(tok in low for tok in ("pilecap", "pile_cap", "pile_and_pile", "footing", "pile")):
        return PILE_ABUTMENT_NAMED_SHEETS[0]["sheet_id"]
    return PILE_ABUTMENT_NAMED_SHEETS[0]["sheet_id"]


def _map_pier_sheet_id_for_pile(sheet_id: str | None, comp_id: str | None = None) -> str:
    """Canonical SSOT sheet-id mapper for Shared Pile Pier across Preview, Single DXF, PDF & Bundle Export.

    - `01_*` / pilecap / pile_cap / footing / well (without pier shaft/cap tokens) -> Sheet 01
    - `02_*` / `03_*` / wall_pier / pier_shaft / cutwater / piercap / pier_cap / column / hammer -> Sheet 02
    - Empty/unknown with `comp_id in ('pier_rect', 'pier_circ', 'pier_cap')` -> Sheet 02; else Sheet 01.
    """
    sid = str(sheet_id or "").strip()
    valid = [s["sheet_id"] for s in PILE_PIER_NAMED_SHEETS]
    if sid in valid:
        return sid
    low = sid.lower()
    cid = str(comp_id or "").strip().lower()
    if any(tok in low for tok in ("02_", "03_", "wall_pier", "pier_shaft", "cutwater", "piercap", "pier_cap", "column", "hammer", "stepped")):
        return PILE_PIER_NAMED_SHEETS[1]["sheet_id"]
    if low.startswith("01_") or any(tok in low for tok in ("pilecap", "pile_cap", "pile_and_pile", "footing", "well", "foundation")):
        return PILE_PIER_NAMED_SHEETS[0]["sheet_id"]
    if cid in ("pier_rect", "pier_circ", "pier_cap"):
        return PILE_PIER_NAMED_SHEETS[1]["sheet_id"]
    return PILE_PIER_NAMED_SHEETS[0]["sheet_id"]


def _call_with_supported_rebar_kwargs(
    fn: Any,
    *args: Any,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
    **kwargs: Any,
) -> Any:
    """Safely forward `live_layers`, `live_cover`, `rebar_cfgs` only if accepted by `fn`'s signature."""
    try:
        sig = inspect.signature(fn)
        params = sig.parameters
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        if (has_varkw or "live_layers" in params) and live_layers is not None:
            kwargs["live_layers"] = live_layers
        if (has_varkw or "live_cover" in params) and live_cover is not None:
            kwargs["live_cover"] = live_cover
        if (has_varkw or "rebar_cfgs" in params) and rebar_cfgs is not None:
            kwargs["rebar_cfgs"] = rebar_cfgs
    except Exception:
        pass
    return fn(*args, **kwargs)


def _merge_tbeam_live_overrides(
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine live 3D Studio params, layers, cover & Dual-Check overrides for RCC Bulb-T Girder."""
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp("tbeam_3g")
        if saved_layers:
            merged["layers"] = saved_layers
        if live_cover is None and saved_cov is not None:
            merged["cover_mm"] = float(saved_cov)
    else:
        merged["layers"] = copy.deepcopy(live_layers)
    if live_cover is not None:
        merged["cover_mm"] = float(live_cover)
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if k == "bars" and isinstance(v, dict):
                merged.setdefault("bars", {}).update(v)
            else:
                merged[k] = v
    return merged


def get_tbeam_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ov = _merge_tbeam_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_tbeam_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_tbeam_bar_registry(spec)
    return {"ok": True, "component_id": "tbeam_3g", "named_sheets": copy.deepcopy(TBEAM_NAMED_SHEETS), "registry": reg}


def export_tbeam_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    ov = _merge_tbeam_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_tbeam_spec(app_P=app_P, app_res=app_res, overrides=ov)
    valid_ids = {s["sheet_id"] for s in TBEAM_NAMED_SHEETS}
    sid = sheet_id if sheet_id in valid_ids else TBEAM_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="tb_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_tbeam_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    tag = f"{int(round(float(spec['span_m'])))}m_{int(spec['n_girders'])}G"
    return raw, f"{sid}_{tag}.dxf"


def export_tbeam_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    ov = _merge_tbeam_live_overrides(live_params, live_layers, live_cover, overrides)
    with tempfile.TemporaryDirectory(prefix="tb_pack_") as td:
        summary = build_complete_tbeam_pack(Path(td), app_P=app_P, app_res=app_res, overrides=ov, render_previews=include_white_pdfs)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            rp = Path(summary["master_bar_registry"])
            zf.write(rp, rp.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        tag = f"{int(round(float(summary['span_m'])))}m_{int(summary['n_girders'])}G_D{int(round(float(summary['D_girder_mm'])))}"
        return buf.getvalue(), f"RCC_T_Girder_Native_4x2D_DXF_{tag}.zip", summary


def get_elastomeric_bearing_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    spec = build_elastomeric_bearing_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_elastomeric_bearing_registry(spec)
    return {"ok": True, "component_id": "elastomeric_bearing", "named_sheets": copy.deepcopy(ELASTOMERIC_BEARING_NAMED_SHEETS), "registry": reg}


def export_elastomeric_bearing_single_dxf(
    sheet_id: str = "",
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    spec = build_elastomeric_bearing_spec(app_P=app_P, app_res=app_res, overrides=ov)
    sid = ELASTOMERIC_BEARING_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="eb_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_sheet_01_elastomeric_bearing(spec, out_p)
        raw = out_p.read_bytes()
    return raw, f"{sid}_{spec['B_brg']}x{spec['L_brg']}x{spec['H_brg']}.dxf"


def export_elastomeric_bearing_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    with tempfile.TemporaryDirectory(prefix="eb_pack_") as td:
        summary = build_complete_elastomeric_bearing_pack(Path(td), app_P=app_P, app_res=app_res, overrides=ov, render_previews=include_white_pdfs)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            rp = Path(summary["master_bar_registry"])
            zf.write(rp, rp.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        return buf.getvalue(), f"Elastomeric_Bearing_IRC83_II_{summary['bearing_size_mm']}.zip", summary


def get_pile_abutment_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    spec = build_pile_abutment_spec(
        app_P=app_P, app_res=app_res, overrides=ov,
        live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
    )
    reg = build_pile_abutment_bar_registry(spec)
    return {"ok": True, "component_id": "pile_abutment", "named_sheets": copy.deepcopy(PILE_ABUTMENT_NAMED_SHEETS), "registry": reg}


def export_pile_abutment_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    if live_layers is None and not ov.get("layers"):
        saved_ab_l, saved_ab_c = _resolve_saved_overlay_for_comp("abutment", bridge_comp="abutment")
        saved_pc_l, saved_pc_c = _resolve_saved_overlay_for_comp("pile_cap", bridge_comp="foundation")
        comb_saved = (saved_pc_l or []) + (saved_ab_l or [])
        if comb_saved:
            live_layers = comb_saved
        if live_cover is None and saved_ab_c is not None:
            live_cover = saved_ab_c
    spec = build_pile_abutment_spec(
        app_P=app_P, app_res=app_res, overrides=ov,
        live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
    )
    sid = _map_abutment_sheet_id_for_pile(sheet_id)
    with tempfile.TemporaryDirectory(prefix="pab_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_pile_abutment_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    return raw, f"{sid}_{int(spec['n_piles'])}Piles_W{int(spec['deck_w'])}.dxf"


def export_pile_abutment_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> tuple[bytes, str, dict[str, Any]]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    with tempfile.TemporaryDirectory(prefix="pab_pack_") as td:
        summary = build_complete_pile_abutment_pack(
            Path(td), app_P=app_P, app_res=app_res, overrides=ov,
            render_previews=include_white_pdfs,
            live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            rp = Path(summary["master_bar_registry"])
            zf.write(rp, rp.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        return buf.getvalue(), f"Shared_Pile_Wall_Abutment_2x2D_DXF_{int(summary['n_piles'])}Piles.zip", summary


def get_pile_pier_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    if live_layers is not None and "layers" not in ov:
        ov["layers"] = copy.deepcopy(live_layers)
    if live_cover is not None and "cover_mm" not in ov:
        ov["cover_mm"] = float(live_cover)
    if isinstance(rebar_cfgs, dict) and "rebar_cfgs" not in ov:
        ov["rebar_cfgs"] = rebar_cfgs
    spec = _call_with_supported_rebar_kwargs(
        build_pile_pier_spec, app_P=app_P, app_res=app_res, overrides=ov,
        live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
    )
    reg = build_pile_pier_bar_registry(spec)
    return {"ok": True, "component_id": "pile_pier", "named_sheets": copy.deepcopy(PILE_PIER_NAMED_SHEETS), "registry": reg}


def export_pile_pier_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
    comp_id: str | None = None,
) -> tuple[bytes, str]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    if live_layers is not None and "layers" not in ov:
        ov["layers"] = copy.deepcopy(live_layers)
    if live_cover is not None and "cover_mm" not in ov:
        ov["cover_mm"] = float(live_cover)
    if isinstance(rebar_cfgs, dict) and "rebar_cfgs" not in ov:
        ov["rebar_cfgs"] = rebar_cfgs
    spec = _call_with_supported_rebar_kwargs(
        build_pile_pier_spec, app_P=app_P, app_res=app_res, overrides=ov,
        live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
    )
    sid = _map_pier_sheet_id_for_pile(sheet_id, comp_id=comp_id)
    with tempfile.TemporaryDirectory(prefix="ppr_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_pile_pier_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    return raw, f"{sid}_{int(spec['n_piles'])}Piles_W{int(spec['W_pier_tot'])}.dxf"


def export_pile_pier_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> tuple[bytes, str, dict[str, Any]]:
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    if live_layers is not None and "layers" not in ov:
        ov["layers"] = copy.deepcopy(live_layers)
    if live_cover is not None and "cover_mm" not in ov:
        ov["cover_mm"] = float(live_cover)
    if isinstance(rebar_cfgs, dict) and "rebar_cfgs" not in ov:
        ov["rebar_cfgs"] = rebar_cfgs
    with tempfile.TemporaryDirectory(prefix="ppr_pack_") as td:
        summary = _call_with_supported_rebar_kwargs(
            build_complete_pile_pier_pack, Path(td), app_P=app_P, app_res=app_res, overrides=ov,
            render_previews=include_white_pdfs,
            live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            rp = Path(summary["master_bar_registry"])
            zf.write(rp, rp.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        return buf.getvalue(), f"Shared_Pile_Wall_Pier_2x2D_DXF_{int(summary['n_piles'])}Piles.zip", summary


def export_complete_tbeam_bridge_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export ONE Master Consultant Pack for the ENTIRE RCC T-Girder Bridge (K-217):
    4× T-Girder Superstructure DXFs + 1× IRC:83-II Elastomeric Bearing DXF +
    Shared Substructure DXFs (2× Pile+Wall Abutment OR 3× Open-Raft Abutment) +
    Shared 2× Pile+Cutwater Wall Pier DXFs (when multi-span) + Unified BBS CSV!
    """
    import csv as _csv

    P = dict(app_P or {})
    P.setdefault("type", "tbeam")
    ov_tb = _merge_tbeam_live_overrides(live_params, None, None, overrides)
    ov_sub = dict(live_params or {})
    if isinstance(overrides, dict):
        ov_sub.update(overrides)
    geo3d_tb = ov_sub.get("geometry_3d") if isinstance(ov_sub.get("geometry_3d"), dict) else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    shp_tb = ov_sub.get("component_shapes") if isinstance(ov_sub.get("component_shapes"), dict) else None
    if build_bridge_drawing_manifest(app_P=P, app_res=app_res, geometry_3d=geo3d_tb, component_shapes=shp_tb).get("is_mixed_superstructure"):
        return export_complete_mixed_bridge_zip(
            app_P=P, app_res=app_res, live_params=live_params, live_cover=None,
            overrides=overrides, include_white_pdfs=include_white_pdfs,
        )
    n_spans = _safe_n_spans(P, geo3d_tb)
    use_open_abut = _resolve_abutment_engine_for_P(P, app_res, geo3d_tb, shp_tb, default_found="open") == "psc_abutment"

    with tempfile.TemporaryDirectory(prefix="tbeam_full_") as td:
        td_p = Path(td)
        sum_tb = build_complete_tbeam_pack(td_p / "01_tbeam", app_P=P, app_res=app_res, overrides=ov_tb, render_previews=include_white_pdfs)
        sum_eb = build_complete_elastomeric_bearing_pack(td_p / "02_bearing", app_P=P, app_res=app_res, overrides=ov_sub, render_previews=include_white_pdfs)
        if use_open_abut:
            ov_ab = _merge_abutment_live_overrides(live_params, None, None, overrides)
            sum_ab = build_complete_abutment_pack(td_p / "03_abutment", app_P=P, app_res=app_res, overrides=ov_ab, render_previews=include_white_pdfs)
            ab_folder = "03_OpenRaft_Wall_Abutment_AB01"
        else:
            sum_ab = build_complete_pile_abutment_pack(td_p / "03_abutment", app_P=P, app_res=app_res, overrides=ov_sub, render_previews=include_white_pdfs)
            ab_folder = "03_Pile_Wall_Abutment_AB02"

        packs: list[tuple[str, dict[str, Any]]] = [
            ("01_RCC_TGirder_Superstructure", sum_tb),
            ("02_Elastomeric_Bearing_IRC83_II", sum_eb),
            (ab_folder, sum_ab),
        ]
        sum_pr = None
        if n_spans > 1:
            sum_pr = build_complete_pile_pier_pack(td_p / "04_pier", app_P=P, app_res=app_res, overrides=ov_sub, render_previews=include_white_pdfs)
            packs.append(("04_Pile_Wall_Pier_Cutwater_PR01", sum_pr))

        # Unified CSV BBS
        csv_buf = io.StringIO()
        w = _csv.writer(csv_buf)
        w.writerow(["Component", "Mark", "Dia (mm)", "Qty/Unit", "Units", "Total Qty", "Cut (mm)", "Unit Wt (kg)", "Total Bridge Wt (kg)", "Shape", "Function"])
        total_kg = 0.0
        total_marks = 0
        total_sheets = 0
        for folder, sm in packs:
            total_sheets += len(sm["sheets"])
            rp = sm.get("master_bar_registry")
            if not rp or not Path(rp).is_file():
                continue
            reg = json.loads(Path(rp).read_text(encoding="utf-8"))
            bars = reg.get("bars") or []
            total_marks += len(bars)
            if folder.startswith("01_"):
                mult = n_spans
            elif folder.startswith("02_"):
                mult = int(sum_eb["total_bearings_bridge"])
            elif folder.startswith("03_"):
                mult = 2
            else:
                mult = max(1, n_spans - 1)
            for b in bars:
                q_u = int(b.get("count_per_girder") or b.get("qty_per_abutment") or b.get("nos") or 0)
                w_u = float(b.get("total_weight_kg") or b.get("total_wt_kg") or 0.0)
                if folder.startswith("01_") and str(b.get("mark", "")).startswith("TG-"):
                    eff_m = int(sum_tb["n_girders"]) * n_spans
                elif folder.startswith("01_") and str(b.get("mark", "")).startswith("XG-"):
                    eff_m = 2 * n_spans
                else:
                    eff_m = mult
                w_tot = round(w_u * eff_m, 2)
                total_kg += w_tot
                w.writerow([
                    folder, b.get("mark", ""), b.get("dia_mm", ""), q_u, eff_m, q_u * eff_m,
                    b.get("cut_length_mm", b.get("cut_len_mm", 0)), round(w_u, 2), w_tot,
                    b.get("shape_code_is2502", b.get("shape", "")), b.get("structural_function", b.get("desc", "")),
                ])

        master_summary = {
            "ok": all(bool(sm.get("ok")) for _, sm in packs),
            "bridge_type": "tbeam",
            "n_spans": n_spans,
            "span_m": sum_tb["span_m"],
            "deck_w_mm": sum_tb["deck_w_mm"],
            "n_girders": sum_tb["n_girders"],
            "abutment_type": "AB-01+OF-01 (Open/Raft)" if use_open_abut else "AB-02+PF-01 (Bored Pile + Wall)",
            "has_wall_pier": sum_pr is not None,
            "total_2d_named_sheets": total_sheets,
            "total_bar_marks": total_marks,
            "total_bearings_bridge": sum_eb["total_bearings_bridge"],
            "total_bridge_steel_kg": round(total_kg, 2),
            "total_bridge_steel_mt": round(total_kg / 1000.0, 3),
        }
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("00_Master_RCC_TBeam_Bridge_Summary.json", json.dumps(master_summary, indent=2))
            zf.writestr(f"00_Unified_{total_marks}Bar_TBeam_Master_BBS.csv", csv_buf.getvalue())
            for folder, sm in packs:
                if sm.get("master_bar_registry") and Path(sm["master_bar_registry"]).is_file():
                    rp = Path(sm["master_bar_registry"])
                    zf.write(rp, f"{folder}/{rp.name}")
                for sh in sm["sheets"]:
                    dp = Path(sh["dxf"])
                    zf.write(dp, f"{folder}/{dp.name}")
                    if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                        pp = Path(sh["pdf"])
                        zf.write(pp, f"{folder}/White_PDF_Previews/{pp.name}")
        tag = f"{n_spans}x{int(round(float(sum_tb['span_m'])))}m_{int(sum_tb['n_girders'])}G_W{int(round(float(sum_tb['deck_w_mm'])))}"
        return buf.getvalue(), f"RCC_TBeam_Complete_Bridge_{total_sheets}x2D_Master_Pack_{tag}.zip", master_summary


def _merge_composite_steel_live_overrides(
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp("solid_slab", bridge_comp="deck_slab")
        if saved_layers:
            merged["layers"] = saved_layers
        if live_cover is None and saved_cov is not None:
            merged["cover_mm"] = float(saved_cov)
    else:
        merged["layers"] = copy.deepcopy(live_layers)
    if live_cover is not None:
        merged["cover_mm"] = float(live_cover)
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if k == "bars" and isinstance(v, dict):
                merged.setdefault("bars", {}).update(v)
            else:
                merged[k] = v
    return merged


def get_composite_steel_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ov = _merge_composite_steel_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_composite_steel_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_composite_steel_registry(spec)
    return {"ok": True, "component_id": "composite_steel_girder", "named_sheets": copy.deepcopy(COMPOSITE_STEEL_NAMED_SHEETS), "registry": reg}


def export_composite_steel_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    ov = _merge_composite_steel_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_composite_steel_spec(app_P=app_P, app_res=app_res, overrides=ov)
    valid_ids = {s["sheet_id"] for s in COMPOSITE_STEEL_NAMED_SHEETS}
    sid = sheet_id if sheet_id in valid_ids else COMPOSITE_STEEL_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="csg_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_composite_steel_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    tag = f"{int(spec['n_spans'])}x{int(round(float(spec['span_m'])))}m_{int(spec['n_girders'])}G"
    return raw, f"{sid}_{tag}.dxf"


def export_composite_steel_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    ov = _merge_composite_steel_live_overrides(live_params, live_layers, live_cover, overrides)
    with tempfile.TemporaryDirectory(prefix="csg_pack_") as td:
        summary = build_complete_composite_steel_pack(Path(td), app_P=app_P, app_res=app_res, overrides=ov, render_previews=include_white_pdfs)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            rp = Path(summary["master_bar_registry"])
            zf.write(rp, rp.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        tag = f"{int(summary['n_spans'])}x{int(round(float(summary['span_m'])))}m_{int(summary['n_girders'])}G_D{int(round(float(summary['D_steel_mm'])))}"
        return buf.getvalue(), f"Composite_Steel_Girder_3x2D_Native_DXF_{tag}.zip", summary


def export_complete_composite_steel_bridge_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export ONE Master Consultant Submission Pack for the ENTIRE Composite Steel Plate Girder Bridge (K-218):
    3× Composite Steel Superstructure DXFs (GAD + Fabrication/Splices/Studs + 18-Mark Deck Rebar) +
    Shared Substructure DXFs (2× Pile+Wall Abutment OR 3× Open/Raft Abutment) +
    Shared 2× Pile+Cutwater Wall Pier DXFs (when multi-span) + Unified Structural Steel & Rebar Master BBS CSV!
    """
    import csv as _csv

    P = dict(app_P or {})
    P.setdefault("type", "splate")
    ov_csg = _merge_composite_steel_live_overrides(live_params, None, None, overrides)
    ov_sub = dict(live_params or {})
    if isinstance(overrides, dict):
        ov_sub.update(overrides)
    geo3d_csg = ov_sub.get("geometry_3d") if isinstance(ov_sub.get("geometry_3d"), dict) else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    shp_csg = ov_sub.get("component_shapes") if isinstance(ov_sub.get("component_shapes"), dict) else None
    if build_bridge_drawing_manifest(app_P=P, app_res=app_res, geometry_3d=geo3d_csg, component_shapes=shp_csg).get("is_mixed_superstructure"):
        return export_complete_mixed_bridge_zip(
            app_P=P, app_res=app_res, live_params=live_params, live_cover=None,
            overrides=overrides, include_white_pdfs=include_white_pdfs,
        )
    n_spans = _safe_n_spans(P, geo3d_csg) if (P.get("spans") or P.get("num_spans") or geo3d_csg) else 3
    use_open_abut = _resolve_abutment_engine_for_P(P, app_res, geo3d_csg, shp_csg, default_found="pile") == "psc_abutment"

    with tempfile.TemporaryDirectory(prefix="csg_full_") as td:
        td_p = Path(td)
        sum_csg = build_complete_composite_steel_pack(td_p / "01_csg", app_P=P, app_res=app_res, overrides=ov_csg, render_previews=include_white_pdfs)
        if use_open_abut:
            ov_ab = _merge_abutment_live_overrides(live_params, None, None, overrides)
            sum_ab = build_complete_abutment_pack(td_p / "02_abutment", app_P=P, app_res=app_res, overrides=ov_ab, render_previews=include_white_pdfs)
            ab_folder = "02_OpenRaft_Wall_Abutment_AB01"
        else:
            sum_ab = build_complete_pile_abutment_pack(td_p / "02_abutment", app_P=P, app_res=app_res, overrides=ov_sub, render_previews=include_white_pdfs)
            ab_folder = "02_Pile_Wall_Abutment_AB02"

        packs: list[tuple[str, dict[str, Any]]] = [
            ("01_Composite_Steel_Superstructure", sum_csg),
            (ab_folder, sum_ab),
        ]
        sum_pr = None
        if n_spans > 1:
            sum_pr = build_complete_pile_pier_pack(td_p / "03_pier", app_P=P, app_res=app_res, overrides=ov_sub, render_previews=include_white_pdfs)
            packs.append(("03_Pile_Wall_Pier_Cutwater_PR01", sum_pr))

        csv_buf = io.StringIO()
        w = _csv.writer(csv_buf)
        w.writerow(["Component", "Mark", "Dia (mm)", "Qty/Unit", "Units", "Total Qty", "Cut (mm)", "Unit Wt (kg)", "Total Bridge Wt (kg)", "Shape", "Function"])
        total_rebar_kg = 0.0
        total_marks = 0
        total_sheets = 0
        for folder, sm in packs:
            total_sheets += len(sm["sheets"])
            rp = sm.get("master_bar_registry")
            if not rp or not Path(rp).is_file():
                continue
            reg = json.loads(Path(rp).read_text(encoding="utf-8"))
            bars = reg.get("bars") or []
            total_marks += len(bars)
            mult = n_spans if folder.startswith("01_") else (2 if folder.startswith("02_") else max(1, n_spans - 1))
            for b in bars:
                q_u = int(b.get("count_per_girder") or b.get("qty_per_abutment") or b.get("nos") or 0)
                w_u = float(b.get("total_weight_kg") or b.get("total_wt_kg") or 0.0)
                w_tot = round(w_u * mult, 2)
                total_rebar_kg += w_tot
                w.writerow([
                    folder, b.get("mark", ""), b.get("dia_mm", ""), q_u, mult, q_u * mult,
                    b.get("cut_length_mm", b.get("cut_len_mm", 0)), round(w_u, 2), w_tot,
                    b.get("shape_code_is2502", b.get("shape", "")), b.get("structural_function", b.get("desc", "")),
                ])

        total_struct_steel_mt = round(float(sum_csg["total_structural_steel_mt_per_span"]) * n_spans, 2)
        master_summary = {
            "ok": all(bool(sm.get("ok")) for _, sm in packs),
            "bridge_type": "splate",
            "n_spans": n_spans,
            "span_m": sum_csg["span_m"],
            "deck_w_mm": sum_csg["deck_w_mm"],
            "n_girders": sum_csg["n_girders"],
            "D_steel_mm": sum_csg["D_steel_mm"],
            "abutment_type": "AB-01+OF-01 (Open/Raft)" if use_open_abut else "AB-02+PF-01 (Bored Pile + Wall)",
            "has_wall_pier": sum_pr is not None,
            "total_2d_named_sheets": total_sheets,
            "total_bar_marks": total_marks,
            "total_structural_steel_mt": total_struct_steel_mt,
            "total_bridge_rebar_kg": round(total_rebar_kg, 2),
            "total_bridge_rebar_mt": round(total_rebar_kg / 1000.0, 3),
        }
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("00_Master_Composite_Steel_Bridge_Summary.json", json.dumps(master_summary, indent=2))
            zf.writestr(f"00_Unified_{total_marks}Bar_Composite_Master_BBS.csv", csv_buf.getvalue())
            for folder, sm in packs:
                if sm.get("master_bar_registry") and Path(sm["master_bar_registry"]).is_file():
                    rp = Path(sm["master_bar_registry"])
                    zf.write(rp, f"{folder}/{rp.name}")
                for sh in sm["sheets"]:
                    dp = Path(sh["dxf"])
                    zf.write(dp, f"{folder}/{dp.name}")
                    if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                        pp = Path(sh["pdf"])
                        zf.write(pp, f"{folder}/White_PDF_Previews/{pp.name}")
        tag = f"{n_spans}x{int(round(float(sum_csg['span_m'])))}m_{int(sum_csg['n_girders'])}G_W{int(round(float(sum_csg['deck_w_mm'])))}"
        return buf.getvalue(), f"Composite_Steel_Complete_Bridge_{total_sheets}x2D_Master_Pack_{tag}.zip", master_summary


def export_abutment_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D BIM DXF) for Abutment (Open/Raft AB-01 OR Shared Pile AB-02!)."""
    pile_ids = {s["sheet_id"] for s in PILE_ABUTMENT_NAMED_SHEETS}
    geo3d_ab = (overrides or {}).get("geometry_3d") if isinstance(overrides, dict) else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    shp_ab = (overrides or {}).get("component_shapes") if isinstance(overrides, dict) else None
    if sheet_id in pile_ids or _resolve_abutment_engine_for_P(app_P, app_res, geo3d_ab, shp_ab) == "pile_abutment":
        return export_pile_abutment_single_dxf(
            sheet_id=_map_abutment_sheet_id_for_pile(sheet_id),
            app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
            live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
        )
    ov = _merge_abutment_live_overrides(live_params, live_layers, live_cover, overrides)
    spec = build_psc_abutment_spec(app_P=app_P, app_res=app_res, overrides=ov)
    valid_ids = {s["sheet_id"] for s in ABUTMENT_NAMED_SHEETS} | {"00_Abutment_Complete_3D_Model"}
    sid = sheet_id if sheet_id in valid_ids else ABUTMENT_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="ab_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_abutment_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    tag = f"{int(round(float(spec['span_m'])))}m_{int(round(float(spec['deck_w'])))}W_{int(spec['n_girders'])}G"
    return raw, f"{sid}_{tag}.dxf"


def export_abutment_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
    rebar_cfgs: dict[str, Any] | None = None,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export live 100% variable-driven Abutment Pack (Open/Raft AB-01 OR Shared Pile AB-02!)."""
    geo3d_ab = (overrides or {}).get("geometry_3d") if isinstance(overrides, dict) else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    shp_ab = (overrides or {}).get("component_shapes") if isinstance(overrides, dict) else None
    if _resolve_abutment_engine_for_P(app_P, app_res, geo3d_ab, shp_ab) == "pile_abutment":
        return export_pile_abutment_native_pack_zip(
            app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
            include_white_pdfs=include_white_pdfs,
            live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
        )
    ov = _merge_abutment_live_overrides(live_params, live_layers, live_cover, overrides)
    with tempfile.TemporaryDirectory(prefix="ab_pack_") as td:
        td_p = Path(td)
        summary = build_complete_abutment_pack(
            td_p,
            app_P=app_P,
            app_res=app_res,
            overrides=ov,
            render_previews=include_white_pdfs,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            reg_p = Path(summary["master_bar_registry"])
            zf.write(reg_p, reg_p.name)
            f3d_p = Path(summary["3d_dxf"])
            zf.write(f3d_p, f3d_p.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        tag = f"{int(round(float(summary['span_m'])))}m_{int(round(float(summary['deck_w_mm'])))}W_{int(summary['n_girders'])}G"
        fname = f"PSC_Abutment_ReturnWall_Raft_Native_3D_and_3x2D_DXF_{tag}.zip"
        return buf.getvalue(), fname, summary


def get_gad_bearing_live_registry(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return live Component #5 Full-Bridge GAD & Spherical Bearing Force Schedule (K-205)."""
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    spec = build_psc_gad_bearing_spec(app_P=app_P, app_res=app_res, overrides=ov)
    reg = build_gad_bearing_registry(spec)
    return {
        "ok": True,
        "component_id": "psc_gad_bearings",
        "named_sheets": copy.deepcopy(GAD_BEARING_NAMED_SHEETS),
        "registry": reg,
    }


def export_gad_bearing_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or Full 3D Bridge Assembly DXF) for Component #5."""
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    spec = build_psc_gad_bearing_spec(app_P=app_P, app_res=app_res, overrides=ov)
    valid_ids = {s["sheet_id"] for s in GAD_BEARING_NAMED_SHEETS} | {"00_PSC_Bridge_Complete_3D_Assembly"}
    sid = sheet_id if sheet_id in valid_ids else GAD_BEARING_NAMED_SHEETS[0]["sheet_id"]
    with tempfile.TemporaryDirectory(prefix="gad_dxf_") as td:
        out_p = Path(td) / f"{sid}.dxf"
        generate_single_gad_bearing_sheet(spec, sid, out_p)
        raw = out_p.read_bytes()
    tag = f"{int(spec['n_spans'])}x{int(round(float(spec['span_m'])))}m_{int(round(float(spec['deck_w'])))}W_{int(spec['n_girders'])}G"
    return raw, f"{sid}_{tag}.dxf"


def export_gad_bearing_native_pack_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export live Component #5 Pack: Full 3D Bridge Assembly DXF + 3 Named GAD & Bearing 2D DXFs + Force Schedule (.ZIP)."""
    ov = dict(live_params or {})
    if isinstance(overrides, dict):
        ov.update(overrides)
    with tempfile.TemporaryDirectory(prefix="gad_pack_") as td:
        td_p = Path(td)
        summary = build_complete_gad_bearing_pack(
            td_p,
            app_P=app_P,
            app_res=app_res,
            overrides=ov,
            render_previews=include_white_pdfs,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            sch_p = Path(summary["master_schedule"])
            zf.write(sch_p, sch_p.name)
            f3d_p = Path(summary["3d_dxf"])
            zf.write(f3d_p, f3d_p.name)
            for sh in summary["sheets"]:
                dp = Path(sh["dxf"])
                zf.write(dp, dp.name)
                if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                    pp = Path(sh["pdf"])
                    zf.write(pp, f"White_PDF_Previews/{pp.name}")
            zf.writestr("00_Pack_Verification_Summary.json", json.dumps(summary, indent=2))
        tag = f"{int(summary['n_spans'])}x{int(round(float(summary['span_m'])))}m_{int(round(float(summary['deck_w_mm'])))}W_{int(summary['n_girders'])}G"
        fname = f"PSC_Bridge_GAD_and_Bearings_Native_3D_and_3x2D_DXF_{tag}.zip"
        return buf.getvalue(), fname, summary


def export_complete_15sheet_psc_bridge_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_cover: float | dict[str, float] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export ONE Master Consultant Submission Pack for the ENTIRE PSC I-Girder Bridge:
    5× True 3D BIM DXFs + ALL 15 Named 2D AutoCAD R2018 DXFs + 124-Bar Unified Master BBS CSV + Spherical Bearing Force Schedule JSON!
    """
    import csv as _csv

    # K-213: NEVER broadcast a single component's cover (e.g. Abutment 75mm) onto L-Girder/Deck/XG!
    # Only apply per-component covers when caller passes a dict map; otherwise each component uses its own code/saved cover.
    cov_map = live_cover if isinstance(live_cover, dict) else {}
    ov_lg = _merge_psc_live_overrides(live_params, None, cov_map.get("psci_girder"), overrides)
    ov_xg = _merge_cross_girder_live_overrides(live_params, None, cov_map.get("cross_girder"), overrides)
    ov_ds = _merge_deck_slab_live_overrides(live_params, None, cov_map.get("solid_slab"), overrides)
    ov_ab = _merge_abutment_live_overrides(live_params, None, cov_map.get("abutment"), overrides)
    ov_gd = dict(live_params or {})
    if isinstance(overrides, dict):
        ov_gd.update(overrides)
    geo3d_psc = ov_gd.get("geometry_3d") if isinstance(ov_gd.get("geometry_3d"), dict) else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    shp_psc = ov_gd.get("component_shapes") if isinstance(ov_gd.get("component_shapes"), dict) else None
    if build_bridge_drawing_manifest(app_P=app_P, app_res=app_res, geometry_3d=geo3d_psc, component_shapes=shp_psc).get("is_mixed_superstructure"):
        return export_complete_mixed_bridge_zip(
            app_P=app_P, app_res=app_res, live_params=live_params, live_cover=live_cover,
            overrides=overrides, include_white_pdfs=include_white_pdfs,
        )

    with tempfile.TemporaryDirectory(prefix="psc_full15_") as td:
        td_p = Path(td)
        sum_gd = build_complete_gad_bearing_pack(td_p / "00_gad", app_P=app_P, app_res=app_res, overrides=ov_gd, render_previews=include_white_pdfs)
        sum_lg = build_complete_psc_lgirder_pack(td_p / "01_lg", app_P=app_P, app_res=app_res, overrides=ov_lg, render_previews=include_white_pdfs)
        sum_xg = build_complete_cross_girder_pack(td_p / "02_xg", app_P=app_P, app_res=app_res, overrides=ov_xg, render_previews=include_white_pdfs)
        sum_ds = build_complete_deck_slab_pack(td_p / "03_ds", app_P=app_P, app_res=app_res, overrides=ov_ds, render_previews=include_white_pdfs)
        use_pile_ab = _resolve_abutment_engine_for_P(app_P, app_res, geo3d_psc, shp_psc, default_found="open") == "pile_abutment"
        if use_pile_ab:
            sum_ab = build_complete_pile_abutment_pack(td_p / "04_ab", app_P=app_P, app_res=app_res, overrides=ov_gd, render_previews=include_white_pdfs)
        else:
            sum_ab = build_complete_abutment_pack(td_p / "04_ab", app_P=app_P, app_res=app_res, overrides=ov_ab, render_previews=include_white_pdfs)
        n_sp = int(sum_gd["n_spans"])
        # v6.92.0: ALWAYS include Pier sheets for multi-span bridges (Pile, Open, Raft AND Well piers are all supported by pile_pier_parametric!)
        include_pier = n_sp > 1
        sum_pr = build_complete_pile_pier_pack(td_p / "05_pr", app_P=app_P, app_res=app_res, overrides=ov_gd, render_previews=include_white_pdfs) if include_pier else None
        include_eb = "elasto" in str((app_P or {}).get("bearingType") or (app_P or {}).get("bearing_style") or "").lower()
        sum_eb = build_complete_elastomeric_bearing_pack(td_p / "06_eb", app_P=app_P, app_res=app_res, overrides=ov_gd, render_previews=include_white_pdfs) if include_eb else None

        n_g = int(sum_xg["n_girders"])
        n_int_xg = 1 if float(sum_gd["span_m"]) <= 30.0 else 3
        reg_lg = json.loads(Path(sum_lg["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_xg = json.loads(Path(sum_xg["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_ds = json.loads(Path(sum_ds["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_ab = json.loads(Path(sum_ab["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_pr = json.loads(Path(sum_pr["master_bar_registry"]).read_text(encoding="utf-8")) if sum_pr else {"bars": []}

        csv_buf = io.StringIO()
        w = _csv.writer(csv_buf)
        w.writerow(["Component", "Mark", "Dia (mm)", "Legs", "Spacing (mm)", "Qty/Unit", "Units", "Total Qty", "Cut (mm)", "Unit Wt (kg)", "Total Bridge Wt (kg)", "Shape", "Function"])
        total_bridge_kg = 0.0
        comp_bbs_list = [
            ("01_PSC_L_Girder", reg_lg, n_g * n_sp),
            ("02_Cross_Girder_Diaphragm", reg_xg, n_sp),
            ("03_Deck_Slab_Crash_Barrier", reg_ds, n_sp),
            ("04_Abutment_Pile_Wall" if use_pile_ab else "04_Abutment_Return_Raft", reg_ab, 2),
        ]
        if sum_pr:
            comp_bbs_list.append(("05_Pier_Pile_Wall_Cutwater", reg_pr, max(1, n_sp - 1)))
        for comp_lbl, reg, base_mult in comp_bbs_list:
            for b in (reg.get("bars") or []):
                qty_u = int(b.get("count_per_girder") or b.get("qty_per_abutment") or b.get("qty_per_span") or b.get("nos") or 0)
                wt_u = float(b.get("total_weight_kg") or b.get("steel_kg") or b.get("total_wt_kg") or 0.0)
                # K-213: Exact Cross-Girder bridge count = 2 End Cross Girders + n_int_xg Intermediate Diaphragms per span!
                if comp_lbl == "02_Cross_Girder_Diaphragm":
                    mk_xg = str(b.get("mark") or "").strip().lower()
                    mult = (n_int_xg * n_sp) if mk_xg.startswith("i") else (2 * n_sp)
                else:
                    mult = base_mult
                wt_tot = round(wt_u * mult, 2)
                total_bridge_kg += wt_tot
                w.writerow([
                    comp_lbl, b.get("mark", ""), b.get("dia_mm", b.get("dia", "")), b.get("legs", 1),
                    b.get("spacing_mm", b.get("spacing", "")), qty_u, mult, qty_u * mult,
                    b.get("cut_length_mm", b.get("cut_len_mm", 0)), round(wt_u, 2), wt_tot,
                    b.get("shape_code_is2502", b.get("shape", "")), b.get("structural_function", b.get("function", b.get("desc", ""))),
                ])

        total_marks = len(reg_lg.get("bars", [])) + len(reg_xg.get("bars", [])) + len(reg_ds.get("bars", [])) + len(reg_ab.get("bars", [])) + len(reg_pr.get("bars", []))
        pack_folders: list[tuple[str, dict[str, Any]]] = [
            ("00_GAD_and_Bearings", sum_gd),
            ("01_PSC_L_Girder", sum_lg),
            ("02_Cross_Girder_Diaphragm", sum_xg),
            ("03_Deck_Slab_Crash_Barrier", sum_ds),
            ("04_Abutment_Pile_Wall" if use_pile_ab else "04_Abutment_Return_Raft", sum_ab),
        ]
        if sum_pr:
            pack_folders.append(("05_Pier_Pile_Wall_Cutwater", sum_pr))
        if sum_eb:
            pack_folders.append(("06_Elastomeric_Bearing_IRC83_II", sum_eb))
        total_2d_sheets = sum(len(sm["sheets"]) for _, sm in pack_folders)
        total_3d_models = sum(1 for _, sm in pack_folders if sm.get("3d_dxf") and Path(sm["3d_dxf"]).is_file())
        master_summary = {
            "ok": all(bool(sm.get("ok")) for _, sm in pack_folders),
            "n_spans": n_sp,
            "span_m": sum_gd["span_m"],
            "deck_w_mm": sum_gd["deck_w_mm"],
            "n_girders": n_g,
            "girder_spacing_mm": sum_gd["girder_spacing_mm"],
            "abutment_engine": "AB-02+PF-01 (Pile+Wall)" if use_pile_ab else "AB-01+OF-01 (Open/Raft)",
            "includes_pile_wall_pier": sum_pr is not None,
            "includes_elastomeric_bearing": sum_eb is not None,
            "total_3d_dxf_models": total_3d_models,
            "total_2d_named_sheets": total_2d_sheets,
            "total_bar_marks": total_marks,
            "total_bearings_bridge": sum_gd["total_bearings_bridge"],
            "total_bridge_steel_kg": round(total_bridge_kg, 2),
            "total_bridge_steel_mt": round(total_bridge_kg / 1000.0, 3),
        }

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("00_Master_15Sheet_Bridge_Summary.json", json.dumps(master_summary, indent=2))
            zf.writestr(f"00_Unified_{total_marks}Bar_Master_BBS.csv", csv_buf.getvalue())
            zf.write(Path(sum_gd["master_schedule"]), "00_GAD_and_Bearings/00_GAD_and_Bearing_Force_Schedule.json")
            for folder, sm in pack_folders:
                if sm.get("master_bar_registry") and Path(sm["master_bar_registry"]).is_file():
                    rp = Path(sm["master_bar_registry"])
                    zf.write(rp, f"{folder}/{rp.name}")
                if sm.get("3d_dxf") and Path(sm["3d_dxf"]).is_file():
                    p3d = Path(sm["3d_dxf"])
                    zf.write(p3d, f"{folder}/{p3d.name}")
                for sh in sm["sheets"]:
                    dp = Path(sh["dxf"])
                    zf.write(dp, f"{folder}/{dp.name}")
                    if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                        pp = Path(sh["pdf"])
                        zf.write(pp, f"{folder}/White_PDF_Previews/{pp.name}")

        tag = f"{n_sp}x{int(round(float(sum_gd['span_m'])))}m_{n_g}G_W{int(round(float(sum_gd['deck_w_mm'])))}_D{int(round(float(sum_lg['D_mm'])))}"
        fname = f"PSC_Complete_Bridge_5x3D_and_15x2D_Master_Pack_{tag}.zip"
        return buf.getvalue(), fname, master_summary


def export_complete_mixed_bridge_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_cover: float | dict[str, float] | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export ONE Manifest-Driven Mixed-Superstructure Master Consultant Pack (.ZIP) (v6.93.0).

    Folder layout driven 100% by `build_bridge_drawing_manifest(...)`:
      - `00_Standard_GAD/` (SH-01 & SH-02 with multi-section 1-1 & 1A-1A for mixed spans!)
      - `01_Superstructure_Group1_<type>/` (native T-Beam / PSC-I / Composite / Parametric GFC pack)
      - `02_Superstructure_Group2_<type>/` (native pack for Group 2, ...)
      - `{G+1:02d}_Substructure_Piers/` (every unique pier profile — standard + stepped transition!)
      - `{G+2:02d}_Substructure_Abutments/` (every unique abutment profile — pile/well/cfort/spill/open!)
      - `{G+3:02d}_Bearings_and_Manifest/` (`DRAWING_MANIFEST.json` + Elastomeric and/or POT/Spherical bearings!)
    """
    import csv as _csv
    from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack

    P_base = dict(app_P or {})
    ov_base = dict(live_params or {})
    if isinstance(overrides, dict):
        ov_base.update(overrides)
    cov_map = live_cover if isinstance(live_cover, dict) else {}
    geo3d = (
        ov_base.get("geometry_3d")
        if isinstance(ov_base.get("geometry_3d"), dict)
        else (app_res.get("geometry_3d") if isinstance(app_res, dict) and isinstance(app_res.get("geometry_3d"), dict) else None)
    )
    shape_cfg = (
        ov_base.get("component_shapes")
        if isinstance(ov_base.get("component_shapes"), dict)
        else (P_base.get("componentShapes") if isinstance(P_base.get("componentShapes"), dict) else None)
    )

    manifest = build_bridge_drawing_manifest(
        app_P=P_base, app_res=app_res, geometry_3d=geo3d, component_shapes=shape_cfg,
    )
    span_groups = list(manifest.get("span_groups") or resolve_unique_span_groups(app_P=P_base, app_res=app_res, geometry_3d=geo3d))
    sup_profs = manifest.get("support_profiles") or {}
    pier_profiles = list(sup_profs.get("pier_profiles") or [])
    abut_profiles = list(sup_profs.get("abutment_profiles") or [])
    n_groups = len(span_groups)

    # Tuple of (zip_folder_path, summary_dict, bbs_multiplier, kind_tag)
    pack_entries: list[tuple[str, dict[str, Any], int, str]] = []
    super_folders: list[str] = []

    with tempfile.TemporaryDirectory(prefix="mixed_bridge_master_") as td:
        td_p = Path(td)

        # 1. Standard Universal GAD (SH-01 & SH-02 with multi-section 1-1 & 1A-1A!)
        sum_gad = build_complete_standard_gad_pack(
            td_p / "00_Standard_GAD",
            app_P=P_base,
            app_res=app_res,
            geometry_3d=geo3d,
            component_shapes=shape_cfg,
            render_previews=include_white_pdfs,
        )
        pack_entries.append(("00_Standard_GAD", sum_gad, 1, "gad"))

        # 2. One Native Superstructure Pack Folder per Unique Span Group!
        for g_idx, grp in enumerate(span_groups, start=1):
            bt_g = str(grp.get("type") or "psci").strip().lower()
            npk_g = str(grp.get("native_pack_key") or "parametric_gfc").strip().lower()
            sp_m = float(grp.get("span_m") or 24.0)
            sp_cnt = max(1, int(grp.get("span_count") or 1))
            n_g_grp = max(2, int(grp.get("n_girders") or P_base.get("nG") or 4))
            g_sp_m = round(float(grp.get("g_sp_mm") or 2800.0) / 1000.0, 3)
            d_tot_m = round(float(grp.get("D_tot_mm") or 1800.0) / 1000.0, 3)
            ds_m = round(float(grp.get("ds_mm") or 225.0) / 1000.0, 3)

            folder_g = f"{g_idx:02d}_Superstructure_Group{g_idx}_{bt_g}"
            super_folders.append(folder_g)

            # Group-scoped parameter snapshot (isolated from sibling span-group overrides!)
            P_grp = {
                k: v for k, v in P_base.items()
                if not (isinstance(k, str) and (k.startswith("spanType") or k.startswith("spanLen")))
            }
            for _rm_k in ("spanOverrides", "span_overrides", "spanTypes", "spanSpecs", "spans_cfg", "typeMode"):
                P_grp.pop(_rm_k, None)
            P_grp.update({
                "type": bt_g,
                "bridgeType": bt_g,
                "span": sp_m,
                "L": sp_m,
                "spans": sp_cnt,
                "num_spans": sp_cnt,
                "spanLens": [sp_m] * sp_cnt,
                "total": round(sp_m * sp_cnt, 3),
                "nG": n_g_grp,
                "gSpace": g_sp_m,
                "D": d_tot_m,
                "ds": ds_m,
            })
            ov_grp = {k: v for k, v in ov_base.items() if k != "geometry_3d"}
            ov_grp.update({
                "span_m": sp_m,
                "n_spans": sp_cnt,
                "n_girders": n_g_grp,
            })

            if npk_g == "tbeam_3g":
                ov_tb_g = _merge_tbeam_live_overrides(ov_grp, None, cov_map.get("tbeam_3g"), None)
                sm_tb = build_complete_tbeam_pack(
                    td_p / folder_g, app_P=P_grp, app_res=None, overrides=ov_tb_g, render_previews=include_white_pdfs,
                )
                pack_entries.append((folder_g, sm_tb, sp_cnt, "tbeam"))
            elif npk_g == "psci_girder":
                ov_lg_g = _merge_psc_live_overrides(ov_grp, None, cov_map.get("psci_girder"), None)
                ov_xg_g = _merge_cross_girder_live_overrides(ov_grp, None, cov_map.get("cross_girder"), None)
                ov_ds_g = _merge_deck_slab_live_overrides(ov_grp, None, cov_map.get("solid_slab"), None)
                sm_lg = build_complete_psc_lgirder_pack(
                    td_p / folder_g / "01_PSC_L_Girder", app_P=P_grp, app_res=None, overrides=ov_lg_g, render_previews=include_white_pdfs,
                )
                sm_xg = build_complete_cross_girder_pack(
                    td_p / folder_g / "02_Cross_Girder_Diaphragm", app_P=P_grp, app_res=None, overrides=ov_xg_g, render_previews=include_white_pdfs,
                )
                sm_ds = build_complete_deck_slab_pack(
                    td_p / folder_g / "03_Deck_Slab_Crash_Barrier", app_P=P_grp, app_res=None, overrides=ov_ds_g, render_previews=include_white_pdfs,
                )
                pack_entries.append((f"{folder_g}/01_PSC_L_Girder", sm_lg, n_g_grp * sp_cnt, "psci_lg"))
                pack_entries.append((f"{folder_g}/02_Cross_Girder_Diaphragm", sm_xg, sp_cnt, "psci_xg"))
                pack_entries.append((f"{folder_g}/03_Deck_Slab_Crash_Barrier", sm_ds, sp_cnt, "psci_ds"))
            elif npk_g == "composite_steel_girder":
                ov_csg_g = _merge_composite_steel_live_overrides(ov_grp, None, cov_map.get("composite_steel_girder"), None)
                sm_csg = build_complete_composite_steel_pack(
                    td_p / folder_g, app_P=P_grp, app_res=None, overrides=ov_csg_g, render_previews=include_white_pdfs,
                )
                pack_entries.append((folder_g, sm_csg, sp_cnt, "csg"))
            else:
                from app.parametric_gfc_dxf_engine import generate_single_gfc_sheet

                pgfc_dir = td_p / folder_g
                pgfc_dir.mkdir(parents=True, exist_ok=True)
                sh_res = generate_single_gfc_sheet({"P": P_grp, "res": {}}, sheet_id="SH03", out_dir=pgfc_dir)
                sm_pgfc = {
                    "ok": bool(sh_res.get("ok", True)),
                    "bridge_type": bt_g,
                    "sheets": [{
                        "sheet_id": sh_res.get("sheet_id", "SH03"),
                        "dxf": sh_res["dxf_path"],
                        "pdf": sh_res.get("pdf_path") if include_white_pdfs else None,
                    }],
                }
                pack_entries.append((folder_g, sm_pgfc, sp_cnt, "parametric_gfc"))

        # 3. Substructure Piers — Every Unique Pier Profile (Standard + Stepped Transition!)
        pier_root = f"{n_groups + 1:02d}_Substructure_Piers"
        for pp in pier_profiles:
            pt_p = str(pp.get("pier_type") or "wall").strip().lower()
            fk_p = str(pp.get("found_kind") or "pile").strip().lower()
            is_step = bool(pp.get("is_stepped_cap"))
            step_mm = float(pp.get("cap_step_mm") or 0.0)
            step_side = str(pp.get("step_side") or "none").strip().lower()
            n_cols_p = int(pp.get("n_cols") or 1)
            p_cnt = max(1, int(pp.get("pier_count") or 1))
            sample_p_name = str(pp.get("sample_pier_name") or "")

            P_pier = dict(P_base)
            P_pier.pop("pierOverrides", None)
            P_pier.pop("pier_overrides", None)
            P_pier["pierType"] = pt_p
            P_pier["foundPier"] = fk_p
            if n_cols_p >= 2:
                P_pier["nPierCols"] = n_cols_p
            if fk_p == "pile" and float(pp.get("pile_dia_mm") or 0.0) >= 600.0:
                P_pier["pfD"] = round(float(pp["pile_dia_mm"]) / 1000.0, 3)

            ov_pier = {k: v for k, v in ov_base.items() if k != "geometry_3d"}
            ov_pier["is_stepped_cap"] = is_step
            ov_pier["cap_step_mm"] = step_mm if is_step else 0.0
            ov_pier["step_side"] = step_side if is_step else "none"
            if isinstance(geo3d, dict):
                g3_pier = dict(geo3d)
                g_piers = [p for p in (geo3d.get("piers") or []) if isinstance(p, dict)]
                matched_gp = [p for p in g_piers if str(p.get("name") or "") == sample_p_name]
                if matched_gp:
                    g3_pier["piers"] = matched_gp
                elif not is_step:
                    g3_pier["piers"] = []
                ov_pier["geometry_3d"] = g3_pier

            sub_p_tag = f"{pp['profile_id']}_{pt_p}_{fk_p}_{'stepped' if is_step else 'std'}"
            p_folder = pier_root if len(pier_profiles) == 1 else f"{pier_root}/{sub_p_tag}"
            sm_pr = build_complete_pile_pier_pack(
                td_p / p_folder, app_P=P_pier, app_res=app_res, overrides=ov_pier, render_previews=include_white_pdfs,
            )
            pack_entries.append((p_folder, sm_pr, p_cnt, "pier"))

        # 4. Substructure Abutments — Every Unique Abutment Profile!
        abut_root = f"{n_groups + 2:02d}_Substructure_Abutments"
        for ap in abut_profiles:
            at_a = str(ap.get("abut_type") or "wall").strip().lower()
            fk_a = str(ap.get("found_kind") or "pile").strip().lower()
            ww_a = str(ap.get("wing_wall_type") or "return_parallel").strip().lower()
            eng_a = str(ap.get("engine") or resolve_abutment_drawing_engine(fk_a, at_a, ww_a))
            a_cnt = max(1, int(ap.get("abut_count") or 2))

            P_ab = dict(P_base)
            P_ab.pop("abutOverrides", None)
            P_ab.pop("abut_overrides", None)
            P_ab["abutType"] = at_a
            P_ab["foundAbut"] = fk_a
            if fk_a == "pile" and float(ap.get("pile_dia_mm") or 0.0) >= 600.0:
                P_ab["afD"] = round(float(ap["pile_dia_mm"]) / 1000.0, 3)

            shp_ab_p = dict(shape_cfg or {})
            shp_ab_p["wing_wall_type"] = ww_a
            ov_ab_p = dict(ov_base)
            ov_ab_p["component_shapes"] = shp_ab_p

            sub_a_tag = f"{ap['profile_id']}_{at_a}_{fk_a}"
            a_folder = abut_root if len(abut_profiles) == 1 else f"{abut_root}/{sub_a_tag}"
            if eng_a == "psc_abutment":
                ov_ab_psc = _merge_abutment_live_overrides(ov_ab_p, None, cov_map.get("abutment"), None)
                sm_ab = build_complete_abutment_pack(
                    td_p / a_folder, app_P=P_ab, app_res=app_res, overrides=ov_ab_psc, render_previews=include_white_pdfs,
                )
            else:
                sm_ab = build_complete_pile_abutment_pack(
                    td_p / a_folder, app_P=P_ab, app_res=app_res, overrides=ov_ab_p, render_previews=include_white_pdfs,
                )
            pack_entries.append((a_folder, sm_ab, a_cnt, "abutment"))

        # 5. Bearings & Manifest (`{G+3:02d}_Bearings_and_Manifest/`)
        brg_root = f"{n_groups + 3:02d}_Bearings_and_Manifest"
        brg_pack_meta = next((pk for pk in (manifest.get("component_packs") or []) if pk.get("pack_id") == "BRG_EJ_PACK"), None)
        brg_sub_packs = list((brg_pack_meta or {}).get("sub_packs") or [])
        pot_brg_sched_json: str | None = None
        if "elastomeric_bearing" in brg_sub_packs:
            sm_eb = build_complete_elastomeric_bearing_pack(
                td_p / brg_root / "Elastomeric_Bearing_IRC83_II",
                app_P=P_base, app_res=app_res, overrides=ov_base, render_previews=include_white_pdfs,
            )
            pack_entries.append((f"{brg_root}/Elastomeric_Bearing_IRC83_II", sm_eb, int(sm_eb.get("total_bearings_bridge") or 1), "bearing"))
        if "psc_gad_bearings" in brg_sub_packs:
            brg_dir = td_p / brg_root / "POT_Spherical_Bearing_Schedule"
            brg_dir.mkdir(parents=True, exist_ok=True)
            gd_spec = build_psc_gad_bearing_spec(app_P=P_base, app_res=app_res, overrides=ov_base)
            gd_reg = build_gad_bearing_registry(gd_spec)
            pot_brg_sched_json = json.dumps(gd_reg, indent=2)
            sid_brg = GAD_BEARING_NAMED_SHEETS[-1]["sheet_id"]
            dxf_brg = brg_dir / f"{sid_brg}.dxf"
            st_brg = generate_single_gad_bearing_sheet(gd_spec, sid_brg, dxf_brg)
            sh_brg_row: dict[str, Any] = {"sheet_id": sid_brg, "dxf": str(dxf_brg), **st_brg}
            if include_white_pdfs:
                pdf_brg = brg_dir / f"{sid_brg}.pdf"
                png_brg = brg_dir / f"{sid_brg}.png"
                render_dxf_white_png_and_pdf(dxf_brg, png_brg, pdf_brg)
                sh_brg_row["pdf"] = str(pdf_brg)
            pack_entries.append((f"{brg_root}/POT_Spherical_Bearing_Schedule", {"ok": True, "sheets": [sh_brg_row]}, 1, "bearing"))

        # 6. Build Unified Mixed-Bridge Master BBS CSV
        csv_buf = io.StringIO()
        w = _csv.writer(csv_buf)
        w.writerow(["Folder", "Mark", "Dia (mm)", "Qty/Unit", "Units", "Total Qty", "Cut (mm)", "Unit Wt (kg)", "Total Bridge Wt (kg)", "Shape", "Function"])
        total_bridge_kg = 0.0
        total_marks = 0
        total_sheets = 0
        for folder, sm, mult, kind_tag in pack_entries:
            total_sheets += len(sm.get("sheets") or [])
            rp = sm.get("master_bar_registry")
            if not rp or not Path(rp).is_file():
                continue
            reg = json.loads(Path(rp).read_text(encoding="utf-8"))
            bars = reg.get("bars") or []
            total_marks += len(bars)
            for b in bars:
                q_u = int(b.get("count_per_girder") or b.get("qty_per_abutment") or b.get("qty_per_span") or b.get("nos") or 0)
                w_u = float(b.get("total_weight_kg") or b.get("steel_kg") or b.get("total_wt_kg") or 0.0)
                if kind_tag == "tbeam" and str(b.get("mark", "")).startswith("TG-"):
                    eff_m = int(sm.get("n_girders") or 3) * mult
                elif kind_tag == "tbeam" and str(b.get("mark", "")).startswith("XG-"):
                    eff_m = 2 * mult
                elif kind_tag == "psci_xg":
                    mk_xg = str(b.get("mark") or "").strip().lower()
                    n_int_xg = 1 if float(sm.get("span_m") or 30.0) <= 30.0 else 3
                    eff_m = (n_int_xg * mult) if mk_xg.startswith("i") else (2 * mult)
                else:
                    eff_m = mult
                w_tot = round(w_u * eff_m, 2)
                total_bridge_kg += w_tot
                w.writerow([
                    folder, b.get("mark", ""), b.get("dia_mm", b.get("dia", "")), q_u, eff_m, q_u * eff_m,
                    b.get("cut_length_mm", b.get("cut_len_mm", 0)), round(w_u, 2), w_tot,
                    b.get("shape_code_is2502", b.get("shape", "")), b.get("structural_function", b.get("function", b.get("desc", ""))),
                ])

        master_summary = {
            "ok": all(bool(sm.get("ok", True)) for _, sm, _, _ in pack_entries),
            "is_mixed_superstructure": bool(manifest.get("is_mixed_superstructure")),
            "n_spans": int(manifest.get("n_spans") or len(manifest.get("span_specs") or [])),
            "total_length_m": float(manifest.get("total_length_m") or 0.0),
            "span_groups": [
                {
                    "group_id": g["group_id"],
                    "section_tag": g["section_tag"],
                    "type": g["type"],
                    "native_pack_key": g["native_pack_key"],
                    "span_m": g["span_m"],
                    "span_count": g["span_count"],
                    "span_label": g["span_label"],
                }
                for g in span_groups
            ],
            "superstructure_folders": super_folders,
            "pier_profiles_count": len(pier_profiles),
            "abutment_profiles_count": len(abut_profiles),
            "total_2d_named_sheets": total_sheets,
            "total_bar_marks": total_marks,
            "total_bridge_steel_kg": round(total_bridge_kg, 2),
            "total_bridge_steel_mt": round(total_bridge_kg / 1000.0, 3),
        }

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("00_Master_Mixed_Bridge_Summary.json", json.dumps(master_summary, indent=2))
            zf.writestr(f"00_Unified_{total_marks}Bar_Mixed_Bridge_Master_BBS.csv", csv_buf.getvalue())
            zf.writestr(f"{brg_root}/DRAWING_MANIFEST.json", json.dumps(manifest, indent=2))
            if pot_brg_sched_json is not None:
                zf.writestr(f"{brg_root}/POT_Spherical_Bearing_Schedule/00_GAD_and_Bearing_Force_Schedule.json", pot_brg_sched_json)
            for folder, sm, _, _ in pack_entries:
                if sm.get("master_bar_registry") and Path(sm["master_bar_registry"]).is_file():
                    rp = Path(sm["master_bar_registry"])
                    zf.write(rp, f"{folder}/{rp.name}")
                if sm.get("3d_dxf") and Path(sm["3d_dxf"]).is_file():
                    p3d = Path(sm["3d_dxf"])
                    zf.write(p3d, f"{folder}/{p3d.name}")
                for sh in (sm.get("sheets") or []):
                    dp_raw = sh.get("dxf") or sh.get("dxf_path")
                    if dp_raw and Path(dp_raw).is_file():
                        dp = Path(dp_raw)
                        zf.write(dp, f"{folder}/{dp.name}")
                    pp_raw = sh.get("pdf") or sh.get("pdf_path")
                    if include_white_pdfs and pp_raw and Path(pp_raw).is_file():
                        pp = Path(pp_raw)
                        zf.write(pp, f"{folder}/White_PDF_Previews/{pp.name}")

        type_tag = "_plus_".join(str(g["type"]) for g in span_groups)
        fname = f"Mixed_Bridge_Complete_{total_sheets}x2D_Master_Pack_{type_tag}_{int(round(float(manifest.get('total_length_m') or 0.0)))}m.zip"
        return buf.getvalue(), fname, master_summary


def export_complete_psc_superstructure_zip(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export ONE unified Consultant PSC Superstructure Master Pack:
    3× True 3D BIM DXFs + 9× Named 2D AutoCAD R2018 DXFs + 69-Bar Combined Master BBS CSV & Summary JSON!
    """
    import csv as _csv

    ov_lg = _merge_psc_live_overrides(live_params, None, live_cover, overrides)
    ov_xg = _merge_cross_girder_live_overrides(live_params, None, live_cover, overrides)
    ov_ds = _merge_deck_slab_live_overrides(live_params, None, live_cover, overrides)

    with tempfile.TemporaryDirectory(prefix="psc_full_super_") as td:
        td_p = Path(td)
        sum_lg = build_complete_psc_lgirder_pack(td_p / "01_lg", app_P=app_P, app_res=app_res, overrides=ov_lg, render_previews=include_white_pdfs)
        sum_xg = build_complete_cross_girder_pack(td_p / "02_xg", app_P=app_P, app_res=app_res, overrides=ov_xg, render_previews=include_white_pdfs)
        sum_ds = build_complete_deck_slab_pack(td_p / "03_ds", app_P=app_P, app_res=app_res, overrides=ov_ds, render_previews=include_white_pdfs)

        n_g = int(sum_xg["n_girders"])
        reg_lg = json.loads(Path(sum_lg["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_xg = json.loads(Path(sum_xg["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_ds = json.loads(Path(sum_ds["master_bar_registry"]).read_text(encoding="utf-8"))

        lg_one_kg = float(reg_lg.get("total_unfactored_steel_kg_per_girder") or 0.0)
        xg_end_kg = float(reg_xg.get("end_xg_steel_kg") or 0.0)
        xg_int_kg = float(reg_xg.get("int_xg_steel_kg") or 0.0)
        n_int_xg = 1 if float(sum_ds["span_m"]) <= 30.0 else 3
        ds_span_kg = float(reg_ds.get("total_unfactored_steel_kg_per_span") or 0.0)
        total_super_kg = round(lg_one_kg * n_g + xg_end_kg * 2.0 + xg_int_kg * n_int_xg + ds_span_kg, 2)

        # Build Unified 69-Bar Combined Master BBS CSV
        csv_buf = io.StringIO()
        w = _csv.writer(csv_buf)
        w.writerow(["Component", "Bar Mark", "Dia (mm)", "Spacing / Nos.", "Qty (Unit)", "Cut Length (mm)", "Weight (kg)", "Shape / IS:2502", "Structural Function"])
        for b in reg_lg.get("bars") or []:
            w.writerow(["01_PSC_L_Girder (per girder)", b.get("mark"), b.get("dia_mm"), b.get("spacing_mm") or "Nos", b.get("count_per_girder"), b.get("cut_length_mm"), b.get("total_weight_kg"), b.get("shape_code_is2502"), b.get("structural_function")])
        for b in reg_xg.get("bars") or []:
            w.writerow(["02_Cross_Girder_Diaphragm", b.get("mark"), b.get("dia_mm"), b.get("spacing_mm") or "Nos", b.get("count_per_girder"), b.get("cut_length_mm"), b.get("total_weight_kg"), b.get("shape_code_is2502"), b.get("structural_function")])
        for b in reg_ds.get("bars") or []:
            w.writerow(["03_Deck_Slab_Crash_Barrier (per span)", b.get("mark"), b.get("dia_mm"), b.get("spacing_spec"), b.get("qty_per_span"), b.get("cut_length_mm"), b.get("steel_kg"), b.get("shape"), b.get("function")])
        w.writerow([])
        w.writerow(["TOTAL SUPERSTRUCTURE STEEL (1 SPAN)", f"{n_g} L-Girders + 2 End-XG + {n_int_xg} Int-XG + Deck Slab", "", "", "", "", f"{total_super_kg:.2f} kg", f"{total_super_kg / 1000.0:.3f} MT", "AAKLAN INFRA CONSULTANCY"])

        unified_summary = {
            "ok": bool(sum_lg.get("ok") and sum_xg.get("ok") and sum_ds.get("ok")),
            "span_m": float(sum_ds["span_m"]),
            "deck_w_mm": float(sum_ds["deck_w_mm"]),
            "n_girders": n_g,
            "Dg_mm": float(sum_lg["D_mm"]),
            "deck_t_mm": float(sum_ds["deck_t_mm"]),
            "D_overall_mm": float(sum_lg["D_mm"]) + float(sum_ds["deck_t_mm"]),
            "total_3d_models": 3,
            "total_2d_sheets": 9,
            "total_bar_marks": len(reg_lg.get("bars") or []) + len(reg_xg.get("bars") or []) + len(reg_ds.get("bars") or []),
            "steel_breakdown_kg": {
                "l_girder_each_kg": round(lg_one_kg, 2),
                "l_girders_all_kg": round(lg_one_kg * n_g, 2),
                "end_cross_girders_2nos_kg": round(xg_end_kg * 2.0, 2),
                "int_cross_girders_kg": round(xg_int_kg * n_int_xg, 2),
                "deck_slab_and_edge_kg": round(ds_span_kg, 2),
                "total_superstructure_span_kg": total_super_kg,
                "total_superstructure_span_mt": round(total_super_kg / 1000.0, 3),
            },
            "components": {
                "01_psci_girder": sum_lg,
                "02_cross_girder": sum_xg,
                "03_solid_slab": sum_ds,
            },
        }

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("00_PSC_Superstructure_Complete_Summary.json", json.dumps(unified_summary, indent=2))
            zf.writestr("00_PSC_Superstructure_Master_BBS_69_Bars.csv", csv_buf.getvalue())
            for folder, sm in (
                ("01_PSC_L_Girder", sum_lg),
                ("02_Cross_Girder_and_Diaphragm", sum_xg),
                ("03_Deck_Slab_and_Crash_Barrier", sum_ds),
            ):
                zf.write(Path(sm["master_bar_registry"]), f"{folder}/{Path(sm['master_bar_registry']).name}")
                zf.write(Path(sm["3d_dxf"]), f"{folder}/{Path(sm['3d_dxf']).name}")
                for sh in sm["sheets"]:
                    dp = Path(sh["dxf"])
                    zf.write(dp, f"{folder}/{dp.name}")
                    if include_white_pdfs and sh.get("pdf") and Path(sh["pdf"]).is_file():
                        pp = Path(sh["pdf"])
                        zf.write(pp, f"{folder}/White_PDF_Previews/{pp.name}")

        tag = f"{int(round(float(sum_ds['span_m'])))}m_{n_g}G_W{int(round(float(sum_ds['deck_w_mm'])))}_D{int(round(float(sum_lg['D_mm'])))}"
        fname = f"PSC_Complete_Superstructure_3x3D_and_9x2D_DXF_{tag}.zip"
        return buf.getvalue(), fname, unified_summary


def _make_default_bundle(comp_id: str) -> dict[str, Any]:
    _cat_alias = {"pile_abutment": "pile_cap", "pile_pier": "pile_cap"}
    cat_comp_id = _cat_alias.get(comp_id, comp_id)
    std = get_default_builtin_for_component(cat_comp_id) or {}
    st = std.get("studioState") if isinstance(std.get("studioState"), dict) else {}
    disp_name = COMP_DISPLAY_NAMES.get(comp_id) or _EXTRA_ASSEMBLY_NAMES.get(comp_id, comp_id)
    merged_params = copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(cat_comp_id) or {})
    if isinstance(std.get("defaultParams"), dict):
        merged_params.update(copy.deepcopy(std["defaultParams"]))
    return {
        "schema": BUNDLE_SCHEMA,
        "bundle_id": f"STD_BUNDLE_{comp_id.upper()}",
        "bundle_name": f"{disp_name} — Standard Paired 3D + 2D Bundle",
        "component_id": comp_id,
        "is_builtin": True,
        "description": "1× Parametric 3D Rebar Template + 3× Live-Synced 2D Drawing Sheets (auto-updates on every concrete/bar edit).",
        "updated_at": 0,
        "template_3d": {
            "template_id": str(std.get("id") or f"STD_{comp_id.upper()}"),
            "source_file_name": "",
            "cover": float(st.get("cover") or std.get("cover") or 50.0),
            "pattern": str(st.get("activePattern") or std.get("pattern") or "alternate_curtailed"),
            "params": merged_params,
            "layers": copy.deepcopy(st.get("layers") or []),
        },
        "sheets_2d": _default_2d_sheets_for(comp_id),
    }


def _active_bundles_store_path() -> Path:
    return scoped_store_path(BUNDLES_STORE_PATH)


def _load_custom_bundles_store() -> dict[str, Any]:
    sp = _active_bundles_store_path()
    if not sp.exists():
        return {"schema": BUNDLE_SCHEMA, "active_by_comp": {}, "bundles": []}
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("bundles"), list):
            data.setdefault("active_by_comp", {})
            return data
    except Exception:
        pass
    return {"schema": BUNDLE_SCHEMA, "active_by_comp": {}, "bundles": []}


def _save_custom_bundles_store(store: dict[str, Any]) -> dict[str, Any]:
    sp = _active_bundles_store_path()
    sp.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": BUNDLE_SCHEMA,
        "updated_at": int(time.time()),
        "active_by_comp": store.get("active_by_comp") if isinstance(store.get("active_by_comp"), dict) else {},
        "bundles": store.get("bundles") if isinstance(store.get("bundles"), list) else [],
    }
    tmp = sp.with_name(f".{sp.name}.{os.getpid()}.{time.time_ns()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    for attempt in range(6):
        try:
            tmp.replace(sp)
            break
        except PermissionError:
            if attempt == 5:
                sp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
                break
            time.sleep(0.05 * (attempt + 1))
    return payload


def _sanitize_bundle_id(raw: str, comp_id: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_-]+", "_", str(raw or "").strip()).strip("_")
    if not s:
        s = f"BUNDLE_{comp_id.upper()}_{int(time.time()) % 100000}"
    return s[:64]


def list_component_bundles(component_id: str | None = None) -> dict[str, Any]:
    """Return all built-in + custom paired 3D+2D component bundles."""
    store = _load_custom_bundles_store()
    custom_list = [b for b in store["bundles"] if isinstance(b, dict)]
    active_map = store.get("active_by_comp") or {}

    valid_all = set(COMP_DISPLAY_NAMES.keys()) | set(_EXTRA_ASSEMBLY_NAMES.keys())
    comp_ids = [component_id] if (component_id and component_id in valid_all) else list(COMP_DISPLAY_NAMES.keys())
    all_bundles: list[dict[str, Any]] = []
    for cid in comp_ids:
        all_bundles.append(_make_default_bundle(cid))
    for cb in custom_list:
        if not component_id or cb.get("component_id") == component_id:
            all_bundles.append(cb)

    # Lightweight metadata list (strip huge raw attached file texts for fast list response, keep sizes)
    compact: list[dict[str, Any]] = []
    for b in all_bundles:
        sheets_meta = []
        for s in (b.get("sheets_2d") or []):
            txt = str(s.get("source_file_text") or "")
            sheets_meta.append({
                "sheet_id": str(s.get("sheet_id") or "SH1"),
                "sheet_title": str(s.get("sheet_title") or "2D Sheet"),
                "sheet_role": str(s.get("sheet_role") or "main_rebar_sections"),
                "view_mode": str(s.get("view_mode") or "all"),
                "show_rebar": bool(s.get("show_rebar", True)),
                "scale_hint": str(s.get("scale_hint") or "1:25"),
                "source_file_name": str(s.get("source_file_name") or ""),
                "source_file_ext": str(s.get("source_file_ext") or ""),
                "has_attached_file": bool(txt),
                "attached_bytes": len(txt.encode("utf-8")) if txt else 0,
                "notes": str(s.get("notes") or ""),
            })
        t3d = b.get("template_3d") if isinstance(b.get("template_3d"), dict) else {}
        compact.append({
            "bundle_id": str(b.get("bundle_id")),
            "bundle_name": str(b.get("bundle_name")),
            "component_id": str(b.get("component_id")),
            "component_name": COMP_DISPLAY_NAMES.get(str(b.get("component_id"))) or _EXTRA_ASSEMBLY_NAMES.get(str(b.get("component_id")), str(b.get("component_id"))),
            "is_builtin": bool(b.get("is_builtin", False)),
            "is_active": active_map.get(str(b.get("component_id"))) == str(b.get("bundle_id")) or (
                not active_map.get(str(b.get("component_id"))) and bool(b.get("is_builtin", False))
            ),
            "description": str(b.get("description") or ""),
            "updated_at": int(b.get("updated_at") or 0),
            "layer_count_3d": len(t3d.get("layers") or []),
            "template_3d_id": str(t3d.get("template_id") or ""),
            "template_3d_source_file": str(t3d.get("source_file_name") or ""),
            "sheet_count_2d": len(sheets_meta),
            "sheets_2d": sheets_meta,
        })

    return {
        "ok": True,
        "schema": BUNDLE_SCHEMA,
        "active_by_comp": active_map,
        "total_bundles": len(compact),
        "bundles": compact,
    }


def get_bundle_by_id(bundle_id: str) -> dict[str, Any] | None:
    store = _load_custom_bundles_store()
    for b in store["bundles"]:
        if isinstance(b, dict) and str(b.get("bundle_id")) == str(bundle_id):
            return copy.deepcopy(b)
    for cid in (*COMP_DISPLAY_NAMES.keys(), *_EXTRA_ASSEMBLY_NAMES.keys()):
        if str(bundle_id) == f"STD_BUNDLE_{cid.upper()}":
            return _make_default_bundle(cid)
    return None


def save_component_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    """Create or update a Paired 3D + 2–3 Parametric 2D Component Bundle."""
    comp_id = str(payload.get("component_id") or payload.get("component") or "tbeam_3g").strip()
    if comp_id not in COMP_DISPLAY_NAMES:
        raise ValueError(f"Unknown component_id '{comp_id}'")

    raw_bid = str(payload.get("bundle_id") or "").strip()
    if raw_bid.startswith("STD_BUNDLE_"):
        raw_bid = f"CUSTOM_{comp_id.upper()}_{int(time.time()) % 100000}"
    bundle_id = _sanitize_bundle_id(raw_bid, comp_id)
    bundle_name = str(payload.get("bundle_name") or f"{COMP_DISPLAY_NAMES[comp_id]} Custom Bundle").strip()
    description = str(payload.get("description") or "Paired 3D + 2D Parametric Component Template Bundle").strip()

    # 1. Resolve 3D Template part
    t3d_in = payload.get("template_3d") if isinstance(payload.get("template_3d"), dict) else {}
    std_def = _make_default_bundle(comp_id)["template_3d"]
    layers_3d = t3d_in.get("layers") if (isinstance(t3d_in.get("layers"), list) and t3d_in["layers"]) else std_def["layers"]
    params_3d = copy.deepcopy(std_def["params"])
    if isinstance(t3d_in.get("params"), dict):
        params_3d.update(t3d_in["params"])
    template_3d = {
        "template_id": str(t3d_in.get("template_id") or bundle_id),
        "source_file_name": str(t3d_in.get("source_file_name") or ""),
        "cover": float(t3d_in.get("cover") or std_def["cover"] or 50.0),
        "pattern": str(t3d_in.get("pattern") or std_def["pattern"] or "alternate_curtailed"),
        "params": params_3d,
        "layers": copy.deepcopy(layers_3d),
    }

    # 2. Resolve 2–3 Paired Parametric 2D Sheets
    sheets_in = payload.get("sheets_2d") if isinstance(payload.get("sheets_2d"), list) else []
    if not sheets_in:
        sheets_2d = _default_2d_sheets_for(comp_id)
    else:
        sheets_2d = []
        for idx, s in enumerate(sheets_in[:5]):
            if not isinstance(s, dict):
                continue
            sid = re.sub(r"[^A-Za-z0-9_-]+", "", str(s.get("sheet_id") or f"SH{idx + 1}")) or f"SH{idx + 1}"
            fname = str(s.get("source_file_name") or "").strip()
            ext = str(s.get("source_file_ext") or (Path(fname).suffix.lower() if fname else "")).strip()
            sheets_2d.append({
                "sheet_id": sid,
                "sheet_title": str(s.get("sheet_title") or f"2D Sheet {idx + 1}").strip(),
                "sheet_role": str(s.get("sheet_role") or ("concrete_dimensions" if idx == 0 else ("main_rebar_sections" if idx == 1 else "shear_details_bbs"))).strip(),
                "view_mode": str(s.get("view_mode") or ("all" if idx == 0 else ("elevation" if idx == 1 else "secA"))).strip(),
                "show_rebar": bool(s.get("show_rebar", idx != 0)),
                "scale_hint": str(s.get("scale_hint") or ("1:50" if idx == 0 else "1:25")).strip(),
                "source_file_name": fname,
                "source_file_ext": ext,
                "source_file_text": str(s.get("source_file_text") or ""),
                "notes": str(s.get("notes") or "Auto-synced 1:1 with live 3D concrete & rebar parameters.").strip(),
                "auto_sync_bindings": s.get("auto_sync_bindings") if isinstance(s.get("auto_sync_bindings"), list) else ["concrete_dims", "all_live_bars", "is2502_bbs"],
            })
        if not sheets_2d:
            sheets_2d = _default_2d_sheets_for(comp_id)

    bundle_obj = {
        "schema": BUNDLE_SCHEMA,
        "bundle_id": bundle_id,
        "bundle_name": bundle_name,
        "component_id": comp_id,
        "is_builtin": False,
        "description": description,
        "updated_at": int(time.time()),
        "template_3d": template_3d,
        "sheets_2d": sheets_2d,
    }

    store = _load_custom_bundles_store()
    bundles = [b for b in store["bundles"] if isinstance(b, dict) and str(b.get("bundle_id")) != bundle_id]
    bundles.insert(0, bundle_obj)
    store["bundles"] = bundles
    if payload.get("set_active", True):
        store.setdefault("active_by_comp", {})[comp_id] = bundle_id
    _save_custom_bundles_store(store)

    return {
        "ok": True,
        "bundle_id": bundle_id,
        "component_id": comp_id,
        "sheet_count_2d": len(sheets_2d),
        "layer_count_3d": len(layers_3d),
        "bundle": bundle_obj,
    }


def delete_component_bundle(bundle_id: str) -> dict[str, Any]:
    if str(bundle_id).startswith("STD_BUNDLE_"):
        raise ValueError("Built-in standard paired bundles cannot be deleted.")
    store = _load_custom_bundles_store()
    before = len(store["bundles"])
    store["bundles"] = [b for b in store["bundles"] if isinstance(b, dict) and str(b.get("bundle_id")) != str(bundle_id)]
    if len(store["bundles"]) == before:
        raise KeyError(f"Bundle '{bundle_id}' not found.")
    for ck, bid in list((store.get("active_by_comp") or {}).items()):
        if bid == bundle_id:
            del store["active_by_comp"][ck]
    _save_custom_bundles_store(store)
    return {"ok": True, "deleted_bundle_id": bundle_id}


def set_active_bundle(component_id: str, bundle_id: str) -> dict[str, Any]:
    if not get_bundle_by_id(bundle_id):
        raise KeyError(f"Bundle '{bundle_id}' not found.")
    store = _load_custom_bundles_store()
    store.setdefault("active_by_comp", {})[component_id] = bundle_id
    _save_custom_bundles_store(store)
    return {"ok": True, "component_id": component_id, "active_bundle_id": bundle_id}


def export_component_bundle_zip(bundle_id: str) -> tuple[bytes, str]:
    b = get_bundle_by_id(bundle_id)
    if not b:
        raise KeyError(f"Bundle '{bundle_id}' not found.")
    comp_id = str(b["component_id"])
    t3d = b.get("template_3d") or {}

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("bundle_manifest.json", json.dumps(b, indent=2))
        zf.writestr("3d_template.json", json.dumps(t3d, indent=2))
        try:
            lsp_res = generate_component_3d_template_lsp({
                "component": comp_id,
                "params": t3d.get("params") or COMPONENT_DEFAULT_PARAMS.get(comp_id) or {},
                "cover": float(t3d.get("cover") or 50.0),
                "layers": t3d.get("layers") or [],
                "template_id": str(t3d.get("template_id") or bundle_id),
                "template_name": str(b.get("bundle_name") or bundle_id),
            })
            if isinstance(lsp_res, dict) and lsp_res.get("lsp_text"):
                zf.writestr(f"3d_{comp_id}.lsp", lsp_res["lsp_text"])
        except Exception:
            pass
        for s in (b.get("sheets_2d") or []):
            sid = str(s.get("sheet_id") or "SH1")
            s_meta = {k: v for k, v in s.items() if k != "source_file_text"}
            zf.writestr(f"2d_sheets/{sid}_meta.json", json.dumps(s_meta, indent=2))
            if s.get("source_file_text"):
                ext = str(s.get("source_file_ext") or ".txt")
                if not ext.startswith("."):
                    ext = "." + ext
                zf.writestr(f"2d_sheets/{sid}_template{ext}", str(s["source_file_text"]))

    fname = f"Paired_Bundle_{comp_id.upper()}_{bundle_id}.zip"
    return buf.getvalue(), fname


def import_component_bundle_bytes(filename: str, content_bytes: bytes) -> dict[str, Any]:
    ext = Path(str(filename or "bundle.json")).suffix.lower()
    if ext == ".zip":
        with zipfile.ZipFile(io.BytesIO(content_bytes), "r") as zf:
            if "bundle_manifest.json" not in zf.namelist():
                raise ValueError("ZIP file does not contain 'bundle_manifest.json'.")
            obj = json.loads(zf.read("bundle_manifest.json").decode("utf-8-sig"))
    else:
        obj = json.loads(content_bytes.decode("utf-8-sig"))
    if not isinstance(obj, dict) or not obj.get("component_id"):
        raise ValueError("Invalid paired component bundle file (missing 'component_id').")
    obj["set_active"] = True
    return save_component_bundle(obj)


def render_bundle_sheet_live_sync(
    bundle_id: str,
    sheet_id: str,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    P: dict[str, Any] | None = None,
    res: dict[str, Any] | None = None,
    active_template_id: str | None = None,
    shape_cfg: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
    rebar_cfgs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render one paired 2D sheet from a bundle using LIVE concrete + 3D rebar parameters.

    Guarantees 100% live 1:1 sync & strict Specific-Shape coupling (K-213):
      - Any change to Concrete Dimensions/Grade or Bar Dia/Spacing/Count immediately updates the 2D sheet.
      - Never force-fits a mismatched 2D concrete drawing onto a different component shape.
    """
    b = get_bundle_by_id(bundle_id)
    if not b:
        raise KeyError(f"Bundle '{bundle_id}' not found.")
    comp_id = str(b["component_id"])
    t3d = b.get("template_3d") or {}
    sheets = b.get("sheets_2d") or []
    sheet = next((s for s in sheets if str(s.get("sheet_id")) == str(sheet_id)), sheets[0] if sheets else None)
    if not sheet:
        raise KeyError(f"Sheet '{sheet_id}' not found in bundle '{bundle_id}'.")

    # K-213 / K-228: Strict Specific Component Shape <-> 2D Drawing Compatibility Check (with live Stage-1 `res` auto resolution!)
    shape_compat = check_component_shape_2d_compatibility(
        comp_id, P=P, active_template_id=active_template_id, shape_cfg=shape_cfg, res=res
    )
    if comp_id in NATIVE_2D_SHAPE_REGISTRY and not shape_compat["supported"]:
        reasons_li = "".join(
            f'<li style="margin:4px 0;color:#7c2d12">{_hesc(r)}</li>'
            for r in (shape_compat.get("mismatch_reasons") or [])
        )
        notice_html = (
            '<div style="background:linear-gradient(180deg,#fffbeb 0%,#fef3c7 100%);border:2px dashed #d97706;'
            'border-radius:12px;padding:24px 26px;max-width:860px;margin:14px auto;font-family:Segoe UI,Arial,sans-serif;color:#1e293b">'
            '<div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">'
            '<span style="font-size:24px">🚧</span>'
            '<div>'
            '<div style="font-size:15px;font-weight:800;color:#92400e">Native 2D AutoCAD Drawing for this Specific Component Shape — Coming Soon</div>'
            f'<div style="font-size:12px;color:#78350f;margin-top:2px">Active Shape: <b>{_hesc(shape_compat["active_shape_summary"])}</b></div>'
            '</div></div>'
            '<div style="background:#ffffff;border:1px solid #fde68a;border-radius:8px;padding:12px 14px;font-size:12.5px;line-height:1.55">'
            '<div style="font-weight:700;color:#0f2b46;margin-bottom:4px">Why a mismatched 2D drawing is NOT shown here (Shape-Fit Safety Rule):</div>'
            f'<ul style="margin:4px 0 8px 18px;padding:0">{reasons_li}</ul>'
            f'<div style="color:#065f46;font-weight:700;margin-top:6px">✓ Currently verified 1:1 Native 2D Shape for this slot: {_hesc(shape_compat["supported_shape_label"])}</div>'
            '<div style="color:#475569;margin-top:6px">3D Concrete + 3D Rebar Modeling, Segment Ast Check &amp; Steel Decision Board continue working normally for your active shape. Dedicated Native 2D AutoCAD sheets for this shape will be added soon.</div>'
            '</div></div>'
        )
        return {
            "ok": True,
            "native_engine": False,
            "coming_soon": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": {"Active Shape": shape_compat["active_shape_summary"], "2D Status": "Coming Soon for this Shape"},
            "total_steel_kg": 0.0,
            "concrete_vol_m3": 0.0,
            "bar_registry": None,
            "svg": notice_html,
        }

    params = copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(comp_id) or {})
    if isinstance(t3d.get("params"), dict):
        params.update(t3d["params"])
    if isinstance(live_params, dict):
        params.update(live_params)
    saved_layers, saved_cov = (None, None)
    if not (isinstance(live_layers, list) and live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp(comp_id)
    p_cover = (P or {}).get("clearCover") or (P or {}).get("coverG")
    cover = float(
        live_cover if live_cover is not None else (
            saved_cov if saved_cov is not None else (
                float(p_cover) if p_cover is not None else (t3d.get("cover") or 50.0)
            )
        )
    )
    layers = copy.deepcopy(
        live_layers if (isinstance(live_layers, list) and live_layers)
        else (saved_layers if saved_layers else (t3d.get("layers") or []))
    )
    visible_layers = [ly for ly in layers if isinstance(ly, dict) and ly.get("visible", True) is not False]

    # Live Component #CSG (Composite Steel Plate Girder Superstructure — K-218!): render REAL 1:1 Native AutoCAD R2018 DXF!
    if comp_id == "composite_steel_girder":
        valid_csg_ids = {s["sheet_id"] for s in COMPOSITE_STEEL_NAMED_SHEETS}
        csg_sid = str(sheet.get("sheet_id") or "")
        if csg_sid not in valid_csg_ids:
            csg_sid = COMPOSITE_STEEL_NAMED_SHEETS[0]["sheet_id"]
        ov = _merge_composite_steel_live_overrides(live_params, visible_layers, live_cover if live_cover is not None else cover, None)
        if isinstance(shape_cfg, dict):
            ov["component_shapes"] = shape_cfg
        spec = build_composite_steel_spec(app_P=P, app_res=res, overrides=ov)
        reg = build_composite_steel_registry(spec)
        with tempfile.TemporaryDirectory(prefix="csg_live_") as td:
            dxf_p = Path(td) / f"{csg_sid}.dxf"
            png_p = Path(td) / f"{csg_sid}.png"
            generate_single_composite_steel_sheet(spec, csg_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""
        live_dims_csg = {
            "Spans / Total Bridge": f"{int(spec['n_spans'])} × {spec['span_m']:g} m ({int(spec['L_cc_brg']):,} mm C/C Brg)",
            "Deck Width W": f"{int(spec['deck_w']):,} mm ({int(spec['n_girders'])} Plate Girders @ {int(spec['girder_spacing']):,} c/c)",
            "Steel Plate Girder": f"D={int(spec['D_steel'])} mm · TF {int(spec['bf_top'])}×{int(spec['tf_top'])} · Web {int(spec['h_web'])}×{int(spec['tw'])} · BF {int(spec['bf_bot'])}×{int(spec['tf_bot'])}",
            "Steel Grade & Fabrication": f"{spec['steel_grade']} · {spec['steel_weights_kg']['total_span_mt']:.2f} MT/Span · {spec['n_splices']} HSFG Splices · {spec['total_studs_span']} Studs",
            "Composite Deck & Bearings": f"{int(spec['deck_t'])} mm M{spec['fck_deck']} + {int(spec['wc_t'])} mm WC · {spec['total_bearings_bridge']} POT-PTFE (IRC:83-III)",
        }
        conc_vol_csg = round((float(spec["L_slab"]) / 1e3) * (float(spec["deck_w"]) / 1e3) * (float(spec["deck_t"]) / 1e3) * 1.08, 2)
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_csg,
            "total_steel_kg": float(reg.get("total_deck_rebar_kg_per_span") or 0.0),
            "structural_steel_mt_per_span": float(reg.get("total_structural_steel_mt_per_span") or 0.0),
            "concrete_vol_m3": conc_vol_csg,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or csg_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Component #T1 (RCC Precast Bulb-T Girder Superstructure — K-217!): render REAL 1:1 Native AutoCAD R2018 DXF sheet!
    if comp_id == "tbeam_3g":
        valid_tb_ids = {s["sheet_id"] for s in TBEAM_NAMED_SHEETS}
        tb_sid = str(sheet.get("sheet_id") or "")
        if tb_sid not in valid_tb_ids:
            tb_sid = TBEAM_NAMED_SHEETS[0]["sheet_id"]
        ov = _merge_tbeam_live_overrides(live_params, visible_layers, live_cover if live_cover is not None else cover, None)
        spec = build_tbeam_spec(app_P=P, app_res=res, overrides=ov)
        reg = build_tbeam_bar_registry(spec)
        with tempfile.TemporaryDirectory(prefix="tb_live_") as td:
            dxf_p = Path(td) / f"{tb_sid}.dxf"
            png_p = Path(td) / f"{tb_sid}.png"
            generate_single_tbeam_sheet(spec, tb_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""
        live_dims_tb = {
            "Span L (C/C Brg)": f"{float(spec['span_m']):.3f} m (Girder {int(spec['L_girder']):,} mm)",
            "Deck Width W": f"{int(spec['deck_w']):,} mm ({int(spec['n_girders'])} Girders @ {int(spec['girder_spacing']):,} c/c)",
            "Bulb-T Depth Dg / Total": f"{int(spec['D_girder']):,} mm / {int(spec['D_total']):,} mm (Slab {int(spec['deck_t'])} mm)",
            "Bulb / Web / Top Flange": f"{int(spec['bw_bulb'])} / {int(spec['bw_mid'])} / {int(spec['bf_top'])} mm",
            "3-Zone Lengths": f"End {int(spec['L_end_solid'])} + Taper {int(spec['L_taper'])} + Mid {int(spec['L_mid_full'])} mm",
            "Clear Cover / Steel": f"{int(spec['cover'])} mm · {spec['grade_steel']} · M{spec['fck_girder']}/M{spec['fck_cb']}",
        }
        conc_vol_tb = round(float(spec["n_girders"]) * (float(spec["L_girder"]) / 1e3) * (float(spec["D_girder"]) * float(spec["bw_mid"]) / 1e6 * 1.45) + (float(spec["L_slab"]) / 1e3) * (float(spec["deck_w"]) / 1e3) * (float(spec["deck_t"]) / 1e3), 2)
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_tb,
            "total_steel_kg": float(reg.get("total_steel_kg_per_span") or 0.0),
            "concrete_vol_m3": conc_vol_tb,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or tb_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Shared Elastomeric Bearing (IRC:83 Part-II) & Pedestal — works for BOTH T-Girder & PSC!
    if comp_id == "elastomeric_bearing":
        eb_sid = ELASTOMERIC_BEARING_NAMED_SHEETS[0]["sheet_id"]
        spec = build_elastomeric_bearing_spec(app_P=P, app_res=res, overrides=dict(live_params or {}))
        reg = build_elastomeric_bearing_registry(spec)
        with tempfile.TemporaryDirectory(prefix="eb_live_") as td:
            dxf_p = Path(td) / f"{eb_sid}.dxf"
            png_p = Path(td) / f"{eb_sid}.png"
            generate_sheet_01_elastomeric_bearing(spec, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""
        live_dims_eb = {
            "Elastomeric Pad (IRC:83-II)": f"{spec['B_brg']} × {spec['L_brg']} × {spec['H_brg']} mm",
            "Exact Lamination Stack": f"2×{spec['t_cov']}cov + {spec['n_plates']}×{spec['t_plate']}steel + {spec['n_plates']-1}×{spec['t_elasto']}elasto = {spec['H_brg']} mm",
            "Pedestal Concrete": f"{spec['ped_B']} × {spec['ped_L']} × {spec['ped_H']} mm (M{spec['fck_ped']})",
            "Bearing / Jack 8Ø Meshes": f"{spec['mesh_b_size']}×{spec['mesh_b_size']} & {spec['mesh_j_size']}×{spec['mesh_j_size']} mm (2 Layers @ 75 c/c)",
            "Total Bridge Bearings": f"{spec['total_bearings_bridge']} Nos ({spec['n_spans']} span × {spec['n_girders']} girders × 2)",
        }
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_eb,
            "total_steel_kg": float(reg.get("total_steel_kg_bridge_pedestals") or 0.0),
            "concrete_vol_m3": round(float(spec["ped_B"] * spec["ped_L"] * spec["ped_H"]) / 1e9 * float(spec["total_bearings_bridge"]), 2),
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or eb_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Shared Pile / Well / Counterfort / Spill / Splayed Abutment (AB-02 + PF-01) — SSOT via resolve_abutment_drawing_engine!
    geo3d_live = geometry_3d if isinstance(geometry_3d, dict) else (res.get("geometry_3d") if isinstance(res, dict) and isinstance(res.get("geometry_3d"), dict) else None)
    if comp_id == "pile_abutment" or (comp_id == "abutment" and _resolve_abutment_engine_for_P(P, res, geo3d_live, shape_cfg) == "pile_abutment"):
        pab_sid = _map_abutment_sheet_id_for_pile(str(sheet.get("sheet_id") or ""))
        ov_pab = dict(live_params or {})
        if isinstance(shape_cfg, dict):
            ov_pab["component_shapes"] = shape_cfg
        if isinstance(geo3d_live, dict):
            ov_pab["geometry_3d"] = geo3d_live
        spec = build_pile_abutment_spec(
            app_P=P, app_res=res, overrides=ov_pab,
            live_layers=visible_layers if visible_layers else None,
            live_cover=live_cover if live_cover is not None else cover,
            rebar_cfgs=rebar_cfgs,
        )
        reg = build_pile_abutment_bar_registry(spec)
        with tempfile.TemporaryDirectory(prefix="pab_live_") as td:
            dxf_p = Path(td) / f"{pab_sid}.dxf"
            png_p = Path(td) / f"{pab_sid}.png"
            generate_single_pile_abutment_sheet(spec, pab_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""
        live_dims_pab = {
            "Pile Cap (PG1)": f"{int(spec['L_pcap_LL']):,} (L-L) × {int(spec['W_pcap_TT']):,} (T-T) × {int(spec['D_pcap']):,} mm",
            "Bored Piles": f"{int(spec['n_piles'])} Nos ({int(spec['N_px'])}×{int(spec['N_py'])}) · {int(spec['D_pile'])}Ø × {int(spec['L_pile']):,} mm @ {int(spec['S_pile']):,} c/c",
            "Abutment & Cap": f"{str(spec.get('abut_type') or 'wall').upper()} {int(spec['T_stem'])}×{int(spec['H_stem']):,} mm · {str(spec.get('abut_cap_profile') or 'curved').upper()} Cap {int(spec['W_cap'])}×{int(spec['H_cap'])} mm",
            "Dirt Wall & Wing/Return": f"DW {int(spec['T_dirt'])}×{int(spec['H_dirt']):,} mm + Corbel · {str(spec.get('wing_wall_type') or 'return').upper()} {int(spec['T_ret'])}×{int(spec['L_ret']):,} mm",
            "Concrete / Steel / Covers": f"M{spec['fck']} / {spec['grade_steel']} · Covers {int(spec['cov_pile'])}/{int(spec['cov_pcap'])}/{int(spec['cov_wall'])} mm",
        }
        vol_pab = round((spec["L_pcap_LL"] * spec["W_pcap_TT"] * spec["D_pcap"] + spec["W_abut"] * spec["T_stem"] * spec["H_stem"]) / 1e9, 2)
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_pab,
            "total_steel_kg": float(reg.get("total_steel_kg_per_abutment") or 0.0),
            "concrete_vol_m3": vol_pab,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or pab_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Shared Pile + Pile Cap + 3D-Synced Pier & Cap (PR-01 + PF-02) — works for ALL Pier Types & Bridges!
    if comp_id in ("pile_pier", "pier_rect", "pier_circ", "pier_cap", "pile_cap"):
        req_sid = str(sheet.get("sheet_id") or "")
        if comp_id == "pile_cap" and (req_sid == PILE_ABUTMENT_NAMED_SHEETS[0]["sheet_id"] or "abutment" in req_sid.lower()):
            pab_c_sid = _map_abutment_sheet_id_for_pile(req_sid)
            ov_pab_c = dict(live_params or {})
            if isinstance(shape_cfg, dict):
                ov_pab_c["component_shapes"] = shape_cfg
            if isinstance(geo3d_live, dict):
                ov_pab_c["geometry_3d"] = geo3d_live
            spec = build_pile_abutment_spec(
                app_P=P, app_res=res, overrides=ov_pab_c,
                live_layers=visible_layers if visible_layers else None,
                live_cover=live_cover if live_cover is not None else cover,
                rebar_cfgs=rebar_cfgs,
            )
            reg = build_pile_abutment_bar_registry(spec)
            with tempfile.TemporaryDirectory(prefix="pcap_ab_live_") as td:
                dxf_p = Path(td) / f"{pab_c_sid}.dxf"
                png_p = Path(td) / f"{pab_c_sid}.png"
                generate_single_pile_abutment_sheet(spec, pab_c_sid, dxf_p)
                stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
                png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""
            live_dims_pr = {
                "Abutment Pile Cap (PG1)": f"{int(spec['L_pcap_LL']):,} × {int(spec['W_pcap_TT']):,} × {int(spec['D_pcap']):,} mm",
                "Bored Piles": f"{int(spec['n_piles'])} Nos · {int(spec['D_pile'])}Ø @ {int(spec['S_pile']):,} c/c",
            }
            tot_kg_pr = float(reg.get("total_steel_kg_per_abutment") or 0.0)
            vol_pr = round(spec["L_pcap_LL"] * spec["W_pcap_TT"] * spec["D_pcap"] / 1e9, 2)
        else:
            ppr_sid = _map_pier_sheet_id_for_pile(req_sid, comp_id=comp_id)
            ov_ppr = dict(live_params or {})
            if isinstance(shape_cfg, dict):
                ov_ppr["component_shapes"] = shape_cfg
            if isinstance(geo3d_live, dict):
                ov_ppr["geometry_3d"] = geo3d_live
            if visible_layers:
                ov_ppr.setdefault("layers", copy.deepcopy(visible_layers))
            if live_cover is not None:
                ov_ppr.setdefault("cover_mm", float(live_cover))
            if isinstance(rebar_cfgs, dict):
                ov_ppr.setdefault("rebar_cfgs", rebar_cfgs)
            spec = _call_with_supported_rebar_kwargs(
                build_pile_pier_spec, app_P=P, app_res=res, overrides=ov_ppr,
                live_layers=visible_layers if visible_layers else None,
                live_cover=live_cover if live_cover is not None else cover,
                rebar_cfgs=rebar_cfgs,
            )
            reg = build_pile_pier_bar_registry(spec)
            with tempfile.TemporaryDirectory(prefix="ppr_live_") as td:
                dxf_p = Path(td) / f"{ppr_sid}.dxf"
                png_p = Path(td) / f"{ppr_sid}.png"
                generate_single_pile_pier_sheet(spec, ppr_sid, dxf_p)
                stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
                png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""
            live_dims_pr = {
                f"Pier Foundation ({str(spec.get('found_pier') or 'pile').upper()})": (
                    f"Well O.D. {int(spec.get('well_outer_d', 6500)):,} mm · Steining {int(spec.get('well_stein', 900))} mm"
                    if spec.get("found_pier") == "well" else (
                        f"{str(spec.get('footing_profile') or 'sloped').upper()} Footing {int(spec['L_pcap_LL']):,} × {int(spec['W_pcap_TT']):,} × {int(spec['D_pcap']):,} mm"
                        if spec.get("found_pier") in ("open", "raft")
                        else f"Pile Cap {int(spec['L_pcap_LL']):,} (L-L) × {int(spec['W_pcap_TT']):,} (T-T) × {int(spec['D_pcap']):,} mm ({int(spec['n_piles'])} Piles {int(spec['D_pile'])}Ø)"
                    )
                ),
                f"Pier Shaft ({str(spec.get('pier_type') or 'wall').upper()} / {str(spec.get('pier_wall_cutwater') or 'semicircular').upper()})": f"{int(spec['T_pier'])} thk × {int(spec['W_pier_tot']):,} mm · H={int(spec['H_pier']):,} mm",
                f"Pier Cap ({str(spec.get('pier_cap_profile') or 'chamfered').upper()})": f"{int(spec['W_piercap_LL'])} (L-L) × {int(spec['H_piercap'])} mm deep · 6-Legged Stirrups",
                "Concrete / Steel": f"M{spec['fck']} / {spec['grade_steel']} · Covers {int(spec['cov_pile'])}/{int(spec['cov_pcap'])}/{int(spec['cov_pier'])} mm",
            }
            tot_kg_pr = float(reg.get("total_steel_kg_per_pier") or 0.0)
            vol_pr = round((spec["L_pcap_LL"] * spec["W_pcap_TT"] * spec["D_pcap"] + spec["W_pier_tot"] * spec["T_pier"] * spec["H_pier"]) / 1e9, 2)
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_pr,
            "total_steel_kg": tot_kg_pr,
            "concrete_vol_m3": vol_pr,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or req_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Component #1 (PSC Longitudinal Bulb-I Girder): render REAL 1:1 Native AutoCAD R2018 DXF sheet!
    if comp_id == "psci_girder":
        valid_psc_ids = {s["sheet_id"] for s in PSC_LGIRDER_NAMED_SHEETS}
        psc_sid = str(sheet.get("sheet_id") or "")
        if psc_sid not in valid_psc_ids:
            psc_sid = PSC_LGIRDER_NAMED_SHEETS[0]["sheet_id"]
        # Pass ONLY live_params (not static catalog defaults) so live App `P` (span/girderDepth) is NEVER shadowed!
        ov = _merge_psc_live_overrides(live_params, visible_layers, live_cover if live_cover is not None else cover, None)
        spec = build_psc_lgirder_spec(app_P=P, app_res=res, overrides=ov)
        reg = build_master_bar_registry(spec)
        with tempfile.TemporaryDirectory(prefix="psc_live_") as td:
            dxf_p = Path(td) / f"{psc_sid}.dxf"
            png_p = Path(td) / f"{psc_sid}.png"
            generate_single_named_sheet(spec, psc_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""

        gov = reg.get("governing_variables_mm") or {}
        live_dims_psc = {
            "Span L": f"{float(spec['span_m']):.1f} m ({int(round(float(spec['L_total']))):,} mm)",
            "Precast Girder Dg": f"{int(round(float(spec['D']))):,} mm",
            "Composite D (Dg+Slab)": f"{int(round(float(spec['D']) + float(spec['deck_t']))):,} mm (Slab {int(round(float(spec['deck_t'])))} mm)",
            "Top Flange bf_top": f"{int(round(float(spec['bf_top']))):,} mm",
            "Web bw_mid / bw_end": f"{int(round(float(spec['bw_mid'])))} / {int(round(float(spec['bw_end'])))} mm",
            "Clear Cover": f"{int(round(float(spec['cover_mm'])))} mm",
            "PT Cables": f"{len(spec['cables'])} Nos ({spec['spiral_spec']['system']})",
            "Concrete Grade": f"{spec['grade_girder']} / Deck {spec['grade_deck']}",
        }
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_psc,
            "governing_variables_mm": gov,
            "total_steel_kg": float(reg.get("total_unfactored_steel_kg_per_girder") or 0.0),
            "concrete_vol_m3": round(float(spec["L_total"]) / 1000.0 * (float(spec["D"]) * float(spec["bw_mid"]) / 1e6 * 1.48), 2),
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or psc_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Component #2 (PSC End Cross Girder & Intermediate Diaphragm): render REAL 1:1 Native AutoCAD R2018 DXF sheet!
    if comp_id == "cross_girder":
        valid_xg_ids = {s["sheet_id"] for s in CROSS_GIRDER_NAMED_SHEETS}
        xg_sid = str(sheet.get("sheet_id") or "")
        if xg_sid not in valid_xg_ids:
            xg_sid = CROSS_GIRDER_NAMED_SHEETS[0]["sheet_id"]
        ov = _merge_cross_girder_live_overrides(live_params, visible_layers, live_cover if live_cover is not None else cover, None)
        spec = build_psc_cross_girder_spec(app_P=P, app_res=res, overrides=ov)
        reg = build_cross_girder_bar_registry(spec)
        with tempfile.TemporaryDirectory(prefix="xg_live_") as td:
            dxf_p = Path(td) / f"{xg_sid}.dxf"
            png_p = Path(td) / f"{xg_sid}.png"
            generate_single_cross_girder_sheet(spec, xg_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""

        gov = reg.get("governing_variables_mm") or {}
        live_dims_xg = {
            "Deck Width W": f"{int(round(float(spec['deck_w']))):,} mm ({int(spec['n_girders'])} Girders @ {int(round(float(spec['girder_spacing']))):,} c/c)",
            "Precast Girder Dg": f"{int(round(float(spec['D']))):,} mm (Composite {int(round(float(spec['D']) + float(spec['deck_t']))):,} mm)",
            "End / Int XG Width": f"{int(round(float(spec['end_xg_w'])))} / {int(round(float(spec['int_xg_w'])))} mm",
            "End / Int Clear Bay": f"{int(round(float(spec['L_end_bay']))):,} / {int(round(float(spec['L_int_bay']))):,} mm",
            "Jack Mesh m2": f"{spec['end_bars']['m2']['dia']}Ø ({int(round(spec['end_bars']['m2']['width']))}×{int(round(spec['end_bars']['m2']['width']))} mm · 2 Layers)",
            "Clear Cover": f"{int(round(float(spec['cover_mm'])))} mm",
            "Concrete Grade": f"Cast-in-Situ {spec['grade_girder']} / Precast {spec['grade_precast']}",
            "Steel Grade": str(spec["grade_steel"]),
        }
        conc_vol = round(
            ((float(spec["end_xg_w"]) + float(spec["int_xg_w"])) / 1000.0)
            * (float(spec["deck_w"]) / 1000.0)
            * ((float(spec["D"]) - float(spec["xg_end_bot_clr"])) / 1000.0) * 0.72,
            2,
        )
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_xg,
            "governing_variables_mm": gov,
            "total_steel_kg": float(reg.get("total_unfactored_steel_kg_per_girder") or 0.0),
            "concrete_vol_m3": conc_vol,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or xg_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Component #3 (Cast-in-Situ RCC Deck Slab & Crash Barrier): render REAL 1:1 Native AutoCAD R2018 DXF sheet!
    if comp_id == "solid_slab":
        valid_ds_ids = {s["sheet_id"] for s in DECK_SLAB_NAMED_SHEETS}
        ds_sid = str(sheet.get("sheet_id") or "")
        if ds_sid not in valid_ds_ids:
            ds_sid = DECK_SLAB_NAMED_SHEETS[0]["sheet_id"]
        ov = _merge_deck_slab_live_overrides(live_params, visible_layers, live_cover if live_cover is not None else cover, None)
        spec = build_psc_deck_slab_spec(app_P=P, app_res=res, overrides=ov)
        reg = build_deck_slab_bar_registry(spec)
        with tempfile.TemporaryDirectory(prefix="deck_live_") as td:
            dxf_p = Path(td) / f"{ds_sid}.dxf"
            png_p = Path(td) / f"{ds_sid}.png"
            generate_single_deck_slab_sheet(spec, ds_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""

        live_dims_ds = {
            "Span L (Exp. Gap)": f"{int(round(float(spec['L_total']))):,} mm (C/C Brg {int(round(float(spec['L_cc_brg']))):,} mm)",
            "Deck Width W": f"{int(round(float(spec['deck_w']))):,} mm ({int(round(float(spec['carriageway_w']))):,} C/W + 2×{int(round(float(spec['cb_w'])))} CB)",
            "Deck Thickness ds": f"{int(round(float(spec['deck_t'])))} mm (+{int(round(float(spec['wc_t'])))} mm WC, {spec['camber_pct']:.1f}% camber)",
            "Exp. Overhang Lip": f"{int(round(float(spec['lip_overhang'])))} mm × {int(round(float(spec['lip_depth'])))} mm deep",
            "Girders": f"{int(spec['n_girders'])} Nos @ {int(round(float(spec['girder_spacing']))):,} mm c/c",
            "Clear Cover": f"{int(round(float(spec['cover_mm'])))} mm",
            "Concrete / Steel": f"{spec['grade_girder']} / {spec['grade_steel']}",
        }
        conc_vol_ds = round(
            (float(spec["L_slab"]) / 1000.0) * (float(spec["deck_w"]) / 1000.0) * (float(spec["deck_t"]) / 1000.0) * 1.08,
            2,
        )
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_ds,
            "total_steel_kg": float(reg.get("total_unfactored_steel_kg_per_span") or 0.0),
            "concrete_vol_m3": conc_vol_ds,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or ds_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Component #4 (PSC Abutment, Dirt Wall, Return Wall, Open Raft, Pedestals & Stoppers): render REAL 1:1 Native AutoCAD R2018 DXF sheet!
    if comp_id == "abutment":
        valid_ab_ids = {s["sheet_id"] for s in ABUTMENT_NAMED_SHEETS}
        ab_sid = str(sheet.get("sheet_id") or "")
        if ab_sid not in valid_ab_ids:
            ab_sid = ABUTMENT_NAMED_SHEETS[0]["sheet_id"]
        ov = _merge_abutment_live_overrides(live_params, visible_layers, live_cover if live_cover is not None else cover, None)
        if isinstance(shape_cfg, dict):
            ov["component_shapes"] = shape_cfg
        spec = build_psc_abutment_spec(app_P=P, app_res=res, overrides=ov)
        reg = build_abutment_bar_registry(spec)
        with tempfile.TemporaryDirectory(prefix="ab_live_") as td:
            dxf_p = Path(td) / f"{ab_sid}.dxf"
            png_p = Path(td) / f"{ab_sid}.png"
            generate_single_abutment_sheet(spec, ab_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""

        gov = reg.get("governing_variables_mm") or {}
        live_dims_ab = {
            "Abutment Width W": f"{int(round(float(spec['deck_w']))):,} mm ({int(spec['n_girders'])} Pedestals @ {int(round(float(spec['girder_spacing']))):,} c/c)",
            "Open Raft Footing": f"{int(round(float(spec['L_ftg']))):,} mm ({int(round(float(spec['L_toe']))):,} Toe + {int(round(float(spec['ab_t'])))} Shaft + {int(round(float(spec['L_heel']))):,} Heel)",
            "Raft Sloped Depth": f"{int(round(float(spec['ftg_d_edge'])))} mm Edge → {int(round(float(spec['ftg_d_max'])))} mm Shaft",
            "Shaft & Cap": f"Shaft {int(round(float(spec['ab_t'])))}×{int(round(float(spec['H_shaft_clr']))):,} mm · Cap {int(round(float(spec['cap_w'])))}×{int(round(float(spec['cap_d'])))} mm",
            "Dirt Wall": f"{int(round(float(spec['dw_t'])))} mm thk × {int(round(float(spec['H_dw']))):,} mm high (FRL {spec['frl_m']:.3f})",
            "Solid Return Walls": f"2 Nos. × {int(round(float(spec['L_heel']))):,} mm ({int(round(float(spec['ret_t_top'])))}→{int(round(float(spec['ret_t_bot'])))} mm tapered)",
            "Covers (F/S/C)": f"{int(round(float(spec['cov_f'])))} / {int(round(float(spec['cov_s'])))} / {int(round(float(spec['cov_c'])))} mm",
            "Concrete / Steel": f"{spec['grade_conc']} / {spec['grade_steel']}",
        }
        # Accurate approximate volume (Raft + Shaft + Cap + Dirt Wall + 2 Tapered Return Walls)
        vol_ftg = (float(spec["deck_w"]) / 1e3) * (float(spec["L_ftg"]) / 1e3) * (0.5 * (float(spec["ftg_d_edge"]) + float(spec["ftg_d_max"])) / 1e3)
        vol_shaft = (float(spec["deck_w"]) / 1e3) * (float(spec["ab_t"]) / 1e3) * (float(spec["H_shaft_clr"]) / 1e3)
        vol_cap = (float(spec["deck_w"]) / 1e3) * (float(spec["cap_w"]) / 1e3) * (float(spec["cap_d"]) / 1e3)
        vol_dw = (float(spec["deck_w"]) / 1e3) * (float(spec["dw_t"]) / 1e3) * (float(spec["H_dw"]) / 1e3)
        vol_ret = 2.0 * (float(spec["L_heel"]) / 1e3) * (0.5 * (float(spec["ret_t_top"]) + float(spec["ret_t_bot"])) / 1e3) * ((float(spec["H_shaft_clr"]) + float(spec["cap_d"]) + float(spec["H_dw"])) / 1e3)
        conc_vol_ab = round(vol_ftg + vol_shaft + vol_cap + vol_dw + vol_ret, 2)
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_ab,
            "governing_variables_mm": gov,
            "total_steel_kg": float(reg.get("total_unfactored_steel_kg_per_abutment") or 0.0),
            "concrete_vol_m3": conc_vol_ab,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or ab_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live Component #5 (Full-Bridge GAD SH-1/SH-2 & Spherical Bearing Layout/Forces): render REAL 1:1 Native AutoCAD R2018 DXF!
    if comp_id == "psc_gad_bearings":
        valid_gd_ids = {s["sheet_id"] for s in GAD_BEARING_NAMED_SHEETS}
        gd_sid = str(sheet.get("sheet_id") or "")
        if gd_sid not in valid_gd_ids:
            gd_sid = GAD_BEARING_NAMED_SHEETS[0]["sheet_id"]
        ov = dict(live_params or {})
        if isinstance(shape_cfg, dict):
            ov["component_shapes"] = shape_cfg
        spec = build_psc_gad_bearing_spec(app_P=P, app_res=res, overrides=ov)
        reg = build_gad_bearing_registry(spec)
        with tempfile.TemporaryDirectory(prefix="gad_live_") as td:
            dxf_p = Path(td) / f"{gd_sid}.dxf"
            png_p = Path(td) / f"{gd_sid}.png"
            generate_single_gad_bearing_sheet(spec, gd_sid, dxf_p)
            stats = render_dxf_white_png_and_pdf(dxf_p, png_p, None)
            png_b64 = base64.b64encode(png_p.read_bytes()).decode("ascii") if png_p.is_file() else ""

        bs = spec["bearing_schedule"]
        live_dims_gd = {
            "Bridge Span": f"{int(spec['n_spans'])}×{spec['span_m']:g} m ({int(round(float(spec['L_total_bridge']))):,} mm C/C Exp.)",
            "Deck Width W": f"{int(round(float(spec['deck_w']))):,} mm ({int(spec['n_girders'])} Girders @ {int(round(float(spec['girder_spacing']))):,} c/c)",
            "C/C of Bearing": f"{int(round(float(spec['L_cc_brg']))):,} mm (Exp-to-Brg {int(round(float(spec['brg_to_exp'])))} mm)",
            "Bearings / Span": f"{bs['total_bearings_per_span']} Nos (1 FX, {bs['counts_per_span']['TG']} TG, 1 LG, {bs['counts_per_span']['FR']} FR)",
            "Movements (L/T)": f"+/-{bs['disp_long_mm']} mm Long · +/-{bs['disp_trans_mm']} mm Trans · Rot +{bs['rot_irrev_rad']}/{bs['rot_rev_rad']} rad",
            "Seismic / SBC": f"Zone-{spec['seismic_zone']} · SBC {spec['sbc_tm2']:g} t/m²",
            "Concrete Grades": f"Girder M{spec['fck_girder']} / Deck M{spec['fck_deck']} / Sub M{spec['fck_sub']}",
        }
        return {
            "ok": True,
            "native_engine": True,
            "shape_compatibility": shape_compat,
            "bundle_id": bundle_id,
            "component_id": comp_id,
            "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
            "live_dimensions": live_dims_gd,
            "total_steel_kg": float(reg.get("total_bearings_bridge") or 0.0),
            "concrete_vol_m3": 0.0,
            "native_stats": stats,
            "bar_registry": reg,
            "preview_png_b64": png_b64,
            "svg": (
                f'<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px;text-align:center">'
                f'<img src="data:image/png;base64,{png_b64}" alt="{_hesc(str(sheet.get("sheet_title") or gd_sid))}" '
                f'style="width:100%;height:auto;display:block;border-radius:4px"/></div>'
            ) if png_b64 else "",
        }

    # Live 3D evaluation -> exact bar weights, lengths, counts synced 1:1 with 3D model
    sg = compile_layers_to_spray_groups(comp_id, params, cover, visible_layers, str(t3d.get("pattern") or "alternate_curtailed"), 0.20, "zoned_3")
    ev = evaluate_spray_groups_3d(comp_id, params, cover, sg)
    bbs_rows = ev.get("bbs_rows") or []
    total_kg = round(float(ev.get("total_steel_kg") or 0.0), 1)
    conc_m3 = round(float(ev.get("concrete_vol_m3") or 0.0), 2)

    # Extract key live dimensions for display
    dim_items: list[tuple[str, str]] = []
    for k, lbl in (
        ("span", "Span L"), ("slL", "Slab Span"), ("cgL", "Diaphragm L"), ("capL", "Cap Length"), ("abL", "Abutment W"),
        ("deckW", "Deck Width"), ("slW", "Slab Width"), ("girderD", "Girder Depth"), ("boxD", "Box Depth"),
        ("slD", "Slab Thk"), ("capD", "Cap Depth"), ("webB", "Web Width"), ("abT", "Stem Thk"), ("ftD", "Footing Thk"),
        ("pcD", "Pile Cap Thk"), ("pierD", "Pier Dia"),
    ):
        if k in params and params[k]:
            dim_items.append((lbl, f"{int(round(float(params[k]))):,} mm"))
    dim_items.append(("Clear Cover", f"{int(round(cover))} mm"))
    if comp_id in ("tbeam_3g", "psci_girder", "psc_box_1cell", "cross_girder"):
        fck_val_2d = float((P or {}).get("fckG") or 35)
    elif comp_id == "solid_slab":
        fck_val_2d = float((P or {}).get("fckD") or (P or {}).get("fckG") or 35)
    else:
        fck_val_2d = float((P or {}).get("fckS") or (P or {}).get("fckG") or 35)
    fck_lbl = f"M{int(round(fck_val_2d))}"
    steel_lbl = str((P or {}).get("rebarGrade") or (P or {}).get("steelGrade") or "Fe500D")
    dim_items.append(("Concrete Grade", fck_lbl))

    # Build live bar summary strings
    bar_callouts: list[dict[str, Any]] = []
    for ly in visible_layers:
        mk = str(ly.get("mark") or ly.get("id") or "B1")
        dia = int(round(float(ly.get("dia") or 16)))
        mode = str(ly.get("mode") or "spacing").lower()
        role = str(ly.get("role") or "main").lower()
        qty = int(round(float(ly.get("endPitchMm") or ly.get("qty") or 150)))
        spec_txt = f"{int(ly.get('legs') or 2)}L-{dia}Ø @ {qty} c/c" if role in ("tie", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie") else (
            f"{qty} Nos × {dia}Ø" if mode == "count" else f"{dia}Ø @ {qty} mm c/c"
        )
        bar_callouts.append({
            "mark": mk,
            "desc": str(ly.get("desc") or ly.get("name") or role),
            "spec": spec_txt,
            "color": str(ly.get("color") or "#ef4444"),
            "dia_mm": dia,
        })

    # Clean White-Background Engineering Sheet SVG (100% live synced with dimensions & bars)
    show_rebar = bool(sheet.get("show_rebar", True))
    stitle = str(sheet.get("sheet_title") or "Paired 2D Sheet")
    srole = str(sheet.get("sheet_role") or "main_rebar_sections")
    sscale = str(sheet.get("scale_hint") or "1:25")
    cname = COMP_DISPLAY_NAMES.get(comp_id, comp_id)

    # Render crisp schematic engineering sheet SVG
    svg_parts: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 640" width="100%" style="background:#ffffff;border:1px solid #cbd5e1;border-radius:8px;font-family:Segoe UI,Arial,sans-serif">',
        '<rect x="12" y="12" width="1096" height="616" fill="#ffffff" stroke="#0f172a" stroke-width="2"/>',
        '<rect x="18" y="18" width="1084" height="604" fill="none" stroke="#334155" stroke-width="0.8"/>',
        # Header banner
        f'<text x="34" y="46" font-size="16" font-weight="800" fill="#0f172a">{_hesc(sheet["sheet_id"])} · {_hesc(stitle)}</text>',
        f'<text x="34" y="65" font-size="11" fill="#475569">Component: {_hesc(cname)} | Scale: {_hesc(sscale)} | Synced Live with 3D Concrete &amp; Rebar | Conc: {conc_m3:.2f} m³ | Steel: {total_kg:,.1f} kg</text>',
        '<line x1="24" y1="74" x2="1096" y2="74" stroke="#cbd5e1" stroke-width="1"/>',
    ]

    # Left-Main Schematic Drawing Frame (Elevation + Cross-Section synchronized to live params & bars)
    svg_parts.append('<rect x="30" y="88" width="670" height="420" fill="#fcfdff" stroke="#94a3b8" stroke-width="1" stroke-dasharray="4 3"/>')
    svg_parts.append(f'<text x="44" y="108" font-size="11" font-weight="700" fill="#0f2b46">{"CONCRETE ELEVATION &amp; SECTION (LIVE 3D DIMENSIONS)" if not show_rebar else "LIVE 3D-SYNCED REBAR ELEVATION &amp; SECTION"}</text>')

    # Concrete outline (Elevation left + Section right)
    svg_parts.append('<rect x="64" y="160" width="380" height="145" fill="#f8fafc" stroke="#0f172a" stroke-width="2.2"/>')
    svg_parts.append('<line x1="54" y1="232" x2="454" y2="232" stroke="#94a3b8" stroke-width="0.9" stroke-dasharray="8 4 2 4"/>')
    # Dimension lines
    span_val_txt = dim_items[0][1] if dim_items else "18,000 mm"
    dep_val_txt = next((v for k, v in dim_items if "Depth" in k or "Thk" in k), "1,500 mm")
    svg_parts.append('<line x1="64" y1="138" x2="444" y2="138" stroke="#0369a1" stroke-width="1.2"/>')
    svg_parts.append(f'<text x="254" y="133" text-anchor="middle" font-size="11" font-weight="700" fill="#0369a1">{_hesc(span_val_txt)}</text>')
    svg_parts.append('<line x1="48" y1="160" x2="48" y2="305" stroke="#0369a1" stroke-width="1.2"/>')
    svg_parts.append(f'<text x="42" y="236" text-anchor="middle" font-size="10" font-weight="700" fill="#0369a1" transform="rotate(-90 42 236)">{_hesc(dep_val_txt)}</text>')

    # Cross-section box
    svg_parts.append('<rect x="505" y="155" width="150" height="155" fill="#f8fafc" stroke="#0f172a" stroke-width="2.2"/>')
    svg_parts.append('<text x="580" y="330" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0f2b46">SECTION A-A (LIVE)</text>')
    svg_parts.append('<text x="254" y="330" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0f2b46">LONGITUDINAL ELEVATION</text>')

    if show_rebar:
        # Draw live color-coded rebar lines matching actual active layers!
        y_slots = [288, 276, 178, 190, 232]
        for idx, bc in enumerate(bar_callouts[:5]):
            col = bc["color"]
            yy = y_slots[idx]
            svg_parts.append(f'<line x1="76" y1="{yy}" x2="432" y2="{yy}" stroke="{_hesc(col)}" stroke-width="2.6"/>')
            # Section dots
            for dx in (524, 548, 572, 596, 620, 638):
                svg_parts.append(f'<circle cx="{dx}" cy="{yy}" r="3.4" fill="{_hesc(col)}"/>')
        # Stirrup vertical ticks in elevation
        st_col = next((bc["color"] for bc in bar_callouts if "L-" in bc["spec"]), "#0284c7")
        for sx in range(86, 426, 22):
            svg_parts.append(f'<line x1="{sx}" y1="170" x2="{sx}" y2="295" stroke="{_hesc(st_col)}" stroke-width="1.1" opacity="0.75"/>')
        svg_parts.append(f'<rect x="516" y="167" width="128" height="131" fill="none" stroke="{_hesc(st_col)}" stroke-width="1.8" rx="4"/>')

    # Live Synced Dimension Strip inside drawing
    dim_y = 360
    svg_parts.append('<text x="44" y="356" font-size="11" font-weight="800" fill="#0f172a">LIVE SYNCED DIMENSIONS (AUTO-UPDATES ON EVERY CHANGE):</text>')
    for idx, (dk, dv) in enumerate(dim_items[:8]):
        col_i = idx % 4
        row_i = idx // 4
        bx = 44 + col_i * 160
        by = dim_y + 10 + row_i * 42
        svg_parts.append(f'<rect x="{bx}" y="{by}" width="150" height="34" rx="5" fill="#f1f5f9" stroke="#cbd5e1"/>')
        svg_parts.append(f'<text x="{bx + 8}" y="{by + 13}" font-size="9.5" fill="#475569">{_hesc(dk)}</text>')
        svg_parts.append(f'<text x="{bx + 8}" y="{by + 28}" font-size="11.5" font-weight="800" fill="#0f172a">{_hesc(dv)}</text>')

    # Attached Reference Template Indicator
    if sheet.get("source_file_name"):
        svg_parts.append(f'<rect x="44" y="464" width="642" height="30" rx="5" fill="#ecfdf5" stroke="#10b981"/>')
        svg_parts.append(f'<text x="56" y="483" font-size="11" font-weight="700" fill="#065f46">✓ Attached 2D Template Blueprint: {_hesc(sheet["source_file_name"])} (Parametric Live-Sync Active)</text>')
    else:
        svg_parts.append('<rect x="44" y="464" width="642" height="30" rx="5" fill="#eff6ff" stroke="#93c5fd"/>')
        svg_parts.append('<text x="56" y="483" font-size="11" font-weight="700" fill="#1e40af">ℹ Built-in Parametric 2D Sheet (Attach custom .DXF / .LSP / .JSON anytime via Manage Bundle)</text>')

    # Right Side: Live Bar Callouts & Synced IS:2502 BBS Table
    svg_parts.append('<rect x="714" y="88" width="376" height="420" fill="#ffffff" stroke="#0f172a" stroke-width="1.2"/>')
    svg_parts.append('<rect x="714" y="88" width="376" height="28" fill="#0f2b46"/>')
    svg_parts.append('<text x="726" y="106" font-size="11.5" font-weight="800" fill="#ffffff">LIVE SYNCED BAR SCHEDULE (1:1 WITH 3D MODEL)</text>')
    cy = 134
    for bc in bar_callouts[:11]:
        svg_parts.append(f'<circle cx="728" cy="{cy - 4}" r="5" fill="{_hesc(bc["color"])}"/>')
        svg_parts.append(f'<text x="740" y="{cy}" font-size="11" font-weight="800" fill="#0f172a">{_hesc(bc["mark"])}</text>')
        svg_parts.append(f'<text x="782" y="{cy}" font-size="10.5" fill="#334155">{_hesc(bc["desc"][:24])}</text>')
        svg_parts.append(f'<text x="1080" y="{cy}" text-anchor="end" font-size="11" font-weight="700" fill="#0f2b46">{_hesc(bc["spec"])}</text>')
        svg_parts.append(f'<line x1="722" y1="{cy + 7}" x2="1082" y2="{cy + 7}" stroke="#e2e8f0" stroke-width="0.8"/>')
        cy += 29

    # Bottom Title Block (Consultancy Lane: Aaklan Infra Consultancy)
    svg_parts.append('<rect x="30" y="520" width="1060" height="88" fill="#f8fafc" stroke="#0f172a" stroke-width="1.5"/>')
    svg_parts.append('<line x1="714" y1="520" x2="714" y2="608" stroke="#0f172a" stroke-width="1.2"/>')
    svg_parts.append(f'<text x="44" y="544" font-size="11" font-weight="700" fill="#334155">NOTES: All dimensions in mm. Concrete {_hesc(fck_lbl)}, Steel {_hesc(steel_lbl)}, Clear Cover {int(round(cover))} mm per IRC:112-2020.</text>')
    svg_parts.append(f'<text x="44" y="564" font-size="10.5" fill="#475569">Paired Bundle: {_hesc(b["bundle_name"])} ({_hesc(bundle_id)}) | Role: {_hesc(srole)}</text>')
    svg_parts.append(f'<text x="44" y="584" font-size="10.5" fill="#0f766e" font-weight="700">✓ Single Source of Truth: Auto-Synced on Every Concrete &amp; Steel Decision Change</text>')
    svg_parts.append('<text x="728" y="546" font-size="13" font-weight="900" fill="#0f2b46">AAKLAN INFRA CONSULTANCY</text>')
    svg_parts.append(f'<text x="728" y="566" font-size="11" font-weight="700" fill="#1e293b">SHEET: {_hesc(sheet["sheet_id"])} · {_hesc(cname.upper())}</text>')
    svg_parts.append(f'<text x="728" y="588" font-size="10.5" fill="#475569">Scale: {_hesc(sscale)} | Total Steel: {total_kg:,.1f} kg | Conc: {conc_m3:.2f} m³</text>')
    svg_parts.append('</svg>')

    return {
        "ok": True,
        "native_engine": False,
        "coming_soon": True,
        "shape_compatibility": shape_compat,
        "bundle_id": bundle_id,
        "component_id": comp_id,
        "sheet": {k: v for k, v in sheet.items() if k != "source_file_text"},
        "live_dimensions": dict(dim_items),
        "live_bar_callouts": bar_callouts,
        "total_steel_kg": total_kg,
        "concrete_vol_m3": conc_m3,
        "bbs_rows": bbs_rows,
        "svg": "".join(svg_parts),
    }


# =============================================================================
# K-214: UNIFIED 124/124 2D <-> 3D REBAR CAGE API (SINGLE SOURCE OF TRUTH FOR WEBGL 3D!)
# =============================================================================
def get_component_native_3d_rebar_cage(
    comp_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    active_template_id: str | None = None,
    shape_cfg: dict[str, Any] | None = None,
    variant: str | None = None,
    include_footing: bool = True,
    include_crash_barrier: bool = True,
    geometry_3d: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return exact 100% 2D-matched 3D rebar cage polylines (in Studio canonical mm) for shape-compatible PSC components.

    Zero Python <-> JS geometry drift: Rebar Studio 3D and Full-Bridge 3D Viewer render the exact same 124/124
    bar marks that appear in the 2D AutoCAD R2018 sheets & 3D BIM DXFs!
    """
    cid = str(comp_id or "").strip()
    if isinstance(app_P, dict) and isinstance(app_P.get("spans"), (list, tuple)):
        _sp_raw = list(app_P["spans"])
        app_P = dict(app_P)
        app_P["spans"] = max(1, len(_sp_raw))
        if "total" not in app_P and _sp_raw and all(isinstance(v, (int, float)) for v in _sp_raw):
            app_P["total"] = float(sum(_sp_raw))
    shape_compat = check_component_shape_2d_compatibility(
        cid,
        P=app_P,
        active_template_id=active_template_id,
        shape_cfg=shape_cfg,
    )
    if not shape_compat.get("supported"):
        return {
            "ok": True,
            "native_3d_cage": False,
            "component_id": cid,
            "shape_compatibility": shape_compat,
            "marks": [],
            "mark_count": 0,
            "studio_groups": [],
        }

    if cid == "composite_steel_girder":
        ov = _merge_composite_steel_live_overrides(live_params, live_layers, live_cover, overrides)
        spec = build_composite_steel_spec(app_P=app_P, app_res=app_res, overrides=ov)
        cage = build_composite_steel_3d_rebar_cage(spec)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "shape_compatibility": shape_compat,
            "marks": cage["marks_present"],
            "mark_count": int(cage["total_marks"]),
            "rebar_marks_count": int(cage["rebar_marks_count"]),
            "total_groups": len(cage["studio_groups"]),
            "protrusions": int(cage["protrusions"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "L_slab": float(spec["L_slab"]),
                "L_steel": float(spec["L_steel"]),
                "D_steel": float(spec["D_steel"]),
                "deck_t": float(spec["deck_t"]),
                "D_total": float(spec["D_total"]),
                "deck_w": float(spec["deck_w"]),
                "cb_w": float(spec["cb_w"]),
                "bf_top": float(spec["bf_top"]),
                "tf_top": float(spec["tf_top"]),
                "bf_bot": float(spec["bf_bot"]),
                "tf_bot": float(spec["tf_bot"]),
                "tw": float(spec["tw"]),
                "brg_to_exp": float(spec["brg_to_exp"]),
                "exp_gap": float(spec["exp_gap"]),
                "end_xg_D": float(spec["end_xg_D"]),
                "n_kframes": int(spec["n_kframes"]),
                "stud_h": float(spec["stud_h"]),
                "n_girders": int(spec["n_girders"]),
                "girder_spacing": float(spec["girder_spacing"]),
                "girder_xs": [float(x) for x in spec["girder_xs"]],
            },
        }

    if cid == "tbeam_3g":
        ov = _merge_tbeam_live_overrides(live_params, live_layers, live_cover, overrides)
        spec = build_tbeam_spec(app_P=app_P, app_res=app_res, overrides=ov)
        cage = build_tbeam_3d_rebar_cage(spec)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "shape_compatibility": shape_compat,
            "marks": cage["marks_present"],
            "mark_count": int(cage["total_marks"]),
            "total_groups": len(cage["studio_groups"]),
            "protrusions": int(cage["protrusions"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "L_girder": float(spec["L_girder"]),
                "L_end_solid": float(spec["L_end_solid"]),
                "L_taper": float(spec["L_taper"]),
                "a_brg": float(spec["a_brg"]),
                "D_girder": float(spec["D_girder"]),
                "D_total": float(spec["D_total"]),
                "deck_t": float(spec["deck_t"]),
                "deck_w": float(spec["deck_w"]),
                "cb_w": float(spec["cb_w"]),
                "bf_top": float(spec["bf_top"]),
                "bw_mid": float(spec["bw_mid"]),
                "bw_bulb": float(spec["bw_bulb"]),
                "h_bulb_vert": float(spec["h_bulb_vert"]),
                "h_bulb_splay": float(spec["h_bulb_splay"]),
                "t_top_avg": float(spec["t_top_avg"]),
                "h_top_haunch": float(spec["h_top_haunch"]),
                "h_top_haunch_end": float(spec["h_top_haunch_end"]),
                "n_girders": int(spec["n_girders"]),
                "girder_spacing": float(spec["girder_spacing"]),
                "girder_xs": [float(x) for x in spec["girder_xs"]],
            },
        }

    if cid == "elastomeric_bearing":
        ov = dict(live_params or {})
        if isinstance(overrides, dict):
            ov.update(overrides)
        spec = build_elastomeric_bearing_spec(app_P=app_P, app_res=app_res, overrides=ov)
        cage = build_elastomeric_pedestal_3d_rebar_cage(spec)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "shape_compatibility": shape_compat,
            "marks": cage["marks_present"],
            "mark_count": int(cage["total_marks"]),
            "total_groups": len(cage["studio_groups"]),
            "protrusions": int(cage["protrusions"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "B_brg": float(spec["B_brg"]),
                "L_brg": float(spec["L_brg"]),
                "H_brg": float(spec["H_brg"]),
                "ped_B": float(spec["ped_B"]),
                "ped_L": float(spec["ped_L"]),
                "ped_H": float(spec["ped_H"]),
            },
        }

    _n_spans_cage = _safe_n_spans(app_P, geometry_3d)
    _use_abut_pile_cap = (
        cid == "pile_cap"
        and _is_pile_foundation_P(app_P, "foundAbut", app_res, geometry_3d)
        and (_n_spans_cage <= 1 or not _is_pile_foundation_P(app_P, "foundPier", app_res, geometry_3d))
    )
    if cid == "pile_abutment" or _use_abut_pile_cap or (cid == "abutment" and _resolve_abutment_engine_for_P(app_P, app_res, geometry_3d, shape_cfg) == "pile_abutment"):
        ov = dict(live_params or {})
        if isinstance(overrides, dict):
            ov.update(overrides)
        if isinstance(shape_cfg, dict) and "component_shapes" not in ov:
            ov["component_shapes"] = shape_cfg
        if isinstance(geometry_3d, dict) and "geometry_3d" not in ov:
            ov["geometry_3d"] = geometry_3d
        spec = build_pile_abutment_spec(
            app_P=app_P, app_res=app_res, overrides=ov,
            live_layers=live_layers, live_cover=live_cover,
        )
        cage = build_pile_abutment_3d_rebar_cage(spec)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "abutment_engine": "AB-02+PF-01",
            "shape_compatibility": shape_compat,
            "marks": cage["marks_present"],
            "mark_count": int(cage["total_marks"]),
            "total_groups": len(cage["studio_groups"]),
            "protrusions": int(cage["protrusions"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "L_pcap_LL": float(spec["L_pcap_LL"]),
                "W_pcap_TT": float(spec["W_pcap_TT"]),
                "D_pcap": float(spec["D_pcap"]),
                "D_pile": float(spec["D_pile"]),
                "S_pile": float(spec["S_pile"]),
                "e_pile": float(spec["e_pile"]),
                "N_px": int(spec["N_px"]),
                "N_py": int(spec["N_py"]),
                "L_pile_vis": float(min(4500.0, float(spec["L_pile"]))),
                "n_piles": int(spec["n_piles"]),
                "T_stem": float(spec["T_stem"]),
                "H_stem": float(spec["H_stem"]),
                "W_abut": float(spec["W_abut"]),
                "W_cap": float(spec["W_cap"]),
                "H_cap": float(spec["H_cap"]),
                "H_cap_bevel": float(spec["H_cap_bevel"]),
                "H_cap_vert": float(spec["H_cap_vert"]),
                "T_dirt": float(spec["T_dirt"]),
                "H_dirt": float(spec["H_dirt"]),
                "T_ret": float(spec["T_ret"]),
                "L_ret": float(spec["L_ret"]),
                "corbel_proj": float(spec["corbel_proj"]),
                "corbel_h": float(spec["corbel_h"]),
            },
        }

    if cid in ("pile_pier", "pier_rect", "pier_circ", "pier_cap", "pile_cap"):
        ov = dict(live_params or {})
        if isinstance(overrides, dict):
            ov.update(overrides)
        if isinstance(shape_cfg, dict) and "component_shapes" not in ov:
            ov["component_shapes"] = shape_cfg
        if isinstance(geometry_3d, dict) and "geometry_3d" not in ov:
            ov["geometry_3d"] = geometry_3d
        if live_layers is not None and "layers" not in ov:
            ov["layers"] = copy.deepcopy(live_layers)
        if live_cover is not None and "cover_mm" not in ov:
            ov["cover_mm"] = float(live_cover)
        spec = _call_with_supported_rebar_kwargs(
            build_pile_pier_spec, app_P=app_P, app_res=app_res, overrides=ov,
            live_layers=live_layers, live_cover=live_cover,
        )
        cage = build_pile_pier_3d_rebar_cage(spec)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "pier_engine": "PR-01+PF-02",
            "shape_compatibility": shape_compat,
            "marks": cage["marks_present"],
            "mark_count": int(cage["total_marks"]),
            "total_groups": len(cage["studio_groups"]),
            "protrusions": int(cage["protrusions"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "pier_type": str(spec.get("pier_type") or "wall"),
                "found_pier": str(spec.get("found_pier") or "pile"),
                "pier_wall_cutwater": str(spec.get("pier_wall_cutwater") or "semicircular"),
                "L_pcap_LL": float(spec["L_pcap_LL"]),
                "W_pcap_TT": float(spec["W_pcap_TT"]),
                "D_pcap": float(spec["D_pcap"]),
                "D_pile": float(spec["D_pile"]),
                "S_pile": float(spec["S_pile"]),
                "e_pile": float(spec["e_pile"]),
                "N_px": int(spec["N_px"]),
                "N_py": int(spec["N_py"]),
                "L_pile_vis": float(min(4500.0, float(spec["L_pile"]))),
                "n_piles": int(spec["n_piles"]),
                "T_pier": float(spec["T_pier"]),
                "R_cw": float(spec["R_cw"]),
                "L_pier_straight": float(spec["L_pier_straight"]),
                "W_pier_tot": float(spec["W_pier_tot"]),
                "H_pier": float(spec["H_pier"]),
                "W_piercap_LL": float(spec["W_piercap_LL"]),
                "H_piercap": float(spec["H_piercap"]),
                "H_piercap_bevel": float(spec["H_piercap_bevel"]),
                "H_piercap_vert": float(spec["H_piercap_vert"]),
                "ped_L_LL": float(spec["ped_L_LL"]),
                "ped_W_TT": float(spec["ped_W_TT"]),
                "ped_H": float(spec["ped_H"]),
                "n_girders": int(spec["n_girders"]),
                "girder_spacing": float(spec["girder_spacing"]),
            },
        }

    if cid == "psci_girder":
        ov = _merge_psc_live_overrides(live_params, live_layers, live_cover, overrides)
        spec = build_psc_lgirder_spec(app_P=app_P, app_res=app_res, overrides=ov)
        cage = build_lgirder_3d_rebar_cage(spec)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "shape_compatibility": shape_compat,
            "marks": cage["marks_present"],
            "mark_count": len([m for m in cage["marks_present"] if m != "PT1"]),
            "total_groups": len(cage["studio_groups"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "L": float(spec.get("L_total") or cage["bounds_mm"]["L"]),
                "L_end_solid": float(spec.get("L_end_solid") or 2300.0),
                "L_taper": float(spec.get("L_taper") or 2000.0),
                "D": float(spec.get("D") or 2800.0),
                "deck_t": float(spec.get("deck_t") or 220.0),
                "deck_proj": float(spec.get("deck_proj") or 160.0),
                "bf_top": float(spec.get("bf_top") or 1000.0),
                "bw_end": float(spec.get("bw_end") or 900.0),
                "bw_mid": float(spec.get("bw_mid") or 300.0),
                "tf_edge": float(spec.get("tf_edge") or 150.0),
                "tf_haunch": float(spec.get("tf_haunch") or 150.0),
                "tb_edge": float(spec.get("tb_edge") or 250.0),
                "tb_haunch": float(spec.get("tb_haunch") or 300.0),
                "n_girders": int(spec.get("n_girders") or 3),
                "deck_w": float(spec.get("deck_w") or 8400.0),
                "girder_spacing": float(spec.get("girder_spacing") or 3000.0),
                "girder_xs": [float(x) for x in (spec.get("girder_xs") or [-3000.0, 0.0, 3000.0])],
            },
        }

    if cid == "cross_girder":
        ov = _merge_cross_girder_live_overrides(live_params, live_layers, live_cover, overrides)
        spec = build_psc_cross_girder_spec(app_P=app_P, app_res=app_res, overrides=ov)
        tid_u = str(active_template_id or "").upper()
        eff_var = str(variant or ("int" if ("CG-03" in tid_u or "INT" in tid_u) else "end")).lower()
        cage = build_cross_girder_3d_rebar_cage(spec, variant=eff_var)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "variant": eff_var,
            "shape_compatibility": shape_compat,
            "marks": [g["mark"] for g in cage["studio_groups"]],
            "all_2d_marks": cage["marks_present"],
            "mark_count": len(cage["studio_groups"]),
            "total_groups": len(cage["studio_groups"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "deck_w": float(spec["deck_w"]),
                "D": float(spec["D"]),
                "deck_t": float(spec["deck_t"]),
                "end_xg_w": float(spec["end_xg_w"]),
                "int_xg_w": float(spec["int_xg_w"]),
                "clr_end": float(spec.get("xg_end_bot_clr") or 250.0),
                "clr_int": float(spec.get("xg_int_bot_clr") or 250.0),
                "H_end": float(spec["D"]) + float(spec["deck_t"]) - float(spec.get("xg_end_bot_clr") or 250.0),
                "H_int": float(spec["D"]) + float(spec["deck_t"]) - float(spec.get("xg_int_bot_clr") or 250.0),
            },
        }

    if cid == "solid_slab":
        ov = _merge_deck_slab_live_overrides(live_params, live_layers, live_cover, overrides)
        spec = build_psc_deck_slab_spec(app_P=app_P, app_res=app_res, overrides=ov)
        cage = build_deck_slab_3d_rebar_cage(spec, include_crash_barrier=include_crash_barrier)
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "shape_compatibility": shape_compat,
            "marks": cage["marks"],
            "mark_count": int(cage["mark_count"]),
            "total_groups": len(cage["studio_groups"]),
            "studio_groups": cage["studio_groups"],
            "concrete_dims_mm": {
                "L_slab": float(spec["L_slab"]),
                "deck_w": float(spec["deck_w"]),
                "deck_t": float(spec["deck_t"]),
                "cb_w": float(spec["cb_w"]),
                "lip_overhang": float(spec["lip_overhang"]),
                "lip_depth": float(spec["lip_depth"]),
                "camber_pct": float(spec["camber_pct"]),
            },
        }

    if cid == "abutment":
        ov = _merge_abutment_live_overrides(live_params, live_layers, live_cover, overrides)
        if isinstance(shape_cfg, dict) and "component_shapes" not in ov:
            ov["component_shapes"] = shape_cfg
        if isinstance(geometry_3d, dict) and "geometry_3d" not in ov:
            ov["geometry_3d"] = geometry_3d
        spec = build_psc_abutment_spec(app_P=app_P, app_res=app_res, overrides=ov)
        cage = build_abutment_3d_rebar_cage(spec)
        s_groups = cage["studio_groups"]
        if not include_footing:
            s_groups = [g for g in s_groups if g["mark"] not in _FOOTING_MARKS]
        return {
            "ok": True,
            "native_3d_cage": True,
            "component_id": cid,
            "shape_compatibility": shape_compat,
            "marks": [g["mark"] for g in s_groups],
            "mark_count": len(s_groups),
            "total_groups": len(s_groups),
            "studio_groups": s_groups,
            "concrete_dims_mm": {
                "deck_w": float(spec["deck_w"]),
                "ab_t": float(spec["ab_t"]),
                "H_shaft_clr": float(spec["H_shaft_clr"]),
                "cap_d": float(spec["cap_d"]),
                "cap_w": float(spec["cap_w"]),
                "cap_front_proj": float(spec["cap_front_proj"]),
                "cap_back_proj": float(spec["cap_back_proj"]),
                "dw_t": float(spec["dw_t"]),
                "H_dw": float(spec["H_dw"]),
                "L_toe": float(spec["L_toe"]),
                "L_heel": float(spec["L_heel"]),
                "L_ftg": float(spec["L_ftg"]),
                "ftg_d_edge": float(spec["ftg_d_edge"]),
                "ftg_d_max": float(spec["ftg_d_max"]),
                "ret_t_top": float(spec["ret_t_top"]),
                "ret_t_bot": float(spec["ret_t_bot"]),
            },
        }

    return {
        "ok": True,
        "native_3d_cage": False,
        "component_id": cid,
        "shape_compatibility": shape_compat,
        "marks": [],
        "mark_count": 0,
        "studio_groups": [],
    }


def _safe_n_spans(
    app_P: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
) -> int:
    """Safely extract span count whether `spans` is an int, list, or derived from `geometry_3d`."""
    p = app_P if isinstance(app_P, dict) else {}
    g = geometry_3d if isinstance(geometry_3d, dict) else {}
    for raw in (p.get("spans"), p.get("num_spans"), p.get("nSpans"), g.get("num_spans"), g.get("spans")):
        if isinstance(raw, (list, tuple)) and len(raw) > 0:
            return max(1, len(raw))
        if raw is not None and not isinstance(raw, (bool, dict, list, tuple)):
            try:
                val = int(round(float(raw)))
                if val >= 1:
                    return val
            except Exception:
                pass
    return 1


def get_psc_complete_bridge_3d_rebar_cages(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    shape_cfg: dict[str, Any] | None = None,
    active_template_ids: dict[str, str] | None = None,
    geometry_3d: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Single round-trip batch builder returning ALL 2D-matched 3D rebar cages for BOTH PSC I-Girder AND RCC T-Girder bridges (incl. shared Pile Abutment AB-02 & Pile Wall Pier PR-01!)."""
    tids = active_template_ids if isinstance(active_template_ids, dict) else {}
    bt = str((app_P or {}).get("type") or (app_P or {}).get("bridgeType") or "psci").strip().lower()
    n_spans = _safe_n_spans(app_P, geometry_3d)
    if isinstance(app_P, dict) and isinstance(app_P.get("spans"), (list, tuple)):
        _sp_raw = list(app_P["spans"])
        app_P = dict(app_P)
        app_P["spans"] = n_spans
        if "total" not in app_P and _sp_raw and all(isinstance(v, (int, float)) for v in _sp_raw):
            app_P["total"] = float(sum(_sp_raw))
    use_pile_ab = _resolve_abutment_engine_for_P(app_P, app_res, geometry_3d, shape_cfg) == "pile_abutment"
    use_pile_pier = _is_pile_foundation_P(app_P, "foundPier", app_res, geometry_3d)

    if bt in ("splate", "sbox", "composite"):
        csg = get_component_native_3d_rebar_cage(
            "composite_steel_girder", app_P=app_P, app_res=app_res, shape_cfg=shape_cfg, geometry_3d=geometry_3d,
        )
        ab_tid_s = tids.get("abutment") or ("AB-02" if use_pile_ab else "AB-01")
        ab_s = get_component_native_3d_rebar_cage(
            "abutment", app_P=app_P, app_res=app_res,
            active_template_id=ab_tid_s, shape_cfg=shape_cfg, include_footing=True, geometry_3d=geometry_3d,
        )
        comps_s: dict[str, Any] = {"composite_steel_girder": csg, "abutment": ab_s}
        if n_spans > 1 and use_pile_pier:
            comps_s["pile_pier"] = get_component_native_3d_rebar_cage(
                "pile_pier", app_P=app_P, app_res=app_res,
                active_template_id=tids.get("pier_rect") or "PR-01", shape_cfg=shape_cfg, geometry_3d=geometry_3d,
            )
        total_marks_s = sum(int(c.get("mark_count") or 0) for c in comps_s.values())
        return {
            "ok": True,
            "bridge_type": bt,
            "total_2d_marks_in_3d": total_marks_s,
            "components": comps_s,
        }

    if bt == "tbeam":
        tb = get_component_native_3d_rebar_cage(
            "tbeam_3g", app_P=app_P, app_res=app_res,
            active_template_id=tids.get("tbeam_3g") or "TB-01", shape_cfg=shape_cfg, geometry_3d=geometry_3d,
        )
        eb = get_component_native_3d_rebar_cage(
            "elastomeric_bearing", app_P=app_P, app_res=app_res, shape_cfg=shape_cfg, geometry_3d=geometry_3d,
        )
        ab_tid = tids.get("abutment") or ("AB-02" if use_pile_ab else "AB-01")
        ab = get_component_native_3d_rebar_cage(
            "abutment", app_P=app_P, app_res=app_res,
            active_template_id=ab_tid, shape_cfg=shape_cfg, include_footing=True, geometry_3d=geometry_3d,
        )
        comps: dict[str, Any] = {"tbeam_3g": tb, "elastomeric_bearing": eb, "abutment": ab}
        if n_spans > 1 and use_pile_pier:
            comps["pile_pier"] = get_component_native_3d_rebar_cage(
                "pile_pier", app_P=app_P, app_res=app_res,
                active_template_id=tids.get("pier_rect") or "PR-01", shape_cfg=shape_cfg, geometry_3d=geometry_3d,
            )
        total_marks = sum(int(c.get("mark_count") or 0) for c in comps.values())
        return {
            "ok": True,
            "bridge_type": "tbeam",
            "total_2d_marks_in_3d": total_marks,
            "components": comps,
        }

    lg = get_component_native_3d_rebar_cage(
        "psci_girder", app_P=app_P, app_res=app_res,
        active_template_id=tids.get("psci_girder"), shape_cfg=shape_cfg, geometry_3d=geometry_3d,
    )
    xg_end = get_component_native_3d_rebar_cage(
        "cross_girder", app_P=app_P, app_res=app_res,
        active_template_id=tids.get("cross_girder") or "CG-01", shape_cfg=shape_cfg, variant="end", geometry_3d=geometry_3d,
    )
    xg_int = get_component_native_3d_rebar_cage(
        "cross_girder", app_P=app_P, app_res=app_res,
        active_template_id=tids.get("cross_girder_int") or "CG-03", shape_cfg=shape_cfg, variant="int", geometry_3d=geometry_3d,
    )
    ds = get_component_native_3d_rebar_cage(
        "solid_slab", app_P=app_P, app_res=app_res,
        active_template_id=tids.get("solid_slab") or "SL-06", shape_cfg=shape_cfg, include_crash_barrier=True, geometry_3d=geometry_3d,
    )
    ab_tid_psc = tids.get("abutment") or ("AB-02" if use_pile_ab else "AB-01")
    ab = get_component_native_3d_rebar_cage(
        "abutment", app_P=app_P, app_res=app_res,
        active_template_id=ab_tid_psc, shape_cfg=shape_cfg, include_footing=True, geometry_3d=geometry_3d,
    )
    comps_psc: dict[str, Any] = {
        "psci_girder": lg,
        "cross_girder_end": xg_end,
        "cross_girder_int": xg_int,
        "solid_slab": ds,
        "abutment": ab,
    }
    if n_spans > 1 and use_pile_pier:
        pr_psc = get_component_native_3d_rebar_cage(
            "pile_pier", app_P=app_P, app_res=app_res,
            active_template_id=tids.get("pier_rect") or "PR-01", shape_cfg=shape_cfg, geometry_3d=geometry_3d,
        )
        if pr_psc.get("native_3d_cage"):
            comps_psc["pile_pier"] = pr_psc
    total_2d_marks = sum(int(c.get("mark_count") or 0) for c in comps_psc.values())
    return {
        "ok": True,
        "bridge_type": "psci",
        "total_2d_marks_in_3d": total_2d_marks,
        "components": comps_psc,
    }
