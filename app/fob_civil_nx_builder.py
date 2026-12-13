"""Dedicated Live MIDAS Civil NX 3D FEA, Eigenvalue Modal & IS:800/IRC:24 Checker for Foot Over Bridges (v6.85.0 — K-237).

Builds a 100% connected 3D structural frame/truss/arch/cable-stayed/girder FOB model directly inside
MIDAS Civil NX v9.7.5+ via the Open REST API (and exports standalone .mct text files), runs static +
IS:1893 Response Spectrum + 24-mode Lanczos Eigenvalue (EIGV) analysis, and extracts live:
  1. Member Forces (BEAMFORCE / TRUSSFORCE) -> IS:800:2007 / IRC:24 live D/C ratios per member group
  2. Mid-Span Vertical Live Deflection (L/400) & Lateral Drift (H/300) (DISPLACEMENTG)
  3. 3D Modal Natural Frequencies f_v (>= 5.0 Hz) & f_h (>= 2.5 Hz) (EIGENVALUEMODE)
  4. Column Base Reactions (REACTIONG) -> Base Plate (BP1) & Footing/Pile live checks
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

from app.fob_engine import FOB_SECTIONS, STEEL_GRADES, _is800_fcd, analyze_fob
from app.civil_nx_builders.common import (
    CIVIL_NX_LOCK,
    log_step,
    offset_dict,
    open_connector,
    push_and_log,
    query_table,
    table_rows,
    to_float,
)
from backend.midas_connector import MidasConnector, MidasConnectorError


def _sect_to_dbuser(sec_name: str, label: str) -> dict[str, Any]:
    """Convert an FOB_SECTIONS entry into a valid Civil NX DBUSER section payload (units: meters)."""
    sc = FOB_SECTIONS.get(sec_name, FOB_SECTIONS["SHS 200x200x8"])
    kind = sc.get("kind", "SHS")
    h_m = round(float(sc.get("h_mm", sc["b_mm"])) / 1000.0, 4)
    b_m = round(float(sc["b_mm"]) / 1000.0, 4)
    t_m = round(float(sc["t_mm"]) / 1000.0, 4)
    tw_m = round(float(sc.get("tw_mm", t_m * 1000.0)) / 1000.0, 4)

    if kind == "CHS":
        shape, vs = "P", [b_m, t_m]
    elif kind == "I":
        shape, vs = "H", [h_m, b_m, tw_m, t_m, b_m, t_m, 0.0, 0.0]
    else:
        # SHS / RHS / BOX -> Hollow Box 'B' [H, B, tw, tf1, C, tf2]
        shape, vs = "B", [h_m, b_m, t_m, t_m, 0.0, t_m]

    sb: dict[str, Any] = {
        "SHAPE": shape,
        "DATATYPE": 2,
        "SECT_I": {"vSIZE": vs},
        "USE_SHEAR_DEFORM": True,
        "USE_WARPING_EFFECT": False,
    }
    sb.update(offset_dict("CC", 0.0))
    return {"SECTTYPE": "DBUSER", "SECT_NAME": label[:26], "SECT_BEFORE": sb}


def build_fob_3d_fea_mesh(analysis: dict[str, Any]) -> dict[str, Any]:
    """Generate a guaranteed-connected 3D structural FEA mesh for any of the 9 FOB types.

    Coordinate convention (right-handed, meters):
      X = Longitudinal along FOB spans & landings (0 .. L_main)
      Y = Transverse (-B/2 .. +B/2)
      Z = Vertical (0.0 at column base, +H_clr at deck, +H_clr+H_tr at top chord / arch / pylon)
    """
    cfg = analysis["config"]
    geo = analysis["geometry"]
    ftype = cfg["fob_type"]
    spans: list[float] = list(geo["spans_m"])
    L_land = float(geo["landing_len_m"])
    B = float(geo["walkway_width_m"])
    half_B = round(B / 2.0, 4)
    H_clr = float(geo["clear_headroom_m"])
    H_tr = float(geo["truss_depth_m"])
    arch_rise = float(geo.get("arch_rise_m", 6.0))
    pylon_h = float(geo.get("pylon_height_m", 14.0))
    tan_sk = math.tan(math.radians(float(cfg.get("skew_deg", 0.0))))

    # Build X stations covering end landings + each span discretized into even panels
    sup_xs = [0.0, L_land]
    acc = L_land
    for s in spans:
        acc = round(acc + s, 4)
        sup_xs.append(acc)
    acc = round(acc + L_land, 4)
    sup_xs.append(acc)
    sup_set = set(round(x, 3) for x in sup_xs)

    x_stations: list[float] = []
    span_ranges: list[tuple[float, float]] = []
    for idx in range(len(sup_xs) - 1):
        xa, xb = sup_xs[idx], sup_xs[idx + 1]
        seg_L = xb - xa
        is_land = (idx == 0) or (idx == len(sup_xs) - 2)
        if not is_land:
            span_ranges.append((xa, xb))
        n_div = 2 if is_land else max(6, int(round(seg_L / max(1.8, float(cfg["panel_spacing_m"])))) // 2 * 2)
        for k in range(n_div):
            xv = round(xa + seg_L * (k / n_div), 4)
            x_stations.append(xv)
    x_stations.append(round(sup_xs[-1], 4))

    nodes: dict[int, tuple[float, float, float]] = {}
    node_lookup: dict[tuple[float, float, float], int] = {}
    nid_seq = 1

    def get_node(x: float, y: float, z: float) -> int:
        nonlocal nid_seq
        xk = round(x + y * tan_sk, 4)
        yk = round(y, 4)
        zk = round(z, 4)
        key = (xk, yk, zk)
        if key in node_lookup:
            return node_lookup[key]
        nid = nid_seq
        nid_seq += 1
        nodes[nid] = key
        node_lookup[key] = nid
        return nid

    # Section IDs: 1=COL, 2=CHORD/GIRDER, 3=WEB/DIAG/HANGER, 4=BRACING, 5=CROSS_BEAM, 6=STAY_CABLE
    elems: list[dict[str, Any]] = []
    groups: dict[str, list[int]] = {
        "columns": [],
        "portal_bracing": [],
        "bot_chords": [],
        "top_chords": [],
        "webs": [],
        "cross_beams": [],
        "plan_bracing": [],
        "stays": [],
    }
    eid_seq = 1

    def add_elem(n1: int, n2: int, sect: int, matl: int, group: str, etype: str = "BEAM") -> int:
        nonlocal eid_seq
        if n1 == n2:
            return -1
        p1, p2 = nodes[n1], nodes[n2]
        L_e = math.dist(p1, p2)
        if L_e < 0.04:
            return -1
        eid = eid_seq
        eid_seq += 1
        elems.append({"id": eid, "type": etype, "matl": matl, "sect": sect, "n1": n1, "n2": n2, "group": group, "len_m": round(L_e, 4)})
        groups[group].append(eid)
        return eid

    mat_super = 2 if ftype == "psc_rcc_girder" else 1
    mat_col = 2 if cfg["support_type"] == "rcc_pier" else 1

    # 1. Support Portal Columns / Single Median T-Pier / RCC Piers (Z = 0 -> H_clr) + Fixed Base Nodes
    support_base_nodes: list[int] = []
    median_collision_nodes: list[int] = []
    portal_col_top: dict[tuple[float, float], int] = {}
    sup_t = str(cfg.get("support_type") or "twin_braced_portal")
    n_bays = 3
    for s_i, sx in enumerate(sup_xs):
        is_median = 1 < s_i < len(sup_xs) - 2
        if is_median and sup_t == "single_median_pier":
            # Single central hammerhead T-pier at Y = 0 + rigid cap arms to -half_B and +half_B
            bay_c: list[int] = []
            for b_k in range(n_bays + 1):
                zb = round(H_clr * (b_k / n_bays), 4)
                nc = get_node(sx, 0.0, zb)
                bay_c.append(nc)
                if b_k == 0:
                    support_base_nodes.append(nc)
                if b_k == 1:
                    median_collision_nodes.append(nc)
            for b_k in range(n_bays):
                add_elem(bay_c[b_k], bay_c[b_k + 1], 1, mat_col, "columns")
            nl_top = get_node(sx, -half_B, H_clr)
            nr_top = get_node(sx, +half_B, H_clr)
            add_elem(bay_c[-1], nl_top, 1, mat_col, "cross_beams")
            add_elem(bay_c[-1], nr_top, 1, mat_col, "cross_beams")
            # Knee braces from Z = H_clr*2/3 to outer deck chords
            add_elem(bay_c[-2], nl_top, 4, mat_col, "portal_bracing")
            add_elem(bay_c[-2], nr_top, 4, mat_col, "portal_bracing")
            portal_col_top[(round(sx, 3), -half_B)] = nl_top
            portal_col_top[(round(sx, 3), +half_B)] = nr_top
            continue

        bay_nodes_l: list[int] = []
        bay_nodes_r: list[int] = []
        for b_k in range(n_bays + 1):
            zb = round(H_clr * (b_k / n_bays), 4)
            nl = get_node(sx, -half_B, zb)
            nr = get_node(sx, +half_B, zb)
            bay_nodes_l.append(nl)
            bay_nodes_r.append(nr)
            if b_k == 0:
                support_base_nodes.extend([nl, nr])
            if is_median and b_k == 1:
                median_collision_nodes.extend([nl, nr])
        for b_k in range(n_bays):
            add_elem(bay_nodes_l[b_k], bay_nodes_l[b_k + 1], 1, mat_col, "columns")
            add_elem(bay_nodes_r[b_k], bay_nodes_r[b_k + 1], 1, mat_col, "columns")
            if sup_t != "rcc_pier":
                # Transverse portal horizontal & X-bracing
                if b_k > 0:
                    add_elem(bay_nodes_l[b_k], bay_nodes_r[b_k], 4, 1, "portal_bracing")
                add_elem(bay_nodes_l[b_k], bay_nodes_r[b_k + 1], 4, 1, "portal_bracing")
                add_elem(bay_nodes_r[b_k], bay_nodes_l[b_k + 1], 4, 1, "portal_bracing")
            elif b_k == n_bays - 1:
                # RCC Pier Cap beam across top
                add_elem(bay_nodes_l[-1], bay_nodes_r[-1], 1, 2, "cross_beams")
        portal_col_top[(round(sx, 3), -half_B)] = bay_nodes_l[-1]
        portal_col_top[(round(sx, 3), +half_B)] = bay_nodes_r[-1]

    # Longitudinal portal bracing in end landing bays (0..1 and n-2..n-1)
    for pair in ((sup_xs[0], sup_xs[1]), (sup_xs[-2], sup_xs[-1])):
        xa, xb = pair
        for y_s in (-half_B, +half_B):
            for b_k in range(1, n_bays):
                zb = round(H_clr * (b_k / n_bays), 4)
                zb_prev = round(H_clr * ((b_k - 1) / n_bays), 4)
                add_elem(get_node(xa, y_s, zb), get_node(xb, y_s, zb), 4, 1, "portal_bracing")
                add_elem(get_node(xa, y_s, zb_prev), get_node(xb, y_s, zb), 4, 1, "portal_bracing")

    # 2. Deck Bottom Chords / Main Girders + Transverse Cross-Beams + Bottom Plan Wind Bracing
    deck_l: list[int] = []
    deck_r: list[int] = []
    check_disp_nodes: list[int] = []
    mid_main_x = 0.5 * (span_ranges[0][0] + span_ranges[0][1]) if span_ranges else 0.5 * sup_xs[-1]
    best_mid_dist = 1e9
    best_mid_nodes: list[int] = []

    for x in x_stations:
        nl = get_node(x, -half_B, H_clr)
        nr = get_node(x, +half_B, H_clr)
        deck_l.append(nl)
        deck_r.append(nr)
        add_elem(nl, nr, 5, mat_super, "cross_beams")
        d_mid = abs(x - mid_main_x)
        if d_mid < best_mid_dist:
            best_mid_dist = d_mid
            best_mid_nodes = [nl, nr]
    check_disp_nodes.extend(best_mid_nodes)

    for i in range(len(x_stations) - 1):
        add_elem(deck_l[i], deck_l[i + 1], 2, mat_super, "bot_chords")
        add_elem(deck_r[i], deck_r[i + 1], 2, mat_super, "bot_chords")
        # Bottom plan wind bracing
        if i % 2 == 0:
            add_elem(deck_l[i], deck_r[i + 1], 4, 1, "plan_bracing")
        else:
            add_elem(deck_r[i], deck_l[i + 1], 4, 1, "plan_bracing")

    # 3. Superstructure Type-Specific Framing
    if ftype in ("warren_truss", "pratt_truss", "howe_truss"):
        top_l = [get_node(x, -half_B, H_clr + H_tr) for x in x_stations]
        top_r = [get_node(x, +half_B, H_clr + H_tr) for x in x_stations]
        for i in range(len(x_stations)):
            is_sup = round(x_stations[i], 3) in sup_set
            add_elem(deck_l[i], top_l[i], 1 if is_sup else 3, 1, "webs")
            add_elem(deck_r[i], top_r[i], 1 if is_sup else 3, 1, "webs")
            add_elem(top_l[i], top_r[i], 3, 1, "cross_beams")
        for i in range(len(x_stations) - 1):
            add_elem(top_l[i], top_l[i + 1], 2, 1, "top_chords")
            add_elem(top_r[i], top_r[i + 1], 2, 1, "top_chords")
            # Top plan wind bracing
            if i % 2 == 0:
                add_elem(top_l[i], top_r[i + 1], 4, 1, "plan_bracing")
            else:
                add_elem(top_r[i], top_l[i + 1], 4, 1, "plan_bracing")
            # Side Truss Diagonals (Warren / Pratt / Howe)
            xm_seg = 0.5 * (x_stations[i] + x_stations[i + 1])
            left_half = xm_seg < 0.5 * sup_xs[-1]
            if ftype == "pratt_truss":
                go_up = not left_half
            elif ftype == "howe_truss":
                go_up = left_half
            else:
                go_up = (i % 2 == 0)
            if go_up:
                add_elem(deck_l[i], top_l[i + 1], 3, 1, "webs")
                add_elem(deck_r[i], top_r[i + 1], 3, 1, "webs")
            else:
                add_elem(top_l[i], deck_l[i + 1], 3, 1, "webs")
                add_elem(top_r[i], deck_r[i + 1], 3, 1, "webs")

    elif ftype == "bowstring_arch":
        # Parabolic arch ribs over each main span + vertical hangers + overhead wind struts
        for xa, xb in span_ranges:
            sp_L = max(1.0, xb - xa)
            sp_idx = [i for i, x in enumerate(x_stations) if xa - 1e-3 <= x <= xb + 1e-3]
            arch_l: list[int] = []
            arch_r: list[int] = []
            for idx_x in sp_idx:
                x = x_stations[idx_x]
                u = max(0.0, min(1.0, (x - xa) / sp_L))
                z_a = round(H_clr + 4.0 * arch_rise * u * (1.0 - u), 4)
                nl = deck_l[idx_x] if u in (0.0, 1.0) else get_node(x, -half_B, z_a)
                nr = deck_r[idx_x] if u in (0.0, 1.0) else get_node(x, +half_B, z_a)
                arch_l.append(nl)
                arch_r.append(nr)
                if 0.0 < u < 1.0:
                    add_elem(deck_l[idx_x], nl, 3, 1, "webs")
                    add_elem(deck_r[idx_x], nr, 3, 1, "webs")
                    if z_a >= H_clr + 2.6:
                        add_elem(nl, nr, 4, 1, "plan_bracing")
            for k in range(len(arch_l) - 1):
                add_elem(arch_l[k], arch_l[k + 1], 2, 1, "top_chords")
                add_elem(arch_r[k], arch_r[k + 1], 2, 1, "top_chords")

    elif ftype == "cable_stayed":
        # Twin H-frame pylons at interior/end pier stations + fan stay cables to deck
        pylon_xs = sup_xs[2:-2] if len(sup_xs) > 4 else [sup_xs[1], sup_xs[-2]]
        for px in pylon_xs:
            p_l_mid = get_node(px, -half_B, H_clr + pylon_h * 0.55)
            p_r_mid = get_node(px, +half_B, H_clr + pylon_h * 0.55)
            p_l_top = get_node(px, -half_B, H_clr + pylon_h)
            p_r_top = get_node(px, +half_B, H_clr + pylon_h)
            add_elem(get_node(px, -half_B, H_clr), p_l_mid, 1, 1, "columns")
            add_elem(p_l_mid, p_l_top, 1, 1, "columns")
            add_elem(get_node(px, +half_B, H_clr), p_r_mid, 1, 1, "columns")
            add_elem(p_r_mid, p_r_top, 1, 1, "columns")
            add_elem(p_l_mid, p_r_mid, 4, 1, "portal_bracing")
            add_elem(p_l_top, p_r_top, 4, 1, "portal_bracing")
            # Connect stays to nearby deck stations (every 2nd node within span)
            for idx_x, x in enumerate(x_stations):
                dist_x = abs(x - px)
                if 2.5 <= dist_x <= max(spans) * 0.55 and idx_x % 2 == 0:
                    anchor_l = p_l_top if dist_x > max(spans) * 0.25 else p_l_mid
                    anchor_r = p_r_top if dist_x > max(spans) * 0.25 else p_r_mid
                    add_elem(anchor_l, deck_l[idx_x], 6, 3, "stays", etype="TRUSS")
                    add_elem(anchor_r, deck_r[idx_x], 6, 3, "stays", etype="TRUSS")

    else:
        # Plate Girder / Steel Box / Composite / PSC: half-through U-frame stiffener posts up to +1.35m handrail
        for i in range(len(x_stations)):
            hl = get_node(x_stations[i], -half_B, H_clr + 1.35)
            hr = get_node(x_stations[i], +half_B, H_clr + 1.35)
            add_elem(deck_l[i], hl, 3, 1, "webs")
            add_elem(deck_r[i], hr, 3, 1, "webs")
            if i > 0:
                add_elem(get_node(x_stations[i - 1], -half_B, H_clr + 1.35), hl, 4, 1, "top_chords")
                add_elem(get_node(x_stations[i - 1], +half_B, H_clr + 1.35), hr, 4, 1, "top_chords")

    # 4. L-Plan Skywalk Perpendicular Arm Framing (connected to left landing bay!)
    if cfg.get("layout_plan") == "L_skywalk" and float(cfg.get("skywalk_arm_m") or 0.0) > 2.0:
        arm_L = min(40.0, float(cfg["skywalk_arm_m"]))
        n_arm_seg = max(4, int(round(arm_L / 3.0)))
        ax_l = 0.0
        ax_r = min(L_land, B)
        arm_bot_l: list[int] = [get_node(ax_l, -half_B, H_clr)]
        arm_bot_r: list[int] = [get_node(ax_r, -half_B, H_clr)]
        arm_top_l: list[int] = [get_node(ax_l, -half_B, H_clr + H_tr)]
        arm_top_r: list[int] = [get_node(ax_r, -half_B, H_clr + H_tr)]
        for ak in range(1, n_arm_seg + 1):
            ya = round(-half_B - arm_L * (ak / n_arm_seg), 4)
            bl = get_node(ax_l, ya, H_clr)
            br = get_node(ax_r, ya, H_clr)
            tl = get_node(ax_l, ya, H_clr + H_tr)
            tr = get_node(ax_r, ya, H_clr + H_tr)
            arm_bot_l.append(bl)
            arm_bot_r.append(br)
            arm_top_l.append(tl)
            arm_top_r.append(tr)
            add_elem(bl, br, 5, mat_super, "cross_beams")
            add_elem(tl, tr, 3, 1, "cross_beams")
            add_elem(bl, tl, 3, 1, "webs")
            add_elem(br, tr, 3, 1, "webs")
            add_elem(arm_bot_l[-2], bl, 2, mat_super, "bot_chords")
            add_elem(arm_bot_r[-2], br, 2, mat_super, "bot_chords")
            add_elem(arm_top_l[-2], tl, 2, 1, "top_chords")
            add_elem(arm_top_r[-2], tr, 2, 1, "top_chords")
            # Truss diagonals on arm sides
            if ak % 2 == 1:
                add_elem(arm_bot_l[-2], tl, 3, 1, "webs")
                add_elem(arm_bot_r[-2], tr, 3, 1, "webs")
            else:
                add_elem(arm_top_l[-2], bl, 3, 1, "webs")
                add_elem(arm_top_r[-2], br, 3, 1, "webs")
            # Intermediate / End arm support portals every ~14m & at end
            if ak == n_arm_seg or (n_arm_seg >= 6 and ak == n_arm_seg // 2):
                b0l = get_node(ax_l, ya, 0.0)
                b0r = get_node(ax_r, ya, 0.0)
                support_base_nodes.extend([b0l, b0r])
                add_elem(b0l, bl, 1, mat_col, "columns")
                add_elem(b0r, br, 1, mat_col, "columns")
                add_elem(b0l, br, 4, 1, "portal_bracing")
                add_elem(b0r, bl, 4, 1, "portal_bracing")

    return {
        "nodes": nodes,
        "elems": elems,
        "groups": groups,
        "support_base_nodes": sorted(set(support_base_nodes)),
        "check_disp_nodes": sorted(set(check_disp_nodes)),
        "median_collision_nodes": sorted(set(median_collision_nodes)),
        "sup_xs": sup_xs,
        "x_stations": x_stations,
    }


def export_fob_mct(analysis: dict[str, Any]) -> str:
    """Export a clean, complete standalone MIDAS Civil NX .mct command file for the active FOB."""
    cfg = analysis["config"]
    ld = analysis["loads"]
    sg = STEEL_GRADES[cfg["steel_grade"]]
    mesh = build_fob_3d_fea_mesh(analysis)

    def _mct_sec(sid: int, name: str, sec_key: str) -> str:
        sc = FOB_SECTIONS.get(sec_key, FOB_SECTIONS["SHS 200x200x8"])
        h_m = float(sc.get("h_mm", sc["b_mm"])) / 1000.0
        b_m = float(sc["b_mm"]) / 1000.0
        t_m = float(sc["t_mm"]) / 1000.0
        if sc.get("kind") == "CHS":
            return f"  {sid}, DBUSER, {name}, CC, 0, 0, 0, 0, 0, 0, YES, NO, P, 2, {b_m:.4f}, {t_m:.4f}"
        if sc.get("kind") == "I":
            tw_m = float(sc.get("tw_mm", sc["t_mm"])) / 1000.0
            return f"  {sid}, DBUSER, {name}, CC, 0, 0, 0, 0, 0, 0, YES, NO, H, 2, {h_m:.4f}, {b_m:.4f}, {tw_m:.4f}, {t_m:.4f}, {b_m:.4f}, {t_m:.4f}, 0, 0"
        return f"  {sid}, DBUSER, {name}, CC, 0, 0, 0, 0, 0, 0, YES, NO, B, 2, {h_m:.4f}, {b_m:.4f}, {t_m:.4f}, {t_m:.4f}, 0, {t_m:.4f}"

    lines = [
        f"; MIDAS CIVIL NX 3D FOB MODEL — {cfg['project_name']}",
        f"; Generated by Design Line Smart Bridge FOB Suite (v6.85.0) | Type: {cfg['fob_type']} | Layout: {cfg['layout_plan']}",
        "*UNIT",
        "  KN, M, KJ, C",
        "*STRUCTTYPE",
        "  0, 1, 9.806, 0, NO, NO, YES, YES, 1",
        "*MATERIAL",
        f"  1, USER, FOB_STEEL_{int(sg['fy'])}, 0, 0, , C, NO, 0.02, 2, 2.0e8, 0.30, 1.2e-5, 78.5, 8.005",
        f"  2, USER, FOB_CONC_M{cfg['fck_fnd_mpa']}, 0, 0, , C, NO, 0.05, 2, {5000.0 * math.sqrt(cfg['fck_fnd_mpa']) * 1000.0:.0f}, 0.20, 1.0e-5, 25.0, 2.549",
        "  3, USER, STAY_1860, 0, 0, , C, NO, 0.01, 2, 1.95e8, 0.30, 1.2e-5, 78.5, 8.005",
        "*SECTION",
        _mct_sec(1, "FOB_COL", cfg["col_section"]),
        _mct_sec(2, "FOB_CHORD", cfg["chord_section"]),
        _mct_sec(3, "FOB_WEB", cfg["web_section"]),
        _mct_sec(4, "FOB_BRACE", cfg["bracing_section"]),
        _mct_sec(5, "FOB_XBEAM", cfg["chord_section"]),
        "  6, DBUSER, FOB_STAY, CC, 0, 0, 0, 0, 0, 0, YES, NO, SR, 2, 0.060",
        "*NODE",
    ]
    for nid, (x, y, z) in mesh["nodes"].items():
        lines.append(f"  {nid}, {x:.4f}, {y:.4f}, {z:.4f}")
    lines.append("*ELEMENT")
    for el in mesh["elems"]:
        lines.append(f"  {el['id']}, {el['type']}, {el['matl']}, {el['sect']}, {el['n1']}, {el['n2']}, 0")
    lines.append("*CONSTRAINT")
    for sn in mesh["support_base_nodes"]:
        lines.append(f"  {sn}, 111111, SUP_FIXED")
    lines.extend([
        "*STLDCASE",
        "  DL_SW, D, Self Weight (x1.10 incl. connections)",
        "  SIDL_DECK, DC, Chequered Plate / Slab + Canopy + Railing",
        "  LL_PED, L, IRC:6 Pedestrian Crowd Live Load",
        "  LL_ROOF, LR, IS:875 Roof Live Load",
        "  WIND_TRANS, W, IS:875 Pt.3 Transverse Wind (incl. Hoarding)",
        "  WIND_LONG, W, IS:875 Pt.3 Longitudinal Wind",
        "  COLLISION_VEH, IP, IRC:6 Cl.222 Median Pier Collision",
        "*USE-STLD, DL_SW",
        "*SELFWEIGHT",
        "  0, 0, -1.10",
        "*USE-STLD, SIDL_DECK",
        "*BEAMLOAD",
    ])
    w_sidl_half = round(-0.5 * ld["dl_deck_kN_m"], 3)
    w_ll_half = round(-0.5 * ld["ll_ped_kN_m"], 3)
    w_wnd_half = round(0.5 * ld["wind_line_kN_m"], 3)
    for eid in mesh["groups"]["bot_chords"]:
        lines.append(f"  {eid}, BEAM, UNILOAD, GZ, NO, NO, 0, {w_sidl_half:.3f}, 1, {w_sidl_half:.3f}")
    lines.extend(["*USE-STLD, LL_PED", "*BEAMLOAD"])
    for eid in mesh["groups"]["bot_chords"]:
        lines.append(f"  {eid}, BEAM, UNILOAD, GZ, NO, NO, 0, {w_ll_half:.3f}, 1, {w_ll_half:.3f}")
    lines.extend(["*USE-STLD, WIND_TRANS", "*BEAMLOAD"])
    for eid in mesh["groups"]["bot_chords"]:
        lines.append(f"  {eid}, BEAM, UNILOAD, GY, NO, NO, 0, {w_wnd_half:.3f}, 1, {w_wnd_half:.3f}")
    lines.extend([
        "*LOADTOMASS",
        "  XYZ, YES, YES, YES, YES, 9.806",
        "  SIDL_DECK, 1.0",
        "  LL_PED, 0.5",
        "*EIGENVALUE",
        "  LANCZOS, 24, NO, 0, 0, NO",
        "*ENDDATA",
    ])
    return "\n".join(lines) + "\n"


def run_fob_midas_civil_nx_check(
    raw_cfg: dict[str, Any],
    base_url: str | None = None,
    mapi_key: str | None = None,
    out_dir: Path | None = None,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Build 3D FOB in live MIDAS Civil NX, run static + IS:1893 RS + 24-mode EIGV, and return verified checks."""
    analysis = analyze_fob(raw_cfg)
    cfg = analysis["config"]
    geo = analysis["geometry"]
    ld = analysis["loads"]
    sg = STEEL_GRADES[cfg["steel_grade"]]
    fy = float(sg["fy"])
    mesh = build_fob_3d_fea_mesh(analysis)
    logs: list[dict[str, Any]] = []

    def _prog(pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb({"progress_pct": pct, "message": msg, "logs": logs[-20:]})

    with CIVIL_NX_LOCK:
        _prog(8, "Connecting to MIDAS Civil NX Open REST API...")
        mc = MidasConnector(base_url=base_url, mapi_key=mapi_key) if (base_url and mapi_key) else open_connector()
        v = mc.verify(timeout=5)
        if not v.get("ok"):
            raise MidasConnectorError(
                f"MIDAS Civil NX is not connected ({v.get('status')}). Open Civil NX -> Apps -> API -> Connect (or paste your personal MAPI-Key in 'My MIDAS')."
            )

        _prog(15, f"Creating clean 3D FOB model ({cfg['fob_type']}) in Civil NX...")
        mc.new_project()
        log_step(logs, "/doc/NEW", True, 200, f"Blank Civil NX model for FOB {cfg['project_name'][:48]}")
        push_and_log(mc, logs, "PUT", "/db/UNIT", {"Assign": {"1": {"FORCE": "KN", "DIST": "M", "HEAT": "KJ", "TEMPER": "C"}}}, "Units = KN, M, KJ, C")
        push_and_log(
            mc, logs, "PUT", "/db/STYP",
            {"Assign": {"1": {"STYP": 0, "MASS": 1, "GRAV": 9.806, "TEMP": 0, "bALIGNBEAM": False, "bALIGNSLAB": False, "bMASSOFFSET": True, "bSELFWEIGHT": True, "SMASS": 1}}},
            "STYP 3D Lumped Mass (XYZ + Self-Weight)",
        )

        # Materials
        ec_conc = 5000.0 * math.sqrt(max(20.0, float(cfg["fck_fnd_mpa"]))) * 1000.0
        push_and_log(
            mc, logs, "PUT", "/db/MATL",
            {"Assign": {
                "1": {"TYPE": "USER", "NAME": f"FOB_STEEL_{int(fy)}", "DAMP_RAT": 0.02, "HE_SPEC": 0, "HE_COND": 0, "PARAM": [{"P_TYPE": 2, "ELAST": 2.0e8, "POISN": 0.30, "THERMAL": 1.2e-5, "DEN": 78.5, "MASS": 8.005}]},
                "2": {"TYPE": "USER", "NAME": f"FOB_CONC_M{cfg['fck_fnd_mpa']}", "DAMP_RAT": 0.05, "HE_SPEC": 0, "HE_COND": 0, "PARAM": [{"P_TYPE": 2, "ELAST": ec_conc, "POISN": 0.20, "THERMAL": 1.0e-5, "DEN": 25.0, "MASS": 2.549}]},
                "3": {"TYPE": "USER", "NAME": "STAY_1860", "DAMP_RAT": 0.01, "HE_SPEC": 0, "HE_COND": 0, "PARAM": [{"P_TYPE": 2, "ELAST": 1.95e8, "POISN": 0.30, "THERMAL": 1.2e-5, "DEN": 78.5, "MASS": 8.005}]},
            }},
            f"Materials: Steel fy={fy:.0f} MPa, Conc M{cfg['fck_fnd_mpa']}, Stay 1860",
        )

        # Sections
        stay_sec = {"SECTTYPE": "DBUSER", "SECT_NAME": "FOB_STAY_CABLE", "SECT_BEFORE": {"SHAPE": "SR", "DATATYPE": 2, "SECT_I": {"vSIZE": [0.060]}, "USE_SHEAR_DEFORM": False, "USE_WARPING_EFFECT": False, **offset_dict("CC", 0.0)}}
        push_and_log(
            mc, logs, "PUT", "/db/SECT",
            {"Assign": {
                "1": _sect_to_dbuser(cfg["col_section"], f"COL_{cfg['col_section']}"),
                "2": _sect_to_dbuser(cfg["chord_section"], f"CHD_{cfg['chord_section']}"),
                "3": _sect_to_dbuser(cfg["web_section"], f"WEB_{cfg['web_section']}"),
                "4": _sect_to_dbuser(cfg["bracing_section"], f"BRC_{cfg['bracing_section']}"),
                "5": _sect_to_dbuser(cfg["chord_section"], "XBM_FLOOR"),
                "6": stay_sec,
            }},
            f"6 FOB Sections ({cfg['col_section']}, {cfg['chord_section']}, {cfg['web_section']}, {cfg['bracing_section']})",
        )

        # Nodes & Elements
        _prog(32, f"Pushing {len(mesh['nodes'])} nodes & {len(mesh['elems'])} 3D elements...")
        push_and_log(
            mc, logs, "PUT", "/db/NODE",
            {"Assign": {str(nid): {"X": p[0], "Y": p[1], "Z": p[2]} for nid, p in mesh["nodes"].items()}},
            f"Pushed {len(mesh['nodes'])} 3D FOB nodes",
        )
        push_and_log(
            mc, logs, "PUT", "/db/ELEM",
            {"Assign": {str(e["id"]): {"TYPE": e["type"], "MATL": e["matl"], "SECT": e["sect"], "NODE": [e["n1"], e["n2"]], "ANGLE": 0} for e in mesh["elems"]}},
            f"Pushed {len(mesh['elems'])} 3D FOB elements",
        )
        push_and_log(
            mc, logs, "PUT", "/db/CONS",
            {"Assign": {str(sn): {"ITEMS": [{"ID": 1, "GROUP_NAME": "FOB_BASE", "CONSTRAINT": "1111110"}]} for sn in mesh["support_base_nodes"]}},
            f"Fixed column base supports x{len(mesh['support_base_nodes'])}",
        )

        # Static Load Cases
        _prog(48, "Applying IRC:6 Pedestrian, IS:875 Wind, IS:1893 Seismic & Cl.222 Collision Loads...")
        push_and_log(
            mc, logs, "PUT", "/db/STLD",
            {"Assign": {
                "1": {"NAME": "DL_SW", "TYPE": "D", "DESC": "Self Weight x1.10"},
                "2": {"NAME": "SIDL_DECK", "TYPE": "DC", "DESC": "Deck Plate/Slab + Canopy + Railing"},
                "3": {"NAME": "LL_PED", "TYPE": "L", "DESC": f"IRC:6 Pedestrian LL ({ld['ped_ll_eff_kpa']} kN/m2)"},
                "4": {"NAME": "LL_ROOF", "TYPE": "LR", "DESC": "IS:875 Roof LL"},
                "5": {"NAME": "WIND_TRANS", "TYPE": "W", "DESC": "IS:875 Pt.3 Transverse Wind"},
                "6": {"NAME": "WIND_LONG", "TYPE": "W", "DESC": "IS:875 Pt.3 Longitudinal Wind"},
                "7": {"NAME": "COLLISION_VEH", "TYPE": "IP", "DESC": "IRC:6 Cl.222 Pier Vehicle Collision"},
            }},
            "7 FOB Static Load Cases",
        )
        push_and_log(mc, logs, "PUT", "/db/BODF", {"Assign": {"1": {"LCNAME": "DL_SW", "GROUP_NAME": "", "FV": [0.0, 0.0, -1.10]}}}, "Self-Weight -1.10 Z (incl. 10% gussets/welds)")

        # Beam Loads along both bottom chord / main girder lines
        bmld_assign: dict[str, Any] = {}
        w_sidl_h = round(-0.5 * ld["dl_deck_kN_m"], 4)
        w_ll_h = round(-0.5 * ld["ll_ped_kN_m"], 4)
        w_rll_h = round(-0.5 * ld["ll_roof_kN_m"], 4)
        w_wt_h = round(0.5 * ld["wind_line_kN_m"], 4)
        w_wl_h = round(0.25 * ld["wind_line_kN_m"], 4)
        for eid in mesh["groups"]["bot_chords"]:
            items = [
                {"ID": 1, "LCNAME": "SIDL_DECK", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0.0, 1.0, 0.0, 0.0], "P": [w_sidl_h, w_sidl_h, 0.0, 0.0]},
                {"ID": 2, "LCNAME": "LL_PED", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0.0, 1.0, 0.0, 0.0], "P": [w_ll_h, w_ll_h, 0.0, 0.0]},
                {"ID": 3, "LCNAME": "WIND_TRANS", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GY", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0.0, 1.0, 0.0, 0.0], "P": [w_wt_h, w_wt_h, 0.0, 0.0]},
                {"ID": 4, "LCNAME": "WIND_LONG", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GX", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0.0, 1.0, 0.0, 0.0], "P": [w_wl_h, w_wl_h, 0.0, 0.0]},
            ]
            if abs(w_rll_h) > 1e-4:
                items.append({"ID": 5, "LCNAME": "LL_ROOF", "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": "GZ", "USE_PROJECTION": False, "USE_ECCEN": False, "D": [0.0, 1.0, 0.0, 0.0], "P": [w_rll_h, w_rll_h, 0.0, 0.0]})
            bmld_assign[str(eid)] = {"ITEMS": items}
        push_and_log(mc, logs, "PUT", "/db/BMLD", {"Assign": bmld_assign}, f"Applied SIDL, LL_PED, Roof LL & Wind on {len(bmld_assign)} deck girder elements")

        # IRC:6 Cl. 222 Collision Nodal Load on unprotected median pier
        if ld.get("collision_kN", 0.0) > 0 and mesh["median_collision_nodes"]:
            f_each = round(ld["collision_kN"] / len(mesh["median_collision_nodes"]), 2)
            cn_assign = {str(cn): {"ITEMS": [{"ID": 1, "LCNAME": "COLLISION_VEH", "GROUP_NAME": "", "FX": 0.0, "FY": f_each, "FZ": 0.0, "MX": 0.0, "MY": 0.0, "MZ": 0.0}]} for cn in mesh["median_collision_nodes"]}
            push_and_log(mc, logs, "PUT", "/db/CNLD", {"Assign": cn_assign}, f"IRC:6 Cl.222 Collision {ld['collision_kN']:.0f} kN on median pier", fatal=False)

        # Load-to-Mass + 24-Mode Lanczos Eigenvalue + IS:1893 / IRC:SP:114 Response Spectrum
        _prog(60, "Setting up 24-Mode Lanczos Eigenvalue (EIGV) & IS:1893 Seismic Spectrum...")
        push_and_log(
            mc, logs, "PUT", "/db/LTOM",
            {"Assign": {"1": {"DIR": "XYZ", "bNODAL": True, "bBEAM": True, "bFLOOR": True, "bPRES": True, "GRAV": 9.806, "vLC": [{"LCNAME": "SIDL_DECK", "FACTOR": 1.0}, {"LCNAME": "LL_PED", "FACTOR": 0.5}]}}},
            "LTOM Mass: SIDL (100%) + Pedestrian LL (50%) + Self-Weight via STYP",
        )
        push_and_log(
            mc, logs, "PUT", "/db/EIGV",
            {"Assign": {"1": {"TYPE": "LANCZOS", "iFREQ": 24, "bMINMAX": False, "FRMIN": 0, "FRMAX": 0, "bSTRUM": False}}},
            "EIGV Lanczos 24 3D Modes (Vertical fv & Lateral fh)",
        )
        z_idx = {"II": 0, "III": 1, "IV": 2, "V": 3}.get(str(cfg["seismic_zone"]).upper(), 2)
        push_and_log(
            mc, logs, "PUT", "/db/SPFC",
            {"Assign": {"1": {"NAME": f"RS_FOB_Z{cfg['seismic_zone']}", "iTYPE": 1, "DRATIO": 0.05, "DESC": "FOB Response Spectrum", "iMETHOD": 0, "SCALE": 1, "GRAV": 9.806, "STR": {"SPEC_CODE": "IRC:SP:114-2018"}, "OPT": {"SOILCLASS": 1, "iSEISZONE": z_idx}, "VAL": {"DP": 5.0, "PERIOD": 6, "IE": 1.2, "R_": 5.0, "DPFAC": 1}, "CALC_OPT": True}}},
            f"SPFC Zone {cfg['seismic_zone']} (I=1.2, R=5.0)",
            fatal=False,
        )
        push_and_log(
            mc, logs, "PUT", "/db/SPLC",
            {"Assign": {
                "1": {"NAME": "RS_EQX", "DIR": "XY", "ANGLE": 0, "SCALE": 1.0, "PMFT": 1.0, "INTERP": "LINEAR", "aFUNCNAME": [f"RS_FOB_Z{cfg['seismic_zone']}"], "DESC": "Longitudinal EQ X", "bDAMP": False, "bCDAMP": False, "COMTYPE": "CQC", "bADDSIGN": False, "iSIGNTYPE": 0, "bMODE": False},
                "2": {"NAME": "RS_EQY", "DIR": "XY", "ANGLE": 90, "SCALE": 1.0, "PMFT": 1.0, "INTERP": "LINEAR", "aFUNCNAME": [f"RS_FOB_Z{cfg['seismic_zone']}"], "DESC": "Transverse EQ Y", "bDAMP": False, "bCDAMP": False, "COMTYPE": "CQC", "bADDSIGN": False, "iSIGNTYPE": 0, "bMODE": False},
            }},
            "SPLC RS_EQX & RS_EQY (CQC)",
            fatal=False,
        )

        # IS:800:2007 / IRC:6 Load Combinations
        push_and_log(mc, logs, "PUT", "/db/DSTL", {"Assign": {"1": {"DGNCODE": "IS800:2007"}}}, "DSTL IS:800:2007", fatal=False)
        lcoms = {
            "1": {"NAME": "ULS_GRAV", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "1.5(DL+SIDL+LL_PED)", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.5}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 1.5}, {"ANAL": "ST", "LCNAME": "LL_PED", "FACTOR": 1.5}]},
            "2": {"NAME": "ULS_WIND", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "1.2(DL+SIDL+LL+WT)", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.2}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 1.2}, {"ANAL": "ST", "LCNAME": "LL_PED", "FACTOR": 1.2}, {"ANAL": "ST", "LCNAME": "WIND_TRANS", "FACTOR": 1.2}]},
            "3": {"NAME": "ULS_WIND15", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "1.5(DL+SIDL+WT)", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.5}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 1.5}, {"ANAL": "ST", "LCNAME": "WIND_TRANS", "FACTOR": 1.5}]},
            "4": {"NAME": "ULS_UPLIFT", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "0.9(DL+SIDL)+1.5WT", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 0.9}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 0.9}, {"ANAL": "ST", "LCNAME": "WIND_TRANS", "FACTOR": 1.5}]},
            "5": {"NAME": "ULS_EQX", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "1.2(DL+SIDL+0.5LL+EQX)", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.2}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 1.2}, {"ANAL": "ST", "LCNAME": "LL_PED", "FACTOR": 0.6}, {"ANAL": "RS", "LCNAME": "RS_EQX", "FACTOR": 1.2}]},
            "6": {"NAME": "ULS_EQY", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "1.2(DL+SIDL+0.5LL+EQY)", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.2}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 1.2}, {"ANAL": "ST", "LCNAME": "LL_PED", "FACTOR": 0.6}, {"ANAL": "RS", "LCNAME": "RS_EQY", "FACTOR": 1.2}]},
            "7": {"NAME": "SLS_RARE", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "1.0(DL+SIDL+LL_PED)", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.0}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 1.0}, {"ANAL": "ST", "LCNAME": "LL_PED", "FACTOR": 1.0}]},
            "8": {"NAME": "SLS_WIND", "ACTIVE": "ACTIVE", "iTYPE": 0, "DESC": "1.0(DL+SIDL+WT)", "vCOMB": [{"ANAL": "ST", "LCNAME": "DL_SW", "FACTOR": 1.0}, {"ANAL": "ST", "LCNAME": "SIDL_DECK", "FACTOR": 1.0}, {"ANAL": "ST", "LCNAME": "WIND_TRANS", "FACTOR": 1.0}]},
        }
        push_and_log(mc, logs, "PUT", "/db/LCOM-GEN", {"Assign": lcoms}, "8 IS:800 / IRC:6 FOB Load Combinations", fatal=False)

        # Solve!
        _prog(74, "Running MIDAS Civil NX 3D Static, Seismic & Eigenvalue Modal Analysis...")
        mc.perform_analysis(timeout=(10, 240))
        log_step(logs, "/doc/ANAL", True, 200, "MIDAS Civil NX FOB 3D Analysis Converged")

        # Post-Process Results
        _prog(86, "Extracting live FEA member forces, deflections, reactions & modal frequencies...")
        all_eids = [e["id"] for e in mesh["elems"]]
        r_reac = query_table(mc, "REACTIONG", mesh["support_base_nodes"], [])
        hr, dr = table_rows(r_reac, "REACTIONG")
        max_pu_reac, min_uplift_fz, max_mu_reac, dl_sum_fz = 0.0, 1e9, 0.0, 0.0
        if dr and "FZ" in hr and "Load" in hr:
            fz_i, lc_i = hr.index("FZ"), hr.index("Load")
            mx_i = hr.index("MX") if "MX" in hr else -1
            my_i = hr.index("MY") if "MY" in hr else -1
            for rw in dr:
                lc = str(rw[lc_i])
                fz = to_float(rw[fz_i]) or 0.0
                if lc.startswith("DL_SW") or lc.startswith("SIDL_DECK"):
                    dl_sum_fz += fz
                if "ULS_" in lc:
                    max_pu_reac = max(max_pu_reac, abs(fz))
                    if mx_i >= 0:
                        max_mu_reac = max(max_mu_reac, abs(to_float(rw[mx_i]) or 0.0))
                    if my_i >= 0:
                        max_mu_reac = max(max_mu_reac, abs(to_float(rw[my_i]) or 0.0))
                if "UPLIFT" in lc:
                    min_uplift_fz = min(min_uplift_fz, fz)

        # Displacements (Live Load DZ vs L/400 & Wind DY vs H/300)
        r_disp = query_table(mc, "DISPLACEMENTG", mesh["check_disp_nodes"], ["LL_PED(ST)", "WIND_TRANS(ST)", "SLS_RARE(CB:min)"])
        hd, dd = table_rows(r_disp, "DISPLACEMENTG")
        fea_ll_dz_mm, fea_wind_dy_mm = 0.0, 0.0
        if dd and "DZ" in hd:
            dz_i = hd.index("DZ")
            dy_i = hd.index("DY") if "DY" in hd else -1
            lc_i = hd.index("Load") if "Load" in hd else -1
            for rw in dd:
                lc = str(rw[lc_i]) if lc_i >= 0 else ""
                if "LL_PED" in lc:
                    fea_ll_dz_mm = max(fea_ll_dz_mm, abs(to_float(rw[dz_i]) or 0.0) * 1000.0)
                if "WIND_TRANS" in lc and dy_i >= 0:
                    fea_wind_dy_mm = max(fea_wind_dy_mm, abs(to_float(rw[dy_i]) or 0.0) * 1000.0)

        # Member Forces per Group
        r_bf = query_table(mc, "BEAMFORCE", all_eids, ["ULS_GRAV(CB:max)", "ULS_GRAV(CB:min)", "ULS_WIND(CB:max)", "ULS_EQY(CB:max)"])
        hb, db = table_rows(r_bf, "BEAMFORCE")
        grp_map = {e["id"]: e["group"] for e in mesh["elems"]}
        grp_peaks: dict[str, dict[str, float]] = {g: {"axial_kN": 0.0, "My_kNm": 0.0, "Fz_kN": 0.0} for g in mesh["groups"]}
        if db and "Elem" in hb:
            ei_i = hb.index("Elem")
            ax_i = hb.index("Axial") if "Axial" in hb else -1
            my_i = hb.index("Moment-y") if "Moment-y" in hb else -1
            fz_i = hb.index("Shear-z") if "Shear-z" in hb else -1
            for rw in db:
                eid_v = int(to_float(rw[ei_i]) or 0)
                g = grp_map.get(eid_v)
                if not g:
                    continue
                if ax_i >= 0:
                    grp_peaks[g]["axial_kN"] = max(grp_peaks[g]["axial_kN"], abs(to_float(rw[ax_i]) or 0.0))
                if my_i >= 0:
                    grp_peaks[g]["My_kNm"] = max(grp_peaks[g]["My_kNm"], abs(to_float(rw[my_i]) or 0.0))
                if fz_i >= 0:
                    grp_peaks[g]["Fz_kN"] = max(grp_peaks[g]["Fz_kN"], abs(to_float(rw[fz_i]) or 0.0))

        # Eigenvalue Modes (Extract 3D Vertical f_v & Lateral f_h!)
        r_eig = query_table(mc, "EIGENVALUEMODE", [], [], modes=[f"Mode {i}" for i in range(1, 13)])
        eig_tbl = (r_eig.get("data") or {}).get("TBL_EIGENVALUEMODE") or {}
        modes_out: list[dict[str, Any]] = []
        fea_fv_hz: float | None = None
        fea_fh_hz: float | None = None
        freq_by_mode: dict[int, float] = {}
        for sub in eig_tbl.get("SUB_TABLES", []) if isinstance(eig_tbl, dict) else []:
            if "EIGENVALUE ANALYSIS" in sub:
                for rw in sub["EIGENVALUE ANALYSIS"].get("DATA", []):
                    m_no = int(to_float(rw[0]) or 0)
                    f_hz = to_float(rw[2])
                    t_s = to_float(rw[3])
                    if m_no and f_hz is not None:
                        freq_by_mode[m_no] = round(f_hz, 3)
                        modes_out.append({"mode": m_no, "freq_hz": round(f_hz, 3), "period_s": round(t_s or (1.0 / max(1e-4, f_hz)), 4), "mass_y_pct": 0.0, "mass_z_pct": 0.0})
            if "MODAL PARTICIPATION MASSES PRINTOUT (1)" in sub:
                blk = sub["MODAL PARTICIPATION MASSES PRINTOUT (1)"]
                hm, dm = blk.get("HEAD", []), blk.get("DATA", [])
                yi = hm.index("TRAN-Y(%)") if "TRAN-Y(%)" in hm else -1
                zi = hm.index("TRAN-Z(%)") if "TRAN-Z(%)" in hm else -1
                for rw in dm:
                    m_no = int(to_float(rw[0]) or 0)
                    my_p = to_float(rw[yi]) or 0.0 if yi >= 0 else 0.0
                    mz_p = to_float(rw[zi]) or 0.0 if zi >= 0 else 0.0
                    for mo in modes_out:
                        if mo["mode"] == m_no:
                            mo["mass_y_pct"] = round(my_p, 2)
                            mo["mass_z_pct"] = round(mz_p, 2)
                    if fea_fh_hz is None and my_p >= 12.0 and m_no in freq_by_mode:
                        fea_fh_hz = freq_by_mode[m_no]
                    if fea_fv_hz is None and mz_p >= 12.0 and m_no in freq_by_mode:
                        fea_fv_hz = freq_by_mode[m_no]
        if fea_fh_hz is None and modes_out:
            fea_fh_hz = modes_out[0]["freq_hz"]
        if fea_fv_hz is None and len(modes_out) >= 2:
            fea_fv_hz = modes_out[1]["freq_hz"]

        # Trigger Civil NX native Steel Code Check
        r_scc = mc.steel_code_check({})

        # Compute Live MIDAS-Verified IS:800 Checks
        sec_col = FOB_SECTIONS[cfg["col_section"]]
        sec_ch = FOB_SECTIONS[cfg["chord_section"]]
        sec_web = FOB_SECTIONS[cfg["web_section"]]
        L_gov = float(geo["governing_span_m"])
        def_lim = round((L_gov * 1000.0) / 400.0, 1)
        drift_lim = round((float(geo["clear_headroom_m"]) * 1000.0) / 300.0, 1)

        _, fcd_ch = _is800_fcd(fy, (geo["panel_len_m"] * 100.0) / sec_ch["r_cm"])
        _, fcd_web = _is800_fcd(fy, (geo["truss_depth_m"] * 100.0) / sec_web["r_cm"])
        _, fcd_col = _is800_fcd(fy, ((geo["clear_headroom_m"] / 3.0) * 100.0) / sec_col["r_cm"])
        Pd_ch = sec_ch["area_cm2"] * 100.0 * fcd_ch / 1000.0
        Md_ch = sec_ch["Zp_cm3"] * 1000.0 * (fy / 1.10) / 1e6
        Pd_web = sec_web["area_cm2"] * 100.0 * fcd_web / 1000.0
        Pd_col = sec_col["area_cm2"] * 100.0 * fcd_col / 1000.0
        Md_col = sec_col["Zp_cm3"] * 1000.0 * (fy / 1.10) / 1e6

        tc_pk = grp_peaks["top_chords"] if grp_peaks["top_chords"]["axial_kN"] > 0 else grp_peaks["bot_chords"]
        bc_pk = grp_peaks["bot_chords"]
        wb_pk = grp_peaks["webs"]
        cl_pk = grp_peaks["columns"]

        dc_tc_fea = round(tc_pk["axial_kN"] / max(1.0, Pd_ch) + tc_pk["My_kNm"] / max(1.0, Md_ch), 3)
        dc_bc_fea = round(bc_pk["axial_kN"] / max(1.0, sec_ch["area_cm2"] * 100.0 * (fy / 1.10) / 1000.0) + bc_pk["My_kNm"] / max(1.0, Md_ch), 3)
        dc_wb_fea = round(wb_pk["axial_kN"] / max(1.0, Pd_web), 3)
        dc_cl_fea = round(cl_pk["axial_kN"] / max(1.0, Pd_col) + cl_pk["My_kNm"] / max(1.0, Md_col), 3)
        dc_def_fea = round(fea_ll_dz_mm / max(1.0, def_lim), 3)
        dc_drf_fea = round(fea_wind_dy_mm / max(1.0, drift_lim), 3)

        fea_checks = [
            {"mark": "FEA-TC", "member": "Top Chord / Arch / Upper Member", "section": cfg["chord_section"], "demand": f"Pu={tc_pk['axial_kN']:.1f} kN, My={tc_pk['My_kNm']:.1f} kNm", "capacity": f"Pd={Pd_ch:.1f} kN, Md={Md_ch:.1f} kNm", "dc": dc_tc_fea, "status": "PASS" if dc_tc_fea <= 1.0 else "FAIL"},
            {"mark": "FEA-BC", "member": "Bottom Chord / Main Deck Girder", "section": cfg["chord_section"], "demand": f"Tu={bc_pk['axial_kN']:.1f} kN, My={bc_pk['My_kNm']:.1f} kNm", "capacity": f"Td={sec_ch['area_cm2']*100*(fy/1.1)/1000:.1f} kN, Md={Md_ch:.1f} kNm", "dc": dc_bc_fea, "status": "PASS" if dc_bc_fea <= 1.0 else "FAIL"},
            {"mark": "FEA-WB", "member": "Web Diagonals / Verticals / Hangers", "section": cfg["web_section"], "demand": f"Pu={wb_pk['axial_kN']:.1f} kN, Vz={wb_pk['Fz_kN']:.1f} kN", "capacity": f"Pd={Pd_web:.1f} kN", "dc": dc_wb_fea, "status": "PASS" if dc_wb_fea <= 1.0 else "FAIL"},
            {"mark": "FEA-CL", "member": "Main Portal Columns / Pylon", "section": cfg["col_section"], "demand": f"Pu={cl_pk['axial_kN']:.1f} kN, My={cl_pk['My_kNm']:.1f} kNm", "capacity": f"Pd={Pd_col:.1f} kN, Md={Md_col:.1f} kNm", "dc": dc_cl_fea, "status": "PASS" if dc_cl_fea <= 1.0 else "FAIL"},
            {"mark": "FEA-DEF", "member": "Live Load Vertical Deflection (MIDAS)", "section": f"L = {L_gov:.2f} m", "demand": f"δ_LL = {fea_ll_dz_mm:.2f} mm", "capacity": f"L/400 = {def_lim:.1f} mm", "dc": dc_def_fea, "status": "PASS" if dc_def_fea <= 1.0 else "FAIL"},
            {"mark": "FEA-DRF", "member": "Wind Lateral Drift (MIDAS)", "section": f"H = {geo['clear_headroom_m']:.2f} m", "demand": f"δ_Y = {fea_wind_dy_mm:.2f} mm", "capacity": f"H/300 = {drift_lim:.1f} mm", "dc": dc_drf_fea, "status": "PASS" if dc_drf_fea <= 1.0 else "FAIL"},
            {"mark": "FEA-FV", "member": "3D Vertical Natural Freq (EIGV)", "section": "EN 1990 / SETRA", "demand": f"f_v = {fea_fv_hz or 0:.2f} Hz", "capacity": ">= 5.00 Hz (No Resonance)", "dc": round(5.0 / max(0.3, fea_fv_hz or 0.5), 3), "status": "PASS" if (fea_fv_hz or 0) >= 5.0 else "WARN"},
            {"mark": "FEA-FH", "member": "3D Lateral Natural Freq (EIGV)", "section": "EN 1990 Lock-In", "demand": f"f_h = {fea_fh_hz or 0:.2f} Hz", "capacity": ">= 2.50 Hz (No Lock-In)", "dc": round(2.5 / max(0.3, fea_fh_hz or 0.5), 3), "status": "PASS" if (fea_fh_hz or 0) >= 2.5 else "WARN"},
        ]

        _prog(100, "MIDAS Civil NX 3D FOB Verification Complete!")
        return {
            "ok": True,
            "source": "MIDAS Civil NX Live 3D FEA",
            "model_stats": {
                "fob_type": cfg["fob_type"],
                "nodes": len(mesh["nodes"]),
                "elements": len(mesh["elems"]),
                "supports": len(mesh["support_base_nodes"]),
            },
            "equilibrium": {
                "sum_dl_sidl_Fz_kN": round(dl_sum_fz, 1),
                "max_col_Pu_kN": round(max_pu_reac, 1),
                "max_col_Mu_kNm": round(max_mu_reac, 1),
                "min_uplift_Fz_kN": round(min_uplift_fz, 1) if min_uplift_fz < 1e8 else 0.0,
            },
            "deflections": {
                "ll_vert_mm": round(fea_ll_dz_mm, 2),
                "ll_limit_mm": def_lim,
                "wind_lat_mm": round(fea_wind_dy_mm, 2),
                "wind_limit_mm": drift_lim,
            },
            "modal": {
                "fv_hz": fea_fv_hz,
                "fh_hz": fea_fh_hz,
                "modes": modes_out[:10],
            },
            "fea_checks": fea_checks,
            "steel_code_check_ok": bool(r_scc.get("ok")),
            "api_logs": logs,
        }
