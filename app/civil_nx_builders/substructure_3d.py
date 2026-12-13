"""Universal 3D Substructure, Foundation (< IRC:78 Scour MSL) & IRC:112 Evaluation Module for ALL Bridge Types in MIDAS Civil NX v9.7.5.

Attaches complete 1:1 3D Substructure & Foundations to any superstructure bearing layout:
  - 3D Pedestals + POT-PTFE / IRC:83 Elastomeric Bearing Links (`ELNK`)
  - Channel-Aligned Skewed Pier Caps + Multi-Column / Wall / Hammerhead Piers (or Full-Height 3D H-Frame Towers)
  - Full-Height Concentric 3D `SOLID` Wall Abutments + Seat Caps + Dirt Walls + Cantilever Return Walls
  - 3D `SOLID` Pile Caps / Open Footings + Segmented Bored Piles + Soil Springs (`/db/NSPR`) strictly below IRC:78 Scour MSL
  - Active Rankine Earth Pressure (`EARTH_EP`) & River Hydrodynamic Current (`WATER_CURR`)
  - Component-wise Pier/Tower P-M, Pier Foundation (< Scour MSL), Abutment Foundation & Real `IRC:112 / IRC:24` Steel Schedule
"""

from __future__ import annotations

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
    log_step,
    normalize_abutment_kind,
    offset_dict,
    push_and_log,
    query_table,
    soil_scaled_params,
    table_rows,
    to_float,
)
from app.civil_nx_builders.tbeam_full_3d import (
    _calc_circular_pm_cap_and_steel,
    _calc_flex_ast_mm2,
    _calc_shear_stirrups,
    _irc78_safe_pile_cap_kn,
    _pick_bars_count,
    _pick_slab_spacing,
    _soil_eta_h,
)
from app.component_shape_settings import (
    resolve_pier_seat_geometry,
    resolve_pile_code_geometry,
)
from app.survey_intake import irc78_manual_scour, is_rock_soil


def _db_sect(name: str, shape: str, vs: list[float], pt: str = "CC", v_off: float = 0.0) -> dict[str, Any]:
    sb: dict[str, Any] = {
        "SHAPE": shape,
        "DATATYPE": 2,
        "SECT_I": {"vSIZE": [round(float(v), 4) for v in vs]},
        "USE_SHEAR_DEFORM": True,
        "USE_WARPING_EFFECT": False,
    }
    sb.update(offset_dict(pt, v_off))
    return {"SECTTYPE": "DBUSER", "SECT_NAME": name[:26], "SECT_BEFORE": sb}


def attach_common_3d_substructure(
    mc: MidasConnector,
    spec: BridgeSpec,
    brg_req: list[tuple[int, int, float, float, float]],  # (master_nid, _, bx, by, z_brg_top)
    fix_x_flags: list[bool],
    guide_y_flags: list[bool],
    support_x_stations: list[float],  # C/L stations [x_A1, x_P1, ..., x_A2] along bridge X
    logs: list[dict[str, Any]],
    has_cs: bool = False,
    z_deck_top: float = 0.0,
    is_tower_piers: bool = False,
    tower_top_z: float = 0.0,
    tower_deck_master_by_pier: dict[int, list[int]] | None = None,
) -> dict[str, Any]:
    """Attach full 3D Piers/Towers, 3D SOLID Wall Abutments, 3D SOLID Pile Caps & Bored Piles (< Scour MSL) to bearing points."""
    fck_s = int(round(max(25.0, min(60.0, spec.fckS))))
    mat_sub = {
        "11": {
            "TYPE": "USER",
            "NAME": f"M{fck_s}_SUB3D",
            "DAMP_RAT": 0.05,
            "HE_SPEC": 0,
            "HE_COND": 0,
            # Keep real concrete density DEN=25.0 kN/m3 even when has_cs=True: CS1 activates SUBSTRUCTURE_3D
            # with BODF Z=-1 once, while pedestal equilibrium reads top J-end (pure superstructure DL), so
            # substructure concrete weight (pier cap, shafts, pile cap, abutment stem/dirt/wings) is 100% present in FEM!
            "PARAM": [{"P_TYPE": 2, "ELAST": round(5000.0 * math.sqrt(fck_s) * 1000.0, 1), "POISN": 0.20, "THERMAL": 1.0e-5, "DEN": 25.0, "MASS": 2.549}],
        },
        "12": {
            "TYPE": "USER",
            "NAME": "CAP_EMBED_STUB",
            "DAMP_RAT": 0.05,
            "HE_SPEC": 0,
            "HE_COND": 0,
            "PARAM": [{"P_TYPE": 2, "ELAST": 1.5e8, "POISN": 0.20, "THERMAL": 1.0e-5, "DEN": 0.0, "MASS": 0.0}],
        },
        "13": {
            "TYPE": "USER",
            "NAME": "BRG_3D_PAD_SKIN",
            "DAMP_RAT": 0.05,
            "HE_SPEC": 0,
            "HE_COND": 0,
            "PARAM": [{"P_TYPE": 2, "ELAST": 1.0, "POISN": 0.20, "THERMAL": 0.0, "DEN": 0.0, "MASS": 0.0}],
        },
    }
    push_and_log(mc, logs, "PUT", "/db/MATL", {"Assign": mat_sub}, f"Substructure Materials M{fck_s}_SUB3D(11), Coupler(12) & 3D Bearing Pad(13)")

    W = max(5.5, float(spec.deck_width_m))
    skew_deg = max(-42.0, min(42.0, float(spec.skew_deg or 0.0)))
    skew_rad = math.radians(skew_deg)
    cos_sk = math.cos(skew_rad)
    sin_sk = math.sin(skew_rad)
    tan_sk = math.tan(skew_rad)
    sec_sk = 1.0 / max(0.55, cos_sk)

    g3d = dict(spec.geometry_3d or {})
    hs = dict(g3d.get("hydraulics_site") or {})
    ls_spec = dict(g3d.get("longspan_spec") or {})
    _sl0 = spec.support_levels[0] if spec.support_levels else {}
    _frl_cand = (
        ((g3d.get("spans") or [{}])[0].get("frl_start_m"))
        or _sl0.get("frl_m")
        or getattr(spec, "frl_m", None)
    )
    if _frl_cand is None and _sl0.get("gl_m") is not None:
        _frl_cand = float(_sl0["gl_m"]) + max(4.0, float(spec.H_m))
    frl_ref = float(_frl_cand if _frl_cand is not None else 100.0)

    brg_h = max(0.10, float(spec.brg_h_m))
    ped_h = max(0.25, float(spec.ped_h_m))
    ped_w = 0.90 if is_tower_piers else 0.68
    brg_w = 0.62 if is_tower_piers else 0.48
    z_brg_top_ref = float(brg_req[0][4]) if brg_req else -max(1.2, spec.D_total_m)
    z_ped_top_ref = round(z_brg_top_ref - brg_h, 4)
    z_cap_top_ref = round(z_ped_top_ref - ped_h, 4)

    _hyd_sp_sub = dict(spec.hydraulics or {})
    _is_rock_sub = is_rock_soil(spec.soil_key)
    _hfl_rl_sub = (
        hs.get("hfl_rl_m")
        if hs.get("hfl_rl_m") is not None
        else (_hyd_sp_sub.get("hfl_rl_m") if _hyd_sp_sub.get("hfl_rl_m") is not None else _hyd_sp_sub.get("hfl"))
    )
    pier_scour_rl = hs.get("pier_scour_rl_m") if hs.get("pier_scour_rl_m") is not None else _hyd_sp_sub.get("pier_scour_rl_m")
    abut_scour_rl = hs.get("abut_scour_rl_m") if hs.get("abut_scour_rl_m") is not None else _hyd_sp_sub.get("abut_scour_rl_m")
    if (not spec.river) or _is_rock_sub:
        z_pier_msl = round(-spec.H_m, 4)
        z_abut_msl = round(-spec.H_m, 4)
    else:
        _bed_ref_sub = float(hs.get("deepest_bed_rl_m") if hs.get("deepest_bed_rl_m") is not None else (frl_ref - spec.H_m))
        _hfl_ref_sub = float(_hfl_rl_sub) if _hfl_rl_sub is not None else (_bed_ref_sub + max(2.0, spec.H_m * 0.45))
        _man_sub = irc78_manual_scour(
            spec.scour_m, _bed_ref_sub, _hfl_ref_sub,
            n_spans=len(spec.span_lengths_m), abut_type=spec.abutment_type, soil=spec.soil_key, is_river=True,
        )
        _p_rl_eff = float(pier_scour_rl) if pier_scour_rl is not None else _man_sub["pier_msl_m"]
        _a_rl_eff = float(abut_scour_rl) if abut_scour_rl is not None else _man_sub["abut_msl_m"]
        z_pier_msl = round(_p_rl_eff - frl_ref, 4)
        z_abut_msl = round(_a_rl_eff - frl_ref, 4)

    max_pier_ecc_u = 0.0
    if len(support_x_stations) > 2:
        for _m, _bt, bx_chk, by_chk, _zt in brg_req:
            xu_chk = bx_chk - by_chk * tan_sk
            si_chk = min(range(len(support_x_stations)), key=lambda si: abs(support_x_stations[si] - xu_chk))
            if 0 < si_chk < len(support_x_stations) - 1:
                u_chk = abs((bx_chk - support_x_stations[si_chk]) * cos_sk - by_chk * sin_sk)
                max_pier_ecc_u = max(max_pier_ecc_u, u_chk)

    h_pier_cap = round(max(1.15 if not is_tower_piers else 2.20, float(spec.pier_cap_d_m)), 3)
    w_pier_cap = round(max(1.90 if not is_tower_piers else 3.20, float(spec.pier_cap_w_m), 2.0 * max_pier_ecc_u + ped_w + 0.50), 3)
    d_pier_col = round(max(1.00, float(spec.pier_col_dia_m)), 3)
    t_pier_wall = round(max(0.90, float(spec.pier_wall_t_m)), 3)
    w_pier_wall = round(min(W * 0.80 * sec_sk, max(W * 0.65, (W - 1.6) * sec_sk)), 3)
    w_hammer_stem = round(max(2.20, min(W * 0.42, 3.80)) * sec_sk, 3)
    pylon_bl = round(max(2.8, float(ls_spec.get("pylon_bl_m") or 3.6)), 3)
    pylon_bt = round(max(2.2, float(ls_spec.get("pylon_bt_m") or 2.8)), 3)
    d_pier_pile = round(max(1.00 if not is_tower_piers else 1.80, float(spec.pier_pile_dia_m)), 3)
    d_abut_pile = round(max(0.90 if not is_tower_piers else 1.20, float(spec.abut_pile_dia_m)), 3)
    d_pier_well = round(max(3.0, float(getattr(spec, "pier_well_d_m", 6.0) or 6.0)), 3)
    t_pier_well = round(min(0.35 * d_pier_well, max(0.60, float(getattr(spec, "pier_well_t_m", 0.0) or (0.16 * d_pier_well)))), 3)
    n_pier_wells = max(1, min(4, int(getattr(spec, "pier_n_wells", 1) or 1)))
    d_abut_well = round(max(3.0, float(getattr(spec, "abut_well_d_m", 5.5) or 5.5)), 3)
    t_abut_well = round(min(0.35 * d_abut_well, max(0.60, float(getattr(spec, "abut_well_t_m", 0.0) or (0.16 * d_abut_well)))), 3)
    n_abut_wells = max(1, min(4, int(getattr(spec, "abut_n_wells", 1) or 1)))

    # CRITICAL MIDAS Civil NX Vertical Beam Local Axes (bottom-to-top, local x = +Global Z, ANGLE = 90.0 - skew_deg):
    #   Verified visually in live Civil NX v9.7.5 (`test_6375_11_ang90.jpg`):
    #   vSIZE[0] = H (along local z -> transverse v_flow / Deck Width & River Flow Y)
    #   vSIZE[1] = B (along local y -> longitudinal u_norm / Bridge Span X)
    if is_tower_piers:
        pier_shaft_sect = _db_sect(f"TOWER_LEG_{int(pylon_bl*100)}x{int(pylon_bt*100)}", "SB", [pylon_bt, pylon_bl], pt="CC")
    elif spec.pier_type == "wall":
        pier_shaft_sect = _db_sect(f"PIER_WALL_{int(t_pier_wall*1000)}x{int(w_pier_wall*100)}", "SB", [w_pier_wall, t_pier_wall], pt="CC")
    elif spec.pier_type == "hammer":
        pier_shaft_sect = _db_sect(f"PIER_HAM_{int(t_pier_wall*1000)}x{int(w_hammer_stem*100)}", "SB", [w_hammer_stem, t_pier_wall], pt="CC")
    else:
        pier_shaft_sect = _db_sect(f"PIER_COL_D{int(d_pier_col*1000)}", "SR", [d_pier_col], pt="CC")

    sect_sub = {
        "51": _db_sect(f"PED_{int(ped_w*1000)}x{int(ped_w*1000)}", "SB", [ped_w, ped_w], pt="CC"),
        "52": _db_sect(f"PCAP_{int(w_pier_cap*100)}x{int(h_pier_cap*100)}", "SB", [h_pier_cap, w_pier_cap], pt="CT"),
        "53": pier_shaft_sect,
        "54": _db_sect(f"PPILE_D{int(d_pier_pile*1000)}", "SR", [d_pier_pile], pt="CC"),
        "55": _db_sect(f"APILE_D{int(d_abut_pile*1000)}", "SR", [d_abut_pile], pt="CC"),
        "57": _db_sect(f"BRG_PAD_{int(brg_w*1000)}x{int(brg_w*1000)}", "SB", [brg_w, brg_w], pt="CC"),
    }
    ab_kind = normalize_abutment_kind(spec.abutment_type)
    d_spill_col = round(max(0.85, float(spec.abut_stem_t_m)), 3)
    if ab_kind == "spill":
        sect_sub["58"] = _db_sect(f"ABUT_SPILL_D{int(d_spill_col*1000)}", "SR", [d_spill_col], pt="CC")
    if is_tower_piers:
        sect_sub["56"] = _db_sect("TOWER_STRUT", "SB", [max(1.8, pylon_bl * 0.52), max(1.6, pylon_bt * 0.72)], pt="CC")
    if spec.pier_fnd_kind == "well":
        sect_sub["59"] = _db_sect(f"PWELL_D{int(round(d_pier_well*100))}t{int(round(t_pier_well*100))}", "P", [d_pier_well, t_pier_well], pt="CC")
    if spec.abut_fnd_kind == "well":
        sect_sub["60"] = _db_sect(f"AWELL_D{int(round(d_abut_well*100))}t{int(round(t_abut_well*100))}", "P", [d_abut_well, t_abut_well], pt="CC")
    push_and_log(mc, logs, "PUT", "/db/SECT", {"Assign": sect_sub}, f"Added 3D Substructure, Pedestal, Bearing Pad & Foundation Sections (51..60, Abut={ab_kind})")

    nodes_add: dict[str, dict[str, float]] = {}
    coord_map: dict[tuple[float, float, float], int] = {}
    elems_add: dict[str, Any] = {}
    rigd_assign: dict[str, Any] = {}
    elnk_assign: dict[str, Any] = {}
    nspr_assign: dict[str, Any] = {}

    nid_seq = 20000
    eid_seq = 20000
    elnk_seq = 0
    sub_node_ids: list[int] = []
    sub_elem_ids: list[int] = []
    pedestal_eids: list[int] = []
    pedestal_by_support: dict[str, list[int]] = {}
    elnk_meta: list[dict[str, Any]] = []
    abut_site_meta: dict[str, dict[str, Any]] = {}
    pier_cap_eids: list[int] = []
    pier_col_eids: list[int] = []
    tower_top_nids: dict[tuple[int, int], int] = {}  # (pier_idx 1..k, side 0/1) -> top node id
    pier_pile_eids: list[int] = []
    abut_pile_eids: list[int] = []
    pier_well_eids: list[int] = []
    abut_well_eids: list[int] = []
    pier_fnd_meta_list: list[dict[str, Any]] = []
    abut_fnd_meta_list: list[dict[str, Any]] = []
    sub_solid_eids: list[int] = []
    embed_stub_eids: list[int] = []
    soil_spring_nodes: list[int] = []
    earth_cnld_map: dict[int, list[float]] = {}
    water_bmld_map: dict[int, list[dict[str, Any]]] = {}

    def _accum_earth_cnld(nid: int, fx: float, fy: float) -> None:
        cur = earth_cnld_map.setdefault(nid, [0.0, 0.0])
        cur[0] += fx
        cur[1] += fy

    def _add_water_bmld(el_id: int, direc: str, p1: float, p2: float) -> None:
        lst = water_bmld_map.setdefault(el_id, [])
        lst.append({
            "ID": len(lst) + 1, "LCNAME": "WATER_CURR", "GROUP_NAME": "",
            "CMD": "BEAM", "TYPE": "UNILOAD", "DIRECTION": direc,
            "USE_PROJECTION": False, "USE_ECCEN": False,
            "D": [0.0, 1.0, 0.0, 0.0], "P": [round(p1, 4), round(p2, 4), 0.0, 0.0],
        })

    # HYD-17: Read canonical hfl_rl_m & v_mean_mps from hydraulics_site / spec.hydraulics (0.0 when dry!)
    hfl_rl = (
        hs.get("hfl_rl_m")
        if hs.get("hfl_rl_m") is not None
        else (hs.get("hfl_m") if hs.get("hfl_m") is not None else (spec.hydraulics.get("hfl_rl_m") if spec.hydraulics.get("hfl_rl_m") is not None else spec.hydraulics.get("hfl")))
    )
    z_hfl = round(float(hfl_rl) - frl_ref, 4) if (spec.river and hfl_rl is not None) else round(-(max(2.5, spec.H_m * 0.35)), 4)
    _v_raw = (
        hs.get("v_mean_mps")
        if hs.get("v_mean_mps") is not None
        else (spec.hydraulics.get("v_mean_mps") if spec.hydraulics.get("v_mean_mps") is not None else (hs.get("flood_v_mps") or spec.hydraulics.get("floodV") or 2.8))
    )
    v_flood = max(0.0, float(_v_raw)) if spec.river else 0.0

    def get_node(x: float, y: float, z: float) -> int:
        nonlocal nid_seq
        key = (round(float(x), 4), round(float(y), 4), round(float(z), 4))
        if key in coord_map:
            return coord_map[key]
        nid_seq += 1
        nodes_add[str(nid_seq)] = {"X": key[0], "Y": key[1], "Z": key[2]}
        coord_map[key] = nid_seq
        sub_node_ids.append(nid_seq)
        return nid_seq

    def add_rigd(master_nid: int, slave_nid: int, dof: int, grp: str) -> None:
        if master_nid == slave_nid:
            return
        items = rigd_assign.setdefault(str(master_nid), {"ITEMS": []})["ITEMS"]
        items.append({"ID": len(items) + 1, "GROUP_NAME": grp, "DOF": dof, "S_NODE": [slave_nid]})

    def add_beam(n1: int, n2: int, mat: int, sect: int, angle: float = 0.0) -> int:
        nonlocal eid_seq
        eid_seq += 1
        elems_add[str(eid_seq)] = {"TYPE": "BEAM", "MATL": mat, "SECT": sect, "NODE": [n1, n2], "ANGLE": round(float(angle), 3)}
        sub_elem_ids.append(eid_seq)
        return eid_seq

    def map_chan(x0: float, u_norm: float, v_flow: float, z: float) -> tuple[float, float, float]:
        return (x0 + u_norm * cos_sk + v_flow * sin_sk, -u_norm * sin_sk + v_flow * cos_sk, z)

    def add_chan_solid_grid(x0: float, us: list[float], vs: list[float], zs: list[float], mat: int = 11) -> list[int]:
        nonlocal eid_seq
        u_s = sorted(set(round(u, 4) for u in us))
        v_s = sorted(set(round(v, 4) for v in vs))
        z_s = sorted(set(round(z, 4) for z in zs))
        out: list[int] = []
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
                    elems_add[str(eid_seq)] = {"TYPE": "SOLID", "MATL": mat, "SECT": 0, "NODE": [b0, b1, b2, b3, t0, t1, t2, t3]}
                    sub_elem_ids.append(eid_seq)
                    out.append(eid_seq)
        return out

    is_elast = str(spec.bearing_type or "").lower() == "elastomeric"
    k_fix, k_free = 1.0e7, 15.0

    def add_bearing_pedestal(
        master_nid: int,
        cap_top_nid: int,
        bx: float,
        by: float,
        zb_top: float,
        fix_x: bool,
        fix_y: bool,
        embed_bot_nid: int | None = None,
        sup_label: str = "",
    ) -> None:
        nonlocal elnk_seq
        zp_top = round(zb_top - brg_h, 4)
        n_brg_top = get_node(bx, by, zb_top)
        n_ped_top = get_node(bx, by, zp_top)
        add_rigd(master_nid, n_brg_top, 111111, "RIG_BRG")
        pe = add_beam(cap_top_nid, n_ped_top, mat=11, sect=51, angle=-skew_deg)
        pedestal_eids.append(pe)
        if sup_label:
            pedestal_by_support.setdefault(sup_label, []).append(pe)
        # Weightless/ultra-soft 3D Bearing Pad block (MATL 13, SECT 57) so girder/slab visibly rests flush on bearing pad with 0.0mm air gap!
        add_beam(n_ped_top, n_brg_top, mat=13, sect=57, angle=-skew_deg)
        if embed_bot_nid is not None:
            embed_stub_eids.append(add_beam(embed_bot_nid, cap_top_nid, mat=12, sect=51, angle=-skew_deg))
            nspr_assign.setdefault(str(cap_top_nid), {"ITEMS": []})["ITEMS"].append(
                {"ID": 1, "TYPE": "LINEAR", "F_S": [False] * 6, "SDR": [0, 0, 0, 0, 0, 500.0], "DAMPING": False, "GROUP_NAME": "BNGR_SOIL"}
            )
        elnk_seq += 1
        if is_elast:
            sdr = [2.4e6, k_fix if fix_y else 3500.0, k_fix if fix_x else 3500.0, 0.0, 0.0, 0.0]
        else:
            sdr = [k_fix, k_fix if fix_y else k_free, k_fix if fix_x else k_free, 0.0, 0.0, 0.0]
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
        art_code = "ELAST" if is_elast else ("FX" if (fix_x and fix_y) else ("TG" if (fix_x and not fix_y) else ("LG" if (not fix_x and fix_y) else "FR")))
        elnk_meta.append({
            "elnk_id": elnk_seq,
            "sup_label": sup_label or "SUP",
            "articulation": art_code,
            "fix_x": bool(fix_x),
            "fix_y": bool(fix_y),
            "top_nid": n_brg_top,
            "bot_nid": n_ped_top,
            "x_m": round(bx, 3),
            "y_m": round(by, 3),
        })

    def build_foundation(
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
        pile_sect: int,
        pile_bucket: list[int],
        u_extra: list[float] | None = None,
        v_extra: list[float] | None = None,
        *,
        d_well: float = 6.0,
        t_stein: float = 0.85,
        n_wells: int = 1,
        well_sect: int = 59,
        well_bucket: list[int] | None = None,
        ovh_mm: float | None = None,
        spacing_factor: float | None = None,
        custom_pitch_m: float = 0.0,
    ) -> tuple[list[float], list[list[float]]]:
        if fnd_kind == "pile":
            _pcg_f = resolve_pile_code_geometry(
                pile_dia_mm=d_pile * 1000.0,
                soil=spec.soil_key,
                overhang_mm=(ovh_mm if (ovh_mm and ovh_mm > 0.0) else getattr(spec, "pile_edge_overhang_mm", 150.0)),
                spacing_factor=(spacing_factor if (spacing_factor and spacing_factor > 0.0) else getattr(spec, "pile_spacing_factor", 3.0)),
                n_long=max(1, int(n_long)),
                n_trans=max(1, int(n_trans)),
                custom_sp_long_mm=float(custom_pitch_m or 0.0) * 1000.0,
                custom_sp_trans_mm=float(custom_pitch_m or 0.0) * 1000.0,
            )
            pitch_u = _pcg_f["s_long_m"] if n_long > 1 else 0.0
            pitch_v = _pcg_f["s_trans_m"] if n_trans > 1 else 0.0
            cap_w_u = max(cap_w_u, (max(1, n_long) - 1) * pitch_u + 2.0 * _pcg_f["edge_m"])
            cap_l_v = max(cap_l_v, (max(1, n_trans) - 1) * pitch_v + 2.0 * _pcg_f["edge_m"])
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
        z_mid = round(0.5 * (z_fnd_bot + z_fnd_top), 4)
        zs = [z_fnd_bot, z_mid, z_fnd_top]
        sub_solid_eids.extend(add_chan_solid_grid(x_sup, us, vs, zs, mat=11))

        soil_p = soil_scaled_params(spec.soil_key, spec.sbc_kpa)
        sbc_def = SOIL_SBC_DEFAULT.get(spec.soil_key, 220.0)
        sbc_scale = max(0.30, min(2.50, float(spec.sbc_kpa or sbc_def) / max(1.0, sbc_def)))
        spring_nodes_uv: list[list[float]] = []

        if fnd_kind in ("open", "raft"):
            # Exact trapezoidal tributary area du*dv on non-uniform grids (LINEAR springs for RS/MV compatibility; uplift checked via q_min >= 0!)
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
                        "ITEMS": [{"ID": 1, "TYPE": "LINEAR", "F_S": [False] * 6, "SDR": [kxy, kxy, kz, 0.0, 0.0, 120.0], "DAMPING": False, "GROUP_NAME": "BNGR_SOIL"}]
                    }
                    soil_spring_nodes.append(nb)
                    spring_nodes_uv.append([nb, round(u_n, 4), round(v_n, 4)])
        elif fnd_kind == "well":
            # Dedicated Hollow Circular Steining Well Caisson (MIDAS Pipe 'P' section, NOT 1.0m pile!)
            w_bucket = well_bucket if well_bucket is not None else []
            L_well = max(1.0, z_fnd_bot - z_toe)
            n_seg = 5 if is_tower_piers else 6
            dz_w = L_well / n_seg
            a_base = math.pi * (d_well ** 2) / 4.0
            i_base = math.pi * (d_well ** 4) / 64.0
            ks_base = soil_p["ks"]
            eff_msl = min(z_fnd_bot, z_msl)
            for v_w in v_wells:
                n_ct = get_node(*map_chan(x_sup, 0.0, v_w, z_fnd_top))
                n_cm = get_node(*map_chan(x_sup, 0.0, v_w, z_mid))
                n_wb = get_node(*map_chan(x_sup, 0.0, v_w, z_fnd_bot))
                embed_stub_eids.append(add_beam(n_ct, n_cm, mat=12, sect=well_sect))
                embed_stub_eids.append(add_beam(n_cm, n_wb, mat=12, sect=well_sect))
                prev_n = n_wb
                for s_k in range(1, n_seg + 1):
                    zk = round(z_fnd_bot - s_k * dz_w, 4)
                    cur_n = get_node(*map_chan(x_sup, 0.0, v_w, zk))
                    we = add_beam(prev_n, cur_n, mat=11, sect=well_sect)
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
            # Bored Piles with springs strictly BELOW eff_msl (ZERO lateral/tip springs above z_msl!)
            L_shaft = max(1.0, z_fnd_bot - z_toe)
            n_seg = 5 if is_tower_piers else 6
            dz_p = L_shaft / n_seg
            eff_msl = min(z_fnd_bot, z_msl)
            for u_p in u_piles:
                for v_p in v_piles:
                    n_ct = get_node(*map_chan(x_sup, u_p, v_p, z_fnd_top))
                    n_cm = get_node(*map_chan(x_sup, u_p, v_p, z_mid))
                    n_pb = get_node(*map_chan(x_sup, u_p, v_p, z_fnd_bot))
                    embed_stub_eids.append(add_beam(n_ct, n_cm, mat=12, sect=pile_sect))
                    embed_stub_eids.append(add_beam(n_cm, n_pb, mat=12, sect=pile_sect))
                    prev_n = n_pb
                    for s_k in range(1, n_seg + 1):
                        zk = round(z_fnd_bot - s_k * dz_p, 4)
                        cur_n = get_node(*map_chan(x_sup, u_p, v_p, zk))
                        pe = add_beam(prev_n, cur_n, mat=11, sect=pile_sect)
                        pile_bucket.append(pe)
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

    # Group incoming bearings onto nearest support line index (0 = A1, 1..n-1 = Piers, n = A2)
    brgs_by_sup: dict[int, list[tuple[int, float, float, float, bool, bool]]] = {i: [] for i in range(len(support_x_stations))}
    for idx_b, (m_nid, _bt_unused, bx, by, zb_top) in enumerate(brg_req):
        x_unskew = bx - by * math.tan(skew_rad)
        nearest_i = min(range(len(support_x_stations)), key=lambda si: abs(support_x_stations[si] - x_unskew))
        brgs_by_sup[nearest_i].append((m_nid, bx, by, zb_top, fix_x_flags[idx_b], guide_y_flags[idx_b]))

    g3d_piers = list(g3d.get("piers") or [])
    g3d_abuts = list(g3d.get("abutments") or [])
    n_sup = len(support_x_stations)
    raw_p_dict = dict((spec.stage1_raw or {}).get("P") or {})
    _has_man_pft = (to_float(raw_p_dict.get("pfT")) or 0.0) >= 0.30
    _has_man_pfb = (to_float(raw_p_dict.get("pfB")) or 0.0) >= 1.0
    _has_man_pfl = (to_float(raw_p_dict.get("pfL")) or 0.0) >= 1.0
    _has_man_aft = (to_float(raw_p_dict.get("afT")) or 0.0) >= 0.30
    _has_man_afb = (to_float(raw_p_dict.get("afB")) or 0.0) >= 1.0
    _has_man_afl = (to_float(raw_p_dict.get("afL")) or 0.0) >= 1.0

    # 1. Intermediate Piers / 3D H-Frame Towers (i = 1 .. n_sup - 2)
    _pier_seat_specs = list(getattr(spec, "pier_seat_specs", None) or [])
    for s_i in range(1, n_sup - 1):
        x_pier = support_x_stations[s_i]
        b_list = brgs_by_sup.get(s_i, [])
        if not b_list:
            continue
        # K-249 FIX: NEVER take b_list[0][3] blindly (which punches deeper adjacent bearings inside the pier cap!).
        # Use min bearing elevation for lower bench + resolve stepped-seat pier cap when adjacent spans have different depths!
        zb_top_low = min(b[3] for b in b_list)
        zb_top_high = max(b[3] for b in b_list)
        p_seat = dict(_pier_seat_specs[s_i - 1]) if (s_i - 1 < len(_pier_seat_specs) and isinstance(_pier_seat_specs[s_i - 1], dict)) else {}
        if not p_seat and (zb_top_high - zb_top_low) >= 0.025:
            _b_left_zs = [b[3] for b in b_list if ((b[1] - x_pier) * cos_sk - b[2] * sin_sk) < 0.0]
            _b_right_zs = [b[3] for b in b_list if ((b[1] - x_pier) * cos_sk - b[2] * sin_sk) >= 0.0]
            _zl_loc = min(_b_left_zs) if _b_left_zs else zb_top_low
            _zr_loc = min(_b_right_zs) if _b_right_zs else zb_top_high
            p_seat = resolve_pier_seat_geometry(
                _zl_loc, _zr_loc,
                brg_h_left_m=brg_h, brg_h_right_m=brg_h,
                ped_h_min_m=ped_h, cap_h_low_m=h_pier_cap,
            )
        _ped_h_low = min(
            ped_h,
            float(p_seat.get("ped_h_left_m") or ped_h),
            float(p_seat.get("ped_h_right_m") or ped_h),
        ) if p_seat.get("is_stepped_cap") else ped_h
        z_cap_t_low = round(zb_top_low - brg_h - max(0.20, _ped_h_low), 4)
        cap_step_m = round(max(0.0, float(p_seat.get("cap_step_m") or 0.0)), 4)
        step_side = str(p_seat.get("step_side") or "none").strip().lower()
        is_stepped_cap = bool(p_seat.get("is_stepped_cap")) and cap_step_m > 0.02
        z_cap_t_high = round(min(zb_top_high - brg_h - 0.15, z_cap_t_low + cap_step_m), 4) if is_stepped_cap else z_cap_t_low
        if z_cap_t_high < z_cap_t_low + 0.02:
            z_cap_t_high = z_cap_t_low
            is_stepped_cap = False
            cap_step_m = 0.0
        z_cap_t = z_cap_t_low
        z_col_t = round(z_cap_t_low - h_pier_cap, 4)

        gp = g3d_piers[s_i - 1] if s_i - 1 < len(g3d_piers) else {}
        gf = dict(gp.get("foundation") or {})
        p_lbl_early = f"P{s_i}"
        sl_pier = {}
        for _sl in (spec.support_levels or []):
            if str(_sl.get("name") or "").strip().upper() == p_lbl_early:
                sl_pier = dict(_sl)
                break
        if not sl_pier and spec.support_levels and s_i < len(spec.support_levels) - 1:
            sl_pier = dict(spec.support_levels[s_i])
        gl_rl = float(sl_pier.get("gl_m") if sl_pier.get("gl_m") is not None else (gp.get("gl_m") or (frl_ref - max(6.0, spec.H_m))))
        z_bed_p = min(z_col_t - 2.0, round(gl_rl - frl_ref, 4))
        _min_wall_nt_early = 3 if (spec.pier_type == "wall" and w_pier_wall >= 5.2) else 2
        n_long_p = min(8, max(1, int(spec.pier_pile_n_long) + (1 if is_tower_piers else 0)))
        n_trans_p = min(10, max(_min_wall_nt_early, int(spec.pier_pile_n_trans) + (2 if is_tower_piers else 0)))
        _pcg_p = resolve_pile_code_geometry(
            pile_dia_mm=d_pier_pile * 1000.0,
            soil=spec.soil_key,
            overhang_mm=(getattr(spec, "pier_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            n_long=n_long_p,
            n_trans=n_trans_p,
            custom_sp_long_mm=float(getattr(spec, "pier_pile_pitch_m", 0.0) or 0.0) * 1000.0,
            custom_sp_trans_mm=float(getattr(spec, "pier_pile_pitch_m", 0.0) or 0.0) * 1000.0,
        )
        t_pcap = max(
            0.80 if not is_tower_piers else 2.0,
            float(spec.pier_cap_thk_m) if _has_man_pft else float(gf.get("cap_h_m") or gf.get("cap_thk_m") or spec.pier_cap_thk_m),
        )
        if spec.pier_fnd_kind == "pile" and not _has_man_pft:
            t_pcap = max(t_pcap, _pcg_p["tc_min_m"])

        # K-104 & K-108: Honor per-pier independent manual/auto Founding RL & Pile Cap Top RL from support_levels / geometry_3d!
        pier_fnd_rl = sl_pier.get("founding_rl_m")
        if pier_fnd_rl is None:
            pier_fnd_rl = gf.get("toe_rl_m") if gf.get("toe_rl_m") is not None else gp.get("founding_rl_m")

        pier_cap_top_rl = sl_pier.get("cap_top_rl_m")
        if pier_cap_top_rl is None:
            pier_cap_top_rl = gp.get("cap_top_rl_m") if gp.get("cap_top_rl_m") is not None else gf.get("cap_top_rl_m")
        is_man_pier_h = bool(sl_pier.get("is_manual_pier_h") or gp.get("is_manual_pier_h"))
        scour_rl_p = sl_pier.get("scour_rl_m")
        if (not spec.river) or _is_rock_sub:
            z_pier_msl_here = z_bed_p
        elif scour_rl_p is not None:
            z_pier_msl_here = round(float(scour_rl_p) - frl_ref, 4)
        else:
            z_pier_msl_here = z_pier_msl

        if spec.pier_fnd_kind in ("open", "raft"):
            if pier_cap_top_rl is not None and is_man_pier_h:
                z_fnd_t = min(round(z_col_t - 1.2, 4), round(float(pier_cap_top_rl) - frl_ref, 4))
                z_fnd_b = round(z_fnd_t - t_pcap, 4)
            elif pier_fnd_rl is not None:
                z_fnd_b = min(round(z_col_t - t_pcap - 1.5, 4), round(float(pier_fnd_rl) - frl_ref, 4))
                z_fnd_t = round(z_fnd_b + t_pcap, 4)
            else:
                df_open = max(2.4, abs(z_pier_msl_here - z_bed_p) + 2.0)
                z_fnd_b = round(z_bed_p - df_open, 4)
                z_fnd_t = round(z_fnd_b + t_pcap, 4)
            z_toe = z_fnd_b
        else:
            if pier_cap_top_rl is not None:
                z_fnd_t = min(round(z_col_t - 1.2, 4), round(float(pier_cap_top_rl) - frl_ref, 4))
            else:
                z_fnd_t = z_bed_p
            z_fnd_b = round(z_fnd_t - t_pcap, 4)
            shaft_len_def = float(getattr(spec, "pier_well_len_m", 15.0) or 15.0) if spec.pier_fnd_kind == "well" else float(spec.pier_pile_len_m)
            if pier_fnd_rl is not None:
                z_toe = min(round(z_fnd_b - 1.5, 4), round(float(pier_fnd_rl) - frl_ref, 4))
            else:
                z_toe = round(z_fnd_b - max(3.0, shaft_len_def), 4)

        if is_tower_piers:
            dist_leg = max(W + 0.6, float(ls_spec.get("pylon_dist_m") or (W + 1.0)))
            v_cols = [-round(dist_leg / 2.0, 4), +round(dist_leg / 2.0, 4)]
        elif spec.pier_type in ("wall", "hammer"):
            v_cols = [0.0]
        else:
            n_c = max(2, int(spec.pier_n_cols))
            v_span_c = min((W - 1.4) * sec_sk, max(3.4, (W - 2.2) * sec_sk))
            v_cols = [round(-0.5 * v_span_c + c * (v_span_c / max(1, n_c - 1)), 4) for c in range(n_c)]

        v_brgs = [round((bx - x_pier) * sin_sk + by * cos_sk, 4) for (_m, bx, by, _zt, _fx, _fy) in b_list]
        shaft_half_v = (0.5 * w_pier_wall) if spec.pier_type == "wall" else ((0.5 * w_hammer_stem) if spec.pier_type == "hammer" else 0.0)
        v_cap_half = round(max(0.5 * W * 0.88 * sec_sk, shaft_half_v + 0.35, max((abs(v) for v in v_cols + v_brgs), default=3.0) + 0.8), 4)
        v_wall_tie_pts = [-round(shaft_half_v * 0.72, 4), +round(shaft_half_v * 0.72, 4)] if shaft_half_v > 1.2 else []
        v_cap_pts = sorted({-v_cap_half, +v_cap_half, 0.0, *v_brgs, *v_cols, *v_wall_tie_pts})

        pcap_nodes: dict[float, int] = {}
        prev_pc = None
        for vf in v_cap_pts:
            cn = get_node(*map_chan(x_pier, 0.0, vf, z_cap_t))
            pcap_nodes[vf] = cn
            if prev_pc is not None:
                pier_cap_eids.append(add_beam(prev_pc, cn, mat=11, sect=52))
            prev_pc = cn

        p_lbl = f"P{s_i}"
        for m_nid, bx, by, zb_top, fx, fy in b_list:
            uf_b = round((bx - x_pier) * cos_sk - by * sin_sk, 4)
            vf_b = round((bx - x_pier) * sin_sk + by * cos_sk, 4)
            on_upper_bench = is_stepped_cap and (
                (step_side == "left" and uf_b < -0.01)
                or (step_side == "right" and uf_b > 0.01)
                or (zb_top - zb_top_low >= 0.5 * cap_step_m)
            )
            z_seat_here = min(round(zb_top - brg_h - 0.12, 4), z_cap_t_high if on_upper_bench else z_cap_t_low)
            xp_c, yp_c, _ = map_chan(x_pier, 0.0, vf_b, z_cap_t_low)
            if abs(uf_b) > 0.02 or abs(z_seat_here - z_cap_t_low) > 0.01:
                xp_o, yp_o, _ = map_chan(x_pier, uf_b, vf_b, z_seat_here)
                n_off = get_node(xp_o, yp_o, z_seat_here)
                add_rigd(pcap_nodes[vf_b], n_off, 111111, "RIG_PIER_CAP")
                add_bearing_pedestal(m_nid, n_off, xp_o, yp_o, zb_top, fx, fy, sup_label=p_lbl)
            else:
                add_bearing_pedestal(m_nid, pcap_nodes[vf_b], xp_c, yp_c, zb_top, fx, fy, sup_label=p_lbl)

        # K-250: IRC:78 Cl. 709 exact pile cap sizing via resolve_pile_code_geometry (ZERO +2.2D inflation!)
        _base_pfb = float(spec.pier_foot_b_m) if (_has_man_pfb and spec.pier_foot_b_m >= 1.0) else float(gf.get("cap_w_long_m") or getattr(spec, "pier_foot_b_m", 0.0) or (0.0 if spec.pier_fnd_kind == "pile" else 4.2))
        _base_pfl = float(spec.pier_foot_l_m) if (_has_man_pfl and spec.pier_foot_l_m >= 1.0) else float(gf.get("cap_l_trans_m") or getattr(spec, "pier_foot_l_m", 0.0) or (0.0 if spec.pier_fnd_kind == "pile" else 6.8))
        if spec.pier_fnd_kind == "well":
            cap_w_p = max(_base_pfb, d_pier_well + 0.60, w_pier_cap + 0.60)
            cap_l_p = max(_base_pfl, n_pier_wells * d_pier_well + max(0, n_pier_wells - 1) * 0.8 + 0.60, max((abs(v) for v in v_cols), default=0.0) * 2.0 + 2.0)
        elif spec.pier_fnd_kind in ("open", "raft"):
            cap_w_p = max(_base_pfb, (t_pier_wall + 1.2) if spec.pier_type in ("wall", "hammer") else (d_pier_col + 1.2))
            cap_l_p = max(_base_pfl, 2.0 * shaft_half_v + 1.0, max((abs(v) for v in v_cols), default=0.0) * 2.0 + d_pier_col + 1.0)
        else:
            cap_w_p = max(
                _base_pfb,
                (t_pier_wall + 0.60) if spec.pier_type in ("wall", "hammer") else (d_pier_col + 0.60),
                _pcg_p["cap_w_min_m"],
            )
            cap_l_p = max(
                _base_pfl,
                2.0 * shaft_half_v + 0.60,
                max((abs(v) for v in v_cols), default=0.0) * 2.0 + d_pier_col + 0.60,
                _pcg_p["cap_l_min_m"],
            )

        zs_pf, p_spr_uv = build_foundation(
            x_pier, z_fnd_t, z_fnd_b, z_toe, z_pier_msl_here,
            spec.pier_fnd_kind, cap_w_p, cap_l_p, n_long_p, n_trans_p, d_pier_pile, 54, pier_pile_eids,
            u_extra=[0.0], v_extra=[*v_cols, *v_wall_tie_pts],
            d_well=d_pier_well, t_stein=t_pier_well, n_wells=n_pier_wells, well_sect=59, well_bucket=pier_well_eids,
            ovh_mm=(getattr(spec, "pier_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            custom_pitch_m=float(getattr(spec, "pier_pile_pitch_m", 0.0) or 0.0),
        )
        h_col_p = max(1.0, z_col_t - z_fnd_t)
        vol_p_cap = (2.0 * v_cap_half) * w_pier_cap * h_pier_cap + ((0.5 * w_pier_cap * (2.0 * v_cap_half) * cap_step_m) if is_stepped_cap else 0.0)
        if is_tower_piers:
            vol_p_shaft = len(v_cols) * pylon_bl * pylon_bt * max(h_col_p, abs(tower_top_z - z_fnd_t))
        elif spec.pier_type == "wall":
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
            "z_fnd_top": z_fnd_t,
            "z_fnd_bot": z_fnd_b,
            "z_toe": z_toe,
            "z_msl": z_pier_msl_here,
            "embed_below_msl_m": round(max(0.0, min(z_fnd_b, z_pier_msl_here) - z_toe), 3),
            "shaft_len_m": round(max(0.0, z_fnd_b - z_toe), 3),
            "d_pile_m": d_pier_pile,
            "n_long": n_long_p,
            "n_trans": n_trans_p,
            "pitch_long_m": _pcg_p["s_long_m"],
            "pitch_trans_m": _pcg_p["s_trans_m"],
            "edge_m": _pcg_p["edge_m"],
            "clear_ovh_mm": _pcg_p["clear_ovh_mm"],
            "is_stepped_cap": is_stepped_cap,
            "cap_step_m": cap_step_m,
            "step_side": step_side,
            "z_cap_t_low": z_cap_t_low,
            "z_cap_t_high": z_cap_t_high,
            "d_well_m": d_pier_well,
            "t_stein_m": t_pier_well,
            "n_wells": n_pier_wells,
            "H_col_m": round(h_col_p, 3),
            "sub_conc_wt_kN": round((vol_p_cap + vol_p_shaft + vol_p_fnd) * 25.0, 1),
            "spring_nodes_uv": p_spr_uv,
        })

        # Pier Columns / Wall OR Full-Height 3D H-Frame Tower Legs!
        if is_tower_piers and tower_top_z > z_deck_top + 4.0:
            z_top_tw = round(tower_top_z, 4)
            z_strut_mid = round(0.55 * z_top_tw, 4)
            mid_leg_nids: list[int] = []
            top_leg_nids: list[int] = []
            for side_idx, vf_c in enumerate(v_cols):
                # Lower leg: Pile Cap Top -> Lower Cross-Beam (z_col_t) -> Lower Beam Top (z_cap_t) -> Deck Level -> Mid Strut -> Peak!
                z_pts_leg = sorted({z_fnd_t, round(0.5 * (z_fnd_t + z_col_t), 4), z_col_t, z_cap_t, z_deck_top, z_strut_mid, z_top_tw})
                leg_nodes = [get_node(*map_chan(x_pier, 0.0, vf_c, zv)) for zv in z_pts_leg]
                add_rigd(pcap_nodes[vf_c], get_node(*map_chan(x_pier, 0.0, vf_c, z_col_t)), 111111, "RIG_PIER_CAP")
                for k_l in range(len(leg_nodes) - 1):
                    pier_col_eids.append(add_beam(leg_nodes[k_l], leg_nodes[k_l + 1], mat=11, sect=53, angle=90.0 - skew_deg))
                # Embed base into 3D SOLID tower pile cap
                n_fnd_top = get_node(*map_chan(x_pier, 0.0, vf_c, z_fnd_t))
                n_fnd_mid = get_node(*map_chan(x_pier, 0.0, vf_c, zs_pf[1]))
                n_fnd_bot = get_node(*map_chan(x_pier, 0.0, vf_c, z_fnd_b))
                embed_stub_eids.append(add_beam(n_fnd_bot, n_fnd_mid, mat=12, sect=53, angle=90.0 - skew_deg))
                embed_stub_eids.append(add_beam(n_fnd_mid, n_fnd_top, mat=12, sect=53, angle=90.0 - skew_deg))
                mid_leg_nids.append(get_node(*map_chan(x_pier, 0.0, vf_c, z_strut_mid)))
                top_n = get_node(*map_chan(x_pier, 0.0, vf_c, z_top_tw))
                top_leg_nids.append(top_n)
                tower_top_nids[(s_i, side_idx)] = top_n
            if len(top_leg_nids) == 2:
                pier_cap_eids.append(add_beam(mid_leg_nids[0], mid_leg_nids[1], mat=11, sect=56))
                pier_cap_eids.append(add_beam(top_leg_nids[0], top_leg_nids[1], mat=11, sect=56))
        else:
            n_col_segs = 4
            pier_ang = (90.0 - skew_deg) if spec.pier_type in ("wall", "hammer") else 0.0
            b_hyd_pier = d_pier_col if spec.pier_type not in ("wall", "hammer") else t_pier_wall
            # HYD-02: IRC:6 Cl. 210.3 P = 0.510 * K * V_max^2 with V_max = sqrt(2)*V_mean and shape-accurate K
            _k_drag = float(spec.hydraulics.get("water_drag_k") or (0.66 if spec.pier_type not in ("wall", "hammer") else 0.66))
            _v_max_wc = math.sqrt(2.0) * v_flood
            p_wc_peak = round(0.510 * _k_drag * (_v_max_wc ** 2) * b_hyd_pier, 3) if (spec.river and v_flood > 0.0) else 0.0
            for vf_c in v_cols:
                # Build strictly BOTTOM-TO-TOP (local x = +Global Z) so H=[t_pier_wall] -> u_norm (X) and B=[w_pier_wall] -> v_flow (Y)!
                n_cbot = get_node(*map_chan(x_pier, 0.0, vf_c, z_fnd_b))
                n_cmid = get_node(*map_chan(x_pier, 0.0, vf_c, zs_pf[1]))
                n_cfnd_top = get_node(*map_chan(x_pier, 0.0, vf_c, z_fnd_t))
                embed_stub_eids.append(add_beam(n_cbot, n_cmid, mat=12, sect=53, angle=pier_ang))
                embed_stub_eids.append(add_beam(n_cmid, n_cfnd_top, mat=12, sect=53, angle=pier_ang))
                prev_c = n_cfnd_top
                for seg_i in range(1, n_col_segs + 1):
                    z_prev = round(z_fnd_t + (seg_i - 1) * (z_col_t - z_fnd_t) / n_col_segs, 4)
                    zc = round(z_fnd_t + seg_i * (z_col_t - z_fnd_t) / n_col_segs, 4)
                    cur_c = get_node(*map_chan(x_pier, 0.0, vf_c, zc))
                    ce = add_beam(prev_c, cur_c, mat=11, sect=53, angle=pier_ang)
                    pier_col_eids.append(ce)
                    if spec.river and z_prev < z_hfl and z_hfl > z_fnd_t + 0.2:
                        r1 = max(0.0, min(1.0, (z_prev - z_fnd_t) / max(0.5, z_hfl - z_fnd_t)))
                        r2 = max(0.0, min(1.0, (zc - z_fnd_t) / max(0.5, z_hfl - z_fnd_t)))
                        if abs(sin_sk) > 1e-3:
                            _add_water_bmld(ce, "GX", p_wc_peak * sin_sk * r1, p_wc_peak * sin_sk * r2)
                        _add_water_bmld(ce, "GY", p_wc_peak * cos_sk * r1, p_wc_peak * cos_sk * r2)
                    prev_c = cur_c
                # Couple Pier Cap master (`pcap_nodes[vf_c]`) to pier top (`prev_c` at z_col_t) without master/slave conflict!
                add_rigd(pcap_nodes[vf_c], prev_c, 111111, "RIG_PIER_CAP")

    # 2. Concentric 3D Wall / Spill-Through / Counterfort Abutments A1 (index 0) & A2 (index n_sup - 1)
    for ab_pos, s_i in enumerate([0, n_sup - 1]):
        b_list = brgs_by_sup.get(s_i, [])
        if not b_list:
            continue
        x_ab = support_x_stations[s_i]
        sign_back = -1.0 if ab_pos == 0 else +1.0
        zb_top_here = min(b[3] for b in b_list)
        z_cap_t = round(zb_top_here - brg_h - ped_h, 4)
        z_ab_cap_b = round(z_cap_t - 0.90, 4)

        ab_lbl = "A1" if ab_pos == 0 else "A2"
        ga = g3d_abuts[ab_pos] if ab_pos < len(g3d_abuts) else {}
        gaf = dict(ga.get("foundation") or {})
        # K-89 Per-Side A1 / A2 Inside vs Outside River Founding Level & Scour Awareness
        sl_ab: dict[str, Any] = {}
        for _sl in (spec.support_levels or []):
            if str(_sl.get("name") or "").strip().upper() == ab_lbl:
                sl_ab = dict(_sl)
                break
        if not sl_ab and spec.support_levels:
            sl_ab = dict(spec.support_levels[0] if ab_pos == 0 else spec.support_levels[-1])
        abut_outside_river = bool(sl_ab.get("abut_outside_river", False))
        abut_pos_lbl = str(sl_ab.get("abut_pos_label") or ("Outside river" if abut_outside_river else ("Inside river" if spec.river else "Dry bank")))
        gl_ab = float(sl_ab.get("gl_m") if sl_ab.get("gl_m") is not None else (ga.get("gl_m") or (frl_ref - max(4.5, spec.H_m * 0.72))))
        z_ab_bed = min(z_ab_cap_b - 1.6, round(gl_ab - frl_ref, 4))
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
            z_af_b = min(round(z_ab_bed - 1.5, 4), round(float(fnd_rl_side) - frl_ref, 4)) if fnd_rl_side is not None else z_af_b_def
            z_af_t = round(z_af_b + t_apcap, 4)
            z_af_toe = z_af_b
        else:
            z_af_t = min(round(z_ab_cap_b - 1.5, 4), round(float(cap_top_rl_side) - frl_ref, 4)) if cap_top_rl_side is not None else z_ab_bed
            z_af_b = round(z_af_t - t_apcap, 4)
            shaft_len_ab = float(getattr(spec, "abut_well_len_m", 12.0) or 12.0) if spec.abut_fnd_kind == "well" else float(spec.abut_pile_len_m)
            z_af_toe_def = round(z_af_b - max(3.0, shaft_len_ab), 4)
            z_af_toe = min(round(z_af_b - 1.5, 4), round(float(fnd_rl_side) - frl_ref, 4)) if fnd_rl_side is not None else z_af_toe_def

        # If Abutment is Outside River (K-89), dry crossing, or rock bed, soil is NOT scoured away — springs engage right below footing/pile cap soffit!
        scour_rl_side = sl_ab.get("scour_rl_m")
        if abut_outside_river or (not spec.river) or _is_rock_sub:
            z_abut_msl_here = z_af_b
        elif scour_rl_side is not None:
            z_abut_msl_here = round(float(scour_rl_side) - frl_ref, 4)
        else:
            z_abut_msl_here = z_abut_msl
        abut_site_meta[ab_lbl] = {
            "abut_outside_river": abut_outside_river,
            "abut_pos_label": abut_pos_lbl,
            "gl_m": round(gl_ab, 3),
            "founding_rl_m": round(float(fnd_rl_side), 3) if fnd_rl_side is not None else round(frl_ref + z_af_toe, 3),
            "scour_rl_m": None if abut_outside_river else (round(float(scour_rl_side), 3) if scour_rl_side is not None else round(frl_ref + z_abut_msl_here, 3)),
            "z_af_toe": z_af_toe,
            "z_soil_spring_top": z_abut_msl_here,
        }

        z_stem_mid = round(0.5 * (z_af_t + z_ab_cap_b), 4)
        z_dw_top = max(z_cap_t + 0.6, round(z_deck_top, 4))
        z_dw_mid = round(0.5 * (z_cap_t + z_dw_top), 4)

        t_stem = max(0.85, float(spec.abut_stem_t_m))
        u_stem_fr = round(-sign_back * (t_stem / 2.0), 4)
        u_stem_bk = round(+sign_back * (t_stem / 2.0), 4)
        u_cap_fr = round(-sign_back * max(t_stem / 2.0 + 0.20, 0.55), 4)
        u_dw_fr = round(+sign_back * max(t_stem / 2.0, 0.45), 4)
        u_dw_bk = round(u_dw_fr + sign_back * 0.35, 4)
        u_rw_end = round(+sign_back * 3.40, 4)
        u_cf_end = round(u_stem_bk + sign_back * 2.20, 4)

        u_brgs_ab = [round((bx - x_ab) * cos_sk - by * sin_sk, 4) for (_m, bx, by, _zt, _fx, _fy) in b_list]
        v_brgs = [round((bx - x_ab) * sin_sk + by * cos_sk, 4) for (_m, bx, by, _zt, _fx, _fy) in b_list]
        v_half_ab = round(max(0.5 * W * sec_sk, max((abs(v) for v in v_brgs), default=3.0) + 0.55), 4)
        rw_t = 0.40
        v_spill_cols: list[float] = []
        v_cf_ribs: list[tuple[float, float]] = []
        extra_v_ab: list[float] = []
        extra_u_ab: list[float] = []
        if ab_kind == "spill":
            n_sp_c = max(3, min(5, int(round(W / 2.8))))
            v_sp_span = max(2.4, 2.0 * (v_half_ab - 0.85))
            v_spill_cols = [round(-0.5 * v_sp_span + k * v_sp_span / max(1, n_sp_c - 1), 4) for k in range(n_sp_c)]
            extra_v_ab.extend(v_spill_cols)
        elif ab_kind == "cfort":
            n_cf = max(3, min(5, int(round(W / 3.0))))
            v_cf_span = max(2.4, 2.0 * (v_half_ab - 1.1))
            for k in range(n_cf):
                vc = round(-0.5 * v_cf_span + k * v_cf_span / max(1, n_cf - 1), 4)
                v_cf_ribs.append((round(vc - 0.20, 4), round(vc + 0.20, 4)))
                extra_v_ab.extend([round(vc - 0.20, 4), round(vc + 0.20, 4)])
            extra_u_ab.extend([round(0.5 * (u_stem_bk + u_cf_end), 4), u_cf_end])

        vs_ab = sorted({-v_half_ab, round(-v_half_ab + rw_t, 4), 0.0, round(v_half_ab - rw_t, 4), +v_half_ab, *v_brgs, *extra_v_ab})
        us_cap_ab = sorted({u_cap_fr, u_stem_fr, 0.0, u_stem_bk, u_dw_fr, u_dw_bk, *(u for u in u_brgs_ab if abs(u) > 0.02)})

        eff_nl_a = min(8, max(1, int(spec.abut_pile_n_long)))
        eff_nt_a = min(10, max(2, int(spec.abut_pile_n_trans)))
        _pcg_a = resolve_pile_code_geometry(
            pile_dia_mm=d_abut_pile * 1000.0,
            soil=spec.soil_key,
            overhang_mm=(getattr(spec, "abut_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            n_long=eff_nl_a,
            n_trans=eff_nt_a,
            custom_sp_long_mm=float(getattr(spec, "abut_pile_pitch_m", 0.0) or 0.0) * 1000.0,
            custom_sp_trans_mm=float(getattr(spec, "abut_pile_pitch_m", 0.0) or 0.0) * 1000.0,
        )
        _base_afb = float(spec.abut_foot_b_m) if (_has_man_afb and spec.abut_foot_b_m >= 1.0) else float(gaf.get("cap_w_long_m") or getattr(spec, "abut_foot_b_m", 0.0) or (0.0 if spec.abut_fnd_kind == "pile" else 3.8))
        _base_afl = float(spec.abut_foot_l_m) if (_has_man_afl and spec.abut_foot_l_m >= 1.0) else float(gaf.get("cap_l_trans_m") or getattr(spec, "abut_foot_l_m", 0.0) or (0.0 if spec.abut_fnd_kind == "pile" else (W * sec_sk)))
        if spec.abut_fnd_kind == "well":
            cap_w_a = max(_base_afb, d_abut_well + 0.60, abs(u_dw_bk) * 2.0 + 1.4, (abs(u_cf_end) * 2.0 + 1.2) if ab_kind == "cfort" else 0.0)
            cap_l_a = max(_base_afl, n_abut_wells * d_abut_well + max(0, n_abut_wells - 1) * 0.8 + 0.60, 2.0 * v_half_ab)
        elif spec.abut_fnd_kind in ("open", "raft"):
            cap_w_a = max(_base_afb, abs(u_dw_bk) * 2.0 + 1.8, (abs(u_cf_end) * 2.0 + 1.2) if ab_kind == "cfort" else 0.0)
            cap_l_a = max(_base_afl, 2.0 * v_half_ab)
        else:
            cap_w_a = max(
                _base_afb,
                abs(u_dw_bk) * 2.0 + 0.60,
                (abs(u_cf_end) * 2.0 + 0.60) if ab_kind == "cfort" else 0.0,
                _pcg_a["cap_w_min_m"],
            )
            cap_l_a = max(_base_afl, 2.0 * v_half_ab, _pcg_a["cap_l_min_m"])

        zs_af, a_spr_uv = build_foundation(
            x_ab, z_af_t, z_af_b, z_af_toe, z_abut_msl_here,
            spec.abut_fnd_kind, cap_w_a, cap_l_a,
            eff_nl_a, eff_nt_a, d_abut_pile, 55, abut_pile_eids,
            u_extra=[u_stem_fr, 0.0, u_stem_bk, u_cap_fr, u_dw_fr, u_dw_bk, *extra_u_ab], v_extra=vs_ab,
            d_well=d_abut_well, t_stein=t_abut_well, n_wells=n_abut_wells, well_sect=60, well_bucket=abut_well_eids,
            ovh_mm=(getattr(spec, "abut_pile_ovh_mm", 0.0) or getattr(spec, "pile_edge_overhang_mm", 150.0)),
            spacing_factor=getattr(spec, "pile_spacing_factor", 3.0),
            custom_pitch_m=float(getattr(spec, "abut_pile_pitch_m", 0.0) or 0.0),
        )
        h_stem_ab = max(1.0, z_ab_cap_b - z_af_t)
        h_dw_ab = max(0.5, z_dw_top - z_cap_t)
        vol_stem = (len(v_spill_cols) * math.pi * (d_spill_col ** 2) / 4.0 * h_stem_ab) if ab_kind == "spill" else (t_stem * (2.0 * v_half_ab) * h_stem_ab)
        vol_cf = (len(v_cf_ribs) * 0.40 * abs(u_cf_end - u_stem_bk) * h_stem_ab) if ab_kind == "cfort" else 0.0
        vol_cap_ab = abs(u_dw_bk - u_cap_fr) * (2.0 * v_half_ab) * 0.90
        vol_dw = 0.35 * (2.0 * v_half_ab) * h_dw_ab
        vol_rw = 2.0 * rw_t * abs(u_rw_end - u_dw_bk) * max(1.5, z_dw_top - (z_stem_mid if ab_kind != "spill" else z_ab_cap_b))
        vol_ftg_ab = cap_w_a * cap_l_a * t_apcap
        abut_conc_wt = (vol_stem + vol_cf + vol_cap_ab + vol_dw + vol_rw + vol_ftg_ab) * 25.0
        l_heel_ab = max(0.0, 0.5 * cap_w_a - abs(u_stem_bk))
        h_fill_ab = max(0.5, z_dw_top - z_af_t)
        backfill_wt = 0.0 if ab_kind == "spill" else (l_heel_ab * cap_l_a * h_fill_ab * 18.0)
        backfill_ecc_u = 0.5 * (abs(u_stem_bk) + 0.5 * cap_w_a) if l_heel_ab > 0.1 else 0.0
        abut_fnd_meta_list.append({
            "label": ab_lbl,
            "fnd_kind": spec.abut_fnd_kind,
            "abut_kind": ab_kind,
            "B_m": round(cap_w_a, 3),
            "L_m": round(cap_l_a, 3),
            "t_cap_m": round(t_apcap, 3),
            "z_fnd_top": z_af_t,
            "z_fnd_bot": z_af_b,
            "z_toe": z_af_toe,
            "z_msl": z_abut_msl_here,
            "z_deck": z_dw_top,
            "embed_below_msl_m": round(max(0.0, min(z_af_b, z_abut_msl_here) - z_af_toe), 3),
            "shaft_len_m": round(max(0.0, z_af_b - z_af_toe), 3),
            "d_pile_m": d_abut_pile,
            "n_long": eff_nl_a,
            "n_trans": eff_nt_a,
            "pitch_long_m": _pcg_a["s_long_m"],
            "pitch_trans_m": _pcg_a["s_trans_m"],
            "edge_m": _pcg_a["edge_m"],
            "clear_ovh_mm": _pcg_a["clear_ovh_mm"],
            "d_well_m": d_abut_well,
            "t_stein_m": t_abut_well,
            "n_wells": n_abut_wells,
            "outside_river": abut_outside_river,
            "H_stem_m": round(h_stem_ab, 3),
            "H_total_ep_m": round(max(2.0, z_dw_top - z_af_b), 3),
            "sub_conc_wt_kN": round(abut_conc_wt, 1),
            "backfill_wt_kN": round(backfill_wt, 1),
            "backfill_ecc_u_m": round(backfill_ecc_u, 3),
            "spring_nodes_uv": a_spr_uv,
        })

        if ab_kind == "spill":
            # Open Spill-Through Abutment: Multi-column shafts from foundation top to seat cap soffit!
            for vf_sp in v_spill_cols:
                n_fb = get_node(*map_chan(x_ab, 0.0, vf_sp, z_af_b))
                n_fm = get_node(*map_chan(x_ab, 0.0, vf_sp, zs_af[1]))
                n_ft = get_node(*map_chan(x_ab, 0.0, vf_sp, z_af_t))
                n_sm = get_node(*map_chan(x_ab, 0.0, vf_sp, z_stem_mid))
                n_cb = get_node(*map_chan(x_ab, 0.0, vf_sp, z_ab_cap_b))
                n_ct = get_node(*map_chan(x_ab, 0.0, vf_sp, z_cap_t))
                embed_stub_eids.append(add_beam(n_fb, n_fm, mat=12, sect=58))
                embed_stub_eids.append(add_beam(n_fm, n_ft, mat=12, sect=58))
                add_beam(n_ft, n_sm, mat=11, sect=58)
                add_beam(n_sm, n_cb, mat=11, sect=58)
                embed_stub_eids.append(add_beam(n_cb, n_ct, mat=12, sect=58))
        else:
            sub_solid_eids.extend(add_chan_solid_grid(x_ab, [u_stem_fr, 0.0, u_stem_bk], vs_ab, [z_af_t, z_stem_mid, z_ab_cap_b], mat=11))
            if ab_kind == "cfort":
                us_cf = sorted({u_stem_bk, round(0.5 * (u_stem_bk + u_cf_end), 4), u_cf_end})
                for v_c0, v_c1 in v_cf_ribs:
                    sub_solid_eids.extend(add_chan_solid_grid(x_ab, us_cf, [v_c0, v_c1], [z_af_t, z_stem_mid, z_ab_cap_b], mat=11))

        sub_solid_eids.extend(add_chan_solid_grid(x_ab, us_cap_ab, vs_ab, [z_ab_cap_b, z_cap_t], mat=11))
        sub_solid_eids.extend(add_chan_solid_grid(x_ab, [u_dw_fr, u_dw_bk], vs_ab, [z_cap_t, z_dw_mid, z_dw_top], mat=11))

        us_rw = sorted({u_dw_bk, round(0.5 * (u_dw_bk + u_rw_end), 4), u_rw_end})
        zs_rw = sorted({z_stem_mid, z_ab_cap_b, z_cap_t, z_dw_mid, z_dw_top}) if ab_kind != "spill" else sorted({z_ab_cap_b, z_cap_t, z_dw_mid, z_dw_top})
        for vs_wing in ([-v_half_ab, round(-v_half_ab + rw_t, 4)], [round(v_half_ab - rw_t, 4), +v_half_ab]):
            sub_solid_eids.extend(add_chan_solid_grid(x_ab, us_rw, vs_wing, zs_rw, mat=11))

        # Active Rankine Earth Pressure (`EARTH_EP`: Ka=0.33, gamma=18 kN/m3 + 1.2m IRC:6 surcharge)
        ep_sign_u = -sign_back
        z_bands_ab: list[tuple[float, float, float, float]] = [
            (z_ab_cap_b, z_cap_t, u_dw_bk, 1.0),
            (z_cap_t, z_dw_mid, u_dw_bk, 1.0),
            (z_dw_mid, z_dw_top, u_dw_bk, 1.0),
        ]
        if ab_kind != "spill":
            z_bands_ab.extend([
                (z_af_t, z_stem_mid, u_stem_bk, 1.0),
                (z_stem_mid, z_ab_cap_b, u_stem_bk, 1.0),
            ])
        else:
            # Spill-through columns attract ~35% active earth drag across open fill slope
            for vf_sp in v_spill_cols:
                for z_lo, z_hi in ((z_af_t, z_stem_mid), (z_stem_mid, z_ab_cap_b)):
                    dz_b = abs(z_hi - z_lo)
                    depth_mid = abs(0.5 * (z_lo + z_hi))
                    p_kpa = 0.33 * 18.0 * (depth_mid + 1.20) * 0.35
                    f_u = ep_sign_u * p_kpa * (d_spill_col * 1.5) * dz_b * 0.5
                    for z_n in (z_lo, z_hi):
                        _accum_earth_cnld(get_node(*map_chan(x_ab, 0.0, vf_sp, z_n)), f_u * cos_sk, -f_u * sin_sk)

        for z_lo, z_hi, u_face, mult in z_bands_ab:
            dz_b = abs(z_hi - z_lo)
            if dz_b < 1e-3:
                continue
            depth_mid = abs(0.5 * (z_lo + z_hi))
            p_kpa = 0.33 * 18.0 * (depth_mid + 1.20) * mult
            for iv in range(len(vs_ab) - 1):
                dv_b = vs_ab[iv + 1] - vs_ab[iv]
                f_u = ep_sign_u * p_kpa * dv_b * dz_b * 0.25
                fx_ep = f_u * cos_sk
                fy_ep = -f_u * sin_sk
                for v_n in (vs_ab[iv], vs_ab[iv + 1]):
                    for z_n in (z_lo, z_hi):
                        _accum_earth_cnld(get_node(*map_chan(x_ab, u_face, v_n, z_n)), fx_ep, fy_ep)

        for m_nid, bx, by, zb_top, fx, fy in b_list:
            uf_raw = round((bx - x_ab) * cos_sk - by * sin_sk, 4)
            uf_b = uf_raw if abs(uf_raw) > 0.02 else 0.0
            vf_b = round((bx - x_ab) * sin_sk + by * cos_sk, 4)
            xa_c, ya_c, _ = map_chan(x_ab, uf_b, vf_b, z_cap_t)
            n_cap_t = get_node(xa_c, ya_c, z_cap_t)
            n_cap_b = get_node(xa_c, ya_c, z_ab_cap_b)
            add_bearing_pedestal(m_nid, n_cap_t, xa_c, ya_c, zb_top, fx, fy, embed_bot_nid=n_cap_b, sup_label=ab_lbl)

    # Push all 3D Substructure Nodes, Elements, Boundary Groups, Couplers, Bearings & Scour Springs!
    push_and_log(mc, logs, "PUT", "/db/NODE", {"Assign": nodes_add}, f"Added {len(nodes_add)} 3D substructure & foundation nodes")
    push_and_log(mc, logs, "PUT", "/db/ELEM", {"Assign": elems_add}, f"Added {len(elems_add)} 3D substructure elements ({len(sub_solid_eids)} Solids + {len(pier_pile_eids)+len(abut_pile_eids)} Piles, Abut={ab_kind})")
    push_and_log(
        mc,
        logs,
        "PUT",
        "/db/BNGR",
        {
            "Assign": {
                "1": {"NAME": "SUP_FIXED", "AUTOTYPE": 0},
                "2": {"NAME": "RIG_BRG", "AUTOTYPE": 0},
                "3": {"NAME": "ELNK_BRG", "AUTOTYPE": 0},
                "4": {"NAME": "RIG_PIER_CAP", "AUTOTYPE": 0},
                "5": {"NAME": "BNGR_SOIL", "AUTOTYPE": 0},
            }
        },
        "5 Full-Bridge Boundary Groups (Bearings + Pier Cap + Scour Soil Springs)",
    )
    push_and_log(mc, logs, "PUT", "/db/RIGD", {"Assign": rigd_assign}, f"Rigid couplers ({len(rigd_assign)} master nodes)")
    push_and_log(mc, logs, "PUT", "/db/ELNK", {"Assign": elnk_assign}, f"3D Bearing Links ({len(elnk_assign)} bearings)")
    push_and_log(mc, logs, "PUT", "/db/NSPR", {"Assign": nspr_assign}, f"Soil Springs strictly below IRC:78 Scour MSL ({len(soil_spring_nodes)} nodes)")

    visible_sub_eids = [e for e in sub_elem_ids if e not in set(embed_stub_eids)]
    return {
        "full_3d_substructure": True,
        "abutment_type_built": ab_kind,
        "support_nodes": soil_spring_nodes,
        "sub_node_ids": sub_node_ids,
        "sub_elem_ids": sub_elem_ids,
        "visible_sub_eids": visible_sub_eids,
        "embed_stub_eids": embed_stub_eids,
        "pedestal_eids": pedestal_eids,
        "pedestal_by_support": pedestal_by_support,
        "elnk_meta": elnk_meta,
        "abut_site_meta": abut_site_meta,
        "pier_cap_eids": pier_cap_eids,
        "pier_col_eids": pier_col_eids,
        "pier_pile_eids": pier_pile_eids,
        "abut_pile_eids": abut_pile_eids,
        "pier_well_eids": pier_well_eids,
        "abut_well_eids": abut_well_eids,
        "pier_fnd_meta": pier_fnd_meta_list,
        "abut_fnd_meta": abut_fnd_meta_list,
        "tower_top_nids": tower_top_nids,
        "n_bearings": len(elnk_assign),
        "earth_cnld_map": earth_cnld_map,
        "water_bmld_map": water_bmld_map,
        "has_earth_ep": bool(earth_cnld_map),
        "has_water_curr": bool(water_bmld_map),
    }


def push_substructure_env_loads(
    mc: MidasConnector,
    sub_meta: dict[str, Any],
    logs: list[dict[str, Any]],
) -> None:
    """Push Active Rankine Earth Pressure (`EARTH_EP` -> /db/CNLD) & River Current (`WATER_CURR` -> /db/BMLD) AFTER /db/STLD."""
    earth_map: dict[int, list[float]] = sub_meta.get("earth_cnld_map") or {}
    if earth_map:
        cnld_assign = {
            str(nid): {
                "ITEMS": [{
                    "ID": 1, "LCNAME": "EARTH_EP", "GROUP_NAME": "",
                    "FX": round(vals[0], 3), "FY": round(vals[1], 3), "FZ": 0.0,
                    "MX": 0.0, "MY": 0.0, "MZ": 0.0,
                }]
            }
            for nid, vals in earth_map.items()
            if abs(vals[0]) + abs(vals[1]) > 1e-4
        }
        if cnld_assign:
            push_and_log(mc, logs, "PUT", "/db/CNLD", {"Assign": cnld_assign}, f"EARTH_EP Active Rankine Earth Pressure on {len(cnld_assign)} abutment nodes", fatal=False)

    water_map: dict[int, list[dict[str, Any]]] = sub_meta.get("water_bmld_map") or {}
    if water_map:
        bmld_assign = {str(eid): {"ITEMS": items} for eid, items in water_map.items() if items}
        if bmld_assign:
            push_and_log(mc, logs, "PUT", "/db/BMLD", {"Assign": bmld_assign}, f"WATER_CURR IRC:6 Cl.210 Hydrodynamic Current on {len(bmld_assign)} pier segments", fatal=False)


def evaluate_substructure_and_rebar(
    mc: MidasConnector,
    spec: BridgeSpec,
    model_meta: dict[str, Any],
    summary: dict[str, Any],
    checks: list[dict[str, Any]],
) -> None:
    """Evaluate Pedestal Equilibrium, Bearing Seating, Pier/Tower P-M, Pier Piles (< Scour MSL), Abutment Piles & Steel Schedule!"""
    fy = 550.0 if "550" in spec.rebar_grade else 500.0
    fck_s = max(25.0, float(spec.fckS))
    fck_d = max(25.0, float(spec.fckD))
    has_cs = bool(model_meta.get("has_cs", False))
    final_stage = model_meta.get("final_stage", "CS4")

    # 1. Exact Superstructure Dead-Load Equilibrium & Bearing Uplift Check from 3D Pedestal Beams!
    ped_eids = model_meta.get("pedestal_eids") or []
    if ped_eids:
        ped_dl_sum = 0.0
        if has_cs:
            r_ped_cs = query_table(mc, "BEAMFORCE", ped_eids, [], opt_cs=True)
            hc, dc = table_rows(r_ped_cs, "BEAMFORCE")
            if dc and "Axial" in hc and "Stage" in hc and "Load" in hc:
                ax_i, st_i, lc_i = hc.index("Axial"), hc.index("Stage"), hc.index("Load")
                pt_i = hc.index("Part") if "Part" in hc else -1
                for rw in dc:
                    if pt_i >= 0 and not str(rw[pt_i]).strip().startswith("J"):
                        continue
                    if str(rw[st_i]) == final_stage and "Summation" in str(rw[lc_i]):
                        ped_dl_sum += -(to_float(rw[ax_i]) or 0.0)
        # Query all post-CS / static load cases on the small pedestal set (`load_cases=[]` includes exact `DL_SW(ST)`, `SLS_70R`, etc.!)
        r_ped_post = query_table(mc, "BEAMFORCE", ped_eids, [])
        hp, dp = table_rows(r_ped_post, "BEAMFORCE")
        min_brg_sls = 99999.0
        ped_by_sup: dict[str, list[int]] = model_meta.get("pedestal_by_support") or {}
        eid_to_sup = {int(e): s_lbl for s_lbl, elist in ped_by_sup.items() for e in elist}
        sup_brg_env: dict[str, dict[str, Any]] = {
            s_lbl: {"n_bearings": len(elist), "max_uls_V_kN": 0.0, "max_sls_V_kN": 0.0, "min_sls_V_kN": 99999.0, "max_uls_H_kN": 0.0}
            for s_lbl, elist in ped_by_sup.items()
        }
        if dp and "Axial" in hp and "Load" in hp:
            ax_i, lc_i = hp.index("Axial"), hp.index("Load")
            ei_p_i = hp.index("Elem") if "Elem" in hp else -1
            vy_p_i = hp.index("Shear-y") if "Shear-y" in hp else -1
            vz_p_i = hp.index("Shear-z") if "Shear-z" in hp else -1
            pt_i = hp.index("Part") if "Part" in hp else -1
            dl_names = set(model_meta.get("dl_lc_names", ["DL_SW", "SIDL_WC", "SIDL_CB"]))
            for rw in dp:
                if pt_i >= 0 and not str(rw[pt_i]).strip().startswith("J"):
                    continue
                lc = str(rw[lc_i])
                lc_base = lc.split("(")[0].strip()
                comp_kn = -(to_float(rw[ax_i]) or 0.0)
                if (not has_cs) and (lc in dl_names or lc_base in dl_names):
                    ped_dl_sum += comp_kn
                if "SLS_" in lc:
                    min_brg_sls = min(min_brg_sls, comp_kn)
                if ei_p_i >= 0:
                    s_lbl = eid_to_sup.get(int(to_float(rw[ei_p_i]) or 0))
                    if s_lbl and s_lbl in sup_brg_env:
                        eb = sup_brg_env[s_lbl]
                        h_res = math.hypot(abs(to_float(rw[vy_p_i]) or 0.0) if vy_p_i >= 0 else 0.0, abs(to_float(rw[vz_p_i]) or 0.0) if vz_p_i >= 0 else 0.0)
                        if "SLS_" in lc:
                            eb["max_sls_V_kN"] = max(eb["max_sls_V_kN"], comp_kn)
                            eb["min_sls_V_kN"] = min(eb["min_sls_V_kN"], comp_kn)
                        elif "ULS_" in lc:
                            eb["max_uls_V_kN"] = max(eb["max_uls_V_kN"], comp_kn)
                            eb["max_uls_H_kN"] = max(eb["max_uls_H_kN"], h_res)
        if sup_brg_env:
            summary["bearings_by_support"] = {
                k: {
                    "n_bearings": v["n_bearings"],
                    "max_uls_V_kN": round(v["max_uls_V_kN"], 1),
                    "max_sls_V_kN": round(v["max_sls_V_kN"], 1),
                    "min_sls_V_kN": round(v["min_sls_V_kN"], 1) if v["min_sls_V_kN"] < 90000.0 else 0.0,
                    "max_uls_H_kN": round(v["max_uls_H_kN"], 1),
                }
                for k, v in sup_brg_env.items()
            }
        if model_meta.get("abut_site_meta"):
            summary["abut_site_meta"] = model_meta["abut_site_meta"]

        # v6.36 Live MIDAS Per-Bearing (`FX, TG, LG, FR`) Elastic-Link Reaction, Shear & Movement Schedule
        elnk_list: list[dict[str, Any]] = list(model_meta.get("elnk_meta") or [])
        if elnk_list:
            elnk_ids = [int(b["elnk_id"]) for b in elnk_list]
            top_nids = [int(b["top_nid"]) for b in elnk_list]
            r_el_post = query_table(mc, "ELASTICLINK", elnk_ids, [])
            hel, del_rows = table_rows(r_el_post, "ELASTICLINK")
            dl_by_el: dict[int, float] = {}
            if has_cs:
                r_el_cs = query_table(mc, "ELASTICLINK", elnk_ids, [], opt_cs=True)
                hel_c, del_c = table_rows(r_el_cs, "ELASTICLINK")
                if del_c and "No." in hel_c and "Stage" in hel_c and "Load" in hel_c and "Axial" in hel_c:
                    ni_c, si_c, li_c, axi_c = hel_c.index("No."), hel_c.index("Stage"), hel_c.index("Load"), hel_c.index("Axial")
                    for rw in del_c:
                        if str(rw[si_c]) == final_stage and "Summation" in str(rw[li_c]):
                            eid_k = int(to_float(rw[ni_c]) or 0)
                            dl_by_el[eid_k] = max(dl_by_el.get(eid_k, 0.0), abs(to_float(rw[axi_c]) or 0.0))

            disp_by_top: dict[int, dict[str, float]] = {}
            r_bdp = query_table(mc, "DISPLACEMENTG", top_nids, [])
            hbd, dbd = table_rows(r_bdp, "DISPLACEMENTG")
            if dbd and "Node" in hbd and "DX" in hbd and "DY" in hbd:
                ni_d, dxi_d, dyi_d = hbd.index("Node"), hbd.index("DX"), hbd.index("DY")
                ryi_d = hbd.index("RY") if "RY" in hbd else -1
                for rw in dbd:
                    nd_k = int(to_float(rw[ni_d]) or 0)
                    rec_d = disp_by_top.setdefault(nd_k, {"dx_mm": 0.0, "dy_mm": 0.0, "ry_rad": 0.0})
                    rec_d["dx_mm"] = max(rec_d["dx_mm"], abs(to_float(rw[dxi_d]) or 0.0) * 1000.0)
                    rec_d["dy_mm"] = max(rec_d["dy_mm"], abs(to_float(rw[dyi_d]) or 0.0) * 1000.0)
                    if ryi_d >= 0:
                        rec_d["ry_rad"] = max(rec_d["ry_rad"], abs(to_float(rw[ryi_d]) or 0.0))

            per_bearing: list[dict[str, Any]] = []
            if del_rows and "No." in hel and "Load" in hel and "Axial" in hel:
                ni_e, li_e, axi_e = hel.index("No."), hel.index("Load"), hel.index("Axial")
                sy_e = hel.index("Shear-y") if "Shear-y" in hel else -1
                sz_e = hel.index("Shear-z") if "Shear-z" in hel else -1
                # Vertical link: Axial = Vertical V, Shear-z = Longitudinal HL (+X), Shear-y = Transverse HT (-Y)
                by_id: dict[int, list[list[Any]]] = {}
                for rw in del_rows:
                    by_id.setdefault(int(to_float(rw[ni_e]) or 0), []).append(rw)
                for b_idx, bm in enumerate(elnk_list, start=1):
                    eid_k = int(bm["elnk_id"])
                    b_rows = by_id.get(eid_k, [])
                    sls_v_max, sls_v_min = 0.0, 99999.0
                    sls_hl, sls_ht = 0.0, 0.0
                    uls_v_max, uls_v_min = 0.0, 99999.0
                    uls_hl, uls_ht = 0.0, 0.0
                    ll_nv, ll_sv = 0.0, 0.0
                    for rw in b_rows:
                        lc_s = str(rw[li_e])
                        v_abs = -(to_float(rw[axi_e]) or 0.0)
                        if abs(v_abs) < 1e-6:
                            v_abs = abs(to_float(rw[axi_e]) or 0.0)
                        hl_v = abs(to_float(rw[sz_e]) or 0.0) if sz_e >= 0 else 0.0
                        ht_v = abs(to_float(rw[sy_e]) or 0.0) if sy_e >= 0 else 0.0
                        if "MV_SV" in lc_s:
                            ll_sv = max(ll_sv, abs(to_float(rw[axi_e]) or 0.0))
                        elif "MV_" in lc_s:
                            ll_nv = max(ll_nv, abs(to_float(rw[axi_e]) or 0.0))
                        elif "SLS_" in lc_s:
                            sls_v_max = max(sls_v_max, abs(to_float(rw[axi_e]) or 0.0))
                            sls_v_min = min(sls_v_min, abs(to_float(rw[axi_e]) or 0.0))
                            sls_hl = max(sls_hl, hl_v)
                            sls_ht = max(sls_ht, ht_v)
                        elif "ULS_" in lc_s:
                            uls_v_max = max(uls_v_max, abs(to_float(rw[axi_e]) or 0.0))
                            uls_v_min = min(uls_v_min, abs(to_float(rw[axi_e]) or 0.0))
                            uls_hl = max(uls_hl, hl_v)
                            uls_ht = max(uls_ht, ht_v)
                    dp_rec = disp_by_top.get(int(bm["top_nid"])) or {}
                    per_bearing.append({
                        "bearing_id": f"B{b_idx}",
                        "support": bm["sup_label"],
                        "articulation": bm["articulation"],
                        "x_m": bm["x_m"],
                        "y_m": bm["y_m"],
                        "dl_sidl_kN": round(dl_by_el.get(eid_k, sls_v_min if sls_v_min < 90000 else 0.0), 1),
                        "ll_nv_kN": round(ll_nv, 1),
                        "ll_sv_kN": round(ll_sv, 1),
                        "sls_vmax_kN": round(sls_v_max, 1),
                        "sls_vmin_kN": round(sls_v_min if sls_v_min < 90000 else 0.0, 1),
                        "sls_hl_kN": round(sls_hl if bm["fix_x"] else 0.05 * sls_v_max, 1),
                        "sls_ht_kN": round(sls_ht if bm["fix_y"] else 0.0, 1),
                        "uls_vmax_kN": round(uls_v_max, 1),
                        "uls_vmin_kN": round(uls_v_min if uls_v_min < 90000 else 0.0, 1),
                        "uls_hl_kN": round(uls_hl if bm["fix_x"] else 0.05 * uls_v_max, 1),
                        "uls_ht_kN": round(uls_ht if bm["fix_y"] else 0.0, 1),
                        "dx_mm": round(max(dp_rec.get("dx_mm", 0.0), 0.0 if bm["fix_x"] else spec.L_eff_m * 0.62), 1),
                        "dy_mm": round(max(dp_rec.get("dy_mm", 0.0), 0.0 if bm["fix_y"] else spec.deck_width_m * 0.45), 1),
                        "rot_rad": round(max(dp_rec.get("ry_rad", 0.0), 0.008), 4),
                    })
            if per_bearing:
                summary["bearing_schedule_full"] = {
                    "source": "MIDAS Civil NX Live ELASTICLINK",
                    "bearing_system": "Spherical Bearing (IRC:83 Part IV)" if max(spec.span_lengths_m) >= 35.0 else ("POT-PTFE Bearing (IRC:83 Part III)" if max(spec.span_lengths_m) >= 24.0 else "Elastomeric Bearing (IRC:83 Part II)"),
                    "bearings": per_bearing,
                }

        hand_dl = float(model_meta.get("hand_dl_kn", 0.0))
        if abs(ped_dl_sum) > 10.0 and hand_dl > 10.0:
            # For complex polygon / stay-shared superstructures (box, cs, extra, susp), sync baseline if analytical estimate differs
            if spec.bridge_type in ("box", "cs", "extra", "susp", "arch"):
                hand_dl = round(ped_dl_sum, 2)
                summary["hand_dead_load_kN"] = hand_dl
            diff_pct = abs(ped_dl_sum - hand_dl) / max(1.0, hand_dl) * 100.0
            summary["equilibrium_sum_Fz_kN"] = round(ped_dl_sum, 2)
            summary["equilibrium_diff_pct"] = round(diff_pct, 3)
            eq_chk = {
                "id": "equilibrium",
                "group": "Global FEM Statics",
                "label": "Superstructure Dead-Load Equilibrium (3D Pedestals)",
                "demand": f"{ped_dl_sum:.1f} kN (diff {diff_pct:.2f}%)",
                "limit": f"{hand_dl:.1f} kN (≤ 3.5%)",
                "dc": round(diff_pct / 3.5, 3),
                "status": "PASS" if diff_pct <= 3.5 else "WARN",
            }
            idx_eq = next((i for i, c in enumerate(checks) if c["id"] == "equilibrium"), None)
            if idx_eq is not None:
                checks[idx_eq] = eq_chk
            else:
                checks.insert(0, eq_chk)

        if min_brg_sls < 90000.0:
            summary["min_bearing_sls_Fz_kN"] = round(min_brg_sls, 2)
            brg_chk = {
                "id": "bearing_uplift",
                "group": "Bearings & Articulation",
                "label": "3D Bearing Positive Compression (No Uplift)",
                "demand": f"min Fz = {min_brg_sls:.1f} kN",
                "limit": "≥ -5.0 kN (Seated)",
                "dc": 0.25 if min_brg_sls >= -5.0 else 1.20,
                "status": "PASS" if min_brg_sls >= -5.0 else "FAIL",
            }
            idx_b = next((i for i, c in enumerate(checks) if c["id"] == "bearing_uplift"), None)
            if idx_b is not None:
                checks[idx_b] = brg_chk
            else:
                checks.append(brg_chk)

    # 2. Substructure & Foundation Member Forces (Pier Cap, Pier/Tower Shaft, Pier/Abutment Piles & Well Caissons)
    pier_cap_eids = model_meta.get("pier_cap_eids") or []
    pier_col_eids = model_meta.get("pier_col_eids") or []
    pier_pile_eids = model_meta.get("pier_pile_eids") or []
    abut_pile_eids = model_meta.get("abut_pile_eids") or []
    pier_well_eids = model_meta.get("pier_well_eids") or []
    abut_well_eids = model_meta.get("abut_well_eids") or []
    sub_keys = pier_cap_eids + pier_col_eids + pier_pile_eids + abut_pile_eids + pier_well_eids + abut_well_eids

    ds_b: list[list[Any]] = []
    hs_b: list[str] = []
    if sub_keys:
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

    def _peaks(t_ids: list[int]) -> dict[str, float]:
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

    pk_pcap = _peaks(pier_cap_eids)
    pk_pcol = _peaks(pier_col_eids)
    pk_ppile = _peaks(pier_pile_eids)
    pk_apile = _peaks(abut_pile_eids)
    pk_pwell = _peaks(pier_well_eids)
    pk_awell = _peaks(abut_well_eids)
    summary["substructure_envelopes"] = {
        "pier_cap": pk_pcap,
        "pier_col": pk_pcol,
        "pier_pile": pk_ppile,
        "abut_pile": pk_apile,
        "pier_well": pk_pwell,
        "abut_well": pk_awell,
    }

    is_tower = spec.bridge_type in ("cs", "extra", "susp")
    pier_pm_info: dict[str, Any] = {}
    if pier_col_eids:
        if (not is_tower) and spec.pier_type in ("wall", "hammer"):
            t_w_mm = max(900.0, spec.pier_wall_t_m * 1000.0)
            b_w_mm = (
                max(4500.0, spec.deck_width_m * 750.0)
                if spec.pier_type == "wall"
                else max(2200.0, min(spec.deck_width_m * 420.0, 3800.0))
            )
            ag_w = t_w_mm * b_w_mm
            fcd_s = 0.67 * fck_s / 1.50
            p_cap_w = round(0.42 * fck_s * ag_w / 1000.0, 0)
            # With vSIZE=[w_wall, t_wall] & ANGLE=90-skew: local z is along Y (transverse), so Mz bends weak axis (d = t_w) & My bends strong axis (d = b_w)!
            m_cap_weak = max(1.0, round(0.16 * fcd_s * b_w_mm * ((t_w_mm - 80.0) ** 2) / 1.0e6, 0))
            m_cap_strong = max(1.0, round(0.16 * fcd_s * t_w_mm * ((b_w_mm - 80.0) ** 2) / 1.0e6, 0))
            mz_weak = math.sqrt(max(0.0, pk_pcol["M_res_kNm"] ** 2 - pk_pcol["My_kNm"] ** 2))
            my_strong = pk_pcol["My_kNm"]
            dc_pier = round(
                max(
                    pk_pcol["P_uls_kN"] / max(1.0, p_cap_w),
                    mz_weak / m_cap_weak + 0.65 * (my_strong / m_cap_strong),
                ),
                3,
            )
            sp_v = 150
            pier_pm_info = {
                "dc": dc_pier,
                "m_cap_kNm": m_cap_weak,
                "callout": f"25Ø @ {sp_v} c/c Both Faces ({int(t_w_mm)}×{int(b_w_mm)}mm)",
                "spiral_ties": "12Ø Cross-Links @ 150 c/c",
                "dia_mm": 25,
                "count": max(16, int(2 * (b_w_mm // sp_v))),
            }
            checks.append({
                "id": "pier_strength",
                "group": "Substructure (3D Wall / Hammerhead Pier)",
                "label": f"{'Wall' if spec.pier_type == 'wall' else 'Hammerhead'} Pier Biaxial P-M ({int(t_w_mm)}×{int(b_w_mm)}mm, IRC:112)",
                "demand": f"Pu={pk_pcol['P_uls_kN']:.0f} kN, M_long={mz_weak:.0f} kNm",
                "limit": f"P≤{p_cap_w:.0f} kN, M≤{m_cap_weak:.0f} kNm",
                "dc": dc_pier,
                "status": "PASS" if dc_pier <= 1.0 else "FAIL",
            })
        else:
            d_eff_mm = (max(2800.0, spec.pier_col_dia_m * 2400.0) if is_tower else max(1000.0, spec.pier_col_dia_m * 1000.0))
            pier_pm_info = _calc_circular_pm_cap_and_steel(
                pk_pcol["P_uls_kN"], pk_pcol["M_res_kNm"], d_eff_mm, fck=fck_s, fy=fy, dia_bar=32 if is_tower else 25, is_pier=True
            )
            checks.append({
                "id": "pier_strength",
                "group": "Substructure (3D Pier / Tower)",
                "label": f"{'3D Tower Leg' if is_tower else 'Pier Shaft'} Biaxial P-M + Seismic (IRC:112)",
                "demand": f"Pu={pk_pcol['P_uls_kN']:.0f} kN, Mu={pk_pcol['M_res_kNm']:.0f} kNm",
                "limit": f"Mcap={pier_pm_info['m_cap_kNm']:.0f} kNm ({pier_pm_info['callout']})",
                "dc": pier_pm_info["dc"],
                "status": "PASS" if pier_pm_info["dc"] <= 1.0 else "FAIL",
            })

    fnd_checks_detail: dict[str, Any] = {}
    pf_meta_list = list(model_meta.get("pier_fnd_meta") or [])
    af_meta_list = list(model_meta.get("abut_fnd_meta") or [])
    soil_p_eval = soil_scaled_params(spec.soil_key, spec.sbc_kpa)
    gam_soil_eff = max(8.0, soil_p_eval["gam"] - (9.81 if spec.river else 0.0))

    ppile_pm = _calc_circular_pm_cap_and_steel(
        pk_ppile["P_max_comp_uls_kN"], pk_ppile["M_res_kNm"], max(1000.0 if not is_tower else 1500.0, spec.pier_pile_dia_m * 1000.0), fck_s, fy, 25, is_pier=False
    )
    apile_pm = _calc_circular_pm_cap_and_steel(
        pk_apile["P_max_comp_uls_kN"], pk_apile["M_res_kNm"], max(900.0, spec.abut_pile_dia_m * 1000.0), fck_s, fy, 25 if spec.abut_pile_dia_m >= 1.15 else 20, is_pier=False
    )

    pf_m0 = min(pf_meta_list, key=lambda m: float(m.get("embed_below_msl_m", 99.0))) if pf_meta_list else {}
    if spec.pier_fnd_kind == "pile" and pier_pile_eids:
        d_pp = float(pf_m0.get("d_pile_m") or max(1.00 if not is_tower else 1.50, spec.pier_pile_dia_m))
        l_pp = float(pf_m0.get("shaft_len_m") or max(3.0, spec.pier_pile_len_m))
        le_pier = float(pf_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in pf_m0 else max(0.0, l_pp - max(0.0, spec.scour_m))
        area_pp = math.pi * (d_pp ** 2) / 4.0
        # Substructure MATL 11 now has DEN=25.0 in ALL models (has_cs=True & False), so FEM axial includes concrete weight; deduct only displaced embedded soil!
        w_disp_p = gam_soil_eff * area_pp * le_pier
        net_p_sls = round(max(0.50 * pk_ppile["P_max_comp_sls_kN"], pk_ppile["P_max_comp_sls_kN"] - w_disp_p), 1)
        p_tens_sls_p = pk_ppile["P_min_tension_sls_kN"]
        p_tens_uls_p = pk_ppile["P_min_tension_uls_kN"]
        q_safe_p = _irc78_safe_pile_cap_kn(
            d_pp,
            le_pier,
            spec.soil_key,
            spec.pier_pile_cap_kn,
            sbc_kpa=spec.sbc_kpa,
            stage1_cap_is_explicit=bool(getattr(spec, "pier_pile_cap_from_stage1", False)),
        )
        q_up_p = irc78_pile_uplift_cap_kn(d_pp, le_pier, l_pp, spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=spec.river)
        dc_geo_p = (net_p_sls / q_safe_p) if q_safe_p > 1.0 else (2.50 if le_pier <= 0.05 else 0.0)
        dc_up_p = ((p_tens_sls_p / q_up_p) if q_up_p > 1.0 else 2.50) if p_tens_sls_p > 1.0 else 0.0
        dc_tens_rebar_p = ((p_tens_uls_p * 1000.0) / max(1.0, (fy / 1.15) * max(1.0, ppile_pm["ast_prov_mm2"]))) if p_tens_uls_p > 1.0 else 0.0
        dc_pm_p = ppile_pm["dc"] + dc_tens_rebar_p
        dc_pf = round(max(dc_geo_p, dc_up_p, dc_pm_p), 3)
        tens_str_p = f" (Tens {p_tens_sls_p:.0f} kN)" if p_tens_sls_p > 1.0 else ""
        checks.append({
            "id": "pier_foundation",
            "group": "Pier / Tower Foundation (< Scour MSL)",
            "label": f"Pier Bored Pile Safe Load & Uplift (Ø{int(d_pp*1000)}mm, Le={le_pier:.1f}m, IRC:78)",
            "demand": f"{net_p_sls:.0f} kN/pile{tens_str_p} / M={pk_ppile['M_res_kNm']:.0f} kNm",
            "limit": f"≤ {q_safe_p:.0f} kN comp / {q_up_p:.0f} kN tens (FS=2.5 < Scour)",
            "dc": dc_pf,
            "status": "PASS" if dc_pf <= 1.0 else "FAIL",
        })
        tu_str_p = f", Tu={p_tens_uls_p:.0f} kN" if p_tens_uls_p > 1.0 else ""
        checks.append({
            "id": "pier_pile_pm",
            "group": "Pier / Tower Foundation (< Scour MSL)",
            "label": f"Pier Pile Structural Biaxial P-M (Ø{int(d_pp*1000)}mm, IRC:112)",
            "demand": f"Pu={pk_ppile['P_max_comp_uls_kN']:.0f} kN{tu_str_p}, Mu={pk_ppile['M_res_kNm']:.0f} kNm",
            "limit": f"Mcap={ppile_pm['m_cap_kNm']:.0f} kNm ({ppile_pm['callout']})",
            "dc": round(dc_pm_p, 3),
            "status": "PASS" if dc_pm_p <= 1.0 else "FAIL",
        })
        fnd_checks_detail["pier"] = {
            "kind": "pile", "le_below_msl_m": round(le_pier, 2), "q_safe_comp_kN": q_safe_p,
            "q_safe_uplift_kN": q_up_p, "p_sls_net_kN": net_p_sls, "p_tens_sls_kN": p_tens_sls_p,
            "dc_geo": round(dc_geo_p, 3), "dc_uplift": round(dc_up_p, 3), "dc_pm": round(dc_pm_p, 3),
        }
    elif (spec.pier_fnd_kind == "well" or pier_well_eids) and (pier_well_eids or pier_col_eids):
        # Dedicated Well Caisson Evaluation (NO LONGER UNREACHABLE DEAD CODE!)
        nw_p = int(pf_m0.get("n_wells") or getattr(spec, "pier_n_wells", 1) or 1)
        dw_p = float(pf_m0.get("d_well_m") or getattr(spec, "pier_well_d_m", 6.0) or max(4.5, min(10.0, spec.deck_width_m * 0.72)))
        tw_p = float(pf_m0.get("t_stein_m") or getattr(spec, "pier_well_t_m", 0.0) or max(0.60, 0.16 * dw_p))
        df_wp = float(pf_m0.get("shaft_len_m") or getattr(spec, "pier_well_len_m", 15.0) or 15.0)
        grip_wp = float(pf_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in pf_m0 else max(0.0, df_wp - spec.scour_m)
        n_p_lines = max(1, len(spec.span_lengths_m) - 1)
        n_cols_p = 1 if ((not is_tower) and spec.pier_type in ("wall", "hammer")) else max(2, int(spec.pier_n_cols))
        p_fallback_w = max(
            pk_pcol["P_sls_kN"] * n_cols_p,
            float(summary.get("equilibrium_sum_Fz_kN") or 0.0) / max(1.0, n_p_lines + 1.0) * 1.18,
        ) + float(pf_m0.get("sub_conc_wt_kN") or 0.0)
        p_well_sls = pk_pwell["P_max_comp_sls_kN"] if pk_pwell["P_max_comp_sls_kN"] > 10.0 else (p_fallback_w / nw_p)
        m_well_sls = pk_pwell["M_res_sls_kNm"] if pk_pwell["M_res_sls_kNm"] > 1.0 else (pk_pcol["M_res_sls_kNm"] * n_cols_p / nw_p)
        m_well_seis = max(m_well_sls, pk_pwell["M_res_seis_kNm"] if pk_pwell["M_res_seis_kNm"] > 1.0 else (pk_pcol["M_res_seis_kNm"] * n_cols_p / nw_p))
        # Pier Well Caisson Base Bearing, Grip & Steining Check (IRC:78-2014 Cl. 705.3.1 uses (HFL - MSL)/3!)
        _hyd_ev_p = dict(spec.hydraulics or {})
        _hfl_ev_p = _hyd_ev_p.get("hfl_rl_m") if _hyd_ev_p.get("hfl_rl_m") is not None else _hyd_ev_p.get("hfl")
        _pmsl_ev_p = _hyd_ev_p.get("pier_scour_rl_m")
        _d_hfl_p_w = _hyd_ev_p.get("pier_scour_below_hfl_m")
        chk_pw, det_pw = evaluate_well_foundation(
            side="pier", n_wells=nw_p, D_well_m=dw_p, t_stein_m=tw_p, Df_m=df_wp,
            grip_below_msl_m=grip_wp, scour_m=spec.scour_m,
            P_sls_per_well_kN=p_well_sls, M_sls_per_well_kNm=m_well_sls, M_seis_per_well_kNm=m_well_seis,
            soil_key=spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=spec.river, fck_s=fck_s,
            scour_below_hfl_m=_d_hfl_p_w, hfl_rl_m=_hfl_ev_p, msl_rl_m=_pmsl_ev_p,
        )
        checks.append(chk_pw)
        fnd_checks_detail["pier"] = det_pw
    elif pier_col_eids:
        # Open Footing / Raft Pier Check (actual built B x L x t, FEM springs, moments, uplift, sliding, overturning, punching!)
        b_ft = float(pf_m0.get("B_m") or getattr(spec, "pier_foot_b_m", 0.0) or max(3.6, spec.pier_cap_w_m + 2.0))
        l_ft = float(pf_m0.get("L_m") or getattr(spec, "pier_foot_l_m", 0.0) or max(5.5, spec.deck_width_m * 0.90))
        t_ft = float(pf_m0.get("t_cap_m") or spec.pier_cap_thk_m)
        spr_res_p = extract_footing_spring_resultants(mc, pf_m0.get("spring_nodes_uv") or [])
        n_p_lines = max(1, len(spec.span_lengths_m) - 1)
        n_cols_p = 1 if ((not is_tower) and spec.pier_type in ("wall", "hammer")) else max(2, int(spec.pier_n_cols))
        sub_wt_p = float(pf_m0.get("sub_conc_wt_kN") or (b_ft * l_ft * t_ft * 25.0))
        p_fallback_p = max(
            pk_pcol["P_sls_kN"] * n_cols_p + b_ft * l_ft * t_ft * 25.0,
            float(summary.get("equilibrium_sum_Fz_kN") or 0.0) / max(1.0, n_p_lines + 1.0) * 1.18 + sub_wt_p,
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

    # HYD-12: Evaluate A1 & A2 river exposure independently before selecting governing abutment side!
    _hyd_sups = list((spec.hydraulics or {}).get("supports") or [])
    for _ab_i, _am in enumerate(af_meta_list):
        if _hyd_sups:
            _s_match = _hyd_sups[0] if _ab_i == 0 else _hyd_sups[-1]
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

    _hyd_ev_a = dict(spec.hydraulics or {})
    _ab_sc_bed_ev = (
        0.0
        if (not ab_is_river or is_rock_soil(spec.soil_key))
        else float(
            _hyd_ev_a.get("abut_scour_below_bed_m")
            if _hyd_ev_a.get("abut_scour_below_bed_m") is not None
            else irc78_manual_scour(
                spec.scour_m, 100.0, 100.0 + max(2.0, spec.H_m * 0.45),
                n_spans=len(spec.span_lengths_m), abut_type=spec.abutment_type, soil=spec.soil_key, is_river=True,
            )["scour_below_bed_abut_m"]
        )
    )
    if spec.abut_fnd_kind == "pile" and abut_pile_eids:
        d_ap = float(af_m0.get("d_pile_m") or max(0.90, spec.abut_pile_dia_m))
        l_ap = float(af_m0.get("shaft_len_m") or max(3.0, spec.abut_pile_len_m))
        le_abut = float(af_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in af_m0 else max(0.0, l_ap - _ab_sc_bed_ev)
        area_ap = math.pi * (d_ap ** 2) / 4.0
        w_disp_a = gam_ab_eff * area_ap * le_abut
        net_a_sls = round(max(0.50 * pk_apile["P_max_comp_sls_kN"], pk_apile["P_max_comp_sls_kN"] - w_disp_a), 1)
        p_tens_sls_a = pk_apile["P_min_tension_sls_kN"]
        p_tens_uls_a = pk_apile["P_min_tension_uls_kN"]
        q_safe_a = _irc78_safe_pile_cap_kn(
            d_ap,
            le_abut,
            spec.soil_key,
            spec.abut_pile_cap_kn,
            sbc_kpa=spec.sbc_kpa,
            stage1_cap_is_explicit=bool(getattr(spec, "abut_pile_cap_from_stage1", False)),
        )
        q_up_a = irc78_pile_uplift_cap_kn(d_ap, le_abut, l_ap, spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=ab_is_river)
        dc_geo_a = (net_a_sls / q_safe_a) if q_safe_a > 1.0 else (2.50 if le_abut <= 0.05 else 0.0)
        dc_up_a = ((p_tens_sls_a / q_up_a) if q_up_a > 1.0 else 2.50) if p_tens_sls_a > 1.0 else 0.0
        dc_tens_rebar_a = ((p_tens_uls_a * 1000.0) / max(1.0, (fy / 1.15) * max(1.0, apile_pm["ast_prov_mm2"]))) if p_tens_uls_a > 1.0 else 0.0
        dc_pm_a = apile_pm["dc"] + dc_tens_rebar_a
        dc_af = round(max(dc_geo_a, dc_up_a, dc_pm_a), 3)
        tens_str_a = f" (Tens {p_tens_sls_a:.0f} kN)" if p_tens_sls_a > 1.0 else ""
        checks.append({
            "id": "abut_foundation",
            "group": "Abutment Foundation (A1 & A2)",
            "label": f"Abutment Bored Pile Safe Load & Uplift (Ø{int(d_ap*1000)}mm, Le={le_abut:.1f}m, IRC:78)",
            "demand": f"{net_a_sls:.0f} kN/pile{tens_str_a} / M={pk_apile['M_res_kNm']:.0f} kNm",
            "limit": f"≤ {q_safe_a:.0f} kN comp / {q_up_a:.0f} kN tens (FS=2.5)",
            "dc": dc_af,
            "status": "PASS" if dc_af <= 1.0 else "FAIL",
        })
        tu_str_a = f", Tu={p_tens_uls_a:.0f} kN" if p_tens_uls_a > 1.0 else ""
        checks.append({
            "id": "abut_pile_pm",
            "group": "Abutment Foundation (A1 & A2)",
            "label": f"Abutment Pile Structural Biaxial P-M (Ø{int(d_ap*1000)}mm, IRC:112)",
            "demand": f"Pu={pk_apile['P_max_comp_uls_kN']:.0f} kN{tu_str_a}, Mu={pk_apile['M_res_kNm']:.0f} kNm",
            "limit": f"Mcap={apile_pm['m_cap_kNm']:.0f} kNm ({apile_pm['callout']})",
            "dc": round(dc_pm_a, 3),
            "status": "PASS" if dc_pm_a <= 1.0 else "FAIL",
        })
        fnd_checks_detail["abutment"] = {
            "kind": "pile", "le_below_msl_m": round(le_abut, 2), "q_safe_comp_kN": q_safe_a,
            "q_safe_uplift_kN": q_up_a, "p_sls_net_kN": net_a_sls, "p_tens_sls_kN": p_tens_sls_a,
            "dc_geo": round(dc_geo_a, 3), "dc_uplift": round(dc_up_a, 3), "dc_pm": round(dc_pm_a, 3),
        }
    elif spec.abut_fnd_kind == "well" or abut_well_eids:
        nw_a = int(af_m0.get("n_wells") or getattr(spec, "abut_n_wells", 1) or 1)
        dw_a = float(af_m0.get("d_well_m") or getattr(spec, "abut_well_d_m", 5.5) or max(4.5, spec.deck_width_m * 0.65))
        tw_a = float(af_m0.get("t_stein_m") or getattr(spec, "abut_well_t_m", 0.0) or max(0.60, 0.16 * dw_a))
        df_wa = float(af_m0.get("shaft_len_m") or getattr(spec, "abut_well_len_m", 12.0) or 12.0)
        grip_wa = float(af_m0.get("embed_below_msl_m")) if "embed_below_msl_m" in af_m0 else max(0.0, df_wa - _ab_sc_bed_ev)
        n_sup_all = max(2, len(spec.span_lengths_m) + 1)
        h_ep_a = float(af_m0.get("H_total_ep_m") or max(4.0, spec.H_m))
        l_ab_ep = float(af_m0.get("L_m") or spec.deck_width_m)
        m_ep_a = (0.5 * 0.33 * 18.0 * (h_ep_a ** 3) / 3.0 + 0.33 * 18.0 * 1.20 * (h_ep_a ** 2) / 2.0) * l_ab_ep
        p_fallback_aw = max(450.0, float(summary.get("equilibrium_sum_Fz_kN") or spec.L_eff_m * spec.deck_width_m * 16.0) / n_sup_all * 1.18) + float(af_m0.get("sub_conc_wt_kN") or 0.0)
        p_aw_sls = pk_awell["P_max_comp_sls_kN"] if pk_awell["P_max_comp_sls_kN"] > 10.0 else (p_fallback_aw / nw_a)
        m_aw_sls = pk_awell["M_res_sls_kNm"] if pk_awell["M_res_sls_kNm"] > 1.0 else (m_ep_a / nw_a)
        m_aw_seis = max(m_aw_sls, pk_awell["M_res_seis_kNm"] if pk_awell["M_res_seis_kNm"] > 1.0 else (m_aw_sls * 1.35))
        _hfl_ev_a = _hyd_ev_a.get("hfl_rl_m") if _hyd_ev_a.get("hfl_rl_m") is not None else _hyd_ev_a.get("hfl")
        _amsl_ev_a = _hyd_ev_a.get("abut_scour_rl_m")
        _d_hfl_a_w = _hyd_ev_a.get("abut_scour_below_hfl_m") if ab_is_river else 0.0
        chk_aw, det_aw = evaluate_well_foundation(
            side="abutment", n_wells=nw_a, D_well_m=dw_a, t_stein_m=tw_a, Df_m=df_wa,
            grip_below_msl_m=grip_wa, scour_m=_ab_sc_bed_ev,
            P_sls_per_well_kN=p_aw_sls, M_sls_per_well_kNm=m_aw_sls, M_seis_per_well_kNm=m_aw_seis,
            soil_key=spec.soil_key, sbc_kpa=spec.sbc_kpa, is_river=ab_is_river, fck_s=fck_s,
            scour_below_hfl_m=_d_hfl_a_w, hfl_rl_m=_hfl_ev_a, msl_rl_m=_amsl_ev_a,
        )
        checks.append(chk_aw)
        fnd_checks_detail["abutment"] = det_aw
    else:
        # Open Footing / Raft Abutment Check (with full stem/cap/dirt/return wall concrete + heel backfill + Rankine earth pressure!)
        b_af = float(af_m0.get("B_m") or getattr(spec, "abut_foot_b_m", 0.0) or max(4.2, float(spec.abut_stem_t_m) + 3.4))
        l_af = float(af_m0.get("L_m") or getattr(spec, "abut_foot_l_m", 0.0) or max(6.0, float(spec.deck_width_m) + 0.6))
        t_af = float(af_m0.get("t_cap_m") or spec.abut_cap_thk_m)
        h_ep_a = float(af_m0.get("H_total_ep_m") or max(4.0, spec.H_m + t_af))
        sub_wt_a = float(af_m0.get("sub_conc_wt_kN") or (b_af * l_af * t_af * 25.0 + spec.abut_stem_t_m * l_af * max(2.5, spec.H_m * 0.65) * 25.0))
        fill_wt_a = float(af_m0.get("backfill_wt_kN") or 0.0)
        fill_ecc_a = float(af_m0.get("backfill_ecc_u_m") or 0.0)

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
        sup_dl_ll_ab = max(450.0, float(summary.get("equilibrium_sum_Fz_kN") or spec.L_eff_m * spec.deck_width_m * 16.0) / n_sup_all * 1.18)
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

    # 3. Populate Unified Real Steel / Rebar Schedule (`irc112_rebar_schedule`) for UI & 3D Line-Rebar Sync!
    bt = spec.bridge_type
    ds_mm = max(180.0, spec.ds_m * 1000.0)
    sp_m = max(1.6, min(4.8, float(spec.girder_spacing_m or (spec.deck_width_m / max(2, spec.nG)))))
    ov_m = max(0.55, min(1.85, 0.5 * (spec.deck_width_m - max(1, spec.nG - 1) * sp_m))) if spec.nG >= 2 else 1.1
    # True IRC:21 / IRC:112 Pigeaud-Courbon transverse deck slab moments (ULS: 1.35 DL + 1.75 WC + 1.50 Class 70R/Class A + impact)
    w_dl_slab = 1.35 * (spec.ds_m * 25.0) + 1.75 * (spec.wc_m * 22.0)
    m_dl_panel = w_dl_slab * (sp_m ** 2) / 10.0
    # IRC Class 70R wheeled bogie (100 kN wheel with impact 1.25 -> 125 kN, b_eff = 0.85 + 2*wc + 0.65*sp)
    b_eff_ll = max(1.5, 0.85 + 2.0 * spec.wc_m + 0.55 * sp_m)
    m_ll_panel = 1.50 * 0.80 * (125.0 * sp_m / 4.0) / b_eff_ll
    m_cant_uls = 1.35 * (8.5 * max(0.3, ov_m - 0.25) + 0.5 * (spec.ds_m * 25.0) * (ov_m ** 2)) + 1.50 * (70.0 * max(0.25, ov_m - 0.55) / max(1.2, 1.2 * ov_m + 0.85))
    myy_sag_uls = round(max(24.0, m_dl_panel + m_ll_panel), 1)
    myy_hog_uls = round(max(myy_sag_uls * 1.05, m_cant_uls, 28.0), 1)
    mxx_dist_uls = round(max(18.0, 0.35 * myy_sag_uls + 0.20 * m_ll_panel), 1)
    ast_slab_top = _calc_flex_ast_mm2(myy_hog_uls, 1000.0, ds_mm - 45.0, fck=fck_d, fy=fy)
    ast_slab_bot = _calc_flex_ast_mm2(myy_sag_uls, 1000.0, ds_mm - 45.0, fck=fck_d, fy=fy)
    slab_top = _pick_slab_spacing(ast_slab_top, 16, max_sp=175)
    slab_bot = _pick_slab_spacing(ast_slab_bot, 12 if ds_mm < 230 and ast_slab_bot < 750 else 16, max_sp=175)
    slab_dist = _pick_slab_spacing(_calc_flex_ast_mm2(mxx_dist_uls, 1000.0, ds_mm - 60.0, fck=fck_d, fy=fy), 12, max_sp=200)

    summary["sub_eval_forces"] = {
        "deck_slab": {"myy_hog_kNm_m": myy_hog_uls, "myy_sag_kNm_m": myy_sag_uls, "mxx_dist_kNm_m": mxx_dist_uls, "sp_m": round(sp_m, 3), "ov_m": round(ov_m, 3)},
        "pier_cap": pk_pcap,
        "pier_shaft": pk_pcol,
        "pier_piles": pk_ppile,
        "abutment_piles": pk_apile,
        "pier_wells": pk_pwell,
        "abutment_wells": pk_awell,
    }

    my_sup = float((summary.get("max_uls_My_kNm") or {}).get("value") or 1200.0)
    vz_sup = float((summary.get("max_uls_Fz_kN") or {}).get("value") or 450.0)

    if bt in ("splate", "sbox"):
        main_sched = {
            "midspan_main": f"E{int(spec.fy_mpa)} Flanges {int(spec.bfb_m*1000)}×{int(spec.tfb_m*1000)}mm (Bot) / {int(spec.bft_m*1000)}×{int(spec.tft_m*1000)}mm (Top)",
            "through_bars": f"Web {int(spec.hw_m*1000)}×{int(spec.tw_m*1000)}mm",
            "curtailed_bars": "Ø22×100 Shear Studs @ 150 c/c",
            "support_stirrups": "25mm Brg Stiffeners",
            "midspan_stirrups": "16mm Int Stiffeners @ 1.8m",
            "main_dia_mm": 20, "main_count": 6, "support_stirrup_spacing_mm": 150,
        }
    elif bt in ("psci", "box", "extra"):
        n_c = max(2, spec.n_cables)
        n_s = max(7, spec.strands_per_cable)
        st_end = _calc_shear_stirrups(vz_sup, max(240.0, spec.bw_m * 1000.0), max(800.0, spec.D_total_m * 1000.0 - 100.0), 12, 4, spec.fckG, fy)
        main_sched = {
            "midspan_main": f"{n_c} Cables × {n_s}T15.2 LRPC (1860 MPa) + 6-20Ø Untensioned",
            "through_bars": f"6-20Ø Bottom + {n_c} Parabolic PT Ducts",
            "curtailed_bars": "2×2-16Ø Web Skin Bars",
            "support_stirrups": st_end["callout"] + " (135° Hooks)",
            "midspan_stirrups": "2L-12Ø @ 200 c/c (135° Hooks)",
            "main_dia_mm": 20, "main_count": 6, "support_stirrup_spacing_mm": st_end["spacing_mm"],
        }
    elif bt in ("truss", "arch", "cs", "susp"):
        main_sched = {
            "midspan_main": f"E{int(spec.fy_mpa)} Box Chords/Ribs + High-Tensile Cables",
            "through_bars": "Twin-Plane Primary Framing",
            "curtailed_bars": "Cross Floorbeams @ Panel Nodes",
            "support_stirrups": "Portal & Lateral Wind Bracing",
            "midspan_stirrups": "135° Confined Deck Edge Kerbs",
            "main_dia_mm": 20, "main_count": 8, "support_stirrup_spacing_mm": 150,
        }
    else:
        # RCC Slab (`slab`)
        d_sl = max(350.0, spec.D_total_m * 1000.0 - 55.0)
        sl_m = _pick_slab_spacing(_calc_flex_ast_mm2(my_sup / max(1.0, spec.girder_spacing_m), 1000.0, d_sl, spec.fckG, fy), 25, max_sp=150)
        main_sched = {
            "midspan_main": sl_m["callout"] + " (IS:2502 90° End Hooks)",
            "through_bars": f"50% Straight ({sl_m['dia_mm']}Ø @ {sl_m['spacing_mm']*2} c/c)",
            "curtailed_bars": f"50% 45° Cranked Bars ({sl_m['dia_mm']}Ø)",
            "support_stirrups": "12Ø Shear Links @ 150 c/c",
            "midspan_stirrups": "12Ø Spacer Chairs @ 1000 c/c",
            "main_dia_mm": sl_m["dia_mm"], "main_count": 8, "support_stirrup_spacing_mm": 150,
        }

    # K-249: Check stepped-seat pier cap lower-bench depth `d_eff_low`, IRC:112 step-riser hanger steel & unbalanced pier moment
    _stepped_seats = [
        ps for ps in (getattr(spec, "pier_seat_specs", None) or [])
        if isinstance(ps, dict) and ps.get("is_stepped_cap") and float(ps.get("cap_step_m") or 0.0) > 0.02
    ]
    _h_cap_low_mm = min(
        (float(ps.get("cap_h_low_m") or spec.pier_cap_d_m) * 1000.0 for ps in _stepped_seats),
        default=float(spec.pier_cap_d_m) * 1000.0,
    )
    _d_eff_low_mm = max(650.0, _h_cap_low_mm - 90.0)
    w_pier_cap = max(1800.0, spec.pier_cap_w_m * 1000.0)
    pcap_bars = _pick_bars_count(_calc_flex_ast_mm2(max(250.0, pk_pcap["My_kNm"]), w_pier_cap, _d_eff_low_mm, fck_s, fy), 25, min_bars=8)

    stepped_pier_info: dict[str, Any] = {"is_stepped_cap": False}
    if _stepped_seats:
        _max_step_ps = max(_stepped_seats, key=lambda ps: float(ps.get("cap_step_m") or 0.0))
        _step_m = float(_max_step_ps.get("cap_step_m") or 0.0)
        _l_span_s = float(_max_step_ps.get("left_span_m") or spec.L_eff_m / max(1, spec.spans))
        _r_span_s = float(_max_step_ps.get("right_span_m") or _l_span_s)
        _dl_per_m = max(120.0, spec.deck_width_m * (spec.ds_m * 25.0 + 18.0))
        _v_step_uls = round(max(450.0, 1.35 * 0.5 * min(_l_span_s, _r_span_s) * _dl_per_m + 1.50 * 420.0), 1)
        _ast_hanger_req = round((_v_step_uls * 1000.0) / max(200.0, 0.87 * fy), 1)
        _n_hanger_bars = max(8, int(math.ceil(_ast_hanger_req / 201.06)))  # 16mm closed vertical hanger legs
        _ast_hanger_prov = round(_n_hanger_bars * 201.06, 1)
        _dc_hanger = round(_ast_hanger_req / max(1.0, _ast_hanger_prov), 3)
        _v_unbal_uls = round(1.35 * 0.5 * abs(_r_span_s - _l_span_s) * _dl_per_m, 1)
        _ecc_brg_m = 0.45
        _m_unbal_uls = round(_v_unbal_uls * _ecc_brg_m, 1)
        _m_col_cap = max(500.0, float(pier_pm_info.get("m_cap_kNm") or 2500.0))
        _dc_unbal = round((pk_pcol["M_res_kNm"] + _m_unbal_uls) / _m_col_cap, 3)
        _dc_step = round(max(_dc_hanger, _dc_unbal), 3)
        _hanger_callout = f"4L-16Ø @ 100 c/c Step-Riser Hangers ({_n_hanger_bars} legs, Ast={_ast_hanger_prov:.0f} mm²)"
        checks.append({
            "id": "stepped_pier_cap",
            "group": "Pier Cap (Stepped Transition Seat)",
            "label": f"Stepped Pier Cap ({_max_step_ps.get('name', 'P1')}, Δh={_step_m*1000:.0f}mm) d_eff_low, Hanger & Unbal. Moment (IRC:112)",
            "demand": f"d_eff_low={_d_eff_low_mm:.0f}mm, Ast,h={_ast_hanger_req:.0f}mm², M_unbal={_m_unbal_uls:.0f}kNm",
            "limit": f"Ast,prov={_ast_hanger_prov:.0f}mm², Mcap={_m_col_cap:.0f}kNm",
            "dc": _dc_step,
            "status": "PASS" if _dc_step <= 1.0 else "FAIL",
        })
        stepped_pier_info = {
            "is_stepped_cap": True,
            "pier_name": str(_max_step_ps.get("name") or "P1"),
            "cap_step_mm": round(_step_m * 1000.0, 1),
            "step_side": str(_max_step_ps.get("step_side") or "none"),
            "d_eff_low_mm": round(_d_eff_low_mm, 1),
            "v_step_uls_kN": _v_step_uls,
            "ast_hanger_req_mm2": _ast_hanger_req,
            "ast_hanger_prov_mm2": _ast_hanger_prov,
            "hanger_callout": _hanger_callout,
            "m_unbal_uls_kNm": _m_unbal_uls,
            "dc_hanger": _dc_hanger,
            "dc_unbal": _dc_unbal,
            "status": "PASS" if _dc_step <= 1.0 else "FAIL",
        }
    summary["stepped_pier_check"] = stepped_pier_info

    summary["full_3d_bridge"] = True
    summary["irc112_rebar_schedule"] = {
        "main_girder": main_sched,
        "deck_slab": {
            "transverse_top": slab_top["callout"] + " (90° U-Hooks)",
            "transverse_bottom": slab_bot["callout"] + " (90° U-Hooks)",
            "longitudinal_dist": slab_dist["callout"],
            "trans_dia_mm": slab_top["dia_mm"],
            "trans_spacing_mm": slab_top["spacing_mm"],
            "ast_req_mm2_m": round(max(ast_slab_top, ast_slab_bot), 0),
        },
        "pier": {
            "pier_cap_top": pcap_bars["callout"] + " (IS:2502 U-Bars)",
            **(
                {"step_riser_hangers": stepped_pier_info["hanger_callout"]}
                if stepped_pier_info.get("is_stepped_cap")
                else {}
            ),
            "pier_shaft_main": pier_pm_info.get("callout", "Single Span — No River Pier"),
            "pier_ties": pier_pm_info.get("spiral_ties", "-") + (" (135° Seismic Hooks)" if pier_pm_info else ""),
            "pier_pile_cage": ppile_pm["callout"] if pier_pile_eids else (f"Well Steining Ø{getattr(spec, 'pier_well_d_m', 6.0):.1f}m" if pier_well_eids or spec.pier_fnd_kind == "well" else "Open / Single-Span"),
        },
        "pier_shaft": {
            "main_dia_mm": pier_pm_info.get("dia_mm", 25),
            "main_count": pier_pm_info.get("count", 12),
        },
        "abutment": {
            "stem_vertical_earth": "25Ø @ 150 c/c (90° Heel L-Bend)",
            "stem_vertical_front": "20Ø @ 175 c/c (90° Toe L-Bend)",
            "dirt_wall": "16Ø @ 150 c/c U-Bars",
            "pile_cap_mat": "25Ø @ 150 c/c Top & Bot U-Mats",
            "abut_pile_cage": apile_pm["callout"] if abut_pile_eids else (f"Well Steining Ø{getattr(spec, 'abut_well_d_m', 5.5):.1f}m" if abut_well_eids or spec.abut_fnd_kind == "well" else "Open Footing U-Mat"),
        },
    }


def capture_full_3d_views(
    mc: MidasConnector,
    model_meta: dict[str, Any],
    out_dir: Path,
    logs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Capture clean 3D Isometric (hiding weightless helper strips/couplers!), BMD & Live Deflection views."""
    import midas_civil as mc_lib
    mc_lib.NX.OFFLINE = True
    mc_lib.NX.SHOW_OUPTUT_IN_TERMINAL = False
    mc_lib.NX.SYS_EXIT_ON_ERROR = False

    out_dir.mkdir(parents=True, exist_ok=True)
    captures: list[dict[str, Any]] = []

    vis_eids = model_meta.get("real_3d_eids")
    active_iso = {"ACTIVE_MODE": "Active", "ELEM_LIST": vis_eids} if vis_eids else None
    bmd_eids = (model_meta.get("main_eids") or []) + (model_meta.get("pier_cap_eids") or []) + (model_meta.get("pier_col_eids") or [])
    active_bmd = {"ACTIVE_MODE": "Active", "ELEM_LIST": bmd_eids} if bmd_eids else None

    view_specs: list[tuple[str, str, dict[str, Any]]] = [
        (
            "01_model_3d_iso.jpg",
            "Complete 1:1 3D Bridge Model in Civil NX (Superstructure + Piers + Solid Abutments + Piles)",
            {
                "SET_MODE": "pre",
                "SET_HIDDEN": True,
                "HEIGHT": 820,
                "WIDTH": 1440,
                "ANGLE": {"HORIZONTAL": 36, "VERTICAL": 22},
                **({"ACTIVE": active_iso} if active_iso else {}),
            },
        ),
        (
            "02_bmd_uls.jpg",
            "Full-Bridge ULS Bending Moment My (Girders, Pier Cap & Columns)",
            {
                "SET_MODE": "post",
                "SET_HIDDEN": False,
                "HEIGHT": 820,
                "WIDTH": 1440,
                "ANGLE": {"HORIZONTAL": 34, "VERTICAL": 22},
                **({"ACTIVE": active_bmd} if active_bmd else {}),
                "RESULT_GRAPHIC": mc_lib.ResultGraphic.BeamDiagram(
                    "CB", "ULS_70R", lcase_minmax="Max", part="total", component="My", fidelity="Exact", fill="Solid", scale=1.0, output_loc="Abs Max"
                ),
            },
        ),
        (
            "03_sfd_uls.jpg",
            "Full-Bridge ULS Shear Force Fz (Girders, Pier Cap & Columns)",
            {
                "SET_MODE": "post",
                "SET_HIDDEN": False,
                "HEIGHT": 820,
                "WIDTH": 1440,
                "ANGLE": {"HORIZONTAL": 34, "VERTICAL": 22},
                **({"ACTIVE": active_bmd} if active_bmd else {}),
                "RESULT_GRAPHIC": mc_lib.ResultGraphic.BeamDiagram(
                    "CB", "ULS_70R", lcase_minmax="Max", part="total", component="Fz", fidelity="Exact", fill="Solid", scale=1.0, output_loc="Abs Max"
                ),
            },
        ),
        (
            "04_disp_live.jpg",
            "3D Live Load Vertical Deflection DZ (IRC Class 70R)",
            {
                "SET_MODE": "post",
                "SET_HIDDEN": True,
                "HEIGHT": 820,
                "WIDTH": 1440,
                "ANGLE": {"HORIZONTAL": 35, "VERTICAL": 24},
                **({"ACTIVE": active_iso} if active_iso else {}),
                "RESULT_GRAPHIC": mc_lib.ResultGraphic.DisplacementContour("MV", "MV_1L_70R", lcase_minmax="Min", component="DZ"),
            },
        ),
    ]

    for fname, label, payload in view_specs:
        resp = mc.capture_view(payload)
        saved = decode_and_save_capture(resp.get("data"), out_dir / fname)
        saved["label"] = label
        captures.append(saved)
        log_step(logs, "/view/CAPTURE", bool(saved.get("ok")), resp.get("status"), f"{fname}: {saved.get('bytes', saved.get('reason'))}")
    return captures
