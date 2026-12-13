"""v6.88.0 (K-245) Regression Suite: Post-MIDAS Apply Sync, Cloud Thread Scope,
SL-06 X-Axis Slicing, Pier Cap Tapered z_split, Concrete Dimension Propagation,
Auto-Correct Steel Fixes, and Transparent Diagnostic UI."""
from __future__ import annotations

import shutil
import threading
from pathlib import Path

import pytest

from app.app_paths import APP_VERSION, KB_DATA_DIR
from app.cloud_user_context import reset_cloud_user_scope, set_cloud_user_scope

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def isolated_cloud_scope():
    uid = "_pytest_k245_scope"
    tok = set_cloud_user_scope(uid)
    user_dir = KB_DATA_DIR / "user_stores" / uid
    if user_dir.exists():
        shutil.rmtree(user_dir, ignore_errors=True)
    try:
        yield uid
    finally:
        reset_cloud_user_scope(tok)
        shutil.rmtree(user_dir, ignore_errors=True)


def test_version_and_protected_base_html():
    assert tuple(int(x) for x in APP_VERSION.split(".")[:3]) >= (6, 88, 0)
    base_html = PROJECT_ROOT / "assets" / "Design Line Smart Bridge.html"
    assert base_html.stat().st_size == 809216


def test_bug1_server_workers_propagate_cloud_user_scope():
    src = (PROJECT_ROOT / "app" / "server.py").read_text(encoding="utf-8")
    assert "worker_scope = get_cloud_user_scope()" in src
    assert "fob_worker_scope = get_cloud_user_scope()" in src
    assert src.count("set_cloud_user_scope(worker_scope)") >= 1
    assert src.count("set_cloud_user_scope(fob_worker_scope)") >= 1


def test_bug1_scoped_rebar_visible_when_worker_binds_scope(isolated_cloud_scope):
    from app.bar_steel_decision_engine import apply_bar_decisions
    from app.rebar_builtin_catalog import get_builtin_by_id
    from app.segment_ast_checker import _resolve_active_spray_groups_for_component

    # Save an upgraded SL-06 deck_slab bar under isolated_cloud_scope
    sl06 = get_builtin_by_id("SL-06")
    assert sl06 is not None
    layers = sl06["studioState"]["layers"]
    d1 = next(ly for ly in layers if str(ly.get("mark") or "").lower() == "d1")
    apply_bar_decisions({"decisions": [{
        "component": "solid_slab",
        "bridge_component": "deck_slab",
        "template_id": "SL-06",
        "layer_id": d1.get("id") or "d1",
        "mark": "d1",
        "params_used": {"slL": 2600, "slW": 10500, "slD": 220},
        "proposed_action": {"new_dia": 16, "new_spacing": 100},
    }]})

    seen_in_worker: dict[str, str] = {}

    def _simulated_worker():
        tok = set_cloud_user_scope(isolated_cloud_scope)
        try:
            _, _, _, lbl = _resolve_active_spray_groups_for_component(
                "solid_slab", "deck_slab", {"slL": 2600, "slW": 10500, "slD": 220}, preferred_template_id="SL-06"
            )
            seen_in_worker["label"] = lbl
        finally:
            reset_cloud_user_scope(tok)

    th = threading.Thread(target=_simulated_worker)
    th.start()
    th.join(timeout=10)
    assert "CUST-BARDEC-" in seen_in_worker.get("label", "") or "Bar-Decision" in seen_in_worker.get("label", "")


def test_bug2_sl06_deck_slab_slices_x_axis_and_tracks_d1_d3_upgrades(isolated_cloud_scope):
    from app.rebar_builtin_catalog import get_builtin_by_id
    from app.rebar_spray_engine import compile_layers_to_spray_groups
    from app.segment_ast_checker import slice_spray_groups_ast_at_station

    sl06 = get_builtin_by_id("SL-06")
    assert sl06 is not None
    prms = {"slL": 2600, "slW": 10500, "slD": 220}
    layers_base = [dict(ly) for ly in sl06["studioState"]["layers"]]
    sgs_base = compile_layers_to_spray_groups("solid_slab", prms, 40.0, layers_base, "uniform_straight", 0.20, "uniform")
    sl_base = slice_spray_groups_ast_at_station("solid_slab", prms, 40.0, sgs_base, 0.5)
    assert sl_base["axis"] == "x"
    assert "d1" in sl_base["marks_present"]
    assert "d3" in sl_base["marks_present"]
    assert sl_base["ast_prov_top_mm2"] >= 1050.0
    assert sl_base["ast_prov_bot_mm2"] >= 1050.0

    # Upgrade d1 & d3 from 12Ø@100 -> 16Ø@100 and confirm Ast_prov jumps dramatically!
    layers_up = []
    for ly in layers_base:
        ly2 = dict(ly)
        if str(ly2.get("mark") or "").lower() in ("d1", "d3"):
            ly2["dia"] = 16
            ly2["qty"] = 100
        layers_up.append(ly2)
    sgs_up = compile_layers_to_spray_groups("solid_slab", prms, 40.0, layers_up, "uniform_straight", 0.20, "uniform")
    sl_up = slice_spray_groups_ast_at_station("solid_slab", prms, 40.0, sgs_up, 0.5)
    assert sl_up["ast_prov_top_mm2"] > sl_base["ast_prov_top_mm2"] * 1.65
    assert sl_up["ast_prov_bot_mm2"] > sl_base["ast_prov_bot_mm2"] * 1.65

    # Ensure SL-01 (Solid Slab Bridge) STILL slices longitudinally along Y!
    sl01 = get_builtin_by_id("SL-01")
    assert sl01 is not None
    prms_sl = {"slL": 10000, "slW": 8500, "slD": 750}
    sgs_sl01 = compile_layers_to_spray_groups("solid_slab", prms_sl, 40.0, sl01["studioState"]["layers"], "uniform_straight", 0.20, "uniform")
    sl_sl01 = slice_spray_groups_ast_at_station("solid_slab", prms_sl, 40.0, sgs_sl01, 0.5)
    assert sl_sl01["axis"] == "y"
    assert sl_sl01["ast_prov_bot_mm2"] > 1000.0


def test_bug3_concrete_apply_dimensions_propagate_to_midas_spec():
    from app.civil_nx_builders.common import parse_stage1_to_spec
    from app.bridge_schema import Stage1Payload

    payload = Stage1Payload(
        project_name="K245 Concrete Sync Test",
        P={
            "type": "psci",
            "spans": 2,
            "total": 60,
            "W": 10.5,
            "bw": 0.55,
            "ds": 0.28,
            "pierD": 1.80,
            "abT": 1.40,
            "pfD": 1.50,
            "pfN": 8,
            "afT": 1.80,
            "afD": 1.40,
            "afN": 8,
            "foundPier": "pile15",
            "foundAbut": "pile15",
        },
        res={
            "type": "psci",
            "S": {"bw": 0.30, "ds": 0.22, "D": 2.00, "nG": 4},
            "pier": {"D": 1.20, "fnd": {"type": "pile", "Dp": 1.00, "n": 4, "tc": 1.50, "cap": 1350.0}},
            "ab": {"ts": 0.95, "f": {"type": "pile", "Dp": 1.00, "n": 6, "tc": 1.20, "cap": 1300.0}},
        },
        geometry_3d={
            "piers": [{"pier_type": "multi", "col_dia_m": 1.20, "foundation": {"kind": "pile", "Dp": 1.00, "n_long": 2, "n_trans": 2, "cap_thk_m": 1.50}}],
            "abutments": [{"stem_thk_m": 0.95, "foundation": {"kind": "pile", "Dp": 1.00, "n_long": 2, "n_trans": 3, "cap_thk_m": 1.20}}],
        },
    )
    spec = parse_stage1_to_spec(payload)
    assert abs(spec.bw_m - 0.55) < 1e-6
    assert abs(spec.ds_m - 0.28) < 1e-6
    assert abs(spec.pier_col_dia_m - 1.80) < 1e-6
    assert abs(spec.abut_stem_t_m - 1.40) < 1e-6
    assert abs(spec.pier_pile_dia_m - 1.50) < 1e-6
    assert spec.pier_pile_n_long * spec.pier_pile_n_trans == 8
    assert abs(spec.abut_cap_thk_m - 1.80) < 1e-6
    assert abs(spec.abut_pile_dia_m - 1.40) < 1e-6
    assert spec.abut_pile_n_long * spec.abut_pile_n_trans == 8
    assert spec.pier_pile_cap_kn > 2000.0


def test_bug4_pier_cap_tapered_tips_never_report_zero_bottom_steel():
    from app.segment_ast_checker import _resolve_active_spray_groups_for_component, evaluate_spray_groups_3d, slice_spray_groups_ast_at_station

    prms, cov, sgroups, _ = _resolve_active_spray_groups_for_component(
        "pier_cap", "pier_cap", {"capL": 10500, "capW": 1800, "capD": 1500}
    )
    ev = evaluate_spray_groups_3d("pier_cap", prms, cov, sgroups, max_vis_per_instance=500)
    for r in (0.0, 0.25, 0.50, 0.75, 1.0):
        sl = slice_spray_groups_ast_at_station("pier_cap", prms, cov, sgroups, r, evaluated_cache=ev)
        assert sl["ast_prov_bot_mm2"] > 1000.0, f"Zero/low bottom steel at r={r}: {sl}"
        assert sl["ast_prov_top_mm2"] > 1000.0, f"Zero/low top steel at r={r}: {sl}"


def test_bug5_apply_all_less_bars_clears_3d_segment_slicer_across_bridges(isolated_cloud_scope):
    from app.bar_steel_decision_engine import apply_bar_decisions, build_bridge_bar_decision_board
    from app.segment_ast_checker import evaluate_studio_segment_ast

    cases = [
        {"type": "splate", "spans": 1, "total": 25, "W": 10.5, "foundAbut": "open", "foundPier": "open"},
        {"type": "psci", "spans": 2, "total": 60, "W": 10.5, "foundAbut": "open", "foundPier": "pile12", "pier": "multi"},
        {"type": "tbeam", "spans": 2, "total": 36, "W": 10.5, "foundAbut": "pile12", "foundPier": "pile12", "pier": "multi"},
    ]
    for p_cfg in cases:
        board1 = build_bridge_bar_decision_board({"P": p_cfg, "stage": "preliminary"})
        less_rows = [r for r in board1["rows"] if r["status"] == "LESS" and r.get("proposed_action")]
        if less_rows:
            apply_bar_decisions({"decisions": [
                {
                    "component": r["component"],
                    "bridge_component": r["bridge_component"],
                    "template_id": r["template_id"],
                    "layer_id": r["layer_id"],
                    "mark": r["mark"],
                    "params_used": r.get("params_used") or {},
                    "proposed_action": r["proposed_action"],
                }
                for r in less_rows
            ]})
        board2 = build_bridge_bar_decision_board({"P": p_cfg, "stage": "preliminary"})
        rem_less = [r for r in board2["rows"] if r["status"] == "LESS"]
        assert len(rem_less) == 0, f"Remaining LESS rows after Apply All on {p_cfg}: {[(r['component'], r['mark'], r['dc']) for r in rem_less]}"
        # Also confirm deck_slab passes 3D segment slice cleanly
        ds_ev = evaluate_studio_segment_ast({
            "component": "solid_slab",
            "bridge_component": "deck_slab",
            "params": {"slL": 2600, "slW": 10500, "slD": 220},
            "fck_mpa": 35.0,
            "fy_mpa": 500.0,
        })
        assert ds_ev["worst_dc"] <= 1.0, f"deck_slab failed 3D slice on {p_cfg}: {ds_ev['worst_dc']}"


def test_bug7_apply_rebar_option_overrides_prior_cust_bardec_pin(isolated_cloud_scope):
    from app.bar_steel_decision_engine import apply_bar_decisions
    from app.rebar_auto_optimizer import apply_rebar_option
    from app.rebar_builtin_catalog import get_builtin_by_id
    from app.segment_ast_checker import _resolve_active_spray_groups_for_component

    sl06 = get_builtin_by_id("SL-06")
    assert sl06 is not None
    d1 = next(ly for ly in sl06["studioState"]["layers"] if str(ly.get("mark") or "").lower() == "d1")
    apply_bar_decisions({"decisions": [{
        "component": "solid_slab",
        "bridge_component": "deck_slab",
        "template_id": "SL-06",
        "layer_id": d1.get("id") or "d1",
        "mark": "d1",
        "params_used": {"slL": 2600, "slW": 10500, "slD": 220},
        "proposed_action": {"new_dia": 16, "new_spacing": 100},
    }]})
    # Now explicitly apply an option via apply_rebar_option even with overwrite_manual_default=False
    res_opt = apply_rebar_option({
        "component": "solid_slab",
        "bridge_component": "deck_slab",
        "base_template_id": "SL-06",
        "name": "K245 Explicit Option",
        "layers": sl06["studioState"]["layers"],
        "overwrite_manual_default": False,
    })
    assert res_opt["ok"] is True
    assert res_opt["active_immediately"] is True
    assert res_opt["manual_default_preserved"] is False
    _, _, _, lbl = _resolve_active_spray_groups_for_component("solid_slab", "deck_slab", {"slL": 2600, "slW": 10500, "slD": 220}, preferred_template_id="SL-06")
    assert "Auto-Optimized" in lbl


def test_bug6_transparent_ui_markers_present_in_midas_plugin():
    js = (PROJECT_ROOT / "frontend" / "midas_plugin.js").read_text(encoding="utf-8")
    assert "function classifyCivilNxFailure(" in js
    assert "m-nx-transparent-diag" in js
    assert "m-nx-banner-autocorrect" in js
    assert "data-nx-autofix-rebar" in js
    assert "data-nx-jump-dc" in js
    assert "overwrite_manual_default: true" in js


def test_bug6_auto_apply_failing_rebar_fixes_persists_in_scoped_store(isolated_cloud_scope):
    from app.ai_closed_loop import _auto_apply_failing_rebar_fixes
    from app.civil_nx_builders.common import parse_stage1_to_spec
    from app.rebar_builtin_catalog import get_builtin_by_id
    from app.bridge_schema import Stage1Payload
    from app.segment_ast_checker import _resolve_active_spray_groups_for_component

    sl06 = get_builtin_by_id("SL-06")
    assert sl06 is not None
    spec = parse_stage1_to_spec(Stage1Payload(project_name="AutoFix Steel", P={"type": "splate", "spans": 1, "total": 25, "W": 10.5}))
    summary = {
        "segment_ast_audit": {
            "components": [{
                "component_key": "deck_slab",
                "studio_comp": "solid_slab",
                "label": "RCC Deck Slab (220mm Transverse)",
                "params_used": {"slL": 2600, "slW": 10500, "slD": 220},
                "worst_dc": 1.12,
                "all_pass": False,
                "stations": [{"station_label": "0.00 S_panel", "status": "FAIL", "dc": 1.12}],
            }]
        },
        "economical_rebar_optimization": {
            "components": [{
                "component_key": "deck_slab",
                "studio_comp": "solid_slab",
                "base_template_id": "SL-06",
                "winner_name": "SL-06 Auto-Corrected",
                "all_pass": True,
                "worst_dc": 0.72,
                "tuned_changes": ["d1/d3 upgraded to 16Ø@100"],
                "recommended_option": {
                    "base_template_id": "SL-06",
                    "name": "SL-06 Auto-Corrected",
                    "layers": sl06["studioState"]["layers"],
                    "worst_dc": 0.72,
                    "all_pass": True,
                    "tuned_changes": ["d1/d3 upgraded to 16Ø@100"],
                },
            }]
        },
    }
    evts = _auto_apply_failing_rebar_fixes(spec, summary)
    assert len(evts) == 1
    assert "Rebar Steel" in evts[0]["component"]
    _, _, _, lbl = _resolve_active_spray_groups_for_component("solid_slab", "deck_slab", {"slL": 2600, "slW": 10500, "slD": 220}, preferred_template_id="SL-06")
    assert "Auto-Optimized" in lbl

