"""Live MIDAS Civil NX Builders for RCC T-Beam (tbeam), RCC Solid Slab (slab), and Multi-Cell Box Bridge (boxb)."""

from __future__ import annotations

import math
from typing import Any

from backend.midas_connector import MidasConnector
from app.civil_nx_builders.common import (
    SOIL_SUBGRADE_KS,
    BridgeSpec,
    create_bearings_and_supports,
    create_braking_wind_centrifugal,
    create_codes_and_combos,
    create_irc_materials,
    create_irc_moving_loads,
    create_seismic_eigen,
    create_thermal_loads,
    offset_dict,
    push_and_log,
    setup_clean_model,
)


def build_rcc_grillage(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build 3D RCC T-Beam & Deck Slab (tbeam) or RCC Solid Slab Multi-Strip Grillage (slab) with full IRC:6 loads."""
    is_slab = spec.bridge_type == "slab"
    setup_clean_model(mc, spec, logs)
    mats = create_irc_materials(mc, spec, logs)
    den_conc = float(mats.get("den_girder", 25.0))

    n_spans = max(1, len(spec.span_lengths_m))
    # Use 12 panels per span when feasible so L/3 & 2L/3 diaphragms land on exact nodes
    n_pan = 12 if (not is_slab and n_spans <= 3) else max(8, min(12, spec.n_panels))
    end_ovh = 0.38
    x_coords: list[float] = [round(-end_ovh, 6), 0.0]
    supp_idx: list[int] = [1]
    cx = 0.0
    for s_len in spec.span_lengths_m:
        dx_s = s_len / n_pan
        for _ in range(n_pan):
            cx += dx_s
            x_coords.append(round(cx, 6))
        supp_idx.append(len(x_coords) - 1)
    x_coords.append(round(cx + end_ovh, 6))
    total_panels = len(x_coords) - 1
    dx_ref = spec.span_lengths_m[0] / n_pan
    L_tot = sum(spec.span_lengths_m)
    L_girder_tot = round(L_tot + 2.0 * end_ovh, 6)

    nG = max(4, round(spec.deck_width_m / 2.0)) if is_slab else max(2, spec.nG)
    sp = (spec.deck_width_m / nG) if is_slab else spec.girder_spacing_m
    half_w = (nG - 1) * sp / 2.0
    girder_y = [round(-half_w + g * sp, 6) for g in range(nG)]
    cant = max(0.30, (spec.deck_width_m - (nG - 1) * sp) / 2.0) if not is_slab else (sp / 2.0)
    slab_t = spec.D_total_m if is_slab else spec.ds_m
    D_tbeam = max(slab_t + 0.50, spec.D_total_m)
    end_cb_h = round(max(0.60, D_tbeam - slab_t - 0.10), 3)
    int_cb_h = round(max(0.50, D_tbeam - slab_t - 0.33), 3)
    end_cb_w = 0.30
    int_cb_w = 0.25

    def db_sect(name: str, shape: str, vs: list[float], off: float = 0.0, pt: str = "CT") -> dict[str, Any]:
        sb: dict[str, Any] = {"SHAPE": shape, "DATATYPE": 2, "SECT_I": {"vSIZE": vs}, "USE_SHEAR_DEFORM": True, "USE_WARPING_EFFECT": False}
        sb.update(offset_dict(pt, off))
        return {"SECTTYPE": "DBUSER", "SECT_NAME": name, "SECT_BEFORE": sb}

    if is_slab:
        sect_assign = {
            "1": db_sect("LONG_SLAB_STRIP", "SB", [slab_t, sp]),
            "2": db_sect("TRANS_SLAB_STRIP", "SB", [slab_t, dx_ref]),
            "3": db_sect("END_SLAB_A1", "SB", [slab_t, dx_ref / 2.0], pt="LT"),
            "4": db_sect("END_SLAB_A2", "SB", [slab_t, dx_ref / 2.0], pt="RT"),
        }
        bf_ext = sp
        bf_int = sp
        a_ext = slab_t * sp
        a_int = slab_t * sp
        z_brg_top = -slab_t
    else:
        # Exact exterior & interior flange widths summing to 100% of spec.deck_width_m
        bf_ext = round(cant + sp / 2.0, 4)
        bf_int = round(sp, 4)
        sect_assign = {
            "1": db_sect("T_BEAM_EXT", "T", [D_tbeam, bf_ext, spec.bw_m, slab_t]),
            "2": db_sect("T_BEAM_INT", "T", [D_tbeam, bf_int, spec.bw_m, slab_t]),
            "3": db_sect("END_CB_A1", "SB", [end_cb_h, end_cb_w], off=-slab_t, pt="LT"),
            "4": db_sect("END_CB_A2", "SB", [end_cb_h, end_cb_w], off=-slab_t, pt="RT"),
            "5": db_sect("END_CB_PIER", "SB", [end_cb_h, end_cb_w], off=-slab_t, pt="CT"),
            "6": db_sect("INT_CROSS_BEAM", "SB", [int_cb_h, int_cb_w], off=-slab_t, pt="CT"),
            "7": db_sect("TRANS_DECK_STRIP", "SB", [slab_t, dx_ref], pt="CT"),
            "8": db_sect("END_OVH_A1", "SB", [slab_t, dx_ref / 2.0], pt="LT"),
            "9": db_sect("END_OVH_A2", "SB", [slab_t, dx_ref / 2.0], pt="RT"),
        }
        a_ext = bf_ext * slab_t + spec.bw_m * (D_tbeam - slab_t)
        a_int = bf_int * slab_t + spec.bw_m * (D_tbeam - slab_t)
        z_brg_top = -D_tbeam

    push_and_log(mc, logs, "PUT", "/db/SECT", {"Assign": sect_assign}, f"RCC {'Slab' if is_slab else 'T-Beam'} Sections (exact W={spec.deck_width_m:.2f}m)")

    # For T-Beam, include outer deck overhang edge lines (-W/2, +W/2) so CROSS_BEAMS covers full kerb-to-kerb width
    use_overhang_edges = (not is_slab) and (cant > 0.35)
    skew_rad = math.radians(max(-42.0, min(42.0, float(spec.skew_deg or 0.0))))
    tan_skew = math.tan(skew_rad)
    sec_skew = 1.0 / max(0.55, math.cos(skew_rad))
    has_skew = abs(spec.skew_deg or 0.0) > 1e-3

    # Line numbering: Girder lines = 1..nG; if use_overhang_edges, EdgeL = nG+1 (-W/2), EdgeR = nG+2 (+W/2)
    nodes: dict[str, dict[str, float]] = {}
    main_nids: list[int] = []
    for g_idx, yc in enumerate(girder_y, start=1):
        for p_idx, xv in enumerate(x_coords):
            nid = g_idx * 100 + p_idx + 1
            nodes[str(nid)] = {"X": round(xv + yc * tan_skew, 6), "Y": yc, "Z": 0.0}
            main_nids.append(nid)
    edge_l_line = nG + 1
    edge_r_line = nG + 2
    if use_overhang_edges:
        for line_no, yc in [(edge_l_line, round(-spec.deck_width_m / 2.0, 4)), (edge_r_line, round(+spec.deck_width_m / 2.0, 4))]:
            for p_idx, xv in enumerate(x_coords):
                nid = line_no * 100 + p_idx + 1
                nodes[str(nid)] = {"X": round(xv + yc * tan_skew, 6), "Y": yc, "Z": 0.0}
    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes}, f"Created {len(nodes)} deck nodes (skew={spec.skew_deg:.1f} deg)")

    # Determine intermediate cross-beam panel stations per span (respects spec.int_diaph_count / Auto)
    int_diaph_set: set[int] = set()
    if not is_slab:
        for s_i, s_len in enumerate(spec.span_lengths_m):
            p0 = 1 + s_i * n_pan
            n_int = spec.int_diaph_count if spec.int_diaph_count > 0 else (2 if s_len >= 15.0 else (1 if s_len >= 10.0 else 0))
            for k in range(1, n_int + 1):
                p_k = p0 + int(round(n_pan * k / (n_int + 1)))
                if p0 < p_k < p0 + n_pan:
                    int_diaph_set.add(p_k)

    elems: dict[str, Any] = {}
    main_eids: list[int] = []
    girder_eids_map: dict[int, list[int]] = {g: [] for g in range(1, nG + 1)}
    center_eids: list[int] = []
    cross_eids: list[int] = []
    end_cb_eids: list[int] = []
    int_cb_eids: list[int] = []
    ss_release_eids: list[int] = []
    eid = 1
    c_g = (nG + 1) // 2
    internal_pier_pidx = set(supp_idx[1:-1])

    for g_idx in range(1, nG + 1):
        sec_id = 1 if (is_slab or g_idx in (1, nG)) else 2
        for p_idx in range(total_panels):
            n1, n2 = g_idx * 100 + p_idx + 1, g_idx * 100 + p_idx + 2
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": sec_id, "NODE": [n1, n2], "ANGLE": 0}
            main_eids.append(eid)
            girder_eids_map[g_idx].append(eid)
            if g_idx == c_g and (1 <= p_idx <= total_panels - 2):
                center_eids.append(eid)
            if (not spec.continuous) and (p_idx in internal_pier_pidx):
                ss_release_eids.append(eid)
            eid += 1

    supp_set = set(supp_idx)
    for p_idx in range(1, total_panels):
        is_sup = p_idx in supp_set
        is_a1_end = (p_idx == supp_idx[0])
        is_a2_end = (p_idx == supp_idx[-1])
        # Cantilever overhang transverse strips (flush inward half-panel dx/2 at A1/A2 -> 0.00m protrusion & 0.00m gap!)
        if use_overhang_edges:
            ov_sec = 8 if is_a1_end else (9 if is_a2_end else 7)
            for la, lb in [(edge_l_line, 1), (nG, edge_r_line)]:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_noden"], "SECT": ov_sec, "NODE": [la * 100 + p_idx + 1, lb * 100 + p_idx + 1], "ANGLE": 0}
                cross_eids.append(eid)
                eid += 1
        # Between girders
        for g_idx in range(1, nG):
            n1, n2 = g_idx * 100 + p_idx + 1, (g_idx + 1) * 100 + p_idx + 1
            if not is_slab and is_sup:
                cb_sec = 3 if is_a1_end else (4 if is_a2_end else 5)
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": cb_sec, "NODE": [n1, n2], "ANGLE": 0}
                end_cb_eids.append(eid)
            elif not is_slab and p_idx in int_diaph_set:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": 6, "NODE": [n1, n2], "ANGLE": 0}
                int_cb_eids.append(eid)
            else:
                sec_t = (3 if is_a1_end else (4 if is_a2_end else 2)) if is_slab else 7
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_noden"], "SECT": sec_t, "NODE": [n1, n2], "ANGLE": 0}
            cross_eids.append(eid)
            eid += 1

    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/ELEM",
        {"Assign": elems},
        f"Created {len(elems)} RCC grillage beams (main={len(main_eids)}, end_cb={len(end_cb_eids)}, int_cb={len(int_cb_eids)})",
    )

    # Simply-supported moment release at internal piers when multi-span cont=False
    if ss_release_eids:
        frls_assign = {
            str(e): {
                "ITEMS": [{
                    "ID": 1, "GROUP_NAME": "", "bVALUE": False,
                    "FLAG_I": "0000100", "VALUE_I": [0, 0, 0, 0, 0, 0, 0],
                    "FLAG_J": "0000000", "VALUE_J": [0, 0, 0, 0, 0, 0, 0],
                }]
            }
            for e in ss_release_eids
        }
        push_and_log(mc, logs, "PUT", "/db/FRLS", {"Assign": frls_assign}, f"FRLS simply-supported My release on {len(ss_release_eids)} span-start elems", fatal=False)

    push_and_log(mc, logs, "PUT", "/db/GRUP", {"Assign": {"1": {"NAME": "CROSS_BEAMS", "P_TYPE": 0, "N_LIST": [], "E_LIST": cross_eids}}}, "CROSS_BEAMS full-width group")

    # Bearings + Complete 3D Substructure & Foundations (< Scour MSL)!
    from app.civil_nx_builders.substructure_3d import attach_common_3d_substructure, push_substructure_env_loads
    scheme = str(spec.restraint_scheme or "auto").lower()
    fixed_line_idx = (len(supp_idx) - 1) if n_spans == 1 else (len(supp_idx) // 2)
    if "a1" in scheme:
        fixed_line_idx = 0
    elif "a2" in scheme:
        fixed_line_idx = len(supp_idx) - 1
    elif "p1" in scheme and len(supp_idx) > 2:
        fixed_line_idx = 1

    brg_req: list[tuple[int, int, float, float, float]] = []
    fix_x: list[bool] = []
    guide_y: list[bool] = []
    b_seq = 1
    support_x_stations = [x_coords[p_idx] for p_idx in supp_idx]
    for s_i, p_idx in enumerate(supp_idx):
        is_fx = (s_i == fixed_line_idx)
        for g_idx, by in enumerate(girder_y, start=1):
            bx = round(x_coords[p_idx] + by * tan_skew, 6)
            brg_req.append((g_idx * 100 + p_idx + 1, 1000 + b_seq, bx, by, z_brg_top))
            fix_x.append(is_fx)
            guide_y.append(g_idx == c_g)
            b_seq += 1

    sub_meta = attach_common_3d_substructure(
        mc, spec, brg_req, fix_x, guide_y, support_x_stations, logs, has_cs=False, z_deck_top=0.0
    )
    sup_nodes = sub_meta["support_nodes"]

    # Full IRC:6 Static Load Cases (separated SIDL_WC 1.75 & SIDL_CB 1.35 + Thermal + Braking + Wind + optional Centrifugal)
    stld_assign: dict[str, Any] = {
        "1": {"NO": 1, "NAME": "DL_SW", "TYPE": "D", "DESC": "RCC self weight"},
        "2": {"NO": 2, "NAME": "SIDL_WC", "TYPE": "D", "DESC": f"Wearing coat ({int(round(spec.wc_m*1000))}mm)"},
        "3": {"NO": 3, "NAME": "SIDL_CB", "TYPE": "D", "DESC": "Crash barriers & footpaths (outer girders)"},
        "4": {"NO": 4, "NAME": "TEMP_POS", "TYPE": "T", "DESC": f"Uniform temp +{spec.thermal_delta_t_c:.0f}C"},
        "5": {"NO": 5, "NAME": "TG_POS", "TYPE": "TPG", "DESC": "IRC:6 Fig.17 positive thermal gradient"},
        "6": {"NO": 6, "NAME": "BRK_LONG", "TYPE": "B", "DESC": "IRC:6 Cl.211 braking force"},
        "7": {"NO": 7, "NAME": "WIND_TRANS", "TYPE": "W", "DESC": f"IRC:6 Cl.209 wind Vb={spec.wind_vb_mps:.0f} m/s"},
    }
    next_lc_no = 8
    if spec.curve_radius_m and spec.curve_radius_m > 10.0:
        stld_assign[str(next_lc_no)] = {"NO": next_lc_no, "NAME": "CENT_TRANS", "TYPE": "CF", "DESC": f"IRC:6 Cl.212 centrifugal R={spec.curve_radius_m:.0f}m"}
        next_lc_no += 1
    if sub_meta.get("has_earth_ep"):
        stld_assign[str(next_lc_no)] = {"NO": next_lc_no, "NAME": "EARTH_EP", "TYPE": "EP", "DESC": "IRC:6 Active Rankine Earth Pressure + 1.2m Surcharge"}
        next_lc_no += 1
    if sub_meta.get("has_water_curr"):
        stld_assign[str(next_lc_no)] = {"NO": next_lc_no, "NAME": "WATER_CURR", "TYPE": "WP", "DESC": "IRC:6 Cl.210 Hydrodynamic River Current on Piers"}
        next_lc_no += 1
    push_and_log(mc, logs, "PUT", "/db/STLD", {"Assign": stld_assign}, f"{len(stld_assign)} Static Load Cases (DL_SW, SIDL, TEMP, TG, BRK, WIND, EARTH_EP, WATER_CURR)")
    push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "DL_SW", "GROUP_NAME": "", "FV": [0, 0, -1]}}}, "BODF Z=-1")
    push_substructure_env_loads(mc, sub_meta, logs)

    # Separate Wearing Coat (tributary to carriageway) & Crash Barriers/Footpath (ONLY on outer girders G1 & Gn!)
    w_wc_tot = spec.cw_width_m * spec.wc_m * 22.0
    w_cb_tot = 16.0 + spec.footpath * 6.0
    trib_all = [(bf_ext if g in (1, nG) else bf_int) for g in range(1, nG + 1)]
    sum_trib = sum(trib_all) or spec.deck_width_m
    bmld_tmp: dict[int, list[dict[str, Any]]] = {}

    def _add_bmld(eids: list[int], lc: str, direc: str, val: float) -> None:
        for e in eids:
            lst = bmld_tmp.setdefault(e, [])
            lst.append({
                "ID": len(lst) + 1, "LCNAME": lc, "GROUP_NAME": "", "CMD": "BEAM", "TYPE": "UNILOAD",
                "DIRECTION": direc, "USE_PROJECTION": False, "USE_ECCEN": False,
                "D": [0, 1, 0, 0], "P": [round(val, 4), round(val, 4), 0, 0],
            })

    for g_idx in range(1, nG + 1):
        u_wc = -(w_wc_tot * trib_all[g_idx - 1] / sum_trib)
        _add_bmld(girder_eids_map[g_idx], "SIDL_WC", "GZ", u_wc)
    _add_bmld(girder_eids_map[1], "SIDL_CB", "GZ", -(w_cb_tot / 2.0))
    _add_bmld(girder_eids_map[nG], "SIDL_CB", "GZ", -(w_cb_tot / 2.0))

    env_meta = create_braking_wind_centrifugal(
        mc, spec, main_eids, girder_eids_map[1], bmld_tmp, exposed_h_m=(slab_t if is_slab else D_tbeam) + 1.10,
    )
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/BMLD",
        {"Assign": {str(e): {"ITEMS": itms} for e, itms in bmld_tmp.items()}},
        f"BMLD: SIDL_WC={w_wc_tot:.2f}, SIDL_CB={w_cb_tot:.2f} (outer), BRK={env_meta['braking_total_kN']:.1f}kN, WIND={env_meta['wind_total_kN']:.1f}kN",
    )

    # Thermal Loads: STMP (+deltaT) + BTMP (IRC:6 Fig.17 positive gradient, bPSC=False with exact bf/bw!)
    btmp_map: dict[int, list[dict[str, Any]]] = {}
    h_sec = slab_t if is_slab else D_tbeam
    for g_idx in range(1, nG + 1):
        bf_g = bf_ext if g_idx in (1, nG) else bf_int
        bw_g = sp if is_slab else spec.bw_m
        h1 = min(0.15, round(h_sec * 0.30, 3))
        h2 = min(0.40, round(h_sec * 0.60, 3))
        h3_bot = round(max(h2 + 0.05, h_sec - 0.15), 3)
        if not is_slab and h1 < slab_t < h2:
            t_ds = round(4.0 * (h2 - slab_t) / max(0.01, h2 - h1), 3)
            rows = [
                {"TYPE": "ELEMENT", "VAL_B": bf_g, "VAL_H1": 0.0,    "VAL_H2": h1,     "VAL_T1": 17.8, "VAL_T2": 4.0},
                {"TYPE": "ELEMENT", "VAL_B": bf_g, "VAL_H1": h1,     "VAL_H2": slab_t, "VAL_T1": 4.0,  "VAL_T2": t_ds},
                {"TYPE": "ELEMENT", "VAL_B": bw_g, "VAL_H1": slab_t, "VAL_H2": h2,     "VAL_T1": t_ds, "VAL_T2": 0.0},
                {"TYPE": "ELEMENT", "VAL_B": bw_g, "VAL_H1": h3_bot, "VAL_H2": h_sec,  "VAL_T1": 0.0,  "VAL_T2": 2.1},
            ]
        else:
            rows = [
                {"TYPE": "ELEMENT", "VAL_B": bf_g, "VAL_H1": 0.0,    "VAL_H2": h1,    "VAL_T1": 17.8, "VAL_T2": 4.0},
                {"TYPE": "ELEMENT", "VAL_B": bw_g, "VAL_H1": h1,     "VAL_H2": h2,    "VAL_T1": 4.0,  "VAL_T2": 0.0},
                {"TYPE": "ELEMENT", "VAL_B": bw_g, "VAL_H1": h3_bot, "VAL_H2": h_sec, "VAL_T1": 0.0,  "VAL_T2": 2.1},
            ]
        for e in girder_eids_map[g_idx]:
            btmp_map[e] = rows
    create_thermal_loads(mc, spec, main_eids, btmp_map, logs, is_psc_section=False)

    # Exact Hand Dead Load Calculation matching Civil NX geometry & concrete density
    trans_len = max(0.0, girder_y[-1] - girder_y[0]) * sec_skew
    wt_girders = (2.0 * a_ext + max(0, nG - 2) * a_int) * L_girder_tot * den_conc
    wt_end_cb = (len(end_cb_eids) / max(1, nG - 1)) * (end_cb_h * end_cb_w) * trans_len * den_conc
    wt_int_cb = (len(int_cb_eids) / max(1, nG - 1)) * (int_cb_h * int_cb_w) * trans_len * den_conc
    hand_dl_kn = wt_girders + wt_end_cb + wt_int_cb + (w_wc_tot + w_cb_tot) * L_girder_tot

    create_seismic_eigen(mc, spec, ["DL_SW", "SIDL_WC", "SIDL_CB"], 3.0, logs)
    cross_half_y = (spec.deck_width_m / 2.0) if use_overhang_edges else (abs(girder_y[-1]) if len(girder_y) > 1 else None)
    mv_lcs = create_irc_moving_loads(
        mc,
        spec,
        center_eids,
        max(spec.span_lengths_m),
        "CROSS_BEAMS",
        logs,
        lane_ref_y=girder_y[c_g - 1],
        cross_y_half=cross_half_y,
    )
    create_codes_and_combos(
        mc, False, "", False,
        [("DL_SW", 1.35), ("SIDL_WC", 1.75), ("SIDL_CB", 1.35)],
        logs,
        has_thermal=True,
        has_braking=True,
        has_wind=True,
        has_sv=("MV_SV_385MT" in mv_lcs),
        has_earth=bool(sub_meta.get("has_earth_ep")),
        has_water=bool(sub_meta.get("has_water_curr")),
    )

    mid_nid_list = [g * 100 + 1 + n_pan // 2 + 1 for g in range(1, nG + 1)]
    vol_conc_m3 = (wt_girders + wt_end_cb + wt_int_cb) / max(1.0, den_conc)
    real_3d_eids = main_eids + end_cb_eids + int_cb_eids + sub_meta["visible_sub_eids"]
    return {
        **sub_meta,
        "support_nodes": sup_nodes,
        "check_disp_nodes": mid_nid_list,
        "main_eids": main_eids,
        "all_beam_eids": main_eids + end_cb_eids + int_cb_eids,
        "real_3d_eids": real_3d_eids,
        "has_cs": False,
        "is_composite": False,
        "is_truss": False,
        "dl_lc_names": ["DL_SW", "SIDL_WC", "SIDL_CB"],
        "hand_dl_kn": hand_dl_kn,
        "computed_conc_m3": round(vol_conc_m3, 2),
        "n_bearings": sub_meta["n_bearings"],
    }


def build_box_culvert(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build 3D Closed-Frame Multi-Cell RCC Box Bridge on Winkler Point Springs (NSPR) + Earth Pressure."""
    setup_clean_model(mc, spec, logs)
    mats = create_irc_materials(mc, spec, logs)

    n_cells = max(1, spec.cells)
    cw = spec.cell_width_m
    tw = spec.tw_box_m
    ts = spec.ts_m
    tb = spec.tb_m
    hc = spec.cell_height_m
    span_cc = cw + tw
    h_cl = hc + 0.5 * (ts + tb)
    L_tot = n_cells * span_cc  # center-of-outer-wall to center-of-outer-wall

    # Transverse strips along traffic/barrel width (e.g. 4 strips across deck_width_m = 8.5m)
    n_strips = max(2, min(5, round(spec.deck_width_m / 2.2)))
    strip_w = spec.deck_width_m / n_strips
    ys = [round(-spec.deck_width_m / 2.0 + (j + 0.5) * strip_w, 4) for j in range(n_strips)]
    n_sub = 4  # subdivisions per cell horizontally & per wall vertically

    def db_sb(name: str, h_thick: float, b_width: float) -> dict[str, Any]:
        sb: dict[str, Any] = {"SHAPE": "SB", "DATATYPE": 2, "SECT_I": {"vSIZE": [h_thick, b_width]}, "USE_SHEAR_DEFORM": True, "USE_WARPING_EFFECT": False}
        sb.update(offset_dict("CC", 0.0))
        return {"SECTTYPE": "DBUSER", "SECT_NAME": name, "SECT_BEFORE": sb}

    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/SECT",
        {
            "Assign": {
                "1": db_sb("TOP_SLAB", ts, strip_w),
                "2": db_sb("BOT_SLAB", tb, strip_w),
                "3": db_sb("WALL_VERT", tw, strip_w),
                "4": db_sb("TRANS_TIE", ts, L_tot / (n_cells * n_sub)),
            }
        },
        f"Box Culvert Sections ({n_cells} cells x {cw:.2f}m x {hc:.2f}m, strip={strip_w:.2f}m)",
    )

    # Node ID scheme per strip j (1..n_strips):
    #   Top slab nodes:   j*1000 + 100 + k   (k = 0..n_cells*n_sub) at z = 0
    #   Bot slab nodes:   j*1000 + 200 + k   (k = 0..n_cells*n_sub) at z = -h_cl
    #   Wall mid nodes:   j*1000 + 300 + w*10 + m (m = 1..n_sub-1)
    nodes: dict[str, dict[str, float]] = {}
    dx_sub = span_cc / n_sub
    dz_sub = h_cl / n_sub
    nx_pts = n_cells * n_sub
    skew_rad_box = math.radians(max(-42.0, min(42.0, float(spec.skew_deg or 0.0))))
    tan_skew_box = math.tan(skew_rad_box)

    bot_nodes_x: list[tuple[int, float, float]] = []
    top_mid_nodes: list[int] = []
    for j_idx, yv in enumerate(ys, start=1):
        base = j_idx * 1000
        for k in range(nx_pts + 1):
            xv = round(k * dx_sub, 6)
            x_sk = round(xv + yv * tan_skew_box, 6)
            nodes[str(base + 100 + k)] = {"X": x_sk, "Y": yv, "Z": 0.0}
            bnid = base + 200 + k
            nodes[str(bnid)] = {"X": x_sk, "Y": yv, "Z": round(-h_cl, 6)}
            bot_nodes_x.append((bnid, xv, x_sk))
            if k == n_sub // 2:
                top_mid_nodes.append(base + 100 + k)
        for w_i in range(n_cells + 1):
            wx = round(w_i * span_cc + yv * tan_skew_box, 6)
            for m in range(1, n_sub):
                nodes[str(base + 300 + w_i * 10 + m)] = {"X": wx, "Y": yv, "Z": round(-h_cl + m * dz_sub, 6)}

    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes}, f"Created {len(nodes)} Box Culvert 3D nodes")

    elems: dict[str, Any] = {}
    top_center_eids: list[int] = []
    top_all_eids: list[int] = []
    bot_all_eids: list[int] = []
    left_wall_eids: list[int] = []
    right_wall_eids: list[int] = []
    cross_tie_eids: list[int] = []
    eid = 1
    c_strip = (n_strips + 1) // 2

    for j_idx in range(1, n_strips + 1):
        base = j_idx * 1000
        for k in range(nx_pts):
            # Top slab
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": 1, "NODE": [base + 100 + k, base + 100 + k + 1], "ANGLE": 0}
            top_all_eids.append(eid)
            if j_idx == c_strip:
                top_center_eids.append(eid)
            eid += 1
            # Bot slab
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": 2, "NODE": [base + 200 + k, base + 200 + k + 1], "ANGLE": 0}
            bot_all_eids.append(eid)
            eid += 1

        # Walls (vertical bottom -> top)
        for w_i in range(n_cells + 1):
            k_wall = w_i * n_sub
            col_nodes = [base + 200 + k_wall] + [base + 300 + w_i * 10 + m for m in range(1, n_sub)] + [base + 100 + k_wall]
            for seg in range(n_sub):
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": 3, "NODE": [col_nodes[seg], col_nodes[seg + 1]], "ANGLE": 0}
                if w_i == 0:
                    left_wall_eids.append(eid)
                elif w_i == n_cells:
                    right_wall_eids.append(eid)
                eid += 1

    # Transverse top-slab distribution strips across strips j -> j+1
    for j_idx in range(1, n_strips):
        b1, b2 = j_idx * 1000, (j_idx + 1) * 1000
        for k in range(nx_pts + 1):
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_noden"], "SECT": 4, "NODE": [b1 + 100 + k, b2 + 100 + k], "ANGLE": 0}
            cross_tie_eids.append(eid)
            eid += 1

    push_and_log(mc, logs, "PUT", "/db/ELEM", {"Assign": elems}, f"Created {len(elems)} closed-frame + transverse beams")
    push_and_log(mc, logs, "PUT", "/db/GRUP", {"Assign": {"1": {"NAME": "CROSS_BEAMS", "P_TYPE": 0, "N_LIST": [], "E_LIST": cross_tie_eids}}}, "CROSS_BEAMS group")

    # Winkler Soil Springs via short vertical ELNK links onto fixed ground nodes
    # (allows exact REACTIONG extraction for equilibrium & bearing pressure checks)
    ks = SOIL_SUBGRADE_KS.get(spec.soil_key, 16000.0)
    gnd_nodes_add: dict[str, dict[str, float]] = {}
    cons_assign: dict[str, Any] = {}
    elnk_assign: dict[str, Any] = {}
    gnd_support_nids: list[int] = []
    for idx_b, (bnid, bx_unskew, bx_sk) in enumerate(bot_nodes_x, start=1):
        trib_len = dx_sub * (0.5 if (abs(bx_unskew) < 1e-4 or abs(bx_unskew - L_tot) < 1e-4) else 1.0)
        kz = ks * trib_len * strip_w
        kxy = max(500.0, kz * 0.25)
        gnid = bnid + 50000
        by = nodes[str(bnid)]["Y"]
        gnd_nodes_add[str(gnid)] = {"X": bx_sk, "Y": by, "Z": round(-h_cl - 0.15, 6)}
        gnd_support_nids.append(gnid)
        cons_assign[str(gnid)] = {"ITEMS": [{"ID": 1, "GROUP_NAME": "", "CONSTRAINT": "1111110"}]}
        # Vertical link (gnid -> bnid): Local x (SDx) = Global +Z (vertical Winkler stiffness)
        elnk_assign[str(idx_b)] = {
            "NODE": [gnid, bnid],
            "LINK": "GEN",
            "ANGLE": 0,
            "BNGR_NAME": "",
            "SDR": [round(kz, 1), round(kxy, 1), round(kxy, 1), 0.0, 0.0, round(kz * 0.1, 1)],
            "R_S": [False] * 6,
            "bSHEAR": False,
            "DR": [0.5, 0.5],
        }
    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": gnd_nodes_add}, f"Added {len(gnd_nodes_add)} Winkler ground base nodes")
    push_and_log(mc, logs, "PUT", "/db/CONS", {"Assign": cons_assign}, "Fixed ground base nodes under Winkler links")
    push_and_log(mc, logs, "PUT", "/db/ELNK", {"Assign": elnk_assign}, f"Winkler soil ELNK springs (ks={ks:.0f} kN/m3 on {len(elnk_assign)} nodes)")

    # Loads: Self weight + Top Earth Fill / SIDL + Lateral Earth Pressure + 1.2m IRC Surcharge
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/STLD",
        {
            "Assign": {
                "1": {"NO": 1, "NAME": "DL_SW", "TYPE": "D", "DESC": "Box concrete self weight"},
                "2": {"NO": 2, "NAME": "FILL_DEAD", "TYPE": "D", "DESC": "Earth cushion fill + wearing coat"},
                "3": {"NO": 3, "NAME": "EARTH_LAT", "TYPE": "EP", "DESC": "At-rest earth pressure + surcharge"},
            }
        },
        "Box Static Load Cases",
    )
    push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "DL_SW", "GROUP_NAME": "", "FV": [0, 0, -1]}}}, "BODF Z=-1")

    w_fill_udl = -(20.0 * spec.cover_m + (0.065 * 22.0 if spec.cover_m < 0.05 else 0.0)) * strip_w
    bmld: dict[int, list[dict[str, Any]]] = {}

    def put_b(e: int, lc: str, direc: str, p1: float, p2: float) -> None:
        lst = bmld.setdefault(e, [])
        lst.append({"ID": len(lst) + 1, "LCNAME": lc, "GROUP_NAME": "", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": direc, "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0, 1, 0, 0], "P": [round(p1, 3), round(p2, 3), 0, 0]})

    for e in top_all_eids:
        put_b(e, "FILL_DEAD", "GZ", w_fill_udl, w_fill_udl)

    k0, gamma_s = 0.50, 18.0
    p_top = k0 * gamma_s * (spec.cover_m + 0.5 * ts + 1.2) * strip_w
    p_bot = k0 * gamma_s * (spec.cover_m + 0.5 * ts + h_cl + 1.2) * strip_w
    # Note: segments run bottom->top, so d=0 is bottom (p_bot) and d=1 is top (p_top)
    for idx_e, e in enumerate(left_wall_eids):
        seg = idx_e % n_sub
        za = p_bot - (p_bot - p_top) * (seg / n_sub)
        zb = p_bot - (p_bot - p_top) * ((seg + 1) / n_sub)
        put_b(e, "EARTH_LAT", "GX", za, zb)
    for idx_e, e in enumerate(right_wall_eids):
        seg = idx_e % n_sub
        za = -(p_bot - (p_bot - p_top) * (seg / n_sub))
        zb = -(p_bot - (p_bot - p_top) * ((seg + 1) / n_sub))
        put_b(e, "EARTH_LAT", "GX", za, zb)

    push_and_log(mc, logs, "PUT", "/db/BMLD", {"Assign": {str(e): {"ITEMS": itms} for e, itms in bmld.items()}}, f"Applied earth cushion ({w_fill_udl:.2f} kN/m/strip) + K0 lateral EP")

    vol_conc = ((ts + tb) * L_tot + (n_cells + 1) * tw * h_cl) * spec.deck_width_m
    hand_dl_kn = vol_conc * 25.0 + abs(w_fill_udl) * n_strips * L_tot

    create_seismic_eigen(mc, spec, ["DL_SW", "FILL_DEAD"], 3.0, logs)
    mv_lcs_bx = create_irc_moving_loads(
        mc,
        spec,
        top_center_eids,
        span_cc,
        "CROSS_BEAMS",
        logs,
        lane_ref_y=ys[c_strip - 1],
        cross_y_half=(abs(ys[-1]) if len(ys) > 1 else None),
    )
    create_codes_and_combos(mc, False, "", False, [("DL_SW", 1.35), ("FILL_DEAD", 1.35), ("EARTH_LAT", 1.50)], logs, has_sv=("MV_SV_385MT" in mv_lcs_bx))

    return {
        "support_nodes": gnd_support_nids,
        "check_disp_nodes": top_mid_nodes,
        "main_eids": top_all_eids,
        "bot_slab_eids": bot_all_eids,
        "wall_eids": left_wall_eids + right_wall_eids,
        "strip_w_m": round(float(strip_w), 4),
        "all_beam_eids": list(range(1, eid)),
        "has_cs": False,
        "is_composite": False,
        "is_truss": False,
        "dl_lc_names": ["DL_SW", "FILL_DEAD"],
        "hand_dl_kn": hand_dl_kn,
        "computed_conc_m3": round(vol_conc, 2),
        "n_bearings": 0,
    }
