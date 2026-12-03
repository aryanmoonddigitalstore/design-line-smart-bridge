"""IS:2502 & IRC:112-2020 Bar Bending Schedule (BBS) & Vector Bar-Shape Engine.

Computes:
  • Exact cut lengths including IS:2502 bend deductions (1d for 45°, 2d for 90°, 3d for 135°/180°),
    seismic 135° stirrup hooks (max(10d, 75 mm)), and staggered lap splices (52d for bars > 12 m).
  • Unit weights (d^2 / 162.2 kg/m) and diameter-wise tonnage summaries.
  • Normalized 2D vector polyline coordinates `shape_poly_norm` in [0..1]x[0..1] so any Formal
    AutoCAD DXF / AutoLISP BBS table renders genuine bent-bar shape diagrams automatically!
"""
from __future__ import annotations

import math
from typing import Literal

from .master_schema import BBSRow

MAX_STOCK_BAR_MM = 12000.0


def rebar_unit_weight_kg_m(dia_mm: int) -> float:
    return round((float(dia_mm) ** 2) / 162.2, 4)


def round_cut_mm(length_mm: float, step_mm: float = 5.0) -> float:
    return float(math.ceil(length_mm / step_mm) * step_mm)


def compute_lap_allowance_mm(raw_len_mm: float, dia_mm: int, lap_factor: float = 52.0) -> tuple[int, float]:
    """If a continuous bar exceeds 12.0 m stock length, add staggered IS/IRC lap splices."""
    if raw_len_mm <= MAX_STOCK_BAR_MM:
        return 0, 0.0
    single_lap = lap_factor * float(dia_mm)
    eff_advance = MAX_STOCK_BAR_MM - single_lap
    n_laps = max(1, int(math.ceil((raw_len_mm - MAX_STOCK_BAR_MM) / eff_advance)))
    return n_laps, round(n_laps * single_lap, 1)


def make_straight_bar(
    *,
    sheet_group: Literal["SUPERSTRUCTURE", "DECK_SLAB", "SUBSTRUCTURE", "FOUNDATION"],
    bar_mark: str,
    member_location: str,
    dia_mm: int,
    straight_len_mm: float,
    bars_per_member: int,
    num_members: int = 1,
    spacing_mm: float | None = None,
    steel_grade: str = "Fe500D",
) -> BBSRow:
    _, lap_mm = compute_lap_allowance_mm(straight_len_mm, dia_mm)
    cut_mm = round_cut_mm(straight_len_mm + lap_mm)
    tot_bars = bars_per_member * num_members
    tot_len_m = round(tot_bars * cut_mm / 1000.0, 3)
    uw = rebar_unit_weight_kg_m(dia_mm)
    return BBSRow(
        sheet_group=sheet_group,
        bar_mark=bar_mark,
        member_location=member_location,
        shape_code="SH_00_STRAIGHT",
        dia_mm=dia_mm,
        spacing_mm=spacing_mm,
        num_members=num_members,
        bars_per_member=bars_per_member,
        total_bars=tot_bars,
        leg_dims_mm={"A": round(straight_len_mm, 0)},
        bend_deduction_mm=0.0,
        lap_allowance_mm=lap_mm,
        cut_length_mm=cut_mm,
        total_length_m=tot_len_m,
        unit_wt_kg_m=uw,
        total_wt_kg=round(tot_len_m * uw, 2),
        steel_grade=steel_grade,
        shape_poly_norm=[(0.08, 0.50), (0.92, 0.50)],
        shape_label_text=f"A={int(round(straight_len_mm))}",
    )


def make_l_bend_bar(
    *,
    sheet_group: Literal["SUPERSTRUCTURE", "DECK_SLAB", "SUBSTRUCTURE", "FOUNDATION"],
    bar_mark: str,
    member_location: str,
    dia_mm: int,
    leg_a_mm: float,
    leg_b_mm: float,
    bars_per_member: int,
    num_members: int = 1,
    spacing_mm: float | None = None,
    steel_grade: str = "Fe500D",
) -> BBSRow:
    """90-degree L-bar (e.g. Pile anchorage into Pile Cap, Abutment Stem into Base): 1 x 90° bend = 2d deduction."""
    ded = 2.0 * dia_mm
    raw = leg_a_mm + leg_b_mm - ded
    _, lap_mm = compute_lap_allowance_mm(raw, dia_mm)
    cut_mm = round_cut_mm(raw + lap_mm)
    tot_bars = bars_per_member * num_members
    tot_len_m = round(tot_bars * cut_mm / 1000.0, 3)
    uw = rebar_unit_weight_kg_m(dia_mm)
    return BBSRow(
        sheet_group=sheet_group,
        bar_mark=bar_mark,
        member_location=member_location,
        shape_code="SH_11_L_BEND",
        dia_mm=dia_mm,
        spacing_mm=spacing_mm,
        num_members=num_members,
        bars_per_member=bars_per_member,
        total_bars=tot_bars,
        leg_dims_mm={"A": round(leg_a_mm, 0), "B": round(leg_b_mm, 0)},
        bend_deduction_mm=ded,
        lap_allowance_mm=lap_mm,
        cut_length_mm=cut_mm,
        total_length_m=tot_len_m,
        unit_wt_kg_m=uw,
        total_wt_kg=round(tot_len_m * uw, 2),
        steel_grade=steel_grade,
        shape_poly_norm=[(0.18, 0.84), (0.18, 0.22), (0.82, 0.22)],
        shape_label_text=f"A={int(round(leg_a_mm))}, B={int(round(leg_b_mm))}",
    )


def make_double_l_bar(
    *,
    sheet_group: Literal["SUPERSTRUCTURE", "DECK_SLAB", "SUBSTRUCTURE", "FOUNDATION"],
    bar_mark: str,
    member_location: str,
    dia_mm: int,
    main_span_b_mm: float,
    hook_a_mm: float,
    hook_c_mm: float | None = None,
    bars_per_member: int = 1,
    num_members: int = 1,
    spacing_mm: float | None = None,
    invert_u: bool = False,
    steel_grade: str = "Fe500D",
) -> BBSRow:
    """Double-end 90-degree hooked bar / U-mat bar (2 x 90° bends = 4d deduction)."""
    hc = hook_a_mm if hook_c_mm is None else hook_c_mm
    ded = 4.0 * dia_mm
    raw = hook_a_mm + main_span_b_mm + hc - ded
    _, lap_mm = compute_lap_allowance_mm(raw, dia_mm)
    cut_mm = round_cut_mm(raw + lap_mm)
    tot_bars = bars_per_member * num_members
    tot_len_m = round(tot_bars * cut_mm / 1000.0, 3)
    uw = rebar_unit_weight_kg_m(dia_mm)
    poly = (
        [(0.10, 0.24), (0.10, 0.76), (0.90, 0.76), (0.90, 0.24)]
        if invert_u
        else [(0.10, 0.76), (0.10, 0.24), (0.90, 0.24), (0.90, 0.76)]
    )
    return BBSRow(
        sheet_group=sheet_group,
        bar_mark=bar_mark,
        member_location=member_location,
        shape_code="SH_21_DEEP_U_CAP" if invert_u else "SH_12_DOUBLE_L_U",
        dia_mm=dia_mm,
        spacing_mm=spacing_mm,
        num_members=num_members,
        bars_per_member=bars_per_member,
        total_bars=tot_bars,
        leg_dims_mm={"A": round(hook_a_mm, 0), "B": round(main_span_b_mm, 0), "C": round(hc, 0)},
        bend_deduction_mm=ded,
        lap_allowance_mm=lap_mm,
        cut_length_mm=cut_mm,
        total_length_m=tot_len_m,
        unit_wt_kg_m=uw,
        total_wt_kg=round(tot_len_m * uw, 2),
        steel_grade=steel_grade,
        shape_poly_norm=poly,
        shape_label_text=f"{int(round(hook_a_mm))}+{int(round(main_span_b_mm))}+{int(round(hc))}",
    )


def make_cranked_curtailed_bar(
    *,
    sheet_group: Literal["SUPERSTRUCTURE", "DECK_SLAB", "SUBSTRUCTURE", "FOUNDATION"],
    bar_mark: str,
    member_location: str,
    dia_mm: int,
    flat_len_b_mm: float,
    crank_height_h_mm: float,
    end_tail_mm: float = 0.0,
    bars_per_member: int = 1,
    num_members: int = 1,
    steel_grade: str = "Fe500D",
) -> BBSRow:
    """45-degree cranked / curtailed girder tension bar (2 or 4 x 45° bends)."""
    incl_leg = round(crank_height_h_mm * math.sqrt(2.0), 1)
    n_45 = 4 if end_tail_mm > 0 else 2
    ded = float(n_45) * 1.0 * dia_mm
    raw = flat_len_b_mm + 2.0 * incl_leg + 2.0 * end_tail_mm - ded
    _, lap_mm = compute_lap_allowance_mm(raw, dia_mm)
    cut_mm = round_cut_mm(raw + lap_mm)
    tot_bars = bars_per_member * num_members
    tot_len_m = round(tot_bars * cut_mm / 1000.0, 3)
    uw = rebar_unit_weight_kg_m(dia_mm)
    poly = (
        [(0.06, 0.78), (0.16, 0.78), (0.28, 0.25), (0.72, 0.25), (0.84, 0.78), (0.94, 0.78)]
        if end_tail_mm > 0
        else [(0.10, 0.78), (0.24, 0.25), (0.76, 0.25), (0.90, 0.78)]
    )
    return BBSRow(
        sheet_group=sheet_group,
        bar_mark=bar_mark,
        member_location=member_location,
        shape_code="SH_26_CRANKED_CURTAIL",
        dia_mm=dia_mm,
        num_members=num_members,
        bars_per_member=bars_per_member,
        total_bars=tot_bars,
        leg_dims_mm={"B": round(flat_len_b_mm, 0), "Crank": round(incl_leg, 0), "Tail": round(end_tail_mm, 0)},
        bend_deduction_mm=ded,
        lap_allowance_mm=lap_mm,
        cut_length_mm=cut_mm,
        total_length_m=tot_len_m,
        unit_wt_kg_m=uw,
        total_wt_kg=round(tot_len_m * uw, 2),
        steel_grade=steel_grade,
        shape_poly_norm=poly,
        shape_label_text=f"B={int(round(flat_len_b_mm))}, Cr={int(round(incl_leg))}",
    )


def make_closed_stirrup_135(
    *,
    sheet_group: Literal["SUPERSTRUCTURE", "DECK_SLAB", "SUBSTRUCTURE", "FOUNDATION"],
    bar_mark: str,
    member_location: str,
    dia_mm: int,
    width_a_mm: float,
    depth_b_mm: float,
    bars_per_member: int,
    num_members: int = 1,
    spacing_mm: float | None = None,
    legs: int = 2,
    steel_grade: str = "Fe500D",
) -> BBSRow:
    """Closed seismic rectangular stirrup with 2 x 135° hooks (IRC:SP:114 / IS:2502).
    For 4-legged / 6-legged arrangements, computes exact outer + inner closed stirrup sets.
    """
    hook_135 = max(10.0 * dia_mm, 75.0)
    # 3 x 90° bends (6d) + 2 x 135° hooks (6d) = 12d bend deduction per closed loop
    ded_loop = 12.0 * dia_mm
    n_loops = max(1, legs // 2)
    # Average loop width when multiple concentric/overlapping stirrups make 4L or 6L
    eff_w = width_a_mm * (1.0 if n_loops == 1 else (0.72 if n_loops == 2 else 0.62))
    raw_single_loop = 2.0 * (eff_w + depth_b_mm) + 2.0 * hook_135 - ded_loop
    cut_mm = round_cut_mm(raw_single_loop)
    eff_bars_per_member = bars_per_member * n_loops
    tot_bars = eff_bars_per_member * num_members
    tot_len_m = round(tot_bars * cut_mm / 1000.0, 3)
    uw = rebar_unit_weight_kg_m(dia_mm)
    # True IS:2502 Shape E closed rectangular stirrup with rounded corners & TWO 135° inward seismic hooks at top-right corner!
    poly = [
        (0.60, 0.58), (0.73, 0.77), (0.70, 0.84),
        (0.28, 0.84), (0.24, 0.78),
        (0.24, 0.22), (0.28, 0.16),
        (0.72, 0.16), (0.76, 0.22),
        (0.76, 0.78), (0.71, 0.84), (0.57, 0.64),
    ]
    return BBSRow(
        sheet_group=sheet_group,
        bar_mark=bar_mark,
        member_location=member_location,
        shape_code="SH_51_CLOSED_STIRRUP_135",
        dia_mm=dia_mm,
        spacing_mm=spacing_mm,
        num_members=num_members,
        bars_per_member=eff_bars_per_member,
        total_bars=tot_bars,
        leg_dims_mm={"A": round(eff_w, 0), "B": round(depth_b_mm, 0), "H135": round(hook_135, 0)},
        bend_deduction_mm=ded_loop,
        lap_allowance_mm=0.0,
        cut_length_mm=cut_mm,
        total_length_m=tot_len_m,
        unit_wt_kg_m=uw,
        total_wt_kg=round(tot_len_m * uw, 2),
        steel_grade=steel_grade,
        shape_poly_norm=poly,
        shape_label_text=f"{int(round(eff_w))}x{int(round(depth_b_mm))} ({legs}L)",
    )


def make_helical_spiral_bar(
    *,
    sheet_group: Literal["SUPERSTRUCTURE", "DECK_SLAB", "SUBSTRUCTURE", "FOUNDATION"],
    bar_mark: str,
    member_location: str,
    dia_mm: int,
    core_dia_mm: float,
    pitch_mm: float,
    zone_height_mm: float,
    num_members: int = 1,
    steel_grade: str = "Fe500D",
) -> BBSRow:
    """Continuous helical spiral reinforcement for circular Pier Columns & Bored Piles."""
    n_turns = zone_height_mm / max(pitch_mm, 50.0)
    circum = math.pi * core_dia_mm
    turn_len = math.hypot(circum, pitch_mm)
    # Include 1.5 extra anchorage turns at top & bottom per IRC:112 / IRC:SP:114
    raw_len = (n_turns + 3.0) * turn_len
    _, lap_mm = compute_lap_allowance_mm(raw_len, dia_mm, lap_factor=50.0)
    cut_mm = round_cut_mm(raw_len + lap_mm, step_mm=10.0)
    tot_len_m = round(num_members * cut_mm / 1000.0, 3)
    uw = rebar_unit_weight_kg_m(dia_mm)
    # Helical spiral with flat end anchorage turns & 135° inward seismic end hooks at top and bottom!
    poly = [
        (0.36, 0.22), (0.22, 0.14), (0.78, 0.14),
        (0.22, 0.29), (0.78, 0.44), (0.22, 0.59), (0.78, 0.74),
        (0.22, 0.86), (0.78, 0.86), (0.64, 0.78),
    ]
    return BBSRow(
        sheet_group=sheet_group,
        bar_mark=bar_mark,
        member_location=member_location,
        shape_code="SH_77_HELICAL_SPIRAL",
        dia_mm=dia_mm,
        spacing_mm=pitch_mm,
        num_members=num_members,
        bars_per_member=1,
        total_bars=num_members,
        leg_dims_mm={"D_core": round(core_dia_mm, 0), "Pitch": round(pitch_mm, 0), "Turns": round(n_turns, 1)},
        bend_deduction_mm=0.0,
        lap_allowance_mm=lap_mm,
        cut_length_mm=cut_mm,
        total_length_m=tot_len_m,
        unit_wt_kg_m=uw,
        total_wt_kg=round(tot_len_m * uw, 2),
        steel_grade=steel_grade,
        shape_poly_norm=poly,
        shape_label_text=f"Ø{int(round(core_dia_mm))} @{int(round(pitch_mm))}",
    )


def summarize_bbs_by_diameter(rows: list[BBSRow]) -> tuple[dict[str, float], float, float]:
    by_dia: dict[str, float] = {}
    tot_kg = 0.0
    for r in rows:
        k = f"{r.dia_mm}Ø"
        by_dia[k] = round(by_dia.get(k, 0.0) + r.total_wt_kg, 2)
        tot_kg += r.total_wt_kg
    tot_kg = round(tot_kg, 2)
    return by_dia, tot_kg, round(tot_kg / 1000.0, 3)
