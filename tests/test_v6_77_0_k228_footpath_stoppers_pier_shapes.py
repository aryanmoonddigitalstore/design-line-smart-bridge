"""v6.77.0 (K-228) Regression & Verification Suite:
1. Exact 0 / 1 / 2 Footpaths in Standard 2D GAD (SH-01 Plan + SH-02 Sec 1-1 + Note 6).
2. Zero-Collision Seismic Stoppers & Sloped-Soffit Flush Girder Seating.
3. Curved Semicircular Water-Face Pier & ALL Pier Shapes in SH-01 Plan + SH-02 Pile/Well Cap Plans.
4. 3D-to-2D Substructure & Foundation Shape Permutations in Component GFC (pile_pier + psc_abutment + compatibility).
5. Firebase Google Login `signInWithRedirect` fallback on `auth/popup-blocked`.
6. Pier Cap PC4 `MID_ZONE_SHEAR_DEFICIT` single-click Apply solver (NEVER infinite-loops at 16Ø@75!).
"""
from __future__ import annotations

from pathlib import Path
import ezdxf
import pytest

from app.app_paths import APP_VERSION
from app.bar_steel_decision_engine import _compute_layer_provision, _propose_bar_change
from app.cloud_auth import render_cloud_login_page
from app.component_template_bundle import check_component_shape_2d_compatibility
from app.components.pile_pier_parametric import build_complete_pile_pier_pack
from app.components.psc_abutment_parametric import build_psc_abutment_spec
from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack


def test_app_version_v6_77_0():
    assert APP_VERSION >= "6.77.0"


@pytest.mark.parametrize("foot_n,expect_cw,expect_note_tok", [
    (0, 9600, "CARRIAGEWAY 9600mm"),
    (1, 7650, "1x1500mm FOOTPATH (ONE SIDE U/S)"),
    (2, 5800, "2x1500mm FOOTPATH"),
])
def test_standard_gad_footpath_counts_0_1_2(tmp_path: Path, foot_n: int, expect_cw: int, expect_note_tok: str):
    P = {
        "type": "tbeam", "spans": 2, "total": 36.0, "W": 10.5, "nG": 4,
        "foot": foot_n, "footWOv": 1.5,
        "pier": "wall", "abut": "wall", "foundAbut": "raft", "foundPier": "pile",
    }
    shapes = {"footing_profile": "sloped", "pier_wall_cutwater": "semicircular", "pier_cap_profile": "curved"}
    res = build_complete_standard_gad_pack(
        tmp_path / f"fp_{foot_n}", app_P=P, component_shapes=shapes, render_previews=False
    )
    assert res["ok"] is True
    assert res["spec"]["n_footpaths"] == foot_n
    assert res["spec"]["cw_w_mm"] == expect_cw
    assert res["spec"]["has_fp_left"] is (foot_n >= 1)
    assert res["spec"]["has_fp_right"] is (foot_n == 2)
    for sh in res["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0
    doc2 = ezdxf.readfile(res["sheets"][1]["dxf"])
    txt2 = " ".join(e.dxf.text for e in doc2.modelspace().query("TEXT"))
    assert expect_note_tok in txt2
    assert "WALL/SEMICIRCULAR" in txt2


@pytest.mark.parametrize("pier_type,cutwater,found_pier,cap_prof", [
    ("wall", "semicircular", "pile", "curved"),
    ("wall", "pointed", "pile", "chamfered"),
    ("wall", "square", "open", "flat"),
    ("circ", "semicircular", "well", "curved"),
    ("multi", "semicircular", "open", "flat"),
])
def test_pier_gfc_3d_shape_permutations_zero_errors(tmp_path: Path, pier_type: str, cutwater: str, found_pier: str, cap_prof: str):
    P = {"type": "tbeam", "spans": 3, "total": 54.0, "W": 12.0, "nG": 4, "pier": pier_type, "foundPier": found_pier}
    ov = {"pier_n_cols": 3, "component_shapes": {"pier_wall_cutwater": cutwater, "pier_cap_profile": cap_prof, "footing_profile": "sloped"}}
    res = build_complete_pile_pier_pack(tmp_path / f"{pier_type}_{cutwater}_{found_pier}", app_P=P, overrides=ov, render_previews=False)
    assert res["ok"] is True
    assert res["3d_protrusions"] == 0
    for sh in res["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0


def test_open_abutment_flat_vs_sloped_footing_and_auto_compat():
    sp_flat = build_psc_abutment_spec(app_P={"type": "psci", "spans": 1, "total": 45.0}, overrides={"component_shapes": {"footing_profile": "flat"}})
    assert sp_flat["ftg_d_edge"] == sp_flat["ftg_d_max"]
    sp_sl = build_psc_abutment_spec(app_P={"type": "psci", "spans": 1, "total": 45.0}, overrides={"component_shapes": {"footing_profile": "sloped", "footing_edge_ratio": 0.5}})
    assert sp_sl["ftg_d_edge"] < sp_sl["ftg_d_max"]
    # Auto foundation + flat/stepped/splayed/circ/multi must NOT falsely show Coming Soon!
    c_ab = check_component_shape_2d_compatibility("abutment", P={"type": "tbeam", "foundAbut": "auto"}, shape_cfg={"footing_profile": "flat", "wing_wall_type": "splayed_30"}, res={"ab": {"kind": "open"}})
    assert c_ab["supported"] is True
    c_pr = check_component_shape_2d_compatibility("pile_pier", P={"type": "tbeam", "pier": "circ", "foundPier": "well"}, shape_cfg={"pier_cap_profile": "flat"})
    assert c_pr["supported"] is True


def test_firebase_login_has_redirect_fallback_and_anti_autofill():
    html = render_cloud_login_page()
    assert "signInWithRedirect" in html
    assert "getRedirectResult" in html
    assert "auth/popup-blocked" in html
    assert 'autocomplete="email"' in html


def test_pier_cap_mid_zone_shear_deficit_clears_in_one_apply():
    ly = {
        "id": "L4", "mark": "PC4", "role": "tie", "mode": "spacing",
        "dia": 16, "legs": 4, "qty": 75, "endPitchMm": 75, "midPitchMm": 75,
        "desc": "4-Legged 3-Zone Closed 135° Shear Stirrups",
    }
    prov, _, _ = _compute_layer_provision(ly, "pier_cap", 500.0)
    prop = _propose_bar_change(
        "pier_cap", ly, [ly], 0, {"capW": 1800, "capD": 1500, "capL": 10500},
        50.0, "uniform", 0.2, "zoned_3",
        prov, 10406.0, 1000.0, asv_mid_req=17058.0, max_stirrup_pitch_mm=300.0, fy_mpa=500.0,
    )
    assert prop["status"] == "LESS"
    act = prop["action"]
    assert act is not None
    assert act["new_dc"] <= 0.99, f"Recommendation must clear deficit! Got {act}"
    assert (act["new_dia"] > 16) or ((act.get("new_legs") or 4) > 4)
