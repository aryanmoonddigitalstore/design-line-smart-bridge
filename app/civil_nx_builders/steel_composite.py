"""Live MIDAS Civil NX Builders for Composite Steel Plate I-Girders (splate) & Steel Box/Tub Girders (sbox)."""

from __future__ import annotations

import math
from typing import Any

from backend.midas_connector import MidasConnector
from app.civil_nx_builders.common import (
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


def _steel_i_area(hw: float, tw: float, bft: float, tft: float, bfb: float, tfb: float) -> float:
    return hw * tw + bft * tft + bfb * tfb


def _steel_tub_area(hw: float, tw: float, b1: float, bf1: float, tf1: float, b2: float, bf2: float, tf2: float) -> float:
    bot_w = b2 + 2.0 * bf2
    top_flange_w = 2.0 * bf1 if bf1 > 0 else 0.90
    return 2.0 * hw * tw + top_flange_w * tf1 + bot_w * tf2


def build_steel_composite(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build single or multi-span 3D Composite Steel Plate I-Girder or Tub Girder Grillage in live Civil NX."""
    is_box = spec.bridge_type == "sbox"
    setup_clean_model(mc, spec, logs)
    mats = create_irc_materials(mc, spec, logs)

    es_ec = mats["es_ec"]
    ds_dc = 76.97 / 25.0
    nG = max(2 if not is_box else 1, spec.nG)
    sp = spec.girder_spacing_m
    half_span_g = (nG - 1) * sp / 2.0
    girder_y = [round(-half_span_g + g * sp, 6) for g in range(nG)]
    cant = max(0.5, (spec.deck_width_m - (nG - 1) * sp) / 2.0)

    n_spans = max(1, len(spec.span_lengths_m))
    # Cap panels per span for snappy solve on multi-span while preserving 16 on single 26m pilot
    n_pan_per_span = 16 if (n_spans == 1 and spec.n_panels == 16) else max(8, min(12, spec.n_panels))
    end_ovh = 0.38
    skew_deg = max(-42.0, min(42.0, float(spec.skew_deg or 0.0)))
    skew_rad = math.radians(skew_deg)
    tan_skew = math.tan(skew_rad)
    sec_skew = 1.0 / max(0.55, math.cos(skew_rad))

    # Build x-station coordinates (with 0.38m girder end-block projection past A1/A2 bearings) & identify support stations
    x_coords: list[float] = [round(-end_ovh, 6), 0.0]
    support_panel_indices: list[int] = [1]
    cur_x = 0.0
    for s_len in spec.span_lengths_m:
        dx_s = s_len / n_pan_per_span
        for _ in range(n_pan_per_span):
            cur_x += dx_s
            x_coords.append(round(cur_x, 6))
        support_panel_indices.append(len(x_coords) - 1)
    x_coords.append(round(cur_x + end_ovh, 6))
    total_panels = len(x_coords) - 1
    L_girder_tot = round(cur_x + 2.0 * end_ovh, 6)

    dx_ref = spec.span_lengths_m[0] / n_pan_per_span
    slab_t = spec.ds_m

    # Composite section parameters
    hw, tw = spec.hw_m, spec.tw_m
    bft, tft = spec.bft_m, spec.tft_m
    bfb, tfb = spec.bfb_m, spec.tfb_m
    D_steel = hw + tft + tfb

    # End cross girder & intermediate bracing
    xg_H = min(spec.xg_H_m, max(0.7, D_steel - 0.15))
    xg_B, xg_tf, xg_tw = spec.xg_B_m, spec.xg_tf_m, spec.xg_tw_m
    br_H = min(0.60, max(0.35, D_steel * 0.35))

    def dbuser_h(name: str, H: float, B: float, tw_: float, tf_: float, v_off: float) -> dict[str, Any]:
        sb: dict[str, Any] = {
            "SHAPE": "H",
            "DATATYPE": 2,
            "SECT_I": {"vSIZE": [H, B, tw_, tf_, B, tf_, 0.0, 0.0]},
            "USE_SHEAR_DEFORM": True,
            "USE_WARPING_EFFECT": False,
        }
        sb.update(offset_dict("CT", v_off))
        return {"SECTTYPE": "DBUSER", "SECT_NAME": name, "SECT_BEFORE": sb}

    def dbuser_sb(name: str, H: float, B: float) -> dict[str, Any]:
        sb: dict[str, Any] = {
            "SHAPE": "SB",
            "DATATYPE": 2,
            "SECT_I": {"vSIZE": [H, B]},
            "USE_SHEAR_DEFORM": True,
            "USE_WARPING_EFFECT": False,
        }
        sb.update(offset_dict("CT", 0.0))
        return {"SECTTYPE": "DBUSER", "SECT_NAME": name, "SECT_BEFORE": sb}

    if not is_box:
        def comp_sect(name: str, bc: float) -> dict[str, Any]:
            sb = {
                "SHAPE": "I",
                "SECT_I": {"vSIZE": [hw, tw, bft, tft, bfb, tfb]},
                "MATL_ELAST": round(es_ec, 6),
                "MATL_DENS": round(ds_dc, 6),
                "MATL_POIS_S": 0.30,
                "MATL_POIS_C": 0.20,
                "MATL_THERMAL": 1.2,
                "USE_MULTI_ELAST": True,
                "LONGTERM_ESEC": round(es_ec * 2.0, 4),
                "SHRINK_ESEC": round(es_ec * 1.5, 4),
                "USE_SHEAR_DEFORM": True,
                "USE_WARPING_EFFECT": False,
            }
            sb.update(offset_dict("CT"))
            return {"SECTTYPE": "COMPOSITE", "SECT_NAME": name, "SECT_BEFORE": sb, "SECT_AFTER": {"SLAB": [bc, slab_t, 0.0]}}

        a_main = _steel_i_area(hw, tw, bft, tft, bfb, tfb)
    else:
        # Steel Tub Trapezoidal Composite Section
        b1_tub = max(1.20, min(sp * 0.55, 2.20))
        b2_tub = max(0.90, b1_tub * 0.78)
        bf1_tub = max(0.35, bft)
        def comp_sect(name: str, bc: float) -> dict[str, Any]:
            sb = {
                "SHAPE": "Tub",
                "SECT_I": {"vSIZE": [hw, tw, b1_tub, bf1_tub, tft, b2_tub, 0.15, tfb, 0.0, 0.0]},
                "MATL_ELAST": round(es_ec, 6),
                "MATL_DENS": round(ds_dc, 6),
                "MATL_POIS_S": 0.30,
                "MATL_POIS_C": 0.20,
                "MATL_THERMAL": 1.2,
                "USE_MULTI_ELAST": True,
                "LONGTERM_ESEC": round(es_ec * 2.0, 4),
                "SHRINK_ESEC": round(es_ec * 1.5, 4),
                "USE_SHEAR_DEFORM": True,
                "USE_WARPING_EFFECT": False,
            }
            sb.update(offset_dict("CT"))
            return {"SECTTYPE": "COMPOSITE", "SECT_NAME": name, "SECT_BEFORE": sb, "SECT_AFTER": {"SLAB": [bc, slab_t, 0.0]}}

        a_main = _steel_tub_area(hw, tw, b1_tub, bf1_tub, tft, b2_tub, 0.15, tfb)

    bc_ext = cant + (sp / 2.0 if nG > 1 else spec.deck_width_m / 2.0)
    bc_int = sp if nG > 1 else spec.deck_width_m
    sect_payload = {
        "Assign": {
            "1": comp_sect("MAIN_EXT", round(bc_ext, 4)),
            "2": comp_sect("MAIN_INT", round(bc_int, 4)),
            "3": dbuser_h("END_XG", xg_H, xg_B, xg_tw, xg_tf, -slab_t),
            "4": dbuser_h("INT_BRACE", br_H, 0.20, 0.010, 0.012, -(slab_t + 0.13)),
            "5": dbuser_sb("DECK_STRIP", slab_t, dx_ref),
        }
    }
    push_and_log(mc, logs, "PUT", "/db/SECT", sect_payload, f"Composite Steel {'Tub' if is_box else 'I'} Sections (D_steel={D_steel:.3f}m, ds={slab_t:.3f}m)")

    # Nodes: Girder g (1..nG) -> node IDs g*100 + idx + 1 (shifted by +yc*tan_skew so all girders & bearings align with skew!)
    nodes: dict[str, dict[str, float]] = {}
    main_node_ids: list[int] = []
    for g_idx, yc in enumerate(girder_y, start=1):
        base = g_idx * 100
        for p_idx, xv in enumerate(x_coords):
            nid = base + p_idx + 1
            nodes[str(nid)] = {"X": round(xv + yc * tan_skew, 6), "Y": yc, "Z": 0.0}
            main_node_ids.append(nid)
    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes}, f"Created {len(nodes)} skewed superstructure deck-level nodes (skew={skew_deg:.1f} deg)")

    # Elements
    elems: dict[str, dict[str, Any]] = {}
    main_girder_eids: list[int] = []
    center_girder_eids: list[int] = []
    outer_g1_eids: list[int] = []
    outer_gn_eids: list[int] = []
    end_xg_eids: list[int] = []
    int_brace_eids: list[int] = []
    deck_strip_eids: list[int] = []

    eid = 1
    center_g_idx = (nG + 1) // 2
    for g_idx in range(1, nG + 1):
        sec_id = 1 if g_idx in (1, nG) else 2
        base = g_idx * 100
        for p_idx in range(total_panels):
            n1, n2 = base + p_idx + 1, base + p_idx + 2
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": sec_id, "NODE": [n1, n2], "ANGLE": 0}
            main_girder_eids.append(eid)
            if g_idx == center_g_idx and (1 <= p_idx <= total_panels - 2):
                center_girder_eids.append(eid)
            if g_idx == 1:
                outer_g1_eids.append(eid)
            if g_idx == nG:
                outer_gn_eids.append(eid)
            eid += 1

    # Handle single-tub case cleanly by creating 2 transverse edge dummy nodes per station only if nG == 1; normal bridges have nG >= 2
    supp_set = set(support_panel_indices)
    brace_set: set[int] = set()
    for s_idx in range(n_spans):
        p0 = 1 + s_idx * n_pan_per_span
        for q_frac in (4, 8, 12):
            p_b = p0 + (q_frac if n_pan_per_span == 16 else max(2, round(n_pan_per_span * q_frac / 16.0)))
            if p0 < p_b < p0 + n_pan_per_span:
                brace_set.add(p_b)

    for p_idx in range(1, total_panels):
        if nG < 2:
            continue
        for g_idx in range(1, nG):
            n1 = g_idx * 100 + p_idx + 1
            n2 = (g_idx + 1) * 100 + p_idx + 1
            if p_idx in supp_set:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 3, "NODE": [n1, n2], "ANGLE": 0}
                end_xg_eids.append(eid)
            elif p_idx in brace_set:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 4, "NODE": [n1, n2], "ANGLE": 0}
                int_brace_eids.append(eid)
            else:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_noden"], "SECT": 5, "NODE": [n1, n2], "ANGLE": 0}
                deck_strip_eids.append(eid)
            eid += 1

    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/ELEM",
        {"Assign": elems},
        f"Created {len(elems)} beams: main={len(main_girder_eids)}, end_xg={len(end_xg_eids)}, brace={len(int_brace_eids)}, strips={len(deck_strip_eids)}",
    )

    # Groups (must exist before bearings & CS!)
    z_brg_top = -(slab_t + D_steel)
    z_brg_bot = z_brg_top - spec.brg_h_m

    brg_requests: list[tuple[int, int, float, float, float]] = []
    fix_x_flags: list[bool] = []
    guide_y_flags: list[bool] = []
    b_seq = 1
    for s_line_i, p_idx in enumerate(support_panel_indices):
        x_sup = x_coords[p_idx]
        # Last abutment (A2) or center pier (if multi-span) is fixed in X; A1 and outer ends free in X
        is_fixed_x = (s_line_i == len(support_panel_indices) - 1) if n_spans == 1 else (s_line_i == 1)
        for g_idx, by in enumerate(girder_y, start=1):
            bx = round(x_sup + by * tan_skew, 6)
            master_nid = g_idx * 100 + p_idx + 1
            brg_top_nid = 1000 + b_seq
            brg_requests.append((master_nid, brg_top_nid, bx, by, z_brg_top))
            fix_x_flags.append(is_fixed_x)
            guide_y_flags.append(g_idx == center_g_idx or is_fixed_x)
            b_seq += 1

    brg_all_nodes = [item[1] for item in brg_requests] + [item[1] + 100 for item in brg_requests]
    cross_eids = end_xg_eids + int_brace_eids + deck_strip_eids

    from app.civil_nx_builders.substructure_3d import attach_common_3d_substructure, push_substructure_env_loads
    support_x_stations = [x_coords[p_idx] for p_idx in support_panel_indices]
    sub_meta = attach_common_3d_substructure(
        mc, spec, brg_requests, fix_x_flags, guide_y_flags, support_x_stations, logs, has_cs=True, z_deck_top=0.0
    )
    sup_nodes = sub_meta["support_nodes"]

    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/GRUP",
        {
            "Assign": {
                "1": {"NAME": "MAIN_GIRDERS", "P_TYPE": 0, "N_LIST": main_node_ids, "E_LIST": main_girder_eids},
                "2": {"NAME": "END_XG", "P_TYPE": 0, "N_LIST": [], "E_LIST": end_xg_eids},
                "3": {"NAME": "INT_BRACING", "P_TYPE": 0, "N_LIST": [], "E_LIST": int_brace_eids},
                "4": {"NAME": "DECK_TRANS_STRIPS", "P_TYPE": 0, "N_LIST": [], "E_LIST": deck_strip_eids},
                "5": {"NAME": "BRG_NODES", "P_TYPE": 0, "N_LIST": sub_meta["sub_node_ids"], "E_LIST": sub_meta["sub_elem_ids"]},
                "6": {"NAME": "CROSS_BEAMS", "P_TYPE": 0, "N_LIST": [], "E_LIST": cross_eids},
                "7": {"NAME": "SUBSTRUCTURE_3D", "P_TYPE": 0, "N_LIST": sub_meta["sub_node_ids"], "E_LIST": sub_meta["sub_elem_ids"]},
            }
        },
        "7 Structure Groups defined (incl. Full 3D Substructure & Piles)",
    )
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/LDGR",
        {"Assign": {"1": {"NAME": "LG_SW_STEEL"}, "2": {"NAME": "LG_WET_CONC"}, "3": {"NAME": "LG_SIDL_WC"}, "4": {"NAME": "LG_SIDL_CB"}}},
        "4 Load Groups",
    )

    # Static Loads (4 CS + Post-CS IRC:6 Thermal/Braking/Wind/Earth/Water)
    stl_stld: dict[str, Any] = {
        "1": {"NO": 1, "NAME": "SW_STEEL", "TYPE": "CS", "DESC": "Steel self weight"},
        "2": {"NO": 2, "NAME": "WET_CONC", "TYPE": "CS", "DESC": "Wet deck slab"},
        "3": {"NO": 3, "NAME": "SIDL_WC", "TYPE": "CS", "DESC": "Wearing coat"},
        "4": {"NO": 4, "NAME": "SIDL_CB", "TYPE": "CS", "DESC": "Crash barriers"},
        "5": {"NO": 5, "NAME": "TEMP_POS", "TYPE": "T", "DESC": f"IRC:6 uniform thermal +{spec.thermal_delta_t_c:.0f}C"},
        "6": {"NO": 6, "NAME": "BRK_LONG", "TYPE": "B", "DESC": "IRC:6 Cl.211 braking force"},
        "7": {"NO": 7, "NAME": "WIND_TRANS", "TYPE": "W", "DESC": f"IRC:6 Cl.209 wind Vb={spec.wind_vb_mps:.0f} m/s"},
    }
    nx_lc_s = 8
    if spec.curve_radius_m and spec.curve_radius_m > 10.0:
        stl_stld[str(nx_lc_s)] = {"NO": nx_lc_s, "NAME": "CENT_TRANS", "TYPE": "CF", "DESC": f"IRC:6 Cl.212 centrifugal R={spec.curve_radius_m:.0f}m"}
        nx_lc_s += 1
    if sub_meta.get("has_earth_ep"):
        stl_stld[str(nx_lc_s)] = {"NO": nx_lc_s, "NAME": "EARTH_EP", "TYPE": "EP", "DESC": "IRC:6 Active Rankine Earth Pressure + 1.2m Surcharge"}
        nx_lc_s += 1
    if sub_meta.get("has_water_curr"):
        stl_stld[str(nx_lc_s)] = {"NO": nx_lc_s, "NAME": "WATER_CURR", "TYPE": "WP", "DESC": "IRC:6 Cl.210 River Hydrodynamic Current on Piers"}
        nx_lc_s += 1
    push_and_log(mc, logs, "PUT", "/db/STLD", {"Assign": stl_stld}, f"{len(stl_stld)} Steel Composite CS + Post-CS IRC:6 Load Cases")
    push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "SW_STEEL", "GROUP_NAME": "LG_SW_STEEL", "FV": [0, 0, -1]}}}, "BODF Z=-1")
    push_substructure_env_loads(mc, sub_meta, logs)

    # Compute exact distributed tributary deck + SIDL weights per girder
    # Trib widths sum exactly to deck_width_m (WET_CONC) and cw_width_m (SIDL_WC)
    trib_w: list[float] = []
    for gi in range(nG):
        left_w = cant if gi == 0 else sp / 2.0
        right_w = cant if gi == nG - 1 else sp / 2.0
        trib_w.append(left_w + right_w)
    sum_tw = sum(trib_w) or spec.deck_width_m
    trib_cw = [tw_i * (spec.cw_width_m / sum_tw) for tw_i in trib_w]
    w_cb_total = 16.0 + spec.footpath * 6.0  # kN/m total crash barriers + footpath

    bmld_tmp: dict[int, list[dict[str, Any]]] = {}

    def add_bmld(eids: list[int], lc: str, lg: str, udl: float) -> None:
        for e in eids:
            lst = bmld_tmp.setdefault(e, [])
            lst.append({"ID": len(lst) + 1, "LCNAME": lc, "GROUP_NAME": lg, "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0, 1, 0, 0], "P": [udl, udl, 0, 0]})

    w_wet_per_m = 0.0
    w_wc_per_m = 0.0
    for g_idx in range(1, nG + 1):
        eids_g = main_girder_eids[(g_idx - 1) * total_panels: g_idx * total_panels]
        u_wet = -(trib_w[g_idx - 1] * slab_t * 25.0)
        u_wc = -(trib_cw[g_idx - 1] * spec.wc_m * 22.0)
        add_bmld(eids_g, "WET_CONC", "LG_WET_CONC", round(u_wet, 4))
        add_bmld(eids_g, "SIDL_WC", "LG_SIDL_WC", round(u_wc, 4))
        w_wet_per_m += abs(u_wet)
        w_wc_per_m += abs(u_wc)
    if nG >= 2:
        add_bmld(outer_g1_eids, "SIDL_CB", "LG_SIDL_CB", -(w_cb_total / 2.0))
        add_bmld(outer_gn_eids, "SIDL_CB", "LG_SIDL_CB", -(w_cb_total / 2.0))
    else:
        add_bmld(outer_g1_eids, "SIDL_CB", "LG_SIDL_CB", -w_cb_total)

    env_stl = create_braking_wind_centrifugal(
        mc, spec, main_girder_eids, outer_g1_eids, bmld_tmp,
        exposed_h_m=D_steel + slab_t + 1.10, n_lines_override=nG,
    )
    push_and_log(
        mc, logs, "PUT", "/db/BMLD",
        {"Assign": {str(e): {"ITEMS": itms} for e, itms in bmld_tmp.items()}},
        f"Applied WET_CONC ({w_wet_per_m:.2f}), SIDL_WC ({w_wc_per_m:.2f}), SIDL_CB ({w_cb_total:.2f}) + Post-CS BRK={env_stl['braking_total_kN']:.1f}kN, WIND={env_stl['wind_total_kN']:.1f}kN",
    )
    create_thermal_loads(mc, spec, main_girder_eids, None, logs, is_psc_section=False)

    # Exact Hand Dead Load Calculation matching FEM mesh lengths
    trans_len = max(0.0, girder_y[-1] - girder_y[0]) * sec_skew
    a_xg = 2.0 * xg_B * xg_tf + max(0.05, xg_H - 2.0 * xg_tf) * xg_tw
    a_br = 2.0 * 0.20 * 0.012 + max(0.05, br_H - 0.024) * 0.010
    wt_steel_kn = (nG * a_main * L_girder_tot + (len(end_xg_eids) / max(1, nG - 1)) * a_xg * trans_len + (len(int_brace_eids) / max(1, nG - 1)) * a_br * trans_len) * 76.97
    hand_dl_kn = wt_steel_kn + (w_wet_per_m + w_wc_per_m + w_cb_total) * L_girder_tot

    create_seismic_eigen(mc, spec, ["SW_STEEL", "WET_CONC", "SIDL_WC", "SIDL_CB"], 3.0, logs)
    mv_lcs = create_irc_moving_loads(
        mc,
        spec,
        center_girder_eids,
        max(spec.span_lengths_m),
        "CROSS_BEAMS" if cross_eids else "",
        logs,
        lane_ref_y=girder_y[center_g_idx - 1],
        cross_y_half=(abs(girder_y[-1]) if len(girder_y) > 1 else None),
    )

    # 4-Stage Unshored Construction Stages + CSCS (including 3D Substructure & Scour Soil Springs!)
    stag = {
        "Assign": {
            "1": {
                "NAME": "CS1", "DURATION": 10, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 1, "ADD_STEP": [],
                "ACT_ELEM": [
                    {"GRUP_NAME": "MAIN_GIRDERS", "AGE": 0},
                    *([{"GRUP_NAME": "END_XG", "AGE": 0}] if end_xg_eids else []),
                    *([{"GRUP_NAME": "INT_BRACING", "AGE": 0}] if int_brace_eids else []),
                    {"GRUP_NAME": "SUBSTRUCTURE_3D", "AGE": 28},
                ],
                "ACT_BNGR": [
                    {"BNGR_NAME": "SUP_FIXED", "POS": "DEFORMED"},
                    {"BNGR_NAME": "RIG_BRG", "POS": "DEFORMED"},
                    {"BNGR_NAME": "ELNK_BRG", "POS": "DEFORMED"},
                    {"BNGR_NAME": "RIG_PIER_CAP", "POS": "DEFORMED"},
                    {"BNGR_NAME": "BNGR_SOIL", "POS": "DEFORMED"},
                ],
                "ACT_LOAD": [{"LOAD_NAME": "LG_SW_STEEL", "DAY": "FIRST"}],
            },
            "2": {"NAME": "CS2", "DURATION": 14, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 2, "ADD_STEP": [], "ACT_LOAD": [{"LOAD_NAME": "LG_WET_CONC", "DAY": "FIRST"}]},
            "3": {"NAME": "CS3", "DURATION": 14, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 3, "ADD_STEP": [], "ACT_ELEM": [{"GRUP_NAME": "DECK_TRANS_STRIPS", "AGE": 14}] if deck_strip_eids else []},
            "4": {"NAME": "CS4", "DURATION": 10000, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 4, "ADD_STEP": [], "ACT_LOAD": [{"LOAD_NAME": "LG_SIDL_WC", "DAY": "FIRST"}, {"LOAD_NAME": "LG_SIDL_CB", "DAY": "FIRST"}]},
        }
    }
    push_and_log(mc, logs, "PUT", "/db/STAG", stag, "4 Construction Stages CS1..CS4 (with 3D Substructure)")

    def cscs_entry(sec_id: int) -> dict[str, Any]:
        return {
            "SEC": sec_id,
            "ASTAGE": "CS1",
            "TYPE": "NORMAL",
            "bTAP": False,
            "vPARTINFO": [
                {"PART": 1, "MTYPE": "ELEM", "MAT": "", "CSTAGE": "CS1", "AGE": 0, "PARTINFO_H": 0.0, "PARTINFO_VS": 0, "PARTINFO_M": 0, "AREA": 1, "ASY": 1, "ASZ": 1, "IXX": 1, "IYY": 1, "IZZ": 1, "WAREA": 1, "IW": 1},
                {"PART": 2, "MTYPE": "MATL", "MAT": str(mats["conc_noden"]), "CSTAGE": "CS3", "AGE": 14, "PARTINFO_H": slab_t, "PARTINFO_VS": 0, "PARTINFO_M": 0, "AREA": 1, "ASY": 1, "ASZ": 1, "IXX": 1, "IYY": 1, "IZZ": 1, "WAREA": 1, "IW": 1},
            ],
        }

    push_and_log(mc, logs, "PUT", "/db/CSCS", {"Assign": {"1": cscs_entry(1), "2": cscs_entry(2)}}, "CSCS Part 1=Steel@CS1, Part 2=DECK_NODEN@CS3 Age 14d")
    create_codes_and_combos(
        mc, True, "CS4", True, [], logs,
        has_thermal=True,
        has_braking=True,
        has_wind=True,
        has_sv=("MV_SV_385MT" in mv_lcs),
        has_earth=bool(sub_meta.get("has_earth_ep")),
        has_water=bool(sub_meta.get("has_water_curr")),
    )

    mid_panel_idx = 1 + n_pan_per_span // 2
    mid_nodes = [g * 100 + mid_panel_idx + 1 for g in range(1, nG + 1)]
    real_3d_eids = main_girder_eids + end_xg_eids + int_brace_eids + sub_meta["visible_sub_eids"]
    return {
        **sub_meta,
        "support_nodes": sup_nodes,
        "check_disp_nodes": mid_nodes,
        "main_eids": main_girder_eids,
        "deck_strip_eids": deck_strip_eids,
        "end_diaph_eids": end_xg_eids,
        "int_diaph_eids": int_brace_eids,
        "brace_spacing_m": round(float(max(spec.span_lengths_m)) / 4.0, 3),
        "panel_len_m": round(float(max(spec.span_lengths_m)) / max(1, n_pan_per_span), 4),
        "all_beam_eids": main_girder_eids + end_xg_eids + int_brace_eids,
        "real_3d_eids": real_3d_eids,
        "has_cs": True,
        "final_stage": "CS4",
        "is_composite": True,
        "is_truss": False,
        "hand_dl_kn": hand_dl_kn,
        "computed_steel_mt": round(wt_steel_kn / 9.806 * 1.12, 2),
        "computed_conc_m3": round(spec.deck_width_m * slab_t * spec.L_exp_m, 2),
        "n_bearings": sub_meta["n_bearings"],
    }
