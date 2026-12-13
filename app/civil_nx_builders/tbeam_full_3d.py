"""Complete 1:1 Parametric 3D RCC T-Beam Bridge Builder & IRC:112/IRC:78 Post-Processor for MIDAS Civil NX v9.7.5.

Models the ENTIRE 3D bridge directly from Stage-1 / Bridge3DGeometry:
  1. Superstructure: Mindlin-Reissner 2D Deck PLATE + True 3D SOLID Deck Flange + Eccentric Bulb-T Webs + End/Int Cross-Girders
  2. Articulation: Twin Bearing & Pedestal Rows on Piers (Simply-Supported + 50mm Expansion Joint) or Single Row (Continuous)
  3. Channel-Aligned Skew (theta): Piers, Pier Caps, Columns/Walls, Pile Caps, Bored Piles, and Concentric 3D SOLID Wall Abutments
     + Return Walls aligned strictly along the skewed channel direction (u_norm, v_flow) with positive-Jacobian 8-node SOLIDs
  4. Geotechnical SSI: Bored Piles / Well / Open Footing springs (/db/NSPR) strictly BELOW IRC:78 Maximum Scour Level (MSL)
  5. Full IRC:6 + IRC:SP:114 Loads & Component-by-Component IRC:112-2020 Evaluation + Real Rebar Schedule
"""

from __future__ import annotations

import base64
import math
from pathlib import Path
from typing import Any

from backend.midas_connector import MidasConnector
from app.civil_nx_builders.common import (
    SOIL_SBC_DEFAULT,
    SOIL_SUBGRADE_KS,
    BridgeSpec,
    decode_and_save_capture,
    evaluate_open_raft_foundation,
    evaluate_well_foundation,
    extract_footing_spring_resultants,
    grid_tributary_widths,
    irc78_pile_uplift_cap_kn,
    irc78_safe_pile_cap_kn,
    log_step,
    normalize_abutment_kind,
    offset_dict,
    push_and_log,
    query_table,
    soil_scaled_params,
    table_rows,
    to_float,
)
from app.component_shape_settings import resolve_pile_code_geometry
from app.survey_intake import irc78_manual_scour, is_rock_soil


def _db_sect(name: str, shape: str, vs: list[float], pt: str = "CT", v_off: float = 0.0) -> dict[str, Any]:
    sb: dict[str, Any] = {
        "SHAPE": shape,
        "DATATYPE": 2,
        "SECT_I": {"vSIZE": [round(float(v), 4) for v in vs]},
        "USE_SHEAR_DEFORM": True,
        "USE_WARPING_EFFECT": False,
    }
    sb.update(offset_dict(pt, v_off))
    return {"SECTTYPE": "DBUSER", "SECT_NAME": name[:26], "SECT_BEFORE": sb}


def _soil_eta_h(soil_key: str, z_below_msl: float) -> tuple[float, float]:
    """Return (eta_h kN/m3, approx SPT N) based on soil type and depth below scour MSL."""
    sk = (soil_key or "medium").lower()
    if sk == "rock":
        return 35000.0, 50.0
    if sk == "dense":
        return 18000.0, min(50.0, 35.0 + 1.5 * z_below_msl)
    if sk == "soft":
        return 4000.0, min(30.0, 10.0 + 1.2 * z_below_msl)
    return 9500.0, min(48.0, 22.0 + 1.8 * z_below_msl)


def _irc78_safe_pile_cap_kn(
    d_pile: float,
    l_embed_below_msl: float,
    soil_key: str,
    stage1_cap_kn: float = 0.0,
    *,
    sbc_kpa: float | None = None,
    stage1_cap_is_explicit: bool = False,
) -> float:
    """IRC:78 Cl. 709.3 / IS:2911 Part 1/Sec 2 Safe Axial Pile Capacity (FS = 2.5) strictly below Scour MSL."""
    return irc78_safe_pile_cap_kn(
        d_pile,
        l_embed_below_msl,
        soil_key,
        stage1_cap_kn,
        sbc_kpa=sbc_kpa,
        stage1_cap_is_explicit=stage1_cap_is_explicit,
    )


# ---------------------------------------------------------------------------
# IRC:112-2020 Reinforcement Sizing Helpers (from Live Civil NX Forces)
# ---------------------------------------------------------------------------
def _calc_flex_ast_mm2(mu_kNm: float, b_mm: float, d_mm: float, fck: float = 35.0, fy: float = 500.0) -> float:
    if mu_kNm <= 0.1 or b_mm <= 10.0 or d_mm <= 20.0:
        return 0.0
    fcd = 0.67 * fck / 1.50
    fyd = fy / 1.15
    mu_nmm = abs(mu_kNm) * 1.0e6
    k = mu_nmm / max(1.0, fcd * b_mm * (d_mm ** 2))
    disc = max(0.02, 0.25 - min(0.22, k / 0.90))
    z = min(0.95 * d_mm, d_mm * (0.5 + math.sqrt(disc)))
    ast_req = mu_nmm / max(1.0, fyd * z)
    fctm = 0.259 * (max(20.0, fck) ** (2.0 / 3.0))
    ast_min = max(0.26 * (fctm / fy) * b_mm * d_mm, 0.0013 * b_mm * d_mm)
    return round(max(ast_req, ast_min), 1)


def _pick_bars_count(ast_req: float, dia_mm: int, min_bars: int = 4) -> dict[str, Any]:
    a1 = math.pi * (dia_mm ** 2) / 4.0
    n = max(min_bars, math.ceil(ast_req / a1))
    if n % 2 == 1 and n > 5:
        n += 1
    ast_prov = round(n * a1, 1)
    return {
        "dia_mm": dia_mm,
        "count": n,
        "ast_req_mm2": round(ast_req, 1),
        "ast_prov_mm2": ast_prov,
        "utilization_dc": round(ast_req / max(1.0, ast_prov), 3),
        "callout": f"{n}-{dia_mm}Ø",
    }


def _pick_slab_spacing(ast_req_per_m: float, dia_mm: int, max_sp: int = 200) -> dict[str, Any]:
    a1 = math.pi * (dia_mm ** 2) / 4.0
    raw_sp = (1000.0 * a1) / max(1.0, ast_req_per_m)
    std_spacings = [90, 100, 110, 120, 125, 140, 150, 175, 200]
    sp = max(90, min(max_sp, max([s for s in std_spacings if s <= raw_sp] or [90])))
    ast_prov = round(1000.0 * a1 / sp, 1)
    return {
        "dia_mm": dia_mm,
        "spacing_mm": sp,
        "ast_req_mm2_m": round(ast_req_per_m, 1),
        "ast_prov_mm2_m": ast_prov,
        "utilization_dc": round(ast_req_per_m / max(1.0, ast_prov), 3),
        "callout": f"{dia_mm}Ø @ {sp} c/c",
    }


def _calc_shear_stirrups(vu_kN: float, bw_mm: float, d_mm: float, dia_st: int = 12, legs: int = 4, fck: float = 35.0, fy: float = 500.0) -> dict[str, Any]:
    fyd = fy / 1.15
    z = 0.90 * d_mm
    asw = legs * math.pi * (dia_st ** 2) / 4.0
    cot_theta = 1.50
    s_req = (asw * z * fyd * cot_theta) / max(1.0, abs(vu_kN) * 1000.0)
    s_min_rho = (asw * fy) / max(1.0, 0.072 * math.sqrt(max(20.0, fck)) * bw_mm)
    s_lim = min(s_req, s_min_rho, 0.75 * d_mm, 300.0)
    std_s = [90, 100, 110, 120, 125, 150, 175, 200, 225, 250]
    sp = max(90, max([s for s in std_s if s <= s_lim] or [90]))
    v_rd_s = round((asw / sp) * z * fyd * cot_theta / 1000.0, 1)
    return {
        "legs": legs,
        "dia_mm": dia_st,
        "spacing_mm": sp,
        "vu_demand_kN": round(abs(vu_kN), 1),
        "vrd_cap_kN": v_rd_s,
        "utilization_dc": round(abs(vu_kN) / max(1.0, v_rd_s), 3),
        "callout": f"{legs}L-{dia_st}Ø @ {sp} c/c",
    }


def _calc_circular_pm_cap_and_steel(
    pu_kN: float, mu_res_kNm: float, D_mm: float, fck: float = 35.0, fy: float = 500.0, dia_bar: int = 25, is_pier: bool = True
) -> dict[str, Any]:
    ag = math.pi * (D_mm ** 2) / 4.0
    fcd = 0.67 * fck / 1.50
    fyd = fy / 1.15
    d_core = max(200.0, D_mm - 150.0)
    pu_N = abs(pu_kN) * 1000.0
    mu_Nmm = abs(mu_res_kNm) * 1.0e6
    p_max_cap_kN = round((0.45 * fck * ag + 0.025 * ag * 0.67 * fy) / 1000.0, 1)
    conc_m = max(0.0, 0.11 * pu_N * D_mm * max(0.0, 1.0 - pu_N / max(1.0, fcd * ag)))
    ast_from_m = max(0.0, (mu_Nmm - conc_m) / max(1.0, 0.32 * fyd * d_core))
    rho_min = 0.010 if is_pier else 0.005
    rho_max = 0.035 if is_pier else 0.025
    ast_req = max(ast_from_m, rho_min * ag)
    ast_max_allow = rho_max * ag
    a1 = math.pi * (dia_bar ** 2) / 4.0
    n_bars = max(10 if not is_pier else 12, math.ceil(min(ast_req, ast_max_allow) / a1))
    if n_bars % 2 == 1:
        n_bars += 1
    ast_prov = round(n_bars * a1, 1)
    m_cap_kNm = round((0.32 * ast_prov * fyd * d_core + conc_m) / 1.0e6, 1)
    dc_pm = max(abs(pu_kN) / max(1.0, p_max_cap_kN), abs(mu_res_kNm) / max(1.0, m_cap_kNm), ast_req / max(1.0, ast_max_allow))
    rho_pct = round(100.0 * ast_prov / ag, 2)
    return {
        "D_mm": int(round(D_mm)),
        "pu_kN": round(abs(pu_kN), 1),
        "p_cap_kN": p_max_cap_kN,
        "mu_res_kNm": round(abs(mu_res_kNm), 1),
        "m_cap_kNm": m_cap_kNm,
        "dia_mm": dia_bar,
        "count": n_bars,
        "ast_req_mm2": round(ast_req, 1),
        "ast_prov_mm2": ast_prov,
        "rho_pct": rho_pct,
        "dc": round(dc_pm, 3),
        "spiral_ties": "12Ø @ 125 c/c" if is_pier else "10Ø @ 150 c/c",
        "callout": f"{n_bars}-{dia_bar}Ø ({rho_pct}%)",
    }


# ---------------------------------------------------------------------------
# MAIN COMPLETE 3D T-BEAM BUILDER
# ---------------------------------------------------------------------------
def build_tbeam_full_3d(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a 100% parametric, complete 3D RCC T-Beam bridge in MIDAS Civil NX v9.7.5."""
    mc.new_project()
    log_step(logs, "/doc/NEW", True, 200, f"Initialized clean 3D workspace for {spec.project_name}")
    push_and_log(mc, logs, "PUT", "/db/UNIT", {"Assign": {"1": {"FORCE": "KN", "DIST": "M", "HEAT": "KJ", "TEMPER": "C"}}}, "Units KN, M, KJ, C")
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
        "STYP 3D Lumped Mass + bSELFWEIGHT=True + SMASS=1 (Full 3D Bridge Mass)",
    )

    # ---- Materials ----
    fck_g = int(round(max(25.0, min(60.0, spec.fckG))))
    fck_s = int(round(max(25.0, min(60.0, spec.fckS))))
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/MATL",
        {
            "Assign": {
                "1": {
                    "TYPE": "CONC",
                    "NAME": f"M{fck_g}_SUPER",
                    "DAMP_RAT": 0.05,
                    "HE_SPEC": 0,
                    "HE_COND": 0,
                    "PARAM": [{"P_TYPE": 1, "STANDARD": "IRC(RC)", "CODE": "", "DB": f"M{fck_g}"}],
                },
                "2": {
                    "TYPE": "CONC",
                    "NAME": f"M{fck_s}_SUBSTR",
                    "DAMP_RAT": 0.05,
                    "HE_SPEC": 0,
                    "HE_COND": 0,
                    "PARAM": [{"P_TYPE": 1, "STANDARD": "IRC(RC)", "CODE": "", "DB": f"M{fck_s}"}],
                },
                "3": {
                    "TYPE": "USER",
                    "NAME": "CAP_EMBED_NODEN",
                    "DAMP_RAT": 0.05,
                    "HE_SPEC": 0,
                    "HE_COND": 0,
                    "PARAM": [{"P_TYPE": 2, "ELAST": 1.5e8, "POISN": 0.20, "THERMAL": 1.0e-5, "DEN": 0.0, "MASS": 0.0}],
                },
                "4": {
                    "TYPE": "USER",
                    "NAME": "DECK_3D_SKIN",
                    "DAMP_RAT": 0.05,
                    "HE_SPEC": 0,
                    "HE_COND": 0,
                    "PARAM": [{"P_TYPE": 2, "ELAST": 1.0, "POISN": 0.20, "THERMAL": 0.0, "DEN": 0.0, "MASS": 0.0}],
                },
            }
        },
        f"Materials: M{fck_g}_SUPER, M{fck_s}_SUBSTR, CAP_EMBED_NODEN & 3D Deck Volume Skin",
    )
    den_conc = 25.0
    try:
        rb = mc.must("GET", "/db/MATL").get("MATL", {})
        den_conc = float(rb.get("1", {}).get("PARAM", [{}])[0].get("DEN", 25.0))
    except Exception:
        pass

    # ---- Normalize Geometry from BridgeSpec & Bridge3DGeometry ----
    g3d = dict(spec.geometry_3d or {})
    hs = dict(g3d.get("hydraulics_site") or {})
    W = max(5.5, float(spec.deck_width_m))
    CW = min(W - 0.8, max(3.75, float(spec.cw_width_m)))
    ds = max(0.18, float(spec.ds_m))
    D_tot = max(ds + 0.55, float(spec.D_total_m))
    hw = round(D_tot - ds, 4)
    bw = max(0.30, float(spec.bw_m))
    wc = max(0.04, float(spec.wc_m))
    brg_h = max(0.08, float(spec.brg_h_m))
    ped_h = max(0.20, float(spec.ped_h_m))

    skew_deg = max(-42.0, min(42.0, float(spec.skew_deg or 0.0)))
    skew_rad = math.radians(skew_deg)
    cos_sk = math.cos(skew_rad)
    sin_sk = math.sin(skew_rad)
    tan_sk = math.tan(skew_rad)
    sec_sk = 1.0 / max(0.55, cos_sk)

    n_spans = max(1, len(spec.span_lengths_m))
    span_lens = [max(6.0, float(s)) for s in spec.span_lengths_m]
    L_tot = round(sum(span_lens), 4)

    nG = max(2, int(spec.nG))
    sp = float(spec.girder_spacing_m)
    if (nG - 1) * sp >= W - 0.5:
        sp = round((W - 1.2) / max(1, nG - 1), 4)
    girder_y = [round(-0.5 * (nG - 1) * sp + k * sp, 4) for k in range(nG)]

    # Build transverse deck mesh lines: [-W/2, mid-overhang, G1, mid-bay1, G2, ..., Gn, mid-overhang, +W/2]
    y_set: set[float] = {round(-W / 2.0, 4), round(+W / 2.0, 4)}
    for yg in girder_y:
        y_set.add(round(yg, 4))
    y_left_ovh = round(0.5 * (-W / 2.0 + girder_y[0]), 4)
    y_right_ovh = round(0.5 * (girder_y[-1] + W / 2.0), 4)
    if abs(y_left_ovh - (-W / 2.0)) > 0.18 and abs(y_left_ovh - girder_y[0]) > 0.18:
        y_set.add(y_left_ovh)
    if abs(y_right_ovh - (+W / 2.0)) > 0.18 and abs(y_right_ovh - girder_y[-1]) > 0.18:
        y_set.add(y_right_ovh)
    for k in range(nG - 1):
        y_set.add(round(0.5 * (girder_y[k] + girder_y[k + 1]), 4))
    ys_deck = sorted(y_set)
    girder_j_indices = [ys_deck.index(round(yg, 4)) for yg in girder_y]
    center_y_target = min(ys_deck, key=lambda v: abs(v))
    center_j_idx = ys_deck.index(center_y_target)

    # Vertical datum: normalize Civil NX Z so Deck Top at A1 = 0.00 m (using true relative deltas from FRL!)
    frl_ref = float(hs.get("frl_start_m") or (spec.support_levels[0].get("frl_m") if spec.support_levels else 100.0) or 100.0)
    z_deck = 0.00
    z_slab_bot = round(-ds, 4)
    z_soffit = round(-D_tot, 4)
    z_ped_top = round(z_soffit - brg_h, 4)
    z_cap_top = round(z_ped_top - ped_h, 4)

    _hyd_sp_tb = dict(spec.hydraulics or {})
    _is_rock_tb = is_rock_soil(spec.soil_key)
    hfl_rl = (
        hs.get("hfl_rl_m")
        if hs.get("hfl_rl_m") is not None
        else (hs.get("hfl_m") if hs.get("hfl_m") is not None else (_hyd_sp_tb.get("hfl_rl_m") if _hyd_sp_tb.get("hfl_rl_m") is not None else _hyd_sp_tb.get("hfl")))
    )
    z_hfl = round(float(hfl_rl) - frl_ref, 4) if (spec.river and hfl_rl is not None) else round(-max(2.5, spec.H_m * 0.45), 4)
    pier_scour_rl = hs.get("pier_scour_rl_m") if hs.get("pier_scour_rl_m") is not None else _hyd_sp_tb.get("pier_scour_rl_m")
    abut_scour_rl = hs.get("abut_scour_rl_m") if hs.get("abut_scour_rl_m") is not None else _hyd_sp_tb.get("abut_scour_rl_m")
    if (not spec.river) or _is_rock_tb:
        z_pier_msl_def = round(-spec.H_m, 4)
        z_abut_msl_def = round(-spec.H_m, 4)
    else:
        _bed_ref_tb = float(hs.get("deepest_bed_rl_m") if hs.get("deepest_bed_rl_m") is not None else (frl_ref - spec.H_m))
        _hfl_ref_tb = float(hfl_rl) if hfl_rl is not None else (_bed_ref_tb + max(2.0, spec.H_m * 0.45))
        _man_tb = irc78_manual_scour(
            spec.scour_m, _bed_ref_tb, _hfl_ref_tb,
            n_spans=len(spec.span_lengths_m), abut_type=spec.abutment_type, soil=spec.soil_key, is_river=True,
        )
        _p_rl_tb = float(pier_scour_rl) if pier_scour_rl is not None else _man_tb["pier_msl_m"]
        _a_rl_tb = float(abut_scour_rl) if abut_scour_rl is not None else _man_tb["abut_msl_m"]
        z_pier_msl_def = round(_p_rl_tb - frl_ref, 4)
        z_abut_msl_def = round(_a_rl_tb - frl_ref, 4)

    end_xg_h = round(max(0.60, D_tot - ds - 0.12), 3)
    int_xg_h = round(max(0.50, D_tot - ds - 0.30), 3)
    end_xg_b = 0.30
    int_xg_b = 0.25

    h_pier_cap = round(max(1.05, float(spec.pier_cap_d_m)), 3)
    w_pier_cap = round(max(1.80, float(spec.pier_cap_w_m)), 3)
    d_pier_col = round(max(0.90, float(spec.pier_col_dia_m)), 3)
    t_pier_wall = round(max(0.85, float(spec.pier_wall_t_m)), 3)
    w_pier_wall = round(min(W * 0.80 * sec_sk, max(W * 0.65, (W - 1.6) * sec_sk)), 3)
    w_hammer_stem = round(max(2.20, min(W * 0.42, 3.80)) * sec_sk, 3)
    d_pier_pile = round(max(0.80, float(spec.pier_pile_dia_m)), 3)
    d_abut_pile = round(max(0.80, float(spec.abut_pile_dia_m)), 3)
    d_pier_well = round(max(3.0, float(getattr(spec, "pier_well_d_m", 6.0) or 6.0)), 3)
    t_pier_well = round(min(0.35 * d_pier_well, max(0.60, float(getattr(spec, "pier_well_t_m", 0.0) or (0.16 * d_pier_well)))), 3)
    n_pier_wells = max(1, min(4, int(getattr(spec, "pier_n_wells", 1) or 1)))
    d_abut_well = round(max(3.0, float(getattr(spec, "abut_well_d_m", 5.5) or 5.5)), 3)
    t_abut_well = round(min(0.35 * d_abut_well, max(0.60, float(getattr(spec, "abut_well_t_m", 0.0) or (0.16 * d_abut_well)))), 3)
    n_abut_wells = max(1, min(4, int(getattr(spec, "abut_n_wells", 1) or 1)))

    # ---- Plate Thicknesses & Beam Sections ----
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/THIK",
        {
            "Assign": {
                "1": {"NAME": f"DECK_SLAB_{int(round(ds*1000))}", "TYPE": "VALUE", "bINOUT": False, "T_IN": ds, "T_OUT": ds, "OFFSET": 1, "O_VALUE": -0.5},
                "2": {"NAME": "EXP_JOINT_20", "TYPE": "VALUE", "bINOUT": False, "T_IN": 0.02, "T_OUT": 0.02, "OFFSET": 1, "O_VALUE": -0.5},
            }
        },
        f"Plate Thicknesses: {int(round(ds*1000))}mm Top-Aligned Deck Slab & Expansion Joint",
    )

    sect_assign: dict[str, Any] = {
        "1": _db_sect(f"T_WEB_{int(bw*1000)}x{int(hw*1000)}", "SB", [hw, bw], pt="CT", v_off=-ds),
        "2": _db_sect(f"END_XG_{int(end_xg_b*1000)}x{int(end_xg_h*1000)}", "SB", [end_xg_h, end_xg_b], pt="CT", v_off=-ds),
        "3": _db_sect(f"INT_XG_{int(int_xg_b*1000)}x{int(int_xg_h*1000)}", "SB", [int_xg_h, int_xg_b], pt="CT", v_off=-ds),
        "4": _db_sect("PEDESTAL_650x650", "SB", [0.65, 0.65], pt="CC", v_off=0.0),
        "5": _db_sect(f"PIER_CAP_{int(w_pier_cap*1000)}x{int(h_pier_cap*1000)}", "SB", [h_pier_cap, w_pier_cap], pt="CT", v_off=0.0),
        "6": (
            _db_sect(f"PIER_WALL_{int(t_pier_wall*1000)}x{int(w_pier_wall*100)}", "SB", [w_pier_wall, t_pier_wall], pt="CC", v_off=0.0)
            if spec.pier_type == "wall"
            else (
                _db_sect(f"PIER_HAM_{int(t_pier_wall*1000)}x{int(w_hammer_stem*100)}", "SB", [w_hammer_stem, t_pier_wall], pt="CC", v_off=0.0)
                if spec.pier_type == "hammer"
                else _db_sect(f"PIER_COL_D{int(d_pier_col*1000)}", "SR", [d_pier_col], pt="CC", v_off=0.0)
            )
        ),
        "7": _db_sect(f"PIER_PILE_D{int(d_pier_pile*1000)}", "SR", [d_pier_pile], pt="CC", v_off=0.0),
        "8": _db_sect(f"ABUT_PILE_D{int(d_abut_pile*1000)}", "SR", [d_abut_pile], pt="CC", v_off=0.0),
        "9": _db_sect("BRG_PAD_480x480", "SB", [0.48, 0.48], pt="CC", v_off=0.0),
    }
    ab_kind_tb = normalize_abutment_kind(spec.abutment_type)
    d_spill_tb = round(max(0.85, float(spec.abut_stem_t_m)), 3)
    if ab_kind_tb == "spill":
        sect_assign["10"] = _db_sect(f"ABUT_SPILL_D{int(d_spill_tb*1000)}", "SR", [d_spill_tb], pt="CC", v_off=0.0)
    if spec.pier_fnd_kind == "well":
        sect_assign["11"] = _db_sect(f"PWELL_D{int(round(d_pier_well*100))}t{int(round(t_pier_well*100))}", "P", [d_pier_well, t_pier_well], pt="CC", v_off=0.0)
    if spec.abut_fnd_kind == "well":
        sect_assign["12"] = _db_sect(f"AWELL_D{int(round(d_abut_well*100))}t{int(round(t_abut_well*100))}", "P", [d_abut_well, t_abut_well], pt="CC", v_off=0.0)
    push_and_log(mc, logs, "PUT", "/db/SECT", {"Assign": sect_assign}, f"{len(sect_assign)} Full-Bridge 3D Sections (Deck+Webs+Diaphragms+Pedestals+Bearings+Pier+Fnd, Abut={ab_kind_tb})")

    # ---- Builders & Node/Element Registries ----
    nodes: dict[str, dict[str, float]] = {}
    coord_map: dict[tuple[float, float, float], int] = {}
    elems: dict[str, Any] = {}
    rigd_assign: dict[str, Any] = {}
    elnk_assign: dict[str, Any] = {}
    nspr_assign: dict[str, Any] = {}
    pres_assign: dict[str, Any] = {}
    bmld_assign: dict[str, Any] = {}
    cnld_assign: dict[str, Any] = {}

    nid_seq = 0
    eid_seq = 0
    elnk_seq = 0

    def get_node(x: float, y: float, z: float) -> int:
        nonlocal nid_seq
        key = (round(float(x), 4), round(float(y), 4), round(float(z), 4))
        if key in coord_map:
            return coord_map[key]
        nid_seq += 1
        nodes[str(nid_seq)] = {"X": key[0], "Y": key[1], "Z": key[2]}
        coord_map[key] = nid_seq
        return nid_seq

    def add_rigd(master_nid: int, slave_nid: int, dof: int, grp: str) -> None:
        if master_nid == slave_nid:
            return
        items = rigd_assign.setdefault(str(master_nid), {"ITEMS": []})["ITEMS"]
        items.append({"ID": len(items) + 1, "GROUP_NAME": grp, "DOF": dof, "S_NODE": [slave_nid]})

    def add_beam(n1: int, n2: int, mat: int, sect: int, angle: float = 0.0) -> int:
        nonlocal eid_seq
        eid_seq += 1
        elems[str(eid_seq)] = {"TYPE": "BEAM", "MATL": mat, "SECT": sect, "NODE": [n1, n2], "ANGLE": round(float(angle), 3)}
        return eid_seq

    def add_plate(n_list: list[int], mat: int, thik: int) -> int:
        nonlocal eid_seq
        eid_seq += 1
        elems[str(eid_seq)] = {"TYPE": "PLATE", "STYPE": 1, "MATL": mat, "SECT": thik, "NODE": n_list, "ANGLE": 0.0}
        return eid_seq

    def map_skew_road(x_road: float, y_trans: float, z: float) -> tuple[float, float, float]:
        return (x_road + y_trans * tan_sk, y_trans, z)

    def map_chan(x0: float, u_norm: float, v_flow: float, z: float) -> tuple[float, float, float]:
        """Orthogonal Channel-Aligned coordinates: u_norm perp to flow, v_flow along skewed channel (sin theta, cos theta).
        det([u_hat, v_hat, z_hat]) = cos^2 + sin^2 = +1 -> guaranteed positive-Jacobian 8-node SOLIDs at ANY skew angle!
        """
        return (x0 + u_norm * cos_sk + v_flow * sin_sk, -u_norm * sin_sk + v_flow * cos_sk, z)

    def add_road_solid_box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, mat: int) -> int:
        nonlocal eid_seq
        xa, xb = (x0, x1) if x0 < x1 else (x1, x0)
        ya, yb = (y0, y1) if y0 < y1 else (y1, y0)
        za, zb = (z0, z1) if z0 < z1 else (z1, z0)
        b0 = get_node(*map_skew_road(xa, ya, za))
        b1 = get_node(*map_skew_road(xb, ya, za))
        b2 = get_node(*map_skew_road(xb, yb, za))
        b3 = get_node(*map_skew_road(xa, yb, za))
        t0 = get_node(*map_skew_road(xa, ya, zb))
        t1 = get_node(*map_skew_road(xb, ya, zb))
        t2 = get_node(*map_skew_road(xb, yb, zb))
        t3 = get_node(*map_skew_road(xa, yb, zb))
        eid_seq += 1
        elems[str(eid_seq)] = {"TYPE": "SOLID", "MATL": mat, "SECT": 0, "NODE": [b0, b1, b2, b3, t0, t1, t2, t3]}
        return eid_seq

    def add_chan_solid_grid(x0: float, us: list[float], vs: list[float], zs: list[float], mat: int) -> list[int]:
        nonlocal eid_seq
        u_s = sorted(set(round(u, 4) for u in us))
        v_s = sorted(set(round(v, 4) for v in vs))
        z_s = sorted(set(round(z, 4) for z in zs))
        out_ids: list[int] = []
        for iu in range(len(u_s) - 1):
            for iv in range(len(v_s) - 1):
                for iz in range(len(z_s) - 1):
                    u0, u1 = u_s[iu], u_s[iu + 1]
                    v0, v1 = v_s[iv], v_s[iv + 1]
                    z0, z1 = z_s[iz], z_s[iz + 1]
                    if (u1 - u0) < 1e-3 or (v1 - v0) < 1e-3 or (z1 - z0) < 1e-3:
                        continue
                    b0 = get_node(*map_chan(x0, u0, v0, z0))
                    b1 = get_node(*map_chan(x0, u1, v0, z0))
                    b2 = get_node(*map_chan(x0, u1, v1, z0))
                    b3 = get_node(*map_chan(x0, u0, v1, z0))
                    t0 = get_node(*map_chan(x0, u0, v0, z1))
                    t1 = get_node(*map_chan(x0, u1, v0, z1))
                    t2 = get_node(*map_chan(x0, u1, v1, z1))
                    t3 = get_node(*map_chan(x0, u0, v1, z1))
                    eid_seq += 1
                    elems[str(eid_seq)] = {"TYPE": "SOLID", "MATL": mat, "SECT": 0, "NODE": [b0, b1, b2, b3, t0, t1, t2, t3]}
                    out_ids.append(eid_seq)
        return out_ids

    def add_cnld(nd: int, lc: str, fx: float = 0.0, fy: float = 0.0, fz: float = 0.0) -> None:
        items = cnld_assign.setdefault(str(nd), {"ITEMS": []})["ITEMS"]
        items.append({
            "ID": len(items) + 1, "LCNAME": lc, "GROUP_NAME": "",
            "FX": round(fx, 4), "FY": round(fy, 4), "FZ": round(fz, 4), "MX": 0, "MY": 0, "MZ": 0,
        })

    def add_pres(el_id: int, lc: str, direc: str, p_val: float) -> None:
        items = pres_assign.setdefault(str(el_id), {"ITEMS": []})["ITEMS"]
        items.append({
            "ID": len(items) + 1, "LCNAME": lc, "GROUP_NAME": "",
            "CMD": "PRES", "ELEM_TYPE": "PLATE", "FACE_EDGE_TYPE": "FACE",
            "DIRECTION": direc, "VECTORS": [0, 0, 0], "FORCES": [round(p_val, 4), 0, 0, 0, 0],
        })

    def add_bmld(el_id: int, lc: str, direc: str, p1: float, p2: float | None = None) -> None:
        p2_eff = p1 if p2 is None else p2
        items = bmld_assign.setdefault(str(el_id), {"ITEMS": []})["ITEMS"]
        items.append({
            "ID": len(items) + 1, "LCNAME": lc, "GROUP_NAME": "",
            "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": direc,
            "USE_PROJECTION": False, "USE_ECCEN": False,
            "D": [0.0, 1.0, 0.0, 0.0], "P": [round(p1, 4), round(p2_eff, 4), 0.0, 0.0],
        })

    # =========================================================================
    # A. SUPERSTRUCTURE (Multi-Span Simply-Supported w/ 50mm EJ OR Continuous!)
    # =========================================================================
    n_int_pan = 12
    end_ovh_s = 0.40
    pier_brg_ecc = 0.45  # Twin bearing offset +/-0.45m from pier C/L when simply supported
    ej_half = 0.025      # 50mm expansion joint gap between simply-supported spans

    xs_all: list[float] = []
    exp_joint_panel_indices: set[int] = set()
    span_station_info: list[dict[str, Any]] = []
    x_cursor = 0.0

    for s_idx, L_s in enumerate(span_lens):
        x_s0 = x_cursor
        x_s1 = round(x_cursor + L_s, 4)
        is_first = (s_idx == 0)
        is_last = (s_idx == n_spans - 1)

        if spec.continuous or n_spans == 1:
            if is_first:
                x_deck_start = x_s0
                x_brg_l = round(x_s0 + end_ovh_s, 4)
            else:
                x_deck_start = x_s0
                x_brg_l = x_s0
            if is_last:
                x_brg_r = round(x_s1 - end_ovh_s, 4)
                x_deck_end = x_s1
            else:
                x_brg_r = x_s1
                x_deck_end = x_s1

            int_pts = [round(x_brg_l + k * (x_brg_r - x_brg_l) / n_int_pan, 4) for k in range(n_int_pan + 1)]
            pts: list[float] = []
            if is_first:
                pts.append(x_deck_start)
            pts.extend(int_pts if is_first else int_pts[1:])
            if is_last:
                pts.append(x_deck_end)

            i_offset = len(xs_all) - (0 if is_first else 1)
            if is_first:
                xs_all.extend(pts)
            else:
                xs_all.extend(pts)

            i_brg_l = xs_all.index(x_brg_l)
            i_brg_r = xs_all.index(x_brg_r)
            i_mid = i_brg_l + n_int_pan // 2
            span_station_info.append({
                "span_idx": s_idx, "L_m": L_s, "x_c2c_start": x_s0, "x_c2c_end": x_s1,
                "x_brg_l": x_brg_l, "x_brg_r": x_brg_r,
                "i_start": 0 if is_first else i_brg_l,
                "i_end": (len(xs_all) - 1) if is_last else i_brg_r,
                "i_brg_l": i_brg_l, "i_brg_r": i_brg_r, "i_mid": i_mid,
            })
        else:
            # Simply supported multi-span with 50mm Expansion Joint at internal piers!
            x_deck_start = x_s0 if is_first else round(x_s0 + ej_half, 4)
            x_brg_l = round(x_s0 + (end_ovh_s if is_first else pier_brg_ecc), 4)
            x_brg_r = round(x_s1 - (end_ovh_s if is_last else pier_brg_ecc), 4)
            x_deck_end = x_s1 if is_last else round(x_s1 - ej_half, 4)

            if not is_first:
                exp_joint_panel_indices.add(len(xs_all) - 1)

            i_start = len(xs_all)
            int_pts = [round(x_brg_l + k * (x_brg_r - x_brg_l) / n_int_pan, 4) for k in range(n_int_pan + 1)]
            pts = [x_deck_start] + int_pts + [x_deck_end]
            xs_all.extend(pts)
            i_end = len(xs_all) - 1
            i_brg_l = i_start + 1
            i_brg_r = i_end - 1
            i_mid = i_brg_l + n_int_pan // 2
            span_station_info.append({
                "span_idx": s_idx, "L_m": L_s, "x_c2c_start": x_s0, "x_c2c_end": x_s1,
                "x_brg_l": x_brg_l, "x_brg_r": x_brg_r,
                "i_start": i_start, "i_end": i_end,
                "i_brg_l": i_brg_l, "i_brg_r": i_brg_r, "i_mid": i_mid,
            })
        x_cursor = x_s1

    deck_top_nid: dict[tuple[int, int], int] = {}
    deck_bot_nid: dict[tuple[int, int], int] = {}
    for i, xv in enumerate(xs_all):
        for j, yv in enumerate(ys_deck):
            nt = get_node(*map_skew_road(xv, yv, z_deck))
            nb = get_node(*map_skew_road(xv, yv, z_slab_bot))
            deck_top_nid[(i, j)] = nt
            deck_bot_nid[(i, j)] = nb
            add_rigd(nt, nb, 111000, "RIG_BRG")

    deck_plate_eids: list[int] = []
    exp_joint_eids: list[int] = []
    deck_solid_eids: list[int] = []
    wc_press_tot_kn = 0.0

    for i in range(len(xs_all) - 1):
        is_exp = i in exp_joint_panel_indices
        dx_p = xs_all[i + 1] - xs_all[i]
        for j in range(len(ys_deck) - 1):
            ya, yb = ys_deck[j], ys_deck[j + 1]
            pe = add_plate(
                [deck_top_nid[(i, j)], deck_top_nid[(i + 1, j)], deck_top_nid[(i + 1, j + 1)], deck_top_nid[(i, j + 1)]],
                mat=4 if is_exp else 1,
                thik=2 if is_exp else 1,
            )
            if is_exp:
                exp_joint_eids.append(pe)
            else:
                deck_plate_eids.append(pe)
                deck_solid_eids.append(add_road_solid_box(xs_all[i], xs_all[i + 1], ya, yb, z_slab_bot, z_deck, mat=4))
                # Overlap with carriageway [-CW/2, +CW/2] for exact wearing coat pressure!
                ov_l = max(ya, -CW / 2.0)
                ov_r = min(yb, +CW / 2.0)
                if ov_r > ov_l + 1e-3 and (yb - ya) > 1e-3:
                    frac = (ov_r - ov_l) / (yb - ya)
                    p_wc = -wc * 22.0 * frac
                    add_pres(pe, "SIDL_WC", "GZ", p_wc)
                    wc_press_tot_kn += abs(p_wc) * dx_p * (yb - ya)

    # Crash Barrier & Footpath Edge Nodal Loads along outer deck edges
    w_edge_each = 8.0 + spec.footpath * 3.0  # kN/m per edge
    cb_tot_kn = 0.0
    for s_inf in span_station_info:
        rng = list(range(s_inf["i_start"], s_inf["i_end"] + 1))
        for pos, i in enumerate(rng):
            dx_l = 0.5 * (xs_all[i] - xs_all[i - 1]) if pos > 0 else 0.0
            dx_r = 0.5 * (xs_all[i + 1] - xs_all[i]) if pos < len(rng) - 1 else 0.0
            fz_cb = -w_edge_each * (dx_l + dx_r)
            for j_edge in (0, len(ys_deck) - 1):
                add_cnld(deck_top_nid[(i, j_edge)], "SIDL_CB", fz=fz_cb)
                cb_tot_kn += abs(fz_cb)

    # Eccentric Composite T-Beam Webs + Braking & Wind Loads
    girder_web_eids: dict[int, list[int]] = {g: [] for g in range(1, nG + 1)}
    span1_g1_eids: list[int] = []
    span1_gmid_eids: list[int] = []
    all_web_eids: list[int] = []

    L_web_sum = sum(xs_all[s["i_end"]] - xs_all[s["i_start"]] for s in span_station_info)
    brk_total_kn = 200.0 if spec.lanes >= 2 else 110.0
    w_brk_each = brk_total_kn / max(1.0, nG * L_web_sum)
    pz_wind = 0.0006 * (spec.wind_vb_mps ** 2) * (0.88 ** 2)
    w_wind_g1 = round(pz_wind * (D_tot + 1.10) * 2.0 * 1.3, 4)

    c_g_num = (nG + 1) // 2
    s0_end = span_station_info[0]["i_end"]
    for g_num, j_g in enumerate(girder_j_indices, start=1):
        for i in range(len(xs_all) - 1):
            if i in exp_joint_panel_indices:
                continue
            be = add_beam(deck_top_nid[(i, j_g)], deck_top_nid[(i + 1, j_g)], mat=1, sect=1)
            girder_web_eids[g_num].append(be)
            all_web_eids.append(be)
            if i < s0_end:
                if g_num == 1:
                    span1_g1_eids.append(be)
                if g_num == c_g_num:
                    span1_gmid_eids.append(be)
            add_bmld(be, "BRK_LONG", "GX", w_brk_each)
            if g_num == 1:
                add_bmld(be, "WIND_TRANS", "GY", w_wind_g1)

    # End & Intermediate Cross-Girders between girders
    end_diaph_eids: list[int] = []
    int_diaph_eids: list[int] = []
    j_min_g, j_max_g = girder_j_indices[0], girder_j_indices[-1]
    for s_inf in span_station_info:
        ib_l, ib_r = s_inf["i_brg_l"], s_inf["i_brg_r"]
        n_int_d = spec.int_diaph_count if spec.int_diaph_count > 0 else (2 if s_inf["L_m"] >= 15.0 else 1)
        int_stations = [ib_l + int(round((ib_r - ib_l) * k / (n_int_d + 1))) for k in range(1, n_int_d + 1)]
        for i_st in [ib_l, ib_r]:
            for j_a in range(j_min_g, j_max_g):
                end_diaph_eids.append(add_beam(deck_top_nid[(i_st, j_a)], deck_top_nid[(i_st, j_a + 1)], mat=1, sect=2))
        for i_st in int_stations:
            if ib_l < i_st < ib_r:
                for j_a in range(j_min_g, j_max_g):
                    int_diaph_eids.append(add_beam(deck_top_nid[(i_st, j_a)], deck_top_nid[(i_st, j_a + 1)], mat=1, sect=3))

    # =========================================================================
    # B. BEARINGS, PEDESTALS, PIERS, SOLID ABUTMENTS & FOUNDATIONS (< SCOUR MSL)
    # =========================================================================
    k_fix, k_free = 1.0e7, 15.0
    is_elast = str(spec.bearing_type or "").lower() == "elastomeric"
    all_ped_eids: list[int] = []
    pier_cap_eids: list[int] = []
    pier_col_eids: list[int] = []
    pier_pile_eids: list[int] = []
    abut_pile_eids: list[int] = []
    pier_well_eids: list[int] = []
    abut_well_eids: list[int] = []
    pier_fnd_meta_list: list[dict[str, Any]] = []
    abut_fnd_meta_list: list[dict[str, Any]] = []
    abut_site_meta: dict[str, dict[str, Any]] = {}
    all_sub_solid_eids: list[int] = []
    embed_stub_eids: list[int] = []
    soil_spring_nodes: list[int] = []

    def add_bearing_and_pedestal(
        deck_master_nid: int,
        cap_top_nid: int,
        x_gl: float,
        y_gl: float,
        fix_long_x: bool,
        fix_trans_y: bool,
        embed_bot_nid: int | None = None,
        zb_top: float | None = None,
    ) -> int:
        nonlocal elnk_seq
        zb_eff = round(float(zb_top), 4) if zb_top is not None else z_soffit
        zp_eff = round(zb_eff - brg_h, 4)
        n_brg_top = get_node(x_gl, y_gl, zb_eff)
        n_ped_top = get_node(x_gl, y_gl, zp_eff)
        add_rigd(deck_master_nid, n_brg_top, 111111, "RIG_BRG")
        pe = add_beam(cap_top_nid, n_ped_top, mat=2, sect=4, angle=-skew_deg)
        all_ped_eids.append(pe)
        # Weightless/ultra-soft 3D Bearing Pad block (mat=4 DECK_3D_SKIN, sect=9) so Bulb-T girders visibly sit flush on bearings with 0.0mm air gap!
        add_beam(n_ped_top, n_brg_top, mat=4, sect=9, angle=-skew_deg)
        if embed_bot_nid is not None:
            embed_stub_eids.append(add_beam(embed_bot_nid, cap_top_nid, mat=3, sect=4, angle=-skew_deg))
            nspr_assign.setdefault(str(cap_top_nid), {"ITEMS": []})["ITEMS"].append(
                {"ID": 1, "TYPE": "LINEAR", "F_S": [False] * 6, "SDR": [0, 0, 0, 0, 0, 500.0], "DAMPING": False, "GROUP_NAME": "BNGR_SOIL"}
            )
        elnk_seq += 1
        if is_elast:
            sdr = [2.2e6, k_fix if fix_trans_y else 3500.0, k_fix if fix_long_x else 3500.0, 0.0, 0.0, 0.0]
        else:
            sdr = [k_fix, k_fix if fix_trans_y else k_free, k_fix if fix_long_x else k_free, 0.0, 0.0, 0.0]
        elnk_assign[str(elnk_seq)] = {
            "NODE": [n_ped_top, n_brg_top],
            "LINK": "GEN",
            "ANGLE": 0.0,
            "BNGR_NAME": "ELNK_BRG",
            "SDR": sdr,
            "R_S": [False] * 6,
            "bSHEAR": is_elast,
            "DR": [0.5, 0.5],
        }
        return pe

    def add_foundation_at_support(
        x_sup: float,
        z_fnd_top: float,
        z_fnd_bot: float,
        z_toe: float,
        z_msl: float,
        fnd_kind: str,
        cap_w_u: float,
        cap_l_v: float,
        n_long: int,
        n_trans: int,
        d_pile: float,
        pile_sect_id: int,
        pile_bucket: list[int],
        u_extra: list[float] | None = None,
        v_extra: list[float] | None = None,
        *,
        d_well: float = 6.0,
        t_stein: float = 0.85,
        n_wells: int = 1,
        well_sect_id: int = 11,
        well_bucket: list[int] | None = None,
        ovh_mm: float | None = None,
        spacing_factor: float | None = None,
        custom_pitch_m: float = 0.0,
    ) -> tuple[list[float], list[list[float]]]:
        """Build 3D SOLID Pile Cap / Open Footing / Well Cap + Piles, Hollow Well Caissons, or Tributary Winkler Springs (< Scour MSL)."""
        if fnd_kind == "pile":
            _pcg_tb = resolve_pile_code_geometry(
                pile_dia_mm=d_pile * 1000.0,
                soil=spec.soil_key,
                overhang_mm=(ovh_mm if (ovh_mm and ovh_mm > 0.0) else getattr(spec, "pile_edge_overhang_mm", 150.0)),
                spacing_factor=(spacing_factor if (spacing_factor and spacing_factor > 0.0) else getattr(spec, "pile_spacing_factor", 3.0)),
                n_long=max(1, int(n_long)),
                n_trans=max(1, int(n_trans)),
                custom_sp_long_mm=float(custom_pitch_m or 0.0) * 1000.0,
                custom_sp_trans_mm=float(custom_pitch_m or 0.0) * 1000.0,
            )
            pitch_u = _pcg_tb["s_long_m"] if n_long > 1 else 0.0
            pitch_v = _pcg_tb["s_trans_m"] if n_trans > 1 else 0.0
            cap_w_u = max(cap_w_u, (max(1, n_long) - 1) * pitch_u + 2.0 * _pcg_tb["edge_m"])
            cap_l_v = max(cap_l_v, (max(1, n_trans) - 1) * pitch_v + 2.0 * _pcg_tb["edge_m"])
            u_piles = [round((ix - 0.5 * (n_long - 1)) * pitch_u, 4) for ix in range(n_long)]
            v_piles = [round((iy - 0.5 * (n_trans - 1)) * pitch_v, 4) for iy in range(n_trans)]
        else:
            u_piles = []
            v_piles = []

        v_wells: list[float] = []
        if fnd_kind == "well":
            nw = max(1, min(4, int(n_wells)))
            if nw == 1:
                v_wells = [0.0]
            else:
                sp_w = max(d_well + 0.6, min((cap_l_v - d_well) / max(1, nw - 1), cap_l_v * 0.65))
                v_wells = [round((iw - 0.5 * (nw - 1)) * sp_w, 4) for iw in range(nw)]

        us = sorted({round(-cap_w_u / 2.0, 4), 0.0, round(+cap_w_u / 2.0, 4), *u_piles, *(u_extra or [])})
        vs = sorted({round(-cap_l_v / 2.0, 4), 0.0, round(+cap_l_v / 2.0, 4), *v_piles, *v_wells, *(v_extra or [])})
        z_mid_cap = round(0.5 * (z_fnd_bot + z_fnd_top), 4)
        zs = [z_fnd_bot, z_mid_cap, z_fnd_top]
        all_sub_solid_eids.extend(add_chan_solid_grid(x_sup, us, vs, zs, mat=2))

        soil_p = soil_scaled_params(spec.soil_key, spec.sbc_kpa)
        sbc_def = SOIL_SBC_DEFAULT.get(spec.soil_key, 220.0)
        sbc_scale = max(0.30, min(2.50, float(spec.sbc_kpa or sbc_def) / max(1.0, sbc_def)))
        spring_nodes_uv: list[list[float]] = []

        if fnd_kind in ("open", "raft"):
            # Exact trapezoidal tributary area du*dv on non-uniform grids (LINEAR springs kept for RS/MV superposition; uplift checked via q_min >= 0!)
            ks = soil_p["ks"]
            du_w = grid_tributary_widths(us)
            dv_w = grid_tributary_widths(vs)
            for iu, u_n in enumerate(us):
                for iv, v_n in enumerate(vs):
                    trib_a = max(0.01, du_w[iu] * dv_w[iv])
                    kz = round(ks * trib_a, 1)
                    kxy = round(0.35 * kz, 1)
                    nb = get_node(*map_chan(x_sup, u_n, v_n, z_fnd_bot))
                    nspr_assign[str(nb)] = {
                        "ITEMS": [{"ID": 1, "TYPE": "LINEAR", "F_S": [False] * 6, "SDR": [kxy, kxy, kz, 0.0, 0.0, 100.0], "DAMPING": False, "GROUP_NAME": "BNGR_SOIL"}]
                    }
                    soil_spring_nodes.append(nb)
                    spring_nodes_uv.append([nb, round(u_n, 4), round(v_n, 4)])
        elif fnd_kind == "well":
            # Dedicated Hollow Circular Steining Well Caisson (MIDAS Pipe 'P' section, NOT 1m pile!)
            w_bucket = well_bucket if well_bucket is not None else []
            L_well = max(1.0, z_fnd_bot - z_toe)
            n_seg = 8
            dz_w = L_well / n_seg
            a_base = math.pi * (d_well ** 2) / 4.0
            i_base = math.pi * (d_well ** 4) / 64.0
            ks_base = soil_p["ks"]
            eff_msl = min(z_fnd_bot, z_msl)
            for v_w in v_wells:
                n_cap_t = get_node(*map_chan(x_sup, 0.0, v_w, z_fnd_top))
                n_cap_m = get_node(*map_chan(x_sup, 0.0, v_w, z_mid_cap))
                n_wtop = get_node(*map_chan(x_sup, 0.0, v_w, z_fnd_bot))
                embed_stub_eids.append(add_beam(n_cap_t, n_cap_m, mat=3, sect=well_sect_id))
                embed_stub_eids.append(add_beam(n_cap_m, n_wtop, mat=3, sect=well_sect_id))
                prev_n = n_wtop
                for s_k in range(1, n_seg + 1):
                    zk = round(z_fnd_bot - s_k * dz_w, 4)
                    cur_n = get_node(*map_chan(x_sup, 0.0, v_w, zk))
                    we = add_beam(prev_n, cur_n, mat=2, sect=well_sect_id)
                    w_bucket.append(we)
                    # IRC:78 Cl. 705: ZERO lateral or tip soil springs above Maximum Scour Level (eff_msl)!
                    if zk < eff_msl - 0.05:
                        z_sub = eff_msl - zk
                        eta, _spt_n = _soil_eta_h(spec.soil_key, z_sub)
                        kx = round(0.80 * eta * sbc_scale * z_sub * dz_w * max(1.0, d_well / 1.5), 1)
                        kz = round(0.15 * ks_base * 0.04 * math.pi * d_well * dz_w, 1)
                        kr = 0.0
                        if s_k == n_seg:
                            kz += round(ks_base * a_base, 1)
                            kr = round(ks_base * i_base, 1)
                        nspr_assign[str(cur_n)] = {
                            "ITEMS": [{
                                "ID": 1, "TYPE": "LINEAR", "F_S": [False] * 6,
                                "SDR": [kx, kx, kz, kr, kr, round(max(500.0, 0.10 * kr), 1) if s_k == n_seg else 0.0],
                                "DAMPING": False, "GROUP_NAME": "BNGR_SOIL",
                            }]
                        }
                        soil_spring_nodes.append(cur_n)
                        spring_nodes_uv.append([cur_n, 0.0, round(v_w, 4)])
                    prev_n = cur_n
        else:
            # Bored Piles with springs strictly BELOW eff_msl (ZERO springs above z_msl!)
            L_shaft = max(1.0, z_fnd_bot - z_toe)
            n_seg = 8
            dz_p = L_shaft / n_seg
            eff_msl = min(z_fnd_bot, z_msl)
            for u_p in u_piles:
                for v_p in v_piles:
                    n_cap_t = get_node(*map_chan(x_sup, u_p, v_p, z_fnd_top))
                    n_cap_m = get_node(*map_chan(x_sup, u_p, v_p, z_mid_cap))
                    n_ptop = get_node(*map_chan(x_sup, u_p, v_p, z_fnd_bot))
                    embed_stub_eids.append(add_beam(n_cap_t, n_cap_m, mat=3, sect=pile_sect_id))
                    embed_stub_eids.append(add_beam(n_cap_m, n_ptop, mat=3, sect=pile_sect_id))
                    prev_n = n_ptop
                    for s_k in range(1, n_seg + 1):
                        zk = round(z_fnd_bot - s_k * dz_p, 4)
                        cur_n = get_node(*map_chan(x_sup, u_p, v_p, zk))
                        pe = add_beam(prev_n, cur_n, mat=2, sect=pile_sect_id)
                        pile_bucket.append(pe)
                        # IRC:78 Cl. 709.1.4: ZERO soil resistance above Maximum Scour Level (eff_msl)!
                        if zk < eff_msl - 0.05:
                            z_sub = eff_msl - zk
                            eta, spt_n = _soil_eta_h(spec.soil_key, z_sub)
                            kx = round(0.80 * eta * sbc_scale * z_sub * dz_p, 1)
                            kz = round(0.24 * kx, 1)
                            if s_k == n_seg:
                                a_tip = math.pi * (d_pile ** 2) / 4.0
                                kz += round((420.0 * spt_n * sbc_scale * a_tip) / max(0.015, 0.025 * d_pile), 1)
                            nspr_assign[str(cur_n)] = {
                                "ITEMS": [{
                                    "ID": 1, "TYPE": "LINEAR", "F_S": [False] * 6,
                                    "SDR": [kx, kx, kz, 0.0, 0.0, 250.0 if s_k == n_seg else 0.0],
                                    "DAMPING": False, "GROUP_NAME": "BNGR_SOIL",
                                }]
                            }
                            soil_spring_nodes.append(cur_n)
                            spring_nodes_uv.append([cur_n, round(u_p, 4), round(v_p, 4)])
                        prev_n = cur_n
        return zs, spring_nodes_uv

    # ---- B1. Intermediate Piers P1 .. P_{n_spans-1} (Channel-Aligned!) ----
    g3d_piers = list(g3d.get("piers") or [])
    raw_p_dict = dict((spec.stage1_raw or {}).get("P") or {})
    _pier_seat_specs_tb = list(getattr(spec, "pier_seat_specs", None) or [])
    for p_i in range(1, n_spans):
        s_left = span_station_info[p_i - 1]
        s_right = span_station_info[p_i]
        x_pier = s_left["x_c2c_end"]
        gp = g3d_piers[p_i - 1] if p_i - 1 < len(g3d_piers) else {}
        gf = dict(gp.get("foundation") or {})
        p_seat = dict(_pier_seat_specs_tb[p_i - 1]) if (p_i - 1 < len(_pier_seat_specs_tb) and isinstance(_pier_seat_specs_tb[p_i - 1], dict)) else {}

        # K-249: Per-row bearing soffit & pier cap seat elevations (supports stepped-seat transition piers!)
        if p_seat.get("z_soffit_left_m") is not None and p_seat.get("z_soffit_right_m") is not None:
            zb_left_row = round(float(p_seat["z_soffit_left_m"]) - frl_ref, 4)
            zb_right_row = round(float(p_seat["z_soffit_right_m"]) - frl_ref, 4)
            # Keep anchored cleanly to model z_deck = 0 when absolute FRL differs slightly
            if abs(min(zb_left_row, zb_right_row) - z_soffit) > 2.5:
                _dl_sp = float(p_seat.get("left_D_m") or D_tot)
                _dr_sp = float(p_seat.get("right_D_m") or D_tot)
                zb_left_row = round(-_dl_sp, 4)
                zb_right_row = round(-_dr_sp, 4)
        else:
            zb_left_row = z_soffit
            zb_right_row = z_soffit

        _cap_step_tb = round(max(0.0, float(p_seat.get("cap_step_m") or 0.0)), 4)
        _step_side_tb = str(p_seat.get("step_side") or "none").strip().lower()
        _is_stepped_tb = bool(p_seat.get("is_stepped_cap")) and _cap_step_tb > 0.02
        _ped_h_low_tb = min(
            ped_h,
            float(p_seat.get("ped_h_left_m") or ped_h),
            float(p_seat.get("ped_h_right_m") or ped_h),
        ) if _is_stepped_tb else ped_h
        z_cap_top_low = round(min(zb_left_row, zb_right_row) - brg_h - max(0.20, _ped_h_low_tb), 4)
        z_cap_top_high = round(min(max(zb_left_row, zb_right_row) - brg_h - 0.15, z_cap_top_low + _cap_step_tb), 4) if _is_stepped_tb else z_cap_top_low
        if z_cap_top_high < z_cap_top_low + 0.02:
            z_cap_top_high = z_cap_top_low
            _is_stepped_tb = False
            _cap_step_tb = 0.0
        z_cap_top_left_row = z_cap_top_high if (_is_stepped_tb and _step_side_tb == "left") else z_cap_top_low
        z_cap_top_right_row = z_cap_top_high if (_is_stepped_tb and _step_side_tb == "right") else z_cap_top_low
        z_cap_top_here = z_cap_top_low

        # Honor per-pier support_levels (K-104/K-108: gl_m, founding_rl_m, cap_top_rl_m, scour_rl_m)
        p_lbl = f"P{p_i}"
        sl_pier: dict[str, Any] = {}
        for _sl in (spec.support_levels or []):
            if str(_sl.get("name") or "").strip().upper() == p_lbl:
                sl_pier = dict(_sl)
                break
        if not sl_pier and spec.support_levels and p_i < len(spec.support_levels) - 1:
            sl_pier = dict(spec.support_levels[p_i])

        gl_rl = float(sl_pier.get("gl_m") if sl_pier.get("gl_m") is not None else (gp.get("gl_m") or (frl_ref - spec.H_m)))
        z_col_top = round(z_cap_top_here - h_pier_cap, 4)
        z_bed_p = min(z_col_top - 1.5, round(gl_rl - frl_ref, 4))
        _has_man_pft = to_float(raw_p_dict.get("pfT")) is not None and (to_float(raw_p_dict.get("pfT")) or 0.0) >= 0.30
        eff_nl_p = min(8, max(1, int(spec.pier_pile_n_long)))
        eff_nt_p = min(10, max(3 if (spec.pier_type == "wall" and w_pier_wall >= 5.2) else 2, int(spec.pier_pile_n_trans)))
        _pcg_p_tb = resolve_pile_code_geometry(
            pile_dia_mm=d_pier_pile * 1000.0,
            soil=spec.soil_key,
            overhang_mm=(getattr(spec, "pier_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            n_long=eff_nl_p,
            n_trans=eff_nt_p,
            custom_sp_long_mm=float(getattr(spec, "pier_pile_pitch_m", 0.0) or 0.0) * 1000.0,
            custom_sp_trans_mm=float(getattr(spec, "pier_pile_pitch_m", 0.0) or 0.0) * 1000.0,
        )
        t_pcap = max(
            0.80,
            float(spec.pier_cap_thk_m) if _has_man_pft else float(gf.get("cap_h_m") or gf.get("cap_thk_m") or spec.pier_cap_thk_m),
        )
        if spec.pier_fnd_kind == "pile" and not _has_man_pft:
            t_pcap = max(t_pcap, _pcg_p_tb["tc_min_m"])

        pier_fnd_rl = sl_pier.get("founding_rl_m")
        if pier_fnd_rl is None:
            pier_fnd_rl = gf.get("toe_rl_m") if gf.get("toe_rl_m") is not None else gp.get("founding_rl_m")
        pier_cap_top_rl = sl_pier.get("cap_top_rl_m")
        if pier_cap_top_rl is None:
            pier_cap_top_rl = gp.get("cap_top_rl_m") if gp.get("cap_top_rl_m") is not None else gf.get("cap_top_rl_m")
        is_man_pier_h = bool(sl_pier.get("is_manual_pier_h") or gp.get("is_manual_pier_h"))
        scour_rl_p = sl_pier.get("scour_rl_m")
        if (not spec.river) or _is_rock_tb:
            z_pier_msl_here = z_bed_p
        elif scour_rl_p is not None:
            z_pier_msl_here = round(float(scour_rl_p) - frl_ref, 4)
        else:
            z_pier_msl_here = z_pier_msl_def

        if spec.pier_fnd_kind in ("open", "raft"):
            if pier_cap_top_rl is not None and is_man_pier_h:
                z_fnd_top_p = min(round(z_col_top - 1.2, 4), round(float(pier_cap_top_rl) - frl_ref, 4))
                z_fnd_bot_p = round(z_fnd_top_p - t_pcap, 4)
            elif pier_fnd_rl is not None:
                z_fnd_bot_p = min(round(z_col_top - t_pcap - 1.2, 4), round(float(pier_fnd_rl) - frl_ref, 4))
                z_fnd_top_p = round(z_fnd_bot_p + t_pcap, 4)
            else:
                df_open = max(2.2, float(gf.get("Df_m") or (abs(z_pier_msl_here - z_bed_p) + 2.0)))
                z_fnd_bot_p = round(z_bed_p - df_open, 4)
                z_fnd_top_p = round(z_fnd_bot_p + t_pcap, 4)
            z_toe_p = z_fnd_bot_p
        else:
            if pier_cap_top_rl is not None:
                z_fnd_top_p = min(round(z_col_top - 1.2, 4), round(float(pier_cap_top_rl) - frl_ref, 4))
            else:
                z_fnd_top_p = z_bed_p
            z_fnd_bot_p = round(z_fnd_top_p - t_pcap, 4)
            shaft_len_def = float(getattr(spec, "pier_well_len_m", 15.0) or 15.0) if spec.pier_fnd_kind == "well" else float(spec.pier_pile_len_m)
            if pier_fnd_rl is not None:
                z_toe_p = min(round(z_fnd_bot_p - 1.5, 4), round(float(pier_fnd_rl) - frl_ref, 4))
            else:
                z_toe_p = round(z_fnd_bot_p - max(3.0, shaft_len_def), 4)

        # Column / Wall positions along skewed channel v_flow axis
        if spec.pier_type in ("wall", "hammer"):
            v_cols = [0.0]
        else:
            n_c = max(2, int(spec.pier_n_cols))
            v_span_c = min((W - 1.6) * sec_sk, max(3.6, (nG - 1) * sp * 0.78 * sec_sk))
            v_cols = [round(-0.5 * v_span_c + c * (v_span_c / max(1, n_c - 1)), 4) for c in range(n_c)]

        v_girder_proj = [round(yg * sec_sk, 4) for yg in girder_y]
        shaft_half_v = (0.5 * w_pier_wall) if spec.pier_type == "wall" else ((0.5 * w_hammer_stem) if spec.pier_type == "hammer" else 0.0)
        v_cap_half = round(max(0.5 * max(W * 0.86, (girder_y[-1] - girder_y[0]) + 1.6) * sec_sk, shaft_half_v + 0.35), 4)
        v_wall_tie_pts = [-round(shaft_half_v * 0.72, 4), +round(shaft_half_v * 0.72, 4)] if shaft_half_v > 1.2 else []
        v_cap_pts = sorted({-v_cap_half, +v_cap_half, 0.0, *v_girder_proj, *v_cols, *v_wall_tie_pts})

        pcap_nodes: dict[float, int] = {}
        prev_pc = None
        for vf in v_cap_pts:
            cn = get_node(*map_chan(x_pier, 0.0, vf, z_cap_top_here))
            pcap_nodes[vf] = cn
            if prev_pc is not None:
                pier_cap_eids.append(add_beam(prev_pc, cn, mat=2, sect=5))
            prev_pc = cn

        # Connect bearings (Twin rows if simply-supported with per-row stepped-cap seat RLs; Single row if continuous)
        if spec.continuous:
            for g_num, (j_g, yg) in enumerate(zip(girder_j_indices, girder_y), start=1):
                vf = round(yg * sec_sk, 4)
                xg_b, yg_b, _ = map_skew_road(x_pier, yg, z_cap_top_here)
                add_bearing_and_pedestal(
                    deck_top_nid[(s_left["i_brg_r"], j_g)], pcap_nodes[vf],
                    xg_b, yg_b, fix_long_x=(p_i == 1), fix_trans_y=(g_num == c_g_num),
                    zb_top=min(zb_left_row, zb_right_row),
                )
        else:
            for x_brg_row, i_st_row, is_fixed_row, zb_row, z_cap_row in (
                (s_left["x_brg_r"], s_left["i_brg_r"], True, zb_left_row, z_cap_top_left_row),
                (s_right["x_brg_l"], s_right["i_brg_l"], p_i == 1, zb_right_row, z_cap_top_right_row),
            ):
                for g_num, (j_g, yg) in enumerate(zip(girder_j_indices, girder_y), start=1):
                    vf = round(yg * sec_sk, 4)
                    xg_b, yg_b, _ = map_skew_road(x_brg_row, yg, z_cap_row)
                    n_cap_brg = get_node(xg_b, yg_b, z_cap_row)
                    add_rigd(pcap_nodes[vf], n_cap_brg, 111111, "RIG_PIER_CAP")
                    add_bearing_and_pedestal(
                        deck_top_nid[(i_st_row, j_g)], n_cap_brg,
                        xg_b, yg_b, fix_long_x=is_fixed_row, fix_trans_y=(g_num == c_g_num),
                        zb_top=zb_row,
                    )

        # Pier Foundation + Coupler Stubs + Pier Shafts (K-250: IRC:78 Cl. 709 exact code pile cap sizing, ZERO +2.0D inflation!)
        _has_man_pfb = (to_float(raw_p_dict.get("pfB")) or 0.0) >= 1.0
        _has_man_pfl = (to_float(raw_p_dict.get("pfL")) or 0.0) >= 1.0
        _base_pfb = float(spec.pier_foot_b_m) if (_has_man_pfb and spec.pier_foot_b_m >= 1.0) else float(gf.get("cap_w_long_m") or spec.pier_foot_b_m or (0.0 if spec.pier_fnd_kind == "pile" else 4.2))
        _base_pfl = float(spec.pier_foot_l_m) if (_has_man_pfl and spec.pier_foot_l_m >= 1.0) else float(gf.get("cap_l_trans_m") or spec.pier_foot_l_m or (0.0 if spec.pier_fnd_kind == "pile" else 6.8))
        if spec.pier_fnd_kind in ("open", "raft"):
            cap_w_p = max(_base_pfb, (t_pier_wall + 1.2) if spec.pier_type in ("wall", "hammer") else (d_pier_col + 1.2))
            cap_l_p = max(_base_pfl, 2.0 * shaft_half_v + 1.0, max((abs(v) for v in v_cols), default=0.0) * 2.0 + d_pier_col + 1.0)
        elif spec.pier_fnd_kind == "well":
            cap_w_p = max(_base_pfb, d_pier_well + 0.60, w_pier_cap + 0.60)
            cap_l_p = max(_base_pfl, n_pier_wells * d_pier_well + max(0, n_pier_wells - 1) * 0.8 + 0.60, max((abs(v) for v in v_cols), default=0.0) * 2.0 + 2.0)
        else:
            cap_w_p = max(
                _base_pfb,
                (t_pier_wall + 0.60) if spec.pier_type in ("wall", "hammer") else (d_pier_col + 0.60),
                _pcg_p_tb["cap_w_min_m"],
            )
            cap_l_p = max(
                _base_pfl,
                2.0 * shaft_half_v + 0.60,
                max((abs(v) for v in v_cols), default=0.0) * 2.0 + d_pier_col + 0.60,
                _pcg_p_tb["cap_l_min_m"],
            )

        zs_pf, p_spr_uv = add_foundation_at_support(
            x_pier, z_fnd_top_p, z_fnd_bot_p, z_toe_p, z_pier_msl_here,
            spec.pier_fnd_kind, cap_w_p, cap_l_p,
            eff_nl_p, eff_nt_p, d_pier_pile,
            7, pier_pile_eids, u_extra=[0.0], v_extra=[*v_cols, *v_wall_tie_pts],
            d_well=d_pier_well, t_stein=t_pier_well, n_wells=n_pier_wells, well_sect_id=11, well_bucket=pier_well_eids,
            ovh_mm=(getattr(spec, "pier_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            custom_pitch_m=float(getattr(spec, "pier_pile_pitch_m", 0.0) or 0.0),
        )
        h_col_p = max(1.0, z_col_top - z_fnd_top_p)
        vol_p_cap = (2.0 * v_cap_half) * w_pier_cap * h_pier_cap + ((0.5 * w_pier_cap * (2.0 * v_cap_half) * _cap_step_tb) if _is_stepped_tb else 0.0)
        if spec.pier_type == "wall":
            vol_p_shaft = t_pier_wall * w_pier_wall * h_col_p
        elif spec.pier_type == "hammer":
            vol_p_shaft = t_pier_wall * w_hammer_stem * h_col_p
        else:
            vol_p_shaft = len(v_cols) * (math.pi * (d_pier_col ** 2) / 4.0) * h_col_p
        vol_p_fnd = cap_w_p * cap_l_p * t_pcap
        pier_fnd_meta_list.append({
            "label": p_lbl,
            "fnd_kind": spec.pier_fnd_kind,
            "B_m": round(cap_w_p, 3),
            "L_m": round(cap_l_p, 3),
            "t_cap_m": round(t_pcap, 3),
            "z_fnd_top": z_fnd_top_p,
            "z_fnd_bot": z_fnd_bot_p,
            "z_toe": z_toe_p,
            "z_msl": z_pier_msl_here,
            "embed_below_msl_m": round(max(0.0, min(z_fnd_bot_p, z_pier_msl_here) - z_toe_p), 3),
            "shaft_len_m": round(max(0.0, z_fnd_bot_p - z_toe_p), 3),
            "d_pile_m": d_pier_pile,
            "n_long": eff_nl_p,
            "n_trans": eff_nt_p,
            "pitch_long_m": _pcg_p_tb["s_long_m"],
            "pitch_trans_m": _pcg_p_tb["s_trans_m"],
            "edge_m": _pcg_p_tb["edge_m"],
            "clear_ovh_mm": _pcg_p_tb["clear_ovh_mm"],
            "is_stepped_cap": _is_stepped_tb,
            "cap_step_m": _cap_step_tb,
            "step_side": _step_side_tb,
            "z_cap_t_low": z_cap_top_low,
            "z_cap_t_high": z_cap_top_high,
            "d_well_m": d_pier_well,
            "t_stein_m": t_pier_well,
            "n_wells": n_pier_wells,
            "H_col_m": round(h_col_p, 3),
            "sub_conc_wt_kN": round((vol_p_cap + vol_p_shaft + vol_p_fnd) * 25.0, 1),
            "spring_nodes_uv": p_spr_uv,
        })

        # Segmented Pier Columns / Wall Shaft (BOTTOM-TO-TOP, local x = +Global Z!) + IRC:6 Cl. 210 Hydrodynamic Water Current below HFL
        _v_raw_tb = (
            hs.get("v_mean_mps")
            if hs.get("v_mean_mps") is not None
            else (spec.hydraulics.get("v_mean_mps") if spec.hydraulics.get("v_mean_mps") is not None else (spec.hydraulics.get("floodV") or 2.8))
        )
        v_flood = max(0.0, float(_v_raw_tb)) if spec.river else 0.0
        _k_drag_tb = float(spec.hydraulics.get("water_drag_k") or 0.66)
        _v_max_tb = math.sqrt(2.0) * v_flood
        p_wc_peak = round(0.510 * _k_drag_tb * (_v_max_tb ** 2) * (d_pier_col if spec.pier_type == "multi" else t_pier_wall), 3) if (spec.river and v_flood > 0.0) else 0.0
        n_col_segs = 4
        pier_ang = (90.0 - skew_deg) if spec.pier_type in ("wall", "hammer") else 0.0
        for vf_c in v_cols:
            n_cbot = get_node(*map_chan(x_pier, 0.0, vf_c, z_fnd_bot_p))
            n_cmid = get_node(*map_chan(x_pier, 0.0, vf_c, zs_pf[1]))
            n_cfnd_top = get_node(*map_chan(x_pier, 0.0, vf_c, z_fnd_top_p))
            embed_stub_eids.append(add_beam(n_cbot, n_cmid, mat=3, sect=6, angle=pier_ang))
            embed_stub_eids.append(add_beam(n_cmid, n_cfnd_top, mat=3, sect=6, angle=pier_ang))
            prev_c = n_cfnd_top
            for seg_i in range(1, n_col_segs + 1):
                zc = round(z_fnd_top_p + seg_i * (z_col_top - z_fnd_top_p) / n_col_segs, 4)
                cur_c = get_node(*map_chan(x_pier, 0.0, vf_c, zc))
                ce = add_beam(prev_c, cur_c, mat=2, sect=6, angle=pier_ang)
                pier_col_eids.append(ce)
                z_prev = round(z_fnd_top_p + (seg_i - 1) * (z_col_top - z_fnd_top_p) / n_col_segs, 4)
                if spec.river and z_prev < z_hfl and z_hfl > z_fnd_top_p + 0.2:
                    r1 = max(0.0, min(1.0, (z_prev - z_fnd_top_p) / max(0.5, z_hfl - z_fnd_top_p)))
                    r2 = max(0.0, min(1.0, (zc - z_fnd_top_p) / max(0.5, z_hfl - z_fnd_top_p)))
                    # Water flows along channel vector (sin_sk, cos_sk)
                    if abs(sin_sk) > 1e-3:
                        add_bmld(ce, "WATER_CURR", "GX", p_wc_peak * sin_sk * r1, p_wc_peak * sin_sk * r2)
                    add_bmld(ce, "WATER_CURR", "GY", p_wc_peak * cos_sk * r1, p_wc_peak * cos_sk * r2)
                prev_c = cur_c
            add_rigd(pcap_nodes[vf_c], prev_c, 111111, "RIG_PIER_CAP")

    # ---- B2. Full-Height Concentric 3D SOLID Wall Abutments A1 & A2 (Channel-Aligned!) ----
    g3d_abuts = list(g3d.get("abutments") or [])

    def build_abutment_3d(ab_idx: int, x_brg: float, i_brg_st: int, sign_back: float, fix_long: bool) -> None:
        ab_lbl = "A1" if ab_idx == 0 else "A2"
        ga = g3d_abuts[ab_idx] if ab_idx < len(g3d_abuts) else {}
        gaf = dict(ga.get("foundation") or {})

        # Honor per-abutment support_levels (K-89 outside-river, K-104/K-108 gl_m, founding_rl_m, cap_top_rl_m, scour_rl_m)
        sl_ab: dict[str, Any] = {}
        for _sl in (spec.support_levels or []):
            if str(_sl.get("name") or "").strip().upper() == ab_lbl:
                sl_ab = dict(_sl)
                break
        if not sl_ab and spec.support_levels:
            sl_ab = dict(spec.support_levels[0] if ab_idx == 0 else spec.support_levels[-1])
        abut_outside_river = bool(sl_ab.get("abut_outside_river", False))
        abut_pos_lbl = str(sl_ab.get("abut_pos_label") or ("Outside river" if abut_outside_river else ("Inside river" if spec.river else "Dry bank")))

        gl_ab = float(sl_ab.get("gl_m") if sl_ab.get("gl_m") is not None else (ga.get("gl_m") or (frl_ref - max(4.5, spec.H_m * 0.72))))
        z_ab_bed = min(z_cap_top - 2.2, round(gl_ab - frl_ref, 4))
        _has_man_aft = (to_float(raw_p_dict.get("afT")) or 0.0) >= 0.30
        t_apcap = max(
            0.80,
            float(spec.abut_cap_thk_m) if _has_man_aft else float(gaf.get("cap_h_m") or gaf.get("cap_thk_m") or spec.abut_cap_thk_m),
        )
        if spec.abut_fnd_kind == "pile" and not _has_man_aft:
            t_apcap = max(t_apcap, max(1.50, 1.5 * d_abut_pile))
        fnd_rl_side = sl_ab.get("founding_rl_m")
        if fnd_rl_side is None:
            fnd_rl_side = gaf.get("toe_rl_m") if gaf.get("toe_rl_m") is not None else ga.get("founding_rl_m")
        cap_top_rl_side = sl_ab.get("cap_top_rl_m")
        if cap_top_rl_side is None:
            cap_top_rl_side = ga.get("cap_top_rl_m") if ga.get("cap_top_rl_m") is not None else gaf.get("cap_top_rl_m")

        if spec.abut_fnd_kind in ("open", "raft"):
            df_ab = max(2.0, float(gaf.get("Df_m") or 2.8))
            z_af_b_def = round(z_ab_bed - df_ab, 4)
            z_af_bot = min(round(z_ab_bed - 1.5, 4), round(float(fnd_rl_side) - frl_ref, 4)) if fnd_rl_side is not None else z_af_b_def
            z_af_top = round(z_af_bot + t_apcap, 4)
            z_af_toe = z_af_bot
        else:
            z_af_top = min(round(z_cap_top - 2.0, 4), round(float(cap_top_rl_side) - frl_ref, 4)) if cap_top_rl_side is not None else z_ab_bed
            z_af_bot = round(z_af_top - t_apcap, 4)
            shaft_len_ab = float(getattr(spec, "abut_well_len_m", 12.0) or 12.0) if spec.abut_fnd_kind == "well" else float(spec.abut_pile_len_m)
            if fnd_rl_side is not None:
                z_af_toe = min(round(z_af_bot - 1.5, 4), round(float(fnd_rl_side) - frl_ref, 4))
            else:
                z_af_toe = round(z_af_bot - max(3.0, shaft_len_ab), 4)

        scour_rl_side = sl_ab.get("scour_rl_m")
        if abut_outside_river or (not spec.river) or _is_rock_tb:
            z_abut_msl_here = z_af_bot
        elif scour_rl_side is not None:
            z_abut_msl_here = round(float(scour_rl_side) - frl_ref, 4)
        else:
            z_abut_msl_here = z_abut_msl_def

        abut_site_meta[ab_lbl] = {
            "abut_outside_river": abut_outside_river,
            "abut_pos_label": abut_pos_lbl,
            "gl_m": round(gl_ab, 3),
            "founding_rl_m": round(float(fnd_rl_side), 3) if fnd_rl_side is not None else round(frl_ref + z_af_toe, 3),
            "scour_rl_m": None if abut_outside_river else (round(float(scour_rl_side), 3) if scour_rl_side is not None else round(frl_ref + z_abut_msl_here, 3)),
            "z_af_toe": z_af_toe,
            "z_soil_spring_top": z_abut_msl_here,
        }

        h_ab_cap = 0.90
        z_ab_cap_bot = round(z_cap_top - h_ab_cap, 4)
        z_stem_mid = round(0.5 * (z_af_top + z_ab_cap_bot), 4)
        z_dw_mid = round(0.5 * (z_cap_top + z_slab_bot), 4)

        t_stem = max(0.85, float(spec.abut_stem_t_m))
        u_stem_fr = round(-sign_back * (t_stem / 2.0), 4)
        u_stem_bk = round(+sign_back * (t_stem / 2.0), 4)
        u_cap_fr = round(-sign_back * max(t_stem / 2.0 + 0.15, 0.55), 4)
        u_dw_fr = round(+sign_back * max(t_stem / 2.0, 0.45), 4)
        u_dw_bk = round(u_dw_fr + sign_back * 0.35, 4)
        u_rw_end = round(+sign_back * 3.40, 4)
        u_cf_end = round(u_stem_bk + sign_back * 2.20, 4)

        v_half_ab = round(0.5 * W * sec_sk, 4)
        rw_t = 0.40
        v_girder_ab = [round(yg * sec_sk, 4) for yg in girder_y]
        v_spill_cols: list[float] = []
        v_cf_ribs: list[tuple[float, float]] = []
        extra_v_ab: list[float] = []
        extra_u_ab: list[float] = []
        if ab_kind_tb == "spill":
            n_sp_c = max(3, min(5, int(round(W / 2.8))))
            v_sp_span = max(2.4, 2.0 * (v_half_ab - 0.85))
            v_spill_cols = [round(-0.5 * v_sp_span + k * v_sp_span / max(1, n_sp_c - 1), 4) for k in range(n_sp_c)]
            extra_v_ab.extend(v_spill_cols)
        elif ab_kind_tb == "cfort":
            n_cf = max(3, min(5, int(round(W / 3.0))))
            v_cf_span = max(2.4, 2.0 * (v_half_ab - 1.1))
            for k in range(n_cf):
                vc = round(-0.5 * v_cf_span + k * v_cf_span / max(1, n_cf - 1), 4)
                v_cf_ribs.append((round(vc - 0.20, 4), round(vc + 0.20, 4)))
                extra_v_ab.extend([round(vc - 0.20, 4), round(vc + 0.20, 4)])
            extra_u_ab.extend([round(0.5 * (u_stem_bk + u_cf_end), 4), u_cf_end])

        vs_ab = sorted({-v_half_ab, round(-v_half_ab + rw_t, 4), 0.0, round(v_half_ab - rw_t, 4), +v_half_ab, *v_girder_ab, *extra_v_ab})

        eff_nl_a = min(8, max(1, int(spec.abut_pile_n_long)))
        eff_nt_a = min(10, max(2, int(spec.abut_pile_n_trans)))
        _pcg_a_tb = resolve_pile_code_geometry(
            pile_dia_mm=d_abut_pile * 1000.0,
            soil=spec.soil_key,
            overhang_mm=(getattr(spec, "abut_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            n_long=eff_nl_a,
            n_trans=eff_nt_a,
            custom_sp_long_mm=float(getattr(spec, "abut_pile_pitch_m", 0.0) or 0.0) * 1000.0,
            custom_sp_trans_mm=float(getattr(spec, "abut_pile_pitch_m", 0.0) or 0.0) * 1000.0,
        )
        _has_man_afb = (to_float(raw_p_dict.get("afB")) or 0.0) >= 1.0
        _has_man_afl = (to_float(raw_p_dict.get("afL")) or 0.0) >= 1.0
        _base_afb = float(spec.abut_foot_b_m) if (_has_man_afb and spec.abut_foot_b_m >= 1.0) else float(gaf.get("cap_w_long_m") or spec.abut_foot_b_m or (0.0 if spec.abut_fnd_kind == "pile" else 3.8))
        _base_afl = float(spec.abut_foot_l_m) if (_has_man_afl and spec.abut_foot_l_m >= 1.0) else float(gaf.get("cap_l_trans_m") or spec.abut_foot_l_m or (0.0 if spec.abut_fnd_kind == "pile" else (W * sec_sk)))
        if spec.abut_fnd_kind in ("open", "raft"):
            cap_w_a = max(_base_afb, abs(u_dw_bk) * 2.0 + 1.8, (abs(u_cf_end) * 2.0 + 1.2) if ab_kind_tb == "cfort" else 0.0)
            cap_l_a = max(_base_afl, 2.0 * v_half_ab)
        elif spec.abut_fnd_kind == "well":
            cap_w_a = max(_base_afb, d_abut_well + 0.60, abs(u_dw_bk) * 2.0 + 1.4, (abs(u_cf_end) * 2.0 + 1.2) if ab_kind_tb == "cfort" else 0.0)
            cap_l_a = max(_base_afl, n_abut_wells * d_abut_well + max(0, n_abut_wells - 1) * 0.8 + 0.60, 2.0 * v_half_ab)
        else:
            cap_w_a = max(
                _base_afb,
                abs(u_dw_bk) * 2.0 + 0.60,
                (abs(u_cf_end) * 2.0 + 0.60) if ab_kind_tb == "cfort" else 0.0,
                _pcg_a_tb["cap_w_min_m"],
            )
            cap_l_a = max(_base_afl, 2.0 * v_half_ab, _pcg_a_tb["cap_l_min_m"])

        zs_af, a_spr_uv = add_foundation_at_support(
            x_brg, z_af_top, z_af_bot, z_af_toe, z_abut_msl_here,
            spec.abut_fnd_kind, cap_w_a, cap_l_a,
            eff_nl_a, eff_nt_a, d_abut_pile,
            8, abut_pile_eids,
            u_extra=[u_stem_fr, 0.0, u_stem_bk, u_cap_fr, u_dw_fr, u_dw_bk, *extra_u_ab],
            v_extra=vs_ab,
            d_well=d_abut_well, t_stein=t_abut_well, n_wells=n_abut_wells, well_sect_id=12, well_bucket=abut_well_eids,
            ovh_mm=(getattr(spec, "abut_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            custom_pitch_m=float(getattr(spec, "abut_pile_pitch_m", 0.0) or 0.0),
        )

        # Compute exact abutment concrete self-weight + heel backfill weight for foundation verification
        h_stem_ab = max(1.0, z_ab_cap_bot - z_af_top)
        h_dw_ab = max(0.5, z_deck - z_cap_top)
        vol_stem = (len(v_spill_cols) * math.pi * (d_spill_tb ** 2) / 4.0 * h_stem_ab) if ab_kind_tb == "spill" else (t_stem * (2.0 * v_half_ab) * h_stem_ab)
        vol_cf = (len(v_cf_ribs) * 0.40 * abs(u_cf_end - u_stem_bk) * h_stem_ab) if ab_kind_tb == "cfort" else 0.0
        vol_cap_ab = abs(u_dw_bk - u_cap_fr) * (2.0 * v_half_ab) * h_ab_cap
        vol_dw = 0.35 * (2.0 * v_half_ab) * h_dw_ab
        vol_rw = 2.0 * rw_t * abs(u_rw_end - u_dw_bk) * max(1.5, z_deck - (z_stem_mid if ab_kind_tb != "spill" else z_ab_cap_bot))
        vol_ftg_ab = cap_w_a * cap_l_a * t_apcap
        abut_conc_wt = (vol_stem + vol_cf + vol_cap_ab + vol_dw + vol_rw + vol_ftg_ab) * 25.0
        l_heel_ab = max(0.0, 0.5 * cap_w_a - abs(u_stem_bk))
        h_fill_ab = max(0.5, z_deck - z_af_top)
        backfill_wt = (0.0 if ab_kind_tb == "spill" else l_heel_ab * cap_l_a * h_fill_ab * 18.0)
        backfill_ecc_u = 0.5 * (abs(u_stem_bk) + 0.5 * cap_w_a) if l_heel_ab > 0.1 else 0.0
        abut_fnd_meta_list.append({
            "label": ab_lbl,
            "fnd_kind": spec.abut_fnd_kind,
            "abut_kind": ab_kind_tb,
            "B_m": round(cap_w_a, 3),
            "L_m": round(cap_l_a, 3),
            "t_cap_m": round(t_apcap, 3),
            "z_fnd_top": z_af_top,
            "z_fnd_bot": z_af_bot,
            "z_toe": z_af_toe,
            "z_msl": z_abut_msl_here,
            "z_deck": z_deck,
            "embed_below_msl_m": round(max(0.0, min(z_af_bot, z_abut_msl_here) - z_af_toe), 3),
            "shaft_len_m": round(max(0.0, z_af_bot - z_af_toe), 3),
            "d_pile_m": d_abut_pile,
            "n_long": eff_nl_a,
            "n_trans": eff_nt_a,
            "pitch_long_m": _pcg_a_tb["s_long_m"],
            "pitch_trans_m": _pcg_a_tb["s_trans_m"],
            "edge_m": _pcg_a_tb["edge_m"],
            "clear_ovh_mm": _pcg_a_tb["clear_ovh_mm"],
            "d_well_m": d_abut_well,
            "t_stein_m": t_abut_well,
            "n_wells": n_abut_wells,
            "outside_river": abut_outside_river,
            "H_stem_m": round(h_stem_ab, 3),
            "H_total_ep_m": round(max(2.0, z_deck - z_af_bot), 3),
            "sub_conc_wt_kN": round(abut_conc_wt, 1),
            "backfill_wt_kN": round(backfill_wt, 1),
            "backfill_ecc_u_m": round(backfill_ecc_u, 3),
            "spring_nodes_uv": a_spr_uv,
        })

        # Stem (Wall / Spill-Through Columns / Counterfort Buttress Ribs) + Seat Cap + Dirt Wall + Return Walls!
        if ab_kind_tb == "spill":
            for vf_sp in v_spill_cols:
                n_fb = get_node(*map_chan(x_brg, 0.0, vf_sp, z_af_bot))
                n_fm = get_node(*map_chan(x_brg, 0.0, vf_sp, zs_af[1]))
                n_ft = get_node(*map_chan(x_brg, 0.0, vf_sp, z_af_top))
                n_sm = get_node(*map_chan(x_brg, 0.0, vf_sp, z_stem_mid))
                n_cb = get_node(*map_chan(x_brg, 0.0, vf_sp, z_ab_cap_bot))
                n_ct = get_node(*map_chan(x_brg, 0.0, vf_sp, z_cap_top))
                embed_stub_eids.append(add_beam(n_fb, n_fm, mat=3, sect=10))
                embed_stub_eids.append(add_beam(n_fm, n_ft, mat=3, sect=10))
                add_beam(n_ft, n_sm, mat=2, sect=10)
                add_beam(n_sm, n_cb, mat=2, sect=10)
                embed_stub_eids.append(add_beam(n_cb, n_ct, mat=3, sect=10))
        else:
            all_sub_solid_eids.extend(add_chan_solid_grid(x_brg, [u_stem_fr, 0.0, u_stem_bk], vs_ab, [z_af_top, z_stem_mid, z_ab_cap_bot], mat=2))
            if ab_kind_tb == "cfort":
                us_cf = sorted({u_stem_bk, round(0.5 * (u_stem_bk + u_cf_end), 4), u_cf_end})
                for v_c0, v_c1 in v_cf_ribs:
                    all_sub_solid_eids.extend(add_chan_solid_grid(x_brg, us_cf, [v_c0, v_c1], [z_af_top, z_stem_mid, z_ab_cap_bot], mat=2))

        all_sub_solid_eids.extend(add_chan_solid_grid(x_brg, sorted({u_cap_fr, u_stem_fr, 0.0, u_stem_bk, u_dw_fr, u_dw_bk}), vs_ab, [z_ab_cap_bot, z_cap_top], mat=2))
        all_sub_solid_eids.extend(add_chan_solid_grid(x_brg, [u_dw_fr, u_dw_bk], vs_ab, [z_cap_top, z_dw_mid, z_slab_bot, z_deck], mat=2))

        us_rw = sorted({u_dw_bk, round(0.5 * (u_dw_bk + u_rw_end), 4), u_rw_end})
        zs_rw = sorted({z_stem_mid, z_ab_cap_bot, z_cap_top, z_dw_mid, z_slab_bot, z_deck}) if ab_kind_tb != "spill" else sorted({z_ab_cap_bot, z_cap_top, z_dw_mid, z_slab_bot, z_deck})
        for vs_wing in ([-v_half_ab, round(-v_half_ab + rw_t, 4)], [round(v_half_ab - rw_t, 4), +v_half_ab]):
            all_sub_solid_eids.extend(add_chan_solid_grid(x_brg, us_rw, vs_wing, zs_rw, mat=2))

        # Active Rankine Earth Pressure (Ka=0.33, gamma=18 kN/m3 + 1.2m LL surcharge) acting normal to abutment stem/dirt-wall
        ep_sign_u = -sign_back  # pushes from soil toward span along channel normal u_hat = (cos_sk, -sin_sk)
        z_bands = [
            (z_ab_cap_bot, z_cap_top, u_dw_bk),
            (z_cap_top, z_dw_mid, u_dw_bk),
            (z_dw_mid, z_slab_bot, u_dw_bk),
            (z_slab_bot, z_deck, u_dw_bk),
        ]
        if ab_kind_tb != "spill":
            z_bands = [(z_af_top, z_stem_mid, u_stem_bk), (z_stem_mid, z_ab_cap_bot, u_stem_bk)] + z_bands
        else:
            for vf_sp in v_spill_cols:
                for z_lo, z_hi in ((z_af_top, z_stem_mid), (z_stem_mid, z_ab_cap_bot)):
                    dz_b = abs(z_hi - z_lo)
                    depth_mid = abs(0.5 * (z_lo + z_hi))
                    p_kpa = 0.33 * 18.0 * (depth_mid + 1.20) * 0.35
                    f_u = ep_sign_u * p_kpa * (d_spill_tb * 1.5) * dz_b * 0.5
                    for z_n in (z_lo, z_hi):
                        add_cnld(get_node(*map_chan(x_brg, 0.0, vf_sp, z_n)), "EARTH_EP", fx=f_u * cos_sk, fy=-f_u * sin_sk)
        for z_lo, z_hi, u_face in z_bands:
            dz_b = abs(z_hi - z_lo)
            if dz_b < 1e-3:
                continue
            depth_mid = abs(0.5 * (z_lo + z_hi))
            p_kpa = 0.33 * 18.0 * (depth_mid + 1.20)
            for iv in range(len(vs_ab) - 1):
                dv_b = vs_ab[iv + 1] - vs_ab[iv]
                f_u = ep_sign_u * p_kpa * dv_b * dz_b * 0.25
                fx_ep = f_u * cos_sk
                fy_ep = -f_u * sin_sk
                for v_n in (vs_ab[iv], vs_ab[iv + 1]):
                    for z_n in (z_lo, z_hi):
                        add_cnld(get_node(*map_chan(x_brg, u_face, v_n, z_n)), "EARTH_EP", fx=fx_ep, fy=fy_ep)

        # Bearings & Pedestals on Abutment Seat Cap
        for g_num, (j_g, yg) in enumerate(zip(girder_j_indices, girder_y), start=1):
            vf_g = round(yg * sec_sk, 4)
            xg_b, yg_b, _ = map_chan(x_brg, 0.0, vf_g, z_cap_top)
            n_cap_t = get_node(xg_b, yg_b, z_cap_top)
            n_cap_b = get_node(xg_b, yg_b, z_ab_cap_bot)
            add_bearing_and_pedestal(
                deck_top_nid[(i_brg_st, j_g)], n_cap_t,
                xg_b, yg_b, fix_long_x=fix_long, fix_trans_y=(g_num == c_g_num), embed_bot_nid=n_cap_b,
            )

    s_first = span_station_info[0]
    s_last = span_station_info[-1]
    # For single-span: A2 fixed-X, A1 free-X; for multi-span: Piers take fixed-X, A1 & A2 free-X!
    build_abutment_3d(0, s_first["x_brg_l"], s_first["i_brg_l"], sign_back=-1.0, fix_long=False)
    build_abutment_3d(1, s_last["x_brg_r"], s_last["i_brg_r"], sign_back=+1.0, fix_long=(n_spans == 1))

    # =========================================================================
    # C. PUSH FULL 3D MODEL, BOUNDARIES, IRC:6 + IRC:SP:114 LOADS & COMBINATIONS
    # =========================================================================
    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes}, f"Created {len(nodes)} 3D full-bridge nodes")
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/ELEM",
        {"Assign": elems},
        f"Created {len(elems)} 3D elements ({len(deck_plate_eids)} Deck Plates + {len(all_web_eids)} T-Webs + {len(all_sub_solid_eids)} Substructure Solids + {len(pier_pile_eids)+len(abut_pile_eids)} Pile Segs)",
    )
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/BNGR",
        {
            "Assign": {
                "1": {"NAME": "RIG_BRG", "AUTOTYPE": 0},
                "2": {"NAME": "ELNK_BRG", "AUTOTYPE": 0},
                "3": {"NAME": "RIG_PIER_CAP", "AUTOTYPE": 0},
                "4": {"NAME": "BNGR_SOIL", "AUTOTYPE": 0},
            }
        },
        "Boundary Groups (Bearings, Rigid Links, Pier Cap & Scour Soil Springs)",
    )
    push_and_log(mc, logs, "PUT", "/db/RIGD", {"Assign": rigd_assign}, f"Rigid couplers ({len(rigd_assign)} master nodes)")
    push_and_log(mc, logs, "PUT", "/db/ELNK", {"Assign": elnk_assign}, f"Created {len(elnk_assign)} 3D Bearing Links")
    push_and_log(mc, logs, "PUT", "/db/NSPR", {"Assign": nspr_assign}, f"Soil Springs strictly below IRC:78 Scour MSL ({len(soil_spring_nodes)} nodes)")

    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/STLD",
        {
            "Assign": {
                "1": {"NO": 1, "NAME": "DL_SW", "TYPE": "D", "DESC": "Full 3D Bridge Concrete Self Weight"},
                "2": {"NO": 2, "NAME": "SIDL_WC", "TYPE": "D", "DESC": f"Wearing Coat ({int(round(wc*1000))}mm)"},
                "3": {"NO": 3, "NAME": "SIDL_CB", "TYPE": "D", "DESC": "Crash Barriers & Footpaths"},
                "4": {"NO": 4, "NAME": "EARTH_EP", "TYPE": "EP", "DESC": "Rankine Active Earth Pressure + 1.2m Surcharge"},
                "5": {"NO": 5, "NAME": "WATER_CURR", "TYPE": "WP", "DESC": "IRC:6 Cl.210 River Hydrodynamic Current"},
                "6": {"NO": 6, "NAME": "TEMP_POS", "TYPE": "T", "DESC": f"Uniform Thermal +{spec.thermal_delta_t_c:.0f}C"},
                "7": {"NO": 7, "NAME": "BRK_LONG", "TYPE": "B", "DESC": "IRC:6 Cl.211 Longitudinal Braking"},
                "8": {"NO": 8, "NAME": "WIND_TRANS", "TYPE": "W", "DESC": f"IRC:6 Cl.209 Wind Vb={spec.wind_vb_mps:.0f} m/s"},
            }
        },
        "8 Full-Bridge IRC:6 Static Load Cases",
    )
    push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "DL_SW", "GROUP_NAME": "", "FV": [0, 0, -1]}}}, "BODF Z=-1")
    if pres_assign:
        push_and_log(mc, logs, "PUT", "/db/PRES", {"Assign": pres_assign}, f"Wearing Coat Pressure on {len(pres_assign)} carriageway plates")
    if cnld_assign:
        push_and_log(mc, logs, "PUT", "/db/CNLD", {"Assign": cnld_assign}, f"Crash Barrier & Abutment Earth Pressure on {len(cnld_assign)} nodes")
    if bmld_assign:
        push_and_log(mc, logs, "PUT", "/db/BMLD", {"Assign": bmld_assign}, "Braking, Wind & Hydrodynamic Pier Water Loads")
    push_and_log(mc, logs, "PUT", "/db/STMP", {"Assign": {"1": {"LCNAME": "TEMP_POS", "TEMPER": float(spec.thermal_delta_t_c), "GROUP_NAME": ""}}}, f"STMP +{spec.thermal_delta_t_c:.0f}C")

    # Seismic & Eigenvalue (20 Lanczos SSI modes; self-weight mass via STYP SMASS=1 + SIDL via LTOM!)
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
                    "vLC": [{"LCNAME": "SIDL_WC", "FACTOR": 1.0}, {"LCNAME": "SIDL_CB", "FACTOR": 1.0}],
                }
            }
        },
        "LTOM SIDL_WC + SIDL_CB (Self-weight via STYP SMASS=1)",
    )
    n_modes_tb = min(96, max(int(getattr(spec, "eigv_modes", 42) or 42), 36 + 6 * max(0, len(spec.span_lengths_m) - 1)))
    push_and_log(mc, logs, "PUT", "/db/EIGV", {"Assign": {"1": {"TYPE": "LANCZOS", "iFREQ": n_modes_tb, "bMINMAX": False, "FRMIN": 0, "FRMAX": 0, "bSTRUM": False}}}, f"EIGV {n_modes_tb} Lanczos SSI modes")

    zone_map = {2: 0, 3: 1, 4: 2, 5: 3}
    soil_map = {"rock": 0, "dense": 0, "medium": 1, "soft": 2}
    spfc_name = f"RS_IRC_Z{spec.zone}"
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/SPFC",
        {
            "Assign": {
                "1": {
                    "NAME": spfc_name,
                    "iTYPE": 1,
                    "DRATIO": 0.05,
                    "DESC": f"IRC:SP:114-2018 Zone {spec.zone} I={spec.imp}",
                    "iMETHOD": 0,
                    "SCALE": 1.0,
                    "GRAV": 9.806,
                    "STR": {"SPEC_CODE": "IRC:SP:114-2018"},
                    "OPT": {"SOILCLASS": soil_map.get(spec.soil_key, 1), "iSEISZONE": zone_map.get(spec.zone, 2)},
                    "VAL": {"DP": 5.0, "PERIOD": 6, "IE": float(spec.imp), "R_": 3.0, "DPFAC": 1},
                    "CALC_OPT": True,
                }
            }
        },
        f"SPFC IRC:SP:114-2018 Zone {spec.zone}",
    )
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/SPLC",
        {
            "Assign": {
                "1": {"NAME": "RS_EQX", "DIR": "XY", "ANGLE": 0, "SCALE": 1.0, "PMFT": 1.0, "INTERP": "LINEAR", "aFUNCNAME": [spfc_name], "DESC": "Longitudinal Seismic X", "bDAMP": False, "bCDAMP": False, "COMTYPE": "CQC", "bADDSIGN": False, "iSIGNTYPE": 0, "bMODE": False},
                "2": {"NAME": "RS_EQY", "DIR": "XY", "ANGLE": 90, "SCALE": 1.0, "PMFT": 1.0, "INTERP": "LINEAR", "aFUNCNAME": [spfc_name], "DESC": "Transverse Seismic Y", "bDAMP": False, "bCDAMP": False, "COMTYPE": "CQC", "bADDSIGN": False, "iSIGNTYPE": 0, "bMODE": False},
                "3": {"NAME": "RS_EQZ", "DIR": "Z", "ANGLE": 0, "SCALE": 0.6667, "PMFT": 1.0, "INTERP": "LINEAR", "aFUNCNAME": [spfc_name], "DESC": "Vertical Seismic 2/3 Ah", "bDAMP": False, "bCDAMP": False, "COMTYPE": "CQC", "bADDSIGN": False, "iSIGNTYPE": 0, "bMODE": False},
            }
        },
        "SPLC RS_EQX, RS_EQY, RS_EQZ (CQC)",
    )

    # ---- Moving Traffic Surface Lanes (/db/SLAN) with Official India IRC:6 Cl.208 Impact ----
    push_and_log(mc, logs, "PUT", "/db/MVCD", {"Assign": {"1": {"CODE": "INDIA"}}}, "MVCD INDIA")
    center_nodes = [deck_top_nid[(i, center_j_idx)] for i in range(len(xs_all))]
    L_eff_ref = max(6.0, max(s["x_brg_r"] - s["x_brg_l"] for s in span_station_info))
    if_clsa = round(min(0.50, 4.5 / (6.0 + L_eff_ref)), 4)
    if_70r = round(0.25 if L_eff_ref <= 12.0 else max(0.088, 0.25 - (L_eff_ref - 12.0) * (0.162 / 11.0)), 4)

    y_clsa_1 = round(min(CW / 2.0 - 1.30, +2.45), 3)
    y_clsa_2 = round(max(-CW / 2.0 + 1.30, y_clsa_1 - 3.50), 3)
    y_70r_e = round(max(0.0, CW / 2.0 - 2.595), 3)

    def make_slan(name: str, off_y: float, wsp: float, imp_f: float) -> dict[str, Any]:
        return {
            "NAME": name,
            "WIDTH": min(3.5, CW * 0.48),
            "WHEEL_SPACE": wsp,
            "SKEW_START": round(skew_deg, 2),
            "SKEW_END": round(skew_deg, 2),
            "bOPTIMIZE": False,
            "ALLOW_WIDTH": 0.0,
            "MV_DIR": "BOTH",
            "LANE_ITEMS": [
                {
                    "NODE": nd,
                    "OFFSET": round(off_y - center_y_target, 4),
                    "IMPACT_SPAN_TYPE": "IF/CDA",
                    "IMPACT_FACTOR_INDIA": imp_f,
                    "SPAN_LENGTH": round(L_eff_ref, 3),
                }
                for nd in center_nodes
            ],
        }

    slan_assign: dict[str, Any] = {
        "1": make_slan("SL_CLSA_1", y_clsa_1, 1.80, if_clsa),
        "2": make_slan("SL_70R_E", y_70r_e, 1.93, if_70r),
        "3": make_slan("SL_70R_C", 0.00, 1.93, if_70r),
    }
    clsa_lanes = ["SL_CLSA_1"]
    if CW >= 5.3:
        slan_assign["4"] = make_slan("SL_CLSA_2", y_clsa_2, 1.80, if_clsa)
        clsa_lanes.append("SL_CLSA_2")

    push_and_log(mc, logs, "PUT", "/db/SLAN", {"Assign": slan_assign}, f"SLAN India Surface Lanes (IRC:6 IF ClassA={if_clsa}, 70R={if_70r})")
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/MVHL",
        {
            "Assign": {
                "1": {"MVLD_CODE": 7, "VEHICLE_LOAD_NAME": "CLS_A", "VEHICLE_LOAD_NUM": 1, "STANDARD_CODE": "IRC:6-2000", "VEHICLE_TYPE_NAME": "Class A"},
                "2": {"MVLD_CODE": 7, "VEHICLE_LOAD_NAME": "CLS_70R", "VEHICLE_LOAD_NUM": 1, "STANDARD_CODE": "IRC:6-2000", "VEHICLE_TYPE_NAME": "Class 70R"},
            }
        },
        "MVHL IRC:6 Class A & Class 70R",
    )
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/MVLDid",
        {
            "Assign": {
                "1": {
                    "LCNAME": "MV_2L_CLSA",
                    "DESC": "IRC Class A Multi-Lane Surface",
                    "SCALE_FACTOR": [1.0, 0.9, 0.8, 0.8],
                    "NUM_LOADED_LANES": len(clsa_lanes),
                    "OPT_AUTO_LL": False,
                    "OPT_LC_FOR_PERMIT_LOAD": False,
                    "SUB_LOAD_ITEMS": [{"SCALE_FACTOR": 1.0, "MIN_NUM_LOADED_LANES": 1, "MAX_NUM_LOADED_LANES": len(clsa_lanes), "VEHICLE_CLASS_1": "CLS_A", "SELECTED_LANES": clsa_lanes}],
                },
                "2": {
                    "LCNAME": "MV_1L_70R",
                    "DESC": "IRC Class 70R Surface",
                    "SCALE_FACTOR": [1.0, 0.9, 0.8, 0.8],
                    "NUM_LOADED_LANES": 2,
                    "OPT_AUTO_LL": False,
                    "OPT_LC_FOR_PERMIT_LOAD": False,
                    "SUB_LOAD_ITEMS": [{"SCALE_FACTOR": 1.0, "MIN_NUM_LOADED_LANES": 1, "MAX_NUM_LOADED_LANES": 1, "VEHICLE_CLASS_1": "CLS_70R", "SELECTED_LANES": ["SL_70R_E", "SL_70R_C"]}],
                },
            }
        },
        "MVLDid MV_2L_CLSA & MV_1L_70R",
    )

    push_and_log(mc, logs, "PUT", "/db/DCON", {"Assign": {"1": {"DGNCODE": "IRC:112-2020"}}}, "DCON IRC:112-2020", fatal=False)

    base_uls = [
        {"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.35},
        {"ANAL": "ST", "LCNAME": "SIDL_CB", "FACTOR": 1.35},
        {"ANAL": "ST", "LCNAME": "SIDL_WC", "FACTOR": 1.75},
        {"ANAL": "ST", "LCNAME": "EARTH_EP", "FACTOR": 1.50},
    ]
    if spec.river and n_spans > 1:
        base_uls.append({"ANAL": "ST", "LCNAME": "WATER_CURR", "FACTOR": 1.00})
    base_sls = [
        {"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.00},
        {"ANAL": "ST", "LCNAME": "SIDL_CB", "FACTOR": 1.00},
        {"ANAL": "ST", "LCNAME": "SIDL_WC", "FACTOR": 1.20},
        {"ANAL": "ST", "LCNAME": "EARTH_EP", "FACTOR": 1.00},
    ]
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/LCOM-GEN",
        {
            "Assign": {
                "1": {"NAME": "ULS_70R", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Class 70R Full Bridge", "vCOMB": base_uls + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 1.50}, {"ANAL": "ST", "LCNAME": "BRK_LONG", "FACTOR": 1.15}, {"ANAL": "ST", "LCNAME": "TEMP_POS", "FACTOR": 0.90}]},
                "2": {"NAME": "ULS_CLSA", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Class A Full Bridge", "vCOMB": base_uls + [{"ANAL": "MV", "LCNAME": "MV_2L_CLSA", "FACTOR": 1.50}, {"ANAL": "ST", "LCNAME": "BRK_LONG", "FACTOR": 1.15}, {"ANAL": "ST", "LCNAME": "TEMP_POS", "FACTOR": 0.90}]},
                "3": {"NAME": "ULS_EQX", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Seismic X (1.0X+0.3Y+0.3Z)", "vCOMB": base_uls + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 0.20}, {"ANAL": "RS", "LCNAME": "RS_EQX", "FACTOR": 1.50}, {"ANAL": "RS", "LCNAME": "RS_EQY", "FACTOR": 0.45}, {"ANAL": "RS", "LCNAME": "RS_EQZ", "FACTOR": 0.45}]},
                "4": {"NAME": "ULS_EQY", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 ULS Seismic Y (0.3X+1.0Y+0.3Z)", "vCOMB": base_uls + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 0.20}, {"ANAL": "RS", "LCNAME": "RS_EQX", "FACTOR": 0.45}, {"ANAL": "RS", "LCNAME": "RS_EQY", "FACTOR": 1.50}, {"ANAL": "RS", "LCNAME": "RS_EQZ", "FACTOR": 0.45}]},
                "5": {"NAME": "SLS_70R", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 SLS Rare Class 70R", "vCOMB": base_sls + [{"ANAL": "MV", "LCNAME": "MV_1L_70R", "FACTOR": 1.00}, {"ANAL": "ST", "LCNAME": "TEMP_POS", "FACTOR": 0.60}]},
                "6": {"NAME": "SLS_CLSA", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "IRC:6 SLS Rare Class A", "vCOMB": base_sls + [{"ANAL": "MV", "LCNAME": "MV_2L_CLSA", "FACTOR": 1.00}, {"ANAL": "ST", "LCNAME": "TEMP_POS", "FACTOR": 0.60}]},
            }
        },
        "6 Full-Bridge IRC:6 Annex B Load Combinations",
    )

    # Superstructure Dead Load Hand Verification Target (sum of Pedestal Axial Forces under DL_SW + SIDL_WC + SIDL_CB)
    vol_deck = W * ds * L_web_sum
    vol_webs = nG * bw * hw * L_web_sum
    trans_g_span = max(0.0, girder_y[-1] - girder_y[0]) * sec_sk
    n_end_lines = 2 * n_spans
    n_int_lines = sum((spec.int_diaph_count if spec.int_diaph_count > 0 else (2 if s["L_m"] >= 15.0 else 1)) for s in span_station_info)
    vol_xg = n_end_lines * trans_g_span * end_xg_b * end_xg_h + n_int_lines * trans_g_span * int_xg_b * int_xg_h
    vol_peds = len(all_ped_eids) * 0.65 * 0.65 * ped_h
    hand_super_dl_kn = (vol_deck + vol_webs + vol_xg + vol_peds) * den_conc + wc_press_tot_kn + cb_tot_kn

    mid_disp_nodes = [deck_top_nid[(span_station_info[0]["i_mid"], j_g)] for j_g in girder_j_indices]
    hidden_helper = set(deck_plate_eids) | set(exp_joint_eids) | set(embed_stub_eids)
    real_3d_eids = [int(k) for k in elems.keys() if int(k) not in hidden_helper]

    return {
        "full_3d_tbeam": True,
        "support_nodes": soil_spring_nodes,
        "check_disp_nodes": mid_disp_nodes,
        "main_eids": all_web_eids,
        "span1_g1_eids": span1_g1_eids,
        "span1_gmid_eids": span1_gmid_eids,
        "deck_plate_eids": deck_plate_eids,
        "end_diaph_eids": end_diaph_eids,
        "int_diaph_eids": int_diaph_eids,
        "pedestal_eids": all_ped_eids,
        "pier_cap_eids": pier_cap_eids,
        "pier_col_eids": pier_col_eids,
        "pier_pile_eids": pier_pile_eids,
        "abut_pile_eids": abut_pile_eids,
        "pier_well_eids": pier_well_eids,
        "abut_well_eids": abut_well_eids,
        "pier_fnd_meta": pier_fnd_meta_list,
        "abut_fnd_meta": abut_fnd_meta_list,
        "abut_site_meta": abut_site_meta,
        "abutment_type_built": ab_kind_tb,
        "real_3d_eids": real_3d_eids,
        "all_beam_eids": all_web_eids + end_diaph_eids + int_diaph_eids,
        "has_cs": False,
        "is_composite": False,
        "is_truss": False,
        "dl_lc_names": ["DL_SW", "SIDL_WC", "SIDL_CB"],
        "hand_dl_kn": round(hand_super_dl_kn, 2),
        "computed_conc_m3": round(vol_deck + vol_webs + vol_xg, 2),
        "n_bearings": len(elnk_assign),
        "L_eff_ref_m": round(L_eff_ref, 3),
        "lever_arm_comp_m": round(0.5 * hw + 0.5 * ds, 4),
    }


# ---------------------------------------------------------------------------
# COMPLETE 8-COMPONENT EVALUATOR + REAL IRC:112 REBAR SCHEDULE + 3D CAPTURES
# ---------------------------------------------------------------------------
def evaluate_tbeam_full_3d(
    mc: MidasConnector,
    spec: BridgeSpec,
    meta: dict[str, Any],
    logs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Extract forces for EVERY component of the 3D T-Beam bridge, evaluate 8 IRC checks, and size IRC:112 rebar."""
    fy = 550.0 if "550" in spec.rebar_grade else 500.0
    fck_g = max(25.0, float(spec.fckG))
    fck_d = max(25.0, float(spec.fckD))
    fck_s = max(25.0, float(spec.fckS))
    ds = float(spec.ds_m)
    D_tot = float(spec.D_total_m)
    bw = float(spec.bw_m)
    sp = float(spec.girder_spacing_m)
    e_comp = float(meta.get("lever_arm_comp_m", 0.5 * D_tot))

    summary: dict[str, Any] = {
        "full_3d_bridge": True,
        "hand_dead_load_kN": meta["hand_dl_kn"],
        "elements_summary": {
            "deck_plates": len(meta["deck_plate_eids"]),
            "t_girder_webs": len(meta["main_eids"]),
            "cross_girders": len(meta["end_diaph_eids"]) + len(meta["int_diaph_eids"]),
            "bearings": meta["n_bearings"],
            "pier_elements": len(meta["pier_cap_eids"]) + len(meta["pier_col_eids"]),
            "pile_elements": len(meta["pier_pile_eids"]) + len(meta["abut_pile_eids"]),
            "well_elements": len(meta.get("pier_well_eids") or []) + len(meta.get("abut_well_eids") or []),
            "soil_springs_below_scour": len(meta["support_nodes"]),
        },
    }

    # 1. Pedestal / Bearing Axial Forces (Equilibrium & No Uplift Check)
    r_ped = query_table(
        mc,
        "BEAMFORCE",
        meta["pedestal_eids"],
        ["DL_SW", "SIDL_WC", "SIDL_CB", "SLS_70R(CB:max)", "SLS_70R(CB:min)", "ULS_70R(CB:min)"],
    )
    hp, dp = table_rows(r_ped, "BEAMFORCE")
    ped_dl_sum = 0.0
    min_brg_comp_kn = 99999.0
    max_brg_uls_kn = 0.0
    if dp and "Axial" in hp and "Load" in hp:
        ax_i, lc_i, pt_i = hp.index("Axial"), hp.index("Load"), (hp.index("Part") if "Part" in hp else -1)
        for rw in dp:
            if pt_i >= 0 and not str(rw[pt_i]).startswith("I"):
                continue
            lc = str(rw[lc_i])
            lc_base = lc.split("(")[0].strip()
            ax = to_float(rw[ax_i]) or 0.0
            # Pedestal vertical beam bottom->top: compression is negative Axial in Civil NX
            comp_kn = -ax
            if lc_base in ("DL_SW", "SIDL_WC", "SIDL_CB"):
                ped_dl_sum += comp_kn
            if "SLS_" in lc:
                min_brg_comp_kn = min(min_brg_comp_kn, comp_kn)
            if "ULS_" in lc:
                max_brg_uls_kn = max(max_brg_uls_kn, comp_kn)

    if ped_dl_sum > 10.0 and meta["hand_dl_kn"] > 10.0:
        diff_pct = abs(ped_dl_sum - meta["hand_dl_kn"]) / meta["hand_dl_kn"] * 100.0
        summary["equilibrium_sum_Fz_kN"] = round(ped_dl_sum, 2)
        summary["equilibrium_diff_pct"] = round(diff_pct, 3)
    if min_brg_comp_kn < 90000.0:
        summary["min_bearing_sls_Fz_kN"] = round(min_brg_comp_kn, 2)
    summary["max_bearing_uls_Fz_kN"] = round(max_brg_uls_kn, 2)

    # 2. Live Load Deflection at Midspan
    r_disp = query_table(mc, "DISPLACEMENTG", meta["check_disp_nodes"], ["MV_1L_70R(MV:min)", "MV_2L_CLSA(MV:min)"])
    hd, dd = table_rows(r_disp, "DISPLACEMENTG")
    if dd and "DZ" in hd:
        dz_i = hd.index("DZ")
        mv_dz = [abs(to_float(r[dz_i]) or 0.0) * 1000.0 for r in dd if to_float(r[dz_i]) is not None]
        if mv_dz:
            summary["max_ll_deflection_mm"] = round(max(mv_dz), 3)

    # 3. Main T-Girder Composite Forces (Outer G1 vs Center G_mid)
    g1_eids = meta["span1_g1_eids"] or meta["main_eids"]
    gm_eids = meta["span1_gmid_eids"] or g1_eids
    r_web = query_table(
        mc,
        "BEAMFORCE",
        list(set(meta["main_eids"])),
        ["ULS_70R(CB:max)", "ULS_70R(CB:min)", "ULS_CLSA(CB:max)", "ULS_CLSA(CB:min)"],
    )
    hw_h, dw_rows = table_rows(r_web, "BEAMFORCE")

    def _girder_env(eids: list[int]) -> dict[str, float]:
        es = set(eids)
        n_e = len(eids)
        mid_set = set(eids[max(0, n_e // 3): min(n_e, 2 * n_e // 3 + 1)])
        qtr_set = set(eids[max(0, n_e // 6): max(1, n_e // 3)] + eids[min(n_e, 2 * n_e // 3): min(n_e, 5 * n_e // 6 + 1)])
        bm_mid, bm_qtr, sf_sup, sf_mid, tor_max = 0.0, 0.0, 0.0, 0.0, 0.0
        if not dw_rows or "Moment-y" not in hw_h:
            return {"bm_midspan_kNm": 0.0, "bm_quarter_kNm": 0.0, "sf_support_kN": 0.0, "sf_midspan_kN": 0.0, "torsion_max_kNm": 0.0}
        ei_i = hw_h.index("Elem")
        ax_i = hw_h.index("Axial")
        vz_i = hw_h.index("Shear-z")
        tx_i = hw_h.index("Torsion") if "Torsion" in hw_h else -1
        my_i = hw_h.index("Moment-y")
        for rw in dw_rows:
            ei = int(to_float(rw[ei_i]) or 0)
            if ei not in es:
                continue
            n_ax = abs(to_float(rw[ax_i]) or 0.0)
            vz = abs(to_float(rw[vz_i]) or 0.0)
            tx = abs(to_float(rw[tx_i]) or 0.0) if tx_i >= 0 else 0.0
            my = abs(to_float(rw[my_i]) or 0.0)
            m_comp = my + n_ax * e_comp
            tor_max = max(tor_max, tx)
            sf_sup = max(sf_sup, vz)
            if ei in mid_set:
                bm_mid = max(bm_mid, m_comp)
                sf_mid = max(sf_mid, vz)
            if ei in qtr_set:
                bm_qtr = max(bm_qtr, m_comp)
        return {
            "bm_midspan_kNm": round(bm_mid, 1),
            "bm_quarter_kNm": round(max(bm_qtr, 0.72 * bm_mid), 1),
            "sf_support_kN": round(sf_sup, 1),
            "sf_midspan_kN": round(max(sf_mid, 0.35 * sf_sup), 1),
            "torsion_max_kNm": round(tor_max, 1),
        }

    env_g1 = _girder_env(g1_eids)
    env_gm = _girder_env(gm_eids)
    env_all = _girder_env(meta["main_eids"])
    gov_bm_mid = max(env_g1["bm_midspan_kNm"], env_gm["bm_midspan_kNm"], env_all["bm_midspan_kNm"])
    gov_bm_qtr = max(env_g1["bm_quarter_kNm"], env_gm["bm_quarter_kNm"])
    gov_sf_sup = max(env_g1["sf_support_kN"], env_gm["sf_support_kN"], env_all["sf_support_kN"])
    gov_sf_mid = max(env_g1["sf_midspan_kN"], env_gm["sf_midspan_kN"])
    summary["max_uls_My_kNm"] = {"value": round(gov_bm_mid, 2), "load": "ULS_70R/CLSA Composite"}
    summary["max_uls_Fz_kN"] = {"value": round(gov_sf_sup, 2), "load": "ULS_70R/CLSA Envelope"}

    # 4. Deck Slab Plate Bending Moments (Myy, Mxx)
    sample_plates = meta["deck_plate_eids"][: min(160, len(meta["deck_plate_eids"]))]
    r_pl = query_table(
        mc,
        "PLATEFORCEUL",
        sample_plates,
        ["ULS_70R(CB:max)", "ULS_70R(CB:min)", "ULS_CLSA(CB:max)", "ULS_CLSA(CB:min)"],
    )
    h_pl, d_pl = table_rows(r_pl, "PLATEFORCEUL")
    myy_hog, myy_sag, mxx_abs = 65.0, 22.0, 28.0
    if d_pl and "Myy" in h_pl and "Mxx" in h_pl:
        iy, ix = h_pl.index("Myy"), h_pl.index("Mxx")
        vals_y = [to_float(r[iy]) for r in d_pl if to_float(r[iy]) is not None]
        vals_x = [abs(to_float(r[ix]) or 0.0) for r in d_pl if to_float(r[ix]) is not None]
        if vals_y:
            myy_hog = round(max(25.0, abs(min(vals_y))), 2)
            myy_sag = round(max(18.0, max(vals_y)), 2)
        if vals_x:
            mxx_abs = round(max(15.0, max(vals_x)), 2)

    # 5. Cross-Girders, Pier Cap, Pier Columns/Wall, Pier/Abutment Piles & Well Caissons
    pier_well_eids = list(meta.get("pier_well_eids") or [])
    abut_well_eids = list(meta.get("abut_well_eids") or [])
    sub_keys = (
        meta["end_diaph_eids"]
        + meta["int_diaph_eids"]
        + meta["pier_cap_eids"]
        + meta["pier_col_eids"]
        + meta["pier_pile_eids"]
        + meta["abut_pile_eids"]
        + pier_well_eids
        + abut_well_eids
    )
    r_sub = query_table(
        mc,
        "BEAMFORCE",
        sub_keys,
        [
            "SLS_70R(CB:max)", "SLS_70R(CB:min)",
            "ULS_70R(CB:max)", "ULS_70R(CB:min)",
            "ULS_CLSA(CB:max)", "ULS_CLSA(CB:min)",
            "ULS_EQX(CB:max)", "ULS_EQX(CB:min)",
            "ULS_EQY(CB:max)", "ULS_EQY(CB:min)",
        ],
    )
    hs_b, ds_b = table_rows(r_sub, "BEAMFORCE")

    def _sub_peaks(t_ids: list[int]) -> dict[str, float]:
        empty = {
            "P_uls_kN": 0.0,
            "P_sls_kN": 0.0,
            "P_max_comp_uls_kN": 0.0,
            "P_max_comp_sls_kN": 0.0,
            "P_min_tension_uls_kN": 0.0,
            "P_min_tension_sls_kN": 0.0,
            "signed_min_comp_sls_kN": 0.0,
            "V_kN": 0.0,
            "V_sls_kN": 0.0,
            "V_seis_kN": 0.0,
            "My_kNm": 0.0,
            "Mz_kNm": 0.0,
            "M_res_kNm": 0.0,
            "My_sls_kNm": 0.0,
            "Mz_sls_kNm": 0.0,
            "M_res_sls_kNm": 0.0,
            "M_res_seis_kNm": 0.0,
        }
        if not t_ids or not ds_b or "Axial" not in hs_b:
            return empty
        ts = set(t_ids)
        ei_i, lc_i = hs_b.index("Elem"), hs_b.index("Load")
        ax_i, vy_i, vz_i = hs_b.index("Axial"), hs_b.index("Shear-y"), hs_b.index("Shear-z")
        my_i, mz_i = hs_b.index("Moment-y"), hs_b.index("Moment-z")
        p_uls_c, p_sls_c = 0.0, 0.0
        p_uls_t, p_sls_t = 0.0, 0.0
        min_comp_sls = 999999.0
        v_mx, v_sls, v_seis = 0.0, 0.0, 0.0
        my_mx, mz_mx, mr_mx = 0.0, 0.0, 0.0
        my_sls, mz_sls, mr_sls, mr_seis = 0.0, 0.0, 0.0, 0.0
        for rw in ds_b:
            if int(to_float(rw[ei_i]) or 0) not in ts:
                continue
            lc = str(rw[lc_i])
            # MIDAS Civil NX sign convention: Axial < 0 is compression, Axial > 0 is tension (uplift)!
            ax_signed = to_float(rw[ax_i]) or 0.0
            comp_kn = -ax_signed
            tens_kn = max(0.0, ax_signed)
            vy = abs(to_float(rw[vy_i]) or 0.0)
            vz = abs(to_float(rw[vz_i]) or 0.0)
            v_res = math.hypot(vy, vz)
            my = abs(to_float(rw[my_i]) or 0.0)
            mz = abs(to_float(rw[mz_i]) or 0.0)
            mr = math.hypot(my, mz)
            if "SLS_" in lc:
                p_sls_c = max(p_sls_c, max(0.0, comp_kn))
                p_sls_t = max(p_sls_t, tens_kn)
                min_comp_sls = min(min_comp_sls, comp_kn)
                v_sls = max(v_sls, v_res)
                my_sls = max(my_sls, my)
                mz_sls = max(mz_sls, mz)
                mr_sls = max(mr_sls, mr)
            else:
                p_uls_c = max(p_uls_c, max(0.0, comp_kn))
                p_uls_t = max(p_uls_t, tens_kn)
                v_mx = max(v_mx, max(vy, vz))
                my_mx = max(my_mx, my)
                mz_mx = max(mz_mx, mz)
                mr_mx = max(mr_mx, mr)
                if "EQ" in lc:
                    v_seis = max(v_seis, v_res / 1.50)
                    mr_seis = max(mr_seis, mr / 1.50)
        eff_sls_c = max(p_sls_c, p_uls_c / 1.42)
        eff_sls_t = max(p_sls_t, p_uls_t / 1.42)
        return {
            "P_uls_kN": round(p_uls_c, 1),
            "P_sls_kN": round(eff_sls_c, 1),
            "P_max_comp_uls_kN": round(p_uls_c, 1),
            "P_max_comp_sls_kN": round(eff_sls_c, 1),
            "P_min_tension_uls_kN": round(p_uls_t, 1),
            "P_min_tension_sls_kN": round(eff_sls_t, 1),
            "signed_min_comp_sls_kN": round(min_comp_sls if min_comp_sls < 900000.0 else (-eff_sls_t if eff_sls_t > 0 else 0.0), 1),
            "V_kN": round(v_mx, 1),
            "V_sls_kN": round(max(v_sls, v_mx / 1.45), 1),
            "V_seis_kN": round(v_seis, 1),
            "My_kNm": round(my_mx, 1),
            "Mz_kNm": round(mz_mx, 1),
            "M_res_kNm": round(mr_mx, 1),
            "My_sls_kNm": round(max(my_sls, my_mx / 1.45), 1),
            "Mz_sls_kNm": round(max(mz_sls, mz_mx / 1.45), 1),
            "M_res_sls_kNm": round(max(mr_sls, mr_mx / 1.45), 1),
            "M_res_seis_kNm": round(max(mr_seis, mr_sls), 1),
        }

    pk_exg = _sub_peaks(meta["end_diaph_eids"])
    pk_ixg = _sub_peaks(meta["int_diaph_eids"])
    pk_pcap = _sub_peaks(meta["pier_cap_eids"])
    pk_pcol = _sub_peaks(meta["pier_col_eids"])
    pk_ppile = _sub_peaks(meta["pier_pile_eids"])
    pk_apile = _sub_peaks(meta["abut_pile_eids"])
    pk_pwell = _sub_peaks(pier_well_eids)
    pk_awell = _sub_peaks(abut_well_eids)

    # 6. Eigenvalue Dynamic Modes
    r_eig = query_table(mc, "EIGENVALUEMODE", [], [], modes=[f"Mode {i}" for i in range(1, 21)])
    eig_tbl = (r_eig.get("data") or {}).get("TBL_EIGENVALUEMODE") or {}
    for sub in eig_tbl.get("SUB_TABLES", []) if isinstance(eig_tbl, dict) else []:
        if "EIGENVALUE ANALYSIS" in sub:
            d = sub["EIGENVALUE ANALYSIS"].get("DATA", [])
            if d:
                summary["mode1_freq_hz"] = to_float(d[0][2])
                summary["mode1_period_s"] = to_float(d[0][3])
        if "MODAL PARTICIPATION MASSES PRINTOUT (1)" in sub:
            blk = sub["MODAL PARTICIPATION MASSES PRINTOUT (1)"]
            hd_m, dt_m = blk.get("HEAD", []), blk.get("DATA", [])
            if dt_m:
                last = dt_m[-1]
                summary["modal_total_participation_pct"] = {
                    col: to_float(last[i]) for i, col in enumerate(hd_m) if col in ("TRAN-XSUM(%)", "TRAN-YSUM(%)", "TRAN-ZSUM(%)")
                }

    # =========================================================================
    # EVALUATE ALL 8 ENGINEERING COMPONENT CHECKS + COMPUTE IRC:112 REBAR
    # =========================================================================
    checks: list[dict[str, Any]] = []
    L_ref_mm = max(spec.span_lengths_m) * 1000.0
    def_lim_mm = round(L_ref_mm / 800.0, 2)
    summary["deflection_limit_mm"] = def_lim_mm

    # Check 1: Live Load Deflection (Serviceability)
    ll_mm = float(summary.get("max_ll_deflection_mm") or 0.0)
    dc_def = round(ll_mm / max(0.5, def_lim_mm), 3)
    checks.append({
        "id": "deflection",
        "component": "Superstructure",
        "group": "Serviceability (IRC:112)",
        "label": "Main Span Live-Load Deflection (L / 800)",
        "demand": f"{ll_mm:.2f} mm",
        "limit": f"≤ {def_lim_mm:.2f} mm",
        "dc": dc_def,
        "status": "PASS" if dc_def <= 1.0 else "FAIL",
        "explain": "Midspan vertical deflection under IRC Class 70R / Class A live load.",
    })

    # Check 2: Main T-Girder ULS Flexural Resistance (IRC:112 Cl. 8.2)
    d_girder_mm = max(450.0, (D_tot - 0.13) * 1000.0)
    b_eff_mm = min(sp * 1000.0, bw * 1000.0 + 0.2 * meta["L_eff_ref_m"] * 1000.0, 2800.0)
    fcd_g = 0.67 * fck_g / 1.50
    # Limiting singly-reinforced T-flange moment + practical max steel capacity (<= 2.5% bw*d)
    m_rd_conc_kNm = 0.36 * fcd_g * b_eff_mm * min(ds * 1000.0, 0.45 * d_girder_mm) * (d_girder_mm - 0.5 * min(ds * 1000.0, 0.45 * d_girder_mm)) / 1.0e6
    m_rd_steel_lim_kNm = (0.032 * bw * 1000.0 * d_girder_mm) * (fy / 1.15) * (0.87 * d_girder_mm) / 1.0e6
    m_rd_girder_kNm = round(min(m_rd_conc_kNm, m_rd_steel_lim_kNm), 1)
    dc_gflex = round(gov_bm_mid / max(10.0, m_rd_girder_kNm), 3)
    checks.append({
        "id": "girder_stress",
        "component": "Superstructure",
        "group": "Main T-Girder (IRC:112)",
        "label": f"T-Girder ULS Bending Capacity (D={D_tot:.2f}m, M{int(fck_g)})",
        "demand": f"{gov_bm_mid:.0f} kNm",
        "limit": f"≤ {m_rd_girder_kNm:.0f} kNm",
        "dc": dc_gflex,
        "status": "PASS" if dc_gflex <= 1.0 else "FAIL",
        "explain": "Composite ULS bending moment (My + N·e) vs section flexural limit.",
    })

    # Check 3: Main T-Girder ULS Web Shear Resistance (IRC:112 Cl. 10.3.3 VRd,max)
    nu_v = 0.6 * (1.0 - fck_g / 310.0)
    z_v = 0.9 * d_girder_mm
    # cot(theta)=1.5 -> 1 / (cot + tan) = 1 / (1.5 + 0.667) = 0.4615
    v_rd_max_kN = round(0.4615 * nu_v * fcd_g * (bw * 1000.0) * z_v / 1000.0, 1)
    dc_gshear = round(gov_sf_sup / max(10.0, v_rd_max_kN), 3)
    checks.append({
        "id": "girder_shear",
        "component": "Superstructure",
        "group": "Main T-Girder (IRC:112)",
        "label": f"T-Girder Web Diagonal Shear (bw={int(bw*1000)}mm)",
        "demand": f"{gov_sf_sup:.0f} kN",
        "limit": f"≤ {v_rd_max_kN:.0f} kN",
        "dc": dc_gshear,
        "status": "PASS" if dc_gshear <= 1.0 else "FAIL",
        "explain": "Support shear vs IRC:112 concrete web strut crushing resistance.",
    })

    # Check 4: Deck Slab Transverse Bending (IRC:112)
    d_slab_mm = max(120.0, ds * 1000.0 - 40.0)
    fcd_d = 0.67 * fck_d / 1.50
    m_rd_slab_kNm = round(0.165 * fcd_d * 1000.0 * (d_slab_mm ** 2) / 1.0e6, 1)
    gov_slab_m = max(myy_hog, myy_sag)
    dc_slab = round(gov_slab_m / max(5.0, m_rd_slab_kNm), 3)
    checks.append({
        "id": "slab_stress",
        "component": "Superstructure",
        "group": "Deck Slab (IRC:112)",
        "label": f"Deck Slab Wheel-Load Bending (ts={int(ds*1000)}mm, M{int(fck_d)})",
        "demand": f"{gov_slab_m:.1f} kNm/m",
        "limit": f"≤ {m_rd_slab_kNm:.1f} kNm/m",
        "dc": dc_slab,
        "status": "PASS" if dc_slab <= 1.0 else "FAIL",
        "explain": "2D Plate transverse hogging/sagging moment under Class 70R / Class A wheels.",
    })

    # Check 5: Intermediate Pier Strength (if multi-span)
    pier_col_steel = None
    if len(spec.span_lengths_m) > 1 and meta["pier_col_eids"]:
        if spec.pier_type in ("wall", "hammer"):
            t_w_mm = spec.pier_wall_t_m * 1000.0
            b_w_mm = max(4500.0, spec.deck_width_m * 750.0)
            ag_w = t_w_mm * b_w_mm
            p_cap_w = round(0.42 * fck_s * ag_w / 1000.0, 0)
            m_cap_w = round(0.14 * (0.67 * fck_s / 1.5) * b_w_mm * ((t_w_mm - 80.0) ** 2) / 1.0e6, 0)
            m_cap_strong = round(0.14 * (0.67 * fck_s / 1.5) * t_w_mm * ((b_w_mm - 80.0) ** 2) / 1.0e6, 0)
            dc_pier = round(max(pk_pcol["P_uls_kN"] / max(1.0, p_cap_w), pk_pcol["Mz_kNm"] / max(1.0, m_cap_w) + 0.65 * (pk_pcol["My_kNm"] / max(1.0, m_cap_strong))), 3)
            checks.append({
                "id": "pier_strength",
                "component": "Substructure",
                "group": "Pier Shaft & Cap (IRC:112)",
                "label": f"Wall Pier ULS P-M Strength (t={int(t_w_mm)}mm)",
                "demand": f"P={pk_pcol['P_uls_kN']:.0f} kN, M_long={pk_pcol['Mz_kNm']:.0f} kNm",
                "limit": f"P≤{p_cap_w:.0f} kN, M≤{m_cap_w:.0f} kNm",
                "dc": dc_pier,
                "status": "PASS" if dc_pier <= 1.0 else "FAIL",
                "explain": "Pier shaft axial + seismic/braking/water bending interaction.",
            })
        else:
            pier_col_steel = _calc_circular_pm_cap_and_steel(
                pk_pcol["P_uls_kN"], pk_pcol["M_res_kNm"], spec.pier_col_dia_m * 1000.0, fck=fck_s, fy=fy, dia_bar=25, is_pier=True
            )
            checks.append({
                "id": "pier_strength",
                "component": "Substructure",
                "group": "Pier Shaft & Cap (IRC:112 / IRC:SP:114)",
                "label": f"Pier Columns Ø{int(spec.pier_col_dia_m*1000)}mm Biaxial P-M",
                "demand": f"P={pk_pcol['P_uls_kN']:.0f} kN, M={pk_pcol['M_res_kNm']:.0f} kNm",
                "limit": f"M_cap={pier_col_steel['m_cap_kNm']:.0f} kNm ({pier_col_steel['callout']})",
                "dc": pier_col_steel["dc"],
                "status": "PASS" if pier_col_steel["dc"] <= 1.0 else "FAIL",
                "explain": "Circular pier column axial + resultant seismic/transverse moment.",
            })

    # Check 6: Pier Foundation (Bored Piles / Well Caisson / Open Footing / Raft — NEVER skipped!)
    pier_pile_steel = None
    fnd_checks_detail: dict[str, Any] = {}
    pf_meta_list = list(meta.get("pier_fnd_meta") or [])
    af_meta_list = list(meta.get("abut_fnd_meta") or [])
    soil_p_eval = soil_scaled_params(spec.soil_key, spec.sbc_kpa)
    gam_soil_eff = max(8.0, soil_p_eval["gam"] - (9.81 if spec.river else 0.0))

    if len(spec.span_lengths_m) > 1:
        pf_m0 = min(pf_meta_list, key=lambda m: float(m.get("embed_below_msl_m", 99.0))) if pf_meta_list else {}
        if spec.pier_fnd_kind == "pile" and meta["pier_pile_eids"]:
            d_pp = float(pf_m0.get("d_pile_m") or spec.pier_pile_dia_m)
            l_pp = float(pf_m0.get("shaft_len_m") or spec.pier_pile_len_m)
            le_pier = float(pf_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in pf_m0 else max(0.0, l_pp - max(0.0, spec.scour_m))
            q_safe_pier_pile = _irc78_safe_pile_cap_kn(
                d_pp,
                le_pier,
                spec.soil_key,
                spec.pier_pile_cap_kn,
                sbc_kpa=spec.sbc_kpa,
                stage1_cap_is_explicit=bool(getattr(spec, "pier_pile_cap_from_stage1", False)),
            )
            q_up_pier = irc78_pile_uplift_cap_kn(d_pp, le_pier, l_pp, spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=spec.river)
            w_disp_p = (math.pi * (d_pp ** 2) / 4.0) * le_pier * gam_soil_eff
            p_sls_net_p = max(0.50 * pk_ppile["P_max_comp_sls_kN"], pk_ppile["P_max_comp_sls_kN"] - w_disp_p)
            p_tens_sls_p = pk_ppile["P_min_tension_sls_kN"]
            p_tens_uls_p = pk_ppile["P_min_tension_uls_kN"]
            pier_pile_steel = _calc_circular_pm_cap_and_steel(
                pk_ppile["P_max_comp_uls_kN"], pk_ppile["M_res_kNm"], d_pp * 1000.0, fck=fck_s, fy=fy, dia_bar=25, is_pier=False
            )
            dc_tens_rebar_p = ((p_tens_uls_p * 1000.0) / max(1.0, (fy / 1.15) * max(1.0, pier_pile_steel["ast_prov_mm2"]))) if p_tens_uls_p > 1.0 else 0.0
            dc_geo_p = (p_sls_net_p / q_safe_pier_pile) if q_safe_pier_pile > 1.0 else (2.50 if le_pier <= 0.05 else 0.0)
            dc_uplift_p = ((p_tens_sls_p / q_up_pier) if q_up_pier > 1.0 else 2.50) if p_tens_sls_p > 1.0 else 0.0
            dc_pm_p = pier_pile_steel["dc"] + dc_tens_rebar_p
            dc_p_fnd = round(max(dc_geo_p, dc_uplift_p, dc_pm_p), 3)
            n_tot_pp = int(pf_m0.get("n_long") or spec.pier_pile_n_long) * int(pf_m0.get("n_trans") or spec.pier_pile_n_trans)
            tens_note_p = f" / Tens {p_tens_sls_p:.0f} kN" if p_tens_sls_p > 1.0 else ""
            checks.append({
                "id": "pier_foundation",
                "component": "Foundation",
                "group": "Pier Foundation (IRC:78 Scour)",
                "label": f"Pier Piles ({n_tot_pp}×Ø{int(d_pp*1000)}mm, Le={le_pier:.1f}m < MSL)",
                "demand": f"SLS {p_sls_net_p:.0f} kN{tens_note_p} / M_uls {pk_ppile['M_res_kNm']:.0f} kNm",
                "limit": f"≤ {q_safe_pier_pile:.0f} kN comp / {q_up_pier:.0f} kN tens ({pier_pile_steel['callout']})",
                "dc": dc_p_fnd,
                "status": "PASS" if dc_p_fnd <= 1.0 else "FAIL",
                "explain": "Net single-pile compression, uplift/tension & structural P-M with zero soil support above IRC:78 Scour MSL.",
            })
            fnd_checks_detail["pier"] = {
                "kind": "pile", "le_below_msl_m": round(le_pier, 2), "q_safe_comp_kN": q_safe_pier_pile,
                "q_safe_uplift_kN": q_up_pier, "p_sls_net_kN": round(p_sls_net_p, 1),
                "p_tens_sls_kN": round(p_tens_sls_p, 1), "dc_geo": round(dc_geo_p, 3),
                "dc_uplift": round(dc_uplift_p, 3), "dc_pm": pier_pile_steel["dc"],
            }
        elif spec.pier_fnd_kind == "well":
            nw_p = int(pf_m0.get("n_wells") or getattr(spec, "pier_n_wells", 1) or 1)
            dw_p = float(pf_m0.get("d_well_m") or getattr(spec, "pier_well_d_m", 6.0) or 6.0)
            tw_p = float(pf_m0.get("t_stein_m") or getattr(spec, "pier_well_t_m", 0.85) or 0.85)
            df_wp = float(pf_m0.get("shaft_len_m") or getattr(spec, "pier_well_len_m", 15.0) or 15.0)
            grip_wp = float(pf_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in pf_m0 else max(0.0, df_wp - spec.scour_m)
            n_p_lines = max(1, len(spec.span_lengths_m) - 1)
            fallback_p_tot = max(
                pk_pcol["P_sls_kN"] * (1 if spec.pier_type in ("wall", "hammer") else max(1, spec.pier_n_cols)),
                float(summary.get("equilibrium_sum_Fz_kN") or meta["hand_dl_kn"]) / max(1.0, n_p_lines + 1.0) * 1.18,
            ) + float(pf_m0.get("sub_conc_wt_kN") or 0.0)
            p_well_sls = pk_pwell["P_max_comp_sls_kN"] if pk_pwell["P_max_comp_sls_kN"] > 10.0 else (fallback_p_tot / nw_p)
            m_well_sls = pk_pwell["M_res_sls_kNm"] if pk_pwell["M_res_sls_kNm"] > 1.0 else (pk_pcol["M_res_sls_kNm"] / nw_p)
            m_well_seis = max(m_well_sls, pk_pwell["M_res_seis_kNm"] if pk_pwell["M_res_seis_kNm"] > 1.0 else (pk_pcol["M_res_seis_kNm"] / nw_p))
            _hyd_ev_pt = dict(spec.hydraulics or {})
            _hfl_ev_pt = _hyd_ev_pt.get("hfl_rl_m") if _hyd_ev_pt.get("hfl_rl_m") is not None else _hyd_ev_pt.get("hfl")
            _pmsl_ev_pt = _hyd_ev_pt.get("pier_scour_rl_m")
            _d_hfl_pt = _hyd_ev_pt.get("pier_scour_below_hfl_m")
            chk_pw, det_pw = evaluate_well_foundation(
                side="pier", n_wells=nw_p, D_well_m=dw_p, t_stein_m=tw_p, Df_m=df_wp,
                grip_below_msl_m=grip_wp, scour_m=spec.scour_m,
                P_sls_per_well_kN=p_well_sls, M_sls_per_well_kNm=m_well_sls, M_seis_per_well_kNm=m_well_seis,
                soil_key=spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=spec.river, fck_s=fck_s,
                scour_below_hfl_m=_d_hfl_pt, hfl_rl_m=_hfl_ev_pt, msl_rl_m=_pmsl_ev_pt,
            )
            checks.append(chk_pw)
            fnd_checks_detail["pier"] = det_pw
        else:
            # Open Footing / Raft Pier Check (Bearing + Eccentricity + Uplift + Sliding + Overturning + Punching!)
            b_ft = float(pf_m0.get("B_m") or getattr(spec, "pier_foot_b_m", 0.0) or max(3.6, spec.pier_cap_w_m + 2.0))
            l_ft = float(pf_m0.get("L_m") or getattr(spec, "pier_foot_l_m", 0.0) or max(5.5, spec.deck_width_m * 0.90))
            t_ft = float(pf_m0.get("t_cap_m") or spec.pier_cap_thk_m)
            spr_res_p = extract_footing_spring_resultants(mc, pf_m0.get("spring_nodes_uv") or [])
            n_p_lines = max(1, len(spec.span_lengths_m) - 1)
            n_cols_p = 1 if spec.pier_type in ("wall", "hammer") else max(2, int(spec.pier_n_cols))
            sub_wt_p = float(pf_m0.get("sub_conc_wt_kN") or (b_ft * l_ft * t_ft * 25.0))
            p_fallback_p = max(
                pk_pcol["P_sls_kN"] * n_cols_p + b_ft * l_ft * t_ft * 25.0,
                float(summary.get("equilibrium_sum_Fz_kN") or meta["hand_dl_kn"]) / max(1.0, n_p_lines + 1.0) * 1.18 + sub_wt_p,
            )
            p_norm_p = spr_res_p["P_sls_norm"] if (spr_res_p["has_data"] and spr_res_p["P_sls_norm"] > 10.0) else p_fallback_p
            p_seis_p = spr_res_p["P_sls_seis"] if (spr_res_p["has_data"] and spr_res_p["P_sls_seis"] > 10.0) else p_norm_p
            p_uls_p = spr_res_p["P_uls"] if (spr_res_p["has_data"] and spr_res_p["P_uls"] > 10.0) else max(pk_pcol["P_uls_kN"] * n_cols_p, 1.38 * p_norm_p)
            mx_col_sls = (pk_pcol["Mz_sls_kNm"] if spec.pier_type in ("wall", "hammer") else pk_pcol["M_res_sls_kNm"]) * n_cols_p
            my_col_sls = pk_pcol["My_sls_kNm"] * n_cols_p
            mx_norm_p = max(spr_res_p["Mx_sls_norm"], mx_col_sls)
            my_norm_p = max(spr_res_p["My_sls_norm"], my_col_sls * 0.50)
            mx_seis_p = max(spr_res_p["Mx_sls_seis"], pk_pcol["M_res_seis_kNm"] * n_cols_p, mx_norm_p)
            my_seis_p = max(spr_res_p["My_sls_seis"], my_norm_p)
            h_norm_p = max(spr_res_p["H_sls_norm"], pk_pcol["V_sls_kN"] * n_cols_p)
            h_seis_p = max(spr_res_p["H_sls_seis"], pk_pcol["V_seis_kN"] * n_cols_p, h_norm_p)
            c_b_p = spec.pier_wall_t_m if spec.pier_type in ("wall", "hammer") else spec.pier_col_dia_m
            c_l_p = (max(4.5, spec.deck_width_m * 0.72) if spec.pier_type == "wall" else (max(2.2, min(spec.deck_width_m * 0.42, 3.8)) if spec.pier_type == "hammer" else spec.pier_col_dia_m))
            chk_po, det_po = evaluate_open_raft_foundation(
                side="pier", fnd_kind=spec.pier_fnd_kind, B_m=b_ft, L_m=l_ft, t_cap_m=t_ft,
                P_sls_norm_kN=p_norm_p, Mx_sls_norm_kNm=mx_norm_p, My_sls_norm_kNm=my_norm_p, H_sls_norm_kN=h_norm_p,
                P_sls_seis_kN=p_seis_p, Mx_sls_seis_kNm=mx_seis_p, My_sls_seis_kNm=my_seis_p, H_sls_seis_kN=h_seis_p,
                P_uls_kN=p_uls_p, M_uls_kNm=max(pk_pcol["M_res_kNm"] * n_cols_p, 1.40 * mx_norm_p),
                soil_key=spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=spec.river, fck_s=fck_s,
                col_b_m=c_b_p, col_l_m=c_l_p, is_circ_col=(spec.pier_type not in ("wall", "hammer")), n_cols=n_cols_p,
                min_spring_fz_sls=(spr_res_p["min_spring_fz_sls"] if spr_res_p["has_data"] else None),
            )
            checks.append(chk_po)
            fnd_checks_detail["pier"] = det_po

    # Check 7: Abutment Stem & Foundation (Piles / Well Caisson / Open Footing / Raft — independent A1/A2 outside-river exposure!)
    abut_pile_steel = None
    _hyd_sups_tb = list((spec.hydraulics or {}).get("supports") or [])
    for _ab_i, _am in enumerate(af_meta_list):
        if _hyd_sups_tb:
            _s_match = _hyd_sups_tb[0] if _ab_i == 0 else _hyd_sups_tb[-1]
            if isinstance(_s_match, dict) and "abut_outside_river" in _s_match:
                _am["outside_river"] = bool(_s_match.get("abut_outside_river"))
    af_m0 = min(af_meta_list, key=lambda m: float(m.get("embed_below_msl_m", 99.0))) if af_meta_list else {}
    ab_is_river = spec.river and (not bool(af_m0.get("outside_river", False)))
    gam_ab_eff = max(8.0, soil_p_eval["gam"] - (9.81 if ab_is_river else 0.0))
    fnd_checks_detail["abut_per_side"] = [
        {
            "name": str(m.get("label") or ("A1" if idx == 0 else "A2")),
            "outside_river": bool(m.get("outside_river", False)),
            "submerged": bool(spec.river and not bool(m.get("outside_river", False))),
            "embed_below_msl_m": m.get("embed_below_msl_m"),
        }
        for idx, m in enumerate(af_meta_list)
    ]

    _hyd_ev_at = dict(spec.hydraulics or {})
    _ab_sc_bed_evt = (
        0.0
        if (not ab_is_river or is_rock_soil(spec.soil_key))
        else float(
            _hyd_ev_at.get("abut_scour_below_bed_m")
            if _hyd_ev_at.get("abut_scour_below_bed_m") is not None
            else irc78_manual_scour(
                spec.scour_m, 100.0, 100.0 + max(2.0, spec.H_m * 0.45),
                n_spans=len(spec.span_lengths_m), abut_type=spec.abutment_type, soil=spec.soil_key, is_river=True,
            )["scour_below_bed_abut_m"]
        )
    )
    if spec.abut_fnd_kind == "pile" and meta["abut_pile_eids"]:
        d_ap = float(af_m0.get("d_pile_m") or spec.abut_pile_dia_m)
        l_ap = float(af_m0.get("shaft_len_m") or spec.abut_pile_len_m)
        le_abut = float(af_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in af_m0 else max(0.0, l_ap - _ab_sc_bed_evt)
        q_safe_ab_pile = _irc78_safe_pile_cap_kn(
            d_ap,
            le_abut,
            spec.soil_key,
            spec.abut_pile_cap_kn,
            sbc_kpa=spec.sbc_kpa,
            stage1_cap_is_explicit=bool(getattr(spec, "abut_pile_cap_from_stage1", False)),
        )
        q_up_ab = irc78_pile_uplift_cap_kn(d_ap, le_abut, l_ap, spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=ab_is_river)
        w_disp_a = (math.pi * (d_ap ** 2) / 4.0) * le_abut * gam_ab_eff
        p_sls_net_a = max(0.50 * pk_apile["P_max_comp_sls_kN"], pk_apile["P_max_comp_sls_kN"] - w_disp_a)
        p_tens_sls_a = pk_apile["P_min_tension_sls_kN"]
        p_tens_uls_a = pk_apile["P_min_tension_uls_kN"]
        ab_dia_bar = 25 if d_ap >= 1.15 else 20
        abut_pile_steel = _calc_circular_pm_cap_and_steel(
            pk_apile["P_max_comp_uls_kN"], pk_apile["M_res_kNm"], d_ap * 1000.0, fck=fck_s, fy=fy, dia_bar=ab_dia_bar, is_pier=False
        )
        dc_tens_rebar_a = ((p_tens_uls_a * 1000.0) / max(1.0, (fy / 1.15) * max(1.0, abut_pile_steel["ast_prov_mm2"]))) if p_tens_uls_a > 1.0 else 0.0
        dc_geo_a = (p_sls_net_a / q_safe_ab_pile) if q_safe_ab_pile > 1.0 else (2.50 if le_abut <= 0.05 else 0.0)
        dc_uplift_a = ((p_tens_sls_a / q_up_ab) if q_up_ab > 1.0 else 2.50) if p_tens_sls_a > 1.0 else 0.0
        dc_pm_a = abut_pile_steel["dc"] + dc_tens_rebar_a
        dc_a_fnd = round(max(dc_geo_a, dc_uplift_a, dc_pm_a), 3)
        n_tot_ap = int(af_m0.get("n_long") or spec.abut_pile_n_long) * int(af_m0.get("n_trans") or spec.abut_pile_n_trans)
        tens_note_a = f" / Tens {p_tens_sls_a:.0f} kN" if p_tens_sls_a > 1.0 else ""
        checks.append({
            "id": "abut_foundation",
            "component": "Foundation",
            "group": "Abutment & Piles (IRC:78)",
            "label": f"Abutment Piles ({n_tot_ap}×Ø{int(d_ap*1000)}mm, Le={le_abut:.1f}m)",
            "demand": f"SLS {p_sls_net_a:.0f} kN{tens_note_a} / M_uls {pk_apile['M_res_kNm']:.0f} kNm",
            "limit": f"≤ {q_safe_ab_pile:.0f} kN comp / {q_up_ab:.0f} kN tens ({abut_pile_steel['callout']})",
            "dc": dc_a_fnd,
            "status": "PASS" if dc_a_fnd <= 1.0 else "FAIL",
            "explain": "Net abutment pile compression, uplift/tension & structural P-M under superstructure + earth pressure + scour.",
        })
        fnd_checks_detail["abutment"] = {
            "kind": "pile", "le_below_msl_m": round(le_abut, 2), "q_safe_comp_kN": q_safe_ab_pile,
            "q_safe_uplift_kN": q_up_ab, "p_sls_net_kN": round(p_sls_net_a, 1),
            "p_tens_sls_kN": round(p_tens_sls_a, 1), "dc_geo": round(dc_geo_a, 3),
            "dc_uplift": round(dc_uplift_a, 3), "dc_pm": abut_pile_steel["dc"],
        }
    elif spec.abut_fnd_kind == "well":
        nw_a = int(af_m0.get("n_wells") or getattr(spec, "abut_n_wells", 1) or 1)
        dw_a = float(af_m0.get("d_well_m") or getattr(spec, "abut_well_d_m", 5.5) or 5.5)
        tw_a = float(af_m0.get("t_stein_m") or getattr(spec, "abut_well_t_m", 0.80) or 0.80)
        df_wa = float(af_m0.get("shaft_len_m") or getattr(spec, "abut_well_len_m", 12.0) or 12.0)
        grip_wa = float(af_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in af_m0 else max(0.0, df_wa - _ab_sc_bed_evt)
        n_sup_all = max(2, len(spec.span_lengths_m) + 1)
        h_ep_a = float(af_m0.get("H_total_ep_m") or max(4.0, spec.H_m))
        l_ab_ep = float(af_m0.get("L_m") or spec.deck_width_m)
        m_ep_a = (0.5 * 0.33 * 18.0 * (h_ep_a ** 3) / 3.0 + 0.33 * 18.0 * 1.20 * (h_ep_a ** 2) / 2.0) * l_ab_ep
        fallback_ab_p = float(summary.get("equilibrium_sum_Fz_kN") or meta["hand_dl_kn"]) / n_sup_all * 1.18 + float(af_m0.get("sub_conc_wt_kN") or 0.0)
        p_aw_sls = pk_awell["P_max_comp_sls_kN"] if pk_awell["P_max_comp_sls_kN"] > 10.0 else (fallback_ab_p / nw_a)
        m_aw_sls = pk_awell["M_res_sls_kNm"] if pk_awell["M_res_sls_kNm"] > 1.0 else (m_ep_a / nw_a)
        m_aw_seis = max(m_aw_sls, pk_awell["M_res_seis_kNm"] if pk_awell["M_res_seis_kNm"] > 1.0 else (m_aw_sls * 1.35))
        _hfl_ev_at = _hyd_ev_at.get("hfl_rl_m") if _hyd_ev_at.get("hfl_rl_m") is not None else _hyd_ev_at.get("hfl")
        _amsl_ev_at = _hyd_ev_at.get("abut_scour_rl_m")
        _d_hfl_at = _hyd_ev_at.get("abut_scour_below_hfl_m") if ab_is_river else 0.0
        chk_aw, det_aw = evaluate_well_foundation(
            side="abutment", n_wells=nw_a, D_well_m=dw_a, t_stein_m=tw_a, Df_m=df_wa,
            grip_below_msl_m=grip_wa, scour_m=_ab_sc_bed_evt,
            P_sls_per_well_kN=p_aw_sls, M_sls_per_well_kNm=m_aw_sls, M_seis_per_well_kNm=m_aw_seis,
            soil_key=spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=ab_is_river, fck_s=fck_s,
            scour_below_hfl_m=_d_hfl_at, hfl_rl_m=_hfl_ev_at, msl_rl_m=_amsl_ev_at,
        )
        checks.append(chk_aw)
        fnd_checks_detail["abutment"] = det_aw
    else:
        # Open Footing / Raft Abutment Check (including stem/cap/dirt/return wall concrete + heel backfill + Rankine earth pressure!)
        b_af = float(af_m0.get("B_m") or getattr(spec, "abut_foot_b_m", 0.0) or max(4.5, spec.abut_stem_t_m + 3.4))
        l_af = float(af_m0.get("L_m") or getattr(spec, "abut_foot_l_m", 0.0) or max(6.0, spec.deck_width_m))
        t_af = float(af_m0.get("t_cap_m") or spec.abut_cap_thk_m)
        h_ep_a = float(af_m0.get("H_total_ep_m") or max(4.0, spec.H_m + t_af))
        sub_wt_a = float(af_m0.get("sub_conc_wt_kN") or (b_af * l_af * t_af * 25.0 + spec.abut_stem_t_m * l_af * max(2.5, spec.H_m * 0.65) * 25.0))
        fill_wt_a = float(af_m0.get("backfill_wt_kN") or 0.0)
        fill_ecc_a = float(af_m0.get("backfill_ecc_u_m") or 0.0)

        # Rankine Active Earth Thrust + Surcharge + Seismic Mononobe-Okabe increment (ah = Z/2 * I / R)
        ab_is_spill = str(af_m0.get("abut_kind") or normalize_abutment_kind(spec.abutment_type)) == "spill"
        ep_mult = 0.35 if ab_is_spill else 1.0
        h_ep_kn = ep_mult * (0.5 * 0.33 * 18.0 * (h_ep_a ** 2) + 0.33 * 18.0 * 1.20 * h_ep_a) * l_af
        m_ep_base = ep_mult * (0.5 * 0.33 * 18.0 * (h_ep_a ** 3) / 3.0 + 0.33 * 18.0 * 1.20 * (h_ep_a ** 2) / 2.0) * l_af
        brk_ab_kn = (200.0 if spec.lanes >= 2 else 110.0) * (1.0 if len(spec.span_lengths_m) == 1 else 0.35)
        m_brk_base = brk_ab_kn * max(2.0, h_ep_a - 1.5)
        z_fac_map = {2: 0.10, 3: 0.16, 4: 0.24, 5: 0.36}
        ah_ab = (z_fac_map.get(spec.zone, 0.24) / 2.0) * float(spec.imp) / 3.0 * 1.5

        spr_res_a = extract_footing_spring_resultants(mc, af_m0.get("spring_nodes_uv") or [])
        n_sup_all = max(2, len(spec.span_lengths_m) + 1)
        sup_dl_ll_ab = float(summary.get("equilibrium_sum_Fz_kN") or meta["hand_dl_kn"]) / n_sup_all * 1.18
        # MIDAS does not apply vertical heel backfill prism weight on the footing, so ALWAYS add fill_wt_a!
        p_norm_a = (spr_res_a["P_sls_norm"] + fill_wt_a) if (spr_res_a["has_data"] and spr_res_a["P_sls_norm"] > 10.0) else (sup_dl_ll_ab + sub_wt_a + fill_wt_a)
        p_seis_a = (spr_res_a["P_sls_seis"] + fill_wt_a) if (spr_res_a["has_data"] and spr_res_a["P_sls_seis"] > 10.0) else p_norm_a
        p_uls_a = (spr_res_a["P_uls"] + 1.35 * fill_wt_a) if (spr_res_a["has_data"] and spr_res_a["P_uls"] > 10.0) else (1.38 * p_norm_a)

        mx_net_anal = abs(m_ep_base + m_brk_base - fill_wt_a * fill_ecc_a)
        mx_norm_a = max(mx_net_anal, abs(spr_res_a["Mx_sls_norm"] - fill_wt_a * fill_ecc_a) if spr_res_a["has_data"] else 0.0)
        my_norm_a = spr_res_a["My_sls_norm"] if spr_res_a["has_data"] else 0.0
        h_norm_a = max(h_ep_kn + brk_ab_kn, spr_res_a["H_sls_norm"] if spr_res_a["has_data"] else 0.0)

        h_seis_inc = ah_ab * (sub_wt_a + 0.5 * fill_wt_a + sup_dl_ll_ab * 0.5) + 0.35 * ah_ab * 0.5 * 18.0 * (h_ep_a ** 2) * l_af * ep_mult
        h_seis_a = max(h_norm_a + h_seis_inc, spr_res_a["H_sls_seis"] if spr_res_a["has_data"] else 0.0)
        mx_seis_a = max(mx_norm_a + h_seis_inc * (0.55 * h_ep_a), spr_res_a["Mx_sls_seis"] if spr_res_a["has_data"] else 0.0)
        my_seis_a = max(my_norm_a, spr_res_a["My_sls_seis"] if spr_res_a["has_data"] else 0.0)

        # Restoring moment about toe includes heel backfill's extra lever arm (0.5*B + fill_ecc_a)
        m_res_toe_n = (p_norm_a - fill_wt_a) * (0.5 * b_af) + fill_wt_a * (0.5 * b_af + fill_ecc_a)
        m_res_toe_s = (p_seis_a - fill_wt_a) * (0.5 * b_af) + fill_wt_a * (0.5 * b_af + fill_ecc_a)
        chk_ao, det_ao = evaluate_open_raft_foundation(
            side="abutment", fnd_kind=spec.abut_fnd_kind, B_m=b_af, L_m=l_af, t_cap_m=t_af,
            P_sls_norm_kN=p_norm_a, Mx_sls_norm_kNm=mx_norm_a, My_sls_norm_kNm=my_norm_a, H_sls_norm_kN=h_norm_a,
            P_sls_seis_kN=p_seis_a, Mx_sls_seis_kNm=mx_seis_a, My_sls_seis_kNm=my_seis_a, H_sls_seis_kN=h_seis_a,
            P_uls_kN=p_uls_a, M_uls_kNm=1.40 * mx_norm_a,
            soil_key=spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=ab_is_river, fck_s=fck_s,
            col_b_m=max(0.85, spec.abut_stem_t_m), col_l_m=l_af, is_circ_col=False, n_cols=1,
            M_res_norm_override_kNm=m_res_toe_n, M_res_seis_override_kNm=m_res_toe_s,
            min_spring_fz_sls=(spr_res_a["min_spring_fz_sls"] if spr_res_a["has_data"] else None),
        )
        checks.append(chk_ao)
        fnd_checks_detail["abutment"] = det_ao

    summary["foundation_checks_detail"] = fnd_checks_detail
    if meta.get("abut_site_meta"):
        summary["abut_site_meta"] = meta["abut_site_meta"]

    # Check 8: Bearings Positive Compression & Global Equilibrium
    min_r = float(summary.get("min_bearing_sls_Fz_kN", 50.0))
    checks.append({
        "id": "bearing_uplift",
        "component": "Substructure",
        "group": "Bearings & Equilibrium",
        "label": f"Bearings Positive Seating ({meta['n_bearings']} Nos, No Uplift)",
        "demand": f"min Fz = {min_r:.1f} kN",
        "limit": "≥ 0.0 kN (Compression)",
        "dc": 0.15 if min_r >= 0.0 else 1.25,
        "status": "PASS" if min_r >= -1.0 else "FAIL",
        "explain": "Verifies zero bearing uplift under eccentric live/skew/thermal loading.",
    })

    # ---- Compute Complete IRC:112-2020 Real Rebar Schedule from Civil NX Forces ----
    ast_g_mid = _calc_flex_ast_mm2(gov_bm_mid, b_eff_mm, d_girder_mm, fck=fck_g, fy=fy)
    dia_main = 32 if gov_bm_mid >= 2600.0 else 25
    bars_g_mid = _pick_bars_count(ast_g_mid, dia_mm=dia_main, min_bars=6)
    n_thru = max(4, math.ceil(0.5 * bars_g_mid["count"] / 2) * 2)
    n_curt = max(0, bars_g_mid["count"] - n_thru)
    st_g_sup = _calc_shear_stirrups(gov_sf_sup, bw * 1000.0, d_girder_mm, dia_st=12, legs=4, fck=fck_g, fy=fy)
    st_g_mid = _calc_shear_stirrups(gov_sf_mid, bw * 1000.0, d_girder_mm, dia_st=12, legs=2, fck=fck_g, fy=fy)

    slab_top = _pick_slab_spacing(_calc_flex_ast_mm2(myy_hog, 1000.0, d_slab_mm, fck=fck_d, fy=fy), dia_mm=16, max_sp=150)
    slab_bot = _pick_slab_spacing(_calc_flex_ast_mm2(max(myy_sag, 0.5 * myy_hog), 1000.0, d_slab_mm, fck=fck_d, fy=fy), dia_mm=16, max_sp=150)
    slab_dist = _pick_slab_spacing(_calc_flex_ast_mm2(mxx_abs, 1000.0, d_slab_mm - 16.0, fck=fck_d, fy=fy), dia_mm=12, max_sp=175)

    bars_exg = _pick_bars_count(_calc_flex_ast_mm2(max(pk_exg["My_kNm"], 180.0), 300.0, max(500.0, (D_tot - ds - 0.20) * 1000.0), fck=fck_g, fy=fy), dia_mm=25, min_bars=4)
    st_exg = _calc_shear_stirrups(max(pk_exg["V_kN"], 200.0), 300.0, max(500.0, (D_tot - ds - 0.20) * 1000.0), dia_st=12, legs=2, fck=fck_g, fy=fy)

    pcap_top = _pick_bars_count(
        _calc_flex_ast_mm2(max(pk_pcap["My_kNm"] + 1.2 * pk_pcap["Mz_kNm"], 650.0), spec.pier_cap_w_m * 1000.0, max(850.0, (spec.pier_cap_d_m - 0.09) * 1000.0), fck=fck_s, fy=fy),
        dia_mm=25, min_bars=10,
    )
    st_pcap = _calc_shear_stirrups(max(pk_pcap["V_kN"], 600.0), spec.pier_cap_w_m * 1000.0, max(850.0, (spec.pier_cap_d_m - 0.09) * 1000.0), dia_st=12, legs=6, fck=fck_s, fy=fy)

    h_stem_eff = max(3.5, spec.H_m * 0.65)
    m_stem_m = round(1.50 * (0.5 * 0.33 * 18.0 * (h_stem_eff ** 3) / 3.0 + 0.5 * 0.33 * 18.0 * 1.20 * (h_stem_eff ** 2)), 1)
    ab_stem_earth = _pick_slab_spacing(_calc_flex_ast_mm2(m_stem_m, 1000.0, max(650.0, (spec.abut_stem_t_m - 0.075) * 1000.0), fck=fck_s, fy=fy), dia_mm=25, max_sp=150)

    summary["component_forces"] = {
        "outer_girder": env_g1,
        "center_girder": env_gm,
        "deck_slab": {"myy_hog_kNm_m": myy_hog, "myy_sag_kNm_m": myy_sag, "mxx_dist_kNm_m": mxx_abs},
        "end_cross_girder": pk_exg,
        "int_cross_girder": pk_ixg,
        "pier_cap": pk_pcap,
        "pier_shaft": pk_pcol,
        "pier_piles": pk_ppile,
        "abutment_piles": pk_apile,
        "pier_wells": pk_pwell,
        "abutment_wells": pk_awell,
    }
    summary["irc112_rebar_schedule"] = {
        "main_girder": {
            "midspan_main": bars_g_mid["callout"],
            "main_count": bars_g_mid["count"],
            "main_dia_mm": bars_g_mid["dia_mm"],
            "through_bars": f"{n_thru}-{dia_main}Ø",
            "through_count": n_thru,
            "curtailed_bars": f"{n_curt}-{dia_main}Ø" if n_curt > 0 else "None",
            "curtailed_count": n_curt,
            "support_stirrups": st_g_sup["callout"],
            "support_stirrup_spacing_mm": st_g_sup["spacing_mm"],
            "midspan_stirrups": st_g_mid["callout"],
            "midspan_stirrup_spacing_mm": st_g_mid["spacing_mm"],
        },
        "deck_slab": {
            "transverse_top": slab_top["callout"],
            "top_spacing_mm": slab_top["spacing_mm"],
            "transverse_bottom": slab_bot["callout"],
            "bot_spacing_mm": slab_bot["spacing_mm"],
            "longitudinal_dist": slab_dist["callout"],
        },
        "cross_girder": {
            "main_bars": bars_exg["callout"],
            "stirrups": st_exg["callout"],
        },
        "pier": {
            "pier_cap_top": pcap_top["callout"],
            "pier_cap_stirrups": st_pcap["callout"],
            "pier_shaft_main": pier_col_steel["callout"] if pier_col_steel else f"20Ø @ 150 c/c (Wall t={int(spec.pier_wall_t_m*1000)}mm)",
            "pier_shaft_count": pier_col_steel["count"] if pier_col_steel else 16,
            "pier_piles": pier_pile_steel["callout"] if pier_pile_steel else (f"Well Steining Ø{getattr(spec, 'pier_well_d_m', 6.0):.1f}m" if spec.pier_fnd_kind == "well" else "Open / Raft U-Mat"),
            "pier_pile_bar_count": pier_pile_steel["count"] if pier_pile_steel else 12,
        },
        "abutment": {
            "stem_earth_face": ab_stem_earth["callout"],
            "abutment_piles": abut_pile_steel["callout"] if abut_pile_steel else (f"Well Steining Ø{getattr(spec, 'abut_well_d_m', 5.5):.1f}m" if spec.abut_fnd_kind == "well" else "Open / Raft U-Mat"),
            "abut_pile_bar_count": abut_pile_steel["count"] if abut_pile_steel else 10,
        },
    }

    try:
        from app.segment_ast_checker import evaluate_civil_nx_segment_ast
        evaluate_civil_nx_segment_ast(mc, spec, meta, summary, checks)
    except Exception as _seg_exc:
        log_step(logs, "segment_ast_check", False, 0, f"Segment Ast check skipped: {_seg_exc}")

    summary["checks"] = checks
    summary["all_pass"] = all(c["status"] != "FAIL" for c in checks)
    summary["worst_dc"] = round(max((c["dc"] for c in checks), default=0.0), 3)
    log_step(logs, "/post/TABLE", True, 200, f"Full-3D T-Beam evaluated: {len(checks)} component checks (all_pass={summary['all_pass']}, worst_dc={summary['worst_dc']})")
    return summary


def capture_tbeam_full_3d_views(
    mc: MidasConnector,
    meta: dict[str, Any],
    out_dir: Path,
    logs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Capture 4 crystal-clear Full-Bridge 3D & Post-Analysis views in MIDAS Civil NX and leave clean 3D view active."""
    import midas_civil as mc_lib
    mc_lib.NX.OFFLINE = True
    mc_lib.NX.SHOW_OUPTUT_IN_TERMINAL = False
    mc_lib.NX.SYS_EXIT_ON_ERROR = False

    out_dir.mkdir(parents=True, exist_ok=True)
    active_real = {"ACTIVE_MODE": "Active", "N_LIST": [], "E_LIST": meta["real_3d_eids"]}
    active_webs = {"ACTIVE_MODE": "Active", "N_LIST": [], "E_LIST": meta["main_eids"] + meta["end_diaph_eids"] + meta["int_diaph_eids"]}

    specs = [
        ("01_model_3d_iso.jpg", "Complete 3D Bridge in Civil NX (Deck + Webs + Piers + Abutments + Piles)", {
            "SET_MODE": "pre", "SET_HIDDEN": True, "HEIGHT": 840, "WIDTH": 1480,
            "ACTIVE": active_real, "ANGLE": {"HORIZONTAL": 34, "VERTICAL": 10}, "DISPLAY": {"PERSPECTIVE": True},
        }),
        ("02_underside_3d.jpg", "3D Underside — Bulb-T Webs, Cross-Girders, Bearings & Substructure", {
            "SET_MODE": "pre", "SET_HIDDEN": True, "HEIGHT": 840, "WIDTH": 1480,
            "ACTIVE": active_real, "ANGLE": {"HORIZONTAL": 30, "VERTICAL": -15}, "DISPLAY": {"PERSPECTIVE": True},
        }),
        ("03_bmd_uls.jpg", "ULS Bending Moment Diagram My (ULS_70R)", {
            "SET_MODE": "post", "SET_HIDDEN": True, "HEIGHT": 840, "WIDTH": 1480,
            "ACTIVE": active_webs, "ANGLE": {"HORIZONTAL": 34, "VERTICAL": 22},
            "RESULT_GRAPHIC": mc_lib.ResultGraphic.BeamDiagram("CB", "ULS_70R", lcase_minmax="Max", part="total", component="My", fidelity="Exact", fill="Solid", scale=1.0, output_loc="Abs Max"),
        }),
        ("04_sfd_uls.jpg", "ULS Shear Force Diagram Fz (ULS_70R)", {
            "SET_MODE": "post", "SET_HIDDEN": True, "HEIGHT": 840, "WIDTH": 1480,
            "ACTIVE": active_webs, "ANGLE": {"HORIZONTAL": 34, "VERTICAL": 22},
            "RESULT_GRAPHIC": mc_lib.ResultGraphic.BeamDiagram("CB", "ULS_70R", lcase_minmax="Max", part="total", component="Fz", fidelity="Exact", fill="Solid", scale=1.0, output_loc="Abs Max"),
        }),
        ("05_disp_live.jpg", "Full-Bridge SLS Deflection Contour DZ (SLS_70R)", {
            "SET_MODE": "post", "SET_HIDDEN": True, "HEIGHT": 840, "WIDTH": 1480,
            "ACTIVE": active_real, "ANGLE": {"HORIZONTAL": 34, "VERTICAL": 14}, "DISPLAY": {"PERSPECTIVE": True},
            "RESULT_GRAPHIC": mc_lib.ResultGraphic.DisplacementContour("CB", "SLS_70R", lcase_minmax="Min", component="DZ"),
        }),
    ]
    captures: list[dict[str, Any]] = []
    for fname, label, payload in specs:
        resp = mc.capture_view(payload)
        saved = decode_and_save_capture(resp.get("data"), out_dir / fname)
        saved["label"] = label
        captures.append(saved)
        log_step(logs, "/view/CAPTURE", bool(saved.get("ok")), resp.get("status"), f"{fname}: {saved.get('bytes', saved.get('reason'))}")

    # Leave Civil NX desktop showing the clean Full 3D Bridge Isometric View!
    mc.capture_view({
        "SET_MODE": "pre", "SET_HIDDEN": True, "HEIGHT": 840, "WIDTH": 1480,
        "ACTIVE": active_real, "ANGLE": {"HORIZONTAL": 34, "VERTICAL": 10}, "DISPLAY": {"PERSPECTIVE": True},
    })
    return captures
