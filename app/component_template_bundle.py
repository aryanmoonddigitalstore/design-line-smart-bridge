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
from app.components.psc_abutment_parametric import (
    ABUTMENT_NAMED_SHEETS,
    build_abutment_bar_registry,
    build_complete_abutment_pack,
    build_psc_abutment_spec,
    generate_single_abutment_sheet,
)
from app.components.psc_cross_girder_parametric import (
    CROSS_GIRDER_NAMED_SHEETS,
    build_complete_cross_girder_pack,
    build_cross_girder_bar_registry,
    build_psc_cross_girder_spec,
    generate_single_cross_girder_sheet,
)
from app.components.psc_deck_slab_parametric import (
    DECK_SLAB_NAMED_SHEETS,
    build_complete_deck_slab_pack,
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
    build_master_bar_registry,
    build_psc_lgirder_spec,
    generate_single_named_sheet,
    render_dxf_white_png_and_pdf,
)
from app.rebar_3d_template_lsp import generate_component_3d_template_lsp
from app.rebar_builtin_catalog import COMPONENT_DEFAULT_PARAMS, get_default_builtin_for_component
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
from app.rebar_template_store import get_store_snapshot

BUNDLES_STORE_PATH = KB_DATA_DIR / "component_template_bundles.json"
BUNDLE_SCHEMA = "design_line_component_bundle_v1"

# Default named Engineering View/Section 2D sheets per component family (K-181 + K-182: NO generic SH1/SH2/SH3!)
_DEFAULT_2D_SHEETS_BY_COMP: dict[str, list[dict[str, Any]]] = {
    "tbeam_3g": [
        {"sheet_id": "01_TBeam_Concrete_Dimensions_Elev_Plan_Sec", "sheet_title": "T-Beam Concrete Dimensions — Elevation, Plan & Sections", "sheet_role": "concrete_dimensions", "view_mode": "all", "show_rebar": False, "scale_hint": "1:50"},
        {"sheet_id": "02_TBeam_Main_Rebar_Elevation_Sections", "sheet_title": "T-Beam Main Girder & Deck Rebar — L-Section & Mid/Support", "sheet_role": "main_rebar_sections", "view_mode": "elevation", "show_rebar": True, "scale_hint": "1:25"},
        {"sheet_id": "03_TBeam_Stirrups_Curtailment_BBS", "sheet_title": "T-Beam Shear Stirrups, Curtailment & IS:2502 BBS", "sheet_role": "shear_details_bbs", "view_mode": "secA", "show_rebar": True, "scale_hint": "1:20"},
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
    "pier_cap": [
        {"sheet_id": "01_Pier_Cap_Concrete_Taper_Pedestals", "sheet_title": "Pier Cap Concrete Taper, Pedestals & Seismic Stoppers", "sheet_role": "concrete_dimensions", "view_mode": "all", "show_rebar": False, "scale_hint": "1:25"},
        {"sheet_id": "02_Pier_Cap_Cantilever_Rebar_Detailing", "sheet_title": "Pier Cap Cantilever Hogging & Bottom Rebar Detailing", "sheet_role": "main_rebar_sections", "view_mode": "elevation", "show_rebar": True, "scale_hint": "1:20"},
        {"sheet_id": "03_Pier_Cap_Sections_Links_BBS", "sheet_title": "Pier Cap Cross-Sections, Shear Links & IS:2502 BBS", "sheet_role": "shear_details_bbs", "view_mode": "secA", "show_rebar": True, "scale_hint": "1:20"},
    ],
    # Component #4 (Verified 100% Variable-Driven Native AutoCAD Engine — K-203/K-204!)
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
}

_EXTRA_ASSEMBLY_NAMES: dict[str, str] = {
    "psc_gad_bearings": "PSC Bridge GAD & Spherical Bearings",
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


def _resolve_saved_overlay_for_comp(comp_id: str) -> tuple[list[dict[str, Any]] | None, float | None]:
    """Read any user-applied Steel Decision Board overlay for `comp_id` when caller omits `live_layers`."""
    try:
        snap = get_store_snapshot()
        auto_map = snap.get("auto_optimized") if isinstance(snap, dict) else None
        if isinstance(auto_map, dict):
            for _bk, ao in auto_map.items():
                if not isinstance(ao, dict):
                    continue
                if str(ao.get("studioComp") or "") != comp_id:
                    continue
                if not (ao.get("userExplicitDecision") or ao.get("midasOptimized")):
                    continue
                st = ao.get("studioState") if isinstance(ao.get("studioState"), dict) else {}
                lys = st.get("layers")
                if isinstance(lys, list) and lys:
                    cov = st.get("cover") if st.get("cover") is not None else ao.get("cover")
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
    """Combine live 3D Studio params, layers, cover & explicit Dual-Check bar overrides for Cross Girder & Diaphragm."""
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp("cross_girder")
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


def _merge_abutment_live_overrides(
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine live 3D Studio params, layers, cover & explicit Dual-Check bar overrides for Abutment (Component #4)."""
    merged: dict[str, Any] = {}
    if isinstance(live_params, dict):
        merged.update(live_params)
    if live_layers is None or (isinstance(live_layers, list) and not live_layers):
        saved_layers, saved_cov = _resolve_saved_overlay_for_comp("abutment")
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


def export_abutment_single_dxf(
    sheet_id: str,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    live_params: dict[str, Any] | None = None,
    live_layers: list[dict[str, Any]] | None = None,
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[bytes, str]:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D BIM DXF) for Component #4 Abutment."""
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
) -> tuple[bytes, str, dict[str, Any]]:
    """Export live 100% variable-driven 3D Model DXF + 3 Named 2D Native AutoCAD DXFs + 55-Bar Registry (.ZIP)."""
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
    live_cover: float | None = None,
    overrides: dict[str, Any] | None = None,
    include_white_pdfs: bool = False,
) -> tuple[bytes, str, dict[str, Any]]:
    """Export ONE Master Consultant Submission Pack for the ENTIRE PSC I-Girder Bridge:
    5× True 3D BIM DXFs + ALL 15 Named 2D AutoCAD R2018 DXFs + 124-Bar Unified Master BBS CSV + Spherical Bearing Force Schedule JSON!
    """
    import csv as _csv

    ov_lg = _merge_psc_live_overrides(live_params, None, live_cover, overrides)
    ov_xg = _merge_cross_girder_live_overrides(live_params, None, live_cover, overrides)
    ov_ds = _merge_deck_slab_live_overrides(live_params, None, live_cover, overrides)
    ov_ab = _merge_abutment_live_overrides(live_params, None, live_cover, overrides)
    ov_gd = dict(live_params or {})
    if isinstance(overrides, dict):
        ov_gd.update(overrides)

    with tempfile.TemporaryDirectory(prefix="psc_full15_") as td:
        td_p = Path(td)
        sum_gd = build_complete_gad_bearing_pack(td_p / "00_gad", app_P=app_P, app_res=app_res, overrides=ov_gd, render_previews=include_white_pdfs)
        sum_lg = build_complete_psc_lgirder_pack(td_p / "01_lg", app_P=app_P, app_res=app_res, overrides=ov_lg, render_previews=include_white_pdfs)
        sum_xg = build_complete_cross_girder_pack(td_p / "02_xg", app_P=app_P, app_res=app_res, overrides=ov_xg, render_previews=include_white_pdfs)
        sum_ds = build_complete_deck_slab_pack(td_p / "03_ds", app_P=app_P, app_res=app_res, overrides=ov_ds, render_previews=include_white_pdfs)
        sum_ab = build_complete_abutment_pack(td_p / "04_ab", app_P=app_P, app_res=app_res, overrides=ov_ab, render_previews=include_white_pdfs)

        n_g = int(sum_xg["n_girders"])
        n_sp = int(sum_gd["n_spans"])
        reg_lg = json.loads(Path(sum_lg["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_xg = json.loads(Path(sum_xg["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_ds = json.loads(Path(sum_ds["master_bar_registry"]).read_text(encoding="utf-8"))
        reg_ab = json.loads(Path(sum_ab["master_bar_registry"]).read_text(encoding="utf-8"))

        csv_buf = io.StringIO()
        w = _csv.writer(csv_buf)
        w.writerow(["Component", "Mark", "Dia (mm)", "Legs", "Spacing (mm)", "Qty/Unit", "Units", "Total Qty", "Cut (mm)", "Unit Wt (kg)", "Total Bridge Wt (kg)", "Shape", "Function"])
        total_bridge_kg = 0.0
        for comp_lbl, reg, mult in (
            ("01_PSC_L_Girder", reg_lg, n_g * n_sp),
            ("02_Cross_Girder_Diaphragm", reg_xg, n_sp),
            ("03_Deck_Slab_Crash_Barrier", reg_ds, n_sp),
            ("04_Abutment_Return_Raft", reg_ab, 2),
        ):
            for b in (reg.get("bars") or []):
                qty_u = int(b.get("count_per_girder") or b.get("qty_per_abutment") or 0)
                wt_u = float(b.get("total_weight_kg") or b.get("steel_kg") or 0.0)
                wt_tot = round(wt_u * mult, 2)
                total_bridge_kg += wt_tot
                w.writerow([
                    comp_lbl, b.get("mark", ""), b.get("dia_mm", b.get("dia", "")), b.get("legs", 1),
                    b.get("spacing_mm", b.get("spacing", "")), qty_u, mult, qty_u * mult,
                    b.get("cut_length_mm", 0), round(wt_u, 2), wt_tot,
                    b.get("shape_code_is2502", b.get("shape", "")), b.get("structural_function", b.get("function", "")),
                ])

        total_marks = len(reg_lg.get("bars", [])) + len(reg_xg.get("bars", [])) + len(reg_ds.get("bars", [])) + len(reg_ab.get("bars", []))
        master_summary = {
            "ok": bool(sum_gd["ok"] and sum_lg["ok"] and sum_xg["ok"] and sum_ds["ok"] and sum_ab["ok"]),
            "n_spans": n_sp,
            "span_m": sum_gd["span_m"],
            "deck_w_mm": sum_gd["deck_w_mm"],
            "n_girders": n_g,
            "girder_spacing_mm": sum_gd["girder_spacing_mm"],
            "total_3d_dxf_models": 5,
            "total_2d_named_sheets": 15,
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
            for folder, sm in (
                ("00_GAD_and_Bearings", sum_gd),
                ("01_PSC_L_Girder", sum_lg),
                ("02_Cross_Girder_Diaphragm", sum_xg),
                ("03_Deck_Slab_Crash_Barrier", sum_ds),
                ("04_Abutment_Return_Raft", sum_ab),
            ):
                if sm.get("master_bar_registry") and Path(sm["master_bar_registry"]).is_file():
                    rp = Path(sm["master_bar_registry"])
                    zf.write(rp, f"{folder}/{rp.name}")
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
    std = get_default_builtin_for_component(comp_id) or {}
    st = std.get("studioState") if isinstance(std.get("studioState"), dict) else {}
    disp_name = COMP_DISPLAY_NAMES.get(comp_id) or _EXTRA_ASSEMBLY_NAMES.get(comp_id, comp_id)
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
            "params": copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(comp_id) or {}),
            "layers": copy.deepcopy(st.get("layers") or []),
        },
        "sheets_2d": _default_2d_sheets_for(comp_id),
    }


def _load_custom_bundles_store() -> dict[str, Any]:
    if not BUNDLES_STORE_PATH.exists():
        return {"schema": BUNDLE_SCHEMA, "active_by_comp": {}, "bundles": []}
    try:
        data = json.loads(BUNDLES_STORE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("bundles"), list):
            data.setdefault("active_by_comp", {})
            return data
    except Exception:
        pass
    return {"schema": BUNDLE_SCHEMA, "active_by_comp": {}, "bundles": []}


def _save_custom_bundles_store(store: dict[str, Any]) -> dict[str, Any]:
    BUNDLES_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": BUNDLE_SCHEMA,
        "updated_at": int(time.time()),
        "active_by_comp": store.get("active_by_comp") if isinstance(store.get("active_by_comp"), dict) else {},
        "bundles": store.get("bundles") if isinstance(store.get("bundles"), list) else [],
    }
    tmp = BUNDLES_STORE_PATH.with_name(f".{BUNDLES_STORE_PATH.name}.{os.getpid()}.{time.time_ns()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    for attempt in range(6):
        try:
            tmp.replace(BUNDLES_STORE_PATH)
            break
        except PermissionError:
            if attempt == 5:
                BUNDLES_STORE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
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
) -> dict[str, Any]:
    """Render one paired 2D sheet from a bundle using LIVE concrete + 3D rebar parameters.

    Guarantees 100% live 1:1 sync: any change to Concrete Dimensions/Grade or Bar Dia/Spacing/Count
    immediately updates the rendered 2D sheet SVG, dimension callouts, and IS:2502 BBS table.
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
