"""Comprehensive Regression Suite for v6.91.0 (K-249, K-250, K-251, K-252):
- K-249: Stepped-Seat Transition Piers for Varying Bridge Spans (Stage-1, 2D, 3D, PC-05 Rebar, Civil NX, CAD, GAD, GFC, Pure 3D DXF)
- K-250: IRC:78-2014 Cl. 709 / IS:2911 / IRC:112 Code-Compliant Pile Spacing (3.0D = 3.6m for Ø1.2m), >=150mm Edge Overhang, 75mm Cover & 75mm Embedment
- K-251: Separate Individual Studio for Every Abutment (A1, A2) & Every Pier (P1..Pn)
- K-252: All 11 IRC:78-2014 Scour Calculation Fixes & Unified Backend/Frontend SSOT
"""
from __future__ import annotations

from pathlib import Path
import tempfile

from app.app_paths import APP_VERSION

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_01_version_and_protected_base_html() -> None:
    assert tuple(int(x) for x in APP_VERSION.split(".")[:3]) >= (6, 91, 0)
    base_html = PROJECT_ROOT / "assets" / "Design Line Smart Bridge.html"
    assert base_html.stat().st_size == 809216
    wrapper = (PROJECT_ROOT / "app" / "html_wrapper.py").read_text(encoding="utf-8")
    assert f"/static/foundation_studio_panel.js?v={APP_VERSION}" in wrapper


def test_02_k250_canonical_pile_code_geometry_and_zero_loopholes() -> None:
    from app.component_shape_settings import (
        compute_auto_pier_wall_dims,
        resolve_pile_code_geometry,
    )
    from app.parametric_gfc_context import clamped_pile_xs

    # Ø1.2 m soil: exact 3.60 m (3.0D), 150 mm overhang -> 750 mm edge, tc >= 1800 mm, 75 mm cover & embedment
    g12 = resolve_pile_code_geometry(1200.0, soil="medium", overhang_mm=150.0, spacing_factor=3.0, n_long=2, n_trans=4)
    assert abs(g12["s_code_mm"] - 3600.0) < 1e-6
    assert abs(g12["edge_mm"] - 750.0) < 1e-6
    assert abs(g12["cap_w_min_mm"] - 5100.0) < 1e-6
    assert abs(g12["cap_l_min_mm"] - 12300.0) < 1e-6
    assert g12["tc_min_mm"] >= 1800.0
    assert g12["cov_pile_mm"] == 75.0 and g12["cov_cap_mm"] == 75.0 and g12["embed_mm"] == 75.0

    # Ø1.0 m soil: 3.00 m (3.0D), >= 150 mm overhang -> 650 mm edge (NOT 625 mm!)
    g10 = resolve_pile_code_geometry(1000.0, soil="medium", overhang_mm=150.0, spacing_factor=3.0, n_long=2, n_trans=3)
    assert abs(g10["s_code_mm"] - 3000.0) < 1e-6
    assert abs(g10["edge_mm"] - 650.0) < 1e-6
    assert g10["edge_mm"] - 500.0 >= 150.0

    # Ø1.2 m with 300 mm extra cover -> 900 mm edge
    g12_300 = resolve_pile_code_geometry(1200.0, soil="medium", overhang_mm=300.0, spacing_factor=3.0)
    assert abs(g12_300["edge_mm"] - 900.0) < 1e-6

    # Rock allows 2.5D = 3000 mm, soil clamps 2.5D back up to 3.0D = 3600 mm
    g12_rock = resolve_pile_code_geometry(1200.0, soil="rock", spacing_factor=2.5)
    assert abs(g12_rock["s_code_mm"] - 3000.0) < 1e-6
    g12_clay = resolve_pile_code_geometry(1200.0, soil="soft", spacing_factor=2.5)
    assert abs(g12_clay["s_code_mm"] - 3600.0) < 1e-6

    # ASTRA 5100 mm cap preserves exact 3600 mm pitch (NOT squashed to 3500 mm!)
    xs = clamped_pile_xs(0.0, 5100.0, 1200.0, 2, 3600.0)
    assert abs((xs[1] - xs[0]) - 3600.0) < 1e-6

    # compute_auto_pier_wall_dims rejects 2.2D and 0.5D loopholes and never compresses wall pier below 3.0D on soil
    wall_dims = compute_auto_pier_wall_dims(
        deck_w_mm=12000.0, n_girders=4, g_sp_mm=2800.0, pier_type="wall",
        pier_pile_dia_mm=1200.0, pile_sp_in_mm=2640.0, pile_edge_in_mm=600.0,
        pier_pile_n_long_in=2, pier_pile_n_trans_in=4,
    )
    assert wall_dims["pile_sp_mm"] >= 3600.0
    assert wall_dims["pile_sp_trans_mm"] >= 3600.0
    assert wall_dims["pile_edge_mm"] >= 750.0
    assert wall_dims["pier_pc_l_mm"] == 5100 and wall_dims["pier_pc_w_mm"] == 12300


def test_03_k249_stepped_pier_seat_and_pc05_rebar_ast() -> None:
    from app.component_shape_settings import resolve_pier_seat_geometry
    from app.rebar_builtin_catalog import get_all_builtin_templates, get_builtin_by_id
    from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
    from app.segment_ast_checker import evaluate_studio_segment_ast

    # Resolve stepped pier cap (18m T-Beam D=1.45m vs 35m PSC I-Girder D=2.40m -> delta=0.95m > 0.40m)
    seat = resolve_pier_seat_geometry(
        z_soffit_left_m=108.05, z_soffit_right_m=107.10,
        brg_h_left_m=0.15, brg_h_right_m=0.15, ped_h_min_m=0.30,
        cap_h_low_m=1.50, seat_mode="auto", step_threshold_mm=400.0,
    )
    assert seat["is_transition_pier"] is True
    assert seat["is_stepped_cap"] is True
    assert seat["step_side"] == "left"
    assert abs(seat["cap_step_m"] - 0.95) < 1e-3
    assert abs(seat["ped_h_left_m"] - 0.30) < 1e-3
    assert abs(seat["ped_h_right_m"] - 0.30) < 1e-3

    # PC-05 exists (56 templates total), evaluates cleanly with 0 air-protrusions, passes IRC:112 Ast check
    all_tpls = get_all_builtin_templates()
    assert len(all_tpls) >= 56
    pc05 = get_builtin_by_id("PC-05")
    assert pc05 is not None
    studio = pc05["studioState"]
    p = dict(pc05["defaultParams"])
    cov = float(studio.get("cover", 50.0))
    sgs = compile_layers_to_spray_groups("pier_cap", p, cov, studio["layers"])
    ev = evaluate_spray_groups_3d("pier_cap", p, cov, sgs)
    assert ev["total_steel_kg"] > 2000.0 and ev["irc112_pass"] is True
    # Verify no bar sticks into open air above lowered bench (y < -60 when stepSide == "right")
    cap_d = float(p["capD"])
    for grp in ev.get("groups_eval", []):
        if grp.get("role") == "ped_cage":
            continue
        for poly in grp.get("vis_polylines_mm", []):
            for pt in poly:
                if pt[1] < -60.0:
                    assert pt[2] <= cap_d + 5.0, f"Bar {grp.get('mark')} protruded into air above low bench: {pt}"
    ast = evaluate_studio_segment_ast({
        "studioComp": "pier_cap",
        "params": p,
        "layers": studio["layers"],
        "cover": cov,
        "concreteGrade": "M35",
        "steelGrade": "Fe500D",
    })
    assert ast.get("ok") is True or ast.get("overall_ok") is True


def test_04_k249_k250_cad_gad_gfc_and_pure_3d_dxf() -> None:
    from app.components.pile_pier_parametric import build_pile_pier_3d_rebar_cage, build_pile_pier_spec
    from app.components.pile_abutment_parametric import build_pile_abutment_spec
    from app.components.universal_standard_gad_parametric import build_standard_gad_spec
    from app.parametric_gfc_context import extract_unified_gfc_context
    from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf

    # 1. Pile pier & abutment specs enforce 75 mm pile cover, 3.0D=3600mm, 750mm edge, tc>=1800mm
    p_pay = {"P": {"type": "psci", "spans": 3, "total": 71.0, "W": 12.0, "soil": "medium", "foundPier": "pile12", "foundAbut": "pile10"}}
    g3 = {
        "spans": [
            {"i": 0, "type": "tbeam", "L_c2c_m": 18.0, "D_total_m": 1.45, "ds_m": 0.22},
            {"i": 1, "type": "psci", "L_c2c_m": 35.0, "D_total_m": 2.40, "ds_m": 0.22},
            {"i": 2, "type": "tbeam", "L_c2c_m": 18.0, "D_total_m": 1.45, "ds_m": 0.22},
        ],
        "piers": [
            {"name": "P1", "z_soffit_left_m": 108.05, "z_soffit_right_m": 107.10, "cap_step_m": 0.95, "step_side": "left", "is_stepped_cap": True, "ped_h_left_m": 0.30, "ped_h_right_m": 0.30, "z_cap_top_left_m": 107.60, "z_cap_top_right_m": 106.65},
            {"name": "P2", "z_soffit_left_m": 107.10, "z_soffit_right_m": 108.05, "cap_step_m": 0.95, "step_side": "right", "is_stepped_cap": True, "ped_h_left_m": 0.30, "ped_h_right_m": 0.30, "z_cap_top_left_m": 106.65, "z_cap_top_right_m": 107.60},
        ],
    }
    sp_pier = build_pile_pier_spec(p_pay["P"], {"geometry_3d": g3}, {})
    assert sp_pier["cov_pile"] == 75.0
    assert sp_pier["S_pile_long"] >= 3600.0
    assert sp_pier["e_pile"] >= 750.0
    assert sp_pier["D_pcap"] >= 1800.0
    assert sp_pier["is_stepped_cap"] is True and abs(sp_pier["cap_step_mm"] - 950.0) < 1.0
    cage = build_pile_pier_3d_rebar_cage(sp_pier)
    assert cage["protrusions"] == 0

    sp_abut = build_pile_abutment_spec(p_pay["P"], {"geometry_3d": g3}, {})
    assert sp_abut["cov_pile"] == 75.0
    assert sp_abut["S_pile_long"] >= 3000.0
    assert sp_abut["e_pile"] >= 650.0

    # 2. Standard GAD & GFC context detect stepped transition piers
    gad = build_standard_gad_spec(app_P=p_pay["P"], app_res={}, geometry_3d=g3)
    assert gad["has_stepped_pier"] is True
    assert gad["abut_pile_edge_mm"] >= 650.0

    ctx = extract_unified_gfc_context({"P": p_pay["P"], "res": {}, "geometry_3d": g3})
    assert ctx.has_stepped_pier_cap is True

    # 3. Pure 3D DXF exports cleanly with stepped cap & zero pile protrusion
    with tempfile.TemporaryDirectory() as td:
        res_dxf = export_pure_3d_bridge_dxf({"P": p_pay["P"], "res": {}, "geometry_3d": g3}, Path(td))
        dxf_files = list(Path(td).glob("*.dxf"))
        assert dxf_files and dxf_files[0].stat().st_size > 20000
        assert res_dxf.get("ok") is True


def test_05_k252_irc78_scour_unification_rock_and_civil_nx_parity() -> None:
    from app.bridge_schema import Stage1Payload
    from app.civil_nx_builders.common import evaluate_well_foundation, parse_stage1_to_spec
    from app.components.universal_standard_gad_parametric import build_standard_gad_spec
    from app.survey_intake import irc78_lacey_scour, irc78_manual_scour, irc78_q_aug_factor

    # 1. IRC:78 Cl. 703.1.1 Catchment Area + Q-proxy unification
    assert abs(irc78_q_aug_factor(420.0, None) - 1.30) < 1e-6
    assert abs(irc78_q_aug_factor(3500.0, None) - 1.193) < 1e-3
    assert abs(irc78_q_aug_factor(1000.0, 1200.0) - 1.30) < 1e-6
    assert abs(irc78_q_aug_factor(1000.0, 25000.0) - 1.15) < 1e-6

    # 2. Simple Mode HFL-datum abutment scour (99.873 m, NOT 98.96 m!)
    ms = irc78_manual_scour(4.0, 101.5, 104.0, n_spans=2, abut_type="wall")
    assert abs(ms["pier_msl_m"] - 97.500) < 1e-3
    assert abs(ms["abut_msl_m"] - 99.873) < 0.01

    # 3. Lacey L_eff caps at 4.8 * sqrt(Q_f) and deducts pier obstruction
    ls = irc78_lacey_scour(q_hfl=420.0, w_hfl_m=49.67, l_bridge_m=60.0, pier_obs_width_m=1.50, silt_f=1.10, hfl_rl_m=105.20, deepest_bed_rl_m=99.80, n_spans=2, abut_type="wall")
    assert abs(ls["l_eff_m"] - 48.17) < 0.05
    assert abs(ls["pier_msl_m"] - 92.10) < 0.10

    # 4. Clay shallow open footing must NOT stamp ROCK/NON-SCOUR
    gad_clay = build_standard_gad_spec(
        app_P={"type": "psci", "spans": 2, "total": 60.0, "W": 10.5, "river": True, "scour": 4.0, "soil": "soft", "foundAbut": "open", "afDf": 2.5},
        app_res={},
    )
    assert gad_clay.get("scour_rock_note") is False

    # 5. Civil NX common.py: nx/ny swap fixed + zero 4.0 m fake embedment floor + HFL well grip
    spec_scour = parse_stage1_to_spec(Stage1Payload(
        project_name="K252_ScouredOut",
        P={"type": "psci", "spans": 2, "total": 60.0, "W": 10.5, "river": True, "scour": 12.0, "soil": "medium", "foundPier": "pile12", "pfLen": 5.0, "pfT": 1.5},
        res={"pier": {"fnd": {"kind": "pile", "nx": 4, "ny": 2, "Dp": 1.2, "tc": 1.8}}},
    ))
    assert spec_scour.pier_pile_n_long == 2 and spec_scour.pier_pile_n_trans == 4
    assert spec_scour.pier_pile_cap_kn == 0.0

    _, w_detail = evaluate_well_foundation(
        side="Pier", n_wells=1, D_well_m=6.0, t_stein_m=0.8, Df_m=16.0,
        grip_below_msl_m=4.5, scour_m=8.0, scour_below_hfl_m=12.0,
        P_sls_per_well_kN=12000.0, M_sls_per_well_kNm=4000.0, M_seis_per_well_kNm=5200.0,
        soil_key="medium", sbc_kpa=250.0, is_river=True, fck_s=35.0,
    )
    assert abs(float(w_detail["grip_req_m"]) - 4.0) < 0.05  # (HFL - MSL)/3 = 12/3 = 4.0 m


def test_06_k251_per_support_studios_and_scour_trace_markers() -> None:
    fs_js = (PROJECT_ROOT / "frontend" / "foundation_studio_panel.js").read_text(encoding="utf-8")
    st_js = (PROJECT_ROOT / "frontend" / "stage1_upgrade.js").read_text(encoding="utf-8")
    assert "dl-fs-sup-tabs" in fs_js
    assert "dl-fs-scour-card" in fs_js
    assert "renderSingleAbutmentStudio" in fs_js
    assert "renderSinglePierStudio" in fs_js
    assert "abutOverrides" in st_js and "pierOverrides" in st_js
    assert "DL_SET_SUPPORT_OVERRIDE" in st_js
    assert "scour_trace" in st_js
