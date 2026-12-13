"""Regression & Reference-DXF Parity Suite for K-235 (v6.83.0):
Wall Pier, Hammerhead, Pier Cap & Pier Foundation Sizing across Standard GAD (SH-01 & SH-02),
Formal GFC (SH01 & SH02), Component GADs, 3D DXF, and Stage-1/3D Canonical Resolver.
"""
from __future__ import annotations

from pathlib import Path
import ezdxf
import pytest

from app.component_shape_settings import compute_auto_pier_wall_dims
from app.components.universal_standard_gad_parametric import (
    build_complete_standard_gad_pack,
    build_standard_gad_spec,
)
from app.components.pile_pier_parametric import build_pile_pier_spec
from app.parametric_gfc_context import extract_unified_gfc_context
from app.parametric_gfc_dxf_engine import build_parametric_sh01_gad1, build_parametric_sh02_gad2


def test_astra_reference_wall_pier_and_pg2_pile_cap_exact_parity():
    """01/02/05/13/14 ASTRA Composite Steel Reference Ground Truth:
    4 girders @ 2850 = 8550 mm, W = 12000 mm, T_pier = 1200 mm ->
      Pier Cap = 10550 (trans) x 2200 (long) mm
      Wall Pier = 600 + 9350 + 600 = 10550 mm (tip-to-tip flush under Pier Cap!)
      Pile Cap PG2 = 2x4 Ø1200 @ 3600 c/c + 750 edge = 5100 x 12300 mm!
    """
    dims = compute_auto_pier_wall_dims(
        bridge_type="splate",
        deck_w_mm=12000.0,
        cw_w_mm=10000.0,
        n_girders=4,
        g_sp_mm=2850.0,
        max_span_m=36.0,
        pier_type="wall",
        pier_t_mm=1200.0,
        pier_wall_cutwater="semicircular",
        found_pier="pile",
        pier_pile_dia_mm=1200.0,
        pier_brg_off_mm=500.0,
        ped_w_mm=1000.0,
        ped_l_mm=700.0,
    )
    assert dims["pier_t_mm"] == 1200
    assert dims["pier_cap_l_mm"] == 10550
    assert dims["pier_cap_w_mm"] == 2200
    assert dims["pier_wall_l_mm"] == 10550
    assert dims["pier_wall_nose_mm"] == 600
    assert dims["pier_wall_straight_mm"] == 9350
    assert dims["pier_pile_n_long"] == 2
    assert dims["pier_pile_n_trans"] == 4
    assert dims["pier_pc_l_mm"] == 5100
    assert dims["pier_pc_w_mm"] == 12300


def test_narrow_2lane_wall_pier_pg1_and_wide_footpath_cantilever_no_overstretch():
    """1) Narrow 2-lane W=8500 (4@2200=6600) produces exact PG1 5100 x 8700 (2x3 Ø1200) pile cap.
    2) Wide 2-footpath W=12000 (4@2400=7200) stops Wall Pier & Pier Cap at 9200 mm (supporting all
       girders + stoppers) instead of stretching 2.4 m out under cantilever footpaths to 11400 mm!
    """
    d_narrow = compute_auto_pier_wall_dims(
        bridge_type="psci",
        deck_w_mm=8500.0,
        cw_w_mm=7500.0,
        n_girders=4,
        g_sp_mm=2200.0,
        max_span_m=30.0,
        pier_type="wall",
        pier_t_mm=1200.0,
        found_pier="pile",
        pier_pile_dia_mm=1200.0,
    )
    assert 8000 <= d_narrow["pier_wall_l_mm"] <= 8150
    assert d_narrow["pier_pile_n_long"] == 2
    assert d_narrow["pier_pile_n_trans"] == 3
    assert d_narrow["pier_pc_l_mm"] == 5100
    assert d_narrow["pier_pc_w_mm"] == 8700
    assert d_narrow["pier_pc_w_mm"] >= d_narrow["pier_wall_l_mm"] + 550

    spec_fp = build_standard_gad_spec(
        app_P={
            "type": "psci",
            "L": 60.0,
            "nSpans": 2,
            "spans": [30.0, 30.0],
            "W": 12.0,
            "cw": 7.5,
            "foot": 2,
            "fpW": 1.5,
            "nG": 4,
            "gSp": 2.40,
            "pier": "wall",
            "found": "pile",
            "componentShapes": {"pier_type": "wall", "pier_wall_cutwater": "semicircular"},
        }
    )
    assert spec_fp["spans_mm"] == [30000, 30000]
    assert spec_fp["g_sp_mm"] == 2400
    assert spec_fp["pier_cap_l_mm"] == 9200
    assert spec_fp["pier_wall_l_mm"] == 9200
    assert spec_fp["pier_wall_straight_mm"] == 8000
    # Strictly inside deck width (does NOT stretch under 1.5m cantilever footpaths!)
    assert spec_fp["pier_wall_l_mm"] <= spec_fp["deck_w_mm"] - 2400
    # Strictly supports all 4 girders (outer span 7200) on full-thickness straight rectangular wall core!
    assert spec_fp["pier_wall_straight_mm"] >= 7200 + 700
    # Strictly enclosed inside Pier Pile Cap!
    assert spec_fp["pier_pc_w_mm"] >= spec_fp["pier_wall_l_mm"] + 600


def test_tbeam_reference_hammerhead_and_cutwater_tip_to_tip_invariance():
    """RCC T-Girder Reference Hammerhead (625 + 5000 + 625 = 6250 mm under cantilevered cap)
    and tip-to-tip invariance across semicircular / pointed / square cutwaters.
    """
    d_ham = compute_auto_pier_wall_dims(
        bridge_type="tbeam",
        deck_w_mm=12000.0,
        cw_w_mm=11000.0,
        n_girders=4,
        g_sp_mm=3000.0,
        max_span_m=24.6,
        pier_type="hammer",
        found_pier="open",
    )
    assert d_ham["pier_t_mm"] == 1250
    assert d_ham["pier_wall_l_mm"] == 6250
    assert d_ham["pier_wall_straight_mm"] == 5000
    assert d_ham["pier_cap_l_mm"] >= 10500
    assert d_ham["pier_pc_w_mm"] >= d_ham["pier_wall_l_mm"] + 1500

    lengths = set()
    for cw in ("semicircular", "pointed", "square"):
        d_cw = compute_auto_pier_wall_dims(
            bridge_type="splate",
            deck_w_mm=12000.0,
            n_girders=4,
            g_sp_mm=2850.0,
            pier_type="wall",
            pier_t_mm=1200.0,
            pier_wall_cutwater=cw,
            found_pier="pile",
        )
        assert d_cw["pier_wall_straight_mm"] + 2 * d_cw["pier_wall_nose_mm"] == d_cw["pier_wall_l_mm"]
        lengths.add(d_cw["pier_wall_l_mm"])
    assert len(lengths) == 1  # Tip-to-tip length is 100% invariant across cutwater styles!


def test_gad_sh01_sh02_and_gfc_sh01_sh02_dxf_audit_clean(tmp_path: Path):
    """Verify Standard GAD (SH-01 & SH-02), Formal GFC (SH01 & SH02), and Pile Pier spec
    build cleanly with 0 DXF audit errors and truthful Wall Pier dimension annotations.
    """
    P_test = {
        "type": "splate",
        "L": 72.0,
        "nSpans": 2,
        "W": 12.0,
        "cw": 10.0,
        "foot": 1,
        "nG": 4,
        "gSp": 2.85,
        "pier": "wall",
        "found": "pile",
        "pfD": 1.2,
        "skewDeg": 15.0,
        "componentShapes": {"pier_type": "wall", "pier_wall_cutwater": "semicircular"},
    }
    pack = build_complete_standard_gad_pack(tmp_path / "std_gad", app_P=P_test, render_previews=False)
    for sh in pack["sheets"]:
        assert sh.get("errors", 0) == 0
        doc = ezdxf.readfile(sh["dxf"])
        aud = doc.audit()
        assert len(aud.errors) == 0

    # Verify SH-02 texts & native DIMENSION annotations contain exact Wall Pier & Pile Cap dimensions (never old `13000` or `deck_w - 600` lie!)
    doc_sh2 = ezdxf.readfile(pack["sheets"][1]["dxf"])
    sh2_texts = " | ".join(
        (e.dxf.text if e.dxftype() in ("TEXT", "DIMENSION") else e.plain_text())
        for e in doc_sh2.modelspace()
        if e.dxftype() in ("TEXT", "MTEXT", "DIMENSION")
    )
    assert "WALL 10550 (600+9350+600) x 1200" in sh2_texts
    assert "12300" in sh2_texts
    assert "13000" not in sh2_texts

    # Verify Formal GFC SH01 & SH02 and Pile Pier spec parity
    ctx = extract_unified_gfc_context({"P": P_test}, skip_live_rebar_eval=True)
    assert ctx.pier_wall_t_mm == 1200
    assert ctx.pier_pile_n_trans == 4
    d_gfc1 = build_parametric_sh01_gad1(ctx)
    d_gfc2 = build_parametric_sh02_gad2(ctx)
    assert len(d_gfc1.doc.audit().errors) == 0
    assert len(d_gfc2.doc.audit().errors) == 0

    pp_spec = build_pile_pier_spec(
        app_P={"W": 12.0, "nG": 4, "gSpace": 2.85, "pier": "wall", "componentShapes": {"pier_wall_cutwater": "semicircular"}},
        app_res={"pier": {"fnd": {"Dp": 1.2}}},
    )
    assert pp_spec["W_pier_tot"] == 10550
    assert pp_spec["L_pier_straight"] == 9350
    assert pp_spec["W_pcap_TT"] == 12300
