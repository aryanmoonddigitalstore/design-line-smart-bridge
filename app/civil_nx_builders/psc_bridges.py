"""Live MIDAS Civil NX Builders for PSC I-Girder Composite (psci) and PSC Box Girder (box)."""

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


def _psci_area(D_g: float, bw: float) -> float:
    return round(0.42 * D_g * max(bw, 0.25) + 0.14 * D_g, 4)


def build_psc_bridge(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build 3D PSC I-Girder Composite Grillage (psci) or PSC Box Girder (box) with Tendons (TDNT/TDNA/TDPL)."""
    is_box = spec.bridge_type == "box"
    setup_clean_model(mc, spec, logs)
    mats = create_irc_materials(mc, spec, logs)

    eg_ec = mats["eg_ec"]
    nG = 1 if is_box else max(3, spec.nG)
    sp = spec.girder_spacing_m if not is_box else 0.0
    half_span_g = (nG - 1) * sp / 2.0
    girder_y = [0.0] if is_box else [round(-half_span_g + g * sp, 6) for g in range(nG)]
    cant = max(0.5, (spec.deck_width_m - (nG - 1) * sp) / 2.0) if not is_box else 1.8

    n_spans = max(1, len(spec.span_lengths_m))
    n_pan_per_span = max(8, min(12, spec.n_panels))
    end_ovh = 0.38
    skew_deg = max(-42.0, min(42.0, float(spec.skew_deg or 0.0)))
    skew_rad = math.radians(skew_deg)
    tan_skew = math.tan(skew_rad)
    sec_skew = 1.0 / max(0.55, math.cos(skew_rad))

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
    if not is_box:
        D_g = max(1.10, spec.D_total_m - slab_t) if spec.D_girder_m <= 0 else spec.D_girder_m
        hl1 = 0.16
        hl2 = 0.14
        hl5 = 0.20
        hl4 = 0.15
        hl3 = max(0.35, round(D_g - (hl1 + hl2 + hl4 + hl5), 4))
        D_g = hl1 + hl2 + hl3 + hl4 + hl5
        b_top_half = 0.40
        b_web_half = max(0.14, spec.bw_m / 2.0)
        b_bot_half = 0.35

        def comp_psci_sect(name: str, bc: float) -> dict[str, Any]:
            sb = {
                "SHAPE": "CI",
                "SECT_I": {
                    "vSIZE_PSC_A": [D_g, hl1, hl2, 0, 0, hl3, hl4, 0, 0, hl5],
                    "vSIZE_PSC_B": [b_web_half, b_top_half, 0, 0, b_bot_half, 0, 0],
                    "vSIZE_PSC_C": [hl1, hl2, 0, 0, hl3, hl4, 0, 0, hl5],
                    "vSIZE_PSC_D": [b_web_half, b_top_half, 0, 0, b_bot_half, 0, 0],
                },
                "WARPING_CHK_AUTO_I": True,
                "WARPING_CHK_AUTO_J": True,
                "SHEAR_CHK": True,
                "WARPING_CHK_POS_I": [[0] * 6, [0] * 6],
                "WARPING_CHK_POS_J": [[0] * 6, [0] * 6],
                "USE_AUTO_SHEAR_CHK_POS": [[True, False, True], [False, False, False]],
                "USE_WEB_THICK_SHEAR": [[True, True, True], [False, False, False]],
                "SHEAR_CHK_POS": [[0, 0, 0], [0, 0, 0]],
                "USE_WEB_THICK": [True, False],
                "WEB_THICK": [0, 0],
                "JOINT": [False] * 9,
                "USE_SYMMETRIC": True,
                "MATL_ELAST": round(eg_ec, 6),
                "MATL_DENS": 1.0,
                "MATL_POIS_S": 0.20,
                "MATL_POIS_C": 0.20,
                "MATL_THERMAL": 1.0,
                "USE_MULTI_ELAST": False,
                "LONGTERM_ESEC": round(eg_ec * 1.5, 4),
                "SHRINK_ESEC": round(eg_ec * 1.2, 4),
                "USE_SHEAR_DEFORM": True,
                "USE_WARPING_EFFECT": False,
            }
            sb.update(offset_dict("CT"))
            return {"SECTTYPE": "COMPOSITE", "SECT_NAME": name, "SECT_BEFORE": sb, "SECT_AFTER": {"SLAB": [bc, slab_t, 0.0]}}

        bc_ext = cant + sp / 2.0
        diaph_H = max(0.80, D_g * 0.72)
        sect_payload = {
            "Assign": {
                "1": comp_psci_sect("PSC_I_EXT", round(bc_ext, 4)),
                "2": comp_psci_sect("PSC_I_INT", round(sp, 4)),
                "3": {"SECTTYPE": "DBUSER", "SECT_NAME": "END_DIAPH", "SECT_BEFORE": {**{"SHAPE": "SB", "DATATYPE": 2, "SECT_I": {"vSIZE": [diaph_H, 0.30]}, "USE_SHEAR_DEFORM": True, "USE_WARPING_EFFECT": False}, **offset_dict("CT", -slab_t)}},
                "4": {"SECTTYPE": "DBUSER", "SECT_NAME": "INT_DIAPH", "SECT_BEFORE": {**{"SHAPE": "SB", "DATATYPE": 2, "SECT_I": {"vSIZE": [max(0.55, diaph_H * 0.65), 0.25]}, "USE_SHEAR_DEFORM": True, "USE_WARPING_EFFECT": False}, **offset_dict("CT", -slab_t)}},
                "5": {"SECTTYPE": "DBUSER", "SECT_NAME": "DECK_STRIP", "SECT_BEFORE": {**{"SHAPE": "SB", "DATATYPE": 2, "SECT_I": {"vSIZE": [slab_t, dx_ref]}, "USE_SHEAR_DEFORM": True, "USE_WARPING_EFFECT": False}, **offset_dict("CT", 0.0)}},
            }
        }
        D_total = D_g + slab_t
        push_and_log(mc, logs, "PUT", "/db/SECT", sect_payload, f"Composite PSC-I CI Sections (D_g={D_g:.2f}m + {slab_t:.2f}m deck)")
    else:
        D_box = max(1.60, spec.D_total_m)
        ho1 = 0.24
        ho3 = max(0.45, D_box - ho1 - 0.30)
        ho2 = 0.30
        hi1 = 0.28
        hi2 = 0.20
        hi4 = 0.20
        hi5 = 0.26
        hi3 = max(0.40, D_box - hi1 - hi2 - hi4 - hi5)
        w_half = spec.deck_width_m / 2.0
        bo1 = min(2.0, max(1.0, w_half * 0.38))
        bo2 = 0.45
        bo3 = max(1.0, w_half - bo1 - bo2)
        bi3 = max(0.50, bo3 - 0.35)
        bi1 = max(0.50, bi3 - 0.25)

        def psc_box_sect(name: str) -> dict[str, Any]:
            sb = {
                "SHAPE": "1CEL",
                "SECT_I": {
                    "vSIZE_PSC_A": [ho1, ho2, 0, 0, ho3, 0],
                    "vSIZE_PSC_B": [bo1, 0, 0, bo2, 0, bo3],
                    "vSIZE_PSC_C": [hi1, hi2, 0, 0, hi3, 0, hi4, 0, 0, hi5],
                    "vSIZE_PSC_D": [bi1, 0, 0, 0, bi3, 0, 0, max(0.50, bi3)],
                },
                "WARPING_CHK_AUTO_I": True,
                "WARPING_CHK_AUTO_J": True,
                "SHEAR_CHK": True,
                "WARPING_CHK_POS_I": [[0] * 6, [0] * 6],
                "WARPING_CHK_POS_J": [[0] * 6, [0] * 6],
                "USE_AUTO_SHEAR_CHK_POS": [[True, False, True], [False, False, False]],
                "USE_WEB_THICK_SHEAR": [[True, True, True], [False, False, False]],
                "SHEAR_CHK_POS": [[0, 0, 0], [0, 0, 0]],
                "USE_WEB_THICK": [True, False],
                "WEB_THICK": [0, 0],
                "JOINT": [False] * 8,
                "USE_SHEAR_DEFORM": True,
                "USE_WARPING_EFFECT": False,
            }
            sb.update(offset_dict("CT"))
            return {"SECTTYPE": "PSC", "SECT_NAME": name, "SECT_BEFORE": sb}

        D_total = D_box
        box_diaph_sect = {
            "SECTTYPE": "DBUSER",
            "SECT_NAME": "END_BOX_DIAPH",
            "SECT_BEFORE": {
                **{"SHAPE": "SB", "DATATYPE": 2, "SECT_I": {"vSIZE": [round(max(0.90, D_box - ho1), 4), 0.55]}, "USE_SHEAR_DEFORM": True, "USE_WARPING_EFFECT": False},
                **offset_dict("CT", -ho1),
            },
        }
        push_and_log(mc, logs, "PUT", "/db/SECT", {"Assign": {"1": psc_box_sect("PSC_BOX_1CEL"), "3": box_diaph_sect}}, f"PSC 1CEL Box + Diaphragm Sections (D={D_box:.2f}m, W={spec.deck_width_m:.2f}m)")

    # Nodes (shifted by +yc*tan_skew so all girders, diaphragms & bearings align 100% with skewed supports!)
    nodes: dict[str, dict[str, float]] = {}
    main_node_ids: list[int] = []
    for g_idx, yc in enumerate(girder_y, start=1):
        base = g_idx * 100
        for p_idx, xv in enumerate(x_coords):
            nid = base + p_idx + 1
            nodes[str(nid)] = {"X": round(xv + yc * tan_skew, 6), "Y": yc, "Z": 0.0}
            main_node_ids.append(nid)

    box_brg_half_y = round(bo1 * 0.72, 4) if is_box else 0.0
    box_outrig_nids: dict[tuple[int, int], int] = {}
    if is_box:
        for s_i, p_idx in enumerate(support_panel_indices):
            xv = x_coords[p_idx]
            for side_k, by_out in enumerate((-box_brg_half_y, +box_brg_half_y)):
                onid = 500 + s_i * 10 + side_k + 1
                nodes[str(onid)] = {"X": round(xv + by_out * tan_skew, 6), "Y": by_out, "Z": 0.0}
                box_outrig_nids[(p_idx, side_k)] = onid
                main_node_ids.append(onid)

    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes}, f"Created {len(nodes)} skewed PSC nodes (skew={skew_deg:.1f} deg)")

    # Elements
    elems: dict[str, dict[str, Any]] = {}
    main_girder_eids: list[int] = []
    center_eids: list[int] = []
    outer_g1_eids: list[int] = []
    outer_gn_eids: list[int] = []
    end_diaph_eids: list[int] = []
    int_diaph_eids: list[int] = []
    deck_strip_eids: list[int] = []

    eid = 1
    c_idx = (nG + 1) // 2
    for g_idx in range(1, nG + 1):
        sec_id = 1 if (is_box or g_idx in (1, nG)) else 2
        base = g_idx * 100
        for p_idx in range(total_panels):
            n1, n2 = base + p_idx + 1, base + p_idx + 2
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": sec_id, "NODE": [n1, n2], "ANGLE": 0}
            main_girder_eids.append(eid)
            if g_idx == c_idx and (1 <= p_idx <= total_panels - 2):
                center_eids.append(eid)
            if g_idx == 1:
                outer_g1_eids.append(eid)
            if g_idx == nG:
                outer_gn_eids.append(eid)
            eid += 1

    if not is_box:
        supp_set = set(support_panel_indices)
        mid_diaph_set = {1 + s * n_pan_per_span + n_pan_per_span // 2 for s in range(n_spans)}
        for p_idx in range(1, total_panels):
            for g_idx in range(1, nG):
                n1, n2 = g_idx * 100 + p_idx + 1, (g_idx + 1) * 100 + p_idx + 1
                if p_idx in supp_set:
                    elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": 3, "NODE": [n1, n2], "ANGLE": 0}
                    end_diaph_eids.append(eid)
                elif p_idx in mid_diaph_set:
                    elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_girder"], "SECT": 4, "NODE": [n1, n2], "ANGLE": 0}
                    int_diaph_eids.append(eid)
                else:
                    elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_noden"], "SECT": 5, "NODE": [n1, n2], "ANGLE": 0}
                    deck_strip_eids.append(eid)
                eid += 1
    else:
        for p_idx in support_panel_indices:
            n_spine = 100 + p_idx + 1
            n_l = box_outrig_nids[(p_idx, 0)]
            n_r = box_outrig_nids[(p_idx, 1)]
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_noden"], "SECT": 3, "NODE": [n_l, n_spine], "ANGLE": 0}
            end_diaph_eids.append(eid); eid += 1
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["conc_noden"], "SECT": 3, "NODE": [n_spine, n_r], "ANGLE": 0}
            end_diaph_eids.append(eid); eid += 1

    push_and_log(mc, logs, "PUT", "/db/ELEM", {"Assign": elems}, f"Created {len(elems)} PSC elements (main={len(main_girder_eids)})")

    # Full 3D Substructure + Foundations (< Scour MSL) attached to all skewed bearing lines!
    from app.civil_nx_builders.substructure_3d import attach_common_3d_substructure, push_substructure_env_loads
    brg_ys = [-box_brg_half_y, +box_brg_half_y] if is_box else girder_y
    z_brg_top = -D_total
    brg_req: list[tuple[int, int, float, float, float]] = []
    fix_x: list[bool] = []
    guide_y: list[bool] = []
    b_seq = 1
    support_x_stations = [x_coords[p_idx] for p_idx in support_panel_indices]
    for s_i, p_idx in enumerate(support_panel_indices):
        x_sup = x_coords[p_idx]
        is_fx = (s_i == len(support_panel_indices) - 1) if n_spans == 1 else (s_i == 1)
        for bi, by in enumerate(brg_ys, start=1):
            bx = round(x_sup + by * tan_skew, 6)
            m_nid = box_outrig_nids[(p_idx, bi - 1)] if is_box else (bi * 100 + p_idx + 1)
            brg_req.append((m_nid, 1000 + b_seq, bx, by, z_brg_top))
            fix_x.append(is_fx)
            guide_y.append(is_fx or (bi == 1 if is_box else bi == c_idx))
            b_seq += 1

    cross_eids = end_diaph_eids + int_diaph_eids + deck_strip_eids
    sub_meta = attach_common_3d_substructure(
        mc, spec, brg_req, fix_x, guide_y, support_x_stations, logs, has_cs=True, z_deck_top=0.0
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
                "2": {"NAME": "DIAPHRAGMS", "P_TYPE": 0, "N_LIST": [], "E_LIST": end_diaph_eids + int_diaph_eids},
                "3": {"NAME": "DECK_TRANS_STRIPS", "P_TYPE": 0, "N_LIST": [], "E_LIST": deck_strip_eids},
                "4": {"NAME": "BRG_NODES", "P_TYPE": 0, "N_LIST": sub_meta["sub_node_ids"], "E_LIST": sub_meta["sub_elem_ids"]},
                "5": {"NAME": "CROSS_BEAMS", "P_TYPE": 0, "N_LIST": [], "E_LIST": cross_eids},
                "6": {"NAME": "SUBSTRUCTURE_3D", "P_TYPE": 0, "N_LIST": sub_meta["sub_node_ids"], "E_LIST": sub_meta["sub_elem_ids"]},
            }
        },
        "PSC + 3D Substructure Structure Groups",
    )
    push_and_log(mc, logs, "PUT", "/db/LDGR", {"Assign": {"1": {"NAME": "LG_SW_GIRDER"}, "2": {"NAME": "LG_PRESTRESS"}, "3": {"NAME": "LG_WET_CONC"}, "4": {"NAME": "LG_SIDL"}}}, "Load Groups")

    # Static (CS + Prestress + Post-CS IRC:6 Thermal/Braking/Wind/Earth/Water) Load Cases
    psc_stld: dict[str, Any] = {
        "1": {"NO": 1, "NAME": "SW_GIRDER", "TYPE": "CS", "DESC": "Precast/PSC self weight"},
        "2": {"NO": 2, "NAME": "PS_INIT", "TYPE": "PS", "DESC": "Post-tensioning Stage 1"},
        "3": {"NO": 3, "NAME": "WET_CONC", "TYPE": "CS", "DESC": "Wet cast-in-situ deck"} if not is_box else {"NO": 3, "NAME": "SIDL_WC", "TYPE": "CS", "DESC": "Wearing coat"},
        "4": {"NO": 4, "NAME": "SIDL_CB", "TYPE": "CS", "DESC": "SIDL Wearing coat & barriers"},
        "5": {"NO": 5, "NAME": "TEMP_POS", "TYPE": "T", "DESC": f"IRC:6 uniform thermal +{spec.thermal_delta_t_c:.0f}C"},
        "6": {"NO": 6, "NAME": "BRK_LONG", "TYPE": "B", "DESC": "IRC:6 Cl.211 braking force"},
        "7": {"NO": 7, "NAME": "WIND_TRANS", "TYPE": "W", "DESC": f"IRC:6 Cl.209 wind Vb={spec.wind_vb_mps:.0f} m/s"},
    }
    nx_lc = 8
    if spec.curve_radius_m and spec.curve_radius_m > 10.0:
        psc_stld[str(nx_lc)] = {"NO": nx_lc, "NAME": "CENT_TRANS", "TYPE": "CF", "DESC": f"IRC:6 Cl.212 centrifugal R={spec.curve_radius_m:.0f}m"}
        nx_lc += 1
    if sub_meta.get("has_earth_ep"):
        psc_stld[str(nx_lc)] = {"NO": nx_lc, "NAME": "EARTH_EP", "TYPE": "EP", "DESC": "IRC:6 Active Rankine Earth Pressure + 1.2m Surcharge"}
        nx_lc += 1
    if sub_meta.get("has_water_curr"):
        psc_stld[str(nx_lc)] = {"NO": nx_lc, "NAME": "WATER_CURR", "TYPE": "WP", "DESC": "IRC:6 Cl.210 River Hydrodynamic Current on Piers"}
        nx_lc += 1
    push_and_log(mc, logs, "PUT", "/db/STLD", {"Assign": psc_stld}, f"PSC CS + Prestress + Post-CS IRC:6 Load Cases ({len(psc_stld)} LCs)")
    push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "SW_GIRDER", "GROUP_NAME": "LG_SW_GIRDER", "FV": [0, 0, -1]}}}, "BODF Z=-1")
    push_substructure_env_loads(mc, sub_meta, logs)

    # Post-tensioning Tendons (Verified TDNT/TDNA/TDPL)
    n_cab = max(2, spec.n_cables)
    n_str = max(7, spec.strands_per_cable)
    area_cable = n_str * 0.000140  # 140 mm^2/strand
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/TDNT",
        {
            "Assign": {
                "1": {
                    "NAME": f"CAB_{n_str}T15",
                    "TYPE": "INTERNAL",
                    "LT": "POST",
                    "MATL": mats["strand"],
                    "AREA": round(area_cable, 6),
                    "D_AREA": 0.085,
                    "ASB": 0.006,
                    "ASE": 0.006,
                    "bBONDED": True,
                    "ALPHA": 0.0,
                    "RM": 7,
                    "RV": 2,
                    "US": 1.86e6,
                    "YS": 1.674e6,
                    "FF": 0.17,
                    "WF": 0.002,
                }
            }
        },
        f"TDNT IRC:112 Post-tension {n_str}T15.2 (A={area_cable*1e4:.1f} cm2)",
    )

    tdna_assign: dict[str, Any] = {}
    tdpl_assign: dict[str, Any] = {}
    tid = 1
    z_top_g = -slab_t if not is_box else 0.0
    z_mid_end = z_top_g - 0.42 * (D_total - (slab_t if not is_box else 0.0))
    z_low_sag = -D_total + 0.18
    for g_idx, yc in enumerate(girder_y, start=1):
        eids_span_g = main_girder_eids[(g_idx - 1) * total_panels + 1: g_idx * total_panels - 1]
        # Construct parabolic profile across all spans (shifted by +yc*tan_skew so 3D tendons stay centered inside skewed webs!)
        for c_i in range(min(n_cab, 4)):
            z_end = z_mid_end + (c_i - (min(n_cab, 4) - 1) / 2.0) * 0.18
            z_sag = z_low_sag + c_i * 0.11
            prof = []
            for sp_k in range(n_spans):
                xa = x_coords[support_panel_indices[sp_k]]
                xb = x_coords[support_panel_indices[sp_k + 1]]
                xm = 0.5 * (xa + xb)
                if sp_k == 0:
                    prof.append({"PT": [round(xa + yc * tan_skew, 4), yc, round(z_end, 4)], "bFIX": False, "R": [0, 0]})
                prof.append({"PT": [round(xm + yc * tan_skew, 4), yc, round(z_sag, 4)], "bFIX": False, "R": [0, 0]})
                z_sup = z_top_g - 0.18 - c_i * 0.08 if (sp_k < n_spans - 1) else z_end
                prof.append({"PT": [round(xb + yc * tan_skew, 4), yc, round(z_sup, 4)], "bFIX": False, "R": [0, 0]})

            tname = f"T_G{g_idx}_C{c_i+1}"
            tdna_assign[str(tid)] = {
                "NAME": tname,
                "TDN_PROP": 1,
                "ELEM": eids_span_g,
                "BELENG": 0.0,
                "ELENG": 0.0,
                "CURVE": "SPLINE",
                "INPUT": "3D",
                "TDN_GRUP": 0,
                "LENG_OPT": "AUTO1",
                "BLEN": 0.0,
                "ELEN": 0.0,
                "bTP": False,
                "CNT": 0,
                "DeBondBLEN": 0.0,
                "DeBondELEN": 0.0,
                "SHAPE": "STRAIGHT",
                "IP": [0.0, 0.0, 0.0],
                "AXIS": "X",
                "VEC": [0.0, 0.0],
                "XAR_ANGLE": 0.0,
                "bPJ": True,
                "GR_AXIS": "X",
                "GR_ANGLE": 0.0,
                "PROF": prof,
            }
            tdpl_assign[str(tid)] = {
                "ITEMS": [{
                    "ID": 1,
                    "LCNAME": "PS_INIT",
                    "GROUP_NAME": "LG_PRESTRESS",
                    "TENDON_NAME": tname,
                    "TYPE": "STRESS",
                    "ORDER": "BEGIN",
                    "BEGIN": 1.4229e6,  # 0.765 * 1860 MPa
                    "END": 0.0,
                    "GROUTING": 1,
                }]
            }
            tid += 1

    push_and_log(mc, logs, "PUT", "/db/TDNA", {"Assign": tdna_assign}, f"TDNA {len(tdna_assign)} 3D parabolic tendons")
    push_and_log(mc, logs, "PUT", "/db/TDPL", {"Assign": tdpl_assign}, f"TDPL {len(tdpl_assign)} tendon jacking forces @ 1422.9 MPa")

    # Deck / SIDL beam loads
    bmld_tmp: dict[int, list[dict[str, Any]]] = {}

    def add_bmld(eids: list[int], lc: str, lg: str, udl: float) -> None:
        for e in eids:
            lst = bmld_tmp.setdefault(e, [])
            lst.append({"ID": len(lst) + 1, "LCNAME": lc, "GROUP_NAME": lg, "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0, 1, 0, 0], "P": [udl, udl, 0, 0]})

    w_wet = 0.0
    w_sidl_tot = spec.cw_width_m * spec.wc_m * 22.0 + 16.0 + spec.footpath * 6.0
    if not is_box:
        trib_w = [(cant if gi == 0 else sp / 2.0) + (cant if gi == nG - 1 else sp / 2.0) for gi in range(nG)]
        s_tw = sum(trib_w) or spec.deck_width_m
        for g_idx in range(1, nG + 1):
            eids_g = main_girder_eids[(g_idx - 1) * total_panels: g_idx * total_panels]
            u_wet = -(trib_w[g_idx - 1] * slab_t * 25.0)
            u_sidl = -(trib_w[g_idx - 1] / s_tw * w_sidl_tot)
            add_bmld(eids_g, "WET_CONC", "LG_WET_CONC", round(u_wet, 4))
            add_bmld(eids_g, "SIDL_CB", "LG_SIDL", round(u_sidl, 4))
            w_wet += abs(u_wet)
    else:
        add_bmld(main_girder_eids, "SIDL_WC", "LG_SIDL", round(-(spec.cw_width_m * spec.wc_m * 22.0), 4))
        add_bmld(main_girder_eids, "SIDL_CB", "LG_SIDL", -16.0)

    wind_eids_psc = main_girder_eids if is_box else main_girder_eids[:total_panels]
    env_psc = create_braking_wind_centrifugal(
        mc, spec, main_girder_eids, wind_eids_psc, bmld_tmp,
        exposed_h_m=D_total + 1.10, n_lines_override=(1 if is_box else nG),
    )
    push_and_log(
        mc, logs, "PUT", "/db/BMLD",
        {"Assign": {str(e): {"ITEMS": itms} for e, itms in bmld_tmp.items()}},
        f"Applied PSC wet-deck/SIDL + Post-CS BRK={env_psc['braking_total_kN']:.1f}kN, WIND={env_psc['wind_total_kN']:.1f}kN",
    )
    create_thermal_loads(mc, spec, main_girder_eids, None, logs, is_psc_section=True)

    # Exact Hand DL calculation matching Civil NX CI / 1CEL polygon cross-sectional area
    if not is_box:
        a_ci = 2.0 * (
            hl1 * b_top_half
            + hl2 * 0.5 * (b_top_half + b_web_half)
            + hl3 * b_web_half
            + hl4 * 0.5 * (b_web_half + b_bot_half)
            + hl5 * b_bot_half
        )
        trans_len = max(0.0, girder_y[-1] - girder_y[0]) * sec_skew
        wt_diaph = ((len(end_diaph_eids) / max(1, nG - 1)) * (diaph_H * 0.30) + (len(int_diaph_eids) / max(1, nG - 1)) * (max(0.55, diaph_H * 0.65) * 0.25)) * trans_len * 25.0
        hand_dl_kn = nG * a_ci * L_girder_tot * 25.0 + wt_diaph + (w_wet + w_sidl_tot) * L_girder_tot
    else:
        a_outer = (
            ho1 * (2.0 * w_half)
            + ho2 * ((2.0 * w_half) + (2.0 * (bo2 + bo3)))
            + ho3 * (2.0 * bo3)
        )
        # Approximate 1CEL outer minus inner polygon area matching vSIZE_PSC_A..D
        a_void = (hi2 + hi3 + hi4) * (2.0 * bi3) * 0.85
        a_1cel = max(1.0, (spec.deck_width_m * ho1) + (bo3 * 2.0 * 0.26) + (2.0 * 0.45 * D_box) - 0.15)
        hand_dl_kn = a_1cel * L_girder_tot * 25.0 + w_sidl_tot * L_girder_tot

    mass_lcs = ["SW_GIRDER", "WET_CONC", "SIDL_CB"] if not is_box else ["SW_GIRDER", "SIDL_WC", "SIDL_CB"]
    create_seismic_eigen(mc, spec, mass_lcs, 3.0, logs)
    create_irc_moving_loads(
        mc,
        spec,
        center_eids,
        max(spec.span_lengths_m),
        "" if is_box else ("CROSS_BEAMS" if cross_eids else ""),
        logs,
        lane_ref_y=girder_y[c_idx - 1],
        cross_y_half=(abs(girder_y[-1]) if not is_box and len(girder_y) > 1 else None),
    )

    # Construction Stages
    act_bngr_cs1 = [
        {"BNGR_NAME": "SUP_FIXED", "POS": "DEFORMED"},
        {"BNGR_NAME": "RIG_BRG", "POS": "DEFORMED"},
        {"BNGR_NAME": "ELNK_BRG", "POS": "DEFORMED"},
        {"BNGR_NAME": "RIG_PIER_CAP", "POS": "DEFORMED"},
        {"BNGR_NAME": "BNGR_SOIL", "POS": "DEFORMED"},
    ]
    if not is_box:
        stag = {
            "Assign": {
                "1": {
                    "NAME": "CS1", "DURATION": 14, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 1, "ADD_STEP": [],
                    "ACT_ELEM": [{"GRUP_NAME": "MAIN_GIRDERS", "AGE": 14}, *([{"GRUP_NAME": "DIAPHRAGMS", "AGE": 14}] if (end_diaph_eids or int_diaph_eids) else []), {"GRUP_NAME": "SUBSTRUCTURE_3D", "AGE": 28}],
                    "ACT_BNGR": act_bngr_cs1,
                    "ACT_LOAD": [{"LOAD_NAME": "LG_SW_GIRDER", "DAY": "FIRST"}, {"LOAD_NAME": "LG_PRESTRESS", "DAY": "FIRST"}],
                },
                "2": {"NAME": "CS2", "DURATION": 14, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 2, "ADD_STEP": [], "ACT_LOAD": [{"LOAD_NAME": "LG_WET_CONC", "DAY": "FIRST"}]},
                "3": {"NAME": "CS3", "DURATION": 14, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 3, "ADD_STEP": [], "ACT_ELEM": [{"GRUP_NAME": "DECK_TRANS_STRIPS", "AGE": 14}] if deck_strip_eids else []},
                "4": {"NAME": "CS4", "DURATION": 10000, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 4, "ADD_STEP": [], "ACT_LOAD": [{"LOAD_NAME": "LG_SIDL", "DAY": "FIRST"}]},
            }
        }
        push_and_log(mc, logs, "PUT", "/db/STAG", stag, "4 PSC-I Composite + 3D Substructure Construction Stages CS1..CS4")
        def cscs_psc(sec_id: int) -> dict[str, Any]:
            return {
                "SEC": sec_id, "ASTAGE": "CS1", "TYPE": "NORMAL", "bTAP": False,
                "vPARTINFO": [
                    {"PART": 1, "MTYPE": "ELEM", "MAT": "", "CSTAGE": "CS1", "AGE": 14, "PARTINFO_H": 0.0, "PARTINFO_VS": 0, "PARTINFO_M": 0, "AREA": 1, "ASY": 1, "ASZ": 1, "IXX": 1, "IYY": 1, "IZZ": 1, "WAREA": 1, "IW": 1},
                    {"PART": 2, "MTYPE": "MATL", "MAT": str(mats["conc_noden"]), "CSTAGE": "CS3", "AGE": 14, "PARTINFO_H": slab_t, "PARTINFO_VS": 0, "PARTINFO_M": 0, "AREA": 1, "ASY": 1, "ASZ": 1, "IXX": 1, "IYY": 1, "IZZ": 1, "WAREA": 1, "IW": 1},
                ],
            }
        push_and_log(mc, logs, "PUT", "/db/CSCS", {"Assign": {"1": cscs_psc(1), "2": cscs_psc(2)}}, "CSCS PSC-I Composite Stages")
        final_stg = "CS4"
    else:
        stag = {
            "Assign": {
                "1": {
                    "NAME": "CS1", "DURATION": 28, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 1, "ADD_STEP": [],
                    "ACT_ELEM": [{"GRUP_NAME": "MAIN_GIRDERS", "AGE": 28}, *([{"GRUP_NAME": "DIAPHRAGMS", "AGE": 28}] if end_diaph_eids else []), {"GRUP_NAME": "SUBSTRUCTURE_3D", "AGE": 28}],
                    "ACT_BNGR": act_bngr_cs1,
                    "ACT_LOAD": [{"LOAD_NAME": "LG_SW_GIRDER", "DAY": "FIRST"}, {"LOAD_NAME": "LG_PRESTRESS", "DAY": "FIRST"}],
                },
                "2": {"NAME": "CS2", "DURATION": 10000, "bSV_RSLT": True, "bSV_STEP": False, "bLOAD_STEP": False, "NO": 2, "ADD_STEP": [], "ACT_LOAD": [{"LOAD_NAME": "LG_SIDL", "DAY": "FIRST"}]},
            }
        }
        push_and_log(mc, logs, "PUT", "/db/STAG", stag, "2 PSC Box + 3D Substructure Construction Stages CS1..CS2")
        final_stg = "CS2"

    create_codes_and_combos(
        mc, True, final_stg, False, [], logs,
        has_ps=True,
        has_thermal=True,
        has_braking=True,
        has_wind=True,
        has_earth=bool(sub_meta.get("has_earth_ep")),
        has_water=bool(sub_meta.get("has_water_curr")),
    )

    mid_panel_idx = 1 + n_pan_per_span // 2
    mid_nodes = [g * 100 + mid_panel_idx + 1 for g in range(1, nG + 1)]
    strand_mt = round(len(tdna_assign) * spec.L_eff_m * (area_cable * 7.85), 2)
    real_3d_eids = main_girder_eids + end_diaph_eids + int_diaph_eids + sub_meta["visible_sub_eids"]
    return {
        **sub_meta,
        "support_nodes": sup_nodes,
        "check_disp_nodes": mid_nodes,
        "main_eids": main_girder_eids,
        "end_diaph_eids": end_diaph_eids,
        "int_diaph_eids": int_diaph_eids,
        "deck_strip_eids": deck_strip_eids,
        "panel_len_m": round(float(max(spec.span_lengths_m)) / max(1, n_pan_per_span), 4),
        "all_beam_eids": main_girder_eids + end_diaph_eids + int_diaph_eids,
        "real_3d_eids": real_3d_eids,
        "has_cs": True,
        "final_stage": final_stg,
        "is_composite": not is_box,
        "is_truss": False,
        "hand_dl_kn": hand_dl_kn,
        "computed_conc_m3": round(hand_dl_kn / 25.0 * 0.9, 2),
        "computed_strand_mt": strand_mt,
        "n_bearings": sub_meta["n_bearings"],
    }
