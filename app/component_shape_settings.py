# -*- coding: utf-8 -*-
"""3D Bridge Component Shape Settings Schema, IRC Auto-Sizing Rules & Presets (v6.44.0 — K-145/K-146).

Single source of truth for user-configurable default 3D shapes AND rule-based automatic
dimensioning across:
  - Frontend Three.js Live 3D Viewer (`frontend/bridge_3d_viewer.js`)
  - Frontend Tabbed Component Shape Settings Panel (`frontend/component_shape_settings.js`)
  - Python 3D BIM DXF Exporter (`app/bridge_3d_pure_dxf_exporter.py`)
  - Handover Pack JSON (`bridge_3d_handover.json`)
"""
from __future__ import annotations

import math
from typing import Any

DEFAULT_COMPONENT_SHAPES: dict[str, Any] = {
    "preset": "nhai_irc_standard",
    # Master Auto-Sizing Switch (IRC:78 / MoRTH rules compute wall lengths, heel, cap overhang automatically)
    "auto_size_rules": True,
    # 1. Open / Raft Footing
    "footing_profile": "sloped",                # "sloped" | "stepped" | "flat"
    "footing_abut_symmetry": "asymmetric",      # "asymmetric" | "symmetric"
    "footing_edge_ratio": 0.50,                 # 0.40..0.75 (h_edge / h_max)
    "footing_collar_mm": 220,                   # 150..350 (flat shuttering bench around stem)
    # 2. Abutment Top / Cap, Dirt Wall & Stoppers
    "abut_cap_profile": "curved",               # "curved" (OT Concave Curve) | "chamfered" (45 deg SUB01) | "flat"
    "abut_cap_front_proj_mm": 200,              # 100..500 (realistic span-side overhang; 0 = Auto)
    "abut_cap_front_auto": True,                # True = IRC auto (150-250mm), False = use abut_cap_front_proj_mm
    "abut_seismic_stoppers": True,              # True | False
    "abut_approach_corbel": True,               # True | False (300x300 45 deg corbel)
    "approach_slab_len_m": 3.5,                 # 0..6.0 (standard IRC 3.5m)
    # 3. Abutment Wing Walls & Return Walls
    "wing_wall_type": "return_parallel",        # "return_parallel" | "splayed_30" | "splayed_45" | "straight_90" | "l_shaped" | "none"
    "return_wall_bottom": "sloped",             # "sloped" (Cantilever 1:1.5) | "stepped" | "full_depth" (Seated on Heel)
    "wing_top_profile": "sloped",               # "sloped" (Smooth 1:S_H Coping) | "level" | "stepped" (Gentle 4-Step Coping)
    "wing_base_profile": "stepped",             # "stepped" (IRC:78 Bottom Stepped Fdn from Abut Fdn RL -> Bank) | "uniform_abut" | "bank_level"
    "wing_footing_section": "t_shaped",         # "t_shaped" (Inverted-T Toe+Heel) | "l_shaped" (Inward Heel-Only L-Footing, Zero Outer Toe)
    "wing_slope_ratio": 1.5,                    # 1.5 (IRC 1:1.5) | 1.75 | 2.0 (Soft Soil 1:2.0)
    "return_wall_section": "tapered",           # "tapered" (450->750/850mm) | "uniform"
    "wing_len_mode": "auto",                    # "auto" (IRC rule) | "manual"
    "wing_len_manual_m": 4.0,                   # 2.5..12.0 when wing_len_mode == "manual"
    "wing_top_thk_mm": 450,                     # 300..600
    "wing_stone_pitching": True,                # True = Quarter-Cone 1:1.5/1:2 Stone Pitching + Curved Toe Wall + Boulder Apron (parallel return)
    # 4. Pier Cap & Pier Shaft
    "pier_cap_profile": "curved",               # "curved" (Concave OT Arch) | "chamfered" (Linear Taper) | "flat"
    "pier_wall_cutwater": "semicircular",       # "semicircular" | "pointed" (60 deg) | "square"
    "pier_col_collar": True,                    # True | False (base plinth + capital flare)
    "pier_cap_seat_mode": "auto",               # "auto" | "stepped_cap" | "tall_pedestal" (K-249 transition piers)
    "pier_cap_step_threshold_mm": 400.0,        # 150..800 mm soffit delta above which auto mode steps the pier cap
    # 4B. Pile Arrangement Code Geometry (K-250 — IRC:78 Cl. 709 / IS:2911)
    "pile_edge_overhang_mm": 150.0,             # 150..500 mm clear overhang beyond outer pile face (IRC:78 Cl. 709.5.1 min 150mm)
    "pile_spacing_factor": 3.0,                 # 2.5..4.0 (IRC:78 Cl. 709.3.3: 3.0D default in soil = 3.60m for D1.2m; 2.5D rock only)
    # 5. Bearings & Pedestals
    "bearing_style": "auto",                    # "auto" (honors Input Bearing Type, else POT >=22m / Elasto <22m) | "pot_ptfe" | "spherical" | "elastomeric"
    "pedestal_chamfer": True,                   # True | False (45 deg top edge bevel)
    # 6. Superstructure & Culverts
    "psc_girder_profile": "3zone",              # "3zone" (End-Block + Taper + Bulb-I) | "uniform"
    "deck_overhang_profile": "tapered_camber",  # "tapered_camber" (camber + tapered soffit) | "flat_uniform"
    "deck_camber_type": "two_way",              # "two_way" (Crowned Both Ways) | "one_way_left" (Twin LHS) | "one_way_right" (Twin RHS)
    "deck_camber_pct": 2.5,                     # 1.5..4.0 (% crossfall slope, IRC:73 standard 2.5%)
    "end_diaph_jack_pads": True,                # True | False (integral jacking pedestals)
    "box_culvert_haunches": True,               # True | False (300x300 45 deg haunches + 30 deg wing walls)
}

COMPONENT_SHAPE_PRESETS: dict[str, dict[str, Any]] = {
    "nhai_irc_standard": {
        "label": "NHAI / IRC Cantilever",
        "desc": "Sloped frustum footings, curved OT caps, auto-sized 3.5-4.5m cantilever return walls, POT-PTFE bearings & 3-zone PSC girders.",
        "overrides": dict(DEFAULT_COMPONENT_SHAPES),
    },
    "katra_sub01_boxu": {
        "label": "Katra / SUB01 Box-U",
        "desc": "Sloped raft footing with extended heel, 45° haunch cap, full-depth parallel return wall + 1:1.5/1:2 Quarter-Cone Stone Pitching & Curved Boulder Apron.",
        "overrides": {
            **DEFAULT_COMPONENT_SHAPES,
            "preset": "katra_sub01_boxu",
            "abut_cap_profile": "chamfered",
            "abut_cap_front_proj_mm": 150,
            "abut_cap_front_auto": False,
            "wing_wall_type": "return_parallel",
            "return_wall_bottom": "full_depth",
            "return_wall_section": "tapered",
            "wing_stone_pitching": True,
            "pier_cap_profile": "chamfered",
            "pier_wall_cutwater": "semicircular",
        },
    },
    "pwd_sub01_chamfered": {
        "label": "River / Splayed 30° Wing",
        "desc": "Sloped footings, curved OT cap, auto-sized 30° flared smooth-sloped wing walls on IRC:78 bottom stepped foundation & pointed 60° pier cutwaters.",
        "overrides": {
            **DEFAULT_COMPONENT_SHAPES,
            "preset": "pwd_sub01_chamfered",
            "abut_cap_profile": "curved",
            "abut_cap_front_proj_mm": 220,
            "abut_cap_front_auto": True,
            "wing_wall_type": "splayed_30",
            "wing_top_profile": "sloped",
            "wing_base_profile": "stepped",
            "return_wall_bottom": "full_depth",
            "return_wall_section": "tapered",
            "wing_stone_pitching": False,
            "pier_cap_profile": "curved",
            "pier_wall_cutwater": "pointed",
        },
    },
    "compact_flat_box": {
        "label": "Flat Box (Conceptual)",
        "desc": "Flat uniform footings, rectangular caps & walls, elastomeric pads and uniform sections for quick conceptual checks.",
        "overrides": {
            **DEFAULT_COMPONENT_SHAPES,
            "preset": "compact_flat_box",
            "footing_profile": "flat",
            "footing_abut_symmetry": "symmetric",
            "abut_cap_profile": "flat",
            "abut_cap_front_proj_mm": 150,
            "abut_cap_front_auto": False,
            "abut_seismic_stoppers": False,
            "abut_approach_corbel": False,
            "wing_wall_type": "return_parallel",
            "return_wall_bottom": "full_depth",
            "return_wall_section": "uniform",
            "wing_stone_pitching": False,
            "pier_cap_profile": "flat",
            "pier_wall_cutwater": "square",
            "pier_col_collar": False,
            "bearing_style": "elastomeric",
            "pedestal_chamfer": False,
            "psc_girder_profile": "uniform",
            "deck_overhang_profile": "flat_uniform",
            "end_diaph_jack_pads": False,
            "box_culvert_haunches": False,
        },
    },
}

_VALID_ENUMS: dict[str, tuple[str, ...]] = {
    "footing_profile": ("sloped", "stepped", "flat"),
    "footing_abut_symmetry": ("asymmetric", "symmetric"),
    "abut_cap_profile": ("curved", "chamfered", "flat"),
    "wing_wall_type": ("return_parallel", "splayed_30", "splayed_45", "straight_90", "l_shaped", "none"),
    "return_wall_bottom": ("sloped", "stepped", "full_depth"),
    "wing_top_profile": ("sloped", "stepped", "level"),
    "wing_base_profile": ("stepped", "uniform_abut", "bank_level"),
    "wing_footing_section": ("t_shaped", "l_shaped"),
    "return_wall_section": ("tapered", "uniform"),
    "wing_len_mode": ("auto", "manual"),
    "pier_cap_profile": ("curved", "chamfered", "flat"),
    "pier_cap_seat_mode": ("auto", "stepped_cap", "tall_pedestal"),
    "pier_wall_cutwater": ("semicircular", "pointed", "square"),
    "bearing_style": ("auto", "pot_ptfe", "spherical", "elastomeric"),
    "psc_girder_profile": ("3zone", "uniform"),
    "deck_overhang_profile": ("tapered_camber", "flat_uniform"),
    "deck_camber_type": ("two_way", "one_way_left", "one_way_right"),
}

_BOOL_KEYS: tuple[str, ...] = (
    "auto_size_rules",
    "abut_cap_front_auto",
    "abut_seismic_stoppers",
    "abut_approach_corbel",
    "wing_stone_pitching",
    "pier_col_collar",
    "pedestal_chamfer",
    "end_diaph_jack_pads",
    "box_culvert_haunches",
)


def compute_auto_abutment_wall_dims(
    *,
    frl_m: float,
    gl_m: float,
    fnd_top_rl_m: float,
    stem_thk_m: float,
    fnd_w_long_m: float,
    fnd_u_offset_m: float,
    sgn_back: float,
    dirt_wall_thk_m: float,
    cap_back_proj_m: float,
    shapes: dict[str, Any],
) -> dict[str, float]:
    """Deterministic IRC:78 / MoRTH rule-based auto-sizing for abutment cap, footing heel, and wing/return walls."""
    shp = normalize_component_shape_settings(shapes)
    h_emb = max(1.5, float(frl_m) - float(gl_m))
    h_abut = max(2.2, float(frl_m) - float(fnd_top_rl_m))
    ww_type = shp["wing_wall_type"]
    rw_bot = shp["return_wall_bottom"]
    auto_on = bool(shp["auto_size_rules"]) and shp["wing_len_mode"] == "auto"

    # 1. Abutment cap span-side front projection (realistic compact abutment projection: 150-250mm)
    if shp["abut_cap_front_auto"] and shp["auto_size_rules"]:
        front_ovh_m = 0.15 if shp["abut_cap_profile"] == "chamfered" else (0.12 if shp["abut_cap_profile"] == "flat" else 0.22)
    else:
        front_ovh_m = float(shp["abut_cap_front_proj_mm"]) / 1000.0

    # 2. Wall thickness (IRC:78: 450mm top matching barrier base; tapered earth face up to 850mm for tall walls)
    t_top_m = max(0.30, min(0.60, float(shp["wing_top_thk_mm"]) / 1000.0))
    t_bot_m = (
        round(max(t_top_m + 0.15, min(0.85, t_top_m + 0.055 * h_abut)), 3)
        if shp["return_wall_section"] != "uniform"
        else t_top_m
    )

    # 3. Distance from abutment center to back edge of footing heel
    heel_avail_m = max(1.2, abs(fnd_u_offset_m) + 0.5 * fnd_w_long_m) if (fnd_u_offset_m * sgn_back >= 0) else max(1.2, 0.5 * fnd_w_long_m - abs(fnd_u_offset_m))

    # 4. Rule-based Wing / Return Wall Length (measured behind Dirt Wall rear face)
    slope_ratio = max(1.25, min(2.50, float(shp.get("wing_slope_ratio") or 1.5)))
    appr_len_m = round(max(0.0, min(6.0, float(shp["approach_slab_len_m"]))), 2)
    if ww_type == "return_parallel":
        if rw_bot == "full_depth":
            # Box/U-Type Solid Return Wall (GAD 1 / SUB01): seated on heel & at least long enough to cover approach slab
            if auto_on:
                rw_len_m = round(max(3.50 if appr_len_m >= 3.0 else 2.50, heel_avail_m - 0.5 * stem_thk_m), 3)
            else:
                rw_len_m = round(max(2.0, min(10.0, float(shp["wing_len_manual_m"]))), 3)
        else:
            # Cantilever Return Wall (IRC:78 & MNB-210+012): Strictly capped at 3.5-4.5m in Auto mode!
            if auto_on:
                rw_len_m = round(max(max(3.50, appr_len_m), min(4.80, 0.55 * h_emb + 1.25)), 3)
            else:
                rw_len_m = round(max(2.50, min(6.00, float(shp["wing_len_manual_m"]))), 3)
    elif ww_type in ("splayed_30", "splayed_45", "straight_90", "l_shaped"):
        if auto_on:
            # True IRC:78 Embankment Slope Geometry: horizontal top landing (0.8m) + (H_drop * slope_ratio)
            # For l_shaped: Arm 1 covers approach slab (3.5..4.5m), Arm 2 flares 90 deg outward for embankment slope!
            h_drop = max(1.4, h_emb + 0.25)
            l_req = (max(3.50, appr_len_m) + min(6.5, h_drop * slope_ratio * 0.65)) if ww_type == "l_shaped" else (0.80 + h_drop * slope_ratio)
            rw_len_m = round(max(4.00, min(12.00, l_req)), 3)
        else:
            rw_len_m = round(max(2.50, min(12.00, float(shp["wing_len_manual_m"]))), 3)
    else:
        rw_len_m = 0.0

    return {
        "front_ovh_m": round(front_ovh_m, 3),
        "cap_front_proj_m": round(0.5 * stem_thk_m + front_ovh_m, 3),
        "rw_len_m": rw_len_m,
        "rw_t_top_m": round(t_top_m, 3),
        "rw_t_bot_m": round(t_bot_m, 3),
        "heel_avail_m": round(heel_avail_m, 3),
        "approach_slab_len_m": appr_len_m,
        "wing_slope_ratio": round(slope_ratio, 2),
        "h_emb_m": round(h_emb, 3),
        "h_abut_m": round(h_abut, 3),
    }


def normalize_component_shape_settings(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Return a clean, fully validated Component Shape Settings dictionary."""
    out = dict(DEFAULT_COMPONENT_SHAPES)
    if not isinstance(raw, dict):
        return out

    preset_req = str(raw.get("preset") or "").strip().lower()
    if preset_req in COMPONENT_SHAPE_PRESETS:
        out.update(COMPONENT_SHAPE_PRESETS[preset_req]["overrides"])
        out["preset"] = preset_req

    for k, allowed in _VALID_ENUMS.items():
        if k in raw and raw[k] is not None:
            v = str(raw[k]).strip().lower()
            if v in allowed:
                out[k] = v

    for k in _BOOL_KEYS:
        if k in raw and raw[k] is not None:
            out[k] = bool(raw[k])

    for k, lo, hi, nd in (
        ("footing_edge_ratio", 0.35, 0.80, 2),
        ("wing_len_manual_m", 2.5, 12.0, 2),
        ("wing_slope_ratio", 1.25, 2.50, 2),
        ("approach_slab_len_m", 0.0, 6.0, 2),
        ("deck_camber_pct", 1.5, 4.0, 2),
        ("pier_cap_step_threshold_mm", 150.0, 800.0, 1),
        ("pile_edge_overhang_mm", 150.0, 500.0, 1),
        ("pile_spacing_factor", 2.5, 4.0, 2),
    ):
        if k in raw and raw[k] is not None:
            try:
                out[k] = round(max(lo, min(hi, float(raw[k]))), nd)
            except Exception:
                pass

    for k, lo_i, hi_i in (
        ("abut_cap_front_proj_mm", 100, 600),
        ("footing_collar_mm", 150, 350),
        ("wing_top_thk_mm", 300, 600),
    ):
        if k in raw and raw[k] is not None:
            try:
                out[k] = max(lo_i, min(hi_i, int(round(float(raw[k])))))
            except Exception:
                pass

    matched_preset = "custom"
    for pid, pinfo in COMPONENT_SHAPE_PRESETS.items():
        ov = pinfo["overrides"]
        if all(out.get(k) == v for k, v in ov.items() if k != "preset"):
            matched_preset = pid
            break
    out["preset"] = matched_preset
    return out


# Alias for callers importing `normalize_component_shapes`
normalize_component_shapes = normalize_component_shape_settings


def resolve_pile_code_geometry(
    pile_dia_mm: float,
    soil: str = "medium",
    overhang_mm: float | None = None,
    spacing_factor: float | None = None,
    n_long: int = 2,
    n_trans: int = 3,
    custom_sp_long_mm: float = 0.0,
    custom_sp_trans_mm: float = 0.0,
) -> dict[str, Any]:
    """Canonical IRC:78-2014 Cl. 709 & IS:2911 (Part 1/Sec 2) Pile Arrangement & Pile Cap Sizing Resolver (K-250 / v6.91.0).

    Single source of truth shared across Civil NX, GAD, GFC, Component CAD, 3D DXF & Design Reports:
      - IRC:78 Cl. 709.3.3 / IS:2911 Cl. 6.6.2: Minimum pile c/c spacing `s_min = 3.0D` in soil (`3600 mm` for Ø1200),
        `2.5D` strictly limited to end-bearing piles socketed in rock.
      - IRC:78 Cl. 709.5.1: Minimum `150 mm` clear overhang past outer face of outer pile (`edge_mm` rounded up to 50 mm:
        `650 mm` for Ø1000, `750 mm` for Ø1200 @ 150 mm ovh, `900 mm` for Ø1200 @ 300 mm ovh, `950 mm` for Ø1500, `1250 mm` for Ø2000).
      - IRC:78 Cl. 709.5.4: Minimum pile cap thickness `tc_min = max(1500 mm, 1.5D)`.
      - IRC:78 Cl. 709.4 & 709.5.2 / IS:2911 Cl. 6.12.7 / IRC:112 Table 14.2: `75 mm` clear cover in piles & earth-contact cap,
        `75 mm` pile head concrete embedment into pile cap.
    """
    d_mm = max(300.0, float(pile_dia_mm or 1200.0))
    soil_norm = str(soil or "medium").strip().lower()
    is_rock = "rock" in soil_norm
    s_min_factor = 2.5 if is_rock else 3.0
    s_min_mm = round(s_min_factor * d_mm, 1)

    sf_in = float(spacing_factor) if (spacing_factor is not None and float(spacing_factor) > 0.0) else 3.0
    sf_eff = max(s_min_factor, min(4.0, sf_in))
    s_code_mm = round(max(s_min_mm, sf_eff * d_mm), 1)
    s_long_mm = round(max(s_min_mm, float(custom_sp_long_mm)), 1) if float(custom_sp_long_mm or 0.0) > 0.0 else s_code_mm
    s_trans_mm = round(max(s_min_mm, float(custom_sp_trans_mm)), 1) if float(custom_sp_trans_mm or 0.0) > 0.0 else s_code_mm

    ovh_min_mm = max(150.0, float(overhang_mm if (overhang_mm is not None and float(overhang_mm) > 0.0) else 150.0))
    edge_raw_mm = max(0.5 * d_mm + ovh_min_mm, 0.625 * d_mm)
    edge_mm = float(math.ceil(edge_raw_mm / 50.0 - 1e-9) * 50)
    clear_ovh_mm = round(edge_mm - 0.5 * d_mm, 1)

    nl = max(1, int(n_long or 1))
    nt = max(1, int(n_trans or 1))
    tc_min_mm = round(max(1500.0, 1.5 * d_mm), 1)
    cap_w_min_mm = round((nl - 1) * s_long_mm + 2.0 * edge_mm, 1)
    cap_l_min_mm = round((nt - 1) * s_trans_mm + 2.0 * edge_mm, 1)

    return {
        "pile_dia_mm": round(d_mm, 1),
        "soil": "rock" if is_rock else soil_norm,
        "is_rock": is_rock,
        "spacing_min_factor": s_min_factor,
        "spacing_factor": round(sf_eff, 2),
        "s_min_mm": s_min_mm,
        "s_code_mm": s_code_mm,
        "s_long_mm": s_long_mm,
        "s_trans_mm": s_trans_mm,
        "ovh_min_mm": round(ovh_min_mm, 1),
        "clear_ovh_mm": clear_ovh_mm,
        "edge_mm": edge_mm,
        "tc_min_mm": tc_min_mm,
        "n_long": nl,
        "n_trans": nt,
        "cap_w_min_mm": cap_w_min_mm,
        "cap_l_min_mm": cap_l_min_mm,
        "cov_pile_mm": 75.0,
        "cov_cap_mm": 75.0,
        "embed_mm": 75.0,
        # Meter conveniences for 3D & Civil NX consumers
        "s_min_m": round(s_min_mm / 1000.0, 4),
        "s_code_m": round(s_code_mm / 1000.0, 4),
        "s_long_m": round(s_long_mm / 1000.0, 4),
        "s_trans_m": round(s_trans_mm / 1000.0, 4),
        "edge_m": round(edge_mm / 1000.0, 4),
        "clear_ovh_m": round(clear_ovh_mm / 1000.0, 4),
        "tc_min_m": round(tc_min_mm / 1000.0, 4),
        "cap_w_min_m": round(cap_w_min_mm / 1000.0, 4),
        "cap_l_min_m": round(cap_l_min_mm / 1000.0, 4),
    }


def resolve_pier_seat_geometry(
    z_soffit_left_m: float,
    z_soffit_right_m: float,
    brg_h_left_m: float = 0.15,
    brg_h_right_m: float = 0.15,
    ped_h_min_m: float = 0.30,
    cap_h_low_m: float = 1.50,
    seat_mode: str = "auto",
    step_threshold_mm: float = 400.0,
) -> dict[str, Any]:
    """Canonical Transition / Stepped-Seat Pier Cap Geometry Resolver (K-249 / v6.91.0).

    Exact Python mirror of JS `resolvePierSeatGeom`:
      - Case A (`flat`): `|Δz_seat| < 25 mm` -> flat pier cap, equal pedestals.
      - Case B (`tall_pedestal`): `25 mm <= |Δz_seat| < step_threshold_mm` (or forced `tall_pedestal`) ->
        flat pier cap at deeper-span level, taller pedestal on shallower-span side.
      - Case C (`stepped_cap`): `|Δz_seat| >= step_threshold_mm` (or forced `stepped_cap`) ->
        raised concrete bench on shallower-span side (`cap_step_m = |Δz_seat|`), squat pedestals `ped_h_min_m`
        on both sides, continuous pier cap soffit `z_cap_bot_m = z_cap_top_low - cap_h_low_m`.
    """
    zl = float(z_soffit_left_m)
    zr = float(z_soffit_right_m)
    bhl = max(0.05, float(brg_h_left_m if brg_h_left_m is not None else 0.15))
    bhr = max(0.05, float(brg_h_right_m if brg_h_right_m is not None else 0.15))
    ped_min = max(0.15, float(ped_h_min_m if ped_h_min_m is not None else 0.30))
    cap_low = max(0.60, float(cap_h_low_m if cap_h_low_m is not None else 1.50))
    thr_m = max(0.15, min(0.80, float(step_threshold_mm if step_threshold_mm is not None else 400.0) / 1000.0))
    mode = str(seat_mode or "auto").strip().lower()
    if mode not in ("auto", "stepped_cap", "tall_pedestal"):
        mode = "auto"

    z_ped_top_l = zl - bhl
    z_ped_top_r = zr - bhr
    abs_delta = abs(z_ped_top_r - z_ped_top_l)
    z_ped_top_low = min(z_ped_top_l, z_ped_top_r)
    z_cap_top_low = z_ped_top_low - ped_min
    z_cap_bot = z_cap_top_low - cap_low

    if abs_delta < 0.025:
        return {
            "z_soffit_left_m": round(zl, 4),
            "z_soffit_right_m": round(zr, 4),
            "z_ped_top_left_m": round(z_ped_top_l, 4),
            "z_ped_top_right_m": round(z_ped_top_r, 4),
            "z_cap_top_left_m": round(z_cap_top_low, 4),
            "z_cap_top_right_m": round(z_cap_top_low, 4),
            "z_cap_top_low_m": round(z_cap_top_low, 4),
            "z_cap_top_high_m": round(z_cap_top_low, 4),
            "cap_step_m": 0.0,
            "cap_step_mm": 0.0,
            "delta_seat_m": round(abs_delta, 4),
            "step_side": "none",
            "high_side": "none",
            "is_stepped_cap": False,
            "is_transition_pier": False,
            "ped_h_left_m": round(max(ped_min, z_ped_top_l - z_cap_top_low), 4),
            "ped_h_right_m": round(max(ped_min, z_ped_top_r - z_cap_top_low), 4),
            "cap_h_low_m": round(cap_low, 4),
            "cap_h_high_m": round(cap_low, 4),
            "z_cap_bot_m": round(z_cap_bot, 4),
            "seat_mode_eff": "flat",
        }

    high_side = "left" if z_ped_top_l > z_ped_top_r else "right"
    use_stepped = (mode == "stepped_cap") or (mode == "auto" and abs_delta >= thr_m - 1e-6)

    if use_stepped:
        cap_step = abs_delta
        z_cap_top_high = z_cap_top_low + cap_step
        z_cap_top_l = z_cap_top_high if high_side == "left" else z_cap_top_low
        z_cap_top_r = z_cap_top_high if high_side == "right" else z_cap_top_low
        return {
            "z_soffit_left_m": round(zl, 4),
            "z_soffit_right_m": round(zr, 4),
            "z_ped_top_left_m": round(z_ped_top_l, 4),
            "z_ped_top_right_m": round(z_ped_top_r, 4),
            "z_cap_top_left_m": round(z_cap_top_l, 4),
            "z_cap_top_right_m": round(z_cap_top_r, 4),
            "z_cap_top_low_m": round(z_cap_top_low, 4),
            "z_cap_top_high_m": round(z_cap_top_high, 4),
            "cap_step_m": round(cap_step, 4),
            "cap_step_mm": round(cap_step * 1000.0, 1),
            "delta_seat_m": round(abs_delta, 4),
            "step_side": high_side,
            "high_side": high_side,
            "is_stepped_cap": True,
            "is_transition_pier": True,
            "ped_h_left_m": round(z_ped_top_l - z_cap_top_l, 4),
            "ped_h_right_m": round(z_ped_top_r - z_cap_top_r, 4),
            "cap_h_low_m": round(cap_low, 4),
            "cap_h_high_m": round(cap_low + cap_step, 4),
            "z_cap_bot_m": round(z_cap_bot, 4),
            "seat_mode_eff": "stepped_cap",
        }

    # Case B: Tall Pedestal (flat pier cap top at deeper-span level)
    return {
        "z_soffit_left_m": round(zl, 4),
        "z_soffit_right_m": round(zr, 4),
        "z_ped_top_left_m": round(z_ped_top_l, 4),
        "z_ped_top_right_m": round(z_ped_top_r, 4),
        "z_cap_top_left_m": round(z_cap_top_low, 4),
        "z_cap_top_right_m": round(z_cap_top_low, 4),
        "z_cap_top_low_m": round(z_cap_top_low, 4),
        "z_cap_top_high_m": round(z_cap_top_low, 4),
        "cap_step_m": 0.0,
        "cap_step_mm": 0.0,
        "delta_seat_m": round(abs_delta, 4),
        "step_side": "none",
        "high_side": high_side,
        "is_stepped_cap": False,
        "is_transition_pier": True,
        "ped_h_left_m": round(z_ped_top_l - z_cap_top_low, 4),
        "ped_h_right_m": round(z_ped_top_r - z_cap_top_low, 4),
        "cap_h_low_m": round(cap_low, 4),
        "cap_h_high_m": round(cap_low, 4),
        "z_cap_bot_m": round(z_cap_bot, 4),
        "seat_mode_eff": "tall_pedestal",
    }


def deck_crossfall_offset_mm(
    x_mm: float,
    deck_w_mm: float,
    camber_type: str = "two_way",
    camber_pct: float = 2.5,
    girder_x_min_mm: float | None = None,
    girder_x_max_mm: float | None = None,
    overhang_profile: str = "tapered_camber",
) -> float:
    """Exact deck top elevation offset (mm) at transverse coordinate x_mm (0 = bridge CL, - = Left, + = Right).

    - two_way: peaks at x=0 (0 mm), slopes down symmetrically at -s*|x| toward both left & right edges.
    - one_way_left: twin LHS bridge — slopes DOWN toward Left (-W/2), HIGH on Right (+W/2).
      Referenced to low outer girder (girder_x_min_mm) so lowest girder lift == 0 and higher girders step UP cleanly.
    - one_way_right: twin RHS bridge — slopes DOWN toward Right (+W/2), HIGH on Left (-W/2).
      Referenced to low outer girder (girder_x_max_mm) so lowest girder lift == 0 and higher girders step UP cleanly.
    """
    if str(overhang_profile or "").lower() == "flat_uniform":
        return 0.0
    s = max(0.0, min(0.06, float(camber_pct or 2.5) / 100.0))
    ct = str(camber_type or "two_way").strip().lower()
    half_w = 0.5 * float(deck_w_mm)
    gx_min = float(girder_x_min_mm) if girder_x_min_mm is not None else -0.75 * half_w
    gx_max = float(girder_x_max_mm) if girder_x_max_mm is not None else +0.75 * half_w
    if ct == "one_way_left":
        return s * (float(x_mm) - gx_min)
    if ct == "one_way_right":
        return s * (gx_max - float(x_mm))
    return -s * abs(float(x_mm))


def validate_component_shape_combinations(
    bridge_ctx: dict[str, Any] | None,
    shapes: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Detect mismatched / non-standard structural component combinations (K-148) with 1-click auto-fix patches."""
    shp = normalize_component_shape_settings(shapes)
    ctx = bridge_ctx if isinstance(bridge_ctx, dict) else {}
    btype = str(ctx.get("bridge_type") or "tbeam").lower()
    pier_type = str(ctx.get("pier_type") or "multi").lower()
    abut_type = str(ctx.get("abut_type") or "wall").lower()
    pier_fnd = str(ctx.get("pier_fnd") or "open").lower()
    abut_fnd = str(ctx.get("abut_fnd") or "open").lower()
    n_spans = int(ctx.get("num_spans") or 2)
    h_emb = max(1.5, float(ctx.get("h_emb_m") or 4.5))
    cap_w_m = float(ctx.get("pier_cap_w_m") or 2.1)
    wall_t_m = float(ctx.get("pier_wall_t_m") or 1.2)
    warnings: list[dict[str, Any]] = []

    if btype == "boxb":
        warnings.append({
            "level": "info",
            "code": "BOXB_RIGID_FRAME",
            "title": "Box Culvert uses Monolithic Rigid Frame + 30° Flared Wing Walls",
            "detail": "Pier/Abutment cap and separate return-wall shape overrides do not apply to closed RCC box culverts; 45° internal haunches & 30° wing walls are active.",
            "fix_patch": None,
        })
        return warnings

    # 1. Solid Wall Pier + Cap Longitudinal Overhang / Profile check
    if n_spans > 1 and pier_type == "wall":
        ovh_each = 0.5 * (cap_w_m - wall_t_m)
        if shp["pier_cap_profile"] == "curved" and ovh_each < 0.25:
            warnings.append({
                "level": "warning",
                "code": "WALL_PIER_TIGHT_OVERHANG",
                "title": "Solid Wall Pier + Curved OT Cap has very small longitudinal overhang",
                "detail": f"Wall pier thickness ({wall_t_m:.2f} m) is nearly equal to cap width ({cap_w_m:.2f} m, overhang {ovh_each*1000:.0f} mm/side). Use 45° Chamfered or Flat Wall Pier Cap.",
                "fix_patch": {"pier_cap_profile": "chamfered"},
            })
        elif shp["pier_cap_profile"] == "curved":
            warnings.append({
                "level": "info",
                "code": "WALL_PIER_LONG_CORBEL",
                "title": "Solid Wall Pier Cap uses Longitudinal OT Corbel (0 mm flush over full wall)",
                "detail": "Transverse cantilever taper is automatically disabled on solid wall piers so the pier cap seats 100% flush across the entire wall + cutwater width.",
                "fix_patch": None,
            })

    # 2. Spill-Through Abutment + Full-Depth Box-U Solid Return Wall
    if abut_type == "spill" and shp["wing_wall_type"] == "return_parallel" and shp["return_wall_bottom"] == "full_depth":
        warnings.append({
            "level": "warning",
            "code": "SPILL_ABUT_BOXU_MISMATCH",
            "title": "Spill-Through Abutment should not use Box-U Full-Depth Solid Return Wall",
            "detail": "Spill-through abutments have open columns allowing embankment spill-through. Switch to Cantilever Sloped Return Wall (3.5–4.5 m) per IRC:78.",
            "fix_patch": {"return_wall_bottom": "sloped"},
        })

    # 3. Spill-Through Abutment + Full-Height Splayed / L-Shaped Retaining Wing Wall
    if abut_type == "spill" and shp["wing_wall_type"] in ("splayed_30", "splayed_45", "straight_90", "l_shaped"):
        warnings.append({
            "level": "warning",
            "code": "SPILL_ABUT_SPLAYED_WING",
            "title": "Spill-Through Abutment with Full-Height Retaining Wing Wall",
            "detail": "Open spill-through abutments normally use short cantilevered return walls rather than full-height earth-retaining splayed/L-shaped wing walls.",
            "fix_patch": {"wing_wall_type": "return_parallel", "return_wall_bottom": "sloped"},
        })

    # 3B. Open Footing Abutment + Independent Shallow Bank Footing on Splayed/L-Wing -> warn about undermining/differential settlement!
    if abut_fnd == "open" and shp["wing_wall_type"] in ("splayed_30", "splayed_45", "straight_90", "l_shaped") and shp.get("wing_base_profile") == "bank_level":
        warnings.append({
            "level": "warning",
            "code": "OPEN_ABUT_SHALLOW_WING_FDN",
            "title": "Shallow Bank Wing Footing next to Deeper Open Abutment Footing",
            "detail": "Per IRC:78, wing wall footing adjacent to an Open Footing abutment must start flush at the Abutment Founding RL and step up safely (≤ 1V:2H) toward bank soil.",
            "fix_patch": {"wing_base_profile": "stepped"},
        })

    # 4. Pile / Well Foundation + Sloped Open Footing
    if (abut_fnd in ("pile", "well")) and shp["wing_wall_type"] == "return_parallel" and shp["return_wall_bottom"] == "full_depth":
        warnings.append({
            "level": "warning",
            "code": "PILE_ABUT_BOXU_MISMATCH",
            "title": "Pile/Well Abutment combined with Box-U Full-Depth Return Wall",
            "detail": "Full-depth Box-U return walls require an extended Open/Raft footing heel. On Pile/Well abutments use Cantilever Sloped Return Wall or Splayed 30° Wing Wall on ground strip footing.",
            "fix_patch": {"return_wall_bottom": "sloped"},
        })

    if pier_fnd in ("pile", "well") and abut_fnd in ("pile", "well") and shp["footing_profile"] == "sloped":
        warnings.append({
            "level": "info",
            "code": "PILE_WELL_UNIFORM_CAP",
            "title": "Pile / Well Caps use Uniform Structural Depth (75 mm edge chamfer)",
            "detail": "Sloped frustum top applies only to Open/Raft Footings. Pile Caps & Well Caps automatically retain full uniform thickness for punching shear per IRC:78.",
            "fix_patch": None,
        })

    # 5. Cantilever Return Wall Over-Length (> 5.5 m)
    if (
        shp["wing_wall_type"] == "return_parallel"
        and shp["return_wall_bottom"] in ("sloped", "stepped")
        and (not shp["auto_size_rules"] or shp["wing_len_mode"] == "manual")
        and float(shp["wing_len_manual_m"]) > 5.5
    ):
        warnings.append({
            "level": "warning",
            "code": "CANTILEVER_RW_OVERLENGTH",
            "title": f"Cantilever Return Wall Length ({shp['wing_len_manual_m']:.1f} m) exceeds IRC 5.5 m limit",
            "detail": "Long cantilevered return walls cause excessive torsion on the abutment stem/dirt wall. Enable Auto IRC Rule (3.5–4.5 m) or switch to Box-U Full-Depth / Splayed Wing Wall.",
            "fix_patch": {"auto_size_rules": True, "wing_len_mode": "auto"},
        })

    # 6. Manual Splayed Wing Wall Too Short (< 1.15 * H_emb)
    if (
        shp["wing_wall_type"] in ("splayed_30", "splayed_45", "straight_90")
        and (not shp["auto_size_rules"] or shp["wing_len_mode"] == "manual")
        and float(shp["wing_len_manual_m"]) < max(3.0, 1.15 * h_emb)
    ):
        warnings.append({
            "level": "warning",
            "code": "SPLAYED_WING_TOO_SHORT",
            "title": f"Splayed Wing Wall ({shp['wing_len_manual_m']:.1f} m) too short for {h_emb:.1f} m embankment",
            "detail": f"For a 1:1.5 approach embankment slope, minimum wing wall length is ~{max(3.5, 1.35 * h_emb):.1f} m to prevent earth spilling around the tip.",
            "fix_patch": {"auto_size_rules": True, "wing_len_mode": "auto"},
        })

    return warnings


def compute_shape_adjusted_quantities(
    bridge_ctx: dict[str, Any] | None,
    shapes: dict[str, Any] | None,
) -> dict[str, Any]:
    """Exact analytical concrete (m3), PCC (m3), and steel delta (MT) matching the active 3D component shapes (K-148)."""
    shp = normalize_component_shape_settings(shapes)
    ctx = bridge_ctx if isinstance(bridge_ctx, dict) else {}
    btype = str(ctx.get("bridge_type") or "tbeam").lower()
    n_spans = max(1, int(ctx.get("num_spans") or 2))
    n_piers = 0 if btype == "boxb" else max(0, n_spans - 1)
    n_abuts = 0 if btype == "boxb" else 2
    deck_w = max(4.5, float(ctx.get("deck_w_m") or 8.5))
    pier_type = str(ctx.get("pier_type") or "multi").lower()
    pier_fnd = str(ctx.get("pier_fnd") or "open").lower()
    abut_fnd = str(ctx.get("abut_fnd") or "open").lower()
    edge_ratio = float(shp["footing_edge_ratio"])
    collar_m = float(shp["footing_collar_mm"]) / 1000.0

    def _frustum_vol(b_w: float, b_l: float, t_w: float, t_l: float, h_tot: float, prof: str) -> tuple[float, float]:
        a_bot = max(0.1, b_w * b_l)
        v_flat = a_bot * h_tot
        if prof == "flat":
            return v_flat, v_flat
        h_edge = max(0.35, min(h_tot, h_tot * edge_ratio))
        h_slp = max(0.0, h_tot - h_edge)
        a_top = max(0.1, min(b_w, t_w) * min(b_l, t_l))
        if prof == "stepped":
            return a_bot * h_edge + a_top * h_slp, v_flat
        # Exact prismoidal frustum volume: A_bot*h_edge + (h_slp/3)*(A_bot + A_top + sqrt(A_bot*A_top))
        v_sloped = a_bot * h_edge + (h_slp / 3.0) * (a_bot + a_top + math.sqrt(a_bot * a_top))
        return v_sloped, v_flat

    # 1. Pier Footings & Pier Caps & Cutwaters
    p_fnd_w = float(ctx.get("pier_fnd_w_m") or 4.2)
    p_fnd_l = float(ctx.get("pier_fnd_l_m") or deck_w)
    p_fnd_h = float(ctx.get("pier_fnd_h_m") or 1.4)
    p_col_d = float(ctx.get("pier_col_dia_m") or 1.2)
    p_shaft_h = float(ctx.get("pier_shaft_h_m") or 5.0)
    p_cap_w = float(ctx.get("pier_cap_w_m") or 2.1)
    p_cap_l = float(ctx.get("pier_cap_l_m") or (deck_w - 0.4))
    p_cap_h = float(ctx.get("pier_cap_h_m") or 1.2)

    p_fnd_v = 0.0
    p_fnd_flat_v = 0.0
    p_cap_v = 0.0
    p_cap_flat_v = 0.0
    p_cap_step_bench_v = 0.0
    p_cutwater_v = 0.0
    if n_piers > 0:
        if pier_fnd == "open":
            top_l = min(p_fnd_l - 0.3, (p_cap_l * 0.80 if pier_type == "wall" else p_cap_l * 0.60) + 2.0 * collar_m)
            v1, vf1 = _frustum_vol(p_fnd_w, p_fnd_l, p_col_d + 2.0 * collar_m, top_l, p_fnd_h, shp["footing_profile"])
        else:
            v1 = p_fnd_w * p_fnd_l * p_fnd_h * (0.985 if shp["footing_profile"] != "flat" else 1.0)
            vf1 = p_fnd_w * p_fnd_l * p_fnd_h
        p_fnd_v = n_piers * v1
        p_fnd_flat_v = n_piers * vf1

        # Pier Cap exact shape factor
        cap_flat1 = p_cap_w * p_cap_l * p_cap_h
        pc_prof = shp["pier_cap_profile"]
        if pc_prof == "flat":
            cap_fac = 1.0
        elif pier_type == "wall":
            ovh_frac = max(0.0, (p_cap_w - p_col_d) / max(0.5, p_cap_w))
            cap_fac = 1.0 - ovh_frac * (0.32 if pc_prof == "curved" else 0.28)
        else:
            cant_frac = 0.48 if pier_type in ("hammer", "circ") else 0.28
            cap_fac = 1.0 - cant_frac * (0.34 if pc_prof == "curved" else 0.28)
        # K-249: Add stepped-seat pier cap raised bench volume across transition piers
        seat_list = ctx.get("piers_seat_meta")
        if not isinstance(seat_list, list):
            seat_list = []
            raw_piers_c = ctx.get("piers") if isinstance(ctx.get("piers"), list) else []
            for gp_c in raw_piers_c:
                if not isinstance(gp_c, dict):
                    continue
                if gp_c.get("is_stepped_cap") and float(gp_c.get("cap_step_m") or 0.0) > 0.0:
                    seat_list.append(gp_c)
                elif gp_c.get("z_soffit_left_m") is not None and gp_c.get("z_soffit_right_m") is not None:
                    seat_list.append(resolve_pier_seat_geometry(
                        float(gp_c["z_soffit_left_m"]),
                        float(gp_c["z_soffit_right_m"]),
                        cap_h_low_m=p_cap_h,
                        seat_mode=shp["pier_cap_seat_mode"],
                        step_threshold_mm=float(shp["pier_cap_step_threshold_mm"]),
                    ))
        for sm_c in seat_list:
            if isinstance(sm_c, dict) and sm_c.get("is_stepped_cap"):
                step_h_c = max(0.0, float(sm_c.get("cap_step_m") or 0.0))
                if step_h_c > 0.01:
                    # Raised bench spans half the longitudinal pier cap width across full transverse cap length
                    p_cap_step_bench_v += (0.5 * p_cap_w) * p_cap_l * step_h_c
        p_cap_v = n_piers * cap_flat1 * cap_fac + p_cap_step_bench_v
        p_cap_flat_v = n_piers * cap_flat1 + p_cap_step_bench_v

        # Wall / Hammer Pier Cutwater concrete volume
        if pier_type in ("wall", "hammer"):
            r_w = 0.5 * p_col_d
            cw_s = shp["pier_wall_cutwater"]
            if cw_s == "pointed":
                # 2 triangular noses of base 2r and projection 1.45r
                p_cutwater_v = n_piers * (2.0 * (0.5 * p_col_d * (1.45 * r_w))) * p_shaft_h
            elif cw_s == "semicircular":
                p_cutwater_v = n_piers * (math.pi * r_w * r_w) * p_shaft_h
            else:
                p_cutwater_v = n_piers * (p_col_d * p_col_d) * p_shaft_h

    # 2. Abutment Footings, Abutment Caps & Wing/Return Walls (+ Wing Strip Footings & PCC!)
    a_fnd_w = float(ctx.get("abut_fnd_w_m") or 4.8)
    a_fnd_l = float(ctx.get("abut_fnd_l_m") or deck_w)
    a_fnd_h = float(ctx.get("abut_fnd_h_m") or 1.3)
    a_stem_t = float(ctx.get("abut_stem_t_m") or 1.05)
    a_cap_w = float(ctx.get("abut_cap_w_m") or 2.0)
    a_cap_h = float(ctx.get("abut_cap_h_m") or 1.0)
    frl_m = float(ctx.get("frl_m") or 109.5)
    gl_m = float(ctx.get("gl_m") or 105.0)
    a_fnd_top_rl = float(ctx.get("abut_fnd_top_rl_m") or (gl_m - 1.5))

    a_fnd_v = 0.0
    a_fnd_flat_v = 0.0
    a_cap_v = 0.0
    a_cap_flat_v = 0.0
    wing_wall_v = 0.0
    wing_fnd_v = 0.0
    wing_pcc_v = 0.0
    rw_len_eff = 0.0
    pitching_area_m2 = 0.0
    toe_wall_m3 = 0.0
    boulder_apron_m3 = 0.0
    if n_abuts > 0:
        if abut_fnd == "open":
            v_a1, vf_a1 = _frustum_vol(a_fnd_w, a_fnd_l, a_stem_t + 2.0 * collar_m, a_fnd_l - 0.4, a_fnd_h, shp["footing_profile"])
        else:
            v_a1 = a_fnd_w * a_fnd_l * a_fnd_h * (0.985 if shp["footing_profile"] != "flat" else 1.0)
            vf_a1 = a_fnd_w * a_fnd_l * a_fnd_h
        a_fnd_v = n_abuts * v_a1
        a_fnd_flat_v = n_abuts * vf_a1

        ab_dims = compute_auto_abutment_wall_dims(
            frl_m=frl_m,
            gl_m=gl_m,
            fnd_top_rl_m=a_fnd_top_rl,
            stem_thk_m=a_stem_t,
            fnd_w_long_m=a_fnd_w,
            fnd_u_offset_m=0.8 if shp["footing_abut_symmetry"] == "asymmetric" else 0.0,
            sgn_back=-1.0,
            dirt_wall_thk_m=0.35,
            cap_back_proj_m=0.95,
            shapes=shp,
        )
        rw_len_eff = ab_dims["rw_len_m"]
        t_avg = 0.5 * (ab_dims["rw_t_top_m"] + ab_dims["rw_t_bot_m"])
        h_abut = ab_dims["h_abut_m"]
        h_emb = ab_dims["h_emb_m"]

        a_cap_flat1 = a_cap_w * deck_w * a_cap_h
        ac_prof = shp["abut_cap_profile"]
        ac_fac = 1.0 if ac_prof == "flat" else (0.80 if ac_prof == "curved" else 0.84)
        a_cap_v = n_abuts * a_cap_flat1 * ac_fac
        a_cap_flat_v = n_abuts * a_cap_flat1

        # 4 Wing / Return Walls total (2 per abutment)
        ww_type = shp["wing_wall_type"]
        if ww_type == "return_parallel" and rw_len_eff > 0.1:
            if shp["return_wall_bottom"] == "full_depth":
                # Full-depth solid Box-U wall seated on abutment footing heel
                h_wall = h_abut + 0.90
                wing_wall_v = 4.0 * rw_len_eff * h_wall * t_avg
            elif shp["return_wall_bottom"] == "stepped":
                h1 = min(h_abut * 0.72, 3.6)
                h2 = max(1.4, h1 * 0.58)
                wing_wall_v = 4.0 * (0.5 * rw_len_eff * (h1 + h2)) * t_avg
            else:
                # Sloped 1:1.5 cantilever return wall
                h_root = min(h_abut * 0.72, 3.8)
                h_tip = max(1.25, h_root - rw_len_eff / 1.65)
                wing_wall_v = 4.0 * rw_len_eff * 0.5 * (h_root + h_tip) * t_avg
        elif ww_type in ("splayed_30", "splayed_45", "straight_90", "l_shaped") and rw_len_eff > 0.1:
            top_flat = max(3.5, ab_dims["approach_slab_len_m"]) if ww_type == "l_shaped" else min(0.85, rw_len_eff * 0.20)
            w_slope = max(1.25, min(2.50, float(shp.get("wing_slope_ratio") or 1.5)))
            w_base_p = str(shp.get("wing_base_profile") or "stepped")
            w_top_p = str(shp.get("wing_top_profile") or "sloped")
            # True stepped-foundation wall height: deep at abutment root, stepping up toward bank toe!
            h_root = (h_abut + 0.85) if (abut_fnd == "open" and w_base_p != "bank_level") else (h_emb + 1.55)
            h_end_base_rise = max(0.0, (gl_m - 1.35) - (a_fnd_top_rl - a_fnd_h)) if (abut_fnd == "open" and w_base_p == "stepped") else 0.0
            h_tip_top_drop = 0.0 if w_top_p == "level" else max(0.0, (rw_len_eff - top_flat) / w_slope)
            h_tip = max(1.15, h_root - h_tip_top_drop - h_end_base_rise)
            area_side = top_flat * h_root + max(0.0, rw_len_eff - top_flat) * 0.5 * (h_root + h_tip)
            wing_wall_v = 4.0 * area_side * t_avg
            # Stepped / uniform continuous strip footing + riser keys + 150mm PCC under all 4 splayed wing walls!
            f_w = ab_dims["rw_t_bot_m"] + 1.10
            f_h = max(0.55, min(0.85, a_fnd_h * 0.65)) if abut_fnd == "open" else 0.60
            riser_extra = (0.35 * h_end_base_rise * f_w) if h_end_base_rise > 0.35 else 0.0
            wing_fnd_v = 4.0 * ((rw_len_eff + 0.35) * f_w * f_h + riser_extra)
            wing_pcc_v = 4.0 * (rw_len_eff + 0.55) * (f_w + 0.30) * 0.15

        # Optional Quarter-Cone Stone Pitching (1:1.5 long / 1:2 trans) + Curved RCC Toe Wall + Launching Boulder Apron
        pitching_area_m2 = 0.0
        toe_wall_m3 = 0.0
        boulder_apron_m3 = 0.0
        if ww_type == "return_parallel" and shp.get("wing_stone_pitching"):
            h_cone = max(1.2, h_emb)
            r_long = min(1.5 * h_cone, max(2.2, rw_len_eff + 0.8))
            r_trans = min(2.0 * h_cone, 14.0)
            arc_q = 0.25 * math.pi * (3.0 * (r_long + r_trans) - math.sqrt((3.0 * r_long + r_trans) * (r_long + 3.0 * r_trans)))
            slant_l = math.hypot(0.5 * (r_long + r_trans), h_cone)
            pitching_area_m2 = 4.0 * (0.5 * arc_q * slant_l)
            toe_wall_m3 = 4.0 * arc_q * 0.45 * 0.95
            boulder_apron_m3 = 4.0 * arc_q * 1.30 * 0.45
            wing_fnd_v += toe_wall_m3

    sub_shaped_m3 = p_fnd_v + p_cap_v + a_fnd_v + a_cap_v + wing_wall_v + wing_fnd_v
    sub_flat_baseline_m3 = p_fnd_flat_v + p_cap_flat_v + a_fnd_flat_v + a_cap_flat_v + wing_wall_v + wing_fnd_v
    delta_conc_m3 = sub_shaped_m3 - sub_flat_baseline_m3
    # Typical IRC substructure reinforcement intensity (~105 kg/m3 average across footings/caps/walls)
    wing_rebar_mt = (wing_wall_v * 0.110) + (wing_fnd_v * 0.085)
    delta_rebar_mt = (delta_conc_m3 * 0.095)

    return {
        "preset": shp["preset"],
        "pier_footings_m3": round(p_fnd_v, 2),
        "pier_caps_m3": round(p_cap_v, 2),
        "pier_cap_step_bench_m3": round(p_cap_step_bench_v, 2),
        "pier_cutwaters_m3": round(p_cutwater_v, 2),
        "abut_footings_m3": round(a_fnd_v, 2),
        "abut_caps_m3": round(a_cap_v, 2),
        "wing_return_walls_m3": round(wing_wall_v, 2),
        "wing_strip_footings_m3": round(wing_fnd_v, 2),
        "wing_pcc_m3": round(wing_pcc_v, 2),
        "wing_wall_len_m": round(rw_len_eff, 2),
        "quarter_cone_pitching_m2": round(pitching_area_m2 if n_abuts > 0 else 0.0, 1),
        "curved_toe_wall_m3": round(toe_wall_m3 if n_abuts > 0 else 0.0, 2),
        "boulder_apron_m3": round(boulder_apron_m3 if n_abuts > 0 else 0.0, 2),
        "shaped_substructure_m3": round(sub_shaped_m3, 2),
        "flat_baseline_m3": round(sub_flat_baseline_m3, 2),
        "delta_vs_flat_m3": round(delta_conc_m3, 2),
        "delta_vs_flat_pct": round((100.0 * delta_conc_m3 / sub_flat_baseline_m3), 1) if sub_flat_baseline_m3 > 0.1 else 0.0,
        "wing_rebar_mt": round(wing_rebar_mt, 2),
        "delta_rebar_mt": round(delta_rebar_mt, 2),
    }


# =============================================================================
# SINGLE CANONICAL 3D-TO-2D BRIDGE STATE RESOLVER (K-231 / v6.79.0)
# Guarantees 1:1 shape, pier, abutment, foundation, footpath & camber parity
# across ALL 6 2D engines, Pure 3D DXF, 3D->2D Projected GAD & Steel Checks!
# =============================================================================
def normalize_pier_type(raw: Any, fallback: str = "multi", bridge_type: str = "") -> str:
    """Normalize ANY Stage-1 / 3D / API pier string into canonical `{wall, multi, circ, hammer, pylon}`."""
    bt = str(bridge_type or "").strip().lower()
    if bt in ("cs", "extra", "susp"):
        return "pylon"
    s = str(raw or "").strip().lower()
    if not s or s == "auto":
        return fallback
    if "pylon" in s or "tower" in s:
        return "pylon"
    if "hammer" in s or "t-pier" in s or "cant" in s:
        return "hammer"
    if any(k in s for k in ("multi", "twin", "portal", "vshape", "2col", "3col", "4col")):
        return "multi"
    if any(k in s for k in ("single", "circ", "round", "col", "pole")):
        return "circ"
    if any(k in s for k in ("wall", "solid", "rect", "cutwater")):
        return "wall"
    return fallback


def normalize_abut_type(raw: Any, fallback: str = "wall") -> str:
    """Normalize ANY Stage-1 / 3D / API abutment string into canonical `{wall, spill, cfort}`."""
    s = str(raw or "").strip().lower()
    if not s or s == "auto":
        return fallback
    if "spill" in s or "open_col" in s or "col" in s:
        return "spill"
    if "cfort" in s or "counter" in s:
        return "cfort"
    return "wall"


def normalize_found_kind(raw: Any, fallback: str = "open") -> str:
    """Normalize ANY foundation string into canonical `{open, raft, pile, well}`."""
    s = str(raw or "").strip().lower()
    if not s or s == "auto":
        return fallback
    if "well" in s or "caisson" in s:
        return "well"
    if "pile" in s:
        return "pile"
    if "raft" in s or "mat" in s:
        return "raft"
    if any(k in s for k in ("open", "spread", "shallow", "foot")):
        return "open"
    return fallback


def _r50_mm(val: float) -> float:
    return float(int(round(float(val) / 50.0)) * 50)


def parse_pile_dia_from_found_key(val: Any) -> float:
    """Parse pile diameter (mm) from Stage-1 foundation selector keys (`pile10`->1000, `pile12`->1200, `pile15`->1500, `pile20`->2000)."""
    import re
    s = str(val or "").strip().lower()
    if not s or "pile" not in s:
        return 0.0
    m = re.search(r"pile[_\-\s]*(\d+(?:\.\d+)?)", s)
    if not m:
        return 0.0
    v = float(m.group(1))
    if v >= 500.0:
        return round(v)
    if v >= 6.0:
        # Stage-1 codes: pile10 -> 1.0m (1000mm), pile12 -> 1.2m (1200mm), pile15 -> 1.5m (1500mm), pile20 -> 2.0m (2000mm)
        return round(v * 100.0)
    if v >= 0.5:
        return round(v * 1000.0)
    return 0.0


def _grid_from_total_piles(n_tot: int, is_abut: bool = False) -> tuple[int, int]:
    """Return `(n_long, n_trans)` with `n_trans >= n_long` for a user-supplied total pile count `pfN`/`afN`."""
    n = max(1, int(round(n_tot)))
    if n <= 2:
        return (1, n)
    if n == 3:
        return (1, 3)
    if n == 4:
        return (2, 2)
    if n <= 6:
        return (2, 3)
    if n <= 8:
        return (2, 4)
    if n == 9:
        return (3, 3)
    if n <= 10:
        return (2, 5)
    if n <= 12:
        return (3, 4) if is_abut else (2, 6)
    n_l = max(2, min(4, int(math.floor(math.sqrt(n)))))
    n_t = max(n_l, int(math.ceil(n / float(n_l))))
    return (n_l, min(8, n_t))


def resolve_live_foundation_dims(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
    *,
    is_abut: bool = False,
) -> dict[str, Any]:
    """Single Source of Truth extracting live Stage-1 / 3D Foundation geometry (`pile`/`open`/`raft`/`well`)
    for Pier (`is_abut=False`) or Abutment (`is_abut=True`) in millimeters (K-236 / v6.84.0).

    Priority:
      1. Explicit user `app_P` overrides (`pfN`/`afN`, `pfLen`/`afLen`, `pfB/L/T/D/NW/Df` or `afB/L/T/D/NW/Df`,
         and explicit `foundPier`/`foundAbut` pile diameter code) so live edits ALWAYS supersede stale `geometry_3d`
      2. Live `geometry_3d.{piers|abutments}[0].foundation` (when present & kind matches active selection)
      3. Live Stage-1 `app_res.{pier.fnd | ab.f}`
    """
    P = app_P if isinstance(app_P, dict) else {}
    R = app_res if isinstance(app_res, dict) else {}
    G3 = geometry_3d if isinstance(geometry_3d, dict) else {}

    def _f(v: Any, d: float = 0.0) -> float:
        if v is None or v == "":
            return d
        try:
            x = float(v)
            return x if math.isfinite(x) else d
        except Exception:
            return d

    def _mm(v: Any, d: float = 0.0, thr: float = 40.0) -> float:
        x = _f(v, 0.0)
        if x <= 0.0:
            return d
        return round(x * 1000.0 if x < thr else x)

    st = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=R, geometry_3d=G3,
        default_pier="wall", default_found="pile",
    )
    kind = st["found_abut"] if is_abut else st["found_pier"]

    g_list = (G3.get("abutments") if is_abut else G3.get("piers")) if isinstance(G3, dict) else None
    g0 = g_list[0] if (isinstance(g_list, list) and g_list and isinstance(g_list[0], dict)) else {}
    gf_raw = g0.get("foundation") if isinstance(g0.get("foundation"), dict) else {}
    gf_kind = normalize_found_kind(gf_raw.get("kind"), fallback="") if gf_raw else ""
    gf = gf_raw if (gf_raw and gf_kind == kind) else {}

    if is_abut:
        r_obj = R.get("ab") if isinstance(R.get("ab"), dict) else (R.get("abL") if isinstance(R.get("abL"), dict) else {})
        rf_raw = r_obj.get("f") if isinstance(r_obj.get("f"), dict) else (r_obj.get("fnd") if isinstance(r_obj.get("fnd"), dict) else {})
        p_key = "foundAbut"
        pfx = "af"
    else:
        r_obj = R.get("pier") if isinstance(R.get("pier"), dict) else (
            R.get("piers")[0] if (isinstance(R.get("piers"), list) and R.get("piers") and isinstance(R.get("piers")[0], dict)) else {}
        )
        rf_raw = r_obj.get("fnd") if isinstance(r_obj.get("fnd"), dict) else (r_obj.get("f") if isinstance(r_obj.get("f"), dict) else {})
        p_key = "foundPier"
        pfx = "pf"
    rf_kind = normalize_found_kind(rf_raw.get("kind"), fallback="") if rf_raw else ""
    rf = rf_raw if (rf_raw and rf_kind == kind) else {}

    # 1. Pile Diameter (mm): explicit P.pfD/afD -> explicit selector key (pile10/12/15/20) -> geometry_3d -> res.fnd/f -> P.pileDia
    raw_sel = P.get(p_key)
    if not raw_sel or str(raw_sel).strip().lower() == "auto":
        raw_sel = P.get("found")
    dia_from_sel = parse_pile_dia_from_found_key(raw_sel)
    dia_from_p = _mm(P.get(f"{pfx}D") if kind == "pile" else None, 0.0, thr=20.0)
    if dia_from_p > 2500.0:
        dia_from_p = 0.0  # well diameter (>2.5m) stored in pfD/afD
    dia_from_gf = _mm(gf.get("Dp"), 0.0, thr=20.0)
    dia_from_rf = _mm(rf.get("Dp"), 0.0, thr=20.0)
    dia_from_legacy = _mm(P.get("pileDia") or P.get("pDia") or P.get("pileD"), 0.0, thr=20.0)
    # Explicit user P.pfD/afD or explicit selector (pile10/12/15/20) takes priority over stale geometry_3d!
    if dia_from_p >= 600.0:
        pile_dia_mm = dia_from_p
    elif dia_from_sel >= 600.0:
        if dia_from_gf >= 600.0 and abs(dia_from_gf - dia_from_sel) <= 50.0:
            pile_dia_mm = dia_from_gf
        else:
            pile_dia_mm = dia_from_sel
    elif dia_from_gf >= 600.0:
        pile_dia_mm = dia_from_gf
    elif dia_from_rf >= 600.0:
        pile_dia_mm = dia_from_rf
    elif dia_from_legacy >= 600.0:
        pile_dia_mm = dia_from_legacy
    else:
        pile_dia_mm = 1000.0 if is_abut else 1200.0
    pile_dia_mm = round(max(600.0, min(2500.0, pile_dia_mm)))

    # 2. Pile Grid (n_long, n_trans) & Pitch (mm) — explicit P.pfNl/Nt/N beats stale geometry_3d!
    man_n_tot = int(round(_f(P.get(f"{pfx}N"), 0.0)))
    man_nl = int(round(_f(P.get(f"{pfx}Nl"), 0.0)))
    man_nt = int(round(_f(P.get(f"{pfx}Nt"), 0.0)))
    sized_by_user = bool(
        rf.get("sized")
        or man_n_tot > 0
        or man_nl > 0
        or man_nt > 0
        or _f(P.get(f"{pfx}Len"), 0.0) > 0
        or _f(P.get(f"{pfx}B"), 0.0) > 0
        or _f(P.get(f"{pfx}L"), 0.0) > 0
        or _f(P.get(f"{pfx}T"), 0.0) > 0
        or _f(P.get(f"{pfx}D"), 0.0) > 0
        or _f(P.get(f"{pfx}Df"), 0.0) > 0
    )

    gf_nl = int(round(_f(gf.get("n_long"), 0.0)))
    gf_nt = int(round(_f(gf.get("n_trans"), 0.0)))
    n_long = 0
    n_trans = 0
    if man_nl > 0:
        n_long = man_nl
    if man_nt > 0:
        n_trans = man_nt
    if (n_long <= 0 or n_trans <= 0) and man_n_tot >= 1:
        # Honor explicit P.pfN/afN over stale geometry_3d; reuse geometry_3d grid only if its total matches man_n_tot
        if gf_nl >= 1 and gf_nt >= 1 and (gf_nl * gf_nt == man_n_tot):
            if n_long <= 0:
                n_long = gf_nl
            if n_trans <= 0:
                n_trans = gf_nt
        else:
            g_nl, g_nt = _grid_from_total_piles(man_n_tot, is_abut=is_abut)
            if n_long <= 0:
                n_long = g_nl
            if n_trans <= 0:
                n_trans = g_nt
    if n_long <= 0 and gf_nl >= 1:
        n_long = gf_nl
    if n_trans <= 0 and gf_nt >= 1:
        n_trans = gf_nt
    if (n_long <= 0 or n_trans <= 0) and rf and kind == "pile":
        r_nx = int(round(_f(rf.get("nx"), 0.0)))
        r_ny = int(round(_f(rf.get("ny"), 0.0)))
        if r_nx > 0 and r_ny > 0:
            if not is_abut and r_nx < r_ny:
                r_nx, r_ny = r_ny, r_nx
            if n_long <= 0:
                n_long = r_ny
            if n_trans <= 0:
                n_trans = r_nx

    pitch_long_mm = _mm(gf.get("pitch_long_m"), 0.0, thr=30.0)
    pitch_trans_mm = _mm(gf.get("pitch_trans_m"), 0.0, thr=30.0)

    # 3. Pile Length (mm) — explicit P.pfLen/afLen beats stale geometry_3d!
    p_len_manual = _mm(P.get(f"{pfx}Len"), 0.0, thr=100.0)
    p_len_gf = _mm(gf.get("pile_len_m"), 0.0, thr=100.0)
    p_len_rf = _mm(rf.get("Ltot") or rf.get("Le"), 0.0, thr=100.0)
    p_len_legacy = _mm(P.get("pileLen") or P.get("pileL"), 0.0, thr=100.0)
    pile_len_mm = p_len_manual or p_len_gf or p_len_rf or p_len_legacy or 0.0

    # 4. Cap / Footing Overall Dimensions (mm): cap_w_long_mm (X along road), cap_l_trans_mm (Y across deck), cap_h_mm (Z)
    # Explicit user P overrides (pfB/pfL/pfT or afB/afL/afT) MUST take priority over stale geometry_3d!
    p_b_man = _mm(P.get(f"{pfx}B"), 0.0, thr=60.0)
    p_l_man = _mm(P.get(f"{pfx}L"), 0.0, thr=60.0)
    p_t_man = _mm(P.get(f"{pfx}T"), 0.0, thr=20.0)
    gf_b = _mm(gf.get("cap_w_long_m"), 0.0, thr=60.0)
    gf_l = _mm(gf.get("cap_l_trans_m"), 0.0, thr=60.0)
    gf_h = _mm(gf.get("cap_h_m") or gf.get("cap_thk_m"), 0.0, thr=20.0)

    cap_w_long_mm = p_b_man or gf_b
    cap_l_trans_mm = p_l_man or gf_l
    cap_h_mm = p_t_man or gf_h
    if kind == "pile":
        if cap_w_long_mm <= 0.0 and rf:
            r_lx, r_ly = _mm(rf.get("Lx"), 0.0, thr=60.0), _mm(rf.get("Ly"), 0.0, thr=60.0)
            cap_w_long_mm = r_ly if is_abut else (min(r_lx, r_ly) if (r_lx and r_ly) else r_ly)
        if cap_l_trans_mm <= 0.0 and rf:
            r_lx, r_ly = _mm(rf.get("Lx"), 0.0, thr=60.0), _mm(rf.get("Ly"), 0.0, thr=60.0)
            cap_l_trans_mm = r_lx if is_abut else (max(r_lx, r_ly) if (r_lx and r_ly) else r_lx)
        if cap_h_mm <= 0.0:
            cap_h_mm = _mm(rf.get("tc") or P.get("pcD"), 0.0, thr=20.0)
    elif kind in ("open", "raft"):
        if cap_w_long_mm <= 0.0:
            cap_w_long_mm = _mm(rf.get("B"), 0.0, thr=60.0)
        if cap_l_trans_mm <= 0.0:
            cap_l_trans_mm = _mm(rf.get("Lt") or rf.get("L"), 0.0, thr=60.0)
        if cap_h_mm <= 0.0:
            cap_h_mm = _mm(rf.get("tf") or rf.get("t"), 0.0, thr=20.0)
    elif kind == "well":
        if cap_h_mm <= 0.0:
            cap_h_mm = _mm(rf.get("capT"), 0.0, thr=20.0)

    # 5. Well Dimensions (mm) — explicit user P.pfD/afD, P.pfNW/afNW, P.pfDf/afDf beat stale geometry_3d!
    p_wd_raw = _mm(P.get(f"{pfx}D") if kind == "well" else None, 0.0, thr=30.0)
    gf_wd = _mm(gf.get("D_outer_m"), 0.0, thr=30.0)
    rf_wd = _mm(rf.get("D") or rf.get("D_outer"), 0.0, thr=30.0)
    well_outer_d_mm = (
        p_wd_raw
        or gf_wd
        or rf_wd
        or _mm(P.get("wellOD") or P.get("wellD"), 0.0, thr=30.0)
        or 0.0
    )
    # Only reuse geometry_3d/res inner diameter if consistent with active outer diameter
    p_wid_raw = _mm(P.get("wellID"), 0.0, thr=30.0)
    gf_wid = _mm(gf.get("D_inner_m"), 0.0, thr=30.0) if (p_wd_raw <= 0.0 or abs(gf_wd - p_wd_raw) <= 50.0) else 0.0
    rf_wid = _mm(rf.get("di") or rf.get("D_inner"), 0.0, thr=30.0) if (p_wd_raw <= 0.0 or abs(rf_wd - p_wd_raw) <= 50.0) else 0.0
    well_inner_d_mm = (
        p_wid_raw
        or gf_wid
        or rf_wid
        or (round(max(2000.0, well_outer_d_mm * 0.72)) if well_outer_d_mm > 0 else 0.0)
    )
    p_nw_raw = int(round(_f(P.get(f"{pfx}NW"), 0.0)))
    n_wells = max(
        1,
        p_nw_raw if p_nw_raw >= 1 else int(round(_f(gf.get("n_wells") or rf.get("nW"), 1.0))),
    )
    well_len_mm = (
        _mm(P.get(f"{pfx}Df") if kind == "well" else None, 0.0, thr=100.0)
        or _mm(gf.get("well_len_m"), 0.0, thr=100.0)
        or _mm(rf.get("Df") if kind == "well" else None, 0.0, thr=100.0)
        or _mm(P.get("wellLen"), 0.0, thr=100.0)
        or 0.0
    )

    return {
        "kind": kind,
        "pile_dia_mm": float(pile_dia_mm),
        "n_long": int(n_long),
        "n_trans": int(n_trans),
        "n_total": int(n_long * n_trans) if (n_long > 0 and n_trans > 0) else int(man_n_tot),
        "pitch_long_mm": float(pitch_long_mm),
        "pitch_trans_mm": float(pitch_trans_mm),
        "cap_w_long_mm": float(cap_w_long_mm),
        "cap_l_trans_mm": float(cap_l_trans_mm),
        "cap_h_mm": float(cap_h_mm),
        "pile_len_mm": float(pile_len_mm),
        "well_outer_d_mm": float(well_outer_d_mm),
        "well_inner_d_mm": float(well_inner_d_mm),
        "n_wells": int(n_wells),
        "well_len_mm": float(well_len_mm),
        "sized_by_user": sized_by_user,
    }


def compute_auto_pier_wall_dims(
    *,
    bridge_type: str = "psci",
    deck_w_mm: float = 12000.0,
    cw_w_mm: float = 7500.0,
    n_girders: int = 4,
    g_sp_mm: float = 2850.0,
    max_span_m: float = 30.0,
    pier_type: str = "wall",
    pier_n_cols: int = 2,
    pier_t_mm: float = 0.0,
    pier_wall_cutwater: str = "semicircular",
    found_pier: str = "pile",
    pier_pile_dia_mm: float = 1200.0,
    pier_pile_n_long_in: int = 0,
    pier_pile_n_trans_in: int = 0,
    pile_sp_in_mm: float = 0.0,
    pile_edge_in_mm: float = 0.0,
    open_B_in_mm: float = 0.0,
    open_Lt_in_mm: float = 0.0,
    skew_deg: float = 0.0,
    is_cont: bool = False,
    pier_brg_off_mm: float = 500.0,
    ped_w_mm: float = 750.0,
    ped_l_mm: float = 700.0,
    pier_wall_l_override_mm: float = 0.0,
    pier_cap_l_override_mm: float = 0.0,
    pier_cap_w_override_mm: float = 0.0,
    soil: str = "medium",
    pile_edge_overhang_mm: float | None = None,
    pile_spacing_factor: float | None = None,
) -> dict[str, Any]:
    """Canonical IRC / Reference-DXF (01/02/05/13/14 ASTRA + RCC T-Girder GAD) Structural Pier,
    Pier Cap & Pier Foundation Sizing Law (K-235 / v6.83.0).

    Guarantees 100% dimensional consistency across Stage-1, 3D Viewer, Standard GAD (SH-01 & SH-02),
    Formal GFC (SH01..SH06), Component GADs, and 3D->2D Projected GAD:
      - Wall Pier & Pier Cap transverse length is governed by outermost girder/bearing span
        `(nG - 1) * g_sp + 2 * cap_end_margin` (NEVER blindly `deck_w - 600` stretching out under
        cantilever footpaths!), while strictly supporting all outer bearings (`>= outer_span + ped_w + 400`).
      - Wall Pier total tip-to-tip length (`pier_wall_l_mm` = `straight + 2 * cutwater_nose`) sits flush
        under `pier_cap_l_mm` (`13/14 ASTRA`: `600 + 9350 + 600 = 10550` under `10550` cap), whereas
        Hammerhead Pier (`pier_type == "hammer"`) uses a compact central cutwater stem (`~6250 mm` under
        `10500 mm` cantilevered tapered cap, matching `RCC T-Girder GAD`).
      - Pier Pile Cap transverse width `(nt - 1) * pile_sp + 2 * pile_edge` ALWAYS encloses the full
        skewed Wall Pier / Multi-Column footprint with `>= 300 mm` clear margin per side (producing
        exact `5100 x 12300` `2x4` PG2 for `10550` wall & `5100 x 8700` `2x3` PG1 for `8100` wall!).
    """
    bt = str(bridge_type or "psci").strip().lower()
    pt = normalize_pier_type(pier_type, fallback="wall", bridge_type=bt)
    cw = str(pier_wall_cutwater or "semicircular").strip().lower()
    if cw not in ("semicircular", "pointed", "square"):
        cw = "semicircular"
    fk = normalize_found_kind(found_pier, fallback="pile")

    dw = max(4500.0, float(deck_w_mm or 12000.0))
    cww = max(3500.0, min(dw - 600.0, float(cw_w_mm or (dw - 1000.0))))
    sk_abs = min(45.0, abs(float(skew_deg or 0.0)))
    sk_rad = math.radians(sk_abs)
    sec_skew = 1.0 / max(0.50, math.cos(sk_rad))
    tan_skew = math.tan(sk_rad)

    # 1. Pier Shaft Thickness / Column Diameter (mm)
    if float(pier_t_mm or 0.0) >= 600.0:
        t_mm = _r50_mm(max(750.0, min(3600.0, float(pier_t_mm))))
    else:
        if pt == "wall":
            t_mm = 1000.0 if max_span_m <= 18.0 else (1200.0 if max_span_m <= 36.0 else 1500.0)
        elif pt == "hammer":
            t_mm = 1250.0 if max_span_m <= 28.0 else 1500.0
        elif pt == "circ":
            t_mm = 1500.0 if max_span_m <= 28.0 else 1800.0
        else:
            t_mm = 1200.0 if max_span_m <= 36.0 else 1500.0

    # 2. Outermost Girder / Bearing Transverse Span (normal to bridge axis, mm)
    ng = int(n_girders or 0)
    gsp = float(g_sp_mm or 0.0)
    if ng >= 2 and gsp >= 800.0 and bt not in ("slab", "boxb", "box"):
        outer_brg_span_mm = round((ng - 1) * gsp, 1)
    elif bt in ("box", "extra"):
        outer_brg_span_mm = _r50_mm(max(3400.0, min(dw - 2200.0, dw * 0.50)))
    elif bt == "slab":
        outer_brg_span_mm = _r50_mm(max(3800.0, min(dw - 900.0, cww)))
    else:
        outer_brg_span_mm = _r50_mm(max(4000.0, min(dw - 1600.0, cww + 500.0)))

    # 3. Pier Cap Transverse Length (normal & skew, mm)
    pw_ped = max(550.0, min(1200.0, float(ped_w_mm or 750.0)))
    pl_ped = max(550.0, min(1200.0, float(ped_l_mm or 700.0)))
    brg_off = 0.0 if is_cont else max(350.0, min(900.0, float(pier_brg_off_mm or 500.0)))

    end_margin_ideal = 1000.0 if (dw - outer_brg_span_mm) >= 2400.0 else max(750.0, 0.5 * pw_ped + 475.0)
    min_cap_l = outer_brg_span_mm + max(1100.0, pw_ped + 400.0)
    max_cap_l = max(min_cap_l, dw - 400.0)
    ideal_cap_l = outer_brg_span_mm + 2.0 * end_margin_ideal
    if float(pier_cap_l_override_mm or 0.0) >= min_cap_l:
        cap_l_mm = _r50_mm(pier_cap_l_override_mm)
    else:
        cap_l_mm = _r50_mm(min(max_cap_l, max(min_cap_l, ideal_cap_l)))
    cap_l_skew_mm = _r50_mm(cap_l_mm * sec_skew + 2.0 * brg_off * tan_skew)

    # 4. Pier Cap Longitudinal Width & Depth (mm)
    min_cap_w = max(
        t_mm + (1000.0 if pt == "wall" else 850.0),
        (2.0 * brg_off + pl_ped + 500.0) if not is_cont else (pl_ped + 900.0),
        2000.0,
    )
    cap_w_mm = _r50_mm(pier_cap_w_override_mm if float(pier_cap_w_override_mm or 0.0) >= t_mm + 300.0 else min_cap_w)
    cap_h_mm = 1850.0 if pt == "hammer" else (850.0 if pt == "wall" else 1350.0)

    # 5. Wall Pier / Hammerhead / Multi-Col / Single-Col Transverse Shaft Dimensions (mm)
    r_cw_mm = round(0.5 * t_mm, 1)
    nose_mm = 0.0 if cw == "square" else (round(r_cw_mm * 1.45) if cw == "pointed" else round(r_cw_mm))
    nc = max(2, min(6, int(pier_n_cols or 2))) if pt == "multi" else (2 if pt == "pylon" else 1)

    if pt == "wall":
        # Full-width Wall Pier supporting all girders: tip-to-tip flush with Pier Cap (13/14 ASTRA: 600+9350+600 = 10550!)
        min_wall_l = max(2.4 * t_mm, outer_brg_span_mm + 2.0 * max(350.0, nose_mm))
        if float(pier_wall_l_override_mm or 0.0) >= 2.2 * t_mm:
            wall_l_mm = _r50_mm(max(min_wall_l, min(cap_l_mm, float(pier_wall_l_override_mm))))
        else:
            wall_l_mm = cap_l_mm
        wall_l_skew_mm = _r50_mm(wall_l_mm * sec_skew + (0.0 if float(pier_wall_l_override_mm or 0.0) >= 2.2 * t_mm else 2.0 * brg_off * tan_skew))
        wall_straight_mm = round(max(1000.0, wall_l_mm - 2.0 * nose_mm))
        wall_straight_skew_mm = round(max(1000.0, wall_l_skew_mm - 2.0 * nose_mm))
        col_y_mm = [0.0]
        shaft_span_skew_mm = wall_l_skew_mm
    elif pt == "hammer":
        # Central elongated cutwater stem (~5000 straight + 2*R_cw = 6250 under 10500 cap, RCC T-Girder GAD!)
        base_str = 5000.0 if cap_l_mm >= 9600.0 else max(2400.0, _r50_mm(0.42 * cap_l_mm))
        auto_ham_l = _r50_mm(min(0.64 * cap_l_mm, max(2.4 * t_mm, base_str + 2.0 * max(r_cw_mm, nose_mm))))
        wall_l_mm = _r50_mm(pier_wall_l_override_mm if float(pier_wall_l_override_mm or 0.0) >= 2.0 * t_mm else auto_ham_l)
        wall_l_skew_mm = _r50_mm(wall_l_mm * sec_skew)
        wall_straight_mm = round(max(800.0, wall_l_mm - 2.0 * nose_mm))
        wall_straight_skew_mm = round(max(800.0, wall_l_skew_mm - 2.0 * nose_mm))
        col_y_mm = [0.0]
        shaft_span_skew_mm = wall_l_skew_mm
    elif pt in ("multi", "pylon"):
        col_span = max(2.2 * t_mm, cap_l_mm - t_mm - 1100.0)
        sp_c = col_span / float(max(1, nc - 1))
        col_y_mm = [round(-0.5 * (nc - 1) * sp_c + k * sp_c, 1) for k in range(nc)]
        wall_l_mm = _r50_mm(col_span + t_mm)
        wall_l_skew_mm = _r50_mm(col_span * sec_skew + t_mm)
        wall_straight_mm = wall_l_mm
        wall_straight_skew_mm = wall_l_skew_mm
        shaft_span_skew_mm = wall_l_skew_mm
    else:
        col_y_mm = [0.0]
        wall_l_mm = t_mm
        wall_l_skew_mm = t_mm
        wall_straight_mm = t_mm
        wall_straight_skew_mm = t_mm
        shaft_span_skew_mm = t_mm

    # 6. Pier Foundation Sizing (IRC:78 Cl. 709 / IS:2911 strictly enforced via resolve_pile_code_geometry — K-250!)
    pdia = _r50_mm(max(600.0, min(2500.0, float(pier_pile_dia_mm or 1200.0))))
    _code_p = resolve_pile_code_geometry(
        pile_dia_mm=pdia,
        soil=soil,
        overhang_mm=pile_edge_overhang_mm,
        spacing_factor=pile_spacing_factor,
        n_long=max(1, int(pier_pile_n_long_in or 2)),
        n_trans=max(1, int(pier_pile_n_trans_in or 2)),
        custom_sp_long_mm=float(pile_sp_in_mm or 0.0),
        custom_sp_trans_mm=float(pile_sp_in_mm or 0.0),
    )
    # NEVER drop below IRC:78 Cl. 709.3.3 s_min (3.0D soil / 2.5D rock) or Cl. 709.5.1 clear overhang >= 150 mm!
    p_sp = _r50_mm(max(_code_p["s_min_mm"], float(pile_sp_in_mm or 0.0))) if float(pile_sp_in_mm or 0.0) > 0.0 else _code_p["s_code_mm"]
    p_edge = _r50_mm(max(_code_p["edge_mm"], float(pile_edge_in_mm or 0.0))) if float(pile_edge_in_mm or 0.0) > 0.0 else _code_p["edge_mm"]

    if int(pier_pile_n_long_in or 0) >= 1:
        nl = max(1, min(8, int(pier_pile_n_long_in)))
    else:
        nl = 2
        while (nl - 1) * p_sp + 2.0 * p_edge < t_mm + 1000.0 and nl < 5:
            nl += 1
    min_pc_w_req = shaft_span_skew_mm + (600.0 if pt in ("wall", "hammer", "multi", "pylon") else 1200.0)
    nt_req = max(2, int(math.ceil(max(0.0, min_pc_w_req - 2.0 * p_edge) / max(500.0, p_sp))) + 1)
    if int(pier_pile_n_trans_in or 0) >= 1:
        nt = min(8, max(nt_req, int(pier_pile_n_trans_in)))
    else:
        nt = min(8, max(2, nt_req))

    # Keep outer transverse piles closely aligned with Wall Pier cutwaters WITHOUT violating IRC:78 Cl. 709.3.3 s_min!
    p_sp_trans = p_sp
    if pt == "wall" and nt >= 3 and float(pile_sp_in_mm or 0.0) <= 0.0:
        if 0.5 * (nt - 1) * p_sp - 0.35 * pdia > 0.5 * shaft_span_skew_mm:
            p_sp_trans = _r50_mm(max(_code_p["s_min_mm"], min(p_sp, (shaft_span_skew_mm + 0.50 * pdia) / float(max(1, nt - 1)))))

    if fk == "pile":
        pc_l_mm = round(max(t_mm + 600.0, (nl - 1) * p_sp + 2.0 * p_edge))
        pc_w_mm = round(max(min_pc_w_req, (nt - 1) * p_sp_trans + 2.0 * p_edge))
    elif fk == "well":
        pc_l_mm = _r50_mm(max(5500.0, t_mm + 3600.0))
        pc_w_mm = _r50_mm(max(pc_l_mm, shaft_span_skew_mm + 900.0))
    else:
        pc_l_mm = _r50_mm(max(float(open_B_in_mm or 0.0), t_mm + 3600.0))
        # On Hammerhead cantilevered caps, Open/Raft Footing provides full transverse lever arm >= cap length (RCC T-Girder GAD: 11000 >= 10500!)
        min_open_w = max(shaft_span_skew_mm + 1600.0, cap_l_skew_mm if pt == "hammer" else 0.0, pc_l_mm)
        pc_w_mm = _r50_mm(max(float(open_Lt_in_mm or 0.0), min_open_w))

    return {
        "pier_type": pt,
        "pier_n_cols": nc,
        "pier_t_mm": round(t_mm),
        "pier_r_cw_mm": r_cw_mm,
        "pier_wall_nose_mm": round(nose_mm),
        "outer_brg_span_mm": round(outer_brg_span_mm),
        "pier_cap_l_mm": round(cap_l_mm),
        "pier_cap_l_skew_mm": round(cap_l_skew_mm),
        "pier_cap_w_mm": round(cap_w_mm),
        "pier_cap_h_mm": round(cap_h_mm),
        "pier_wall_l_mm": round(wall_l_mm),
        "pier_wall_l_skew_mm": round(wall_l_skew_mm),
        "pier_wall_straight_mm": round(wall_straight_mm),
        "pier_wall_straight_skew_mm": round(wall_straight_skew_mm),
        "pier_col_y_mm": col_y_mm,
        "pier_pile_dia_mm": round(pdia),
        "pile_sp_mm": round(p_sp),
        "pile_sp_trans_mm": round(p_sp_trans),
        "pile_edge_mm": round(p_edge),
        "pile_clear_ovh_mm": round(p_edge - 0.5 * pdia, 1),
        "pile_s_min_mm": round(_code_p["s_min_mm"], 1),
        "pile_tc_min_mm": round(_code_p["tc_min_mm"], 1),
        "pier_pile_n_long": nl,
        "pier_pile_n_trans": nt,
        "pier_pc_l_mm": round(pc_l_mm),
        "pier_pc_w_mm": round(pc_w_mm),
    }


def resolve_bridge_3d_to_2d_state(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
    component_shapes: dict[str, Any] | None = None,
    default_pier: str = "multi",
    default_found: str = "open",
) -> dict[str, Any]:
    """Single Source of Truth mapping live 3D bridge state (`geometry_3d`, `P`, `res`, `component_shapes`)
    to exact 2D drawing enums, dimensions, and Component Shape flags.
    """
    P = app_P if isinstance(app_P, dict) else {}
    R = app_res if isinstance(app_res, dict) else {}
    G3 = geometry_3d if isinstance(geometry_3d, dict) else {}

    bt = str(G3.get("bridge_type") or P.get("type") or P.get("bridgeType") or "psci").strip().lower()
    g_piers = G3.get("piers") if isinstance(G3.get("piers"), list) else []
    g_abuts = G3.get("abutments") if isinstance(G3.get("abutments"), list) else []
    g_p0 = g_piers[0] if (g_piers and isinstance(g_piers[0], dict)) else {}
    g_a0 = g_abuts[0] if (g_abuts and isinstance(g_abuts[0], dict)) else {}

    r_pr = R.get("pier") if isinstance(R.get("pier"), dict) else (
        R.get("piers")[0] if (isinstance(R.get("piers"), list) and R.get("piers") and isinstance(R.get("piers")[0], dict)) else {}
    )
    r_pr_f = r_pr.get("fnd") if isinstance(r_pr.get("fnd"), dict) else (r_pr.get("f") if isinstance(r_pr.get("f"), dict) else {})
    r_ab = R.get("ab") if isinstance(R.get("ab"), dict) else (R.get("abL") if isinstance(R.get("abL"), dict) else {})
    r_ab_f = r_ab.get("f") if isinstance(r_ab.get("f"), dict) else (r_ab.get("fnd") if isinstance(r_ab.get("fnd"), dict) else {})

    # 1. Component Shape Settings (explicit arg -> geometry_3d -> P -> saved user_settings -> defaults)
    raw_shp = None
    for cand in (component_shapes, G3.get("component_shapes"), P.get("component_shapes"), P.get("componentShapes")):
        if isinstance(cand, dict) and cand:
            raw_shp = cand
            break
    if raw_shp is None:
        try:
            from app.user_settings import load_component_shape_settings
            raw_shp = load_component_shape_settings()
        except Exception:
            raw_shp = None
    shapes = normalize_component_shape_settings(raw_shp)

    # 2. Pier Type (exact parity with bridge_3d_viewer.js:789 — explicit P.pier / geometry_3d / res.pier.ptype!)
    p_explicit_pt = P.get("pier") or P.get("pierType") or P.get("pt")
    g_pt = g_p0.get("pier_type")
    r_pt = r_pr.get("ptype")
    if p_explicit_pt and str(p_explicit_pt).strip().lower() not in ("", "auto"):
        raw_pt = p_explicit_pt
    elif g_pt:
        raw_pt = g_pt
    elif r_pt:
        raw_pt = r_pt
    else:
        raw_pt = default_pier
    pier_type = normalize_pier_type(raw_pt, fallback=default_pier, bridge_type=bt)

    # Deck width estimate in mm for multi-col auto count parity with bridge_3d_viewer.js:792
    w_raw = G3.get("deck_w_m") or P.get("W") or P.get("deckW") or P.get("w") or 10.5
    try:
        w_f = float(w_raw)
        deck_w_m = w_f / 1000.0 if w_f > 60.0 else w_f
    except Exception:
        deck_w_m = 10.5
    if pier_type == "multi":
        g_cols = g_p0.get("n_cols") or (len(g_p0.get("col_y_m") or []) if isinstance(g_p0.get("col_y_m"), list) else 0)
        pier_n_cols = max(2, min(5, int(round(float(g_cols or r_pr.get("nCol") or P.get("pierCols") or max(2, round((deck_w_m - 1.2) / 3.8)))))))
    elif pier_type == "pylon":
        pier_n_cols = 2
    else:
        pier_n_cols = 1

    # 3. Abutment Type (`wall` | `spill` | `cfort`)
    p_explicit_at = P.get("abutType") or P.get("abut") or P.get("at")
    raw_at = p_explicit_at if (p_explicit_at and str(p_explicit_at).strip().lower() not in ("", "auto")) else (
        g_a0.get("abutment_type") or r_ab.get("abutType") or "wall"
    )
    abut_type = normalize_abut_type(raw_at, fallback="wall")

    # 4. Independent Foundations (Pier vs Abutment — handles `auto` cleanly via geometry_3d & Stage-1 res!)
    if bt == "boxb":
        found_pier = found_abut = "raft"
    else:
        g_pf_kind = (g_p0.get("foundation") or {}).get("kind") if isinstance(g_p0.get("foundation"), dict) else ""
        g_af_kind = (g_a0.get("foundation") or {}).get("kind") if isinstance(g_a0.get("foundation"), dict) else ""
        r_pf_kind = r_pr_f.get("kind") or r_pr.get("kind") or ""
        r_af_kind = r_ab_f.get("kind") or r_ab.get("kind") or ""
        base_f = normalize_found_kind(P.get("found") or P.get("foundType") or P.get("fnd"), default_found)

        fa_raw = P.get("foundAbut") or P.get("af") or P.get("fdn_type") or P.get("abutFnd")
        if fa_raw and str(fa_raw).strip().lower() != "auto":
            found_abut = normalize_found_kind(fa_raw, base_f)
        else:
            found_abut = normalize_found_kind(g_af_kind or r_af_kind or base_f, default_found)

        fp_raw = P.get("foundPier") or P.get("pf") or P.get("pierFnd")
        if fp_raw and str(fp_raw).strip().lower() != "auto":
            found_pier = normalize_found_kind(fp_raw, found_abut)
        elif g_pf_kind or r_pf_kind:
            found_pier = normalize_found_kind(g_pf_kind or r_pf_kind, found_abut)
        else:
            found_pier = found_abut

    # 5. Footpaths (0 / 1 / 2 — Canonical 3D rule: 1 footpath = LEFT / U/S side ONLY!)
    n_footpaths = 0
    if "foot" in P and P.get("foot") is not None:
        try:
            n_footpaths = max(0, min(2, int(round(float(P["foot"])))))
        except Exception:
            n_footpaths = 0
    elif G3.get("footpath_count") is not None:
        try:
            n_footpaths = max(0, min(2, int(round(float(G3["footpath_count"])))))
        except Exception:
            n_footpaths = 0
    elif P.get("footpath") or P.get("hasFootpath"):
        n_footpaths = 2
    foot_w_mm = 0.0
    if n_footpaths > 0:
        fw_raw = P.get("footWOv") or P.get("fpW") or G3.get("footpath_w_m") or 1.5
        try:
            fw_v = float(fw_raw)
            foot_w_mm = round(fw_v * 1000.0 if fw_v < 20.0 else fw_v, 1)
        except Exception:
            foot_w_mm = 1500.0

    # 6. Deck Cross-Slope / Camber Mode (`two_way` | `one_way_left` | `one_way_right`)
    dct_raw = str(P.get("deck_camber_type") or P.get("deckCamberType") or shapes.get("deck_camber_type") or "two_way").strip().lower()
    if dct_raw not in ("two_way", "one_way_left", "one_way_right"):
        dct_raw = "two_way"
    try:
        cam_pct = float(P.get("deck_camber_pct") or P.get("camber") or shapes.get("deck_camber_pct") or 2.5)
        cam_pct = max(1.0, min(5.0, cam_pct))
    except Exception:
        cam_pct = 2.5

    # 7. Per-Pier Transition / Stepped-Seat Pier Cap Metadata (K-249 / v6.91.0)
    piers_seat_meta: list[dict[str, Any]] = []
    g_spans = G3.get("spans") if isinstance(G3.get("spans"), list) else []
    r_spans = R.get("spans") if isinstance(R.get("spans"), list) else (R.get("spanDetails") if isinstance(R.get("spanDetails"), list) else [])
    _brg_h_def = 0.15
    _ped_h_def = 0.30
    try:
        _g_brg = G3.get("bearings") if isinstance(G3.get("bearings"), dict) else {}
        if _g_brg.get("bearing_h_m") is not None:
            _brg_h_def = max(0.05, float(_g_brg["bearing_h_m"]))
        if _g_brg.get("pedestal_h_m") is not None:
            _ped_h_def = max(0.15, float(_g_brg["pedestal_h_m"]))
    except Exception:
        pass
    _seat_mode_cfg = shapes["pier_cap_seat_mode"]
    _step_thr_cfg = float(shapes["pier_cap_step_threshold_mm"])

    if g_piers and bt != "boxb":
        for p_idx, gp_i in enumerate(g_piers):
            if not isinstance(gp_i, dict):
                continue
            p_nm = str(gp_i.get("name") or f"P{p_idx + 1}")
            cap_h_i = float(gp_i.get("cap_h_low_m") or gp_i.get("cap_h_m") or 1.35)
            z_sl = gp_i.get("z_soffit_left_m")
            z_sr = gp_i.get("z_soffit_right_m")
            if (z_sl is None or z_sr is None) and p_idx + 1 < len(g_spans):
                sp_l = g_spans[p_idx] if isinstance(g_spans[p_idx], dict) else {}
                sp_r = g_spans[p_idx + 1] if isinstance(g_spans[p_idx + 1], dict) else {}
                frl_p = float(gp_i.get("frl_m") or sp_l.get("frl_end_m") or sp_r.get("frl_start_m") or 100.0)
                if sp_l.get("D_total_m") is not None and sp_r.get("D_total_m") is not None:
                    z_sl = frl_p - float(sp_l["D_total_m"])
                    z_sr = frl_p - float(sp_r["D_total_m"])
            if z_sl is not None and z_sr is not None:
                seat_i = resolve_pier_seat_geometry(
                    float(z_sl),
                    float(z_sr),
                    brg_h_left_m=float(gp_i.get("brg_h_left_m") or _brg_h_def),
                    brg_h_right_m=float(gp_i.get("brg_h_right_m") or _brg_h_def),
                    ped_h_min_m=float(gp_i.get("ped_h_min_m") or _ped_h_def),
                    cap_h_low_m=cap_h_i,
                    seat_mode=_seat_mode_cfg,
                    step_threshold_mm=_step_thr_cfg,
                )
                seat_i["name"] = p_nm
                seat_i["pier_index"] = p_idx + 1
                piers_seat_meta.append(seat_i)
            elif gp_i.get("is_stepped_cap") is not None or gp_i.get("cap_step_m") is not None:
                _z_ct = float(gp_i.get("z_cap_top_m") or 95.0)
                _cs_m = max(0.0, float(gp_i.get("cap_step_m") or 0.0))
                _ss = str(gp_i.get("step_side") or "none").lower()
                piers_seat_meta.append({
                    "name": p_nm,
                    "pier_index": p_idx + 1,
                    "z_soffit_left_m": float(gp_i.get("z_soffit_left_m") or gp_i.get("z_soffit_m") or (_z_ct + 0.45)),
                    "z_soffit_right_m": float(gp_i.get("z_soffit_right_m") or gp_i.get("z_soffit_m") or (_z_ct + 0.45)),
                    "z_cap_top_left_m": float(gp_i.get("z_cap_top_left_m") or (_z_ct + (_cs_m if _ss == "left" else 0.0))),
                    "z_cap_top_right_m": float(gp_i.get("z_cap_top_right_m") or (_z_ct + (_cs_m if _ss == "right" else 0.0))),
                    "cap_step_m": round(_cs_m, 4),
                    "cap_step_mm": round(_cs_m * 1000.0, 1),
                    "step_side": _ss,
                    "is_stepped_cap": bool(gp_i.get("is_stepped_cap")),
                    "is_transition_pier": bool(gp_i.get("is_transition_pier") or gp_i.get("is_stepped_cap") or _cs_m > 0.02),
                    "ped_h_left_m": float(gp_i.get("ped_h_left_m") or _ped_h_def),
                    "ped_h_right_m": float(gp_i.get("ped_h_right_m") or _ped_h_def),
                    "cap_h_low_m": cap_h_i,
                    "cap_h_high_m": round(cap_h_i + _cs_m, 4),
                    "z_cap_bot_m": float(gp_i.get("z_cap_bot_m") or (_z_ct - cap_h_i)),
                    "seat_mode_eff": str(gp_i.get("seat_mode_eff") or ("stepped_cap" if gp_i.get("is_stepped_cap") else "flat")),
                })
    elif len(r_spans) >= 2 and bt != "boxb":
        frl_fb = float(P.get("frl") or 100.0)
        for p_idx in range(len(r_spans) - 1):
            sp_l = r_spans[p_idx] if isinstance(r_spans[p_idx], dict) else {}
            sp_r = r_spans[p_idx + 1] if isinstance(r_spans[p_idx + 1], dict) else {}
            d_l = float(sp_l.get("D") or sp_l.get("D_total_m") or sp_l.get("Dsup") or 0.0)
            d_r = float(sp_r.get("D") or sp_r.get("D_total_m") or sp_r.get("Dsup") or 0.0)
            if d_l > 0.2 and d_r > 0.2:
                seat_i = resolve_pier_seat_geometry(
                    frl_fb - d_l,
                    frl_fb - d_r,
                    brg_h_left_m=_brg_h_def,
                    brg_h_right_m=_brg_h_def,
                    ped_h_min_m=_ped_h_def,
                    cap_h_low_m=1.35,
                    seat_mode=_seat_mode_cfg,
                    step_threshold_mm=_step_thr_cfg,
                )
                seat_i["name"] = f"P{p_idx + 1}"
                seat_i["pier_index"] = p_idx + 1
                piers_seat_meta.append(seat_i)

    has_stepped_pier_cap = any(bool(m.get("is_stepped_cap")) for m in piers_seat_meta)
    has_transition_pier = any(bool(m.get("is_transition_pier")) for m in piers_seat_meta)
    max_cap_step_mm = round(max((float(m.get("cap_step_m") or 0.0) * 1000.0 for m in piers_seat_meta), default=0.0), 1)

    return {
        "bridge_type": bt,
        "pier_type": pier_type,
        "pier_n_cols": pier_n_cols,
        "abut_type": abut_type,
        "found_pier": found_pier,
        "found_abut": found_abut,
        "n_footpaths": n_footpaths,
        "foot_count": n_footpaths,
        "foot_w_mm": foot_w_mm,
        "has_fp_left": n_footpaths >= 1,
        "has_fp_right": n_footpaths >= 2,
        "deck_camber_type": dct_raw,
        "deck_camber_pct": cam_pct,
        "pier_wall_cutwater": shapes["pier_wall_cutwater"],
        "pier_cap_profile": shapes["pier_cap_profile"],
        "pier_cap_seat_mode": shapes["pier_cap_seat_mode"],
        "pier_cap_step_threshold_mm": float(shapes["pier_cap_step_threshold_mm"]),
        "pile_edge_overhang_mm": float(shapes["pile_edge_overhang_mm"]),
        "pile_spacing_factor": float(shapes["pile_spacing_factor"]),
        "pier_col_collar": bool(shapes["pier_col_collar"]),
        "abut_cap_profile": shapes["abut_cap_profile"],
        "footing_profile": shapes["footing_profile"],
        "footing_abut_symmetry": shapes["footing_abut_symmetry"],
        "footing_edge_ratio": float(shapes["footing_edge_ratio"]),
        "wing_wall_type": shapes["wing_wall_type"],
        "return_wall_bottom": shapes["return_wall_bottom"],
        "wing_slope_ratio": float(shapes["wing_slope_ratio"]),
        "bearing_style": shapes["bearing_style"],
        "piers_seat_meta": piers_seat_meta,
        "has_stepped_pier_cap": has_stepped_pier_cap,
        "has_transition_pier": has_transition_pier,
        "max_cap_step_mm": max_cap_step_mm,
        "shapes": shapes,
        "component_shapes": shapes,
    }
