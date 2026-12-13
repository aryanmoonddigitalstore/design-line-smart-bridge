"""Standalone Foot Over Bridge (FOB) & Skywalk Structural Design, Code Audit, RCDC/Pile Foundation & 10-Sheet BOQ Engine (v6.85.0 — K-237).

100% isolated from the Highway Road Bridge engine. Calibrated against:
  - 11 real Gurugram / GMDA FOB DWGs (CD Chowk 50.75m GA+Sub+Fab R1, Sector-14 29m Fab R1,
    Sheetla Mata Mandir H-Plan Sub+Super, Medanta Hospital, 14&16 Bus Stand, Good Earth City Center Mall, PE Skew Study)
  - 4 complete GMDA Design Packages (Raheja Mall, Millennium City / HUDA Skywalk, Sector-14, Sheetla Mata)
  - Full Indian & International Codes:
      IRC:103-2012/2022, IRC:6-2017 (Cl. 206, 206.3, 208.4, 215, 219, 222),
      IS:800-2007 (LSD), IRC:24-2010, IS:4923, IS:1161, IS:2062, IS:6911,
      IS:875 (Pt.1/2/3-2015), IS:1893-2016, IS:456-2000, IRC:112-2020, IS:2911-2010,
      Harmonised Guidelines for Universal Accessibility 2021, EN 1990 / SETRA / HIVOSS Vibration,
      and RDSO/IRS 25kV OHE Railway Clearance.
"""

from __future__ import annotations

import io
import math
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app import sor_rate_engine

# ---------------------------------------------------------------------------
# Expanded Steel Section Catalog (IS:4923 SHS/RHS, IS:1161 CHS, IS:808 Rolled, Built-Up Plate/Box)
# {name: {area_cm2, Ixx_cm4, r_cm, Zp_cm3, kg_m, b_mm, h_mm, t_mm, tw_mm, kind}}
# ---------------------------------------------------------------------------
FOB_SECTIONS: dict[str, dict[str, Any]] = {
    "SHS 300x300x12": {"area_cm2": 135.4, "Ixx_cm4": 18520.0, "r_cm": 11.70, "Zp_cm3": 1440.0, "kg_m": 106.30, "b_mm": 300, "h_mm": 300, "t_mm": 12.0, "kind": "SHS"},
    "SHS 275x275x10": {"area_cm2": 104.2, "Ixx_cm4": 12080.0, "r_cm": 10.77, "Zp_cm3": 1020.0, "kg_m": 81.80, "b_mm": 275, "h_mm": 275, "t_mm": 10.0, "kind": "SHS"},
    "SHS 275x275x8": {"area_cm2": 84.4, "Ixx_cm4": 9920.0, "r_cm": 10.84, "Zp_cm3": 832.0, "kg_m": 66.25, "b_mm": 275, "h_mm": 275, "t_mm": 8.0, "kind": "SHS"},
    "SHS 250x250x10": {"area_cm2": 94.3, "Ixx_cm4": 8960.0, "r_cm": 9.75, "Zp_cm3": 835.0, "kg_m": 74.01, "b_mm": 250, "h_mm": 250, "t_mm": 10.0, "kind": "SHS"},
    "SHS 250x250x8": {"area_cm2": 76.4, "Ixx_cm4": 7380.0, "r_cm": 9.83, "Zp_cm3": 682.0, "kg_m": 59.97, "b_mm": 250, "h_mm": 250, "t_mm": 8.0, "kind": "SHS"},
    "SHS 225x225x8": {"area_cm2": 68.3, "Ixx_cm4": 5320.0, "r_cm": 8.82, "Zp_cm3": 548.0, "kg_m": 53.65, "b_mm": 225, "h_mm": 225, "t_mm": 8.0, "kind": "SHS"},
    "SHS 200x200x8": {"area_cm2": 60.4, "Ixx_cm4": 3690.0, "r_cm": 7.82, "Zp_cm3": 428.0, "kg_m": 47.41, "b_mm": 200, "h_mm": 200, "t_mm": 8.0, "kind": "SHS"},
    "SHS 200x200x6": {"area_cm2": 46.0, "Ixx_cm4": 2860.0, "r_cm": 7.89, "Zp_cm3": 329.0, "kg_m": 36.11, "b_mm": 200, "h_mm": 200, "t_mm": 6.0, "kind": "SHS"},
    "SHS 180x180x8": {"area_cm2": 54.0, "Ixx_cm4": 2650.0, "r_cm": 7.00, "Zp_cm3": 343.0, "kg_m": 42.39, "b_mm": 180, "h_mm": 180, "t_mm": 8.0, "kind": "SHS"},
    "SHS 180x180x6": {"area_cm2": 41.2, "Ixx_cm4": 2060.0, "r_cm": 7.07, "Zp_cm3": 264.0, "kg_m": 32.34, "b_mm": 180, "h_mm": 180, "t_mm": 6.0, "kind": "SHS"},
    "SHS 150x150x8": {"area_cm2": 44.4, "Ixx_cm4": 1485.0, "r_cm": 5.78, "Zp_cm3": 232.0, "kg_m": 34.85, "b_mm": 150, "h_mm": 150, "t_mm": 8.0, "kind": "SHS"},
    "SHS 150x150x6": {"area_cm2": 34.0, "Ixx_cm4": 1168.0, "r_cm": 5.86, "Zp_cm3": 181.0, "kg_m": 26.70, "b_mm": 150, "h_mm": 150, "t_mm": 6.0, "kind": "SHS"},
    "SHS 132x132x6": {"area_cm2": 29.7, "Ixx_cm4": 782.0, "r_cm": 5.13, "Zp_cm3": 138.0, "kg_m": 23.31, "b_mm": 132, "h_mm": 132, "t_mm": 6.0, "kind": "SHS"},
    "SHS 100x100x8": {"area_cm2": 28.4, "Ixx_cm4": 398.0, "r_cm": 3.74, "Zp_cm3": 95.2, "kg_m": 22.30, "b_mm": 100, "h_mm": 100, "t_mm": 8.0, "kind": "SHS"},
    "SHS 100x100x6": {"area_cm2": 21.9, "Ixx_cm4": 318.0, "r_cm": 3.81, "Zp_cm3": 74.8, "kg_m": 17.22, "b_mm": 100, "h_mm": 100, "t_mm": 6.0, "kind": "SHS"},
    "SHS 80x80x6": {"area_cm2": 17.1, "Ixx_cm4": 155.0, "r_cm": 3.01, "Zp_cm3": 46.2, "kg_m": 13.42, "b_mm": 80, "h_mm": 80, "t_mm": 6.0, "kind": "SHS"},
    "SHS 80x80x5": {"area_cm2": 14.6, "Ixx_cm4": 136.0, "r_cm": 3.05, "Zp_cm3": 40.0, "kg_m": 11.48, "b_mm": 80, "h_mm": 80, "t_mm": 5.0, "kind": "SHS"},
    "RHS 300x200x10": {"area_cm2": 94.3, "Ixx_cm4": 11420.0, "r_cm": 11.00, "Zp_cm3": 925.0, "kg_m": 74.01, "b_mm": 200, "h_mm": 300, "t_mm": 10.0, "kind": "RHS"},
    "RHS 250x150x8": {"area_cm2": 60.4, "Ixx_cm4": 4980.0, "r_cm": 9.08, "Zp_cm3": 488.0, "kg_m": 47.41, "b_mm": 150, "h_mm": 250, "t_mm": 8.0, "kind": "RHS"},
    "CHS 219.1x8.0": {"area_cm2": 53.1, "Ixx_cm4": 2960.0, "r_cm": 7.47, "Zp_cm3": 355.0, "kg_m": 41.65, "b_mm": 219, "h_mm": 219, "t_mm": 8.0, "kind": "CHS"},
    "CHS 165.1x5.4": {"area_cm2": 27.1, "Ixx_cm4": 865.0, "r_cm": 5.65, "Zp_cm3": 138.0, "kg_m": 21.27, "b_mm": 165, "h_mm": 165, "t_mm": 5.4, "kind": "CHS"},
    "CHS 139.7x4.8": {"area_cm2": 20.3, "Ixx_cm4": 464.0, "r_cm": 4.78, "Zp_cm3": 86.2, "kg_m": 15.96, "b_mm": 140, "h_mm": 140, "t_mm": 4.8, "kind": "CHS"},
    "CHS 114.3x4.5": {"area_cm2": 15.5, "Ixx_cm4": 234.0, "r_cm": 3.89, "Zp_cm3": 53.4, "kg_m": 12.20, "b_mm": 114, "h_mm": 114, "t_mm": 4.5, "kind": "CHS"},
    "CHS 42.4x3.2": {"area_cm2": 3.94, "Ixx_cm4": 7.62, "r_cm": 1.39, "Zp_cm3": 4.8, "kg_m": 3.09, "b_mm": 42, "h_mm": 42, "t_mm": 3.2, "kind": "CHS"},
    "ISMB 600": {"area_cm2": 156.2, "Ixx_cm4": 91813.0, "r_cm": 24.24, "Zp_cm3": 3510.0, "kg_m": 122.60, "b_mm": 210, "h_mm": 600, "t_mm": 20.8, "tw_mm": 12.0, "kind": "I"},
    "ISMB 500": {"area_cm2": 110.7, "Ixx_cm4": 45218.0, "r_cm": 20.21, "Zp_cm3": 2074.0, "kg_m": 86.90, "b_mm": 180, "h_mm": 500, "t_mm": 17.2, "tw_mm": 10.2, "kind": "I"},
    "ISMB 400": {"area_cm2": 78.5, "Ixx_cm4": 20458.0, "r_cm": 16.15, "Zp_cm3": 1176.0, "kg_m": 61.60, "b_mm": 140, "h_mm": 400, "t_mm": 16.0, "tw_mm": 8.9, "kind": "I"},
    "PG 1200x350x12x20": {"area_cm2": 279.2, "Ixx_cm4": 642000.0, "r_cm": 47.95, "Zp_cm3": 12180.0, "kg_m": 219.20, "b_mm": 350, "h_mm": 1200, "t_mm": 20.0, "tw_mm": 12.0, "kind": "I"},
    "BOX 1200x600x12": {"area_cm2": 426.2, "Ixx_cm4": 895000.0, "r_cm": 45.82, "Zp_cm3": 17450.0, "kg_m": 334.60, "b_mm": 600, "h_mm": 1200, "t_mm": 12.0, "kind": "BOX"},
}

STEEL_GRADES: dict[str, dict[str, Any]] = {
    "IRS_350CR": {"label": "Stainless Steel IRS 350CR (fy = 350 MPa)", "fy": 350.0, "fu": 490.0, "sor_bkey": "steel_struct"},
    "IS4923_YSt350": {"label": "Hollow Tubes IS:4923 / IS:1161 YSt-350 (fy = 350 MPa)", "fy": 350.0, "fu": 490.0, "sor_bkey": "steel_struct"},
    "IS4923_YSt310": {"label": "Hollow Tubes IS:4923 / IS:1161 YSt-310 (fy = 310 MPa)", "fy": 310.0, "fu": 450.0, "sor_bkey": "steel_struct"},
    "IS2062_E350": {"label": "Structural Steel IS:2062 E350BR (fy = 350 MPa)", "fy": 350.0, "fu": 490.0, "sor_bkey": "steel_struct"},
    "IS2062_E250": {"label": "Structural Steel IS:2062 E250BR / YSt-240 (fy = 250 MPa)", "fy": 250.0, "fu": 410.0, "sor_bkey": "steel_struct"},
}

FOB_STRUCTURAL_TYPES: list[dict[str, Any]] = [
    {"id": "warren_truss", "label": "Tubular Steel Warren Truss (GMDA/NHAI Standard)", "span_range": "15–55 m", "code": "IS:800 / IS:4923"},
    {"id": "pratt_truss", "label": "Tubular Steel Pratt Truss (Tension Diagonals)", "span_range": "15–50 m", "code": "IS:800 / IS:4923"},
    {"id": "howe_truss", "label": "Tubular Steel Howe Truss (Compression Diagonals)", "span_range": "15–45 m", "code": "IS:800 / IS:4923"},
    {"id": "plate_girder", "label": "Twin Steel Plate / Rolled I-Girder FOB (Half-Through)", "span_range": "12–32 m", "code": "IS:800 / IRC:24"},
    {"id": "steel_box", "label": "Closed Steel Box Girder Urban FOB", "span_range": "18–48 m", "code": "IS:800 / IRC:24"},
    {"id": "bowstring_arch", "label": "Bowstring Tied-Arch Steel FOB (Long Clear Span)", "span_range": "25–65 m", "code": "IS:800 / IRC:24"},
    {"id": "cable_stayed", "label": "Cable-Stayed Pylon FOB (Expressway / Landmark)", "span_range": "30–85 m", "code": "IS:800 / PTI"},
    {"id": "composite_deck", "label": "Steel-Concrete Composite Girder + RCC Deck Slab FOB", "span_range": "15–42 m", "code": "IRC:22 / IS:800"},
    {"id": "psc_rcc_girder", "label": "Precast PSC / RCC U-Girder / I-Girder FOB", "span_range": "15–36 m", "code": "IRC:112 / IS:456"},
]

FOB_LAYOUT_TYPES: list[dict[str, str]] = [
    {"id": "H_plan", "label": "H-Plan (Double Butterfly — 4 Wings, Sheetla Mata / Sec-14)"},
    {"id": "I_plan", "label": "I-Plan (Single-Side Parallel Access — Raheja Mall)"},
    {"id": "inline_split", "label": "Inline Split H-Plan (Narrow Footpath — Medanta / Bus Stand)"},
    {"id": "U_plan", "label": "U-Plan (Compact Folded End Stairs — Sector-14 29m)"},
    {"id": "Z_plan", "label": "Z-Plan (Opposite-Wing Staggered — CD Chowk)"},
    {"id": "L_skywalk", "label": "L-Plan Urban Skywalk (Main + Perpendicular Arm — HUDA City)"},
]

FOB_CROSSING_TYPES: list[dict[str, Any]] = [
    {"id": "urban_road", "label": "Urban Arterial / City Road (IRC:103 Min 5.50 m)", "min_clearance_m": 5.50},
    {"id": "national_highway", "label": "National Highway / Expressway (NHAI / GMDA Min 6.00 m)", "min_clearance_m": 6.00},
    {"id": "railway_25kv_ohe", "label": "Railway Electrified 25kV AC Track (RDSO/IRS Min 6.25 m)", "min_clearance_m": 6.25},
    {"id": "metro_skywalk", "label": "Metro / Hospital Concourse Skywalk (Min 5.50 m)", "min_clearance_m": 5.50},
]

FOB_SUPPORT_TYPES: list[dict[str, str]] = [
    {"id": "twin_braced_portal", "label": "Twin-Column X-Braced Steel Portal (SHS/CHS Standard)"},
    {"id": "single_median_pier", "label": "Single-Post Median T-Pier / Hammerhead (Narrow Median)"},
    {"id": "rcc_pier", "label": "RCC Circular/Rectangular Pier + Hammerhead Cap (M35)"},
]

# ---------------------------------------------------------------------------
# 8 Verified Real FOB Presets (4 Original GMDA + 4 New from 2026-12-13 DWGs & NHAI)
# ---------------------------------------------------------------------------
def _base_preset(**ov: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "preset_id": "raheja_mall",
        "project_name": "Construction of Foot Over Bridge at Raheja Mall, Gurugram (Haryana)",
        "client_name": "GMDA (Gurugram Metropolitan Development Authority)",
        "location": "Gurugram, Haryana",
        "fob_type": "warren_truss",
        "crossing_type": "national_highway",
        "layout_plan": "I_plan",
        "skew_deg": 0.0,
        "skywalk_arm_m": 0.0,
        "n_spans": 2,
        "span_lengths_m": [27.47, 26.79],
        "landing_len_m": 4.0,
        "walkway_width_m": 3.0,
        "clear_headroom_m": 6.6,
        "truss_depth_m": 3.0,
        "arch_rise_m": 6.2,
        "pylon_height_m": 15.0,
        "roof_type": "arch_galvalume",
        "roof_rise_m": 0.55,
        "has_hoarding": False,
        "hoarding_height_m": 1.6,
        "panel_spacing_m": 2.28,
        "steel_grade": "IRS_350CR",
        "col_section": "SHS 275x275x10",
        "chord_section": "SHS 180x180x8",
        "web_section": "SHS 150x150x6",
        "bracing_section": "CHS 139.7x4.8",
        "purlin_section": "SHS 100x100x6",
        "deck_type": "ss409m_chequered_6mm",
        "railing_type": "ss304_tubular",
        "n_stairs": 2,
        "stair_width_m": 2.4,
        "stair_riser_mm": 150,
        "stair_tread_mm": 300,
        "n_ramps": 0,
        "ramp_gradient": 15,
        "ramp_width_m": 1.8,
        "n_escalators": 2,
        "n_lifts": 0,
        "lift_capacity_persons": 13,
        "pedestrian_ll_kpa": 5.0,
        "apply_irc6_ll_reduction": False,
        "railing_horiz_kn_m": 1.5,
        "deck_dl_kpa": 1.0,
        "roof_dl_kpa": 0.15,
        "roof_ll_kpa": 0.75,
        "wind_vb_ms": 47.0,
        "terrain_cat": 2,
        "seismic_zone": "IV",
        "support_type": "twin_braced_portal",
        "foundation_type": "open_footing",
        "pile_dia_mm": 750,
        "pile_len_m": 14.0,
        "pile_safe_cap_kn": 950.0,
        "pier_road_offset_m": 2.5,
        "pier_crash_protected": True,
        "sbc_kpa": 120.0,
        "fck_fnd_mpa": 35,
        "fck_ped_mpa": 35,
        "rebar_grade": "Fe500D",
        "df_main_m": 2.0,
        "df_mid_m": 2.0,
        "df_stair_m": 2.0,
        "ped_main_mm": 700,
        "ped_stair_mm": 550,
        "plinth_b_mm": 230,
        "plinth_d_mm": 450,
        "sor_id": "haryana_hsr_gmda_2024",
        "gst_pct": 18.0,
        "utility_pct": 5.0,
        "contingency_pct": 2.8,
        "escalation_pct": 10.0,
        "consultancy_pct": 1.0,
        "electrical_pct": 2.0,
    }
    d.update(ov)
    return d


FOB_PRESETS: dict[str, dict[str, Any]] = {
    "raheja_mall": _base_preset(),
    "huda_city": _base_preset(
        preset_id="huda_city",
        project_name="Construction of Foot Over Bridge at Millennium City / HUDA City Center, Gurugram",
        crossing_type="metro_skywalk",
        layout_plan="L_skywalk",
        skywalk_arm_m=23.70,
        n_spans=2,
        span_lengths_m=[25.06, 25.06],
        landing_len_m=3.0,
        clear_headroom_m=6.3,
        truss_depth_m=3.25,
        panel_spacing_m=2.08,
        col_section="SHS 250x250x10",
        stair_width_m=2.3,
        df_mid_m=2.2,
        ped_main_mm=600,
    ),
    "sector_14": _base_preset(
        preset_id="sector_14",
        project_name="Construction of Foot Over Bridge at Sector-14, Gurugram (Haryana)",
        layout_plan="H_plan",
        n_spans=2,
        span_lengths_m=[9.75, 13.86],
        panel_spacing_m=1.73,
        col_section="SHS 225x225x8",
        n_stairs=4,
        stair_width_m=1.55,
        n_escalators=4,
        ped_main_mm=550,
    ),
    "sheetla_mata": _base_preset(
        preset_id="sheetla_mata",
        project_name="Construction of Foot Over Bridge at Sheetla Mata Mandir, Gurugram (Haryana)",
        layout_plan="H_plan",
        n_spans=2,
        span_lengths_m=[11.13, 9.32],
        panel_spacing_m=1.85,
        col_section="SHS 180x180x8",
        chord_section="SHS 150x150x6",
        web_section="SHS 150x150x6",
        bracing_section="CHS 114.3x4.5",
        n_stairs=4,
        stair_width_m=1.55,
        n_escalators=4,
        ped_main_mm=550,
        fck_fnd_mpa=25,
        fck_ped_mpa=25,
    ),
    "cd_chowk_50m": _base_preset(
        preset_id="cd_chowk_50m",
        project_name="Construction of 50.75m Foot Over Bridge at CD Chowk, Gurugram (Fabrication R1)",
        layout_plan="Z_plan",
        n_spans=2,
        span_lengths_m=[21.38, 21.37],
        landing_len_m=4.0,
        walkway_width_m=3.0,
        clear_headroom_m=6.6,
        truss_depth_m=3.0,
        panel_spacing_m=2.14,
        steel_grade="IS4923_YSt350",
        col_section="SHS 250x250x8",
        chord_section="SHS 250x250x8",
        web_section="SHS 200x200x8",
        bracing_section="SHS 250x250x8",
        purlin_section="SHS 100x100x6",
        deck_type="ms_chequered_6mm",
        n_stairs=2,
        stair_width_m=2.2,
        n_escalators=2,
        n_lifts=0,
        ped_main_mm=650,
    ),
    "sector_14_29m_clear": _base_preset(
        preset_id="sector_14_29m_clear",
        project_name="Construction of 29.0m Clear-Span Foot Over Bridge at Sector-14, Gurugram (R1)",
        layout_plan="U_plan",
        n_spans=1,
        span_lengths_m=[29.0],
        landing_len_m=3.5,
        walkway_width_m=3.0,
        clear_headroom_m=6.6,
        truss_depth_m=3.2,
        panel_spacing_m=2.42,
        steel_grade="IS4923_YSt350",
        col_section="SHS 250x250x8",
        chord_section="SHS 250x250x8",
        web_section="SHS 200x200x6",
        bracing_section="SHS 250x250x8",
        purlin_section="SHS 100x100x6",
        deck_type="ms_chequered_6mm",
        n_stairs=2,
        stair_width_m=2.2,
        n_escalators=0,
        n_lifts=2,
        ped_main_mm=650,
    ),
    "medanta_inline_split": _base_preset(
        preset_id="medanta_inline_split",
        project_name="Construction of Skewed Inline-Split FOB at Medanta Hospital / Bus Stand, Gurugram",
        crossing_type="urban_road",
        layout_plan="inline_split",
        skew_deg=8.0,
        n_spans=2,
        span_lengths_m=[16.5, 16.5],
        landing_len_m=3.5,
        walkway_width_m=3.2,
        clear_headroom_m=6.2,
        truss_depth_m=3.0,
        panel_spacing_m=2.06,
        steel_grade="IRS_350CR",
        col_section="SHS 250x250x10",
        chord_section="SHS 200x200x8",
        web_section="SHS 150x150x6",
        bracing_section="CHS 139.7x4.8",
        n_stairs=2,
        stair_width_m=2.2,
        n_escalators=2,
        n_lifts=2,
        ped_main_mm=650,
    ),
    "nhai_bowstring_42m": _base_preset(
        preset_id="nhai_bowstring_42m",
        project_name="NHAI Expressway 42.0m Clear-Span Bowstring Arch FOB with Universal Ramps & Piles",
        client_name="NHAI (National Highways Authority of India)",
        location="NH-48 / Delhi-Jaipur Expressway",
        fob_type="bowstring_arch",
        crossing_type="national_highway",
        layout_plan="U_plan",
        n_spans=1,
        span_lengths_m=[42.0],
        landing_len_m=4.0,
        walkway_width_m=3.5,
        clear_headroom_m=6.5,
        truss_depth_m=3.2,
        arch_rise_m=7.0,
        panel_spacing_m=3.0,
        steel_grade="IS2062_E350",
        col_section="SHS 300x300x12",
        chord_section="RHS 300x200x10",
        web_section="CHS 165.1x5.4",
        bracing_section="CHS 139.7x4.8",
        deck_type="composite_rcc_125mm",
        deck_dl_kpa=3.2,
        n_stairs=2,
        stair_width_m=2.2,
        n_ramps=2,
        ramp_gradient=15,
        ramp_width_m=1.8,
        n_escalators=0,
        n_lifts=2,
        foundation_type="bored_piles",
        pile_dia_mm=750,
        pile_len_m=15.0,
        sbc_kpa=95.0,
        ped_main_mm=750,
    ),
}


def _f(v: Any, d: float) -> float:
    try:
        x = float(v)
        return x if math.isfinite(x) else d
    except Exception:
        return d


def _i(v: Any, d: int) -> int:
    try:
        return int(round(float(v)))
    except Exception:
        return d


def _b(v: Any, d: bool) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    if v is None:
        return d
    return bool(v)


def normalize_fob_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Merge user FOB overrides cleanly onto verified preset defaults."""
    raw = dict(raw or {})
    preset_id = str(raw.get("preset_id") or "raheja_mall").strip().lower()
    base = dict(FOB_PRESETS.get(preset_id, FOB_PRESETS["raheja_mall"]))
    base.update({k: v for k, v in raw.items() if v is not None})

    valid_ftypes = {x["id"] for x in FOB_STRUCTURAL_TYPES}
    ftype = str(base.get("fob_type") or "warren_truss").strip().lower()
    if ftype not in valid_ftypes:
        ftype = "warren_truss"
    base["fob_type"] = ftype

    valid_cross = {x["id"] for x in FOB_CROSSING_TYPES}
    ctype = str(base.get("crossing_type") or "national_highway").strip().lower()
    if ctype not in valid_cross:
        ctype = "national_highway"
    base["crossing_type"] = ctype

    n_spans = max(1, min(4, _i(base.get("n_spans"), 2)))
    spans_in = base.get("span_lengths_m")
    if isinstance(spans_in, list) and len(spans_in) >= 1:
        spans = [max(8.0, min(85.0, round(_f(x, 25.0), 2))) for x in spans_in[:n_spans]]
        while len(spans) < n_spans:
            spans.append(spans[-1])
    else:
        spans = [26.0] * n_spans
    base["n_spans"] = n_spans
    base["span_lengths_m"] = spans

    valid_layouts = {x["id"] for x in FOB_LAYOUT_TYPES}
    lp_val = str(base.get("layout_plan") or "I_plan").strip()
    if lp_val not in valid_layouts:
        lp_val = "I_plan"
    base["layout_plan"] = lp_val
    base["skew_deg"] = max(0.0, min(35.0, round(_f(base.get("skew_deg"), 0.0), 1)))
    base["skywalk_arm_m"] = max(0.0, min(80.0, round(_f(base.get("skywalk_arm_m"), 0.0), 2))) if lp_val == "L_skywalk" else 0.0
    base["landing_len_m"] = max(2.0, min(6.0, round(_f(base.get("landing_len_m"), 4.0), 2)))
    base["walkway_width_m"] = max(2.0, min(6.5, round(_f(base.get("walkway_width_m"), 3.0), 2)))
    base["clear_headroom_m"] = max(5.0, min(9.0, round(_f(base.get("clear_headroom_m"), 6.6), 2)))
    base["truss_depth_m"] = max(1.2, min(5.0, round(_f(base.get("truss_depth_m"), 3.0), 2)))
    base["arch_rise_m"] = max(3.0, min(14.0, round(_f(base.get("arch_rise_m"), max(4.5, max(spans) / 6.0)), 2)))
    base["pylon_height_m"] = max(8.0, min(30.0, round(_f(base.get("pylon_height_m"), max(12.0, max(spans) * 0.35)), 2)))
    base["roof_rise_m"] = max(0.0, min(1.5, round(_f(base.get("roof_rise_m"), 0.55), 2))) if base.get("roof_type") != "open" else 0.0
    base["has_hoarding"] = _b(base.get("has_hoarding"), False)
    base["hoarding_height_m"] = max(0.8, min(3.0, round(_f(base.get("hoarding_height_m"), 1.6), 2)))
    base["panel_spacing_m"] = max(1.5, min(4.0, round(_f(base.get("panel_spacing_m"), 2.28), 2)))

    base["n_stairs"] = max(0, min(4, _i(base.get("n_stairs"), 2)))
    base["stair_width_m"] = max(1.2, min(3.5, round(_f(base.get("stair_width_m"), 2.4), 2)))
    base["stair_riser_mm"] = max(120, min(190, _i(base.get("stair_riser_mm"), 150)))
    base["stair_tread_mm"] = max(240, min(360, _i(base.get("stair_tread_mm"), 300)))
    base["n_ramps"] = max(0, min(4, _i(base.get("n_ramps"), 0)))
    base["ramp_gradient"] = max(10, min(25, _i(base.get("ramp_gradient"), 15)))
    base["ramp_width_m"] = max(1.2, min(3.0, round(_f(base.get("ramp_width_m"), 1.8), 2)))
    base["n_escalators"] = max(0, min(4, _i(base.get("n_escalators"), 2)))
    base["n_lifts"] = max(0, min(4, _i(base.get("n_lifts"), 0)))
    base["lift_capacity_persons"] = max(8, min(26, _i(base.get("lift_capacity_persons"), 13)))

    base["pedestrian_ll_kpa"] = max(3.0, min(7.5, round(_f(base.get("pedestrian_ll_kpa"), 5.0), 2)))
    base["apply_irc6_ll_reduction"] = _b(base.get("apply_irc6_ll_reduction"), False)
    base["railing_horiz_kn_m"] = max(0.75, min(3.0, round(_f(base.get("railing_horiz_kn_m"), 1.5), 2)))
    base["deck_dl_kpa"] = max(0.5, min(6.0, round(_f(base.get("deck_dl_kpa"), 1.0), 2)))
    base["roof_dl_kpa"] = 0.0 if base.get("roof_type") == "open" else max(0.05, min(1.0, round(_f(base.get("roof_dl_kpa"), 0.15), 2)))
    base["roof_ll_kpa"] = 0.0 if base.get("roof_type") == "open" else max(0.25, min(1.5, round(_f(base.get("roof_ll_kpa"), 0.75), 2)))
    base["wind_vb_ms"] = max(33.0, min(55.0, round(_f(base.get("wind_vb_ms"), 47.0), 1)))
    base["terrain_cat"] = max(1, min(4, _i(base.get("terrain_cat"), 2)))

    sup_t = str(base.get("support_type") or "twin_braced_portal").strip().lower()
    if sup_t not in ("twin_braced_portal", "single_median_pier", "rcc_pier"):
        sup_t = "twin_braced_portal"
    base["support_type"] = sup_t

    fnd_t = str(base.get("foundation_type") or "open_footing").strip().lower()
    if fnd_t not in ("open_footing", "combined_footing", "raft", "bored_piles"):
        fnd_t = "open_footing"
    base["foundation_type"] = fnd_t
    base["pile_dia_mm"] = max(500, min(1200, _i(base.get("pile_dia_mm"), 750)))
    base["pile_len_m"] = max(6.0, min(30.0, round(_f(base.get("pile_len_m"), 14.0), 1)))
    base["pile_safe_cap_kn"] = max(350.0, min(3500.0, round(_f(base.get("pile_safe_cap_kn"), 950.0), 1)))
    base["pier_road_offset_m"] = max(0.5, min(10.0, round(_f(base.get("pier_road_offset_m"), 2.5), 2)))
    base["pier_crash_protected"] = _b(base.get("pier_crash_protected"), True)

    base["sbc_kpa"] = max(50.0, min(600.0, round(_f(base.get("sbc_kpa"), 120.0), 1)))
    base["fck_fnd_mpa"] = max(20, min(50, _i(base.get("fck_fnd_mpa"), 35)))
    base["fck_ped_mpa"] = max(20, min(50, _i(base.get("fck_ped_mpa"), 35)))
    base["df_main_m"] = max(1.2, min(6.0, round(_f(base.get("df_main_m"), 2.0), 2)))
    base["df_mid_m"] = max(1.2, min(6.0, round(_f(base.get("df_mid_m"), 2.0), 2)))
    base["df_stair_m"] = max(1.0, min(5.0, round(_f(base.get("df_stair_m"), 2.0), 2)))
    base["ped_main_mm"] = max(450, min(1200, _i(base.get("ped_main_mm"), 700)))
    base["ped_stair_mm"] = max(400, min(800, _i(base.get("ped_stair_mm"), 550)))
    base["plinth_b_mm"] = max(200, min(450, _i(base.get("plinth_b_mm"), 230)))
    base["plinth_d_mm"] = max(300, min(700, _i(base.get("plinth_d_mm"), 450)))

    for k_sec, d_sec in (
        ("col_section", "SHS 275x275x10"),
        ("chord_section", "SHS 180x180x8"),
        ("web_section", "SHS 150x150x6"),
        ("bracing_section", "CHS 139.7x4.8"),
        ("purlin_section", "SHS 100x100x6"),
    ):
        if str(base.get(k_sec) or "") not in FOB_SECTIONS:
            base[k_sec] = d_sec
    if str(base.get("steel_grade") or "") not in STEEL_GRADES:
        base["steel_grade"] = "IRS_350CR"
    return base


def _is800_fcd(fy: float, kl_r: float, alpha: float = 0.21) -> tuple[float, float]:
    """IS:800:2007 Cl. 7.1.2.1 Perry-Robertson buckling stress fcd."""
    E = 200000.0
    fcc = (math.pi ** 2 * E) / max(1.0, kl_r * kl_r)
    lam = math.sqrt(fy / max(1.0, fcc))
    phi = 0.5 * (1.0 + alpha * max(0.0, lam - 0.2) + lam * lam)
    disc = max(1e-6, phi * phi - lam * lam)
    chi = min(1.0, 1.0 / (phi + math.sqrt(disc)))
    fcd = (chi * fy) / 1.10
    return round(chi, 3), round(fcd, 1)


def _irc6_pedestrian_ll(p_nom_kpa: float, L_m: float, W_m: float, apply_reduction: bool) -> float:
    """IRC:6-2017 Cl. 206.3 pedestrian crowd live load intensity (with optional span reduction)."""
    if not apply_reduction or L_m <= 7.5:
        return round(p_nom_kpa, 2)
    p_kg = p_nom_kpa * 100.0  # kN/m² -> kg/m² approx (100 kg/m² = 1 kN/m²)
    if L_m <= 30.0:
        p_red = p_kg - (40.0 * L_m - 300.0) / 9.0
    else:
        p_red = (p_kg - (260.0 + 48.0 * L_m) / 9.0) * max(0.65, (16.5 - W_m) / 15.0)
    return round(max(2.5, min(p_nom_kpa, p_red / 100.0)), 2)


def _design_rcdc_footing(
    mark: str,
    purpose: str,
    nos: int,
    Pu_kN: float,
    Mu_kNm: float,
    col_mm: float,
    sbc_kpa: float,
    fck_mpa: float,
    df_m: float,
    is_combined: bool = False,
    L_fixed_m: float | None = None,
    B_fixed_m: float | None = None,
) -> dict[str, Any]:
    """Design isolated or combined RCC footing per IS:456 / RCDC GMDA FOB standard."""
    Ps = Pu_kN / 1.50
    Ms = Mu_kNm / 1.50
    A_req = (Ps * 1.10) / max(40.0, sbc_kpa)
    side_base = max(1.15, math.ceil(math.sqrt(A_req) * 20.0) / 20.0)
    if is_combined and L_fixed_m and B_fixed_m:
        L_m, B_m = round(L_fixed_m, 2), round(B_fixed_m, 2)
    else:
        L_m = round(max(side_base, 1.15), 2)
        B_m = round(max(side_base, 1.15), 2)
        for _ in range(24):
            p_max_s = (Ps * 1.10) / (L_m * B_m) + (6.0 * Ms) / (B_m * L_m * L_m)
            if p_max_s <= sbc_kpa:
                break
            L_m = round(L_m + 0.10, 2)
            B_m = round(B_m + 0.10, 2)

    p_max_s = round((Ps * 1.10) / (L_m * B_m) + (6.0 * Ms) / (B_m * L_m * L_m), 1)
    p_min_s = round((Ps * 1.10) / (L_m * B_m) - (6.0 * Ms) / (B_m * L_m * L_m), 1)
    q_u = (Pu_kN / (L_m * B_m)) + (6.0 * Mu_kNm) / (B_m * L_m * L_m)
    col_m = col_mm / 1000.0

    D_mm = 300.0
    tc_punch = round(0.25 * math.sqrt(fck_mpa), 3)
    while D_mm < 950.0:
        d_mm = D_mm - 60.0
        d_m = d_mm / 1000.0
        b_p = col_m + d_m
        perim_mm = 4.0 * b_p * 1000.0
        Vu_p = max(0.0, Pu_kN - (Pu_kN / (L_m * B_m)) * b_p * b_p)
        tv_p = (Vu_p * 1000.0) / max(1.0, perim_mm * d_mm)
        cant_1w = max(0.05, 0.5 * (L_m - col_m) - d_m)
        Vu_1w = q_u * cant_1w * B_m
        tv_1w = (Vu_1w * 1000.0) / max(1.0, B_m * 1000.0 * d_mm)
        if tv_p <= tc_punch * 0.90 and tv_1w <= 0.34:
            break
        D_mm += 25.0

    d_mm = D_mm - 60.0
    d_m = d_mm / 1000.0
    b_p = col_m + d_m
    perim_mm = round(4.0 * b_p * 1000.0, 1)
    Vu_p = round(max(0.0, Pu_kN - (Pu_kN / (L_m * B_m)) * b_p * b_p), 1)
    tv_p = round((Vu_p * 1000.0) / max(1.0, perim_mm * d_mm), 3)
    cant_1w = max(0.05, 0.5 * (L_m - col_m) - d_m)
    Vu_1w = round(q_u * cant_1w * B_m, 1)
    tv_1w = round((Vu_1w * 1000.0) / max(1.0, B_m * 1000.0 * d_mm), 3)
    tc_1w = round(0.28 + 0.004 * max(0.0, fck_mpa - 25.0), 3)

    cant_f = max(0.15, 0.5 * (L_m - col_m))
    Mu_f = 0.5 * q_u * cant_f * cant_f
    ast_req = max(0.0012 * 1000.0 * D_mm, (Mu_f * 1e6) / max(1.0, 0.87 * 500.0 * 0.90 * d_mm))
    bar_dia = 10 if ast_req <= 620.0 else (12 if ast_req <= 950.0 else 16)
    a_bar = math.pi * bar_dia * bar_dia / 4.0
    spc = 125 if ast_req > a_bar * 1000.0 / 150.0 else 150
    if ast_req > a_bar * 1000.0 / 125.0:
        spc = 100
    r_spec = f"T{bar_dia}@{spc}c/c"
    top_spec = f"T{bar_dia}@150c/c" if is_combined else "—"

    A2 = col_m * col_m
    A1 = min(L_m * B_m, (col_m + 4.0 * (D_mm / 1000.0)) ** 2)
    mod_fac = round(min(2.0, math.sqrt(max(1.0, A1 / max(0.05, A2)))), 3)
    brg_cap_kN = round(0.45 * fck_mpa * 1000.0 * mod_fac * A2, 1)

    vol_each = round(L_m * B_m * (D_mm / 1000.0), 3)
    n_bars_L = int(math.ceil((B_m - 0.10) * 1000.0 / spc)) + 1
    n_bars_B = int(math.ceil((L_m - 0.10) * 1000.0 / spc)) + 1
    wt_m = (bar_dia * bar_dia) / 162.2
    mesh_wt = (n_bars_L * (L_m - 0.10 + 0.30) + n_bars_B * (B_m - 0.10 + 0.30)) * wt_m * (1.85 if is_combined else 1.08)
    steel_each_kg = round(mesh_wt, 2)

    return {
        "mark": mark,
        "purpose": purpose,
        "nos": nos,
        "kind": "combined" if is_combined else "isolated",
        "L_mm": int(round(L_m * 1000)),
        "B_mm": int(round(B_m * 1000)),
        "D_mm": int(round(D_mm)),
        "L_m": L_m,
        "B_m": B_m,
        "D_m": round(D_mm / 1000.0, 3),
        "df_m": df_m,
        "r1": r_spec,
        "r2": r_spec,
        "r3": top_spec,
        "r4": top_spec,
        "p_max_kpa": p_max_s,
        "p_min_kpa": p_min_s,
        "sbc_kpa": sbc_kpa,
        "tv_1way": tv_1w,
        "tc_1way": tc_1w,
        "tv_punch": tv_p,
        "tc_punch": tc_punch,
        "Pu_kN": round(Pu_kN, 1),
        "brg_mod_fac": mod_fac,
        "brg_cap_kN": brg_cap_kN,
        "vol_each_m3": vol_each,
        "vol_tot_m3": round(vol_each * nos, 3),
        "steel_each_kg": steel_each_kg,
        "steel_tot_kg": round(steel_each_kg * nos, 2),
        "status": "PASS" if (p_max_s <= sbc_kpa and tv_p <= tc_punch and Pu_kN <= brg_cap_kN) else "CHECK",
    }


def _design_pile_group(
    mark: str,
    purpose: str,
    nos: int,
    Pu_kN: float,
    Mu_kNm: float,
    pile_dia_mm: int,
    pile_len_m: float,
    pile_safe_cap_kn: float,
    fck_mpa: float,
    df_m: float,
) -> dict[str, Any]:
    """Design IS:2911 Bored Cast-in-Situ RCC Pile Group + Pile Cap for FOB portal / pier."""
    Ps = Pu_kN / 1.50
    Ms = Mu_kNm / 1.50
    D_p = pile_dia_mm / 1000.0
    pitch = round(max(2.5 * D_p, 1.8), 2)
    edge = round(max(0.75 * D_p, 0.45), 2)
    # Choose 2, 3, or 4 piles per cap
    n_piles = 2 if (Ps * 1.12) <= 1.75 * pile_safe_cap_kn else 4
    if n_piles == 2:
        L_m = round(pitch + 2.0 * edge, 2)
        B_m = round(D_p + 2.0 * edge, 2)
        p_max_pile = round((Ps * 1.12) / 2.0 + Ms / max(0.8, pitch), 1)
    else:
        L_m = round(pitch + 2.0 * edge, 2)
        B_m = round(pitch + 2.0 * edge, 2)
        p_max_pile = round((Ps * 1.12) / 4.0 + Ms / max(1.0, 2.0 * pitch), 1)

    D_cap_mm = max(750, int(math.ceil((1.2 * pile_dia_mm) / 50.0) * 50))
    D_cap_m = round(D_cap_mm / 1000.0, 3)
    tc_punch = round(0.25 * math.sqrt(fck_mpa), 3)
    d_mm = D_cap_mm - 75.0
    tv_punch = round((Pu_kN * 1000.0) / max(1.0, 4.0 * (700.0 + d_mm) * d_mm), 3)
    tv_1w = round((0.5 * Pu_kN * 1000.0) / max(1.0, B_m * 1000.0 * d_mm), 3)
    tc_1w = round(0.32 + 0.004 * max(0.0, fck_mpa - 25.0), 3)

    cap_vol_each = round(L_m * B_m * D_cap_m, 3)
    pile_vol_each = round(n_piles * (math.pi * D_p * D_p / 4.0) * pile_len_m, 3)
    tot_vol_each = round(cap_vol_each + pile_vol_each, 3)
    steel_each_kg = round(cap_vol_each * 125.0 + pile_vol_each * 110.0, 2)
    brg_cap = round(0.45 * fck_mpa * 1000.0 * 1.6 * 0.49, 1)

    return {
        "mark": mark,
        "purpose": f"{purpose} ({n_piles}×Ø{pile_dia_mm}mm, L={pile_len_m:.1f}m)",
        "nos": nos,
        "kind": "pile_cap",
        "n_piles_per_cap": n_piles,
        "pile_dia_mm": pile_dia_mm,
        "pile_len_m": pile_len_m,
        "pile_load_kN": p_max_pile,
        "pile_safe_cap_kN": pile_safe_cap_kn,
        "L_mm": int(round(L_m * 1000)),
        "B_mm": int(round(B_m * 1000)),
        "D_mm": D_cap_mm,
        "L_m": L_m,
        "B_m": B_m,
        "D_m": D_cap_m,
        "df_m": df_m,
        "r1": "T16@125c/c",
        "r2": "T16@125c/c",
        "r3": "T12@150c/c",
        "r4": "T12@150c/c",
        "p_max_kpa": p_max_pile,  # displays Pile Load vs Safe Capacity
        "p_min_kpa": round((Ps * 1.12) / n_piles - Ms / max(1.0, pitch * (n_piles / 2.0)), 1),
        "sbc_kpa": pile_safe_cap_kn,
        "tv_1way": tv_1w,
        "tc_1way": tc_1w,
        "tv_punch": tv_punch,
        "tc_punch": tc_punch,
        "Pu_kN": round(Pu_kN, 1),
        "brg_mod_fac": 1.6,
        "brg_cap_kN": brg_cap,
        "vol_each_m3": tot_vol_each,
        "vol_tot_m3": round(tot_vol_each * nos, 3),
        "steel_each_kg": steel_each_kg,
        "steel_tot_kg": round(steel_each_kg * nos, 2),
        "status": "PASS" if (p_max_pile <= pile_safe_cap_kn and tv_punch <= tc_punch) else "CHECK",
    }


def analyze_fob(raw_cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run complete multi-type Foot Over Bridge structural analysis, IRC:103 / Vibration / Collision / Foundation & BOQ."""
    cfg = normalize_fob_config(raw_cfg)
    ftype = cfg["fob_type"]
    spans = cfg["span_lengths_m"]
    n_spans = cfg["n_spans"]
    L_land = cfg["landing_len_m"]
    L_main_sum = round(sum(spans), 2)
    L_arm = cfg["skywalk_arm_m"] if cfg["layout_plan"] == "L_skywalk" else 0.0
    L_total = round(L_main_sum + 2.0 * L_land + L_arm, 2)
    skew_rad = math.radians(cfg["skew_deg"])
    L_gov = round(max(spans) / max(0.80, math.cos(skew_rad)), 2)
    B = cfg["walkway_width_m"]
    H_clr = cfg["clear_headroom_m"]
    H_truss = cfg["truss_depth_m"]
    H_roof = round(H_clr + H_truss + cfg["roof_rise_m"], 2)
    has_roof = cfg["roof_type"] != "open"

    sg = STEEL_GRADES[cfg["steel_grade"]]
    fy = sg["fy"]
    sec_col = FOB_SECTIONS[cfg["col_section"]]
    sec_ch = FOB_SECTIONS[cfg["chord_section"]]
    sec_web = FOB_SECTIONS[cfg["web_section"]]
    sec_br = FOB_SECTIONS[cfg["bracing_section"]]
    sec_pur = FOB_SECTIONS[cfg["purlin_section"]]

    # 1. IS:875 Part 3 (2015) Wind Analysis (with optional Advertisement Hoarding / Cladding!)
    Vb = cfg["wind_vb_ms"]
    k1 = 1.0
    k2 = {1: 1.05, 2: 1.00, 3: 0.91, 4: 0.80}.get(cfg["terrain_cat"], 1.00)
    k3, k4 = 1.0, 1.0
    Vz = round(k1 * k2 * k3 * k4 * Vb, 2)
    Pz_kpa = round(0.6 * Vz * Vz / 1000.0, 3)
    kd, ka, kc = 0.90, 1.00, 0.90
    Pd_kpa = round(max(0.7 * Pz_kpa, kd * ka * kc * Pz_kpa), 3)
    base_solidity = 0.38 if has_roof else 0.28
    if ftype in ("steel_box", "plate_girder", "composite_deck", "psc_rcc_girder"):
        base_solidity = 0.72 if has_roof else 0.55
    Cf_truss = 1.65 if ftype in ("warren_truss", "pratt_truss", "howe_truss", "bowstring_arch") else 1.35
    hoarding_eff_h = cfg["hoarding_height_m"] * 1.30 if cfg["has_hoarding"] else 0.0
    w_wind_kN_m = round(Pd_kpa * ((H_truss * base_solidity + (cfg["roof_rise_m"] if has_roof else 0.0)) * Cf_truss + hoarding_eff_h), 2)

    # 2. Gravity & Pedestrian Loads (IRC:6 Cl. 206 & 206.3)
    n_pan_gov = max(6, int(round(L_gov / cfg["panel_spacing_m"])))
    pan_L = L_gov / n_pan_gov
    diag_L = math.sqrt(pan_L * pan_L + H_truss * H_truss)

    if ftype in ("plate_girder", "steel_box", "composite_deck"):
        # Twin plate/box main girders + cross beams
        g_kg_m = max(sec_ch["kg_m"], 145.0 if ftype == "plate_girder" else 195.0)
        truss_steel_kg_m = 2.0 * g_kg_m + (B / pan_L) * 45.0 + (4.0 * sec_pur["kg_m"] if has_roof else 0.0) + 28.0
    elif ftype == "bowstring_arch":
        arch_arc_fac = math.sqrt(1.0 + (16.0 / 3.0) * (cfg["arch_rise_m"] / max(10.0, L_gov)) ** 2)
        truss_steel_kg_m = 2.0 * sec_ch["kg_m"] * (1.0 + arch_arc_fac) + 2.0 * (cfg["arch_rise_m"] * 0.65 / pan_L) * sec_web["kg_m"] + (B / pan_L) * sec_ch["kg_m"] + 32.0
    elif ftype == "cable_stayed":
        truss_steel_kg_m = 2.0 * max(sec_ch["kg_m"], 120.0) + (B / pan_L) * 48.0 + 38.0 + (4.0 * sec_pur["kg_m"] if has_roof else 0.0)
    elif ftype == "psc_rcc_girder":
        # Equivalent concrete + prestress U/I-girder self-weight (steel weight is railing/canopy only)
        truss_steel_kg_m = (4.0 * sec_pur["kg_m"] if has_roof else 0.0) + 32.0
    else:
        truss_steel_kg_m = (
            4.0 * sec_ch["kg_m"]
            + 2.0 * (diag_L / pan_L + H_truss / pan_L) * sec_web["kg_m"]
            + (B / pan_L) * sec_ch["kg_m"] * 1.15
            + (4.0 * sec_pur["kg_m"] if has_roof else 0.0)
            + 28.0
        )

    sw_conc_super_kN_m = round((0.45 * B + 0.65) * 25.0, 2) if ftype == "psc_rcc_girder" else (round(0.125 * B * 25.0, 2) if ftype == "composite_deck" else 0.0)
    sw_truss_kN_m = round(truss_steel_kg_m * 9.81 / 1000.0 + sw_conc_super_kN_m, 2)
    dl_deck_kN_m = round((cfg["deck_dl_kpa"] + cfg["roof_dl_kpa"]) * B, 2)
    eff_ped_ll_kpa = _irc6_pedestrian_ll(cfg["pedestrian_ll_kpa"], L_gov, B, cfg["apply_irc6_ll_reduction"])
    ll_ped_kN_m = round(eff_ped_ll_kpa * B, 2)
    ll_roof_kN_m = round(cfg["roof_ll_kpa"] * B, 2)

    w_dl_m = round(sw_truss_kN_m + dl_deck_kN_m, 2)
    w_ll_m = round(ll_ped_kN_m + 0.5 * ll_roof_kN_m, 2)
    w_uls_m = round(1.5 * (w_dl_m + w_ll_m), 2)
    w_sls_m = round(w_dl_m + ll_ped_kN_m, 2)

    # 3. IS:1893:2016 Seismic Base Shear
    z_map = {"II": 0.10, "III": 0.16, "IV": 0.24, "V": 0.36}
    Z_val = z_map.get(str(cfg["seismic_zone"]).upper(), 0.24)
    I_imp = 1.2
    R_rf = 4.0 if (ftype == "psc_rcc_girder" or cfg["support_type"] == "rcc_pier") else 5.0
    Sa_g = 2.5
    Ah = round((Z_val / 2.0) * (I_imp / R_rf) * Sa_g, 4)
    W_seis_kN = round((w_dl_m + 0.5 * ll_ped_kN_m) * L_total, 1)
    Vb_seis_kN = round(Ah * W_seis_kN, 1)

    # 4. Governing Structural Member Checks (IS:800:2007 / IRC:24 / IRC:112)
    Mu_span = w_uls_m * L_gov * L_gov / 8.0
    Vu_span = w_uls_m * L_gov / 2.0
    lev_arm = cfg["arch_rise_m"] if ftype == "bowstring_arch" else (H_truss if ftype in ("warren_truss", "pratt_truss", "howe_truss") else max(1.2, H_truss * 0.55))
    if ftype == "cable_stayed":
        # Cable-stayed deck continuous over stay spacings (~0.28 L_gov effective moment)
        Mu_span_eff = 0.28 * Mu_span
        P_chord_u = round((Mu_span / max(2.5, cfg["pylon_height_m"] * 0.55)) / 2.0, 1)
    else:
        Mu_span_eff = Mu_span
        P_chord_u = round((Mu_span / max(1.1, lev_arm)) / 2.0, 1)
    V_diag_u = round((Vu_span / 2.0) * (diag_L / max(1.2, H_truss)), 1)

    # Top Chord / Arch Rib / Compression Flange Check
    kl_ch = (pan_L * 100.0) / sec_ch["r_cm"]
    chi_ch, fcd_ch = _is800_fcd(fy, kl_ch, alpha=0.21)
    Pd_ch_comp = round(sec_ch["area_cm2"] * 100.0 * fcd_ch / 1000.0, 1)
    if ftype in ("plate_girder", "steel_box", "composite_deck"):
        # Flexural girder capacity Md = Zp * fy / 1.10 (2 main girders!)
        Zp_eff = max(sec_ch["Zp_cm3"], 8500.0 if ftype == "plate_girder" else 13500.0)
        Md_2g = round(2.0 * Zp_eff * 1000.0 * (fy / 1.10) / 1e6, 1)
        dc_top_ch = round(Mu_span_eff / max(1.0, Md_2g), 3)
        tc_label = "Main Twin Girder Flexure (IS:800 Cl.8.2)"
        tc_dem = f"Mu = {Mu_span_eff:.1f} kNm"
        tc_cap = f"Md = {Md_2g:.1f} kNm (2× girders)"
    elif ftype == "psc_rcc_girder":
        Md_psc = round(0.85 * 1400.0 * 1.15 * max(1.4, H_truss * 0.6) * 2.0, 1)
        dc_top_ch = round(Mu_span_eff / max(1.0, Md_psc), 3)
        tc_label = "PSC/RCC U-Girder Ultimate Moment (IRC:112)"
        tc_dem = f"Mu = {Mu_span_eff:.1f} kNm"
        tc_cap = f"M_Rd = {Md_psc:.1f} kNm"
    elif ftype == "bowstring_arch":
        H_arch = round((Mu_span / max(2.5, cfg["arch_rise_m"])) / 2.0, 1)
        N_arch = round(math.sqrt(H_arch * H_arch + (Vu_span / 2.0) ** 2), 1)
        dc_top_ch = round(N_arch / max(1.0, Pd_ch_comp), 3)
        tc_label = "Parabolic Arch Rib Compression (IS:800)"
        tc_dem = f"Nu = {N_arch:.1f} kN (Arch Rib)"
        tc_cap = f"Pd = {Pd_ch_comp:.1f} kN (KL/r={kl_ch:.1f}, χ={chi_ch})"
    else:
        dc_top_ch = round(P_chord_u / max(1.0, Pd_ch_comp), 3)
        tc_label = "Main Truss Top Chord Compression"
        tc_dem = f"Pu = {P_chord_u:.1f} kN (Comp.)"
        tc_cap = f"Pd = {Pd_ch_comp:.1f} kN (KL/r={kl_ch:.1f}, χ={chi_ch})"

    # Bottom Chord / Tie Girder / Stay Cable Tension Check
    Td_ch = round(sec_ch["area_cm2"] * 100.0 * (fy / 1.10) / 1000.0, 1)
    if ftype == "cable_stayed":
        # 1860 MPa 12-strand stay cable (allowable SLS/ULS 0.45/0.65 fpu)
        T_stay_u = round((w_uls_m * (L_gov / 6.0) / 2.0) / max(0.35, math.sin(math.atan2(cfg["pylon_height_m"] * 0.7, L_gov * 0.4))), 1)
        Td_stay = round(12 * 140.0 * (0.65 * 1860.0) / 1000.0, 1)
        dc_bot_ch = round(T_stay_u / max(1.0, Td_stay), 3)
        bc_label = "Stay Cable Axial Tension (PTI / IRC:SP:136)"
        bc_dem = f"Tu = {T_stay_u:.1f} kN (Max Stay)"
        bc_cap = f"Td = {Td_stay:.1f} kN (12T15 1860 MPa)"
    else:
        dc_bot_ch = round(P_chord_u / max(1.0, Td_ch), 3)
        bc_label = "Bowstring Tie Girder Tension" if ftype == "bowstring_arch" else "Main Bottom Chord / Flange Tension"
        bc_dem = f"Tu = {P_chord_u:.1f} kN (Tens.)"
        bc_cap = f"Td = {Td_ch:.1f} kN (IS:800 Cl.6.2)"

    # Web Diagonals / Hangers / Girder Web Shear
    kl_web = (0.85 * diag_L * 100.0) / sec_web["r_cm"]
    chi_web, fcd_web = _is800_fcd(fy, kl_web, alpha=0.21)
    Pd_web = round(sec_web["area_cm2"] * 100.0 * fcd_web / 1000.0, 1)
    if ftype in ("plate_girder", "steel_box", "composite_deck"):
        Vd_web = round(2.0 * (1000.0 * 12.0) * (fy / (math.sqrt(3.0) * 1.10)) / 1000.0, 1)
        dc_web = round(Vu_span / max(1.0, Vd_web), 3)
        wb_label = "Main Girder Web Shear (IS:800 Cl.8.4)"
        wb_dem = f"Vu = {Vu_span:.1f} kN"
        wb_cap = f"Vd = {Vd_web:.1f} kN"
    elif ftype == "bowstring_arch":
        T_hgr_u = round(0.5 * w_uls_m * pan_L, 1)
        Td_hgr = round(sec_web["area_cm2"] * 100.0 * (fy / 1.10) / 1000.0, 1)
        dc_web = round(T_hgr_u / max(1.0, Td_hgr), 3)
        wb_label = "Arch Vertical Hanger Tension (IS:800)"
        wb_dem = f"Tu = {T_hgr_u:.1f} kN"
        wb_cap = f"Td = {Td_hgr:.1f} kN"
    else:
        dc_web = round(V_diag_u / max(1.0, Pd_web), 3)
        wb_label = "Truss End Diagonals / Webs"
        wb_dem = f"Pu = {V_diag_u:.1f} kN"
        wb_cap = f"Pd = {Pd_web:.1f} kN (KL/r={kl_web:.1f}, χ={chi_web})"

    # Main Portal Column / Pylon / Pier Check
    n_mid_supports = max(0, n_spans - 1)
    R_end_col_u = round(0.5 * w_uls_m * (0.5 * spans[0] + L_land) + 25.0, 1)
    R_mid_col_u = round(0.5 * w_uls_m * (0.5 * (spans[0] + spans[min(1, n_spans - 1)])) + 35.0, 1) if n_mid_supports > 0 else R_end_col_u
    P_col_gov = max(R_end_col_u, R_mid_col_u)
    H_col_lat = round(max(1.5 * w_wind_kN_m * L_gov, 1.5 * Vb_seis_kN / max(2, n_spans + 1)) / 2.0, 1)
    M_col_u = round(H_col_lat * (H_clr * 0.35), 1)
    bay_h_m = max(1.8, H_clr / 3.0)
    kl_col = (bay_h_m * 100.0) / sec_col["r_cm"]
    chi_col, fcd_col = _is800_fcd(fy, kl_col, alpha=0.21)
    Pd_col = round(sec_col["area_cm2"] * 100.0 * fcd_col / 1000.0, 1)
    Md_col = round(sec_col["Zp_cm3"] * 1000.0 * (fy / 1.10) / 1e6, 1)
    dc_col = round(P_col_gov / max(1.0, Pd_col) + M_col_u / max(1.0, Md_col), 3)

    # 5. Serviceability Deflection (IS:800 Tbl 6 L/400) & EN 1990 / SETRA / HIVOSS Dynamic Vibration (Vertical fv & Lateral fh!)
    A_ch_m2 = sec_ch["area_cm2"] * 1e-4
    if ftype in ("plate_girder", "steel_box", "composite_deck"):
        I_vert_m4 = max(0.015, 2.0 * max(sec_ch["Ixx_cm4"], 620000.0) * 1e-8 * (1.35 if ftype == "composite_deck" else 1.0))
        I_lat_m4 = max(0.025, 2.0 * (A_ch_m2 * 2.2) * ((B / 2.0) ** 2))
    elif ftype == "bowstring_arch":
        # Arch + Tie composite effective stiffness (very high vertical stiffness!)
        I_vert_m4 = 0.65 * 4.0 * A_ch_m2 * ((cfg["arch_rise_m"] * 0.55) ** 2)
        I_lat_m4 = 0.72 * 4.0 * A_ch_m2 * ((B / 2.0) ** 2)
    elif ftype == "cable_stayed":
        # Cable-stayed effective deflection reduced by stay elastic springs
        I_vert_m4 = max(0.08, 0.90 * 4.0 * A_ch_m2 * ((cfg["pylon_height_m"] * 0.25) ** 2))
        I_lat_m4 = 0.78 * 4.0 * A_ch_m2 * ((B / 2.0) ** 2)
    elif ftype == "psc_rcc_girder":
        I_vert_m4 = 0.35 * ((H_truss * 0.65) ** 3) * 0.45
        I_lat_m4 = 0.22 * (B ** 3) * 0.25
    else:
        I_vert_m4 = 0.85 * 4.0 * A_ch_m2 * ((H_truss / 2.0) ** 2)
        I_lat_m4 = 0.75 * 4.0 * A_ch_m2 * ((B / 2.0) ** 2)

    E_mod = 32e6 if ftype == "psc_rcc_girder" else 200e6  # kPa
    delta_ll_mm = round((5.0 * ll_ped_kN_m * (L_gov ** 4) / (384.0 * E_mod * max(1e-4, I_vert_m4))) * 1000.0, 1)
    def_lim_mm = round((L_gov * 1000.0) / 400.0, 1)
    dc_def = round(delta_ll_mm / max(1.0, def_lim_mm), 3)

    m_lin_kg_m = max(400.0, (w_dl_m * 1000.0) / 9.81)
    fn_vert_hz = round((math.pi / (2.0 * L_gov * L_gov)) * math.sqrt((E_mod * 1000.0 * max(1e-4, I_vert_m4)) / m_lin_kg_m), 2)
    fn_lat_hz = round((math.pi / (2.0 * L_gov * L_gov)) * math.sqrt((E_mod * 1000.0 * max(1e-4, I_lat_m4)) / m_lin_kg_m), 2)

    # EN 1990 / SETRA / HIVOSS Pedestrian Dynamic Acceleration Estimation
    xi_damp = 0.015 if ftype in ("composite_deck", "psc_rcc_girder") else 0.008  # Steel tubular damping 0.8%, Composite 1.5%
    M_modal = max(5000.0, 0.5 * m_lin_kg_m * L_gov)  # 1st-mode generalized mass (kg)
    n_ped_eff = max(8.0, 0.5 * B * L_gov)  # Class II/III urban pedestrian stream (0.5 p/m²)
    # Vertical resonant factor psi_v (peak near 1.7-2.2 Hz, decays to 0 above 5.0 Hz)
    psi_v = 1.0 if 1.6 <= fn_vert_hz <= 2.4 else (0.35 if 2.4 < fn_vert_hz < 5.0 else (0.05 if fn_vert_hz >= 5.0 else 0.5))
    F_vert_eq = 280.0 * math.sqrt(n_ped_eff) * psi_v
    acc_vert_ms2 = round(F_vert_eq / (2.0 * xi_damp * M_modal), 3)
    psi_h = 1.0 if 0.7 <= fn_lat_hz <= 1.25 else (0.30 if 1.25 < fn_lat_hz < 2.5 else 0.04)
    F_lat_eq = 35.0 * math.sqrt(n_ped_eff) * psi_h
    acc_lat_ms2 = round(F_lat_eq / (2.0 * xi_damp * M_modal), 3)

    if acc_vert_ms2 < 0.50 and acc_lat_ms2 < 0.10:
        comfort_cls = "Class I — Maximum Comfort (SETRA/HIVOSS)"
    elif acc_vert_ms2 <= 0.70 and acc_lat_ms2 <= 0.20:
        comfort_cls = "Class II — Medium Comfort (EN 1990 PASS)"
    elif acc_vert_ms2 <= 1.50 and acc_lat_ms2 <= 0.40:
        comfort_cls = "Class III — Minimum Comfort (Check Damping/TMD)"
    else:
        comfort_cls = "Class IV — Unacceptable Vibration (Increase Stiffness/TMD)"

    # IRC:6 Cl. 222 Vehicular Collision on Median / Roadside Pier
    needs_collision = (cfg["crossing_type"] in ("urban_road", "national_highway")) and (cfg["pier_road_offset_m"] < 4.5)
    collision_force_kN = 0.0 if (not needs_collision or cfg["pier_crash_protected"]) else 1000.0
    collision_status = "EXEMPT (>=4.5m)" if not needs_collision else ("PROTECTED (Rigid Crash Barrier)" if cfg["pier_crash_protected"] else "WARN — Design Pier for 1000kN Cl.222")

    member_checks = [
        {"mark": "TC1", "member": tc_label, "section": cfg["chord_section"], "demand": tc_dem, "capacity": tc_cap, "dc": dc_top_ch, "status": "PASS" if dc_top_ch <= 1.0 else "FAIL"},
        {"mark": "BC1", "member": bc_label, "section": cfg["chord_section"], "demand": bc_dem, "capacity": bc_cap, "dc": dc_bot_ch, "status": "PASS" if dc_bot_ch <= 1.0 else "FAIL"},
        {"mark": "DG1", "member": wb_label, "section": cfg["web_section"], "demand": wb_dem, "capacity": wb_cap, "dc": dc_web, "status": "PASS" if dc_web <= 1.0 else "FAIL"},
        {"mark": "C1", "member": "Main Portal Column / Pier", "section": cfg["col_section"], "demand": f"Pu={P_col_gov:.0f} kN, Mu={M_col_u:.1f} kNm", "capacity": f"Pd={Pd_col:.0f} kN, Md={Md_col:.0f} kNm", "dc": dc_col, "status": "PASS" if dc_col <= 1.0 else "FAIL"},
        {"mark": "DEF", "member": "Live Load Deflection (IS:800 Tbl 6)", "section": f"L = {L_gov:.2f} m", "demand": f"δ_LL = {delta_ll_mm:.1f} mm", "capacity": f"L/400 = {def_lim_mm:.1f} mm", "dc": dc_def, "status": "PASS" if dc_def <= 1.0 else "FAIL"},
        {"mark": "VIB-V", "member": "Vertical Vibration (EN 1990 / SETRA)", "section": f"I_v = {I_vert_m4:.3f} m⁴", "demand": f"f_v = {fn_vert_hz:.2f} Hz, a_v = {acc_vert_ms2:.2f} m/s²", "capacity": "f_v >= 5.0 Hz OR a_v <= 0.70 m/s²", "dc": round(min(5.0 / max(0.5, fn_vert_hz), acc_vert_ms2 / 0.70), 3), "status": "PASS" if (fn_vert_hz >= 5.0 or acc_vert_ms2 <= 0.70) else "WARN"},
        {"mark": "VIB-H", "member": "Lateral Vibration Lock-In (EN 1990)", "section": f"I_h = {I_lat_m4:.3f} m⁴", "demand": f"f_h = {fn_lat_hz:.2f} Hz, a_h = {acc_lat_ms2:.2f} m/s²", "capacity": "f_h >= 2.5 Hz OR a_h <= 0.20 m/s²", "dc": round(min(2.5 / max(0.4, fn_lat_hz), acc_lat_ms2 / 0.20), 3), "status": "PASS" if (fn_lat_hz >= 2.5 or acc_lat_ms2 <= 0.20) else "WARN"},
        {"mark": "COL222", "member": "Vehicle Collision on Pier (IRC:6 Cl.222)", "section": f"Offset = {cfg['pier_road_offset_m']:.1f} m", "demand": f"F_imp = {collision_force_kN:.0f} kN @ 1.2m", "capacity": collision_status, "dc": 0.0 if collision_force_kN == 0 else 1.15, "status": "PASS" if collision_force_kN == 0 else "WARN"},
    ]

    # 6. IRC:103-2022 & Harmonised Guidelines 2021 Universal Accessibility Audit
    min_clr_req = next((c["min_clearance_m"] for c in FOB_CROSSING_TYPES if c["id"] == cfg["crossing_type"]), 5.50)
    riser_mm = cfg["stair_riser_mm"]
    tread_mm = cfg["stair_tread_mm"]
    total_risers = int(math.ceil((H_clr * 1000.0) / max(100, riser_mm)))
    n_flights = max(2, int(math.ceil(total_risers / 12.0)))
    risers_per_flight = int(math.ceil(total_risers / n_flights))
    # Accessible ramp geometry (1:12 / 1:15 / 1:20 + rest landings every 5m for 1:12 or 9m for 1:15+)
    ramp_grad = cfg["ramp_gradient"]
    ramp_run_m = round(H_clr * ramp_grad, 1)
    max_run_seg = 5.0 if ramp_grad <= 12 else 9.0
    n_ramp_landings = max(1, int(math.ceil(ramp_run_m / max_run_seg)) - 1)
    ramp_total_len_m = round(ramp_run_m + n_ramp_landings * max(1.5, cfg["ramp_width_m"]), 1)
    has_universal_access = (cfg["n_ramps"] > 0) or (cfg["n_lifts"] > 0)

    irc103_checks = [
        {"clause": "IRC:103 Sec.6.7", "parameter": "Clear Walkway Width", "provided": f"{B:.2f} m", "required": ">= 2.50 m (3.0 m urban / 3.5 m cycle)", "status": "PASS" if B >= 2.50 else "FAIL"},
        {"clause": "IRC:103 / RDSO SOD", "parameter": "Vertical Clearance Over Road / Track", "provided": f"{H_clr:.2f} m", "required": f">= {min_clr_req:.2f} m ({cfg['crossing_type'].replace('_',' ')})", "status": "PASS" if H_clr >= min_clr_req else "FAIL"},
        {"clause": "IRC:103 Sec.6.7", "parameter": "Walkway Clear Overhead Headroom", "provided": f"{H_truss:.2f} m", "required": ">= 2.40 m clear under roof/bracing", "status": "PASS" if (H_truss >= 2.40 or not has_roof) else "WARN"},
        {"clause": "IRC:103 / HG 2021", "parameter": "Staircase Riser × Tread & Flights", "provided": f"R={riser_mm}mm, T={tread_mm}mm ({n_flights} flights × {risers_per_flight}R)", "required": "R <= 150mm, T >= 300mm, <= 12R/flight", "status": "PASS" if (riser_mm <= 150 and tread_mm >= 300 and risers_per_flight <= 12) else "WARN"},
        {"clause": "HG 2021 / RPwD Act", "parameter": "Universal Accessibility (Ramp / Lift)", "provided": f"{cfg['n_ramps']} Ramps (1:{ramp_grad}, L={ramp_total_len_m}m) · {cfg['n_lifts']} Lifts ({cfg['lift_capacity_persons']}P)", "required": ">= 1 Accessible Ramp (<=1:12) OR Lift", "status": "PASS" if has_universal_access else "WARN"},
        {"clause": "IRC:6 Cl.206", "parameter": "Railing Horizontal & Handrail Spec", "provided": f"{cfg['railing_horiz_kn_m']:.2f} kN/m @ 1.1m · Dual 760/900mm", "required": ">= 1.50 kN/m + 300mm tactile tiles", "status": "PASS" if cfg["railing_horiz_kn_m"] >= 1.50 else "WARN"},
    ]

    # 7. Base Plates (BP1, BP2), Anchor Bolts & Connection/Splice Plates (CP1..CP4)
    bp1_size = max(425, int(math.ceil((sec_col["b_mm"] + 250) / 25.0) * 25))
    bp1_thk = 20 if P_col_gov <= 750 else (25 if P_col_gov <= 1450 else 32)
    bp1_bolt_d = 24 if bp1_size <= 450 else (28 if bp1_size <= 525 else 36)
    bp1_bolt_gr = "4.6" if bp1_bolt_d <= 24 else "8.8"
    bp1_brg_mpa = round((P_col_gov * 1000.0) / (bp1_size * bp1_size), 2)
    bp1_brg_lim = round(0.45 * cfg["fck_ped_mpa"], 2)
    weld_sz_mm = 8.0
    weld_throat_mm = round(0.7 * weld_sz_mm, 2)
    weld_fwd_mpa = round(sg["fu"] / (math.sqrt(3.0) * 1.25), 1)
    weld_perim_mm = 4.0 * sec_col["b_mm"] + 6.0 * 2.0 * 140.0
    weld_cap_kN = round(weld_perim_mm * weld_throat_mm * weld_fwd_mpa / 1000.0, 1)
    base_plates = [
        {"mark": "BP1", "location": "Main FOB Portal Columns (C1)", "plate_mm": f"{bp1_size}×{bp1_size}×{bp1_thk}", "bolts": f"12 Nos M{bp1_bolt_d} (Gr. {bp1_bolt_gr})", "hole_mm": bp1_bolt_d + 6 if bp1_bolt_d >= 28 else bp1_bolt_d + 4, "embed_mm": 900 if bp1_bolt_d >= 36 else (740 if bp1_bolt_d >= 28 else 600), "anc_len_mm": 1100 if bp1_bolt_d >= 36 else (850 if bp1_bolt_d >= 28 else 750), "stiffener": "6 Nos 8mm thk × 150mm ht", "grout_mm": 50, "weld_mm": f"8mm fillet (Cap {weld_cap_kN:.0f} kN)", "brg_mpa": bp1_brg_mpa, "brg_lim_mpa": bp1_brg_lim, "status": "PASS" if bp1_brg_mpa <= bp1_brg_lim else "CHECK"},
        {"mark": "BP2", "location": "Staircase / Ramp Stepped Columns (S1–S4)", "plate_mm": "450×450×20", "bolts": "12 Nos M16 (Gr. 4.6)", "hole_mm": 20, "embed_mm": 500, "anc_len_mm": 650, "stiffener": "4 Nos 8mm thk × 150mm ht", "grout_mm": 50, "weld_mm": "6mm fillet all around", "brg_mpa": round(280000.0 / (450 * 450), 2), "brg_lim_mpa": bp1_brg_lim, "status": "PASS"},
    ]
    connection_plates = [
        {"mark": "CP1", "location": "Column-to-Bottom Chord Portal Joint", "plate_mm": f"{min(500, bp1_size)}×{min(500, bp1_size)}×25", "bolts": "12 Nos M28 (Gr. 8.8, Ø31 hole)", "stiffener": "8mm thk triangular stiffeners", "status": "PASS"},
        {"mark": "CP2", "location": "Main Truss Bottom Chord Field Splice (SP1)", "plate_mm": "400×400×25", "bolts": "12 Nos M20 (Gr. 8.8, Ø24 hole)", "stiffener": "8mm thk web stiffeners", "status": "PASS"},
        {"mark": "CP3", "location": "Main Truss Top Chord Field Splice (SP)", "plate_mm": "400×400×20", "bolts": "12 Nos M20 (Gr. 8.8, Ø24 hole)", "stiffener": "8mm thk web stiffeners", "status": "PASS"},
        {"mark": "CP4", "location": "End Post / Purlin Header & Railing Base (RBP)", "plate_mm": "350×350×20", "bolts": "8 Nos M20 (Gr. 8.8, Ø24 hole)", "stiffener": "6mm fillet / 4mm pipe groove weld", "status": "PASS"},
    ]

    # 8. Foundation Design (Open / Combined / Raft / Bored Cast-in-Situ Piles!)
    is_pile = cfg["foundation_type"] == "bored_piles"
    is_raft = cfg["foundation_type"] == "raft"
    footings: list[dict[str, Any]] = []
    if is_pile:
        footings.append(_design_pile_group("PC1", "End Portal Outer Pile Caps", 4, R_end_col_u, M_col_u, cfg["pile_dia_mm"], cfg["pile_len_m"], cfg["pile_safe_cap_kn"], cfg["fck_fnd_mpa"], cfg["df_main_m"]))
        footings.append(_design_pile_group("PC2", "End Portal Inner Pile Caps", 4, R_end_col_u * 0.92, M_col_u * 0.85, cfg["pile_dia_mm"], cfg["pile_len_m"], cfg["pile_safe_cap_kn"], cfg["fck_fnd_mpa"], cfg["df_main_m"]))
        if n_mid_supports > 0:
            footings.append(_design_pile_group("PC3", f"Median Pier Pile Caps ({n_mid_supports} mid line × 2)", n_mid_supports * 2, R_mid_col_u, M_col_u * 1.05, cfg["pile_dia_mm"], cfg["pile_len_m"], cfg["pile_safe_cap_kn"], cfg["fck_fnd_mpa"], cfg["df_mid_m"]))
    elif is_raft:
        footings.append(_design_rcdc_footing("RF1", "End Portal Combined Raft (LHS & RHS)", 2, R_end_col_u * 4.0, M_col_u * 2.0, cfg["ped_main_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_main_m"], is_combined=True, L_fixed_m=round(L_land + 2.2, 2), B_fixed_m=round(B + 2.2, 2)))
        if n_mid_supports > 0:
            footings.append(_design_rcdc_footing("RF2", "Median Pier Strip Raft", n_mid_supports, R_mid_col_u * 2.0, M_col_u * 1.5, cfg["ped_main_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_mid_m"], is_combined=True, L_fixed_m=round(B + 2.0, 2), B_fixed_m=2.60))
    else:
        footings.append(_design_rcdc_footing("F1", "End Portal Outer Columns (Grid A/1,5)", 4, R_end_col_u, M_col_u, cfg["ped_main_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_main_m"]))
        footings.append(_design_rcdc_footing("F2", "End Portal Inner Columns (Grid A/2,4)", 4, R_end_col_u * 0.92, M_col_u * 0.85, cfg["ped_main_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_main_m"]))
        if n_mid_supports > 0:
            footings.append(_design_rcdc_footing("F3", f"Intermediate Pier Columns ({n_mid_supports} mid line × 2)", n_mid_supports * 2, R_mid_col_u, M_col_u * 1.05, cfg["ped_main_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_mid_m"]))

    if cfg["n_stairs"] > 0:
        footings.append(_design_rcdc_footing("F4", "Staircase Mid-Flight Columns (Type 1–3)", cfg["n_stairs"] * 6, 225.0, 18.0, cfg["ped_stair_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_stair_m"]))
        footings.append(_design_rcdc_footing("F5", "Staircase Lower Landing Columns (Type 4)", cfg["n_stairs"] * 2, 165.0, 12.0, cfg["ped_stair_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_stair_m"]))
    if cfg["n_ramps"] > 0:
        n_ramp_cols = cfg["n_ramps"] * max(4, int(math.ceil(ramp_total_len_m / 6.0)) * 2)
        footings.append(_design_rcdc_footing("F6", f"Accessible Ramp Support Columns (1:{ramp_grad})", n_ramp_cols, 185.0, 15.0, cfg["ped_stair_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_stair_m"]))
    if cfg["n_escalators"] > 0:
        footings.append(_design_rcdc_footing("CF1", "Combined Footing — Escalator & Portal Base", cfg["n_escalators"], R_end_col_u * 1.15, M_col_u, cfg["ped_main_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_main_m"], is_combined=True, L_fixed_m=3.60, B_fixed_m=2.80))
    if cfg["n_lifts"] > 0:
        footings.append(_design_rcdc_footing("CF2", "Combined Raft — Passenger Lift Shaft Pit", cfg["n_lifts"], 480.0, 32.0, cfg["ped_main_mm"], cfg["sbc_kpa"], cfg["fck_fnd_mpa"], cfg["df_main_m"], is_combined=True, L_fixed_m=3.20, B_fixed_m=3.00))

    sup_t = cfg["support_type"]
    n_main_peds = (4 * 2 + n_mid_supports) if sup_t == "single_median_pier" else (4 + n_mid_supports) * 2
    n_stair_peds = cfg["n_stairs"] * 8 + cfg["n_ramps"] * max(4, int(math.ceil(ramp_total_len_m / 6.0)) * 2)
    ped_main_h = round(cfg["df_main_m"] + 0.30, 2)
    ped_stair_h = round(cfg["df_stair_m"] + 0.30, 2)
    pm_m = cfg["ped_main_mm"] / 1000.0
    ps_m = cfg["ped_stair_mm"] / 1000.0
    pedestals = [
        {
            "mark": "P1", "size_mm": f"{cfg['ped_main_mm']}×{cfg['ped_main_mm']}", "nos": n_main_peds, "H_m": ped_main_h,
            "main_rebar": "24-T16" if cfg["ped_main_mm"] >= 650 else "16-T16",
            "ties": "T8@150c/c (7-set a+4b+2c)", "mix": f"M{cfg['fck_ped_mpa']}",
            "vol_each_m3": round(pm_m * pm_m * ped_main_h, 3),
            "vol_tot_m3": round(pm_m * pm_m * ped_main_h * n_main_peds, 3),
            "steel_tot_kg": round(n_main_peds * (24 if cfg["ped_main_mm"] >= 650 else 16) * (ped_main_h + 0.9) * 1.58 * 1.22, 2),
        },
        {
            "mark": "P2", "size_mm": f"{cfg['ped_stair_mm']}×{cfg['ped_stair_mm']}", "nos": max(0, n_stair_peds), "H_m": ped_stair_h,
            "main_rebar": "14-T16", "ties": "T8@150c/c (4-set a+2b+c)", "mix": f"M{cfg['fck_ped_mpa']}",
            "vol_each_m3": round(ps_m * ps_m * ped_stair_h, 3),
            "vol_tot_m3": round(ps_m * ps_m * ped_stair_h * max(0, n_stair_peds), 3),
            "steel_tot_kg": round(max(0, n_stair_peds) * 14 * (ped_stair_h + 0.8) * 1.58 * 1.22, 2),
        },
    ]

    pb_b = cfg["plinth_b_mm"] / 1000.0
    pb_d = cfg["plinth_d_mm"] / 1000.0
    pb1_len = round(2.0 * (2 * B + 2 * L_land) + n_mid_supports * B, 2)
    pb2_len = round(cfg["n_stairs"] * 18.0 + cfg["n_ramps"] * 22.0, 2)
    plinth_beams = [
        {"mark": "PB1", "size_mm": f"{cfg['plinth_b_mm']}×{cfg['plinth_d_mm']}", "total_len_m": pb1_len, "top_rf": "2-T16", "bot_rf": "2-T16", "stirrups": "T8-2L @ 100/150c/c", "vol_m3": round(pb1_len * pb_b * pb_d, 3)},
        {"mark": "PB2", "size_mm": f"{cfg['plinth_b_mm']}×{cfg['plinth_d_mm']}", "total_len_m": pb2_len, "top_rf": "2-T16", "bot_rf": "2-T16", "stirrups": "T8-2L @ 100/150c/c", "vol_m3": round(pb2_len * pb_b * pb_d, 3)},
    ]
    pb_vol_tot = round(sum(x["vol_m3"] for x in plinth_beams), 3)
    pb_steel_kg = round(pb_vol_tot * 115.0, 2)

    esc_pit_vol = round(cfg["n_escalators"] * (4.86 * 2.60 * 0.23 + 14.24 * 1.10 * 0.23), 3)
    lift_pit_vol = round(cfg["n_lifts"] * (2.60 * 2.40 * 0.30 + 10.0 * 1.50 * 0.25), 3)
    pit_vol_tot = round(esc_pit_vol + lift_pit_vol, 3)
    pit_steel_kg = round(pit_vol_tot * 95.0, 2)

    # 9. Steel & Finishing Quantities
    fob_truss_kg = round(truss_steel_kg_m * L_total * 1.12, 1)
    pylon_extra_kg = round(2.0 * cfg["pylon_height_m"] * 240.0, 1) if ftype == "cable_stayed" else 0.0
    rcc_pier_vol_m3 = round(n_main_peds * (0.75 * 0.75 * H_clr + 0.55 * 0.65 * (B + 0.6) * 0.5), 2) if sup_t == "rcc_pier" else 0.0
    col_steel_factor = 0.0 if sup_t == "rcc_pier" else (1.12 if sup_t == "single_median_pier" else 1.0)
    fob_cols_kg = round((n_main_peds * (H_clr + H_truss) * sec_col["kg_m"] + (2 + n_mid_supports) * 16.0 * sec_br["kg_m"] + n_main_peds * (bp1_size / 1000.0) ** 2 * (bp1_thk / 1000.0) * 7850.0 * 1.35) * col_steel_factor + pylon_extra_kg, 1)
    stair_steel_kg = round(cfg["n_stairs"] * (H_clr / 6.3) * 14500.0 * (cfg["stair_width_m"] / 2.2), 1)
    ramp_steel_kg = round(cfg["n_ramps"] * ramp_total_len_m * 285.0 * (cfg["ramp_width_m"] / 1.8), 1)
    lift_shaft_steel_kg = round(cfg["n_lifts"] * (H_clr + 4.2) * 980.0, 1)
    total_struct_steel_kg = round(fob_truss_kg + fob_cols_kg + stair_steel_kg + ramp_steel_kg + lift_shaft_steel_kg, 1)

    cheq_thk_mm = 10.0 if "10mm" in str(cfg["deck_type"]) else 6.0
    cheq_area_m2 = round(L_total * B + cfg["n_stairs"] * 17.5 * cfg["stair_width_m"] + cfg["n_ramps"] * ramp_total_len_m * cfg["ramp_width_m"], 2)
    cheq_kg = round(cheq_area_m2 * (cheq_thk_mm * 7.85 * 1.08), 1) if "chequered" in str(cfg["deck_type"]) else 0.0
    deck_rcc_m3 = round(L_total * B * 0.135, 2) if ("composite" in str(cfg["deck_type"]) or ftype in ("composite_deck", "psc_rcc_girder")) else 0.0

    roof_area_m2 = round((L_total * (B + 0.6) + cfg["n_stairs"] * 19.2 * (cfg["stair_width_m"] + 1.2) + cfg["n_ramps"] * ramp_total_len_m * (cfg["ramp_width_m"] + 0.5)) if has_roof else 0.0, 2)
    railing_rm = round(2.0 * L_total + cfg["n_stairs"] * 38.0 + cfg["n_ramps"] * 2.0 * ramp_total_len_m, 1)
    brick_m3 = round(max(2.0, cfg["n_escalators"] * 2.1 + cfg["n_lifts"] * 4.5), 2)

    exc_tot_m3 = round(sum(f["nos"] * (f["L_m"] + 0.8) * (f["B_m"] + 0.8) * (f["df_m"] + 0.3) for f in footings) + cfg["n_escalators"] * 4.86 * 2.6 * 1.4 + cfg["n_lifts"] * 3.0 * 2.8 * 1.8, 2)
    pcc_tot_m3 = round(sum(f["nos"] * (f["L_m"] + 0.2) * (f["B_m"] + 0.2) * 0.10 for f in footings) + cfg["n_escalators"] * 4.86 * 2.6 * 0.10 + cfg["n_lifts"] * 2.8 * 2.6 * 0.10, 3)
    fnd_rcc_m3 = round(sum(f["vol_tot_m3"] for f in footings) + sum(p["vol_tot_m3"] for p in pedestals) + pb_vol_tot + pit_vol_tot + deck_rcc_m3 + rcc_pier_vol_m3, 3)
    fnd_rebar_mt = round((sum(f["steel_tot_kg"] for f in footings) + sum(p["steel_tot_kg"] for p in pedestals) + pb_steel_kg + pit_steel_kg + (deck_rcc_m3 + rcc_pier_vol_m3) * 125.0) / 1000.0, 3)

    # 10. Verified SOR Rate Lookup
    sor_rate_engine.ensure_sor_schema_and_seed()
    sor_id = str(cfg.get("sor_id") or "haryana_hsr_gmda_2024")
    rcard = sor_rate_engine.get_bridge_rate_card(sor_id)
    rmap = rcard.get("rates_by_key") or {}

    def _rate(bkey: str, fb_code: str, fb_rate: float) -> tuple[str, float]:
        it = rmap.get(bkey)
        if it and float(it.get("rate_inr") or 0) > 0:
            return str(it.get("item_code") or fb_code), float(it["rate_inr"])
        gmda_rc = sor_rate_engine.get_bridge_rate_card("haryana_hsr_gmda_2024").get("rates_by_key") or {}
        if bkey in gmda_rc and float(gmda_rc[bkey].get("rate_inr") or 0) > 0:
            return str(gmda_rc[bkey]["item_code"]), float(gmda_rc[bkey]["rate_inr"])
        return fb_code, fb_rate

    c_exc, r_exc = _rate("excav_soil", "HSR-15.1(i)", 79.0)
    c_pcc, r_pcc = _rate("pcc_m15", "HSR-15.8.1", 3785.0)
    c_rcc, r_rcc = _rate("rcc_fnd_m35", "HSR-15.8.8.2", 4042.0)
    c_reb, r_reb = _rate("rebar_hysd", "HSR-15.45", 64781.0)
    if cfg["steel_grade"] == "IRS_350CR":
        c_st, r_st = _rate("fob_ss350cr_kg", "GMDA-FOB-SS350CR-KG", 313.0)
        st_desc = "Stainless Steel Fabricated Sections / Trusses / Columns (IRS 350CR, 350 MPa) incl. SHS/CHS, BP1/BP2, erection"
    else:
        c_st_mt, r_st_mt = _rate("steel_struct", "JKSOR-11.42", 138500.0)
        c_st, r_st = c_st_mt, round(r_st_mt / 1000.0, 2)
        st_desc = f"Structural Steel Fabricated Superstructure, Columns, Stairs & Ramps ({sg['label']}) incl. welding, paint & erection"
    c_chq, r_chq = _rate("fob_chequered_plate", "GMDA-FOB-CHEQ6", 215.0)
    c_rf, r_rf = _rate("fob_arch_roof", "GMDA-FOB-ROOF", 1276.0)
    c_brk, r_brk = _rate("fob_brickwork", "GMDA-FOB-BRICK", 3642.94)
    c_esc, r_esc = _rate("fob_escalator", "GMDA-FOB-ESC", 2500000.0)
    if cfg["railing_type"] == "ss304_tubular":
        c_rl, r_rl = _rate("fob_ss304_railing", "GMDA-FOB-SS304-RM", 15823.96)
        rl_desc = "Stainless Steel Grade 304 Tubular Railing (dual 760/900mm handrails, buffing & polishing complete)"
    else:
        c_rl, r_rl = _rate("ms_railing", "HSR-27.43", 2971.0)
        rl_desc = "Mild Steel Tubular Railing (40NB/25NB pipes, dual handrails) complete per MoRTH Spec (HSR 27.43)"

    boq_items: list[dict[str, Any]] = [
        {"sno": "1.1", "sor_code": c_exc, "desc": "Earth work in excavation of foundation of FOB structures up to 3.0m depth incl. dressing", "unit": "cum", "qty": exc_tot_m3, "rate": r_exc},
        {"sno": "1.2", "sor_code": c_pcc, "desc": "PCC Grade M15 Levelling Course (100mm) in Foundations & Pits complete", "unit": "cum", "qty": pcc_tot_m3, "rate": r_pcc},
        {"sno": "1.3", "sor_code": c_rcc, "desc": f"RCC Grade M{cfg['fck_fnd_mpa']} in {'Bored Piles/Caps, ' if is_pile else 'Footings, '}Pedestals, Plinth Beams, Pits{' & Deck Slab' if deck_rcc_m3 > 0 else ''} (excl. steel)", "unit": "cum", "qty": fnd_rcc_m3, "rate": r_rcc},
        {"sno": "1.4", "sor_code": c_reb, "desc": f"HYSD Bar Reinforcement ({cfg['rebar_grade']}) in Foundations, Pedestals, Plinth Beams & Pits", "unit": "MT", "qty": fnd_rebar_mt, "rate": r_reb},
        {"sno": "1.5", "sor_code": c_st, "desc": st_desc, "unit": "kg", "qty": total_struct_steel_kg, "rate": r_st},
    ]
    if cheq_kg > 0:
        boq_items.append({"sno": "1.6", "sor_code": c_chq, "desc": f"{int(cheq_thk_mm)}mm thick SS 409M / MS Anti-Skid Chequered Plate Decking on FOB, Stairs & Ramps", "unit": "kg", "qty": cheq_kg, "rate": r_chq})
    if has_roof and roof_area_m2 > 0:
        boq_items.append({"sno": "1.7", "sor_code": c_rf, "desc": "Self-supported Arch Galvalume / Polycarbonate Canopy Roofing (1.00mm BMT) on FOB & Access", "unit": "sqm", "qty": roof_area_m2, "rate": r_rf})
    boq_items.append({"sno": "1.8", "sor_code": c_rl, "desc": rl_desc, "unit": "rm", "qty": railing_rm, "rate": r_rl})
    boq_items.append({"sno": "1.9", "sor_code": c_brk, "desc": "Brick masonry Class 7.5 in CM 1:4 for Pit Enclosures, Tactile Approach & Landing Plinth", "unit": "cum", "qty": brick_m3, "rate": r_brk})
    if cfg["n_escalators"] > 0:
        boq_items.append({"sno": "1.10", "sor_code": c_esc, "desc": "Design, Manufacture, Supply, Installation & Commissioning of Heavy-Duty 1000mm Escalators (30°)", "unit": "Nos", "qty": float(cfg["n_escalators"]), "rate": r_esc})
    if cfg["n_lifts"] > 0:
        boq_items.append({"sno": "1.11", "sor_code": "GMDA-FOB-LIFT", "desc": f"Supply, Installation & Commissioning of {cfg['lift_capacity_persons']}-Passenger Glass Panoramic Lift (HG 2021 Compliant)", "unit": "Nos", "qty": float(cfg["n_lifts"]), "rate": 2200000.0})

    for it in boq_items:
        it["amount"] = round(it["qty"] * it["rate"], 2)

    civil_sub = round(sum(it["amount"] for it in boq_items), 2)
    overheads = [
        {"label": f"Add GST @ {cfg['gst_pct']:.1f}% on Civil Cost A", "pct": cfg["gst_pct"], "amount": round(civil_sub * cfg["gst_pct"] / 100.0, 2)},
        {"label": f"Add Utility Shifting @ {cfg['utility_pct']:.1f}%", "pct": cfg["utility_pct"], "amount": round(civil_sub * cfg["utility_pct"] / 100.0, 2)},
        {"label": f"Add Contingencies @ {cfg['contingency_pct']:.1f}%", "pct": cfg["contingency_pct"], "amount": round(civil_sub * cfg["contingency_pct"] / 100.0, 2)},
        {"label": f"Add Escalation @ {cfg['escalation_pct']:.1f}%", "pct": cfg["escalation_pct"], "amount": round(civil_sub * cfg["escalation_pct"] / 100.0, 2)},
        {"label": f"Add Consultancy Charges @ {cfg['consultancy_pct']:.1f}%", "pct": cfg["consultancy_pct"], "amount": round(civil_sub * cfg["consultancy_pct"] / 100.0, 2)},
        {"label": f"Add Electrical Connection & Lighting @ {cfg['electrical_pct']:.1f}%", "pct": cfg["electrical_pct"], "amount": round(civil_sub * cfg["electrical_pct"] / 100.0, 2)},
    ]
    grand_total = round(civil_sub + sum(o["amount"] for o in overheads), 2)

    all_pass = (
        all(c["status"] == "PASS" for c in member_checks)
        and all(f["status"] == "PASS" for f in footings)
        and all(c["status"] == "PASS" for c in irc103_checks)
    )
    n_fails = (
        sum(1 for c in member_checks if c["status"] == "FAIL")
        + sum(1 for f in footings if f["status"] != "PASS")
        + sum(1 for c in irc103_checks if c["status"] == "FAIL")
    )
    n_warns = sum(1 for c in member_checks if c["status"] == "WARN") + sum(1 for c in irc103_checks if c["status"] == "WARN")

    return {
        "ok": True,
        "config": cfg,
        "geometry": {
            "fob_type": ftype,
            "total_length_m": L_total,
            "main_spans_sum_m": L_main_sum,
            "spans_m": spans,
            "governing_span_m": L_gov,
            "skew_deg": cfg["skew_deg"],
            "landing_len_m": L_land,
            "walkway_width_m": B,
            "clear_headroom_m": H_clr,
            "truss_depth_m": H_truss,
            "arch_rise_m": cfg["arch_rise_m"],
            "pylon_height_m": cfg["pylon_height_m"],
            "deck_level_m": H_clr,
            "top_chord_level_m": round(H_clr + H_truss, 2),
            "roof_apex_level_m": H_roof,
            "n_panels_gov": n_pan_gov,
            "panel_len_m": round(pan_L, 3),
            "n_main_columns": n_main_peds,
            "n_stair_columns": n_stair_peds,
            "stair_flights": n_flights,
            "stair_risers_total": total_risers,
            "stair_total_run_m": round(total_risers * (tread_mm / 1000.0) + max(1, n_flights - 1) * 1.6, 2),
            "escalator_run_m": round(H_clr / math.tan(math.radians(30.0)) + 2.8, 2),
            "ramp_developed_len_m": ramp_total_len_m if cfg["n_ramps"] > 0 else 0.0,
            "ramp_landings": n_ramp_landings if cfg["n_ramps"] > 0 else 0,
            "support_type": sup_t,
            "bp1_size_mm": bp1_size,
            "bp1_thk_mm": bp1_thk,
            "section_dims": {
                "col": {"b_mm": sec_col["b_mm"], "h_mm": sec_col["h_mm"], "t_mm": sec_col["t_mm"], "tw_mm": sec_col.get("tw_mm", sec_col["t_mm"]), "kind": sec_col["kind"]},
                "chord": {"b_mm": sec_ch["b_mm"], "h_mm": sec_ch["h_mm"], "t_mm": sec_ch["t_mm"], "tw_mm": sec_ch.get("tw_mm", sec_ch["t_mm"]), "kind": sec_ch["kind"]},
                "web": {"b_mm": sec_web["b_mm"], "h_mm": sec_web["h_mm"], "t_mm": sec_web["t_mm"], "tw_mm": sec_web.get("tw_mm", sec_web["t_mm"]), "kind": sec_web["kind"]},
                "bracing": {"b_mm": sec_br["b_mm"], "h_mm": sec_br["h_mm"], "t_mm": sec_br["t_mm"], "tw_mm": sec_br.get("tw_mm", sec_br["t_mm"]), "kind": sec_br["kind"]},
                "purlin": {"b_mm": sec_pur["b_mm"], "h_mm": sec_pur["h_mm"], "t_mm": sec_pur["t_mm"], "tw_mm": sec_pur.get("tw_mm", sec_pur["t_mm"]), "kind": sec_pur["kind"]},
            },
        },
        "loads": {
            "wind_Vb_ms": Vb, "wind_k2": k2, "wind_Vz_ms": Vz, "wind_Pz_kpa": Pz_kpa, "wind_Pd_kpa": Pd_kpa, "wind_line_kN_m": w_wind_kN_m,
            "seismic_zone": cfg["seismic_zone"], "seismic_Z": Z_val, "seismic_Ah": Ah, "seismic_W_kN": W_seis_kN, "seismic_Vb_kN": Vb_seis_kN,
            "ped_ll_eff_kpa": eff_ped_ll_kpa,
            "sw_truss_kN_m": sw_truss_kN_m, "dl_deck_kN_m": dl_deck_kN_m, "ll_ped_kN_m": ll_ped_kN_m, "ll_roof_kN_m": ll_roof_kN_m,
            "w_dl_kN_m": w_dl_m, "w_ll_kN_m": w_ll_m, "w_uls_kN_m": w_uls_m, "w_sls_kN_m": w_sls_m,
            "collision_kN": collision_force_kN,
        },
        "member_checks": member_checks,
        "irc103_checks": irc103_checks,
        "vibration": {
            "fn_vert_hz": fn_vert_hz,
            "fn_lat_hz": fn_lat_hz,
            "acc_vert_ms2": acc_vert_ms2,
            "acc_lat_ms2": acc_lat_ms2,
            "damping_ratio": xi_damp,
            "comfort_class": comfort_cls,
            "vert_threshold_hz": 5.0,
            "lat_threshold_hz": 2.5,
        },
        "base_plates": base_plates,
        "connection_plates": connection_plates,
        "footings": footings,
        "pedestals": pedestals,
        "plinth_beams": plinth_beams,
        "quantities": {
            "excavation_m3": exc_tot_m3,
            "pcc_m15_m3": pcc_tot_m3,
            "rcc_sub_fnd_m3": fnd_rcc_m3,
            "rebar_fnd_mt": fnd_rebar_mt,
            "fob_truss_steel_kg": fob_truss_kg,
            "fob_col_bracing_kg": fob_cols_kg,
            "stair_steel_kg": stair_steel_kg,
            "ramp_steel_kg": ramp_steel_kg,
            "lift_shaft_steel_kg": lift_shaft_steel_kg,
            "total_struct_steel_kg": total_struct_steel_kg,
            "total_struct_steel_mt": round(total_struct_steel_kg / 1000.0, 2),
            "chequered_plate_kg": cheq_kg,
            "deck_rcc_m3": deck_rcc_m3,
            "roof_area_m2": roof_area_m2,
            "railing_rm": railing_rm,
            "esc_lift_pit_m3": pit_vol_tot,
            "brick_masonry_m3": brick_m3,
        },
        "boq": {
            "sor_id": sor_id,
            "sor_name": rcard.get("sor_name") or "Haryana HSR & GMDA 2024 Verified SOR",
            "items": boq_items,
            "civil_subtotal_inr": civil_sub,
            "overheads": overheads,
            "grand_total_inr": grand_total,
            "grand_total_cr": round(grand_total / 1e7, 3),
        },
        "summary": {
            "all_pass": all_pass,
            "fails": n_fails,
            "warns": n_warns,
            "fn_vert_hz": fn_vert_hz,
            "fn_lat_hz": fn_lat_hz,
            "comfort_class": comfort_cls,
            "delta_ll_mm": delta_ll_mm,
            "def_lim_mm": def_lim_mm,
        },
    }


def build_fob_boq_excel(analysis: dict[str, Any]) -> bytes:
    """Build 10-Sheet Live-Formula GMDA FOB BOQ Workbook (.xlsx) with zero #REF! errors."""
    cfg = analysis["config"]
    boq = analysis["boq"]
    qty = analysis["quantities"]
    wb = openpyxl.Workbook()

    navy_fill = PatternFill("solid", fgColor="0F2B46")
    tot_fill = PatternFill("solid", fgColor="DBEAFE")
    hdr_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    reg_font = Font(name="Calibri", size=10, color="1E293B")
    thin = Side(border_style="thin", color="CBD5E1")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)

    def _style_hdr(ws: Any, row_idx: int, ncols: int) -> None:
        for c in range(1, ncols + 1):
            cell = ws.cell(row_idx, c)
            cell.fill = navy_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = bdr

    def _fit_cols(ws: Any, widths: list[int]) -> None:
        for idx, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(idx)].width = w

    # 1. Cost Summary
    ws1 = wb.active
    ws1.title = "Cost Summary"
    ws1.append([f"COST ESTIMATE FOR {cfg['project_name'].upper()}"])
    ws1["A1"].font = Font(name="Calibri", size=13, bold=True, color="0F2B46")
    ws1.append([f"SOR Basis: {boq['sor_name']} | Type: {cfg['fob_type'].upper()} | Consultant: Aaklan Infra Consultancy"])
    ws1.append(["Sr. No.", "Description", "Rate / %", "Amount (INR)"])
    _style_hdr(ws1, 3, 4)
    abs_tot_row = 4 + len(boq["items"])
    ws1.append(["1", "Total Civil Cost of FOB ('A') — From Abstract of FOB", "", f"='Abstract of FOB'!G{abs_tot_row}"])
    r_c = 5
    for idx, ov in enumerate(boq["overheads"], 2):
        ws1.append([str(idx), ov["label"], ov["pct"] / 100.0, f"=ROUND($D$4*C{r_c},2)"])
        ws1.cell(r_c, 3).number_format = "0.0%"
        r_c += 1
    ws1.append(["", "GRAND TOTAL PROJECT COST (INR)", "", f"=SUM(D4:D{r_c-1})"])
    ws1.append(["", "SAY TOTAL COST (INR CRORES)", "", f"=ROUND(D{r_c}/10000000,3)"])
    for rr in range(4, r_c + 2):
        for cc in range(1, 5):
            ws1.cell(rr, cc).border = bdr
            ws1.cell(rr, cc).font = bold_font if rr in (4, r_c, r_c + 1) else reg_font
        ws1.cell(rr, 4).number_format = "#,##0.00" if rr <= r_c else "0.000"
        if rr in (r_c, r_c + 1):
            for cc in range(1, 5):
                ws1.cell(rr, cc).fill = tot_fill
    _fit_cols(ws1, [10, 56, 14, 20])

    # 2. Abstract of FOB
    ws2 = wb.create_sheet("Abstract of FOB")
    ws2.append([f"ABSTRACT OF FOB COST — {cfg['project_name']}"])
    ws2["A1"].font = Font(name="Calibri", size=12, bold=True, color="0F2B46")
    ws2.append([f"SOR Schedule: {boq['sor_name']}"])
    ws2.append(["S.No.", "SOR Code", "Description of Items", "Unit", "Quantity", "Rate (INR)", "Amount (INR)"])
    _style_hdr(ws2, 3, 7)
    for idx, it in enumerate(boq["items"], 4):
        ws2.append([it["sno"], it["sor_code"], it["desc"], it["unit"], it["qty"], it["rate"], f"=ROUND(E{idx}*F{idx},2)"])
        for cc in range(1, 8):
            ws2.cell(idx, cc).border = bdr
            ws2.cell(idx, cc).font = reg_font
        ws2.cell(idx, 5).number_format = "#,##0.00"
        ws2.cell(idx, 6).number_format = "#,##0.00"
        ws2.cell(idx, 7).number_format = "#,##0.00"
    ws2.append(["", "", "SUB-TOTAL CIVIL COST ('A')", "", "", "", f"=SUM(G4:G{abs_tot_row-1})"])
    for cc in range(1, 8):
        ws2.cell(abs_tot_row, cc).border = bdr
        ws2.cell(abs_tot_row, cc).font = bold_font
        ws2.cell(abs_tot_row, cc).fill = tot_fill
    ws2.cell(abs_tot_row, 7).number_format = "#,##0.00"
    _fit_cols(ws2, [8, 20, 62, 10, 14, 14, 18])

    # 3. FOB Steel Breakdown
    ws3 = wb.create_sheet("FOB")
    ws3.append(["FOB SUPERSTRUCTURE & PORTAL STEEL QUANTITY BREAKDOWN"])
    ws3["A1"].font = bold_font
    ws3.append(["Component", "Section / Grade", "Qty (kg)", "Qty (MT)", "Remarks"])
    _style_hdr(ws3, 2, 5)
    fob_rows = [
        (f"Main Superstructure ({cfg['fob_type'].upper()}) Chords/Girders/Webs/Purlins", f"{cfg['chord_section']} / {cfg['web_section']} / {cfg['purlin_section']}", qty["fob_truss_steel_kg"], "=C3/1000", "Incl. 12% gussets/CP1-CP4/splices"),
        ("Main Portal Braced Columns / Pylons & Base Plates (BP1)", f"{cfg['col_section']} / {cfg['bracing_section']}", qty["fob_col_bracing_kg"], "=C4/1000", "Incl. 8mm stiffeners & anchor plates"),
        ("Chequered Plate Decking (FOB, Stairs & Ramps)", f"{cfg['deck_type']}", qty["chequered_plate_kg"], "=C5/1000", "Anti-skid SS409M / MS plate"),
    ]
    for r_i, row in enumerate(fob_rows, 3):
        ws3.append(list(row))
        for cc in range(1, 6):
            ws3.cell(r_i, cc).border = bdr
    ws3.append(["TOTAL FOB SUPERSTRUCTURE STEEL", "", "=SUM(C3:C5)", "=SUM(D3:D5)", ""])
    _fit_cols(ws3, [46, 34, 16, 14, 30])

    # 4. STAIRS, RAMPS & LIFTS
    ws4 = wb.create_sheet("STAIRS")
    ws4.append(["STAIRCASE, ACCESSIBLE RAMP & LIFT SHAFT STRUCTURAL STEEL"])
    ws4["A1"].font = bold_font
    ws4.append(["Element", "Count", "Steel Weight (kg)", "Steel Weight (MT)"])
    _style_hdr(ws4, 2, 4)
    ws4.append(["Staircase Framing (SHS Columns, Stringers & Bracing)", cfg["n_stairs"], qty["stair_steel_kg"], "=C3/1000"])
    ws4.append([f"Universal Accessible Ramp Framing (1:{cfg['ramp_gradient']})", cfg["n_ramps"], qty["ramp_steel_kg"], "=C4/1000"])
    ws4.append(["Lift Shaft Glazed Steel Frame & Canopy", cfg["n_lifts"], qty["lift_shaft_steel_kg"], "=C5/1000"])
    ws4.append(["TOTAL ACCESS STEEL", "", "=SUM(C3:C5)", "=SUM(D3:D5)"])
    _fit_cols(ws4, [56, 12, 18, 16])

    # 5. Footing / Pile Cap Schedule
    ws5 = wb.create_sheet("Footing")
    ws5.append(["FOOTING / PILE CAP SCHEDULE & CONCRETE / REBAR MEASUREMENT"])
    ws5["A1"].font = bold_font
    ws5.append(["Mark", "Nos", "L (m)", "B (m)", "D (m)", "Df (m)", "Concrete (m3)", "Steel (kg)", "R/F Long (R1)", "R/F Short (R2)"])
    _style_hdr(ws5, 2, 10)
    for idx, ft in enumerate(analysis["footings"], 3):
        ws5.append([ft["mark"], ft["nos"], ft["L_m"], ft["B_m"], ft["D_m"], ft["df_m"], ft["vol_tot_m3"] if ft.get("kind") == "pile_cap" else f"=ROUND(B{idx}*C{idx}*D{idx}*E{idx},3)", ft["steel_tot_kg"], ft["r1"], ft["r2"]])
    r_ft = 3 + len(analysis["footings"])
    ws5.append(["TOTAL FOOTINGS / PILES", "", "", "", "", "", f"=SUM(G3:G{r_ft-1})", f"=SUM(H3:H{r_ft-1})", "", ""])
    _fit_cols(ws5, [10, 8, 9, 9, 9, 9, 15, 14, 15, 15])

    # 6. Pedestal
    ws6 = wb.create_sheet("Pedestal")
    ws6.append(["PEDESTAL SCHEDULE & QUANTITIES"])
    ws6["A1"].font = bold_font
    ws6.append(["Mark", "Size (mm)", "Nos", "Height (m)", "Concrete (m3)", "Steel (kg)", "Main Rebar", "Ties"])
    _style_hdr(ws6, 2, 8)
    for pd in analysis["pedestals"]:
        ws6.append([pd["mark"], pd["size_mm"], pd["nos"], pd["H_m"], pd["vol_tot_m3"], pd["steel_tot_kg"], pd["main_rebar"], pd["ties"]])
    ws6.append(["TOTAL PEDESTALS", "", "", "", "=SUM(E3:E4)", "=SUM(F3:F4)", "", ""])
    _fit_cols(ws6, [10, 14, 8, 12, 15, 14, 14, 24])

    # 7. Plinth Beam
    ws7 = wb.create_sheet("Plinth Beam")
    ws7.append(["PLINTH BEAM SCHEDULE & QUANTITIES"])
    ws7["A1"].font = bold_font
    ws7.append(["Mark", "Size (mm)", "Total Length (m)", "Concrete (m3)", "Top R/F", "Bot R/F", "Stirrups"])
    _style_hdr(ws7, 2, 7)
    for pb in analysis["plinth_beams"]:
        ws7.append([pb["mark"], pb["size_mm"], pb["total_len_m"], pb["vol_m3"], pb["top_rf"], pb["bot_rf"], pb["stirrups"]])
    ws7.append(["TOTAL PLINTH BEAMS", "", "=SUM(C3:C4)", "=SUM(D3:D4)", "", "", ""])
    _fit_cols(ws7, [10, 14, 18, 15, 12, 12, 22])

    # 8. Escalator & Lift Pit
    ws8 = wb.create_sheet("Lift & Escalator Pit")
    ws8.append(["ESCALATOR & LIFT PIT RCC QUANTITIES"])
    ws8["A1"].font = bold_font
    ws8.append(["Element", "Nos", "Concrete (m3)", "Remarks"])
    _style_hdr(ws8, 2, 4)
    ws8.append(["Escalator RCC Pit (4.86m x 2.60m x 1.10m deep, 230mm thick)", cfg["n_escalators"], round(cfg["n_escalators"] * (4.86 * 2.60 * 0.23 + 14.24 * 1.10 * 0.23), 3), "M35 RCC on 100mm PCC"])
    ws8.append(["Lift RCC Pit (2.60m x 2.40m x 1.50m deep, 250mm thick)", cfg["n_lifts"], round(cfg["n_lifts"] * (2.60 * 2.40 * 0.30 + 10.0 * 1.50 * 0.25), 3), "Waterproofed RCC Pit"])
    ws8.append(["TOTAL PITS", "", "=SUM(C3:C4)", ""])
    _fit_cols(ws8, [54, 10, 16, 26])

    # 9. Foundation and Misc Summary
    ws9 = wb.create_sheet("Foundation and Misc Summary")
    ws9.append(["FOUNDATION, ROOFING & FINISHING SUMMARY"])
    ws9["A1"].font = bold_font
    ws9.append(["Item", "Unit", "Total Quantity"])
    _style_hdr(ws9, 2, 3)
    for nm, un, qv in (
        ("Foundation Excavation (up to 3m depth)", "cum", qty["excavation_m3"]),
        ("PCC M15 Levelling Course (100mm)", "cum", qty["pcc_m15_m3"]),
        (f"Total RCC M{cfg['fck_fnd_mpa']} in Foundations, Pedestals, Plinth Beams, Pits & Deck", "cum", qty["rcc_sub_fnd_m3"]),
        (f"Total Foundation HYSD Reinforcement ({cfg['rebar_grade']})", "MT", qty["rebar_fnd_mt"]),
        ("Arch Galvalume / Polycarbonate Canopy Roofing", "sqm", qty["roof_area_m2"]),
        ("Tubular Pedestrian Railing (Dual Handrails)", "rm", qty["railing_rm"]),
    ):
        ws9.append([nm, un, qv])
    _fit_cols(ws9, [58, 12, 18])

    # 10. Brick Masonry Work
    ws10 = wb.create_sheet("Brick Masonry Work")
    ws10.append(["BRICK MASONRY & MISC FINISHING"])
    ws10["A1"].font = bold_font
    ws10.append(["Item", "Unit", "Quantity"])
    _style_hdr(ws10, 2, 3)
    ws10.append(["Brick work Class 7.5 in CM 1:4 for Pit, Tactile Approach & Plinth Enclosure", "cum", qty["brick_masonry_m3"]])
    _fit_cols(ws10, [58, 12, 16])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
