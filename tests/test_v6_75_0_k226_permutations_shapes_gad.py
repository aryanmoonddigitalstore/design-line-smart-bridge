"""Regression & Permutation Matrix Tests for v6.75.0 (K-226):
Universal Standard 2D GAD — 100% Connected to Component Shapes & Stage-1 Permutations.
"""

from __future__ import annotations

from pathlib import Path

import ezdxf
import pytest
from fastapi.testclient import TestClient

from app.app_paths import APP_VERSION, LEGACY_BASE_HTML_PATH
from app.components.universal_standard_gad_parametric import (
    build_complete_standard_gad_pack,
    build_standard_gad_spec,
)
from app.server import app


def test_app_version_and_base_html_untouched():
    assert APP_VERSION >= "6.75.0"
    if LEGACY_BASE_HTML_PATH.exists():
        assert LEGACY_BASE_HTML_PATH.stat().st_size == 809216


@pytest.mark.parametrize("profile", ["sloped", "stepped", "flat"])
@pytest.mark.parametrize("found_kind", ["open", "raft"])
def test_abutment_and_pier_footing_profiles_for_open_and_raft(tmp_path: Path, profile: str, found_kind: str):
    """Both Open & Raft footings MUST obey component_shapes.footing_profile (sloped w/ collar, stepped, flat)."""
    pack = build_complete_standard_gad_pack(
        tmp_path,
        app_P={
            "type": "tbeam", "nSpans": 2, "span": 18.0, "W": 12.0, "cw": 7.5, "nG": 4,
            "abutType": "wall", "pierType": "wall", "foundAbut": found_kind, "foundPier": found_kind,
        },
        component_shapes={
            "footing_profile": profile,
            "footing_collar_mm": 220,
            "footing_edge_ratio": 0.50,
        },
        render_previews=False,
    )
    sp = pack["spec"]
    assert sp["footing_profile"] == profile
    assert sp["found_abut"] == found_kind
    assert sp["found_pier"] == found_kind
    assert f"{found_kind.upper()} {profile.upper()} FOOTING" in " ".join(sp["notes"])

    for sh in pack["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0

    doc = ezdxf.readfile(pack["sheets"][0]["dxf"])
    closed_polys = [
        len(list(e.get_points()))
        for e in doc.modelspace().query("LWPOLYLINE")
        if e.dxf.layer == "CONC_OUTLINE" and e.closed
    ]
    if profile == "sloped":
        # 6-vertex tapered trapezoid WITH flat horizontal shuttering collar bench!
        assert any(n == 6 for n in closed_polys)
    elif profile == "stepped":
        # 8-vertex 2-step footing!
        assert any(n == 8 for n in closed_polys)
    else:
        assert all(n != 8 for n in closed_polys)


def test_mixed_auto_raft_abutment_and_pile_pier_broken_pcc(tmp_path: Path):
    """K-226 Image 1 & 2 exact scenario: foundAbut/foundPier='auto' resolving via res.ab/res.pier to Raft Sloped + Pile Pier."""
    pack = build_complete_standard_gad_pack(
        tmp_path,
        app_P={
            "type": "tbeam", "nSpans": 2, "span": 18.0, "W": 12.0, "cw": 7.5, "nG": 4,
            "abutType": "wall", "pierType": "wall", "foundAbut": "auto", "foundPier": "auto",
        },
        app_res={
            "ab": {"kind": "raft", "ts": 1.0, "f": {"B": 6.5, "tf": 1.2}},
            "pier": {"ptype": "wall", "kind": "pile", "best": {"d": 1.2}, "f": {"Dp": 1.2, "nx": 2, "ny": 4, "Le": 18.0, "tc": 1.6}},
        },
        component_shapes={"footing_profile": "sloped", "footing_collar_mm": 220, "pier_cap_profile": "curved"},
        render_previews=False,
    )
    sp = pack["spec"]
    assert sp["found_abut"] == "raft"
    assert sp["found_pier"] == "pile"
    assert sp["is_pile_pier"] is True
    assert sp["is_pile_abut"] is False
    assert sp["footing_profile"] == "sloped"
    for sh in pack["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0


@pytest.mark.parametrize("wing_type", ["return_parallel", "splayed_30", "splayed_45", "straight_90", "l_shaped", "none"])
def test_all_six_wing_wall_types_and_slope_ratios(tmp_path: Path, wing_type: str):
    pack = build_complete_standard_gad_pack(
        tmp_path,
        app_P={"type": "psci", "nSpans": 1, "span": 45.0, "W": 8.4, "cw": 7.5, "nG": 4, "skew": 10.0},
        component_shapes={"wing_wall_type": wing_type, "wing_slope_ratio": 1.75},
        render_previews=False,
    )
    sp = pack["spec"]
    assert sp["wing_wall_type"] == wing_type
    assert abs(sp["wing_slope_ratio"] - 1.75) < 1e-6
    for sh in pack["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0


@pytest.mark.parametrize("pier_type", ["wall", "circ", "multi", "hammer"])
@pytest.mark.parametrize("cutwater", ["semicircular", "pointed", "square"])
def test_pier_types_and_cutwater_permutations(tmp_path: Path, pier_type: str, cutwater: str):
    pack = build_complete_standard_gad_pack(
        tmp_path,
        app_P={"type": "splate", "nSpans": 3, "span": 32.0, "W": 12.0, "cw": 10.5, "nG": 4, "pierType": pier_type, "nCol": 3},
        component_shapes={"pier_wall_cutwater": cutwater, "pier_cap_profile": "curved"},
        render_previews=False,
    )
    sp = pack["spec"]
    assert sp["pier_type"] == pier_type
    assert sp["pier_wall_cutwater"] == cutwater
    for sh in pack["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0


@pytest.mark.parametrize("bt", ["psci", "tbeam", "box", "slab", "splate", "sbox", "boxb", "truss", "arch", "cs", "extra", "susp"])
def test_all_twelve_bridge_types_zero_errors_zero_oob(tmp_path: Path, bt: str):
    span = 6.0 if bt == "boxb" else (60.0 if bt in ("truss", "arch", "cs", "extra", "susp") else 30.0)
    n_sp = 2 if bt in ("boxb", "cs", "extra") else 1
    pack = build_complete_standard_gad_pack(
        tmp_path,
        app_P={"type": bt, "nSpans": n_sp, "span": span, "W": 12.0, "cw": 10.5, "nG": 4},
        component_shapes={"footing_profile": "sloped", "wing_wall_type": "return_parallel", "box_culvert_haunches": True},
        render_previews=False,
    )
    assert pack["spec"]["bridge_type"] == bt
    for sh in pack["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0


def test_api_standard_gad_render_accepts_component_shapes():
    client = TestClient(app)
    r = client.post(
        "/api/export/standard-gad/render",
        json={
            "P": {"type": "tbeam", "nSpans": 2, "span": 18.0, "W": 12.0, "cw": 7.5, "foundAbut": "raft", "foundPier": "pile"},
            "component_shapes": {"footing_profile": "stepped", "wing_wall_type": "splayed_30", "pier_wall_cutwater": "pointed"},
            "render_previews": False,
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["spec"]["footing_profile"] == "stepped"
    assert data["spec"]["wing_wall_type"] == "splayed_30"
    assert data["spec"]["pier_wall_cutwater"] == "pointed"
    assert data["spec"]["found_abut"] == "raft"
    assert data["spec"]["found_pier"] == "pile"
