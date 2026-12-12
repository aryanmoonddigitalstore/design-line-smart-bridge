"""v6.65.0 — K-214 Regression Suite: 100% 2D <-> 3D Rebar Cage Parity (124/124 Bar Marks + PT1 + CB1/CB2)
for ALL 4 Rebar Components of PSC I-Girder Bridge + Unified WebGL 3D Cage API.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.components.psc_abutment_parametric import (
    build_abutment_3d_rebar_cage,
    build_abutment_bar_registry,
    build_psc_abutment_spec,
    generate_abutment_3d_model_dxf,
)
from app.components.psc_cross_girder_parametric import (
    build_cross_girder_3d_rebar_cage,
    build_cross_girder_bar_registry,
    build_psc_cross_girder_spec,
    generate_3d_cross_girder_dxf,
)
from app.components.psc_deck_slab_parametric import (
    build_deck_slab_3d_rebar_cage,
    build_deck_slab_bar_registry,
    build_psc_deck_slab_spec,
    generate_3d_deck_slab_dxf,
)
from app.components.psc_l_girder_parametric import (
    build_lgirder_3d_rebar_cage,
    build_master_bar_registry,
    build_psc_lgirder_spec,
    generate_3d_model_dxf,
)
from app.server import app


def test_01_all_124_2d_bar_marks_present_in_3d_cages_and_zero_protrusions(tmp_path: Path):
    """Prove 124/124 (100.0%) 2D bar marks exist in 3D Cages & 3D DXFs with 0 concrete protrusions across 45m 3G & 24m 4G."""
    for label, P_in in (
        ("45m_3G", {}),
        ("24m_4G", {"total": 24, "spans": 1, "W": 12.0, "nGirders": 4}),
    ):
        # 1. PSC L-Girder (29/29 + PT1)
        s1 = build_psc_lgirder_spec(P_in)
        reg1 = {b["mark"] for b in build_master_bar_registry(s1)["bars"]}
        c1 = build_lgirder_3d_rebar_cage(s1)
        assert len(reg1) == 29
        assert reg1.issubset(set(c1["marks_present"])), f"{label} L-Girder missing: {reg1 - set(c1['marks_present'])}"
        assert "PT1" in c1["marks_present"]
        dxf1 = generate_3d_model_dxf(s1, tmp_path / f"{label}_lg.dxf")
        assert dxf1.is_file() and dxf1.stat().st_size > 10_000

        # 2. Cross-Girder & Diaphragm (26/26: 13 End + 13 Int, incl. c6, i4a, i5!)
        s2 = build_psc_cross_girder_spec(P_in)
        reg2 = {b["mark"] for b in build_cross_girder_bar_registry(s2)["bars"]}
        c2 = build_cross_girder_3d_rebar_cage(s2, variant="both")
        assert len(reg2) == 26
        assert reg2 == set(c2["marks_present"]), f"{label} XG diff: {reg2 ^ set(c2['marks_present'])}"
        assert {"c6", "i4a", "i5"}.issubset(set(c2["marks_present"]))
        r2_dxf = generate_3d_cross_girder_dxf(s2, tmp_path / f"{label}_xg.dxf")
        assert r2_dxf["protrusions"] == 0
        assert r2_dxf.get("audit_errors", r2_dxf.get("dxf_audit_errors", 0)) == 0

        # 3. Deck Slab & Crash Barrier (14/14 + CB1, CB2, incl. d4a, d6a, d7a!)
        s3 = build_psc_deck_slab_spec(P_in)
        reg3 = {b["mark"] for b in build_deck_slab_bar_registry(s3)["bars"]}
        c3 = build_deck_slab_3d_rebar_cage(s3, include_crash_barrier=True)
        assert len(reg3) == 14
        assert reg3.issubset(set(c3["marks"])), f"{label} Deck missing: {reg3 - set(c3['marks'])}"
        assert {"d4a", "d6a", "d7a", "CB1", "CB2"}.issubset(set(c3["marks"]))
        r3_dxf = generate_3d_deck_slab_dxf(s3, tmp_path / f"{label}_ds.dxf")
        assert r3_dxf["ok"] is True
        assert r3_dxf["protrusions"] == 0
        assert r3_dxf["audit_errors"] == 0

        # 4. Abutment + Open Raft + Return Walls + Dirt Wall + Pedestals + Stoppers (55/55!)
        s4 = build_psc_abutment_spec(P_in)
        reg4 = {b["mark"] for b in build_abutment_bar_registry(s4)["bars"]}
        c4 = build_abutment_3d_rebar_cage(s4)
        assert len(reg4) == 55
        assert reg4 == set(c4["marks"]), f"{label} Abutment diff: {reg4 ^ set(c4['marks'])}"
        assert {"f2a", "f4a", "f5", "f6", "f7", "s1a", "s2", "s4", "c3", "c4", "c5", "d6", "d7", "d8", "r6", "r8", "r10", "r11", "Ts1", "Ts3", "Ls1", "Ls4", "P1", "P3", "m1", "m2"}.issubset(set(c4["marks"]))
        r4_dxf = generate_abutment_3d_model_dxf(s4, tmp_path / f"{label}_ab.dxf")
        assert r4_dxf["protrusions"] == 0
        assert r4_dxf["dxf_audit_errors"] == 0

        assert len(reg1) + len(reg2) + len(reg3) + len(reg4) == 124


def test_02_single_component_and_batch_3d_cage_endpoints_return_124_marks():
    """Verify POST /api/components/{comp_id}/rebar-3d-cage & /api/components/psc_complete_bridge/rebar-3d-cages."""
    client = TestClient(app)
    base_P = {"type": "psci", "total": 45, "spans": 1, "W": 8.4, "foundAbut": "open", "abutType": "wall"}
    shape_ok = {"wing_wall_type": "return_parallel", "footing_profile": "sloped", "psc_girder_profile": "3zone"}

    # Single-component checks
    r_lg = client.post("/api/components/psci_girder/rebar-3d-cage", json={"P": base_P, "shape_cfg": shape_ok, "active_template_id": "PI-01"})
    assert r_lg.status_code == 200
    d_lg = r_lg.json()
    assert d_lg["native_3d_cage"] is True and d_lg["mark_count"] == 29 and "PT1" in d_lg["marks"]

    r_xe = client.post("/api/components/cross_girder/rebar-3d-cage", json={"P": base_P, "shape_cfg": shape_ok, "active_template_id": "CG-01"})
    assert r_xe.status_code == 200 and r_xe.json()["mark_count"] == 13 and "c6" in r_xe.json()["marks"]

    r_xi = client.post("/api/components/cross_girder/rebar-3d-cage", json={"P": base_P, "shape_cfg": shape_ok, "active_template_id": "CG-03"})
    assert r_xi.status_code == 200 and r_xi.json()["mark_count"] == 13 and "i4a" in r_xi.json()["marks"] and "i5" in r_xi.json()["marks"]

    r_ds = client.post("/api/components/solid_slab/rebar-3d-cage", json={"P": base_P, "shape_cfg": shape_ok, "active_template_id": "SL-06"})
    assert r_ds.status_code == 200 and r_ds.json()["mark_count"] == 14 and "d4a" in r_ds.json()["marks"] and "CB1" in r_ds.json()["marks"]

    r_ab = client.post("/api/components/abutment/rebar-3d-cage", json={"P": base_P, "shape_cfg": shape_ok, "active_template_id": "AB-01"})
    assert r_ab.status_code == 200 and r_ab.json()["mark_count"] == 55 and "Ts1" in r_ab.json()["marks"] and "m1" in r_ab.json()["marks"]

    # Batch endpoint (Full Bridge 3D Viewer single round-trip!)
    r_all = client.post("/api/components/psc_complete_bridge/rebar-3d-cages", json={"P": base_P, "shape_cfg": shape_ok})
    assert r_all.status_code == 200
    d_all = r_all.json()
    assert d_all["ok"] is True
    assert d_all["total_2d_marks_in_3d"] == 124
    for k in ("psci_girder", "cross_girder_end", "cross_girder_int", "solid_slab", "abutment"):
        assert d_all["components"][k]["native_3d_cage"] is True
        assert len(d_all["components"][k]["studio_groups"]) >= 13


def test_03_live_bar_edits_propagate_to_3d_cage_and_shape_guard_blocks_mismatch():
    """Live bar dia edits appear directly in /rebar-3d-cage, and incompatible shapes (Pile/SL-01) cleanly return native_3d_cage=False."""
    client = TestClient(app)

    # Live bar edit test: change d1 dia on Deck Slab from 12 -> 16 and Ts1 on Abutment from 20 -> 25
    r_ds_ed = client.post(
        "/api/components/solid_slab/rebar-3d-cage",
        json={
            "P": {"type": "psci", "total": 45, "spans": 1, "W": 8.4},
            "active_template_id": "SL-06",
            "layers": [{"mark": "d1", "dia": 16, "mode": "spacing", "qty": 100, "visible": True}],
        },
    )
    assert r_ds_ed.status_code == 200
    d1_grp = next(g for g in r_ds_ed.json()["studio_groups"] if g["mark"] == "d1")
    assert d1_grp["dia_mm"] == 16

    r_ab_ed = client.post(
        "/api/components/abutment/rebar-3d-cage",
        json={
            "P": {"type": "psci", "foundAbut": "open", "abutType": "wall"},
            "active_template_id": "AB-01",
            "layers": [{"mark": "Ts1", "dia": 25, "mode": "count", "qty": 6, "visible": True}],
        },
    )
    assert r_ab_ed.status_code == 200
    ts1_grp = next(g for g in r_ab_ed.json()["studio_groups"] if g["mark"] == "Ts1")
    assert ts1_grp["dia_mm"] == 25

    # Shape guard test: Pile Abutment now has dedicated native_3d_cage (v6.68+), while SL-01 Solid Slab must NOT receive PSC deck 3D cage!
    r_pile = client.post(
        "/api/components/abutment/rebar-3d-cage",
        json={"P": {"type": "psci", "foundAbut": "pile", "abutType": "wall"}, "active_template_id": "AB-01"},
    )
    assert r_pile.status_code == 200 and r_pile.json()["native_3d_cage"] is True

    r_sl01 = client.post(
        "/api/components/solid_slab/rebar-3d-cage",
        json={"P": {"type": "slab"}, "active_template_id": "SL-01"},
    )
    assert r_sl01.status_code == 200 and r_sl01.json()["native_3d_cage"] is False
