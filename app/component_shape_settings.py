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
    "wing_wall_type": "return_parallel",        # "return_parallel" | "splayed_30" | "splayed_45" | "straight_90" | "none"
    "return_wall_bottom": "sloped",             # "sloped" (Cantilever 1:1.5) | "stepped" | "full_depth" (Seated on Heel)
    "return_wall_section": "tapered",           # "tapered" (450->750/850mm) | "uniform"
    "wing_len_mode": "auto",                    # "auto" (IRC rule) | "manual"
    "wing_len_manual_m": 4.0,                   # 2.5..10.0 when wing_len_mode == "manual"
    "wing_top_thk_mm": 450,                     # 300..600
    "wing_stone_pitching": False,               # True = Quarter-Cone 1:1.5 stone pitching & toe wall (GAD-1 style)
    # 4. Pier Cap & Pier Shaft
    "pier_cap_profile": "curved",               # "curved" (Concave OT Arch) | "chamfered" (Linear Taper) | "flat"
    "pier_wall_cutwater": "semicircular",       # "semicircular" | "pointed" (60 deg) | "square"
    "pier_col_collar": True,                    # True | False (base plinth + capital flare)
    # 5. Bearings & Pedestals
    "bearing_style": "auto",                    # "auto" (POT >=22m / Elasto <22m) | "pot_ptfe" | "elastomeric"
    "pedestal_chamfer": True,                   # True | False (45 deg top edge bevel)
    # 6. Superstructure & Culverts
    "psc_girder_profile": "3zone",              # "3zone" (End-Block + Taper + Bulb-I) | "uniform"
    "deck_overhang_profile": "tapered_camber",  # "tapered_camber" (2.5% camber + tapered soffit) | "flat_uniform"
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
        "desc": "Sloped raft footing with extended heel, 45° haunch cap, full-depth solid tapered return wall seated on heel + quarter-cone stone pitching.",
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
        "desc": "Sloped footings, curved OT cap, auto-sized 30° flared sloped-top wing walls with strip footing & pointed 60° river pier cutwaters.",
        "overrides": {
            **DEFAULT_COMPONENT_SHAPES,
            "preset": "pwd_sub01_chamfered",
            "abut_cap_profile": "curved",
            "abut_cap_front_proj_mm": 220,
            "abut_cap_front_auto": True,
            "wing_wall_type": "splayed_30",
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
    "wing_wall_type": ("return_parallel", "splayed_30", "splayed_45", "straight_90", "none"),
    "return_wall_bottom": ("sloped", "stepped", "full_depth"),
    "return_wall_section": ("tapered", "uniform"),
    "wing_len_mode": ("auto", "manual"),
    "pier_cap_profile": ("curved", "chamfered", "flat"),
    "pier_wall_cutwater": ("semicircular", "pointed", "square"),
    "bearing_style": ("auto", "pot_ptfe", "elastomeric"),
    "psc_girder_profile": ("3zone", "uniform"),
    "deck_overhang_profile": ("tapered_camber", "flat_uniform"),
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

    # 4. Rule-based Wing / Return Wall Length (measured behind Dirt Wall rear face or Stem rear face)
    if ww_type == "return_parallel":
        if rw_bot == "full_depth":
            # Box/U-Type Solid Return Wall (GAD 1 / SUB01): MUST sit 100% on abutment footing heel (zero floating overhang!)
            if auto_on:
                rw_len_m = round(max(2.2, heel_avail_m - 0.5 * stem_thk_m), 3)
            else:
                rw_len_m = round(min(max(2.0, float(shp["wing_len_manual_m"])), max(2.5, heel_avail_m - 0.5 * stem_thk_m + 0.5)), 3)
        else:
            # Cantilever Return Wall (IRC:78 & MNB-210+012): Strictly capped at 3.5-4.5m in Auto mode!
            if auto_on:
                rw_len_m = round(max(3.50, min(4.50, 0.55 * h_emb + 1.25)), 3)
            else:
                rw_len_m = round(max(2.50, min(6.00, float(shp["wing_len_manual_m"]))), 3)
    elif ww_type in ("splayed_30", "splayed_45", "straight_90"):
        ang_deg = 30.0 if ww_type == "splayed_30" else (45.0 if ww_type == "splayed_45" else 90.0)
        if auto_on:
            # IRC:78 embankment retention length for 1:1.5 slope: L_wing ~ 1.45 * H_emb (clamped 3.5..8.0m)
            slope_fac = 1.35 if ang_deg >= 45.0 else 1.50
            rw_len_m = round(max(3.50, min(8.00, slope_fac * h_emb)), 3)
        else:
            rw_len_m = round(max(2.50, min(10.00, float(shp["wing_len_manual_m"]))), 3)
    else:
        rw_len_m = 0.0

    appr_len_m = round(max(0.0, min(6.0, float(shp["approach_slab_len_m"]))), 2)
    return {
        "front_ovh_m": round(front_ovh_m, 3),
        "cap_front_proj_m": round(0.5 * stem_thk_m + front_ovh_m, 3),
        "rw_len_m": rw_len_m,
        "rw_t_top_m": round(t_top_m, 3),
        "rw_t_bot_m": round(t_bot_m, 3),
        "heel_avail_m": round(heel_avail_m, 3),
        "approach_slab_len_m": appr_len_m,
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
        ("wing_len_manual_m", 2.5, 10.0, 2),
        ("approach_slab_len_m", 0.0, 6.0, 2),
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
