"""One-Place All-Components Bar-by-Bar Steel Decision Board & Complete 3D Template Pack Engine (v6.54.0 — K-175).

Provides:
  1. `build_bridge_bar_decision_board(payload)` — inspects EVERY active bridge component and EVERY
     bar layer (code/mark, 3D color hex + name, current dia/spacing/nos, Ast_prov vs Ast_req from
     MIDAS NX or IRC:112/6/78), classifies each bar as:
       - `LESS`    (DEFICIT — unsafe, D/C > 1.00; proposes exact dia increase or tighter spacing)
       - `MORE`    (EXCESS  — over-provided; proposes exact safe dia reduction or wider spacing + kg saved)
       - `OPTIMAL` (SAFE & ECONOMICAL — no further safe reduction)
       - `LOCKED`  (e.g., PT HTS prestressing strands — shown transparently, not altered by HYSD clicks)
     and writes a plain-English decision statement per bar (matching Kapil Sir's exact spec).
  2. `apply_bar_decision(payload)` — applies one or many engineer-approved bar changes cleanly into
     the non-destructive `auto_optimized` overlay slot (`userExplicitDecision=True`), leaving all 54
     built-in standard templates 100% untouched!
  3. `export_complete_3d_lsp_pack_zip(payload)` & `import_complete_3d_lsp_pack_zip(payload)` — exports
     and imports the complete multi-component Pure 3D `.LSP` Template Pack (`.zip` or `.lsp`).
"""

from __future__ import annotations

import base64
import copy
import io
import json
import math
import re
import time
import zipfile
from typing import Any

from app import rebar_template_store as _rebar_template_store
from app.rebar_3d_template_lsp import generate_component_3d_template_lsp, parse_imported_3d_template_lsp
from app.rebar_auto_optimizer import STEEL_RATE_INR_PER_KG, STUDIO_TO_BRIDGE_COMP
from app.rebar_builtin_catalog import (
    COMPONENT_DEFAULT_PARAMS,
    get_builtin_by_id,
    get_default_builtin_for_component,
)
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
from app.rebar_template_store import (
    clear_auto_optimized_template,
    get_store_snapshot,
    set_auto_optimized_template,
    upsert_custom_template,
)
from app.segment_ast_checker import (
    calc_bored_pile_structural_check,
    calc_irc112_stepped_pier_cap_check,
    calc_irc78_well_cap_and_curb_checks,
    evaluate_studio_segment_ast,
)
from app.midas_ast_source import (
    STEEL_SUPER_TYPES,
    build_concrete_check_rows,
    get_midas_ast_summary,
    resolve_component_extra_fos,
    resolve_component_midas_ast,
)

_FOS_LEAK_RE = re.compile(r"\b(?:extra\s*)?fos\b[^,;)\]]*", re.IGNORECASE)


def _strip_fos_metadata_text(text: Any) -> str:
    """HARD GUARD (K-258): Strip any accidental Check-Panel Extra FOS wording before saving templates/reports."""
    s = str(text or "")
    if not s:
        return ""
    cleaned = _FOS_LEAK_RE.sub("", s)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ·-;,")
    return cleaned

PI = math.pi
STD_DIAS = (8, 10, 12, 16, 20, 25, 28, 32)
STD_SPACINGS = (75, 100, 125, 150, 175, 200, 225, 250)


def _ensure_abut_foundation_store_slot() -> None:
    if "abut_foundation" not in _rebar_template_store.VALID_BRIDGE_COMPONENTS:
        _rebar_template_store.VALID_BRIDGE_COMPONENTS = tuple(_rebar_template_store.VALID_BRIDGE_COMPONENTS) + ("abut_foundation",)


_ensure_abut_foundation_store_slot()

COMP_DISPLAY_NAMES: dict[str, str] = {
    "tbeam_3g": "RCC T-Beam Girder & Deck",
    "psci_girder": "PSC I-Girder",
    "psc_box_1cell": "PSC Box Girder",
    "solid_slab": "Deck / Solid Slab",
    "cross_girder": "Cross Girder / Diaphragm",
    "box_2cell": "RCC Box Culvert",
    "pier_cap": "Pier Cap",
    "pier_circ": "Circular Pier Column",
    "pier_rect": "Wall / Rectangular Pier",
    "pile_cap": "Pile Cap & Piles",
    "open_footing": "Open Footing / Raft",
    "well_caisson": "Well / Caisson Foundation",
    "abutment": "Abutment (Wall / Box-U)",
}

# Nearest RGB color name lookup matching Three.js 3D Rebar Studio & Main 3D Bridge Viewer
_NAMED_3D_COLORS: list[tuple[tuple[int, int, int], str]] = [
    ((239, 68, 68), "Red"),
    ((220, 38, 38), "Dark Red"),
    ((225, 29, 72), "Crimson Red"),
    ((249, 115, 22), "Orange"),
    ((251, 146, 60), "Orange"),
    ((245, 158, 11), "Amber"),
    ((234, 179, 8), "Yellow"),
    ((132, 204, 22), "Lime Green"),
    ((16, 185, 129), "Green"),
    ((5, 150, 105), "Dark Green"),
    ((20, 184, 166), "Teal"),
    ((6, 182, 212), "Cyan"),
    ((14, 165, 233), "Sky Blue"),
    ((96, 165, 250), "Light Blue"),
    ((59, 130, 246), "Blue"),
    ((37, 99, 235), "Royal Blue"),
    ((139, 92, 246), "Violet"),
    ((168, 85, 247), "Purple"),
    ((217, 70, 239), "Magenta"),
    ((236, 72, 153), "Pink"),
]


def hex_to_3d_color_name(hex_col: str) -> str:
    s = str(hex_col or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return "Red"
    try:
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return "Red"
    best_name, best_d = "Red", 10**9
    for (cr, cg, cb), name in _NAMED_3D_COLORS:
        d = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if d < best_d:
            best_d, best_name = d, name
    return best_name


def _bar_area_mm2(dia: float, alt_dia: float = 0.0) -> float:
    if alt_dia and alt_dia > 0:
        return 0.5 * (PI * dia * dia / 4.0 + PI * alt_dia * alt_dia / 4.0)
    return PI * dia * dia / 4.0


def _parse_fy_mpa(P: dict[str, Any]) -> float:
    """Parse HYSD reinforcement yield strength fy (MPa) — NEVER confuse with structural steel E250/E350!"""
    for k in ("fy_rebar", "rebarFy", "fy"):
        if P.get(k) is not None:
            try:
                v = float(P[k])
                if 400.0 <= v <= 700.0:
                    return v
            except Exception:
                pass
    raw = P.get("rebarGrade")
    if raw:
        s = str(raw).strip()
        if not s.upper().startswith("E"):
            digits = "".join(ch for ch in s if ch.isdigit())
            if len(digits) >= 3:
                try:
                    v = float(digits[:3])
                    if 400.0 <= v <= 700.0:
                        return v
                except Exception:
                    pass
    return 500.0


def _resolve_active_bridge_targets(payload: dict[str, Any]) -> tuple[list[tuple[str, str, dict[str, Any], float]], dict[str, Any]]:
    """Return active `(studio_comp, bridge_comp, params_override, fck_mpa)` list for the live bridge."""
    P = payload.get("P") if isinstance(payload.get("P"), dict) else {}
    active_run = payload.get("active_run") if isinstance(payload.get("active_run"), dict) else {}
    rm = active_run.get("resolved_model") if isinstance(active_run.get("resolved_model"), dict) else {}

    bt = str(P.get("type") or P.get("bridgeType") or rm.get("bridge_type") or "tbeam").lower()
    n_spans = max(1, int(float(P.get("spans") or P.get("nSpans") or rm.get("n_spans") or 2)))
    if P.get("total") or rm.get("total_length_m"):
        total_len = float(P.get("total") or rm.get("total_length_m") or (18.0 * n_spans))
        span_m = max(4.0, total_len / n_spans)
    elif P.get("span"):
        span_m = max(4.0, float(P.get("span")))
        total_len = span_m * n_spans
    else:
        total_len = 18.0 * n_spans
        span_m = 18.0
    deck_w = float(P.get("W") or rm.get("deck_width_m") or 8.5)
    fck_g = float(P.get("fckG") or 35.0)
    fck_d = float(P.get("fckD") or fck_g)
    fck_s = float(P.get("fckS") or 35.0)
    fy_mpa = _parse_fy_mpa(P)

    def _to_mm(val: Any) -> float | None:
        if val is None or val == "":
            return None
        try:
            v = float(val)
            if v <= 0:
                return None
            return round(v * 1000.0 if v < 20.0 else v)
        except Exception:
            return None

    ds_raw = P.get("midasDsOv") or P.get("_liveS_ds") or P.get("ds") or 0.22
    ds_mm = max(180.0, _to_mm(ds_raw) or 220.0)

    # K-198/K-199: Exact Overall Superstructure Depth D sync (respects dAuto vs manual Dman/dOv!)
    d_auto_flag = P.get("dAuto")
    if d_auto_flag is True:
        d_ov_mm = _to_mm(P.get("_liveS_D") or P.get("dSup"))
    else:
        d_ov_mm = _to_mm(P.get("Dman") or P.get("dOv") or P.get("_liveS_D") or P.get("dSup") or P.get("girderD_m"))
    bw_mm = _to_mm(P.get("bw") or P.get("_liveS_bw") or P.get("webB"))
    clear_cover = None
    for ck in ("clearCover", "coverG", "cover_mm"):
        if P.get(ck) is not None:
            try:
                cv = float(P[ck])
                if 20.0 <= cv <= 120.0:
                    clear_cover = cv
                    break
            except Exception:
                pass

    from app.component_shape_settings import resolve_bridge_3d_to_2d_state
    _st3d = resolve_bridge_3d_to_2d_state(
        app_P=P,
        app_res=payload.get("res") if isinstance(payload.get("res"), dict) else (payload.get("R") if isinstance(payload.get("R"), dict) else None),
        geometry_3d=payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else None,
        component_shapes=payload.get("component_shapes") if isinstance(payload.get("component_shapes"), dict) else None,
        default_pier="circ",
        default_found="pile",
    )
    pier_type = _st3d["pier_type"]
    found_pier = _st3d["found_pier"]
    found_abut = _st3d["found_abut"]
    n_g = max(2, int(float(P.get("midasNgOv") or P.get("_liveS_nG") or P.get("nG") or P.get("nGirders") or (4 if deck_w >= 10.5 else 3))))

    targets: list[tuple[str, str, dict[str, Any], float]] = []
    preferred_templates: dict[tuple[str, str], str] = {}
    if bt == "tbeam":
        tb_p: dict[str, Any] = {"span": round(span_m * 1000), "deckW": round(deck_w * 1000), "nGirders": n_g, "slabT": ds_mm}
        if d_ov_mm:
            tb_p["girderD"] = d_ov_mm
        if bw_mm:
            tb_p["webB"] = bw_mm
        targets.append(("tbeam_3g", "rcc_girder", tb_p, fck_g))
        targets.append(("solid_slab", "deck_slab", {"slL": round(max(1800, (deck_w / n_g) * 1000)), "slW": round(deck_w * 1000), "slD": ds_mm}, fck_d))
        cg_p: dict[str, Any] = {"cgL": round(max(3500, (deck_w - 1.4) * 1000))}
        if d_ov_mm:
            cg_p["cgD"] = round(max(700.0, d_ov_mm - ds_mm))
        targets.append(("cross_girder", "cross_girder", cg_p, fck_g))
    elif bt == "psci":
        psc_p: dict[str, Any] = {
            "span": round(max(11500.0, span_m * 1000.0 - 500.0)),
            "deckW": round(deck_w * 1000),
            "nGirders": n_g,
            "slabT": ds_mm,
        }
        if d_ov_mm:
            psc_p["girderD"] = d_ov_mm
        if bw_mm:
            psc_p["webB"] = bw_mm
        targets.append(("psci_girder", "rcc_girder", psc_p, fck_g))
        preferred_templates[("psci_girder", "rcc_girder")] = "PI-01"
        # K-213: PSC I-Girder composite deck slab MUST bind strictly to SL-06 (d1..d8), NEVER Solid Slab SL-01!
        targets.append(("solid_slab", "deck_slab", {"slL": round(max(1800, (deck_w / n_g) * 1000)), "slW": round(deck_w * 1000), "slD": ds_mm}, fck_d))
        preferred_templates[("solid_slab", "deck_slab")] = "SL-06"
        cg_p = {"cgL": round(max(3500, (deck_w - 1.4) * 1000)), "cgW": 400}
        if d_ov_mm:
            cg_p["cgD"] = round(max(700.0, d_ov_mm - ds_mm))
        # Cast-in-situ Cross Girder uses cast-in-situ Deck/Diaphragm concrete grade fck_d (e.g. M40), NOT precast girder M50!
        targets.append(("cross_girder", "cross_girder", cg_p, fck_d))
        preferred_templates[("cross_girder", "cross_girder")] = "CG-01"
        # K-213: Also include Intermediate Cross Girder (CG-03, i1..i5) so Sheet 3 is 100% checkable & editable!
        cg_int_p = dict(cg_p)
        cg_int_p["cgW"] = 300
        targets.append(("cross_girder", "cross_girder_int", cg_int_p, fck_d))
        preferred_templates[("cross_girder", "cross_girder_int")] = "CG-03"
    elif bt in ("box", "extra"):
        bx_p: dict[str, Any] = {"span": round(span_m * 1000), "deckW": round(deck_w * 1000)}
        if d_ov_mm:
            bx_p["boxD"] = d_ov_mm
        targets.append(("psc_box_1cell", "rcc_girder", bx_p, fck_g))
    elif bt == "slab":
        sl_p: dict[str, Any] = {"slL": round(span_m * 1000), "slW": round(deck_w * 1000)}
        if d_ov_mm:
            sl_p["slD"] = d_ov_mm
        targets.append(("solid_slab", "rcc_girder", sl_p, fck_g))
    elif bt == "boxb":
        targets.append(("box_2cell", "box_culvert", {"barrel": round(deck_w * 1000)}, fck_g))
    else:
        targets.append(("solid_slab", "deck_slab", {"slL": round(max(1800, (deck_w / n_g) * 1000)), "slW": round(deck_w * 1000), "slD": ds_mm}, fck_d))

    has_stepped_pier_cap = False
    has_mixed_flat_and_stepped_piers = False
    if bt != "boxb":
        _res_in = payload.get("res") if isinstance(payload.get("res"), dict) else (payload.get("R") if isinstance(payload.get("R"), dict) else None)
        _geo_in = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else None
        if n_spans > 1:
            from app.component_shape_settings import compute_auto_pier_wall_dims

            pc_ov: dict[str, Any] = {
                "capL": round(deck_w * 1000),
                "pier_cap_profile": _st3d["pier_cap_profile"],
                "pier_type": pier_type,
            }
            cap_d_mm = _to_mm(P.get("_liveCapD") or P.get("capD"))
            if cap_d_mm:
                pc_ov["capD"] = cap_d_mm
            _piers_in = (_geo_in.get("piers") if isinstance(_geo_in, dict) and isinstance(_geo_in.get("piers"), list) else [])
            _g_p0 = _piers_in[0] if (_piers_in and isinstance(_piers_in[0], dict)) else {}
            if _g_p0:
                if not cap_d_mm and _g_p0.get("cap_h_m"):
                    pc_ov["capD"] = round(float(_g_p0["cap_h_m"]) * 1000.0)
                if _g_p0.get("cap_w_long_m"):
                    pc_ov["capW"] = round(float(_g_p0["cap_w_long_m"]) * 1000.0)
                if _g_p0.get("cap_l_trans_m"):
                    pc_ov["capL"] = round(float(_g_p0["cap_l_trans_m"]) * 1000.0)
            _brg_in = (_geo_in.get("bearings") if isinstance(_geo_in, dict) and isinstance(_geo_in.get("bearings"), dict) else {})
            _step_pr = next((pr for pr in _piers_in if isinstance(pr, dict) and float(pr.get("cap_step_m") or 0.0) > 0.01), None)
            _has_flat_pr = any(isinstance(pr, dict) and float(pr.get("cap_step_m") or 0.0) <= 0.01 for pr in _piers_in)
            _step_h_mm = round(float(_step_pr.get("cap_step_m") or 0.0) * 1000.0) if _step_pr else (_to_mm(P.get("capStepH") or P.get("cap_step_m")) or 0.0)
            if _step_h_mm > 10.0:
                has_stepped_pier_cap = True
                has_mixed_flat_and_stepped_piers = bool(_has_flat_pr and _step_pr is not None)
                if _step_pr:
                    if not cap_d_mm and _step_pr.get("cap_h_m"):
                        pc_ov["capD"] = round(float(_step_pr["cap_h_m"]) * 1000.0)
                    if _step_pr.get("cap_w_long_m"):
                        pc_ov["capW"] = round(float(_step_pr["cap_w_long_m"]) * 1000.0)
                    if _step_pr.get("cap_l_trans_m"):
                        pc_ov["capL"] = round(float(_step_pr["cap_l_trans_m"]) * 1000.0)
                _ped_def_m = float(_brg_in.get("ped_h_m") or 0.30)
                pc_ov.update({
                    "capStepH": round(_step_h_mm),
                    "stepSide": str((_step_pr.get("step_side") if _step_pr else None) or P.get("stepSide") or "right").strip().lower(),
                    "pedHL": round(float((_step_pr.get("ped_h_left_m") if _step_pr and _step_pr.get("ped_h_left_m") is not None else _ped_def_m)) * 1000.0),
                    "pedHR": round(float((_step_pr.get("ped_h_right_m") if _step_pr and _step_pr.get("ped_h_right_m") is not None else _ped_def_m)) * 1000.0),
                    "pierTwinOff": round(float((_step_pr.get("pier_twin_offset_m") if _step_pr and _step_pr.get("pier_twin_offset_m") is not None else (_brg_in.get("pier_twin_offset_m") or 0.65))) * 1000.0),
                })
                preferred_templates[("pier_cap", "pier_cap")] = "PC-05"
            targets.append(("pier_cap", "pier_cap", pc_ov, fck_s))
            p_sc = "pier_rect" if pier_type in ("wall", "hammer", "rect") else "pier_circ"
            p_ov: dict[str, Any] = {
                "pier_type": pier_type,
                "pier_cap_profile": _st3d["pier_cap_profile"],
            }
            pier_d_mm = _to_mm(P.get("pierD") or P.get("pDia") or P.get("_livePierD"))
            pier_h_mm = _to_mm(P.get("_livePierH") or P.get("pierH"))
            if p_sc == "pier_circ":
                if pier_d_mm:
                    p_ov["dia"] = pier_d_mm
            else:
                _wall_t_in = pier_d_mm or _to_mm(_g_p0.get("wall_t_m") or _g_p0.get("pier_t_m")) or 0.0
                _wall_l_in = _to_mm(
                    P.get("pierWallL") or P.get("_livePierWallL") or P.get("pierW")
                    or _g_p0.get("wall_l_m") or _g_p0.get("wall_len_m") or _g_p0.get("pier_wall_l_mm")
                ) or 0.0
                _pw_auto = compute_auto_pier_wall_dims(
                    bridge_type=bt,
                    deck_w_mm=deck_w * 1000.0,
                    n_girders=n_g,
                    max_span_m=span_m,
                    pier_type=pier_type,
                    pier_t_mm=_wall_t_in,
                    pier_wall_cutwater=_st3d["pier_wall_cutwater"],
                    found_pier=found_pier,
                    pier_wall_l_override_mm=_wall_l_in,
                )
                # Forward REAL wall length `bx` (NO 4000mm clamp!), thickness `by`, and cutwater shape!
                p_ov["bx"] = round(_wall_l_in if _wall_l_in >= 1000.0 else float(_pw_auto["pier_wall_l_mm"]))
                p_ov["by"] = round(_wall_t_in if _wall_t_in >= 600.0 else float(_pw_auto["pier_t_mm"]))
                p_ov["pier_wall_cutwater"] = _st3d["pier_wall_cutwater"]
            if pier_h_mm:
                p_ov["hz"] = pier_h_mm
            targets.append((p_sc, "pier_stem", p_ov, fck_s))
        from app.component_shape_settings import resolve_live_foundation_dims, resolve_pile_code_geometry

        def _build_fnd_target(is_abut_fnd: bool) -> tuple[str, dict[str, Any], dict[str, Any]]:
            _fk = found_abut if is_abut_fnd else found_pier
            _fd = resolve_live_foundation_dims(app_P=P, app_res=_res_in, geometry_3d=_geo_in, is_abut=is_abut_fnd)
            sc_f = "well_caisson" if "well" in _fk else ("open_footing" if ("open" in _fk or "raft" in _fk) else "pile_cap")
            ov_f: dict[str, Any] = {}
            t_key = "afT" if is_abut_fnd else "pfT"
            if sc_f == "pile_cap":
                p_dia_mm = round(float(_fd["pile_dia_mm"])) if float(_fd["pile_dia_mm"]) > 0 else 1200.0
                ov_f["pileDia"] = p_dia_mm
                n_long_f = max(1, int(_fd.get("n_long") or 2))
                n_trans_f = max(1, int(_fd.get("n_trans") or (3 if is_abut_fnd else 2)))
                soil_s = str(P.get("soil") or P.get("soilType") or "medium")
                code_p = resolve_pile_code_geometry(
                    pile_dia_mm=p_dia_mm,
                    soil=soil_s,
                    overhang_mm=_st3d.get("pile_edge_overhang_mm"),
                    spacing_factor=_st3d.get("pile_spacing_factor"),
                    n_long=n_long_f,
                    n_trans=n_trans_f,
                    custom_sp_long_mm=float(_fd.get("pitch_long_mm") or 0.0),
                    custom_sp_trans_mm=float(_fd.get("pitch_trans_mm") or 0.0),
                )
                pitch_l = float(code_p["s_long_mm"])
                pitch_t = float(code_p["s_trans_mm"])
                pc_x_v = round(float(_fd["cap_w_long_mm"])) if float(_fd["cap_w_long_mm"]) > 0 else round(float(code_p["cap_w_min_mm"]))
                pc_y_v = round(float(_fd["cap_l_trans_mm"])) if float(_fd["cap_l_trans_mm"]) > 0 else round(float(code_p["cap_l_min_mm"]))
                ov_f["pcX"] = pc_x_v
                ov_f["pcY"] = pc_y_v
                # Propagate pfT / afT overrides cleanly to pile_cap pcD!
                pc_d_val = (
                    _to_mm(P.get(t_key))
                    or (_to_mm(P.get("_liveFndD") or P.get("pcD")) if (not is_abut_fnd or n_spans <= 1) else 0.0)
                    or (float(_fd["cap_h_mm"]) if float(_fd["cap_h_mm"]) > 0 else float(code_p["tc_min_mm"]))
                )
                if pc_d_val > 0:
                    ov_f["pcD"] = round(pc_d_val)
                if float(_fd["pile_len_mm"]) > 0:
                    ov_f["pileLen"] = round(float(_fd["pile_len_mm"]))
                # Build exact pileCentersMm grid bounded inside cap with IRC:78 edge overhang!
                min_edge_tot = p_dia_mm + 2.0 * float(code_p["ovh_min_mm"])
                max_px = max(0.0, pc_x_v - min_edge_tot)
                max_py = max(0.0, pc_y_v - min_edge_tot)
                span_px = min(max_px, (n_long_f - 1) * pitch_l) if n_long_f > 1 else 0.0
                span_py = min(max_py, (n_trans_f - 1) * pitch_t) if n_trans_f > 1 else 0.0
                xs_p = [0.0] if n_long_f <= 1 else [round(-0.5 * span_px + i * (span_px / (n_long_f - 1)), 1) for i in range(n_long_f)]
                ys_p = [0.0] if n_trans_f <= 1 else [round(-0.5 * span_py + j * (span_py / (n_trans_f - 1)), 1) for j in range(n_trans_f)]
                p_centers = [[dxp, dyp] for dxp in xs_p for dyp in ys_p]
                ov_f["nLong"] = n_long_f
                ov_f["nTrans"] = n_trans_f
                ov_f["nPiles"] = len(p_centers)
                ov_f["pitchLongMm"] = round(span_px / max(1, n_long_f - 1), 1) if n_long_f > 1 else round(pitch_l, 1)
                ov_f["pitchTransMm"] = round(span_py / max(1, n_trans_f - 1), 1) if n_trans_f > 1 else round(pitch_t, 1)
                ov_f["pileCentersMm"] = p_centers
            elif sc_f == "open_footing":
                if float(_fd["cap_w_long_mm"]) > 0:
                    ov_f["ftX"] = round(float(_fd["cap_w_long_mm"]))
                if float(_fd["cap_l_trans_mm"]) > 0:
                    ov_f["ftY"] = round(float(_fd["cap_l_trans_mm"]))
                ft_d_val = (
                    _to_mm(P.get(t_key))
                    or (_to_mm(P.get("_liveFndD")) if (not is_abut_fnd or n_spans <= 1) else 0.0)
                    or (float(_fd["cap_h_mm"]) if float(_fd["cap_h_mm"]) > 0 else 0.0)
                )
                if ft_d_val > 0:
                    ov_f["ftD"] = round(ft_d_val)
            elif sc_f == "well_caisson":
                if float(_fd["well_outer_d_mm"]) > 0:
                    ov_f["wellDia"] = round(float(_fd["well_outer_d_mm"]))
                if float(_fd["well_outer_d_mm"]) > 0 and float(_fd["well_inner_d_mm"]) > 0 and float(_fd["well_outer_d_mm"]) > float(_fd["well_inner_d_mm"]) + 600.0:
                    ov_f["steinT"] = round(0.5 * (float(_fd["well_outer_d_mm"]) - float(_fd["well_inner_d_mm"])))
                if float(_fd["well_len_mm"]) > 0:
                    ov_f["wellH"] = round(float(_fd["well_len_mm"]))
                cap_d_w = _to_mm(P.get(t_key)) or (float(_fd["cap_h_mm"]) if float(_fd["cap_h_mm"]) > 0 else 0.0)
                if cap_d_w > 0:
                    ov_f["capD"] = round(cap_d_w)
            return sc_f, ov_f, _fd

        if n_spans > 1:
            # Backward-compatibility contract: Pier Foundation keeps role "foundation",
            # and Abutment Foundation is added as an independent second target with role "abut_foundation"!
            p_f_sc, p_f_ov, _pf_dims = _build_fnd_target(is_abut_fnd=False)
            targets.append((p_f_sc, "foundation", p_f_ov, fck_s))
            ab_f_sc, ab_f_ov, _af_dims = _build_fnd_target(is_abut_fnd=True)
            targets.append((ab_f_sc, "abut_foundation", ab_f_ov, fck_s))
        else:
            ab_f_sc, ab_f_ov, _af_dims = _build_fnd_target(is_abut_fnd=True)
            _pf_dims = _af_dims
            targets.append((ab_f_sc, "foundation", ab_f_ov, fck_s))

        ab_ov: dict[str, Any] = {"abL": round(deck_w * 1000)}
        ab_h_mm = _to_mm(P.get("_liveAbH") or P.get("abH"))
        ab_t_mm = _to_mm(P.get("_liveAbT") or P.get("abT"))
        if ab_h_mm:
            ab_ov["abH"] = ab_h_mm
        if ab_t_mm:
            ab_ov["abT"] = ab_t_mm
        targets.append(("abutment", "abutment", ab_ov, fck_s))
    else:
        _pf_dims = {}
        _af_dims = {}

    _scour_raw = P.get("scour") or P.get("scourD") or P.get("dsm")
    try:
        _scour_m = max(0.0, float(_scour_raw)) if _scour_raw not in (None, "") else (3.0 if bool(P.get("river")) else 0.0)
    except Exception:
        _scour_m = 3.0 if bool(P.get("river")) else 0.0
    _ab_h_m = max(3.5, float(P.get("_liveAbH") or P.get("abH") or P.get("H") or 7.2))
    if _ab_h_m > 40.0:
        _ab_h_m = _ab_h_m / 1000.0
    _pier_h_m = max(3.5, float(P.get("_livePierH") or P.get("pierH") or P.get("H") or 7.5))
    if _pier_h_m > 40.0:
        _pier_h_m = _pier_h_m / 1000.0

    meta = {
        "bridge_type": bt,
        "n_spans": n_spans,
        "span_m": round(span_m, 2),
        "deck_w_m": round(deck_w, 2),
        "fy_mpa": fy_mpa,
        "clear_cover": clear_cover,
        "overall_depth_mm": d_ov_mm,
        "deck_slab_mm": ds_mm,
        "continuous": bool(P.get("cont", False)),
        "seismic_zone": int(float(P.get("zone") or 3)),
        "scour_m": round(_scour_m, 2),
        "abut_h_m": round(_ab_h_m, 2),
        "pier_h_m": round(_pier_h_m, 2),
        "pier_n_piles": int(_pf_dims.get("n_total") or 0),
        "abut_n_piles": int(_af_dims.get("n_total") or 0),
        "has_stepped_pier_cap": has_stepped_pier_cap,
        "has_mixed_flat_and_stepped_piers": has_mixed_flat_and_stepped_piers,
        "preferred_templates": preferred_templates,
    }
    return targets, meta


def _resolve_active_template_for_comp(
    studio_comp: str,
    bridge_comp: str,
    store_snap: dict[str, Any],
    live_override: dict[str, Any] | None = None,
    preferred_template_id: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Resolve currently active template (live studio override -> explicit bar decision -> custom default -> shape-bound builtin)."""
    pref_b = get_builtin_by_id(str(preferred_template_id)) if preferred_template_id else None
    if isinstance(pref_b, dict) and str(pref_b.get("studioComp") or studio_comp) != studio_comp:
        pref_b = None

    if isinstance(live_override, dict) and isinstance(live_override.get("layers"), list) and live_override["layers"]:
        base_b = pref_b or get_default_builtin_for_component(studio_comp) or {}
        tpl = copy.deepcopy(base_b)
        tpl["studioComp"] = studio_comp
        tpl["component"] = bridge_comp
        tpl.setdefault("studioState", {})["layers"] = copy.deepcopy(live_override["layers"])
        if isinstance(live_override.get("params"), dict):
            tpl["studioState"]["params"] = copy.deepcopy(live_override["params"])
        if live_override.get("cover") is not None:
            tpl["studioState"]["cover"] = float(live_override["cover"])
        return tpl, "live_studio"

    def _is_incompatible_overlay(tpl_d: dict[str, Any]) -> bool:
        b_id = str(tpl_d.get("base_template_id") or tpl_d.get("baseTemplateId") or tpl_d.get("id") or "")
        if preferred_template_id == "SL-06" and b_id in ("SL-01", "SL-02", "SL-03", "SL-04", "SL-05"):
            return True
        if preferred_template_id == "PC-05":
            ly_l = (tpl_d.get("studioState") or {}).get("layers") or tpl_d.get("layers") or []
            has_step_ly = any(isinstance(x, dict) and str(x.get("role") or "").lower() in ("main_high", "main_low", "step_hanger") for x in ly_l)
            if not has_step_ly:
                return True
        return False

    auto_map = store_snap.get("auto_optimized") or {}
    ao = auto_map.get(bridge_comp)
    if isinstance(ao, dict) and str(ao.get("studioComp") or studio_comp) == studio_comp:
        st_l = (ao.get("studioState") or {}).get("layers")
        if isinstance(st_l, list) and st_l and (ao.get("userExplicitDecision") or ao.get("midasOptimized")):
            # If a shape-bound preferred template (e.g. SL-06 for PSC deck slab, PC-05 for stepped pier cap) is required,
            # ignore stale overlays derived from an incompatible shape!
            if not _is_incompatible_overlay(ao):
                return copy.deepcopy(ao), "applied_decision"

    def_map = store_snap.get("default_templates") or {}
    custom_list = store_snap.get("custom_templates") or []
    pinned_id = def_map.get(bridge_comp)
    if pinned_id:
        for ct in custom_list:
            if str(ct.get("id")) == str(pinned_id) and str(ct.get("studioComp") or studio_comp) == studio_comp:
                if isinstance((ct.get("studioState") or {}).get("layers"), list) and ct["studioState"]["layers"]:
                    if not _is_incompatible_overlay(ct):
                        return copy.deepcopy(ct), "custom_default"
        bt_p = get_builtin_by_id(str(pinned_id))
        if isinstance(bt_p, dict) and str(bt_p.get("studioComp") or studio_comp) == studio_comp:
            if not _is_incompatible_overlay(bt_p):
                return copy.deepcopy(bt_p), "builtin_default"

    if isinstance(pref_b, dict):
        out_p = copy.deepcopy(pref_b)
        out_p["component"] = bridge_comp
        return out_p, "builtin_shape_matched"

    std = get_default_builtin_for_component(studio_comp)
    if not isinstance(std, dict):
        raise ValueError(f"No built-in template found for component '{studio_comp}'")
    return copy.deepcopy(std), "builtin_standard"


def _is_stirrup_role(studio_comp: str, role: str) -> bool:
    """Return True if this layer represents transverse shear stirrups / ties / spirals (NOT wall vertical flexure)."""
    r = str(role or "main").lower()
    if studio_comp == "box_2cell" and r == "tie":
        return False  # BX-01 C3 is Wall Vertical Flexural bars, not shear stirrups!
    return r in ("tie", "tie_high", "tie_low", "step_hanger", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie", "cap_tie", "ped_tie")


def _layer_role_constraints(studio_comp: str, role: str) -> dict[str, Any]:
    """Return practical Indian highway bar diameter & spacing bounds for a layer role."""
    r = str(role or "main").lower()
    if r in ("pt_tendon", "prestress", "tendon"):
        return {"locked": True, "dias": (15,), "spacings": (100,), "kind": "pt"}
    if _is_stirrup_role(studio_comp, r):
        is_girder = studio_comp in ("tbeam_3g", "psci_girder", "psc_box_1cell", "pier_cap", "cross_girder")
        return {
            "locked": False,
            # Heavy bridge shear members (Pier Cap, Cross Girder, I/T/Box Girder) can safely step up to 20Ø/25Ø when 16Ø@75 is insufficient!
            "dias": (12, 16, 20, 25) if is_girder else (10, 12, 16, 20),
            "spacings": (75, 100, 125, 150, 175, 200),
            "kind": "stirrup",
        }
    if r in ("main", "main_high", "main_low") or (studio_comp == "box_2cell" and r == "tie"):
        is_heavy = studio_comp in ("tbeam_3g", "psci_girder", "psc_box_1cell", "pier_cap", "pier_circ", "pier_rect", "well_caisson")
        return {
            "locked": False,
            "dias": (16, 20, 25, 28, 32) if is_heavy else (12, 16, 20, 25, 28, 32),
            "spacings": (100, 125, 150, 175, 200),
            "kind": "main",
        }
    if r in ("curtailed", "top_bar", "deck_tr_top", "deck_tr_bot", "deck_cont", "ped_vert", "ret_vert"):
        return {
            "locked": False,
            "dias": (12, 16, 20, 25, 28, 32),
            "spacings": (100, 125, 150, 175, 200),
            "kind": "flex_secondary",
        }
    if r in ("deck_tr", "earth_horz", "front_horz", "end_vert", "haunch", "inner_ring", "ret_horz", "dw_front", "eb_outer_skin", "cap_side", "step_u_bar"):
        return {
            "locked": False,
            "dias": (10, 12, 16, 20, 25),
            "spacings": (100, 125, 150, 175, 200),
            "kind": "secondary",
        }
    # skin, link, tf_hairpin, tf_soffit, cb_long, cb_loop, chair_link, jack_mesh, end_edge, bulb_side, bulb_link, bearing_mesh, etc.
    return {
        "locked": False,
        "dias": (16, 20, 25, 28, 32) if (studio_comp == "pile_cap" and r == "skin") else (8, 10, 12, 16, 20),
        "spacings": (100, 125, 150, 175, 200, 250),
        "kind": "detail",
    }


def _compute_layer_provision(
    ly: dict[str, Any],
    studio_comp: str = "",
    fy_mpa: float = 500.0,
) -> tuple[float, str, str]:
    """Return `(provided_value, unit_str, current_desc_str)` for a single bar layer."""
    dia = int(round(float(ly.get("dia") or 16)))
    alt_dia = int(round(float(ly.get("altDia") or 0)))
    mode = str(ly.get("mode") or "spacing").lower()
    role = str(ly.get("role") or "main").lower()
    area1 = _bar_area_mm2(dia, alt_dia)
    dia_lbl = f"{dia}Ø/{alt_dia}Ø" if alt_dia > 0 else f"{dia}Ø"

    if role in ("pt_tendon", "prestress", "tendon"):
        n_cab = max(1, int(round(float(ly.get("qty") or 4))))
        strands_c = max(7, int(ly.get("strands_per_cable") or (19 if studio_comp in ("psci_girder", "psc_box_1cell") else 12)))
        fyd_r = max(300.0, float(fy_mpa or 500.0) / 1.15)
        ap_eq = n_cab * strands_c * 140.0 * (1406.4 / fyd_r)
        return round(ap_eq, 1), "mm² (PT eq)", f"{n_cab}×{strands_c}T15.2 LRPC"

    if _is_stirrup_role(studio_comp, role):
        legs = max(2, int(round(float(ly.get("legs") or 2))))
        ep = max(50, int(round(float(ly.get("endPitchMm") or ly.get("qty") or 125))))
        mp = max(ep, int(round(float(ly.get("midPitchMm") or ep))))
        asv_end = (legs * area1) * (1000.0 / ep)
        pitch_txt = f"{ep}/{mp} mm c/c" if mp != ep else f"{ep} mm c/c"
        return round(asv_end, 1), "mm²/m", f"{legs}L-{dia_lbl} @ {pitch_txt}"

    if mode == "count":
        qty = max(1, int(round(float(ly.get("qty") or 4))))
        return round(qty * area1, 1), "mm²", f"{qty} Nos × {dia_lbl}"

    sp = max(50, int(round(float(ly.get("qty") or 150))))
    return round(area1 * (1000.0 / sp), 1), "mm²/m", f"{dia_lbl} @ {sp} mm c/c"


def _compute_stirrup_mid_provision(ly: dict[str, Any], studio_comp: str = "") -> tuple[float, int]:
    """Return `(asv_mid_mm2_m, mid_pitch_mm)` for stirrups/ties, accounting for 4L->2L mid-web transition on PSC I-Girder."""
    dia = int(round(float(ly.get("dia") or 12)))
    alt_dia = int(round(float(ly.get("altDia") or 0)))
    area1 = _bar_area_mm2(dia, alt_dia)
    legs = max(2, int(round(float(ly.get("legs") or 2))))
    role = str(ly.get("role") or "tie").lower()
    ep = max(50, int(round(float(ly.get("endPitchMm") or ly.get("qty") or 125))))
    mp = max(ep, int(round(float(ly.get("midPitchMm") or ep))))
    # PI-01 a1 transitions from 4L in thick end-block to 2L in thin I-web mid-zone!
    mid_legs = 2 if (studio_comp == "psci_girder" and role == "tie" and legs >= 4 and mp > ep) else legs
    return round((mid_legs * area1) * (1000.0 / mp), 1), mp


def _effective_width_m_for_unit_conversion(studio_comp: str, params: dict[str, Any]) -> float:
    """Return exact member width (m) for converting between total-section mm² and per-metre mm²/m."""
    p = params or {}
    if studio_comp == "abutment":
        return max(1.0, float(p.get("abL") or 10500.0) / 1000.0)
    if studio_comp == "solid_slab":
        return max(1.0, float(p.get("slW") or 8500.0) / 1000.0)
    if studio_comp == "open_footing":
        return max(1.0, float(p.get("ftY") or 8200.0) / 1000.0)
    if studio_comp == "pile_cap":
        return max(1.0, float(p.get("pcY") or 9000.0) / 1000.0)
    if studio_comp == "box_2cell":
        return max(1.0, float(p.get("barrel") or 10500.0) / 1000.0)
    if studio_comp == "pier_cap":
        return max(1.0, float(p.get("capW") or 1800.0) / 1000.0)
    if studio_comp == "cross_girder":
        return max(0.3, float(p.get("cgW") or p.get("cgB") or 350.0) / 1000.0)
    if studio_comp in ("tbeam_3g", "psci_girder"):
        return max(0.25, float(p.get("webB") or 350.0) / 1000.0)
    if studio_comp == "psc_box_1cell":
        return max(1.0, float(p.get("deckW") or 12000.0) / 1000.0)
    if studio_comp == "pier_circ":
        return max(1.0, PI * float(p.get("dia") or 1400.0) / 1000.0)
    if studio_comp == "pier_rect":
        return max(1.0, 2.0 * (float(p.get("bx") or 1200.0) + float(p.get("by") or 1000.0)) / 1000.0)
    if studio_comp == "well_caisson":
        return max(2.0, PI * float(p.get("wellDia") or 7000.0) / 1000.0)
    return 1.0


def _build_pile_demand_ctx(
    params: dict[str, Any],
    meta: dict[str, Any],
    bridge_comp: str,
    fck_mpa: float,
    fy_mpa: float,
    aud: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build real IRC:78 / IRC:SP:114 bored pile structural demand (from Civil NX pile_shaft_check or Stage-1 scour/seismic)."""
    pile_d = max(600.0, float((params or {}).get("pileDia") or 1200.0))
    zone_i = max(2, min(5, int(meta.get("seismic_zone") or 3)))
    is_ab = (bridge_comp == "abut_foundation") or (int(meta.get("n_spans") or 2) <= 1)
    scour_m = max(0.0, float(meta.get("scour_m") or 0.0)) * (0.5 if is_ab else 1.0)

    if isinstance(aud, dict) and isinstance(aud.get("pile_shaft_check"), dict):
        psc = aud["pile_shaft_check"]
        pu_p = float(psc.get("Pu_pile_kN") or 0.0)
        mu_p = float(psc.get("Mu_pile_kNm") or 0.0)
        vu_p = float(psc.get("Vu_pile_kN") or 0.0)
        if pu_p > 10.0 or mu_p > 10.0 or vu_p > 5.0:
            res = calc_bored_pile_structural_check(
                pu_p, mu_p, vu_p, pile_d, fck_mpa=fck_mpa, fy_mpa=fy_mpa, seismic_zone=zone_i, scour_m=scour_m
            )
            res["force_source"] = str(psc.get("force_source") or "civil_nx_pile_beamforce")
            return res

    span_m = max(6.0, float(meta.get("span_m") or 20.0))
    deck_w = max(4.5, float(meta.get("deck_w_m") or 10.5))
    h_sup = max(3.5, float(meta.get("abut_h_m") if is_ab else meta.get("pier_h_m") or 7.5))
    n_piles = int(meta.get("abut_n_piles") if is_ab else meta.get("pier_n_piles") or 0)
    if n_piles <= 0:
        n_piles = 6 if is_ab else 4
    zone_mult = {2: 0.75, 3: 1.00, 4: 1.35, 5: 1.80}.get(zone_i, 1.0)
    pu_sup = 1.45 * ((0.55 if is_ab else 1.00) * span_m * deck_w * 28.0 + (1200.0 if is_ab else 1800.0))
    ecc_fac = 1.22 if is_ab else (1.15 + 0.04 * max(0, zone_i - 2))
    pu_pile = (pu_sup * ecc_fac) / max(2, n_piles)
    h_lat = (
        (1.50 * (0.5 * 0.33 * 18.0 * (h_sup ** 2) + 0.33 * 21.6 * h_sup) * deck_w * 0.45)
        if is_ab
        else (0.045 * zone_mult * pu_sup)
    )
    vu_pile = max(45.0, h_lat / max(2, n_piles))
    l_fix_m = scour_m + max(2.0, 2.5 * (pile_d / 1000.0))
    mu_pile = max(vu_pile * l_fix_m * 0.55, 0.08 * pu_pile * (pile_d / 1000.0))
    res = calc_bored_pile_structural_check(
        pu_pile, mu_pile, vu_pile, pile_d, fck_mpa=fck_mpa, fy_mpa=fy_mpa, seismic_zone=zone_i, scour_m=scour_m
    )
    res["force_source"] = "stage1_scour_lateral_equilibrium"
    return res


def _compute_layer_demand(
    studio_comp: str,
    ly: dict[str, Any],
    all_layers: list[dict[str, Any]],
    params: dict[str, Any],
    stations: list[dict[str, Any]],
    fck_mpa: float,
    fy_mpa: float = 500.0,
    station_unit: str = "",
    bridge_comp: str = "",
    template_id: str = "",
    pile_ctx: dict[str, Any] | None = None,
    fos_steel: float = 1.0,
) -> tuple[float, float, str]:
    """Compute `(ast_load_req, ast_code_min, clause_note)` in the EXACT same unit as `_compute_layer_provision(ly)`.

    CRITICAL K-258 MATH RULE: `fos_steel` scales ALL demand targets AND code-minimums
    (`ast_req`, `asv_req`, `ast_min`, `asv_min`, `top_hog_req`, `bot_cnt`, etc.) BEFORE
    subtracting unscaled `peer_prov`! Never scales after subtraction!
    """
    try:
        _fs_v = float(fos_steel if fos_steel is not None else 1.0)
        fos_s = 1.0 if (isinstance(fos_steel, bool) or math.isnan(_fs_v) or math.isinf(_fs_v)) else round(max(1.0, min(2.0, _fs_v)), 2)
    except (TypeError, ValueError):
        fos_s = 1.0

    role = str(ly.get("role") or "main").lower()
    mode = str(ly.get("mode") or "spacing").lower()
    mark_l = str(ly.get("mark") or "").lower()
    desc_l = str(ly.get("desc") or "").lower()

    # Determine explicit unit of station demands (ZERO blind numeric threshold guessing!)
    su_l = str(station_unit or "").lower()
    if "/m" in su_l:
        st_is_per_m = True
    elif any(tok in su_l for tok in ("/girder", "/box", "/cap", "/diaph", "/pier", "/well")):
        st_is_per_m = False
    else:
        st_is_per_m = studio_comp in ("solid_slab", "box_2cell", "abutment", "pile_cap", "open_footing")

    w_conv_m = _effective_width_m_for_unit_conversion(studio_comp, params)

    def _to_layer_unit(val: float, want_per_m: bool) -> float:
        if val <= 0.0:
            return 0.0
        if want_per_m == st_is_per_m:
            return val
        return (val / w_conv_m) if want_per_m else (val * w_conv_m)

    bot_peak = max((float(s.get("ast_req_bot", 0.0)) for s in stations), default=1200.0)
    tot_eq_peak = max((float(s.get("ast_req_total_eq", s.get("ast_req_bot", 0.0))) for s in stations), default=bot_peak)
    top_peak = max((float(s.get("ast_req_top", 0.0)) for s in stations), default=0.0)
    sh_end = max(
        (float(s.get("asv_req_mm2_m", 0.0)) for s in stations if float(s.get("ratio", 0.5)) <= 0.26 or float(s.get("ratio", 0.5)) >= 0.74),
        default=max((float(s.get("asv_req_mm2_m", 0.0)) for s in stations), default=450.0),
    )
    sh_mid = max(
        (float(s.get("asv_req_mm2_m", 0.0)) for s in stations if 0.26 < float(s.get("ratio", 0.5)) < 0.74),
        default=round(0.45 * sh_end, 1),
    )

    bw = float(params.get("webB") or params.get("cgW") or params.get("cgB") or params.get("abT") or params.get("wallT") or 400.0)
    D_tot = float(
        params.get("girderD") or params.get("boxD") or params.get("capD") or params.get("cgD")
        or params.get("slD") or params.get("pcD") or params.get("ftD") or params.get("abT") or 1200.0
    )
    slab_t = float(params.get("slabT") or params.get("slD") or 225.0)
    fctm = 0.30 * (max(25.0, fck_mpa) ** (2.0 / 3.0))
    fy_eff = max(400.0, float(fy_mpa or 500.0))
    fyd_eff = fy_eff / 1.15
    rho_min_flex = max(0.0013, 0.26 * (fctm / fy_eff))
    is_sl06 = (template_id == "SL-06") or (
        studio_comp == "solid_slab" and any(str(x.get("role") or "").lower() in ("deck_tr_top", "deck_tr_bot") for x in all_layers)
    )

    # PT Tendons: honest ULS flexural demand (equivalent HYSD area)
    if role in ("pt_tendon", "prestress", "tendon"):
        return round(tot_eq_peak * fos_s, 1), round(max(1200.0, 0.50 * tot_eq_peak) * fos_s, 1), "IRC:112 Cl. 8.2 / IRC:18 PSC ULS Flexure"

    # Count companion flexural layers sharing primary tension
    bot_peers = [x for x in all_layers if str(x.get("role", "")).lower() in ("main", "curtailed") and x.get("visible", True) is not False]
    top_peers = [x for x in all_layers if str(x.get("role", "")).lower() in ("top_bar",) and x.get("visible", True) is not False]

    # 1. Transverse Shear Stirrups, Ties, Spirals & Composite Interface Loops
    if _is_stirrup_role(studio_comp, role):
        rho_w_min = 0.072 * math.sqrt(max(25.0, fck_mpa)) / fy_eff
        bw_shear = (2.0 * float(params.get("webT", 420.0))) if studio_comp == "psc_box_1cell" else min(bw, 1000.0)
        asv_min = max(320.0, rho_w_min * min(bw_shear, 600.0) * 1000.0) * fos_s
        sh_end_s = sh_end * fos_s
        if studio_comp == "pile_cap" and (mark_l.startswith("pp") or "pile" in desc_l or "spiral" in desc_l):
            # IRC:78 Cl. 709.3.2 & IRC:SP:114 Bored Pile Helical Spiral: volumetric confinement rho_s = 4*A_sp/(D_c*s) + pile shaft shear (NOT pile cap slab shear!)
            pile_d = max(600.0, float(params.get("pileDia") or 1200.0))
            pctx = pile_ctx or calc_bored_pile_structural_check(2200.0, 350.0, 140.0, pile_d, fck_mpa=fck_mpa, fy_mpa=fy_eff, seismic_zone=3, scour_m=0.0)
            asv_pile_min = max(450.0, float(pctx.get("asv_s_conf_min_mm2_m") or (0.5 * 0.002 * max(300.0, pile_d - 150.0) * 1000.0))) * fos_s
            asv_pile_req = max(asv_pile_min, float(pctx.get("asv_s_pile_req_mm2_m") or 0.0) * fos_s)
            rho_s_pct = float(pctx.get("rho_s_req") or 0.002) * 100.0
            return round(asv_pile_req, 1), round(asv_pile_min, 1), f"IRC:78 Cl. 709.3.2 / IRC:SP:114 Pile Helical Spiral (ρs≥{rho_s_pct:.2f}% + Shaft Shear)"
        if role in ("hinge_hoop", "diamond_tie"):
            asv_min_h = max(asv_min, 520.0 * fos_s)
            load_v = max(sh_end_s * 0.65, asv_min_h)
            return round(load_v, 1), round(asv_min_h, 1), "IRC:112 Cl. 17.2 / IRC:SP:114 Seismic Confinement"
        if role == "shear_loop":
            # IRC:112 Cl. 10.3.4 Composite Deck-to-Girder Interface Shear Connectors
            asv_int_min = max(340.0, 0.0012 * min(bw_shear, 500.0) * 1000.0) * fos_s
            return round(max(0.72 * sh_end_s, asv_int_min), 1), round(asv_int_min, 1), "IRC:112 Cl. 10.3.4 Composite Interface Shear"
        if role in ("cap_tie", "ped_tie"):
            asv_c_min = max(340.0, rho_w_min * min(bw, 500.0) * 1000.0) * fos_s
            return round(max(asv_c_min, 0.55 * sh_end_s), 1), round(asv_c_min, 1), "IRC:112 Cl. 16.5.2 Cap / Pedestal Shear Ties"
        if studio_comp == "pier_cap" and role == "step_hanger":
            v_pk_cap = max((float(s.get("Vu_kN", 0.0)) for s in stations), default=1800.0)
            cap_l_m_eff = max(2.0, 0.75 * float(params.get("capL") or 9200.0) / 1000.0)
            st_chk_h = calc_irc112_stepped_pier_cap_check(
                v_pk_cap,
                float(params.get("capL") or 9200.0),
                float(params.get("capW") or 2600.0),
                float(params.get("capD") or 1500.0),
                float(params.get("capStepH") or 600.0),
                fck_mpa=fck_mpa, fy_mpa=fy_eff,
            )
            asv_hang_m = max(asv_min, (float(st_chk_h["ast_hang_req_mm2"]) / cap_l_m_eff) * fos_s)
            return round(asv_hang_m, 1), round(asv_min, 1), "IRC:112 Cl. 10.6 Step-Riser Suspension Hanger (F_hang = V_high_bench)"
        if studio_comp == "pier_cap" and role in ("tie_high", "tie_low"):
            return round(max(0.55 * sh_end_s, asv_min), 1), round(asv_min, 1), "IRC:112 Cl. 10.3.2 Stepped Pier Cap Bench Shear Stirrups"
        return round(sh_end_s, 1), round(asv_min, 1), "IRC:112 Cl. 10.3.2 Shear Stirrups (End & Mid)"

    # 2. PSC / Composite Deck Slab SL-06 Specific Transverse Main & Longitudinal Distribution Roles
    if is_sl06:
        d_eff_sl = max(140.0, slab_t - 40.0 - 8.0)
        ast_min_sl = max(rho_min_flex * 1000.0 * d_eff_sl, 340.0) * fos_s
        if role == "deck_tr_top":
            req_t = max(_to_layer_unit(top_peak, True), 0.90 * _to_layer_unit(bot_peak, True)) * fos_s
            return round(req_t, 1), round(ast_min_sl, 1), "IRC:112 Deck Slab Top Transverse Hogging (Class 70R)"
        if role == "deck_tr_bot":
            req_b = _to_layer_unit(bot_peak, True) * fos_s
            return round(req_b, 1), round(ast_min_sl, 1), "IRC:112 Deck Slab Bottom Transverse Sagging (Class 70R)"
        if role in ("main", "curtailed"):
            # SL-06 d4 (bot) & d2 (top) are LONGITUDINAL DISTRIBUTION mats (>= 20% of transverse main per IRC:112 Cl. 16.6.1.1)
            gov_tr = max(_to_layer_unit(bot_peak, True), _to_layer_unit(top_peak, True)) * fos_s
            req_dist = max(0.20 * gov_tr, ast_min_sl)
            return round(req_dist, 1), round(ast_min_sl, 1), "IRC:112 Cl. 16.6.1.1 Deck Longitudinal Distribution (≥20% Main)"

    # 3. Pier Cap (PC-01..PC-05): Primary Tension Is TOP CANTILEVER HOGGING (PC1/PC1A/PC1B + PC2), Soffit Is PC3 curtailed!
    if studio_comp == "pier_cap":
        cap_w = float(params.get("capW") or 1800.0)
        d_cap = max(500.0, float(params.get("capD") or 1500.0) - 75.0)
        # Scale demand targets & code-minimum BEFORE subtracting unscaled peer_prov!
        ast_min_cap = max(rho_min_flex * cap_w * d_cap, 1200.0) * fos_s
        top_hog_req = _to_layer_unit(max(top_peak, bot_peak), mode != "count") * fos_s
        bot_sof_req = _to_layer_unit(min(bot_peak, 0.40 * max(top_peak, bot_peak)), mode != "count") * fos_s
        if role == "main_high":
            low_prov = sum(_compute_layer_provision(x, studio_comp, fy_eff)[0] for x in all_layers if str(x.get("role", "")).lower() == "main_low" and x.get("visible", True) is not False)
            ast_load = max(0.58 * top_hog_req, top_hog_req - low_prov) if low_prov > 0 else top_hog_req
            return round(ast_load, 1), round(0.55 * ast_min_cap, 1), "IRC:112 Stepped Pier Cap High-Bench Top Hogging (2 Layers)"
        if role == "main_low":
            high_prov = sum(_compute_layer_provision(x, studio_comp, fy_eff)[0] for x in all_layers if str(x.get("role", "")).lower() == "main_high" and x.get("visible", True) is not False)
            ast_load = max(0.42 * top_hog_req, top_hog_req - high_prov) if high_prov > 0 else (0.50 * top_hog_req)
            return round(ast_load, 1), round(0.45 * ast_min_cap, 1), "IRC:112 Stepped Pier Cap Low-Bench Top Hogging (Ld Anchored, d_eff_low)"
        if role == "step_u_bar":
            v_pk_cap = max((float(s.get("Vu_kN", 0.0)) for s in stations), default=1800.0)
            cap_l_m_eff = max(2.0, 0.75 * float(params.get("capL") or 9200.0) / 1000.0)
            st_chk_u = calc_irc112_stepped_pier_cap_check(
                v_pk_cap,
                float(params.get("capL") or 9200.0),
                cap_w,
                float(params.get("capD") or 1500.0),
                float(params.get("capStepH") or 600.0),
                fck_mpa=fck_mpa, fy_mpa=fy_eff,
            )
            # Each U-bar provides 2 horizontal legs (top & bottom of raised shelf); provision is per leg/m
            ast_u_min = max(360.0, 0.0012 * 1000.0 * min(600.0, float(params.get("capStepH") or 600.0))) * fos_s
            ast_u_load = max(ast_u_min, (0.5 * float(st_chk_u["ast_tie_req_mm2"]) / cap_l_m_eff) * fos_s)
            return round(ast_u_load, 1), round(ast_u_min, 1), "IRC:112 Cl. 10.6 / Cl. 10.3.4 Step-Face Horizontal Tie & Shear-Friction U-Bar"
        if role == "main":
            peer_top = sum(_compute_layer_provision(x, studio_comp, fy_eff)[0] for x in top_peers if x is not ly and str(x.get("mode", "")).lower() == "count")
            ast_load = max(0.60 * top_hog_req, top_hog_req - peer_top) if peer_top > 0 else top_hog_req
            return round(ast_load, 1), round(ast_min_cap, 1), "IRC:112 Pier Cap Top Cantilever Hogging (Layer-1)"
        if role == "top_bar":
            main_top_prov = sum(_compute_layer_provision(x, studio_comp, fy_eff)[0] for x in all_layers if str(x.get("role", "")).lower() == "main" and x.get("visible", True) is not False)
            ast_load = max(0.30 * top_hog_req, top_hog_req - main_top_prov)
            return round(ast_load, 1), round(0.40 * ast_min_cap, 1), "IRC:112 Pier Cap Top Cantilever Hogging (Layer-2)"
        if role == "curtailed":
            return round(bot_sof_req, 1), round(0.45 * ast_min_cap, 1), "IRC:112 Pier Cap Bottom Soffit Flexure"

    # 4. Open Footing / Sloped Raft (OF-01): f2 (main)=Toe Bot, f4 (curtailed)=Heel Top, f1/f3=Longitudinal Dist!
    if studio_comp == "open_footing":
        d_ft = max(350.0, min(D_tot, 1400.0) - 90.0)
        ast_min_ft = max(rho_min_flex * 1000.0 * min(d_ft, 900.0), 480.0) * fos_s
        bot_m = _to_layer_unit(bot_peak, True) * fos_s
        top_m = _to_layer_unit(top_peak, True) * fos_s
        if role == "main":
            return round(bot_m, 1), round(ast_min_ft, 1), "IRC:78 / IRC:112 Footing Bottom Main Flexure (Toe)"
        if role == "curtailed":
            # OF-01 f4 is Top Transverse Sloped Haunch Main U-Mat -> MUST check against Heel top_peak!
            req_top = top_m if top_peak > 10.0 else (0.50 * bot_m)
            return round(req_top, 1), round(ast_min_ft, 1), "IRC:78 / IRC:112 Footing Top Main Flexure (Heel Overburden)"
        if role in ("deck_tr", "top_bar"):
            gov_ft = max(bot_m, top_m)
            return round(max(0.20 * gov_ft, ast_min_ft * 0.70), 1), round(ast_min_ft * 0.65, 1), "IRC:112 Footing Distribution Mat (≥20% Main)"
        if role == "skin" and ("starter" in desc_l or mark_l.startswith("s1")):
            return round(max(bot_m * 0.65, ast_min_ft), 1), round(ast_min_ft, 1), "IRC:78 Abutment Stem Starter Dowels"

    # 5. Pile Cap & Bored Piles (PL-01): F1/F2 Bottom Mats, F3/F4 Top Mats, PP1 Bored Pile Verticals (>= 0.4% Ag)!
    if studio_comp == "pile_cap":
        d_pc = max(500.0, min(D_tot, 1600.0) - 95.0)
        ast_min_pc = max(rho_min_flex * 1000.0 * min(d_pc, 950.0), 550.0) * fos_s
        bot_m = _to_layer_unit(bot_peak, True) * fos_s
        top_m = _to_layer_unit(top_peak, True) * fos_s
        if role == "skin" and mode == "count" and (mark_l.startswith("pp") or "pile" in desc_l):
            # IRC:78 Cl. 709.3.2 & IRC:SP:114 Bored Pile P-M Longitudinal Steel (real Pu + seismic/scour Mu, min 0.4% Ag / 0.8% Seismic/Scour!)
            pile_d = max(600.0, float(params.get("pileDia") or 1200.0))
            ag_pile = PI * pile_d * pile_d / 4.0
            pctx = pile_ctx or calc_bored_pile_structural_check(2200.0, 350.0, 140.0, pile_d, fck_mpa=fck_mpa, fy_mpa=fy_eff, seismic_zone=3, scour_m=0.0)
            ast_pile_min = max(0.004 * ag_pile, float(pctx.get("ast_pile_min_mm2") or (0.004 * ag_pile))) * fos_s
            ast_pile_load = max(ast_pile_min, float(pctx.get("ast_pile_req_mm2") or 0.0) * fos_s)
            min_pct = float(pctx.get("min_rho_pile") or 0.004) * 100.0
            min_tag = "0.4% Ag / 0.8% Seismic-Scour" if min_pct >= 0.79 else "0.4% Ag"
            return round(ast_pile_load, 1), round(ast_pile_min, 1), f"IRC:78 Cl. 709.3.2 Bored Pile P-M (Min {min_tag}, Ø{int(pile_d)}mm)"
        if role == "main":
            return round(bot_m, 1), round(ast_min_pc, 1), "IRC:78 Pile Cap Bottom X-Dir Main (Strut-Tie)"
        if role == "deck_tr":
            return round(max(0.85 * bot_m, ast_min_pc), 1), round(ast_min_pc, 1), "IRC:78 Pile Cap Bottom Y-Dir Main (Strut-Tie)"
        if role in ("curtailed", "top_bar"):
            return round(max(top_m, 0.25 * bot_m), 1), round(0.50 * ast_min_pc, 1), "IRC:78 Pile Cap Top Uplift & Shrinkage Mat"

    # 5B. Well Caisson (WL-01..WL-04): Well Cap Flexure (`WL5`/`WL6`) & Well Curb Hoop Tension (`WL7`)
    if studio_comp == "well_caisson" and role in ("deck_tr", "top_bar", "curb_diag"):
        w_dia = max(3000.0, float(params.get("wellDia") or 7000.0))
        st_t = max(500.0, float(params.get("steinT") or params.get("steiningT") or 1100.0))
        cap_d_w = max(1000.0, float(params.get("capD") or 1800.0))
        pu_w_pk = max((float(s.get("Pu_kN", 0.0)) for s in stations), default=14500.0) or 14500.0
        mu_w_pk = max((max(float(s.get("Mu_pos_kNm", 0.0)), float(s.get("Mu_neg_kNm", 0.0))) for s in stations), default=5200.0) or 5200.0
        wc_info = calc_irc78_well_cap_and_curb_checks(pu_w_pk, mu_w_pk, w_dia, st_t, cap_d_w, fck_mpa=fck_mpa, fy_mpa=fy_eff)
        if role in ("deck_tr", "top_bar"):
            ast_cap_r = max(650.0, float(wc_info["well_cap"]["ast_req_mm2_m"])) * fos_s
            ast_cap_min = max(rho_min_flex * 1000.0 * min(1000.0, cap_d_w - 95.0), 550.0) * fos_s
            return round(ast_cap_r, 1), round(ast_cap_min, 1), "IRC:78 Cl. 708.5 Solid Well Cap Flexural Mat"
        if role == "curb_diag":
            t_curb = float(wc_info["well_curb"]["T_hoop_kN"])
            ast_curb_base = max(t_curb * 1000.0 / max(300.0, fyd_eff), 0.0015 * st_t * 1500.0)
            ast_curb_tot = ast_curb_base * fos_s
            return round(ast_curb_tot, 1), round(max(1800.0, 0.55 * ast_curb_base) * fos_s, 1), "IRC:78 Cl. 708.3.4 Well Curb Sinking & Cutting-Edge Steel"

    # 6. Box Culvert (BX-01): Wall Verticals (`C3` role="tie") & Support Cross-Links (`C6` role="link")
    if studio_comp == "box_2cell":
        wt = max(250.0, float(params.get("wallT") or 450.0))
        d_bx = max(180.0, wt - 60.0)
        ast_min_bx = max(rho_min_flex * 1000.0 * d_bx, 420.0) * fos_s
        bot_m = _to_layer_unit(bot_peak, True) * fos_s
        top_m = _to_layer_unit(top_peak, True) * fos_s
        if role == "tie":
            return round(max(0.65 * max(bot_m, top_m), ast_min_bx), 1), round(ast_min_bx, 1), "IRC:112 Box Culvert Wall Vertical Flexure"
        if role == "link" and ("shear" in desc_l or mark_l == "c6"):
            return round(max(sh_end, 340.0) * fos_s, 1), round(320.0 * fos_s, 1), "IRC:112 Box Culvert Support Shear Links"

    # 7. Abutment (AB-01): Stem Earth/Front Vert + Horz Dist + Dirt Wall + Return Wall
    if studio_comp == "abutment":
        ab_t = max(450.0, float(params.get("abT") or 1000.0))
        ab_h_m = max(3.5, float(params.get("abH") or 7200.0) / 1000.0)
        bot_m = _to_layer_unit(bot_peak, True) * fos_s
        ast_min_ab_v = max(0.0012 * 1000.0 * min(ab_t, 1200.0), 480.0) * fos_s
        if role == "main":
            return round(bot_m, 1), round(ast_min_ab_v, 1), "IRC:78 / IRC:112 Abutment Earth-Face Stem Vertical"
        if role == "curtailed":
            return round(max(0.30 * bot_m, ast_min_ab_v), 1), round(ast_min_ab_v, 1), "IRC:112 Cl. 16.6.2 Abutment Front-Face Stem Vertical"
        if role in ("earth_horz", "front_horz"):
            ast_h_req = max(0.25 * bot_m if role == "earth_horz" else 0.15 * bot_m, 0.0010 * 1000.0 * min(ab_t, 1000.0) * fos_s, 360.0 * fos_s)
            ast_h_min = max(0.0010 * 1000.0 * min(ab_t, 800.0), 340.0) * fos_s
            return round(ast_h_req, 1), round(ast_h_min, 1), "IRC:112 Cl. 16.6.2 Abutment Horizontal Dist. (≥25% Main)"
        if role == "haunch" and ("dirt" in desc_l or mark_l == "d1"):
            # Dirt wall cantilever active earth pressure + braking (h_dw ~ 2.4 m, t_dw ~ 350 mm)
            m_dw = 1.50 * (0.33 * 18.0 * (2.4 ** 3) / 6.0 + 0.33 * 21.6 * (2.4 ** 2) / 2.0 + 20.0 * 2.4)
            ast_dw = (m_dw * 1.0e6) / max(1.0, fyd_eff * 0.85 * 290.0)
            return round(max(ast_dw, 520.0) * fos_s, 1), round(450.0 * fos_s, 1), "IRC:6 / IRC:78 Dirt Wall Cantilever Earth Pressure"
        if role == "ret_vert":
            # Return wall cantilever active earth pressure (h_ret ~ 0.65 * abH, t_ret ~ 450 mm)
            h_ret = max(2.5, min(6.0, 0.60 * ab_h_m))
            m_ret = 1.50 * (0.33 * 18.0 * (h_ret ** 3) / 6.0 + 0.33 * 21.6 * (h_ret ** 2) / 2.0)
            ast_ret = (m_ret * 1.0e6) / max(1.0, fyd_eff * 0.85 * 390.0)
            return round(max(ast_ret, 650.0) * fos_s, 1), round(520.0 * fos_s, 1), "IRC:78 Return Wall Cantilever Vertical Steel"
        if role == "ret_horz":
            return round(max(0.25 * 950.0, 480.0) * fos_s, 1), round(420.0 * fos_s, 1), "IRC:112 Cl. 16.6.2 Return Wall Horizontal Distribution"

    # 8. General Main Flexural / Axial Steel
    if role == "main":
        if mode == "count":
            other_bot_prov = sum(_compute_layer_provision(x, studio_comp, fy_eff)[0] for x in bot_peers if x is not ly and str(x.get("mode", "")).lower() == "count")
            # Scale demand target BEFORE subtracting unscaled peer_prov!
            bot_cnt = _to_layer_unit(bot_peak, False) * fos_s
            ast_load = max(0.55 * bot_cnt, bot_cnt - other_bot_prov) if other_bot_prov > 0 else bot_cnt
            if studio_comp in ("pier_circ", "pier_rect", "well_caisson"):
                if studio_comp == "pier_circ":
                    ag = PI * (float(params.get("dia", 1400)) ** 2) / 4.0
                elif studio_comp == "well_caisson":
                    ro_w = 0.5 * float(params.get("wellDia", 7000))
                    ri_w = max(500.0, ro_w - float(params.get("steinT", 1100)))
                    ag = PI * (ro_w * ro_w - ri_w * ri_w)
                else:
                    ag = float(params.get("bx", 1200)) * float(params.get("by", 1000))
                inner_prov = sum(
                    _compute_layer_provision(x, studio_comp, fy_eff)[0]
                    for x in all_layers
                    if str(x.get("role", "")).lower() == "inner_ring" and x.get("visible", True) is not False
                )
                min_rho_c = 0.0012 if studio_comp == "well_caisson" else 0.008
                ast_min_tot = max(min_rho_c * ag, 1600.0) * fos_s
                ast_min = max(ast_min_tot - inner_prov, 0.70 * ast_min_tot)
                ast_load_p = max(bot_cnt - inner_prov, 0.72 * bot_cnt) if inner_prov > 0 else bot_cnt
                cl_s = "IRC:78 Cl. 708.2.5 Well Steining Min 0.12% Ag" if studio_comp == "well_caisson" else "IRC:112 Cl. 16.2 Pier Min 0.8% Ag"
                return round(max(ast_load_p, ast_min), 1), round(ast_min, 1), cl_s
            ast_min = max(rho_min_flex * bw * max(300.0, D_tot - 60.0), 800.0) * fos_s
            return round(ast_load, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.1.1 Main Flexure"
        # Spacing mode (solid slab / box culvert): exact unit conversion!
        ast_load_m = _to_layer_unit(bot_peak, True) * fos_s
        eff_t = min(D_tot, 1000.0)
        ast_min_m = max(rho_min_flex * 1000.0 * max(180.0, eff_t - 60.0), 450.0) * fos_s
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 / IRC:78 Main Tension per m"

    # 9. Curtailed / Secondary Flexural Steel
    if role == "curtailed":
        if mode == "count":
            # Scale demand target BEFORE subtracting unscaled peer_prov!
            bot_cnt = _to_layer_unit(bot_peak, False) * fos_s
            main_prov = sum(_compute_layer_provision(x, studio_comp, fy_eff)[0] for x in bot_peers if x is not ly and str(x.get("mode", "")).lower() == "count")
            ast_load = max(0.0, bot_cnt - main_prov)
            ast_min = max(0.25 * rho_min_flex * bw * max(300.0, D_tot - 60.0), 600.0) * fos_s
            return round(ast_load, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.1 Curtailed Midspan Tension"
        bot_m = _to_layer_unit(bot_peak, True) * fos_s
        top_m = _to_layer_unit(top_peak, True) * fos_s
        ast_load_m = top_m if top_peak > 10.0 else (0.55 * bot_m)
        ast_min_m = max(0.0012 * 1000.0 * min(D_tot, 800.0), 420.0) * fos_s
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 Secondary / Opposite-Face Flexure"

    # 10. Top Hogging / Continuity Bars
    if role in ("top_bar", "deck_cont"):
        if mode == "count":
            share = max(1, len(top_peers))
            ast_load = (_to_layer_unit(top_peak, False) / share) * fos_s
            ast_min = max(0.0010 * bw * max(300.0, D_tot - 60.0), 450.0) * fos_s
            return round(ast_load, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.1 Top Hogging / Hanger"
        ast_load_m = _to_layer_unit(top_peak, True) * fos_s
        ast_min_m = max(0.0012 * 1000.0 * min(slab_t, 500.0), 360.0) * fos_s
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 Top Continuity / Crack Control"

    # 11. Transverse Deck Slab / Distribution Steel (`deck_tr`, `deck_tr_top`, `deck_tr_bot`)
    if role in ("deck_tr", "deck_tr_top", "deck_tr_bot"):
        d_sl = max(140.0, slab_t - 45.0)
        ast_min_m = max(rho_min_flex * 1000.0 * d_sl, 340.0) * fos_s
        if studio_comp == "tbeam_3g":
            # T-Beam integral deck slab transverse wheel-load bending from actual girder spacing!
            sp_tb = max(1.6, float(params.get("deckW") or 9500.0) / 1000.0 / max(2, int(params.get("nGirders") or 3)))
            w_dl_tb = 1.35 * (slab_t / 1000.0 * 25.0) + 1.75 * (0.065 * 22.0)
            b_eff_tb = max(1.5, 0.85 + 2.0 * 0.065 + 0.55 * sp_tb)
            m_tr_tb = max(28.0, w_dl_tb * sp_tb * sp_tb / 10.0 + 1.50 * 0.80 * (125.0 * sp_tb / 4.0) / b_eff_tb)
            ast_load_m = max(ast_min_m, ((m_tr_tb * 1.0e6) / max(1.0, fyd_eff * 0.88 * d_sl)) * fos_s)
        elif studio_comp == "solid_slab":
            if bridge_comp == "deck_slab":
                ast_load_m = max(_to_layer_unit(bot_peak, True) * fos_s, _to_layer_unit(top_peak, True) * fos_s, ast_min_m)
            else:
                ast_load_m = max(0.20 * _to_layer_unit(bot_peak, True) * fos_s, ast_min_m)
        else:
            ast_load_m = max(0.20 * _to_layer_unit(bot_peak, True) * fos_s, 0.0020 * 1000.0 * d_sl * fos_s, ast_min_m)
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 Annex B-3 / Cl. 16.6 Deck Transverse Steel"

    # 12. Web Side-Face Skin & Deep-Beam Crack-Control Steel (IRC:112 Cl. 16.5.5)
    if role in ("skin", "eb_outer_skin", "earth_horz", "front_horz", "end_vert", "inner_ring", "cap_side"):
        if mode == "count":
            if D_tot > 1000.0 and studio_comp in ("tbeam_3g", "psci_girder", "psc_box_1cell", "pier_cap", "cross_girder"):
                # IRC:112 Cl. 16.5.5: side-face reinforcement >= 0.10% of web area bw*D when D > 1000 mm
                ast_min = max(0.0010 * bw * D_tot, 450.0) * fos_s
                return round(ast_min, 1), round(ast_min, 1), f"IRC:112 Cl. 16.5.5 Deep Web Skin (D={int(D_tot)}mm > 1000mm)"
            ast_min = max(0.0010 * bw * max(400.0, D_tot), 450.0) * fos_s
            return round(ast_min * 0.90, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.5 Side-Face Skin Steel"
        ast_min_m = max(0.0012 * 1000.0 * min(D_tot, 600.0), 340.0) * fos_s
        return round(ast_min_m * 0.95, 1), round(ast_min_m, 1), "IRC:112 Cl. 16.6.2 Horizontal / Skin Steel"

    # 13. Detailing, Haunch, Crash Barrier, Hairpin, Mesh & Edge Bars
    if mode == "count":
        ast_min = 380.0 * fos_s
        return round(ast_min * 0.9, 1), round(ast_min, 1), "IRC:112 / SP:34 Nominal Detailing Steel"
    ast_min_m = max(0.0012 * 1000.0 * min(slab_t, 350.0), 314.0) * fos_s
    return round(ast_min_m * 0.95, 1), round(ast_min_m, 1), "IRC:112 Cl. 16.5.2 Distribution / Detailing Min"


def _evaluate_layers_weight_kg(studio_comp: str, params: dict[str, Any], cover: float, layers: list[dict[str, Any]], pattern: str, cut_ratio: float, stirrup_zone: str) -> tuple[float, dict[str, float]]:
    """Compute exact 3D component steel weight and per-mark weight breakdown using canonical spray engine."""
    try:
        groups = compile_layers_to_spray_groups(studio_comp, params, cover, layers, pattern=pattern, cut_ratio=cut_ratio, stirrup_zone=stirrup_zone)
        ev = evaluate_spray_groups_3d(studio_comp, params, cover, groups)
        tot_kg = float(ev.get("total_steel_kg") or 0.0)
        by_mark: dict[str, float] = {}
        for row in (ev.get("bbs_rows") or []):
            mk = str(row.get("mark") or "")
            by_mark[mk] = by_mark.get(mk, 0.0) + float(row.get("total_kg") or row.get("wt_kg") or 0.0)
        return round(tot_kg, 2), by_mark
    except Exception:
        return 0.0, {}


def _propose_bar_change(
    studio_comp: str,
    ly: dict[str, Any],
    all_layers: list[dict[str, Any]],
    layer_idx: int,
    params: dict[str, Any],
    cover: float,
    pattern: str,
    cut_ratio: float,
    stirrup_zone: str,
    ast_prov: float,
    ast_req: float,
    base_comp_kg: float,
    asv_mid_req: float = 0.0,
    max_stirrup_pitch_mm: float = 300.0,
    fy_mpa: float = 500.0,
    peer_check_ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Find the single cleanest, safest dia or spacing change for this exact bar layer (incl. stirrup mid-zone!)."""
    cns = _layer_role_constraints(studio_comp, str(ly.get("role") or "main"))
    if cns["locked"]:
        return {"status": "LOCKED", "action": None}

    dia_now = int(round(float(ly.get("dia") or 16)))
    mode = str(ly.get("mode") or "spacing").lower()
    is_stirrup = cns["kind"] == "stirrup"
    sp_now = int(round(float((ly.get("endPitchMm") if is_stirrup else ly.get("qty")) or 150)))
    mid_now = int(round(float(ly.get("midPitchMm") or sp_now))) if is_stirrup else sp_now

    dc_now = ast_req / max(1.0, ast_prov)
    if is_stirrup:
        asv_mid_now, mp_now = _compute_stirrup_mid_provision(ly, studio_comp)
        dc_mid_now = (asv_mid_req / max(1.0, asv_mid_now)) if asv_mid_req > 0 else 0.0
        if mp_now > max_stirrup_pitch_mm + 0.5:
            dc_mid_now = max(dc_mid_now, mp_now / max(100.0, max_stirrup_pitch_mm))
        dc_now = max(dc_now, dc_mid_now)

    def _eval_candidate(new_dia: int, new_sp: int, change_kind: str, change_label: str, force_mid_sp: int | None = None, new_legs: int | None = None) -> dict[str, Any]:
        cand_ly = copy.deepcopy(ly)
        cand_ly["dia"] = new_dia
        cand_ly["altDia"] = 0
        if is_stirrup and new_legs is not None:
            cand_ly["legs"] = max(2, int(new_legs))
        if is_stirrup:
            cand_ly["endPitchMm"] = new_sp
            cand_ly["qty"] = new_sp
            if force_mid_sp is not None:
                cand_mid = max(new_sp, min(int(max_stirrup_pitch_mm), force_mid_sp))
            else:
                cand_mid = max(new_sp, min(int(min(250, max_stirrup_pitch_mm)), int(round((new_sp * 1.4) / 25.0) * 25))) if mid_now > sp_now else new_sp
            # Ensure midPitchMm also satisfies mid-span shear requirement!
            if asv_mid_req > 0:
                cand_ly["midPitchMm"] = cand_mid
                am_p, _ = _compute_stirrup_mid_provision(cand_ly, studio_comp)
                if am_p < asv_mid_req * 1.01:
                    for ms_try in sorted(cns["spacings"], reverse=True):
                        if ms_try <= int(max_stirrup_pitch_mm) and ms_try >= new_sp:
                            cand_ly["midPitchMm"] = ms_try
                            am_t, _ = _compute_stirrup_mid_provision(cand_ly, studio_comp)
                            if am_t >= asv_mid_req * 1.01:
                                break
                    else:
                        cand_ly["midPitchMm"] = new_sp
            else:
                cand_ly["midPitchMm"] = cand_mid
        elif mode == "spacing":
            cand_ly["qty"] = new_sp
        new_prov, unit_s, new_desc = _compute_layer_provision(cand_ly, studio_comp, fy_mpa)
        new_dc_end = ast_req / max(1.0, new_prov)
        new_dc_mid = 0.0
        if is_stirrup:
            am_new, mp_new = _compute_stirrup_mid_provision(cand_ly, studio_comp)
            if asv_mid_req > 0:
                new_dc_mid = asv_mid_req / max(1.0, am_new)
            if mp_new > max_stirrup_pitch_mm + 0.5:
                new_dc_mid = max(new_dc_mid, mp_new / max(100.0, max_stirrup_pitch_mm))
        new_dc = round(max(new_dc_end, new_dc_mid), 3)
        cand_layers = copy.deepcopy(all_layers)
        cand_layers[layer_idx] = cand_ly
        new_comp_kg, _ = _evaluate_layers_weight_kg(studio_comp, params, cover, cand_layers, pattern, cut_ratio, stirrup_zone)
        delta_kg = round(new_comp_kg - base_comp_kg, 1) if base_comp_kg > 0 and new_comp_kg > 0 else round((new_prov - ast_prov) / max(1.0, ast_prov) * 120.0, 1)
        return {
            "change_kind": change_kind,
            "change_label": change_label,
            "new_dia": new_dia,
            "new_legs": int(cand_ly["legs"]) if (is_stirrup and new_legs is not None) else None,
            "new_spacing": new_sp if (is_stirrup or mode == "spacing") else None,
            "new_endPitchMm": cand_ly.get("endPitchMm") if is_stirrup else None,
            "new_midPitchMm": cand_ly.get("midPitchMm") if is_stirrup else None,
            "new_qty": cand_ly.get("qty"),
            "new_provision_text": new_desc,
            "new_ast_prov": new_prov,
            "new_dc": new_dc,
            "delta_kg": delta_kg,
            "cost_delta_inr": round(delta_kg * STEEL_RATE_INR_PER_KG, 0),
            "_cand_ly": cand_ly,
        }

    def _peers_stay_safe_with(cand_ly_obj: dict[str, Any]) -> bool:
        if not peer_check_ctx or is_stirrup:
            return True
        cand_layers = copy.deepcopy(all_layers)
        cand_layers[layer_idx] = cand_ly_obj
        for p_idx, p_ly in enumerate(cand_layers):
            if p_idx == layer_idx or p_ly.get("visible", True) is False:
                continue
            p_role = str(p_ly.get("role") or "main").lower()
            if _is_stirrup_role(studio_comp, p_role):
                continue
            p_prov, _, _ = _compute_layer_provision(p_ly, studio_comp, fy_mpa)
            p_load, p_min, _ = _compute_layer_demand(
                studio_comp,
                p_ly,
                cand_layers,
                params,
                peer_check_ctx["stations"],
                peer_check_ctx["fck_c"],
                fy_mpa=fy_mpa,
                station_unit=peer_check_ctx["station_unit"],
                bridge_comp=peer_check_ctx["bridge_comp"],
                template_id=peer_check_ctx["template_id"],
                pile_ctx=peer_check_ctx.get("pile_ctx"),
                fos_steel=float(peer_check_ctx.get("fos_steel") or 1.0),
            )
            if max(p_load, p_min) / max(1.0, p_prov) > 0.95:
                return False
        return True

    def _strip_internal(ev_obj: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in ev_obj.items() if not k.startswith("_")}

    # CASE 1: LESS STEEL (DEFICIT -> D/C > 1.00) -> MUST INCREASE DIA, TIGHTEN SPACING, COMBO, OR UPGRADE LEGS (NEVER NO-OP LOOP)!
    # K-245 (v6.88.0): Target <= 0.96 first (with 0.99 fallback) so analytic Apply stays cleanly <= 1.00 under discrete 3D polyline slicing!
    if dc_now > 1.005:
        cands: list[dict[str, Any]] = []
        cands_tight: list[dict[str, Any]] = []
        # If ONLY mid-zone stirrup failed while end-zone passed, offer tightening midPitchMm cleanly!
        if is_stirrup and (ast_req / max(1.0, ast_prov)) <= 0.96:
            for ms in sorted(cns["spacings"], reverse=True):
                if ms < mid_now and ms >= sp_now and ms <= int(max_stirrup_pitch_mm):
                    ev = _eval_candidate(dia_now, sp_now, "tighten_spacing", f"Tighten mid-zone spacing {mid_now}→{ms} c/c", force_mid_sp=ms)
                    if ev["new_dc"] <= 0.96:
                        cands.append(ev)
                        break
                    elif ev["new_dc"] <= 0.99:
                        cands_tight.append(ev)
        for nd in cns["dias"]:
            if nd > dia_now:
                ev = _eval_candidate(nd, sp_now, "increase_dia", f"Increase dia {dia_now}→{nd} mm")
                if ev["new_dc"] <= 0.96:
                    cands.append(ev)
                    break
                elif ev["new_dc"] <= 0.99:
                    cands_tight.append(ev)
        if is_stirrup or mode == "spacing":
            for ns in sorted(cns["spacings"], reverse=True):
                if ns < sp_now:
                    ev = _eval_candidate(dia_now, ns, "tighten_spacing", f"Tighten spacing {sp_now}→{ns} c/c")
                    if ev["new_dc"] <= 0.96:
                        cands.append(ev)
                        break
                    elif ev["new_dc"] <= 0.99:
                        cands_tight.append(ev)
            # Also check combined (larger dia + optimal spacing) so heavy Pier Cap/Girder shear picks e.g. 4L-25Ø@100 (less congestion & lighter than 25Ø@75)!
            for nd in cns["dias"]:
                if nd > dia_now:
                    for ns in sorted(cns["spacings"], reverse=True):
                        if ns <= int(max_stirrup_pitch_mm):
                            ev = _eval_candidate(nd, ns, "increase_dia_and_spacing", f"Upgrade to {nd}Ø @ {ns} c/c")
                            if ev["new_dc"] <= 0.96:
                                cands.append(ev)
                                break
                            elif ev["new_dc"] <= 0.99:
                                cands_tight.append(ev)
        if not cands and cands_tight:
            cands = cands_tight
        if not cands:
            if not is_stirrup and mode == "count":
                # Already at max dia (e.g. 32Ø) -> safely increment bar count (e.g. 4 Nos -> 5 Nos)
                max_d = max(cns["dias"])
                cur_q = max(1, int(round(float(ly.get("qty") or 4))))
                need_q = max(cur_q + 1, int(math.ceil(cur_q * (ast_req / max(1.0, cur_q * _bar_area_mm2(max_d))) / 0.94)))
                cand_ly = copy.deepcopy(ly)
                cand_ly["dia"] = max_d
                cand_ly["altDia"] = 0
                cand_ly["qty"] = need_q
                new_prov, _, new_desc = _compute_layer_provision(cand_ly, studio_comp, fy_mpa)
                cand_layers = copy.deepcopy(all_layers)
                cand_layers[layer_idx] = cand_ly
                new_comp_kg, _ = _evaluate_layers_weight_kg(studio_comp, params, cover, cand_layers, pattern, cut_ratio, stirrup_zone)
                dkg = round(new_comp_kg - base_comp_kg, 1) if base_comp_kg > 0 and new_comp_kg > 0 else 180.0
                cands.append({
                    "change_kind": "increase_count",
                    "change_label": f"Increase to {need_q} Nos × {max_d}Ø",
                    "new_dia": max_d,
                    "new_legs": None,
                    "new_spacing": None,
                    "new_endPitchMm": None,
                    "new_midPitchMm": None,
                    "new_qty": need_q,
                    "new_provision_text": new_desc,
                    "new_ast_prov": new_prov,
                    "new_dc": round(ast_req / max(1.0, new_prov), 3),
                    "delta_kg": dkg,
                    "cost_delta_inr": round(dkg * STEEL_RATE_INR_PER_KG, 0),
                })
            elif is_stirrup:
                # Extreme shear: step up stirrup legs (e.g. 4L -> 6L -> 8L) so Apply ALWAYS clears D/C <= 0.99!
                cur_legs = max(2, int(round(float(ly.get("legs") or 2))))
                found_leg = False
                for try_legs in (cur_legs + 2, cur_legs + 4, 8):
                    if try_legs <= cur_legs or try_legs > 8:
                        continue
                    for nd in cns["dias"]:
                        if nd >= dia_now:
                            for ns in sorted(cns["spacings"], reverse=True):
                                if ns <= int(max_stirrup_pitch_mm):
                                    ev = _eval_candidate(nd, ns, "increase_legs", f"Upgrade to {try_legs}L-{nd}Ø @ {ns} c/c", new_legs=try_legs)
                                    if ev["new_dc"] <= 0.99:
                                        cands.append(ev)
                                        found_leg = True
                                        break
                            if found_leg:
                                break
                    if found_leg:
                        break
                if not cands:
                    max_d = max(cns["dias"])
                    min_s = min(cns["spacings"])
                    cands.append(_eval_candidate(max_d, min_s, "increase_legs", f"Upgrade to {min(8, cur_legs + 2)}L-{max_d}Ø @ {min_s} c/c", new_legs=min(8, cur_legs + 2)))
            else:
                max_d = max(cns["dias"])
                min_s = min(cns["spacings"]) if mode == "spacing" else sp_now
                cands.append(_eval_candidate(max_d, min_s, "increase_dia_and_spacing", f"Upgrade to {max_d}Ø" + (f" @ {min_s} c/c" if mode == "spacing" else "")))
        # Pick smallest safe weight increase
        best = min(cands, key=lambda c: (0 if c["new_dc"] <= 0.99 else 1, c["delta_kg"]))
        return {"status": "LESS", "action": _strip_internal(best)}

    # CASE 2: MORE STEEL (EXCESS -> check if reducing dia OR widening spacing stays strictly SAFE <= 0.94 AND keeps all coupled peer layers SAFE!)
    # K-245 (v6.88.0): 0.94 ceiling avoids trimming to 0.98 analytic which can become 1.01 under discrete 3D bar slicing!
    if dc_now < 0.86:
        cands = []
        # Prefer diameter step-down first (exact Kapil Sir example: "reduced in dia from 16 to 12")
        for nd in sorted(cns["dias"], reverse=True):
            if nd < dia_now:
                ev = _eval_candidate(nd, sp_now, "reduce_dia", f"Reduce dia {dia_now}→{nd} mm")
                if ev["new_dc"] <= 0.94 and ev["delta_kg"] < -1.0 and _peers_stay_safe_with(ev["_cand_ly"]):
                    cands.append(ev)
        # Also test spacing widening for spacing/stirrup bars
        if is_stirrup or mode == "spacing":
            for ns in sorted(cns["spacings"]):
                if ns > sp_now and ns <= int(max_stirrup_pitch_mm):
                    ev = _eval_candidate(dia_now, ns, "widen_spacing", f"Widen spacing {sp_now}→{ns} c/c")
                    if ev["new_dc"] <= 0.94 and ev["delta_kg"] < -1.0 and _peers_stay_safe_with(ev["_cand_ly"]):
                        cands.append(ev)
        if cands:
            # Pick maximum safe steel saving (ties prefer clean dia reduction)
            best = min(cands, key=lambda c: (c["delta_kg"], 0 if c["change_kind"] == "reduce_dia" else 1))
            return {"status": "MORE", "action": _strip_internal(best)}

    return {"status": "OPTIMAL", "action": None}


def build_bridge_bar_decision_board(
    payload: dict[str, Any],
    check_extra_fos: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the complete One-Place Tabular Bar-by-Bar Steel Decision Board across ALL active bridge components."""
    payload = payload if isinstance(payload, dict) else {}
    raw_fos = (
        check_extra_fos
        if isinstance(check_extra_fos, dict)
        else (payload.get("check_extra_fos") if isinstance(payload.get("check_extra_fos"), dict) else {})
    )
    targets, meta = _resolve_active_bridge_targets(payload)
    store_snap = get_store_snapshot()
    live_overrides = payload.get("studio_overrides") if isinstance(payload.get("studio_overrides"), dict) else {}

    active_run = payload.get("active_run") if isinstance(payload.get("active_run"), dict) else {}
    fs_summary = active_run.get("final_summary") if isinstance(active_run.get("final_summary"), dict) else {}
    seg_audit = fs_summary.get("segment_ast_audit") if isinstance(fs_summary.get("segment_ast_audit"), dict) else {}
    # Index MIDAS segment_ast_audit by BOTH (component_key, studio_comp) AND studio_comp so deck_slab & cross_girder_int NEVER collide!
    audit_by_pair: dict[tuple[str, str], dict[str, Any]] = {}
    audit_by_studio: dict[str, dict[str, Any]] = {}
    for c in (seg_audit.get("components") or []):
        if not isinstance(c, dict) or not c.get("studio_comp"):
            continue
        sc_a = str(c.get("studio_comp"))
        bk_a = str(c.get("component_key") or "")
        if bk_a:
            audit_by_pair[(bk_a, sc_a)] = c
        if sc_a not in audit_by_studio:
            audit_by_studio[sc_a] = c

    rows: list[dict[str, Any]] = []
    comp_summaries: list[dict[str, Any]] = []
    tot_current_kg = 0.0
    tot_potential_save_kg = 0.0
    tot_deficit_add_kg = 0.0
    n_less = 0
    n_more = 0
    n_opt = 0
    n_locked = 0

    stage = str(payload.get("stage") or ("post_midas" if (isinstance(active_run, dict) and (active_run.get("run_id") or active_run.get("final_summary"))) else "preliminary"))
    is_post_midas = stage.lower() in ("post_midas", "midas", "stage2")
    midas_design_ast = payload.get("midas_design_ast") if isinstance(payload.get("midas_design_ast"), dict) else None
    stage1_checks = payload.get("stage1_checks") if isinstance(payload.get("stage1_checks"), list) else None
    P_dict = payload.get("P") if isinstance(payload.get("P"), dict) else {}

    pref_map = meta.get("preferred_templates") if isinstance(meta.get("preferred_templates"), dict) else {}
    for sc, bk, p_ov, fck_c in targets:
        pref_tid = pref_map.get((sc, bk))
        live_ov_for_slot = live_overrides.get(bk) or (live_overrides.get(sc) if bk not in ("cross_girder_int", "abut_foundation") else None)
        tpl, tpl_src = _resolve_active_template_for_comp(sc, bk, store_snap, live_ov_for_slot, preferred_template_id=pref_tid)
        tpl_id_eff = str(tpl.get("base_template_id") or tpl.get("baseTemplateId") or tpl.get("id") or sc)
        st = tpl.get("studioState") if isinstance(tpl.get("studioState"), dict) else {}
        base_params = copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(sc) or {})
        if isinstance(st.get("params"), dict):
            base_params.update(st["params"])
        base_params.update(p_ov)
        if tpl_src == "live_studio" and (live_ov_for_slot or {}).get("cover") is not None:
            cov = float(live_ov_for_slot["cover"])
        elif meta.get("clear_cover") is not None:
            cov = float(meta["clear_cover"])
        else:
            cov = float(st.get("cover") or tpl.get("cover") or tpl.get("coverMm") or 50.0)
        fy_c = float(meta.get("fy_mpa") or 500.0)
        pat = str(st.get("activePattern") or tpl.get("pattern") or "alternate_curtailed")
        cut_r = float(st.get("cutRatio") or tpl.get("cutRatio") or 0.20)
        st_z = str(st.get("stirrupZone") or tpl.get("stirrupZone") or "zoned_3")
        layers = [copy.deepcopy(ly) for ly in (st.get("layers") or []) if isinstance(ly, dict) and ly.get("visible", True) is not False]

        # K-177 / K-216: Clean Preliminary vs Post-MIDAS provenance!
        # Preliminary stays cleanly Preliminary (unless explicit per-request map passed);
        # Post-MIDAS reads live MIDAS Civil NX FEA + live/uploaded MIDAS IRC:112 Design Ast!
        midas_ast = resolve_component_midas_ast(
            sc,
            active_run=(active_run if is_post_midas else None),
            explicit_map=midas_design_ast,
            bridge_comp=bk,
            include_uploaded_store=is_post_midas,
        )
        if is_post_midas:
            # Never cross-contaminate Abutment Foundation with Pier Foundation Civil NX forces when both share studio_comp!
            aud = audit_by_pair.get((bk, sc)) if bk in ("abut_foundation", "cross_girder_int") else (audit_by_pair.get((bk, sc)) or audit_by_studio.get(sc))
        else:
            aud = None
        st_forces = None
        ast_vetted = False
        force_source = "Awaiting MIDAS Run (Preliminary IRC:112)" if is_post_midas else "Preliminary IRC:112 / IRC:6 / IRC:78"
        if aud and isinstance(aud.get("stations"), list) and aud["stations"]:
            st_forces = [
                {
                    "ratio": float(s.get("ratio", 0.5)),
                    "mu_pos": float(s.get("Mu_pos_kNm", 0.0)),
                    "mu_neg": float(s.get("Mu_neg_kNm", 0.0)),
                    "vu": float(s.get("Vu_kN", 0.0)),
                    "pu": float(s.get("Pu_kN", 0.0)),
                }
                for s in aud["stations"]
            ]
            force_source = "MIDAS Civil NX 3D FEA → IRC:112"

        station_unit = ""
        n_piles_slot = int(meta.get("abut_n_piles") if (bk == "abut_foundation" or meta.get("n_spans", 2) <= 1) else meta.get("pier_n_piles") or 0)
        try:
            ast_eval = evaluate_studio_segment_ast({
                "component": sc,
                "bridge_component": bk,
                "params": base_params,
                "cover": cov,
                "fck_mpa": fck_c,
                "fy_mpa": fy_c,
                "continuous": meta["continuous"],
                "seismic_zone": meta["seismic_zone"],
                "bridge_span_m": meta["span_m"],
                "deck_w_m": meta["deck_w_m"],
                "abut_h_m": meta.get("abut_h_m"),
                "n_piles": n_piles_slot,
                "layers": layers,
                "station_forces": st_forces,
            })
            stations = ast_eval.get("stations") or []
            station_unit = str(ast_eval.get("unit") or "")
        except Exception:
            stations = []

        pile_ctx_c = _build_pile_demand_ctx(base_params, meta, bk, fck_c, fy_c, aud=aud) if sc == "pile_cap" else None

        if midas_ast:
            ast_vetted = True
            force_source = str(midas_ast.get("source_label") or "MIDAS Civil NX IRC:112 Design")
            if midas_ast.get("unit"):
                station_unit = str(midas_ast["unit"])
            m_sts = midas_ast.get("stations") or []
            if m_sts:
                stations = [
                    {
                        "ratio": float(ms.get("ratio", 0.5)),
                        "ast_req_bot": float(ms.get("ast_req_bot") or midas_ast.get("ast_req_bot_peak") or 0.0),
                        "ast_req_top": float(ms.get("ast_req_top") or midas_ast.get("ast_req_top_peak") or 0.0),
                        "asv_req_mm2_m": float(ms.get("asv_req_mm2_m") or midas_ast.get("asv_req_peak") or 0.0),
                    }
                    for ms in m_sts
                ]
            else:
                stations = [
                    {
                        "ratio": r_v,
                        "ast_req_bot": float(midas_ast.get("ast_req_bot_peak") or 0.0),
                        "ast_req_top": float(midas_ast.get("ast_req_top_peak") or 0.0),
                        "asv_req_mm2_m": float(midas_ast.get("asv_req_peak") or 0.0),
                    }
                    for r_v in (0.0, 0.25, 0.50, 0.75, 1.0)
                ]

        comp_kg, by_mark_kg = _evaluate_layers_weight_kg(sc, base_params, cov, layers, pat, cut_r, st_z)
        tot_current_kg += comp_kg
        if bk == "cross_girder_int":
            comp_disp = "Intermediate Cross Girder / Diaphragm (CG-03)"
        elif bk == "cross_girder" and str(tpl.get("id") or "") == "CG-01":
            comp_disp = "End Cross Girder / Diaphragm (CG-01)"
        elif bk == "abut_foundation":
            comp_disp = f"Abutment {COMP_DISPLAY_NAMES.get(sc, sc)}"
        elif bk == "foundation" and int(meta.get("n_spans") or 1) > 1:
            comp_disp = f"Pier {COMP_DISPLAY_NAMES.get(sc, sc)}"
        else:
            comp_disp = COMP_DISPLAY_NAMES.get(sc, sc)
        c_less = c_more = c_opt = 0

        # Effective depth for IRC:112 Cl. 16.5.2 max stirrup pitch = min(0.75*d, 300 mm)
        D_comp_mm = float(
            base_params.get("girderD") or base_params.get("boxD") or base_params.get("capD") or base_params.get("cgD")
            or base_params.get("slD") or base_params.get("pcD") or base_params.get("ftD") or base_params.get("abT") or 1000.0
        )
        max_st_pitch_comp = min(300.0, max(150.0, 0.75 * max(200.0, D_comp_mm - cov)))
        sh_mid_comp = max(
            (float(s.get("asv_req_mm2_m", 0.0)) for s in stations if 0.26 < float(s.get("ratio", 0.5)) < 0.74),
            default=0.0,
        )
        fos_steel_c = resolve_component_extra_fos(raw_fos, bk, "steel")
        working_layers = copy.deepcopy(layers)
        peer_ctx = {
            "stations": stations,
            "fck_c": fck_c,
            "station_unit": station_unit,
            "bridge_comp": bk,
            "template_id": tpl_id_eff,
            "pile_ctx": pile_ctx_c,
            "fos_steel": fos_steel_c,
        }

        for idx, ly in enumerate(layers):
            mark = str(ly.get("mark") or ly.get("id") or f"B{idx + 1}")
            ly_id = str(ly.get("id") or f"L{idx + 1}")
            desc = str(ly.get("desc") or ly.get("name") or ly.get("label") or ly.get("role") or mark)
            role = str(ly.get("role") or "main").lower()
            col_hex = str(ly.get("color") or "#ef4444")
            col_name = hex_to_3d_color_name(col_hex)
            is_st_ly = _is_stirrup_role(sc, role)

            ast_prov, unit_s, cur_text = _compute_layer_provision(ly, sc, fy_c)
            ast_load, ast_min, clause_ref = _compute_layer_demand(
                sc, ly, layers, base_params, stations, fck_c,
                fy_mpa=fy_c, station_unit=station_unit, bridge_comp=bk, template_id=tpl_id_eff,
                pile_ctx=pile_ctx_c, fos_steel=fos_steel_c,
            )
            if fos_steel_c > 1.0:
                ast_load_base, ast_min_base, _ = _compute_layer_demand(
                    sc, ly, layers, base_params, stations, fck_c,
                    fy_mpa=fy_c, station_unit=station_unit, bridge_comp=bk, template_id=tpl_id_eff,
                    pile_ctx=pile_ctx_c, fos_steel=1.0,
                )
            else:
                ast_load_base, ast_min_base = ast_load, ast_min
            ast_req = round(max(ast_load, ast_min), 1)
            ast_req_base = round(max(ast_load_base, ast_min_base), 1)
            dc_end = ast_req / max(1.0, ast_prov)
            dc_end_base = ast_req_base / max(1.0, ast_prov)

            # Mid-zone shear stirrup check (IRC:112 Cl. 10.3.2 & Cl. 16.5.2 max spacing <= min(0.75d, 300mm))
            mid_zone_info = None
            asv_mid_req_use = 0.0
            if is_st_ly:
                asv_mid_prov, mid_pitch_i = _compute_stirrup_mid_provision(ly, sc)
                if sc == "pile_cap" and (mark.lower().startswith("pp") or "pile" in desc.lower() or "spiral" in desc.lower()) and pile_ctx_c:
                    asv_mid_req_base = round(max(float(pile_ctx_c.get("asv_s_conf_min_mm2_m") or ast_min_base), 0.55 * float(pile_ctx_c.get("asv_s_pile_shear_mm2_m") or 0.0)), 1)
                    asv_mid_req_use = round(asv_mid_req_base * fos_steel_c, 1)
                elif role == "step_hanger":
                    asv_mid_req_base = round(ast_req_base, 1)
                    asv_mid_req_use = round(ast_req, 1)
                elif role in ("tie_high", "tie_low"):
                    asv_mid_req_base = round(max(0.55 * sh_mid_comp, ast_min_base), 1)
                    asv_mid_req_use = round(max(0.55 * sh_mid_comp * fos_steel_c, ast_min), 1)
                elif role == "shear_loop":
                    asv_mid_req_base = round(max(0.72 * sh_mid_comp, ast_min_base), 1)
                    asv_mid_req_use = round(max(0.72 * sh_mid_comp * fos_steel_c, ast_min), 1)
                elif role in ("hinge_hoop", "diamond_tie"):
                    asv_mid_req_base = round(max(0.65 * sh_mid_comp, ast_min_base), 1)
                    asv_mid_req_use = round(max(0.65 * sh_mid_comp * fos_steel_c, ast_min), 1)
                else:
                    asv_mid_req_base = round(max(sh_mid_comp, ast_min_base), 1)
                    asv_mid_req_use = round(max(sh_mid_comp * fos_steel_c, ast_min), 1)
                dc_mid = asv_mid_req_use / max(1.0, asv_mid_prov)
                dc_mid_base = asv_mid_req_base / max(1.0, asv_mid_prov)
                if mid_pitch_i > max_st_pitch_comp + 0.5:
                    pitch_dc = mid_pitch_i / max(100.0, max_st_pitch_comp)
                    dc_mid = max(dc_mid, pitch_dc)
                    dc_mid_base = max(dc_mid_base, pitch_dc)
                dc = round(max(dc_end, dc_mid), 3)
                dc_base = round(max(dc_end_base, dc_mid_base), 3)
                mid_zone_info = {
                    "mid_pitch_mm": mid_pitch_i,
                    "max_code_pitch_mm": int(round(max_st_pitch_comp)),
                    "asv_mid_prov": asv_mid_prov,
                    "asv_mid_req": asv_mid_req_use,
                    "dc_end": round(dc_end, 3),
                    "dc_mid": round(dc_mid, 3),
                    "status": "PASS" if dc_mid <= 1.005 else "FAIL",
                }
            else:
                dc = round(dc_end, 3)
                dc_base = round(dc_end_base, 3)

            excess_pct = round(((ast_prov - ast_req) / max(1.0, ast_req)) * 100.0, 1)

            prop = _propose_bar_change(
                sc, ly, working_layers, idx, base_params, cov, pat, cut_r, st_z,
                ast_prov, ast_req, comp_kg,
                asv_mid_req=asv_mid_req_use,
                max_stirrup_pitch_mm=max_st_pitch_comp,
                fy_mpa=fy_c,
                peer_check_ctx=peer_ctx,
            )
            status = prop["status"]
            act = prop["action"]
            if act and status in ("LESS", "MORE"):
                w_ly = working_layers[idx]
                if act.get("new_dia") is not None:
                    w_ly["dia"] = int(act["new_dia"])
                    w_ly["altDia"] = 0
                if act.get("new_legs") is not None and is_st_ly:
                    w_ly["legs"] = int(act["new_legs"])
                if act.get("new_endPitchMm") is not None:
                    w_ly["endPitchMm"] = int(act["new_endPitchMm"])
                    w_ly["qty"] = int(act["new_endPitchMm"])
                if act.get("new_midPitchMm") is not None:
                    w_ly["midPitchMm"] = int(act["new_midPitchMm"])
                if act.get("new_spacing") is not None and not is_st_ly and str(w_ly.get("mode", "spacing")).lower() != "count":
                    w_ly["qty"] = int(act["new_spacing"])
                elif act.get("new_qty") is not None and str(w_ly.get("mode", "spacing")).lower() == "count":
                    w_ly["qty"] = int(act["new_qty"])
            row_warnings = _compliance_warnings(sc, ly, base_params, ast_req, ast_prov, clause_ref, all_layers=layers, fy_mpa=fy_c, mid_zone_info=mid_zone_info)

            if status == "LESS":
                n_less += 1
                c_less += 1
                tot_deficit_add_kg += max(0.0, float((act or {}).get("delta_kg") or 0.0))
                mid_note = (
                    f" [Mid-zone @{mid_zone_info['mid_pitch_mm']} c/c D/C={mid_zone_info['dc_mid']:.2f}]"
                    if (mid_zone_info and mid_zone_info["dc_mid"] > 1.005) else ""
                )
                if act and act["change_kind"] == "increase_dia":
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — LESS steel (D/C = {dc:.2f}, unsafe){mid_note}. "
                        f"Increase dia from {int(ly.get('dia', 16))} mm to {act['new_dia']} mm "
                        f"({act['new_provision_text']}, new D/C = {act['new_dc']:.2f} SAFE). If yes, click Apply."
                    )
                    btn_lbl = f"✓ Yes · {int(ly.get('dia', 16))}Ø → {act['new_dia']}Ø"
                elif act and act["change_kind"] == "tighten_spacing":
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — LESS steel (D/C = {dc:.2f}, unsafe){mid_note}. "
                        f"Tighten spacing to {act['new_provision_text']} "
                        f"(new D/C = {act['new_dc']:.2f} SAFE). If yes, click Apply."
                    )
                    btn_lbl = f"✓ Yes · {act['new_spacing']} c/c"
                else:
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — LESS steel (D/C = {dc:.2f}){mid_note}. "
                        f"Upgrade to {act['new_provision_text'] if act else 'heavier bar'}. If yes, click Apply."
                    )
                    btn_lbl = "✓ Yes · Fix Bar"
            elif status == "MORE":
                n_more += 1
                c_more += 1
                save_kg = abs(min(0.0, float((act or {}).get("delta_kg") or 0.0)))
                tot_potential_save_kg += save_kg
                if act and act["change_kind"] == "reduce_dia":
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — MORE steel (+{max(0.0, excess_pct):.0f}% excess, D/C = {dc:.2f}). "
                        f"This can be reduced in dia from {int(ly.get('dia', 16))} mm to {act['new_dia']} mm "
                        f"({act['new_provision_text']}, saving {save_kg:.0f} kg). If yes, click Apply."
                    )
                    btn_lbl = f"✓ Yes · {int(ly.get('dia', 16))}Ø → {act['new_dia']}Ø"
                else:
                    cur_sp_v = int(round(float((ly.get("endPitchMm") or ly.get("qty") or 150))))
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — MORE steel (+{max(0.0, excess_pct):.0f}% excess, D/C = {dc:.2f}). "
                        f"Spacing can be widened from {cur_sp_v} mm to {act['new_spacing']} mm c/c "
                        f"({act['new_provision_text']}, saving {save_kg:.0f} kg). If yes, click Apply."
                    )
                    btn_lbl = f"✓ Yes · {cur_sp_v} → {act['new_spacing']} c/c"
            elif status == "LOCKED":
                n_locked += 1
                pt_warn = f" ⚠ PT ULS flexure D/C = {dc:.2f} > 1.00 — increase PT cables/strands or deepen girder!" if dc > 1.005 else f" (PT ULS flexure D/C = {dc:.2f} SAFE)"
                stmt = (
                    f"The {desc} of {comp_disp} ({cur_text}, 3D colour: {col_name}, code: {mark}) is a "
                    f"Prestressed HTS LRPC Tendon — locked to PT profile.{pt_warn}"
                )
                btn_lbl = "PT Locked"
            else:
                n_opt += 1
                c_opt += 1
                stmt = (
                    f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                    f"bar code is {mark} — OPTIMAL & SAFE (D/C = {dc:.2f}). No change needed."
                )
                btn_lbl = "✓ Optimal"

            cur_dia_i = int(round(float(ly.get("dia") or 16)))
            cur_mode_s = str(ly.get("mode") or "spacing").lower()
            is_stirrup_r = is_st_ly
            cur_qty_i = int(round(float((ly.get("endPitchMm") or ly.get("qty") or 125) if is_stirrup_r else (ly.get("qty") or 150))))
            rec_dia_i = int(round(float(act["new_dia"]))) if (act and act.get("new_dia") is not None) else cur_dia_i
            if is_stirrup_r:
                rec_qty_i = int(round(float(act["new_endPitchMm"]))) if (act and act.get("new_endPitchMm") is not None) else (
                    int(round(float(act["new_spacing"]))) if (act and act.get("new_spacing") is not None) else cur_qty_i
                )
                edit_kind = "stirrup"
            elif cur_mode_s == "count":
                rec_qty_i = int(round(float(act["new_qty"]))) if (act and act.get("new_qty") is not None) else cur_qty_i
                edit_kind = "count"
            else:
                rec_qty_i = int(round(float(act["new_spacing"]))) if (act and act.get("new_spacing") is not None) else cur_qty_i
                edit_kind = "spacing"

            rows.append({
                "row_id": f"{bk}:{sc}:{ly_id}:{mark}" if bk in ("cross_girder_int", "abut_foundation") else f"{sc}:{ly_id}:{mark}",
                "component": sc,
                "bridge_component": bk,
                "component_name": comp_disp,
                "template_id": str(tpl.get("id") or sc),
                "template_source": tpl_src,
                "force_source": force_source,
                "ast_vetted": ast_vetted,
                "station_unit": station_unit,
                "layer_id": ly_id,
                "layer_index": idx,
                "mark": mark,
                "part_desc": desc,
                "role": role,
                "color_hex": col_hex,
                "color_name": col_name,
                "current_dia_mm": cur_dia_i,
                "current_mode": cur_mode_s,
                "current_qty_or_spacing": cur_qty_i,
                "current_provision": cur_text,
                "bar_weight_kg": round(float(by_mark_kg.get(mark, 0.0)), 1),
                "ast_prov": ast_prov,
                "ast_load_req": ast_load,
                "ast_code_min": ast_min,
                "ast_req": ast_req,
                "unit": unit_s,
                "dc_base": dc_base,
                "fos_applied": fos_steel_c,
                "dc": dc,
                "mid_zone_check": mid_zone_info,
                "compliance_warnings": row_warnings,
                "excess_pct": excess_pct,
                "clause_ref": clause_ref,
                "status": status,
                "decision_statement": stmt,
                "button_label": btn_lbl,
                "proposed_action": act,
                "editable_defaults": {
                    "locked": status == "LOCKED",
                    "edit_kind": edit_kind,
                    "current_dia_mm": cur_dia_i,
                    "rec_dia_mm": rec_dia_i,
                    "current_qty_or_spacing": cur_qty_i,
                    "rec_qty_or_spacing": rec_qty_i,
                    "current_mid_pitch_mm": mid_zone_info["mid_pitch_mm"] if mid_zone_info else None,
                    "rec_mid_pitch_mm": int(round(float(act["new_midPitchMm"]))) if (act and act.get("new_midPitchMm") is not None) else (mid_zone_info["mid_pitch_mm"] if mid_zone_info else None),
                    "allowed_dias": list(STD_DIAS),
                    "min_qty_or_spacing": 2 if edit_kind == "count" else 50,
                    "max_qty_or_spacing": 60 if edit_kind == "count" else 300,
                    "step_qty_or_spacing": 1 if edit_kind == "count" else 5,
                    "qty_unit": "Nos" if edit_kind == "count" else "mm c/c",
                },
                "params_used": base_params,
            })

        comp_summaries.append({
            "component": sc,
            "bridge_component": bk,
            "fos_key": "main_girder" if bk == "rcc_girder" else bk,
            "fos_steel": fos_steel_c,
            "component_name": comp_disp,
            "template_id": str(tpl.get("id") or sc),
            "template_source": tpl_src,
            "force_source": force_source,
            "total_steel_kg": comp_kg,
            "bars_checked": len(layers),
            "less_count": c_less,
            "more_count": c_more,
            "optimal_count": c_opt,
        })

    # Sort rows so LESS (unsafe) appear first, then MORE (economical savings), then OPTIMAL, then LOCKED;
    # keep primary Pier/Foundation before secondary Abutment Foundation within the same status tier.
    _prio = {"LESS": 0, "MORE": 1, "OPTIMAL": 2, "LOCKED": 3}
    rows_sorted = sorted(
        rows,
        key=lambda r: (
            _prio.get(r["status"], 9),
            1 if r.get("bridge_component") == "abut_foundation" else 0,
            r["component_name"],
            r["layer_index"],
        ),
    )

    # K-180 / K-216 / K-258: Dual-Stage Concrete & Structural Steel Checks (Preliminary or Post-MIDAS, per-component Extra FOS)
    concrete_board = build_concrete_check_rows(
        P_dict,
        stage=stage,
        active_run=active_run,
        stage1_checks=stage1_checks,
        midas_ast_map=midas_design_ast,
        check_extra_fos=raw_fos,
    )

    # K-258: Build canonical top-to-bottom `fos_components` list strictly for components present on THIS bridge
    bt_meta = str(meta.get("bridge_type") or "tbeam").lower()
    n_sp_meta = int(meta.get("n_spans") or 1)
    present_conc = {str(r.get("bridge_component") or "").strip().lower() for r in (concrete_board.get("rows") or []) if r.get("bridge_component")}
    present_steel = {
        ("main_girder" if str(r.get("bridge_component") or "").strip().lower() == "rcc_girder" else str(r.get("bridge_component") or "").strip().lower())
        for r in rows_sorted
        if r.get("bridge_component")
    }
    main_lbl = (
        "Solid Slab" if bt_meta == "slab" else (
            "PSC Box Girder" if bt_meta in ("box", "extra") else (
                "Steel Superstructure" if bt_meta in STEEL_SUPER_TYPES else (
                    "PSC I-Girder" if bt_meta == "psci" else (
                        "RCC T-Beam Girder" if bt_meta == "tbeam" else "Main Girder"
                    )
                )
            )
        )
    )
    fos_order: list[tuple[str, str]] = [
        ("deck_slab", "Deck Slab"),
        ("main_girder", main_lbl),
        ("box_culvert", "Box Culvert"),
        ("cross_girder", "End Cross Girder"),
        ("cross_girder_int", "Int. Cross Girder"),
        ("pier_cap", "Pier Cap"),
        ("pier_stem", "Pier Shaft / Column"),
        ("foundation", "Pier Foundation" if n_sp_meta > 1 else "Foundation"),
        ("abutment", "Abutment"),
        ("abut_foundation", "Abutment Foundation"),
    ]
    fos_components: list[dict[str, Any]] = []
    for ck, clbl in fos_order:
        hc = ck in present_conc
        hs = ck in present_steel
        if not (hc or hs):
            continue
        fos_components.append({
            "key": ck,
            "label": clbl,
            "has_concrete": hc,
            "has_steel": hs,
            "conc_fos": resolve_component_extra_fos(raw_fos, ck, "conc"),
            "steel_fos": resolve_component_extra_fos(raw_fos, ck, "steel"),
        })

    vetted_comps = [c["component"] for c in comp_summaries if "MIDAS Civil NX IRC:112 Design" in str(c.get("force_source") or "")]
    fea_comps = [c["component"] for c in comp_summaries if "MIDAS Civil NX 3D FEA" in str(c.get("force_source") or "")]
    midas_ast_status = get_midas_ast_summary()
    midas_ast_status["vetted_active_components"] = vetted_comps
    midas_ast_status["fea_verified_components"] = fea_comps
    midas_ast_status["using_midas_vetted_ast"] = bool(vetted_comps)
    midas_ast_status["using_midas_fea_forces"] = bool(fea_comps)
    midas_ast_status["has_live_midas_run"] = bool(concrete_board.get("has_live_midas_run"))

    return {
        "ok": True,
        "stage": concrete_board["stage"],
        "bridge_meta": meta,
        "standard_templates_untouched": True,
        "midas_ast_status": midas_ast_status,
        "fos_components": fos_components,
        "concrete_checks": concrete_board,
        "summary": {
            "active_components": len(comp_summaries),
            "total_bars_checked": len(rows),
            "less_steel_count": n_less,
            "more_steel_count": n_more,
            "optimal_count": n_opt,
            "locked_count": n_locked,
            "concrete_fail_count": concrete_board["summary"]["fail_count"],
            "concrete_excess_count": concrete_board["summary"]["excess_count"],
            "concrete_ok_count": concrete_board["summary"]["ok_count"],
            "structural_steel_count": concrete_board["summary"].get("structural_steel_count", 0),
            "structural_steel_fail_count": concrete_board["summary"].get("structural_steel_fail_count", 0),
            "compliance_error_count": sum(1 for r in rows if any(w.get("severity") == "error" for w in (r.get("compliance_warnings") or []))),
            "current_total_steel_kg": round(tot_current_kg, 1),
            "potential_savings_kg": round(tot_potential_save_kg, 1),
            "deficit_addition_kg": round(tot_deficit_add_kg, 1),
            "net_delta_kg": round(tot_deficit_add_kg - tot_potential_save_kg, 1),
            "potential_savings_inr": round(tot_potential_save_kg * STEEL_RATE_INR_PER_KG, 0),
        },
        "components": comp_summaries,
        "rows": rows_sorted,
    }


def apply_bar_decisions(payload: dict[str, Any]) -> dict[str, Any]:
    """Apply 1 or many engineer-clicked bar decisions into non-destructive `auto_optimized` overlays."""
    decisions: list[dict[str, Any]] = []
    if isinstance(payload.get("decisions"), list):
        decisions = [d for d in payload["decisions"] if isinstance(d, dict)]
    elif isinstance(payload.get("decision"), dict):
        decisions = [payload["decision"]]
    else:
        decisions = [payload]

    if not decisions:
        raise ValueError("No bar decision provided to apply.")

    store_snap = get_store_snapshot()
    live_overrides = payload.get("studio_overrides") if isinstance(payload.get("studio_overrides"), dict) else {}

    # Group by (studio_comp, bridge_comp) so batch updates apply cleanly in one pass per component
    by_comp: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for d in decisions:
        sc = str(d.get("component") or "").strip()
        if not sc:
            continue
        bk = str(d.get("bridge_component") or STUDIO_TO_BRIDGE_COMP.get(sc, "rcc_girder")).strip()
        by_comp.setdefault((sc, bk), []).append(d)

    applied_components: list[dict[str, Any]] = []
    applied_changes: list[str] = []
    new_default_templates: list[dict[str, Any]] = []

    for (sc, bk), dlist in by_comp.items():
        pref_tid = None
        for d0 in dlist:
            cand_tid = str(d0.get("template_id") or "").strip()
            if cand_tid and get_builtin_by_id(cand_tid) is not None:
                pref_tid = cand_tid
                break
        if not pref_tid and bk == "cross_girder_int":
            pref_tid = "CG-03"
        elif not pref_tid and sc == "solid_slab" and bk == "deck_slab":
            if any(str(d0.get("mark") or "").lower().startswith("d") for d0 in dlist):
                pref_tid = "SL-06"
        live_ov_for_slot = live_overrides.get(bk) or (live_overrides.get(sc) if bk not in ("cross_girder_int", "abut_foundation") else None)
        tpl, _ = _resolve_active_template_for_comp(sc, bk, store_snap, live_ov_for_slot, preferred_template_id=pref_tid)
        st = tpl.setdefault("studioState", {})
        layers = [copy.deepcopy(ly) for ly in (st.get("layers") or []) if isinstance(ly, dict)]
        base_params = copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(sc) or {})
        if isinstance(st.get("params"), dict):
            base_params.update(st["params"])
        for d in dlist:
            if isinstance(d.get("params_used"), dict):
                base_params.update(d["params_used"])
        st["params"] = base_params
        cov = float(st.get("cover") or tpl.get("cover") or tpl.get("coverMm") or 50.0)
        pat = str(st.get("activePattern") or tpl.get("pattern") or "alternate_curtailed")
        cut_r = float(st.get("cutRatio") or tpl.get("cutRatio") or 0.20)
        st_z = str(st.get("stirrupZone") or tpl.get("stirrupZone") or "zoned_3")

        comp_notes: list[str] = list(tpl.get("tunedChanges") or [])
        for d in dlist:
            act = d.get("proposed_action") if isinstance(d.get("proposed_action"), dict) else d
            target_lid = str(d.get("layer_id") or "")
            target_mk = str(d.get("mark") or "")
            matched_ly = None
            for ly in layers:
                if target_lid and str(ly.get("id") or "") == target_lid:
                    matched_ly = ly
                    break
            if matched_ly is None and target_mk:
                for ly in layers:
                    if str(ly.get("mark") or "") == target_mk:
                        matched_ly = ly
                        break
            if matched_ly is None:
                continue

            old_dia = int(round(float(matched_ly.get("dia") or 16)))
            old_qty = int(round(float(matched_ly.get("qty") or 150)))
            role_m = str(matched_ly.get("role") or "main").lower()
            is_st_m = _is_stirrup_role(sc, role_m)
            has_zoned_pitches = (matched_ly.get("endPitchMm") is not None) or (matched_ly.get("midPitchMm") is not None)
            orig_ep = float(matched_ly.get("endPitchMm") or old_qty or 150)
            orig_mp = float(matched_ly.get("midPitchMm") or orig_ep)
            if act.get("new_dia") is not None:
                matched_ly["dia"] = max(6, min(40, int(round(float(act["new_dia"])))))
                matched_ly["altDia"] = 0
            if act.get("new_legs") is not None and is_st_m:
                matched_ly["legs"] = max(2, min(8, int(round(float(act["new_legs"])))))
            if act.get("new_endPitchMm") is not None:
                ep_v = max(50, min(350, int(round(float(act["new_endPitchMm"])))))
                matched_ly["endPitchMm"] = ep_v
                matched_ly["qty"] = ep_v
            if act.get("new_midPitchMm") is not None:
                matched_ly["midPitchMm"] = max(50, min(400, int(round(float(act["new_midPitchMm"])))))
            if act.get("new_spacing") is not None:
                sp_v = max(50, min(350, int(round(float(act["new_spacing"])))))
                if is_st_m:
                    matched_ly["endPitchMm"] = sp_v
                    matched_ly["qty"] = sp_v
                    if act.get("new_midPitchMm") is None:
                        if abs(orig_mp - orig_ep) < 1.0:
                            matched_ly["midPitchMm"] = sp_v
                        else:
                            matched_ly["midPitchMm"] = max(sp_v, min(250, int(round(sp_v * 1.4 / 25.0) * 25)))
                elif str(matched_ly.get("mode", "spacing")).lower() != "count":
                    matched_ly["qty"] = sp_v
                    # K-213: Also update endPitchMm & midPitchMm on zoned non-stirrup layers (d1, j1, s3, s3a)!
                    if has_zoned_pitches:
                        if abs(orig_mp - orig_ep) < 1.0:
                            matched_ly["endPitchMm"] = sp_v
                            matched_ly["midPitchMm"] = sp_v
                        else:
                            # e.g. d1/j1 (orig 100/200): midPitchMm tracks user spacing exact, endPitchMm scales proportionally!
                            ratio_ep = max(0.4, min(1.0, orig_ep / max(1.0, orig_mp)))
                            matched_ly["midPitchMm"] = sp_v
                            matched_ly["endPitchMm"] = max(50, min(sp_v, int(round((sp_v * ratio_ep) / 25.0) * 25)))
            if act.get("new_count") is not None:
                matched_ly["qty"] = max(1, min(240, int(round(float(act["new_count"])))))
            elif act.get("new_qty") is not None:
                matched_ly["qty"] = max(1, int(round(float(act["new_qty"]))))

            note = _strip_fos_metadata_text(f"{matched_ly.get('mark', target_mk)}: {old_dia}Ø/{old_qty} → {matched_ly.get('dia')}Ø/{matched_ly.get('qty')}")
            comp_notes.append(note)
            applied_changes.append(f"{COMP_DISPLAY_NAMES.get(sc, sc)} [{note}]")

        st["layers"] = layers
        new_kg, _ = _evaluate_layers_weight_kg(sc, base_params, cov, layers, pat, cut_r, st_z)
        base_id = _strip_fos_metadata_text(str(tpl.get("base_template_id") or tpl.get("baseTemplateId") or tpl.get("id") or sc)) or sc
        clean_notes = [n for n in (_strip_fos_metadata_text(x) for x in comp_notes[-16:]) if n]
        slot_tag = f"{bk.upper()}_{sc.upper()}" if bk in ("cross_girder_int", "abut_foundation") else sc.upper()
        _ensure_abut_foundation_store_slot()
        overlay_tpl = {
            "id": f"BAR_DEC_{slot_tag}",
            "name": _strip_fos_metadata_text(f"Bar-Decision Tuned ({base_id})"),
            "component": bk,
            "comp": bk,
            "studioComp": sc,
            "base_template_id": base_id,
            "baseTemplateId": base_id,
            "userExplicitDecision": True,
            "isAutoOptimized": True,
            "midasOptimized": True,
            "pattern": pat,
            "cutRatio": cut_r,
            "stirrupZone": st_z,
            "cover": cov,
            "coverMm": cov,
            "concreteGrade": str(st.get("concreteGrade") or tpl.get("concreteGrade") or "M35"),
            "steelGrade": str(st.get("steelGrade") or tpl.get("steelGrade") or "Fe500D"),
            "totalSteelKg": new_kg,
            "tunedChanges": clean_notes,
            "studioState": {
                "activeComp": sc,
                "params": base_params,
                "layers": layers,
                "cover": cov,
                "activePattern": pat,
                "cutRatio": cut_r,
                "stirrupZone": st_z,
                "concreteGrade": str(st.get("concreteGrade") or tpl.get("concreteGrade") or "M35"),
                "steelGrade": str(st.get("steelGrade") or tpl.get("steelGrade") or "Fe500D"),
            },
        }
        saved = set_auto_optimized_template(bk, overlay_tpl, overwrite_manual_default=True)

        # K-176 + K-213: One canonical deduplicated reusable 3D template per slot (no timestamp spam!)
        new_tpl_info = None
        try:
            from app.rebar_template_store import upsert_custom_template
            dec_lbl = "; ".join(str(n) for n in clean_notes[-3:])[:70]
            cust_tpl = dict(overlay_tpl)
            cust_tpl["id"] = f"CUST-BARDEC-{slot_tag}"
            cust_tpl["name"] = _strip_fos_metadata_text("Bar-Decision %s (%s)" % (COMP_DISPLAY_NAMES.get(sc, sc), dec_lbl))
            cust_tpl["source"] = "bar_decision"
            cust_tpl["userExplicitDecision"] = True
            cust_tpl["tunedChanges"] = clean_notes
            saved_cust = upsert_custom_template(cust_tpl, set_as_default=True)
            new_tpl_info = {
                "id": cust_tpl["id"],
                "name": cust_tpl["name"],
                "component": sc,
                "bridge_component": bk,
                "set_as_default": True,
                "store": saved_cust,
            }
        except Exception:
            new_tpl_info = None
        applied_components.append({
            "component": sc,
            "bridge_component": bk,
            "total_steel_kg": new_kg,
            "template": saved["template"],
            "new_3d_template": new_tpl_info,
        })
        new_default_templates.append(new_tpl_info)

    snap_after = get_store_snapshot()
    return {
        "ok": True,
        "applied_count": len(applied_changes),
        "applied_changes": applied_changes,
        "applied_components": applied_components,
        "auto_optimized": snap_after["auto_optimized"],
        "default_templates": snap_after["default_templates"],
        "standard_templates_untouched": True,
        "new_default_templates": [t for t in new_default_templates if t],
        "new_template_count": len([t for t in new_default_templates if t]),
    }


def export_complete_3d_lsp_pack_zip(payload: dict[str, Any]) -> tuple[bytes, str, dict[str, Any]]:
    """Export ALL active bridge components as a single Complete Pure-3D `.LSP` Template Pack (`.zip`)."""
    targets, meta = _resolve_active_bridge_targets(payload)
    store_snap = get_store_snapshot()
    live_overrides = payload.get("studio_overrides") if isinstance(payload.get("studio_overrides"), dict) else {}

    buf = io.BytesIO()
    manifest_items: list[dict[str, Any]] = []
    pref_map = meta.get("preferred_templates") if isinstance(meta.get("preferred_templates"), dict) else {}
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for sc, bk, p_ov, fck_c in targets:
            pref_tid = pref_map.get((sc, bk))
            live_ov_for_slot = live_overrides.get(bk) or (live_overrides.get(sc) if bk not in ("cross_girder_int", "abut_foundation") else None)
            tpl, tpl_src = _resolve_active_template_for_comp(sc, bk, store_snap, live_ov_for_slot, preferred_template_id=pref_tid)
            st = tpl.get("studioState") if isinstance(tpl.get("studioState"), dict) else {}
            base_params = copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(sc) or {})
            if isinstance(st.get("params"), dict):
                base_params.update(st["params"])
            base_params.update(p_ov)

            lsp_payload = {
                "component": sc,
                "activeComp": sc,
                "bridge_component": bk,
                "params": base_params,
                "layers": st.get("layers") or [],
                "cover": float(st.get("cover") or tpl.get("cover") or tpl.get("coverMm") or 50.0),
                "concreteGrade": str(st.get("concreteGrade") or f"M{int(round(fck_c))}"),
                "steelGrade": str(st.get("steelGrade") or "Fe500D"),
                "activePattern": str(st.get("activePattern") or tpl.get("pattern") or "alternate_curtailed"),
                "cutRatio": float(st.get("cutRatio") or tpl.get("cutRatio") or 0.20),
                "stirrupZone": str(st.get("stirrupZone") or tpl.get("stirrupZone") or "zoned_3"),
                "template_id": str(tpl.get("id") or sc),
                "template_name": str(tpl.get("name") or COMP_DISPLAY_NAMES.get(sc, sc)),
                "customSprayGroups": tpl.get("sprayGroups") or st.get("sprayGroups") or [],
            }
            lsp_txt = generate_component_3d_template_lsp(lsp_payload)
            fname = f"3D_TEMPLATE_{bk.upper()}_{sc.upper()}.lsp" if bk in ("cross_girder_int", "abut_foundation") else f"3D_TEMPLATE_{sc.upper()}.lsp"
            zf.writestr(fname, lsp_txt.encode("utf-8"))
            manifest_items.append({
                "filename": fname,
                "component": sc,
                "bridge_component": bk,
                "component_name": COMP_DISPLAY_NAMES.get(sc, sc),
                "template_id": lsp_payload["template_id"],
                "template_source": tpl_src,
                "layers_count": len(lsp_payload["layers"]),
            })
        manifest = {
            "format": "DL-COMPLETE-3D-TEMPLATE-PACK-1.0",
            "exported_at": int(time.time()),
            "bridge_meta": meta,
            "components": manifest_items,
        }
        zf.writestr("00_COMPLETE_3D_TEMPLATES_MANIFEST.json", json.dumps(manifest, indent=2).encode("utf-8"))

    bt = meta["bridge_type"].upper()
    zip_name = f"Complete_3D_Bridge_Templates_{bt}_{meta['n_spans']}x{int(round(meta['span_m']))}m.zip"
    return buf.getvalue(), zip_name, manifest


def import_complete_3d_lsp_pack_zip(payload: dict[str, Any]) -> dict[str, Any]:
    """Import a Complete 3D Template Pack (`.zip` of multiple `3D_TEMPLATE_*.lsp` files OR single `.lsp`)."""
    fname = str(payload.get("filename") or "Complete_3D_Templates.zip")
    set_def = payload.get("set_as_default", True) is not False
    imported: list[dict[str, Any]] = []

    if payload.get("zip_base64"):
        raw = base64.b64decode(str(payload["zip_base64"]))
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            lsp_names = sorted(n for n in zf.namelist() if n.lower().endswith(".lsp") and not n.startswith("__MACOSX"))
            if not lsp_names:
                raise ValueError("ZIP file contains no .lsp 3D templates.")
            for ln in lsp_names:
                lsp_text = zf.read(ln).decode("utf-8", errors="replace")
                parsed = parse_imported_3d_template_lsp(lsp_text, filename=ln.split("/")[-1], fallback_comp="abutment")
                tpl = parsed["template"]
                saved = upsert_custom_template(tpl, set_as_default=set_def)
                imported.append({
                    "filename": ln,
                    "component": tpl.get("studioComp"),
                    "bridge_component": tpl.get("component"),
                    "template_id": saved["template"]["id"],
                    "template_name": saved["template"].get("name"),
                    "layers_count": parsed.get("layers_count", 0),
                    "solids_count": len(parsed.get("shape_3d") or []),
                })
    elif payload.get("lsp_text"):
        parsed = parse_imported_3d_template_lsp(
            str(payload["lsp_text"]),
            filename=fname,
            fallback_comp=str(payload.get("component") or "abutment"),
        )
        tpl = parsed["template"]
        saved = upsert_custom_template(tpl, set_as_default=set_def)
        imported.append({
            "filename": fname,
            "component": tpl.get("studioComp"),
            "bridge_component": tpl.get("component"),
            "template_id": saved["template"]["id"],
            "template_name": saved["template"].get("name"),
            "layers_count": parsed.get("layers_count", 0),
            "solids_count": len(parsed.get("shape_3d") or []),
        })
    else:
        raise ValueError("Provide either `zip_base64` (.zip) or `lsp_text` (.lsp).")

    snap = get_store_snapshot()
    return {
        "ok": True,
        "imported_count": len(imported),
        "imported": imported,
        "store": snap,
    }


# =============================================================================
# K-176 (v6.55.0) - MANUAL BAR DECISION (DIA / COUNT-SIZE / BOTH) + LIVE RE-CHECK
# + INDIAN CODE / IRC COMPLIANCE WARNINGS (min spacing, min reinforcement, etc.)
# =============================================================================
_STATUS_COLOURS = {
    "LESS": "#dc2626",     # red  - unsafe deficit
    "MORE": "#d97706",     # amber - economical reduction possible
    "OPTIMAL": "#059669",  # green - safe and economical
    "LOCKED": "#6b7280",   # grey  - PT / locked
}


def _manual_change_mode(manual):
    """Normalise the requested manual change mode: dia | count | both."""
    mode = str((manual or {}).get("mode") or "").strip().lower()
    has_dia = (manual or {}).get("new_dia") not in (None, "", 0)
    has_qty = any((manual or {}).get(k) not in (None, "", 0) for k in ("new_qty", "new_spacing", "new_count"))
    if mode in ("dia", "diameter"):
        return "dia"
    if mode in ("count", "size", "nos", "spacing", "bars"):
        return "count"
    if mode in ("both", "dia_and_count", "dia_count"):
        return "both"
    return "both" if (has_dia and has_qty) else ("dia" if has_dia else "count")


def _compliance_warnings(
    studio_comp,
    ly_after,
    params,
    ast_req,
    ast_prov,
    clause_ref="",
    all_layers=None,
    fy_mpa: float = 500.0,
    mid_zone_info: dict[str, Any] | None = None,
):
    """Check a bar layer against Indian code / IRC:112 / IRC:78 / IRC:SP:114 limits."""
    warnings = []
    dia = int(round(float(ly_after.get("dia") or 16)))
    role = str(ly_after.get("role") or "main").lower()
    mode = str(ly_after.get("mode") or "spacing").lower()
    cns = _layer_role_constraints(studio_comp, role)

    if cns.get("locked"):
        if ast_prov + 1e-6 < ast_req:
            warnings.append({
                "code": "PT_FLEXURE_DEFICIT", "severity": "error",
                "message": "PT tendon equivalent capacity (%.0f mm2) is below ULS flexure demand (%.0f mm2) — increase cables/strands or deepen girder." % (ast_prov, ast_req),
                "clause": "IRC:112 Cl. 8.2 / IRC:18 (PT flexure)",
            })
        else:
            warnings.append({
                "code": "LOCKED_PT", "severity": "error",
                "message": "This bar is a prestressed HTS LRPC tendon - it cannot be changed here (locked to the PT profile).",
                "clause": "IRC:112 / IRC:18 (prestressing)",
            })
        return warnings

    if dia not in cns.get("dias", tuple(STD_DIAS)):
        warnings.append({
            "code": "NON_STANDARD_DIA", "severity": "warning",
            "message": "Dia %d mm is non-standard for this bar role; code-practice dias are %s." % (dia, ", ".join(str(d) for d in cns.get("dias", STD_DIAS))),
            "clause": "IS:1786 / IS:2502 (standard bar sizes)",
        })

    spacing = None
    if mode == "spacing":
        spacing = float(ly_after.get("qty") or 0)
    is_st = _is_stirrup_role(studio_comp, role)
    if is_st:
        sp_end = float(ly_after.get("endPitchMm") or spacing or 0)
        sp_mid = float(ly_after.get("midPitchMm") or sp_end or 0)
        spacing = sp_end
        max_lim = float((mid_zone_info or {}).get("max_code_pitch_mm") or 300.0)
        for lbl, sp in (("end zone", sp_end), ("mid zone", sp_mid)):
            if sp and sp > max_lim + 0.5:
                warnings.append({
                    "code": "STIRRUP_SPACING_MAX", "severity": "error" if sp > 300.0 else "warning",
                    "message": "Stirrup spacing %d mm c/c in %s exceeds IRC:112 max limit %d mm (min 0.75d, 300mm)." % (int(sp), lbl, int(max_lim)),
                    "clause": "IRC:112 Cl. 16.5.2 (max stirrup spacing)",
                })
        if studio_comp in ("pier_circ", "pier_rect") and sp_end > 150.0:
            warnings.append({
                "code": "SEISMIC_HINGE_PITCH", "severity": "error",
                "message": "Pier plastic-hinge tie/spiral pitch %d mm exceeds IRC:SP:114 seismic confinement limit 150 mm." % int(sp_end),
                "clause": "IRC:112 Cl. 17.2 / IRC:SP:114 (plastic hinge confinement)",
            })
        if mid_zone_info and mid_zone_info.get("dc_mid", 0.0) > 1.005:
            warnings.append({
                "code": "MID_ZONE_SHEAR_DEFICIT", "severity": "error",
                "message": "Mid-zone stirrup @%d mm c/c provides %.0f mm2/m < required %.0f mm2/m (D/C=%.2f)." % (
                    int(mid_zone_info["mid_pitch_mm"]), float(mid_zone_info["asv_mid_prov"]),
                    float(mid_zone_info["asv_mid_req"]), float(mid_zone_info["dc_mid"]),
                ),
                "clause": "IRC:112 Cl. 10.3.2 / Cl. 16.5.2 (mid-span shear)",
            })

    if spacing and spacing > 0:
        clear = spacing - dia
        min_clear = max(float(dia), 25.0)
        if clear < min_clear - 0.5:
            warnings.append({
                "code": "MIN_CLEAR_SPACING", "severity": "error",
                "message": "Clear spacing between bars = %d mm (%d c/c - %d dia) is below the code minimum %d mm. Increase spacing or reduce dia." % (int(clear), int(spacing), dia, int(min_clear)),
                "clause": "IRC:112 cl.16.2 (min clear spacing = max bar dia, 25 mm, agg + 5 mm)",
            })
        if (not is_st) and spacing > 300.0:
            warnings.append({
                "code": "MAX_BAR_SPACING", "severity": "warning",
                "message": "Bar spacing %d mm c/c exceeds 300 mm maximum crack-control spacing." % int(spacing),
                "clause": "IRC:112 Cl. 16.6.1 (max bar spacing)",
            })
        std_sp = cns.get("spacings") or STD_SPACINGS
        if int(round(spacing)) not in [int(s) for s in std_sp]:
            warnings.append({
                "code": "NON_STANDARD_SPACING", "severity": "warning",
                "message": "Spacing %d mm c/c is not a standard code spacing for this bar role (standard: %s)." % (int(round(spacing)), ", ".join(str(int(s)) for s in std_sp)),
                "clause": "IS:2502 / consultant drafting practice",
            })

    # IRC:112 Cl. 16.2.2 Maximum longitudinal steel <= 4.0% Ag on Pier columns/walls
    if studio_comp in ("pier_circ", "pier_rect") and role == "main" and mode == "count":
        ag_p = (PI * (float(params.get("dia", 1400)) ** 2) / 4.0) if studio_comp == "pier_circ" else (float(params.get("bx", 1200)) * float(params.get("by", 1000)))
        tot_long = ast_prov + sum(
            _compute_layer_provision(x, studio_comp, fy_mpa)[0]
            for x in (all_layers or [])
            if x is not ly_after and str(x.get("role", "")).lower() == "inner_ring" and x.get("visible", True) is not False
        )
        rho_p = tot_long / max(1.0, ag_p)
        if rho_p > 0.04:
            warnings.append({
                "code": "PIER_MAX_STEEL_4PCT", "severity": "error",
                "message": "Total pier longitudinal steel ratio %.2f%% exceeds IRC:112 Cl. 16.2.2 maximum 4.0%% Ag (congestion risk)." % (rho_p * 100.0),
                "clause": "IRC:112 Cl. 16.2.2 (max column steel 4% Ag)",
            })

    if ast_prov + 1e-6 < ast_req:
        warnings.append({
            "code": "BELOW_REQUIRED_STEEL", "severity": "error",
            "message": "Ast_provided = %.0f is BELOW the required Ast = %.0f - this arrangement is UNSAFE." % (ast_prov, ast_req),
            "clause": str(clause_ref or "IRC:112 flexure/shear design"),
        })
    elif ast_prov > 1.9 * max(1.0, ast_req):
        warnings.append({
            "code": "OVER_PROVIDED", "severity": "warning",
            "message": "Ast_provided = %.0f is %.0f %% above Ast_required = %.0f - safe but uneconomical (steel wastage)." % (ast_prov, (ast_prov / max(1.0, ast_req) - 1.0) * 100.0, ast_req),
            "clause": "IRC:112 economy / optimisation",
        })
    return warnings


def _resolve_target_layers(payload, studio_comp, bridge_comp, preferred_template_id: str | None = None):
    """Resolve the live (default/custom/overlay) template layers + params for one component."""
    store_snap = get_store_snapshot()
    live_overrides = payload.get("studio_overrides") if isinstance(payload.get("studio_overrides"), dict) else {}
    live_ov = live_overrides.get(bridge_comp) or (live_overrides.get(studio_comp) if bridge_comp not in ("cross_girder_int", "abut_foundation") else None)
    tpl, tpl_src = _resolve_active_template_for_comp(studio_comp, bridge_comp, store_snap, live_ov, preferred_template_id=preferred_template_id)
    st = tpl.get("studioState") if isinstance(tpl.get("studioState"), dict) else {}
    base_params = copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(studio_comp) or {})
    if isinstance(st.get("params"), dict):
        base_params.update(st["params"])
    layers = [copy.deepcopy(ly) for ly in (st.get("layers") or []) if isinstance(ly, dict)]
    cov = float(st.get("cover") or tpl.get("cover") or tpl.get("coverMm") or 50.0)
    pat = str(st.get("activePattern") or tpl.get("pattern") or "alternate_curtailed")
    cut_r = float(st.get("cutRatio") or tpl.get("cutRatio") or 0.20)
    st_z = str(st.get("stirrupZone") or tpl.get("stirrupZone") or "zoned_3")
    return tpl, tpl_src, base_params, layers, cov, pat, cut_r, st_z


def preview_bar_change(
    payload: dict[str, Any],
    check_extra_fos: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Preview + re-check an engineer's MANUAL bar change (dia / count-size / both) BEFORE applying."""
    payload = payload if isinstance(payload, dict) else {}
    req = payload.get("change") if isinstance(payload.get("change"), dict) else {}
    raw_fos_p = (
        check_extra_fos
        if isinstance(check_extra_fos, dict)
        else (
            payload.get("check_extra_fos")
            if isinstance(payload.get("check_extra_fos"), dict)
            else (req.get("check_extra_fos") if isinstance(req.get("check_extra_fos"), dict) else {})
        )
    )
    manual = payload.get("manual") if isinstance(payload.get("manual"), dict) else (req.get("manual") or {})
    studio_comp = str(req.get("component") or manual.get("component") or "").strip()
    bridge_comp = str(req.get("bridge_component") or STUDIO_TO_BRIDGE_COMP.get(studio_comp, "rcc_girder"))
    layer_id = str(req.get("layer_id") or "")
    mark = str(req.get("mark") or "")
    if not studio_comp:
        raise ValueError("component is required for a manual bar change")

    targets, meta = _resolve_active_bridge_targets(payload)
    fck_pair_map = {(sc, bk): fck for (sc, bk, ov, fck) in targets}
    ov_pair_map = {(sc, bk): ov for (sc, bk, ov, fck) in targets}
    fck_map = {sc: fck for (sc, bk, ov, fck) in targets}
    fck = float(fck_pair_map.get((studio_comp, bridge_comp)) or fck_map.get(studio_comp) or 35.0)
    pref_map = meta.get("preferred_templates") if isinstance(meta.get("preferred_templates"), dict) else {}
    pref_tid = req.get("template_id") or pref_map.get((studio_comp, bridge_comp))
    tpl, tpl_src, base_params, layers, cov, pat, cut_r, st_z = _resolve_target_layers(payload, studio_comp, bridge_comp, preferred_template_id=pref_tid)
    if (studio_comp, bridge_comp) in ov_pair_map:
        base_params.update(ov_pair_map[(studio_comp, bridge_comp)])

    idx_lay = -1
    for i, ly in enumerate(layers):
        if layer_id and str(ly.get("id") or "") == layer_id:
            idx_lay = i
            break
    if idx_lay < 0 and mark:
        for i, ly in enumerate(layers):
            if str(ly.get("mark") or "") == mark:
                idx_lay = i
                break
    if idx_lay < 0:
        raise ValueError("Could not find bar layer '%s' / mark '%s' on component '%s'" % (layer_id, mark, studio_comp))

    before = copy.deepcopy(layers[idx_lay])
    after = copy.deepcopy(before)
    mode_req = _manual_change_mode(manual)
    new_dia = manual.get("new_dia")
    new_qty = manual.get("new_qty") if manual.get("new_qty") is not None else manual.get("new_spacing")
    new_qty = new_qty if new_qty is not None else manual.get("new_count")
    if mode_req in ("dia", "both") and new_dia:
        after["dia"] = int(round(float(new_dia)))
        after["altDia"] = 0
    if mode_req in ("count", "both") and new_qty:
        q = int(round(float(new_qty)))
        after["qty"] = q
        role_a = str(after.get("role") or "").lower()
        is_st_a = _is_stirrup_role(studio_comp, role_a)
        if is_st_a:
            after["endPitchMm"] = q
            if after.get("midPitchMm"):
                orig_ep = float(before.get("endPitchMm") or before.get("qty") or q)
                orig_mp = float(before.get("midPitchMm") or orig_ep)
                after["midPitchMm"] = q if abs(orig_mp - orig_ep) < 1.0 else max(q, min(250, int(round(q * 1.4 / 25.0) * 25)))
        elif str(after.get("mode") or "").lower() == "spacing" and (after.get("endPitchMm") is not None or after.get("midPitchMm") is not None):
            orig_ep = float(before.get("endPitchMm") or before.get("qty") or q)
            orig_mp = float(before.get("midPitchMm") or orig_ep)
            if abs(orig_mp - orig_ep) < 1.0:
                after["endPitchMm"] = q
                after["midPitchMm"] = q
            else:
                ratio_ep = max(0.4, min(1.0, orig_ep / max(1.0, orig_mp)))
                after["midPitchMm"] = q
                after["endPitchMm"] = max(50, min(q, int(round((q * ratio_ep) / 25.0) * 25)))

    layers_after = copy.deepcopy(layers)
    layers_after[idx_lay] = after

    # Re-run the SAME design demand engine (Preliminary OR Post-MIDAS!) immediately after the change
    fy_eff = float(meta.get("fy_mpa") or 500.0)
    active_run = payload.get("active_run") if isinstance(payload.get("active_run"), dict) else {}
    stage_p = str(payload.get("stage") or ("post_midas" if (active_run.get("run_id") or active_run.get("final_summary")) else "preliminary"))
    is_pm_p = stage_p.lower() in ("post_midas", "midas", "stage2")
    midas_design_ast = payload.get("midas_design_ast") if isinstance(payload.get("midas_design_ast"), dict) else None
    fs_sum = active_run.get("final_summary") if isinstance(active_run.get("final_summary"), dict) else {}
    seg_aud = fs_sum.get("segment_ast_audit") if isinstance(fs_sum.get("segment_ast_audit"), dict) else {}
    aud_match = None
    if is_pm_p:
        for c_a in (seg_aud.get("components") or []):
            if isinstance(c_a, dict) and str(c_a.get("studio_comp")) == studio_comp and (not c_a.get("component_key") or str(c_a.get("component_key")) == bridge_comp):
                aud_match = c_a
                break
    st_forces_p = [
        {"ratio": float(s.get("ratio", 0.5)), "mu_pos": float(s.get("Mu_pos_kNm", 0.0)), "mu_neg": float(s.get("Mu_neg_kNm", 0.0)), "vu": float(s.get("Vu_kN", 0.0)), "pu": float(s.get("Pu_kN", 0.0))}
        for s in (aud_match.get("stations") or [])
    ] if (aud_match and isinstance(aud_match.get("stations"), list) and aud_match["stations"]) else None

    stations = []
    station_unit = ""
    try:
        ast_eval = evaluate_studio_segment_ast({
            "component": studio_comp,
            "bridge_component": bridge_comp,
            "params": base_params,
            "cover": cov,
            "fck_mpa": fck,
            "fy_mpa": fy_eff,
            "continuous": meta["continuous"],
            "seismic_zone": meta["seismic_zone"],
            "bridge_span_m": meta["span_m"],
            "deck_w_m": meta["deck_w_m"],
            "layers": layers_after,
            "station_forces": st_forces_p,
        })
        stations = ast_eval.get("stations") or []
        station_unit = str(ast_eval.get("unit") or "")
    except Exception:
        stations = []

    midas_ast_p = resolve_component_midas_ast(
        studio_comp, active_run=(active_run if is_pm_p else None),
        explicit_map=midas_design_ast, bridge_comp=bridge_comp, include_uploaded_store=is_pm_p,
    )
    if midas_ast_p:
        if midas_ast_p.get("unit"):
            station_unit = str(midas_ast_p["unit"])
        m_sts = midas_ast_p.get("stations") or []
        stations = [
            {
                "ratio": float(ms.get("ratio", 0.5)),
                "ast_req_bot": float(ms.get("ast_req_bot") or midas_ast_p.get("ast_req_bot_peak") or 0.0),
                "ast_req_top": float(ms.get("ast_req_top") or midas_ast_p.get("ast_req_top_peak") or 0.0),
                "asv_req_mm2_m": float(ms.get("asv_req_mm2_m") or midas_ast_p.get("asv_req_peak") or 0.0),
            }
            for ms in m_sts
        ] if m_sts else [
            {"ratio": r_v, "ast_req_bot": float(midas_ast_p.get("ast_req_bot_peak") or 0.0), "ast_req_top": float(midas_ast_p.get("ast_req_top_peak") or 0.0), "asv_req_mm2_m": float(midas_ast_p.get("asv_req_peak") or 0.0)}
            for r_v in (0.0, 0.25, 0.50, 0.75, 1.0)
        ]

    tpl_id_eff = str(tpl.get("base_template_id") or tpl.get("baseTemplateId") or tpl.get("id") or studio_comp)
    fos_steel_p = resolve_component_extra_fos(raw_fos_p, bridge_comp, "steel")
    pile_ctx_p = _build_pile_demand_ctx(base_params, meta, bridge_comp, fck, fy_eff, aud=aud_match) if studio_comp == "pile_cap" else None
    ast_prov_before, unit_s, text_before = _compute_layer_provision(before, studio_comp, fy_eff)
    ast_prov, _unit_s, text_after = _compute_layer_provision(after, studio_comp, fy_eff)
    ast_load, ast_min, clause_ref = _compute_layer_demand(
        studio_comp, after, layers_after, base_params, stations, fck,
        fy_mpa=fy_eff, station_unit=station_unit, bridge_comp=bridge_comp, template_id=tpl_id_eff,
        pile_ctx=pile_ctx_p, fos_steel=fos_steel_p,
    )
    if fos_steel_p > 1.0:
        ast_load_base_p, ast_min_base_p, _ = _compute_layer_demand(
            studio_comp, after, layers_after, base_params, stations, fck,
            fy_mpa=fy_eff, station_unit=station_unit, bridge_comp=bridge_comp, template_id=tpl_id_eff,
            pile_ctx=pile_ctx_p, fos_steel=1.0,
        )
    else:
        ast_load_base_p, ast_min_base_p = ast_load, ast_min
    ast_req = round(max(ast_load, ast_min), 1)
    ast_req_base_p = round(max(ast_load_base_p, ast_min_base_p), 1)
    dc = round(ast_req / max(1.0, ast_prov), 3)
    dc_base_p = round(ast_req_base_p / max(1.0, ast_prov), 3)
    mid_zone_p = None
    if _is_stirrup_role(studio_comp, str(after.get("role") or "")):
        am_p, mp_p = _compute_stirrup_mid_provision(after, studio_comp)
        sh_mid_p = max((float(s.get("asv_req_mm2_m", 0.0)) for s in stations if 0.26 < float(s.get("ratio", 0.5)) < 0.74), default=0.0)
        if studio_comp == "pile_cap" and (str(after.get("mark") or "").lower().startswith("pp") or "spiral" in str(after.get("desc") or "").lower()) and pile_ctx_p:
            asv_mid_req_base_p = round(max(float(pile_ctx_p.get("asv_s_conf_min_mm2_m") or ast_min_base_p), 0.55 * float(pile_ctx_p.get("asv_s_pile_shear_mm2_m") or 0.0)), 1)
            asv_mid_req_p = round(asv_mid_req_base_p * fos_steel_p, 1)
        else:
            asv_mid_req_base_p = round(max(sh_mid_p, ast_min_base_p), 1)
            asv_mid_req_p = round(max(sh_mid_p * fos_steel_p, ast_min), 1)
        dc_mid_p = round(asv_mid_req_p / max(1.0, am_p), 3)
        dc_mid_base_p = round(asv_mid_req_base_p / max(1.0, am_p), 3)
        dc = round(max(dc, dc_mid_p), 3)
        dc_base_p = round(max(dc_base_p, dc_mid_base_p), 3)
        mid_zone_p = {"mid_pitch_mm": mp_p, "max_code_pitch_mm": 300, "asv_mid_prov": am_p, "asv_mid_req": asv_mid_req_p, "dc_mid": dc_mid_p}
    if dc > 1.005:
        status = "LESS"
    elif dc < 0.86:
        status = "MORE"
    else:
        status = "OPTIMAL"
    warnings = _compliance_warnings(studio_comp, after, base_params, ast_req, ast_prov, clause_ref, all_layers=layers_after, fy_mpa=fy_eff, mid_zone_info=mid_zone_p)

    comp_kg_before, _ = _evaluate_layers_weight_kg(studio_comp, base_params, cov, layers, pat, cut_r, st_z)
    comp_kg_after, _ = _evaluate_layers_weight_kg(studio_comp, base_params, cov, layers_after, pat, cut_r, st_z)
    delta_kg = round(comp_kg_after - comp_kg_before, 1)

    role_colour = str(after.get("color") or "#ef4444")
    decision = {
        "component": studio_comp,
        "bridge_component": bridge_comp,
        "layer_id": str(after.get("id") or layer_id),
        "mark": str(after.get("mark") or mark),
        "params_used": base_params,
        "proposed_action": {
            "change_kind": "manual_" + mode_req,
            "change_label": "Manual: " + text_after,
            "new_dia": int(after.get("dia")) if mode_req in ("dia", "both") else None,
            "new_qty": int(round(float(after.get("qty") or 0))) if mode_req in ("count", "both") else None,
            "new_spacing": int(round(float(after.get("qty") or 0))) if (mode_req in ("count", "both") and str(after.get("mode") or "").lower() == "spacing") else None,
            "new_provision_text": text_after,
            "new_ast_prov": ast_prov,
            "new_dc": dc,
            "delta_kg": delta_kg,
        },
    }
    has_error = any(w.get("severity") == "error" for w in warnings)
    return {
        "ok": True,
        "component": studio_comp,
        "bridge_component": bridge_comp,
        "component_name": COMP_DISPLAY_NAMES.get(studio_comp, studio_comp),
        "mark": str(after.get("mark") or mark),
        "role": str(after.get("role") or "main"),
        "mode_requested": mode_req,
        "before": {
            "dia_mm": int(round(float(before.get("dia") or 16))),
            "qty_or_spacing": int(round(float(before.get("qty") or 0))),
            "provision_text": text_before,
            "ast_prov": ast_prov_before,
        },
        "after": {
            "dia_mm": int(round(float(after.get("dia") or 16))),
            "qty_or_spacing": int(round(float(after.get("qty") or 0))),
            "provision_text": text_after,
            "ast_prov": ast_prov,
        },
        "recheck": {
            "ast_load_req": ast_load,
            "ast_code_min": ast_min,
            "ast_req": ast_req,
            "ast_prov": ast_prov,
            "dc_base": dc_base_p,
            "fos_applied": fos_steel_p,
            "dc": dc,
            "status": status,
            "clause_ref": clause_ref,
            "station_label": (stations[-1].get("station_label") if stations else "analytical"),
        },
        "colour": {
            "role_hex": role_colour,
            "role_name": hex_to_3d_color_name(role_colour),
            "status_hex": _STATUS_COLOURS.get(status, "#059669"),
            "status_label": status,
        },
        "delta_kg": delta_kg,
        "warnings": warnings,
        "can_apply": not has_error,
        "requires_force": has_error,
        "decision": decision,
    }
