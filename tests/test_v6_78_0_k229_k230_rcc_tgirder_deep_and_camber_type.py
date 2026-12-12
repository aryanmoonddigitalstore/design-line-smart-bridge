# -*- coding: utf-8 -*-
"""Regression Tests for v6.78.0 (K-229 & K-230):
- K-229: Deep Forensic RCC T-Girder Superstructure & GAD Rebuild (11 Reference DXFs, exact tangential dot placement,
  Section C-C dual stirrups 10a+11, top haunch dots 07/7a, 19-mark Deck Slab incl. 6a, 11 tangent dots on Sec D-D ramp,
  13 tangent Crash Barrier dots, continuous serpentine S-bend meshes on SH-02/SH-03/007, Dead Load Deflection Diagram)
- K-230: Deck Slab Top Crossfall / Camber Direction Setting (`two_way` | `one_way_left` | `one_way_right` + `deck_camber_pct`)
  synced across Component Shape Settings, 3D Viewer, Standard 2D GAD (stepped pedestals + low-side drainage spouts),
  RCC T-Girder 4-Sheet Pack & PSC Deck Slab!
"""
from __future__ import annotations

from pathlib import Path
import ezdxf
import pytest

from app.component_shape_settings import (
    DEFAULT_COMPONENT_SHAPES,
    deck_crossfall_offset_mm,
    normalize_component_shape_settings,
)
from app.components.tbeam_girder_parametric import (
    build_complete_tbeam_pack,
    build_tbeam_spec,
)
from app.components.elastomeric_bearing_parametric import build_complete_elastomeric_bearing_pack
from app.components.psc_deck_slab_parametric import build_psc_deck_slab_spec, _camber_drop
from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack

REPO = Path(__file__).resolve().parents[1]


def test_k230_component_shape_settings_deck_camber_type_normalization():
    assert DEFAULT_COMPONENT_SHAPES["deck_camber_type"] == "two_way"
    assert DEFAULT_COMPONENT_SHAPES["deck_camber_pct"] == 2.5

    s_l = normalize_component_shape_settings({"deck_camber_type": "one_way_left", "deck_camber_pct": 3.0})
    assert s_l["deck_camber_type"] == "one_way_left"
    assert s_l["deck_camber_pct"] == 3.0

    s_r = normalize_component_shape_settings({"deck_camber_type": "one_way_right", "deck_camber_pct": 2.0})
    assert s_r["deck_camber_type"] == "one_way_right"
    assert s_r["deck_camber_pct"] == 2.0

    # Invalid value falls back safely to two_way; pct clamps to [1.5, 4.0]
    s_bad = normalize_component_shape_settings({"deck_camber_type": "invalid_mode", "deck_camber_pct": 9.5})
    assert s_bad["deck_camber_type"] == "two_way"
    assert s_bad["deck_camber_pct"] == 4.0

    # Exact crossfall elevation math
    # 1-way left: low at -4500 (0mm), rises +75mm per 3000mm bay at 2.5%
    assert abs(deck_crossfall_offset_mm(-4500, 12000, "one_way_left", 2.5, -4500, 4500) - 0.0) < 1e-6
    assert abs(deck_crossfall_offset_mm(-1500, 12000, "one_way_left", 2.5, -4500, 4500) - 75.0) < 1e-6
    assert abs(deck_crossfall_offset_mm(4500, 12000, "one_way_left", 2.5, -4500, 4500) - 225.0) < 1e-6
    # 1-way right: mirror image (low at +4500 -> 0mm, high at -4500 -> +225mm)
    assert abs(deck_crossfall_offset_mm(4500, 12000, "one_way_right", 2.5, -4500, 4500) - 0.0) < 1e-6
    assert abs(deck_crossfall_offset_mm(-4500, 12000, "one_way_right", 2.5, -4500, 4500) - 225.0) < 1e-6
    # 2-way crown: peaks at 0 (0mm), drops symmetrically at +-4500 (-112.5mm)
    assert abs(deck_crossfall_offset_mm(0, 12000, "two_way", 2.5) - 0.0) < 1e-6
    assert abs(deck_crossfall_offset_mm(-4500, 12000, "two_way", 2.5) - (-112.5)) < 1e-6
    assert abs(deck_crossfall_offset_mm(4500, 12000, "two_way", 2.5) - (-112.5)) < 1e-6


def test_k229_tbeam_exact_tangential_bottom_bar_spacing_parametric():
    # Default 003 reference girder: bw_bulb=625, bw_mid=300, cover=40, d_st=16, d_bot=32 -> 72|80|83|155|83|80|72
    s_ref = build_tbeam_spec(app_P={"span": 18.024, "W": 12.0, "nG": 4})
    assert s_ref["bot_gaps"] == [72, 80, 83, 155, 83, 80, 72]
    assert "6a" in s_ref["ds_bars"]
    assert len(s_ref["ds_bars"]) == 19  # 1..15 incl. 1a, 6a, 7a, 7b!

    # Custom wider girder: bw_bulb=720, bw_mid=360 -> outer strictly tangent inside 720, inner strictly tangent inside 360!
    s_cust = build_tbeam_spec(overrides={"bw_bulb": 720, "bw_mid": 360, "cover_mm": 40})
    assert abs(abs(s_cust["bot_xs"][0]) - (360.0 - 72.0)) < 0.2
    assert abs(abs(s_cust["bot_xs"][2]) - (180.0 - 72.0)) < 0.2


@pytest.mark.parametrize("camber_type", ["two_way", "one_way_left", "one_way_right"])
def test_k229_k230_tbeam_4sheet_pack_and_serpentine_meshes(tmp_path: Path, camber_type: str):
    res = build_complete_tbeam_pack(
        tmp_path / camber_type,
        app_P={"type": "tbeam", "spans": 2, "total": 36.048, "W": 12.0, "nG": 4, "camber": 2.5},
        overrides={"component_shapes": {"deck_camber_type": camber_type, "deck_camber_pct": 2.5}},
        render_previews=False,
    )
    assert res["ok"] is True
    assert res["3d_protrusions"] == 0
    assert res["total_marks"] == 51  # 19 girder + 13 cross girder + 19 deck slab
    for sh in res["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0
        assert sh["native_dimensions"] >= 8

    # Verify Sheet 02 & Sheet 03 contain genuine continuous serpentine S-bend LWPOLYLINEs (with 180-deg bulge=+-1.0)!
    for fname in (
        "02_TGirder_Longitudinal_Rebar_and_Sections.dxf",
        "03_TGirder_CrossGirder_and_EndDiaphragm.dxf",
    ):
        doc = ezdxf.readfile(str(tmp_path / camber_type / fname))
        bulged_mesh = [
            e for e in doc.modelspace()
            if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "REBAR_MESH" and e.has_arc
        ]
        assert len(bulged_mesh) >= 2, f"Expected continuous serpentine arc mesh on {fname}"


def test_k229_elastomeric_bearing_serpentine_meshes(tmp_path: Path):
    res = build_complete_elastomeric_bearing_pack(
        tmp_path / "brg",
        app_P={"type": "tbeam", "span": 18.024, "nG": 4},
        render_previews=False,
    )
    assert res["ok"] is True
    assert res["3d_protrusions"] == 0
    doc = ezdxf.readfile(str(tmp_path / "brg" / "01_Elastomeric_Bearing_Pedestal_and_Meshes.dxf"))
    bulged_mesh = [
        e for e in doc.modelspace()
        if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "REBAR_MESH" and e.has_arc
    ]
    assert len(bulged_mesh) >= 4  # 2 serpentine directions × 2 meshes (Bearing + Jack)!


@pytest.mark.parametrize(
    "camber_type,n_g,expected_note7,expected_note17",
    [
        ("one_way_left", 3, "ONE-WAY DOWN TO LEFT", "LOW-SIDE (LEFT/U/S)"),
        ("one_way_right", 5, "ONE-WAY DOWN TO RIGHT", "LOW-SIDE (RIGHT/D/S)"),
        ("two_way", 4, "BOTH WAYS FROM CL", "BOTH CANTILEVER EDGES"),
    ],
)
def test_k230_standard_gad_camber_modes_and_girder_permutations(
    tmp_path: Path, camber_type: str, n_g: int, expected_note7: str, expected_note17: str
):
    deck_w = 8.6 if n_g == 3 else (15.5 if n_g == 5 else 12.0)
    res = build_complete_standard_gad_pack(
        tmp_path / f"gad_{camber_type}_{n_g}g",
        app_P={"type": "tbeam", "spans": 2, "total": 36.0, "W": deck_w, "nG": n_g, "foot": 0, "pier": "wall"},
        component_shapes={"deck_camber_type": camber_type, "deck_camber_pct": 2.5},
        render_previews=False,
    )
    assert res["ok"] is True
    spec = res["spec"]
    assert spec["deck_camber_type"] == camber_type
    assert spec["n_girders"] == n_g
    notes_txt = "\n".join(spec["notes"])
    assert expected_note7 in notes_txt
    assert expected_note17 in notes_txt
    for sh in res["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0


def test_k230_psc_deck_slab_and_frontend_wiring():
    s_psc = build_psc_deck_slab_spec(
        app_P={"span": 35.0, "W": 12.0},
        overrides={"component_shapes": {"deck_camber_type": "one_way_left", "deck_camber_pct": 2.5}},
    )
    assert s_psc["deck_camber_type"] == "one_way_left"
    assert _camber_drop(+6000.0, 2.5, "one_way_left", 6000.0) == 0.0
    assert _camber_drop(-6000.0, 2.5, "one_way_left", 6000.0) == 300.0

    # Research doc + Frontend UI & 3D Viewer wiring checks
    doc_p = REPO / "docs" / "RCC_T_GIRDER_SUPERSTRUCTURE_AND_GAD_DEEP_RESEARCH.md"
    assert doc_p.exists()
    doc_txt = doc_p.read_text(encoding="utf-8")
    for fn in ("001 General Arrangements.dxf", "003 Reinforcement Details.dxf", "005 Cross Girder.dxf", "006 Deck Slab.dxf", "007 Bearing Pedestal Details.dxf"):
        assert fn in doc_txt

    js_ui = (REPO / "frontend" / "component_shape_settings.js").read_text(encoding="utf-8")
    assert "deck_camber_type" in js_ui and "one_way_left" in js_ui and "one_way_right" in js_ui and "deck_camber_pct" in js_ui

    js_3d = (REPO / "frontend" / "bridge_3d_viewer.js").read_text(encoding="utf-8")
    assert "deckCamberType" in js_3d and "girderOneWayLift" in js_3d and "deckCrossfallOff" in js_3d
