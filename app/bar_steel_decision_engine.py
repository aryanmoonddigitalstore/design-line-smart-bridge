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
import time
import zipfile
from typing import Any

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
from app.segment_ast_checker import evaluate_studio_segment_ast
from app.midas_ast_source import (
    build_concrete_check_rows,
    get_midas_ast_summary,
    resolve_component_midas_ast,
)

PI = math.pi
STD_DIAS = (8, 10, 12, 16, 20, 25, 28, 32)
STD_SPACINGS = (75, 100, 125, 150, 175, 200, 225, 250)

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
    if P.get("fy") is not None:
        try:
            v = float(P["fy"])
            if 250.0 <= v <= 700.0:
                return v
        except Exception:
            pass
    for k in ("rebarGrade", "steelGrade"):
        raw = P.get(k)
        if raw:
            digits = "".join(ch for ch in str(raw) if ch.isdigit())
            if len(digits) >= 3:
                try:
                    v = float(digits[:3])
                    if 250.0 <= v <= 700.0:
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

    pier_type = str(P.get("pier") or "circ").lower()
    found_pier = str(P.get("foundPier") or P.get("found") or "pile").lower()
    found_abut = str(P.get("foundAbut") or P.get("found") or found_pier).lower()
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

    if bt != "boxb":
        if n_spans > 1:
            pc_ov: dict[str, Any] = {"capL": round(deck_w * 1000)}
            cap_d_mm = _to_mm(P.get("_liveCapD") or P.get("capD"))
            if cap_d_mm:
                pc_ov["capD"] = cap_d_mm
            targets.append(("pier_cap", "pier_cap", pc_ov, fck_s))
            p_sc = "pier_rect" if pier_type in ("wall", "hammer", "rect") else "pier_circ"
            p_ov: dict[str, Any] = {}
            pier_d_mm = _to_mm(P.get("pierD") or P.get("pDia") or P.get("_livePierD"))
            pier_h_mm = _to_mm(P.get("_livePierH") or P.get("pierH"))
            if pier_d_mm:
                if p_sc == "pier_circ":
                    p_ov["dia"] = pier_d_mm
                else:
                    p_ov["by"] = pier_d_mm
            if pier_h_mm:
                p_ov["hz"] = pier_h_mm
            targets.append((p_sc, "pier_stem", p_ov, fck_s))
        f_sc = "well_caisson" if "well" in found_abut else ("open_footing" if ("open" in found_abut or "raft" in found_abut) else "pile_cap")
        f_ov: dict[str, Any] = {}
        if f_sc == "pile_cap":
            pf_d_mm = _to_mm(P.get("pfD") or P.get("pileD"))
            pc_d_mm = _to_mm(P.get("_liveFndD") or P.get("pcD"))
            if pf_d_mm:
                f_ov["pileDia"] = pf_d_mm
            if pc_d_mm:
                f_ov["pcD"] = pc_d_mm
        elif f_sc == "open_footing":
            af_t_mm = _to_mm(P.get("afT") or P.get("_liveFndD"))
            if af_t_mm:
                f_ov["ftD"] = af_t_mm
        targets.append((f_sc, "foundation", f_ov, fck_s))
        ab_ov: dict[str, Any] = {"abL": round(deck_w * 1000)}
        ab_h_mm = _to_mm(P.get("_liveAbH") or P.get("abH"))
        ab_t_mm = _to_mm(P.get("_liveAbT") or P.get("abT"))
        if ab_h_mm:
            ab_ov["abH"] = ab_h_mm
        if ab_t_mm:
            ab_ov["abT"] = ab_t_mm
        targets.append(("abutment", "abutment", ab_ov, fck_s))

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

    auto_map = store_snap.get("auto_optimized") or {}
    ao = auto_map.get(bridge_comp)
    if isinstance(ao, dict) and str(ao.get("studioComp") or studio_comp) == studio_comp:
        st_l = (ao.get("studioState") or {}).get("layers")
        if isinstance(st_l, list) and st_l and (ao.get("userExplicitDecision") or ao.get("midasOptimized")):
            # If a shape-bound preferred template (e.g. SL-06 for PSC deck slab) is required,
            # ignore stale overlays derived from an incompatible shape (e.g. SL-01 solid slab)!
            ao_base = str(ao.get("base_template_id") or ao.get("baseTemplateId") or "")
            if not (preferred_template_id == "SL-06" and ao_base in ("SL-01", "SL-02", "SL-03", "SL-04", "SL-05")):
                return copy.deepcopy(ao), "applied_decision"

    def_map = store_snap.get("default_templates") or {}
    custom_list = store_snap.get("custom_templates") or []
    pinned_id = def_map.get(bridge_comp)
    if pinned_id:
        for ct in custom_list:
            if str(ct.get("id")) == str(pinned_id) and str(ct.get("studioComp") or studio_comp) == studio_comp:
                if isinstance((ct.get("studioState") or {}).get("layers"), list) and ct["studioState"]["layers"]:
                    ct_base = str(ct.get("base_template_id") or ct.get("baseTemplateId") or "")
                    if not (preferred_template_id == "SL-06" and ct_base in ("SL-01", "SL-02", "SL-03", "SL-04", "SL-05")):
                        return copy.deepcopy(ct), "custom_default"
        bt_p = get_builtin_by_id(str(pinned_id))
        if isinstance(bt_p, dict) and str(bt_p.get("studioComp") or studio_comp) == studio_comp:
            if not (preferred_template_id == "SL-06" and str(bt_p.get("id")) in ("SL-01", "SL-02", "SL-03", "SL-04", "SL-05")):
                return copy.deepcopy(bt_p), "builtin_default"

    if isinstance(pref_b, dict):
        out_p = copy.deepcopy(pref_b)
        out_p["component"] = bridge_comp
        return out_p, "builtin_shape_matched"

    std = get_default_builtin_for_component(studio_comp)
    if not isinstance(std, dict):
        raise ValueError(f"No built-in template found for component '{studio_comp}'")
    return copy.deepcopy(std), "builtin_standard"


def _layer_role_constraints(studio_comp: str, role: str) -> dict[str, Any]:
    """Return practical Indian highway bar diameter & spacing bounds for a layer role."""
    r = str(role or "main").lower()
    if r in ("pt_tendon", "prestress", "tendon"):
        return {"locked": True, "dias": (15,), "spacings": (100,), "kind": "pt"}
    if r in ("tie", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie"):
        is_girder = studio_comp in ("tbeam_3g", "psci_girder", "psc_box_1cell", "pier_cap", "cross_girder")
        return {
            "locked": False,
            "dias": (12, 16) if is_girder else (10, 12, 16),
            "spacings": (75, 100, 125, 150, 175, 200),
            "kind": "stirrup",
        }
    if r in ("main",):
        is_heavy = studio_comp in ("tbeam_3g", "psci_girder", "psc_box_1cell", "pier_cap", "pier_circ", "pier_rect", "well_caisson")
        return {
            "locked": False,
            "dias": (16, 20, 25, 28, 32) if is_heavy else (12, 16, 20, 25, 28, 32),
            "spacings": (100, 125, 150, 175, 200),
            "kind": "main",
        }
    if r in ("curtailed", "top_bar"):
        return {
            "locked": False,
            "dias": (12, 16, 20, 25, 28, 32),
            "spacings": (100, 125, 150, 175, 200),
            "kind": "flex_secondary",
        }
    if r in ("deck_tr", "earth_horz", "front_horz", "end_vert", "haunch", "inner_ring"):
        return {
            "locked": False,
            "dias": (10, 12, 16, 20, 25),
            "spacings": (100, 125, 150, 175, 200),
            "kind": "secondary",
        }
    # skin, link, tf_hairpin, tf_soffit, cb_long, chair_link, jack_mesh
    return {
        "locked": False,
        "dias": (8, 10, 12, 16, 20),
        "spacings": (100, 125, 150, 175, 200, 250),
        "kind": "detail",
    }


def _compute_layer_provision(ly: dict[str, Any]) -> tuple[float, str, str]:
    """Return `(provided_value, unit_str, current_desc_str)` for a single bar layer."""
    dia = int(round(float(ly.get("dia") or 16)))
    alt_dia = int(round(float(ly.get("altDia") or 0)))
    mode = str(ly.get("mode") or "spacing").lower()
    role = str(ly.get("role") or "main").lower()
    area1 = _bar_area_mm2(dia, alt_dia)
    dia_lbl = f"{dia}Ø/{alt_dia}Ø" if alt_dia > 0 else f"{dia}Ø"

    if role in ("tie", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie"):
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


def _compute_layer_demand(
    studio_comp: str,
    ly: dict[str, Any],
    all_layers: list[dict[str, Any]],
    params: dict[str, Any],
    stations: list[dict[str, Any]],
    fck_mpa: float,
    fy_mpa: float = 500.0,
) -> tuple[float, float, str]:
    """Compute `(ast_load_req, ast_code_min, clause_note)` in the SAME unit as `_compute_layer_provision(ly)`."""
    role = str(ly.get("role") or "main").lower()
    mode = str(ly.get("mode") or "spacing").lower()

    bot_peak = max((float(s.get("ast_req_bot", 0.0)) for s in stations), default=1200.0)
    top_peak = max((float(s.get("ast_req_top", 0.0)) for s in stations), default=0.0)
    sh_end = max(
        (float(s.get("asv_req_mm2_m", 0.0)) for s in stations if float(s.get("ratio", 0.5)) <= 0.26 or float(s.get("ratio", 0.5)) >= 0.74),
        default=max((float(s.get("asv_req_mm2_m", 0.0)) for s in stations), default=450.0),
    )

    bw = float(params.get("webB") or params.get("cgW") or params.get("abT") or params.get("wallT") or 400.0)
    D_tot = float(
        params.get("girderD") or params.get("boxD") or params.get("capD") or params.get("cgD")
        or params.get("slD") or params.get("pcD") or params.get("ftD") or params.get("abT") or 1200.0
    )
    slab_t = float(params.get("slabT") or params.get("slD") or 225.0)
    fctm = 0.30 * (max(25.0, fck_mpa) ** (2.0 / 3.0))
    fy_eff = max(250.0, float(fy_mpa or 500.0))
    rho_min_flex = max(0.0013, 0.26 * (fctm / fy_eff))

    # Count companion flexural layers sharing bottom or top tension
    bot_peers = [x for x in all_layers if str(x.get("role", "")).lower() in ("main", "curtailed") and x.get("visible", True) is not False]
    top_peers = [x for x in all_layers if str(x.get("role", "")).lower() in ("top_bar",) and x.get("visible", True) is not False]

    if role in ("tie", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie"):
        rho_w_min = 0.072 * math.sqrt(max(25.0, fck_mpa)) / fy_eff
        asv_min = max(320.0, rho_w_min * min(bw, 600.0) * 1000.0)
        if role in ("hinge_hoop", "diamond_tie"):
            asv_min = max(asv_min, 520.0)
            load_v = max(sh_end * 0.65, asv_min)
            return round(load_v, 1), round(asv_min, 1), "IRC:112 Cl. 17.2 Seismic Confinement"
        return round(sh_end, 1), round(asv_min, 1), "IRC:112 Cl. 10.3.2 Shear Stirrups"

    if role == "main":
        if mode == "count":
            # If a curtailed layer exists in same girder, main carries through-span (at least 55% of peak, plus residual after curtailed)
            other_bot_prov = sum(_compute_layer_provision(x)[0] for x in bot_peers if x is not ly and str(x.get("mode", "")).lower() == "count")
            ast_load = max(0.55 * bot_peak, bot_peak - other_bot_prov) if other_bot_prov > 0 else bot_peak
            if studio_comp in ("pier_circ", "pier_rect", "well_caisson"):
                ag = (PI * (float(params.get("dia", 1400)) ** 2) / 4.0) if studio_comp == "pier_circ" else (float(params.get("bx", 1200)) * float(params.get("by", 1000)))
                ast_min = max(0.008 * ag * 0.72, 1600.0)
                return round(max(ast_load, ast_min * 0.9), 1), round(ast_min, 1), "IRC:112 Cl. 16.2 Pier Min 0.8% Ag"
            ast_min = max(rho_min_flex * bw * max(300.0, D_tot - 60.0), 800.0)
            return round(ast_load, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.1.1 Main Flexure"
        # Spacing mode (slab / wall / footing / box culvert): per-metre demand
        w_m = max(1.0, float(params.get("abL") or params.get("slW") or params.get("ftY") or params.get("pcY") or params.get("barrel") or 1000.0) / 1000.0)
        ast_load_m = bot_peak if bot_peak <= 6000.0 else (bot_peak / w_m)
        eff_t = min(D_tot, 1000.0)
        ast_min_m = max(rho_min_flex * 1000.0 * max(180.0, eff_t - 60.0), 450.0)
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 / IRC:78 Main Tension per m"

    if role == "curtailed":
        if mode == "count":
            main_prov = sum(_compute_layer_provision(x)[0] for x in bot_peers if x is not ly and str(x.get("mode", "")).lower() == "count")
            ast_load = max(0.0, bot_peak - main_prov)
            ast_min = max(0.25 * rho_min_flex * bw * max(300.0, D_tot - 60.0), 600.0)
            return round(ast_load, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.1 Curtailed Midspan Tension"
        w_m = max(1.0, float(params.get("abL") or params.get("slW") or params.get("ftY") or params.get("pcY") or 1000.0) / 1000.0)
        ast_load_m = (0.72 * bot_peak) if bot_peak <= 6000.0 else (0.72 * bot_peak / w_m)
        ast_min_m = max(0.0012 * 1000.0 * min(D_tot, 800.0), 420.0)
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 Secondary / Opposite-Face Flexure"

    if role == "top_bar":
        if mode == "count":
            share = max(1, len(top_peers))
            ast_load = top_peak / share
            ast_min = max(0.0010 * bw * max(300.0, D_tot - 60.0), 450.0)
            return round(ast_load, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.1 Top Hogging / Hanger"
        ast_load_m = top_peak if top_peak <= 4000.0 else (top_peak / 4.0)
        ast_min_m = max(0.0012 * 1000.0 * min(slab_t, 500.0), 360.0)
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 Top Continuity / Crack Control"

    if role == "deck_tr":
        ast_load_m = max(580.0, 0.0024 * 1000.0 * max(180.0, slab_t - 45.0))
        ast_min_m = max(rho_min_flex * 1000.0 * max(180.0, slab_t - 45.0), 340.0)
        return round(ast_load_m, 1), round(ast_min_m, 1), "IRC:112 Annex B-3 Deck / Transverse Main"

    if role in ("skin", "earth_horz", "front_horz", "end_vert", "inner_ring"):
        if mode == "count":
            ast_min = max(0.0010 * bw * max(400.0, D_tot), 450.0)
            return round(ast_min * 0.90, 1), round(ast_min, 1), "IRC:112 Cl. 16.5.5 Side-Face Skin Steel"
        ast_min_m = max(0.0012 * 1000.0 * min(D_tot, 600.0), 340.0)
        return round(ast_min_m * 0.95, 1), round(ast_min_m, 1), "IRC:112 Cl. 16.6.2 Horizontal / Skin Steel"

    # link, haunch, cb_long, tf_hairpin, tf_soffit, chair_link, jack_mesh
    if mode == "count":
        ast_min = 380.0
        return round(ast_min * 0.9, 1), round(ast_min, 1), "IRC:112 / SP:34 Nominal Detailing Steel"
    ast_min_m = max(0.0012 * 1000.0 * min(slab_t, 350.0), 314.0)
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
) -> dict[str, Any]:
    """Find the single cleanest, safest dia or spacing change for this exact bar layer."""
    cns = _layer_role_constraints(studio_comp, str(ly.get("role") or "main"))
    if cns["locked"]:
        return {"status": "LOCKED", "action": None}

    dc_now = ast_req / max(1.0, ast_prov)
    dia_now = int(round(float(ly.get("dia") or 16)))
    mode = str(ly.get("mode") or "spacing").lower()
    is_stirrup = cns["kind"] == "stirrup"
    sp_now = int(round(float((ly.get("endPitchMm") if is_stirrup else ly.get("qty")) or 150)))
    mid_now = int(round(float(ly.get("midPitchMm") or sp_now))) if is_stirrup else sp_now

    def _eval_candidate(new_dia: int, new_sp: int, change_kind: str, change_label: str) -> dict[str, Any]:
        cand_ly = copy.deepcopy(ly)
        cand_ly["dia"] = new_dia
        cand_ly["altDia"] = 0
        if is_stirrup:
            cand_ly["endPitchMm"] = new_sp
            cand_ly["qty"] = new_sp
            cand_ly["midPitchMm"] = max(new_sp, min(200, int(round((new_sp * 1.4) / 25.0) * 25))) if mid_now > sp_now else new_sp
        elif mode == "spacing":
            cand_ly["qty"] = new_sp
        new_prov, unit_s, new_desc = _compute_layer_provision(cand_ly)
        new_dc = round(ast_req / max(1.0, new_prov), 3)
        cand_layers = copy.deepcopy(all_layers)
        cand_layers[layer_idx] = cand_ly
        new_comp_kg, _ = _evaluate_layers_weight_kg(studio_comp, params, cover, cand_layers, pattern, cut_ratio, stirrup_zone)
        delta_kg = round(new_comp_kg - base_comp_kg, 1) if base_comp_kg > 0 and new_comp_kg > 0 else round((new_prov - ast_prov) / max(1.0, ast_prov) * 120.0, 1)
        return {
            "change_kind": change_kind,
            "change_label": change_label,
            "new_dia": new_dia,
            "new_spacing": new_sp if (is_stirrup or mode == "spacing") else None,
            "new_endPitchMm": cand_ly.get("endPitchMm") if is_stirrup else None,
            "new_midPitchMm": cand_ly.get("midPitchMm") if is_stirrup else None,
            "new_qty": cand_ly.get("qty"),
            "new_provision_text": new_desc,
            "new_ast_prov": new_prov,
            "new_dc": new_dc,
            "delta_kg": delta_kg,
            "cost_delta_inr": round(delta_kg * STEEL_RATE_INR_PER_KG, 0),
        }

    # CASE 1: LESS STEEL (DEFICIT -> D/C > 1.00) -> MUST INCREASE DIA OR TIGHTEN SPACING!
    if dc_now > 1.005:
        cands: list[dict[str, Any]] = []
        for nd in cns["dias"]:
            if nd > dia_now:
                ev = _eval_candidate(nd, sp_now, "increase_dia", f"Increase dia {dia_now}→{nd} mm")
                if ev["new_dc"] <= 0.99:
                    cands.append(ev)
                    break
        if is_stirrup or mode == "spacing":
            for ns in sorted(cns["spacings"], reverse=True):
                if ns < sp_now:
                    ev = _eval_candidate(dia_now, ns, "tighten_spacing", f"Tighten spacing {sp_now}→{ns} c/c")
                    if ev["new_dc"] <= 0.99:
                        cands.append(ev)
                        break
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
                new_prov, _, new_desc = _compute_layer_provision(cand_ly)
                cand_layers = copy.deepcopy(all_layers)
                cand_layers[layer_idx] = cand_ly
                new_comp_kg, _ = _evaluate_layers_weight_kg(studio_comp, params, cover, cand_layers, pattern, cut_ratio, stirrup_zone)
                dkg = round(new_comp_kg - base_comp_kg, 1) if base_comp_kg > 0 and new_comp_kg > 0 else 180.0
                cands.append({
                    "change_kind": "increase_count",
                    "change_label": f"Increase to {need_q} Nos × {max_d}Ø",
                    "new_dia": max_d,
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
            else:
                max_d = max(cns["dias"])
                min_s = min(cns["spacings"]) if (is_stirrup or mode == "spacing") else sp_now
                cands.append(_eval_candidate(max_d, min_s, "increase_dia_and_spacing", f"Upgrade to {max_d}Ø" + (f" @ {min_s} c/c" if (is_stirrup or mode == "spacing") else "")))
        # Pick smallest safe weight increase
        best = min(cands, key=lambda c: (0 if c["new_dc"] <= 0.99 else 1, c["delta_kg"]))
        return {"status": "LESS", "action": best}

    # CASE 2: MORE STEEL (EXCESS -> check if reducing dia OR widening spacing stays strictly SAFE <= 0.98!)
    if dc_now < 0.86:
        cands = []
        # Prefer diameter step-down first (exact Kapil Sir example: "reduced in dia from 16 to 12")
        for nd in sorted(cns["dias"], reverse=True):
            if nd < dia_now:
                ev = _eval_candidate(nd, sp_now, "reduce_dia", f"Reduce dia {dia_now}→{nd} mm")
                if ev["new_dc"] <= 0.98 and ev["delta_kg"] < -1.0:
                    cands.append(ev)
        # Also test spacing widening for spacing/stirrup bars
        if is_stirrup or mode == "spacing":
            for ns in sorted(cns["spacings"]):
                if ns > sp_now:
                    ev = _eval_candidate(dia_now, ns, "widen_spacing", f"Widen spacing {sp_now}→{ns} c/c")
                    if ev["new_dc"] <= 0.98 and ev["delta_kg"] < -1.0:
                        cands.append(ev)
        if cands:
            # Pick maximum safe steel saving (ties prefer clean dia reduction)
            best = min(cands, key=lambda c: (c["delta_kg"], 0 if c["change_kind"] == "reduce_dia" else 1))
            return {"status": "MORE", "action": best}

    return {"status": "OPTIMAL", "action": None}


def build_bridge_bar_decision_board(payload: dict[str, Any]) -> dict[str, Any]:
    """Build the complete One-Place Tabular Bar-by-Bar Steel Decision Board across ALL active bridge components."""
    targets, meta = _resolve_active_bridge_targets(payload)
    store_snap = get_store_snapshot()
    live_overrides = payload.get("studio_overrides") if isinstance(payload.get("studio_overrides"), dict) else {}

    active_run = payload.get("active_run") if isinstance(payload.get("active_run"), dict) else {}
    fs_summary = active_run.get("final_summary") if isinstance(active_run.get("final_summary"), dict) else {}
    seg_audit = fs_summary.get("segment_ast_audit") if isinstance(fs_summary.get("segment_ast_audit"), dict) else {}
    audit_by_studio = {str(c.get("studio_comp")): c for c in (seg_audit.get("components") or []) if isinstance(c, dict) and c.get("studio_comp")}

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
    midas_design_ast = payload.get("midas_design_ast") if isinstance(payload.get("midas_design_ast"), dict) else None
    stage1_checks = payload.get("stage1_checks") if isinstance(payload.get("stage1_checks"), list) else None
    P_dict = payload.get("P") if isinstance(payload.get("P"), dict) else {}

    pref_map = meta.get("preferred_templates") if isinstance(meta.get("preferred_templates"), dict) else {}
    for sc, bk, p_ov, fck_c in targets:
        pref_tid = pref_map.get((sc, bk))
        live_ov_for_slot = live_overrides.get(bk) or (live_overrides.get(sc) if bk != "cross_girder_int" else None)
        tpl, tpl_src = _resolve_active_template_for_comp(sc, bk, store_snap, live_ov_for_slot, preferred_template_id=pref_tid)
        st = tpl.get("studioState") if isinstance(tpl.get("studioState"), dict) else {}
        base_params = copy.deepcopy(COMPONENT_DEFAULT_PARAMS.get(sc) or {})
        if isinstance(st.get("params"), dict):
            base_params.update(st["params"])
        base_params.update(p_ov)
        if tpl_src == "live_studio" and (live_overrides.get(sc) or {}).get("cover") is not None:
            cov = float(live_overrides[sc]["cover"])
        elif meta.get("clear_cover") is not None:
            cov = float(meta["clear_cover"])
        else:
            cov = float(st.get("cover") or tpl.get("cover") or tpl.get("coverMm") or 50.0)
        fy_c = float(meta.get("fy_mpa") or 500.0)
        pat = str(st.get("activePattern") or tpl.get("pattern") or "alternate_curtailed")
        cut_r = float(st.get("cutRatio") or tpl.get("cutRatio") or 0.20)
        st_z = str(st.get("stirrupZone") or tpl.get("stirrupZone") or "zoned_3")
        layers = [copy.deepcopy(ly) for ly in (st.get("layers") or []) if isinstance(ly, dict) and ly.get("visible", True) is not False]

        # K-177: Primary Vetting Source = MIDAS Civil NX Direct IRC:112 Design Ast_req (if available)
        midas_ast = resolve_component_midas_ast(sc, active_run=active_run, explicit_map=midas_design_ast)
        aud = audit_by_studio.get(sc)
        st_forces = None
        ast_vetted = False
        force_source = "Preliminary IRC:112 (Fallback)"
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
            force_source = "MIDAS Civil NX FEA → IRC:112"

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
                "layers": layers,
                "station_forces": st_forces,
            })
            stations = ast_eval.get("stations") or []
        except Exception:
            stations = []

        if midas_ast:
            ast_vetted = True
            force_source = str(midas_ast.get("source_label") or "MIDAS Civil NX IRC:112 Design")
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
        else:
            comp_disp = COMP_DISPLAY_NAMES.get(sc, sc)
        c_less = c_more = c_opt = 0

        for idx, ly in enumerate(layers):
            mark = str(ly.get("mark") or ly.get("id") or f"B{idx + 1}")
            ly_id = str(ly.get("id") or f"L{idx + 1}")
            desc = str(ly.get("desc") or ly.get("name") or ly.get("label") or ly.get("role") or mark)
            role = str(ly.get("role") or "main").lower()
            col_hex = str(ly.get("color") or "#ef4444")
            col_name = hex_to_3d_color_name(col_hex)

            ast_prov, unit_s, cur_text = _compute_layer_provision(ly)
            ast_load, ast_min, clause_ref = _compute_layer_demand(sc, ly, layers, base_params, stations, fck_c, fy_mpa=fy_c)
            ast_req = round(max(ast_load, ast_min), 1)
            dc = round(ast_req / max(1.0, ast_prov), 3) if role != "pt_tendon" else 0.85
            excess_pct = round(((ast_prov - ast_req) / max(1.0, ast_req)) * 100.0, 1)

            prop = _propose_bar_change(sc, ly, layers, idx, base_params, cov, pat, cut_r, st_z, ast_prov, ast_req, comp_kg)
            status = prop["status"]
            act = prop["action"]

            if status == "LESS":
                n_less += 1
                c_less += 1
                tot_deficit_add_kg += max(0.0, float((act or {}).get("delta_kg") or 0.0))
                if act and act["change_kind"] == "increase_dia":
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — LESS steel (D/C = {dc:.2f}, unsafe). "
                        f"Increase dia from {int(ly.get('dia', 16))} mm to {act['new_dia']} mm "
                        f"({act['new_provision_text']}, new D/C = {act['new_dc']:.2f} SAFE). If yes, click Apply."
                    )
                    btn_lbl = f"✓ Yes · {int(ly.get('dia', 16))}Ø → {act['new_dia']}Ø"
                elif act and act["change_kind"] == "tighten_spacing":
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — LESS steel (D/C = {dc:.2f}, unsafe). "
                        f"Tighten spacing to {act['new_spacing']} mm c/c "
                        f"({act['new_provision_text']}, new D/C = {act['new_dc']:.2f} SAFE). If yes, click Apply."
                    )
                    btn_lbl = f"✓ Yes · {act['new_spacing']} c/c"
                else:
                    stmt = (
                        f"The {desc} of {comp_disp} is currently {cur_text}, 3D colour is {col_name}, "
                        f"bar code is {mark} — LESS steel (D/C = {dc:.2f}). "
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
                stmt = (
                    f"The {desc} of {comp_disp} ({cur_text}, 3D colour: {col_name}, code: {mark}) is a "
                    f"Prestressed HTS LRPC Tendon — locked to PT profile."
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
            is_stirrup_r = role in ("tie", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie")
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
                "row_id": f"{bk}:{sc}:{ly_id}:{mark}" if bk == "cross_girder_int" else f"{sc}:{ly_id}:{mark}",
                "component": sc,
                "bridge_component": bk,
                "component_name": comp_disp,
                "template_id": str(tpl.get("id") or sc),
                "template_source": tpl_src,
                "force_source": force_source,
                "ast_vetted": ast_vetted,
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
                "dc": dc,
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

    # Sort rows so LESS (unsafe) appear first, then MORE (economical savings), then OPTIMAL, then LOCKED
    _prio = {"LESS": 0, "MORE": 1, "OPTIMAL": 2, "LOCKED": 3}
    rows_sorted = sorted(rows, key=lambda r: (_prio.get(r["status"], 9), r["component_name"], r["layer_index"]))

    # K-180: Dual-Stage Concrete Checks (Preliminary or Post-MIDAS) with pre-filled editable inputs
    concrete_board = build_concrete_check_rows(
        P_dict,
        stage=stage,
        active_run=active_run,
        stage1_checks=stage1_checks,
        midas_ast_map=midas_design_ast,
    )
    vetted_comps = [c["component"] for c in comp_summaries if "MIDAS Civil NX IRC:112 Design" in str(c.get("force_source") or "")]
    midas_ast_status = get_midas_ast_summary()
    midas_ast_status["vetted_active_components"] = vetted_comps
    midas_ast_status["using_midas_vetted_ast"] = bool(vetted_comps)

    return {
        "ok": True,
        "stage": concrete_board["stage"],
        "bridge_meta": meta,
        "standard_templates_untouched": True,
        "midas_ast_status": midas_ast_status,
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
        live_ov_for_slot = live_overrides.get(bk) or (live_overrides.get(sc) if bk != "cross_girder_int" else None)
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
            is_st_m = role_m in ("tie", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie")
            has_zoned_pitches = (matched_ly.get("endPitchMm") is not None) or (matched_ly.get("midPitchMm") is not None)
            orig_ep = float(matched_ly.get("endPitchMm") or old_qty or 150)
            orig_mp = float(matched_ly.get("midPitchMm") or orig_ep)
            if act.get("new_dia") is not None:
                matched_ly["dia"] = max(6, min(40, int(round(float(act["new_dia"])))))
                matched_ly["altDia"] = 0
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
                matched_ly["qty"] = max(1, min(80, int(round(float(act["new_count"])))))
            elif act.get("new_qty") is not None:
                matched_ly["qty"] = max(1, int(round(float(act["new_qty"]))))

            note = f"{matched_ly.get('mark', target_mk)}: {old_dia}Ø/{old_qty} → {matched_ly.get('dia')}Ø/{matched_ly.get('qty')}"
            comp_notes.append(note)
            applied_changes.append(f"{COMP_DISPLAY_NAMES.get(sc, sc)} [{note}]")

        st["layers"] = layers
        new_kg, _ = _evaluate_layers_weight_kg(sc, base_params, cov, layers, pat, cut_r, st_z)
        base_id = str(tpl.get("base_template_id") or tpl.get("baseTemplateId") or tpl.get("id") or sc)
        slot_tag = f"{bk.upper()}_{sc.upper()}" if bk == "cross_girder_int" else sc.upper()
        overlay_tpl = {
            "id": f"BAR_DEC_{slot_tag}",
            "name": f"Bar-Decision Tuned ({base_id})",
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
            "tunedChanges": comp_notes[-16:],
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
            dec_lbl = "; ".join(str(n) for n in comp_notes[-3:])[:70]
            cust_tpl = dict(overlay_tpl)
            cust_tpl["id"] = f"CUST-BARDEC-{slot_tag}"
            cust_tpl["name"] = "Bar-Decision %s (%s)" % (COMP_DISPLAY_NAMES.get(sc, sc), dec_lbl)
            cust_tpl["source"] = "bar_decision"
            cust_tpl["userExplicitDecision"] = True
            cust_tpl["tunedChanges"] = comp_notes[-16:]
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
            live_ov_for_slot = live_overrides.get(bk) or (live_overrides.get(sc) if bk != "cross_girder_int" else None)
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
            fname = f"3D_TEMPLATE_{sc.upper()}.lsp"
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


def _compliance_warnings(studio_comp, ly_after, params, ast_req, ast_prov, clause_ref=""):
    """Check an engineer's manual bar change against Indian code / IRC limits (knowledge-base rules)."""
    warnings = []
    dia = int(round(float(ly_after.get("dia") or 16)))
    role = str(ly_after.get("role") or "main").lower()
    mode = str(ly_after.get("mode") or "spacing").lower()
    cns = _layer_role_constraints(studio_comp, role)

    if cns.get("locked"):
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
    if role in ("stirrup", "tie", "link", "shear_loop", "bulb_link"):
        sp_end = float(ly_after.get("endPitchMm") or spacing or 0)
        sp_mid = float(ly_after.get("midPitchMm") or sp_end or 0)
        spacing = sp_end
        for lbl, sp in (("end zone", sp_end), ("mid zone", sp_mid)):
            if sp and sp > 300.0:
                warnings.append({
                    "code": "STIRRUP_SPACING_MAX", "severity": "warning",
                    "message": "Stirrup spacing %d mm c/c in %s exceeds 300 mm - check shear zone requirement." % (int(sp), lbl),
                    "clause": "IRC:112 cl.16.5 / IS:456 26.5.1.5",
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
        std_sp = cns.get("spacings") or STD_SPACINGS
        if int(round(spacing)) not in [int(s) for s in std_sp]:
            warnings.append({
                "code": "NON_STANDARD_SPACING", "severity": "warning",
                "message": "Spacing %d mm c/c is not a standard code spacing for this bar role (standard: %s)." % (int(round(spacing)), ", ".join(str(int(s)) for s in std_sp)),
                "clause": "IS:2502 / consultant drafting practice",
            })

    if ast_prov + 1e-6 < ast_req:
        warnings.append({
            "code": "BELOW_REQUIRED_STEEL", "severity": "error",
            "message": "Ast_provided = %.0f mm2 is BELOW the required Ast = %.0f mm2 - this change is UNSAFE." % (ast_prov, ast_req),
            "clause": str(clause_ref or "IRC:112 flexure/shear design"),
        })
    elif ast_prov > 1.9 * max(1.0, ast_req):
        warnings.append({
            "code": "OVER_PROVIDED", "severity": "warning",
            "message": "Ast_provided = %.0f mm2 is %.0f %% above Ast_required = %.0f mm2 - safe but uneconomical (steel wastage)." % (ast_prov, (ast_prov / max(1.0, ast_req) - 1.0) * 100.0, ast_req),
            "clause": "IRC:112 economy / optimisation",
        })
    return warnings


def _resolve_target_layers(payload, studio_comp, bridge_comp, preferred_template_id: str | None = None):
    """Resolve the live (default/custom/overlay) template layers + params for one component."""
    store_snap = get_store_snapshot()
    live_overrides = payload.get("studio_overrides") if isinstance(payload.get("studio_overrides"), dict) else {}
    live_ov = live_overrides.get(bridge_comp) or (live_overrides.get(studio_comp) if bridge_comp != "cross_girder_int" else None)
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


def preview_bar_change(payload: dict[str, Any]) -> dict[str, Any]:
    """Preview + re-check an engineer's MANUAL bar change (dia / count-size / both) BEFORE applying."""
    payload = payload if isinstance(payload, dict) else {}
    req = payload.get("change") if isinstance(payload.get("change"), dict) else {}
    manual = payload.get("manual") if isinstance(payload.get("manual"), dict) else (req.get("manual") or {})
    studio_comp = str(req.get("component") or manual.get("component") or "").strip()
    bridge_comp = str(req.get("bridge_component") or STUDIO_TO_BRIDGE_COMP.get(studio_comp, "rcc_girder"))
    layer_id = str(req.get("layer_id") or "")
    mark = str(req.get("mark") or "")
    if not studio_comp:
        raise ValueError("component is required for a manual bar change")

    targets, meta = _resolve_active_bridge_targets(payload)
    fck_map = {sc: fck for (sc, bk, ov, fck) in targets}
    fck = float(fck_map.get(studio_comp) or 35.0)
    pref_map = meta.get("preferred_templates") if isinstance(meta.get("preferred_templates"), dict) else {}
    pref_tid = req.get("template_id") or pref_map.get((studio_comp, bridge_comp))
    tpl, tpl_src, base_params, layers, cov, pat, cut_r, st_z = _resolve_target_layers(payload, studio_comp, bridge_comp, preferred_template_id=pref_tid)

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
        is_st_a = role_a in ("tie", "stirrup", "shear_loop", "hinge_hoop", "diamond_tie")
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

    # Re-run the SAME design demand engine immediately after the change
    stations = []
    try:
        ast_eval = evaluate_studio_segment_ast({
            "component": studio_comp,
            "bridge_component": bridge_comp,
            "params": base_params,
            "cover": cov,
            "fck_mpa": fck,
            "fy_mpa": 500.0,
            "continuous": meta["continuous"],
            "seismic_zone": meta["seismic_zone"],
            "layers": layers_after,
        })
        stations = ast_eval.get("stations") or []
    except Exception:
        stations = []

    ast_prov_before, unit_s, text_before = _compute_layer_provision(before)
    ast_prov, _unit_s, text_after = _compute_layer_provision(after)
    ast_load, ast_min, clause_ref = _compute_layer_demand(studio_comp, after, layers_after, base_params, stations, fck)
    ast_req = round(max(ast_load, ast_min), 1)
    dc = round(ast_req / max(1.0, ast_prov), 3)
    if dc > 1.005:
        status = "LESS"
    elif dc < 0.86:
        status = "MORE"
    else:
        status = "OPTIMAL"
    warnings = _compliance_warnings(studio_comp, after, base_params, ast_req, ast_prov, clause_ref)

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
