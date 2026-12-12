"""Live MIDAS Civil NX Full-3D Builders for Steel Truss (`truss`) and Long-Span Bridges (`cs`, `extra`, `susp`, `arch`).

Upgraded to complete 1:1 3D Superstructure + 3D Substructure + Foundations (< IRC:78 Scour MSL):
  - `truss` : Multi-span or single-span 3D Warren / Pratt / Howe Steel Truss + Floorbeams + Stringers + Portal Bracing + 3D Piers, Abutments & Piles
  - `arch`  : Twin-Plane 3D Parabolic Steel Box Tied Arch + Tie Girders + Overhead Struts + Hangers + Floorbeams + 3D SOLID Abutments & Piles
  - `cs` / `extra` / `susp` : 3-Span (Ls + Lm + Ls) Twin-Edge / Box Deck Grid + Twin-Leg Full-Height 3D H-Frame Towers + Dual-Plane Stays / Main Cables & Hangers + 3D SOLID Tower Pile Caps, Bored Piles & End Abutments!
"""

from __future__ import annotations

import math
from typing import Any

from backend.midas_connector import MidasConnector
from app.civil_nx_builders.common import (
    BridgeSpec,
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
from app.civil_nx_builders.substructure_3d import attach_common_3d_substructure, push_substructure_env_loads


def _dbuser(shape: str, name: str, vs: list[float], off: str = "CC") -> dict[str, Any]:
    sb: dict[str, Any] = {"SHAPE": shape, "DATATYPE": 2, "SECT_I": {"vSIZE": vs}, "USE_SHEAR_DEFORM": True, "USE_WARPING_EFFECT": False}
    sb.update(offset_dict(off, 0.0))
    return {"SECTTYPE": "DBUSER", "SECT_NAME": name[:26], "SECT_BEFORE": sb}


def build_steel_truss(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build Complete 3D Warren / Pratt / Howe Steel Truss Bridge (1+ Spans) + 3D Piers, SOLID Abutments & Piles."""
    setup_clean_model(mc, spec, logs)
    mats = create_irc_materials(mc, spec, logs)

    n_spans = max(1, len(spec.span_lengths_m))
    nd_per_span = max(6, int(spec.n_panels // 2 * 2))
    h = max(5.5, spec.truss_h_m)
    bt = max(6.0, spec.truss_bt_m)
    half_bt = bt / 2.0
    is_through = spec.truss_deck != "deck"
    z_bot = 0.0 if is_through else -h
    z_top = h if is_through else 0.0
    z_deck = 0.0
    ch_b = max(0.36, min(1.40, float(spec.chord_b_m))) if float(spec.chord_b_m or 0.0) > 0.20 else 0.68
    ch_t = max(0.014, min(0.075, float(spec.chord_tp_m))) if float(spec.chord_tp_m or 0.0) > 0.008 else 0.026
    wb_b = round(max(0.30, ch_b * 0.76), 3)
    wb_t = round(max(0.012, ch_t * 0.85), 4)
    z_brg_top_truss = round(z_bot - ch_b / 2.0, 4)  # Exact bottom face of TRUSS_CHORD (CC)
    skew_deg = max(-42.0, min(42.0, float(spec.skew_deg or 0.0)))
    skew_rad = math.radians(skew_deg)
    tan_skew = math.tan(skew_rad)
    sec_skew = 1.0 / max(0.55, math.cos(skew_rad))
    end_ovh_tr = 0.36

    br_b = round(max(0.24, wb_b * 0.56), 3)
    br_t = round(max(0.010, wb_t * 0.65), 4)
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/SECT",
        {
            "Assign": {
                "1": _dbuser("B", "TRUSS_CHORD", [ch_b, ch_b, ch_t, ch_t, 0.0, ch_t], "CC"),
                "2": _dbuser("B", "TRUSS_WEB", [wb_b, wb_b, wb_t, wb_t, 0.0, wb_t], "CC"),
                "3": _dbuser("H", "FLOOR_XG", [0.92, 0.32, 0.014, 0.022, 0.32, 0.022, 0.0, 0.0], "CT"),
                "4": _dbuser("H", "FLOOR_STRINGER", [0.62, 0.26, 0.012, 0.018, 0.26, 0.018, 0.0, 0.0], "CT"),
                "5": _dbuser("B", "TOP_STRUT", [0.36, 0.36, 0.016, 0.016, 0.0, 0.016], "CC"),
                "6": _dbuser("B", "WIND_BRACE", [br_b, br_b, br_t, br_t, 0.0, br_t], "CC"),
            }
        },
        f"6 Steel Truss Sections ({spec.truss_sub.upper()} {n_spans}-span, chord={ch_b*1000:.0f}x{ch_t*1000:.0f}mm, h={h:.2f}m, 3 stringers + wind bracing)",
    )

    nodes: dict[str, dict[str, float]] = {}
    elems: dict[str, Any] = {}
    chord_eids: list[int] = []
    top_chord_eids: list[int] = []
    bot_chord_eids: list[int] = []
    end_post_eids: list[int] = []
    web_eids: list[int] = []
    diag_eids: list[int] = []
    vert_eids: list[int] = []
    xg_eids: list[int] = []
    stringer_eids: list[int] = []
    center_stringer_eids: list[int] = []
    side_stringer_eids: list[int] = []
    strut_eids: list[int] = []
    wind_brace_eids: list[int] = []
    brg_req: list[tuple[int, int, float, float, float]] = []
    fix_x_flags: list[bool] = []
    guide_y_flags: list[bool] = []
    support_x_stations: list[float] = [0.0]
    check_disp_nodes: list[int] = []

    eid = 1
    b_seq = 1
    x_cur = 0.0
    wt_steel_kn = 0.0
    a_ch = ch_b**2 - max(0.0, ch_b - 2 * ch_t) ** 2
    a_wb = wb_b**2 - max(0.0, wb_b - 2 * wb_t) ** 2
    a_xg = 2 * 0.32 * 0.022 + 0.876 * 0.014
    a_st = 2 * 0.26 * 0.018 + 0.584 * 0.012
    a_top = 0.36**2 - (0.36 - 0.032)**2
    a_br = br_b**2 - max(0.0, br_b - 2 * br_t) ** 2
    qtr_bt = half_bt * 0.5

    for s_idx, L_s in enumerate(spec.span_lengths_m):
        x0_s = x_cur
        x1_s = round(x_cur + L_s, 4)
        support_x_stations.append(x1_s)
        ej_l = 0.0 if s_idx == 0 else 0.03
        ej_r = 0.0 if s_idx == n_spans - 1 else 0.03
        L_net = L_s - ej_l - ej_r
        a = L_net / nd_per_span
        s_off = s_idx * 1000

        for i in range(nd_per_span + 1):
            xv = round(x0_s + ej_l + i * a, 6)
            nodes[str(s_off + 100 + i)] = {"X": round(xv - half_bt * tan_skew, 6), "Y": -half_bt, "Z": z_bot}
            nodes[str(s_off + 200 + i)] = {"X": round(xv + half_bt * tan_skew, 6), "Y": +half_bt, "Z": z_bot}
            nodes[str(s_off + 500 + i)] = {"X": xv, "Y": 0.0, "Z": z_deck}
            nodes[str(s_off + 600 + i)] = {"X": round(xv - qtr_bt * tan_skew, 6), "Y": -qtr_bt, "Z": z_deck}
            nodes[str(s_off + 700 + i)] = {"X": round(xv + qtr_bt * tan_skew, 6), "Y": +qtr_bt, "Z": z_deck}
            if 1 <= i <= nd_per_span - 1 or not is_through:
                nodes[str(s_off + 300 + i)] = {"X": round(xv - half_bt * tan_skew, 6), "Y": -half_bt, "Z": z_top}
                nodes[str(s_off + 400 + i)] = {"X": round(xv + half_bt * tan_skew, 6), "Y": +half_bt, "Z": z_top}

        # End chord bearing-shoe overhang stubs at A1 & A2 so 680x680 bottom chord covers 100% of skewed bearing & pedestal!
        if s_idx == 0:
            xv_l_ext = round(x0_s - end_ovh_tr, 6)
            nodes[str(s_off + 98)] = {"X": round(xv_l_ext - half_bt * tan_skew, 6), "Y": -half_bt, "Z": z_bot}
            nodes[str(s_off + 99)] = {"X": round(xv_l_ext + half_bt * tan_skew, 6), "Y": +half_bt, "Z": z_bot}
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [s_off + 98, s_off + 100], "ANGLE": 0}
            chord_eids.append(eid); bot_chord_eids.append(eid); eid += 1
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [s_off + 99, s_off + 200], "ANGLE": 0}
            chord_eids.append(eid); bot_chord_eids.append(eid); eid += 1
        if s_idx == n_spans - 1:
            xv_r_ext = round(x1_s + end_ovh_tr, 6)
            nodes[str(s_off + 298)] = {"X": round(xv_r_ext - half_bt * tan_skew, 6), "Y": -half_bt, "Z": z_bot}
            nodes[str(s_off + 299)] = {"X": round(xv_r_ext + half_bt * tan_skew, 6), "Y": +half_bt, "Z": z_bot}
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [s_off + 100 + nd_per_span, s_off + 298], "ANGLE": 0}
            chord_eids.append(eid); bot_chord_eids.append(eid); eid += 1
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [s_off + 200 + nd_per_span, s_off + 299], "ANGLE": 0}
            chord_eids.append(eid); bot_chord_eids.append(eid); eid += 1

        if s_idx == 0:
            check_disp_nodes.extend([s_off + 500 + nd_per_span // 2, s_off + 100 + nd_per_span // 2])

        for b_base, t_base in [(s_off + 100, s_off + 300), (s_off + 200, s_off + 400)]:
            for i in range(nd_per_span):
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [b_base + i, b_base + i + 1], "ANGLE": 0}
                chord_eids.append(eid); bot_chord_eids.append(eid)
                eid += 1
            i_top_lo = 1 if is_through else 0
            i_top_hi = nd_per_span - 1 if is_through else nd_per_span
            for i in range(i_top_lo, i_top_hi):
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [t_base + i, t_base + i + 1], "ANGLE": 0}
                chord_eids.append(eid); top_chord_eids.append(eid)
                eid += 1
            if is_through:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [b_base + 0, t_base + 1], "ANGLE": 0}
                chord_eids.append(eid); end_post_eids.append(eid); eid += 1
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [b_base + nd_per_span, t_base + nd_per_span - 1], "ANGLE": 0}
                chord_eids.append(eid); end_post_eids.append(eid); eid += 1
            else:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [b_base + 0, t_base + 0], "ANGLE": 0}
                chord_eids.append(eid); end_post_eids.append(eid); eid += 1
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 1, "NODE": [b_base + nd_per_span, t_base + nd_per_span], "ANGLE": 0}
                chord_eids.append(eid); end_post_eids.append(eid); eid += 1

            for i in range(1, nd_per_span):
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 2, "NODE": [b_base + i, t_base + i], "ANGLE": 0}
                web_eids.append(eid); vert_eids.append(eid); eid += 1
            for i in range(i_top_lo, i_top_hi):
                is_left = i < nd_per_span / 2
                if spec.truss_sub == "howe":
                    n_a, n_b = (b_base + i, t_base + i + 1) if is_left else (t_base + i, b_base + i + 1)
                elif spec.truss_sub == "pratt":
                    n_a, n_b = (t_base + i, b_base + i + 1) if is_left else (b_base + i, t_base + i + 1)
                else:
                    n_a, n_b = (b_base + i, t_base + i + 1) if (i % 2 == 1) else (t_base + i, b_base + i + 1)
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 2, "NODE": [n_a, n_b], "ANGLE": 0}
                web_eids.append(eid); diag_eids.append(eid); eid += 1

        d_base1, d_base2 = (s_off + 100, s_off + 200) if is_through else (s_off + 300, s_off + 400)
        # Floor Cross-Beams spanning all 5 transverse nodes (-bt/2 -> -bt/4 -> 0 -> +bt/4 -> +bt/2)
        for i in range(nd_per_span + 1):
            n_l = d_base1 + i
            n_r = d_base2 + i
            for na, nb in [
                (n_l, s_off + 600 + i),
                (s_off + 600 + i, s_off + 500 + i),
                (s_off + 500 + i, s_off + 700 + i),
                (s_off + 700 + i, n_r),
            ]:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 3, "NODE": [na, nb], "ANGLE": 0}
                xg_eids.append(eid); eid += 1

        # 3 Longitudinal Deck Stringers (Center Y=0 + Left Y=-bt/4 + Right Y=+bt/4)
        for i in range(nd_per_span):
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 4, "NODE": [s_off + 500 + i, s_off + 500 + i + 1], "ANGLE": 0}
            stringer_eids.append(eid); center_stringer_eids.append(eid); eid += 1
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 4, "NODE": [s_off + 600 + i, s_off + 600 + i + 1], "ANGLE": 0}
            stringer_eids.append(eid); side_stringer_eids.append(eid); eid += 1
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 4, "NODE": [s_off + 700 + i, s_off + 700 + i + 1], "ANGLE": 0}
            stringer_eids.append(eid); side_stringer_eids.append(eid); eid += 1

        # Top Overhead Portal / Sway Struts + Top Plan Diagonal Wind Bracing + Bottom Plan Diagonal Wind Bracing!
        for i in range(1, nd_per_span):
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 5, "NODE": [s_off + 300 + i, s_off + 400 + i], "ANGLE": 0}
            strut_eids.append(eid); eid += 1
        i_top_lo_br = 1 if is_through else 0
        i_top_hi_br = nd_per_span - 1 if is_through else nd_per_span
        for i in range(i_top_lo_br, i_top_hi_br):
            # Alternating X/K Top Plan Wind Diagonal Bracing (prevents top-chord lateral buckling & resists IRC:6 wind!)
            na_t, nb_t = (s_off + 300 + i, s_off + 400 + i + 1) if (i % 2 == 0) else (s_off + 400 + i, s_off + 300 + i + 1)
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 6, "NODE": [na_t, nb_t], "ANGLE": 0}
            wind_brace_eids.append(eid); eid += 1
        for i in range(nd_per_span):
            # Alternating Bottom Plan Wind Diagonal Bracing (lateral wind load path to bearings)
            na_b, nb_b = (s_off + 100 + i, s_off + 200 + i + 1) if (i % 2 == 0) else (s_off + 200 + i, s_off + 100 + i + 1)
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 6, "NODE": [na_b, nb_b], "ANGLE": 0}
            wind_brace_eids.append(eid); eid += 1

        # Connect span gap center stringer across expansion joint so moving load traverses all spans
        if s_idx > 0:
            prev_end_s = (s_idx - 1) * 1000 + 500 + nd_per_span
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 4, "NODE": [prev_end_s, s_off + 500], "ANGLE": 0}
            stringer_eids.append(eid); center_stringer_eids.append(eid); eid += 1

        # 4 Bearings for this truss span (Start pinned-free X, End fixed X; shifted by +by*tan_skew, top flush at chord soffit z_bot-0.34!)
        x_b_l = round(x0_s + ej_l, 6)
        x_b_r = round(x0_s + ej_l + L_net, 6)
        for m_n, x_base_b, by, fx, fy in [
            (s_off + 100, x_b_l, -half_bt, False, True),
            (s_off + 200, x_b_l, +half_bt, False, False),
            (s_off + 100 + nd_per_span, x_b_r, -half_bt, True, True),
            (s_off + 200 + nd_per_span, x_b_r, +half_bt, True, False),
        ]:
            bx = round(x_base_b + by * tan_skew, 6)
            brg_req.append((m_n, 8000 + b_seq, bx, by, z_brg_top_truss))
            fix_x_flags.append(fx)
            guide_y_flags.append(fy)
            b_seq += 1

        diag_len = math.hypot(a, h)
        plan_br_len = math.hypot(a, bt * sec_skew)
        n_top_br = max(0, i_top_hi_br - i_top_lo_br)
        ovh_add = (2 * end_ovh_tr if n_spans == 1 else (end_ovh_tr if s_idx in (0, n_spans - 1) else 0.0))
        len_ch = 2 * (nd_per_span * a + ovh_add + (nd_per_span - (2 if is_through else 0)) * a + 2 * (diag_len if is_through else h))
        len_wb = 2 * ((nd_per_span - 1) * h + (nd_per_span - (2 if is_through else 0)) * diag_len)
        len_br = (n_top_br + nd_per_span) * plan_br_len
        wt_steel_kn += (
            len_ch * a_ch
            + len_wb * a_wb
            + (nd_per_span + 1) * (bt * sec_skew) * a_xg
            + (3.0 * L_net) * a_st
            + (nd_per_span - 1) * (bt * sec_skew) * a_top
            + len_br * a_br
        ) * 76.97
        x_cur = x1_s

    all_eids = chord_eids + web_eids + xg_eids + stringer_eids + strut_eids + wind_brace_eids
    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes}, f"Created {len(nodes)} 3D truss + 3-stringer deck nodes")
    push_and_log(mc, logs, "PUT", "/db/ELEM", {"Assign": elems}, f"Created {len(elems)} 3D truss, 3-stringer floor & plan wind-bracing members")
    push_and_log(mc, logs, "PUT", "/db/GRUP", {"Assign": {"1": {"NAME": "CROSS_BEAMS", "P_TYPE": 0, "N_LIST": [], "E_LIST": xg_eids}}}, "CROSS_BEAMS floor group")

    sub_meta = attach_common_3d_substructure(
        mc, spec, brg_req, fix_x_flags, guide_y_flags, support_x_stations, logs, has_cs=False, z_deck_top=z_deck
    )

    tr_stld: dict[str, Any] = {
        "1": {"NO": 1, "NAME": "DL_SW", "TYPE": "D", "DESC": "Steel truss + substructure SW"},
        "2": {"NO": 2, "NAME": "SIDL_WC", "TYPE": "D", "DESC": "RCC deck slab + wearing coat + barriers"},
        "3": {"NO": 3, "NAME": "TEMP_POS", "TYPE": "T", "DESC": f"IRC:6 uniform thermal +{spec.thermal_delta_t_c:.0f}C"},
        "4": {"NO": 4, "NAME": "BRK_LONG", "TYPE": "B", "DESC": "IRC:6 Cl.211 braking force"},
        "5": {"NO": 5, "NAME": "WIND_TRANS", "TYPE": "W", "DESC": f"IRC:6 Cl.209 truss wind Vb={spec.wind_vb_mps:.0f} m/s"},
    }
    nx_t = 6
    if spec.curve_radius_m and spec.curve_radius_m > 10.0:
        tr_stld[str(nx_t)] = {"NO": nx_t, "NAME": "CENT_TRANS", "TYPE": "CF", "DESC": f"IRC:6 Cl.212 centrifugal R={spec.curve_radius_m:.0f}m"}
        nx_t += 1
    if sub_meta.get("has_earth_ep"):
        tr_stld[str(nx_t)] = {"NO": nx_t, "NAME": "EARTH_EP", "TYPE": "EP", "DESC": "IRC:6 Active Rankine Earth Pressure + 1.2m Surcharge"}
        nx_t += 1
    if sub_meta.get("has_water_curr"):
        tr_stld[str(nx_t)] = {"NO": nx_t, "NAME": "WATER_CURR", "TYPE": "WP", "DESC": "IRC:6 Cl.210 River Hydrodynamic Current on Piers"}
        nx_t += 1
    push_and_log(mc, logs, "PUT", "/db/STLD", {"Assign": tr_stld}, f"Truss Full IRC:6 Static Load Cases ({len(tr_stld)} LCs)")
    push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "DL_SW", "GROUP_NAME": "", "FV": [0, 0, -1]}}}, "BODF Z=-1")
    push_substructure_env_loads(mc, sub_meta, logs)

    L_tot = sum(spec.span_lengths_m)
    w_deck_sidl = spec.deck_width_m * spec.ds_m * 25.0 + spec.cw_width_m * spec.wc_m * 22.0 + 16.0
    # Distribute deck + SIDL across 3 stringers (0.50 center + 0.25 left + 0.25 right = 1.00 exact total weight!)
    bmld_tr: dict[int, list[dict[str, Any]]] = {}
    for e in center_stringer_eids:
        bmld_tr[e] = [{"ID": 1, "LCNAME": "SIDL_WC", "GROUP_NAME": "", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0, 1, 0, 0], "P": [round(-0.50 * w_deck_sidl, 3), round(-0.50 * w_deck_sidl, 3), 0, 0]}]
    for e in side_stringer_eids:
        bmld_tr[e] = [{"ID": 1, "LCNAME": "SIDL_WC", "GROUP_NAME": "", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0, 1, 0, 0], "P": [round(-0.25 * w_deck_sidl, 3), round(-0.25 * w_deck_sidl, 3), 0, 0]}]
    env_tr = create_braking_wind_centrifugal(
        mc, spec, center_stringer_eids, center_stringer_eids, bmld_tr,
        exposed_h_m=max(2.6, 0.35 * h + 1.2), n_lines_override=1,
    )
    push_and_log(mc, logs, "PUT", "/db/BMLD", {"Assign": {str(e): {"ITEMS": itms} for e, itms in bmld_tr.items()}}, f"Deck + SIDL ({w_deck_sidl:.2f} kN/m on 3 stringers) + BRK={env_tr['braking_total_kN']:.1f}kN, WIND={env_tr['wind_total_kN']:.1f}kN")
    create_thermal_loads(mc, spec, stringer_eids, None, logs, is_psc_section=False)

    hand_dl_kn = wt_steel_kn + w_deck_sidl * L_tot
    create_seismic_eigen(mc, spec, ["DL_SW", "SIDL_WC"], 3.0, logs)
    mv_lcs_tr = create_irc_moving_loads(mc, spec, center_stringer_eids, max(spec.span_lengths_m), "CROSS_BEAMS", logs, lane_ref_y=0.0, cross_y_half=half_bt)
    create_codes_and_combos(
        mc, False, "", False, [("DL_SW", 1.35), ("SIDL_WC", 1.75)], logs,
        has_thermal=True, has_braking=True, has_wind=True, has_sv=("MV_SV_385MT" in mv_lcs_tr),
        has_earth=bool(sub_meta.get("has_earth_ep")), has_water=bool(sub_meta.get("has_water_curr")),
    )

    real_3d_eids = all_eids + sub_meta["visible_sub_eids"]
    return {
        **sub_meta,
        "support_nodes": sub_meta["support_nodes"],
        "check_disp_nodes": check_disp_nodes,
        "main_eids": chord_eids + web_eids,
        "end_diaph_eids": xg_eids,
        "truss_top_chord_eids": top_chord_eids,
        "truss_bot_chord_eids": bot_chord_eids,
        "truss_end_post_eids": end_post_eids,
        "truss_diag_eids": diag_eids,
        "truss_vert_eids": vert_eids,
        "truss_floorbeam_eids": xg_eids,
        "truss_stringer_eids": stringer_eids,
        "truss_bracing_eids": strut_eids + wind_brace_eids,
        "truss_section_props": {
            "chord_b_m": ch_b, "chord_t_m": ch_t, "web_b_m": wb_b, "web_t_m": wb_t,
            "brace_b_m": br_b, "brace_t_m": br_t, "panel_a_m": round(float(a), 4),
            "truss_h_m": h, "truss_bt_m": bt, "nd_per_span": nd_per_span,
            "truss_sub": spec.truss_sub, "is_through": is_through,
            "fb_H_m": 0.92, "fb_B_m": 0.32, "fb_tw_m": 0.014, "fb_tf_m": 0.022,
            "st_H_m": 0.62, "st_B_m": 0.26, "st_tw_m": 0.012, "st_tf_m": 0.018,
        },
        "panel_len_m": round(float(a), 4),
        "all_beam_eids": all_eids,
        "real_3d_eids": real_3d_eids,
        "has_cs": False,
        "is_composite": False,
        "is_truss": True,
        "dl_lc_names": ["DL_SW", "SIDL_WC"],
        "hand_dl_kn": hand_dl_kn,
        "computed_steel_mt": round(wt_steel_kn / 9.806, 2),
        "computed_conc_m3": round(spec.deck_width_m * spec.ds_m * L_tot, 2),
        "n_bearings": sub_meta["n_bearings"],
    }


def build_longspan_bridge(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build Complete 3D Twin-Plane Long-Span Bridge (`arch`, `cs`, `extra`, `susp`) + 3D Towers, SOLID Abutments & Piles."""
    setup_clean_model(mc, spec, logs)
    mats = create_irc_materials(mc, spec, logs)

    bt_type = spec.bridge_type
    is_arch = bt_type == "arch"
    L_main = max(spec.span_lengths_m)
    L_tot = sum(spec.span_lengths_m)
    D_deck = max(1.6, spec.D_total_m)
    W = max(7.5, spec.deck_width_m)
    plane_y = max(3.6, W * 0.46)
    h_tower = (0.17 * L_main) if is_arch else (0.11 * L_main if bt_type == "extra" else (L_main / 10.0 + 3.5 if bt_type == "susp" else 0.22 * L_main))

    is_steel_deck = bt_type in ("arch", "susp")
    edge_sect = (
        _dbuser("B", "EDGE_STEEL_BOX", [D_deck, 1.35, 0.032, 0.032, 0.0, 0.032], "CT")
        if is_steel_deck
        else _dbuser("SB", "EDGE_PSC_BOX", [D_deck, max(1.4, W * 0.28)], "CT")
    )
    arch_rib_b = max(0.75, min(2.80, float(spec.chord_b_m))) if float(spec.chord_b_m or 0.0) > 0.40 else max(1.10, min(2.40, L_main / 95.0))
    arch_rib_t = max(0.018, min(0.080, float(spec.chord_tp_m))) if float(spec.chord_tp_m or 0.0) > 0.010 else 0.036
    cab_dia = max(0.14, min(0.55, L_main / (750.0 if bt_type == "susp" else 1300.0)))

    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/SECT",
        {
            "Assign": {
                "1": edge_sect,
                "2": _dbuser("H", "CROSS_FB", [max(0.85, D_deck * 0.65), 0.35, 0.016, 0.024, 0.35, 0.024, 0.0, 0.0], "CT"),
                "3": _dbuser("H", "CENTER_TRACK", [0.60, 0.28, 0.012, 0.018, 0.28, 0.018, 0.0, 0.0], "CT"),
                "4": _dbuser("B", "ARCH_RIB_BOX", [arch_rib_b, arch_rib_b, arch_rib_t, arch_rib_t, 0.0, arch_rib_t], "CC"),
                "5": _dbuser("SR", "STAY_CABLE", [cab_dia], "CC"),
                "6": _dbuser("SR", "HANGER_ROPE", [max(0.075, cab_dia * 0.45)], "CC"),
            }
        },
        f"3D Long-Span Sections ({bt_type.upper()}, L_main={L_main:.1f}m, H_tower={h_tower:.1f}m)",
    )

    # Exact span stations: [0, Lm] for `arch`; [0, Ls, Ls+Lm, 2*Ls+Lm] for `cs`/`extra`/`susp`
    nodes: dict[str, dict[str, float]] = {}
    elems: dict[str, Any] = {}
    edge_eids: list[int] = []
    cross_fb_eids: list[int] = []
    track_eids: list[int] = []
    arch_rib_eids: list[int] = []
    cable_eids: list[int] = []

    if is_arch:
        n_pan = max(12, min(24, int(round(L_tot / 7.5)) // 2 * 2))
        x_pts = [round(L_tot * i / n_pan, 4) for i in range(n_pan + 1)]
        supp_pidx = [0, n_pan]
        support_x_stations = [0.0, round(L_tot, 4)]
        mid_pidx = n_pan // 2
    else:
        Ls = spec.span_lengths_m[0]
        Lm = spec.span_lengths_m[1]
        n_side = max(4, min(8, int(round(Ls / 14.0))))
        n_main = max(8, min(16, int(round(Lm / 16.0)) // 2 * 2))
        pts_s1 = [round(Ls * i / n_side, 4) for i in range(n_side)]
        pts_m = [round(Ls + Lm * i / n_main, 4) for i in range(n_main)]
        pts_s2 = [round(Ls + Lm + Ls * i / n_side, 4) for i in range(n_side + 1)]
        x_pts = pts_s1 + pts_m + pts_s2
        p1_idx = n_side
        p2_idx = n_side + n_main
        n_pan = len(x_pts) - 1
        supp_pidx = [0, p1_idx, p2_idx, n_pan]
        support_x_stations = [0.0, round(Ls, 4), round(Ls + Lm, 4), round(L_tot, 4)]
        mid_pidx = n_side + n_main // 2

    skew_deg = max(-42.0, min(42.0, float(spec.skew_deg or 0.0)))
    tan_skew = math.tan(math.radians(skew_deg))
    end_ovh_ls = 0.42

    # Deck grid: Left Edge (100+i, Y=-plane_y), Right Edge (200+i, Y=+plane_y), Center Track (300+i, Y=0) — skewed by +y*tan_skew!
    for i, xv in enumerate(x_pts):
        nodes[str(100 + i)] = {"X": round(xv - plane_y * tan_skew, 4), "Y": round(-plane_y, 4), "Z": 0.0}
        nodes[str(200 + i)] = {"X": round(xv + plane_y * tan_skew, 4), "Y": round(+plane_y, 4), "Z": 0.0}
        nodes[str(300 + i)] = {"X": xv, "Y": 0.0, "Z": 0.0}

    # End deck-spine overhang stubs at A1 & A2 so edge box girders sit 100% over skewed bearings & pedestals!
    nodes["98"] = {"X": round(-end_ovh_ls - plane_y * tan_skew, 4), "Y": round(-plane_y, 4), "Z": 0.0}
    nodes["99"] = {"X": round(-end_ovh_ls + plane_y * tan_skew, 4), "Y": round(+plane_y, 4), "Z": 0.0}
    nodes["298"] = {"X": round(L_tot + end_ovh_ls - plane_y * tan_skew, 4), "Y": round(-plane_y, 4), "Z": 0.0}
    nodes["299"] = {"X": round(L_tot + end_ovh_ls + plane_y * tan_skew, 4), "Y": round(+plane_y, 4), "Z": 0.0}

    eid = 1
    deck_mat = mats["steel"] if is_steel_deck else mats["conc_girder"]
    for n_ext_a, n_ext_b in [(98, 100), (99, 200), (100 + n_pan, 298), (200 + n_pan, 299)]:
        elems[str(eid)] = {"TYPE": "BEAM", "MATL": deck_mat, "SECT": 1, "NODE": [n_ext_a, n_ext_b], "ANGLE": 0}
        edge_eids.append(eid); eid += 1

    for base in (100, 200):
        for i in range(n_pan):
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": deck_mat, "SECT": 1, "NODE": [base + i, base + i + 1], "ANGLE": 0}
            edge_eids.append(eid); eid += 1

    for i in range(n_pan + 1):
        elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 2, "NODE": [100 + i, 300 + i], "ANGLE": 0}
        cross_fb_eids.append(eid); eid += 1
        elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 2, "NODE": [300 + i, 200 + i], "ANGLE": 0}
        cross_fb_eids.append(eid); eid += 1
        if i < n_pan:
            elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 3, "NODE": [300 + i, 300 + i + 1], "ANGLE": 0}
            track_eids.append(eid); eid += 1

    if is_arch:
        # Twin 3D Parabolic Arch Ribs (Left 400+i, Right 500+i) + Overhead Bracing Struts + Vertical Hangers!
        for i in range(1, n_pan):
            xv = x_pts[i]
            zv = round(4.0 * h_tower * xv * (L_tot - xv) / (L_tot * L_tot), 4)
            nodes[str(400 + i)] = {"X": round(xv - plane_y * tan_skew, 4), "Y": round(-plane_y, 4), "Z": zv}
            nodes[str(500 + i)] = {"X": round(xv + plane_y * tan_skew, 4), "Y": round(+plane_y, 4), "Z": zv}
            if zv > 5.5:
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 4, "NODE": [400 + i, 500 + i], "ANGLE": 0}
                arch_rib_eids.append(eid); eid += 1
        for d_base, a_base in [(100, 400), (200, 500)]:
            for i in range(n_pan):
                n1 = d_base + 0 if i == 0 else a_base + i
                n2 = d_base + n_pan if i == n_pan - 1 else a_base + i + 1
                elems[str(eid)] = {"TYPE": "BEAM", "MATL": mats["steel"], "SECT": 4, "NODE": [n1, n2], "ANGLE": 0}
                arch_rib_eids.append(eid); eid += 1
            for i in range(1, n_pan):
                elems[str(eid)] = {"TYPE": "TRUSS", "MATL": mats["strand"], "SECT": 6, "NODE": [d_base + i, a_base + i], "ANGLE": 0}
                cable_eids.append(eid); eid += 1

    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes}, f"Created {len(nodes)} skewed 3D long-span deck/arch nodes")
    push_and_log(mc, logs, "PUT", "/db/ELEM", {"Assign": elems}, f"Created {len(elems)} 3D long-span deck/arch elements")
    push_and_log(mc, logs, "PUT", "/db/GRUP", {"Assign": {"1": {"NAME": "CROSS_BEAMS", "P_TYPE": 0, "N_LIST": [], "E_LIST": cross_fb_eids}}}, "CROSS_BEAMS group")

    # Build Skewed Bearing Requests at all support lines (A1, P1, P2, A2) -> Attach Full 3D Towers, SOLID Abutments & Piles!
    brg_req: list[tuple[int, int, float, float, float]] = []
    fix_x_flags: list[bool] = []
    guide_y_flags: list[bool] = []
    b_seq = 1
    z_brg_top = -D_deck
    for s_pos, p_i in enumerate(supp_pidx):
        xv = x_pts[p_i]
        is_fx = (s_pos == 1)
        for side_i, (base_n, by) in enumerate([(100, -plane_y), (200, +plane_y)]):
            bx = round(xv + by * tan_skew, 4)
            brg_req.append((base_n + p_i, 9000 + b_seq, bx, round(by, 4), z_brg_top))
            fix_x_flags.append(is_fx)
            guide_y_flags.append(side_i == 0 or is_fx)
            b_seq += 1

    sub_meta = attach_common_3d_substructure(
        mc,
        spec,
        brg_req,
        fix_x_flags,
        guide_y_flags,
        support_x_stations,
        logs,
        has_cs=False,
        z_deck_top=0.0,
        is_tower_piers=(not is_arch),
        tower_top_z=h_tower,
    )

    # For `cs`, `extra`, `susp`: Connect Dual-Plane Stays or Main Suspension Cables + Hangers directly to 3D Tower Peaks!
    if not is_arch:
        tower_tops = sub_meta["tower_top_nids"]  # {(1, 0): nid_P1_L, (1, 1): nid_P1_R, (2, 0): nid_P2_L, (2, 1): nid_P2_R}
        cab_nodes_add: dict[str, dict[str, float]] = {}
        cab_elems_add: dict[str, Any] = {}
        cab_eid_seq = 15000
        cab_nid_seq = 15000
        p1_idx_d, p2_idx_d = supp_pidx[1], supp_pidx[2]

        if bt_type == "susp":
            # Parabolic Main Cables on Left & Right planes + Vertical Suspender Ropes!
            f_sag = max(8.0, h_tower - 3.0)
            x_p1, x_p2 = x_pts[p1_idx_d], x_pts[p2_idx_d]
            for side_i, (d_base, y_pl) in enumerate([(100, -plane_y), (200, +plane_y)]):
                t1 = tower_tops[(1, side_i)]
                t2 = tower_tops[(2, side_i)]
                # Side span 1 back-stay (anchored at A1 deck edge -> P1 peak) + Main span parabolic cable + Side span 2 back-stay!
                prev_c_nid = d_base + 0
                for i in range(1, p1_idx_d):
                    u = x_pts[i] / max(1.0, x_p1)
                    zc = round(u * h_tower - 0.12 * f_sag * 4.0 * u * (1.0 - u), 4)
                    cab_nid_seq += 1
                    cab_nodes_add[str(cab_nid_seq)] = {"X": round(x_pts[i] + y_pl * tan_skew, 4), "Y": round(y_pl, 4), "Z": zc}
                    cab_eid_seq += 1
                    cab_elems_add[str(cab_eid_seq)] = {"TYPE": "BEAM", "MATL": mats["strand"], "SECT": 5, "NODE": [prev_c_nid, cab_nid_seq], "ANGLE": 0}
                    cable_eids.append(cab_eid_seq)
                    prev_c_nid = cab_nid_seq
                    cab_eid_seq += 1
                    cab_elems_add[str(cab_eid_seq)] = {"TYPE": "TRUSS", "MATL": mats["strand"], "SECT": 6, "NODE": [d_base + i, cab_nid_seq], "ANGLE": 0}
                    cable_eids.append(cab_eid_seq)
                cab_eid_seq += 1
                cab_elems_add[str(cab_eid_seq)] = {"TYPE": "BEAM", "MATL": mats["strand"], "SECT": 5, "NODE": [prev_c_nid, t1], "ANGLE": 0}
                cable_eids.append(cab_eid_seq)

                prev_c_nid = t1
                for i in range(p1_idx_d + 1, p2_idx_d):
                    u = (x_pts[i] - x_p1) / max(1.0, x_p2 - x_p1)
                    zc = round(h_tower - 4.0 * f_sag * u * (1.0 - u), 4)
                    cab_nid_seq += 1
                    cab_nodes_add[str(cab_nid_seq)] = {"X": round(x_pts[i] + y_pl * tan_skew, 4), "Y": round(y_pl, 4), "Z": zc}
                    cab_eid_seq += 1
                    cab_elems_add[str(cab_eid_seq)] = {"TYPE": "BEAM", "MATL": mats["strand"], "SECT": 5, "NODE": [prev_c_nid, cab_nid_seq], "ANGLE": 0}
                    cable_eids.append(cab_eid_seq)
                    prev_c_nid = cab_nid_seq
                    cab_eid_seq += 1
                    cab_elems_add[str(cab_eid_seq)] = {"TYPE": "TRUSS", "MATL": mats["strand"], "SECT": 6, "NODE": [d_base + i, cab_nid_seq], "ANGLE": 0}
                    cable_eids.append(cab_eid_seq)
                cab_eid_seq += 1
                cab_elems_add[str(cab_eid_seq)] = {"TYPE": "BEAM", "MATL": mats["strand"], "SECT": 5, "NODE": [prev_c_nid, t2], "ANGLE": 0}
                cable_eids.append(cab_eid_seq)

                prev_c_nid = t2
                for i in range(p2_idx_d + 1, n_pan):
                    u = (x_pts[i] - x_p2) / max(1.0, L_tot - x_p2)
                    zc = round((1.0 - u) * h_tower - 0.12 * f_sag * 4.0 * u * (1.0 - u), 4)
                    cab_nid_seq += 1
                    cab_nodes_add[str(cab_nid_seq)] = {"X": round(x_pts[i] + y_pl * tan_skew, 4), "Y": round(y_pl, 4), "Z": zc}
                    cab_eid_seq += 1
                    cab_elems_add[str(cab_eid_seq)] = {"TYPE": "BEAM", "MATL": mats["strand"], "SECT": 5, "NODE": [prev_c_nid, cab_nid_seq], "ANGLE": 0}
                    cable_eids.append(cab_eid_seq)
                    prev_c_nid = cab_nid_seq
                    cab_eid_seq += 1
                    cab_elems_add[str(cab_eid_seq)] = {"TYPE": "TRUSS", "MATL": mats["strand"], "SECT": 6, "NODE": [d_base + i, cab_nid_seq], "ANGLE": 0}
                    cable_eids.append(cab_eid_seq)
                cab_eid_seq += 1
                cab_elems_add[str(cab_eid_seq)] = {"TYPE": "BEAM", "MATL": mats["strand"], "SECT": 5, "NODE": [prev_c_nid, d_base + n_pan], "ANGLE": 0}
                cable_eids.append(cab_eid_seq)
        else:
            # Dual-Plane Stay Cables (`cs` & `extra`) anchored to Left & Right 3D H-Frame Tower Peaks!
            for i in range(n_pan + 1):
                if i in supp_pidx:
                    continue
                pier_no = 1 if abs(i - p1_idx_d) <= abs(i - p2_idx_d) else 2
                for side_i, d_base in enumerate([100, 200]):
                    cab_eid_seq += 1
                    cab_elems_add[str(cab_eid_seq)] = {"TYPE": "TRUSS", "MATL": mats["strand"], "SECT": 5, "NODE": [d_base + i, tower_tops[(pier_no, side_i)]], "ANGLE": 0}
                    cable_eids.append(cab_eid_seq)

        if cab_nodes_add:
            push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": cab_nodes_add}, f"Added {len(cab_nodes_add)} 3D main-cable nodes")
        if cab_elems_add:
            push_and_log(mc, logs, "PUT", "/db/ELEM", {"Assign": cab_elems_add}, f"Added {len(cab_elems_add)} dual-plane stay/suspension cables")

    ls_stld: dict[str, Any] = {
        "1": {"NO": 1, "NAME": "DL_SW", "TYPE": "D", "DESC": "3D Bridge Self Weight"},
        "2": {"NO": 2, "NAME": "SIDL_WC", "TYPE": "D", "DESC": "Deck Slab + Wearing Coat + Barriers"},
        "3": {"NO": 3, "NAME": "TEMP_POS", "TYPE": "T", "DESC": f"IRC:6 uniform thermal +{spec.thermal_delta_t_c:.0f}C"},
        "4": {"NO": 4, "NAME": "BRK_LONG", "TYPE": "B", "DESC": "IRC:6 Cl.211 braking force"},
        "5": {"NO": 5, "NAME": "WIND_TRANS", "TYPE": "W", "DESC": f"IRC:6 Cl.209 wind Vb={spec.wind_vb_mps:.0f} m/s"},
    }
    nx_ls = 6
    if spec.curve_radius_m and spec.curve_radius_m > 10.0:
        ls_stld[str(nx_ls)] = {"NO": nx_ls, "NAME": "CENT_TRANS", "TYPE": "CF", "DESC": f"IRC:6 Cl.212 centrifugal R={spec.curve_radius_m:.0f}m"}
        nx_ls += 1
    if sub_meta.get("has_earth_ep"):
        ls_stld[str(nx_ls)] = {"NO": nx_ls, "NAME": "EARTH_EP", "TYPE": "EP", "DESC": "IRC:6 Active Rankine Earth Pressure + 1.2m Surcharge"}
        nx_ls += 1
    if sub_meta.get("has_water_curr"):
        ls_stld[str(nx_ls)] = {"NO": nx_ls, "NAME": "WATER_CURR", "TYPE": "WP", "DESC": "IRC:6 Cl.210 River Hydrodynamic Current on Piers"}
        nx_ls += 1
    push_and_log(mc, logs, "PUT", "/db/STLD", {"Assign": ls_stld}, f"Long-Span Full IRC:6 Load Cases ({len(ls_stld)} LCs)")
    push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "DL_SW", "GROUP_NAME": "", "FV": [0, 0, -1]}}}, "BODF Z=-1")
    push_substructure_env_loads(mc, sub_meta, logs)

    w_sidl = (W * spec.ds_m * 25.0 if is_steel_deck else 0.0) + spec.cw_width_m * spec.wc_m * 22.0 + 21.0
    bmld_ls: dict[int, list[dict[str, Any]]] = {
        e: [{"ID": 1, "LCNAME": "SIDL_WC", "GROUP_NAME": "", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0, 1, 0, 0], "P": [round(-w_sidl, 3), round(-w_sidl, 3), 0, 0]}]
        for e in track_eids
    }
    env_ls = create_braking_wind_centrifugal(
        mc, spec, track_eids, track_eids, bmld_ls,
        exposed_h_m=D_deck + 1.20, n_lines_override=1,
    )
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/BMLD",
        {"Assign": {str(e): {"ITEMS": itms} for e, itms in bmld_ls.items()}},
        f"Applied Deck + SIDL ({w_sidl:.1f} kN/m) + BRK={env_ls['braking_total_kN']:.1f}kN, WIND={env_ls['wind_total_kN']:.1f}kN",
    )
    create_thermal_loads(mc, spec, track_eids, None, logs, is_psc_section=not is_steel_deck)

    create_seismic_eigen(mc, spec, ["DL_SW", "SIDL_WC"], 3.0, logs)
    # Use direct LANE moving-load track on cable-supported bridges & ultra-long spans so Civil NX solves influence lines in ~5s!
    use_cross = "CROSS_BEAMS" if (is_arch and L_tot <= 95.0) else ""
    mv_lcs_ls = create_irc_moving_loads(mc, spec, track_eids, L_main, use_cross, logs, lane_ref_y=0.0, cross_y_half=(plane_y if use_cross else None))
    create_codes_and_combos(
        mc, False, "", False, [("DL_SW", 1.35), ("SIDL_WC", 1.75)], logs,
        has_thermal=True, has_braking=True, has_wind=True, has_sv=("MV_SV_385MT" in mv_lcs_ls),
        has_earth=bool(sub_meta.get("has_earth_ep")), has_water=bool(sub_meta.get("has_water_curr")),
    )

    all_sup_eids = edge_eids + cross_fb_eids + track_eids + arch_rib_eids + cable_eids
    real_3d_eids = all_sup_eids + sub_meta["visible_sub_eids"]
    clean_sub_meta = dict(sub_meta)
    if isinstance(clean_sub_meta.get("tower_top_nids"), dict):
        clean_sub_meta["tower_top_nids"] = {
            (f"{k[0]}_{k[1]}" if isinstance(k, tuple) else str(k)): v
            for k, v in clean_sub_meta["tower_top_nids"].items()
        }
    return {
        **clean_sub_meta,
        "support_nodes": sub_meta["support_nodes"],
        "check_disp_nodes": [300 + mid_pidx, 100 + mid_pidx, 200 + mid_pidx],
        "main_eids": edge_eids + arch_rib_eids,
        "end_diaph_eids": cross_fb_eids,
        "cable_eids": cable_eids,
        "cable_area_m2": round(math.pi * (cab_dia ** 2) / 4.0, 6),
        "all_beam_eids": edge_eids + cross_fb_eids + arch_rib_eids,
        "real_3d_eids": real_3d_eids,
        "has_cs": False,
        "is_composite": False,
        "is_truss": is_arch,
        "dl_lc_names": ["DL_SW", "SIDL_WC"],
        "hand_dl_kn": max(800.0, L_tot * (w_sidl + 115.0)),
        "n_bearings": sub_meta["n_bearings"],
    }
