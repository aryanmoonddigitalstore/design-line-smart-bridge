"""Canonical Pydantic v2 Single-Source-of-Truth Schema (`BridgeGFCMaster`).

This single verified JSON structure connects:
  Stage 1 (Preliminary Bridge Geometry & Hydraulics)
    + Stage 2A (Live MIDAS Civil NX 2026 3D FEA Forces, Stresses & Deflections)
    + Stage 2B (IRC:112-2020 / IRC:22-2015 / IRC:SP:114 Member Design, Automatic Rebar & IS:2502 BBS)
    --> Stage 3 (Reference-Locked Formal GFC CAD Templates: .dxf, .lsp, Vector .pdf & BOQ)
"""
from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


BridgeFamilyType = Literal[
    "rcc_tbeam",
    "steel_composite_plate",
    "psc_igirder",
    "rcc_solid_slab",
    "rcc_box_culvert",
]


class ProjectTitleMeta(BaseModel):
    consultant_name: str = "DESIGN LINE CONSULTANCY SERVICES PVT LTD"
    client_name: str = "STATE PWD (B&R) / HIGHWAY INFRASTRUCTURE DIVISION"
    project_title: str = "CONSTRUCTION OF MAJOR / MINOR BRIDGE"
    bridge_subtitle: str = ""
    chainage_km: str = "Ch. 0+000"
    drawing_prefix: str = "AIC/BRG/2026"
    designed_by: str = "MIDAS CIVIL NX + IRC ENGINE"
    checked_by: str = "SR. BRIDGE ENGINEER"
    approved_by: str = "CHIEF CONSULTANT"
    issue_date: str = "NOV 2026"
    seismic_zone: Literal["II", "III", "IV", "V"] = "IV"
    exposure_class: Literal["Moderate", "Severe", "Very Severe", "Extreme"] = "Severe"


class MaterialAndCoverSpec(BaseModel):
    fck_super_mpa: float = 35.0
    fck_deck_mpa: float = 35.0
    fck_barrier_mpa: float = 40.0
    fck_sub_mpa: float = 35.0
    fck_found_mpa: float = 35.0
    fck_pcc_mpa: float = 15.0
    fyk_rebar_mpa: float = 500.0
    rebar_grade: str = "Fe500D"
    fy_structural_steel_mpa: float = 350.0
    steel_grade: str = "E350 (Fe490) BO"
    fpk_strand_mpa: float = 1860.0
    # IRC:112-2020 Table 14.2 Nominal Clear Covers (mm)
    cover_deck_mm: float = 45.0
    cover_girder_mm: float = 45.0
    cover_pier_col_mm: float = 50.0
    cover_cap_mm: float = 50.0
    cover_abut_earth_mm: float = 75.0
    cover_abut_front_mm: float = 50.0
    cover_foundation_mm: float = 75.0
    cover_pile_mm: float = 75.0


class HydraulicAndLevelSpec(BaseModel):
    frl_m: float = 100.000
    rtl_m: float = 99.935
    soffit_rl_m: float = 98.350
    hfl_m: float = 95.800
    freeboard_m: float = 2.550
    afflux_m: float = 0.220
    design_discharge_m3s: float = 380.0
    design_velocity_ms: float = 2.45
    lowest_bed_rl_m: float = 90.600
    bank_gl_left_m: float = 93.450
    bank_gl_right_m: float = 93.450
    pier_max_scour_rl_m: float = 86.100
    abut_max_scour_rl_m: float = 89.200
    pier_founding_rl_m: float = 74.100
    abut_founding_rl_m: float = 80.250
    clear_waterway_prov_m: float = 34.800
    clear_waterway_req_m: float = 32.500
    exp_joint_gap_mm: float = 50.0


class RebarLayerSelection(BaseModel):
    """Exact contractor-buildable bar layout selected by IRC:112 Smart Bar Picker."""
    arrangement_mode: Literal["bundled_count", "single_spacing", "alternate_spacing"] = "single_spacing"
    primary_dia_mm: int
    secondary_dia_mm: Optional[int] = None  # Populated when arrangement_mode == "alternate_spacing"
    spacing_mm: Optional[float] = None     # Center-to-center spacing (effective spacing for alternate bars)
    bar_count: Optional[int] = None        # Total bars in cross-section (for beams/girders/columns/piles)
    layers: int = 1
    bars_per_layer: list[int] = Field(default_factory=list)
    through_bar_count: Optional[int] = None
    curtailed_bar_count: Optional[int] = None
    curtail_from_support_mm: Optional[float] = None
    ast_req_mm2: float
    ast_prov_mm2: float
    utilization_dcr: float
    callout: str


class StirrupZoneSelection(BaseModel):
    zone_name: str
    x_start_mm: float
    x_end_mm: float
    legs: int
    dia_mm: int
    spacing_mm: float
    vu_ed_kn: float
    tu_ed_knm: float = 0.0
    vrd_s_kn: float
    vrd_max_kn: float
    utilization_dcr: float
    callout: str


class CrackWidthCheckResult(BaseModel):
    combination: str = "SLS Quasi-Permanent"
    m_qp_knm: float
    sigma_s_mpa: float
    sr_max_mm: float
    wk_calc_mm: float
    wk_limit_mm: float
    utilization_dcr: float
    status: Literal["PASS", "FAIL"]


class BiaxialPMCheckResult(BaseModel):
    section_shape: Literal["circular", "rectangular"]
    dim_a_mm: float
    dim_b_mm: float = 0.0
    pu_ed_kn: float
    mux_ed_knm: float
    muy_ed_knm: float
    m_res_ed_knm: float
    m_rd_at_pu_knm: float
    pu_rd_max_kn: float
    bresler_alpha_n: float
    biaxial_dcr: float
    rho_long_pct: float
    longitudinal_rebar: RebarLayerSelection
    confining_ties_callout: str
    confining_dia_mm: int
    confining_pitch_plastic_mm: float
    confining_pitch_regular_mm: float
    pm_curve_points: list[tuple[float, float]] = Field(default_factory=list)  # (M_kNm, P_kN)
    status: Literal["PASS", "FAIL"]


class MemberDesignRecord(BaseModel):
    member_id: str
    member_title: str
    code_standard: str
    governing_forces: dict[str, float]
    checks_summary: dict[str, float]
    max_dcr: float
    status: Literal["PASS", "FAIL"]
    flexure_primary: Optional[RebarLayerSelection] = None
    flexure_secondary: Optional[RebarLayerSelection] = None
    distribution_rebar: Optional[RebarLayerSelection] = None
    shear_zones: list[StirrupZoneSelection] = Field(default_factory=list)
    crack_check: Optional[CrackWidthCheckResult] = None
    biaxial_pm: Optional[BiaxialPMCheckResult] = None
    steel_composite_details: Optional[dict[str, Any]] = None
    notes: list[str] = Field(default_factory=list)


class BBSRow(BaseModel):
    """Single IS:2502 / IRC:112 Bar Bending Schedule row with normalized 2D bent-bar polyline."""
    sheet_group: Literal["SUPERSTRUCTURE", "DECK_SLAB", "SUBSTRUCTURE", "FOUNDATION"]
    bar_mark: str
    member_location: str
    shape_code: Literal[
        "SH_00_STRAIGHT",
        "SH_11_L_BEND",
        "SH_12_DOUBLE_L_U",
        "SH_21_DEEP_U_CAP",
        "SH_26_CRANKED_CURTAIL",
        "SH_51_CLOSED_STIRRUP_135",
        "SH_67_CIRCULAR_HOOP",
        "SH_77_HELICAL_SPIRAL",
        "SH_99_CHAIR_BAR",
    ]
    dia_mm: int
    spacing_mm: Optional[float] = None
    num_members: int = 1
    bars_per_member: int
    total_bars: int
    leg_dims_mm: dict[str, float] = Field(default_factory=dict)
    bend_deduction_mm: float = 0.0
    lap_allowance_mm: float = 0.0
    cut_length_mm: float
    total_length_m: float
    unit_wt_kg_m: float
    total_wt_kg: float
    steel_grade: str = "Fe500D"
    # Normalized polyline [(x, y) in [0..1] x [0..1]] for CAD vector bar-shape column!
    shape_poly_norm: list[tuple[float, float]] = Field(default_factory=list)
    shape_label_text: str = ""


class CivilNXVerificationSummary(BaseModel):
    midas_version: str = "MIDAS Civil NX 2026 (v9.7.5)"
    mcb_file: str = ""
    mct_file: str = ""
    dl_equilibrium_diff_pct: float = 0.0
    max_sls_deflection_mm: float = 0.0
    allowable_deflection_mm: float = 0.0
    deflection_dcr: float = 0.0
    fundamental_period_s: Optional[float] = None
    governing_envelopes: dict[str, Any] = Field(default_factory=dict)


class BridgeGFCMaster(BaseModel):
    """The Single Source of Truth JSON driving Formal GFC Drawings, BBS, BOQ & Design Reports."""
    schema_version: str = "1.0.0"
    bridge_family: BridgeFamilyType
    title_meta: ProjectTitleMeta
    materials: MaterialAndCoverSpec
    hydraulics_and_levels: HydraulicAndLevelSpec
    geometry_mm: dict[str, Any]
    civil_nx: CivilNXVerificationSummary
    member_designs: list[MemberDesignRecord]
    bbs_schedule: list[BBSRow]
    bbs_summary_by_dia_kg: dict[str, float] = Field(default_factory=dict)
    total_rebar_weight_kg: float = 0.0
    total_rebar_weight_mt: float = 0.0
    total_structural_steel_mt: float = 0.0
    overall_max_dcr: float = 0.0
    all_checks_passed: bool = True
