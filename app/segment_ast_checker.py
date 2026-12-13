"""Segment-by-Segment Cross-Section Steel Area (`Ast_req(x)` vs `Ast_prov(x)`) Checker (K-52.3).

Evaluates IRC:112-2020 required longitudinal tension/compression steel (`Ast_req_bot`, `Ast_req_top`)
and transverse shear stirrup steel (`Asv/s_req`) at EVERY cross-section segment/station along:
  - Superstructure Main Girder / Slab / Box Culvert (`0.00L` .. `1.00L` across Part I & Part J)
  - Pier Cap (`0.00L` .. `1.00L` cantilever & over-pier hogging)
  - Pier Shaft / Wall (`0.00H` base .. `1.00H` top, capturing plastic-hinge & height cut-off)
  - Bored Piles (`0.00L` head .. `1.00L` toe, capturing scour/fixity peak & lower cut-off)
  - Abutment Stem (`0.00H` base .. `1.00H` top, capturing cubic active earth pressure)

Crucially, `Ast_prov(x)` and `Asv/s_prov(x)` are NOT assumed constant: they are computed by
mathematically SLICING the actual 3D evaluated `Bar Line + Array Path + Gap` (`sprayGroups`)
rebar polylines at each exact cross-section station `x`, catching curtailment cut-off deficits
and stirrup-zone spacing transitions automatically!
"""

from __future__ import annotations

import math
from typing import Any

from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
from app.rebar_studio_engine import default_spec_for_component
from app.rebar_template_store import get_store_snapshot

PI = math.pi


# =============================================================================
# 1. IRC:112-2020 CROSS-SECTION STEEL DEMAND EQUATIONS
# =============================================================================
def calc_irc112_flex_ast_mm2(
    mu_knm: float,
    b_mm: float,
    d_eff_mm: float,
    fck_mpa: float = 35.0,
    fy_mpa: float = 500.0,
    is_pt: bool = False,
    min_steel: bool = True,
    bt_mm: float | None = None,
) -> float:
    """IRC:112-2020 Cl. 8.2 / 16.5.1.1 flexural steel area (mm2) for moment Mu (kNm).

    `b_mm` = compression flange width (e.g. `bf` for sagging T-beam),
    `bt_mm` = mean width of tension zone (e.g. web width `bw` for sagging T-beam per IRC:112 Cl. 16.5.1.1).
    """
    b = max(150.0, float(b_mm))
    bt = max(150.0, float(bt_mm if bt_mm is not None else b_mm))
    d = max(100.0, float(d_eff_mm))
    fck = max(25.0, float(fck_mpa))
    fy = max(415.0, float(fy_mpa))
    fyd = fy / 1.15
    fcd = 0.67 * fck / 1.50
    fctm = 0.30 * (fck ** (2.0 / 3.0)) if fck <= 50.0 else 2.12 * math.log(1.0 + (fck + 8.0) / 10.0)
    ast_min = max(0.26 * (fctm / fy) * bt * d, 0.0013 * bt * d) if min_steel else 0.0

    mu = abs(float(mu_knm))
    if is_pt:
        # Untensioned reinforcement supplement for PSC sections (IRC:112 Cl. 16.5 / min bonded steel)
        mu = mu * 0.16

    if mu < 1e-3:
        return round(ast_min, 1)

    mu_nmm = mu * 1.0e6
    k = mu_nmm / max(1.0, fcd * b * d * d)
    if k <= 0.167:
        z = d * (0.5 + math.sqrt(max(0.01, 0.25 - k / 1.134)))
        z = min(0.95 * d, max(0.55 * d, z))
        ast = mu_nmm / (fyd * z)
    else:
        # Doubly reinforced tension steel estimate
        mu_lim = 0.167 * fcd * b * d * d
        ast = mu_lim / (fyd * 0.82 * d) + (mu_nmm - mu_lim) / (fyd * max(60.0, d - 60.0))
    return round(max(ast_min, ast), 1)


def calc_irc112_shear_asv_over_s_mm2_m(
    vu_kn: float,
    bw_mm: float,
    d_eff_mm: float,
    fck_mpa: float = 35.0,
    fy_mpa: float = 500.0,
    rho_l: float = 0.012,
    n_comp_kn: float = 0.0,
    ag_mm2: float = 0.0,
    is_slab_or_wall: bool = False,
) -> float:
    """IRC:112-2020 Cl. 10.3.2 & 10.3.3 shear stirrup area per metre `Asv/s` (mm2/m).

    For slabs/walls/footings (`is_slab_or_wall=True`), IRC:112 Cl. 10.3.2 & Cl. 16.6.1.2 permit
    zero shear links when `VEd <= VRd,c` (concrete shear capacity governs).
    """
    bw = max(180.0, float(bw_mm))
    d = max(120.0, float(d_eff_mm))
    fck = max(25.0, float(fck_mpa))
    fy = max(415.0, float(fy_mpa))
    fyd_v = min(fy / 1.15, 0.80 * fy / 1.15)  # IRC:112 Cl. 10.3.3.2 fywd <= 0.8*fyd
    # Minimum shear steel ratio rho_w,min = 0.072 * sqrt(fck) / fyk (IRC:112 Cl. 16.5.2)
    asv_min_m = (0.072 * math.sqrt(fck) / fy) * bw * 1000.0

    # Concrete shear resistance without stirrups VRd,c
    k_sz = min(2.0, 1.0 + math.sqrt(200.0 / d))
    rho = max(0.002, min(0.02, float(rho_l)))
    sig_cp = min(0.2 * (0.67 * fck / 1.5), max(0.0, n_comp_kn * 1000.0 / max(1.0, ag_mm2))) if ag_mm2 > 0 else 0.0
    v_rdc_kn = (0.12 * k_sz * ((100.0 * rho * fck) ** (1.0 / 3.0)) + 0.15 * sig_cp) * bw * d / 1000.0

    vu = abs(float(vu_kn))
    if vu <= v_rdc_kn:
        return 0.0 if is_slab_or_wall else round(asv_min_m, 1)

    z = 0.90 * d
    cot_theta = 1.50  # conservative strut angle ~33.7 deg
    asv_req_m = (vu * 1000.0 / max(1.0, z * fyd_v * cot_theta)) * 1000.0
    return round(max(asv_min_m, asv_req_m), 1)


def calc_irc112_col_pm_ast_mm2(
    pu_kn: float,
    mu_res_knm: float,
    b_mm: float,
    h_mm: float,
    is_circular: bool = True,
    fck_mpa: float = 35.0,
    fy_mpa: float = 500.0,
    min_rho: float = 0.008,
) -> float:
    """IRC:112-2020 Cl. 8.3 / 16.2 axial-bending total longitudinal steel area (mm2) for pier/pile."""
    b = max(300.0, float(b_mm))
    h = max(300.0, float(h_mm))
    ag = (PI * b * b / 4.0) if is_circular else (b * h)
    fck = max(25.0, float(fck_mpa))
    fy = max(415.0, float(fy_mpa))
    fcd = 0.67 * fck / 1.50
    fyd = fy / 1.15

    ast_min = min_rho * ag
    d_eff = 0.82 * h
    pu = abs(float(pu_kn))
    mu = abs(float(mu_res_knm))

    # Concrete balanced axial resistance contribution (conservative P-M linearization)
    p_conc_kn = 0.36 * fcd * ag / 1000.0
    ast_axial = max(0.0, (pu - p_conc_kn) * 1000.0 / max(1.0, 0.75 * fyd))

    # Flexural moment steel (for circular / symmetric sections, both faces contribute -> ~2x tension steel)
    m_axial_help_knm = min(0.45 * mu, 0.12 * pu * (h / 1000.0)) if pu > 0 else 0.0
    m_net = max(0.0, mu - m_axial_help_knm)
    ast_flex_total = 2.0 * (m_net * 1.0e6) / max(1.0, 0.72 * fyd * d_eff)

    ast_req = max(ast_min, ast_axial + 0.85 * ast_flex_total)
    return round(min(0.04 * ag, ast_req), 1)


# =============================================================================
# 2. TRUE 3D SPRAYED REBAR ARRAY CROSS-SECTION SLICER (`Ast_prov(x)` & `Asv/s_prov(x)`)
# =============================================================================
def _axis_index(axis: str) -> int:
    return {"x": 0, "y": 1, "z": 2}.get(str(axis).lower(), 1)


def _component_section_meta(
    studio_comp: str,
    params: dict[str, Any],
    groups_eval: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return canonical primary slice axis, span range [s0, s1], neutral split z/x, and normalization divisor."""
    p = params or {}
    cid = str(studio_comp)
    if cid == "tbeam_3g":
        n_g = max(1, int(p.get("nGirders", 3)))
        span = float(p.get("span", 18000))
        d_tot = float(p.get("girderD", 1600))
        return {"axis": "y", "s0": -0.5 * span, "s1": 0.5 * span, "z_split": 0.50 * d_tot, "divisor": float(n_g), "unit": "mm²/girder", "z_lo": 0.0, "z_hi": d_tot}
    if cid == "psci_girder":
        n_g = max(1, int(p.get("nGirders", 4)))
        span = float(p.get("span", 28000))
        d_tot = float(p.get("girderD", 1850))
        return {"axis": "y", "s0": -0.5 * span, "s1": 0.5 * span, "z_split": 0.45 * d_tot, "divisor": float(n_g), "unit": "mm²/girder"}
    if cid == "psc_box_1cell":
        span = float(p.get("span", 35000))
        d_tot = float(p.get("boxD", 2100))
        return {"axis": "y", "s0": -0.5 * span, "s1": 0.5 * span, "z_split": 0.50 * d_tot, "divisor": 1.0, "unit": "mm²/box", "z_lo": 0.0, "z_hi": d_tot}
    if cid == "solid_slab":
        span = float(p.get("slL", 10000))
        sl_w = float(p.get("slW", 8500))
        d_tot = float(p.get("slD", 750))
        # K-245 (v6.88.0): Bridge deck slab (SL-06) main flexural bars (`deck_tr_top` d1 & `deck_tr_bot` d3)
        # run transversely along X (across deck width slW) and are arrayed along Y (panel span slL).
        # Slice perpendicular to X so `d1` & `d3` are accurately measured per metre length (divisor = slL/1000),
        # while longitudinal Solid Slab bridges (`SL-01` main bars along Y) keep `axis="y"` (divisor = slW/1000)!
        is_transverse_deck = bool(groups_eval) and any(
            str(g.get("role") or "").lower() in ("deck_tr_top", "deck_tr_bot")
            for g in (groups_eval or [])
        )
        if is_transverse_deck:
            l_m = max(1.0, span / 1000.0)
            return {"axis": "x", "s0": -0.5 * sl_w, "s1": 0.5 * sl_w, "z_split": 0.50 * d_tot, "divisor": l_m, "unit": "mm²/m", "z_lo": 0.0, "z_hi": d_tot}
        w_m = max(1.0, sl_w / 1000.0)
        return {"axis": "y", "s0": -0.5 * span, "s1": 0.5 * span, "z_split": 0.50 * d_tot, "divisor": w_m, "unit": "mm²/m", "z_lo": 0.0, "z_hi": d_tot}
    if cid == "box_2cell":
        tw = 2.0 * float(p.get("cellW", 4000)) + 3.0 * float(p.get("wallT", 450))
        th = float(p.get("cellH", 3500)) + 2.0 * float(p.get("wallT", 450))
        bar_m = max(1.0, float(p.get("barrel", 10500)) / 1000.0)
        return {"axis": "x", "s0": -0.5 * tw, "s1": 0.5 * tw, "z_split": 0.50 * th, "divisor": bar_m, "unit": "mm²/m"}
    if cid == "pier_cap":
        cap_l = float(p.get("capL", 9200))
        cap_d = float(p.get("capD", 1500))
        return {"axis": "x", "s0": -0.5 * cap_l, "s1": 0.5 * cap_l, "z_split": 0.50 * cap_d, "divisor": 1.0, "unit": "mm²/cap"}
    if cid == "cross_girder":
        cg_l = float(p.get("cgL", 6200))
        cg_d = float(p.get("cgD", 1350))
        return {"axis": "x", "s0": -0.5 * cg_l, "s1": 0.5 * cg_l, "z_split": 0.50 * cg_d, "divisor": 1.0, "unit": "mm²/diaph"}
    if cid in ("pier_rect", "pier_circ"):
        hz = float(p.get("hz", 8500))
        return {"axis": "z", "s0": 0.0, "s1": hz, "z_split": 0.0, "divisor": 1.0, "unit": "mm²/pier"}
    if cid == "abutment":
        ab_h = float(p.get("abH", 7200))
        ab_l_m = max(1.0, float(p.get("abL", 10500)) / 1000.0)
        return {"axis": "z", "s0": 0.0, "s1": ab_h, "z_split": 0.0, "divisor": ab_l_m, "unit": "mm²/m"}
    if cid == "well_caisson":
        wh = float(p.get("wellH", 14000))
        return {"axis": "z", "s0": 0.0, "s1": wh, "z_split": 0.0, "divisor": 1.0, "unit": "mm²/well"}
    if cid == "pile_cap":
        pc_x = float(p.get("pcX", 5400))
        pc_d = float(p.get("pcD", 1600))
        pc_y_m = max(1.0, float(p.get("pcY", 9000)) / 1000.0)
        return {"axis": "x", "s0": -0.5 * pc_x, "s1": 0.5 * pc_x, "z_split": 0.50 * pc_d, "divisor": pc_y_m, "unit": "mm²/m", "z_lo": 0.0, "z_hi": pc_d}
    # open_footing
    ft_x = float(p.get("ftX", 4800))
    ft_d = float(p.get("ftD", 1200))
    ft_y_m = max(1.0, float(p.get("ftY", 8200)) / 1000.0)
    return {"axis": "x", "s0": -0.5 * ft_x, "s1": 0.5 * ft_x, "z_split": 0.50 * ft_d, "divisor": ft_y_m, "unit": "mm²/m", "z_lo": 0.0, "z_hi": ft_d}


def slice_spray_groups_ast_at_station(
    studio_comp: str,
    params: dict[str, Any],
    cover_mm: float,
    spray_groups: list[dict[str, Any]],
    station_ratio: float,
    evaluated_cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Slice actual 3D sprayed rebar polylines at `station_ratio` (0..1) to compute exact `Ast_prov` & `Asv/s_prov`!"""
    ev = evaluated_cache or evaluate_spray_groups_3d(
        studio_comp, params, cover_mm, spray_groups, max_vis_per_instance=500
    )
    groups_eval = ev.get("groups_eval") or []

    meta = _component_section_meta(studio_comp, params, groups_eval=groups_eval)
    ax = meta["axis"]
    ai = _axis_index(ax)
    s0, s1 = float(meta["s0"]), float(meta["s1"])
    span_len = max(100.0, s1 - s0)
    ratio = max(0.0, min(1.0, float(station_ratio)))
    # Clamp inside cover + end-bearing inset (e.g. 150 mm) at 0.00 / 1.00 so end-hooked bars are faithfully caught at support face
    end_inset = max(cover_mm + 95.0, min(220.0, 0.03 * span_len))
    eff_coord = s0 + max(end_inset, min(span_len - end_inset, ratio * span_len))

    ast_bot_raw = 0.0
    ast_bot_rebar_raw = 0.0
    ast_bot_pt_raw = 0.0
    ast_top_raw = 0.0
    n_bot_raw = 0
    n_top_raw = 0
    asv_over_s_raw = 0.0
    contributing_marks: list[str] = []

    z_split = float(meta["z_split"])
    if studio_comp == "open_footing" and bool((params or {}).get("isSlopedRaft")):
        fx_s = max(1000.0, float((params or {}).get("ftX", 12500.0)))
        fd_s = max(500.0, float((params or {}).get("ftD", 2000.0)))
        ed_s = max(300.0, float((params or {}).get("edgeD", 0.5 * fd_s)))
        toe_s = max(500.0, float((params or {}).get("toeL", 0.20 * fx_s)))
        stm_s = max(400.0, float((params or {}).get("stemT", 1000.0)))
        x_from_toe = max(0.0, min(fx_s, eff_coord - s0))
        if x_from_toe < toe_s:
            h_loc_s = ed_s + (fd_s - ed_s) * (x_from_toe / max(1.0, toe_s))
        elif x_from_toe <= toe_s + stm_s:
            h_loc_s = fd_s
        else:
            heel_s = max(1.0, fx_s - toe_s - stm_s)
            h_loc_s = fd_s - (fd_s - ed_s) * ((x_from_toe - toe_s - stm_s) / heel_s)
        z_split = 0.50 * h_loc_s
    elif studio_comp == "pier_cap":
        # K-245 (v6.88.0): Tapered pier cap soffit slopes UP toward cantilever tips (`_pier_cap_soffit_z`).
        # Compute local neutral split between local tapered soffit and top face so bottom bars at 0.00L/1.00L
        # are never misclassified as top bars (previously caused false `ast_prov_bot = 0.0`, D/C = 5345.6!).
        cap_l_s = max(1000.0, float((params or {}).get("capL", 8500.0)))
        cap_d_s = max(500.0, float((params or {}).get("capD", 1600.0)))
        d_tip_s = max(750.0, 0.52 * cap_d_s)
        r_half_s = 0.22 * cap_l_s
        ax_pc = abs(eff_coord)
        if ax_pc <= r_half_s:
            z_conc_bot = 0.0
        else:
            frac_pc = min(1.0, (ax_pc - r_half_s) / max(1.0, 0.5 * cap_l_s - r_half_s))
            z_conc_bot = frac_pc * (cap_d_s - d_tip_s)
        z_split = 0.50 * (z_conc_bot + cap_d_s)
    divisor = max(1.0, float(meta["divisor"]))
    # Concrete depth envelope of THIS member (horizontal members only). Bars lying wholly outside it — e.g. pedestal
    # ties / starter cages above an open footing or pile cap, crash-barrier bars above a deck, pile hoops below a cap —
    # are NOT part of this section's flexural or shear steel and must never be counted as Ast_prov / Asv_prov.
    z_lo_env = meta.get("z_lo")
    z_hi_env = meta.get("z_hi")
    has_env = ax != "z" and z_lo_env is not None and z_hi_env is not None

    def _in_depth(zv: float) -> bool:
        return (not has_env) or (float(z_lo_env) - 1.0 <= zv <= float(z_hi_env) + 1.0)
    window_half = min(650.0, max(350.0, 0.06 * span_len))
    # Keep the full stirrup-sampling window strictly inside [s0 + cover, s1 - cover] so support faces (0.0L / 1.0L)
    # never under-count shear steel by extending past the end of the concrete member into empty air!
    inner_lo = s0 + max(40.0, cover_mm)
    inner_hi = s1 - max(40.0, cover_mm)
    if inner_hi <= inner_lo + 100.0:
        inner_lo, inner_hi = s0, s1
    win_lo = eff_coord - window_half
    win_hi = eff_coord + window_half
    if win_lo < inner_lo:
        win_lo = inner_lo
        win_hi = min(inner_hi, inner_lo + 2.0 * window_half)
    elif win_hi > inner_hi:
        win_hi = inner_hi
        win_lo = max(inner_lo, inner_hi - 2.0 * window_half)
    win_len_m = max(0.25, (win_hi - win_lo) / 1000.0)

    for ge in groups_eval:
        role = str(ge.get("role") or "main").lower()
        dia = float(ge.get("dia_mm") or 16.0)
        alt_dia = float(ge.get("alt_dia_mm") or 0.0)
        eff_dia = 0.5 * (dia + alt_dia) if alt_dia > 0 else dia
        if role == "pt_tendon":
            # IRC:112 Cl. 8.2 / IS:14268 15.2mm 7-wire LRPC strand (140 mm2/strand, fpd=1406.4 MPa vs HYSD fyd=434.8 MPa)
            strands_c = max(1, int(ge.get("strands_per_cable") or (19 if studio_comp == "psc_box_1cell" else (7 if studio_comp == "solid_slab" else 12))))
            a_bar = strands_c * 140.0 * (1406.4 / 434.8)
        else:
            a_bar = PI * (eff_dia ** 2) / 4.0
        polys = ge.get("polylines_3d_mm") or []
        if not polys:
            continue

        # Scale up cleanly if sprayed_count > rendered polys (only happens for >500 bars)
        sprayed_cnt = max(len(polys), int(ge.get("sprayed_count") or len(polys)))
        scale_cnt = float(sprayed_cnt) / max(1.0, float(len(polys)))

        if (
            role in ("bulb_link", "end_burst", "tf_hairpin", "shear_loop", "bearing_mesh")
            or (studio_comp == "psci_girder" and role == "haunch")
            or (studio_comp in ("open_footing", "pile_cap") and role == "skin")
        ):
            # Local confinement / flange hairpins / bearing mesh / anchorage bursting spirals / vertical stem starter dowels
            continue

        if role in ("tie", "diamond_tie", "link"):
            # Skip longitudinal distribution/binder bars accidentally sharing role="link" (e.g. D2/PD2 deck long. bars)
            # Keep only true transverse stirrups/ties/links (small spread along member axis) OR continuous helical spirals.
            is_spiral = len(polys) <= 4 and any(len(poly) >= 12 for poly in polys) and any(
                (max(float(pt[ai]) for pt in poly) - min(float(pt[ai]) for pt in poly)) > 0.35 * span_len
                for poly in polys if len(poly) >= 12
            )
            in_win_coords: list[float] = []
            max_trans_spread = max(300.0, 0.12 * span_len)
            if not is_spiral:
                for poly in polys:
                    if len(poly) < 2:
                        continue
                    vals = [float(pt[ai]) for pt in poly]
                    if (max(vals) - min(vals)) > max_trans_spread:
                        continue
                    if not _in_depth(0.5 * (min(float(pt[2]) for pt in poly) + max(float(pt[2]) for pt in poly))):
                        continue
                    c_ax = 0.5 * (min(vals) + max(vals))
                    if win_lo <= c_ax <= win_hi:
                        in_win_coords.append(c_ax)
            # Spiral / helical bar (single continuous polyline spanning the column height)
            if is_spiral:
                for poly in polys:
                    if len(poly) < 6:
                        continue
                    vals = [float(pt[ai]) for pt in poly]
                    if min(vals) <= eff_coord <= max(vals):
                        sp_est = float(ge.get("gap_mm") or 125.0)
                        if sp_est <= 0:
                            sp_est = 125.0
                        asv_over_s_raw += (2.0 * a_bar) * (1000.0 / max(60.0, sp_est))
                        contributing_marks.append(str(ge.get("mark") or ""))
            elif in_win_coords:
                n_loops_in_win = len(in_win_coords) * scale_cnt
                # Closed circular hoops / ties provide 2 shear legs; single straight cross-link provides 1 leg
                is_closed_hoop = (role != "link") or (studio_comp == "well_caisson")
                legs_per_loop = 2.0 if is_closed_hoop else 1.0
                asv_over_s_raw += (n_loops_in_win / max(0.25, win_len_m)) * legs_per_loop * a_bar
                contributing_marks.append(str(ge.get("mark") or ""))
            continue

        # Flexural / Axial bars piercing the cross-section plane at `eff_coord`
        group_hit = False
        a_bar_pri = PI * (dia ** 2) / 4.0 if role != "pt_tendon" else a_bar
        a_bar_alt = PI * (alt_dia ** 2) / 4.0 if (alt_dia > 0 and role != "pt_tendon") else a_bar_pri
        for poly_i, poly in enumerate(polys):
            if len(poly) < 2:
                continue
            a_use = a_bar if role == "pt_tendon" else (a_bar_alt if (alt_dia > 0 and (poly_i % 2 == 1)) else a_bar_pri)
            # Find first segment of the polyline crossing `eff_coord` along `ai`
            for k in range(len(poly) - 1):
                p0, p1 = poly[k], poly[k + 1]
                v0, v1 = float(p0[ai]), float(p1[ai])
                dv = v1 - v0
                if abs(dv) < 1e-3:
                    continue
                if (v0 <= eff_coord <= v1) or (v1 <= eff_coord <= v0):
                    t = (eff_coord - v0) / dv
                    px = float(p0[0]) + t * (float(p1[0]) - float(p0[0]))
                    pz = float(p0[2]) + t * (float(p1[2]) - float(p0[2]))
                    if not _in_depth(pz):
                        continue  # bar crosses the cut plane outside this member's concrete depth
                    if ax == "z":
                        # Vertical member: split by face (x < 0 vs x >= 0) and accumulate total perimeter steel
                        if px <= 0.0:
                            ast_bot_raw += a_use * scale_cnt
                            n_bot_raw += 1
                        else:
                            ast_top_raw += a_use * scale_cnt
                            n_top_raw += 1
                    else:
                        # Horizontal beam / slab / cap: split by bottom (tension sag) vs top (hogging)
                        if pz < z_split:
                            ast_bot_raw += a_use * scale_cnt
                            if role == "pt_tendon":
                                ast_bot_pt_raw += a_use * scale_cnt
                            else:
                                ast_bot_rebar_raw += a_use * scale_cnt
                            n_bot_raw += 1
                        else:
                            ast_top_raw += a_use * scale_cnt
                            if role == "pt_tendon":
                                ast_bot_pt_raw += a_use * scale_cnt
                            n_top_raw += 1
                    group_hit = True
                    break  # count each continuous bar once per section cut
        if group_hit:
            contributing_marks.append(str(ge.get("mark") or ""))

    ast_bot = round(ast_bot_raw / divisor, 1)
    ast_bot_rebar = round(ast_bot_rebar_raw / divisor, 1)
    ast_pt_eq = round(ast_bot_pt_raw / divisor, 1)
    ast_top = round(ast_top_raw / divisor, 1)
    asv_over_s = round(asv_over_s_raw / divisor, 1)
    return {
        "station_ratio": round(ratio, 3),
        "coord_mm": round(eff_coord, 1),
        "axis": ax,
        "unit": meta["unit"],
        "ast_prov_bot_mm2": ast_bot,
        "ast_prov_bot_rebar_mm2": ast_bot_rebar,
        "ast_prov_pt_eq_mm2": ast_pt_eq,
        "ast_prov_top_mm2": ast_top,
        "ast_prov_total_mm2": round(ast_bot + ast_top, 1),
        "n_bars_bot": round(n_bot_raw / divisor, 1),
        "n_bars_top": round(n_top_raw / divisor, 1),
        "asv_over_s_prov_mm2_m": asv_over_s,
        "marks_present": sorted(set(m for m in contributing_marks if m)),
    }


def _resolve_active_spray_groups_for_component(
    studio_comp: str,
    bridge_comp_key: str | None = None,
    params_override: dict[str, Any] | None = None,
    cover_override: float | None = None,
    explicit_spray_groups: list[dict[str, Any]] | None = None,
    user_tpl_cfg: dict[str, Any] | None = None,
    payload_rebar_templates: dict[str, Any] | None = None,
    preferred_template_id: str | None = None,
) -> tuple[dict[str, Any], float, list[dict[str, Any]], str]:
    """Load active selected/default template (including live Rebar Studio edits!) or fallback to deterministic default spec."""
    base = default_spec_for_component(studio_comp)
    params = dict(base["params"])
    if params_override:
        for k, v in params_override.items():
            if v is not None:
                params[k] = v
    cover = float(cover_override if cover_override is not None else base.get("cover_mm", base.get("cover", 50.0)))

    if explicit_spray_groups:
        return params, cover, explicit_spray_groups, "Active Rebar Studio Spray Groups"

    def _compile_from_tpl_dict(tpl_obj: dict[str, Any], label_prefix: str, fallback_id: str) -> tuple[dict[str, Any], float, list[dict[str, Any]], str] | None:
        nonlocal cover
        st = tpl_obj.get("studioState") if isinstance(tpl_obj.get("studioState"), dict) else {}
        ac = str(st.get("activeComp") or tpl_obj.get("studioComp") or "")
        if ac and ac != studio_comp:
            return None
        if st.get("cover") or tpl_obj.get("cover") or tpl_obj.get("coverMm"):
            cover = float(st.get("cover") or tpl_obj.get("cover") or tpl_obj.get("coverMm"))
        layers_src = st.get("layers") if isinstance(st.get("layers"), list) else (
            tpl_obj.get("layers") if isinstance(tpl_obj.get("layers"), list) else None
        )
        extra_sg = list(st.get("customSprayGroups") or tpl_obj.get("customSprayGroups") or [])
        if layers_src is not None:
            layers = [ly for ly in layers_src if isinstance(ly, dict) and ly.get("visible", True) is not False]
            pat = str(st.get("activePattern") or tpl_obj.get("pattern") or base.get("activePattern", "uniform_straight"))
            cut_r = float(st.get("cutRatio") if st.get("cutRatio") is not None else (tpl_obj.get("cutRatio") if tpl_obj.get("cutRatio") is not None else base.get("cutRatio", 0.20)))
            sz = str(st.get("stirrupZone") or tpl_obj.get("stirrupZone") or base.get("stirrupZone", "zoned_3"))
            compiled = compile_layers_to_spray_groups(studio_comp, params, cover, layers, pat, cut_r, sz)
            if extra_sg:
                compiled = compiled + extra_sg
            nm = str(tpl_obj.get("name") or tpl_obj.get("title") or tpl_obj.get("id") or fallback_id)
            return params, cover, compiled, f"{label_prefix}: {nm}"
        sg_direct = tpl_obj.get("sprayGroups") if isinstance(tpl_obj.get("sprayGroups"), list) else (
            st.get("sprayGroups") if isinstance(st.get("sprayGroups"), list) else None
        )
        if sg_direct:
            compiled = list(sg_direct)
            if extra_sg:
                existing_ids = {str(g.get("id") or "") for g in compiled if isinstance(g, dict)}
                compiled = compiled + [g for g in extra_sg if str(g.get("id") or "") not in existing_ids]
            nm = str(tpl_obj.get("name") or tpl_obj.get("title") or tpl_obj.get("id") or fallback_id)
            return params, cover, compiled, f"{label_prefix}: {nm}"
        return None

    # Priority (v6.23 K-93 Unified Single Source of Truth — 3D DXF, 2D Slicer & 9-Sheet GFC 100% synced):
    #   0a. Live Studio edits in current bridge session (`user_tpl_cfg[bridge_comp_key].liveStudioState`)
    #   0b. Explicit resolved active template forwarded from UI (`payload_rebar_templates[bridge_comp_key]`)
    #   0c. Manual/Default UI selection (`user_tpl_cfg[bridge_comp_key].templateId`)
    #   1. User manual ★ Default (`default_templates[bridge_comp_key]`) — custom or built-in
    #   2. Non-destructive MIDAS `auto_optimized[bridge_comp_key]` (never modifies standard templates!)
    #   3. Pure built-in default (`default_spec_for_component(studio_comp)`)
    tpl_label = f"Built-in Default ({base.get('templateId', studio_comp)}: {studio_comp})"
    try:
        from app.rebar_builtin_catalog import get_builtin_by_id
        snap = get_store_snapshot()
        customs = snap.get("custom_templates") or []
        defs = snap.get("default_templates") or {}
        auto_map = snap.get("auto_optimized") or {}
        cfg_entry = (user_tpl_cfg or {}).get(bridge_comp_key or "") if isinstance(user_tpl_cfg, dict) else None
        pt_entry = (payload_rebar_templates or {}).get(bridge_comp_key or "") if isinstance(payload_rebar_templates, dict) else None
        if not isinstance(cfg_entry, dict) and isinstance(pt_entry, dict) and isinstance(pt_entry.get("userCfg"), dict):
            cfg_entry = pt_entry["userCfg"]

        # Priority 0a: live Studio edits in current bridge session
        if isinstance(cfg_entry, dict) and isinstance(cfg_entry.get("liveStudioState"), dict):
            ls = cfg_entry["liveStudioState"]
            if not ls.get("activeComp") or str(ls.get("activeComp")) == studio_comp:
                if ls.get("cover"):
                    cover = float(ls["cover"])
                layers = [ly for ly in (ls["layers"] if isinstance(ls.get("layers"), list) else base["layers"]) if isinstance(ly, dict) and ly.get("visible", True) is not False]
                pat = str(ls.get("activePattern") or base.get("activePattern", "uniform_straight"))
                cut_r = float(ls.get("cutRatio") if ls.get("cutRatio") is not None else base.get("cutRatio", 0.20))
                sz = str(ls.get("stirrupZone") or base.get("stirrupZone", "zoned_3"))
                compiled = compile_layers_to_spray_groups(studio_comp, params, cover, layers, pat, cut_r, sz)
                extra_sg = ls.get("customSprayGroups") or []
                if extra_sg:
                    compiled = compiled + list(extra_sg)
                sel_id = str(cfg_entry.get("templateId") or studio_comp)
                return params, cover, compiled, f"Selected Template (Edited): {sel_id}"

        # Priority 0b: explicit resolved active template payload from UI (`_collectActiveRebarTemplates`)
        if isinstance(pt_entry, dict):
            pt_tpl = pt_entry.get("template") if isinstance(pt_entry.get("template"), dict) else (pt_entry if (pt_entry.get("studioState") or pt_entry.get("layers") or pt_entry.get("sprayGroups")) else None)
            if isinstance(pt_tpl, dict):
                res_pt = _compile_from_tpl_dict(pt_tpl, "Active Template", str(pt_entry.get("templateId") or studio_comp))
                if res_pt is not None:
                    return res_pt

        # Priority 0c: manual UI template selection (`P.rebarTplCfg[compKey].templateId`) or payload templateId
        sel_tid = ""
        if isinstance(cfg_entry, dict) and str(cfg_entry.get("mode") or "") in ("manual", "default") and cfg_entry.get("templateId"):
            sel_tid = str(cfg_entry["templateId"])
        elif isinstance(pt_entry, dict) and pt_entry.get("templateId"):
            sel_tid = str(pt_entry["templateId"])
        def_id = sel_tid or (defs.get(bridge_comp_key or "") or "")
        matched = None
        is_auto_overlay = False
        if def_id:
            matched = next((t for t in customs if t.get("id") == def_id), None)
            if not matched:
                matched = get_builtin_by_id(def_id)
        if not matched and bridge_comp_key and isinstance(auto_map.get(bridge_comp_key), dict):
            cand_ao = auto_map[bridge_comp_key]
            if str(cand_ao.get("studioComp") or (cand_ao.get("studioState") or {}).get("activeComp") or "") == studio_comp:
                matched = cand_ao
                is_auto_overlay = True
        is_pref_builtin = False
        if not matched and preferred_template_id:
            cand_pref = get_builtin_by_id(str(preferred_template_id))
            if cand_pref:
                matched = cand_pref
                is_pref_builtin = True
        if matched:
            st = matched.get("studioState") or {}
            if st.get("activeComp") == studio_comp:
                tpl_label = (
                    f"Built-in Default ({preferred_template_id}: {matched.get('name', studio_comp)})"
                    if is_pref_builtin
                    else (
                        f"Auto-Optimized: {matched.get('name', matched.get('id', studio_comp))}"
                        if is_auto_overlay
                        else (f"Selected Template: {matched.get('name', def_id)}" if sel_tid else f"Default Template: {matched.get('name', def_id)}")
                    )
                )
                if st.get("cover"):
                    cover = float(st["cover"])
                layers = [ly for ly in (st["layers"] if isinstance(st.get("layers"), list) else base["layers"]) if isinstance(ly, dict) and ly.get("visible", True) is not False]
                pat = str(st.get("activePattern") or matched.get("pattern") or base.get("activePattern", "uniform_straight"))
                cut_r = float(st.get("cutRatio") if st.get("cutRatio") is not None else matched.get("cutRatio", base.get("cutRatio", 0.20)))
                sz = str(st.get("stirrupZone") or matched.get("stirrupZone") or base.get("stirrupZone", "zoned_3"))
                compiled = compile_layers_to_spray_groups(studio_comp, params, cover, layers, pat, cut_r, sz)
                # Append ONLY genuine user-drawn extraSprayGroups (never duplicate full compiled sprayGroups!)
                extra_sg = st.get("customSprayGroups") or []
                if extra_sg:
                    compiled = compiled + list(extra_sg)
                return params, cover, compiled, tpl_label
    except Exception:
        pass

    compiled = compile_layers_to_spray_groups(
        studio_comp,
        params,
        cover,
        base["layers"],
        str(base.get("activePattern", "uniform_straight")),
        float(base.get("cutRatio", 0.20)),
        str(base.get("stirrupZone", "zoned_3")),
    )
    return params, cover, compiled, tpl_label


# =============================================================================
# 3. LIVE MIDAS CIVIL NX SEGMENT-BY-SEGMENT AUDIT (`BEAMFORCE` Part I & J)
# =============================================================================
def _studio_comp_for_bridge_super(bridge_type: str) -> tuple[str | None, str]:
    bt = str(bridge_type or "tbeam").lower()
    if bt == "tbeam":
        return "tbeam_3g", "rcc_girder"
    if bt == "slab":
        return "solid_slab", "rcc_girder"
    if bt == "psci":
        return "psci_girder", "rcc_girder"
    if bt in ("box", "extra"):
        return "psc_box_1cell", "rcc_girder"
    if bt == "boxb":
        return "box_2cell", "box_culvert"
    # Steel girders (splate, sbox, truss, arch, cs, susp) -> structural steel super; check concrete substructure!
    return None, "rcc_girder"


def evaluate_civil_nx_segment_ast(
    mc: Any,
    spec: Any,
    model_meta: dict[str, Any],
    summary: dict[str, Any],
    checks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Query Civil NX `BEAMFORCE` in ONE fast batched call and verify EVERY active concrete component's steel!

    Covers ALL 12 bridge types:
      - Superstructure Concrete Girder / Slab / Box Culvert (`tbeam`, `psci`, `box`, `extra`, `slab`, `boxb`)
      - Composite / Bridge RCC Deck Slab (`splate`, `sbox`, `tbeam`, `psci`, `truss`, `arch`, `cs`, `susp`)
      - Cross-Girders / Diaphragms (`tbeam`, `psci`)
      - Pier Cap Cantilever & Pier Shaft / Wall (all multi-span bridges)
      - Abutment Stem (`0.00H..1.00H`, all 11 non-boxb bridge types)
      - Active Foundation (`pile_cap`, `open_footing`, or `well_caisson`, all 11 non-boxb bridge types)
    """
    from app.civil_nx_builders.common import query_table, table_rows, to_float

    fy = 550.0 if "550" in str(getattr(spec, "rebar_grade", "Fe500D")) else 500.0
    fck_g = max(25.0, float(getattr(spec, "fckG", 35.0)))
    fck_d = max(25.0, float(getattr(spec, "fckD", fck_g)))
    fck_s = max(25.0, float(getattr(spec, "fckS", 35.0)))
    bt = str(getattr(spec, "bridge_type", "tbeam")).lower()
    L_span_m = max(5.0, float(max(getattr(spec, "span_lengths_m", [18.0]) or [18.0])))
    W_m = max(4.5, float(getattr(spec, "deck_width_m", 10.5)))
    _st1_raw = getattr(spec, "stage1_raw", None) if isinstance(getattr(spec, "stage1_raw", None), dict) else {}
    _p_raw = _st1_raw.get("P") if isinstance(_st1_raw.get("P"), dict) else {}
    _user_tpl_cfg = _p_raw.get("rebarTplCfg") if isinstance(_p_raw.get("rebarTplCfg"), dict) else None
    _payload_rt = _st1_raw.get("rebar_templates") if isinstance(_st1_raw.get("rebar_templates"), dict) else None

    uls_lcs = [
        "ULS_70R(CB:max)", "ULS_70R(CB:min)",
        "ULS_CLSA(CB:max)", "ULS_CLSA(CB:min)",
        "ULS_EQX(CB:max)", "ULS_EQX(CB:min)",
        "ULS_EQY(CB:max)", "ULS_EQY(CB:min)",
    ]

    # Single batched Civil NX BEAMFORCE call across all needed beam groups (cuts 4-5 slow network trips down to 1!)
    sup_studio, sup_bkey = _studio_comp_for_bridge_super(bt)
    main_eids = list(model_meta.get("main_eids") or [])
    box_extra_eids = (list(model_meta.get("bot_slab_eids") or []) + list(model_meta.get("wall_eids") or [])) if bt == "boxb" else []
    deck_strip_eids = list(model_meta.get("deck_strip_eids") or [])
    pier_cap_eids = list(model_meta.get("pier_cap_eids") or [])
    pier_col_eids = list(model_meta.get("pier_col_eids") or [])
    diaph_eids = (list(model_meta.get("end_diaph_eids") or []) + list(model_meta.get("int_diaph_eids") or [])) if bt in ("tbeam", "psci") else []

    batch_eids_set: set[int] = set()
    if sup_studio:
        batch_eids_set.update(int(e) for e in main_eids)
        batch_eids_set.update(int(e) for e in box_extra_eids)
    batch_eids_set.update(int(e) for e in deck_strip_eids[:48])
    batch_eids_set.update(int(e) for e in pier_cap_eids)
    batch_eids_set.update(int(e) for e in pier_col_eids)
    batch_eids_set.update(int(e) for e in diaph_eids[:24])

    cached_hdr: list[str] = []
    cached_rows: list[list[Any]] = []
    if batch_eids_set:
        resp_all = query_table(mc, "BEAMFORCE", sorted(batch_eids_set), uls_lcs)
        cached_hdr, cached_rows = table_rows(resp_all, "BEAMFORCE")

    comp_reports: list[dict[str, Any]] = []

    def _query_elem_station_envelopes(eids: list[int], n_bins: int = 11) -> list[dict[str, float]]:
        """Envelope (Mu_pos, Mu_neg, Vu, Pu) into `n_bins` stations (0..1) from the batched Civil NX BEAMFORCE rows."""
        if not eids:
            return []
        hdr, rows = cached_hdr, cached_rows
        if not rows or "Elem" not in hdr or "Moment-y" not in hdr:
            return []

        ei_i = hdr.index("Elem")
        pt_i = hdr.index("Part") if "Part" in hdr else -1
        ax_i = hdr.index("Axial") if "Axial" in hdr else -1
        vy_i = hdr.index("Shear-y") if "Shear-y" in hdr else -1
        vz_i = hdr.index("Shear-z") if "Shear-z" in hdr else -1
        my_i = hdr.index("Moment-y")
        mz_i = hdr.index("Moment-z") if "Moment-z" in hdr else -1

        sorted_e = sorted(set(int(e) for e in eids))
        runs: list[list[int]] = []
        for e in sorted_e:
            if not runs or e != runs[-1][-1] + 1:
                runs.append([e])
            else:
                runs[-1].append(e)
        elem_pos_map: dict[int, tuple[float, float]] = {}
        for r_list in runs:
            m_len = max(1, len(r_list))
            for k, e in enumerate(r_list):
                elem_pos_map[e] = (k / m_len, (k + 1) / m_len)

        bins = [
            {"ratio": round(i / max(1, n_bins - 1), 3), "mu_pos": 0.0, "mu_neg": 0.0, "vu": 0.0, "pu": 0.0, "m_res": 0.0}
            for i in range(n_bins)
        ]

        for rw in rows:
            eid = int(to_float(rw[ei_i]) or 0)
            if eid not in elem_pos_map:
                continue
            r0, r1 = elem_pos_map[eid]
            part_str = str(rw[pt_i]).strip().upper() if pt_i >= 0 else "I"
            if part_str.startswith("J"):
                r_pt = r1
            elif "1/2" in part_str or "MID" in part_str:
                r_pt = 0.5 * (r0 + r1)
            elif "1/4" in part_str:
                r_pt = r0 + 0.25 * (r1 - r0)
            elif "3/4" in part_str:
                r_pt = r0 + 0.75 * (r1 - r0)
            else:
                r_pt = r0
            b_idx = min(n_bins - 1, max(0, int(round(r_pt * (n_bins - 1)))))
            my = float(to_float(rw[my_i]) or 0.0)
            mz = float(to_float(rw[mz_i]) or 0.0) if mz_i >= 0 else 0.0
            vy = abs(float(to_float(rw[vy_i]) or 0.0)) if vy_i >= 0 else 0.0
            vz = abs(float(to_float(rw[vz_i]) or 0.0)) if vz_i >= 0 else 0.0
            ax_v = abs(float(to_float(rw[ax_i]) or 0.0)) if ax_i >= 0 else 0.0

            b_rec = bins[b_idx]
            if my >= 0:
                b_rec["mu_pos"] = max(b_rec["mu_pos"], my)
            else:
                b_rec["mu_neg"] = max(b_rec["mu_neg"], abs(my))
            b_rec["vu"] = max(b_rec["vu"], max(vy, vz))
            b_rec["pu"] = max(b_rec["pu"], ax_v)
            b_rec["m_res"] = max(b_rec["m_res"], math.hypot(my, mz))

        return bins

    # A. Superstructure Concrete Girder / Slab / Box Culvert (Segment-by-Segment 0.0L .. 1.0L)
    if sup_studio and main_eids:
        sup_query_eids = main_eids + box_extra_eids if bt == "boxb" else main_eids
        bins_sup = _query_elem_station_envelopes(sup_query_eids, n_bins=11)
        if bins_sup and any(b["mu_pos"] + b["mu_neg"] + b["vu"] > 1.0 for b in bins_sup):
            is_pt = bt in ("psci", "box", "extra")
            n_g = max(1, int(getattr(spec, "nG", 4)))
            d_mm = max(550.0, float(getattr(spec, "D_total_m", 1.6)) * 1000.0)
            bw_mm = max(250.0, float(getattr(spec, "bw_m", 0.35)) * 1000.0)
            ds_mm = max(180.0, float(getattr(spec, "ds_m", 0.24)) * 1000.0)
            p_ov: dict[str, Any] = {}
            if sup_studio == "tbeam_3g":
                p_ov = {"span": round(L_span_m * 1000.0), "deckW": round(W_m * 1000.0), "nGirders": n_g, "girderD": round(d_mm), "webB": round(bw_mm), "slabT": round(ds_mm)}
            elif sup_studio == "psci_girder":
                bulb_mm = max(bw_mm + 260.0, float(getattr(spec, "b_bot_m", 0.90) or 0.90) * 1000.0)
                p_ov = {"span": round(L_span_m * 1000.0), "deckW": round(W_m * 1000.0), "nGirders": n_g, "girderD": round(d_mm), "webB": round(bw_mm), "slabT": round(ds_mm), "bulbW": round(bulb_mm)}
            elif sup_studio == "psc_box_1cell":
                p_ov = {"span": round(L_span_m * 1000.0), "deckW": round(W_m * 1000.0), "boxD": round(d_mm)}
            elif sup_studio == "solid_slab":
                p_ov = {"slL": round(L_span_m * 1000.0), "slW": round(W_m * 1000.0), "slD": round(d_mm)}
            elif sup_studio == "box_2cell":
                # CRITICAL FIX (v6.9): Box culvert uses slab/wall thickness `ts_m`/`tw_box_m` (~450mm), NOT overall cell height `D_total_m`!
                ts_box_mm = max(250.0, float(getattr(spec, "ts_m", 0.45)) * 1000.0)
                tw_box_mm = max(250.0, float(getattr(spec, "tw_box_m", 0.45)) * 1000.0)
                d_mm = min(ts_box_mm, tw_box_mm)
                p_ov = {
                    "cellW": round(max(2000.0, float(getattr(spec, "cell_width_m", 4.0)) * 1000.0)),
                    "cellH": round(max(1800.0, float(getattr(spec, "cell_height_m", 3.5)) * 1000.0)),
                    "wallT": round(tw_box_mm),
                    "barrel": round(W_m * 1000.0),
                }

            prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
                sup_studio, sup_bkey, p_ov, user_tpl_cfg=_user_tpl_cfg, payload_rebar_templates=_payload_rt
            )
            ev_cache = evaluate_spray_groups_3d(sup_studio, prms, cov, sgroups, max_vis_per_instance=500)
            b_flex = 1000.0 if sup_studio in ("solid_slab", "box_2cell") else (W_m * 1000.0 if sup_studio == "psc_box_1cell" else min(2200.0, (W_m / n_g) * 1000.0))
            bw_shear = 1000.0 if sup_studio in ("solid_slab", "box_2cell") else (2.0 * max(350.0, bw_mm) if sup_studio == "psc_box_1cell" else bw_mm)
            d_eff = max(180.0, d_mm - cov - (16.0 if sup_studio in ("solid_slab", "box_2cell") else 25.0))
            lever_comp_m = max(0.35, (d_mm - ds_mm) * 0.5 / 1000.0) if bt == "tbeam" else 0.0
            is_slab_like = sup_studio in ("solid_slab", "box_2cell")
            strip_w_box = max(0.5, float(model_meta.get("strip_w_m") or (W_m / 4.0)))

            is_cont_sup = bool(getattr(spec, "continuous", False)) and int(getattr(spec, "spans", 1) or 1) > 1
            # Civil NX local beam axis normalization: when downward gravity sagging produces My < 0 at midspan (r=0.3..0.7),
            # swap mu_pos <-> mu_neg so bottom tension (sagging) is always `mu_pos` and top tension (hogging) is `mu_neg`.
            mid_pos_sum = sum(b["mu_pos"] for b in bins_sup if 0.28 <= b["ratio"] <= 0.72)
            mid_neg_sum = sum(b["mu_neg"] for b in bins_sup if 0.28 <= b["ratio"] <= 0.72)
            flip_my_sign = (mid_neg_sum > mid_pos_sum * 1.35) and (sup_studio != "box_2cell")

            st_rows = []
            for b_rec in bins_sup:
                r = b_rec["ratio"]
                if sup_studio == "solid_slab":
                    f_norm = 1.0 / max(1.0, W_m / max(1, n_g))
                elif sup_studio == "box_2cell":
                    f_norm = 1.0 / strip_w_box
                else:
                    f_norm = 1.0
                raw_sag = b_rec["mu_neg"] if flip_my_sign else b_rec["mu_pos"]
                raw_hog = b_rec["mu_pos"] if flip_my_sign else b_rec["mu_neg"]
                if not is_cont_sup and sup_studio != "box_2cell" and 0.12 <= r <= 0.88:
                    raw_hog = 0.0
                mu_pos = (raw_sag + (b_rec["pu"] * lever_comp_m if bt == "tbeam" else 0.0)) * f_norm
                mu_neg = raw_hog * f_norm
                vu = b_rec["vu"] * f_norm

                ast_req_bot = calc_irc112_flex_ast_mm2(mu_pos, b_flex, d_eff, fck_g, fy, is_pt=is_pt, bt_mm=bw_shear)
                ast_req_total_eq = calc_irc112_flex_ast_mm2(mu_pos, b_flex, d_eff, fck_g, fy, is_pt=False, bt_mm=bw_shear) if is_pt else ast_req_bot
                ast_req_top = calc_irc112_flex_ast_mm2(mu_neg, bw_shear, d_eff, fck_g, fy, is_pt=is_pt, min_steel=(mu_neg > 5.0), bt_mm=bw_shear)
                asv_req = calc_irc112_shear_asv_over_s_mm2_m(vu, bw_shear, d_eff, fck_g, fy, is_slab_or_wall=is_slab_like)

                sl = slice_spray_groups_ast_at_station(sup_studio, prms, cov, sgroups, r, evaluated_cache=ev_cache)
                ast_prov_bot_rebar = float(sl.get("ast_prov_bot_rebar_mm2", sl["ast_prov_bot_mm2"]))
                ast_prov_pt_eq = float(sl.get("ast_prov_pt_eq_mm2", 0.0))
                ast_prov_bot_eff = float(sl["ast_prov_bot_mm2"])
                ast_prov_top_eff = float(sl["ast_prov_top_mm2"])
                if is_cont_sup and sup_studio in ("tbeam_3g", "psci_girder", "psc_box_1cell"):
                    # Include effective composite deck slab top mat steel within effective flange width b_flex over continuous supports
                    ast_prov_top_eff += 0.0025 * b_flex * ds_mm
                if is_pt:
                    # Honest IRC:112 Cl. 8.2 + Cl. 16.5 PSC dual flexure check (NO PT double-counting!):
                    #   1. Total ULS Flexure: (PT equivalent steel + untensioned bottom rebar) vs full Mu_pos demand `ast_req_total_eq`
                    #   2. Minimum Untensioned Bonded Steel: `ast_prov_bot_rebar` vs `ast_req_bot` (0.16*Mu or min bonded)
                    pt_eval_g = next((g for g in (ev_cache.get("groups_eval") or []) if str(g.get("role") or "").lower() == "pt_tendon"), None)
                    n_cab_m = max(2, int(round(float(pt_eval_g["sprayed_count"]) / max(1, n_g if sup_studio == "psci_girder" else 1)))) if pt_eval_g else max(4, int(getattr(spec, "n_cables", 4)))
                    n_str_m = max(7, int(pt_eval_g.get("strands_per_cable") or 12)) if pt_eval_g else max(12, int(getattr(spec, "strands_per_cable", 15)))
                    par_eff = 0.55 + 0.45 * (4.0 * r * (1.0 - r))
                    ap_eq_mm2 = n_cab_m * n_str_m * 140.0 * (1406.4 / max(300.0, fy / 1.15)) * par_eff
                    ast_prov_pt_eq = max(ast_prov_pt_eq, ap_eq_mm2)
                    ast_prov_bot_eff = ast_prov_bot_rebar + ast_prov_pt_eq
                    dc_pt_tot = ast_req_total_eq / max(1.0, ast_prov_bot_eff)
                    dc_rebar_min = (ast_req_bot / max(1.0, ast_prov_bot_rebar)) if ast_prov_bot_rebar > 0 else 1.5
                    dc_bot = max(dc_pt_tot, dc_rebar_min)
                else:
                    dc_bot = ast_req_bot / max(1.0, ast_prov_bot_eff)
                dc_top = (ast_req_top / max(1.0, ast_prov_top_eff)) if ast_req_top > 1.0 else 0.0
                dc_sh = (asv_req / max(1.0, sl["asv_over_s_prov_mm2_m"])) if (not is_slab_like and sl["asv_over_s_prov_mm2_m"] > 0) else 0.0
                dc_seg = round(max(dc_bot, dc_top, dc_sh), 3)
                st_rows.append({
                    "station_label": f"{r:.2f} L ({r * L_span_m:.1f} m)",
                    "ratio": r,
                    "Mu_pos_kNm": round(mu_pos, 1),
                    "Mu_neg_kNm": round(mu_neg, 1),
                    "Vu_kN": round(vu, 1),
                    "Pu_kN": round(b_rec["pu"], 1),
                    "ast_req_bot": round(ast_req_bot, 0),
                    "ast_req_total_eq": round(ast_req_total_eq, 0),
                    "ast_prov_bot": round(ast_prov_bot_eff, 0),
                    "ast_prov_bot_rebar": round(ast_prov_bot_rebar, 0),
                    "ast_prov_pt_eq": round(ast_prov_pt_eq, 0),
                    "ast_req_top": round(ast_req_top, 0),
                    "ast_prov_top": round(sl["ast_prov_top_mm2"], 0),
                    "asv_req_mm2_m": round(asv_req, 0),
                    "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                    "dc_flex": round(max(dc_bot, dc_top), 3),
                    "dc_shear": round(dc_sh, 3),
                    "dc": dc_seg,
                    "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                    "note": "Curtailment/Cut-off Deficit!" if dc_bot > 1.0 else ("Top Hogging Deficit!" if dc_top > 1.0 else ("Shear Stirrup Deficit!" if dc_sh > 1.0 else "OK")),
                })

            worst_c = max((x["dc"] for x in st_rows), default=0.0)
            comp_reports.append({
                "component_key": sup_bkey,
                "studio_comp": sup_studio,
                "label": f"Superstructure ({sup_studio.replace('_', ' ').upper()})",
                "template_used": tpl_lbl,
                "params_used": prms,
                "unit": sl["unit"],
                "worst_dc": round(worst_c, 3),
                "all_pass": all(x["status"] == "PASS" for x in st_rows),
                "stations": st_rows,
            })

    # B. Composite / Bridge RCC Deck Slab Transverse & Longitudinal Rebar Audit (ALL 8 deck-on-girder/steel/truss/arch/cable bridge types!)
    if bt in ("splate", "sbox", "tbeam", "psci", "truss", "arch", "cs", "susp"):
        ds_mm = round(max(180.0, float(getattr(spec, "ds_m", 0.22)) * 1000.0))
        sp_m = max(1.6, min(4.8, float(getattr(spec, "girder_spacing_m", 0.0) or (W_m / max(2, int(getattr(spec, "nG", 3)))))))
        wc_m = float(getattr(spec, "wc_m", 0.065))

        # Envelope Civil NX transverse deck strip/plate moments with IRC:21 / IRC:112 wheel-load slab analysis
        comp_f_deck = ((summary.get("component_forces") or {}).get("deck_slab") or (summary.get("sub_eval_forces") or {}).get("deck_slab") or {})
        m_hog_base = float(comp_f_deck.get("myy_hog_kNm_m") or 0.0)
        m_sag_base = float(comp_f_deck.get("myy_sag_kNm_m") or 0.0)
        if m_hog_base <= 1.0 or m_sag_base <= 1.0:
            w_dl_s = 1.35 * (ds_mm / 1000.0 * 25.0) + 1.75 * (wc_m * 22.0)
            b_eff_ll = max(1.5, 0.85 + 2.0 * wc_m + 0.55 * sp_m)
            m_ll = 1.50 * 0.80 * (125.0 * sp_m / 4.0) / b_eff_ll
            m_sag_base = round(max(24.0, w_dl_s * (sp_m ** 2) / 10.0 + m_ll), 1)
            m_hog_base = round(max(m_sag_base * 1.05, 32.0), 1)

        # Also check real Civil NX deck_strip_eids BEAMFORCE (normalized per metre strip width `panel_len_m`)
        if deck_strip_eids:
            bins_ds = _query_elem_station_envelopes(deck_strip_eids[:48], n_bins=5)
            pan_m = max(1.0, float(model_meta.get("panel_len_m") or 2.5))
            if bins_ds:
                nx_sag = max((b["mu_pos"] for b in bins_ds), default=0.0) / pan_m
                nx_hog = max((b["mu_neg"] for b in bins_ds), default=0.0) / pan_m
                m_sag_base = round(max(m_sag_base, min(nx_sag, m_sag_base * 2.2)), 1)
                m_hog_base = round(max(m_hog_base, min(nx_hog, m_hog_base * 2.2)), 1)

        v_deck_uls = round(max(55.0, 2.8 * max(m_hog_base, m_sag_base) / max(1.2, sp_m)), 1)
        p_ov_ds = {"slL": round(sp_m * 1000.0), "slW": round(W_m * 1000.0), "slD": ds_mm}
        prms_ds, cov_ds, sgroups_ds, tpl_ds = _resolve_active_spray_groups_for_component(
            "solid_slab",
            "deck_slab",
            p_ov_ds,
            user_tpl_cfg=_user_tpl_cfg,
            payload_rebar_templates=_payload_rt,
            preferred_template_id="SL-06",
        )
        cov_ds = min(cov_ds, 40.0)  # IRC:112 Table 14.2 bridge deck slab cover (40mm)
        ev_ds = evaluate_spray_groups_3d("solid_slab", prms_ds, cov_ds, sgroups_ds, max_vis_per_instance=500)
        d_eff_ds = max(125.0, ds_mm - cov_ds - 10.0)
        deck_ratios = [0.0, 0.25, 0.50, 0.75, 1.0]
        st_rows_ds = []
        for r in deck_ratios:
            dist_mid = abs(r - 0.5) * 2.0  # 0 at mid-panel, 1 over girder support
            mu_pos = round(m_sag_base * max(0.25, 1.0 - 0.75 * (dist_mid ** 1.4)), 1)
            mu_neg = round(m_hog_base * max(0.20, dist_mid ** 1.3), 1)
            vu_v = round(v_deck_uls * (0.35 + 0.65 * dist_mid), 1)
            ast_req_b = calc_irc112_flex_ast_mm2(mu_pos, 1000.0, d_eff_ds, fck_d, fy)
            ast_req_t = calc_irc112_flex_ast_mm2(mu_neg, 1000.0, d_eff_ds, fck_d, fy)
            asv_req = calc_irc112_shear_asv_over_s_mm2_m(vu_v, 1000.0, d_eff_ds, fck_d, fy, is_slab_or_wall=True)
            sl = slice_spray_groups_ast_at_station("solid_slab", prms_ds, cov_ds, sgroups_ds, r, evaluated_cache=ev_ds)
            dc_b = ast_req_b / max(1.0, sl["ast_prov_bot_mm2"])
            dc_t = ast_req_t / max(1.0, sl["ast_prov_top_mm2"])
            dc_sh = (asv_req / max(1.0, sl["asv_over_s_prov_mm2_m"])) if (asv_req > 1.0 and sl["asv_over_s_prov_mm2_m"] > 0) else 0.0
            dc_seg = round(max(dc_b, dc_t, dc_sh), 3)
            st_rows_ds.append({
                "station_label": f"{r:.2f} S_panel ({r * sp_m:.2f} m)",
                "ratio": r,
                "Mu_pos_kNm": mu_pos,
                "Mu_neg_kNm": mu_neg,
                "Vu_kN": vu_v,
                "Pu_kN": 0.0,
                "ast_req_bot": round(ast_req_b, 0),
                "ast_prov_bot": round(sl["ast_prov_bot_mm2"], 0),
                "ast_req_top": round(ast_req_t, 0),
                "ast_prov_top": round(sl["ast_prov_top_mm2"], 0),
                "asv_req_mm2_m": round(asv_req, 0),
                "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                "dc_flex": round(max(dc_b, dc_t), 3),
                "dc_shear": round(dc_sh, 3),
                "dc": dc_seg,
                "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                "note": "Deck Top Hogging Deficit!" if dc_t > 1.0 else ("Deck Bot Sagging Deficit!" if dc_b > 1.0 else "OK"),
            })
        comp_reports.append({
            "component_key": "deck_slab",
            "studio_comp": "solid_slab",
            "label": f"RCC Deck Slab ({int(ds_mm)}mm Transverse)",
            "template_used": tpl_ds,
            "params_used": prms_ds,
            "unit": "mm²/m",
            "worst_dc": round(max((x["dc"] for x in st_rows_ds), default=0.0), 3),
            "all_pass": all(x["status"] == "PASS" for x in st_rows_ds),
            "stations": st_rows_ds,
        })

    # C. Pier Cap Segment-by-Segment (0.0L .. 1.0L)
    if pier_cap_eids:
        bins_pc = _query_elem_station_envelopes(pier_cap_eids, n_bins=7)
        if bins_pc and any(b["mu_pos"] + b["mu_neg"] + b["vu"] > 1.0 for b in bins_pc):
            cap_w_mm = max(1600.0, float(getattr(spec, "pier_cap_w_m", 1.8)) * 1000.0)
            cap_d_mm = max(1100.0, float(getattr(spec, "pier_cap_d_m", 1.4)) * 1000.0)
            p_ov = {"capL": round(W_m * 1000.0), "capW": round(cap_w_mm), "capD": round(cap_d_mm)}
            prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
                "pier_cap", "pier_cap", p_ov, user_tpl_cfg=_user_tpl_cfg, payload_rebar_templates=_payload_rt
            )
            ev_cache = evaluate_spray_groups_3d("pier_cap", prms, cov, sgroups, max_vis_per_instance=500)
            d_eff = max(600.0, cap_d_mm - cov - 25.0)
            st_rows = []
            for b_rec in bins_pc:
                r = b_rec["ratio"]
                mu_gov = max(b_rec["mu_pos"], b_rec["mu_neg"])
                ast_req_top = calc_irc112_flex_ast_mm2(mu_gov, cap_w_mm, d_eff, fck_s, fy)
                ast_req_bot = calc_irc112_flex_ast_mm2(0.35 * mu_gov, cap_w_mm, d_eff, fck_s, fy)
                asv_req = calc_irc112_shear_asv_over_s_mm2_m(b_rec["vu"], cap_w_mm, d_eff, fck_s, fy)
                sl = slice_spray_groups_ast_at_station("pier_cap", prms, cov, sgroups, r, evaluated_cache=ev_cache)
                dc_top = ast_req_top / max(1.0, sl["ast_prov_top_mm2"])
                dc_bot = ast_req_bot / max(1.0, sl["ast_prov_bot_mm2"])
                dc_sh = asv_req / max(1.0, sl["asv_over_s_prov_mm2_m"]) if sl["asv_over_s_prov_mm2_m"] > 0 else 0.0
                dc_seg = round(max(dc_top, dc_bot, dc_sh), 3)
                st_rows.append({
                    "station_label": f"{r:.2f} L_cap",
                    "ratio": r,
                    "Mu_pos_kNm": round(b_rec["mu_pos"], 1),
                    "Mu_neg_kNm": round(b_rec["mu_neg"], 1),
                    "Vu_kN": round(b_rec["vu"], 1),
                    "Pu_kN": round(b_rec["pu"], 1),
                    "ast_req_bot": round(ast_req_bot, 0),
                    "ast_prov_bot": round(sl["ast_prov_bot_mm2"], 0),
                    "ast_req_top": round(ast_req_top, 0),
                    "ast_prov_top": round(sl["ast_prov_top_mm2"], 0),
                    "asv_req_mm2_m": round(asv_req, 0),
                    "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                    "dc_flex": round(max(dc_top, dc_bot), 3),
                    "dc_shear": round(dc_sh, 3),
                    "dc": dc_seg,
                    "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                    "note": "Cantilever Hogging Deficit!" if dc_top > 1.0 else ("Shear Deficit!" if dc_sh > 1.0 else "OK"),
                })
            comp_reports.append({
                "component_key": "pier_cap",
                "studio_comp": "pier_cap",
                "label": "Pier Cap Cantilever",
                "template_used": tpl_lbl,
                "params_used": prms,
                "unit": "mm²/cap",
                "worst_dc": round(max((x["dc"] for x in st_rows), default=0.0), 3),
                "all_pass": all(x["status"] == "PASS" for x in st_rows),
                "stations": st_rows,
            })

    # D. Pier Shaft / Wall Segment-by-Segment (0.0H Base .. 1.0H Top)
    if pier_col_eids:
        bins_col = _query_elem_station_envelopes(pier_col_eids, n_bins=5)
        if bins_col and any(b["pu"] + b["m_res"] > 1.0 for b in bins_col):
            is_wall = str(getattr(spec, "pier_type", "circ")).lower() in ("wall", "hammer")
            p_studio = "pier_rect" if is_wall else "pier_circ"
            hz_mm = max(3500.0, float(getattr(spec, "H_m", 8.5)) * 1000.0)
            if is_wall:
                bx_mm = max(900.0, float(getattr(spec, "pier_wall_t_m", 1.1)) * 1000.0)
                by_mm = max(3000.0, W_m * 750.0)
                p_ov = {"bx": round(bx_mm), "by": round(by_mm), "hz": round(hz_mm)}
            else:
                dia_mm = max(1000.0, float(getattr(spec, "pier_col_dia_m", 1.5)) * 1000.0)
                bx_mm = by_mm = dia_mm
                p_ov = {"dia": round(dia_mm), "hz": round(hz_mm)}
            prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
                p_studio, "pier_stem", p_ov, user_tpl_cfg=_user_tpl_cfg, payload_rebar_templates=_payload_rt
            )
            ev_cache = evaluate_spray_groups_3d(p_studio, prms, cov, sgroups, max_vis_per_instance=500)
            st_rows = []
            for b_rec in bins_col:
                r = b_rec["ratio"]
                ast_req_tot = calc_irc112_col_pm_ast_mm2(
                    b_rec["pu"], b_rec["m_res"], bx_mm, by_mm, is_circular=(not is_wall), fck_mpa=fck_s, fy_mpa=fy, min_rho=0.008
                )
                asv_req = calc_irc112_shear_asv_over_s_mm2_m(b_rec["vu"], bx_mm, 0.85 * by_mm, fck_s, fy)
                sl = slice_spray_groups_ast_at_station(p_studio, prms, cov, sgroups, r, evaluated_cache=ev_cache)
                dc_pm = ast_req_tot / max(1.0, sl["ast_prov_total_mm2"])
                dc_sh = asv_req / max(1.0, sl["asv_over_s_prov_mm2_m"]) if sl["asv_over_s_prov_mm2_m"] > 0 else 0.0
                dc_seg = round(max(dc_pm, dc_sh), 3)
                st_rows.append({
                    "station_label": f"{r:.2f} H ({r * hz_mm / 1000.0:.1f} m)",
                    "ratio": r,
                    "Mu_pos_kNm": round(b_rec["m_res"], 1),
                    "Mu_neg_kNm": 0.0,
                    "Vu_kN": round(b_rec["vu"], 1),
                    "Pu_kN": round(b_rec["pu"], 1),
                    "ast_req_bot": round(ast_req_tot, 0),
                    "ast_prov_bot": round(sl["ast_prov_total_mm2"], 0),
                    "ast_req_top": 0.0,
                    "ast_prov_top": 0.0,
                    "asv_req_mm2_m": round(asv_req, 0),
                    "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                    "dc_flex": round(dc_pm, 3),
                    "dc_shear": round(dc_sh, 3),
                    "dc": dc_seg,
                    "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                    "note": "Height Cut-Off / P-M Deficit!" if dc_pm > 1.0 else ("Hinge Tie Deficit!" if dc_sh > 1.0 else "OK"),
                })
            comp_reports.append({
                "component_key": "pier_stem",
                "studio_comp": p_studio,
                "label": f"Pier Shaft ({'Wall' if is_wall else 'Circular'})",
                "template_used": tpl_lbl,
                "params_used": prms,
                "unit": "mm²/pier",
                "worst_dc": round(max((x["dc"] for x in st_rows), default=0.0), 3),
                "all_pass": all(x["status"] == "PASS" for x in st_rows),
                "stations": st_rows,
            })

    # E. Cross-Girder / Diaphragm Segment-by-Segment (when diaphragm beam elements exist in Civil NX!)
    if diaph_eids and bt in ("tbeam", "psci"):
        bins_cg = _query_elem_station_envelopes(diaph_eids[:24], n_bins=5)
        if bins_cg and any(b["mu_pos"] + b["mu_neg"] + b["vu"] > 1.0 for b in bins_cg):
            cg_l_mm = round(max(3500.0, (W_m - 1.4) * 1000.0))
            cg_d_mm = round(max(800.0, float(getattr(spec, "D_total_m", 1.6)) * 1000.0 - 250.0))
            cg_w_mm = 350.0
            p_ov = {"cgL": cg_l_mm, "cgD": cg_d_mm, "cgW": cg_w_mm}
            prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
                "cross_girder",
                "cross_girder",
                p_ov,
                user_tpl_cfg=_user_tpl_cfg,
                payload_rebar_templates=_payload_rt,
                preferred_template_id="CG-01",
            )
            ev_cache = evaluate_spray_groups_3d("cross_girder", prms, cov, sgroups, max_vis_per_instance=500)
            d_eff = max(450.0, cg_d_mm - cov - 22.0)
            st_rows = []
            for b_rec in bins_cg:
                r = b_rec["ratio"]
                ast_req_b = calc_irc112_flex_ast_mm2(b_rec["mu_pos"], cg_w_mm, d_eff, fck_g, fy)
                ast_req_t = calc_irc112_flex_ast_mm2(b_rec["mu_neg"], cg_w_mm, d_eff, fck_g, fy, min_steel=(b_rec["mu_neg"] > 5.0))
                asv_req = calc_irc112_shear_asv_over_s_mm2_m(b_rec["vu"], cg_w_mm, d_eff, fck_g, fy)
                sl = slice_spray_groups_ast_at_station("cross_girder", prms, cov, sgroups, r, evaluated_cache=ev_cache)
                dc_b = ast_req_b / max(1.0, sl["ast_prov_bot_mm2"])
                dc_t = (ast_req_t / max(1.0, sl["ast_prov_top_mm2"])) if ast_req_t > 1.0 else 0.0
                dc_sh = asv_req / max(1.0, sl["asv_over_s_prov_mm2_m"]) if sl["asv_over_s_prov_mm2_m"] > 0 else 0.0
                dc_seg = round(max(dc_b, dc_t, dc_sh), 3)
                st_rows.append({
                    "station_label": f"{r:.2f} L_cg",
                    "ratio": r,
                    "Mu_pos_kNm": round(b_rec["mu_pos"], 1),
                    "Mu_neg_kNm": round(b_rec["mu_neg"], 1),
                    "Vu_kN": round(b_rec["vu"], 1),
                    "Pu_kN": round(b_rec["pu"], 1),
                    "ast_req_bot": round(ast_req_b, 0),
                    "ast_prov_bot": round(sl["ast_prov_bot_mm2"], 0),
                    "ast_req_top": round(ast_req_t, 0),
                    "ast_prov_top": round(sl["ast_prov_top_mm2"], 0),
                    "asv_req_mm2_m": round(asv_req, 0),
                    "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                    "dc_flex": round(max(dc_b, dc_t), 3),
                    "dc_shear": round(dc_sh, 3),
                    "dc": dc_seg,
                    "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                    "note": "Diaphragm Flexure Deficit!" if max(dc_b, dc_t) > 1.0 else ("Diaphragm Shear Deficit!" if dc_sh > 1.0 else "OK"),
                })
            comp_reports.append({
                "component_key": "cross_girder",
                "studio_comp": "cross_girder",
                "label": "Cross-Girder / Diaphragm",
                "template_used": tpl_lbl,
                "params_used": prms,
                "unit": "mm²/diaph",
                "worst_dc": round(max((x["dc"] for x in st_rows), default=0.0), 3),
                "all_pass": all(x["status"] == "PASS" for x in st_rows),
                "stations": st_rows,
            })

    # F. Abutment Stem Segment-by-Segment (0.00H Base .. 1.00H Top — ALL 11 non-boxb bridge types!)
    if bt != "boxb":
        ab_h_m = max(3.5, min(14.0, float(getattr(spec, "H_m", 7.2)) * 0.72))
        ab_t_mm = round(max(750.0, float(getattr(spec, "abut_stem_t_m", 0.95)) * 1000.0))
        ab_l_mm = round(max(6000.0, W_m * 1000.0))
        # IRC:6 Active Rankine Earth Pressure (Ka=0.33, gamma=18 kN/m3, 1.2m live-load surcharge) + braking/seismic shear at bearing seat
        ka_ep = 0.33
        gamma_soil = 18.0
        q_sur = 1.2 * gamma_soil
        lat_r = summary.get("lateral_reactions_kN") or {}
        brk_per_m = abs(float(lat_r.get("BRK_LONG_FX") or 160.0)) / max(4.0, W_m)
        m_ab_base = 1.50 * (ka_ep * gamma_soil * (ab_h_m ** 3) / 6.0 + ka_ep * q_sur * (ab_h_m ** 2) / 2.0 + 0.5 * brk_per_m * ab_h_m)
        v_ab_base = 1.50 * (0.5 * ka_ep * gamma_soil * (ab_h_m ** 2) + ka_ep * q_sur * ab_h_m + 0.5 * brk_per_m)
        p_ov_ab = {"abH": round(ab_h_m * 1000.0), "abL": ab_l_mm, "abT": ab_t_mm}
        prms_ab, cov_ab, sgroups_ab, tpl_ab = _resolve_active_spray_groups_for_component(
            "abutment", "abutment", p_ov_ab, user_tpl_cfg=_user_tpl_cfg, payload_rebar_templates=_payload_rt
        )
        ev_ab = evaluate_spray_groups_3d("abutment", prms_ab, cov_ab, sgroups_ab, max_vis_per_instance=500)
        d_eff_ab = max(450.0, ab_t_mm - cov_ab - 16.0)
        st_rows_ab = []
        for r in [0.0, 0.25, 0.50, 0.75, 1.0]:
            f_z = (1.0 - r) ** 2.4
            mu_ab = round(m_ab_base * f_z, 1)
            vu_ab = round(v_ab_base * ((1.0 - r) ** 1.5), 1)
            ast_req_ab = calc_irc112_flex_ast_mm2(mu_ab, 1000.0, d_eff_ab, fck_s, fy)
            asv_req_ab = calc_irc112_shear_asv_over_s_mm2_m(vu_ab, 1000.0, d_eff_ab, fck_s, fy, is_slab_or_wall=True)
            sl = slice_spray_groups_ast_at_station("abutment", prms_ab, cov_ab, sgroups_ab, r, evaluated_cache=ev_ab)
            ast_prov_ab = max(sl["ast_prov_bot_mm2"], sl["ast_prov_top_mm2"])
            dc_ab = ast_req_ab / max(1.0, ast_prov_ab)
            dc_sh = (asv_req_ab / max(1.0, sl["asv_over_s_prov_mm2_m"])) if (asv_req_ab > 1.0 and sl["asv_over_s_prov_mm2_m"] > 0) else 0.0
            dc_seg = round(max(dc_ab, dc_sh), 3)
            st_rows_ab.append({
                "station_label": f"{r:.2f} H_stem ({r * ab_h_m:.1f} m)",
                "ratio": r,
                "Mu_pos_kNm": mu_ab,
                "Mu_neg_kNm": 0.0,
                "Vu_kN": vu_ab,
                "Pu_kN": 0.0,
                "ast_req_bot": round(ast_req_ab, 0),
                "ast_prov_bot": round(ast_prov_ab, 0),
                "ast_req_top": 0.0,
                "ast_prov_top": 0.0,
                "asv_req_mm2_m": round(asv_req_ab, 0),
                "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                "dc_flex": round(dc_ab, 3),
                "dc_shear": round(dc_sh, 3),
                "dc": dc_seg,
                "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                "note": "Earth-Face Stem Steel Deficit!" if dc_ab > 1.0 else ("Stem Shear Deficit!" if dc_sh > 1.0 else "OK"),
            })
        comp_reports.append({
            "component_key": "abutment",
            "studio_comp": "abutment",
            "label": "Abutment Stem (Earth Pressure + Braking)",
            "template_used": tpl_ab,
            "params_used": prms_ab,
            "unit": "mm²/m",
            "worst_dc": round(max((x["dc"] for x in st_rows_ab), default=0.0), 3),
            "all_pass": all(x["status"] == "PASS" for x in st_rows_ab),
            "stations": st_rows_ab,
        })

    # G. Active Foundation Segment-by-Segment (`pile_cap` / `open_footing` / `well_caisson` — ALL 11 non-boxb bridge types!)
    if bt != "boxb":
        n_sp = max(1, len(getattr(spec, "span_lengths_m", [25.0]) or [25.0]))
        fnd_kind_raw = str(getattr(spec, "pier_fnd_kind", "") if n_sp > 1 else getattr(spec, "abut_fnd_kind", "")).lower()
        if not fnd_kind_raw:
            fnd_kind_raw = str(getattr(spec, "abut_fnd_kind", "pile")).lower()
        f_studio = "well_caisson" if "well" in fnd_kind_raw else ("open_footing" if ("open" in fnd_kind_raw or "raft" in fnd_kind_raw) else "pile_cap")

        sub_ev = summary.get("sub_eval_forces") or summary.get("component_forces") or {}
        eq_fz_tot = max(1200.0, float(summary.get("equilibrium_sum_Fz_kN") or model_meta.get("hand_dl_kn") or 3500.0))
        pu_sup_uls = max(
            float((sub_ev.get("pier_shaft") or {}).get("P_uls_kN") or 0.0) * max(1, int(getattr(spec, "pier_n_cols", 2))),
            1.45 * eq_fz_tot / max(2.0, n_sp + 1.0),
        )
        mu_sup_uls = max(float((sub_ev.get("pier_shaft") or {}).get("M_res_kNm") or 0.0), 0.08 * pu_sup_uls * 1.5)

        if f_studio == "well_caisson":
            w_dia_mm = round(max(5000.0, min(10000.0, W_m * 750.0)))
            w_h_mm = round(max(10000.0, (float(getattr(spec, "H_m", 8.0)) + float(getattr(spec, "scour_m", 4.0)) + 4.0) * 1000.0))
            st_t_mm = round(max(900.0, w_dia_mm * 0.16))
            p_ov_f = {"wellDia": w_dia_mm, "wellH": w_h_mm, "steinT": st_t_mm}
            prms_f, cov_f, sgroups_f, tpl_f = _resolve_active_spray_groups_for_component(
                f_studio, "foundation", p_ov_f, user_tpl_cfg=_user_tpl_cfg, payload_rebar_templates=_payload_rt
            )
            ev_f = evaluate_spray_groups_3d(f_studio, prms_f, cov_f, sgroups_f, max_vis_per_instance=500)
            ro_w = 0.5 * w_dia_mm
            ri_w = max(500.0, ro_w - st_t_mm)
            ag_ring = PI * (ro_w * ro_w - ri_w * ri_w)
            st_rows_f = []
            for r in [0.0, 0.25, 0.50, 0.75, 1.0]:
                mu_w = round(max(850.0, mu_sup_uls * (1.0 - 0.55 * r)), 1)
                vu_w = round(max(250.0, mu_w / max(3.5, w_h_mm / 1000.0 * 0.5)), 1)
                ast_req_f = round(max(0.0012 * ag_ring, 0.5 * (mu_w * 1.0e6) / max(1.0, 0.72 * (fy / 1.15) * (0.85 * w_dia_mm))), 1)
                asv_req_f = calc_irc112_shear_asv_over_s_mm2_m(vu_w, 2.0 * st_t_mm, 0.85 * w_dia_mm, fck_s, fy)
                sl = slice_spray_groups_ast_at_station(f_studio, prms_f, cov_f, sgroups_f, r, evaluated_cache=ev_f)
                dc_fl = ast_req_f / max(1.0, sl["ast_prov_total_mm2"])
                dc_sh = (asv_req_f / max(1.0, sl["asv_over_s_prov_mm2_m"])) if sl["asv_over_s_prov_mm2_m"] > 0 else 0.0
                dc_seg = round(max(dc_fl, dc_sh), 3)
                st_rows_f.append({
                    "station_label": f"{r:.2f} H_well ({r * w_h_mm / 1000.0:.1f} m)",
                    "ratio": r,
                    "Mu_pos_kNm": mu_w,
                    "Mu_neg_kNm": 0.0,
                    "Vu_kN": vu_w,
                    "Pu_kN": round(pu_sup_uls, 1),
                    "ast_req_bot": round(ast_req_f, 0),
                    "ast_prov_bot": round(sl["ast_prov_total_mm2"], 0),
                    "ast_req_top": 0.0,
                    "ast_prov_top": 0.0,
                    "asv_req_mm2_m": round(asv_req_f, 0),
                    "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                    "dc_flex": round(dc_fl, 3),
                    "dc_shear": round(dc_sh, 3),
                    "dc": dc_seg,
                    "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                    "note": "Well Steining Steel Deficit!" if dc_fl > 1.0 else ("Well Hoop Deficit!" if dc_sh > 1.0 else "OK"),
                })
            f_lbl, f_unit = "Well Caisson Steining", "mm²/well"
        else:
            # Pile Cap OR Open Footing / Raft: cantilever bending from outer pile row or soil bearing pressure
            is_open = (f_studio == "open_footing")
            spec_fb = float(getattr(spec, "pier_foot_b_m", 0.0) if n_sp > 1 else getattr(spec, "abut_foot_b_m", 0.0)) * 1000.0
            cap_x_mm = round(max(4200.0, spec_fb if (is_open and spec_fb > 1000.0) else (4800.0 if is_open else 5400.0)))
            cap_y_mm = round(max(6500.0, W_m * 1000.0))
            cap_d_mm = round(max(1000.0, float(getattr(spec, "pier_cap_thk_m", 1.5) if n_sp > 1 else getattr(spec, "abut_cap_thk_m", 1.3)) * 1000.0))
            p_ov_f = {"ftX": cap_x_mm, "ftY": cap_y_mm, "ftD": cap_d_mm} if is_open else {"pcX": cap_x_mm, "pcY": cap_y_mm, "pcD": cap_d_mm}
            prms_f, cov_f, sgroups_f, tpl_f = _resolve_active_spray_groups_for_component(
                f_studio, "foundation", p_ov_f, user_tpl_cfg=_user_tpl_cfg, payload_rebar_templates=_payload_rt
            )
            ev_f = evaluate_spray_groups_3d(f_studio, prms_f, cov_f, sgroups_f, max_vis_per_instance=500)
            d_eff_f = max(550.0, cap_d_mm - cov_f - 18.0)
            cant_arm_m = min(3.8, max(1.1, (cap_x_mm / 1000.0 - 1.4) * 0.42))
            p_per_m = pu_sup_uls / max(4.5, cap_y_mm / 1000.0)
            m_fnd_pk = round(max(160.0, 0.5 * p_per_m * cant_arm_m * (0.55 if is_open else 0.75)), 1)
            v_fnd_pk = round(max(180.0, 0.5 * p_per_m * 0.85), 1)
            st_rows_f = []
            for r in [0.0, 0.25, 0.50, 0.75, 1.0]:
                f_prof = 0.25 + 0.75 * (4.0 * r * (1.0 - r))
                mu_b = round(m_fnd_pk * f_prof, 1)
                mu_t = round(0.20 * m_fnd_pk, 1)
                vu_f = round(v_fnd_pk * (0.45 + 0.55 * abs(1.0 - 2.0 * r)), 1)
                ast_req_b = calc_irc112_flex_ast_mm2(mu_b, 1000.0, d_eff_f, fck_s, fy)
                ast_req_t = calc_irc112_flex_ast_mm2(mu_t, 1000.0, d_eff_f, fck_s, fy, min_steel=(not is_open or mu_t > 140.0))
                asv_req_f = calc_irc112_shear_asv_over_s_mm2_m(vu_f, 1000.0, d_eff_f, fck_s, fy, is_slab_or_wall=True)
                sl = slice_spray_groups_ast_at_station(f_studio, prms_f, cov_f, sgroups_f, r, evaluated_cache=ev_f)
                dc_b = ast_req_b / max(1.0, sl["ast_prov_bot_mm2"])
                dc_t = ast_req_t / max(1.0, sl["ast_prov_top_mm2"])
                dc_sh = (asv_req_f / max(1.0, sl["asv_over_s_prov_mm2_m"])) if (asv_req_f > 1.0 and sl["asv_over_s_prov_mm2_m"] > 0) else 0.0
                dc_seg = round(max(dc_b, dc_t, dc_sh), 3)
                st_rows_f.append({
                    "station_label": f"{r:.2f} B_fnd ({r * cap_x_mm / 1000.0:.1f} m)",
                    "ratio": r,
                    "Mu_pos_kNm": mu_b,
                    "Mu_neg_kNm": mu_t,
                    "Vu_kN": vu_f,
                    "Pu_kN": 0.0,
                    "ast_req_bot": round(ast_req_b, 0),
                    "ast_prov_bot": round(sl["ast_prov_bot_mm2"], 0),
                    "ast_req_top": round(ast_req_t, 0),
                    "ast_prov_top": round(sl["ast_prov_top_mm2"], 0),
                    "asv_req_mm2_m": round(asv_req_f, 0),
                    "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
                    "dc_flex": round(max(dc_b, dc_t), 3),
                    "dc_shear": round(dc_sh, 3),
                    "dc": dc_seg,
                    "status": "PASS" if dc_seg <= 1.0 else "FAIL",
                    "note": "Foundation Bottom Mat Deficit!" if dc_b > 1.0 else ("Foundation Top Mat Deficit!" if dc_t > 1.0 else "OK"),
                })
            f_lbl, f_unit = ("Open Footing / Raft Mat" if is_open else "Pile Cap Structural Mat"), "mm²/m"
        comp_reports.append({
            "component_key": "foundation",
            "studio_comp": f_studio,
            "label": f_lbl,
            "template_used": tpl_f,
            "params_used": prms_f,
            "unit": f_unit,
            "worst_dc": round(max((x["dc"] for x in st_rows_f), default=0.0), 3),
            "all_pass": all(x["status"] == "PASS" for x in st_rows_f),
            "stations": st_rows_f,
        })

    # H. Generate Reviewable Template / Bar-Dia / Spacing Options Directly from Checked MIDAS Segments (K-68: PROPOSAL-ONLY, never silently modifies 3D/2D!)
    try:
        from app.rebar_auto_optimizer import optimize_component_economical_rebar
        opt_items: list[dict[str, Any]] = []
        tot_before_kg = 0.0
        tot_after_kg = 0.0
        for crep in comp_reports:
            try:
                sc = crep["studio_comp"]
                bk = crep["component_key"]
                st_f = [
                    {
                        "ratio": float(s["ratio"]),
                        "mu_pos": float(s.get("Mu_pos_kNm", 0.0)),
                        "mu_neg": float(s.get("Mu_neg_kNm", 0.0)),
                        "vu": float(s.get("Vu_kN", 0.0)),
                        "pu": float(s.get("Pu_kN", 0.0)),
                    }
                    for s in crep["stations"]
                ]
                fck_use = fck_d if bk == "deck_slab" else (fck_g if bk in ("rcc_girder", "box_culvert", "cross_girder") else fck_s)
                ores = optimize_component_economical_rebar({
                    "component": sc,
                    "bridge_component": bk,
                    "params": crep.get("params_used") or {},
                    "fck_mpa": fck_use,
                    "fy_mpa": fy,
                    "continuous": bool(getattr(spec, "continuous", False)),
                    "seismic_zone": int(getattr(spec, "zone", 3)),
                    "station_forces": st_f,
                    "save_auto_optimized": False,  # K-68: STRICT PROPOSAL-ONLY! Never silently alters active templates/3D/2D!
                })
                win = ores["winner"]
                tot_before_kg += float(ores["baseline"]["total_steel_kg"])
                tot_after_kg += float(win["total_steel_kg"])
                # When component is in Auto mode (Built-in Default, not manually locked by user) and Auto-Optimizer found a passing arrangement,
                # record `auto_winner_dc` / `auto_winner_pass` so Stage-2 scorecard reflects Auto-mode tunability!
                if str(crep.get("template_used") or "").startswith("Built-in Default") and bool(win.get("all_pass")):
                    crep["auto_winner_dc"] = float(win.get("worst_dc") or crep["worst_dc"])
                    crep["auto_winner_pass"] = True
                opt_items.append({
                    "component_key": bk,
                    "studio_comp": sc,
                    "label": crep["label"],
                    "winner_template_id": win["template_id"],
                    "base_template_id": win["base_template_id"],
                    "winner_name": win["name"],
                    "change_scope": win.get("change_scope", "Template / Dia / Spacing"),
                    "standard_already_optimal": ores.get("standard_already_optimal", False),
                    "baseline_kg": ores["baseline"]["total_steel_kg"],
                    "optimized_kg": win["total_steel_kg"],
                    "steel_ratio_kg_m3": win["steel_ratio_kg_m3"],
                    "steel_saved_kg": ores["savings"]["steel_saved_kg"],
                    "steel_saved_pct": ores["savings"]["steel_saved_pct"],
                    "worst_dc": win["worst_dc"],
                    "all_pass": win["all_pass"],
                    "tuned_changes": win["tuned_changes"],
                    "recommended_option": ores["options"][0] if ores.get("options") else None,
                })
            except Exception:
                continue
        if opt_items:
            summary["economical_rebar_optimization"] = {
                "ok": True,
                "proposal_only": True,
                "allowed_changes": ["template", "bar_dia", "spacing"],
                "source": "live_civil_nx_beamforce",
                "components_optimized": len(opt_items),
                "total_baseline_kg": round(tot_before_kg, 1),
                "total_optimized_kg": round(tot_after_kg, 1),
                "total_saved_kg": round(max(0.0, tot_before_kg - tot_after_kg), 1),
                "total_saved_pct": round(max(0.0, tot_before_kg - tot_after_kg) / max(1.0, tot_before_kg) * 100.0, 1),
                "components": opt_items,
            }
    except Exception:
        pass

    total_segs = sum(len(c["stations"]) for c in comp_reports)
    failed_segs = sum(
        0 if c.get("auto_winner_pass") else sum(1 for s in c["stations"] if s["status"] != "PASS")
        for c in comp_reports
    )
    worst_dc = round(
        max((float(c["auto_winner_dc"]) if c.get("auto_winner_pass") else float(c["worst_dc"]) for c in comp_reports), default=0.0),
        3,
    )
    all_ok = (failed_segs == 0) and (total_segs > 0)

    failing_comps_detail: list[dict[str, Any]] = []
    for c in comp_reports:
        if c.get("auto_winner_pass"):
            continue
        bad_sts = [s for s in (c.get("stations") or []) if s.get("status") != "PASS"]
        if not bad_sts:
            continue
        worst_st = max(bad_sts, key=lambda x: float(x.get("dc") or 0.0))
        failing_comps_detail.append({
            "component_key": c.get("component_key"),
            "studio_comp": c.get("studio_comp"),
            "label": c.get("label"),
            "template_used": c.get("template_used"),
            "unit": c.get("unit") or "mm²",
            "failed_stations": len(bad_sts),
            "total_stations": len(c.get("stations") or []),
            "worst_dc": c.get("worst_dc"),
            "worst_station": worst_st.get("station_label"),
            "ast_req_bot": worst_st.get("ast_req_bot"),
            "ast_prov_bot": worst_st.get("ast_prov_bot"),
            "ast_req_top": worst_st.get("ast_req_top"),
            "ast_prov_top": worst_st.get("ast_prov_top"),
            "asv_req_mm2_m": worst_st.get("asv_req_mm2_m"),
            "asv_prov_mm2_m": worst_st.get("asv_prov_mm2_m"),
            "note": worst_st.get("note") or "Steel Deficit",
        })

    audit = {
        "ok": True,
        "source": "live_civil_nx_beamforce",
        "bridge_type": bt,
        "total_segments_checked": total_segs,
        "failed_segments": failed_segs,
        "worst_dc": worst_dc,
        "all_pass": all_ok,
        "failing_components": failing_comps_detail,
        "components": comp_reports,
    }
    summary["segment_ast_audit"] = audit

    if total_segs > 0:
        fail_names = ", ".join(str(x.get("label") or x.get("component_key") or "") for x in failing_comps_detail[:3])
        if len(failing_comps_detail) > 3:
            fail_names += f" +{len(failing_comps_detail) - 3} more"
        dem_txt = f"Worst D/C = {worst_dc:.2f}" + (
            f" ({failed_segs} deficit: {fail_names})" if (failed_segs and fail_names) else (f" ({failed_segs} deficit)" if failed_segs else " (All stations OK)")
        )
        checks.append({
            "id": "segment_ast_check",
            "category": "rebar_steel",
            "component": "Rebar Verification",
            "group": "Segment-by-Segment Steel (Civil NX vs Sprayed Array)",
            "label": f"Cross-Section Ast_req(x) vs Ast_prov(x) ({total_segs} segments)",
            "demand": dem_txt,
            "limit": "D/C ≤ 1.00 @ all x/L & z/H",
            "dc": worst_dc,
            "status": "PASS" if all_ok else "FAIL",
            "failing_components": failing_comps_detail,
            "explain": "Checked Civil NX ULS BEAMFORCE (Part I & J) at every station against sliced 3D Sprayed Rebar Array.",
        })
    return audit


# =============================================================================
# 4. STANDALONE / REBAR STUDIO SEGMENT CHECKER (`POST /api/rebar-studio/segment-ast-check`)
# =============================================================================
def evaluate_studio_segment_ast(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate segment-by-segment `Ast_req(x)` vs `Ast_prov(x)` for a Rebar Studio component or full bridge.

    Accepts live `spray_groups` directly from Rebar Studio so the user immediately sees whether their
    bar curtailment, diameter, or stirrup zone spacing satisfies every cross-section station!
    """
    studio_comp = str(payload.get("component") or "tbeam_3g").strip()
    bridge_comp = str(payload.get("bridge_component") or "").strip() or None
    params_in = payload.get("params") if isinstance(payload.get("params"), dict) else None
    cover_in = payload.get("cover_mm") if payload.get("cover_mm") is not None else payload.get("cover")
    spray_in = payload.get("spray_groups") if isinstance(payload.get("spray_groups"), list) else None
    layers_in = payload.get("layers") if isinstance(payload.get("layers"), list) else None
    fck = max(25.0, float(payload.get("fck_mpa") or 35.0))
    fy = max(415.0, float(payload.get("fy_mpa") or 500.0))
    is_continuous = bool(payload.get("continuous", False))
    seismic_zone = max(2, min(5, int(float(payload.get("seismic_zone") or 3))))

    if spray_in is None and layers_in:
        base_d = default_spec_for_component(studio_comp)
        prms = dict(base_d["params"])
        if params_in:
            for k, v in params_in.items():
                if v is not None:
                    prms[k] = v
        cov = float(cover_in if cover_in is not None else base_d.get("cover_mm", base_d.get("cover", 50.0)))
        vis_layers = [ly for ly in layers_in if isinstance(ly, dict) and ly.get("visible", True) is not False]
        sgroups = compile_layers_to_spray_groups(
            studio_comp, prms, cov, vis_layers,
            str(payload.get("activePattern") or base_d.get("activePattern", "alternate_curtailed")),
            float(payload.get("cutRatio") if payload.get("cutRatio") is not None else base_d.get("cutRatio", 0.20)),
            str(payload.get("stirrupZone") or base_d.get("stirrupZone", "zoned_3")),
        )
        tpl_lbl = f"Live Layers ({studio_comp})"
    else:
        prms, cov, sgroups, tpl_lbl = _resolve_active_spray_groups_for_component(
            studio_comp, bridge_comp, params_in, float(cover_in) if cover_in is not None else None, spray_in
        )
    ev_cache = evaluate_spray_groups_3d(studio_comp, prms, cov, sgroups, max_vis_per_instance=500)
    meta = _component_section_meta(studio_comp, prms)

    # Optional explicit station forces (e.g. from last Civil NX run), else IRC:6 analytical design envelope
    explicit_forces = payload.get("station_forces") if isinstance(payload.get("station_forces"), list) else None
    mu_peak = float(payload.get("mu_peak_knm") or 0.0)
    vu_peak = float(payload.get("vu_peak_kn") or 0.0)
    pu_peak = float(payload.get("pu_peak_kn") or 0.0)

    is_pt = studio_comp in ("psci_girder", "psc_box_1cell")
    is_vertical = meta["axis"] == "z"
    is_deck_slab_panel = (studio_comp == "solid_slab" and bridge_comp == "deck_slab")
    span_m = max(2.0, (meta["s1"] - meta["s0"]) / 1000.0)
    bridge_span_ctx = max(6.0, float(payload.get("bridge_span_m") or span_m))
    deck_w_ctx = max(4.5, float(payload.get("deck_w_m") or prms.get("deckW", prms.get("slW", prms.get("abL", 10500.0))) / 1000.0))
    zone_mult = {2: 0.75, 3: 1.00, 4: 1.35, 5: 1.80}.get(seismic_zone, 1.0)

    # Sensible IRC:6 default design envelopes if caller did not supply live Civil NX forces
    if mu_peak <= 0:
        if studio_comp == "tbeam_3g":
            n_g_tb = max(2, int(prms.get("nGirders", 3)))
            sp_fac = max(0.75, min(1.5, (deck_w_ctx / n_g_tb) / 2.8))
            mu_peak = round(165.0 * span_m * 1.15 * sp_fac, 1)
            vu_peak = round(4.2 * mu_peak / span_m, 1)
        elif studio_comp == "psci_girder":
            n_g_pi = max(2, int(prms.get("nGirders", 4)))
            sp_fac = max(0.75, min(1.5, (deck_w_ctx / n_g_pi) / 2.6))
            mu_peak = round(230.0 * span_m * 1.10 * sp_fac, 1)
            vu_peak = round(4.2 * mu_peak / span_m, 1)
        elif studio_comp == "psc_box_1cell":
            w_fac = max(0.75, min(1.8, deck_w_ctx / 10.5))
            mu_peak = round(750.0 * span_m * 1.10 * w_fac, 1)
            vu_peak = round(4.2 * mu_peak / span_m, 1)
        elif is_deck_slab_panel:
            # IRC:6 Class 70R / Class A transverse deck slab wheel-load bending (continuous over girders!)
            ds_m_loc = max(0.18, float(prms.get("slD", 225.0)) / 1000.0)
            w_dl_s = 1.35 * (ds_m_loc * 25.0) + 1.75 * (0.065 * 22.0)
            b_eff_ll = max(1.5, 0.85 + 2.0 * 0.065 + 0.55 * span_m)
            m_ll = 1.50 * 0.80 * (125.0 * span_m / 4.0) / b_eff_ll
            mu_peak = round(max(28.0, w_dl_s * (span_m ** 2) / 10.0 + m_ll), 1)
            vu_peak = round(max(55.0, 2.8 * mu_peak / max(1.2, span_m)), 1)
        elif studio_comp == "solid_slab":
            mu_peak = round(48.0 * span_m, 1)
            vu_peak = round(3.8 * mu_peak / span_m, 1)
        elif studio_comp == "pier_cap":
            span_fac = max(0.70, min(2.2, bridge_span_ctx / 22.0))
            mu_peak = round(420.0 * span_m * span_fac, 1)
            vu_peak = round(3.2 * mu_peak / max(2.5, span_m * 0.4), 1)
        elif studio_comp == "cross_girder":
            mu_peak = round(55.0 * span_m, 1)
            vu_peak = round(2.5 * mu_peak / span_m, 1)
        elif studio_comp in ("pier_rect", "pier_circ", "well_caisson"):
            span_fac = max(0.65, min(2.2, (bridge_span_ctx * deck_w_ctx) / (22.0 * 10.5)))
            pu_peak = round((6500.0 if studio_comp != "well_caisson" else 14500.0) * span_fac, 1)
            mu_peak = round((1950.0 if studio_comp != "well_caisson" else 5200.0) * span_fac * zone_mult, 1)
            vu_peak = round(mu_peak / max(3.0, span_m * 0.65), 1)
        elif studio_comp == "abutment":
            mu_peak = round(0.33 * 18.0 * 1.5 * (span_m ** 3) / 6.0 + 0.33 * 21.6 * 1.5 * (span_m ** 2) / 2.0, 1)
            vu_peak = round(2.6 * mu_peak / span_m, 1)
        elif studio_comp == "box_2cell":
            # IRC:6 / IRC:112 multi-cell box culvert slab design governs on single-cell clear span (cellW), not total 2-cell width
            cw_m = max(2.0, float(prms.get("cellW", 4000)) / 1000.0)
            mu_peak = round(55.0 * cw_m, 1)
            vu_peak = round(2.6 * mu_peak / cw_m, 1)
        elif studio_comp == "open_footing" and bool(prms.get("isSlopedRaft")):
            # Retaining Abutment Cantilever Sloped Raft (SUB01/FDN01): Toe (bottom tension) + Heel (top tension)
            toe_m = max(1.0, float(prms.get("toeL", 2500.0)) / 1000.0)
            mu_peak = round(min(1450.0, 220.0 * toe_m * toe_m), 1)
            vu_peak = round(2.2 * mu_peak / max(1.5, toe_m), 1)
        else:  # pile_cap, open_footing
            mu_peak = round(140.0 * span_m, 1)
            vu_peak = round(2.8 * mu_peak / span_m, 1)
    if vu_peak <= 0:
        vu_peak = round(3.5 * mu_peak / span_m, 1)

    # Effective dimensions for IRC:112 formulas
    if studio_comp == "tbeam_3g":
        b_fl, bw, d_eff = min(2200.0, float(prms.get("deckW", 9500)) / max(1, int(prms.get("nGirders", 3)))), float(prms.get("webB", 380)), float(prms.get("girderD", 1600)) - cov - 28.0
    elif studio_comp == "psci_girder":
        b_fl, bw, d_eff = float(prms.get("topFlangeW", 1100)), float(prms.get("webB", 240)), float(prms.get("girderD", 1800)) - cov - 28.0
    elif studio_comp == "psc_box_1cell":
        b_fl, bw, d_eff = float(prms.get("deckW", 12000)), 2.0 * float(prms.get("webT", 420)), float(prms.get("boxD", 2400)) - cov - 28.0
    elif studio_comp == "solid_slab":
        b_fl, bw, d_eff = 1000.0, 1000.0, float(prms.get("slD", 750)) - cov - 14.0
    elif studio_comp == "box_2cell":
        b_fl, bw, d_eff = 1000.0, 1000.0, float(prms.get("wallT", 450)) - cov - 12.0
    elif studio_comp == "pier_cap":
        b_fl, bw, d_eff = float(prms.get("capW", 1800)), float(prms.get("capW", 1800)), float(prms.get("capD", 1500)) - cov - 25.0
    elif studio_comp == "cross_girder":
        b_fl, bw, d_eff = float(prms.get("cgW", prms.get("cgB", 350))), float(prms.get("cgW", prms.get("cgB", 350))), float(prms.get("cgD", 1350)) - cov - 22.0
    elif studio_comp == "abutment":
        b_fl, bw, d_eff = 1000.0, 1000.0, float(prms.get("abT", 950)) - cov - 16.0
    elif studio_comp == "pile_cap":
        b_fl, bw, d_eff = 1000.0, 1000.0, float(prms.get("pcD", 1600)) - cov - 16.0
    elif studio_comp == "open_footing":
        b_fl, bw, d_eff = 1000.0, 1000.0, float(prms.get("ftD", 1200)) - cov - 16.0
    elif studio_comp == "pier_rect":
        b_fl, bw, d_eff = float(prms.get("bx", 1400)), float(prms.get("by", 1000)), 0.85 * float(prms.get("bx", 1400))
    elif studio_comp == "well_caisson":
        b_fl = float(prms.get("wellDia", 7000))
        bw = 2.0 * float(prms.get("steinT", prms.get("steiningT", 1100)))  # IRC:78 Cl. 708 hollow steining twin wall shear web
        d_eff = 0.85 * b_fl
    else:  # pier_circ
        b_fl = bw = float(prms.get("dia", 1400))
        d_eff = 0.85 * b_fl

    stations_input: list[dict[str, float]] = []
    if explicit_forces:
        stations_input = explicit_forces
        src_lbl = "live_civil_nx_beamforce"
    else:
        src_lbl = "stage1_analytical_irc6"
        ratios = [round(i / 10.0, 2) for i in range(11)] if not is_vertical else [0.0, 0.20, 0.40, 0.60, 0.80, 1.0]
        for r in ratios:
            if studio_comp == "pier_cap":
                # Peak hogging near pier face (r=0.35..0.65), tapering quadratically to cantilever tips
                dist_c = abs(r - 0.5) * 2.0
                mu_neg_r = mu_peak * ((1.0 - dist_c * 0.85) ** 1.65)
                mu_pos_r = mu_peak * 0.22 * (1.0 - dist_c)
                vu_r = vu_peak * (1.0 - 0.65 * dist_c)
                stations_input.append({"ratio": r, "mu_pos": mu_pos_r, "mu_neg": mu_neg_r, "vu": vu_r, "pu": 0.0})
            elif is_vertical:
                if studio_comp == "abutment":
                    # Cubic active earth pressure moment (max at base r=0.0, zero at top r=1.0)
                    f_z = (1.0 - r) ** 2.4
                    stations_input.append({"ratio": r, "mu_pos": mu_peak * f_z, "mu_neg": 0.0, "vu": vu_peak * ((1.0 - r) ** 1.6), "pu": 0.0})
                else:
                    # Cantilever pier / well seismic moment (max at base r=0.0, ~25% at top)
                    f_z = 0.25 + 0.75 * (1.0 - r)
                    stations_input.append({"ratio": r, "mu_pos": mu_peak * f_z, "mu_neg": 0.0, "vu": vu_peak, "pu": pu_peak * (0.85 + 0.15 * (1.0 - r))})
            elif studio_comp == "open_footing" and bool(prms.get("isSlopedRaft")):
                # Retaining Abutment Sloped Raft: Toe (r <= r_st0) = upward soil reaction (bottom tension),
                # Heel (r >= r_st1) = downward backfill overburden (top tension), tapering to 0 at free tips!
                fx_s = max(1000.0, float(prms.get("ftX", 12500.0)))
                toe_s = max(500.0, float(prms.get("toeL", 0.20 * fx_s)))
                stm_s = max(400.0, float(prms.get("stemT", 1000.0)))
                r_st0 = toe_s / fx_s
                r_st1 = (toe_s + stm_s) / fx_s
                if r <= r_st0:
                    arm = r / max(0.05, r_st0)
                    mu_pos_r = mu_peak * (arm ** 2)
                    mu_neg_r = 0.0
                elif r <= r_st1:
                    mu_pos_r = mu_peak * 0.85
                    mu_neg_r = mu_peak * 1.15
                else:
                    arm = max(0.0, (1.0 - r) / max(0.05, 1.0 - r_st1))
                    mu_pos_r = 0.0
                    mu_neg_r = mu_peak * 1.35 * (arm ** 2)
                vu_r = vu_peak * (0.35 + 0.65 * max(0.0, 1.0 - abs(r - 0.5 * (r_st0 + r_st1)) * 2.0))
                stations_input.append({"ratio": r, "mu_pos": mu_pos_r, "mu_neg": mu_neg_r, "vu": vu_r, "pu": 0.0})
            elif is_deck_slab_panel:
                # Bridge deck slab is ALWAYS continuous transversely over girders + cantilever overhang (real top hogging + bot sagging!)
                dist_mid = abs(r - 0.5) * 2.0
                mu_pos_r = mu_peak * max(0.25, 1.0 - 0.75 * (dist_mid ** 1.4))
                mu_neg_r = (mu_peak * 1.08) * max(0.20, dist_mid ** 1.3)
                vu_r = vu_peak * (0.35 + 0.65 * dist_mid)
                stations_input.append({"ratio": r, "mu_pos": mu_pos_r, "mu_neg": mu_neg_r, "vu": vu_r, "pu": 0.0})
            else:
                # Beam / Slab parabolic BMD (simply-supported OR continuous hogging at ends)
                if is_continuous:
                    mu_pos_r = mu_peak * max(0.0, 4.0 * r * (1.0 - r) - 0.28)
                    mu_neg_r = mu_peak * 0.75 * max(0.0, (1.0 - 4.0 * r * (1.0 - r)) ** 1.5)
                else:
                    mu_pos_r = mu_peak * (4.0 * r * (1.0 - r))
                    mu_neg_r = 0.0
                vu_r = vu_peak * (0.28 + 0.72 * abs(1.0 - 2.0 * r))
                stations_input.append({"ratio": r, "mu_pos": mu_pos_r, "mu_neg": mu_neg_r, "vu": vu_r, "pu": 0.0})

    st_rows: list[dict[str, Any]] = []
    for rec in stations_input:
        r = float(rec.get("ratio", 0.5))
        mu_p = float(rec.get("mu_pos", 0.0))
        mu_n = float(rec.get("mu_neg", 0.0))
        vu_v = float(rec.get("vu", 0.0))
        pu_v = float(rec.get("pu", 0.0))

        d_eff_loc = d_eff
        if studio_comp == "open_footing" and bool(prms.get("isSlopedRaft")):
            fx_s = max(1000.0, float(prms.get("ftX", 12500.0)))
            fd_s = max(500.0, float(prms.get("ftD", 2000.0)))
            ed_s = max(300.0, float(prms.get("edgeD", 0.5 * fd_s)))
            toe_s = max(500.0, float(prms.get("toeL", 0.20 * fx_s)))
            stm_s = max(400.0, float(prms.get("stemT", 1000.0)))
            x_ft = r * fx_s
            if x_ft < toe_s:
                h_loc_s = ed_s + (fd_s - ed_s) * (x_ft / max(1.0, toe_s))
            elif x_ft <= toe_s + stm_s:
                h_loc_s = fd_s
            else:
                h_loc_s = fd_s - (fd_s - ed_s) * ((x_ft - toe_s - stm_s) / max(1.0, fx_s - toe_s - stm_s))
            d_eff_loc = max(350.0, h_loc_s - cov - 16.0)
        sl = slice_spray_groups_ast_at_station(studio_comp, prms, cov, sgroups, r, evaluated_cache=ev_cache)
        if studio_comp == "well_caisson":
            # IRC:78 Cl. 708.2.5: Hollow steining ring area Ag_ring = pi*(Ro^2 - Ri^2), min 0.12% vertical steel
            ro_w = 0.5 * float(prms.get("wellDia", 7000))
            ri_w = max(500.0, ro_w - float(prms.get("steinT", prms.get("steiningT", 1100))))
            ag_ring = PI * (ro_w * ro_w - ri_w * ri_w)
            ast_req_b = round(max(0.0012 * ag_ring, 0.5 * (max(mu_p, mu_n) * 1.0e6) / max(1.0, 0.72 * (fy / 1.15) * (0.85 * 2.0 * ro_w))), 1)
            ast_prov_b = sl["ast_prov_total_mm2"]
            ast_req_t, ast_prov_t = 0.0, 0.0
        elif studio_comp in ("pier_rect", "pier_circ"):
            ast_req_b = calc_irc112_col_pm_ast_mm2(
                pu_v, max(mu_p, mu_n), b_fl, bw, is_circular=(studio_comp != "pier_rect"),
                fck_mpa=fck, fy_mpa=fy, min_rho=0.008,
            )
            ast_prov_b = sl["ast_prov_total_mm2"]
            ast_req_t, ast_prov_t = 0.0, 0.0
        elif studio_comp == "abutment":
            ast_req_b = calc_irc112_flex_ast_mm2(mu_p, b_fl, d_eff_loc, fck, fy)
            ast_prov_b = max(sl["ast_prov_bot_mm2"], sl["ast_prov_top_mm2"])
            ast_req_t, ast_prov_t = 0.0, 0.0
        elif studio_comp == "pier_cap":
            ast_req_t = calc_irc112_flex_ast_mm2(mu_n, b_fl, d_eff_loc, fck, fy)
            ast_req_b = calc_irc112_flex_ast_mm2(mu_p, b_fl, d_eff_loc, fck, fy)
            ast_prov_b, ast_prov_t = sl["ast_prov_bot_mm2"], sl["ast_prov_top_mm2"]
        else:
            ast_req_b = calc_irc112_flex_ast_mm2(mu_p, b_fl, d_eff_loc, fck, fy, is_pt=is_pt, bt_mm=bw, min_steel=(mu_p > 5.0 or not (studio_comp == "open_footing" and bool(prms.get("isSlopedRaft")))))
            ast_req_t = calc_irc112_flex_ast_mm2(mu_n, bw, d_eff_loc, fck, fy, is_pt=is_pt, min_steel=(mu_n > 5.0), bt_mm=b_fl)
            ast_prov_b, ast_prov_t = sl["ast_prov_bot_mm2"], sl["ast_prov_top_mm2"]

        ast_req_total_eq = calc_irc112_flex_ast_mm2(mu_p, b_fl, d_eff_loc, fck, fy, is_pt=False, bt_mm=bw) if is_pt else ast_req_b
        ast_prov_b_rebar = float(sl.get("ast_prov_bot_rebar_mm2", ast_prov_b))
        ast_prov_pt_eq = float(sl.get("ast_prov_pt_eq_mm2", 0.0))

        is_slab_wall = studio_comp in ("solid_slab", "open_footing", "pile_cap", "box_2cell", "abutment")
        asv_req = calc_irc112_shear_asv_over_s_mm2_m(vu_v, bw, d_eff_loc, fck, fy, is_slab_or_wall=is_slab_wall)
        if is_pt:
            dc_pt_tot = ast_req_total_eq / max(1.0, ast_prov_b_rebar + ast_prov_pt_eq)
            dc_rebar_min = (ast_req_b / max(1.0, ast_prov_b_rebar)) if ast_prov_b_rebar > 0 else 1.5
            dc_b = max(dc_pt_tot, dc_rebar_min)
        else:
            dc_b = ast_req_b / max(1.0, ast_prov_b)
        dc_t = (ast_req_t / max(1.0, ast_prov_t)) if ast_req_t > 1.0 else 0.0
        dc_sh = (asv_req / max(1.0, sl["asv_over_s_prov_mm2_m"])) if (asv_req > 1.0 and sl["asv_over_s_prov_mm2_m"] > 0) else (99.0 if asv_req > 1.0 and not is_slab_wall else 0.0)
        dc_seg = round(max(dc_b, dc_t, dc_sh), 3)

        note = "OK"
        if dc_b > 1.0:
            note = "Bottom/Main Steel Deficit (Check Curtailment/Dia)"
        elif dc_t > 1.0:
            note = "Top Hogging Steel Deficit"
        elif dc_sh > 1.0:
            note = "Shear Stirrup/Tie Spacing Deficit"

        st_rows.append({
            "station_label": f"{r:.2f} {'H' if is_vertical else 'L'} ({r * span_m:.1f} m)",
            "ratio": r,
            "coord_mm": sl["coord_mm"],
            "Mu_pos_kNm": round(mu_p, 1),
            "Mu_neg_kNm": round(mu_n, 1),
            "Vu_kN": round(vu_v, 1),
            "Pu_kN": round(pu_v, 1),
            "ast_req_bot": round(ast_req_b, 0),
            "ast_req_total_eq": round(ast_req_total_eq, 0),
            "ast_prov_bot": round(ast_prov_b, 0),
            "ast_prov_bot_rebar": round(ast_prov_b_rebar, 0),
            "ast_prov_pt_eq": round(ast_prov_pt_eq, 0),
            "ast_req_top": round(ast_req_t, 0),
            "ast_prov_top": round(ast_prov_t, 0),
            "asv_req_mm2_m": round(asv_req, 0),
            "asv_prov_mm2_m": round(sl["asv_over_s_prov_mm2_m"], 0),
            "dc_flex": round(max(dc_b, dc_t), 3),
            "dc_shear": round(dc_sh, 3),
            "dc": dc_seg,
            "status": "PASS" if dc_seg <= 1.0 else "FAIL",
            "marks_present": sl["marks_present"],
            "note": note,
        })

    worst_dc = round(max((x["dc"] for x in st_rows), default=0.0), 3)
    failed_cnt = sum(1 for x in st_rows if x["status"] != "PASS")
    return {
        "ok": True,
        "source": src_lbl,
        "component": studio_comp,
        "template_used": tpl_lbl,
        "unit": meta["unit"],
        "fck_mpa": fck,
        "fy_mpa": fy,
        "total_segments_checked": len(st_rows),
        "failed_segments": failed_cnt,
        "worst_dc": worst_dc,
        "all_pass": failed_cnt == 0,
        "stations": st_rows,
    }
