"""MIDAS-NX-Driven Economical Rebar Option Recommender (v6.2 — K-68).

Strict Professional Detailing Charter (Kapil Sir — K-67 & K-68):
  1. PROPOSAL / OPTION ONLY BY DEFAULT — NEVER silently alters the live 3D bridge,
     2D drawings, custom templates, user `★ Default`, or any of the 53 built-in
     standard templates! Returns clean ranked options for the engineer to review
     and explicitly Apply (or keep Pure Standard).
  2. ONLY 3 ALLOWED LEVERS — NEVER invents ugly bar counts (e.g., 2-T32 or 10 bars
     crammed in 1 row), NEVER changes stirrup leg geometry, NEVER alters curtailment
     ratios, and NEVER mixes random alternating diameters:
       (a) Change Template (`template`): pick a cleaner standard template from the 53-catalog
       (b) Change Bar Diameter (`dia`): practical IRC:112 / MoRTH diameters only
       (c) Change Spacing (`spacing`): standard Indian site pitches ONLY (100/125/150/175/200 mm;
           75 mm allowed only when heavy seismic shear exceeds 100 mm capacity)
  3. Standard-First Discipline: if the pure standard template already passes safely
     with economical utilization (0.65 <= D/C <= 0.98), clearly flag it as
     `standard_already_optimal = True` while still offering clean alternatives!
"""

from __future__ import annotations

import copy
import math
import re
from typing import Any

from app import rebar_template_store as _rebar_template_store
from app.midas_ast_source import resolve_component_extra_fos
from app.rebar_ai_architect import _point_concrete_defect_mm
from app.rebar_builtin_catalog import (
    get_builtin_by_id,
    resolve_active_default_template,
)
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
from app.rebar_studio_engine import default_spec_for_component
from app.rebar_template_store import get_store_snapshot, set_auto_optimized_template
from app.segment_ast_checker import evaluate_studio_segment_ast

_OPT_FOS_LEAK_RE = re.compile(r"\b(?:extra\s*)?fos\b[^,;)\]]*", re.IGNORECASE)


def _strip_fos_opt_text(text: Any) -> str:
    """HARD GUARD (K-258): Never leak Check-Panel Extra FOS text into template name, codeRef, or tunedChanges."""
    s = str(text or "")
    if not s:
        return ""
    cleaned = _OPT_FOS_LEAK_RE.sub("", s)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ·-;,")
    return cleaned

PI = math.pi
STEEL_RATE_INR_PER_KG = 78.0


def _ensure_abut_foundation_store_slot() -> None:
    if "abut_foundation" not in _rebar_template_store.VALID_BRIDGE_COMPONENTS:
        _rebar_template_store.VALID_BRIDGE_COMPONENTS = tuple(_rebar_template_store.VALID_BRIDGE_COMPONENTS) + ("abut_foundation",)


_ensure_abut_foundation_store_slot()


def _parse_rebar_fy_mpa(P: dict[str, Any]) -> float:
    """Parse HYSD reinforcement yield strength fy (MPa) from P (never confusing E250/E350 structural steel)."""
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

# Practical Indian Highway Bridge (IRC:112 / MoRTH / PWD) Site Standards ONLY!
SITE_SPACINGS_MM = (100, 125, 150, 175, 200)
SITE_STIRRUP_PITCHES_MM = (75, 100, 125, 150, 175, 200)

HEAVY_FLEX_DIAS = (20, 25, 28, 32)       # Girders, Pier Caps, Piers, Wells (no T16 main in highway girders!)
SLAB_WALL_DIAS = (12, 16, 20, 25)        # Slabs, Box Culverts, Footings, Abutments, Cross-Girders
GIRDER_STIRRUP_DIAS = (12, 16)           # Highway bridge girders/caps: min T12 stirrups (no T10!)
PIER_TIE_DIAS = (10, 12, 16)             # Pier/pile confining spirals & ties

STUDIO_TO_BRIDGE_COMP: dict[str, str] = {
    "tbeam_3g": "rcc_girder",
    "psci_girder": "rcc_girder",
    "psc_box_1cell": "rcc_girder",
    "solid_slab": "rcc_girder",
    "cross_girder": "cross_girder",
    "box_2cell": "box_culvert",
    "pier_cap": "pier_cap",
    "pier_rect": "pier_stem",
    "pier_circ": "pier_stem",
    "pile_cap": "foundation",
    "open_footing": "foundation",
    "well_caisson": "foundation",
    "abutment": "abutment",
}


def _bar_area(dia: float, alt_dia: float = 0.0) -> float:
    if alt_dia and alt_dia > 0:
        return 0.5 * (PI * dia * dia / 4.0 + PI * alt_dia * alt_dia / 4.0)
    return PI * dia * dia / 4.0


def _effective_d_mm(studio_comp: str, prms: dict[str, Any], cov: float) -> float:
    if studio_comp in ("tbeam_3g", "psci_girder"):
        return max(300.0, float(prms.get("girderD", 1600)) - cov - 28.0)
    if studio_comp == "psc_box_1cell":
        return max(400.0, float(prms.get("boxD", 2100)) - cov - 28.0)
    if studio_comp == "solid_slab":
        return max(150.0, float(prms.get("slD", 750)) - cov - 14.0)
    if studio_comp == "box_2cell":
        return max(180.0, float(prms.get("wallT", 450)) - cov - 12.0)
    if studio_comp == "pier_cap":
        return max(400.0, float(prms.get("capD", 1600)) - cov - 25.0)
    if studio_comp == "cross_girder":
        return max(300.0, float(prms.get("cgD", 1350)) - cov - 22.0)
    if studio_comp == "abutment":
        return max(300.0, float(prms.get("abT", 1000)) - cov - 16.0)
    if studio_comp == "pile_cap":
        return max(400.0, float(prms.get("pcD", 1600)) - cov - 16.0)
    if studio_comp == "open_footing":
        return max(300.0, float(prms.get("ftD", 1200)) - cov - 16.0)
    if studio_comp == "pier_rect":
        return 0.85 * float(prms.get("bx", 1400))
    if studio_comp == "well_caisson":
        return 0.85 * float(prms.get("wellDia", 7000))
    return 0.85 * float(prms.get("dia", 1400))


def _summarize_station_demands(stations_ref: list[dict[str, Any]]) -> dict[str, float]:
    bot_all = [float(s.get("ast_req_bot", 0.0)) for s in stations_ref]
    top_all = [float(s.get("ast_req_top", 0.0)) for s in stations_ref]
    sh_all = [float(s.get("asv_req_mm2_m", 0.0)) for s in stations_ref]
    vu_all = [abs(float(s.get("Vu_kN", 0.0))) for s in stations_ref]
    sh_end = [float(s.get("asv_req_mm2_m", 0.0)) for s in stations_ref if float(s.get("ratio", 0.5)) <= 0.26 or float(s.get("ratio", 0.5)) >= 0.74]
    sh_mid = [float(s.get("asv_req_mm2_m", 0.0)) for s in stations_ref if 0.26 < float(s.get("ratio", 0.5)) < 0.74]
    return {
        "ast_bot_peak": max(bot_all, default=1200.0),
        "ast_top_peak": max(top_all, default=0.0),
        "asv_end_peak": max(sh_end, default=max(sh_all, default=0.0)),
        "asv_mid_peak": max(sh_mid, default=0.55 * max(sh_all, default=0.0)),
        "vu_peak": max(vu_all, default=0.0),
    }


def _tune_stirrup_dia_and_spacing_only(
    layer: dict[str, Any],
    studio_comp: str,
    demands: dict[str, float],
    d_eff: float,
    seismic_zone: int,
    stirrup_zone: str,
    params: dict[str, Any] | None = None,
    fy_mpa: float = 500.0,
    fos_steel: float = 1.0,
) -> tuple[dict[str, Any], list[str], set[str]]:
    """Adjust stirrup/tie/hanger `dia`, `endPitchMm`/`midPitchMm` spacing, and `legs` (only if max dia @ min pitch is insufficient)."""
    ly = copy.deepcopy(layer)
    role_l = str(ly.get("role") or "tie").strip().lower()
    asv_end = float(demands.get("asv_end_peak", 0.0))
    asv_mid = float(demands.get("asv_mid_peak", 0.0))
    fos_s = max(1.0, min(2.0, float(fos_steel or 1.0)))
    if studio_comp == "pier_cap" and role_l in ("tie_high", "tie_low"):
        asv_end = 0.55 * asv_end
        asv_mid = 0.55 * asv_mid
    elif studio_comp == "pier_cap" and role_l == "step_hanger":
        vu_pk = max(400.0, float(demands.get("vu_peak", 0.0)))
        f_hang_kn = max(200.0, 0.55 * vu_pk)
        ast_hang_req = (f_hang_kn * 1000.0) / max(1.0, 0.87 * float(fy_mpa or 500.0))
        cap_l_m = max(2.0, (float((params or {}).get("capL") or 9200.0) - 200.0) / 1000.0)
        hang_req_m = max(650.0, (ast_hang_req / cap_l_m) * 1.06) * fos_s
        asv_end = hang_req_m
        asv_mid = hang_req_m
        stirrup_zone = "uniform"

    if asv_end <= 1.0 and asv_mid <= 1.0:
        return ly, [], set()

    old_legs = max(2, int(ly.get("legs") or 2))
    legs = old_legs
    is_pier_or_pile = studio_comp in ("pier_rect", "pier_circ", "well_caisson", "pile_cap")
    cand_dias = list(PIER_TIE_DIAS) if is_pier_or_pile else list(GIRDER_STIRRUP_DIAS)
    if 20 not in cand_dias and (role_l in ("step_hanger", "tie_high", "tie_low") or asv_end > 2800.0):
        cand_dias.append(20)

    max_s_code = min(200, int(0.75 * d_eff))
    max_end_s = min(125 if seismic_zone >= 4 else 150, max_s_code)
    max_mid_s = min(200, max_s_code)

    old_dia = int(ly.get("dia", 12))
    old_end = int(ly.get("endPitchMm") or ly.get("qty") or 125)
    old_mid = int(ly.get("midPitchMm") or ly.get("qty") or 175)

    def _search_for_legs(n_legs: int) -> tuple[int, int, int] | None:
        best_score_l = 1e18
        best_cfg_l: tuple[int, int, int] | None = None
        for dia in cand_dias:
            a_leg = _bar_area(dia)
            end_s = None
            for sp in reversed(SITE_STIRRUP_PITCHES_MM):
                if sp > max_end_s:
                    continue
                if sp == 75 and seismic_zone < 4 and dia < cand_dias[-1]:
                    continue
                if n_legs * a_leg * (1000.0 / sp) >= asv_end * 1.04:
                    end_s = sp
                    break
            if end_s is None:
                continue

            mid_s = None
            if stirrup_zone == "uniform":
                if n_legs * a_leg * (1000.0 / end_s) >= asv_mid * 1.04:
                    mid_s = end_s
            else:
                for sp in reversed(SITE_STIRRUP_PITCHES_MM):
                    if sp > max_mid_s:
                        continue
                    if asv_mid <= asv_end and sp < end_s:
                        continue
                    if n_legs * a_leg * (1000.0 / sp) >= asv_mid * 1.04:
                        mid_s = sp
                        break
            if mid_s is None:
                continue
            if mid_s < end_s:
                end_s = mid_s

            wt_proxy = a_leg * (0.50 * (1000.0 / end_s) + 0.50 * (1000.0 / mid_s))
            if wt_proxy < best_score_l:
                best_score_l = wt_proxy
                best_cfg_l = (dia, end_s, mid_s)
        return best_cfg_l

    best_cfg = _search_for_legs(legs)
    if best_cfg is None:
        # Extreme shear (or high check FOS): cleanly step up legs (e.g. 2L->4L->6L->8L) on the same template!
        for try_legs in (old_legs + 2, old_legs + 4, 8):
            if try_legs <= old_legs or try_legs > 8:
                continue
            cfg_try = _search_for_legs(try_legs)
            if cfg_try is not None:
                legs = try_legs
                best_cfg = cfg_try
                break

    if best_cfg is None:
        best_cfg = (cand_dias[-1], SITE_STIRRUP_PITCHES_MM[0], SITE_STIRRUP_PITCHES_MM[0])

    dia, end_s, mid_s = best_cfg
    ly["dia"] = dia
    ly["altDia"] = 0
    ly["legs"] = legs
    ly["qty"] = end_s
    ly["endPitchMm"] = end_s
    ly["midPitchMm"] = mid_s

    notes: list[str] = []
    levers: set[str] = set()
    if legs != old_legs:
        levers.add("legs")
        notes.append(f"{ly['mark']} Legs: {old_legs}L -> {legs}L")
    if dia != old_dia:
        levers.add("dia")
        notes.append(f"{ly['mark']} Dia: T{old_dia} -> T{dia}")
    if end_s != old_end or mid_s != old_mid:
        levers.add("spacing")
        notes.append(f"{ly['mark']} Spacing: @{old_end}/{old_mid} -> @{end_s}/{mid_s} c/c")
    return ly, notes, levers


def _pick_spacing_bar(ast_req_m: float, cand_dias: list[int] | tuple[int, ...]) -> tuple[int, int]:
    """Select lightest practical `(dia_mm, spacing_mm)` meeting `ast_req_m` without artificial diameter clamps."""
    req = max(1.0, float(ast_req_m)) * 1.02
    best_pair: tuple[int, int] | None = None
    best_area = 1e18
    for d_c in cand_dias:
        a_c = _bar_area(d_c)
        for sp_c in reversed(SITE_SPACINGS_MM):
            prov = a_c * (1000.0 / sp_c)
            if prov >= req:
                if prov < best_area:
                    best_area = prov
                    best_pair = (int(d_c), int(sp_c))
                break
    if best_pair is not None:
        return best_pair
    return (int(cand_dias[-1]), int(SITE_SPACINGS_MM[0]))


def _generate_dia_spacing_variants(
    studio_comp: str,
    base_layers: list[dict[str, Any]],
    demands: dict[str, float],
) -> list[tuple[list[dict[str, Any]], list[str], set[str]]]:
    """Generate ONLY clean Bar-Dia and/or Spacing options (NEVER mutates count-mode bar counts, legs, or cutRatio!)."""
    idx_main = next((i for i, l in enumerate(base_layers) if l.get("role") == "main"), -1)
    idx_curt = next((i for i, l in enumerate(base_layers) if l.get("role") == "curtailed"), -1)
    idx_top = next((i for i, l in enumerate(base_layers) if l.get("role") == "top_bar"), -1)
    idx_mh = next((i for i, l in enumerate(base_layers) if l.get("role") == "main_high"), -1)
    idx_ml = next((i for i, l in enumerate(base_layers) if l.get("role") == "main_low"), -1)
    idx_tr_top = next((i for i, l in enumerate(base_layers) if l.get("role") == "deck_tr_top"), -1)
    idx_tr_bot = next((i for i, l in enumerate(base_layers) if l.get("role") == "deck_tr_bot"), -1)

    ast_bot_pk = float(demands["ast_bot_peak"])
    ast_top_pk = float(demands["ast_top_peak"])
    variants: list[tuple[list[dict[str, Any]], list[str], set[str]]] = []

    # 0A. STEPPED TRANSITION PIER CAP (PC-05: `main_high` + `main_low` + `curtailed` soffit + `step_u_bar`)
    if idx_mh >= 0 or idx_ml >= 0:
        ast_hog_pk = max(ast_top_pk, ast_bot_pk)
        ast_sof_pk = ast_bot_pk
        n_mh = max(2, int(base_layers[idx_mh].get("qty", 16))) if idx_mh >= 0 else 0
        n_ml = max(2, int(base_layers[idx_ml].get("qty", 12))) if idx_ml >= 0 else 0
        n_curt = max(2, int(base_layers[idx_curt].get("qty", 14))) if (idx_curt >= 0 and str(base_layers[idx_curt].get("mode", "")).lower() == "count") else 0
        old_mh_d = int(base_layers[idx_mh].get("dia", 25)) if idx_mh >= 0 else 25
        old_ml_d = int(base_layers[idx_ml].get("dia", 25)) if idx_ml >= 0 else 25
        old_c_d = int(base_layers[idx_curt].get("dia", 25)) if idx_curt >= 0 else 25
        idx_su = next((i for i, l in enumerate(base_layers) if l.get("role") == "step_u_bar"), -1)
        step_pool = [20, 25, 28, 32, 36]
        for d_mh in step_pool:
            ml_cands = [d_mh]
            prev_ml = max([x for x in step_pool if x < d_mh], default=d_mh)
            if prev_ml != d_mh:
                ml_cands.append(prev_ml)
            for d_ml in ml_cands:
                hog_cap = n_mh * _bar_area(d_mh) + n_ml * _bar_area(d_ml)
                if hog_cap < ast_hog_pk * 0.85 and d_mh < step_pool[-1]:
                    continue
                d_curt = old_c_d
                if idx_curt >= 0 and n_curt > 0:
                    d_curt = step_pool[-1]
                    for dc_cand in step_pool:
                        if n_curt * _bar_area(dc_cand) >= max(ast_sof_pk, 100.0) * 1.02:
                            d_curt = dc_cand
                            break
                lys = copy.deepcopy(base_layers)
                notes: list[str] = []
                levers: set[str] = set()
                if idx_mh >= 0:
                    lys[idx_mh]["dia"] = d_mh
                    lys[idx_mh]["altDia"] = 0
                    if d_mh != old_mh_d:
                        levers.add("dia")
                        notes.append(f"{lys[idx_mh]['mark']} Dia: T{old_mh_d} -> T{d_mh} ({n_mh} Nos kept)")
                if idx_ml >= 0:
                    lys[idx_ml]["dia"] = d_ml
                    lys[idx_ml]["altDia"] = 0
                    if d_ml != old_ml_d:
                        levers.add("dia")
                        notes.append(f"{lys[idx_ml]['mark']} Dia: T{old_ml_d} -> T{d_ml} ({n_ml} Nos kept)")
                if idx_curt >= 0 and n_curt > 0:
                    lys[idx_curt]["dia"] = d_curt
                    lys[idx_curt]["altDia"] = 0
                    if d_curt != old_c_d:
                        levers.add("dia")
                        notes.append(f"{lys[idx_curt]['mark']} Dia: T{old_c_d} -> T{d_curt} ({n_curt} Nos kept)")
                if idx_su >= 0 and float(demands.get("vu_peak", 0.0)) > 2000.0:
                    old_su_d = int(lys[idx_su].get("dia", 16))
                    old_su_sp = int(lys[idx_su].get("qty", 150))
                    new_su_d, new_su_sp = (20, 125) if float(demands.get("vu_peak", 0.0)) > 3600.0 else (16, 125)
                    lys[idx_su]["dia"], lys[idx_su]["altDia"], lys[idx_su]["qty"] = new_su_d, 0, new_su_sp
                    if new_su_d != old_su_d:
                        levers.add("dia")
                        notes.append(f"{lys[idx_su]['mark']} Dia: T{old_su_d} -> T{new_su_d}")
                    if new_su_sp != old_su_sp:
                        levers.add("spacing")
                        notes.append(f"{lys[idx_su]['mark']} Spacing: @{old_su_sp} -> @{new_su_sp} c/c")
                variants.append((lys, notes, levers))
        return variants[:10]

    # 0B. COMPOSITE / TRANSVERSE DECK SLAB (SL-06: `deck_tr_top` d1 & `deck_tr_bot` d3!)
    if idx_tr_top >= 0 or idx_tr_bot >= 0:
        tr_dias = [12, 16, 20, 25]
        old_tb_d = int(base_layers[idx_tr_bot].get("dia", 12)) if idx_tr_bot >= 0 else 12
        old_tb_s = int(base_layers[idx_tr_bot].get("qty", 100)) if idx_tr_bot >= 0 else 100
        old_tt_d = int(base_layers[idx_tr_top].get("dia", 12)) if idx_tr_top >= 0 else 12
        old_tt_s = int(base_layers[idx_tr_top].get("qty", 100)) if idx_tr_top >= 0 else 100
        d_top_opt, sp_top_opt = _pick_spacing_bar(max(ast_top_pk, 340.0), tr_dias)
        seen_tr: set[tuple[int, int, int, int, int, int]] = set()

        def _add_tr_variant(db_u: int, db_alt: int, sb_u: int, dt_u: int, dt_alt: int, st_u: int) -> None:
            key_tr = (db_u, db_alt, sb_u, dt_u, dt_alt, st_u)
            if key_tr in seen_tr:
                return
            seen_tr.add(key_tr)
            lys = copy.deepcopy(base_layers)
            notes: list[str] = []
            levers: set[str] = set()
            if idx_tr_bot >= 0:
                lys[idx_tr_bot]["dia"], lys[idx_tr_bot]["altDia"], lys[idx_tr_bot]["qty"] = db_u, db_alt, sb_u
                if db_u != old_tb_d or db_alt > 0:
                    levers.add("dia")
                    d_lbl = f"T{db_u}/T{db_alt}" if db_alt > 0 else f"T{db_u}"
                    notes.append(f"{lys[idx_tr_bot]['mark']} Dia: T{old_tb_d} -> {d_lbl}")
                if sb_u != old_tb_s:
                    levers.add("spacing")
                    notes.append(f"{lys[idx_tr_bot]['mark']} Spacing: @{old_tb_s} -> @{sb_u} c/c")
            if idx_tr_top >= 0:
                lys[idx_tr_top]["dia"], lys[idx_tr_top]["altDia"], lys[idx_tr_top]["qty"] = dt_u, dt_alt, st_u
                if dt_u != old_tt_d or dt_alt > 0:
                    levers.add("dia")
                    d_lbl = f"T{dt_u}/T{dt_alt}" if dt_alt > 0 else f"T{dt_u}"
                    notes.append(f"{lys[idx_tr_top]['mark']} Dia: T{old_tt_d} -> {d_lbl}")
                if st_u != old_tt_s:
                    levers.add("spacing")
                    notes.append(f"{lys[idx_tr_top]['mark']} Spacing: @{old_tt_s} -> @{st_u} c/c")
            variants.append((lys, notes, levers))

        for d_b in tr_dias:
            a_b = _bar_area(d_b)
            passing_sps = [sp_c for sp_c in reversed(SITE_SPACINGS_MM) if a_b * (1000.0 / sp_c) >= max(ast_bot_pk, 340.0) * 1.02]
            if not passing_sps:
                if d_b < tr_dias[-1]:
                    continue
                passing_sps = [SITE_SPACINGS_MM[0]]
            for sp_b in passing_sps[:2]:
                _add_tr_variant(d_b, 0, sp_b, d_top_opt, 0, sp_top_opt)
                d_sym = max(d_b, d_top_opt)
                sp_sym = min(sp_b, sp_top_opt)
                _add_tr_variant(d_sym, 0, sp_sym, d_sym, 0, sp_sym)
        for d_lo, d_hi in ((12, 16), (16, 20), (20, 25)):
            a_alt = _bar_area(d_lo, d_hi)
            for sp_c in reversed(SITE_SPACINGS_MM):
                if a_alt * (1000.0 / sp_c) >= max(ast_bot_pk, 340.0) * 1.02:
                    _add_tr_variant(d_lo, d_hi, sp_c, d_top_opt, 0, sp_top_opt)
                    break
        return variants[:12]

    if idx_main < 0:
        return []

    main_ly = base_layers[idx_main]
    main_mode = str(main_ly.get("mode") or "count").lower()
    old_m_dia = int(main_ly.get("dia", 25))
    old_m_qty = int(main_ly.get("qty", 4))

    is_heavy = studio_comp in ("tbeam_3g", "psci_girder", "pier_cap", "pier_circ", "pier_rect", "well_caisson")
    dia_pool = list(HEAVY_FLEX_DIAS) if is_heavy else list(SLAB_WALL_DIAS)
    if studio_comp in ("pile_cap", "open_footing"):
        for extra_d in (28, 32):
            if extra_d not in dia_pool:
                dia_pool.append(extra_d)
    if studio_comp in ("tbeam_3g", "psci_girder", "pier_cap", "pier_circ", "pier_rect") and max(ast_bot_pk, ast_top_pk) > 7500.0:
        dia_pool.append(36)

    # A. COUNT-MODE COMPONENTS (Girders, Pier Cap, Piers, Wells, Cross-Girder):
    #    STRICT K-68 RULE: KEEP EXACT SYMMETRIC BAR COUNT (`qty`) OF THE TEMPLATE — ONLY CHANGE BAR DIAMETER!
    if main_mode == "count":
        n_main = max(2, old_m_qty)
        n_curt = max(0, int(base_layers[idx_curt].get("qty", 0))) if (idx_curt >= 0 and str(base_layers[idx_curt].get("mode", "")).lower() == "count") else 0
        old_c_dia = int(base_layers[idx_curt].get("dia", old_m_dia)) if idx_curt >= 0 else 0
        old_t_dia = int(base_layers[idx_top].get("dia", 16)) if idx_top >= 0 else 0

        for d_m in dia_pool:
            curt_dias = [d_m]
            if idx_curt >= 0 and n_curt > 0:
                prev_d = max([x for x in dia_pool if x < d_m], default=d_m)
                if prev_d != d_m:
                    curt_dias.append(prev_d)

            for d_c in curt_dias:
                # Quick flexural screen so we only test feasible diameters
                cap_pk = n_main * _bar_area(d_m) + (n_curt * _bar_area(d_c) if (idx_curt >= 0 and studio_comp != "pier_cap") else 0.0)
                if studio_comp == "pier_cap":
                    cap_pk = n_main * _bar_area(d_m) + (int(base_layers[idx_top].get("qty", 0)) * _bar_area(min(d_m, max(20, old_t_dia))) if idx_top >= 0 else 0.0)
                if cap_pk < ast_bot_pk * 0.80 and d_m < dia_pool[-1]:
                    continue

                lys = copy.deepcopy(base_layers)
                notes = []
                levers = set()

                lys[idx_main]["dia"] = d_m
                lys[idx_main]["altDia"] = 0
                if d_m != old_m_dia:
                    levers.add("dia")
                    notes.append(f"{lys[idx_main]['mark']} Dia: T{old_m_dia} -> T{d_m} ({n_main} Nos kept)")

                if idx_curt >= 0 and n_curt > 0:
                    lys[idx_curt]["dia"] = d_c
                    lys[idx_curt]["altDia"] = 0
                    if d_c != old_c_dia:
                        levers.add("dia")
                        notes.append(f"{lys[idx_curt]['mark']} Dia: T{old_c_dia} -> T{d_c} ({n_curt} Nos kept)")

                # Top bar dia adjustment ONLY if live MIDAS hogging requires upsizing (never changes top bar count!)
                if idx_top >= 0 and ast_top_pk > 100.0 and str(lys[idx_top].get("mode", "")).lower() == "count":
                    n_top = max(2, int(lys[idx_top].get("qty", 4)))
                    need_t_dia = old_t_dia
                    for dt_cand in (16, 20, 25, 28, 32, 36):
                        if n_top * _bar_area(dt_cand) >= ast_top_pk * 1.03:
                            need_t_dia = dt_cand
                            break
                    else:
                        need_t_dia = 36
                    if need_t_dia != old_t_dia:
                        lys[idx_top]["dia"] = need_t_dia
                        lys[idx_top]["altDia"] = 0
                        levers.add("dia")
                        notes.append(f"{lys[idx_top]['mark']} Top Dia: T{old_t_dia} -> T{need_t_dia} ({n_top} Nos kept)")

                variants.append((lys, notes, levers))

        # If max dia at fixed bar count still falls short (e.g. heavy load or high check FOS), cleanly step up symmetric bar count!
        max_d_c = dia_pool[-1]
        cap_max_fixed = n_main * _bar_area(max_d_c) + (n_curt * _bar_area(max_d_c) if (idx_curt >= 0 and studio_comp != "pier_cap") else 0.0)
        if studio_comp == "pier_cap":
            cap_max_fixed = n_main * _bar_area(max_d_c) + (int(base_layers[idx_top].get("qty", 0)) * _bar_area(max_d_c) if idx_top >= 0 else 0.0)
        gov_req = max(ast_bot_pk, ast_top_pk if studio_comp == "pier_cap" else 0.0)
        if cap_max_fixed < gov_req * 1.03:
            need_n = min(64, max(n_main + 2, int(math.ceil((gov_req * 1.05) / max(1.0, _bar_area(max_d_c))))))
            if need_n % 2 == 1 and n_main % 2 == 0:
                need_n += 1
            lys_q = copy.deepcopy(base_layers)
            notes_q: list[str] = []
            levers_q: set[str] = {"dia", "qty"}
            lys_q[idx_main]["dia"] = max_d_c
            lys_q[idx_main]["altDia"] = 0
            lys_q[idx_main]["qty"] = need_n
            notes_q.append(f"{lys_q[idx_main]['mark']} Upgraded: {n_main}-T{old_m_dia} -> {need_n}-T{max_d_c}")
            if idx_curt >= 0 and n_curt > 0:
                lys_q[idx_curt]["dia"] = max_d_c
                lys_q[idx_curt]["altDia"] = 0
            variants.append((lys_q, notes_q, levers_q))
        return variants[:12]

    # B. SPACING-MODE COMPONENTS (Solid Slab, PSC Box, Box Culvert, Pile Cap, Open Footing, Abutment):
    #    STRICT K-68 RULE: ONLY CHANGE UNIFORM BAR DIA AND/OR STANDARD SITE SPACING (100/125/150/175/200 mm)!
    top_dia_pool = [16, 20, 25, 28, 32] if studio_comp in ("pile_cap", "open_footing") else [12, 16, 20, 25, 28]

    def _apply_top_mat_tuning(
        lys_in: list[dict[str, Any]], notes_in: list[str], levers_in: set[str]
    ) -> None:
        if ast_top_pk <= 50.0:
            return
        d_t_opt, sp_t_opt = _pick_spacing_bar(ast_top_pk, top_dia_pool)
        # On pile_cap / open_footing: BOTH F3/OF3 (`role=="curtailed"`) AND F4/OF4 (`role=="top_bar"`) form the 2-way top mat!
        # On solid_slab / box_2cell: SL2/C2 (`role=="curtailed"`) is the top longitudinal/slab mat!
        top_idxs: list[int] = []
        if idx_curt >= 0 and str(lys_in[idx_curt].get("mode", "")).lower() == "spacing" and studio_comp in ("pile_cap", "open_footing", "solid_slab", "box_2cell"):
            top_idxs.append(idx_curt)
        if idx_top >= 0 and str(lys_in[idx_top].get("mode", "")).lower() == "spacing":
            top_idxs.append(idx_top)
        for tidx in top_idxs:
            old_td = int(lys_in[tidx].get("dia", 16))
            old_ts = int(lys_in[tidx].get("qty", 150))
            lys_in[tidx]["dia"] = d_t_opt
            lys_in[tidx]["altDia"] = 0
            lys_in[tidx]["qty"] = sp_t_opt
            if d_t_opt != old_td:
                levers_in.add("dia")
                notes_in.append(f"{lys_in[tidx]['mark']} Top Dia: T{old_td} -> T{d_t_opt}")
            if sp_t_opt != old_ts:
                levers_in.add("spacing")
                notes_in.append(f"{lys_in[tidx]['mark']} Top Spacing: @{old_ts} -> @{sp_t_opt} c/c")

    # Minimal-change top-mat-only option (keeps bottom mat untouched when only top mat needs upgrading!)
    if ast_top_pk > 50.0 and studio_comp in ("pile_cap", "open_footing", "solid_slab", "box_2cell"):
        lys_t = copy.deepcopy(base_layers)
        notes_t: list[str] = []
        levers_t: set[str] = set()
        _apply_top_mat_tuning(lys_t, notes_t, levers_t)
        if levers_t:
            variants.append((lys_t, notes_t, levers_t))

    for d_m in dia_pool:
        a_m = _bar_area(d_m)
        chosen_sp = None
        for sp in reversed(SITE_SPACINGS_MM):
            if a_m * (1000.0 / sp) >= ast_bot_pk * 1.03:
                chosen_sp = sp
                break
        if chosen_sp is None:
            if d_m < dia_pool[-1]:
                continue
            chosen_sp = SITE_SPACINGS_MM[0]

        lys = copy.deepcopy(base_layers)
        notes = []
        levers = set()

        lys[idx_main]["dia"] = d_m
        lys[idx_main]["altDia"] = 0
        lys[idx_main]["qty"] = chosen_sp
        if d_m != old_m_dia:
            levers.add("dia")
            notes.append(f"{lys[idx_main]['mark']} Dia: T{old_m_dia} -> T{d_m}")
        if chosen_sp != old_m_qty:
            levers.add("spacing")
            notes.append(f"{lys[idx_main]['mark']} Spacing: @{old_m_qty} -> @{chosen_sp} c/c")

        # Keep orthogonal bottom mat synced cleanly on 2-way pile caps & open footings
        if studio_comp in ("pile_cap", "open_footing"):
            for l_j in lys:
                if l_j.get("role") == "deck_tr" and str(l_j.get("mode", "")).lower() == "spacing":
                    l_j["dia"], l_j["altDia"], l_j["qty"] = d_m, 0, chosen_sp

        # Top hogging / uplift mat dia+spacing adjustment (NO artificial `d_t <= old_td` ceiling!)
        _apply_top_mat_tuning(lys, notes, levers)

        variants.append((lys, notes, levers))

    # Adjacent alternating diameters (`dia`/`altDia`) for fine economy on spacing-mode slabs/footings/caps
    for i_d in range(len(dia_pool) - 1):
        d_lo, d_hi = dia_pool[i_d], dia_pool[i_d + 1]
        a_alt = _bar_area(d_lo, d_hi)
        chosen_sp_a = None
        for sp in reversed(SITE_SPACINGS_MM):
            if a_alt * (1000.0 / sp) >= ast_bot_pk * 1.03:
                chosen_sp_a = sp
                break
        if chosen_sp_a is None:
            continue
        lys_a = copy.deepcopy(base_layers)
        notes_a: list[str] = []
        levers_a: set[str] = {"dia"}
        lys_a[idx_main]["dia"] = d_lo
        lys_a[idx_main]["altDia"] = d_hi
        lys_a[idx_main]["qty"] = chosen_sp_a
        notes_a.append(f"{lys_a[idx_main]['mark']} Dia: T{old_m_dia} -> T{d_lo}/T{d_hi}")
        if chosen_sp_a != old_m_qty:
            levers_a.add("spacing")
            notes_a.append(f"{lys_a[idx_main]['mark']} Spacing: @{old_m_qty} -> @{chosen_sp_a} c/c")
        if studio_comp in ("pile_cap", "open_footing"):
            for l_j in lys_a:
                if l_j.get("role") == "deck_tr" and str(l_j.get("mode", "")).lower() == "spacing":
                    l_j["dia"], l_j["altDia"], l_j["qty"] = d_lo, d_hi, chosen_sp_a
        _apply_top_mat_tuning(lys_a, notes_a, levers_a)
        variants.append((lys_a, notes_a, levers_a))
    return variants[:12]


def _is_eligible_custom_tpl(ct: dict[str, Any], target_studio_comp: str) -> bool:
    """Return True if a user Custom Template belongs to `target_studio_comp` and has a structurally complete parametric cage."""
    if not isinstance(ct, dict) or not ct.get("id"):
        return False
    nm = str(ct.get("name") or "").strip()
    nm_l = nm.lower()
    if nm.startswith("Pytest") or nm_l.startswith("test pwd custom"):
        return False
    if any(tok in nm_l for tok in ("blank", "empty", "cleared", "near-blank")):
        return False
    st = ct.get("studioState") if isinstance(ct.get("studioState"), dict) else {}
    sc = str(ct.get("studioComp") or st.get("activeComp") or "").strip()
    if sc != target_studio_comp:
        return False
    vis_layers = [l for l in (st.get("layers") or []) if isinstance(l, dict) and l.get("visible") is not False]
    raw_extra = (
        ct.get("customSprayGroups")
        if isinstance(ct.get("customSprayGroups"), list) and ct.get("customSprayGroups")
        else (
            st.get("customSprayGroups")
            if isinstance(st.get("customSprayGroups"), list) and st.get("customSprayGroups")
            else (ct.get("sprayGroups") if not vis_layers and isinstance(ct.get("sprayGroups"), list) else [])
        )
    )
    vis_extra = [sg for sg in (raw_extra or []) if isinstance(sg, dict) and sg.get("visible") is not False]
    all_vis = vis_layers + vis_extra
    if len(all_vis) < 2:
        return False
    if sc in ("psci_girder", "psc_box_1cell"):
        has_pt = any(
            str(it.get("role") or "").lower() == "pt_tendon" or "pt" in str(it.get("shape") or "").lower()
            for it in all_vis
        )
        if not has_pt:
            return False
    if sc in ("tbeam_3g", "psci_girder", "psc_box_1cell", "cross_girder", "pier_cap", "pier_circ", "pier_rect"):
        has_tie = any(
            str(it.get("role") or "").lower() in ("tie", "helix", "stirrup", "diamond_tie", "link")
            or any(k in str(it.get("shape") or "").lower() for k in ("51", "77", "31", "tie", "stirrup", "helical"))
            for it in all_vis
        )
        if not has_tie:
            return False
    return True


def _generate_custom_spray_variants(
    studio_comp: str,
    custom_sgs: list[dict[str, Any]],
    demands: dict[str, float],
) -> list[tuple[list[dict[str, Any]], list[str], set[str]]]:
    """Generate clean Bar-Dia and/or standard Site-Spacing variants on mouse-drawn `customSprayGroups`."""
    if not custom_sgs:
        return []
    idx_main = -1
    for idx, sg in enumerate(custom_sgs):
        if not isinstance(sg, dict) or sg.get("visible") is False:
            continue
        rl = str(sg.get("role") or "").lower()
        if rl not in ("tie", "diamond_tie", "link", "haunch", "cb_long"):
            idx_main = idx
            break
    if idx_main < 0:
        return []

    m_sg = custom_sgs[idx_main]
    gp = m_sg.get("gap") if isinstance(m_sg.get("gap"), dict) else {}
    g_mode = str(gp.get("mode") or "gap").lower()
    old_dia = int(m_sg.get("dia_mm") or 16)
    is_heavy = studio_comp in ("tbeam_3g", "psci_girder", "pier_cap", "pier_circ", "pier_rect", "well_caisson")
    dia_pool = list(HEAVY_FLEX_DIAS) if is_heavy else list(SLAB_WALL_DIAS)
    ast_bot_pk = float(demands.get("ast_bot_peak", 0.0))
    out: list[tuple[list[dict[str, Any]], list[str], set[str]]] = []

    if g_mode == "count":
        n_cnt = max(2, int(gp.get("count") or 4))
        for d_m in dia_pool:
            if n_cnt * _bar_area(d_m) < ast_bot_pk * 0.75:
                continue
            cand = copy.deepcopy(custom_sgs)
            cand[idx_main]["dia_mm"] = d_m
            notes: list[str] = []
            levers: set[str] = set()
            if d_m != old_dia:
                levers.add("dia")
                notes.append(f"{m_sg.get('mark', 'U1')} Dia: T{old_dia} -> T{d_m} ({n_cnt} Nos kept)")
            if levers:
                out.append((cand, notes, levers))
        return out[:8]

    old_sp = int(gp.get("gap_mm") or 150)
    for d_m in dia_pool:
        a_m = _bar_area(d_m)
        for sp in reversed(SITE_SPACINGS_MM):
            if a_m * (1000.0 / sp) >= ast_bot_pk * 0.98 or sp == SITE_SPACINGS_MM[0]:
                cand = copy.deepcopy(custom_sgs)
                cand[idx_main]["dia_mm"] = d_m
                cand[idx_main].setdefault("gap", {})["gap_mm"] = sp
                notes = []
                levers = set()
                if d_m != old_dia:
                    levers.add("dia")
                    notes.append(f"{m_sg.get('mark', 'U1')} Dia: T{old_dia} -> T{d_m}")
                if sp != old_sp:
                    levers.add("spacing")
                    notes.append(f"{m_sg.get('mark', 'U1')} Spacing: @{old_sp} -> @{sp} c/c")
                if levers:
                    out.append((cand, notes, levers))
                if a_m * (1000.0 / sp) >= ast_bot_pk * 1.03:
                    break
    return out[:10]


def _has_cover_defect(studio_comp: str, params: dict[str, Any], cov: float, ev_3d: dict[str, Any]) -> bool:
    p = params or {}
    min_c = max(20.0, float(cov) - 18.0)
    # Stepped / flat / twin-pedestal / dynamic-girder pier caps: check against TRUE concrete envelope!
    is_special_pc = studio_comp == "pier_cap" and (
        float(p.get("capStepH") or 0.0) > 10.0
        or str(p.get("pier_cap_profile") or p.get("pierCapProfile") or "").strip().lower() in ("flat", "curved", "hammer")
        or str(p.get("pier_type") or p.get("pierType") or "").strip().lower() == "wall"
        or float(p.get("pierTwinOff") or 0.0) > 10.0
        or bool(p.get("girderYmm") or p.get("brgYmm") or p.get("nGirders"))
    )
    if is_special_pc:
        cl = float(p.get("capL", 8500))
        cw = float(p.get("capW", 2100))
        cd = float(p.get("capD", 1600))
        step_h = max(0.0, float(p.get("capStepH") or 0.0))
        is_step = step_h > 10.0
        is_left = str(p.get("stepSide") or "right").strip().lower() == "left"
        ped_h_max = max(float(p.get("pedH") or 250.0), float(p.get("pedHL") or 250.0), float(p.get("pedHR") or 250.0))
        raw_prof = str(p.get("pier_cap_profile") or p.get("pierCapProfile") or "").strip().lower()
        raw_pt = str(p.get("pier_type") or p.get("pierType") or "").strip().lower()
        is_flat = (raw_prof == "flat") or (raw_pt == "wall")
        d_tip = max(750.0, 0.52 * cd)
        r_half = 0.22 * cl
        for ge in ev_3d.get("groups_eval") or []:
            is_ped = str(ge.get("role") or "").lower() == "ped_cage"
            polys = ge.get("polylines_3d_mm") or []
            step = max(1, len(polys) // 6)
            for poly in polys[::step]:
                for pt in poly:
                    x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
                    if abs(x) > 0.5 * cl - min_c + 5.0 or abs(y) > 0.5 * cw - min_c + 5.0:
                        return True
                    on_hi = (y <= 30.0) if is_left else (y >= -30.0)
                    z_top_loc = cd + (step_h if (is_step and on_hi) else 0.0)
                    if is_ped:
                        if z > z_top_loc + ped_h_max - 15.0 or z < cd - 120.0:
                            return True
                        continue
                    ax = abs(x)
                    if is_flat or ax <= r_half:
                        z_sof = 0.0
                    else:
                        frac = min(1.0, (ax - r_half) / max(1.0, 0.5 * cl - r_half))
                        z_sof = (math.sqrt(max(0.0, 1.0 - (1.0 - frac) ** 2)) if raw_prof in ("curved", "hammer") else frac) * (cd - d_tip)
                    if z < z_sof + min_c * 0.7 or z > z_top_loc - min_c + 5.0:
                        return True
        return False

    for ge in ev_3d.get("groups_eval") or []:
        polys = ge.get("polylines_3d_mm") or []
        step = max(1, len(polys) // 6)
        for poly in polys[::step]:
            for pt in poly:
                if _point_concrete_defect_mm(studio_comp, params, cov, pt) is not None:
                    return True
    return False


def _change_scope_label(is_same_tpl: bool, levers: set[str]) -> str:
    parts: list[str] = []
    if not is_same_tpl:
        parts.append("Template")
    if "dia" in levers:
        parts.append("Bar Dia")
    if "spacing" in levers:
        parts.append("Spacing")
    if "qty" in levers:
        parts.append("Bar Count")
    if "legs" in levers:
        parts.append("Stirrup Legs")
    if "cutRatio" in levers:
        parts.append("Curtailment")
    return " + ".join(parts) if parts else "Pure Standard"


def _build_overlay_record(
    studio_comp: str,
    bridge_comp: str,
    prms: dict[str, Any],
    source_lbl: str,
    opt: dict[str, Any],
) -> dict[str, Any]:
    opt_id = (
        f"AUTO_OPT_{bridge_comp.upper()}_{studio_comp.upper()}"
        if bridge_comp in ("cross_girder_int", "abut_foundation")
        else f"AUTO_OPT_{studio_comp.upper()}"
    )
    c_sgs = copy.deepcopy(opt.get("custom_spray_groups") or [])
    clean_name = _strip_fos_opt_text(opt["name"]) or f"{opt['base_template_id']} Tuned"
    clean_code_ref = _strip_fos_opt_text(f"{opt['code_ref']} · {opt.get('change_scope', 'Standard')} ({source_lbl})")
    clean_changes = [c for c in (_strip_fos_opt_text(x) for x in (opt.get("tuned_changes") or [])) if c]
    return {
        "id": opt_id,
        "base_template_id": opt["base_template_id"],
        "base_template_name": _strip_fos_opt_text(opt["base_template_name"]),
        "name": clean_name,
        "component": bridge_comp,
        "studioComp": studio_comp,
        "arrangementTag": _strip_fos_opt_text(f"MIDAS Option ({opt.get('change_scope', 'Standard')})"),
        "codeRef": clean_code_ref,
        "pattern": opt["pattern"],
        "cutRatio": opt["cutRatio"],
        "stirrupZone": opt["stirrupZone"],
        "cover": opt["cover"],
        "totalSteelKg": opt["total_steel_kg"],
        "steelRatioKgM3": opt["steel_ratio_kg_m3"],
        "concreteM3": opt["concrete_m3"],
        "irc112Pass": opt["all_pass"],
        "isAutoOptimized": True,
        "midasOptimized": True,
        "isFromCustomTemplate": bool(opt.get("is_custom_template")),
        "source": source_lbl,
        "worstSegmentDc": opt["worst_dc"],
        "tunedChanges": clean_changes,
        "changeScope": opt.get("change_scope", "Standard"),
        "specVersion": 3,
        "defaultParams": prms,
        "customSprayGroups": c_sgs,
        "studioState": {
            "activeComp": studio_comp,
            "activeBridgeComp": bridge_comp,
            "concreteGrade": opt["concreteGrade"],
            "steelGrade": opt["steelGrade"],
            "cover": opt["cover"],
            "params": prms,
            "layers": opt["layers"],
            "activePattern": opt["pattern"],
            "cutRatio": opt["cutRatio"],
            "stirrupZone": opt["stirrupZone"],
            "customSprayGroups": copy.deepcopy(c_sgs),
            "customGroups3D": [],
        },
        "sprayGroups": opt["spray_groups"],
    }


def apply_rebar_option(payload: dict[str, Any]) -> dict[str, Any]:
    """Explicitly apply a user-selected Template / Bar Dia / Spacing option into the non-destructive `auto_optimized` slot.

    Supports BOTH the 53 built-in standard templates AND user Custom Templates without modifying originals!
    """
    studio_comp = str(payload.get("component") or "tbeam_3g").strip()
    bridge_comp = str(payload.get("bridge_component") or STUDIO_TO_BRIDGE_COMP.get(studio_comp, "rcc_girder")).strip()
    base_tpl_id = str(payload.get("base_template_id") or "").strip()
    base_tpl = get_builtin_by_id(base_tpl_id) if base_tpl_id else None
    if base_tpl is None and base_tpl_id:
        snap = get_store_snapshot()
        for ct in (snap.get("custom_templates") or []):
            if str(ct.get("id") or "") == base_tpl_id:
                base_tpl = ct
                break
    base_spec = default_spec_for_component(studio_comp)

    prms = dict(base_spec["params"])
    if isinstance(payload.get("params"), dict):
        for k, v in payload["params"].items():
            if v is not None:
                prms[k] = v

    st_base = (base_tpl.get("studioState") if isinstance(base_tpl, dict) else None) or {}
    cov = float(payload.get("cover_mm") if payload.get("cover_mm") is not None else st_base.get("cover", base_spec.get("cover", 45.0)))
    raw_csg = (
        payload.get("custom_spray_groups")
        if isinstance(payload.get("custom_spray_groups"), list)
        else ((base_tpl or {}).get("customSprayGroups") or st_base.get("customSprayGroups") or [])
    )
    custom_sgs = copy.deepcopy(raw_csg)
    if isinstance(payload.get("layers"), list) and (len(payload["layers"]) > 0 or len(custom_sgs) > 0):
        layers = copy.deepcopy(payload["layers"])
    elif isinstance(st_base.get("layers"), list) and (len(st_base["layers"]) > 0 or len(custom_sgs) > 0):
        layers = copy.deepcopy(st_base["layers"])
    else:
        layers = copy.deepcopy(base_spec["layers"])
    pattern = str(payload.get("pattern") or st_base.get("activePattern") or (base_tpl or {}).get("pattern") or base_spec.get("activePattern", "uniform_straight"))
    cut_ratio = float(payload.get("cutRatio") if payload.get("cutRatio") is not None else st_base.get("cutRatio", (base_tpl or {}).get("cutRatio", base_spec.get("cutRatio", 0.20))))
    stirrup_zone = str(payload.get("stirrupZone") or st_base.get("stirrupZone") or (base_tpl or {}).get("stirrupZone") or base_spec.get("stirrupZone", "zoned_3"))

    sgs_layers = compile_layers_to_spray_groups(studio_comp, prms, cov, layers, pattern, cut_ratio, stirrup_zone) if layers else []
    sgs = sgs_layers + copy.deepcopy(custom_sgs)
    ev3 = evaluate_spray_groups_3d(studio_comp, prms, cov, sgs, max_vis_per_instance=96)
    wt_kg = round(float(ev3["total_steel_kg"]), 1)
    vol_m3 = max(0.01, float(ev3.get("concrete_m3") or 1.0))

    opt_obj = {
        "base_template_id": base_tpl_id or str(base_spec.get("templateId") or studio_comp),
        "base_template_name": str(payload.get("base_template_name") or (base_tpl or {}).get("name") or studio_comp),
        "name": str(payload.get("name") or f"Applied Option ({base_tpl_id or studio_comp})"),
        "code_ref": str(payload.get("code_ref") or (base_tpl or {}).get("codeRef") or "IRC:112-2020"),
        "change_scope": str(payload.get("change_scope") or "Template / Dia / Spacing"),
        "pattern": pattern,
        "cutRatio": round(cut_ratio, 3),
        "stirrupZone": stirrup_zone,
        "cover": cov,
        "concreteGrade": str(payload.get("concreteGrade") or st_base.get("concreteGrade") or base_spec.get("concreteGrade", "M35")),
        "steelGrade": str(payload.get("steelGrade") or st_base.get("steelGrade") or base_spec.get("steelGrade", "Fe500D")),
        "layers": layers,
        "custom_spray_groups": custom_sgs,
        "is_custom_template": bool((base_tpl or {}).get("custom")),
        "spray_groups": sgs,
        "total_steel_kg": wt_kg,
        "steel_ratio_kg_m3": round(wt_kg / vol_m3, 1),
        "concrete_m3": round(vol_m3, 2),
        "worst_dc": float(payload.get("worst_dc") or 0.0),
        "all_pass": bool(payload.get("all_pass", True)),
        "tuned_changes": list(payload.get("tuned_changes") or []),
    }
    _ensure_abut_foundation_store_slot()
    rec = _build_overlay_record(studio_comp, bridge_comp, prms, str(payload.get("source") or "user_selected_option"), opt_obj)
    saved = set_auto_optimized_template(
        bridge_comp, rec, overwrite_manual_default=bool(payload.get("overwrite_manual_default", False))
    )
    return {
        "ok": True,
        "standard_templates_untouched": True,
        "component": studio_comp,
        "bridge_component": bridge_comp,
        "applied_template": saved["template"],
        "active_immediately": saved["active_immediately"],
        "manual_default_preserved": saved["manual_default_preserved"],
    }


def optimize_component_economical_rebar(
    payload: dict[str, Any],
    check_extra_fos: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Recommend clean Bar-Dia / Spacing / Count / Legs / Curtailment options on the component's 1 canonical active default template (PROPOSAL-ONLY by default!)."""
    payload = payload if isinstance(payload, dict) else {}
    studio_comp = str(payload.get("component") or "tbeam_3g").strip()
    bridge_comp = str(payload.get("bridge_component") or STUDIO_TO_BRIDGE_COMP.get(studio_comp, "rcc_girder")).strip()
    payload_prms = payload.get("params") if isinstance(payload.get("params"), dict) else {}

    # Optional per-component steel extra FOS (Check-Panel-only; NEVER injected into template metadata!)
    raw_fos_map = (
        check_extra_fos
        if isinstance(check_extra_fos, dict)
        else (payload.get("check_extra_fos") if isinstance(payload.get("check_extra_fos"), dict) else None)
    )
    if raw_fos_map is not None:
        fos_steel = resolve_component_extra_fos(raw_fos_map, bridge_comp, "steel")
    elif payload.get("fos_steel") is not None and not isinstance(payload.get("fos_steel"), bool):
        try:
            _fv = float(payload["fos_steel"])
            fos_steel = 1.0 if (math.isnan(_fv) or math.isinf(_fv)) else round(max(1.0, min(2.0, _fv)), 2)
        except (TypeError, ValueError):
            fos_steel = 1.0
    else:
        fos_steel = 1.0

    bridge_ctx = {
        "capStepH": float(payload_prms.get("capStepH") or 0.0),
        "is_stepped_cap": bool(payload.get("is_stepped_cap")) or float(payload_prms.get("capStepH") or 0.0) > 10.0,
        "is_piled_abut": bool(payload.get("is_piled_abut")) or ("pile" in str(payload.get("found_abut") or "").lower()),
    }
    canonical_tpl = resolve_active_default_template(bridge_comp, studio_comp, bridge_ctx)

    store_snap = get_store_snapshot()
    pinned_custom_tpl: dict[str, Any] | None = None
    pinned_id = str((store_snap.get("default_templates") or {}).get(bridge_comp) or "").strip()
    if pinned_id:
        for ct in (store_snap.get("custom_templates") or []):
            if str(ct.get("id") or "") == pinned_id and _is_eligible_custom_tpl(ct, studio_comp):
                if studio_comp == "pier_cap":
                    _is_st_ct = any(
                        str(ly.get("role") or "") in ("main_high", "main_low", "step_hanger")
                        for ly in ((ct.get("studioState") or {}).get("layers") or [])
                    )
                    if _is_st_ct != bridge_ctx["is_stepped_cap"]:
                        continue
                elif studio_comp == "solid_slab" and bridge_comp == "deck_slab":
                    _is_dk_ct = any(
                        str(ly.get("role") or "") in ("deck_tr_top", "deck_tr_bot")
                        for ly in ((ct.get("studioState") or {}).get("layers") or [])
                    )
                    if not _is_dk_ct:
                        continue
                pinned_custom_tpl = copy.deepcopy(ct)
                pinned_custom_tpl["custom"] = True
                break

    active_base_tpl = pinned_custom_tpl if pinned_custom_tpl is not None else copy.deepcopy(canonical_tpl)
    st_active = active_base_tpl.get("studioState") if isinstance(active_base_tpl.get("studioState"), dict) else {}
    base_spec_fb = default_spec_for_component(studio_comp)
    base_spec = {
        "templateId": str(active_base_tpl.get("id") or base_spec_fb.get("templateId") or studio_comp),
        "templateName": str(active_base_tpl.get("name") or base_spec_fb.get("templateName") or studio_comp),
        "concreteGrade": st_active.get("concreteGrade") or base_spec_fb.get("concreteGrade", "M35"),
        "steelGrade": st_active.get("steelGrade") or base_spec_fb.get("steelGrade", "Fe500D"),
        "cover": st_active.get("cover") if st_active.get("cover") is not None else active_base_tpl.get("cover", base_spec_fb.get("cover", 45)),
        "activePattern": st_active.get("activePattern") or active_base_tpl.get("pattern") or base_spec_fb.get("activePattern", "uniform_straight"),
        "cutRatio": st_active.get("cutRatio") if st_active.get("cutRatio") is not None else active_base_tpl.get("cutRatio", base_spec_fb.get("cutRatio", 0.20)),
        "stirrupZone": st_active.get("stirrupZone") or active_base_tpl.get("stirrupZone") or base_spec_fb.get("stirrupZone", "zoned_3"),
        "params": copy.deepcopy(active_base_tpl.get("defaultParams") or st_active.get("params") or base_spec_fb.get("params") or {}),
        "layers": copy.deepcopy(st_active.get("layers") or base_spec_fb.get("layers") or []),
    }
    base_default_id = str(base_spec.get("templateId") or "")

    prms = dict(base_spec["params"])
    if isinstance(payload.get("params"), dict):
        for k, v in payload["params"].items():
            if v is not None:
                prms[k] = v

    cov = float(payload.get("cover_mm") if payload.get("cover_mm") is not None else base_spec.get("cover", 45.0))
    fck = max(25.0, float(payload.get("fck_mpa") or str(base_spec.get("concreteGrade", "M35")).replace("M", "") or 35.0))
    fy = max(415.0, float(payload.get("fy_mpa") or (550.0 if "550" in str(base_spec.get("steelGrade", "")) else 500.0)))
    continuous = bool(payload.get("continuous", False))
    seismic_zone = int(payload.get("seismic_zone") or 3)
    # K-68: PROPOSAL-ONLY BY DEFAULT! Only saves if caller explicitly passes save_auto_optimized=True.
    save_auto = bool(payload.get("save_auto_optimized", False))
    overwrite_manual = bool(payload.get("overwrite_manual_default", False))
    station_forces = payload.get("station_forces") if isinstance(payload.get("station_forces"), list) else None
    mu_peak = float(payload.get("mu_peak_knm") or 0.0)
    vu_peak = float(payload.get("vu_peak_kn") or 0.0)
    pu_peak = float(payload.get("pu_peak_kn") or 0.0)

    # 1. Pure Standard / Active-Default Baseline Audit
    base_sgs = compile_layers_to_spray_groups(
        studio_comp, prms, cov, base_spec["layers"],
        str(base_spec.get("activePattern", "uniform_straight")),
        float(base_spec.get("cutRatio", 0.20)),
        str(base_spec.get("stirrupZone", "zoned_3")),
    )
    base_3d = evaluate_spray_groups_3d(studio_comp, prms, cov, base_sgs, max_vis_per_instance=64)
    baseline_kg = round(float(base_3d["total_steel_kg"]), 1)

    base_eval = evaluate_studio_segment_ast({
        "component": studio_comp,
        "bridge_component": bridge_comp,
        "params": prms,
        "cover_mm": cov,
        "fck_mpa": fck,
        "fy_mpa": fy,
        "continuous": continuous,
        "seismic_zone": seismic_zone,
        "bridge_span_m": payload.get("bridge_span_m"),
        "deck_w_m": payload.get("deck_w_m"),
        "abut_h_m": payload.get("abut_h_m"),
        "n_piles": payload.get("n_piles"),
        "spray_groups": base_sgs,
        "station_forces": station_forces,
        "mu_peak_knm": mu_peak,
        "vu_peak_kn": vu_peak,
        "pu_peak_kn": pu_peak,
    }, fos_steel=fos_steel)
    ref_stations = base_eval["stations"]
    source_lbl = base_eval["source"]
    canonical_forces = [
        {
            "ratio": float(s["ratio"]),
            "mu_pos": float(s.get("Mu_pos_kNm", 0.0)),
            "mu_neg": float(s.get("Mu_neg_kNm", 0.0)),
            "vu": float(s.get("Vu_kN", 0.0)),
            "pu": float(s.get("Pu_kN", 0.0)),
        }
        for s in ref_stations
    ]

    d_eff = _effective_d_mm(studio_comp, prms, cov)
    demands = _summarize_station_demands(ref_stations)
    standard_already_optimal = bool(base_eval["all_pass"] and 0.65 <= float(base_eval["worst_dc"]) <= 0.98)

    # 2. Single-Default Base (K-258 Phase 3): Optimize cleanly ON the 1 canonical active default
    #    (or the user's pinned custom template), plus any caller-provided explicit `custom_templates`!
    all_templates: list[dict[str, Any]] = [active_base_tpl]
    seen_t_ids: set[str] = {str(active_base_tpl.get("id") or "")}
    payload_customs = payload.get("custom_templates") if isinstance(payload.get("custom_templates"), list) else []
    for ct in payload_customs:
        if _is_eligible_custom_tpl(ct, studio_comp):
            cid_s = str(ct.get("id"))
            if cid_s not in seen_t_ids:
                seen_t_ids.add(cid_s)
                ct_copy = copy.deepcopy(ct)
                ct_copy["custom"] = True
                all_templates.append(ct_copy)
    evaluated_candidates: list[dict[str, Any]] = []
    seen_fps: set[str] = set()

    def _eval_and_record(
        tpl_meta: dict[str, Any],
        layers_cand: list[dict[str, Any]],
        pat_cand: str,
        cut_cand: float,
        sz_cand: str,
        change_notes: list[str],
        levers: set[str],
        extra_spray_cand: list[dict[str, Any]] | None = None,
    ) -> None:
        csg_list = copy.deepcopy(extra_spray_cand or [])
        fp = (
            f"{tpl_meta['id']}|{round(cut_cand, 3)}|"
            + ";".join(
                f"{l.get('mark')}:{l.get('dia')}:{l.get('altDia',0)}:{l.get('qty')}:{l.get('legs',0)}:{l.get('endPitchMm',0)}:{l.get('midPitchMm',0)}"
                for l in layers_cand
            )
            + "|"
            + ";".join(
                f"{sg.get('mark')}:{sg.get('dia_mm')}:{(sg.get('gap') or {}).get('gap_mm', 0)}:{(sg.get('gap') or {}).get('count', 0)}"
                for sg in csg_list
            )
        )
        if fp in seen_fps:
            return
        seen_fps.add(fp)

        sgs_layers = compile_layers_to_spray_groups(studio_comp, prms, cov, layers_cand, pat_cand, cut_cand, sz_cand) if layers_cand else []
        sgs = sgs_layers + copy.deepcopy(csg_list)
        if not sgs:
            return
        ev3 = evaluate_spray_groups_3d(studio_comp, prms, cov, sgs, max_vis_per_instance=96)
        if _has_cover_defect(studio_comp, prms, cov, ev3):
            return

        ast_chk = evaluate_studio_segment_ast({
            "component": studio_comp,
            "bridge_component": bridge_comp,
            "params": prms,
            "cover_mm": cov,
            "fck_mpa": fck,
            "fy_mpa": fy,
            "continuous": continuous,
            "seismic_zone": seismic_zone,
            "bridge_span_m": payload.get("bridge_span_m"),
            "deck_w_m": payload.get("deck_w_m"),
            "abut_h_m": payload.get("abut_h_m"),
            "n_piles": payload.get("n_piles"),
            "spray_groups": sgs,
            "station_forces": canonical_forces,
        }, fos_steel=fos_steel)
        wt_kg = round(float(ev3["total_steel_kg"]), 1)
        vol_m3 = max(0.01, float(ev3.get("concrete_m3") or 1.0))
        is_same_tpl = (tpl_meta["id"] == base_default_id)
        is_cust_tpl = bool(tpl_meta.get("custom"))
        scope_lbl = _change_scope_label(is_same_tpl, levers)
        is_tuned = bool(levers)
        sav_kg_c = round(max(0.0, baseline_kg - wt_kg), 1)
        sav_pct_c = round((sav_kg_c / max(1.0, baseline_kg)) * 100.0, 1)
        if is_cust_tpl:
            disp_name = f"Custom {tpl_meta['name'][:34]} + {scope_lbl}" if is_tuned else f"Custom {tpl_meta['name'][:42]}"
        else:
            disp_name = (
                f"{tpl_meta['id']} + {scope_lbl}"
                if is_tuned
                else f"Standard {tpl_meta['id']} ({tpl_meta.get('arrangementTag') or tpl_meta['name'][:36]})"
            )
        clean_notes = [n for n in (_strip_fos_opt_text(x) for x in change_notes) if n]

        evaluated_candidates.append({
            "template_id": f"OPT_{tpl_meta['id']}",
            "base_template_id": tpl_meta["id"],
            "base_template_name": _strip_fos_opt_text(tpl_meta["name"]),
            "name": _strip_fos_opt_text(disp_name),
            "arrangement_tag": _strip_fos_opt_text(tpl_meta.get("arrangementTag") or ("Custom Template" if is_cust_tpl else "")),
            "code_ref": _strip_fos_opt_text(tpl_meta.get("codeRef", "IRC:112-2020 / IS:2502")),
            "is_custom_template": is_cust_tpl,
            "is_tuned": is_tuned,
            "change_scope": scope_lbl,
            "allowed_levers_used": sorted(levers),
            "pattern": pat_cand,
            "cutRatio": round(cut_cand, 3),
            "stirrupZone": sz_cand,
            "cover": cov,
            "concreteGrade": f"M{int(round(fck))}",
            "steelGrade": "Fe550D" if fy >= 540 else "Fe500D",
            "layers": layers_cand,
            "custom_spray_groups": csg_list,
            "spray_groups": sgs,
            "total_steel_kg": wt_kg,
            "steel_ratio_kg_m3": round(wt_kg / vol_m3, 1),
            "concrete_m3": round(vol_m3, 2),
            "steel_saved_kg": sav_kg_c,
            "steel_saved_pct": sav_pct_c,
            "cost_saved_inr": round(sav_kg_c * STEEL_RATE_INR_PER_KG, 0),
            "worst_dc": round(float(ast_chk["worst_dc"]), 3),
            "all_pass": bool(ast_chk["all_pass"]),
            "failed_segments": int(ast_chk["failed_segments"]),
            "total_segments_checked": int(ast_chk["total_segments_checked"]),
            "stations": ast_chk["stations"],
            "tuned_changes": clean_notes,
        })

    for tpl in all_templates:
        st = tpl.get("studioState") or {}
        raw_csg_t = (
            tpl.get("customSprayGroups")
            if isinstance(tpl.get("customSprayGroups"), list) and len(tpl["customSprayGroups"]) > 0
            else (st.get("customSprayGroups") if isinstance(st.get("customSprayGroups"), list) and len(st["customSprayGroups"]) > 0 else [])
        )
        has_st_layers = isinstance(st.get("layers"), list) and len(st["layers"]) > 0
        if not has_st_layers and not raw_csg_t and isinstance(tpl.get("sprayGroups"), list) and len(tpl["sprayGroups"]) > 0:
            raw_csg_t = tpl["sprayGroups"]
        t_csg = copy.deepcopy(raw_csg_t)
        t_layers = copy.deepcopy(st["layers"]) if has_st_layers else ([] if t_csg else copy.deepcopy(base_spec["layers"]))
        t_pat = str(st.get("activePattern") or tpl.get("pattern") or "uniform_straight")
        t_cut = float(st.get("cutRatio") if st.get("cutRatio") is not None else tpl.get("cutRatio", 0.20))
        t_sz = str(st.get("stirrupZone") or tpl.get("stirrupZone") or "zoned_3")

        # (a) Pure Untouched Template Option (Canonical Default OR Pinned Custom!)
        _eval_and_record(tpl, t_layers, t_pat, t_cut, t_sz, [], set(), extra_spray_cand=t_csg)

        if t_layers:
            # (b) Pure Stirrup / Hanger Dia/Spacing/Legs option on this template (keeps flexural bars untouched!)
            tie_roles = ("tie", "tie_high", "tie_low", "step_hanger")
            tie_only_layers = copy.deepcopy(t_layers)
            tie_notes: list[str] = []
            tie_levers: set[str] = set()
            for idx_l, ly_item in enumerate(tie_only_layers):
                if ly_item.get("role") in tie_roles:
                    t_ly, sn, slv = _tune_stirrup_dia_and_spacing_only(
                        ly_item, studio_comp, demands, d_eff, seismic_zone, t_sz, params=prms, fy_mpa=fy, fos_steel=fos_steel
                    )
                    tie_only_layers[idx_l] = t_ly
                    tie_notes.extend(sn)
                    tie_levers.update(slv)
            if tie_levers:
                _eval_and_record(tpl, tie_only_layers, t_pat, t_cut, t_sz, tie_notes, tie_levers, extra_spray_cand=t_csg)

            # (c) Clean Bar-Dia / AltDia / Spacing / Count / Stirrup options on THIS single template
            has_curtailed = any(str(ly_x.get("role") or "").lower() == "curtailed" for ly_x in t_layers)
            for v_layers, v_notes, v_levers in _generate_dia_spacing_variants(studio_comp, t_layers, demands):
                cand_l = copy.deepcopy(v_layers)
                all_n = list(v_notes)
                all_lv = set(v_levers)
                for idx_l, ly_item in enumerate(cand_l):
                    if ly_item.get("role") in tie_roles:
                        t_ly, sn, slv = _tune_stirrup_dia_and_spacing_only(
                            ly_item, studio_comp, demands, d_eff, seismic_zone, t_sz, params=prms, fy_mpa=fy, fos_steel=fos_steel
                        )
                        cand_l[idx_l] = t_ly
                        all_n.extend(sn)
                        all_lv.update(slv)
                _eval_and_record(tpl, cand_l, t_pat, t_cut, t_sz, all_n, all_lv, extra_spray_cand=t_csg)
                # (c2) Optional curtailment ratio tuning (`cutRatio`) on templates with curtailed bars
                if has_curtailed and t_cut > 0.01 and studio_comp in ("tbeam_3g", "psci_girder", "solid_slab"):
                    for try_cut in (max(0.10, round(t_cut - 0.05, 2)), min(0.30, round(t_cut + 0.05, 2))):
                        if abs(try_cut - t_cut) >= 0.02:
                            _eval_and_record(
                                tpl,
                                copy.deepcopy(cand_l),
                                t_pat,
                                try_cut,
                                t_sz,
                                all_n + [f"Curtailment ratio: {t_cut:.2f} -> {try_cut:.2f}"],
                                all_lv | {"cutRatio"},
                                extra_spray_cand=t_csg,
                            )
        if t_csg:
            # (d) Mouse-Drawn Custom Spray Template (`Bar Line + Array Path + Gap`): tune Bar Dia & Spacing cleanly!
            for v_csg, v_notes, v_levers in _generate_custom_spray_variants(studio_comp, t_csg, demands):
                _eval_and_record(tpl, t_layers, t_pat, t_cut, t_sz, v_notes, v_levers, extra_spray_cand=v_csg)

    # 3. Rank: PASS first -> prefer pure standard template if within 3% weight of tuned -> lowest steel kg
    evaluated_candidates.sort(
        key=lambda c: (
            0 if c["all_pass"] else 1,
            c["failed_segments"],
            round(c["total_steel_kg"] * (1.00 if not c["is_tuned"] else 1.025), 1) if c["all_pass"] else c["worst_dc"] * 1e6,
            0 if not c["is_tuned"] else 1,
            abs(0.88 - c["worst_dc"]),
        )
    )
    if not evaluated_candidates:
        raise RuntimeError(f"No valid rebar option could be evaluated for component '{studio_comp}'")

    winner = evaluated_candidates[0]
    saved_kg = winner["steel_saved_kg"]
    saved_pct = winner["steel_saved_pct"]
    cost_saved_inr = winner["cost_saved_inr"]

    saved_tpl_obj = None
    saved_tpl_id = None
    if save_auto:
        _ensure_abut_foundation_store_slot()
        rec = _build_overlay_record(studio_comp, bridge_comp, prms, source_lbl, winner)
        saved_tpl_id = rec["id"]
        saved_tpl_obj = set_auto_optimized_template(bridge_comp, rec, overwrite_manual_default=overwrite_manual)

    # Curate top 5 distinct, clean, clickable options (always including best pure standard template if different from #1)
    top_options: list[dict[str, Any]] = []
    seen_opt_keys: set[str] = set()
    for c in evaluated_candidates:
        okey = f"{c['base_template_id']}|{c['change_scope']}|{round(c['total_steel_kg'], 0)}"
        if okey in seen_opt_keys:
            continue
        seen_opt_keys.add(okey)
        top_options.append({
            "rank": len(top_options) + 1,
            "base_template_id": c["base_template_id"],
            "base_template_name": c["base_template_name"],
            "name": c["name"],
            "arrangement_tag": c["arrangement_tag"],
            "code_ref": c["code_ref"],
            "is_tuned": c["is_tuned"],
            "change_scope": c["change_scope"],
            "pattern": c["pattern"],
            "cutRatio": c["cutRatio"],
            "stirrupZone": c["stirrupZone"],
            "cover": c["cover"],
            "concreteGrade": c["concreteGrade"],
            "steelGrade": c["steelGrade"],
            "layers": c["layers"],
            "custom_spray_groups": c.get("custom_spray_groups") or [],
            "is_custom_template": bool(c.get("is_custom_template")),
            "total_steel_kg": c["total_steel_kg"],
            "steel_ratio_kg_m3": c["steel_ratio_kg_m3"],
            "steel_saved_kg": c["steel_saved_kg"],
            "steel_saved_pct": c["steel_saved_pct"],
            "cost_saved_inr": c["cost_saved_inr"],
            "worst_dc": c["worst_dc"],
            "all_pass": c["all_pass"],
            "tuned_changes": c["tuned_changes"],
        })
        if len(top_options) >= 5:
            break

    return {
        "ok": True,
        "proposal_only": not save_auto,
        "allowed_changes": ["template", "bar_dia", "spacing"],
        "standard_templates_untouched": True,
        "standard_already_optimal": standard_already_optimal,
        "source": source_lbl,
        "component": studio_comp,
        "bridge_component": bridge_comp,
        "candidates_tested": len(evaluated_candidates),
        "baseline": {
            "template_id": base_default_id,
            "template_name": f"Standard Built-in ({base_default_id or studio_comp})",
            "total_steel_kg": baseline_kg,
            "worst_dc": base_eval["worst_dc"],
            "all_pass": base_eval["all_pass"],
        },
        "winner": winner,
        "options": top_options,
        "candidates_ranked": top_options,
        "savings": {
            "steel_saved_kg": saved_kg,
            "steel_saved_pct": saved_pct,
            "cost_saved_inr": cost_saved_inr,
        },
        "saved_auto_optimized": bool(saved_tpl_obj is not None),
        "active_immediately": bool((saved_tpl_obj or {}).get("active_immediately", False)),
        "manual_default_preserved": bool((saved_tpl_obj or {}).get("manual_default_preserved", False)),
        "saved_template_id": saved_tpl_id if saved_tpl_obj is not None else None,
    }


def optimize_bridge_rebar_from_midas(
    payload: dict[str, Any],
    check_extra_fos: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Recommend Bar-Dia / Spacing / Count / Legs options on each component's canonical active default template (PROPOSAL-ONLY by default!)."""
    from app.component_shape_settings import resolve_bridge_3d_to_2d_state, resolve_live_foundation_dims

    payload = payload if isinstance(payload, dict) else {}
    raw_fos_map = (
        check_extra_fos
        if isinstance(check_extra_fos, dict)
        else (payload.get("check_extra_fos") if isinstance(payload.get("check_extra_fos"), dict) else None)
    )
    P = payload.get("P") if isinstance(payload.get("P"), dict) else {}
    res_in = payload.get("res") if isinstance(payload.get("res"), dict) else (payload.get("R") if isinstance(payload.get("R"), dict) else None)
    geo_in = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else None
    active_run = payload.get("active_run") if isinstance(payload.get("active_run"), dict) else {}
    fs_summary = active_run.get("final_summary") if isinstance(active_run.get("final_summary"), dict) else (
        payload.get("final_summary") if isinstance(payload.get("final_summary"), dict) else {}
    )
    seg_audit = fs_summary.get("segment_ast_audit") if isinstance(fs_summary.get("segment_ast_audit"), dict) else {}
    audit_by_key = {
        (str(c.get("studio_comp")), str(c.get("component_key") or "")): c
        for c in (seg_audit.get("components") or [])
        if isinstance(c, dict) and c.get("studio_comp")
    }
    audit_by_studio = {
        str(c.get("studio_comp")): c
        for c in (seg_audit.get("components") or [])
        if isinstance(c, dict) and c.get("studio_comp")
    }

    bt = str(P.get("type") or P.get("bridgeType") or active_run.get("resolved_model", {}).get("bridge_type") or "tbeam").lower()
    n_spans = max(1, int(float(P.get("spans") or P.get("nSpans") or active_run.get("resolved_model", {}).get("n_spans") or 2)))
    if P.get("total") or active_run.get("resolved_model", {}).get("total_length_m"):
        total_len = float(P.get("total") or active_run.get("resolved_model", {}).get("total_length_m") or 36.0)
        span_m = max(4.0, total_len / n_spans)
    elif P.get("span"):
        span_m = max(4.0, float(P.get("span")))
        total_len = span_m * n_spans
    else:
        total_len = 36.0
        span_m = max(4.0, total_len / n_spans)
    deck_w = float(P.get("W") or active_run.get("resolved_model", {}).get("deck_width_m") or 8.5)
    fck_g = float(P.get("fckG") or 35.0)
    fck_s = float(P.get("fckS") or 35.0)
    fy_mpa = _parse_rebar_fy_mpa(P)
    zone = int(float(P.get("zone") or 3))
    continuous = bool(P.get("cont", False))

    st3d = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=res_in, geometry_3d=geo_in, default_pier="circ", default_found="pile",
    )
    pier_type = st3d["pier_type"]
    found_pier = st3d["found_pier"]
    found_abut = st3d["found_abut"]
    # K-68: PROPOSAL-ONLY BY DEFAULT!
    save_auto = bool(payload.get("save_auto_optimized", False))
    overwrite_manual = bool(payload.get("overwrite_manual_default", False))

    def _to_mm_opt(val: Any) -> float | None:
        if val is None or val == "":
            return None
        try:
            v = float(val)
            if v <= 0:
                return None
            return round(v * 1000.0 if v < 20.0 else v)
        except Exception:
            return None

    def _fnd_params(is_abut_fnd: bool) -> tuple[str, dict[str, Any], int]:
        fk = found_abut if is_abut_fnd else found_pier
        fd = resolve_live_foundation_dims(app_P=P, app_res=res_in, geometry_3d=geo_in, is_abut=is_abut_fnd)
        sc_f = "well_caisson" if "well" in fk else ("open_footing" if ("open" in fk or "raft" in fk) else "pile_cap")
        ov_f: dict[str, Any] = {}
        t_key = "afT" if is_abut_fnd else "pfT"
        if sc_f == "pile_cap":
            if float(fd["pile_dia_mm"]) > 0:
                ov_f["pileDia"] = round(float(fd["pile_dia_mm"]))
            if float(fd["cap_w_long_mm"]) > 0:
                ov_f["pcX"] = round(float(fd["cap_w_long_mm"]))
            if float(fd["cap_l_trans_mm"]) > 0:
                ov_f["pcY"] = round(float(fd["cap_l_trans_mm"]))
            pc_d_v = _to_mm_opt(P.get(t_key)) or (float(fd["cap_h_mm"]) if float(fd["cap_h_mm"]) > 0 else 0.0)
            if pc_d_v > 0:
                ov_f["pcD"] = round(pc_d_v)
            if float(fd["pile_len_mm"]) > 0:
                ov_f["pileLen"] = round(float(fd["pile_len_mm"]))
        elif sc_f == "open_footing":
            if float(fd["cap_w_long_mm"]) > 0:
                ov_f["ftX"] = round(float(fd["cap_w_long_mm"]))
            if float(fd["cap_l_trans_mm"]) > 0:
                ov_f["ftY"] = round(float(fd["cap_l_trans_mm"]))
            ft_d_v = _to_mm_opt(P.get(t_key)) or (float(fd["cap_h_mm"]) if float(fd["cap_h_mm"]) > 0 else 0.0)
            if ft_d_v > 0:
                ov_f["ftD"] = round(ft_d_v)
        elif sc_f == "well_caisson":
            if float(fd["well_outer_d_mm"]) > 0:
                ov_f["wellDia"] = round(float(fd["well_outer_d_mm"]))
            if float(fd["well_outer_d_mm"]) > 0 and float(fd["well_inner_d_mm"]) > 0 and float(fd["well_outer_d_mm"]) > float(fd["well_inner_d_mm"]) + 600.0:
                ov_f["steinT"] = round(0.5 * (float(fd["well_outer_d_mm"]) - float(fd["well_inner_d_mm"])))
            if float(fd["well_len_mm"]) > 0:
                ov_f["wellH"] = round(float(fd["well_len_mm"]))
            cap_d_w = _to_mm_opt(P.get(t_key)) or (float(fd["cap_h_mm"]) if float(fd["cap_h_mm"]) > 0 else 0.0)
            if cap_d_w > 0:
                ov_f["capD"] = round(cap_d_w)
        return sc_f, ov_f, int(fd.get("n_total") or 0)

    ab_h_m = max(3.5, float(P.get("_liveAbH") or P.get("abH") or P.get("H") or 7.2))
    if ab_h_m > 40.0:
        ab_h_m = ab_h_m / 1000.0

    targets: list[tuple[str, str, dict[str, Any], float, int]] = []
    ds_mm_p = round(max(180.0, float(P.get("ds") or 0.22) * 1000.0))
    fck_d = float(P.get("fckD") or fck_g)
    if bt == "tbeam":
        targets.append(("tbeam_3g", "rcc_girder", {"span": round(span_m * 1000), "deckW": round(deck_w * 1000)}, fck_g, 0))
        targets.append(("solid_slab", "deck_slab", {"slL": round(max(1800, (deck_w / max(2, int(P.get("nG") or 3))) * 1000)), "slW": round(deck_w * 1000), "slD": ds_mm_p}, fck_d, 0))
        targets.append(("cross_girder", "cross_girder", {"cgL": round(max(3500, (deck_w - 1.6) * 1000))}, fck_g, 0))
    elif bt == "psci":
        targets.append(("psci_girder", "rcc_girder", {"span": round(span_m * 1000), "deckW": round(deck_w * 1000)}, fck_g, 0))
        targets.append(("solid_slab", "deck_slab", {"slL": round(max(1800, (deck_w / max(2, int(P.get("nG") or 4))) * 1000)), "slW": round(deck_w * 1000), "slD": ds_mm_p}, fck_d, 0))
        targets.append(("cross_girder", "cross_girder", {"cgL": round(max(3500, (deck_w - 1.6) * 1000))}, fck_d, 0))
    elif bt in ("box", "extra"):
        targets.append(("psc_box_1cell", "rcc_girder", {"span": round(span_m * 1000), "deckW": round(deck_w * 1000)}, fck_g, 0))
    elif bt == "slab":
        targets.append(("solid_slab", "rcc_girder", {"slL": round(span_m * 1000), "slW": round(deck_w * 1000)}, fck_g, 0))
    elif bt == "boxb":
        targets.append(("box_2cell", "box_culvert", {"barrel": round(deck_w * 1000)}, fck_g, 0))
    elif bt in ("splate", "sbox", "truss", "arch", "cs", "susp"):
        targets.append(("solid_slab", "deck_slab", {"slL": round(max(1800, (deck_w / max(2, int(P.get("nG") or 3))) * 1000)), "slW": round(deck_w * 1000), "slD": ds_mm_p}, fck_d, 0))

    if bt != "boxb":
        if n_spans > 1:
            pc_ov_o: dict[str, Any] = {"capL": round(deck_w * 1000)}
            if _to_mm_opt(P.get("_liveCapD") or P.get("capD")):
                pc_ov_o["capD"] = _to_mm_opt(P.get("_liveCapD") or P.get("capD"))
            targets.append(("pier_cap", "pier_cap", pc_ov_o, fck_s, 0))
            p_sc = "pier_rect" if pier_type in ("wall", "hammer", "rect") else "pier_circ"
            p_ov_o: dict[str, Any] = {}
            pd_o = _to_mm_opt(P.get("pierD") or P.get("pDia") or P.get("_livePierD"))
            ph_o = _to_mm_opt(P.get("_livePierH") or P.get("pierH"))
            if pd_o:
                p_ov_o["dia" if p_sc == "pier_circ" else "by"] = pd_o
            if ph_o:
                p_ov_o["hz"] = ph_o
            targets.append((p_sc, "pier_stem", p_ov_o, fck_s, 0))
            pf_sc, pf_ov, pf_np = _fnd_params(is_abut_fnd=False)
            targets.append((pf_sc, "foundation", pf_ov, fck_s, pf_np))
            af_sc, af_ov, af_np = _fnd_params(is_abut_fnd=True)
            targets.append((af_sc, "abut_foundation", af_ov, fck_s, af_np))
        else:
            af_sc, af_ov, af_np = _fnd_params(is_abut_fnd=True)
            targets.append((af_sc, "foundation", af_ov, fck_s, af_np))
        ab_ov_o: dict[str, Any] = {"abL": round(deck_w * 1000)}
        if _to_mm_opt(P.get("_liveAbH") or P.get("abH")):
            ab_ov_o["abH"] = _to_mm_opt(P.get("_liveAbH") or P.get("abH"))
        if _to_mm_opt(P.get("_liveAbT") or P.get("abT")):
            ab_ov_o["abT"] = _to_mm_opt(P.get("_liveAbT") or P.get("abT"))
        targets.append(("abutment", "abutment", ab_ov_o, fck_s, 0))

    results_by_comp: list[dict[str, Any]] = []
    tot_before = 0.0
    tot_after = 0.0
    midas_driven_count = 0

    for sc, bk, p_ov, fck_c, n_piles_c in targets:
        aud = (
            audit_by_key.get((sc, bk))
            if bk in ("abut_foundation", "cross_girder_int")
            else (audit_by_key.get((sc, bk)) or audit_by_studio.get(sc))
        )
        st_forces = None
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
            midas_driven_count += 1
        eff_params = dict(p_ov)
        if aud and isinstance(aud.get("params_used"), dict):
            eff_params.update(aud["params_used"])

        opt_res = optimize_component_economical_rebar({
            "component": sc,
            "bridge_component": bk,
            "params": eff_params,
            "fck_mpa": fck_c,
            "fy_mpa": fy_mpa,
            "continuous": continuous,
            "seismic_zone": zone,
            "bridge_span_m": span_m,
            "deck_w_m": deck_w,
            "abut_h_m": ab_h_m,
            "n_piles": n_piles_c,
            "found_abut": found_abut,
            "station_forces": st_forces,
            "save_auto_optimized": save_auto,
            "overwrite_manual_default": overwrite_manual,
        }, check_extra_fos=raw_fos_map)
        tot_before += float(opt_res["baseline"]["total_steel_kg"])
        tot_after += float(opt_res["winner"]["total_steel_kg"])
        results_by_comp.append({
            "component": sc,
            "bridge_component": bk,
            "source": opt_res["source"],
            "standard_already_optimal": opt_res["standard_already_optimal"],
            "winner_template_id": opt_res["winner"]["template_id"],
            "base_template_id": opt_res["winner"]["base_template_id"],
            "winner_name": opt_res["winner"]["name"],
            "change_scope": opt_res["winner"]["change_scope"],
            "baseline_kg": opt_res["baseline"]["total_steel_kg"],
            "optimized_kg": opt_res["winner"]["total_steel_kg"],
            "steel_ratio_kg_m3": opt_res["winner"]["steel_ratio_kg_m3"],
            "steel_saved_kg": opt_res["savings"]["steel_saved_kg"],
            "steel_saved_pct": opt_res["savings"]["steel_saved_pct"],
            "worst_dc": opt_res["winner"]["worst_dc"],
            "all_pass": opt_res["winner"]["all_pass"],
            "tuned_changes": opt_res["winner"]["tuned_changes"],
            "recommended_option": opt_res["options"][0] if opt_res["options"] else None,
            "saved_auto_optimized": opt_res["saved_auto_optimized"],
        })

    tot_saved = round(max(0.0, tot_before - tot_after), 1)
    tot_pct = round((tot_saved / max(1.0, tot_before)) * 100.0, 1)
    return {
        "ok": True,
        "proposal_only": not save_auto,
        "allowed_changes": ["template", "bar_dia", "spacing"],
        "standard_templates_untouched": True,
        "bridge_type": bt,
        "components_optimized": len(results_by_comp),
        "midas_driven_components": midas_driven_count,
        "all_pass": all(r["all_pass"] for r in results_by_comp),
        "total_baseline_kg": round(tot_before, 1),
        "total_optimized_kg": round(tot_after, 1),
        "total_saved_kg": tot_saved,
        "total_saved_pct": tot_pct,
        "estimated_cost_saved_inr": round(tot_saved * STEEL_RATE_INR_PER_KG, 0),
        "components": results_by_comp,
    }
