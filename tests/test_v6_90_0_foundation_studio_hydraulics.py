"""v6.90.0 Verification Suite: Hydraulics SSOT (HYD-01..HYD-21), Foundation Studio & Left Sidebar."""
from __future__ import annotations

import math
from pathlib import Path

from app.app_paths import APP_VERSION
from app.bridge_schema import Stage1Payload
from app.civil_nx_builders.common import parse_stage1_to_spec
from app.components.universal_standard_gad_parametric import build_standard_gad_spec
from app.design_report_generator import _adapt_ctx, _compute_engineering_dossier_data, extract_unified_gfc_context
from app.html_wrapper import build_wrapped_html
from app.parametric_gfc_context import extract_unified_gfc_context as build_parametric_gfc_context
from app.survey_intake import derive_site_engineering

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_01_base_html_protected_and_wrapper_loads_foundation_studio():
    base_html = REPO_ROOT / "assets" / "Design Line Smart Bridge.html"
    assert base_html.stat().st_size == 809216, "Protected master HTML must stay 809,216 B untouched!"
    assert tuple(int(x) for x in APP_VERSION.split(".")[:3]) >= (6, 90, 0)
    wrapped = build_wrapped_html(base_html)
    i_diag = wrapped.index(f"/static/diagrams_pro.js?v={APP_VERSION}")
    i_fs = wrapped.index(f"/static/foundation_studio_panel.js?v={APP_VERSION}")
    i_3d = wrapped.index(f"/static/bridge_3d_viewer.js?v={APP_VERSION}")
    assert i_diag < i_fs < i_3d
    assert "?v=6.89.0" not in wrapped


def test_02_hyd11_dry_crossing_zero_scour_and_clean_hydraulics_in_common():
    payload = Stage1Payload(
        project_name="Dry ROB Check",
        P={
            "type": "psci",
            "total": 60,
            "spans": 2,
            "lanes": 2,
            "river": False,
            "scour": 4.0,
            "hfl": 105.2,
            "lwl": 101.0,
            "dischargeQ": 420,
            "floodV": 3.0,
            "foundPier": "pile12",
            "foundAbut": "pile12",
            "pfLen": 15.0,
            "afLen": 12.0,
            "pier": "multi",
            "pierCols": 3,
            "pfNl": 3,
            "pfNt": 4,
            "afNl": 2,
            "afNt": 5,
        },
        res={"hydraulics_resolved": {"is_river": False, "is_survey": False, "eff_scour_below_bed_m": 0.0, "v_mean_mps": 0.0}},
    )
    spec = parse_stage1_to_spec(payload)
    assert spec.river is False
    assert spec.scour_m == 0.0
    assert spec.hydraulics["hfl"] is None
    assert spec.hydraulics["floodV"] == 0.0
    assert spec.hydraulics["dischargeQ"] is None
    # Verify new unified pierCols & pile grid overrides!
    assert spec.pier_n_cols == 3
    assert (spec.pier_pile_n_long, spec.pier_pile_n_trans) == (3, 4)
    assert (spec.abut_pile_n_long, spec.abut_pile_n_trans) == (2, 5)


def test_03_hyd01_hyd10_hyd17_simple_mode_ssot_no_survey_default_leak():
    payload = Stage1Payload(
        project_name="Simple River SSOT",
        P={
            "type": "psci",
            "total": 60,
            "spans": 2,
            "lanes": 2,
            "river": True,
            "crossingMode": "simple",
            "H": 8.0,
            "frl": 109.5,
            "hfl": 105.2,       # stale hidden Survey default
            "lwl": 101.0,       # stale hidden Survey default
            "dischargeQ": 420,  # stale hidden Survey default
            "floodV": 3.0,      # stale default
            "scour": 4.0,
        },
        res={
            "hydraulics_resolved": {
                "is_river": True,
                "is_survey": False,
                "hfl_rl_m": 104.0,
                "lwl_rl_m": 102.5,
                "v_mean_mps": 2.1,
                "v_max_mps": round(math.sqrt(2.0) * 2.1, 3),
                "afflux_m": 0.0,
                "eff_scour_below_bed_m": 4.0,
                "pier_scour_rl_m": 97.5,
                "abut_scour_rl_m": 98.96,
                "q_eff_m3s": None,
            },
        },
    )
    spec = parse_stage1_to_spec(payload)
    assert spec.hydraulics["hfl_rl_m"] == 104.0
    assert spec.hydraulics["lwl_rl_m"] == 102.5
    assert spec.hydraulics["v_mean_mps"] == 2.1
    assert spec.hydraulics["dischargeQ"] is None
    assert spec.scour_m == 4.0


def test_04_hyd18_standard_gad_honors_ssot_scour_siltf_and_dry():
    # (a) River bridge with explicit hydraulics_resolved SSOT
    gp = build_standard_gad_spec(
        app_P={"type": "psci", "total": 60, "spans": 2, "river": True, "scour": 4.0, "siltF": 0.9, "hfl": 105.2, "frl": 109.5},
        app_res={
            "hydraulics_resolved": {
                "is_river": True,
                "is_survey": False,
                "frl_ref_m": 109.5,
                "deepest_bed_rl_m": 101.5,
                "hfl_rl_m": 104.0,
                "lwl_rl_m": 102.5,
                "pier_scour_rl_m": 97.5,
                "abut_scour_rl_m": 98.96,
                "eff_scour_below_bed_m": 4.0,
                "supports": [
                    {"name": "A1", "gl_m": 101.5, "founding_rl_m": 84.0, "cap_top_rl_m": 101.2},
                    {"name": "P1", "gl_m": 101.5, "founding_rl_m": 82.0, "cap_top_rl_m": 101.5},
                    {"name": "A2", "gl_m": 101.5, "founding_rl_m": 84.0, "cap_top_rl_m": 101.2},
                ],
            }
        },
    )
    assert gp["hfl"] == 104.0
    assert gp["msl_pier"] == 97.5
    assert gp["msl"] in (97.5, 98.96)
    assert gp["pier_bed_rl"] == 101.5

    # (b) Dry bridge: zero scour
    gp_dry = build_standard_gad_spec(
        app_P={"type": "psci", "total": 60, "spans": 2, "river": False, "scour": 4.0, "frl": 109.5},
        app_res={"hydraulics_resolved": {"is_river": False, "is_survey": False, "frl_ref_m": 109.5, "deepest_bed_rl_m": 101.5}},
    )
    assert gp_dry["scour_pier"] == 0.0
    assert gp_dry["scour_abut"] == 0.0


def test_05_hyd04_hyd20_parametric_gfc_no_double_scour_and_afflux_freeboard():
    ctx = build_parametric_gfc_context(
        {
            "P": {
                "type": "psci",
                "total": 60,
                "spans": 2,
                "lanes": 2,
                "river": True,
                "frl": 109.5,
                "H": 8.0,
                "scour": 4.0,
                "foundPier": "open",
                "foundAbut": "open",
                "pfDf": 3.5,
                "afDf": 3.0,
            },
            "res": {
                "hydraulics_resolved": {
                    "is_river": True,
                    "is_survey": False,
                    "frl_ref_m": 109.5,
                    "deepest_bed_rl_m": 101.5,
                    "hfl_rl_m": 104.0,
                    "afflux_m": 0.30,
                    "pier_scour_rl_m": 97.5,
                    "abut_scour_rl_m": 98.96,
                }
            },
        },
        skip_live_rebar_eval=True,
    )
    assert ctx.lowest_bed_rl_m == 101.5
    # HYD-20: pier_founding_rl = 101.5 - 3.5 = 98.0 (NOT 97.5 - 3.5 = 94.0 double-scour!)
    assert abs(ctx.pier_founding_rl_m - 98.0) < 0.02
    # HYD-20: abut_founding_rl = bank_gl - 3.0 (NOT lowest_bed - 3.0!)
    assert abs(ctx.abut_founding_rl_m - (ctx.bank_gl_m - 3.0)) < 0.02
    # HYD-04: freeboard includes 0.30 m afflux!
    expected_fb = round(max(0.0, ctx.soffit_rl_m - (104.0 + 0.30)), 3)
    assert abs(ctx.freeboard_m - expected_fb) < 0.01


def test_06_hyd19_hyd12_report_manual_scour_and_simple_mode_no_q420_leak():
    P_simple = {
        "type": "psci", "total": 60, "spans": 2, "lanes": 2, "river": True,
        "crossingMode": "simple", "H": 8.0, "frl": 109.5, "scour": 4.0,
        "dischargeQ": 420,  # stale hidden Survey default — MUST NOT leak in Simple mode!
        "foundPier": "pile12", "foundAbut": "pile12",
    }
    res_simple = {
        "hydraulics_resolved": {
            "is_river": True,
            "is_survey": False,
            "scour_mode": "manual",
            "frl_ref_m": 109.5,
            "deepest_bed_rl_m": 101.5,
            "hfl_rl_m": 104.0,
            "afflux_m": 0.0,
            "q_eff_m3s": None,
            "q_design_m3s": None,
            "v_mean_mps": 3.0,
            "eff_scour_below_bed_m": 4.0,
            "pier_scour_rl_m": 97.5,
            "abut_scour_rl_m": 98.96,
            "supports": [
                {"name": "A1", "abut_outside_river": True, "gl_m": 102.9},
                {"name": "P1", "abut_outside_river": False, "gl_m": 101.5},
                {"name": "A2", "abut_outside_river": True, "gl_m": 102.9},
            ],
        },
        "siteCtx": {
            "isSurvey": False,
            "hfl": 104.0,
            "effScour": 4.0,
            "pierScourRL": 97.5,
            "abutScourRL": 98.96,
            "scourModeEff": "manual",
        },
    }
    payload = {"P": P_simple, "res": res_simple}
    raw_ctx = extract_unified_gfc_context(payload, skip_live_rebar_eval=True)
    rctx = _adapt_ctx(raw_ctx)
    eng = _compute_engineering_dossier_data(payload, rctx, {"attached": False})
    hyd = eng["hydraulics"]
    assert hyd["Q_input"] == 0.0, f"Simple mode leaked stale Q=420: {hyd}"
    assert hyd["scour_mode"] == "manual"
    # Manual scour in table must match HFL - MSL (104.0 - 97.5 = 6.50 m), NOT Lacey 12.16 m!
    assert abs(hyd["scour_pier"] - 6.50) < 0.05


def test_07_hyd21_survey_intake_interpolates_hfl_crossings_and_augments_q():
    raw_in = {
        "basic": {"total": 60.0, "spans": 2, "frl": 110.0},
        "hydraulics": {"river": True, "hfl": 105.0, "lwl": 101.0, "dischargeQ": 400.0, "siltF": 1.0},
        "survey_profile": [
            {"ch": 0.0, "gl": 108.0},
            {"ch": 20.0, "gl": 100.0},
            {"ch": 40.0, "gl": 100.0},
            {"ch": 60.0, "gl": 108.0},
        ],
    }
    out = derive_site_engineering(raw_in)
    # Linear crossing: gl=108 @ ch=0 to gl=100 @ ch=20 crosses hfl=105 at ch = 0 + (3/8)*20 = 7.5 m
    # Right crossing at ch = 60 - 7.5 = 52.5 m -> interpolated wetted width = 45.0 m (old discrete gave 20.0 m!)
    assert abs((out["derived"]["wetted_width_m"] or 0.0) - 45.0) < 0.2
    # Dry outside-river abutments (gl=108 >= hfl=105) should have scour_rl_m == None!
    sls = out["derived"]["support_levels"]
    assert sls[0]["scour_rl_m"] is None
    assert sls[-1]["scour_rl_m"] is None
    assert sls[1]["scour_rl_m"] is not None
