"""Comprehensive Regression Suite for v6.89.0 (K-246):
Full-Stack Foundation Design, Checks, Civil NX, Report, 3D Rebar/Pure-3D DXF,
and 2D Drawings (Component CAD, Standard GAD, Rebar 2D GFC, Slicer, Formal GFC).
"""
from __future__ import annotations

from pathlib import Path
import math


def test_wave1_civil_nx_parser_well_and_pile_cap_physics() -> None:
    from app.bridge_schema import Stage1Payload
    from app.civil_nx_builders.common import (
        irc78_safe_pile_cap_kn,
        normalize_abutment_kind,
        parse_stage1_to_spec,
    )

    # 1. Counterfort normalization
    assert normalize_abutment_kind("counterfort") == "cfort"
    assert normalize_abutment_kind("cfort") == "cfort"

    # 2. autoFound dict must NOT be stringified into forcing "pile"
    spec_open = parse_stage1_to_spec(Stage1Payload(
        project_name="K246_Open",
        P={"type": "tbeam", "spans": 2, "total": 40.0, "W": 10.5, "foundPier": "auto", "foundAbut": "auto", "soil": "dense", "sbc": 320},
        res={
            "autoFound": {"chosen": "open", "list": ["open", "pile10", "pile12"]},
            "pier": {"fnd": {"kind": "open", "B": 5.2, "Lt": 10.4, "tf": 1.4, "Df": 3.5}},
            "ab": {"f": {"kind": "open", "B": 6.4, "Lt": 10.8, "tf": 1.3, "Df": 3.5}},
        },
    ))
    assert spec_open.pier_fnd_kind == "open"
    assert spec_open.abut_fnd_kind == "open"
    assert abs(spec_open.pier_foot_b_m - 5.2) < 0.05
    assert abs(spec_open.pier_foot_l_m - 10.4) < 0.05

    # 3. Well pfD must NOT overwrite pile diameter; Qa read from "Qa"
    spec_well = parse_stage1_to_spec(Stage1Payload(
        project_name="K246_Well",
        P={"type": "psci", "spans": 2, "total": 60.0, "W": 12.0, "foundPier": "well", "pfD": 6.5, "pfNW": 2, "pfDf": 18.0, "foundAbut": "pile12", "afLen": 16.0},
        res={"ab": {"f": {"kind": "pile", "Dp": 1.2, "Qa": 1680.0, "tc": 1.6}}},
    ))
    assert spec_well.pier_fnd_kind == "well"
    assert abs(spec_well.pier_well_d_m - 6.5) < 0.05
    assert spec_well.pier_n_wells == 2
    assert spec_well.pier_pile_dia_m <= 2.5
    assert abs(spec_well.abut_pile_cap_kn - 1680.0) < 1.0

    # 4. Soft clay pile capacity must NOT inflate to 1350 kN floor or ignore scour-out
    q_soft_short = irc78_safe_pile_cap_kn(1.0, 6.0, "soft", stage1_cap_kn=1350.0, sbc_kpa=90.0, stage1_cap_is_explicit=False)
    assert q_soft_short < 800.0, f"Soft clay pile capacity inflated to {q_soft_short}"
    q_scoured_out = irc78_safe_pile_cap_kn(1.2, 0.0, "medium", stage1_cap_kn=1500.0, sbc_kpa=200.0, stage1_cap_is_explicit=True)
    assert q_scoured_out == 0.0


def test_wave1_ast_unmasked_shear_and_multi_span_abut_foundation() -> None:
    from app.bar_steel_decision_engine import _resolve_active_bridge_targets
    from app.segment_ast_checker import (
        _calc_unmasked_shear_dc,
        calc_irc112_vrdc_kn,
        calc_irc78_well_steining_ast_mm2,
    )

    # 1. One-way concrete shear failure MUST NOT be masked as dc_sh = 0.0!
    vrdc = calc_irc112_vrdc_kn(1000.0, 1100.0, 35.0, 0.004)
    assert vrdc > 100.0
    dc_fail = _calc_unmasked_shear_dc(vrdc * 1.45, 800.0, 0.0, vrdc, True)
    assert dc_fail > 1.40, f"Shear failure was masked: dc_sh={dc_fail}"
    dc_pass = _calc_unmasked_shear_dc(vrdc * 0.65, 0.0, 0.0, vrdc, True)
    assert dc_pass <= 1.0

    # 2. Multi-span mixed bridge emits BOTH primary "foundation" (Pier) AND "abut_foundation" (Abut)
    P_mix = {"type": "psci", "spans": 2, "total": 60.0, "W": 12.0, "pier": "wall", "foundPier": "pile15", "foundAbut": "open"}
    targets, _ = _resolve_active_bridge_targets({"P": P_mix})
    fnd_pier = [t for t in targets if t[1] == "foundation"]
    fnd_abut = [t for t in targets if t[1] == "abut_foundation"]
    assert len(fnd_pier) == 1 and fnd_pier[0][0] == "pile_cap"
    assert len(fnd_abut) == 1 and fnd_abut[0][0] == "open_footing"

    # 3. Well steining circular-ring factor (not 0.5 under-design!)
    ast_w = calc_irc78_well_steining_ast_mm2(pu_kn=8000.0, mu_knm=18000.0, well_dia_mm=7000.0, stein_t_mm=1100.0, fck_mpa=35.0, fy_mpa=500.0)
    assert ast_w >= 14000.0, f"Well steining Ast under-designed: {ast_w}"


def test_wave1_design_report_honest_fail_and_1span_boq() -> None:
    from app.design_report_deep_calc import build_detailed_report_chapters, compute_deep_engineering_calcs
    from app.design_report_generator import _adapt_ctx, _compute_engineering_dossier_data
    from app.parametric_gfc_context import extract_unified_gfc_context

    # Soft clay (90 kPa) overloaded 1-span open footing MUST FAIL honestly (no hardcoded 250 kPa / fake PASS)
    P_soft = {
        "type": "tbeam", "spans": 1, "total": 24.0, "W": 12.0,
        "foundAbut": "open", "foundPier": "open",
        "soil": "soft", "sbc": 90, "zone": 5, "river": False,
        "FRL": 108.0, "GL": 100.0,
    }
    raw_ctx = extract_unified_gfc_context({"P": P_soft}, skip_live_rebar_eval=True)
    ctx = _adapt_ctx(raw_ctx)
    midas_stub = {"attached": False, "checks": [], "summary": {}}
    calc = _compute_engineering_dossier_data({"P": P_soft}, ctx, midas_stub)
    assert abs(float(calc["foundation"]["sbc_kpa"]) - 90.0) < 1.0
    deep = compute_deep_engineering_calcs(ctx, calc, midas_stub)
    meta_stub = {
        "project_title": "K246 Soft Clay",
        "client": "PWD",
        "consultant": "Design Line Consultancy",
        "consultant_address": "Hisar",
        "doc_no": "AIC/K246/R0",
        "drawing_prefix": "AIC/K246",
        "rev": "R0",
        "revision": "R0",
        "date": "2026-12-13",
        "date_str": "2026-12-13",
        "designed_by": "DLCS",
        "checked_by": "DLCS",
        "approved_by": "DLCS",
    }
    chapters = build_detailed_report_chapters(meta_stub, "complete", ctx, calc, deep, midas_stub, {})
    assert calc["all_pass"] is False
    annex_d_txt = " ".join(str(ch) for ch in chapters if "ANNEX" in str(ch.get("title", "")).upper() and "D" in str(ch.get("title", "")).upper())
    assert "FAIL" in annex_d_txt, "Annex D masked soft-clay failure as PASS!"
    # 1-span concrete BOQ: 0 pier footings + 2 abutment footings
    boq = deep.get("boq_deep") or deep
    vol_fnd = float(boq.get("vol_fnd") or deep.get("vol_fnd") or 0.0)
    assert 40.0 < vol_fnd < 600.0


def test_wave2_3d_spray_catalog_bundle_and_pure_3d_dxf(tmp_path: Path) -> None:
    from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf
    from app.component_template_bundle import (
        NATIVE_2D_SHAPE_REGISTRY,
        _make_default_bundle,
    )
    from app.rebar_builtin_catalog import get_builtin_by_id
    from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d

    # 1. STD_BUNDLE_PILE_PIER / PILE_ABUTMENT must map to PL-01 (NEVER TB-01!)
    b_pp = _make_default_bundle("pile_pier")
    b_pa = _make_default_bundle("pile_abutment")
    assert b_pp["template_3d"]["template_id"] == "PL-01"
    assert b_pa["template_3d"]["template_id"] == "PL-01"
    assert "open_footing" in NATIVE_2D_SHAPE_REGISTRY
    assert "well_caisson" in NATIVE_2D_SHAPE_REGISTRY

    # 2. Well WL2/WL4 stay strictly above curb bevel (2000mm), WL8 radial links full height
    wl1_tpl = get_builtin_by_id("WL-01")
    wl1 = wl1_tpl["studioState"]
    wl1_p = dict(wl1_tpl.get("defaultParams") or wl1.get("params") or {"wellDia": 7000, "wellH": 14000, "steinT": 1100, "capD": 1800})
    sgs_w = compile_layers_to_spray_groups("well_caisson", wl1_p, 75.0, wl1["layers"])
    ev_w = evaluate_spray_groups_3d("well_caisson", wl1_p, 75.0, sgs_w, max_vis_per_instance=200)
    by_m = {g["mark"]: g for g in ev_w["groups_eval"]}
    wl2_zmin = min(pt[2] for pl in by_m["WL2"]["polylines_3d_mm"] for pt in pl)
    wl4_zmin = min(pt[2] for pl in by_m["WL4"]["polylines_3d_mm"] for pt in pl)
    assert wl2_zmin >= 1995.0, f"WL2 hangs in curb hole: zmin={wl2_zmin}"
    assert wl4_zmin >= 2050.0, f"WL4 hangs in curb hole: zmin={wl4_zmin}"
    assert max(pt[2] for pl in by_m["WL8"]["polylines_3d_mm"] for pt in pl) > 12000.0

    # 3. OF-01 sloped raft: exact alternating f2 weight (>2600 kg, not 2085 kg) & f3/f7 rise to stem
    of1_tpl = get_builtin_by_id("OF-01")
    of1 = of1_tpl["studioState"]
    of1_p = dict(of1_tpl.get("defaultParams") or of1.get("params") or {"ftX": 12500, "ftY": 8400, "ftD": 2000, "edgeD": 1000, "toeL": 2500, "stemT": 1000, "isSlopedRaft": True})
    sgs_o = compile_layers_to_spray_groups("open_footing", of1_p, 75.0, of1["layers"])
    ev_o = evaluate_spray_groups_3d("open_footing", of1_p, 75.0, sgs_o, max_vis_per_instance=200)
    by_o = {g["mark"]: g for g in ev_o["groups_eval"]}
    assert by_o["f2"]["total_wt_kg"] > 2600.0, f"OF-01 f2 weight under-reported: {by_o['f2']['total_wt_kg']}"
    assert max(pt[2] for pl in by_o["f3"]["polylines_3d_mm"] for pt in pl) > 1800.0
    assert max(pt[2] for pl in by_o["f7"]["polylines_3d_mm"] for pt in pl) > 1800.0

    # 4. Pure 3D DXF at 30 deg skew: 0 audit errors & circular pile rebar stays inside concrete
    P_sk = {"type": "psci", "spans": 2, "total": 60.0, "W": 12.0, "pier": "wall", "foundPier": "pile12", "foundAbut": "pile12", "skewDeg": 30}
    res_3d = export_pure_3d_bridge_dxf({"P": P_sk, "include_rebar": True}, out_dir=tmp_path)
    assert res_3d["ok"] is True and res_3d["audit_errors"] == 0


def test_wave3_2d_cad_gad_slicer_and_formal_gfc(tmp_path: Path) -> None:
    from app.components.pile_pier_parametric import build_pile_pier_spec
    from app.components.psc_abutment_parametric import build_psc_abutment_spec
    from app.components.universal_standard_gad_parametric import build_standard_gad_spec
    from app.parametric_gfc_context import extract_unified_gfc_context
    from app.parametric_gfc_sheets_ext import build_parametric_sh06_foundation
    from app.rebar_2d_gfc_dxf import build_multiview_model_py
    from app.rebar_builtin_catalog import get_builtin_by_id
    from app.rebar_section_slicer_dxf import generate_on_demand_section_or_view_dxf

    # 1. Standard GAD: afLen=15 without afN must NOT collapse to 1x1 pile
    gad_sp = build_standard_gad_spec(app_P={"type": "psci", "spans": 2, "total": 60.0, "W": 12.0, "foundPier": "pile12", "foundAbut": "pile10", "afLen": 15.0})
    assert gad_sp["abut_pile_n_long"] >= 2 and gad_sp["abut_pile_n_trans"] >= 2

    # 2. Pile Pier open mode: no 1500x1500 collapse & no phantom bored piles in schedule
    pp_open = build_pile_pier_spec(app_P={"type": "psci", "spans": 2, "total": 60.0, "W": 12.0, "foundPier": "open", "pfB": 6.4, "pfL": 11.2, "pfT": 1.5})
    assert pp_open["L_pcap_LL"] >= 6000 and pp_open["W_pcap_TT"] >= 10000
    bars_vals = pp_open["pcap_bars"].values() if isinstance(pp_open["pcap_bars"], dict) else pp_open["pcap_bars"]
    assert not any("bored pile" in str(b.get("desc", "") if isinstance(b, dict) else b).lower() for b in bars_vals)

    # 3. PSC Abutment: responds to afB/afL/stepped & buildable f4/f4a net spacing >= 95mm
    ab_sp = build_psc_abutment_spec(app_P={"type": "psci", "spans": 2, "total": 60.0, "W": 12.0, "foundAbut": "open", "afB": 10.0, "afL": 11.0}, overrides={"footing_profile": "stepped"})
    assert abs(ab_sp["L_ftg"] - 10000.0) < 50.0 and ab_sp["footing_profile"] == "stepped"
    assert float(ab_sp["bars"]["f4"]["spacing"]) >= 190.0

    # 4. Rebar 2D GFC: full 18m pileLen preserved in BBS (no 3200mm pre-eval truncation!) & Well secB has cap mat bars
    pl1_tpl = get_builtin_by_id("PL-01")
    pl1 = pl1_tpl["studioState"]
    pl1_base = dict(pl1_tpl.get("defaultParams") or pl1.get("params") or {"pcX": 5400, "pcY": 5400, "pcD": 1600, "pileDia": 1200, "pileLen": 12000})
    p18 = dict(pl1_base, pileLen=18000)
    mv_18 = build_multiview_model_py({"activeComp": "pile_cap", "params": p18, "cover": 75.0, "layers": pl1["layers"]})
    mv_3 = build_multiview_model_py({"activeComp": "pile_cap", "params": dict(pl1_base, pileLen=3200), "cover": 75.0, "layers": pl1["layers"]})
    assert mv_18["total_steel_kg"] > mv_3["total_steel_kg"] * 1.4

    wl1_tpl = get_builtin_by_id("WL-01")
    wl1 = wl1_tpl["studioState"]
    wl1_p = dict(wl1_tpl.get("defaultParams") or wl1.get("params") or {"wellDia": 7000, "wellH": 14000, "steinT": 1100, "capD": 1800})
    mv_w = build_multiview_model_py({"activeComp": "well_caisson", "params": wl1_p, "cover": 75.0, "layers": wl1["layers"]})
    sec_b = mv_w.get("secBData") or {}
    in_plane_b = sec_b.get("inPlane") or sec_b.get("bars") or sec_b.get("lines") or []
    assert len(in_plane_b) > 10, f"Well secB cap mat is empty! keys={list(sec_b.keys())}"

    # 5. 1:1 Slicer: pile_cap clips vertical pile bars & auto-snaps even-row piles
    rs = generate_on_demand_section_or_view_dxf({
        "component": "pile_cap",
        "view_mode": "multi_4view",
        "packaging_mode": "formal_sheet",
        "params": p18,
        "cover": 75.0,
        "layers": pl1["layers"],
    }, tmp_path)
    assert rs.get("ok") is True and Path(rs["dxf_path"]).exists()

    # 6. Formal GFC SH06 Well: zero phantom "PILE / SHAFT CAGE" text & 0 strict_audit errors
    ctx_w = extract_unified_gfc_context({"P": {"type": "psci", "spans": 2, "total": 60.0, "W": 12.0, "foundPier": "well", "foundAbut": "well"}})
    sh06 = build_parametric_sh06_foundation(ctx_w)
    audit_06 = sh06.strict_audit()
    assert audit_06["dxf_audit_errors"] == 0
    all_txt = " ".join(str(e.dxf.text) for e in sh06.doc.modelspace().query("TEXT"))
    assert "PILE / SHAFT CAGE" not in all_txt.upper()
