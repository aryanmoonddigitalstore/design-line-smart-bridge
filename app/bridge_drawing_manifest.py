# -*- coding: utf-8 -*-
"""Single Canonical Drawing Manifest & Mixed-Span Planner (v6.93.0).

Zero-side-effect, deterministic Single Source of Truth deciding EVERY GAD sheet,
3D->2D projected cross-section slice, and Component GFC pack for ANY bridge —
including:
  - Mixed-superstructure multi-span bridges (e.g., 18 m RCC T-Beam + 35 m PSC
    I-Girder + 18 m RCC T-Beam, or Composite Steel + PSC I-Girder)
  - All 12 bridge families (tbeam, psci, splate, sbox, box, slab, boxb, truss,
    arch, cs, extra, susp) with ZERO silent wrong fallback to PSC I-Girder
  - Per-pier & per-abutment independent types/foundations (`P.pierOverrides`,
    `P.abutOverrides`, `geometry_3d.piers`, `geometry_3d.abutments`) and
    stepped-seat transition piers (`cap_step_mm > 10`)
  - Canonical abutment drawing engine routing (`pile_abutment` for pile/well,
    counterfort/spill-through, or splayed/straight/L-shaped wing walls;
    `psc_abutment` ONLY for pure open/raft solid wall + parallel return).
"""
from __future__ import annotations

import math
from typing import Any

from app.component_shape_settings import (
    normalize_abut_type,
    normalize_component_shape_settings,
    normalize_found_kind,
    normalize_pier_type,
    parse_pile_dia_from_found_key,
    resolve_pier_seat_geometry,
)

# =============================================================================
# 1. CANONICAL BRIDGE TYPE METADATA & PACK ROUTING
# =============================================================================
CANONICAL_BRIDGE_TYPES: tuple[str, ...] = (
    "tbeam",
    "psci",
    "splate",
    "sbox",
    "box",
    "slab",
    "boxb",
    "truss",
    "arch",
    "cs",
    "extra",
    "susp",
)

OVERHEAD_BRIDGE_TYPES: frozenset[str] = frozenset({"truss", "arch", "cs", "extra", "susp"})

BRIDGE_FAMILY_LABELS: dict[str, str] = {
    "tbeam": "RCC T-Beam Girder",
    "psci": "PSC I-Girder",
    "splate": "Composite Steel Plate Girder",
    "sbox": "Composite Steel Box Girder",
    "box": "PSC Box Girder",
    "slab": "RCC / PSC Solid Slab",
    "boxb": "RCC Box Culvert / Box Bridge",
    "truss": "Steel Truss Bridge",
    "arch": "Arch Bridge",
    "cs": "Cable-Stayed Bridge",
    "extra": "Extradosed Bridge",
    "susp": "Suspension Bridge",
}

# Strict native pack routing: NEVER silently fall back to `psci_girder` for non-PSC-I types!
NATIVE_PACK_KEY_BY_TYPE: dict[str, str] = {
    "tbeam": "tbeam_3g",
    "psci": "psci_girder",
    "splate": "composite_steel_girder",
    "sbox": "composite_steel_girder",
    "box": "parametric_gfc",
    "slab": "parametric_gfc",
    "boxb": "parametric_gfc",
    "truss": "parametric_gfc",
    "arch": "parametric_gfc",
    "cs": "parametric_gfc",
    "extra": "parametric_gfc",
    "susp": "parametric_gfc",
}

_BRIDGE_TYPE_ALIASES: dict[str, str] = {
    "tbeam": "tbeam",
    "t-beam": "tbeam",
    "t_beam": "tbeam",
    "tbeam_3g": "tbeam",
    "rcc_tbeam": "tbeam",
    "rcc_t_beam": "tbeam",
    "psci": "psci",
    "psc-i": "psci",
    "psc_i": "psci",
    "psci_girder": "psci",
    "psc_igirder": "psci",
    "igirder": "psci",
    "splate": "splate",
    "steel_plate": "splate",
    "plate_girder": "splate",
    "composite_steel": "splate",
    "composite_steel_girder": "splate",
    "sbox": "sbox",
    "steel_box": "sbox",
    "steel_box_girder": "sbox",
    "box": "box",
    "psc_box": "box",
    "psc_box_1cell": "box",
    "box_girder": "box",
    "slab": "slab",
    "solid_slab": "slab",
    "rcc_slab": "slab",
    "psc_slab": "slab",
    "boxb": "boxb",
    "box_culvert": "boxb",
    "box_bridge": "boxb",
    "box_2cell": "boxb",
    "culvert": "boxb",
    "truss": "truss",
    "steel_truss": "truss",
    "arch": "arch",
    "steel_arch": "arch",
    "rcc_arch": "arch",
    "cs": "cs",
    "cable_stayed": "cs",
    "cablestayed": "cs",
    "extra": "extra",
    "extradosed": "extra",
    "susp": "susp",
    "suspension": "susp",
}

_NON_PARALLEL_WING_TYPES: frozenset[str] = frozenset(
    {"splayed_30", "splayed_45", "straight_90", "l_shaped"}
)


def normalize_bridge_type(raw: Any, fallback: str = "psci") -> str:
    """Normalize any bridge superstructure key/alias into one of the 12 canonical Stage-1 codes."""
    s = str(raw or "").strip().lower().replace(" ", "_")
    if not s or s == "auto":
        fb = str(fallback or "psci").strip().lower()
        return _BRIDGE_TYPE_ALIASES.get(fb, "psci")
    if s in _BRIDGE_TYPE_ALIASES:
        return _BRIDGE_TYPE_ALIASES[s]
    if "box_culvert" in s or "culvert" in s:
        return "boxb"
    if "tbeam" in s or "t-beam" in s or "t_beam" in s or "bulb_t" in s:
        return "tbeam"
    if "psci" in s or "psc_i" in s or "i-girder" in s or "i_girder" in s:
        return "psci"
    if "splate" in s or "plate_girder" in s:
        return "splate"
    if "sbox" in s or "steel_box" in s:
        return "sbox"
    if "box" in s:
        return "box"
    if "slab" in s:
        return "slab"
    if "truss" in s:
        return "truss"
    if "arch" in s:
        return "arch"
    if "extra" in s:
        return "extra"
    if "susp" in s:
        return "susp"
    if "cable" in s:
        return "cs"
    fb = str(fallback or "psci").strip().lower()
    return _BRIDGE_TYPE_ALIASES.get(fb, "psci")


def _f(val: Any, default: float = 0.0) -> float:
    try:
        if val is None or val == "":
            return float(default)
        x = float(val)
        return x if math.isfinite(x) else float(default)
    except (TypeError, ValueError):
        return float(default)


def _to_mm(val: Any, default_mm: float = 0.0, m_threshold: float = 30.0) -> float:
    x = _f(val, 0.0)
    if x <= 0.0:
        return float(default_mm)
    return round(x * 1000.0 if x < m_threshold else x, 1)


def _to_m(val: Any, default_m: float = 0.0, mm_threshold: float = 250.0) -> float:
    x = _f(val, 0.0)
    if x <= 0.0:
        return float(default_m)
    return round(x / 1000.0 if x >= mm_threshold else x, 4)


def _r50(val_mm: float) -> float:
    return float(int(round(float(val_mm) / 50.0)) * 50)


def _format_named_list(prefix_singular: str, prefix_plural: str, names: list[str]) -> str:
    if not names:
        return ""
    if len(names) == 1:
        return f"{prefix_singular} {names[0]}".strip()
    if len(names) == 2:
        return f"{prefix_plural} {names[0]} & {names[1]}".strip()
    return f"{prefix_plural} {', '.join(names[:-1])} & {names[-1]}".strip()


def _format_span_label(span_indices: list[int]) -> str:
    nums = [str(i + 1) for i in span_indices]
    return _format_named_list("Span", "Spans", nums)


def _section_tag_for_group(group_idx: int) -> str:
    if group_idx <= 0:
        return "1-1"
    if group_idx <= 26:
        ch = chr(ord("A") + group_idx - 1)
        return f"1{ch}-1{ch}"
    return f"1S{group_idx}-1S{group_idx}"


def _extract_shapes_pure(
    app_P: dict[str, Any],
    geometry_3d: dict[str, Any],
    component_shapes: dict[str, Any] | None,
) -> dict[str, Any]:
    """Resolve component_shapes deterministically with ZERO disk/file side effects."""
    raw_shp: dict[str, Any] | None = None
    for cand in (
        component_shapes,
        geometry_3d.get("component_shapes"),
        app_P.get("component_shapes"),
        app_P.get("componentShapes"),
    ):
        if isinstance(cand, dict) and cand:
            raw_shp = cand
            break
    return normalize_component_shape_settings(raw_shp)


def _resolve_deck_widths_mm(
    P: dict[str, Any],
    R: dict[str, Any],
    G3: dict[str, Any],
) -> tuple[float, float]:
    """Return `(deck_w_mm, cway_w_mm)` cleanly without side effects."""
    g_deck = G3.get("deck") if isinstance(G3.get("deck"), dict) else {}
    r_p = R.get("P") if isinstance(R.get("P"), dict) else {}
    lanes = max(1, int(round(_f(g_deck.get("lanes") or P.get("lanes") or r_p.get("lanes"), 2.0))))
    wc_by_lanes = {1: 4.25, 2: 7.50, 3: 11.00, 4: 14.50}
    cway_raw = (
        g_deck.get("carriageway_width_m")
        or G3.get("carriageway_w_m")
        or P.get("wcOv")
        or P.get("Wc")
        or r_p.get("Wc")
    )
    cway_m = _to_m(cway_raw, wc_by_lanes.get(lanes, 7.50), mm_threshold=60.0)
    foot_cnt = max(0, min(2, int(round(_f(g_deck.get("footpath_count") if g_deck.get("footpath_count") is not None else P.get("foot"), 0.0)))))
    foot_w_m = _to_m(g_deck.get("footpath_width_m") or P.get("footWOv") or P.get("fpW"), 1.50, mm_threshold=20.0)
    cb_w_m = _to_m(g_deck.get("crash_barrier_w_m"), 0.50, mm_threshold=10.0)
    deck_raw = (
        g_deck.get("overall_width_m")
        or G3.get("deck_w_m")
        or P.get("W")
        or P.get("deckW")
        or P.get("w")
        or r_p.get("W")
    )
    deck_m = _to_m(deck_raw, cway_m + 2.0 * cb_w_m + foot_cnt * foot_w_m, mm_threshold=60.0)
    deck_w_mm = round(max(4500.0, deck_m * 1000.0), 1)
    cway_w_mm = round(max(3500.0, min(deck_w_mm - 600.0, cway_m * 1000.0)), 1)
    return deck_w_mm, cway_w_mm


def _resolve_auto_found_strings(R: dict[str, Any]) -> tuple[str, str]:
    raw_af = R.get("autoFound")
    if isinstance(raw_af, dict):
        ap = str(raw_af.get("pier") or raw_af.get("chosen") or raw_af.get("kind") or "").strip().lower()
        aa = str(raw_af.get("abut") or raw_af.get("chosen") or raw_af.get("kind") or "").strip().lower()
        return ap, aa
    if isinstance(raw_af, str):
        s = raw_af.strip().lower()
        return s, s
    return "", ""


# =============================================================================
# 2. PER-SPAN NORMALIZATION & PRIORITY EXTRACTION
# =============================================================================
def _default_depth_mm(
    bt: str,
    span_m: float,
    ds_mm: float,
    is_cont: bool,
    P: dict[str, Any],
) -> float:
    L = max(3.0, float(span_m))
    if bt == "slab":
        return _r50(max(650.0, (L / 18.0) * 1000.0))
    if bt == "boxb":
        box_h_mm = _to_mm(P.get("boxH"), 3000.0, m_threshold=30.0)
        return _r50(max(1800.0, box_h_mm + 2.0 * ds_mm))
    if bt == "tbeam":
        return _r50(max(1350.0, (L / 13.0) * 1000.0))
    if bt == "psci":
        d_g = 2800.0 if 43.0 <= L <= 46.5 else max(1350.0, (L / 15.5) * 1000.0)
        return _r50(d_g + ds_mm)
    if bt == "splate":
        return _r50(max(1250.0, (L / (24.0 if is_cont else 20.0)) * 1000.0 + ds_mm))
    if bt == "sbox":
        return _r50(max(1400.0, (L / (25.0 if is_cont else 21.0)) * 1000.0 + ds_mm))
    if bt in ("box", "extra"):
        return _r50(max(1700.0, (L / (22.0 if is_cont else 17.5)) * 1000.0))
    if bt == "truss":
        is_through = str(P.get("tdeck") or "through").strip().lower() != "deck"
        if is_through:
            return _r50(max(850.0, ds_mm + 630.0))
        return _r50(max(4500.0, L * 120.0))
    # arch / cs / susp
    return _r50(max(1800.0, (L / 32.0) * 1000.0))


def _normalize_single_span(
    idx: int,
    raw_span: dict[str, Any],
    *,
    base_type: str,
    default_len_m: float,
    deck_w_mm: float,
    cway_w_mm: float,
    is_cont: bool,
    P: dict[str, Any],
    R: dict[str, Any],
    G3: dict[str, Any],
    supplement: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sup = supplement if isinstance(supplement, dict) else {}
    g_deck = G3.get("deck") if isinstance(G3.get("deck"), dict) else {}
    g_tb = G3.get("tbeam_girder") if isinstance(G3.get("tbeam_girder"), dict) else {}
    s_res = R.get("S") if isinstance(R.get("S"), dict) else {}

    bt = normalize_bridge_type(
        raw_span.get("type")
        or raw_span.get("bridge_type")
        or sup.get("type")
        or base_type,
        fallback=base_type,
    )
    same_as_base = bt == base_type

    span_m = _to_m(
        raw_span.get("L_c2c_m")
        or raw_span.get("span_m")
        or raw_span.get("len")
        or raw_span.get("L")
        or raw_span.get("L_m")
        or sup.get("len")
        or sup.get("L"),
        default_len_m,
        mm_threshold=250.0,
    )
    span_m = round(max(2.0, span_m), 3)

    # Deck slab thickness (mm)
    ds_raw = (
        raw_span.get("ds_mm")
        or raw_span.get("ds_m")
        or raw_span.get("ds")
        or sup.get("ds")
        or (g_deck.get("slab_thk_m") if same_as_base else None)
        or (P.get("midasDsOv") if same_as_base else None)
        or (s_res.get("ds") if same_as_base else None)
    )
    ds_default = 250.0 if bt in ("splate", "sbox") else (max(300.0, round(span_m * 85.0)) if bt == "boxb" else 220.0)
    ds_mm = _to_mm(ds_raw, ds_default, m_threshold=20.0)
    if bt not in ("slab", "boxb"):
        ds_mm = round(max(180.0, min(600.0, ds_mm)), 1)

    # Total superstructure depth (mm)
    d_raw = (
        raw_span.get("D_tot_mm")
        or raw_span.get("D_total_mm")
        or raw_span.get("D_total_m")
        or raw_span.get("D_m")
        or raw_span.get("Dsup")
        or raw_span.get("D")
        or sup.get("Dsup")
        or sup.get("D")
        or (g_deck.get("D_super_m") if same_as_base else None)
        or (s_res.get("Dsup") or s_res.get("D") if same_as_base else None)
        or (P.get("Dman") if (same_as_base and P.get("dAuto") is False) else None)
    )
    d_default = _default_depth_mm(bt, span_m, ds_mm, is_cont, P)
    d_tot_mm = _to_mm(d_raw, d_default, m_threshold=30.0)
    d_tot_mm = round(max(450.0, min(12000.0, d_tot_mm)), 1)

    if bt == "slab":
        ds_mm = d_tot_mm

    d_girder_raw = raw_span.get("D_girder_mm") or raw_span.get("D_girder_m")
    if d_girder_raw is not None and _f(d_girder_raw, 0.0) > 0.0:
        d_girder_mm = _to_mm(d_girder_raw, max(0.0, d_tot_mm - ds_mm), m_threshold=30.0)
    elif bt in ("slab", "boxb"):
        d_girder_mm = 0.0
    else:
        d_girder_mm = round(max(0.0, d_tot_mm - ds_mm), 1)

    # Girder count, transverse spacing & y-coordinates (mm)
    raw_ys = raw_span.get("girder_y_mm")
    raw_ys_m = raw_span.get("girder_y_m")
    girder_y_mm: list[float] = []
    if isinstance(raw_ys, list) and len(raw_ys) >= 1:
        girder_y_mm = [round(_f(y, 0.0), 1) for y in raw_ys]
    elif isinstance(raw_ys_m, list) and len(raw_ys_m) >= 1:
        girder_y_mm = [round(_f(y, 0.0) * 1000.0, 1) for y in raw_ys_m]

    deck_w_m = deck_w_mm / 1000.0
    if bt in ("slab", "box", "boxb", "cs", "extra", "susp"):
        if len(girder_y_mm) >= 2:
            n_girders = len(girder_y_mm)
            g_sp_mm = round(abs(girder_y_mm[1] - girder_y_mm[0]), 1)
        else:
            n_girders = 1
            g_sp_mm = 0.0
            girder_y_mm = [0.0]
    elif bt in ("truss", "arch"):
        n_girders = 2
        g_sp_raw = raw_span.get("g_sp_mm") or raw_span.get("sp") or raw_span.get("bt") or sup.get("bt")
        g_sp_mm = _to_mm(g_sp_raw, round(cway_w_mm + 1400.0, 1), m_threshold=40.0)
        if not girder_y_mm or len(girder_y_mm) != 2:
            girder_y_mm = [round(-0.5 * g_sp_mm, 1), round(0.5 * g_sp_mm, 1)]
    else:
        # Multi-girder types: tbeam, psci, splate, sbox
        ng_raw = (
            raw_span.get("n_girders")
            or raw_span.get("nG")
            or sup.get("nG")
            or (len(girder_y_mm) if len(girder_y_mm) >= 2 else 0)
            or (g_tb.get("num_girders") if same_as_base else 0)
            or (P.get("midasNgOv") or P.get("nG") or P.get("numGirders") if same_as_base else 0)
            or (s_res.get("nG") if same_as_base else 0)
        )
        ng_parsed = int(round(_f(ng_raw, 0.0)))
        if ng_parsed >= (1 if bt == "sbox" else 2):
            n_girders = ng_parsed
        elif bt == "sbox":
            n_girders = 2 if deck_w_mm <= 13500.0 else 3
        elif bt == "splate":
            n_girders = max(3, int(math.ceil((deck_w_m - 2.0) / 3.6)) + 1)
        elif deck_w_mm <= 9200.0:
            n_girders = 3
        else:
            n_girders = max(4, int(round((deck_w_mm - 2400.0) / 2850.0)) + 1)

        sp_raw = (
            raw_span.get("g_sp_mm")
            or raw_span.get("sp_mm")
            or raw_span.get("sp")
            or sup.get("sp")
            or (g_tb.get("girder_spacing_m") if (same_as_base and int(round(_f(g_tb.get("num_girders"), 0))) == n_girders) else 0)
            or (s_res.get("sp") if (same_as_base and int(round(_f(s_res.get("nG"), 0))) == n_girders) else 0)
        )
        g_sp_mm = _to_mm(sp_raw, 0.0, m_threshold=25.0)
        if g_sp_mm < 800.0 and n_girders > 1:
            if len(girder_y_mm) == n_girders and n_girders >= 2:
                g_sp_mm = round(abs(girder_y_mm[1] - girder_y_mm[0]), 1)
            else:
                cant_mm = 1200.0 if (n_girders == 3 and 8000.0 <= deck_w_mm <= 9200.0) else 950.0
                g_sp_mm = round(max(1200.0, (deck_w_mm - 2.0 * cant_mm) / float(n_girders - 1)), 1)
        elif n_girders <= 1:
            g_sp_mm = 0.0

        if len(girder_y_mm) != n_girders:
            if n_girders <= 1:
                girder_y_mm = [0.0]
            else:
                girder_y_mm = [
                    round(-0.5 * (n_girders - 1) * g_sp_mm + k * g_sp_mm, 1)
                    for k in range(n_girders)
                ]

    # Web thickness bw_mm
    bw_raw = (
        raw_span.get("bw_mm")
        or raw_span.get("bw_m")
        or raw_span.get("bw")
        or sup.get("bw")
        or (g_tb.get("web_bw_m") if same_as_base else None)
        or (s_res.get("bw") if same_as_base else None)
    )
    if bt == "slab":
        bw_default = 0.0
    elif bt == "splate":
        bw_default = 16.0
    elif bt == "sbox":
        bw_default = 18.0
    elif bt == "psci":
        bw_default = 300.0
    elif bt == "tbeam":
        bw_default = 350.0 if span_m <= 16.0 else 400.0
    elif bt in ("box", "boxb"):
        bw_default = 380.0
    else:
        bw_default = 300.0

    bw_val = _f(bw_raw, 0.0)
    if bw_val > 0.0:
        if bt in ("splate", "sbox"):
            bw_mm = round(bw_val * 1000.0 if bw_val < 0.25 else bw_val, 1)
        else:
            bw_mm = round(bw_val * 1000.0 if bw_val < 5.0 else bw_val, 1)
    else:
        bw_mm = bw_default

    return {
        "span_idx": idx,
        "span_no": idx + 1,
        "type": bt,
        "family_label": BRIDGE_FAMILY_LABELS.get(bt, bt.upper()),
        "native_pack_key": NATIVE_PACK_KEY_BY_TYPE.get(bt, "parametric_gfc"),
        "span_m": span_m,
        "D_tot_mm": d_tot_mm,
        "ds_mm": round(ds_mm, 1),
        "D_girder_mm": round(d_girder_mm, 1),
        "n_girders": int(n_girders),
        "g_sp_mm": round(g_sp_mm, 1),
        "girder_y_mm": girder_y_mm,
        "bw_mm": round(bw_mm, 1),
    }


def _infer_n_spans_and_lengths(
    P: dict[str, Any],
    R: dict[str, Any],
    base_type: str,
) -> tuple[int, list[float]]:
    """Infer span count and per-span lengths (m) from `P` & `R` when structured span arrays are absent."""
    # Check explicit `spanType0..N` / `spanLen0..N` indices in P
    indexed_max = -1
    for k, v in P.items():
        if not isinstance(k, str):
            continue
        if (k.startswith("spanType") or k.startswith("spanLen")) and v is not None and v != "":
            suf = k[8:] if k.startswith("spanType") else k[7:]
            if suf.isdigit():
                idx_k = int(suf)
                if k.startswith("spanLen") and _f(v, 0.0) <= 0.0:
                    continue
                indexed_max = max(indexed_max, idx_k)

    raw_p_spans = P.get("spans")
    if isinstance(raw_p_spans, (list, tuple)) and len(raw_p_spans) >= 1 and all(_f(x, 0.0) > 0.0 for x in raw_p_spans):
        lens = [_to_m(x, 20.0, mm_threshold=250.0) for x in raw_p_spans]
        return len(lens), lens

    n_cand = int(round(_f(
        R.get("nS")
        or P.get("nSpans")
        or P.get("n_spans")
        or (raw_p_spans if not isinstance(raw_p_spans, (list, tuple)) else len(raw_p_spans)),
        0.0,
    )))
    if n_cand <= 0 and isinstance(R.get("spanX"), list) and len(R["spanX"]) >= 2:
        n_cand = len(R["spanX"]) - 1
    if n_cand <= 0 and str(P.get("profileMode") or "").strip().lower() == "approach":
        n_cand = 2 * max(0, int(round(_f(P.get("apprSpans"), 0)))) + max(1, int(round(_f(P.get("centerSpans"), 1))))
    if indexed_max >= 0:
        n_cand = max(n_cand, indexed_max + 1)
    n_spans = max(1, n_cand)

    # Try spanLen0..N first
    set_lens = [_f(P.get(f"spanLen{i}"), 0.0) for i in range(n_spans)]
    pos_set = [v for v in set_lens if v > 0.0]
    if pos_set:
        avg_set = sum(pos_set) / float(len(pos_set))
        lens = [round(v if v > 0.0 else avg_set, 3) for v in set_lens]
        return n_spans, lens

    # Try R.spanX
    if isinstance(R.get("spanX"), list) and len(R["spanX"]) == n_spans + 1:
        sx = [_f(x, 0.0) for x in R["spanX"]]
        lens = [round(max(2.0, sx[i + 1] - sx[i]), 3) for i in range(n_spans)]
        return n_spans, lens

    # Approach profile mode
    if str(P.get("profileMode") or "").strip().lower() == "approach":
        a_n = max(0, int(round(_f(P.get("apprSpans"), 0))))
        c_n = max(1, int(round(_f(P.get("centerSpans"), 1))))
        if 2 * a_n + c_n == n_spans:
            a_l = max(5.0, _f(P.get("apprLen"), 25.0))
            c_l = max(5.0, _f(P.get("centerLen"), 40.0))
            return n_spans, ([round(a_l, 3)] * a_n + [round(c_l, 3)] * c_n + [round(a_l, 3)] * a_n)

    tot_def = n_spans * (5.0 if base_type == "boxb" else 25.0)
    tot_m = max(3.0, _f(P.get("total") or P.get("L"), tot_def))
    each_m = round(tot_m / float(n_spans), 3)
    return n_spans, [each_m for _ in range(n_spans)]


def resolve_bridge_span_specs(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Resolve canonical per-span specifications in strict 6-tier priority order.

    Priority:
      1. `geometry_3d.spans` (if present and non-empty)
      2. `app_res.spanDetails` (full Stage-1 packed details)
      3. `app_res.spans` (minimal `[{i, len, type, D}]`)
      4. `app_P["spanSpecs"]` / `app_P["spans_cfg"]`
      5. `app_P["spanType0..N"]` & `app_P["spanLen0..N"]` (when `typeMode == "vary"` or `spanType0` exists)
      6. Uniform fallback `[base_type] * n_spans`
    """
    P = app_P if isinstance(app_P, dict) else {}
    R = app_res if isinstance(app_res, dict) else {}
    G3 = geometry_3d if isinstance(geometry_3d, dict) else {}

    s_res = R.get("S") if isinstance(R.get("S"), dict) else {}
    base_type = normalize_bridge_type(
        G3.get("bridge_type") or P.get("type") or P.get("bridgeType") or s_res.get("type") or "psci",
        fallback="psci",
    )
    deck_w_mm, cway_w_mm = _resolve_deck_widths_mm(P, R, G3)
    is_cont = bool(
        G3["continuous"]
        if "continuous" in G3
        else (R.get("cont") or P.get("cont") or base_type in ("cs", "extra", "susp"))
    )

    g3_spans = [s for s in (G3.get("spans") or []) if isinstance(s, dict)] if isinstance(G3.get("spans"), list) else []
    r_details = [s for s in (R.get("spanDetails") or []) if isinstance(s, dict)] if isinstance(R.get("spanDetails"), list) else []
    r_spans = [s for s in (R.get("spans") or []) if isinstance(s, dict)] if isinstance(R.get("spans"), list) else []
    p_specs_raw = P.get("spanSpecs") if isinstance(P.get("spanSpecs"), list) else P.get("spans_cfg")
    p_specs = [s for s in (p_specs_raw or []) if isinstance(s, dict)] if isinstance(p_specs_raw, list) else []

    raw_list: list[dict[str, Any]] = []
    supp_list: list[dict[str, Any]] = []

    if g3_spans:
        raw_list = g3_spans
        if len(r_details) == len(g3_spans):
            supp_list = r_details
        elif len(r_spans) == len(g3_spans):
            supp_list = r_spans
    elif r_details:
        raw_list = r_details
    elif r_spans:
        raw_list = r_spans
    elif p_specs:
        raw_list = p_specs
    else:
        n_spans, span_lens = _infer_n_spans_and_lengths(P, R, base_type)
        type_mode = str(P.get("typeMode") or "").strip().lower()
        has_span_type_keys = any(
            bool(str(P.get(f"spanType{i}") or "").strip())
            for i in range(max(n_spans, 1))
        )
        use_vary_types = (type_mode == "vary") or has_span_type_keys
        for i in range(n_spans):
            ti = (
                normalize_bridge_type(P.get(f"spanType{i}") or base_type, fallback=base_type)
                if use_vary_types
                else base_type
            )
            raw_list.append({
                "i": i,
                "type": ti,
                "len": span_lens[i],
            })

    # Fallback default span length if an entry omits length
    n_tot = max(1, len(raw_list))
    tot_fb = max(5.0, _f(P.get("total") or P.get("L"), n_tot * 25.0))
    def_len = round(tot_fb / float(n_tot), 3)

    out: list[dict[str, Any]] = []
    x_cursor_m = 0.0
    for idx, raw_sp in enumerate(raw_list):
        supp_i = supp_list[idx] if idx < len(supp_list) else None
        sp_norm = _normalize_single_span(
            idx,
            raw_sp,
            base_type=base_type,
            default_len_m=def_len,
            deck_w_mm=deck_w_mm,
            cway_w_mm=cway_w_mm,
            is_cont=is_cont,
            P=P,
            R=R,
            G3=G3,
            supplement=supp_i,
        )
        x_start = round(x_cursor_m, 3)
        x_end = round(x_cursor_m + sp_norm["span_m"], 3)
        sp_norm["x_start_m"] = x_start
        sp_norm["x_end_m"] = x_end
        sp_norm["x_mid_m"] = round(0.5 * (x_start + x_end), 3)
        x_cursor_m = x_end
        out.append(sp_norm)

    return out


# =============================================================================
# 3. UNIQUE SPAN GROUP PLANNER
# =============================================================================
def resolve_unique_span_groups(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Group identical spans (type, 0.1 m length, n_girders, 50 mm rounded depth) into ordered canonical groups."""
    span_specs = resolve_bridge_span_specs(app_P=app_P, app_res=app_res, geometry_3d=geometry_3d)
    buckets: dict[tuple[str, float, int, int], list[dict[str, Any]]] = {}
    order: list[tuple[str, float, int, int]] = []

    for sp in span_specs:
        key = (
            str(sp["type"]),
            round(float(sp["span_m"]), 1),
            int(sp["n_girders"]),
            int(round(float(sp["D_tot_mm"]) / 50.0) * 50),
        )
        if key not in buckets:
            buckets[key] = []
            order.append(key)
        buckets[key].append(sp)

    groups: list[dict[str, Any]] = []
    for g_idx, key in enumerate(order):
        members = buckets[key]
        rep = members[0]
        bt = str(rep["type"])
        indices = [int(m["span_idx"]) for m in members]
        groups.append({
            "group_id": f"SPAN_GRP_{g_idx + 1}",
            "section_tag": _section_tag_for_group(g_idx),
            "span_indices": indices,
            "span_numbers": [i + 1 for i in indices],
            "span_count": len(indices),
            "span_label": _format_span_label(indices),
            "type": bt,
            "family_label": rep["family_label"],
            "native_pack_key": NATIVE_PACK_KEY_BY_TYPE.get(bt, "parametric_gfc"),
            "is_overhead": bt in OVERHEAD_BRIDGE_TYPES,
            "sample_span_idx": int(rep["span_idx"]),
            "span_m": float(rep["span_m"]),
            "D_tot_mm": float(rep["D_tot_mm"]),
            "ds_mm": float(rep["ds_mm"]),
            "D_girder_mm": float(rep["D_girder_mm"]),
            "n_girders": int(rep["n_girders"]),
            "g_sp_mm": float(rep["g_sp_mm"]),
            "girder_y_mm": list(rep["girder_y_mm"]),
            "bw_mm": float(rep["bw_mm"]),
        })
    return groups


# =============================================================================
# 4. CANONICAL ABUTMENT ENGINE & UNIQUE SUPPORT PROFILES
# =============================================================================
def resolve_abutment_drawing_engine(
    found_abut: Any = "pile",
    abut_type: Any = "wall",
    wing_wall_type: Any = "return_parallel",
) -> str:
    """Resolve canonical abutment GFC drawing engine.

    Returns:
      - `"pile_abutment"` whenever `found_abut` is `"pile"` or `"well"`, OR
        `abut_type` is `"counterfort"` / `"cfort"` / `"spill"`, OR
        `wing_wall_type` is `"splayed_30"` / `"splayed_45"` / `"straight_90"` / `"l_shaped"`.
      - `"psc_abutment"` ONLY for pure open/raft solid wall abutment with parallel/no return wall.
    """
    fk = normalize_found_kind(found_abut, fallback="pile")
    at = normalize_abut_type(abut_type, fallback="wall")
    ww = str(wing_wall_type or "return_parallel").strip().lower()
    if fk in ("pile", "well") or at in ("cfort", "counterfort", "spill") or ww in _NON_PARALLEL_WING_TYPES:
        return "pile_abutment"
    return "psc_abutment"


def _resolve_support_pile_dia_mm(
    ov: dict[str, Any],
    g_fnd: dict[str, Any],
    r_fnd: dict[str, Any],
    P: dict[str, Any],
    *,
    is_abut: bool,
    auto_str: str,
) -> float:
    pfx = "af" if is_abut else "pf"
    p_key = "foundAbut" if is_abut else "foundPier"

    for cand in (ov.get(f"{pfx}D"),):
        d = _to_mm(cand, 0.0, m_threshold=20.0)
        if 600.0 <= d <= 2500.0:
            return round(d, 1)

    d_ov_sel = parse_pile_dia_from_found_key(ov.get(p_key) or ov.get("found"))
    if d_ov_sel >= 600.0:
        return round(d_ov_sel, 1)

    d_p = _to_mm(P.get(f"{pfx}D"), 0.0, m_threshold=20.0)
    if 600.0 <= d_p <= 2500.0:
        return round(d_p, 1)

    raw_sel = P.get(p_key)
    if not raw_sel or str(raw_sel).strip().lower() == "auto":
        raw_sel = P.get("found")
    d_sel = parse_pile_dia_from_found_key(raw_sel)
    if d_sel >= 600.0:
        return round(d_sel, 1)

    for src in (g_fnd.get("Dp"), r_fnd.get("Dp")):
        d = _to_mm(src, 0.0, m_threshold=20.0)
        if 600.0 <= d <= 2500.0:
            return round(d, 1)

    d_auto = parse_pile_dia_from_found_key(auto_str)
    if d_auto >= 600.0:
        return round(d_auto, 1)

    return 1200.0


def resolve_unique_support_profiles(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
    component_shapes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Identify unique pier profiles (`P1..Pn`) and unique abutment profiles (`A1`, `A2`).

    Separates:
      - Standard flat piers vs stepped-seat transition piers (`cap_step_mm > 10`)
      - Per-pier overrides (`P.pierOverrides` / `geometry_3d.piers`) with different
        pier types, foundations, column counts, or pile diameters
      - Per-abutment overrides (`P.abutOverrides` / `geometry_3d.abutments`) with
        different abutment types, foundations, wing wall layouts, or drawing engines.
    """
    P = app_P if isinstance(app_P, dict) else {}
    R = app_res if isinstance(app_res, dict) else {}
    G3 = geometry_3d if isinstance(geometry_3d, dict) else {}
    shapes = _extract_shapes_pure(P, G3, component_shapes)

    span_specs = resolve_bridge_span_specs(app_P=P, app_res=R, geometry_3d=G3)
    n_spans = len(span_specs)
    base_type = normalize_bridge_type(
        G3.get("bridge_type") or P.get("type") or (span_specs[0]["type"] if span_specs else "psci"),
        fallback="psci",
    )
    is_box_culvert = base_type == "boxb" and all(s["type"] == "boxb" for s in span_specs)

    wing_wall_default = str(shapes.get("wing_wall_type") or "return_parallel").strip().lower()
    if is_box_culvert:
        return {
            "is_box_culvert": True,
            "n_piers": 0,
            "n_abutments": 0,
            "piers": [],
            "pier_profiles": [],
            "abutments": [],
            "abutment_profiles": [],
            "abutment_engine": "none",
            "has_stepped_pier": False,
            "has_mixed_piers": False,
            "has_mixed_abutments": False,
            "wing_wall_type": wing_wall_default,
        }

    g_piers = [p for p in (G3.get("piers") or []) if isinstance(p, dict)] if isinstance(G3.get("piers"), list) else []
    g_abuts = [a for a in (G3.get("abutments") or []) if isinstance(a, dict)] if isinstance(G3.get("abutments"), list) else []
    r_piers = [p for p in (R.get("piers") or []) if isinstance(p, dict)] if isinstance(R.get("piers"), list) else []
    r_pier_def = R.get("pier") if isinstance(R.get("pier"), dict) else (r_piers[0] if r_piers else {})
    r_ab_def = R.get("ab") if isinstance(R.get("ab"), dict) else (R.get("abL") if isinstance(R.get("abL"), dict) else {})
    auto_p_str, auto_a_str = _resolve_auto_found_strings(R)

    deck_w_mm, _ = _resolve_deck_widths_mm(P, R, G3)
    deck_w_m = deck_w_mm / 1000.0

    # Base substructure & foundation defaults
    g_p0 = g_piers[0] if g_piers else {}
    g_a0 = g_abuts[0] if g_abuts else {}
    g_p0_f = g_p0.get("foundation") if isinstance(g_p0.get("foundation"), dict) else {}
    g_a0_f = g_a0.get("foundation") if isinstance(g_a0.get("foundation"), dict) else {}
    r_p0_f = r_pier_def.get("fnd") if isinstance(r_pier_def.get("fnd"), dict) else (r_pier_def.get("f") if isinstance(r_pier_def.get("f"), dict) else {})
    r_a0_f = r_ab_def.get("f") if isinstance(r_ab_def.get("f"), dict) else (r_ab_def.get("fnd") if isinstance(r_ab_def.get("fnd"), dict) else {})

    p_exp_pt = P.get("pier") or P.get("pierType") or P.get("pt")
    raw_pt = p_exp_pt if (p_exp_pt and str(p_exp_pt).strip().lower() not in ("", "auto")) else (
        g_p0.get("pier_type") or r_pier_def.get("ptype") or "multi"
    )
    base_pier_type = normalize_pier_type(raw_pt, fallback="multi", bridge_type=base_type)

    p_exp_at = P.get("abutType") or P.get("abut") or P.get("at")
    raw_at = p_exp_at if (p_exp_at and str(p_exp_at).strip().lower() not in ("", "auto")) else (
        g_a0.get("abutment_type") or r_ab_def.get("abutType") or "wall"
    )
    base_abut_type = normalize_abut_type(raw_at, fallback="wall")

    base_f_raw = P.get("found") or P.get("foundType") or P.get("fnd")
    base_found = normalize_found_kind(base_f_raw, fallback="pile")

    fa_raw = P.get("foundAbut") or P.get("af") or P.get("abutFnd")
    if fa_raw and str(fa_raw).strip().lower() != "auto":
        base_found_abut = normalize_found_kind(fa_raw, fallback=base_found)
    else:
        base_found_abut = normalize_found_kind(
            g_a0_f.get("kind") or r_a0_f.get("kind") or auto_a_str or base_f_raw,
            fallback=base_found,
        )

    fp_raw = P.get("foundPier") or P.get("pf") or P.get("pierFnd")
    if fp_raw and str(fp_raw).strip().lower() != "auto":
        base_found_pier = normalize_found_kind(fp_raw, fallback=base_found_abut)
    else:
        base_found_pier = normalize_found_kind(
            g_p0_f.get("kind") or r_p0_f.get("kind") or auto_p_str or base_f_raw,
            fallback=base_found_abut,
        )

    # Bearing / seat defaults for stepped-cap evaluation
    g_brg = G3.get("bearings") if isinstance(G3.get("bearings"), dict) else {}
    brg_h_def = max(0.05, _f(g_brg.get("bearing_h_m"), 0.15))
    ped_h_def = max(0.15, _f(g_brg.get("pedestal_h_m"), 0.30))
    seat_mode_cfg = str(shapes.get("pier_cap_seat_mode") or "auto")
    step_thr_mm_cfg = float(shapes.get("pier_cap_step_threshold_mm", 400.0))

    pier_ovs_all = P.get("pierOverrides") if isinstance(P.get("pierOverrides"), dict) else {}
    abut_ovs_all = P.get("abutOverrides") if isinstance(P.get("abutOverrides"), dict) else {}

    # ---- Per-Pier Resolution (P1 .. P_{n_spans-1})
    n_piers = max(0, n_spans - 1)
    piers_resolved: list[dict[str, Any]] = []
    for p_idx in range(n_piers):
        p_name = f"P{p_idx + 1}"
        gp = g_piers[p_idx] if p_idx < len(g_piers) else {}
        rp = r_piers[p_idx] if p_idx < len(r_piers) else r_pier_def
        pov = pier_ovs_all.get(p_name) if isinstance(pier_ovs_all.get(p_name), dict) else {}

        gp_f = gp.get("foundation") if isinstance(gp.get("foundation"), dict) else {}
        rp_f = rp.get("fnd") if isinstance(rp.get("fnd"), dict) else (rp.get("f") if isinstance(rp.get("f"), dict) else {})

        ov_pt = pov.get("pier") or pov.get("pierType")
        pt_i = normalize_pier_type(
            ov_pt if (ov_pt and str(ov_pt).strip().lower() != "auto") else (gp.get("pier_type") or rp.get("ptype") or base_pier_type),
            fallback=base_pier_type,
            bridge_type=base_type,
        )

        ov_fk = pov.get("foundPier") or pov.get("found")
        if ov_fk and str(ov_fk).strip().lower() != "auto":
            fk_i = normalize_found_kind(ov_fk, fallback=base_found_pier)
        elif gp_f.get("kind"):
            fk_i = normalize_found_kind(gp_f.get("kind"), fallback=base_found_pier)
        elif rp_f.get("kind"):
            fk_i = normalize_found_kind(rp_f.get("kind"), fallback=base_found_pier)
        else:
            fk_i = base_found_pier

        if pt_i == "multi":
            nc_raw = pov.get("pierCols") or gp.get("n_cols") or rp.get("nCol") or P.get("pierCols")
            n_cols_i = max(2, min(6, int(round(_f(nc_raw, max(2, round((deck_w_m - 1.2) / 3.8)))))))
        elif pt_i == "pylon":
            n_cols_i = 2
        else:
            n_cols_i = 1

        pile_dia_mm_i = (
            _resolve_support_pile_dia_mm(pov, gp_f, rp_f, P, is_abut=False, auto_str=auto_p_str)
            if fk_i == "pile"
            else 0.0
        )

        # Resolve stepped-seat transition geometry
        seat_mode_i = str(pov.get("seatMode") or seat_mode_cfg)
        cap_step_mm = 0.0
        step_side = "none"
        is_stepped_cap = False
        is_transition_pier = False
        if gp.get("cap_step_mm") is not None or gp.get("cap_step_m") is not None:
            if gp.get("cap_step_mm") is not None:
                cap_step_mm = max(0.0, round(_f(gp.get("cap_step_mm"), 0.0), 1))
            else:
                cap_step_mm = max(0.0, round(_f(gp.get("cap_step_m"), 0.0) * 1000.0, 1))
            step_side = str(gp.get("step_side") or "none").strip().lower()
            is_stepped_cap = bool(gp.get("is_stepped_cap")) or cap_step_mm > 10.0
            is_transition_pier = bool(gp.get("is_transition_pier")) or is_stepped_cap
        elif gp.get("z_soffit_left_m") is not None and gp.get("z_soffit_right_m") is not None:
            seat = resolve_pier_seat_geometry(
                float(gp["z_soffit_left_m"]),
                float(gp["z_soffit_right_m"]),
                brg_h_left_m=_f(gp.get("brg_h_left_m"), brg_h_def),
                brg_h_right_m=_f(gp.get("brg_h_right_m"), brg_h_def),
                ped_h_min_m=_f(gp.get("ped_h_min_m"), ped_h_def),
                cap_h_low_m=_f(gp.get("cap_h_low_m") or gp.get("cap_h_m"), 1.35),
                seat_mode=seat_mode_i,
                step_threshold_mm=step_thr_mm_cfg,
            )
            cap_step_mm = float(seat["cap_step_mm"])
            step_side = str(seat["step_side"])
            is_stepped_cap = bool(seat["is_stepped_cap"]) or cap_step_mm > 10.0
            is_transition_pier = bool(seat["is_transition_pier"])
        elif p_idx + 1 < len(span_specs):
            sp_l = span_specs[p_idx]
            sp_r = span_specs[p_idx + 1]
            d_l_m = float(sp_l["D_tot_mm"]) / 1000.0
            d_r_m = float(sp_r["D_tot_mm"]) / 1000.0
            seat = resolve_pier_seat_geometry(
                100.0 - d_l_m,
                100.0 - d_r_m,
                brg_h_left_m=brg_h_def,
                brg_h_right_m=brg_h_def,
                ped_h_min_m=ped_h_def,
                cap_h_low_m=1.35,
                seat_mode=seat_mode_i,
                step_threshold_mm=step_thr_mm_cfg,
            )
            cap_step_mm = float(seat["cap_step_mm"])
            step_side = str(seat["step_side"])
            is_stepped_cap = bool(seat["is_stepped_cap"]) or cap_step_mm > 10.0
            is_transition_pier = bool(seat["is_transition_pier"])

        if cap_step_mm <= 10.0:
            is_stepped_cap = False
            cap_step_mm = 0.0
            step_side = "none"

        piers_resolved.append({
            "name": p_name,
            "pier_index": p_idx + 1,
            "pier_type": pt_i,
            "found_kind": fk_i,
            "n_cols": n_cols_i,
            "pile_dia_mm": pile_dia_mm_i,
            "is_stepped_cap": is_stepped_cap,
            "is_transition_pier": is_transition_pier,
            "cap_step_mm": round(cap_step_mm, 1),
            "step_side": step_side,
            "left_span_idx": p_idx,
            "right_span_idx": p_idx + 1,
            "has_override": bool(pov),
        })

    # Group unique pier profiles (preserving first-seen order)
    pier_buckets: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    pier_order: list[tuple[Any, ...]] = []
    for pr in piers_resolved:
        p_key_t = (
            pr["pier_type"],
            pr["found_kind"],
            bool(pr["is_stepped_cap"]),
            int(round(pr["cap_step_mm"] / 50.0) * 50) if pr["is_stepped_cap"] else 0,
            int(pr["n_cols"]),
            int(round(pr["pile_dia_mm"] / 50.0) * 50) if pr["found_kind"] == "pile" else 0,
        )
        if p_key_t not in pier_buckets:
            pier_buckets[p_key_t] = []
            pier_order.append(p_key_t)
        pier_buckets[p_key_t].append(pr)

    pier_profiles: list[dict[str, Any]] = []
    for idx_pp, key_t in enumerate(pier_order):
        members = pier_buckets[key_t]
        rep = members[0]
        p_names = [m["name"] for m in members]
        step_sides = {m["name"]: m["step_side"] for m in members}
        distinct_sides = {s for s in step_sides.values() if s in ("left", "right")}
        mirror_sym = bool(rep["is_stepped_cap"] and len(distinct_sides) > 1)
        role_tag = (
            f"Stepped Transition, Δ={int(round(rep['cap_step_mm']))} mm"
            + (" — Mirror" if mirror_sym else "")
            if rep["is_stepped_cap"]
            else "Standard"
        )
        lbl = f"{_format_named_list('Pier', 'Piers', p_names)} ({rep['pier_type'].upper()} / {rep['found_kind'].upper()}, {role_tag})"
        pier_profiles.append({
            "profile_id": f"PIER_PRF_{idx_pp + 1}",
            "pier_names": p_names,
            "pier_count": len(p_names),
            "label": lbl,
            "pier_type": rep["pier_type"],
            "found_kind": rep["found_kind"],
            "n_cols": rep["n_cols"],
            "pile_dia_mm": rep["pile_dia_mm"],
            "is_stepped_cap": rep["is_stepped_cap"],
            "cap_step_mm": rep["cap_step_mm"],
            "step_side": rep["step_side"],
            "step_sides": step_sides,
            "mirror_symmetric": mirror_sym,
            "sample_pier_name": rep["name"],
            "native_pack_key": "pile_pier",
        })

    # ---- Per-Abutment Resolution (A1 & A2)
    abutments_resolved: list[dict[str, Any]] = []
    for ab_idx, ab_name in enumerate(("A1", "A2")):
        ga = g_abuts[ab_idx] if ab_idx < len(g_abuts) else {}
        ra = (R.get("abL") if ab_idx == 0 else R.get("abR"))
        if not isinstance(ra, dict):
            ra = r_ab_def
        aov = abut_ovs_all.get(ab_name) if isinstance(abut_ovs_all.get(ab_name), dict) else {}

        ga_f = ga.get("foundation") if isinstance(ga.get("foundation"), dict) else {}
        ra_f = ra.get("f") if isinstance(ra.get("f"), dict) else (ra.get("fnd") if isinstance(ra.get("fnd"), dict) else {})

        ov_at = aov.get("abutType") or aov.get("abut")
        at_i = normalize_abut_type(
            ov_at if (ov_at and str(ov_at).strip().lower() != "auto") else (ga.get("abutment_type") or ra.get("abutType") or base_abut_type),
            fallback=base_abut_type,
        )

        ov_fk = aov.get("foundAbut") or aov.get("found")
        if ov_fk and str(ov_fk).strip().lower() != "auto":
            fk_i = normalize_found_kind(ov_fk, fallback=base_found_abut)
        elif ga_f.get("kind"):
            fk_i = normalize_found_kind(ga_f.get("kind"), fallback=base_found_abut)
        elif ra_f.get("kind"):
            fk_i = normalize_found_kind(ra_f.get("kind"), fallback=base_found_abut)
        else:
            fk_i = base_found_abut

        ww_i = str(
            aov.get("wing_wall_type")
            or ga.get("wing_wall_type")
            or wing_wall_default
        ).strip().lower()

        pile_dia_mm_i = (
            _resolve_support_pile_dia_mm(aov, ga_f, ra_f, P, is_abut=True, auto_str=auto_a_str)
            if fk_i == "pile"
            else 0.0
        )
        stem_thk_mm_i = _to_mm(
            aov.get("abT") or aov.get("abutT") or ga.get("stem_thk_m") or ra.get("ts") or P.get("abT") or P.get("abutT"),
            950.0,
            m_threshold=10.0,
        )
        engine_i = resolve_abutment_drawing_engine(fk_i, at_i, ww_i)

        abutments_resolved.append({
            "name": ab_name,
            "abut_index": ab_idx + 1,
            "abut_type": at_i,
            "found_kind": fk_i,
            "wing_wall_type": ww_i,
            "pile_dia_mm": pile_dia_mm_i,
            "stem_thk_mm": round(stem_thk_mm_i, 1),
            "engine": engine_i,
            "adjacent_span_idx": 0 if ab_idx == 0 else (n_spans - 1),
            "has_override": bool(aov),
        })

    # Group unique abutment profiles
    abut_buckets: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    abut_order: list[tuple[Any, ...]] = []
    for ab in abutments_resolved:
        a_key_t = (
            ab["abut_type"],
            ab["found_kind"],
            ab["wing_wall_type"],
            ab["engine"],
            int(round(ab["pile_dia_mm"] / 50.0) * 50) if ab["found_kind"] == "pile" else 0,
            int(round(ab["stem_thk_mm"] / 50.0) * 50),
        )
        if a_key_t not in abut_buckets:
            abut_buckets[a_key_t] = []
            abut_order.append(a_key_t)
        abut_buckets[a_key_t].append(ab)

    abutment_profiles: list[dict[str, Any]] = []
    for idx_ap, key_t in enumerate(abut_order):
        members = abut_buckets[key_t]
        rep = members[0]
        a_names = [m["name"] for m in members]
        lbl = f"{_format_named_list('Abutment', 'Abutments', a_names)} ({rep['abut_type'].upper()} / {rep['found_kind'].upper()})"
        abutment_profiles.append({
            "profile_id": f"ABUT_PRF_{idx_ap + 1}",
            "abut_names": a_names,
            "abut_count": len(a_names),
            "label": lbl,
            "abut_type": rep["abut_type"],
            "found_kind": rep["found_kind"],
            "wing_wall_type": rep["wing_wall_type"],
            "pile_dia_mm": rep["pile_dia_mm"],
            "stem_thk_mm": rep["stem_thk_mm"],
            "engine": rep["engine"],
            "native_pack_key": rep["engine"],
            "sample_abut_name": rep["name"],
        })

    overall_abut_engine = (
        "pile_abutment"
        if any(ap["engine"] == "pile_abutment" for ap in abutment_profiles)
        else "psc_abutment"
    )

    return {
        "is_box_culvert": False,
        "n_piers": n_piers,
        "n_abutments": len(abutments_resolved),
        "piers": piers_resolved,
        "pier_profiles": pier_profiles,
        "abutments": abutments_resolved,
        "abutment_profiles": abutment_profiles,
        "abutment_engine": overall_abut_engine,
        "has_stepped_pier": any(pr["is_stepped_cap"] for pr in piers_resolved),
        "has_mixed_piers": len(pier_profiles) > 1,
        "has_mixed_abutments": len(abutment_profiles) > 1,
        "wing_wall_type": wing_wall_default,
    }


# =============================================================================
# 5. COMPLETE DETERMINISTIC BRIDGE DRAWING MANIFEST
# =============================================================================
def _sub_packs_for_superstructure(bt: str, native_pack_key: str) -> list[str]:
    if native_pack_key == "psci_girder":
        return ["psci_girder", "cross_girder", "solid_slab"]
    if native_pack_key == "tbeam_3g":
        return ["tbeam_3g"]
    if native_pack_key == "composite_steel_girder":
        return ["composite_steel_girder"]
    return [f"parametric_{bt}"]


def build_bridge_drawing_manifest(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    geometry_3d: dict[str, Any] | None = None,
    component_shapes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the complete, deterministic drawing manifest for ANY bridge configuration."""
    P = app_P if isinstance(app_P, dict) else {}
    R = app_res if isinstance(app_res, dict) else {}
    G3 = geometry_3d if isinstance(geometry_3d, dict) else {}

    span_specs = resolve_bridge_span_specs(app_P=P, app_res=R, geometry_3d=G3)
    span_groups = resolve_unique_span_groups(app_P=P, app_res=R, geometry_3d=G3)
    support_profiles = resolve_unique_support_profiles(
        app_P=P,
        app_res=R,
        geometry_3d=G3,
        component_shapes=component_shapes,
    )

    is_mixed_superstructure = len(span_groups) > 1
    has_overhead_superstructure = any(g["type"] in OVERHEAD_BRIDGE_TYPES for g in span_groups)
    is_box_culvert = bool(support_profiles.get("is_box_culvert"))
    total_length_m = round(sum(float(s["span_m"]) for s in span_specs), 3)

    # GAD sheet plan: SH-01 + SH-02 (+ SH-02B when >= 3 distinct superstructure cross-sections exist)
    gad_sheets = ["SH-01", "SH-02"]
    if len(span_groups) >= 3:
        gad_sheets.append("SH-02B")

    gad_section_assignments = [
        {
            "group_id": g["group_id"],
            "section_tag": g["section_tag"],
            "sheet": "SH-02" if idx < 2 else "SH-02B",
            "span_label": g["span_label"],
            "type": g["type"],
            "family_label": g["family_label"],
        }
        for idx, g in enumerate(span_groups)
    ]

    # 3D -> 2D projected cross-section slices: exactly ONE slice per unique span group!
    projected_3d_2d_slices: list[dict[str, Any]] = []
    for g in span_groups:
        s_idx = int(g["sample_span_idx"])
        sp = span_specs[s_idx]
        x_mid_m = float(sp["x_mid_m"])
        x_frac = round(x_mid_m / max(1e-6, total_length_m), 4)
        projected_3d_2d_slices.append({
            "span_idx": s_idx,
            "span_no": s_idx + 1,
            "group_id": g["group_id"],
            "section_tag": g["section_tag"],
            "x_m": x_mid_m,
            "x_frac": x_frac,
            "x_frac_or_m": x_frac,
            "label": f"SECTION {g['section_tag']} — {g['span_label']} ({g['family_label']}, L={g['span_m']:.1f} m)",
            "type": g["type"],
            "family_label": g["family_label"],
        })

    # Ordered component GFC packs:
    #   1. Every unique span group (superstructure)
    #   2. Every unique pier profile
    #   3. Every unique abutment profile
    #   4. Bearings & Expansion Joints (non-boxb)
    #   5. Master IS:2502 BBS & BOQ Summary
    component_packs: list[dict[str, Any]] = []

    for g in span_groups:
        bt = str(g["type"])
        npk = str(g["native_pack_key"])
        component_packs.append({
            "pack_id": f"SUPER_{g['group_id']}",
            "category": "superstructure",
            "pack_key": npk,
            "sub_packs": _sub_packs_for_superstructure(bt, npk),
            "bridge_type": bt,
            "group_id": g["group_id"],
            "section_tag": g["section_tag"],
            "span_indices": list(g["span_indices"]),
            "sample_span_idx": int(g["sample_span_idx"]),
            "span_label": g["span_label"],
            "span_m": float(g["span_m"]),
            "label": f"{g['family_label']} Superstructure ({g['span_label']}, L={g['span_m']:.1f} m)",
        })

    for pp in support_profiles.get("pier_profiles", []):
        component_packs.append({
            "pack_id": f"SUB_{pp['profile_id']}",
            "category": "pier",
            "pack_key": str(pp["native_pack_key"]),
            "profile_id": pp["profile_id"],
            "support_names": list(pp["pier_names"]),
            "sample_support_name": pp["sample_pier_name"],
            "pier_type": pp["pier_type"],
            "found_kind": pp["found_kind"],
            "is_stepped_cap": bool(pp["is_stepped_cap"]),
            "cap_step_mm": float(pp["cap_step_mm"]),
            "label": pp["label"],
        })

    for ap in support_profiles.get("abutment_profiles", []):
        component_packs.append({
            "pack_id": f"SUB_{ap['profile_id']}",
            "category": "abutment",
            "pack_key": str(ap["engine"]),
            "profile_id": ap["profile_id"],
            "support_names": list(ap["abut_names"]),
            "sample_support_name": ap["sample_abut_name"],
            "abut_type": ap["abut_type"],
            "found_kind": ap["found_kind"],
            "wing_wall_type": ap["wing_wall_type"],
            "label": ap["label"],
        })

    if not is_box_culvert:
        raw_brg = str(P.get("brgType") or "").strip().lower()
        need_elast = False
        need_pot_sph = False
        for g in span_groups:
            if raw_brg == "elastomeric":
                need_elast = True
            elif raw_brg in ("pot_ptfe", "spherical"):
                need_pot_sph = True
            elif float(g["span_m"]) >= 22.0 or g["type"] in ("psci", "box", "splate", "sbox", "truss", "arch", "cs", "extra", "susp"):
                need_pot_sph = True
            else:
                need_elast = True

        if need_elast and not need_pot_sph:
            brg_pack_key = "elastomeric_bearing"
            brg_sub = ["elastomeric_bearing"]
        elif need_elast and need_pot_sph:
            brg_pack_key = "psc_gad_bearings"
            brg_sub = ["elastomeric_bearing", "psc_gad_bearings"]
        else:
            brg_pack_key = "psc_gad_bearings"
            brg_sub = ["psc_gad_bearings"]

        component_packs.append({
            "pack_id": "BRG_EJ_PACK",
            "category": "bearings_joints",
            "pack_key": brg_pack_key,
            "sub_packs": brg_sub,
            "label": "Bearings, Pedestals & Expansion Joints",
        })

    component_packs.append({
        "pack_id": "MASTER_BBS_SUMMARY",
        "category": "master_bbs",
        "pack_key": "master_bbs",
        "label": "Master IS:2502 Bar Bending Schedule & Quantity Summary",
    })

    return {
        "is_mixed_superstructure": is_mixed_superstructure,
        "has_overhead_superstructure": has_overhead_superstructure,
        "is_box_culvert": is_box_culvert,
        "n_spans": len(span_specs),
        "total_length_m": total_length_m,
        "span_specs": span_specs,
        "span_groups": span_groups,
        "support_profiles": support_profiles,
        "gad_sheets": gad_sheets,
        "gad_section_assignments": gad_section_assignments,
        "projected_3d_2d_slices": projected_3d_2d_slices,
        "component_packs": component_packs,
    }
