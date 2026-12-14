"""Shared Civil NX v9.7.5 Open REST API primitives, Stage-1 normalization, and post-processing."""

from __future__ import annotations

import base64
import math
import re
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.midas_connector import MidasConnector, MidasConnectorError  # noqa: E402
from app.bridge_schema import Stage1Payload, Stage2Options  # noqa: E402
from app.component_shape_settings import (  # noqa: E402
    normalize_component_shape_settings,
    resolve_pier_seat_geometry,
)
from app.survey_intake import (  # noqa: E402
    extract_scour_trace,
    irc78_manual_scour,
    irc78_well_grip_req,
    is_rock_soil,
)

# Serialize access to the single desktop Civil NX process
CIVIL_NX_LOCK = threading.Lock()

SOIL_SBC_DEFAULT = {"rock": 800.0, "dense": 400.0, "medium": 220.0, "soft": 90.0}
SOIL_SUBGRADE_KS = {"rock": 60000.0, "dense": 30000.0, "medium": 16000.0, "soft": 7000.0}  # kN/m^3
# Aligned 1:1 with Stage-1 `SOIL` table (`assets/Design Line Smart Bridge.html` L186-190)
SOIL_STAGE1_PARAMS: dict[str, dict[str, float]] = {
    "rock": {"sbc": 800.0, "fs": 250.0, "qb": 3500.0, "phi": 40.0, "c": 200.0, "gam": 24.0},
    "dense": {"sbc": 400.0, "fs": 60.0, "qb": 3000.0, "phi": 36.0, "c": 0.0, "gam": 19.5},
    "medium": {"sbc": 220.0, "fs": 40.0, "qb": 1500.0, "phi": 24.0, "c": 20.0, "gam": 18.0},
    "soft": {"sbc": 90.0, "fs": 20.0, "qb": 400.0, "phi": 0.0, "c": 25.0, "gam": 16.0},
}


def normalize_abutment_kind(raw: Any) -> str:
    """Normalize Stage-1 abutment type so both 'cfort' and 'counterfort' map cleanly to 'cfort'."""
    s = str(raw or "wall").strip().lower()
    if "cfort" in s or "counterfort" in s or "counter" in s:
        return "cfort"
    if "spill" in s:
        return "spill"
    return "wall"


def grid_tributary_widths(coords: list[float]) -> list[float]:
    """Compute exact 1D trapezoidal tributary widths for sorted (possibly non-uniform) grid coordinates."""
    n = len(coords)
    if n == 0:
        return []
    if n == 1:
        return [1.0]
    widths: list[float] = []
    for idx in range(n):
        left = 0.5 * (coords[idx] - coords[idx - 1]) if idx > 0 else 0.0
        right = 0.5 * (coords[idx + 1] - coords[idx]) if idx < n - 1 else 0.0
        widths.append(max(0.0, left + right))
    return widths


def soil_scaled_params(soil_key: str, sbc_kpa: float | None = None) -> dict[str, float]:
    """Return Stage-1 aligned geotechnical parameters scaled proportionally when custom SBC is provided."""
    sk = (soil_key or "medium").strip().lower()
    base = dict(SOIL_STAGE1_PARAMS.get(sk, SOIL_STAGE1_PARAMS["medium"]))
    ks_base = float(SOIL_SUBGRADE_KS.get(sk, 16000.0))
    k_sbc = 1.0
    if sbc_kpa is not None and float(sbc_kpa) > 0.0:
        k_sbc = max(0.30, min(2.50, float(sbc_kpa) / max(1.0, base["sbc"])))
        base["sbc"] = float(sbc_kpa)
        base["fs"] = round(base["fs"] * k_sbc, 2)
        base["qb"] = round(base["qb"] * k_sbc, 1)
    base["ks"] = round(ks_base * k_sbc, 1)
    return base


def irc78_safe_pile_cap_kn(
    d_pile: float,
    l_embed_below_msl: float,
    soil_key: str,
    stage1_cap_kn: float = 0.0,
    *,
    sbc_kpa: float | None = None,
    stage1_cap_is_explicit: bool = False,
) -> float:
    """IRC:78 Cl. 709.3 / IS:2911 Part 1/Sec 2 Safe Axial Pile Capacity (FS=2.5) strictly below Scour MSL.

    Aligned with Stage-1 `SOIL` (`fs`, `qb`) and `sbc_kpa`; uses real embedment below `z_msl`
    (zero capacity when scoured out) and NEVER inflates capacity via `max(q_calc, generic_fallback)`.
    """
    le = max(0.0, float(l_embed_below_msl))
    if le <= 0.05 or d_pile <= 0.1:
        return 0.0
    sp = soil_scaled_params(soil_key, sbc_kpa)
    q_skin = math.pi * d_pile * le * sp["fs"]
    # End-bearing requires >= 1.5*D penetration below scour to mobilize full base resistance
    end_mob = min(1.0, le / max(0.5, 1.5 * d_pile))
    q_end = (math.pi * (d_pile ** 2) / 4.0) * sp["qb"] * end_mob
    q_calc = round((q_skin + q_end) / 2.5, 0)
    if stage1_cap_is_explicit and float(stage1_cap_kn or 0.0) > 10.0:
        # Respect an explicit Stage-1 Qa without allowing stale/unphysical inflation above physics
        return round(min(q_calc, float(stage1_cap_kn)), 0)
    return q_calc


def irc78_pile_uplift_cap_kn(
    d_pile: float,
    l_embed_below_msl: float,
    l_total_m: float,
    soil_key: str,
    *,
    sbc_kpa: float | None = None,
    is_river: bool = True,
) -> float:
    """IS:2911 Part 1/Sec 2 / IRC:78 Safe Tension (Uplift) Capacity below Scour MSL (FS=2.5, 0.70 skin factor)."""
    le = max(0.0, float(l_embed_below_msl))
    if le <= 0.05 or d_pile <= 0.1:
        return 0.0
    sp = soil_scaled_params(soil_key, sbc_kpa)
    q_skin = math.pi * d_pile * le * sp["fs"]
    area_p = math.pi * (d_pile ** 2) / 4.0
    gam_conc_eff = (25.0 - 9.81) if is_river else 25.0
    w_pile_eff = area_p * max(le, float(l_total_m)) * gam_conc_eff
    return round((0.70 * q_skin) / 2.5 + 0.85 * w_pile_eff, 0)


def slugify(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", text.strip()).strip("_")
    return s[:48] or "Bridge_Project"


@dataclass
class BridgeSpec:
    bridge_type: str  # splate, sbox, psci, box, tbeam, slab, boxb, truss, cs, extra, susp, arch
    project_name: str
    slug: str
    spans: int
    span_lengths_m: list[float]
    L_eff_m: float
    L_exp_m: float
    L_steel_m: float
    continuous: bool
    deck_width_m: float
    cw_width_m: float
    lanes: int
    footpath: int
    ds_m: float
    wc_m: float
    D_total_m: float
    fckG: float
    fckD: float
    fckS: float
    fy_mpa: float
    soil_key: str
    sbc_kpa: float
    zone: int
    imp: float
    river: bool
    scour_m: float
    H_m: float
    # Superstructure member specifics
    nG: int = 3
    girder_spacing_m: float = 2.80
    D_girder_m: float = 1.70
    hw_m: float = 1.668
    tw_m: float = 0.016
    bft_m: float = 0.400
    tft_m: float = 0.016
    bfb_m: float = 0.400
    tfb_m: float = 0.016
    xg_H_m: float = 1.400
    xg_B_m: float = 0.300
    xg_tf_m: float = 0.016
    xg_tw_m: float = 0.012
    n_panels: int = 16
    bw_m: float = 0.400
    n_cables: int = 3
    strands_per_cable: int = 12
    # Box girder / Box culvert specifics
    cells: int = 2
    cell_width_m: float = 4.0
    cell_height_m: float = 3.0
    ts_m: float = 0.45
    tw_box_m: float = 0.45
    tb_m: float = 0.45
    cover_m: float = 0.60
    # Truss specifics
    truss_sub: str = "warren"
    truss_deck: str = "through"
    truss_h_m: float = 7.5
    truss_bt_m: float = 8.9
    chord_b_m: float = 0.0
    chord_tp_m: float = 0.0
    eigv_modes: int = 42
    # Bearings / Substructure
    brg_h_m: float = 0.150
    ped_h_m: float = 0.400
    sole_t_m: float = 0.030
    exact_baramullah: bool = False
    # v4.0 Site, Hydraulics, Borehole, Skew & MIDAS Smart Defaults (all default-initialized for backward compat)
    skew_deg: float = 0.0
    live_load_class: str = "std"
    abutment_type: str = "wall"
    found_pier: str = "auto"
    found_abut: str = "auto"
    bearing_type: str = "auto"
    exposure: str = "moderate"
    rebar_grade: str = "Fe500D"
    steel_grade: str = "E350"
    wind_vb_mps: float = 39.0
    gwt_depth_m: float | None = None
    curve_radius_m: float = 0.0
    superelev_pct: float = 2.5
    thermal_delta_t_c: float = 20.0
    restraint_scheme: str = "auto"
    approach_slab: bool = True
    int_diaph_count: int = 0
    design_speed_kmh: float = 80.0
    support_levels: list[dict[str, Any]] = field(default_factory=list)
    hydraulics: dict[str, Any] = field(default_factory=dict)
    borehole_layers: list[dict[str, Any]] = field(default_factory=list)
    # v4.5 Full-3D Substructure & Foundation Parameters (populated from Stage-1 res & geometry_3d)
    pier_type: str = "multi"
    pier_col_dia_m: float = 1.20
    pier_n_cols: int = 2
    pier_wall_t_m: float = 1.10
    pier_cap_w_m: float = 2.10
    pier_cap_d_m: float = 1.25
    pier_fnd_kind: str = "pile"
    pier_pile_dia_m: float = 1.20
    pier_pile_n_long: int = 2
    pier_pile_n_trans: int = 2
    pier_pile_len_m: float = 15.0
    pier_cap_thk_m: float = 1.50
    pier_pile_cap_kn: float = 1100.0
    pier_pile_cap_from_stage1: bool = False
    pier_well_d_m: float = 6.0
    pier_well_t_m: float = 0.85
    pier_n_wells: int = 1
    pier_well_len_m: float = 15.0
    abut_stem_t_m: float = 0.95
    abut_fnd_kind: str = "pile"
    abut_pile_dia_m: float = 1.20
    abut_pile_n_long: int = 2
    abut_pile_n_trans: int = 3
    abut_pile_len_m: float = 12.0
    abut_cap_thk_m: float = 1.20
    abut_pile_cap_kn: float = 950.0
    abut_pile_cap_from_stage1: bool = False
    abut_well_d_m: float = 5.5
    abut_well_t_m: float = 0.80
    abut_n_wells: int = 1
    abut_well_len_m: float = 12.0
    abut_foot_b_m: float = 0.0
    abut_foot_l_m: float = 0.0
    pier_foot_b_m: float = 0.0
    pier_foot_l_m: float = 0.0
    # v6.91.0 (K-249 / K-250): Per-Span Specs, Transition / Stepped-Seat Pier Specs & IRC:78 Pile Code Params
    span_specs: list[dict[str, Any]] = field(default_factory=list)
    pier_seat_specs: list[dict[str, Any]] = field(default_factory=list)
    pile_edge_overhang_mm: float = 150.0
    pile_spacing_factor: float = 3.0
    pier_pile_pitch_m: float = 0.0
    abut_pile_pitch_m: float = 0.0
    pier_pile_ovh_mm: float = 0.0
    abut_pile_ovh_mm: float = 0.0
    geometry_3d: dict[str, Any] = field(default_factory=dict)
    # Stage-1 concept baseline for BOQ comparison
    stage1_steel_mt: float = 0.0
    stage1_conc_m3: float = 0.0
    stage1_rebar_mt: float = 0.0
    stage1_strand_mt: float = 0.0
    stage1_cost_inr: float = 0.0
    stage1_raw: dict[str, Any] = field(default_factory=dict)
    fci_ratio: float = 0.80

    def copy(self) -> "BridgeSpec":
        import copy
        return copy.deepcopy(self)


def _num(val: Any, default: float) -> float:
    try:
        if val is None or val == "":
            return default
        f = float(val)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def parse_stage1_to_spec(payload: Stage1Payload) -> BridgeSpec:
    """Normalize SETU, PSC_APP, or preset JSON cleanly into a BridgeSpec."""
    ov = dict(payload.overrides or {})

    # Handle detailed PSC tab payload cleanly
    if payload.source == "psc_detailed" and payload.psc_state:
        ps = payload.psc_state.get("P", payload.psc_state)
        spans_arr = ps.get("spans") or [{"L_ej": 40.0, "L_brg": 38.8, "girderLen": 39.96}]
        span_lens = [_num(sp.get("L_brg"), 38.8) for sp in spans_arr]
        nG = int(_num(ps.get("nGirder"), 4))
        sp = _num(ps.get("spacing"), 2.25)
        deck_w = _num(ps.get("overall"), 10.5)
        cw_w = max(4.25, deck_w - 1.0)
        ds = _num(ps.get("tDeck"), 0.22)
        wc = _num(ps.get("wc"), 0.065)
        D_g = _num((ps.get("girder") or {}).get("D"), 1.95)
        fckG = _num(ps.get("gradeP"), 45.0)
        fckD = _num(ps.get("gradeD"), 35.0)
        pname = payload.project_name or "PSC Detailed I-Girder Bridge"
        return BridgeSpec(
            bridge_type="psci",
            project_name=pname,
            slug=slugify(pname),
            spans=len(span_lens),
            span_lengths_m=span_lens,
            L_eff_m=span_lens[0],
            L_exp_m=_num(spans_arr[0].get("L_ej"), span_lens[0] + 1.2),
            L_steel_m=span_lens[0] + 1.0,
            continuous=False,
            deck_width_m=deck_w,
            cw_width_m=cw_w,
            lanes=2 if cw_w < 9.5 else 3,
            footpath=0,
            ds_m=ds,
            wc_m=wc,
            D_total_m=D_g + ds,
            fckG=fckG,
            fckD=fckD,
            fckS=35.0,
            fy_mpa=350.0,
            soil_key="dense",
            sbc_kpa=400.0,
            zone=4,
            imp=1.2,
            river=True,
            scour_m=3.5,
            H_m=8.0,
            nG=nG,
            girder_spacing_m=sp,
            D_girder_m=D_g,
            bw_m=0.30,
            n_cables=int(_num(ov.get("n_cables_per_girder"), 4)),
            strands_per_cable=int(_num(ov.get("strands_per_cable"), 12)),
            n_panels=12,
            stage1_raw={"source": "psc_detailed", "P": ps},
        )

    P = dict(payload.P or {})
    res = dict(payload.res or {})
    S = dict(res.get("S") or {})
    totals = dict(res.get("totals") or {})

    valid_btypes = {"splate", "sbox", "psci", "box", "tbeam", "slab", "boxb", "truss", "cs", "extra", "susp", "arch"}
    raw_btype = str(P.get("type") or S.get("type") or "").strip().lower()
    if not raw_btype:
        btype = "splate"
    elif raw_btype in valid_btypes:
        btype = raw_btype
    else:
        raise ValueError(f"Unknown Stage-1 bridge type {raw_btype!r}; expected one of {sorted(valid_btypes)}")

    is_steel_super = btype in ("splate", "sbox", "truss", "arch")
    lanes = int(_num(P.get("lanes"), 2))
    foot = int(_num(P.get("foot"), 0))
    wc_by_lanes = {1: 4.25, 2: 7.5, 3: 11.0, 4: 14.5}
    cw_w = _num(ov.get("cw_width_m"), _num(P.get("wcOv"), 0.0) or _num(P.get("Wc"), wc_by_lanes.get(lanes, 7.5)))
    foot_w = _num(P.get("footWOv"), 0.0) or 1.5
    deck_w = _num(ov.get("deck_width_m"), _num(P.get("W"), cw_w + 1.0 + foot * foot_w))

    spans_cnt = max(1, int(_num(P.get("spans"), 1)))
    total_len = _num(P.get("total"), 24.8 * spans_cnt)
    cont = bool(P.get("cont", False)) and spans_cnt > 1 and btype not in ("truss", "boxb")
    res_matches_p = (not S.get("type")) or (str(S.get("type")).strip().lower() == btype)
    span_len_single = _num(ov.get("L_eff_m"), _num(res.get("Ls"), total_len / spans_cnt) if res_matches_p else (total_len / spans_cnt))
    span_lens = [round(span_len_single, 4) for _ in range(spans_cnt)]
    raw_span_x = res.get("spanX") if res_matches_p else None
    if (
        not ov.get("L_eff_m")
        and btype not in ("boxb", "cs", "extra", "susp", "arch")
        and isinstance(raw_span_x, list)
        and len(raw_span_x) >= 2
    ):
        sx_vals = [_num(v, -1.0) for v in raw_span_x]
        diffs = [round(sx_vals[i + 1] - sx_vals[i], 4) for i in range(len(sx_vals) - 1)]
        sx_total = sx_vals[-1] - sx_vals[0]
        # Only use res.spanX when it matches active P.total & P.spans (prevents stale res.spanX from overriding live P.total!)
        if diffs and all(d > 1.0 for d in diffs) and (len(diffs) == spans_cnt or bool(P.get("spanAuto"))) and abs(sx_total - total_len) <= max(2.0, 0.08 * total_len):
            span_lens = diffs
            spans_cnt = len(diffs)
            span_len_single = max(diffs)
            cont = bool(P.get("cont", False)) and spans_cnt > 1 and btype not in ("truss", "boxb")
    if btype in ("cs", "extra", "susp"):
        main_l = _num(P.get("main"), 0.0) or _num(P.get("L"), 0.0) or _num(P.get("span"), 0.0) or 200.0
        side_r = _num(P.get("sideR"), 0.42)
        side_l = round(main_l * side_r, 2)
        span_lens = [side_l, main_l, side_l]
        spans_cnt = 3
        span_len_single = main_l
        cont = True

    soil_eff = dict(res.get("soilEff") or {})
    if str(P.get("groundMode") or "").lower() == "borehole" and soil_eff.get("key"):
        soil_key = str(soil_eff.get("key")).lower()
    else:
        soil_key = str(P.get("soil") or "medium").lower()
    sbc_kpa = _num(P.get("sbcOv"), 0.0) or _num(P.get("sbc"), 0.0) or _num(soil_eff.get("sbc"), 0.0) or SOIL_SBC_DEFAULT.get(soil_key, 220.0)
    zone = int(_num(P.get("zone"), 4))
    imp = _num(P.get("imp"), 1.2)
    fckG = _num(P.get("fckG"), 35.0)
    fckD = _num(P.get("fckD"), 35.0)
    fckS = _num(P.get("fckS"), 35.0)
    fci_ratio = max(0.65, min(0.98, _num(P.get("fciRatio"), 0.80)))
    # Parameter Hygiene: manual steel section overrides (`st*`) are strictly ignored when active bridge is concrete!
    steel_grade = str(P.get("steelGrade") or "E350").strip()
    fy_mpa = 450.0 if "450" in steel_grade else (410.0 if "410" in steel_grade else (250.0 if "250" in steel_grade else 350.0))
    site_ctx = dict(res.get("siteCtx") or {})
    sup_levels = list(site_ctx.get("supportLevels") or ov.get("support_levels") or [])
    h_gov = _num(site_ctx.get("maxPierH"), 0.0) or _num(P.get("H"), 8.0)

    ds_m = _num(ov.get("ds_m"), _num(P.get("midasDsOv"), 0.0) or _num(P.get("ds"), 0.0) or (_num(S.get("ds"), 0.22) if res_matches_p else 0.22))
    wc_m = _num(P.get("midasWcMm"), 65.0) / 1000.0
    ovh_m = _num(P.get("midasOverhang"), 0.6)
    skew_deg = _num(P.get("skewDeg"), 0.0)
    sec = dict(S.get("sec") or {}) if res_matches_p else {}

    nG_s = int(_num(S.get("nG"), 0)) if res_matches_p else 0
    if btype in ("box", "slab", "boxb"):
        nG = 1 if btype == "box" else max(2, nG_s or 3)
    else:
        default_ng = 2 if btype == "sbox" else (3 if deck_w <= 9.2 else 4)
        nG = int(_num(ov.get("nG"), _num(P.get("midasNgOv"), 0) or _num(P.get("nG"), 0) or nG_s or default_ng))
    if nG < 1:
        nG = 1 if btype == "box" else (2 if btype == "sbox" else 3)
    if ov.get("girder_spacing_m"):
        g_sp = _num(ov.get("girder_spacing_m"), 2.8)
    elif res_matches_p and S.get("sp") and (nG_s == 0 or nG == nG_s):
        g_sp = _num(S.get("sp"), 2.8)
    else:
        edge_ded = 2.4 if (btype in ("tbeam", "psci") and nG == 3 and 8.0 <= deck_w <= 9.0) else (1.9 if btype in ("tbeam", "psci") else 2.0)
        g_sp = 0.0 if btype == "box" else ((deck_w / max(1, nG)) if btype == "sbox" else ((deck_w - edge_ded) / max(1, nG - 1) if nG > 1 else deck_w * 0.5))

    # Single source of truth for Depth: when dAuto is True, NEVER read stale P.Dman (e.g., 6.5m)!
    d_auto_flag = P.get("dAuto") is not False
    if btype == "slab":
        auto_depth_fallback = max(0.55, span_len_single / 16.0)
    elif btype == "box":
        auto_depth_fallback = max(1.60, round(span_len_single / (22.0 if cont else 18.0), 2))
    elif btype == "psci":
        d_g_psc = 2.80 if 43.0 <= span_len_single <= 46.5 else max(1.35, round(span_len_single / 16.0, 2))
        auto_depth_fallback = round(d_g_psc + ds_m, 3)
    elif btype == "tbeam":
        auto_depth_fallback = max(1.35, round(span_len_single / 14.0, 2))
    else:
        auto_depth_fallback = max(1.35, round(span_len_single / 20.0, 2))
    if ov.get("D_steel_m"):
        D_total = _num(ov.get("D_steel_m"), 0.0) + ds_m
    elif d_auto_flag:
        D_total = _num(S.get("D"), auto_depth_fallback) if res_matches_p else auto_depth_fallback
    else:
        D_total = _num(P.get("Dman"), _num(S.get("D"), auto_depth_fallback) if res_matches_p else auto_depth_fallback)
    if D_total <= ds_m + 0.1 and btype not in ("slab", "boxb"):
        D_total = auto_depth_fallback

    is_man_steel = is_steel_super and (P.get("steelSecAuto") is False)
    man_tw = (_num(P.get("stWebThkMm"), 0.0) / 1000.0) if is_man_steel else 0.0
    man_bft = (_num(P.get("stTopFlgWMm"), 0.0) / 1000.0) if is_man_steel else 0.0
    man_tft = (_num(P.get("stTopFlgThkMm"), 0.0) / 1000.0) if is_man_steel else 0.0
    man_bfb = (_num(P.get("stBotFlgWMm"), 0.0) / 1000.0) if is_man_steel else 0.0
    man_tfb = (_num(P.get("stBotFlgThkMm"), 0.0) / 1000.0) if is_man_steel else 0.0
    man_pan = int(_num(P.get("stTrussPanels"), 0)) if is_man_steel else 0
    chord_b_m = (_num(P.get("stChordBMm"), 0.0) / 1000.0) if is_man_steel else 0.0
    chord_tp_m = (_num(P.get("stChordThkMm"), 0.0) / 1000.0) if is_man_steel else 0.0

    D_girder = _num(ov.get("D_girder_m"), _num(ov.get("D_steel_m"), max(0.8, D_total - ds_m)))
    tft_m = _num(ov.get("tft_m"), man_tft or _num(sec.get("tft"), 0.018))
    tfb_m = _num(ov.get("tfb_m"), man_tfb or _num(sec.get("tfb"), 0.020))
    hw_m = _num(ov.get("hw_m"), _num(sec.get("hw"), max(0.7, D_girder - tft_m - tfb_m)))
    D_girder = hw_m + tft_m + tfb_m if (ov.get("hw_m") or man_tft or man_tfb) else D_girder
    if not ov.get("hw_m"):
        hw_m = max(0.5, D_girder - tft_m - tfb_m)

    tw_m = _num(ov.get("tw_m"), man_tw or _num(sec.get("tw"), 0.016))
    bft_m = _num(ov.get("bft_m"), man_bft or _num(sec.get("bft"), 0.400))
    bfb_m = _num(ov.get("bfb_m"), man_bfb or _num(sec.get("bfb"), 0.450))

    n_panels = int(_num(ov.get("n_panels"), man_pan or _num(S.get("nd"), 0) or max(8, min(16, int(round(span_len_single / 1.55))))))
    if n_panels % 2 != 0:
        n_panels += 1

    # Box culvert normalization
    sk = dict(res.get("sk") or {})
    cells = int(_num(ov.get("n_cells"), _num(sk.get("n"), _num(P.get("spans"), 2))))
    cell_w = _num(ov.get("cell_width_m"), _num(sk.get("Bc"), max(2.5, (total_len - 0.35 * (cells + 1)) / max(1, cells))))
    cell_h = _num(ov.get("cell_height_m"), _num(sk.get("Hc"), _num(P.get("boxH"), 3.0)))
    ts_m = _num(ov.get("ts_m"), _num(sk.get("ts"), max(0.35, cell_w / 10.0)))
    tw_box = _num(ov.get("tw_m"), _num(sk.get("tw"), ts_m))
    tb_m = _num(ov.get("tb_m"), _num(sk.get("tb"), ts_m))
    cover_m = _num(ov.get("cover_m"), _num(sk.get("hf"), _num(P.get("cover"), 0.6)))
    if btype == "boxb":
        L_eff = cells * cell_w + (cells + 1) * tw_box
        L_exp = L_eff
        span_lens = [cell_w + tw_box for _ in range(cells)]
    else:
        L_eff = round(sum(span_lens), 4)
        L_exp = _num(ov.get("L_exp_m"), L_eff + 2.0 * ovh_m)

    ped_brg_tot = _num(P.get("midasPedBrgH"), 0.55)
    brg_h_m = _num(ov.get("brg_h_m"), 0.150)
    ped_h_m = _num(ov.get("ped_h_m"), max(0.25, ped_brg_tot - brg_h_m))

    # Extract detailed Stage-1 Substructure & Foundation design from res + geometry_3d
    g3d = dict(payload.geometry_3d or {})
    g3d_p0 = (g3d.get("piers") or [{}])[0] if g3d.get("piers") else {}
    g3d_pf = dict(g3d_p0.get("foundation") or {})
    g3d_a0 = (g3d.get("abutments") or [{}])[0] if g3d.get("abutments") else {}
    g3d_af = dict(g3d_a0.get("foundation") or {})

    res_pier = dict(res.get("pier") or {})
    res_pf = dict(res_pier.get("fnd") or {})
    res_ab = dict(res.get("ab") or {})
    res_af = dict(res_ab.get("f") or {})

    pier_type = str(g3d_p0.get("pier_type") or P.get("pier") or "multi").lower()
    # K-245 (v6.88.0): Explicit user/Dual-Check concrete overrides in `P` MUST take priority over stale auto `g3d`/`res`!
    _p_pier_d = _num(P.get("pierD"), 0.0) or _num(P.get("pColD"), 0.0)
    pier_col_dia = _p_pier_d if _p_pier_d > 0.30 else _num(g3d_p0.get("col_dia_m"), _num(res_pier.get("D"), 1.20))
    _p_pier_cols = int(_num(P.get("pierCols"), 0))
    pier_n_cols = (
        max(1, min(6, _p_pier_cols))
        if (pier_type == "multi" and _p_pier_cols >= 1)
        else max(2, int(_num(g3d_p0.get("n_cols"), _num(res_pier.get("nCol"), 2))))
    )
    _p_wall_t = _num(P.get("pierWallT"), 0.0) or (_p_pier_d if pier_type in ("wall", "hammer") else 0.0)
    pier_wall_t = _p_wall_t if _p_wall_t > 0.30 else _num(g3d_p0.get("stem_thk_m"), _num(res_pier.get("t"), 1.10))
    pier_cap_w = _num(g3d_p0.get("cap_w_m"), 2.10)
    _p_cap_d = _num(P.get("capD"), 0.0)
    pier_cap_d = _p_cap_d if 0.6 <= _p_cap_d <= 3.5 else _num(g3d_p0.get("cap_d_m"), 1.25)

    # Properly extract autoFound chosen key — NEVER stringify the whole autoFound dict (whose `list` always contains "pile10")!
    raw_auto_fnd = res.get("autoFound")
    if isinstance(raw_auto_fnd, dict):
        auto_pier_str = str(raw_auto_fnd.get("pier") or raw_auto_fnd.get("chosen") or raw_auto_fnd.get("kind") or "").strip().lower()
        auto_abut_str = str(raw_auto_fnd.get("abut") or raw_auto_fnd.get("chosen") or raw_auto_fnd.get("kind") or "").strip().lower()
    elif isinstance(raw_auto_fnd, str):
        auto_pier_str = raw_auto_fnd.strip().lower()
        auto_abut_str = auto_pier_str
    else:
        auto_pier_str = ""
        auto_abut_str = ""

    def _resolve_fnd_kind(
        g3d_f: dict[str, Any],
        res_f: dict[str, Any],
        p_specific: Any,
        p_legacy: Any,
        auto_chosen: str,
        fallback: str = "pile",
    ) -> str:
        raw = str(
            g3d_f.get("kind")
            or res_f.get("kind")
            or res_f.get("type")
            or p_specific
            or p_legacy
            or ""
        ).strip().lower()
        if not raw or raw == "auto":
            raw = auto_chosen or fallback
        if "pile" in raw:
            return "pile"
        if "well" in raw:
            return "well"
        if "raft" in raw:
            return "raft"
        if "open" in raw or "spread" in raw or "pad" in raw or "foot" in raw:
            return "open"
        return fallback

    def _first_pos_num(vals: list[Any], min_v: float, default: float) -> float:
        for v in vals:
            nv = _num(v, 0.0)
            if nv >= min_v:
                return nv
        return default

    def _factor_pile_grid(n_tot: int) -> tuple[int, int]:
        n_c = max(1, int(n_tot))
        if n_c <= 3:
            return 1, n_c
        if n_c <= 10:
            nl = 2
        elif n_c <= 15:
            nl = 3
        elif n_c <= 24:
            nl = 4
        else:
            nl = min(8, max(4, int(round(math.sqrt(n_c)))))
        nt = max(2, int(math.ceil(n_c / float(nl))))
        return nl, nt

    def _pile_dia_from_tag(tag: Any, default: float = 1.20) -> float:
        m = re.search(r"pile(\d{2})", str(tag or "").lower())
        if m:
            cand = int(m.group(1)) / 10.0
            if 0.6 <= cand <= 2.5:
                return cand
        return default

    # HYD-01 / HYD-10 / HYD-11 / HYD-17: Consume canonical hydraulics_resolved SSOT first (zero dry-crossing scour deduction or Simple-mode leak!)
    _do_dict = dict(getattr(payload, "design_output", None) or {})
    _hyd_ssot = dict(
        _do_dict.get("hydraulics_resolved")
        or res.get("hydraulics_resolved")
        or g3d.get("hydraulics_site")
        or _do_dict.get("hydraulics_site")
        or {}
    )
    _site_ctx_raw = dict(res.get("siteCtx") or {})
    _sc_tr_cx = extract_scour_trace(_hyd_ssot)
    _is_rock_cx = is_rock_soil(soil_key)
    is_river_eff = bool(_hyd_ssot.get("is_river")) if "is_river" in _hyd_ssot else bool(P.get("river", True))
    is_survey_eff = bool(_hyd_ssot.get("is_survey")) if "is_survey" in _hyd_ssot else (str(P.get("crossingMode") or "simple").lower() == "survey")
    if (not is_river_eff) or _is_rock_cx:
        scour_val_m = 0.0
    elif _hyd_ssot.get("eff_scour_below_bed_m") is not None:
        scour_val_m = max(0.0, _num(_hyd_ssot.get("eff_scour_below_bed_m"), 0.0))
    elif _sc_tr_cx.get("scour_below_bed_pier_m") is not None:
        scour_val_m = max(0.0, _num(_sc_tr_cx.get("scour_below_bed_pier_m"), 0.0))
    elif _site_ctx_raw.get("effScour") is not None:
        scour_val_m = max(0.0, _num(_site_ctx_raw.get("effScour"), 0.0))
    else:
        scour_val_m = max(0.0, _num(P.get("scour"), 4.0))

    # K-252: Canonical HFL-datum Pier & Abutment scour + dry outside-river abutment awareness!
    _hfl_rl_cx = (
        _hyd_ssot.get("hfl_rl_m")
        if _hyd_ssot.get("hfl_rl_m") is not None
        else (_site_ctx_raw.get("hfl") if _site_ctx_raw.get("hfl") is not None else (P.get("hfl") if is_survey_eff else P.get("HFL")))
    )
    _bed_rl_cx = (
        _hyd_ssot.get("deepest_bed_rl_m")
        if _hyd_ssot.get("deepest_bed_rl_m") is not None
        else (_site_ctx_raw.get("deepestBed") if _site_ctx_raw.get("deepestBed") is not None else P.get("bed"))
    )
    _pier_msl_cx = (
        _sc_tr_cx.get("pier_msl_m")
        if _sc_tr_cx.get("pier_msl_m") is not None
        else (_hyd_ssot.get("pier_scour_rl_m") if _hyd_ssot.get("pier_scour_rl_m") is not None else _site_ctx_raw.get("pierScourRL"))
    )
    _abut_msl_cx = (
        _sc_tr_cx.get("abut_msl_m")
        if _sc_tr_cx.get("abut_msl_m") is not None
        else (_hyd_ssot.get("abut_scour_rl_m") if _hyd_ssot.get("abut_scour_rl_m") is not None else _site_ctx_raw.get("abutScourRL"))
    )
    if _is_rock_cx and is_river_eff:
        _pier_msl_cx = _bed_rl_cx
        _abut_msl_cx = _bed_rl_cx
    elif is_river_eff and _bed_rl_cx is not None:
        if _pier_msl_cx is None:
            _man_cx = irc78_manual_scour(
                scour_val_m, float(_bed_rl_cx), float(_hfl_rl_cx) if _hfl_rl_cx is not None else None,
                n_spans=len(span_lens), abut_type=str(P.get("abutType") or "wall"), soil=soil_key, is_river=True,
            )
            _pier_msl_cx = _man_cx["pier_msl_m"]
            _abut_msl_cx = _man_cx["abut_msl_m"]
        elif _abut_msl_cx is None:
            _man_cx = irc78_manual_scour(
                max(0.0, float(_bed_rl_cx) - float(_pier_msl_cx)), float(_bed_rl_cx),
                float(_hfl_rl_cx) if _hfl_rl_cx is not None else None,
                n_spans=len(span_lens), abut_type=str(P.get("abutType") or "wall"), soil=soil_key, is_river=True,
            )
            _abut_msl_cx = _man_cx["abut_msl_m"]

    _sup_list_cx = list(_hyd_ssot.get("supports") or _site_ctx_raw.get("supportLevels") or sup_levels or [])
    _ab_sups_cx = [_sup_list_cx[0], _sup_list_cx[-1]] if len(_sup_list_cx) >= 2 else []
    _pr_sups_cx = _sup_list_cx[1:-1] if len(_sup_list_cx) > 2 else []
    _all_ab_outside_cx = bool(_ab_sups_cx) and all(bool(s.get("abut_outside_river")) for s in _ab_sups_cx if isinstance(s, dict))
    _ab_in_river_cx = bool(is_river_eff and (not _is_rock_cx) and (not _all_ab_outside_cx))
    if not _ab_in_river_cx:
        abut_scour_val_m = 0.0
    else:
        _in_riv_ab_sc: list[float] = []
        for _s_ab in _ab_sups_cx:
            if isinstance(_s_ab, dict) and not bool(_s_ab.get("abut_outside_river")):
                if _s_ab.get("gl_m") is not None and _s_ab.get("scour_rl_m") is not None:
                    _in_riv_ab_sc.append(max(0.0, _num(_s_ab.get("gl_m"), 0.0) - _num(_s_ab.get("scour_rl_m"), 0.0)))
        if _in_riv_ab_sc:
            abut_scour_val_m = max(_in_riv_ab_sc)
        elif _abut_msl_cx is not None and _bed_rl_cx is not None:
            abut_scour_val_m = max(0.0, float(_bed_rl_cx) - float(_abut_msl_cx))
        else:
            _flood_d_cx = _num(_hyd_ssot.get("flood_depth_m"), max(2.0, h_gov * 0.45))
            abut_scour_val_m = irc78_manual_scour(
                scour_val_m, 100.0, 100.0 + _flood_d_cx,
                n_spans=len(span_lens), abut_type=str(P.get("abutType") or "wall"), soil=soil_key, is_river=True,
            )["scour_below_bed_abut_m"]
    _d_pier_hfl_cx = (
        round(max(0.0, float(_hfl_rl_cx) - float(_pier_msl_cx)), 3)
        if (is_river_eff and not _is_rock_cx and _hfl_rl_cx is not None and _pier_msl_cx is not None)
        else (round(scour_val_m, 3) if (is_river_eff and not _is_rock_cx) else 0.0)
    )
    _d_abut_hfl_cx = (
        round(max(0.0, float(_hfl_rl_cx) - float(_abut_msl_cx)), 3)
        if (_ab_in_river_cx and _hfl_rl_cx is not None and _abut_msl_cx is not None)
        else (round(abut_scour_val_m, 3) if _ab_in_river_cx else 0.0)
    )
    pier_fnd_kind = _resolve_fnd_kind(g3d_pf, res_pf, P.get("foundPier"), P.get("found"), auto_pier_str, fallback="pile")

    _p_pf_d = _num(P.get("pfD"), 0.0)
    _g3d_pf_d = _num(g3d_pf.get("Dp"), _num(res_pf.get("Dp"), _pile_dia_from_tag(P.get("foundPier") or P.get("found") or auto_pier_str, 1.20)))
    # Only map pfD to bored pile diameter when kind == "pile"; when kind == "well", pfD is Well Outer Diameter!
    pier_pile_d = (_p_pf_d if 0.30 < _p_pf_d <= 3.0 else _g3d_pf_d) if pier_fnd_kind == "pile" else _g3d_pf_d
    _g3d_has_pgrid = (g3d_pf.get("n_long") is not None) or (g3d_pf.get("n_trans") is not None)
    _res_pf_n_unit = _num(res_pf.get("n"), 0.0)
    _res_pf_n_units = max(1, int(_num(res_pf.get("nUnits"), 1)))
    _res_pf_ntot = int(round(_res_pf_n_unit * _res_pf_n_units)) if _res_pf_n_unit > 0.0 else 4
    if _g3d_has_pgrid:
        pier_nl = max(1, int(_num(g3d_pf.get("n_long"), 2)))
        pier_nt = max(1, int(_num(g3d_pf.get("n_trans"), max(2, int(math.ceil(_res_pf_ntot / float(pier_nl)))))))
    else:
        # K-250 FIX: Stage-1 `nx` is TRANSVERSE (across deck) and `ny` is LONGITUDINAL (along bridge)!
        _res_nx = int(_num(res_pf.get("nx"), 0))
        _res_ny = int(_num(res_pf.get("ny"), 0))
        if _res_nx >= 1 and _res_ny >= 1:
            pier_nl = _res_ny
            pier_nt = _res_nx * _res_pf_n_units
        else:
            pier_nl, pier_nt = _factor_pile_grid(_res_pf_ntot)
    _p_pf_nl = int(_num(P.get("pfNl"), 0))
    _p_pf_nt = int(_num(P.get("pfNt"), 0))
    _p_pf_n = int(_num(P.get("pfN"), 0))
    if pier_fnd_kind == "pile" and _p_pf_nl >= 1 and _p_pf_nt >= 1:
        pier_nl, pier_nt = max(1, min(8, _p_pf_nl)), max(1, min(8, _p_pf_nt))
    elif pier_fnd_kind == "pile" and _p_pf_n >= 1 and _p_pf_n != pier_nl * pier_nt:
        pier_nl, pier_nt = _factor_pile_grid(_p_pf_n)
    _p_pf_len = _num(P.get("pfLen"), 0.0)
    pier_plen = _p_pf_len if _p_pf_len >= 3.0 else _first_pos_num([g3d_pf.get("Ltot_m"), res_pf.get("Ltot")], 3.0, 15.0)
    pier_cthk = _first_pos_num(
        [P.get("pfT"), g3d_pf.get("cap_h_m"), g3d_pf.get("cap_thk_m"), res_pf.get("tc"), res_pf.get("tf"), res_pf.get("capT")],
        0.30,
        1.50,
    )
    _pier_cap_below_gl = max(0.0, _num(res_pf.get("capTopBelow"), 0.0))
    if _pier_cap_below_gl <= 0.0 and _pr_sups_cx:
        _p_gl_diffs = [
            max(0.0, _num(s.get("gl_m"), 0.0) - _num(s.get("cap_top_rl_m"), 0.0))
            for s in _pr_sups_cx
            if isinstance(s, dict) and s.get("gl_m") is not None and s.get("cap_top_rl_m") is not None
        ]
        if _p_gl_diffs:
            _pier_cap_below_gl = min(_p_gl_diffs)
    _scour_pier_below_cap_bot = max(0.0, scour_val_m - (_pier_cap_below_gl + pier_cthk)) if (is_river_eff and not _is_rock_cx) else 0.0
    _pier_le_below_msl = round(max(0.0, pier_plen - _scour_pier_below_cap_bot), 3)
    _raw_pf_qa = _first_pos_num([res_pf.get("Qa"), res_pf.get("cap"), res_pf.get("Qcap")], 10.0, 0.0)
    pier_pile_cap_from_stage1 = _raw_pf_qa > 10.0
    if pier_pile_cap_from_stage1:
        pier_q_safe = _raw_pf_qa
        if pier_fnd_kind == "pile" and 0.30 < _p_pf_d <= 3.0 and _g3d_pf_d > 0.30 and abs(_p_pf_d - _g3d_pf_d) > 0.03:
            pier_q_safe = round(pier_q_safe * ((_p_pf_d / _g3d_pf_d) ** 1.6), 1)
    else:
        # K-252 (BUG 11 FIX): ZERO fake 4.0 m floor on scoured-out piles; deduct pile cap thickness tc!
        pier_q_safe = irc78_safe_pile_cap_kn(pier_pile_d, _pier_le_below_msl, soil_key, sbc_kpa=sbc_kpa)
    _p_pf_b = _num(P.get("pfB"), 0.0)
    _p_pf_l = _num(P.get("pfL"), 0.0)
    pier_foot_b = _p_pf_b if _p_pf_b >= 1.0 else _first_pos_num([g3d_pf.get("cap_w_long_m"), res_pf.get("B"), res_pf.get("capB")], 1.0, 0.0)
    pier_foot_l = _p_pf_l if _p_pf_l >= 1.0 else _first_pos_num([g3d_pf.get("cap_l_trans_m"), res_pf.get("Lt"), res_pf.get("L"), res_pf.get("capL")], 1.0, 0.0)

    # Well Caisson dimensions for Pier (from pfD / pfNW / pfDf / g3d / res_pf)
    pier_well_d = (
        _p_pf_d if (pier_fnd_kind == "well" and _p_pf_d >= 2.5) else _first_pos_num(
            [g3d_pf.get("D_well_m"), g3d_pf.get("D"), res_pf.get("D")],
            2.5,
            round(max(4.5, min(10.0, deck_w * 0.70)), 2),
        )
    )
    pier_well_t = _first_pos_num(
        [g3d_pf.get("t_stein_m"), g3d_pf.get("t"), res_pf.get("t")],
        0.35,
        round(min(0.35 * pier_well_d, max(0.60, 0.16 * pier_well_d)), 3),
    )
    _p_pw_nw = int(_num(P.get("pfNW"), 0))
    pier_n_wells = max(
        1,
        min(
            4,
            _p_pw_nw
            if (pier_fnd_kind == "well" and _p_pw_nw >= 1)
            else int(_first_pos_num([g3d_pf.get("n_wells"), g3d_pf.get("nW"), res_pf.get("nW")], 1.0, 1.0 if deck_w <= 11.0 else 2.0)),
        ),
    )
    pier_well_len = _first_pos_num(
        [P.get("pfDf") if pier_fnd_kind == "well" else 0.0, _p_pf_len if pier_fnd_kind == "well" else 0.0, g3d_pf.get("Df_m"), g3d_pf.get("Hs_m"), g3d_pf.get("Ltot_m"), res_pf.get("Df"), res_pf.get("Hs")],
        3.0,
        max(10.0, scour_val_m * 1.5 + 4.0),
    )

    abut_fnd_kind = _resolve_fnd_kind(g3d_af, res_af, P.get("foundAbut"), P.get("found"), auto_abut_str, fallback=pier_fnd_kind)
    _p_ab_t = _num(P.get("abT"), 0.0) or _num(P.get("abutT"), 0.0)
    abut_stem_t = _p_ab_t if _p_ab_t > 0.30 else _num(g3d_a0.get("stem_thk_m"), _num(res_ab.get("ts"), 1.00 if h_gov > 7.5 else 0.95))
    _p_af_d = _num(P.get("afD"), 0.0)
    _g3d_af_d = _num(g3d_af.get("Dp"), _num(res_af.get("Dp"), _pile_dia_from_tag(P.get("foundAbut") or P.get("found") or auto_abut_str, 1.20)))
    abut_pile_d = (_p_af_d if 0.30 < _p_af_d <= 3.0 else _g3d_af_d) if abut_fnd_kind == "pile" else _g3d_af_d
    _g3d_has_agrid = (g3d_af.get("n_long") is not None) or (g3d_af.get("n_trans") is not None)
    _res_af_n_unit = _num(res_af.get("n"), 0.0)
    _res_af_n_units = max(1, int(_num(res_af.get("nUnits"), 1)))
    _res_af_ntot = int(round(_res_af_n_unit * _res_af_n_units)) if _res_af_n_unit > 0.0 else 6
    if _g3d_has_agrid:
        abut_nl = max(1, int(_num(g3d_af.get("n_long"), 2)))
        abut_nt = max(1, int(_num(g3d_af.get("n_trans"), max(3, int(math.ceil(_res_af_ntot / float(abut_nl)))))))
    else:
        # K-250 FIX: Stage-1 `nx` is TRANSVERSE (across deck) and `ny` is LONGITUDINAL (along bridge)!
        _res_anx = int(_num(res_af.get("nx"), 0))
        _res_any = int(_num(res_af.get("ny"), 0))
        if _res_anx >= 1 and _res_any >= 1:
            abut_nl = _res_any
            abut_nt = _res_anx * _res_af_n_units
        else:
            abut_nl, abut_nt = _factor_pile_grid(_res_af_ntot)
    _p_af_nl = int(_num(P.get("afNl"), 0))
    _p_af_nt = int(_num(P.get("afNt"), 0))
    _p_af_n = int(_num(P.get("afN"), 0))
    if abut_fnd_kind == "pile" and _p_af_nl >= 1 and _p_af_nt >= 1:
        abut_nl, abut_nt = max(1, min(8, _p_af_nl)), max(1, min(8, _p_af_nt))
    elif abut_fnd_kind == "pile" and _p_af_n >= 1 and _p_af_n != abut_nl * abut_nt:
        abut_nl, abut_nt = _factor_pile_grid(_p_af_n)
    _p_af_len = _num(P.get("afLen"), 0.0)
    abut_plen = _p_af_len if _p_af_len >= 3.0 else _first_pos_num([g3d_af.get("Ltot_m"), res_af.get("Ltot")], 3.0, 12.0)
    abut_cthk = _first_pos_num(
        [P.get("afT"), g3d_af.get("cap_h_m"), g3d_af.get("cap_thk_m"), res_af.get("tc"), res_af.get("tf"), res_af.get("capT")],
        0.30,
        2.00 if (abut_fnd_kind in ("open", "raft") and span_len_single >= 35.0) else 1.20,
    )
    _abut_cap_below_gl = max(0.0, _num(res_af.get("capTopBelow"), 0.0))
    if _abut_cap_below_gl <= 0.0 and _ab_sups_cx:
        _a_gl_diffs = [
            max(0.0, _num(s.get("gl_m"), 0.0) - _num(s.get("cap_top_rl_m"), 0.0))
            for s in _ab_sups_cx
            if isinstance(s, dict) and (not bool(s.get("abut_outside_river"))) and s.get("gl_m") is not None and s.get("cap_top_rl_m") is not None
        ]
        if _a_gl_diffs:
            _abut_cap_below_gl = min(_a_gl_diffs)
    _scour_abut_below_cap_bot = max(0.0, abut_scour_val_m - (_abut_cap_below_gl + abut_cthk)) if _ab_in_river_cx else 0.0
    _abut_le_below_msl = round(max(0.0, abut_plen - _scour_abut_below_cap_bot), 3)
    _raw_af_qa = _first_pos_num([res_af.get("Qa"), res_af.get("cap"), res_af.get("Qcap")], 10.0, 0.0)
    abut_pile_cap_from_stage1 = _raw_af_qa > 10.0
    if abut_pile_cap_from_stage1:
        abut_q_safe = _raw_af_qa
        if abut_fnd_kind == "pile" and 0.30 < _p_af_d <= 3.0 and _g3d_af_d > 0.30 and abs(_p_af_d - _g3d_af_d) > 0.03:
            abut_q_safe = round(abut_q_safe * ((_p_af_d / _g3d_af_d) ** 1.6), 1)
    else:
        # K-252 (BUG 11 FIX): ZERO fake 4.0 m floor, deduct pile cap thickness tc, respect abut_outside_river & HFL-datum abut_scour!
        abut_q_safe = irc78_safe_pile_cap_kn(abut_pile_d, _abut_le_below_msl, soil_key, sbc_kpa=sbc_kpa)
    _p_af_b = _num(P.get("afB"), 0.0)
    _p_af_l = _num(P.get("afL"), 0.0)
    abut_foot_b = _p_af_b if _p_af_b >= 1.0 else _first_pos_num(
        [g3d_af.get("cap_w_long_m"), res_af.get("B"), res_af.get("capB")],
        1.0,
        round(max(5.5, 0.78 * (h_gov + 3.2)), 2) if abut_fnd_kind in ("open", "raft") else 0.0,
    )
    abut_foot_l = _p_af_l if _p_af_l >= 1.0 else _first_pos_num(
        [g3d_af.get("cap_l_trans_m"), res_af.get("Lt"), res_af.get("L"), res_af.get("capL")],
        1.0,
        deck_w if abut_fnd_kind in ("open", "raft") else 0.0,
    )

    # Well Caisson dimensions for Abutment (from afD / afNW / afDf / g3d / res_af)
    abut_well_d = (
        _p_af_d if (abut_fnd_kind == "well" and _p_af_d >= 2.5) else _first_pos_num(
            [g3d_af.get("D_well_m"), g3d_af.get("D"), res_af.get("D")],
            2.5,
            round(max(4.5, min(9.5, deck_w * 0.65)), 2),
        )
    )
    abut_well_t = _first_pos_num(
        [g3d_af.get("t_stein_m"), g3d_af.get("t"), res_af.get("t")],
        0.35,
        round(min(0.35 * abut_well_d, max(0.60, 0.16 * abut_well_d)), 3),
    )
    _p_aw_nw = int(_num(P.get("afNW"), 0))
    abut_n_wells = max(
        1,
        min(
            4,
            _p_aw_nw
            if (abut_fnd_kind == "well" and _p_aw_nw >= 1)
            else int(_first_pos_num([g3d_af.get("n_wells"), g3d_af.get("nW"), res_af.get("nW")], 1.0, 1.0 if deck_w <= 11.0 else 2.0)),
        ),
    )
    abut_well_len = _first_pos_num(
        [P.get("afDf") if abut_fnd_kind == "well" else 0.0, _p_af_len if abut_fnd_kind == "well" else 0.0, g3d_af.get("Df_m"), g3d_af.get("Hs_m"), g3d_af.get("Ltot_m"), res_af.get("Df"), res_af.get("Hs")],
        3.0,
        max(9.0, scour_val_m * 1.2 + 3.5),
    )

    # K-249 & K-250 (v6.91.0): Component shape pile settings, per-span specs, and per-pier transition/stepped-seat geometry!
    _raw_shp_c = (
        ov.get("component_shapes")
        or g3d.get("component_shapes")
        or P.get("component_shapes")
        or P.get("componentShapes")
    )
    _shp_norm = normalize_component_shape_settings(_raw_shp_c if isinstance(_raw_shp_c, dict) else None)
    pile_edge_overhang_mm = float(_shp_norm.get("pile_edge_overhang_mm", 150.0))
    pile_spacing_factor = float(_shp_norm.get("pile_spacing_factor", 3.0))
    _seat_mode_c = str(_shp_norm.get("pier_cap_seat_mode") or "auto")
    _step_thr_mm_c = float(_shp_norm.get("pier_cap_step_threshold_mm", 400.0))

    def _to_m_pitch(raw_v: Any) -> float:
        v = _num(raw_v, 0.0)
        if v <= 0.0:
            return 0.0
        return round(v / 1000.0 if v >= 25.0 else v, 4)

    def _to_mm_ovh(raw_v: Any) -> float:
        v = _num(raw_v, 0.0)
        if v <= 0.0:
            return 0.0
        return round(v * 1000.0 if v < 25.0 else v, 1)

    pier_pile_pitch_m = _to_m_pitch(P.get("pfPitch") or g3d_pf.get("pitch_long_m") or res_pf.get("sp"))
    abut_pile_pitch_m = _to_m_pitch(P.get("afPitch") or g3d_af.get("pitch_long_m") or res_af.get("sp"))
    pier_pile_ovh_mm = _to_mm_ovh(P.get("pfOvh") or g3d_pf.get("clear_ovh_mm"))
    abut_pile_ovh_mm = _to_mm_ovh(P.get("afOvh") or g3d_af.get("clear_ovh_mm"))

    # Parse span_specs from geometry_3d.spans -> res.spanDetails -> res.spans -> uniform fallback
    span_specs_list: list[dict[str, Any]] = []
    _g3d_spans = list(g3d.get("spans") or []) if isinstance(g3d.get("spans"), list) else []
    _res_spans = (
        list(res.get("spanDetails") or [])
        if isinstance(res.get("spanDetails"), list) and res.get("spanDetails")
        else (list(res.get("spans") or []) if isinstance(res.get("spans"), list) else [])
    )
    _frl_base_c = _num(
        (_g3d_spans[0].get("frl_start_m") if (_g3d_spans and isinstance(_g3d_spans[0], dict)) else None)
        or (sup_levels[0].get("frl_m") if (sup_levels and isinstance(sup_levels[0], dict)) else None)
        or P.get("frl"),
        100.0,
    )
    for _si in range(spans_cnt):
        _gsp = _g3d_spans[_si] if (_si < len(_g3d_spans) and isinstance(_g3d_spans[_si], dict)) else {}
        _rsp = _res_spans[_si] if (_si < len(_res_spans) and isinstance(_res_spans[_si], dict)) else {}
        _ls_i = _num(_gsp.get("L_c2c_m") or _rsp.get("len") or _rsp.get("L"), span_lens[_si])
        _bt_i = str(_gsp.get("bridge_type") or _rsp.get("type") or btype).strip().lower()
        _d_i = _num(_gsp.get("D_total_m") or _rsp.get("D") or _rsp.get("Dsup"), D_total)
        _ds_i = _num(_gsp.get("ds_m") or _rsp.get("ds"), ds_m)
        _frl_s = _num(_gsp.get("frl_start_m"), _frl_base_c)
        _frl_e = _num(_gsp.get("frl_end_m"), _frl_s)
        span_specs_list.append({
            "span_idx": _si,
            "L_m": round(_ls_i, 4),
            "bridge_type": _bt_i,
            "D_total_m": round(_d_i, 4),
            "ds_m": round(_ds_i, 4),
            "D_girder_m": round(max(0.25, _d_i - _ds_i), 4),
            "frl_start_m": round(_frl_s, 4),
            "frl_end_m": round(_frl_e, 4),
        })

    # Parse pier_seat_specs for every intermediate pier P1 .. P_{spans_cnt-1}
    pier_seat_specs_list: list[dict[str, Any]] = []
    _g3d_piers_all = list(g3d.get("piers") or []) if isinstance(g3d.get("piers"), list) else []
    if spans_cnt > 1 and btype != "boxb":
        for _pi in range(spans_cnt - 1):
            _gp_i = _g3d_piers_all[_pi] if (_pi < len(_g3d_piers_all) and isinstance(_g3d_piers_all[_pi], dict)) else {}
            _sp_l = span_specs_list[_pi]
            _sp_r = span_specs_list[_pi + 1]
            _frl_p = _num(_gp_i.get("frl_m"), _num(_sp_l.get("frl_end_m"), _frl_base_c))
            _z_sl = _gp_i.get("z_soffit_left_m")
            _z_sr = _gp_i.get("z_soffit_right_m")
            if _z_sl is None:
                _z_sl = _frl_p - float(_sp_l["D_total_m"])
            if _z_sr is None:
                _z_sr = _frl_p - float(_sp_r["D_total_m"])
            _cap_h_i = _p_cap_d if 0.6 <= _p_cap_d <= 3.5 else _num(_gp_i.get("cap_h_low_m") or _gp_i.get("cap_h_m"), pier_cap_d)
            _seat_i = resolve_pier_seat_geometry(
                float(_z_sl),
                float(_z_sr),
                brg_h_left_m=_num(_gp_i.get("brg_h_left_m"), brg_h_m),
                brg_h_right_m=_num(_gp_i.get("brg_h_right_m"), brg_h_m),
                ped_h_min_m=_num(_gp_i.get("ped_h_min_m"), ped_h_m),
                cap_h_low_m=_cap_h_i,
                seat_mode=str(_gp_i.get("seat_mode") or _seat_mode_c),
                step_threshold_mm=_step_thr_mm_c,
            )
            _seat_i["name"] = str(_gp_i.get("name") or f"P{_pi + 1}")
            _seat_i["pier_index"] = _pi + 1
            _seat_i["left_span_m"] = _sp_l["L_m"]
            _seat_i["right_span_m"] = _sp_r["L_m"]
            _seat_i["left_D_m"] = _sp_l["D_total_m"]
            _seat_i["right_D_m"] = _sp_r["D_total_m"]
            pier_seat_specs_list.append(_seat_i)

    default_bw = 0.30 if btype == "psci" else 0.40
    default_ncab = 6 if (btype in ("psci", "box") and span_len_single >= 36.0) else (4 if (btype in ("psci", "box") and span_len_single >= 25.0) else max(2, math.ceil(_num(S.get("nStr"), 36) / 12.0)))
    default_nstr = 16 if (btype in ("psci", "box") and span_len_single >= 36.0) else (15 if (btype in ("psci", "box") and span_len_single >= 25.0) else 12)

    pname = payload.project_name or f"Smart Bridge ({btype.upper()} {L_eff:.1f}m)"
    return BridgeSpec(
        bridge_type=btype,
        project_name=pname,
        slug=slugify(pname),
        spans=spans_cnt,
        span_lengths_m=span_lens,
        L_eff_m=L_eff,
        L_exp_m=L_exp,
        L_steel_m=_num(ov.get("L_steel_m"), L_eff + 1.0),
        continuous=cont,
        deck_width_m=deck_w,
        cw_width_m=cw_w,
        lanes=lanes,
        footpath=foot,
        ds_m=ds_m,
        wc_m=wc_m,
        D_total_m=D_total,
        fckG=fckG,
        fckD=fckD,
        fckS=fckS,
        fci_ratio=fci_ratio,
        fy_mpa=fy_mpa,
        soil_key=soil_key,
        sbc_kpa=sbc_kpa,
        zone=zone,
        imp=imp,
        river=is_river_eff,
        scour_m=round(scour_val_m, 3),
        H_m=h_gov,
        nG=nG,
        girder_spacing_m=g_sp,
        D_girder_m=D_girder,
        hw_m=hw_m,
        tw_m=tw_m,
        bft_m=bft_m,
        tft_m=tft_m,
        bfb_m=bfb_m,
        tfb_m=tfb_m,
        xg_H_m=_num(ov.get("xg_H_m"), min(1.40, max(0.90, D_girder - 0.30))),
        xg_B_m=_num(ov.get("xg_B_m"), 0.30),
        xg_tf_m=_num(ov.get("xg_tf_m"), 0.016),
        xg_tw_m=_num(ov.get("xg_tw_m"), 0.012),
        n_panels=n_panels,
        bw_m=_num(ov.get("bw_m"), (_num(P.get("bw"), 0.0) if _num(P.get("bw"), 0.0) >= 0.18 else _num(S.get("bw"), default_bw))),
        n_cables=int(_num(ov.get("n_cables_per_girder"), default_ncab)),
        strands_per_cable=int(_num(ov.get("strands_per_cable"), default_nstr)),
        cells=cells,
        cell_width_m=cell_w,
        cell_height_m=cell_h,
        ts_m=ts_m,
        tw_box_m=tw_box,
        tb_m=tb_m,
        cover_m=cover_m,
        truss_sub=str(P.get("tsub") or S.get("st") or "warren").lower(),
        truss_deck=str(P.get("tdeck") or "through").lower(),
        truss_h_m=_num(ov.get("truss_h_m"), _num(S.get("trussH"), max(6.5, span_len_single / 8.0))),
        truss_bt_m=_num(ov.get("truss_bt_m"), _num(S.get("bt"), cw_w + 1.4)),
        chord_b_m=chord_b_m,
        chord_tp_m=chord_tp_m,
        brg_h_m=brg_h_m,
        ped_h_m=ped_h_m,
        sole_t_m=_num(ov.get("sole_t_m"), 0.030),
        exact_baramullah=bool(ov.get("exact_baramullah", False)),
        skew_deg=skew_deg,
        live_load_class=str(P.get("llClass") or "std"),
        abutment_type=str(P.get("abutType") or "wall"),
        found_pier=str(P.get("foundPier") or P.get("found") or "auto"),
        found_abut=str(P.get("foundAbut") or P.get("found") or "auto"),
        bearing_type=str(P.get("brgType") or "auto"),
        exposure=str(P.get("exposure") or "moderate"),
        rebar_grade=str(P.get("rebarGrade") or "Fe500D"),
        steel_grade=steel_grade,
        wind_vb_mps=_num(P.get("wind"), 39.0),
        gwt_depth_m=_num(P.get("gwtDepth"), -1.0) if P.get("gwtDepth") is not None else None,
        curve_radius_m=_num(P.get("curveRadius"), 0.0),
        superelev_pct=_num(P.get("superelevPct"), 2.5),
        thermal_delta_t_c=_num(P.get("midasDeltaT"), 20.0),
        restraint_scheme=str(P.get("midasRestraint") or "auto"),
        approach_slab=bool(P.get("approachSlab", True)),
        int_diaph_count=max(0, int(_num(P.get("midasDiaph"), 0))),
        design_speed_kmh=_num(P.get("designSpeed"), 100.0 if lanes >= 4 else (80.0 if lanes >= 2 else 60.0)),
        support_levels=sup_levels,
        hydraulics=(
            {
                "is_river": False,
                "is_survey": is_survey_eff,
                "hfl": None,
                "hfl_rl_m": None,
                "lwl": None,
                "lwl_rl_m": None,
                "dischargeQ": None,
                "q_eff_m3s": None,
                "siltF": None,
                "floodV": 0.0,
                "v_mean_mps": 0.0,
                "v_max_mps": 0.0,
                "afflux": 0.0,
                "afflux_m": 0.0,
                "eff_scour_below_bed_m": 0.0,
                "abut_scour_below_bed_m": 0.0,
                "pier_scour_below_hfl_m": 0.0,
                "abut_scour_below_hfl_m": 0.0,
                "pier_le_below_msl_m": _pier_le_below_msl,
                "abut_le_below_msl_m": _abut_le_below_msl,
                "is_rock": _is_rock_cx,
                "pier_scour_rl_m": None,
                "abut_scour_rl_m": None,
                "supports": _hyd_ssot.get("supports") or [],
            }
            if not is_river_eff
            else {
                "is_river": True,
                "is_survey": is_survey_eff,
                "is_rock": _is_rock_cx,
                "hfl": _hfl_rl_cx,
                "hfl_rl_m": _hfl_rl_cx,
                "lwl": (_hyd_ssot.get("lwl_rl_m") if _hyd_ssot.get("lwl_rl_m") is not None else (_site_ctx_raw.get("lwl") if _site_ctx_raw.get("lwl") is not None else (P.get("lwl") if is_survey_eff else None))),
                "lwl_rl_m": (_hyd_ssot.get("lwl_rl_m") if _hyd_ssot.get("lwl_rl_m") is not None else (_site_ctx_raw.get("lwl") if _site_ctx_raw.get("lwl") is not None else (P.get("lwl") if is_survey_eff else None))),
                "dischargeQ": (_hyd_ssot.get("q_eff_m3s") if _hyd_ssot.get("q_eff_m3s") is not None else (P.get("dischargeQ") if is_survey_eff else None)),
                "q_eff_m3s": (_hyd_ssot.get("q_eff_m3s") if _hyd_ssot.get("q_eff_m3s") is not None else (P.get("dischargeQ") if is_survey_eff else None)),
                "siltF": (_hyd_ssot.get("silt_f") if _hyd_ssot.get("silt_f") is not None else (P.get("siltF") if is_survey_eff else None)),
                "floodV": (_num(_hyd_ssot.get("v_mean_mps"), _num(_site_ctx_raw.get("vEff"), _num(P.get("floodV"), 2.8)))),
                "v_mean_mps": (_num(_hyd_ssot.get("v_mean_mps"), _num(_site_ctx_raw.get("vEff"), _num(P.get("floodV"), 2.8)))),
                "v_max_mps": (_num(_hyd_ssot.get("v_max_mps"), round(math.sqrt(2.0) * _num(_hyd_ssot.get("v_mean_mps"), _num(_site_ctx_raw.get("vEff"), _num(P.get("floodV"), 2.8))), 3))),
                "afflux": (_num(_hyd_ssot.get("afflux_m"), _num(_site_ctx_raw.get("afflux"), _num(P.get("afflux"), 0.0) if is_survey_eff else 0.0))),
                "afflux_m": (_num(_hyd_ssot.get("afflux_m"), _num(_site_ctx_raw.get("afflux"), _num(P.get("afflux"), 0.0) if is_survey_eff else 0.0))),
                "eff_scour_below_bed_m": round(scour_val_m, 3),
                "abut_scour_below_bed_m": round(abut_scour_val_m, 3),
                "pier_scour_below_hfl_m": _d_pier_hfl_cx,
                "abut_scour_below_hfl_m": _d_abut_hfl_cx,
                "pier_le_below_msl_m": _pier_le_below_msl,
                "abut_le_below_msl_m": _abut_le_below_msl,
                "pier_scour_rl_m": _pier_msl_cx,
                "abut_scour_rl_m": _abut_msl_cx,
                "water_drag_k": _hyd_ssot.get("water_drag_k"),
                "supports": _hyd_ssot.get("supports") or [],
            }
        ),
        borehole_layers=list(P.get("boreholeLayers") or []),
        pier_type=pier_type,
        pier_col_dia_m=pier_col_dia,
        pier_n_cols=pier_n_cols,
        pier_wall_t_m=pier_wall_t,
        pier_cap_w_m=pier_cap_w,
        pier_cap_d_m=pier_cap_d,
        pier_fnd_kind=pier_fnd_kind,
        pier_pile_dia_m=pier_pile_d,
        pier_pile_n_long=pier_nl,
        pier_pile_n_trans=pier_nt,
        pier_pile_len_m=pier_plen,
        pier_cap_thk_m=pier_cthk,
        pier_pile_cap_kn=pier_q_safe,
        pier_pile_cap_from_stage1=pier_pile_cap_from_stage1,
        pier_well_d_m=pier_well_d,
        pier_well_t_m=pier_well_t,
        pier_n_wells=pier_n_wells,
        pier_well_len_m=pier_well_len,
        abut_stem_t_m=abut_stem_t,
        abut_fnd_kind=abut_fnd_kind,
        abut_pile_dia_m=abut_pile_d,
        abut_pile_n_long=abut_nl,
        abut_pile_n_trans=abut_nt,
        abut_pile_len_m=abut_plen,
        abut_cap_thk_m=abut_cthk,
        abut_pile_cap_kn=abut_q_safe,
        abut_pile_cap_from_stage1=abut_pile_cap_from_stage1,
        abut_well_d_m=abut_well_d,
        abut_well_t_m=abut_well_t,
        abut_n_wells=abut_n_wells,
        abut_well_len_m=abut_well_len,
        abut_foot_b_m=abut_foot_b,
        abut_foot_l_m=abut_foot_l,
        pier_foot_b_m=pier_foot_b,
        pier_foot_l_m=pier_foot_l,
        span_specs=span_specs_list,
        pier_seat_specs=pier_seat_specs_list,
        pile_edge_overhang_mm=pile_edge_overhang_mm,
        pile_spacing_factor=pile_spacing_factor,
        pier_pile_pitch_m=pier_pile_pitch_m,
        abut_pile_pitch_m=abut_pile_pitch_m,
        pier_pile_ovh_mm=pier_pile_ovh_mm,
        abut_pile_ovh_mm=abut_pile_ovh_mm,
        geometry_3d=g3d,
        stage1_steel_mt=round(_num(totals.get("sst"), _num(S.get("structKg"), 0.0) / 1000.0 * spans_cnt), 2),
        stage1_conc_m3=round(_num(totals.get("conc"), _num(S.get("Vtot"), 0.0) * spans_cnt), 2),
        stage1_rebar_mt=round(_num(totals.get("rebar"), _num(S.get("steelKgPerSpan"), 0.0) / 1000.0 * spans_cnt), 2),
        stage1_strand_mt=round(_num(totals.get("strand"), _num(S.get("strandKg"), 0.0) / 1000.0 * spans_cnt), 2),
        stage1_cost_inr=round(_num(res.get("total"), 0.0), 0),
        stage1_raw={"P": P, "S": S, "totals": totals, "overrides": ov},
    )


def open_connector(options: Stage2Options | None = None) -> MidasConnector:
    if options and options.base_url_override and options.mapi_key_override:
        return MidasConnector(base_url=options.base_url_override, mapi_key=options.mapi_key_override)
    try:
        from app import user_settings
        cfg = user_settings.load_raw_settings()
        if cfg.get("midas_mode") == "manual" and cfg.get("midas_base_url") and cfg.get("midas_mapi_key"):
            return MidasConnector(base_url=cfg["midas_base_url"], mapi_key=cfg["midas_mapi_key"])
    except Exception:
        pass
    return MidasConnector()


def log_step(logs: list[dict[str, Any]], endpoint: str, ok: bool, status: Any, detail: str) -> None:
    logs.append({"endpoint": endpoint, "ok": bool(ok), "status": status, "detail": detail})


def push_and_log(
    mc: MidasConnector,
    logs: list[dict[str, Any]],
    method: str,
    endpoint: str,
    payload: dict[str, Any],
    summary: str,
    fatal: bool = True,
) -> Any:
    res = mc.request(method, endpoint, payload)
    if res["ok"]:
        log_step(logs, endpoint, True, res["status"], summary)
        return res["data"]
    err = res["error"] or "Unknown API error"
    log_step(logs, endpoint, False, res["status"], f"{summary} | ERR: {err}")
    if fatal:
        raise MidasConnectorError(err)
    return None


def offset_dict(pt: str = "CT", v_offset: float = 0.0) -> dict[str, Any]:
    return {
        "OFFSET_PT": pt,
        "OFFSET_CENTER": 0,
        "USER_OFFSET_REF": 1 if v_offset != 0.0 else 0,
        "HORZ_OFFSET_OPT": 0,
        "USERDEF_OFFSET_YI": 0,
        "USERDEF_OFFSET_YJ": 0,
        "VERT_OFFSET_OPT": 1 if v_offset != 0.0 else 0,
        "USERDEF_OFFSET_ZI": float(v_offset),
        "USERDEF_OFFSET_ZJ": float(v_offset),
    }


def setup_clean_model(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> None:
    mc.new_project()
    log_step(logs, "/doc/NEW", True, 200, f"Started blank Civil NX model for {spec.project_name}")
    push_and_log(mc, logs, "PUT", "/db/UNIT", {"Assign": {"1": {"FORCE": "KN", "DIST": "M", "HEAT": "KJ", "TEMPER": "C"}}}, "Units = KN, M, KJ, C")
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/STYP",
        {
            "Assign": {
                "1": {
                    "STYP": 0,
                    "MASS": 1,
                    "GRAV": 9.806,
                    "TEMP": 0,
                    "bALIGNBEAM": False,
                    "bALIGNSLAB": False,
                    "bMASSOFFSET": True,
                    "bSELFWEIGHT": True,
                    "SMASS": 1,
                }
            }
        },
        "STYP 3D Lumped Mass + bSELFWEIGHT=True + SMASS=1 (XYZ), GRAV=9.806",
    )


def _irc_conc_db(grade_mpa: float, name: str) -> dict[str, Any]:
    g = int(round(max(20, min(60, grade_mpa))))
    # Civil NX IRC(RC) standard grades: M20, M25, M30, M35, M40, M45, M50, M55, M60
    allowed = [20, 25, 30, 35, 40, 45, 50, 55, 60]
    closest = min(allowed, key=lambda x: abs(x - g))
    return {
        "TYPE": "CONC",
        "NAME": name,
        "DAMP_RAT": 0.05,
        "HE_SPEC": 0,
        "HE_COND": 0,
        "PARAM": [{"P_TYPE": 1, "STANDARD": "IRC(RC)", "CODE": "", "DB": f"M{closest}"}],
    }


def _approx_ec_kn_m2(fck: float) -> float:
    return 5000.0 * math.sqrt(max(20.0, fck)) * 1000.0


def create_irc_materials(
    mc: MidasConnector,
    spec: BridgeSpec,
    logs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Create verified IRC(RC) concrete, E350 steel, zero-density deck, and 1860MPa strand materials.
    Returns IDs: {'steel': 1, 'conc_girder': 2, 'conc_deck': 3, 'conc_noden': 4, 'strand': 5} and Ec readbacks.
    """
    steel_lbl = f"E{int(round(spec.fy_mpa))}_STEEL"
    m_steel = {
        "TYPE": "USER",
        "NAME": steel_lbl,
        "DAMP_RAT": 0.05,
        "HE_SPEC": 0,
        "HE_COND": 0,
        "PARAM": [{"P_TYPE": 2, "ELAST": 2.10e8, "POISN": 0.30, "THERMAL": 1.2e-5, "DEN": 76.97, "MASS": 7.849}],
    }
    m_cg = _irc_conc_db(spec.fckG, f"M{int(spec.fckG)}_GIRDER")
    m_cd = _irc_conc_db(spec.fckD, f"M{int(spec.fckD)}_DECK")
    m_noden = {
        "TYPE": "USER",
        "NAME": "DECK_NODEN",
        "DAMP_RAT": 0.05,
        "HE_SPEC": 0,
        "HE_COND": 0,
        "PARAM": [{"P_TYPE": 2, "ELAST": _approx_ec_kn_m2(spec.fckD), "POISN": 0.20, "THERMAL": 1.0e-5, "DEN": 0.0, "MASS": 0.0}],
    }
    m_strand = {
        "TYPE": "USER",
        "NAME": "STRAND_1860",
        "DAMP_RAT": 0.02,
        "HE_SPEC": 0,
        "HE_COND": 0,
        "PARAM": [{"P_TYPE": 2, "ELAST": 1.95e8, "POISN": 0.30, "THERMAL": 1.2e-5, "DEN": 77.0, "MASS": 7.85}],
    }
    assign = {"1": m_steel, "2": m_cg, "3": m_cd, "4": m_noden, "5": m_strand}
    r = mc.request("PUT", "/db/MATL", {"Assign": assign})
    if not r["ok"]:
        # Fallback if IRC(RC) DB name unsupported on host
        assign["2"] = {"TYPE": "USER", "NAME": f"M{int(spec.fckG)}_GIRDER", "DAMP_RAT": 0.05, "HE_SPEC": 0, "HE_COND": 0, "PARAM": [{"P_TYPE": 2, "ELAST": _approx_ec_kn_m2(spec.fckG), "POISN": 0.20, "THERMAL": 1.0e-5, "DEN": 25.0, "MASS": 2.549}]}
        assign["3"] = {"TYPE": "USER", "NAME": f"M{int(spec.fckD)}_DECK", "DAMP_RAT": 0.05, "HE_SPEC": 0, "HE_COND": 0, "PARAM": [{"P_TYPE": 2, "ELAST": _approx_ec_kn_m2(spec.fckD), "POISN": 0.20, "THERMAL": 1.0e-5, "DEN": 25.0, "MASS": 2.549}]}
        push_and_log(mc, logs, "PUT", "/db/MATL", {"Assign": assign}, f"Assigned USER fallback concrete + {steel_lbl} + DECK_NODEN + Strand")
    else:
        log_step(logs, "/db/MATL", True, r["status"], f"Assigned {steel_lbl}(1), M{int(spec.fckG)}(2), M{int(spec.fckD)}(3), DECK_NODEN(4), STRAND(5)")

    rb = mc.must("GET", "/db/MATL").get("MATL", {})
    ec_g = float(rb.get("2", {}).get("PARAM", [{}])[0].get("ELAST", _approx_ec_kn_m2(spec.fckG)))
    ec_d = float(rb.get("3", {}).get("PARAM", [{}])[0].get("ELAST", _approx_ec_kn_m2(spec.fckD)))
    den_g = float(rb.get("2", {}).get("PARAM", [{}])[0].get("DEN", 25.0))
    den_d = float(rb.get("3", {}).get("PARAM", [{}])[0].get("DEN", 25.0))
    # Sync Mat 4 zero-density deck to exact Mat 3 Ec
    m_noden["PARAM"][0]["ELAST"] = ec_d
    push_and_log(mc, logs, "PUT", "/db/MATL", {"Assign": {"4": m_noden}}, f"Synced DECK_NODEN ELAST={ec_d:.1f} kN/m2", fatal=False)
    return {
        "steel": 1,
        "conc_girder": 2,
        "conc_deck": 3,
        "conc_noden": 4,
        "strand": 5,
        "ec_girder": ec_g,
        "ec_deck": ec_d,
        "den_girder": den_g,
        "den_deck": den_d,
        "es_ec": 2.10e8 / ec_d,
        "eg_ec": ec_g / ec_d,
    }


def create_irc_moving_loads(
    mc: MidasConnector,
    spec: BridgeSpec,
    lane_elems: list[int],
    span_ref_m: float,
    cross_group_name: str,
    logs: list[dict[str, Any]],
    lane_ref_y: float = 0.0,
    cross_y_half: float | None = None,
) -> list[str]:
    """Define INDIA IRC:6 Class A (1-4 lanes, max kerb ecc), Class 70R, optional Footway & SV 385 MT."""
    push_and_log(mc, logs, "PUT", "/db/MVCD", {"Assign": {"1": {"CODE": "INDIA"}}}, "MVCD = INDIA (IRC:6)")

    load_dist = "CROSS" if cross_group_name else "LANE"
    skew_ang = round(float(spec.skew_deg or 0.0), 3)

    def make_lane(name: str, ecc_val: float, wheel_sp: float, auto_impact: bool = True) -> dict[str, Any]:
        return {
            "COMMON": {
                "LL_NAME": name,
                "LOAD_DIST": load_dist,
                "GROUP_NAME": cross_group_name if load_dist == "CROSS" else "",
                "SKEW_START": skew_ang,
                "SKEW_END": skew_ang,
                "MOVING": "BOTH",
                "WHEEL_SPACE": wheel_sp,
                "WIDTH": 3.0,
                "OPT_AUTO_LANE": False,
                "ALLOW_WIDTH": 0.0,
            },
            "LANE_ITEMS": [
                {
                    "ELEM": e,
                    "ECC": ecc_val,
                    "SPAN": span_ref_m if auto_impact else 0.0,
                    "IMPACT_SPAN": 1 if auto_impact else 0,
                    "IMPACT_FACTOR": 0.0,
                }
                for e in lane_elems
            ],
        }

    # In Civil NX LLANid along +X, +ECC shifts RIGHT (-Y): Y_global = lane_ref_y - ECC
    def ecc(y_lane: float) -> float:
        return round(lane_ref_y - y_lane, 4)

    # IRC:6 Cl. 204.3 max kerb eccentricity for Class A (min 0.15m kerb + 0.25m half-tyre + 0.90m half-wheel_sp = 1.30m)
    cw_half = spec.cw_width_m / 2.0
    n_lanes_clsa = max(1, min(spec.lanes, 4))
    y_a_max = max(0.0, cw_half - 1.30)
    y_70r_e = max(0.0, cw_half - 1.20 - 1.395)  # 1.20m kerb clearance + 2.79/2 half 70R width
    if cross_group_name and cross_y_half is not None and cross_y_half > 0:
        y_a_max = min(y_a_max, max(0.0, cross_y_half - 0.95))
        y_70r_e = min(y_70r_e, max(0.0, cross_y_half - 1.00))

    # Build 1..4 Class A lanes packed from +Y kerb inward at IRC:6 3.50m c/c (maximizes outer girder eccentricity!)
    clsa_lane_names: list[str] = []
    llan_assign: dict[str, Any] = {}
    lid = 1
    if n_lanes_clsa == 1:
        y_positions = [y_a_max]
    else:
        y_positions = []
        for k in range(n_lanes_clsa):
            yk = round(y_a_max - k * 3.50, 4)
            yk = max(-y_a_max, min(y_a_max, yk))
            y_positions.append(yk)
    for k, yk in enumerate(y_positions, start=1):
        lname = f"LANE_A{k}"
        clsa_lane_names.append(lname)
        llan_assign[str(lid)] = make_lane(lname, ecc(yk), 1.80, auto_impact=True)
        lid += 1

    llan_assign[str(lid)] = make_lane("LANE_70R_E", ecc(+y_70r_e), 1.93, auto_impact=True)
    lid += 1
    llan_assign[str(lid)] = make_lane("LANE_70R_C", ecc(0.0), 1.93, auto_impact=True)
    lid += 1

    ll_cls_low = str(spec.live_load_class or "std").lower().strip()
    # IRC:6 Cl. 204.5: 385 MT Special Vehicle governs short/medium highway spans; exclude ultra-long 3-span cable-supported bridges
    # where 46-wheel PermitTruck batch search explodes solver runtime and multi-lane Class A/70R congestion governs.
    use_sv = (ll_cls_low in ("sv", "heavy", "special")) or (
        ll_cls_low not in ("light", "fob", "pedestrian", "nosv")
        and float(spec.cw_width_m or 0.0) >= 5.30
        and spec.bridge_type not in ("cs", "extra", "susp")
        and float(span_ref_m or 0.0) <= 95.0
    )
    if use_sv:
        llan_assign[str(lid)] = make_lane("LANE_SV_C", ecc(0.0), 3.00, auto_impact=False)
        lid += 1

    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/LLANid",
        {"Assign": llan_assign},
        f"LLANid {len(llan_assign)} lanes ({load_dist}, skew={skew_ang} deg, A_y={y_positions}, 70R_e={y_70r_e:.3f}m)",
    )

    mvhl_assign: dict[str, Any] = {
        "1": {"MVLD_CODE": 7, "VEHICLE_LOAD_NAME": "CLS_A", "VEHICLE_LOAD_NUM": 1, "STANDARD_CODE": "IRC:6-2000", "VEHICLE_TYPE_NAME": "Class A"},
        "2": {"MVLD_CODE": 7, "VEHICLE_LOAD_NAME": "CLS_70R", "VEHICLE_LOAD_NUM": 1, "STANDARD_CODE": "IRC:6-2000", "VEHICLE_TYPE_NAME": "Class 70R"},
    }
    if spec.footpath > 0:
        mvhl_assign["3"] = {
            "MVLD_CODE": 7, "VEHICLE_LOAD_NAME": "IRC_FOOT", "VEHICLE_LOAD_NUM": 1,
            "STANDARD_CODE": "IRC:6-2000", "VEHICLE_TYPE_NAME": "Footway",
            "VEH_IN": {"FOOTWAY": 4.0, "FOOTWAY_WIDTH": 1.5},
        }
    if use_sv:
        permit_loads = [
            {"AXLE_TYPE": "PM_F", "SPACING": 3.20, "EQUAL_J_NVSIDX": False},
            {"AXLE_TYPE": "PM_R", "SPACING": 1.37, "EQUAL_J_NVSIDX": False},
            {"AXLE_TYPE": "PM_R", "SPACING": 3.00, "EQUAL_J_NVSIDX": False},
        ] + [{"AXLE_TYPE": "TR_A", "SPACING": 1.50 if i < 19 else 0.0, "EQUAL_J_NVSIDX": False} for i in range(20)]
        mvhl_assign["4"] = {
            "MVLD_CODE": 7, "VEHICLE_LOAD_NAME": "IRC_SV_385MT", "VEHICLE_LOAD_NUM": 3,
            "STANDARD_CODE": "IRC:6-2000", "USER_LOAD_TYPE": "PermitTruck",
            "VEH_IN": {"PERMIT_LOAD": {
                "IMPACT_FACTOR": 0.0,
                "AXLE_TYPES": [
                    {"AXLE_TYPE": "PM_F", "EVENLY_DIST_LOAD": False, "SYMMETRIC_VEHICLE": True, "POINT_ITEMS": [{"POINT_LOAD": 30.0, "POINT_DIST": 0.90}]},
                    {"AXLE_TYPE": "PM_R", "EVENLY_DIST_LOAD": False, "SYMMETRIC_VEHICLE": True, "POINT_ITEMS": [{"POINT_LOAD": 50.0, "POINT_DIST": 0.90}]},
                    {"AXLE_TYPE": "TR_A", "EVENLY_DIST_LOAD": False, "SYMMETRIC_VEHICLE": True, "POINT_ITEMS": [{"POINT_LOAD": 45.0, "POINT_DIST": 0.55}, {"POINT_LOAD": 45.0, "POINT_DIST": 1.30}]},
                ],
                "PERMIT_LOADS": permit_loads,
            }},
        }
    push_and_log(mc, logs, "PUT", "/db/MVHL", {"Assign": mvhl_assign}, f"MVHL IRC:6 ({', '.join(v['VEHICLE_LOAD_NAME'] for v in mvhl_assign.values())})")

    # Quirk #4: Class 70R requires NUM_LOADED_LANES >= 2 in Civil NX INDIA IRC:6 validation
    mvld_70r_cw = max(2, spec.lanes)
    mvld_assign: dict[str, Any] = {
        "1": {
            "LCNAME": "MV_2L_CLSA",
            "DESC": f"IRC Class A ({n_lanes_clsa} lane)",
            "SCALE_FACTOR": [1.0, 0.9, 0.8, 0.8],
            "NUM_LOADED_LANES": n_lanes_clsa,
            "OPT_AUTO_LL": False,
            "OPT_LC_FOR_PERMIT_LOAD": False,
            "SUB_LOAD_ITEMS": [
                {
                    "SCALE_FACTOR": 1.0,
                    "MIN_NUM_LOADED_LANES": 1,
                    "MAX_NUM_LOADED_LANES": n_lanes_clsa,
                    "VEHICLE_CLASS_1": "CLS_A",
                    "SELECTED_LANES": clsa_lane_names,
                }
            ],
        },
        "2": {
            "LCNAME": "MV_1L_70R",
            "DESC": "IRC Class 70R",
            "SCALE_FACTOR": [1.0, 0.9, 0.8, 0.8],
            "NUM_LOADED_LANES": mvld_70r_cw,
            "OPT_AUTO_LL": False,
            "OPT_LC_FOR_PERMIT_LOAD": False,
            "SUB_LOAD_ITEMS": [
                {
                    "SCALE_FACTOR": 1.0,
                    "MIN_NUM_LOADED_LANES": 1,
                    "MAX_NUM_LOADED_LANES": 1,
                    "VEHICLE_CLASS_1": "CLS_70R",
                    "SELECTED_LANES": ["LANE_70R_E", "LANE_70R_C"],
                }
            ],
        },
    }
    ret_lcs = ["MV_2L_CLSA", "MV_1L_70R"]
    if use_sv:
        mvld_assign["3"] = {
            "LCNAME": "MV_SV_385MT",
            "DESC": "IRC:6 Cl.204.5 Special Vehicle 385 MT (No Impact)",
            "SCALE_FACTOR": [1.0, 0.9, 0.8, 0.8],
            "NUM_LOADED_LANES": mvld_70r_cw,
            "OPT_AUTO_LL": False,
            "OPT_LC_FOR_PERMIT_LOAD": False,
            "SUB_LOAD_ITEMS": [
                {
                    "SCALE_FACTOR": 1.0,
                    "MIN_NUM_LOADED_LANES": 1,
                    "MAX_NUM_LOADED_LANES": 1,
                    "VEHICLE_CLASS_1": "IRC_SV_385MT",
                    "SELECTED_LANES": ["LANE_SV_C"],
                }
            ],
        }
        ret_lcs.append("MV_SV_385MT")
    push_and_log(mc, logs, "PUT", "/db/MVLDid", {"Assign": mvld_assign}, f"MVLDid {', '.join(ret_lcs)}")
    return ret_lcs


def calc_elastomeric_bearing_stiffness(
    a_m: float = 0.50,
    b_m: float = 0.40,
    h_i_m: float = 0.012,
    n_layers: int = 4,
    g_mpa: float = 0.90,
) -> list[float]:
    """Compute IRC:83 Pt-II elastomeric bearing 6-DOF stiffness [Kv, Kh_y, Kh_x, Krx, Kry, Krz] (kN/m, kN-m/rad)."""
    te = max(0.02, h_i_m * n_layers)
    a_eff = a_m * b_m
    shape_s = a_eff / (2.0 * h_i_m * (a_m + b_m))
    k_bulk_mpa = 2000.0
    ec_mpa = 1.0 / (1.0 / (5.0 * g_mpa * (shape_s ** 2)) + 1.0 / k_bulk_mpa)
    kv = (ec_mpa * 1000.0) * a_eff / te
    kh = (g_mpa * 1000.0) * a_eff / te
    iyy = b_m * (a_m ** 3) / 12.0
    izz = a_m * (b_m ** 3) / 12.0
    kry = (ec_mpa * 1000.0) * iyy / te
    krz = (ec_mpa * 1000.0) * izz / te
    krx = (g_mpa * 1000.0) * (iyy + izz) / te
    return [round(kv, 1), round(kh, 1), round(kh, 1), round(krx, 1), round(kry, 1), round(krz, 1)]


def create_thermal_loads(
    mc: MidasConnector,
    spec: BridgeSpec,
    main_eids: list[int],
    btmp_items_by_eid: dict[int, list[dict[str, Any]]] | None,
    logs: list[dict[str, Any]],
    is_psc_section: bool = False,
) -> None:
    """Apply IRC:6 Uniform Thermal (+deltaT via /db/STMP) and IRC:6 Fig.17 Nonlinear Gradient (/db/BTMP)."""
    dt = max(5.0, float(spec.thermal_delta_t_c or 20.0))
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/STMP",
        {"Assign": {"1": {"LCNAME": "TEMP_POS", "TEMPER": round(dt, 2), "GROUP_NAME": ""}}},
        f"STMP uniform +{dt:.1f} C",
        fatal=False,
    )
    if btmp_items_by_eid:
        btmp_assign = {
            str(e): {
                "ITEMS": [{
                    "ID": 1,
                    "LCNAME": "TG_POS",
                    "GROUP_NAME": "",
                    "DIR": "LZ",
                    "REF": "Top",
                    "NUM": len(rows),
                    "bPSC": bool(is_psc_section),
                    "vSECTTMP": rows,
                }]
            }
            for e, rows in btmp_items_by_eid.items()
            if e in main_eids and rows
        }
        if btmp_assign:
            push_and_log(
                mc,
                logs,
                "PUT",
                "/db/BTMP",
                {"Assign": btmp_assign},
                f"BTMP IRC:6 Fig.17 positive thermal gradient ({len(btmp_assign)} elems, bPSC={is_psc_section})",
                fatal=False,
            )


def create_braking_wind_centrifugal(
    mc: MidasConnector,
    spec: BridgeSpec,
    main_eids: list[int],
    windward_eids: list[int],
    bmld_tmp: dict[int, list[dict[str, Any]]],
    exposed_h_m: float,
    n_lines_override: int | None = None,
) -> dict[str, float]:
    """Append IRC:6 Cl.211 Braking, Cl.209 Transverse Wind & Cl.212 Centrifugal (if curved) to bmld_tmp."""
    L_tot = max(1.0, sum(spec.span_lengths_m))
    n_g_lines = max(1, int(n_lines_override) if n_lines_override is not None else spec.nG)
    # Braking (IRC:6 Cl. 211): 20% first train (1000 kN 70R) + 10% second train (554 kN) if >=2 lanes + 5% per extra lane
    if spec.lanes <= 1:
        brk_kn = 0.20 * 554.0
    elif spec.lanes == 2:
        brk_kn = 0.20 * 1000.0
    else:
        brk_kn = 0.20 * 1000.0 + 0.10 * 554.0 + 0.05 * 554.0 * max(0, spec.lanes - 2)
    w_brk_per_g = round(brk_kn / (n_g_lines * L_tot), 4)

    # Transverse Wind (IRC:6 Cl. 209): Pz = 0.0006 * Vb^2 * k^2 (k~0.85 for H~8-10m), G=2.0, CD=1.3
    vb = max(33.0, float(spec.wind_vb_mps or 39.0))
    pz_kpa = 0.0006 * (vb ** 2) * (0.85 ** 2)
    cd = 1.6 if spec.bridge_type == "truss" else 1.3
    w_wind = round(pz_kpa * max(1.0, exposed_h_m) * 2.0 * cd, 4)

    def _add(eids: list[int], lc: str, direc: str, val: float) -> None:
        for e in eids:
            lst = bmld_tmp.setdefault(e, [])
            lst.append({
                "ID": len(lst) + 1, "LCNAME": lc, "GROUP_NAME": "",
                "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": direc,
                "USE_PROJECTION": False, "USE_ECCEN": False,
                "D": [0, 1, 0, 0], "P": [val, val, 0, 0],
            })

    _add(main_eids, "BRK_LONG", "GX", w_brk_per_g)
    _add(windward_eids or main_eids, "WIND_TRANS", "GY", w_wind)

    cent_kn = 0.0
    if spec.curve_radius_m and spec.curve_radius_m > 10.0:
        c_fac = (spec.design_speed_kmh ** 2) / (127.0 * spec.curve_radius_m)
        cent_kn = round(1000.0 * c_fac, 2)
        w_cent_per_g = round(cent_kn / (n_g_lines * L_tot), 4)
        _add(main_eids, "CENT_TRANS", "GY", w_cent_per_g)

    return {
        "braking_total_kN": round(brk_kn, 2),
        "wind_total_kN": round(w_wind * L_tot, 2),
        "centrifugal_total_kN": cent_kn,
    }


def create_seismic_eigen(
    mc: MidasConnector,
    spec: BridgeSpec,
    static_mass_lcs: list[str],
    r_factor: float,
    logs: list[dict[str, Any]],
) -> None:
    """Create LTOM (non-self-weight dead loads only; STYP SMASS=1 handles self-weight), 12-mode EIGV, SPFC & SPLC XYZ."""
    # Filter pure BODF self-weight cases because STYP (bSELFWEIGHT=True, SMASS=1) converts self-weight directly
    non_sw_lcs = [lc for lc in static_mass_lcs if lc not in ("DL_SW", "SW_STEEL", "SW_GIRDER")]
    if non_sw_lcs:
        push_and_log(
            mc,
            logs,
            "PUT",
            "/db/LTOM",
            {
                "Assign": {
                    "1": {
                        "DIR": "XYZ",
                        "bNODAL": True,
                        "bBEAM": True,
                        "bFLOOR": True,
                        "bPRES": True,
                        "GRAV": 9.806,
                        "vLC": [{"LCNAME": lc, "FACTOR": 1.0} for lc in non_sw_lcs],
                    }
                }
            },
            f"LTOM mass from {non_sw_lcs} (self-weight via STYP SMASS=1)",
        )
    n_modes = max(int(getattr(spec, "eigv_modes", 42) or 42), 36 + 6 * max(0, spec.spans - 1))
    n_modes = min(96, n_modes)
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/EIGV",
        {"Assign": {"1": {"TYPE": "LANCZOS", "iFREQ": n_modes, "bMINMAX": False, "FRMIN": 0, "FRMAX": 0, "bSTRUM": False}}},
        f"EIGV Lanczos {n_modes} SSI modes",
    )
    zone_map = {2: 0, 3: 1, 4: 2, 5: 3}
    soil_map = {"rock": 0, "dense": 0, "medium": 1, "soft": 2}
    sz = zone_map.get(spec.zone, 2)
    sc = soil_map.get(spec.soil_key, 1)
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/SPFC",
        {
            "Assign": {
                "1": {
                    "NAME": f"RS_IRC_Z{spec.zone}",
                    "iTYPE": 1,
                    "DRATIO": 0.05,
                    "DESC": f"IRC:SP:114-2018 Zone {spec.zone} {spec.soil_key} I={spec.imp} R={r_factor}",
                    "iMETHOD": 0,
                    "SCALE": 1,
                    "GRAV": 9.806,
                    "STR": {"SPEC_CODE": "IRC:SP:114-2018"},
                    "OPT": {"SOILCLASS": sc, "iSEISZONE": sz},
                    "VAL": {"DP": 5.0, "PERIOD": 6, "IE": spec.imp, "R_": r_factor, "DPFAC": 1},
                    "CALC_OPT": True,
                }
            }
        },
        f"SPFC IRC:SP:114-2018 Zone {spec.zone}, Soil={spec.soil_key}, R={r_factor}",
    )
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/SPLC",
        {
            "Assign": {
                "1": {
                    "NAME": "RS_EQX",
                    "DIR": "XY",
                    "ANGLE": 0,
                    "SCALE": 1.0,
                    "PMFT": 1.0,
                    "INTERP": "LINEAR",
                    "aFUNCNAME": [f"RS_IRC_Z{spec.zone}"],
                    "DESC": "Longitudinal Seismic X",
                    "bDAMP": False,
                    "bCDAMP": False,
                    "COMTYPE": "CQC",
                    "bADDSIGN": False,
                    "iSIGNTYPE": 0,
                    "bMODE": False,
                },
                "2": {
                    "NAME": "RS_EQY",
                    "DIR": "XY",
                    "ANGLE": 90,
                    "SCALE": 1.0,
                    "PMFT": 1.0,
                    "INTERP": "LINEAR",
                    "aFUNCNAME": [f"RS_IRC_Z{spec.zone}"],
                    "DESC": "Transverse Seismic Y",
                    "bDAMP": False,
                    "bCDAMP": False,
                    "COMTYPE": "CQC",
                    "bADDSIGN": False,
                    "iSIGNTYPE": 0,
                    "bMODE": False,
                },
                "3": {
                    "NAME": "RS_EQZ",
                    "DIR": "Z",
                    "ANGLE": 0,
                    "SCALE": 0.6667,
                    "PMFT": 1.0,
                    "INTERP": "LINEAR",
                    "aFUNCNAME": [f"RS_IRC_Z{spec.zone}"],
                    "DESC": "Vertical Seismic Av = 2/3 Ah (IRC:SP:114)",
                    "bDAMP": False,
                    "bCDAMP": False,
                    "COMTYPE": "CQC",
                    "bADDSIGN": False,
                    "iSIGNTYPE": 0,
                    "bMODE": False,
                },
            }
        },
        "SPLC RS_EQX, RS_EQY & RS_EQZ (2/3 Ah, CQC)",
    )


def create_codes_and_combos(
    mc: MidasConnector,
    has_cs: bool,
    final_stage_name: str,
    is_steel_comp: bool,
    dl_lcs: list[tuple[str, float]],
    logs: list[dict[str, Any]],
    has_ps: bool = False,
    has_thermal: bool = False,
    has_braking: bool = False,
    has_wind: bool = False,
    has_sv: bool = False,
    has_earth: bool = False,
    has_water: bool = False,
    has_jackup: bool = False,
) -> None:
    """Create STCT (bCALC_CSP=True), DSTL/DCON, and IRC:6 Annex B ULS/SLS/Seismic (100+30+30%) load combinations."""
    if has_cs:
        push_and_log(
            mc,
            logs,
            "PUT",
            "/db/STCT",
            {
                "Assign": {
                    "1": {
                        "bLAST_FINAL": True,
                        "FINAL_STAGE": final_stage_name,
                        "CPFC": "Internal",
                        "bEXT_REPL": False,
                        "bCALC_CFF": False,
                        "bCALC_CSP": True,
                        "bAPPLY_IMF": False,
                        "bCONV": False,
                        "bTRUSS": False,
                        "bBEAM": False,
                        "bITD": False,
                        "ITD": "",
                        "GROUP": "",
                        "bSAVE_OCS": True,
                        "bLFFC": False,
                        "LFFGR": "",
                        "bCAMBER": False,
                        "bSELFCONS": False,
                        "bCHANGE_CABLE": False,
                        "iINC_NLA": 0,
                        "iNLA_TYPE": 0,
                        "bIEMF": False,
                    }
                }
            },
            f"STCT Final={final_stage_name}, bCALC_CSP=True, bSAVE_OCS=True",
            fatal=False,
        )

    push_and_log(mc, logs, "PUT", "/db/DSTL", {"Assign": {"1": {"DGNCODE": "IRC:24-2010"}}}, "DSTL IRC:24-2010", fatal=False)
    push_and_log(mc, logs, "PUT", "/db/DCON", {"Assign": {"1": {"DGNCODE": "IRC:112-2020"}}}, "DCON IRC:112-2020", fatal=False)

    def perm_terms(factor_dl: float, factor_wc: float, factor_cb: float | None = None) -> list[dict[str, Any]]:
        f_cb = factor_dl if factor_cb is None else factor_cb
        if has_cs:
            return [{"ANAL": "CS", "LCNAME": "Summation", "FACTOR": factor_dl}]
        terms = []
        for lc, f_mult in dl_lcs:
            if "SIDL_WC" in lc:
                fac = factor_wc
            elif "SIDL_CB" in lc:
                fac = f_cb
            elif "FILL" in lc or "SIDL" in lc:
                fac = factor_wc
            elif "EARTH" in lc:
                fac = f_mult if factor_dl > 1.1 else 1.0
            elif "PS_" in lc:
                fac = 1.0
            else:
                fac = factor_dl
            terms.append({"ANAL": "ST", "LCNAME": lc, "FACTOR": fac})
        return terms

    uls_extra: list[dict[str, Any]] = []
    if has_braking:
        uls_extra.append({"ANAL": "ST", "LCNAME": "BRK_LONG", "FACTOR": 1.15})
    if has_thermal:
        uls_extra.append({"ANAL": "ST", "LCNAME": "TEMP_POS", "FACTOR": 0.90})
    if has_earth:
        uls_extra.append({"ANAL": "ST", "LCNAME": "EARTH_EP", "FACTOR": 1.50})
    if has_water:
        uls_extra.append({"ANAL": "ST", "LCNAME": "WATER_CURR", "FACTOR": 1.00})

    eq_sub_extra: list[dict[str, Any]] = []
    if has_earth:
        eq_sub_extra.append({"ANAL": "ST", "LCNAME": "EARTH_EP", "FACTOR": 1.00})
    if has_water:
        eq_sub_extra.append({"ANAL": "ST", "LCNAME": "WATER_CURR", "FACTOR": 1.00})

    sls_rare_extra: list[dict[str, Any]] = [{"ANAL": "ST", "LCNAME": "TEMP_POS", "FACTOR": 0.60}] if has_thermal else []
    sls_freq_extra: list[dict[str, Any]] = [{"ANAL": "ST", "LCNAME": "TEMP_POS", "FACTOR": 0.50}] if has_thermal else []
    if has_earth:
        sls_rare_extra.append({"ANAL": "ST", "LCNAME": "EARTH_EP", "FACTOR": 1.00})
        sls_freq_extra.append({"ANAL": "ST", "LCNAME": "EARTH_EP", "FACTOR": 1.00})
    if has_water:
        sls_rare_extra.append({"ANAL": "ST", "LCNAME": "WATER_CURR", "FACTOR": 1.00})
        sls_freq_extra.append({"ANAL": "ST", "LCNAME": "WATER_CURR", "FACTOR": 1.00})

    lcom_assign: dict[str, Any] = {
        "1": {"NAME": "ULS_CLSA", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Class A", "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "MV", "LCNAME": "MV_2L_CLSA", "FACTOR": 1.50}] + uls_extra},
        "2": {"NAME": "ULS_70R", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Class 70R", "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 1.50}] + uls_extra},
        "3": {"NAME": "ULS_EQX", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Seismic X (1.0X+0.3Y+0.3Z)", "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 0.20}, {"ANAL": "RS", "LCNAME": "RS_EQX", "FACTOR": 1.50}, {"ANAL": "RS", "LCNAME": "RS_EQY", "FACTOR": 0.45}, {"ANAL": "RS", "LCNAME": "RS_EQZ", "FACTOR": 0.45}] + eq_sub_extra},
        "4": {"NAME": "ULS_EQY", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Seismic Y (0.3X+1.0Y+0.3Z)", "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 0.20}, {"ANAL": "RS", "LCNAME": "RS_EQX", "FACTOR": 0.45}, {"ANAL": "RS", "LCNAME": "RS_EQY", "FACTOR": 1.50}, {"ANAL": "RS", "LCNAME": "RS_EQZ", "FACTOR": 0.45}] + eq_sub_extra},
        "5": {"NAME": "SLS_CLSA", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 SLS Rare Class A", "vCOMB": perm_terms(1.00, 1.20, 1.00) + [{"ANAL": "MV", "LCNAME": "MV_2L_CLSA", "FACTOR": 1.00}] + sls_rare_extra},
        "6": {"NAME": "SLS_70R", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 SLS Rare Class 70R", "vCOMB": perm_terms(1.00, 1.20, 1.00) + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 1.00}] + sls_rare_extra},
        "7": {"NAME": "SLS_FREQ_70R", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 SLS Frequent 70R", "vCOMB": perm_terms(1.00, 1.00, 1.00) + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 0.75}] + sls_freq_extra},
        "8": {"NAME": "SLS_QP", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 SLS Quasi-Permanent", "vCOMB": perm_terms(1.00, 1.00, 1.00) + sls_freq_extra},
    }
    env_items = [
        {"ANAL": "CB", "LCNAME": "ULS_CLSA", "FACTOR": 1.0},
        {"ANAL": "CB", "LCNAME": "ULS_70R", "FACTOR": 1.0},
        {"ANAL": "CB", "LCNAME": "ULS_EQX", "FACTOR": 1.0},
        {"ANAL": "CB", "LCNAME": "ULS_EQY", "FACTOR": 1.0},
    ]
    next_id = 9
    if has_wind:
        lcom_assign[str(next_id)] = {
            "NAME": "ULS_WIND", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Wind Leading",
            "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "ST", "LCNAME": "WIND_TRANS", "FACTOR": 1.50}, {"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 1.15}] + eq_sub_extra,
        }
        env_items.append({"ANAL": "CB", "LCNAME": "ULS_WIND", "FACTOR": 1.0})
        next_id += 1
    if has_sv:
        lcom_assign[str(next_id)] = {
            "NAME": "ULS_SV", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 Cl.204.5 ULS Special Vehicle 385 MT",
            "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "MV", "LCNAME": "MV_SV_385MT", "FACTOR": 1.15}],
        }
        env_items.append({"ANAL": "CB", "LCNAME": "ULS_SV", "FACTOR": 1.0})
        next_id += 1
    if has_jackup:
        lcom_assign[str(next_id)] = {
            "NAME": "ULS_JACKUP", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "Hydraulic Jack-Up Bearing Replacement (End Diaphragm)",
            "vCOMB": perm_terms(1.35, 1.35, 1.35) + [{"ANAL": "ST", "LCNAME": "JACK_UP", "FACTOR": 1.50}],
        }
        next_id += 1
    lcom_assign[str(next_id)] = {"NAME": "ENV_ULS", "ACTIVE": "ACTIVE", "iTYPE": 1, "DESC": "ULS Envelope", "vCOMB": env_items}

    push_and_log(mc, logs, "PUT", "/db/LCOM-GEN", {"Assign": lcom_assign}, f"LCOM-GEN {len(lcom_assign)} IRC:6 Annex B combinations", fatal=False)

    if is_steel_comp:
        lcom_stl = {
            "Assign": {
                "1": {"NAME": "CSG_ULS_70R", "ACTIVE": "STRENGTH", "iTYPE": 0, "DESC": "CSG ULS 70R", "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 1.50}]},
                "2": {"NAME": "CSG_ULS_CLSA", "ACTIVE": "STRENGTH", "iTYPE": 0, "DESC": "CSG ULS Class A", "vCOMB": perm_terms(1.35, 1.75, 1.35) + [{"ANAL": "MV", "LCNAME": "MV_2L_CLSA", "FACTOR": 1.50}]},
                "3": {"NAME": "CSG_SLS_70R", "ACTIVE": "SERVICE", "iTYPE": 0, "DESC": "CSG SLS 70R", "vCOMB": perm_terms(1.00, 1.20, 1.00) + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 1.00}]},
            }
        }
        push_and_log(mc, logs, "PUT", "/db/LCOM-STLCOMP", lcom_stl, "LCOM-STLCOMP 3 composite combinations", fatal=False)


def create_bearings_and_supports(
    mc: MidasConnector,
    top_nodes: list[tuple[int, int, float, float, float]],  # (gid_top_node, brg_top_node, x, y, z_brg_top)
    z_brg_bot: float,
    support_line_fixed: list[bool],  # True if fixed longitudinally in global X (e.g. A2=True, A1=False)
    guided_mid_flags: list[bool],    # True if transversely restrained (Y fixed)
    logs: list[dict[str, Any]],
    extra_nodes: dict[str, dict[str, float]] | None = None,
    bearing_type: str = "auto",
) -> tuple[list[int], list[int]]:
    """Create bearing top/bot nodes, CONS, RIGD, GEN ELNK bearings (POT-PTFE or IRC:83 Elastomeric).
    Returns (brg_bot_node_ids, brg_top_and_bot_all_ids).
    """
    nodes_add: dict[str, dict[str, float]] = {}
    cons_assign: dict[str, Any] = {}
    rigd_assign: dict[str, Any] = {}
    elnk_assign: dict[str, Any] = {}
    sup_nodes: list[int] = []
    all_brg_nodes: list[int] = []

    is_elast = str(bearing_type or "").lower() == "elastomeric"
    elast_sdr = calc_elastomeric_bearing_stiffness(0.50, 0.40, 0.012, 4, 0.90) if is_elast else None
    k_fix, k_free = 1.0e7, 10.0
    for idx, (master_nid, brg_top_nid, bx, by, zb_top) in enumerate(top_nodes, start=1):
        brg_bot_nid = brg_top_nid + 100
        nodes_add[str(brg_top_nid)] = {"X": round(bx, 6), "Y": round(by, 6), "Z": round(zb_top, 6)}
        nodes_add[str(brg_bot_nid)] = {"X": round(bx, 6), "Y": round(by, 6), "Z": round(z_brg_bot, 6)}
        sup_nodes.append(brg_bot_nid)
        all_brg_nodes.extend([brg_top_nid, brg_bot_nid])

        cons_assign[str(brg_bot_nid)] = {"ITEMS": [{"ID": 1, "GROUP_NAME": "SUP_FIXED", "CONSTRAINT": "1111110"}]}
        rigd_assign[str(master_nid)] = {"ITEMS": [{"ID": 1, "GROUP_NAME": "RIG_BRG", "DOF": 111111, "S_NODE": [brg_top_nid]}]}

        fix_x = support_line_fixed[idx - 1]
        fix_y = guided_mid_flags[idx - 1]
        # Vertical link (bot -> top): SDx = Vertical (+Z), SDy = Transverse (-Y), SDz = Longitudinal (+X)
        if elast_sdr is not None:
            sdr = [elast_sdr[0], elast_sdr[1], elast_sdr[2], elast_sdr[3], elast_sdr[4], elast_sdr[5]]
        else:
            sdr = [k_fix, k_fix if fix_y else k_free, k_fix if fix_x else k_free, 0.0, 0.0, 0.0]
        elnk_assign[str(idx)] = {
            "NODE": [brg_bot_nid, brg_top_nid],
            "LINK": "GEN",
            "ANGLE": 0,
            "BNGR_NAME": "ELNK_BRG",
            "SDR": sdr,
            "R_S": [False] * 6,
            "bSHEAR": is_elast,
            "DR": [0.5, 0.5],
        }

    if extra_nodes:
        nodes_add.update(extra_nodes)
    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes_add}, f"Added {len(nodes_add)} bearing/extra nodes")
    push_and_log(mc, logs, "PUT", "/db/CONS", {"Assign": cons_assign}, f"CONS fixed bases at {len(sup_nodes)} bearings")
    push_and_log(mc, logs, "PUT", "/db/RIGD", {"Assign": rigd_assign}, f"RIGD rigid links x{len(rigd_assign)}")
    push_and_log(mc, logs, "PUT", "/db/ELNK", {"Assign": elnk_assign}, f"ELNK {'Elastomeric (IRC:83)' if is_elast else 'POT-PTFE'} bearings x{len(elnk_assign)}")
    return sup_nodes, all_brg_nodes


def query_table(
    mc: MidasConnector,
    table_type: str,
    keys: list[int] | list[str],
    load_cases: list[str],
    opt_cs: bool = False,
    disp_opt: str | None = None,
    modes: list[str] | None = None,
) -> dict[str, Any]:
    arg: dict[str, Any] = {
        "TABLE_NAME": f"TBL_{table_type}",
        "TABLE_TYPE": table_type,
        "UNIT": {"FORCE": "KN", "DIST": "M"},
        "STYLES": {"FORMAT": "Fixed", "PLACE": 5},
    }
    if keys:
        arg["NODE_ELEMS"] = {"KEYS": keys}
    if load_cases:
        arg["LOAD_CASE_NAMES"] = load_cases
    if opt_cs:
        arg["OPT_CS"] = True
    if disp_opt:
        arg["DISP_OPT"] = disp_opt
    if modes:
        arg["MODES"] = modes
    return mc.post_table(arg)


def to_float(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def table_rows(resp: dict[str, Any], table_name: str) -> tuple[list[str], list[list[Any]]]:
    if not resp.get("ok") or not isinstance(resp.get("data"), dict):
        return [], []
    d = resp["data"]
    for cand in (table_name, f"TBL_{table_name}", next(iter(d.keys()), "")):
        blk = d.get(cand)
        if isinstance(blk, dict) and "HEAD" in blk and "DATA" in blk:
            return list(blk["HEAD"]), list(blk["DATA"])
    return [], []


def extract_footing_spring_resultants(
    mc: MidasConnector,
    spring_nodes_uv: list[list[float]],
) -> dict[str, Any]:
    """Query MIDAS Civil NX REACTIONG on footing Winkler spring nodes and integrate (P, Mx, My, H, min_fz)."""
    out: dict[str, Any] = {
        "has_data": False,
        "P_sls_norm": 0.0,
        "Mx_sls_norm": 0.0,
        "My_sls_norm": 0.0,
        "H_sls_norm": 0.0,
        "P_sls_seis": 0.0,
        "Mx_sls_seis": 0.0,
        "My_sls_seis": 0.0,
        "H_sls_seis": 0.0,
        "P_uls": 0.0,
        "min_spring_fz_sls": 99999.0,
    }
    if not spring_nodes_uv:
        return out
    uv_by_nid: dict[int, tuple[float, float]] = {}
    nids: list[int] = []
    for item in spring_nodes_uv:
        if len(item) >= 3:
            nid = int(item[0])
            uv_by_nid[nid] = (float(item[1]), float(item[2]))
            nids.append(nid)
    if not nids:
        return out
    r = query_table(
        mc,
        "REACTIONG",
        nids,
        [
            "SLS_70R(CB:max)", "SLS_70R(CB:min)",
            "SLS_CLSA(CB:max)", "SLS_CLSA(CB:min)",
            "ULS_70R(CB:max)", "ULS_70R(CB:min)",
            "ULS_EQX(CB:max)", "ULS_EQX(CB:min)",
            "ULS_EQY(CB:max)", "ULS_EQY(CB:min)",
        ],
    )
    hd, dt = table_rows(r, "REACTIONG")
    if not dt or "Node" not in hd or "Load" not in hd or "FZ" not in hd:
        return out
    ni = hd.index("Node")
    li = hd.index("Load")
    fxi = hd.index("FX") if "FX" in hd else -1
    fyi = hd.index("FY") if "FY" in hd else -1
    fzi = hd.index("FZ")

    by_lc: dict[str, dict[str, float]] = {}
    for rw in dt:
        nid = int(to_float(rw[ni]) or 0)
        if nid not in uv_by_nid:
            continue
        lc = str(rw[li])
        fx = to_float(rw[fxi]) or 0.0 if fxi >= 0 else 0.0
        fy = to_float(rw[fyi]) or 0.0 if fyi >= 0 else 0.0
        fz = to_float(rw[fzi]) or 0.0
        u_i, v_i = uv_by_nid[nid]
        acc = by_lc.setdefault(lc, {"fz": 0.0, "fx": 0.0, "fy": 0.0, "mx": 0.0, "my": 0.0, "min_fz": 99999.0})
        acc["fz"] += fz
        acc["fx"] += fx
        acc["fy"] += fy
        acc["mx"] += fz * u_i
        acc["my"] += fz * v_i
        acc["min_fz"] = min(acc["min_fz"], fz)

    if not by_lc:
        return out
    out["has_data"] = True
    for lc, acc in by_lc.items():
        p_val = max(0.0, acc["fz"])
        h_val = math.hypot(acc["fx"], acc["fy"])
        mx_val = abs(acc["mx"])
        my_val = abs(acc["my"])
        if "SLS_" in lc:
            out["P_sls_norm"] = max(out["P_sls_norm"], p_val)
            out["Mx_sls_norm"] = max(out["Mx_sls_norm"], mx_val)
            out["My_sls_norm"] = max(out["My_sls_norm"], my_val)
            out["H_sls_norm"] = max(out["H_sls_norm"], h_val)
            out["min_spring_fz_sls"] = min(out["min_spring_fz_sls"], acc["min_fz"])
        elif "EQ" in lc:
            # Scale ULS seismic combo reactions back to SLS seismic (IRC:6 factor 1.50)
            sf = 1.0 / 1.50
            out["P_sls_seis"] = max(out["P_sls_seis"], p_val * sf)
            out["Mx_sls_seis"] = max(out["Mx_sls_seis"], mx_val * sf)
            out["My_sls_seis"] = max(out["My_sls_seis"], my_val * sf)
            out["H_sls_seis"] = max(out["H_sls_seis"], h_val * sf)
            out["P_uls"] = max(out["P_uls"], p_val)
        elif "ULS_" in lc:
            out["P_uls"] = max(out["P_uls"], p_val)
    return out


def evaluate_open_raft_foundation(
    *,
    side: str,  # "pier" or "abutment"
    fnd_kind: str,  # "open" or "raft"
    B_m: float,
    L_m: float,
    t_cap_m: float,
    P_sls_norm_kN: float,
    Mx_sls_norm_kNm: float,
    My_sls_norm_kNm: float,
    H_sls_norm_kN: float,
    P_sls_seis_kN: float,
    Mx_sls_seis_kNm: float,
    My_sls_seis_kNm: float,
    H_sls_seis_kN: float,
    P_uls_kN: float,
    M_uls_kNm: float,
    soil_key: str,
    sbc_kpa: float,
    is_river: bool,
    fck_s: float,
    col_b_m: float,
    col_l_m: float,
    is_circ_col: bool = False,
    n_cols: int = 1,
    M_res_norm_override_kNm: float | None = None,
    M_res_seis_override_kNm: float | None = None,
    min_spring_fz_sls: float | None = None,
    component_tag: str = "Foundation",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Full IRC:78 / IS:6403 / IRC:112 Open Footing & Raft Check:
      1. Eccentric Bearing Pressure qmax = P/A * (1 + 6ex/B + 6ey/L) vs 1.00*SBC (Normal) & 1.25*SBC (Seismic ONLY)
      2. Uplift / Base Tension Check qmin >= 0 (Normal SLS) & core limit (Seismic)
      3. Sliding FS using real soil friction tan(2/3*phi) + 0.5*c_a (NO hardcoded 0.5 in soft clay!)
      4. Overturning FS (Normal >= 2.0, Seismic >= 1.5)
      5. Two-Way Punching Shear (IRC:112-2020 Cl. 10.4 with 80*rho*fck & eccentricity beta)
    """
    B = max(1.5, float(B_m))
    L = max(2.0, float(L_m))
    t_f = max(0.5, float(t_cap_m))
    A = B * L
    sp = soil_scaled_params(soil_key, sbc_kpa)
    sbc_norm = max(50.0, float(sbc_kpa or sp["sbc"]))
    sbc_seis = round(1.25 * sbc_norm, 1)  # IRC:78 Cl. 706.3.3.1 — +25% ONLY for Seismic!

    # Normal SLS Bearing & Uplift
    P_n = max(1.0, float(P_sls_norm_kN))
    Mx_n = abs(float(Mx_sls_norm_kNm))
    My_n = abs(float(My_sls_norm_kNm))
    e_bn = Mx_n / P_n
    e_ln = My_n / P_n
    ecc_ratio_n = 6.0 * e_bn / B + 6.0 * e_ln / L
    q_avg_n = P_n / A
    q_max_n = q_avg_n * (1.0 + ecc_ratio_n)
    q_min_n = q_avg_n * (1.0 - ecc_ratio_n)
    # If core exceeded (uplift), cracked linear contact pressure amplifies peak toe bearing
    if ecc_ratio_n > 1.0:
        b_eff_cr = max(0.25 * B, 1.5 * max(0.1 * B, 0.5 * B - e_bn))
        q_max_n = max(q_max_n, (2.0 * P_n) / (3.0 * max(0.25 * B, 0.5 * B - e_bn) * L) if e_bn < 0.45 * B else q_max_n * 1.35)
    dc_bear_norm = q_max_n / sbc_norm

    # Seismic SLS Bearing & Uplift
    P_s = max(1.0, float(P_sls_seis_kN if P_sls_seis_kN > 10.0 else P_n))
    Mx_s = abs(float(Mx_sls_seis_kNm))
    My_s = abs(float(My_sls_seis_kNm))
    e_bs = Mx_s / P_s
    e_ls = My_s / P_s
    ecc_ratio_s = 6.0 * e_bs / B + 6.0 * e_ls / L
    q_avg_s = P_s / A
    q_max_s = q_avg_s * (1.0 + ecc_ratio_s)
    q_min_s = q_avg_s * (1.0 - ecc_ratio_s)
    dc_bear_seis = q_max_s / sbc_seis

    # Uplift check: Normal must have q_min >= 0 (ecc_ratio_n <= 1.0); Seismic allows up to e/B <= 1/3 (ecc_ratio_s <= 2.0)
    dc_uplift_n = ecc_ratio_n
    dc_uplift_s = ecc_ratio_s / 2.0
    if min_spring_fz_sls is not None and min_spring_fz_sls < -1.0:
        dc_uplift_n = max(dc_uplift_n, 1.05)
    dc_uplift = max(dc_uplift_n, dc_uplift_s)

    # Sliding Check (IRC:78 Cl. 706.3.2) using real soil phi & cohesion (submerged effective weight if river)
    buoy_fac = 0.85 if is_river else 1.0
    mu_soil = min(0.60, math.tan(math.radians((2.0 / 3.0) * sp["phi"])))
    c_adh = min(75.0, 0.50 * sp["c"])
    r_slide_n = mu_soil * (P_n * buoy_fac) + c_adh * A
    r_slide_s = mu_soil * (P_s * buoy_fac) + c_adh * A
    H_n = max(0.0, abs(float(H_sls_norm_kN)))
    H_s = max(0.0, abs(float(H_sls_seis_kN)))
    fs_slide_n = (r_slide_n / H_n) if H_n > 1.0 else 9.99
    fs_slide_s = (r_slide_s / H_s) if H_s > 1.0 else 9.99
    dc_slide_n = (1.50 / max(0.05, fs_slide_n)) if H_n > 1.0 else 0.10
    dc_slide_s = (1.25 / max(0.05, fs_slide_s)) if H_s > 1.0 else 0.10
    dc_slide = max(dc_slide_n, dc_slide_s)

    # Overturning Check (IRC:78 Cl. 706.3.1)
    m_res_n = float(M_res_norm_override_kNm) if M_res_norm_override_kNm is not None else (P_n * buoy_fac * 0.5 * B)
    m_res_s = float(M_res_seis_override_kNm) if M_res_seis_override_kNm is not None else (P_s * buoy_fac * 0.5 * B)
    fs_ot_n = (m_res_n / Mx_n) if Mx_n > 1.0 else 9.99
    fs_ot_s = (m_res_s / Mx_s) if Mx_s > 1.0 else 9.99
    dc_ot_n = (2.00 / max(0.05, fs_ot_n)) if Mx_n > 1.0 else 0.10
    dc_ot_s = (1.50 / max(0.05, fs_ot_s)) if Mx_s > 1.0 else 0.10
    dc_ot = max(dc_ot_n, dc_ot_s)

    # Two-Way Punching Shear (IRC:112-2020 Cl. 10.4, exact 80*rho*fck!)
    d_mm = max(300.0, t_f * 1000.0 - 90.0)
    d_m = d_mm / 1000.0
    n_c = max(1, int(n_cols))
    p_col_uls = max(0.0, float(P_uls_kN if P_uls_kN > 10.0 else 1.40 * P_n)) / n_c
    m_col_uls = abs(float(M_uls_kNm if M_uls_kNm > 1.0 else 1.40 * Mx_n)) / n_c
    q_u_avg = max(0.0, float(P_uls_kN if P_uls_kN > 10.0 else 1.40 * P_n)) / A
    if is_circ_col:
        u1_m = math.pi * (col_b_m + 4.0 * d_m)
        a_u1 = min(A / n_c, math.pi * ((col_b_m + 4.0 * d_m) ** 2) / 4.0)
    else:
        u1_m = 2.0 * (col_b_m + col_l_m) + 4.0 * math.pi * d_m
        a_u1 = min(A / n_c, col_b_m * col_l_m + 2.0 * (col_b_m + col_l_m) * (2.0 * d_m) + math.pi * ((2.0 * d_m) ** 2))
    v_ed_kn = max(0.0, p_col_uls - q_u_avg * a_u1)
    beta_p = min(1.50, max(1.15, 1.0 + 0.6 * m_col_uls / max(1.0, p_col_uls * max(0.5, col_b_m + 2.0 * d_m))))
    v_ed_mpa = (beta_p * v_ed_kn * 1000.0) / max(1.0, (u1_m * 1000.0) * d_mm)
    k_sz = min(2.0, 1.0 + math.sqrt(200.0 / d_mm))
    rho_l = 0.0040
    v_rdc_mpa = max(
        0.12 * k_sz * ((80.0 * rho_l * max(20.0, fck_s)) ** (1.0 / 3.0)),
        0.031 * (k_sz ** 1.5) * math.sqrt(max(20.0, fck_s)),
    )
    dc_punch = v_ed_mpa / max(0.10, v_rdc_mpa)

    dc_gov = round(max(dc_bear_norm, dc_bear_seis, dc_uplift, dc_slide, dc_ot, dc_punch), 3)
    kind_lbl = "Raft" if "raft" in fnd_kind.lower() else "Open Footing"
    side_lbl = "Pier" if side == "pier" else "Abutment"
    chk_id = "pier_foundation" if side == "pier" else "abut_foundation"
    grp_lbl = "Pier Foundation (IRC:78)" if side == "pier" else "Abutment Foundation (A1 & A2, IRC:78)"

    detail = {
        "kind": fnd_kind,
        "B_m": round(B, 2),
        "L_m": round(L, 2),
        "t_m": round(t_f, 2),
        "P_sls_norm_kN": round(P_n, 1),
        "Mx_sls_norm_kNm": round(Mx_n, 1),
        "My_sls_norm_kNm": round(My_n, 1),
        "q_max_norm_kPa": round(q_max_n, 1),
        "q_min_norm_kPa": round(q_min_n, 1),
        "sbc_norm_kPa": round(sbc_norm, 1),
        "q_max_seis_kPa": round(q_max_s, 1),
        "q_min_seis_kPa": round(q_min_s, 1),
        "sbc_seis_kPa": round(sbc_seis, 1),
        "fs_slide_norm": round(fs_slide_n, 2),
        "fs_slide_seis": round(fs_slide_s, 2),
        "fs_ot_norm": round(fs_ot_n, 2),
        "fs_ot_seis": round(fs_ot_s, 2),
        "v_Ed_punch_MPa": round(v_ed_mpa, 3),
        "v_Rdc_punch_MPa": round(v_rdc_mpa, 3),
        "dc_bear_norm": round(dc_bear_norm, 3),
        "dc_bear_seis": round(dc_bear_seis, 3),
        "dc_uplift": round(dc_uplift, 3),
        "dc_slide": round(dc_slide, 3),
        "dc_ot": round(dc_ot, 3),
        "dc_punch": round(dc_punch, 3),
        "dc_governing": dc_gov,
    }
    check = {
        "id": chk_id,
        "component": component_tag,
        "group": grp_lbl,
        "label": f"{side_lbl} {kind_lbl} ({B:.1f}×{L:.1f}×{t_f:.2f}m, Bearing/Uplift/Slide/OT/Punch)",
        "demand": f"qmax={q_max_n:.1f} kPa (Seis {q_max_s:.1f}), qmin={q_min_n:.1f}, FS_sl={min(fs_slide_n, fs_slide_s):.2f}, vEd={v_ed_mpa:.2f} MPa",
        "limit": f"≤ {sbc_norm:.0f} (1.0×SBC) / {sbc_seis:.0f} Seis, qmin≥0, FS≥1.50/2.0, vRd={v_rdc_mpa:.2f} MPa",
        "dc": dc_gov,
        "status": "PASS" if dc_gov <= 1.0 else "FAIL",
        "explain": f"IRC:78/IRC:112 {kind_lbl} verification with eccentric moments, uplift, soil sliding, overturning & punching shear.",
    }
    return check, detail


def evaluate_well_foundation(
    *,
    side: str,  # "pier" or "abutment"
    n_wells: int,
    D_well_m: float,
    t_stein_m: float,
    Df_m: float,
    grip_below_msl_m: float,
    scour_m: float,
    P_sls_per_well_kN: float,
    M_sls_per_well_kNm: float,
    M_seis_per_well_kNm: float,
    soil_key: str,
    sbc_kpa: float,
    is_river: bool,
    fck_s: float,
    component_tag: str = "Foundation",
    scour_below_hfl_m: float | None = None,
    hfl_rl_m: float | None = None,
    msl_rl_m: float | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Full IRC:78 Cl. 705 & Cl. 708 Well Caisson Evaluation:
      1. Base Bearing qmax = N_eff/A_base + M/Z_base vs 1.25*SBC (Normal) & 1.50*SBC (Seismic)
      2. Base Uplift qmin >= 0
      3. Minimum Scour Grip Length below MSL (IRC:78 Cl. 705.2.1)
      4. Lateral Passive Tilting Stability using (Kp - Ka) over actual grip depth
      5. Hollow Circular Steining Structural Stress (IRC:78 Cl. 708.2)
    """
    nw = max(1, int(n_wells))
    D = max(3.0, float(D_well_m))
    t_s = min(0.35 * D, max(0.50, float(t_stein_m)))
    D_in = max(0.50, D - 2.0 * t_s)
    A_base = math.pi * (D ** 2) / 4.0
    Z_base = math.pi * (D ** 3) / 32.0
    A_ann = math.pi * (D ** 2 - D_in ** 2) / 4.0
    Z_ann = math.pi * (D ** 4 - D_in ** 4) / (32.0 * D)

    sp = soil_scaled_params(soil_key, sbc_kpa)
    sbc_base = max(50.0, float(sbc_kpa or sp["sbc"]))
    sbc_well_norm = round(1.25 * sbc_base, 1)
    sbc_well_seis = round(1.50 * sbc_base, 1)

    P_w = max(1.0, float(P_sls_per_well_kN))
    M_n = abs(float(M_sls_per_well_kNm))
    M_s = max(M_n, abs(float(M_seis_per_well_kNm)))

    bf = (1.0 if soil_key == "dense" else (0.0 if soil_key == "rock" else 0.5)) if is_river else 0.0
    U_buoy = bf * 9.81 * A_base * (max(0.0, float(Df_m)) if is_river else 0.0)
    N_eff = max(0.30 * P_w, P_w - U_buoy)

    q_max_n = N_eff / A_base + M_n / Z_base
    q_min_n = N_eff / A_base - M_n / Z_base
    q_max_s = N_eff / A_base + M_s / Z_base
    q_min_s = N_eff / A_base - M_s / Z_base
    dc_bear = max(q_max_n / sbc_well_norm, q_max_s / sbc_well_seis)
    dc_uplift = (M_n / Z_base) / max(1.0, N_eff / A_base)

    # Scour Grip Check (IRC:78-2014 Cl. 705.3.1: (HFL - MSL)/3 >= 2.0 m in soil; Cl. 705.2.2: 0.6-1.0 m sump + dowels in rock!)
    de = max(0.0, float(grip_below_msl_m))
    grip_req = irc78_well_grip_req(
        hfl_rl_m,
        msl_rl_m,
        soil_key=soil_key,
        is_river=is_river,
        scour_below_hfl_m=scour_below_hfl_m,
        scour_below_bed_m=scour_m,
    )
    dc_grip = (grip_req / de) if de > 0.05 else 2.50

    # Passive Lateral Tilting Resistance (IRC:78 Appendix 3 with active Ka deduction & 0.70 reduction)
    phi_rad = math.radians(sp["phi"])
    Kp = math.tan(math.pi / 4.0 + phi_rad / 2.0) ** 2
    Ka = 1.0 / max(1.0, Kp)
    gam_eff = max(6.0, sp["gam"] - (9.81 if is_river else 0.0))
    m_res_lat = 0.70 * D * (gam_eff * max(0.15, Kp - Ka) * (de ** 3) / 6.0 + sp["c"] * math.sqrt(Kp) * (de ** 2))
    fs_tilt = (m_res_lat / max(1.0, M_n)) if de > 0.05 else 0.0
    dc_tilt = (2.0 / max(0.05, fs_tilt)) if (M_n > 1.0 and de > 0.05) else (2.50 if de <= 0.05 else 0.15)

    # Hollow Steining Structural Stress (IRC:78 Cl. 708.2)
    sig_max_mpa = (P_w / A_ann + M_s / Z_ann) / 1000.0
    sig_allow_mpa = min(0.25 * max(20.0, fck_s), 6.0)
    dc_stein = sig_max_mpa / max(1.0, sig_allow_mpa)

    dc_gov = round(max(dc_bear, dc_uplift, dc_grip, dc_tilt, dc_stein), 3)
    side_lbl = "Pier" if side == "pier" else "Abutment"
    chk_id = "pier_foundation" if side == "pier" else "abut_foundation"
    grp_lbl = "Pier Well Caisson (IRC:78)" if side == "pier" else "Abutment Well Caisson (IRC:78)"

    detail = {
        "kind": "well",
        "n_wells": nw,
        "D_well_m": round(D, 2),
        "t_stein_m": round(t_s, 3),
        "Df_m": round(float(Df_m), 2),
        "grip_m": round(de, 2),
        "grip_req_m": round(grip_req, 2),
        "P_sls_per_well_kN": round(P_w, 1),
        "M_sls_per_well_kNm": round(M_n, 1),
        "q_max_norm_kPa": round(q_max_n, 1),
        "q_min_norm_kPa": round(q_min_n, 1),
        "q_max_seis_kPa": round(q_max_s, 1),
        "sbc_allow_kPa": round(sbc_well_norm, 1),
        "fs_tilt": round(fs_tilt, 2),
        "sig_stein_MPa": round(sig_max_mpa, 2),
        "sig_allow_MPa": round(sig_allow_mpa, 2),
        "dc_bear": round(dc_bear, 3),
        "dc_uplift": round(dc_uplift, 3),
        "dc_grip": round(dc_grip, 3),
        "dc_tilt": round(dc_tilt, 3),
        "dc_stein": round(dc_stein, 3),
        "dc_governing": dc_gov,
    }
    check = {
        "id": chk_id,
        "component": component_tag,
        "group": grp_lbl,
        "label": f"{side_lbl} Well Caisson ({nw}×Ø{D:.1f}m, t={t_s:.2f}m, Grip={de:.1f}m, IRC:78)",
        "demand": f"qmax={q_max_n:.1f} kPa, Grip={de:.1f}m, σ_st={sig_max_mpa:.2f} MPa, FS_tilt={fs_tilt:.2f}",
        "limit": f"≤ {sbc_well_norm:.0f} kPa, Grip≥{grip_req:.1f}m, σ≤{sig_allow_mpa:.1f} MPa, FS≥2.0",
        "dc": dc_gov,
        "status": "PASS" if dc_gov <= 1.0 else "FAIL",
        "explain": "Hollow circular steining well caisson base bearing, uplift, scour grip, passive tilting & steining stress check.",
    }
    return check, detail


def decode_and_save_capture(resp_data: Any, out_path: Path) -> dict[str, Any]:
    if not isinstance(resp_data, dict):
        return {"ok": False, "path": str(out_path), "reason": str(type(resp_data))}
    b64 = resp_data.get("base64String") or resp_data.get("BASE64STRING")
    if not b64:
        return {"ok": False, "path": str(out_path), "reason": f"Missing base64String: {list(resp_data.keys())}"}
    out_path.write_bytes(base64.b64decode(b64))
    return {"ok": True, "path": str(out_path), "filename": out_path.name, "bytes": out_path.stat().st_size}


def capture_standard_views(
    mc: MidasConnector,
    spec: BridgeSpec,
    out_dir: Path,
    logs: list[dict[str, Any]],
    model_meta: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if model_meta and model_meta.get("full_3d_tbeam"):
        from app.civil_nx_builders.tbeam_full_3d import capture_tbeam_full_3d_views
        return capture_tbeam_full_3d_views(mc, model_meta, out_dir, logs)
    if model_meta and model_meta.get("full_3d_substructure"):
        from app.civil_nx_builders.substructure_3d import capture_full_3d_views
        return capture_full_3d_views(mc, model_meta, out_dir, logs)

    import midas_civil as mc_lib
    mc_lib.NX.OFFLINE = True
    mc_lib.NX.SHOW_OUPTUT_IN_TERMINAL = False
    mc_lib.NX.SYS_EXIT_ON_ERROR = False

    out_dir.mkdir(parents=True, exist_ok=True)
    captures: list[dict[str, Any]] = []

    specs = [
        ("01_model_3d_iso.jpg", "3D Structural Model (Isometric)", {"SET_MODE": "pre", "SET_HIDDEN": True, "HEIGHT": 720, "WIDTH": 1280, "ANGLE": {"HORIZONTAL": 35, "VERTICAL": 25}}),
        ("02_bmd_uls.jpg", "ULS Bending Moment My (ULS_70R)", {"SET_MODE": "post", "SET_HIDDEN": True, "HEIGHT": 720, "WIDTH": 1280, "ANGLE": {"HORIZONTAL": 35, "VERTICAL": 25}, "RESULT_GRAPHIC": mc_lib.ResultGraphic.BeamDiagram("CB", "ULS_70R", lcase_minmax="Max", part="total", component="My", fidelity="Exact", fill="Solid", scale=1.0, output_loc="Abs Max")}),
        ("03_sfd_uls.jpg", "ULS Shear Force Fz (ULS_70R)", {"SET_MODE": "post", "SET_HIDDEN": True, "HEIGHT": 720, "WIDTH": 1280, "ANGLE": {"HORIZONTAL": 35, "VERTICAL": 25}, "RESULT_GRAPHIC": mc_lib.ResultGraphic.BeamDiagram("CB", "ULS_70R", lcase_minmax="Max", part="total", component="Fz", fidelity="Exact", fill="Solid", scale=1.0, output_loc="Abs Max")}),
        ("04_disp_live.jpg", "Live Load Deflection Contour DZ (MV_1L_70R)", {"SET_MODE": "post", "SET_HIDDEN": True, "HEIGHT": 720, "WIDTH": 1280, "ANGLE": {"HORIZONTAL": 35, "VERTICAL": 25}, "RESULT_GRAPHIC": mc_lib.ResultGraphic.DisplacementContour("MV", "MV_1L_70R", lcase_minmax="Min", component="DZ")}),
    ]
    for fname, label, payload in specs:
        resp = mc.capture_view(payload)
        saved = decode_and_save_capture(resp.get("data"), out_dir / fname)
        saved["label"] = label
        captures.append(saved)
        log_step(logs, "/view/CAPTURE", bool(saved.get("ok")), resp.get("status"), f"{fname}: {saved.get('bytes', saved.get('reason'))}")
    return captures


def extract_and_evaluate(
    mc: MidasConnector,
    spec: BridgeSpec,
    model_meta: dict[str, Any],
    logs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Unified post-processing across composite, PSC, RCC, box culvert, and steel truss models."""
    if model_meta.get("full_3d_tbeam"):
        from app.civil_nx_builders.tbeam_full_3d import evaluate_tbeam_full_3d
        return evaluate_tbeam_full_3d(mc, spec, model_meta, logs)

    support_nodes: list[int] = model_meta["support_nodes"]
    check_disp_nodes: list[int] = model_meta["check_disp_nodes"]
    main_eids: list[int] = model_meta["main_eids"]
    all_beam_eids: list[int] = model_meta.get("all_beam_eids", main_eids)
    has_cs: bool = bool(model_meta.get("has_cs", False))
    final_stage: str = model_meta.get("final_stage", "CS4")
    is_composite: bool = bool(model_meta.get("is_composite", False))
    is_truss: bool = bool(model_meta.get("is_truss", False))
    hand_dl_kn: float = float(model_meta["hand_dl_kn"])

    summary: dict[str, Any] = {
        "hand_dead_load_kN": round(hand_dl_kn, 2),
        "is_composite": is_composite,
        "has_cs": has_cs,
    }

    # 1. Reactions & Equilibrium
    r_reac_post = query_table(mc, "REACTIONG", support_nodes, [])
    hp, dp = table_rows(r_reac_post, "REACTIONG")
    eq_fz = None
    if has_cs:
        r_reac_cs = query_table(mc, "REACTIONG", support_nodes, [], opt_cs=True)
        hc, dc = table_rows(r_reac_cs, "REACTIONG")
        if dc and "FZ" in hc and "Stage" in hc and "Load" in hc:
            fz_i, st_i, lc_i = hc.index("FZ"), hc.index("Stage"), hc.index("Load")
            stage_fz: dict[str, dict[str, float]] = {}
            for rw in dc:
                st, lc, v = str(rw[st_i]), str(rw[lc_i]), to_float(rw[fz_i])
                if v is not None:
                    stage_fz.setdefault(st, {})[lc] = stage_fz.get(st, {}).get(lc, 0.0) + v
            summary["cs_stage_reactions_sum_Fz_kN"] = {st: {k: round(val, 2) for k, val in mp.items()} for st, mp in stage_fz.items()}
            if final_stage in stage_fz:
                eq_fz = stage_fz[final_stage].get("Summation") or sum(
                    val for k, val in stage_fz[final_stage].items() if "Dead" in k or "Erection" in k
                )
    elif dp and "FZ" in hp and "Load" in hp:
        fz_i, lc_i = hp.index("FZ"), hp.index("Load")
        dl_sum = 0.0
        dl_names = set(model_meta.get("dl_lc_names", ["DL_SW"]))
        for rw in dp:
            lc = str(rw[lc_i])
            lc_base = lc.split("(")[0].strip()
            if lc in dl_names or lc_base in dl_names:
                dl_sum += to_float(rw[fz_i]) or 0.0
        if dl_sum > 0:
            eq_fz = dl_sum

    if eq_fz is not None and hand_dl_kn > 1e-3:
        diff_pct = abs(eq_fz - hand_dl_kn) / hand_dl_kn * 100.0
        summary["equilibrium_sum_Fz_kN"] = round(eq_fz, 2)
        summary["equilibrium_diff_pct"] = round(diff_pct, 3)

    # Check seismic base shear (X/Y/Z), braking/wind equilibrium & min bearing reaction for uplift
    if dp and "FX" in hp and "FY" in hp and "FZ" in hp and "Load" in hp:
        l_i, fx_i, fy_i, fz_i = hp.index("Load"), hp.index("FX"), hp.index("FY"), hp.index("FZ")
        eqx_tot = sum(abs(to_float(r[fx_i]) or 0.0) for r in dp if str(r[l_i]) == "RS_EQX(RS)")
        eqy_tot = sum(abs(to_float(r[fy_i]) or 0.0) for r in dp if str(r[l_i]) == "RS_EQY(RS)")
        eqz_tot = sum(abs(to_float(r[fz_i]) or 0.0) for r in dp if str(r[l_i]) == "RS_EQZ(RS)")
        summary["seismic_base_shear_kN"] = {
            "RS_EQX_FX": round(eqx_tot, 2),
            "RS_EQY_FY": round(eqy_tot, 2),
            "RS_EQZ_FZ": round(eqz_tot, 2),
        }
        brk_fx = sum(to_float(r[fx_i]) or 0.0 for r in dp if str(r[l_i]).split("(")[0].strip() == "BRK_LONG")
        wnd_fy = sum(to_float(r[fy_i]) or 0.0 for r in dp if str(r[l_i]).split("(")[0].strip() == "WIND_TRANS")
        if abs(brk_fx) > 1e-3 or abs(wnd_fy) > 1e-3:
            summary["lateral_reactions_kN"] = {"BRK_LONG_FX": round(brk_fx, 2), "WIND_TRANS_FY": round(wnd_fy, 2)}
        sls_fz = [to_float(r[fz_i]) for r in dp if "SLS_" in str(r[l_i]) and to_float(r[fz_i]) is not None]
        if sls_fz:
            summary["min_bearing_sls_Fz_kN"] = round(min(sls_fz), 2)

    # 2. Displacements (Dead + Moving Live Load)
    if has_cs:
        r_disp_cs = query_table(mc, "DISPLACEMENTG", check_disp_nodes, [], opt_cs=True, disp_opt="Current")
        h_dc, d_dc = table_rows(r_disp_cs, "DISPLACEMENTG")
        if d_dc and "DZ" in h_dc and "Stage" in h_dc:
            dz_i, st_i = h_dc.index("DZ"), h_dc.index("Stage")
            dl_dz = [abs(to_float(r[dz_i]) or 0.0) * 1000.0 for r in d_dc if str(r[st_i]) == final_stage]
            if dl_dz:
                summary["dl_deflection_mm"] = round(max(dl_dz), 3)

    r_disp_post = query_table(mc, "DISPLACEMENTG", check_disp_nodes, ["MV_2L_CLSA(MV:min)", "MV_1L_70R(MV:min)", "ULS_70R(CB:min)"])
    h_dp, d_dp = table_rows(r_disp_post, "DISPLACEMENTG")
    if d_dp and "DZ" in h_dp:
        dz_i = h_dp.index("DZ")
        lc_i = h_dp.index("Load") if "Load" in h_dp else -1
        mv_dz = [abs(to_float(r[dz_i]) or 0.0) * 1000.0 for r in d_dp if to_float(r[dz_i]) is not None and (lc_i < 0 or "MV_" in str(r[lc_i]))]
        if mv_dz:
            summary["max_ll_deflection_mm"] = round(max(mv_dz), 3)

    # 3. Member Forces (Complete ULS + Seismic + SLS + SLS_QP extraction!)
    r_bf = query_table(
        mc,
        "BEAMFORCE",
        all_beam_eids,
        [
            "MV_2L_CLSA(MV:max)", "MV_1L_70R(MV:max)",
            "ULS_CLSA(CB:max)", "ULS_CLSA(CB:min)",
            "ULS_70R(CB:max)", "ULS_70R(CB:min)",
            "ULS_EQX(CB:max)", "ULS_EQX(CB:min)",
            "ULS_EQY(CB:max)", "ULS_EQY(CB:min)",
            "SLS_70R(CB:max)", "SLS_70R(CB:min)",
            "SLS_CLSA(CB:max)", "SLS_CLSA(CB:min)",
            "SLS_QP(CB:max)", "SLS_QP(CB:min)",
        ],
    )
    hb, db = table_rows(r_bf, "BEAMFORCE")
    if db and "Moment-y" in hb:
        my_i = hb.index("Moment-y")
        fz_i = hb.index("Shear-z") if "Shear-z" in hb else -1
        ax_i = hb.index("Axial") if "Axial" in hb else -1
        lc_i = hb.index("Load") if "Load" in hb else -1
        uls_rows = [r for r in db if lc_i < 0 or ("SLS_" not in str(r[lc_i]))]
        sls_qp_rows = [r for r in db if lc_i >= 0 and "SLS_QP" in str(r[lc_i])]
        sls_rare_rows = [r for r in db if lc_i >= 0 and ("SLS_70R" in str(r[lc_i]) or "SLS_CLSA" in str(r[lc_i]))]
        use_rows = uls_rows or db
        my_vals = [(abs(to_float(r[my_i]) or 0.0), str(r[lc_i]) if lc_i >= 0 else "") for r in use_rows]
        if my_vals:
            bm, blc = max(my_vals, key=lambda x: x[0])
            summary["max_uls_My_kNm"] = {"value": round(bm, 2), "load": blc}
        if fz_i >= 0:
            bf_vals = [(abs(to_float(r[fz_i]) or 0.0), str(r[lc_i]) if lc_i >= 0 else "") for r in use_rows]
            bv, blc = max(bf_vals, key=lambda x: x[0])
            summary["max_uls_Fz_kN"] = {"value": round(bv, 2), "load": blc}
        if ax_i >= 0:
            ax_vals = [(abs(to_float(r[ax_i]) or 0.0), str(r[lc_i]) if lc_i >= 0 else "") for r in use_rows]
            ba, blc = max(ax_vals, key=lambda x: x[0])
            summary["max_uls_Axial_kN"] = {"value": round(ba, 2), "load": blc}
        if sls_qp_rows:
            qp_m = max((abs(to_float(r[my_i]) or 0.0) for r in sls_qp_rows), default=0.0)
            summary["max_sls_qp_My_kNm"] = round(qp_m, 2)
        if sls_rare_rows:
            sr_m = max((abs(to_float(r[my_i]) or 0.0) for r in sls_rare_rows), default=0.0)
            summary["max_sls_rare_My_kNm"] = round(sr_m, 2)

    # 4. Stresses (Composite CS2 Unshored + Post-CS4 vs Standard)
    cs2_steel_stress: dict[str, float] = {}
    if is_composite:
        if has_cs and spec.bridge_type in ("splate", "sbox"):
            r_st_cs = query_table(mc, "COMPSECTBEAMSTRESS", main_eids, [], opt_cs=True)
            h_sc, d_sc = table_rows(r_st_cs, "COMPSECTBEAMSTRESS")
            if d_sc and "Stage" in h_sc and "Section Part" in h_sc:
                st_i, sp_c_i = h_sc.index("Stage"), h_sc.index("Section Part")
                cb_c = [h_sc.index(c) for c in ("Cb1(-y+z)", "Cb2(+y+z)", "Cb3(+y-z)", "Cb4(-y-z)") if c in h_sc]
                vals_cs2 = [
                    to_float(rw[ci]) / 1000.0
                    for rw in d_sc
                    if str(rw[st_i]) == "CS2" and str(rw[sp_c_i]) == "1"
                    for ci in cb_c
                    if to_float(rw[ci]) is not None
                ]
                if vals_cs2:
                    cs2_steel_stress = {"min_comp_MPa": round(min(vals_cs2), 2), "max_tens_MPa": round(max(vals_cs2), 2)}

        r_st_post = query_table(mc, "COMPSECTBEAMSTRESS", main_eids, [])
        hst, dst = table_rows(r_st_post, "COMPSECTBEAMSTRESS")
        if dst and "Section Part" in hst and "Load" in hst:
            sp_i, lc_i = hst.index("Section Part"), hst.index("Load")
            cb_cols = [hst.index(c) for c in ("Cb1(-y+z)", "Cb2(+y+z)", "Cb3(+y-z)", "Cb4(-y-z)") if c in hst]

            def pk(part: str, prefix: str) -> dict[str, float]:
                vals = [to_float(rw[ci]) / 1000.0 for rw in dst if str(rw[sp_i]) == part and str(rw[lc_i]).startswith(prefix) for ci in cb_cols if to_float(rw[ci]) is not None]
                return {"min_comp_MPa": round(min(vals), 2), "max_tens_MPa": round(max(vals), 2)} if vals else {}

            summary["composite_stress_MPa"] = {
                "Part1_CS2_Unshored": cs2_steel_stress,
                "Part1_Girder_ULS_70R": pk("1", "ULS_70R"),
                "Part1_Girder_SLS_70R": pk("1", "SLS_70R"),
                "Part2_Slab_ULS_70R": pk("2", "ULS_70R"),
                "Part2_Slab_SLS_70R": pk("2", "SLS_70R"),
            }

            # v6.36 Live MIDAS PSC Stage-by-Stage Top/Bottom Fibre Stresses + Tendon Losses + Diaphragm Forces
            if spec.bridge_type in ("psci", "box", "extra", "cs"):
                psc_live: dict[str, Any] = {"source": "MIDAS Civil NX Live FEM"}
                top_cols = [hst.index(c) for c in ("Cb1(-y+z)", "Cb2(+y+z)") if c in hst]
                bot_cols = [hst.index(c) for c in ("Cb3(+y-z)", "Cb4(-y-z)") if c in hst]
                ax_col_st = hst.index("Axial") if "Axial" in hst else -1

                def _pk_tb(rows_src: list[list[Any]], sp_idx: int, top_cs: list[int], bot_cs: list[int], ax_idx: int, pred) -> dict[str, float]:
                    t_vals = [to_float(rw[ci]) / 1000.0 for rw in rows_src if pred(rw) for ci in top_cs if to_float(rw[ci]) is not None]
                    b_vals = [to_float(rw[ci]) / 1000.0 for rw in rows_src if pred(rw) for ci in bot_cs if to_float(rw[ci]) is not None]
                    a_vals = [to_float(rw[ax_idx]) / 1000.0 for rw in rows_src if ax_idx >= 0 and pred(rw) if to_float(rw[ax_idx]) is not None]
                    if not t_vals and not b_vals:
                        return {}
                    # MIDAS sign: negative = compression, positive = tension. Convert to consultant sign (+comp, -tens) AND preserve raw!
                    return {
                        "top_min_MPa": round(min(t_vals), 2) if t_vals else 0.0,
                        "top_max_MPa": round(max(t_vals), 2) if t_vals else 0.0,
                        "bot_min_MPa": round(min(b_vals), 2) if b_vals else 0.0,
                        "bot_max_MPa": round(max(b_vals), 2) if b_vals else 0.0,
                        "axial_min_MPa": round(min(a_vals), 2) if a_vals else 0.0,
                    }

                stage_stresses: dict[str, dict[str, float]] = {}
                if has_cs:
                    r_psc_cs = query_table(mc, "COMPSECTBEAMSTRESS", main_eids, [], opt_cs=True)
                    hsc_p, dsc_p = table_rows(r_psc_cs, "COMPSECTBEAMSTRESS")
                    if dsc_p and "Stage" in hsc_p and "Load" in hsc_p and "Section Part" in hsc_p:
                        st_pi, ld_pi, sp_pi = hsc_p.index("Stage"), hsc_p.index("Load"), hsc_p.index("Section Part")
                        tc_cs = [hsc_p.index(c) for c in ("Cb1(-y+z)", "Cb2(+y+z)") if c in hsc_p]
                        bc_cs = [hsc_p.index(c) for c in ("Cb3(+y-z)", "Cb4(-y-z)") if c in hsc_p]
                        ax_cs = hsc_p.index("Axial") if "Axial" in hsc_p else -1
                        for stg_nm in ("CS1", "CS2", "CS3", "CS4", "CS5"):
                            res_sum = _pk_tb(
                                dsc_p, sp_pi, tc_cs, bc_cs, ax_cs,
                                lambda r, s=stg_nm: str(r[st_pi]) == s and str(r[ld_pi]) == "Summation" and str(r[sp_pi]) == "1",
                            )
                            if res_sum:
                                stage_stresses[f"{stg_nm}_Summation"] = res_sum
                            res_tdn = _pk_tb(
                                dsc_p, sp_pi, tc_cs, bc_cs, ax_cs,
                                lambda r, s=stg_nm: str(r[st_pi]) == s and str(r[ld_pi]) == "Tendon Primary" and str(r[sp_pi]) == "1",
                            )
                            if res_tdn:
                                stage_stresses[f"{stg_nm}_TendonPrimary"] = res_tdn

                for sls_nm in ("SLS_70R", "SLS_CLSA", "SLS_FREQ_70R", "SLS_QP", "ULS_SV"):
                    res_sls = _pk_tb(
                        dst, sp_i, top_cols, bot_cols, ax_col_st,
                        lambda r, pfx=sls_nm: str(r[sp_i]) == "1" and str(r[lc_i]).startswith(pfx),
                    )
                    if res_sls:
                        stage_stresses[sls_nm] = res_sls
                psc_live["stage_stresses"] = stage_stresses

                # Query live Civil NX `TNDN_LOSS_FORCE` for real prestress forces & losses!
                r_tlf = mc.post_table({"TABLE_NAME": "TBL_TLF", "TABLE_TYPE": "TNDN_LOSS_FORCE"})
                htlf, dtlf = table_rows(r_tlf, "TNDN_LOSS_FORCE")
                if dtlf and "Stage" in htlf and "Force(AfterImmediateLoss):A" in htlf:
                    stg_ti = htlf.index("Stage")
                    fa_i = htlf.index("Force(AfterImmediateLoss):A")
                    el_i = htlf.index("ElasticDeform.Loss:B") if "ElasticDeform.Loss:B" in htlf else -1
                    cs_i = htlf.index("Creep/ShrinkageLoss") if "Creep/ShrinkageLoss" in htlf else -1
                    rl_i = htlf.index("RelaxationLoss") if "RelaxationLoss" in htlf else -1
                    ef_i = htlf.index("Force(AfterAllLoss)/Force") if "Force(AfterAllLoss)/Force" in htlf else -1
                    fin_rows = [r for r in dtlf if str(r[stg_ti]) == final_stage] or dtlf
                    fa_vals = [abs(to_float(r[fa_i]) or 0.0) for r in fin_rows if to_float(r[fa_i]) is not None]
                    el_vals = [abs(to_float(r[el_i]) or 0.0) for r in fin_rows if el_i >= 0 and to_float(r[el_i]) is not None]
                    cs_vals = [abs(to_float(r[cs_i]) or 0.0) for r in fin_rows if cs_i >= 0 and to_float(r[cs_i]) is not None]
                    rl_vals = [abs(to_float(r[rl_i]) or 0.0) for r in fin_rows if rl_i >= 0 and to_float(r[rl_i]) is not None]
                    ef_vals = [float(to_float(r[ef_i]) or 0.80) for r in fin_rows if ef_i >= 0 and to_float(r[ef_i]) is not None and 0.3 <= (to_float(r[ef_i]) or 0.0) <= 1.0]
                    if fa_vals:
                        avg_fa = sum(fa_vals) / len(fa_vals)
                        avg_el = sum(el_vals) / max(1, len(el_vals)) if el_vals else 0.0
                        avg_cs = sum(cs_vals) / max(1, len(cs_vals)) if cs_vals else 0.0
                        avg_rl = sum(rl_vals) / max(1, len(rl_vals)) if rl_vals else 0.0
                        eff_rat = sum(ef_vals) / len(ef_vals) if ef_vals else 0.80
                        psc_live["tendon_loss_summary"] = {
                            "rows_extracted": len(fin_rows),
                            "final_stage": final_stage,
                            "avg_force_after_immediate_kN": round(avg_fa, 1),
                            "max_force_after_immediate_kN": round(max(fa_vals), 1),
                            "avg_elastic_loss_kN": round(avg_el, 2),
                            "avg_creep_shrink_loss_kN": round(avg_cs, 2),
                            "avg_relaxation_loss_kN": round(avg_rl, 2),
                            "avg_effective_ratio_after_all_losses": round(eff_rat, 4),
                            "total_time_dependent_loss_pct": round((1.0 - eff_rat) * 100.0, 2),
                        }

                # Live End Cross-Girder (Service & Hydraulic Jack-Up) & Intermediate Cross-Girder Forces
                end_cg_eids = list(model_meta.get("end_diaph_eids") or [])
                int_cg_eids = list(model_meta.get("int_diaph_eids") or [])
                if end_cg_eids or int_cg_eids:
                    r_cg = query_table(mc, "BEAMFORCE", end_cg_eids + int_cg_eids, [])
                    hcg, dcg = table_rows(r_cg, "BEAMFORCE")
                    if dcg and "Elem" in hcg and "Load" in hcg and "Moment-y" in hcg and "Shear-z" in hcg:
                        ei_cg, ld_cg, my_cg, vz_cg = hcg.index("Elem"), hcg.index("Load"), hcg.index("Moment-y"), hcg.index("Shear-z")
                        end_set, int_set = set(end_cg_eids), set(int_cg_eids)
                        end_serv_m = max((abs(to_float(r[my_cg]) or 0.0) for r in dcg if int(to_float(r[ei_cg]) or 0) in end_set and "JACK" not in str(r[ld_cg])), default=0.0)
                        end_serv_v = max((abs(to_float(r[vz_cg]) or 0.0) for r in dcg if int(to_float(r[ei_cg]) or 0) in end_set and "JACK" not in str(r[ld_cg])), default=0.0)
                        end_jack_m = max((abs(to_float(r[my_cg]) or 0.0) for r in dcg if int(to_float(r[ei_cg]) or 0) in end_set and "JACK" in str(r[ld_cg])), default=0.0)
                        end_jack_v = max((abs(to_float(r[vz_cg]) or 0.0) for r in dcg if int(to_float(r[ei_cg]) or 0) in end_set and "JACK" in str(r[ld_cg])), default=0.0)
                        int_uls_m = max((abs(to_float(r[my_cg]) or 0.0) for r in dcg if int(to_float(r[ei_cg]) or 0) in int_set and "ULS_" in str(r[ld_cg])), default=0.0)
                        int_uls_v = max((abs(to_float(r[vz_cg]) or 0.0) for r in dcg if int(to_float(r[ei_cg]) or 0) in int_set and "ULS_" in str(r[ld_cg])), default=0.0)
                        psc_live["diaphragm_forces"] = {
                            "end_service_Mu_kNm": round(end_serv_m, 1),
                            "end_service_Vu_kN": round(end_serv_v, 1),
                            "end_jackup_Mu_kNm": round(end_jack_m, 1),
                            "end_jackup_Vu_kN": round(end_jack_v, 1),
                            "int_uls_Mu_kNm": round(int_uls_m, 1),
                            "int_uls_Vu_kN": round(int_uls_v, 1),
                        }
                summary["psc_live_verification"] = psc_live
    else:
        r_bst = query_table(
            mc,
            "BEAMSTRESS",
            main_eids,
            ["ULS_CLSA(CB:max)", "ULS_CLSA(CB:min)", "ULS_70R(CB:max)", "ULS_70R(CB:min)", "SLS_70R(CB:max)", "SLS_70R(CB:min)"],
        )
        hbs, dbs = table_rows(r_bst, "BEAMSTRESS")
        if dbs and "Load" in hbs:
            lc_i = hbs.index("Load")
            s_cols = [hbs.index(c) for c in hbs if any(c.startswith(p) for p in ("Cb", "Max", "Min", "Sax")) and hbs.index(c) != lc_i]
            all_uls = [to_float(rw[ci]) / 1000.0 for rw in dbs if "ULS_" in str(rw[lc_i]) for ci in s_cols if to_float(rw[ci]) is not None]
            all_sls = [to_float(rw[ci]) / 1000.0 for rw in dbs if "SLS_" in str(rw[lc_i]) for ci in s_cols if to_float(rw[ci]) is not None]
            summary["beam_stress_MPa"] = {
                "ULS": {"min_comp_MPa": round(min(all_uls), 2), "max_tens_MPa": round(max(all_uls), 2)} if all_uls else {},
                "SLS": {"min_comp_MPa": round(min(all_sls), 2), "max_tens_MPa": round(max(all_sls), 2)} if all_sls else {},
            }

    # 5. Eigenvalue & Modal Mass
    r_eig = query_table(mc, "EIGENVALUEMODE", [], [], modes=[f"Mode {i}" for i in range(1, 13)])
    eig_tbl = (r_eig.get("data") or {}).get("TBL_EIGENVALUEMODE") or {}
    for sub in eig_tbl.get("SUB_TABLES", []) if isinstance(eig_tbl, dict) else []:
        if "EIGENVALUE ANALYSIS" in sub:
            d = sub["EIGENVALUE ANALYSIS"].get("DATA", [])
            if d:
                summary["mode1_freq_hz"] = to_float(d[0][2])
                summary["mode1_period_s"] = to_float(d[0][3])
        if "MODAL PARTICIPATION MASSES PRINTOUT (1)" in sub:
            blk = sub["MODAL PARTICIPATION MASSES PRINTOUT (1)"]
            hd, dt = blk.get("HEAD", []), blk.get("DATA", [])
            if dt:
                last = dt[-1]
                summary["modal_total_participation_pct"] = {
                    col: to_float(last[i]) for i, col in enumerate(hd) if col in ("TRAN-XSUM(%)", "TRAN-YSUM(%)", "TRAN-ZSUM(%)")
                }

    if is_truss:
        r_scc = mc.steel_code_check({})
        summary["steel_code_check_status"] = {"ok": r_scc["ok"], "status": r_scc["status"]}

    # Stay Cable / Main Cable Axial Tension Check for `cs`, `extra`, `susp` (PTI / IRC:SP:136: sigma_uls <= 0.65 * 1860 = 1209 MPa)
    cable_eids = list(model_meta.get("cable_eids") or [])
    if cable_eids and spec.bridge_type in ("cs", "extra", "susp"):
        r_cab = query_table(
            mc,
            "TRUSSFORCE" if spec.bridge_type in ("cs", "extra") else "BEAMFORCE",
            cable_eids[:64],
            ["ULS_70R(CB:max)", "ULS_70R(CB:min)", "ULS_CLSA(CB:max)", "ULS_EQX(CB:max)"],
        )
        hc_c, dc_c = table_rows(r_cab, "TRUSSFORCE" if spec.bridge_type in ("cs", "extra") else "BEAMFORCE")
        if not dc_c:
            r_cab2 = query_table(mc, "BEAMFORCE", cable_eids[:64], ["ULS_70R(CB:max)", "ULS_CLSA(CB:max)"])
            hc_c, dc_c = table_rows(r_cab2, "BEAMFORCE")
        ax_col = next((i for i, h in enumerate(hc_c) if "Axial" in h or "Force" in h), -1) if hc_c else -1
        if dc_c and ax_col >= 0:
            t_max_kn = max((abs(to_float(rw[ax_col]) or 0.0) for rw in dc_c), default=0.0)
            a_cab_mm2 = max(3500.0, float(model_meta.get("cable_area_m2") or 0.015) * 1.0e6)
            sig_cab_mpa = round((t_max_kn * 1000.0) / a_cab_mm2, 1)
            lim_cab_mpa = 1116.0 if spec.bridge_type == "extra" else 1209.0  # 0.60–0.65 fpu ULS
            summary["cable_tension_check"] = {"T_max_kN": round(t_max_kn, 1), "stress_MPa": sig_cab_mpa, "limit_MPa": lim_cab_mpa}

    # Build IRC Pass/Fail Scorecard
    checks: list[dict[str, Any]] = []
    span_ref_mm = max(spec.span_lengths_m) * 1000.0
    def_denom = 600.0 if spec.bridge_type in ("splate", "sbox", "truss") else 800.0
    def_lim_mm = round(span_ref_mm / def_denom, 2)
    summary["deflection_limit_mm"] = def_lim_mm

    if "equilibrium_diff_pct" in summary:
        dpct = summary["equilibrium_diff_pct"]
        checks.append({
            "id": "equilibrium",
            "group": "Global FEM Statics",
            "label": "Dead-Load Static Equilibrium vs Hand Calculation",
            "demand": f"{summary['equilibrium_sum_Fz_kN']} kN (diff {dpct:.2f}%)",
            "limit": f"{summary['hand_dead_load_kN']} kN (≤ 2.5%)",
            "dc": round(dpct / 2.5, 3),
            "status": "PASS" if dpct <= 2.5 else "FAIL",
        })

    if "max_ll_deflection_mm" in summary:
        ll_mm = summary["max_ll_deflection_mm"]
        dc = ll_mm / max(1e-3, def_lim_mm)
        checks.append({
            "id": "deflection",
            "group": "Serviceability",
            "label": f"Live Load Deflection (IRC:24 / IRC:112 L/{int(def_denom)})",
            "demand": f"{ll_mm:.2f} mm",
            "limit": f"≤ {def_lim_mm:.2f} mm",
            "dc": round(dc, 3),
            "status": "PASS" if dc <= 1.0 else "FAIL",
        })

    # Material / Section Stress Checks + Full IRC:22 / IRC:24 / IS:800 Steel & IRC:112 SLS Crack Verifiers
    from app.steel_design_verifier import (
        derive_box_culvert_rebar_from_midas,
        verify_rcc_sls_crack_width,
        verify_steel_composite,
        verify_steel_truss,
    )

    spec_v_dict = {
        "bridge_type": spec.bridge_type,
        "L_eff_m": max(spec.span_lengths_m) if spec.span_lengths_m else spec.L_eff_m,
        "deck_width_m": spec.deck_width_m,
        "nG": spec.nG,
        "girder_spacing_m": spec.girder_spacing_m,
        "ds_m": spec.ds_m,
        "hw_m": spec.hw_m,
        "tw_m": spec.tw_m,
        "bft_m": spec.bft_m,
        "tft_m": spec.tft_m,
        "bfb_m": spec.bfb_m,
        "tfb_m": spec.tfb_m,
        "fckD": spec.fckD,
        "fckG": spec.fckG,
        "fy_mpa": spec.fy_mpa,
        "n_panels": spec.n_panels,
        "truss_h_m": spec.truss_h_m,
        "truss_bt_m": spec.truss_bt_m,
        "chord_b_m": spec.chord_b_m,
        "chord_tp_m": spec.chord_tp_m,
        "st_shear_conn": str((spec.stage1_raw.get("P") or {}).get("stShearConn") or "stud22"),
    }

    if is_composite and "composite_stress_MPa" in summary:
        cs = summary["composite_stress_MPa"]
        p1 = cs.get("Part1_Girder_ULS_70R") or {}
        p2 = cs.get("Part2_Slab_ULS_70R") or {}
        if spec.bridge_type in ("splate", "sbox"):
            fyd = round(spec.fy_mpa / 1.10, 1)
            peak_steel = max(abs(p1.get("min_comp_MPa", 0.0)), abs(p1.get("max_tens_MPa", 0.0)))
            dc_s = peak_steel / fyd
            checks.append({
                "id": "girder_stress",
                "group": "ULS Strength",
                "label": f"Part 1 Structural Steel Stress (E{int(spec.fy_mpa)}, γm0=1.10)",
                "demand": f"{peak_steel:.1f} MPa",
                "limit": f"≤ {fyd:.1f} MPa",
                "dc": round(dc_s, 3),
                "status": "PASS" if dc_s <= 1.0 else "FAIL",
            })
            # Full IRC:22 / IRC:24 / IS:800 Steel Composite Verification from live MIDAS CS2 + CS4 + BEAMFORCE
            vz_kn = float((summary.get("max_uls_Fz_kN") or {}).get("value") or 0.0)
            my_knm = float((summary.get("max_uls_My_kNm") or {}).get("value") or 0.0)
            st_ver = verify_steel_composite(
                spec_v_dict,
                vu_kn=vz_kn,
                mu_knm=my_knm,
                cs2_stress_mpa=cs.get("Part1_CS2_Unshored") or cs2_steel_stress,
                cs4_part1_mpa=p1,
                cs4_part2_mpa=p2,
                brace_spacing_m=model_meta.get("brace_spacing_m"),
                source_tag="MIDAS Civil NX Live FEM",
            )
            summary["steel_verification"] = st_ver
            checks.extend(st_ver["checks"])
        else:
            psc_lv = summary.get("psc_live_verification") or {}
            stg_st = psc_lv.get("stage_stresses") or {}
            p1_sls = cs.get("Part1_Girder_SLS_70R") or {}
            # IRC:112 Cl. 12.2.1 concrete compressive fibre limit (0.48*fck) governs SLS Rare; ULS strength is governed by MRd >= Mu
            lim_g_comp = round(0.48 * spec.fckG, 2)
            peak_c = abs(min(0.0, p1_sls.get("min_comp_MPa", p1.get("min_comp_MPa", 0.0))))
            dc_g = peak_c / max(1.0, lim_g_comp)
            checks.append({
                "id": "girder_stress",
                "group": "PSC Fibre Compression (IRC:112 Cl. 12.2)",
                "label": f"Part 1 PSC Girder Concrete Compression (M{int(spec.fckG)})",
                "demand": f"{peak_c:.2f} MPa",
                "limit": f"≤ {lim_g_comp:.2f} MPa",
                "dc": round(dc_g, 3),
                "status": "PASS" if dc_g <= 1.0 else "FAIL",
            })
            # Evaluate Stage-1 Yard Release Transfer (CS1 -> 0.50*f_ci, IRC:112 Cl. 7.9.2)
            # AND Stage-2 Post-Deck Stressing (CS3 @ Day 28+ -> 0.48*f_ck, IRC:112 Cl. 12.2.1) separately!
            cs1_st = stg_st.get("CS1_Summation") or {}
            cs3_st = stg_st.get("CS3_Summation") or {}
            if cs1_st:
                fci_ratio_use = max(0.65, min(0.98, float(getattr(spec, "fci_ratio", 0.80) or 0.80)))
                fci_mpa = round(fci_ratio_use * spec.fckG, 2)
                lim_cs1 = round(0.50 * fci_mpa, 2)
                pk_cs1 = max(abs(min(0.0, cs1_st.get("top_min_MPa", 0.0))), abs(min(0.0, cs1_st.get("bot_min_MPa", 0.0))))
                dc_cs1 = round(pk_cs1 / max(1.0, lim_cs1), 3)
                checks.append({
                    "id": "psc_transfer_stress",
                    "group": "PSC Prestress Transfer (IRC:112 Cl. 7.9.2)",
                    "label": f"Stage-1 Yard Prestress Transfer Compression (CS1, f_ci={fci_mpa:.1f} MPa)",
                    "demand": f"{pk_cs1:.2f} MPa",
                    "limit": f"≤ {lim_cs1:.2f} MPa (0.50·f_ci)",
                    "dc": dc_cs1,
                    "status": "PASS" if dc_cs1 <= 1.0 else "FAIL",
                })
            if cs3_st:
                lim_cs3 = round(0.48 * spec.fckG, 2)
                pk_cs3 = max(abs(min(0.0, cs3_st.get("top_min_MPa", 0.0))), abs(min(0.0, cs3_st.get("bot_min_MPa", 0.0))))
                dc_cs3 = round(pk_cs3 / max(1.0, lim_cs3), 3)
                checks.append({
                    "id": "psc_stage2_stress",
                    "group": "PSC Stage-2 Stressing (IRC:112 Cl. 12.2.1)",
                    "label": f"Stage-2 Post-Deck Stressing Compression (CS3 ≥28d, M{int(spec.fckG)})",
                    "demand": f"{pk_cs3:.2f} MPa",
                    "limit": f"≤ {lim_cs3:.2f} MPa (0.48·f_ck)",
                    "dc": dc_cs3,
                    "status": "PASS" if dc_cs3 <= 1.0 else "FAIL",
                })
            sls_rare_st = stg_st.get("SLS_70R") or stg_st.get("SLS_CLSA") or {}
            if sls_rare_st:
                lim_sls_c = round(0.48 * spec.fckG, 2)
                pk_sls_c = max(abs(min(0.0, sls_rare_st.get("top_min_MPa", 0.0))), abs(min(0.0, sls_rare_st.get("bot_min_MPa", 0.0))))
                dc_sls_c = round(pk_sls_c / max(1.0, lim_sls_c), 3)
                checks.append({
                    "id": "psc_sls_rare_comp",
                    "group": "PSC Serviceability (IRC:112 Cl. 12.2.1)",
                    "label": "SLS Rare Combination Concrete Compression (0.48·fck)",
                    "demand": f"{pk_sls_c:.2f} MPa",
                    "limit": f"≤ {lim_sls_c:.2f} MPa",
                    "dc": dc_sls_c,
                    "status": "PASS" if dc_sls_c <= 1.0 else "FAIL",
                })
        fcd_d = round(0.45 * spec.fckD, 2)
        peak_slab_c = abs(min(0.0, p2.get("min_comp_MPa", 0.0)))
        dc_d = peak_slab_c / fcd_d
        checks.append({
            "id": "slab_stress",
            "group": "ULS Strength",
            "label": f"Part 2 Deck Slab Compression (M{int(spec.fckD)} IRC:112)",
            "demand": f"{peak_slab_c:.2f} MPa",
            "limit": f"≤ {fcd_d:.2f} MPa",
            "dc": round(dc_d, 3),
            "status": "PASS" if dc_d <= 1.0 else "FAIL",
        })
    elif "beam_stress_MPa" in summary:
        bs_u = summary["beam_stress_MPa"].get("ULS") or {}
        if bs_u:
            if spec.bridge_type in ("truss", "arch"):
                fyd = round(spec.fy_mpa / 1.10, 1)
                pk_s = max(abs(bs_u.get("min_comp_MPa", 0.0)), abs(bs_u.get("max_tens_MPa", 0.0)))
                dc_s = pk_s / fyd
                checks.append({
                    "id": "girder_stress",
                    "group": "ULS Strength",
                    "label": f"Steel Member Axial/Flexural Stress (E{int(spec.fy_mpa)})",
                    "demand": f"{pk_s:.1f} MPa",
                    "limit": f"≤ {fyd:.1f} MPa",
                    "dc": round(dc_s, 3),
                    "status": "PASS" if dc_s <= 1.0 else "FAIL",
                })
            else:
                # Non-composite RCC/PSC frame peak compression
                fcd_c = round(0.45 * spec.fckG, 2)
                pk_c = abs(min(0.0, bs_u.get("min_comp_MPa", 0.0)))
                dc_c = pk_c / fcd_c
                checks.append({
                    "id": "girder_stress",
                    "group": "ULS Strength",
                    "label": f"Concrete Fiber Compression (M{int(spec.fckG)} IRC:112)",
                    "demand": f"{pk_c:.2f} MPa",
                    "limit": f"≤ {fcd_c:.2f} MPa",
                    "dc": round(dc_c, 3),
                    "status": "PASS" if dc_c <= 1.0 else "FAIL",
                })

    if is_truss:
        tr_ver = verify_steel_truss(
            spec_v_dict,
            model_meta=model_meta,
            beam_forces_head=hb,
            beam_forces_rows=db,
            source_tag="MIDAS Civil NX Live FEM",
        )
        summary["steel_verification"] = tr_ver
        checks.extend(tr_ver["checks"])

    # IRC:112 Cl. 12.3.4 SLS Quasi-Permanent Crack Width Check from live MIDAS `SLS_QP`
    if spec.bridge_type in ("tbeam", "slab", "box", "psci") and summary.get("max_sls_qp_My_kNm"):
        m_qp_val = float(summary["max_sls_qp_My_kNm"])
        b_eff_mm = (spec.deck_width_m * 1000.0) if spec.bridge_type == "slab" else max(350.0, spec.bw_m * 1000.0)
        d_eff_mm = max(450.0, (spec.D_total_m - 0.075) * 1000.0)
        ast_est = max(2800.0, (float((summary.get("max_uls_My_kNm") or {}).get("value") or m_qp_val * 1.6) * 1.0e6) / max(1.0, 0.87 * 500.0 * 0.88 * d_eff_mm) * 1.15)
        cw = verify_rcc_sls_crack_width(
            sls_qp_my_knm=m_qp_val,
            b_mm=b_eff_mm,
            d_mm=d_eff_mm,
            cover_mm=45.0,
            bar_dia_mm=25.0,
            bar_spacing_mm=125.0,
            ast_prov_mm2=ast_est,
            fck_mpa=spec.fckG,
            exposure=str((spec.stage1_raw.get("P") or {}).get("exposure") or "moderate"),
        )
        summary["sls_crack_width"] = cw
        checks.append({
            "id": "sls_crack_width",
            "group": "Serviceability (IRC:112 Cl. 12.3.4)",
            "label": f"SLS Quasi-Permanent Crack Width wk (M_qp={m_qp_val:.0f} kNm)",
            "demand": f"wk = {cw['wk_mm']:.3f} mm (σs={cw['sigma_s_MPa']:.0f} MPa)",
            "limit": f"≤ {cw['limit_mm']:.2f} mm",
            "dc": cw["dc"],
            "status": cw["status"],
        })

    if "cable_tension_check" in summary:
        ct = summary["cable_tension_check"]
        dc_cab = round(ct["stress_MPa"] / max(1.0, ct["limit_MPa"]), 3)
        checks.append({
            "id": "cable_tension",
            "group": "Stay / Main Cables (IRC:SP:136 / PTI)",
            "label": "High-Tensile Cable ULS Axial Stress (1860 MPa LRPC)",
            "demand": f"{ct['stress_MPa']:.1f} MPa (T={ct['T_max_kN']:.0f} kN)",
            "limit": f"≤ {ct['limit_MPa']:.1f} MPa",
            "dc": dc_cab,
            "status": "PASS" if dc_cab <= 1.0 else "FAIL",
        })

    if "min_bearing_sls_Fz_kN" in summary:
        min_r = summary["min_bearing_sls_Fz_kN"]
        checks.append({
            "id": "bearing_uplift",
            "group": "Bearings & Articulation",
            "label": "Bearing Positive Compression (No Uplift)",
            "demand": f"min Fz = {min_r:.1f} kN",
            "limit": "≥ 0.0 kN",
            "dc": 0.0 if min_r >= 0.0 else 1.25,
            "status": "PASS" if min_r >= -0.5 else "FAIL",
        })

    if "modal_total_participation_pct" in summary:
        mp = summary["modal_total_participation_pct"]
        mx = mp.get("TRAN-XSUM(%)") or 0.0
        my = mp.get("TRAN-YSUM(%)") or 0.0
        if mx > 0 or my > 0:
            worst_m = min(mx, my)
            # When >= 85% mass participates, show low safe utilization bar (e.g. 95% -> 20% bar); when < 85%, show >100% WARN so Auto-Correct boosts modes!
            dc_mod = round(max(0.12, (100.0 - min(99.0, worst_m)) / 25.0), 3) if worst_m >= 85.0 else round(85.0 / max(1.0, worst_m), 3)
            checks.append({
                "id": "modal_mass",
                "group": f"Seismic (Zone {spec.zone}, IRC:SP:114)",
                "label": "Modal Mass Participation (X / Y)",
                "demand": f"X={mx:.1f}%, Y={my:.1f}%",
                "limit": "≥ 85.0%",
                "dc": dc_mod,
                "status": "PASS" if worst_m >= 85.0 else "WARN",
                "explain": f"Eigenvalue Lanczos ({getattr(spec, 'eigv_modes', 42)} modes) captured X={mx:.1f}%, Y={my:.1f}% vs IRC:SP:114 Cl. 7.3 minimum 85%.",
            })

    # Evaluate 3D Substructure, Scour Foundations & Real IRC:112 Steel Schedule across ALL 12 bridge types!
    if model_meta.get("full_3d_substructure"):
        from app.civil_nx_builders.substructure_3d import evaluate_substructure_and_rebar
        evaluate_substructure_and_rebar(mc, spec, model_meta, summary, checks)
    elif spec.bridge_type == "boxb":
        # Multi-Cell Closed-Frame Box Culvert: Winkler Soil Bearing Check + SP:34 / IRC:112 Rigid-Frame Rebar Schedule!
        L_box = max(3.0, spec.cells * (spec.cell_width_m + spec.tw_box_m))
        area_base = L_box * spec.deck_width_m
        fz_sls_tot = float(summary.get("equilibrium_sum_Fz_kN") or hand_dl_kn) * 1.18
        q_soil = round(fz_sls_tot / max(1.0, area_base), 1)
        sbc_lim = round(1.25 * spec.sbc_kpa, 1)
        dc_q = round(q_soil / max(1.0, sbc_lim), 3)
        checks.append({
            "id": "abut_foundation",
            "group": "Box Raft Foundation (Winkler Springs)",
            "label": "Base Raft Soil Bearing Pressure vs SBC (IRC:78)",
            "demand": f"{q_soil:.1f} kPa",
            "limit": f"≤ {sbc_lim:.1f} kPa (1.25×SBC)",
            "dc": dc_q,
            "status": "PASS" if dc_q <= 1.0 else "FAIL",
        })
        summary["full_3d_bridge"] = True
        box_rebar = derive_box_culvert_rebar_from_midas(
            max_uls_my_knm=float((summary.get("max_uls_My_kNm") or {}).get("value") or 180.0),
            max_uls_fz_kn=float((summary.get("max_uls_Fz_kN") or {}).get("value") or 180.0),
            ts_m=spec.ts_m,
            tw_m=spec.tw_box_m,
            fck_mpa=spec.fckG,
            fy_mpa=550.0 if "550" in spec.rebar_grade else 500.0,
        )
        summary["box_rebar_calc"] = box_rebar
        summary["irc112_rebar_schedule"] = box_rebar["schedule"]

    try:
        from app.segment_ast_checker import evaluate_civil_nx_segment_ast
        evaluate_civil_nx_segment_ast(mc, spec, model_meta, summary, checks)
    except Exception as _seg_exc:
        log_step(logs, "segment_ast_check", False, 0, f"Segment Ast check skipped: {_seg_exc}")

    # Unified Structured MIDAS Envelopes consumed by Stage-2 UI, Stage-3 9-Sheet GFC Drawings & Detailed Report
    summary["midas_envelopes"] = {
        "bridge_type": spec.bridge_type,
        "steel_grade": f"E{int(round(spec.fy_mpa))}",
        "superstructure": {
            "max_uls_My_kNm": summary.get("max_uls_My_kNm"),
            "max_uls_Fz_kN": summary.get("max_uls_Fz_kN"),
            "max_uls_Axial_kN": summary.get("max_uls_Axial_kN"),
            "max_sls_qp_My_kNm": summary.get("max_sls_qp_My_kNm"),
            "max_sls_rare_My_kNm": summary.get("max_sls_rare_My_kNm"),
            "dl_deflection_mm": summary.get("dl_deflection_mm"),
            "max_ll_deflection_mm": summary.get("max_ll_deflection_mm"),
            "deflection_limit_mm": summary.get("deflection_limit_mm"),
            "mode1_freq_hz": summary.get("mode1_freq_hz"),
            "mode1_period_s": summary.get("mode1_period_s"),
        },
        "bearings_by_support": summary.get("bearings_by_support") or {},
        "bearing_schedule_full": summary.get("bearing_schedule_full") or {},
        "psc_live_verification": summary.get("psc_live_verification") or {},
        "substructure": summary.get("substructure_envelopes") or {},
        "abut_site_meta": summary.get("abut_site_meta") or {},
        "sls_crack_width": summary.get("sls_crack_width"),
        "steel_verification": summary.get("steel_verification"),
    }

    summary["checks"] = checks
    summary["all_pass"] = all(c["status"] == "PASS" for c in checks) and len(checks) >= 2
    summary["worst_dc"] = round(max((c["dc"] for c in checks), default=0.0), 3)
    log_step(logs, "/post/TABLE", True, 200, f"Extracted tables: {len(checks)} IRC checks evaluated (all_pass={summary['all_pass']})")
    return summary
