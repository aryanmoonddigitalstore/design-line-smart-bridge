# -*- coding: utf-8 -*-
"""3D Bridge Component Shape Settings Schema, Presets & Normalizer (v6.43.0 — K-145).

Single source of truth for user-configurable default 3D shapes across:
  - Frontend Three.js Live 3D Viewer (`frontend/bridge_3d_viewer.js`)
  - Frontend Dedicated Component Shape Sub-Panel (`frontend/component_shape_settings.js`)
  - Python 3D BIM DXF Exporter (`app/bridge_3d_pure_dxf_exporter.py`)
  - Python & JS Rebar Cover Envelope Sync (`app/rebar_spray_engine.py`, `frontend/rebar_spray_engine.js`)
  - Handover Pack JSON (`bridge_3d_handover.json`)
"""
from __future__ import annotations

from typing import Any

DEFAULT_COMPONENT_SHAPES: dict[str, Any] = {
    "preset": "nhai_irc_standard",
    # 1. Open / Raft Footing
    "footing_profile": "sloped",                # "sloped" | "stepped" | "flat"
    "footing_abut_symmetry": "asymmetric",      # "asymmetric" (28% Toe / 62% Heel) | "symmetric"
    "footing_edge_ratio": 0.50,                 # 0.45 | 0.50 | 0.60 (h_edge / h_max)
    # 2. Abutment Top / Cap, Dirt Wall & Stoppers
    "abut_cap_profile": "curved",               # "curved" (OT Concave Curve) | "chamfered" (45 deg SUB01) | "flat"
    "abut_cap_front_proj_mm": 350,              # 150 | 350 | 500
    "abut_seismic_stoppers": True,              # True | False
    "abut_approach_corbel": True,               # True | False (300x300 45 deg corbel)
    # 3. Abutment Wing Walls & Return Walls
    "wing_wall_type": "return_parallel",        # "return_parallel" | "splayed_30" | "splayed_45" | "straight_90" | "none"
    "return_wall_bottom": "sloped",             # "sloped" (1:1.5) | "stepped" | "full_depth"
    "return_wall_section": "tapered",           # "tapered" (450->750mm) | "uniform"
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
        "label": "NHAI / IRC Curved Standard",
        "desc": "Sloped frustum footings, curved OT abutment & pier caps, POT-PTFE bearings, 3-zone PSC girders & seismic stoppers.",
        "overrides": {
            "preset": "nhai_irc_standard",
            "footing_profile": "sloped",
            "footing_abut_symmetry": "asymmetric",
            "footing_edge_ratio": 0.50,
            "abut_cap_profile": "curved",
            "abut_cap_front_proj_mm": 350,
            "abut_seismic_stoppers": True,
            "abut_approach_corbel": True,
            "wing_wall_type": "return_parallel",
            "return_wall_bottom": "sloped",
            "return_wall_section": "tapered",
            "pier_cap_profile": "curved",
            "pier_wall_cutwater": "semicircular",
            "pier_col_collar": True,
            "bearing_style": "auto",
            "pedestal_chamfer": True,
            "psc_girder_profile": "3zone",
            "deck_overhang_profile": "tapered_camber",
            "end_diaph_jack_pads": True,
            "box_culvert_haunches": True,
        },
    },
    "pwd_sub01_chamfered": {
        "label": "PWD / SUB01 Chamfered",
        "desc": "Sloped footings, linear 45° corbel haunches on abutment & pier caps, stepped return walls & pointed 60° cutwaters.",
        "overrides": {
            "preset": "pwd_sub01_chamfered",
            "footing_profile": "sloped",
            "footing_abut_symmetry": "asymmetric",
            "footing_edge_ratio": 0.50,
            "abut_cap_profile": "chamfered",
            "abut_cap_front_proj_mm": 250,
            "abut_seismic_stoppers": True,
            "abut_approach_corbel": True,
            "wing_wall_type": "splayed_30",
            "return_wall_bottom": "stepped",
            "return_wall_section": "tapered",
            "pier_cap_profile": "chamfered",
            "pier_wall_cutwater": "pointed",
            "pier_col_collar": True,
            "bearing_style": "auto",
            "pedestal_chamfer": True,
            "psc_girder_profile": "3zone",
            "deck_overhang_profile": "tapered_camber",
            "end_diaph_jack_pads": True,
            "box_culvert_haunches": True,
        },
    },
    "compact_flat_box": {
        "label": "Compact / Flat Box",
        "desc": "Flat uniform footings, rectangular caps & walls, elastomeric pads and uniform sections for quick conceptual checks.",
        "overrides": {
            "preset": "compact_flat_box",
            "footing_profile": "flat",
            "footing_abut_symmetry": "symmetric",
            "footing_edge_ratio": 0.50,
            "abut_cap_profile": "flat",
            "abut_cap_front_proj_mm": 150,
            "abut_seismic_stoppers": False,
            "abut_approach_corbel": False,
            "wing_wall_type": "return_parallel",
            "return_wall_bottom": "full_depth",
            "return_wall_section": "uniform",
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
    "pier_cap_profile": ("curved", "chamfered", "flat"),
    "pier_wall_cutwater": ("semicircular", "pointed", "square"),
    "bearing_style": ("auto", "pot_ptfe", "elastomeric"),
    "psc_girder_profile": ("3zone", "uniform"),
    "deck_overhang_profile": ("tapered_camber", "flat_uniform"),
}

_BOOL_KEYS: tuple[str, ...] = (
    "abut_seismic_stoppers",
    "abut_approach_corbel",
    "pier_col_collar",
    "pedestal_chamfer",
    "end_diaph_jack_pads",
    "box_culvert_haunches",
)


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

    if "footing_edge_ratio" in raw and raw["footing_edge_ratio"] is not None:
        try:
            r_val = float(raw["footing_edge_ratio"])
            out["footing_edge_ratio"] = round(max(0.35, min(0.80, r_val)), 2)
        except Exception:
            pass

    if "abut_cap_front_proj_mm" in raw and raw["abut_cap_front_proj_mm"] is not None:
        try:
            p_val = int(round(float(raw["abut_cap_front_proj_mm"])))
            out["abut_cap_front_proj_mm"] = max(100, min(600, p_val))
        except Exception:
            pass

    # Detect if exact match with any named preset, else mark "custom"
    matched_preset = "custom"
    for pid, pinfo in COMPONENT_SHAPE_PRESETS.items():
        ov = pinfo["overrides"]
        if all(out.get(k) == v for k, v in ov.items() if k != "preset"):
            matched_preset = pid
            break
    out["preset"] = matched_preset
    return out
