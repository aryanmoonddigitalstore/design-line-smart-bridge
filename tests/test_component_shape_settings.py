# -*- coding: utf-8 -*-
"""Tests for K-145: 3D Component Shape Settings API, Presets & 3D BIM DXF Parity."""
from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from app.component_shape_settings import (
    COMPONENT_SHAPE_PRESETS,
    DEFAULT_COMPONENT_SHAPES,
    compute_auto_abutment_wall_dims,
    compute_shape_adjusted_quantities,
    normalize_component_shape_settings,
    validate_component_shape_combinations,
)
from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf
from app.server import app


def test_component_shape_normalizer_and_presets():
    d = normalize_component_shape_settings(None)
    assert d["preset"] == "nhai_irc_standard"
    assert d["footing_profile"] == "sloped"
    assert d["abut_cap_profile"] == "curved"
    assert d["pier_cap_profile"] == "curved"
    assert d["auto_size_rules"] is True

    boxu = normalize_component_shape_settings({"preset": "katra_sub01_boxu"})
    assert boxu["preset"] == "katra_sub01_boxu"
    assert boxu["abut_cap_profile"] == "chamfered"
    assert boxu["return_wall_bottom"] == "full_depth"
    assert boxu["wing_stone_pitching"] is True

    river = normalize_component_shape_settings({"preset": "pwd_sub01_chamfered"})
    assert river["preset"] == "pwd_sub01_chamfered"
    assert river["wing_wall_type"] == "splayed_30"
    assert river["wing_base_profile"] == "stepped"
    assert river["pier_wall_cutwater"] == "pointed"

    lsh = normalize_component_shape_settings({"wing_wall_type": "l_shaped", "wing_footing_section": "l_shaped"})
    assert lsh["wing_wall_type"] == "l_shaped"
    assert lsh["wing_footing_section"] == "l_shaped"
    assert lsh["wing_base_profile"] == "stepped"

    # Auto IRC wall sizing rules: cantilever strictly covers 3.5m approach slab + dirt wall + cap back (3.5..4.8m), never 12m floating!
    ad_cant = compute_auto_abutment_wall_dims(
        frl_m=110.0, gl_m=104.0, fnd_top_rl_m=102.0, stem_thk_m=1.0,
        fnd_w_long_m=5.0, fnd_u_offset_m=-1.0, sgn_back=-1.0,
        dirt_wall_thk_m=0.35, cap_back_proj_m=1.0, shapes=d,
    )
    assert 3.5 <= ad_cant["rw_len_m"] <= 4.8
    assert 0.15 <= ad_cant["front_ovh_m"] <= 0.25

    ad_boxu = compute_auto_abutment_wall_dims(
        frl_m=110.0, gl_m=104.0, fnd_top_rl_m=102.0, stem_thk_m=1.0,
        fnd_w_long_m=7.5, fnd_u_offset_m=-1.8, sgn_back=-1.0,
        dirt_wall_thk_m=0.35, cap_back_proj_m=1.0, shapes=boxu,
    )
    assert ad_boxu["rw_len_m"] <= ad_boxu["heel_avail_m"]

    custom = normalize_component_shape_settings({"footing_profile": "stepped", "abut_cap_front_proj_mm": 500})
    assert custom["preset"] == "custom"
    assert custom["footing_profile"] == "stepped"
    assert custom["abut_cap_front_proj_mm"] == 500

    # Invalid enum ignored cleanly
    bad = normalize_component_shape_settings({"footing_profile": "invalid_xyz", "abut_cap_front_proj_mm": 99999})
    assert bad["footing_profile"] == DEFAULT_COMPONENT_SHAPES["footing_profile"]
    assert bad["abut_cap_front_proj_mm"] == 600


def test_component_shape_settings_api_roundtrip():
    client = TestClient(app)
    r0 = client.get("/api/settings/component-shapes")
    assert r0.status_code == 200
    body0 = r0.json()
    assert body0["ok"] is True
    assert "nhai_irc_standard" in body0["presets"]
    assert "pwd_sub01_chamfered" in body0["presets"]
    assert "compact_flat_box" in body0["presets"]

    orig = body0["settings"]
    try:
        r1 = client.post(
            "/api/settings/component-shapes",
            json={"settings": {"footing_profile": "stepped", "abut_cap_profile": "chamfered"}},
        )
        assert r1.status_code == 200
        s1 = r1.json()["settings"]
        assert s1["footing_profile"] == "stepped"
        assert s1["abut_cap_profile"] == "chamfered"
    finally:
        # Restore original user settings cleanly
        client.post("/api/settings/component-shapes", json={"settings": orig})


def test_3d_dxf_exporter_honors_all_component_shape_presets(tmp_path: Path):
    base_payload = {
        "P": {
            "type": "psci",
            "spans": 2,
            "total": 70.0,
            "cw": 7.5,
            "W": 8.4,
            "found": "open",
            "foundAbut": "open",
            "pier": "wall",
            "frl": 218.5,
            "gl": 211.0,
        },
        "dxf_mode": "concrete_only",
    }

    for pid, pinfo in COMPONENT_SHAPE_PRESETS.items():
        res = export_pure_3d_bridge_dxf(
            {**base_payload, "component_shapes": dict(pinfo["overrides"]), "bridge_name": f"Test_{pid}"},
            out_dir=tmp_path / pid,
        )
        assert res["ok"] is True
        assert res["audit_errors"] == 0
        assert Path(res["dxf_path"]).is_file()
        assert Path(res["preview_png_path"]).is_file()
        assert res["entity_counts"]["concrete_meshes"] > 20

    # Also verify all 6 Wing Wall layouts (incl. L-Shaped & Quarter-Cone Pitching) produce 0 DXF audit errors
    for ww in ("return_parallel", "splayed_30", "splayed_45", "straight_90", "l_shaped", "none"):
        res_w = export_pure_3d_bridge_dxf(
            {**base_payload, "component_shapes": {"wing_wall_type": ww, "wing_base_profile": "stepped", "wing_stone_pitching": ww == "return_parallel"}, "bridge_name": f"Test_ww_{ww}"},
            out_dir=tmp_path / f"ww_{ww}",
        )
        assert res_w["ok"] is True
        assert res_w["audit_errors"] == 0


def test_combination_warnings_and_shape_adjusted_quantities():
    # 1. Spill-through abutment + Box-U Full-Depth Return Wall must warn with auto-fix patch!
    warns_spill = validate_component_shape_combinations(
        {"bridge_type": "tbeam", "num_spans": 3, "pier_type": "wall", "abut_type": "spill"},
        {"preset": "katra_sub01_boxu"},
    )
    codes = {w["code"] for w in warns_spill}
    assert "SPILL_ABUT_BOXU_MISMATCH" in codes
    spill_w = next(w for w in warns_spill if w["code"] == "SPILL_ABUT_BOXU_MISMATCH")
    assert spill_w["fix_patch"] == {"return_wall_bottom": "sloped"}

    # 2. Cantilever Return Wall manual length > 5.5m must trigger IRC warning!
    warns_over = validate_component_shape_combinations(
        {"bridge_type": "tbeam", "num_spans": 2, "pier_type": "multi", "abut_type": "wall"},
        {"wing_wall_type": "return_parallel", "return_wall_bottom": "sloped", "auto_size_rules": False, "wing_len_mode": "manual", "wing_len_manual_m": 8.0},
    )
    assert any(w["code"] == "CANTILEVER_RW_OVERLENGTH" for w in warns_over)

    # 3. Shape-adjusted material quantities: Sloped Frustum + Curved Caps must save concrete vs Flat Box!
    ctx = {
        "bridge_type": "tbeam", "num_spans": 3, "deck_w_m": 8.5,
        "pier_type": "wall", "pier_fnd": "open", "abut_fnd": "open",
        "frl_m": 109.5, "gl_m": 105.0, "abut_fnd_top_rl_m": 103.5,
    }
    q_nhai = compute_shape_adjusted_quantities(ctx, {"preset": "nhai_irc_standard"})
    q_flat = compute_shape_adjusted_quantities(ctx, {"preset": "compact_flat_box"})
    q_splay = compute_shape_adjusted_quantities(ctx, {"preset": "pwd_sub01_chamfered"})
    q_lsh = compute_shape_adjusted_quantities(ctx, {"wing_wall_type": "l_shaped", "wing_base_profile": "stepped"})
    assert q_nhai["delta_vs_flat_m3"] < -10.0
    assert q_flat["delta_vs_flat_m3"] == 0.0
    assert q_nhai["wing_return_walls_m3"] > 5.0
    assert q_nhai["quarter_cone_pitching_m2"] > 20.0
    assert q_nhai["curved_toe_wall_m3"] > 2.0
    assert q_nhai["boulder_apron_m3"] > 2.0
    assert q_splay["wing_strip_footings_m3"] > 5.0
    assert q_splay["wing_pcc_m3"] > 1.0
    assert q_lsh["wing_return_walls_m3"] > 10.0
    assert q_lsh["wing_strip_footings_m3"] > 5.0
