# MIDAS Civil NX — 12 Verified IRC Bridge Validation Benchmarks & 8 Open API Schema Reference

Source: `MIDAS_Civil_NX_AI_Training_Pack.zip` (Synced from Google Drive Research Hub 2026-11-26).

## Part A — 12 Worked IRC Bridge Benchmarks

### `benchmark_01_10m_rcc_solid_slab`
```json
{
  "benchmark_id": "benchmark_01_10m_rcc_solid_slab",
  "title": "10 m Single-Span RCC Solid Slab Bridge (2-Lane)",
  "bridge_type": "slab",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      10.0
    ],
    "overall_width_m": 8.5,
    "carriageway_width_m": 7.5,
    "superstructure_depth_m": 0.75,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 4.5,
    "scour_m": 2.5,
    "seismic_zone": "III",
    "soil_type": "Medium",
    "foundation_type": "open",
    "bearing_type": "elastomeric",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.75,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 1880.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 940.0,
      "A2": 940.0
    },
    "equilibrium_check_sum_reactions_kn": 1880.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 2350.0,
    "dl_plus_sidl_max_sf_kn": 940.0,
    "governing_ll_vehicle": "70R_T",
    "irc6_impact_factor": 0.1,
    "ll_max_bm_with_impact_knm": 1452.0,
    "ll_max_sf_with_impact_kn": 616.0,
    "expected_max_ll_deflection_mm": 1.63,
    "irc_deflection_limit_mm": 16.67,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 10.92,
    "fundamental_period_sec": 0.092,
    "seismic_ah": 0.08,
    "governing_seismic_base_shear_kn": 150.4,
    "foundation_max_vertical_demand_kn": 1556.0,
    "foundation_allowable_capacity_kn": 2500.0,
    "foundation_utilization_ratio": 0.622
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      9.28,
      12.56
    ]
  }
}
```

### `benchmark_02_18m_rcc_tbeam`
```json
{
  "benchmark_id": "benchmark_02_18m_rcc_tbeam",
  "title": "18 m Single-Span RCC T-Beam Bridge (3-Girder, 2-Lane)",
  "bridge_type": "tbeam",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      18.0
    ],
    "overall_width_m": 8.5,
    "carriageway_width_m": 7.5,
    "superstructure_depth_m": 1.45,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 6.0,
    "scour_m": 4.5,
    "seismic_zone": "III",
    "soil_type": "Medium",
    "foundation_type": "pile10",
    "bearing_type": "elastomeric",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 4086.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 2043.0,
      "A2": 2043.0
    },
    "equilibrium_check_sum_reactions_kn": 4086.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 9193.5,
    "dl_plus_sidl_max_sf_kn": 2043.0,
    "governing_ll_vehicle": "70R_W",
    "irc6_impact_factor": 0.1875,
    "ll_max_bm_with_impact_knm": 3503.12,
    "ll_max_sf_with_impact_kn": 878.75,
    "expected_max_ll_deflection_mm": 2.74,
    "irc_deflection_limit_mm": 30.0,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 6.62,
    "fundamental_period_sec": 0.151,
    "seismic_ah": 0.08,
    "governing_seismic_base_shear_kn": 326.88,
    "foundation_max_vertical_demand_kn": 2921.75,
    "foundation_allowable_capacity_kn": 3800.0,
    "foundation_utilization_ratio": 0.769
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      5.63,
      7.61
    ]
  }
}
```

### `benchmark_03_32m_psc_i_girder_composite`
```json
{
  "benchmark_id": "benchmark_03_32m_psc_i_girder_composite",
  "title": "32 m PSC I-Girder Composite Bridge (4-Girder, 2-Lane + Footpath)",
  "bridge_type": "psci",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      32.0
    ],
    "overall_width_m": 11.0,
    "carriageway_width_m": 8.5,
    "superstructure_depth_m": 2.0,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 9.0,
    "scour_m": 7.5,
    "seismic_zone": "IV",
    "soil_type": "Medium",
    "foundation_type": "pile12",
    "bearing_type": "elastomeric",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 9184.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 4592.0,
      "A2": 4592.0
    },
    "equilibrium_check_sum_reactions_kn": 9184.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 36736.0,
    "dl_plus_sidl_max_sf_kn": 4592.0,
    "governing_ll_vehicle": "70R_W",
    "irc6_impact_factor": 0.1184,
    "ll_max_bm_with_impact_knm": 6878.16,
    "ll_max_sf_with_impact_kn": 995.38,
    "expected_max_ll_deflection_mm": 5.15,
    "irc_deflection_limit_mm": 40.0,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 3.38,
    "fundamental_period_sec": 0.296,
    "seismic_ah": 0.12,
    "governing_seismic_base_shear_kn": 1102.08,
    "foundation_max_vertical_demand_kn": 5587.38,
    "foundation_allowable_capacity_kn": 6800.0,
    "foundation_utilization_ratio": 0.822
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      2.87,
      3.89
    ]
  }
}
```

### `benchmark_04_55m_psc_box_girder`
```json
{
  "benchmark_id": "benchmark_04_55m_psc_box_girder",
  "title": "55 m Single-Cell PSC Box Girder Bridge (3-Lane)",
  "bridge_type": "box",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      55.0
    ],
    "overall_width_m": 13.0,
    "carriageway_width_m": 10.5,
    "superstructure_depth_m": 2.85,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 12.0,
    "scour_m": 11.0,
    "seismic_zone": "IV",
    "soil_type": "Medium",
    "foundation_type": "well",
    "bearing_type": "pot_ptfe",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 21725.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 10862.5,
      "A2": 10862.5
    },
    "equilibrium_check_sum_reactions_kn": 21725.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 149359.38,
    "dl_plus_sidl_max_sf_kn": 10862.5,
    "governing_ll_vehicle": "ClassA",
    "irc6_impact_factor": 0.0738,
    "ll_max_bm_with_impact_knm": 14388.92,
    "ll_max_sf_with_impact_kn": 1267.08,
    "expected_max_ll_deflection_mm": 9.62,
    "irc_deflection_limit_mm": 68.75,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 1.78,
    "fundamental_period_sec": 0.562,
    "seismic_ah": 0.1162,
    "governing_seismic_base_shear_kn": 2524.45,
    "foundation_max_vertical_demand_kn": 12129.58,
    "foundation_allowable_capacity_kn": 14500.0,
    "foundation_utilization_ratio": 0.837
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      1.51,
      2.05
    ]
  }
}
```

### `benchmark_05_26m_steel_plate_composite`
```json
{
  "benchmark_id": "benchmark_05_26m_steel_plate_composite",
  "title": "26 m Composite Steel Plate Girder Bridge (4-Girder E350 + M40)",
  "bridge_type": "splate",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      26.0
    ],
    "overall_width_m": 11.0,
    "carriageway_width_m": 8.5,
    "superstructure_depth_m": 1.65,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 7.5,
    "scour_m": 5.0,
    "seismic_zone": "III",
    "soil_type": "Medium",
    "foundation_type": "pile10",
    "bearing_type": "elastomeric",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 4862.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 2431.0,
      "A2": 2431.0
    },
    "equilibrium_check_sum_reactions_kn": 4862.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 15801.5,
    "dl_plus_sidl_max_sf_kn": 2431.0,
    "governing_ll_vehicle": "70R_W",
    "irc6_impact_factor": 0.2278,
    "ll_max_bm_with_impact_knm": 5832.05,
    "ll_max_sf_with_impact_kn": 1031.35,
    "expected_max_ll_deflection_mm": 4.89,
    "irc_deflection_limit_mm": 32.5,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 4.88,
    "fundamental_period_sec": 0.205,
    "seismic_ah": 0.08,
    "governing_seismic_base_shear_kn": 388.96,
    "foundation_max_vertical_demand_kn": 3462.35,
    "foundation_allowable_capacity_kn": 4600.0,
    "foundation_utilization_ratio": 0.753
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      4.15,
      5.61
    ]
  }
}
```

### `benchmark_06_45m_steel_box_composite`
```json
{
  "benchmark_id": "benchmark_06_45m_steel_box_composite",
  "title": "45 m Composite Steel Tub/Box Girder Bridge (Twin Tub E350 + M40)",
  "bridge_type": "sbox",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      45.0
    ],
    "overall_width_m": 12.5,
    "carriageway_width_m": 10.0,
    "superstructure_depth_m": 2.15,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 10.0,
    "scour_m": 6.5,
    "seismic_zone": "IV",
    "soil_type": "Hard",
    "foundation_type": "pile12",
    "bearing_type": "pot_ptfe",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 10485.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 5242.5,
      "A2": 5242.5
    },
    "equilibrium_check_sum_reactions_kn": 10485.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 58978.12,
    "dl_plus_sidl_max_sf_kn": 5242.5,
    "governing_ll_vehicle": "70R_W",
    "irc6_impact_factor": 0.1538,
    "ll_max_bm_with_impact_knm": 10845.72,
    "ll_max_sf_with_impact_kn": 1176.88,
    "expected_max_ll_deflection_mm": 8.29,
    "irc_deflection_limit_mm": 56.25,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 2.64,
    "fundamental_period_sec": 0.379,
    "seismic_ah": 0.12,
    "governing_seismic_base_shear_kn": 1258.2,
    "foundation_max_vertical_demand_kn": 6419.38,
    "foundation_allowable_capacity_kn": 7800.0,
    "foundation_utilization_ratio": 0.823
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      2.24,
      3.04
    ]
  }
}
```

### `benchmark_07_60m_steel_warren_truss`
```json
{
  "benchmark_id": "benchmark_07_60m_steel_warren_truss",
  "title": "60 m Through-Type Steel Warren Truss Bridge (E350)",
  "bridge_type": "truss",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      60.0
    ],
    "overall_width_m": 11.5,
    "carriageway_width_m": 9.0,
    "superstructure_depth_m": 7.5,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 11.0,
    "scour_m": 9.0,
    "seismic_zone": "IV",
    "soil_type": "Medium",
    "foundation_type": "pile15",
    "bearing_type": "spherical",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 12900.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 6450.0,
      "A2": 6450.0
    },
    "equilibrium_check_sum_reactions_kn": 12900.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 96750.0,
    "dl_plus_sidl_max_sf_kn": 6450.0,
    "governing_ll_vehicle": "ClassA",
    "irc6_impact_factor": 0.1224,
    "ll_max_bm_with_impact_knm": 15938.08,
    "ll_max_sf_with_impact_kn": 1290.76,
    "expected_max_ll_deflection_mm": 6.1,
    "irc_deflection_limit_mm": 75.0,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 2.92,
    "fundamental_period_sec": 0.342,
    "seismic_ah": 0.12,
    "governing_seismic_base_shear_kn": 1548.0,
    "foundation_max_vertical_demand_kn": 7740.76,
    "foundation_allowable_capacity_kn": 9600.0,
    "foundation_utilization_ratio": 0.806
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      2.48,
      3.36
    ]
  }
}
```

### `benchmark_08_2x4m_rcc_box_culvert`
```json
{
  "benchmark_id": "benchmark_08_2x4m_rcc_box_culvert",
  "title": "2 x 4.0 m Twin-Cell RCC Box Culvert / Underpass (Raft Soil Springs)",
  "bridge_type": "boxb",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 2,
    "span_lengths_m": [
      4.0,
      4.0
    ],
    "overall_width_m": 12.0,
    "carriageway_width_m": 9.5,
    "superstructure_depth_m": 0.45,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 4.0,
    "scour_m": 0.0,
    "seismic_zone": "II",
    "soil_type": "Medium",
    "foundation_type": "raft",
    "bearing_type": "none",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.45,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 1360.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 272.0,
      "P1": 816.0,
      "A2": 272.0
    },
    "equilibrium_check_sum_reactions_kn": 1360.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 217.6,
    "dl_plus_sidl_max_sf_kn": 408.0,
    "governing_ll_vehicle": "70R_T",
    "irc6_impact_factor": 0.25,
    "ll_max_bm_with_impact_knm": 262.5,
    "ll_max_sf_with_impact_kn": 425.0,
    "expected_max_ll_deflection_mm": 0.1,
    "irc_deflection_limit_mm": 6.67,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 39.6,
    "fundamental_period_sec": 0.025,
    "seismic_ah": 0.05,
    "governing_seismic_base_shear_kn": 68.0,
    "foundation_max_vertical_demand_kn": 1241.0,
    "foundation_allowable_capacity_kn": 2200.0,
    "foundation_utilization_ratio": 0.564
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      33.66,
      45.54
    ]
  }
}
```

### `benchmark_09_120m_bowstring_tied_arch`
```json
{
  "benchmark_id": "benchmark_09_120m_bowstring_tied_arch",
  "title": "120 m Steel Bowstring / Tied Arch Bridge (Rise 22 m, Hangers)",
  "bridge_type": "arch",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 1,
    "span_lengths_m": [
      120.0
    ],
    "overall_width_m": 13.5,
    "carriageway_width_m": 11.0,
    "superstructure_depth_m": 22.0,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 12.0,
    "scour_m": 12.0,
    "seismic_zone": "IV",
    "soil_type": "Medium",
    "foundation_type": "well",
    "bearing_type": "spherical",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 35160.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 17580.0,
      "A2": 17580.0
    },
    "equilibrium_check_sum_reactions_kn": 35160.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 527400.0,
    "dl_plus_sidl_max_sf_kn": 17580.0,
    "governing_ll_vehicle": "ClassA",
    "irc6_impact_factor": 0.0674,
    "ll_max_bm_with_impact_knm": 33623.1,
    "ll_max_sf_with_impact_kn": 1761.21,
    "expected_max_ll_deflection_mm": 8.85,
    "irc_deflection_limit_mm": 150.0,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 1.51,
    "fundamental_period_sec": 0.662,
    "seismic_ah": 0.0986,
    "governing_seismic_base_shear_kn": 3466.78,
    "foundation_max_vertical_demand_kn": 19341.21,
    "foundation_allowable_capacity_kn": 24000.0,
    "foundation_utilization_ratio": 0.806
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      1.28,
      1.74
    ]
  }
}
```

### `benchmark_10_150m_extradosed_bridge`
```json
{
  "benchmark_id": "benchmark_10_150m_extradosed_bridge",
  "title": "150 m Main Span Extradosed PSC Box Bridge (85+150+85 m)",
  "bridge_type": "extra",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 3,
    "span_lengths_m": [
      85.0,
      150.0,
      85.0
    ],
    "overall_width_m": 15.0,
    "carriageway_width_m": 12.5,
    "superstructure_depth_m": 3.8,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 16.0,
    "scour_m": 14.0,
    "seismic_zone": "IV",
    "soil_type": "Medium",
    "foundation_type": "well",
    "bearing_type": "pot_ptfe",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 152960.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 28680.0,
      "P1": 47800.0,
      "P2": 47800.0,
      "A2": 28680.0
    },
    "equilibrium_check_sum_reactions_kn": 152960.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 860400.0,
    "dl_plus_sidl_max_sf_kn": 43020.0,
    "governing_ll_vehicle": "ClassA",
    "irc6_impact_factor": 0.0288,
    "ll_max_bm_with_impact_knm": 43209.6,
    "ll_max_sf_with_impact_kn": 2160.48,
    "expected_max_ll_deflection_mm": 26.54,
    "irc_deflection_limit_mm": 187.5,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 0.5,
    "fundamental_period_sec": 2.0,
    "seismic_ah": 0.0326,
    "governing_seismic_base_shear_kn": 4986.5,
    "foundation_max_vertical_demand_kn": 49960.48,
    "foundation_allowable_capacity_kn": 88000.0,
    "foundation_utilization_ratio": 0.568
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      0.42,
      0.57
    ]
  }
}
```

### `benchmark_11_280m_cable_stayed_bridge`
```json
{
  "benchmark_id": "benchmark_11_280m_cable_stayed_bridge",
  "title": "280 m Main Span Cable-Stayed Bridge (120+280+120 m, Composite Deck)",
  "bridge_type": "cs",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 3,
    "span_lengths_m": [
      120.0,
      280.0,
      120.0
    ],
    "overall_width_m": 16.5,
    "carriageway_width_m": 14.0,
    "superstructure_depth_m": 2.8,
    "skew_deg": 0.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 22.0,
    "scour_m": 15.0,
    "seismic_zone": "V",
    "soil_type": "Medium",
    "foundation_type": "pile20",
    "bearing_type": "spherical",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 188240.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 40544.0,
      "P1": 53576.0,
      "P2": 53576.0,
      "A2": 40544.0
    },
    "equilibrium_check_sum_reactions_kn": 188240.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 2270464.0,
    "dl_plus_sidl_max_sf_kn": 60816.0,
    "governing_ll_vehicle": "ClassA",
    "irc6_impact_factor": 0.0307,
    "ll_max_bm_with_impact_knm": 59780.6,
    "ll_max_sf_with_impact_kn": 2525.21,
    "expected_max_ll_deflection_mm": 72.12,
    "irc_deflection_limit_mm": 350.0,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 0.22,
    "fundamental_period_sec": 4.545,
    "seismic_ah": 0.0215,
    "governing_seismic_base_shear_kn": 4047.16,
    "foundation_max_vertical_demand_kn": 56101.21,
    "foundation_allowable_capacity_kn": 115000.0,
    "foundation_utilization_ratio": 0.488
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      0.19,
      0.25
    ]
  }
}
```

### `benchmark_12_40m_skew25_3span_continuous_river_bridge`
```json
{
  "benchmark_id": "benchmark_12_40m_skew25_3span_continuous_river_bridge",
  "title": "3 x 40 m Skew 25 deg Continuous PSC Box River Bridge (Scour + Piles)",
  "bridge_type": "box",
  "units": {
    "force": "KN",
    "dist": "M",
    "stress": "KPA",
    "deflection": "MM"
  },
  "inputs": {
    "spans": 3,
    "span_lengths_m": [
      40.0,
      40.0,
      40.0
    ],
    "overall_width_m": 12.5,
    "carriageway_width_m": 10.0,
    "superstructure_depth_m": 2.25,
    "skew_deg": 25.0,
    "curve_radius_m": 0.0,
    "H_pier_m": 11.5,
    "scour_m": 10.5,
    "seismic_zone": "IV",
    "soil_type": "Medium",
    "foundation_type": "pile15",
    "bearing_type": "pot_ptfe",
    "ll_class": "Class A + 70R",
    "thermal_delta_t_c": 20.0,
    "ds_m": 0.225,
    "wc_m": 0.065
  },
  "analytical_hand_calc": {
    "total_gravity_dl_plus_sidl_kn": 41640.0,
    "support_dl_plus_sidl_reactions_kn": {
      "A1": 5552.0,
      "P1": 15268.0,
      "P2": 15268.0,
      "A2": 5552.0
    },
    "equilibrium_check_sum_reactions_kn": 41640.0,
    "equilibrium_error_kn": 0.0,
    "dl_plus_sidl_max_bm_knm": 44416.0,
    "dl_plus_sidl_max_sf_kn": 8328.0,
    "governing_ll_vehicle": "70R_W",
    "irc6_impact_factor": 0.0978,
    "ll_max_bm_with_impact_knm": 8178.61,
    "ll_max_sf_with_impact_kn": 1075.84,
    "expected_max_ll_deflection_mm": 3.52,
    "irc_deflection_limit_mm": 50.0,
    "deflection_status": "PASS",
    "fundamental_frequency_hz": 2.62,
    "fundamental_period_sec": 0.382,
    "seismic_ah": 0.12,
    "governing_seismic_base_shear_kn": 4996.8,
    "foundation_max_vertical_demand_kn": 16343.84,
    "foundation_allowable_capacity_kn": 21000.0,
    "foundation_utilization_ratio": 0.778
  },
  "expected_civil_nx_tolerances": {
    "equilibrium_reaction_sum_pct": 0.5,
    "midspan_bm_grillage_vs_beam_pct": 8.0,
    "support_shear_pct": 6.0,
    "mode1_frequency_range_hz": [
      2.23,
      3.01
    ]
  }
}
```

## Part B — 8 MIDAS Civil NX REST API Endpoint Schema Maps

### `01_superstructure_12_types_sect_node_elem`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, endpoints`
```json
{
  "schema_id": "01_superstructure_12_types_sect_node_elem",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/33016922742937-MIDAS-API-Online-Manual",
    "https://support.midasuser.com/hc/en-us/articles/35938998724377-Section-Properties-Composite-PSC",
    "https://support.midasuser.com/hc/en-us/articles/35939122737689-Section-Properties-Composite-Steel",
    "https://support.midasuser.com/hc/en-us/articles/35806934300825-Element"
  ],
  "endpoints": {
    "composite_psc_i_girder": {
      "endpoint": "/db/SECT",
      "methods": [
        "POST",
        "GET",
        "PUT",
        "DELETE"
      ],
      "status": "VERIFIED",
      "source_url": "https://support.midasuser.com/hc/en-us/articles/35938998724377-Section-Properties-Composite-PSC",
      "irc_mapping": "IRC:112-2020 precast PSC I-girder (M50) with cast-in-situ M40 deck slab (225-250 mm) and 75-100 mm haunch.",
      "payload_example": {
        "Assign": {
          "101": {
            "SECTTYPE": "COMPOSITE",
            "SECT_NAME": "PSC_I_32m_Mid",
            "SECT_BEFORE": {
              "OFFSET_PT": "CT",
              "OFFSET_CENTER": 0,
              "USER_OFFSET_REF": 0,
              "HORZ_OFFSET_OPT": 0,
              "USERDEF_OFFSET_YI": 0,
              "VERT_OFFSET_OPT": 0,
              "USERDEF_OFFSET_ZI": 0,
              "USE_SHEAR_DEFORM": true,
              "USE_WARPING_EFFECT": false,
              "SHAPE": "CI",
              "SECT_I": {
                "vSIZE_PSC_A": [
                  2.0,
                  0.2,
                  0.15,
                  0.0,
                  0.15,
                  1.05,
                  0.2,
                  0.0,
                  0.25,
                  0.0
                ],
                "vSIZE_PSC_B": [
                  0.3,
                  1.1,
                  0.3,
                  0.65,
                  0.65,
                  0.3,
                  0.65
                ],
                "vSIZE_PSC_C": [
                  0.2,
                  0.15,
                  0.0,
                  0.15,
                  1.05,
                  0.2,
                  0.0,
                  0.25,
                  0.0
                ],
                "vSIZE_PSC_D": [
                  0.3,
                  1.1,
                  0.3,
                  0.65,
                  0.65,
                  0.3,
                  0.65
                ]
              },
              "MATL_ELAST": 1.08,
              "MATL_DENS": 1.0,
              "MATL_POIS_S": 0.2,
              "MATL_POIS_C": 0.2,
              "MATL_THERMAL": 1.0,
              "USE_MULTI_ELAST": false,
              "LONGTERM_ESEC": 1.08,
              "SHRINK_ESEC": 1.08,
              "PSC_OPT1": "",
              "PSC_OPT2": "",
              "JOINT": [
                false,
                false,
                false,
                false,
                false,
                false,
                false,
                false,
                false
              ]
            },
            "SECT_AFTER": {
              "SLAB": [
                2.75,
                0.225,
                0.075
              ]
            }

... (full schema in knowledge_base/midas_ai_training_pack/01_api_schemas/)
```

### `02_skew_curved_diaphragms_grillage_mesh`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, skew_node_local_axis, curved_and_skew_lane_eccentricity, diaphragms_and_beam_end_releases`
```json
{
  "schema_id": "02_skew_curved_diaphragms_grillage_mesh",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/33016922742937-MIDAS-API-Online-Manual",
    "https://support.midasuser.com/hc/en-us/articles/35947184258585-Beam-End-Release",
    "https://support.midasuser.com/hc/en-us/articles/35955251576089-Traffic-Line-Lanes-India"
  ],
  "skew_node_local_axis": {
    "endpoint": "/db/SKEW",
    "status": "NEEDS_LIVE_PROBE_ON_V975",
    "probe_endpoints": [
      "GET /db/SKEW"
    ],
    "verified_endpoint_exists": true,
    "engineering_formula": {
      "definition": "For a bridge with skew angle theta (0 to 45 deg measured from normal to longitudinal X-axis), rotate support node local Z-axis by Rz = +theta (or -theta matching abutment line orientation) so local x' is along girder/traffic and local y' is parallel to the skew abutment/pier cap axis.",
      "reaction_extraction_rule": "After assigning /db/SKEW on support nodes, ALWAYS query /post/TABLE with TABLE_TYPE='REACTIONL' (Local) instead of 'REACTIONG' to read true longitudinal (Fx) and transverse-along-pier (Fy) bearing reactions."
    },
    "template_payload": {
      "Assign": {
        "1": {
          "iMETHOD": 1,
          "ANGLE_X": 0.0,
          "ANGLE_Y": 0.0,
          "ANGLE_Z": 25.0
        }
      }
    }
  },
  "curved_and_skew_lane_eccentricity": {
    "endpoint": "/db/LLANid",
    "status": "VERIFIED",
    "source_url": "https://support.midasuser.com/hc/en-us/articles/35955251576089-Traffic-Line-Lanes-India",
    "math_rules": {
      "skew_node_numbering": "Number longitudinal girder nodes sequentially along each girder line (g*1000 + i) with x_i = x0 + i*dx + y_g*tan(theta) for skew-parallel mesh (recommended for skew <= 20 deg) or orthogonal mesh with triangular transition at ends (for skew > 20 deg to avoid distorted obtuse-corner elements).",
      "curved_alignment_nodes": "For horizontal curve radius R (m) and superelevation e (%), girder g at radial offset r_g from centerline has R_g = R + r_g, coordinates X = R_g * sin(s/R), Y = R - R_g * cos(s/R), Z = Z_cl + r_g * e.",
      "llanid_eccentricity": "In /db/LLANid, ECC is positive to the LEFT of the element i->j direction (local +y). For a spine/centerline girder, lane center at transverse offset y_lane from centerline has ECC = y_lane. Set SKEW_START and SKEW_END in COMMON to the skew angle in degrees."
    }
  },
  "diaphragms_and_beam_end_releases": {
    "frls_endpoint": "/db/FRLS",
    "frls_status": "VERIFIED",
    "frls_source_url": "https://support.midasuser.com/hc/en-us/articles/35947184258585-Beam-End-Release",
    "offs_endpoint": "/db/OFFS",
    "offs_status": "NEEDS_LIVE_PROBE_ON_V975",
    "probe_endpoints": [
      "GET /db/OFFS"
    ],
    "payload_example_frls_pinned_cross_frame": {
      "Assign": {
        "501": {
          "ITEMS": [
            {
              "ID": 1,
              "GROUP_NAME": "Diaphragm_Releases",
              "bVALUE": false,
              "FLAG_I": "0000110",
              "VALUE_I": [
                0,
                0,
                0,
                0,
                0,
                0,
                0
              ],
              "FLAG_J": "00001
... (full schema in knowledge_base/midas_ai_training_pack/01_api_schemas/)
```

### `03_prestress_tdnt_tdna_tdpl_creep_shrinkage_stag_cscs`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, time_dependent_materials, tendons, construction_stages_and_composite_cscs`
```json
{
  "schema_id": "03_prestress_tdnt_tdna_tdpl_creep_shrinkage_stag_cscs",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/35808006330009-Time-Dependent-Material-Properties-Creep-Shrinkage",
    "https://support.midasuser.com/hc/en-us/articles/37064850474265-Time-Dependent-Material-Link",
    "https://support.midasuser.com/hc/en-us/articles/35954555962137-Tendon-Profile",
    "https://support.midasuser.com/hc/en-us/articles/35987625234201-Composite-Section-for-Construction-Stage",
    "https://support.midasuser.com/hc/en-us/articles/35990281053465-Construction-Stage-Analysis-Control-Data"
  ],
  "time_dependent_materials": {
    "tdmt_endpoint": "/db/TDMT",
    "tdmt_status": "VERIFIED",
    "tdmt_payload_irc112": {
      "Assign": {
        "1": {
          "NAME": "TDMT_M50_IRC112",
          "CODE": "INDIA_IRC_112_2011",
          "STR": 50000,
          "HU": 70,
          "AGE": 3,
          "MSIZE": 0.45,
          "CTYPE": "NR"
        },
        "2": {
          "NAME": "TDMT_M40_SLAB_IRC112",
          "CODE": "INDIA_IRC_112_2011",
          "STR": 40000,
          "HU": 70,
          "AGE": 3,
          "MSIZE": 0.25,
          "CTYPE": "NR"
        }
      }
    },
    "tdmt_notes": [
      "STR is in kN/m^2 (kPa): M50 = 50000 kN/m^2, M40 = 40000 kN/m^2.",
      "MSIZE is notional member size h0 = 2*Ac/u in meters (typically 0.35-0.60 m for PSC girders, 0.22-0.30 m for deck slabs).",
      "CTYPE for INDIA_IRC_112_2011: 'SL' (slow), 'NR' (normal OPC 43/53), 'RS' (rapid hardening). Alternative CODE='CEB_FIP_2010' or 'CEB' (1990).",
      "Material Link endpoint is /db/TMAT (NOT /db/TMLK). Verified from MIDAS API Online Manual."
    ],
    "tmat_endpoint": "/db/TMAT",
    "tmat_status": "VERIFIED_ENDPOINT_KEYS_NEED_PROBE",
    "probe_endpoints": [
      "GET /db/TMAT",
      "GET /db/TDMF",
      "GET /db/TDME"
    ],
    "tmat_payload_template": {
      "Assign": {
        "1": {
          "TDMT_NAME": "TDMT_M50_IRC112",
          "TDME_NAME": ""
        }
      }
    }
  },
  "tendons": {
    "tdnt_endpoint": "/db/TDNT",
    "tdnt_status": "NEEDS_LIVE_PROBE_ON_V975",
    "tdnt_probe": "GET /db/TDNT",
    "tdnt_irc112_parameters": {
      "strand_standard": "IS:14268-2022 Class II Low Relaxation 15.2 mm (140 mm^2) or 12.7 mm (98.7 mm^2), fpk = 1860 MPa (1860000 kN/m^2), Ep = 195 GPa (1.95e8 kN/m^2)",
      "friction_mu": "0.17 (corrugated HDPE duct) or 0.25 (bright metal sheathing) per IRC:112 Cl. 7.9.3.2",
      "wobble_k": "0.0015 to 0.0033 /m (IRC:112 Cl. 7.9.3.2: k = 0.005 to 0.01 rad/m * mu)",
      "anchorage_slip": "0.006 m (6 mm typical wedge draw-in)"
    },
    "tdna_endpoint": "/db/TDNA",
    "tdna_status": "VERIFIED",
    "tdna_source_url": "https://support.midasuser.com/hc/en-us/articles/35954555962137-Tendon-Profile",
    "tdna_payload_example_2d_parabolic": {
      "Assign": {
        "1": {
          "NAME": "G1_CABLE_1",
          "TDN_PROP": 1,
          "ELEM": [
            101,
            102,
            103,
            104,
            105,
            106,
            107,
            108
          ],
          "BELENG": 0.0,
          "ELENG": 0.0,
          "CURVE": "SPLINE",
          "INPUT": "2D",
  
... (full schema in knowledge_base/midas_ai_training_pack/01_api_schemas/)
```

### `04_moving_loads_india_classA_70R_SV_footpath_braking_centrifugal`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, mvcd_payload, llanid_payload, mvhl_vehicles_india, mvldid_and_mvctid`
```json
{
  "schema_id": "04_moving_loads_india_classA_70R_SV_footpath_braking_centrifugal",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/35955251576089-Traffic-Line-Lanes-India",
    "https://support.midasuser.com/hc/en-us/articles/35958578983065-Vehicles-India",
    "https://support.midasuser.com/hc/en-us/articles/18105900467609-Moving-Load-Analysis-Control",
    "https://irc.nic.in/WriteReadData/LINKS/Notification%20No.%2083%20IRC%20620294b18-a6ba-4d0f-83da-c4207940f87e.pdf"
  ],
  "mvcd_payload": {
    "endpoint": "/db/MVCD",
    "status": "VERIFIED",
    "payload": {
      "Assign": {
        "1": {
          "CODE": "INDIA"
        }
      }
    }
  },
  "llanid_payload": {
    "endpoint": "/db/LLANid",
    "status": "VERIFIED",
    "source_url": "https://support.midasuser.com/hc/en-us/articles/35955251576089-Traffic-Line-Lanes-India",
    "payload_example": {
      "Assign": {
        "1": {
          "COMMON": {
            "LL_NAME": "Lane_ClassA_L1",
            "LOAD_DIST": "CROSS",
            "GROUP_NAME": "GRP_CROSS_BEAMS",
            "SKEW_START": 0.0,
            "SKEW_END": 0.0,
            "MOVING": "BOTH",
            "WHEEL_SPACE": 1.8,
            "WIDTH": 0,
            "OPT_AUTO_LANE": false,
            "ALLOW_WIDTH": 0
          },
          "LANE_ITEMS": [
            {
              "ELEM": 101,
              "ECC": -2.15,
              "SPAN": 32.0,
              "IMPACT_SPAN": 1,
              "IMPACT_FACTOR": 0
            },
            {
              "ELEM": 102,
              "ECC": -2.15,
              "SPAN": 32.0,
              "IMPACT_SPAN": 1,
              "IMPACT_FACTOR": 0
            },
            {
              "ELEM": 103,
              "ECC": -2.15,
              "SPAN": 32.0,
              "IMPACT_SPAN": 1,
              "IMPACT_FACTOR": 0
            }
          ]
        }
      }
    },
    "pitfalls": [
      "LOAD_DIST='CROSS' distributes wheel loads via transverse grillage beams in GROUP_NAME; LOAD_DIST='LANE' places load directly on the spine beam.",
      "IMPACT_SPAN=1 tells Civil NX to auto-compute IRC:6 Cl. 208 impact factor from SPAN (m); IMPACT_SPAN=0 uses manual IMPACT_FACTOR (set 0.0 for IRC:6 Cl. 204.5 Special Vehicle SV which has NO impact factor!).",
      "ELEM list in LANE_ITEMS MUST be ordered continuously from start support to end support; out-of-order elements cause HTTP 400 or zero moving load results."
    ]
  },
  "mvhl_vehicles_india": {
    "endpoint": "/db/MVHL",
    "status": "VERIFIED",
    "source_url": "https://support.midasuser.com/hc/en-us/articles/35958578983065-Vehicles-India",
    "standard_irc6_payload": {
      "Assign": {
        "1": {
          "MVLD_CODE": 7,
          "VEHICLE_LOAD_NAME": "IRC_ClassA",
          "VEHICLE_LOAD_NUM": 1,
          "VEHICLE_TYPE_NAME": "ClassA",
          "STANDARD_CODE": "IRC:6-2000"
        },
        "2": {
          "MVLD_CODE": 7,
          "VEHICLE_LOAD_NAME": "IRC_Class70R",
          "VEHICLE_LOAD_NUM": 1,
          "VEHICLE_TYPE_NAME": "Class70R",
          "STANDARD_CODE": "IRC:6-2000"
        },
        "3": {
          "MVLD_CODE": 7,
          "VEHICLE_LOAD_NAME": "IRC_ClassAA",
          "VEHICLE_LOAD_NUM": 
... (full schema in knowledge_base/midas_ai_training_pack/01_api_schemas/)
```

### `05_substructure_soil_springs_piles_wells_bearings_skews`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, point_soil_springs_nspr, surface_springs_ssps, bearings_elnk_and_nlnk`
```json
{
  "schema_id": "05_substructure_soil_springs_piles_wells_bearings_skews",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/35945908301081-Point-Spring",
    "https://support.midasuser.com/hc/en-us/articles/35946439146649-Elastic-Link",
    "https://support.midasuser.com/hc/en-us/articles/35946942651289-General-Link",
    "https://support.midasuser.com/hc/en-us/articles/33016922742937-MIDAS-API-Online-Manual"
  ],
  "point_soil_springs_nspr": {
    "endpoint": "/db/NSPR",
    "status": "VERIFIED",
    "source_url": "https://support.midasuser.com/hc/en-us/articles/35945908301081-Point-Spring",
    "engineering_rules": {
      "scour_cut_off": "Assign ZERO lateral soil springs above Maximum Scour Level (MSL = HFL - 2.0*d_sm for piers, HFL - 1.27*d_sm for abutments per IRC:78-2014 Cl. 703.3). Start /db/NSPR springs ONLY at nodes below MSL.",
      "lateral_py_stiffness": "K_lat_i = k_h(z_i) * D_pile * dz_i (kN/m), where k_h = eta_h * z_below_msl / D_pile for cohesionless soils (IS:2911 Pt-1 Sec-2 Annex C) or k_h = 67*c_u / D_pile for stiff clay.",
      "vertical_tz_qz": "Skin friction spring K_tz = q_s * pi * D_pile * dz / u_y (u_y ~ 0.005-0.01 m); Tip end-bearing spring K_qz = q_b * A_tip / u_b (u_b ~ 0.025*D) applied at pile toe node with TYPE='COMP', DIR=5 (Dz- compression-only)."
    },
    "payload_example_linear_and_comp": {
      "Assign": {
        "2001": {
          "ITEMS": [
            {
              "ID": 1,
              "TYPE": "LINEAR",
              "F_S": [
                false,
                false,
                false,
                false,
                false,
                false
              ],
              "SDR": [
                42500.0,
                42500.0,
                18000.0,
                0.0,
                0.0,
                0.0
              ],
              "DAMPING": false,
              "GROUP_NAME": "BNGR_PILE_SOIL"
            }
          ]
        },
        "2010": {
          "ITEMS": [
            {
              "ID": 1,
              "TYPE": "COMP",
              "GROUP_NAME": "BNGR_PILE_TOE",
              "DIR": 5,
              "DV": [
                0,
                0,
                0
              ],
              "STIFF": 350000.0
            }
          ]
        }
      }
    }
  },
  "surface_springs_ssps": {
    "endpoint": "/db/SSPS",
    "ope_endpoint": "/ope/SSPS",
    "status": "NEEDS_LIVE_PROBE_ON_V975",
    "probe_endpoints": [
      "GET /db/SSPS"
    ],
    "note": "Official endpoint is /db/SSPS (NOT /db/SSPR). Used for Open Footing, Raft, Box Culvert Base, and Well Curb Base with compression-only subgrade modulus Ks = 40 * FOS * SBC (Bowles) in kN/m^3."
  },
  "bearings_elnk_and_nlnk": {
    "elnk_endpoint": "/db/ELNK",
    "elnk_status": "VERIFIED",
    "elnk_source_url": "https://support.midasuser.com/hc/en-us/articles/35946439146649-Elastic-Link",
    "irc83_elastomeric_stiffness_formulas": {
      "vertical_kv": "Kv = Ec * A_eff / h_ri, where Ec = 1 / (1/(5*G*S^2) + 1/K_bulk), K_bulk = 2000 MPa, G = 0.9 MPa (IRC:83 Pt-II-2018)",
      "horizontal_kh": "Khx = Khy = G * A_plan / T_e (T_e = total elastomer thickness)",
      "rotational_kr": "Kry = 
... (full schema in knowledge_base/midas_ai_training_pack/01_api_schemas/)
```

### `06_seismic_wind_watercurrent_thermal_spfc_splc_bgtmp`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, response_spectrum_spfc_india, response_spectrum_cases_splc, thermal_loads, water_current_and_wind`
```json
{
  "schema_id": "06_seismic_wind_watercurrent_thermal_spfc_splc_bgtmp",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/39508760179097-Response-Spectrum-Functions-India",
    "https://support.midasuser.com/hc/en-us/articles/35963719599641-Response-Spectrum-Load-Cases",
    "https://support.midasuser.com/hc/en-us/articles/35954186047897-Beam-Section-Temperature",
    "https://support.midasuser.com/hc/en-us/articles/35954163821593-Temperature-Gradient"
  ],
  "response_spectrum_spfc_india": {
    "endpoint": "/db/SPFC",
    "status": "VERIFIED",
    "source_url": "https://support.midasuser.com/hc/en-us/articles/39508760179097-Response-Spectrum-Functions-India",
    "payload_example_irc_sp_114": {
      "Assign": {
        "1": {
          "NAME": "IRC_SP114_Z4_S2",
          "iTYPE": 1,
          "iMETHOD": 0,
          "SCALE": 1.0,
          "GRAV": 9.806,
          "DRATIO": 0.05,
          "DESC": "IRC:SP:114-2018 Zone IV (0.24), Medium Soil II, I=1.2, R=3.0 (Ductile RCC Pier)",
          "STR": {
            "SPEC_CODE": "IRC:SP:114-2018"
          },
          "OPT": {
            "SOILCLASS": 1,
            "iSEISZONE": 2
          },
          "VAL": {
            "DP": 5,
            "PERIOD": 6,
            "IE": 1.2,
            "R_": 3.0,
            "DPFAC": 1
          },
          "CALC_OPT": true
        }
      }
    },
    "enums_verified": {
      "SPEC_CODE": [
        "IRC:SP:114-2018",
        "IS1893(2016)",
        "IS2002"
      ],
      "SOILCLASS": {
        "0": "Type I Rock/Hard",
        "1": "Type II Medium",
        "2": "Type III Soft"
      },
      "iSEISZONE": {
        "0": "Zone II (0.10)",
        "1": "Zone III (0.16)",
        "2": "Zone IV (0.24)",
        "3": "Zone V (0.36)",
        "4": "User Defined (requires VAL.USERDEFSEISZONE)"
      },
      "damping_note": "5% for RCC/PSC bridges; 2% for steel bridges (DP=2, DRATIO=0.02 -> multiplying factor 1.40 per IRC:SP:114 Table 4)."
    }
  },
  "response_spectrum_cases_splc": {
    "endpoint": "/db/SPLC",
    "status": "VERIFIED",
    "source_url": "https://support.midasuser.com/hc/en-us/articles/35963719599641-Response-Spectrum-Load-Cases",
    "payload_example_xyz": {
      "Assign": {
        "1": {
          "NAME": "RS_X",
          "DIR": "XY",
          "ANGLE": 0.0,
          "SCALE": 1.0,
          "PMFT": 1.0,
          "bDAMP": false,
          "INTERP": "LOG",
          "DESC": "Longitudinal Seismic (100%)",
          "COMTYPE": "CQC",
          "bADDSIGN": true,
          "iSIGNTYPE": 0,
          "aFUNCNAME": [
            "IRC_SP114_Z4_S2"
          ]
        },
        "2": {
          "NAME": "RS_Y",
          "DIR": "XY",
          "ANGLE": 90.0,
          "SCALE": 1.0,
          "PMFT": 1.0,
          "bDAMP": false,
          "INTERP": "LOG",
          "DESC": "Transverse Seismic (100%)",
          "COMTYPE": "CQC",
          "bADDSIGN": true,
          "iSIGNTYPE": 0,
          "aFUNCNAME": [
            "IRC_SP114_Z4_S2"
          ]
        },
        "3": {
          "NAME": "RS_Z",
          "DIR": "Z",
          "ANGLE": 0.0,
          "SCALE": 0.6667,
          "PMFT": 1.0,
          "bDAMP": false,
          "INTERP": "LOG
... (full schema in knowledge_base/midas_ai_training_pack/01_api_schemas/)
```

### `07_post_table_extraction_all_checks_and_lcom`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, post_table_endpoint, load_combinations_irc6_annex_b`
```json
{
  "schema_id": "07_post_table_extraction_all_checks_and_lcom",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/45171987915929-Designing-with-Intent-The-Vision-Behind-POST-TABLE",
    "https://support.midasuser.com/hc/en-us/articles/36011262919705-Beam-Force-Analysis-Result-Table",
    "https://support.midasuser.com/hc/en-us/articles/36009349748249-Reaction-Analysis-Result-Table",
    "https://support.midasuser.com/hc/en-us/articles/35990806887065-Load-Combinations-General"
  ],
  "post_table_endpoint": {
    "uri": "/post/TABLE",
    "method": "POST",
    "load_case_suffix_rules_verified": {
      "Static": "<NAME>(ST)",
      "Moving_Load": "<NAME>(MV:max) | <NAME>(MV:min) | <NAME>(MV:all)",
      "Response_Spectrum": "<NAME>(RS)",
      "Construction_Stage": "<NAME>(CS)  [requires OPT_CS: true and STAGE_STEP]",
      "LCOM_GEN_non_envelope": "<NAME>(CB)",
      "LCOM_GEN_envelope_bCB_true": "<NAME>(CB:max) | <NAME>(CB:min) | <NAME>(CB:all)",
      "LCOM_CONC": "<NAME>(CBC) | <NAME>(CBC:max) | <NAME>(CBC:min)",
      "LCOM_STLCOMP": "<NAME>(CBSC) | <NAME>(CBSC:max) | <NAME>(CBSC:min)"
    },
    "verified_tables": {
      "REACTIONG": {
        "status": "VERIFIED",
        "payload": {
          "Argument": {
            "TABLE_NAME": "Reactions_Global",
            "TABLE_TYPE": "REACTIONG",
            "UNIT": {
              "FORCE": "kN",
              "DIST": "m"
            },
            "STYLES": {
              "FORMAT": "Fixed",
              "PLACE": 4
            },
            "COMPONENTS": [
              "Node",
              "Load",
              "FX",
              "FY",
              "FZ",
              "MX",
              "MY",
              "MZ"
            ],
            "LOAD_CASE_NAMES": [
              "DL(ST)",
              "SIDL(ST)",
              "MV_ALL(MV:max)",
              "MV_ALL(MV:min)"
            ]
          }
        },
        "returned_columns": [
          "Index",
          "Node",
          "Load",
          "FX",
          "FY",
          "FZ",
          "MX",
          "MY",
          "MZ"
        ],
        "sub_table_summation": "Response includes SUB_TABLES[0].SUMMATIONOFREACTIONFORCESPRINTOUT for instant equilibrium sum(FZ) check."
      },
      "REACTIONL": {
        "status": "VERIFIED",
        "note": "Use REACTIONL for skewed bridges with /db/SKEW assigned to support nodes."
      },
      "BEAMFORCE": {
        "status": "VERIFIED",
        "payload": {
          "Argument": {
            "TABLE_NAME": "Beam_Forces",
            "TABLE_TYPE": "BEAMFORCE",
            "UNIT": {
              "FORCE": "kN",
              "DIST": "m"
            },
            "STYLES": {
              "FORMAT": "Fixed",
              "PLACE": 4
            },
            "COMPONENTS": [
              "Elem",
              "Load",
              "Part",
              "Axial",
              "Shear-y",
              "Shear-z",
              "Torsion",
              "Moment-y",
              "Moment-z"
            ],
            "LOAD_CASE_NAMES": [
              "ULS_BASIC_1(CB:max)",
              "ULS_BASIC_1(CB:min)"
            ],
            "PARTS": [
              "Part I",
              "Part 
... (full schema in knowledge_base/midas_ai_training_pack/01_api_schemas/)
```

### `08_cable_stayed_extradosed_suspension_arch_apis`
- Keys: `schema_id, target_civil_nx_version, units, official_sources, cable_element_elem, pretension_loads_ptns, geometric_nonlinear_control_nlct, unknown_load_factor_ulfc`
```json
{
  "schema_id": "08_cable_stayed_extradosed_suspension_arch_apis",
  "target_civil_nx_version": "v9.7.5+",
  "units": {
    "force": "KN",
    "dist": "M",
    "heat": "KJ",
    "temper": "C",
    "note": "All numeric values in this schema file follow /db/UNIT = {FORCE: 'KN', DIST: 'M', HEAT: 'KJ', TEMPER: 'C'} (SI bridge standard)."
  },
  "official_sources": [
    "https://support.midasuser.com/hc/en-us/articles/35806934300825-Element",
    "https://support.midasuser.com/hc/en-us/articles/33016922742937-MIDAS-API-Online-Manual",
    "https://support.midasuser.com/hc/en-us/articles/35990281053465-Construction-Stage-Analysis-Control-Data"
  ],
  "cable_element_elem": {
    "endpoint": "/db/ELEM",
    "status": "VERIFIED",
    "source_url": "https://support.midasuser.com/hc/en-us/articles/35806934300825-Element",
    "critical_correction": "Cable elements use TYPE='TENSTR' with STYPE=3 (NOT TYPE='CABL').",
    "cable_enum_verified": {
      "1": "Pretension Force (input TENS in kN)",
      "2": "Horizontal Component Force (input TENS in kN)",
      "3": "Unstressed Length Ratio Lu/L (input NON_LEN in 0.5..1.5)"
    },
    "payload_example_stay_cable": {
      "Assign": {
        "8001": {
          "TYPE": "TENSTR",
          "MATL": 4,
          "SECT": 401,
          "NODE": [
            501,
            105
          ],
          "ANGLE": 0.0,
          "STYPE": 3,
          "CABLE": 1,
          "TENS": 3200.0
        }
      }
    },
    "ernst_modulus_note": "For linear/modal post-CS analysis, Civil NX automatically converts cable elements to Ernst equivalent truss modulus E_eq = E / (1 + (w*L_h)^2 * E / (12 * sigma^3)) when STCT.bCHANGE_CABLE = true."
  },
  "pretension_loads_ptns": {
    "endpoint": "/db/PTNS",
    "status": "NEEDS_LIVE_PROBE_ON_V975",
    "probe_endpoints": [
      "GET /db/PTNS",
      "GET /db/EXLD"
    ],
    "critical_correction": "Official endpoint for Pretension Loads is /db/PTNS (NOT /db/PRET)."
  },
  "geometric_nonlinear_control_nlct": {
    "endpoint": "/db/NLCT",
    "status": "NEEDS_LIVE_PROBE_ON_V975",
    "probe_endpoints": [
      "GET /db/NLCT",
      "GET /db/IFGS"
    ],
    "note": "Required for Suspension Bridges (large-displacement catenary cable) and Cable-Stayed Bridges > 200 m. In construction stage analysis, enable geometric nonlinearity via /db/STCT iINC_NLA=1, iLSTEP=5, iMAXITER=30, bDISP=true, DV=0.001."
  },
  "unknown_load_factor_ulfc": {
    "endpoint": "/db/ULFC",
    "status": "NEEDS_LIVE_PROBE_ON_V975",
    "probe_endpoints": [
      "GET /db/ULFC"
    ],
    "critical_correction": "Official endpoint for Unknown Load Factor Constraints is /db/ULFC (NOT /db/ULFT).",
    "engineering_workflow": "1) Define unit pretension load cases PT_1..PT_N on each stay/hanger group via /db/PTNS. 2) Define /db/ULFC constraints limiting deck/pylon dead-load bending moments (My) and vertical deflections (Dz -> 0) under DL + sum(alpha_i * PT_i). 3) Solve for optimal alpha_i (or compute via Python scipy.optimize.lsq_linear using unit influence matrix from /post/TABLE) and update /db/PTNS with final cable tensions."
  }
}
```
