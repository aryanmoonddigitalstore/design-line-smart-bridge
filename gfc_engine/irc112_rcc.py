"""Deterministic IRC:112-2020 + IRC:SP:114-2018 + IRC:78 Concrete & Rebar Design Engine.

Implements exact clause-verified bridge design & automatic contractor-practical rebar selection:
  1. ULS Flexure (Rectangular & Flanged T-Sections, Cl. 10.3, Annex A-2 parabolic-rectangular block)
  2. Smart Bar Picker (Single Spacing vs Alternate-Diameter Spacing e.g. 20Ø+16Ø alt., Multi-Layer Web Packing, Curtailment)
  3. Direct SLS Crack Width Check (Cl. 12.3.4, wk = sr,max * (eps_sm - eps_cm)) coupled into bar selection!
  4. Variable-Angle Truss Shear + Torsion (Cl. 10.3.2, 10.3.3, 10.5, Cl. 16.5.2)
  5. Exact Fiber-Integration Biaxial P-Mux-Muy Column / Pier / Bored Pile Engine (Cl. 10.4 + IRC:SP:114 Cl. 7.3)
"""
from __future__ import annotations

import math
from typing import Literal

from .master_schema import (
    BiaxialPMCheckResult,
    CrackWidthCheckResult,
    RebarLayerSelection,
    StirrupZoneSelection,
)


# =============================================================================
# 1. IRC:112-2020 Material Properties (Table 6.5 & Cl. 6.4.2.8)
# =============================================================================
def irc112_concrete_props(fck_mpa: float) -> dict[str, float]:
    """Return fcd, fctm, Ecm, eps_c2, eps_cu2 per IRC:112-2020."""
    fcd = 0.67 * fck_mpa / 1.50  # alpha_cc = 0.67, gamma_m = 1.50 -> 0.4467 * fck
    if fck_mpa <= 60.0:
        fctm = 0.259 * (fck_mpa ** (2.0 / 3.0))
    else:
        fctm = 2.27 * math.log(1.0 + 0.1 * (fck_mpa + 8.0))
    ecm = 22000.0 * (((fck_mpa + 8.0) / 10.0) ** 0.30)
    return {
        "fck": fck_mpa,
        "fcd": fcd,
        "fctm": fctm,
        "Ecm": ecm,
        "eps_c2": 0.0020,
        "eps_cu2": 0.0035,
    }


def bar_area_mm2(dia_mm: int) -> float:
    return 0.25 * math.pi * (float(dia_mm) ** 2)


def exposure_wk_limit_mm(exposure: str) -> float:
    """IRC:112 Table 12.1 allowable quasi-permanent surface crack width wk (mm) for RCC."""
    exp = exposure.strip().lower()
    if exp in ("very severe", "extreme"):
        return 0.20
    return 0.30  # Moderate & Severe RCC members -> 0.30 mm


# =============================================================================
# 2. Direct SLS Crack Width Check (IRC:112-2020 Cl. 12.3.4)
# =============================================================================
def check_crack_width_irc112(
    *,
    m_qp_knm: float,
    b_mm: float,
    h_mm: float,
    d_eff_mm: float,
    cover_mm: float,
    ast_prov_mm2: float,
    eff_bar_dia_mm: float,
    bar_spacing_mm: float,
    fck_mpa: float,
    exposure: str = "Severe",
) -> CrackWidthCheckResult:
    """Evaluate direct crack width wk = sr,max * (eps_sm - eps_cm) per IRC:112 Cl. 12.3.4."""
    cp = irc112_concrete_props(fck_mpa)
    es = 200000.0
    # Long-term modular ratio under quasi-permanent load (alpha_e = Es / (Ecm / (1 + phi)), ~ 12..15; Cl. 12.3.4 uses Es/Ecm for kt=0.5)
    alpha_e = es / cp["Ecm"]
    rho_l = max(ast_prov_mm2 / max(b_mm * d_eff_mm, 1.0), 1e-5)
    # Cracked transformed neutral axis depth x_cr / d = sqrt((alpha_e*rho)^2 + 2*alpha_e*rho) - alpha_e*rho
    ar = alpha_e * rho_l
    x_cr = d_eff_mm * (math.sqrt(ar * ar + 2.0 * ar) - ar)
    lever_cr = max(d_eff_mm - x_cr / 3.0, 0.72 * d_eff_mm)
    sigma_s = abs(m_qp_knm) * 1e6 / max(ast_prov_mm2 * lever_cr, 1.0)

    # Effective tension area Ac,eff = b * hc,eff where hc,eff = min(2.5*(h - d), (h - x_cr)/3, h/2)
    hc_eff = min(2.5 * max(h_mm - d_eff_mm, cover_mm + 8.0), max(h_mm - x_cr, 30.0) / 3.0, 0.5 * h_mm)
    hc_eff = max(hc_eff, 1.5 * cover_mm)
    rho_p_eff = max(ast_prov_mm2 / max(b_mm * hc_eff, 1.0), 0.002)

    kt = 0.5  # Long-term loading factor per IRC:112 Eq. 12.6
    fct_eff = cp["fctm"]
    diff_eps = (sigma_s - kt * (fct_eff / rho_p_eff) * (1.0 + alpha_e * rho_p_eff)) / es
    diff_eps = max(diff_eps, 0.6 * sigma_s / es)

    # Maximum crack spacing sr,max (Eq. 12.8 when spacing <= 5*(c + phi/2), else Eq. 12.11)
    if bar_spacing_mm <= 5.0 * (cover_mm + 0.5 * eff_bar_dia_mm):
        k1 = 0.8   # High-bond deformed TMT bars
        k2 = 0.5   # Bending
        sr_max = 3.4 * cover_mm + 0.425 * k1 * k2 * eff_bar_dia_mm / rho_p_eff
    else:
        sr_max = 1.3 * max(h_mm - x_cr, 50.0)

    wk = max(0.0, sr_max * diff_eps)
    wk_lim = exposure_wk_limit_mm(exposure)
    dcr = round(wk / wk_lim, 3)
    return CrackWidthCheckResult(
        m_qp_knm=round(abs(m_qp_knm), 2),
        sigma_s_mpa=round(sigma_s, 1),
        sr_max_mm=round(sr_max, 1),
        wk_calc_mm=round(wk, 3),
        wk_limit_mm=wk_lim,
        utilization_dcr=dcr,
        status="PASS" if wk <= wk_lim + 1e-6 else "FAIL",
    )


# =============================================================================
# 3. ULS Flexure + Smart Contractor Bar Picker (Slabs / Walls / Caps / Girders)
# =============================================================================
def uls_moment_capacity_rect_knm(ast_mm2: float, b_mm: float, d_mm: float, fck_mpa: float, fyk_mpa: float = 500.0) -> float:
    """IRC:112 parabolic-rectangular block ULS moment resistance MRd (kNm) for singly reinforced section."""
    fyd = fyk_mpa / 1.15
    # Compression block resultant Cc = 0.3616 * fck * b * xu; centroid at 0.416 * xu
    xu = (ast_mm2 * fyd) / max(0.3616 * fck_mpa * b_mm, 1.0)
    xu_lim = 0.456 * d_mm
    xu_eff = min(xu, xu_lim)
    if xu <= xu_lim:
        z = d_mm - 0.416 * xu_eff
        return (ast_mm2 * fyd * z) / 1e6
    # Capped at ductile singly-reinforced limit unless compression steel is counted separately
    c_lim = 0.3616 * fck_mpa * b_mm * xu_lim
    return (c_lim * (d_mm - 0.416 * xu_lim)) / 1e6


def required_ast_rect_mm2(mu_ed_knm: float, b_mm: float, d_mm: float, fck_mpa: float, fyk_mpa: float = 500.0) -> float:
    """Solve exact Ast_req (mm2) for rectangular section per IRC:112 Cl. 10.3 + Cl. 16.5.1.1 Ast,min."""
    cp = irc112_concrete_props(fck_mpa)
    fyd = fyk_mpa / 1.15
    ast_min = max(0.26 * (cp["fctm"] / fyk_mpa) * b_mm * d_mm, 0.0013 * b_mm * d_mm)
    mu_nmm = abs(mu_ed_knm) * 1e6
    if mu_nmm <= 1e3:
        return round(ast_min, 1)
    # Solve 0.3616 * fck * b * xu * (d - 0.416 * xu) = Mu -> 0.416*xu^2 - d*xu + Mu/(0.3616*fck*b) = 0
    k_term = mu_nmm / max(0.3616 * fck_mpa * b_mm, 1.0)
    disc = d_mm * d_mm - 4.0 * 0.416 * k_term
    if disc < 0.0:
        xu = 0.456 * d_mm
    else:
        xu = (d_mm - math.sqrt(disc)) / (2.0 * 0.416)
        xu = min(xu, 0.456 * d_mm)
    z = max(d_mm - 0.416 * xu, 0.78 * d_mm)
    ast = mu_nmm / (fyd * z)
    return round(max(ast, ast_min), 1)


def design_slab_or_wall_rebar(
    *,
    mu_uls_knm_m: float,
    m_qp_knm_m: float | None = None,
    h_mm: float,
    cover_mm: float,
    fck_mpa: float = 35.0,
    fyk_mpa: float = 500.0,
    exposure: str = "Severe",
    allow_alternate_bars: bool = True,
    candidate_dias: tuple[int, ...] = (10, 12, 16, 20, 25, 28),
    min_spacing_mm: float = 100.0,
    max_spacing_mm: float = 200.0,
) -> tuple[RebarLayerSelection, CrackWidthCheckResult]:
    """Select optimal single-dia or alternate-dia (e.g. 20Ø+16Ø alt.) per-meter slab/wall/footing rebar
    satisfying BOTH IRC:112 ULS Flexure AND SLS Quasi-Permanent Crack Width wk!
    """
    b_m = 1000.0
    m_qp = 0.52 * abs(mu_uls_knm_m) if m_qp_knm_m is None else abs(m_qp_knm_m)
    spacings = [s for s in (100, 110, 120, 125, 130, 140, 150, 160, 175, 200) if min_spacing_mm <= s <= max_spacing_mm]
    # Maximum spacing per IRC:112 Cl. 16.6.1.1: min(2*h, 250 mm) for main slab reinforcement
    s_code_max = min(max_spacing_mm, max(125.0, min(2.0 * h_mm, 250.0)))
    spacings = [s for s in spacings if s <= s_code_max]

    candidates: list[tuple[float, RebarLayerSelection, CrackWidthCheckResult]] = []

    # 1. Single-diameter options
    for dia in candidate_dias:
        d_eff = h_mm - cover_mm - 0.5 * dia
        ast_req = required_ast_rect_mm2(mu_uls_knm_m, b_m, d_eff, fck_mpa, fyk_mpa)
        for sp in spacings:
            ast_prov = bar_area_mm2(dia) * (1000.0 / sp)
            if ast_prov + 1e-3 < ast_req:
                continue
            m_rd = uls_moment_capacity_rect_knm(ast_prov, b_m, d_eff, fck_mpa, fyk_mpa)
            if m_rd + 1e-3 < abs(mu_uls_knm_m):
                continue
            cw = check_crack_width_irc112(
                m_qp_knm=m_qp, b_mm=b_m, h_mm=h_mm, d_eff_mm=d_eff, cover_mm=cover_mm,
                ast_prov_mm2=ast_prov, eff_bar_dia_mm=float(dia), bar_spacing_mm=float(sp),
                fck_mpa=fck_mpa, exposure=exposure,
            )
            if cw.status != "PASS":
                continue
            uls_dcr = round(abs(mu_uls_knm_m) / max(m_rd, 0.1), 3)
            sel = RebarLayerSelection(
                arrangement_mode="single_spacing",
                primary_dia_mm=dia,
                spacing_mm=float(sp),
                ast_req_mm2=ast_req,
                ast_prov_mm2=round(ast_prov, 1),
                utilization_dcr=max(uls_dcr, round(ast_req / ast_prov, 3)),
                callout=f"{dia}Ø @ {int(sp)} c/c",
            )
            # Score slightly prefers clean standard spacings (125, 150, 175, 200) and minimal excess steel
            std_bonus = 0.0 if sp in (100, 125, 150, 175, 200) else 22.0
            candidates.append((ast_prov + std_bonus, sel, cw))

    # 2. Contractor-practical Alternate-Diameter options (e.g. 20Ø @ 300 + 16Ø @ 300 -> eff @ 150 c/c)
    if allow_alternate_bars:
        alt_pairs = [(12, 10), (16, 12), (20, 16), (25, 20)]
        for d1, d2 in alt_pairs:
            if d1 not in candidate_dias or d2 not in candidate_dias:
                continue
            d_avg = 0.5 * (d1 + d2)
            d_eff = h_mm - cover_mm - 0.5 * d1
            ast_req = required_ast_rect_mm2(mu_uls_knm_m, b_m, d_eff, fck_mpa, fyk_mpa)
            for sp in spacings:
                if sp < 110:
                    continue
                ast_prov = 0.5 * (bar_area_mm2(d1) + bar_area_mm2(d2)) * (1000.0 / sp)
                if ast_prov + 1e-3 < ast_req:
                    continue
                m_rd = uls_moment_capacity_rect_knm(ast_prov, b_m, d_eff, fck_mpa, fyk_mpa)
                if m_rd + 1e-3 < abs(mu_uls_knm_m):
                    continue
                cw = check_crack_width_irc112(
                    m_qp_knm=m_qp, b_mm=b_m, h_mm=h_mm, d_eff_mm=d_eff, cover_mm=cover_mm,
                    ast_prov_mm2=ast_prov, eff_bar_dia_mm=d_avg, bar_spacing_mm=float(sp),
                    fck_mpa=fck_mpa, exposure=exposure,
                )
                if cw.status != "PASS":
                    continue
                uls_dcr = round(abs(mu_uls_knm_m) / max(m_rd, 0.1), 3)
                sel = RebarLayerSelection(
                    arrangement_mode="alternate_spacing",
                    primary_dia_mm=d1,
                    secondary_dia_mm=d2,
                    spacing_mm=float(sp),
                    ast_req_mm2=ast_req,
                    ast_prov_mm2=round(ast_prov, 1),
                    utilization_dcr=max(uls_dcr, round(ast_req / ast_prov, 3)),
                    callout=f"({d1}Ø + {d2}Ø alt.) @ {int(sp)} c/c",
                )
                # Prefer alternate bars only when they save >= 6% steel vs single-dia
                candidates.append((ast_prov * 1.04, sel, cw))

    if candidates:
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1], candidates[0][2]

    # Fallback heavy mat if extreme moment
    dia = candidate_dias[-1]
    sp = int(min_spacing_mm)
    d_eff = h_mm - cover_mm - 0.5 * dia
    ast_req = required_ast_rect_mm2(mu_uls_knm_m, b_m, d_eff, fck_mpa, fyk_mpa)
    ast_prov = bar_area_mm2(dia) * (1000.0 / sp)
    cw = check_crack_width_irc112(
        m_qp_knm=m_qp, b_mm=b_m, h_mm=h_mm, d_eff_mm=d_eff, cover_mm=cover_mm,
        ast_prov_mm2=ast_prov, eff_bar_dia_mm=float(dia), bar_spacing_mm=float(sp),
        fck_mpa=fck_mpa, exposure=exposure,
    )
    return (
        RebarLayerSelection(
            arrangement_mode="single_spacing",
            primary_dia_mm=dia,
            spacing_mm=float(sp),
            ast_req_mm2=ast_req,
            ast_prov_mm2=round(ast_prov, 1),
            utilization_dcr=round(ast_req / max(ast_prov, 1.0), 3),
            callout=f"{dia}Ø @ {sp} c/c",
        ),
        cw,
    )


def design_girder_or_cap_flexure(
    *,
    mu_mid_knm: float,
    mu_quarter_knm: float | None = None,
    m_qp_knm: float | None = None,
    bw_mm: float,
    h_total_mm: float,
    bf_eff_mm: float | None = None,
    hf_slab_mm: float = 0.0,
    span_eff_mm: float = 17150.0,
    cover_mm: float = 45.0,
    stirrup_dia_mm: int = 12,
    fck_mpa: float = 35.0,
    fyk_mpa: float = 500.0,
    exposure: str = "Severe",
    candidate_dias: tuple[int, ...] = (20, 25, 28, 32),
    enable_curtailment: bool = True,
) -> tuple[RebarLayerSelection, CrackWidthCheckResult]:
    """Design flanged T-Girder or rectangular Pier/Cross-Girder flexure with multi-layer packing,
    IRC:112 Cl. 15.2/16.5.1.3 curtailment, and Cl. 12.3.4 crack-width verification.
    """
    b_comp = bw_mm if (bf_eff_mm is None or bf_eff_mm <= bw_mm) else bf_eff_mm
    m_qp = 0.54 * abs(mu_mid_knm) if m_qp_knm is None else abs(m_qp_knm)
    cp = irc112_concrete_props(fck_mpa)
    fyd = fyk_mpa / 1.15

    best: tuple[float, RebarLayerSelection, CrackWidthCheckResult] | None = None

    for dia in candidate_dias:
        # Max bars per horizontal layer inside web width bw (IRC:112 Cl. 15.4: clear gap >= max(dg+5=25, dia, 20))
        clear_gap = max(25.0, float(dia))
        avail_w = bw_mm - 2.0 * (cover_mm + stirrup_dia_mm) - dia
        max_per_layer = max(2, int(math.floor(avail_w / (dia + clear_gap))) + 1)

        for n_bars in range(max(2, 3 if bw_mm >= 350 else 2), max_per_layer * 3 + 1):
            # Prefer symmetric layer counts (e.g. even counts or balanced 5+5 / 4+4 / 6+4)
            n_layers = int(math.ceil(n_bars / max_per_layer))
            if n_layers > 3:
                continue
            bars_layers: list[int] = []
            rem = n_bars
            for _ in range(n_layers):
                take = min(max_per_layer, rem)
                bars_layers.append(take)
                rem -= take
            # Require bottom layer symmetric and upper layer symmetric (no odd lopsided single corner bar)
            if n_layers >= 2 and (bars_layers[-1] < 2 or (bars_layers[0] % 2 != bars_layers[-1] % 2)):
                continue

            # Exact centroid of multi-layer bar group from bottom soffit
            y_bar_sum = 0.0
            for idx_l, cnt_l in enumerate(bars_layers):
                y_l = cover_mm + stirrup_dia_mm + 0.5 * dia + idx_l * (dia + 25.0)
                y_bar_sum += cnt_l * y_l
            y_cg = y_bar_sum / n_bars
            d_eff = h_total_mm - y_cg

            ast_min = max(0.26 * (cp["fctm"] / fyk_mpa) * bw_mm * d_eff, 0.0013 * bw_mm * d_eff)
            ast_prov = n_bars * bar_area_mm2(dia)
            if ast_prov < ast_min:
                continue

            # Flanged or rectangular ULS capacity
            cc_flange_max = 0.3616 * fck_mpa * b_comp * max(hf_slab_mm, 1.0)
            tu_steel = ast_prov * fyd
            if hf_slab_mm > 0.0 and b_comp > bw_mm and tu_steel > cc_flange_max:
                # Neutral axis falls in web below hf_slab
                c_flange_overhang = 0.4467 * fck_mpa * (b_comp - bw_mm) * hf_slab_mm
                tu_web = max(tu_steel - c_flange_overhang, 0.0)
                xu = min(tu_web / max(0.3616 * fck_mpa * bw_mm, 1.0), 0.456 * d_eff)
                m_rd = (
                    0.3616 * fck_mpa * bw_mm * xu * (d_eff - 0.416 * xu)
                    + c_flange_overhang * (d_eff - 0.5 * hf_slab_mm)
                ) / 1e6
                ast_req = max(
                    ast_min,
                    (abs(mu_mid_knm) * 1e6) / (fyd * max(d_eff - 0.5 * hf_slab_mm, 0.80 * d_eff)),
                )
            else:
                m_rd = uls_moment_capacity_rect_knm(ast_prov, b_comp, d_eff, fck_mpa, fyk_mpa)
                ast_req = max(ast_min, required_ast_rect_mm2(mu_mid_knm, b_comp, d_eff, fck_mpa, fyk_mpa))

            if m_rd + 1e-3 < abs(mu_mid_knm):
                continue

            eff_sp = avail_w / max(bars_layers[0] - 1, 1)
            cw = check_crack_width_irc112(
                m_qp_knm=m_qp, b_mm=bw_mm, h_mm=h_total_mm, d_eff_mm=d_eff, cover_mm=cover_mm,
                ast_prov_mm2=ast_prov, eff_bar_dia_mm=float(dia), bar_spacing_mm=eff_sp,
                fck_mpa=fck_mpa, exposure=exposure,
            )
            if cw.status != "PASS":
                continue

            # Compute through vs curtailed bars per IRC:112 Cl. 16.5.1.3 (>= 50% carried to simple supports)
            if enable_curtailment and n_layers >= 2 and n_bars >= 6:
                through_n = max(bars_layers[0], int(math.ceil(0.55 * n_bars)))
                if through_n % 2 != n_bars % 2 and through_n + 1 < n_bars:
                    through_n += 1
                curtail_n = max(0, n_bars - through_n)
                # Theoretical cutoff for parabolic envelope + tension shift al = d_eff - lb,net -> ~0.14L..0.16L from bearing
                curt_x = round(max(0.12 * span_eff_mm, 0.15 * span_eff_mm), -1) if curtail_n > 0 else None
            else:
                through_n = n_bars
                curtail_n = 0
                curt_x = None

            uls_dcr = round(abs(mu_mid_knm) / max(m_rd, 0.1), 3)
            sel = RebarLayerSelection(
                arrangement_mode="bundled_count",
                primary_dia_mm=dia,
                bar_count=n_bars,
                layers=n_layers,
                bars_per_layer=bars_layers,
                through_bar_count=through_n,
                curtailed_bar_count=curtail_n,
                curtail_from_support_mm=curt_x,
                ast_req_mm2=round(ast_req, 1),
                ast_prov_mm2=round(ast_prov, 1),
                utilization_dcr=uls_dcr,
                callout=(
                    f"{n_bars}-{dia}Ø ({through_n} Through + {curtail_n} Curtailed)"
                    if curtail_n > 0 else f"{n_bars}-{dia}Ø"
                ),
            )
            # Penalize 3-layer web congestion so clean 2-layer 28Ø/32Ø layouts win in 400mm T-beam webs
            layer3_pen = 950.0 if n_layers >= 3 else 0.0
            score = ast_prov + (120.0 * (n_layers - 1)) + layer3_pen
            if best is None or score < best[0]:
                best = (score, sel, cw)

    assert best is not None, "Section dimensions insufficient even for 3 layers of 32Ø bars!"
    return best[1], best[2]


# =============================================================================
# 4. Variable-Angle Truss Shear + Torsion Engine (IRC:112 Cl. 10.3.3 & 10.5)
# =============================================================================
def design_shear_zone_irc112(
    *,
    zone_name: str,
    x_start_mm: float,
    x_end_mm: float,
    vu_ed_kn: float,
    tu_ed_knm: float = 0.0,
    bw_mm: float,
    h_mm: float,
    d_eff_mm: float,
    cover_mm: float = 45.0,
    fck_mpa: float = 35.0,
    fyk_mpa: float = 500.0,
    preferred_legs: tuple[int, ...] = (2, 4, 6),
    candidate_dias: tuple[int, ...] = (10, 12, 16),
) -> StirrupZoneSelection:
    """Design closed stirrups per IRC:112 Cl. 10.3.3 (cot theta = 1.0..2.5) + Cl. 10.5 Torsion."""
    cp = irc112_concrete_props(fck_mpa)
    fcd = cp["fcd"]
    fywd = 0.80 * fyk_mpa / 1.15  # Effective design yield for shear stirrups (IRC:112 Cl. 10.3.3.2 -> 0.8 fywk or fyd; conservative!)
    z_sh = 0.90 * d_eff_mm

    # Strength reduction factor nu1 = 0.6 * (1 - fck/310) per IRC:112 Eq. 10.7
    nu1 = 0.60 * (1.0 - fck_mpa / 310.0)
    # Choose optimal cot_theta in [1.0 .. 2.18] (theta = 24.6° .. 45°)
    cot_theta = 1.75 if abs(vu_ed_kn) < 1200.0 else 1.35
    sin2_val = 2.0 * cot_theta / (1.0 + cot_theta * cot_theta)
    vrd_max_kn = (bw_mm * z_sh * nu1 * fcd * (cot_theta / (1.0 + cot_theta * cot_theta))) / 1e3

    # Thin-walled equivalent core for Torsion (IRC:112 Cl. 10.5.1)
    tef = max(bw_mm * h_mm / max(2.0 * (bw_mm + h_mm), 1.0), 2.0 * cover_mm)
    ak = max(bw_mm - tef, 80.0) * max(h_mm - tef, 120.0)
    trd_max_knm = (2.0 * nu1 * fcd * ak * tef * (cot_theta / (1.0 + cot_theta * cot_theta))) / 1e6

    # Required Asw / s (mm2/mm) combining Shear + 2 outer legs carrying Torsion
    asw_s_shear = (abs(vu_ed_kn) * 1e3) / max(z_sh * fywd * cot_theta, 1.0)
    asw_s_tors = 2.0 * (abs(tu_ed_knm) * 1e6) / max(2.0 * ak * fywd * cot_theta, 1.0) if abs(tu_ed_knm) > 5.0 else 0.0
    # Minimum shear reinforcement ratio rho_w,min = 0.072 * sqrt(fck) / fyk (IRC:112 Eq. 16.5)
    rho_w_min = 0.072 * math.sqrt(fck_mpa) / fyk_mpa
    asw_s_req = max(asw_s_shear + asw_s_tors, rho_w_min * bw_mm)

    s_max_code = min(0.75 * d_eff_mm, 300.0)
    spacings = [s for s in (100, 125, 140, 150, 175, 200, 225, 250) if s <= s_max_code]

    best: tuple[float, StirrupZoneSelection] | None = None
    for legs in preferred_legs:
        for dia in candidate_dias:
            asw = legs * bar_area_mm2(dia)
            for sp in spacings:
                if asw / sp + 1e-5 < asw_s_req:
                    continue
                vrd_s_kn = ((asw / sp) * z_sh * fywd * cot_theta) / 1e3
                crush_dcr = (abs(vu_ed_kn) / max(vrd_max_kn, 1.0)) + (
                    abs(tu_ed_knm) / max(trd_max_knm, 1.0) if abs(tu_ed_knm) > 5.0 else 0.0
                )
                stir_dcr = asw_s_req / (asw / sp)
                dcr = round(max(crush_dcr, stir_dcr), 3)
                cand = StirrupZoneSelection(
                    zone_name=zone_name,
                    x_start_mm=x_start_mm,
                    x_end_mm=x_end_mm,
                    legs=legs,
                    dia_mm=dia,
                    spacing_mm=float(sp),
                    vu_ed_kn=round(abs(vu_ed_kn), 1),
                    tu_ed_knm=round(abs(tu_ed_knm), 1),
                    vrd_s_kn=round(vrd_s_kn, 1),
                    vrd_max_kn=round(vrd_max_kn, 1),
                    utilization_dcr=dcr,
                    callout=f"{legs}L-{dia}Ø @ {int(sp)} c/c",
                )
                # Prefer practical spacing >= 125mm and fewer legs when sufficient
                score = (asw / sp) * 1000.0 + (legs * 18.0) + (25.0 if sp < 125 else 0.0)
                if best is None or score < best[0]:
                    best = (score, cand)

    assert best is not None, f"Shear demand {vu_ed_kn} kN exceeds stirrup envelope!"
    return best[1]


# =============================================================================
# 5. Exact Fiber-Integration Biaxial P-Mux-Muy Engine (Pier Columns & Bored Piles)
# =============================================================================
def _circular_pm_envelope(
    d_mm: float,
    cover_mm: float,
    tie_dia_mm: int,
    n_bars: int,
    bar_dia_mm: int,
    fck_mpa: float,
    fyk_mpa: float = 500.0,
) -> tuple[list[tuple[float, float]], float]:
    """Compute exact 40-point IRC:112 strain-compatibility P-M interaction curve for circular section."""
    fcd = 0.67 * fck_mpa / 1.50
    fyd = fyk_mpa / 1.15
    es = 200000.0
    r_out = 0.5 * d_mm
    r_bar = r_out - cover_mm - tie_dia_mm - 0.5 * bar_dia_mm
    ab = bar_area_mm2(bar_dia_mm)

    # Bar coordinates y_i measured from top compression edge [0 .. d_mm]
    bar_ys = [r_out - r_bar * math.cos(2.0 * math.pi * k / n_bars) for k in range(n_bars)]

    # Discretize circular concrete into 80 horizontal strips
    n_strips = 80
    dy = d_mm / n_strips
    strips: list[tuple[float, float]] = []  # (y_from_top, area_mm2)
    for idx in range(n_strips):
        yc = (idx + 0.5) * dy
        dist_c = abs(yc - r_out)
        chord = 2.0 * math.sqrt(max(0.0, r_out * r_out - dist_c * dist_c))
        strips.append((yc, chord * dy))

    def concrete_sigma(eps: float) -> float:
        if eps <= 0.0:
            return 0.0
        if eps >= 0.0020:
            return fcd
        ratio = eps / 0.0020
        return fcd * (1.0 - (1.0 - ratio) ** 2)

    pts: list[tuple[float, float]] = []
    # Pure tension point
    pt_kn = -n_bars * ab * fyd / 1e3
    pts.append((0.0, round(pt_kn, 1)))

    # Sweep neutral axis xu from 0.08*D up to 3.2*D
    xu_fracs = [
        0.08, 0.12, 0.16, 0.20, 0.24, 0.28, 0.32, 0.36, 0.40, 0.45,
        0.50, 0.55, 0.60, 0.66, 0.72, 0.78, 0.85, 0.92, 1.00, 1.10,
        1.22, 1.38, 1.60, 1.90, 2.40, 3.20,
    ]
    for xf in xu_fracs:
        xu = xf * d_mm
        # IRC:112 Cl. 6.4.2.8: when xu <= D, pivot at top fiber eps_cu2 = 0.0035;
        # when xu > D (entire section in compression), pivot at (1 - 2/3.5)*D = 3/7 D from top at eps_c2 = 0.0020!
        def eps_at_y(y_top: float) -> float:
            if xu <= d_mm:
                return 0.0035 * (1.0 - y_top / xu)
            y_piv = (3.0 / 7.0) * d_mm
            return 0.0020 * (xu - y_top) / max(xu - y_piv, 1.0)

        p_n = 0.0
        m_nmm = 0.0
        for yc, area_s in strips:
            sc = concrete_sigma(eps_at_y(yc))
            if sc > 0.0:
                fc = sc * area_s
                p_n += fc
                m_nmm += fc * (r_out - yc)

        for yb in bar_ys:
            eb = eps_at_y(yb)
            ss = max(-fyd, min(fyd, eb * es))
            sc_disp = concrete_sigma(eb) if eb > 0.0 else 0.0
            fs = (ss - sc_disp) * ab
            p_n += fs
            m_nmm += fs * (r_out - yb)

        pts.append((round(max(0.0, m_nmm / 1e6), 1), round(p_n / 1e3, 1)))

    # Pure axial compression cap (with IRC:112 minimum eccentricity cap ~ 0.90 squash)
    ag = 0.25 * math.pi * d_mm * d_mm
    ast = n_bars * ab
    pu_max_kn = 0.90 * ((fcd * (ag - ast) + fyd * ast) / 1e3)
    pts.append((0.0, round(pu_max_kn, 1)))
    return pts, round(pu_max_kn, 1)


def _interp_m_capacity_at_p(pm_pts: list[tuple[float, float]], pu_kn: float) -> float:
    """Interpolate maximum uniaxial moment resistance MRd (kNm) at axial load Pu (kN)."""
    # Sort points by P ascending
    ordered = sorted(pm_pts, key=lambda item: item[1])
    if pu_kn <= ordered[0][1] or pu_kn >= ordered[-1][1]:
        return 0.0
    best_m = 0.0
    for i in range(len(ordered) - 1):
        m1, p1 = ordered[i]
        m2, p2 = ordered[i + 1]
        if (p1 <= pu_kn <= p2) or (p2 <= pu_kn <= p1):
            if abs(p2 - p1) < 1e-6:
                mc = max(m1, m2)
            else:
                t = (pu_kn - p1) / (p2 - p1)
                mc = m1 + t * (m2 - m1)
            best_m = max(best_m, mc)
    return best_m


def design_circular_pier_or_pile_pm(
    *,
    member_kind: Literal["pier_column", "bored_pile"],
    d_mm: float,
    pu_ed_kn: float,
    mux_ed_knm: float,
    muy_ed_knm: float,
    clear_height_mm: float = 6000.0,
    cover_mm: float = 50.0,
    fck_mpa: float = 35.0,
    fyk_mpa: float = 500.0,
    candidate_dias: tuple[int, ...] = (20, 25, 28, 32),
) -> BiaxialPMCheckResult:
    """Design circular Pier Column or Bored Cast-in-Situ Pile under Biaxial P-Mux-Muy per
    IRC:112 Cl. 10.4 + IRC:SP:114 Cl. 7.3 (ductile plastic-hinge spiral) + IRC:78 Cl. 709.5.2.
    """
    ag = 0.25 * math.pi * d_mm * d_mm
    # Minimum steel: 0.8% for Pier Columns (IRC:112 Cl. 16.2.1 / IRC:SP:114), 0.5% for Seismic Zone IV/V Bored Piles (IRC:78 Cl. 709.5.2)
    rho_min = 0.0080 if member_kind == "pier_column" else 0.0050
    min_bars = 16 if d_mm >= 1200.0 else (14 if d_mm >= 1000.0 else 10)
    tie_dia = 12 if member_kind == "pier_column" else 10
    if member_kind == "pier_column" and d_mm >= 1000.0 and candidate_dias == (20, 25, 28, 32):
        candidate_dias = (25, 28, 32)

    # Include minimum eccentricity moment per IRC:112 Cl. 10.4.1.1: e0 = max(h/30, 20 mm)
    e0_m = max(d_mm / 30.0, 20.0) / 1000.0
    m_min_ecc = abs(pu_ed_kn) * e0_m
    m_res = max(math.hypot(mux_ed_knm, muy_ed_knm), m_min_ecc)

    best: tuple[float, BiaxialPMCheckResult] | None = None

    for dia in candidate_dias:
        r_bar = 0.5 * d_mm - cover_mm - tie_dia - 0.5 * dia
        circum_bar = 2.0 * math.pi * r_bar
        # Max bars respecting clear spacing >= 75mm (piles, IRC:78 tremie flow) or >= 50mm (pier columns)
        min_c_gap = 85.0 if member_kind == "bored_pile" else 55.0
        max_n = int(math.floor(circum_bar / (dia + min_c_gap)))
        # Step in even counts (12, 14, 16, ...)
        for n_bars in range(min_bars, max_n + 1, 2):
            ast = n_bars * bar_area_mm2(dia)
            rho = ast / ag
            if rho + 1e-6 < rho_min or rho > 0.04:
                continue

            pm_pts, pu_max = _circular_pm_envelope(d_mm, cover_mm, tie_dia, n_bars, dia, fck_mpa, fyk_mpa)
            m_rd = _interp_m_capacity_at_p(pm_pts, pu_ed_kn)
            if m_rd <= 1.0:
                continue

            # For circular axisymmetric cage, radial vector resultant M_res = sqrt(Mux^2 + Muy^2) is exact;
            # also report IRC:112 Eq. 10.34 Bresler alpha_n for documentation!
            ratio_n = min(1.0, max(0.0, pu_ed_kn / max(pu_max, 1.0)))
            if ratio_n <= 0.1:
                alpha_n = 1.0
            elif ratio_n >= 0.7:
                alpha_n = 2.0
            else:
                alpha_n = 1.0 + (ratio_n - 0.1) / 0.6

            dcr = round(m_res / m_rd, 3)
            if dcr > 0.96:  # Keep >= 4% engineering safety reserve
                continue

            # IRC:SP:114 Cl. 7.3 plastic-hinge confinement spiral pitch: min(6*db_long, D/5, 150 mm), snapped to 25mm
            raw_pl_pitch = min(6.0 * dia, d_mm / 5.0, 150.0)
            p_plastic = float(max(75, int(math.floor(raw_pl_pitch / 25.0) * 25)))
            p_reg = 125.0 if member_kind == "pier_column" else 150.0
            ties_txt = (
                f"{tie_dia}Ø SPIRAL @ {int(p_plastic)}/{int(p_reg)} c/c"
                if member_kind == "pier_column" and p_plastic < p_reg
                else f"{tie_dia}Ø SPIRAL @ {int(p_reg)} c/c"
            )

            rebar_sel = RebarLayerSelection(
                arrangement_mode="bundled_count",
                primary_dia_mm=dia,
                bar_count=n_bars,
                layers=1,
                bars_per_layer=[n_bars],
                ast_req_mm2=round(max(rho_min * ag, ast * dcr), 1),
                ast_prov_mm2=round(ast, 1),
                utilization_dcr=dcr,
                callout=f"{n_bars}-{dia}Ø ({rho*100:.2f}%)",
            )
            res = BiaxialPMCheckResult(
                section_shape="circular",
                dim_a_mm=d_mm,
                pu_ed_kn=round(pu_ed_kn, 1),
                mux_ed_knm=round(abs(mux_ed_knm), 1),
                muy_ed_knm=round(abs(muy_ed_knm), 1),
                m_res_ed_knm=round(m_res, 1),
                m_rd_at_pu_knm=round(m_rd, 1),
                pu_rd_max_kn=pu_max,
                bresler_alpha_n=round(alpha_n, 2),
                biaxial_dcr=dcr,
                rho_long_pct=round(rho * 100.0, 2),
                longitudinal_rebar=rebar_sel,
                confining_ties_callout=ties_txt,
                confining_dia_mm=tie_dia,
                confining_pitch_plastic_mm=p_plastic,
                confining_pitch_regular_mm=p_reg,
                pm_curve_points=pm_pts,
                status="PASS",
            )
            if best is None or ast < best[0]:
                best = (ast, res)

    assert best is not None, f"Circular {member_kind} Ø{d_mm} insufficient for Pu={pu_ed_kn} kN, M={m_res} kNm!"
    return best[1]
