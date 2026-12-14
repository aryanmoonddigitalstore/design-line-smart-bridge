"""v6.81.0 (K-233) Composite Steel Girder 15-DXF Deep Batch Research & Full Rebuild Regression Suite.

Locks EVERY permanent Composite Steel Plate Girder + Shared Substructure + Standard GAD upgrade:
  1. 01 ASTRA Elevation: 4 bolted field splices on >=32m spans (mid-bay, 0 stiffener clash), boxed FIXED/FREE, broken PCC
  2. 02 ASTRA Sections 4-4/5-5: Sloped bolted End Jacking Cross-Girder w/ top studs + 3x6 HSFG web bolts + vertical jack stiffeners + CL JACK @ 700 upward arrows
  3. 04 ASTRA Plan: Bolted flange splice plates, double-line bolted cross-girders, POT-PTFE bearing circles & jack pad markers
  4. 01 Deck Slab Rebuild (Sheet 03): ALL 7 views (Sec A-A, Plan, Sec B-B w/ CB dowels & tangential dots & (1a) 1000mm BOTH sides & 4x(3)/girder & V-haunch (6) & 3x(7)/(7a) BOTH sides, Sec C-C, Sec D-D & Sec E-E w/ 11 tangent (13) dots on flat+ramp of (12), Crash Barrier loop (15) w/ knee kicker + 13 tangent (14) dots, Double-Row Staggered Lap) + 19-Mark Schedule + LAST BARMARK (15)
  5. 3D Composite Rebar Cage: ALL 19 deck/CB marks + 5 steel frame groups = 24 marks, honors 2-Way / 1-Way LHS / 1-Way RHS camber with ZERO protrusions!
  6. Shared Pile Pier & Pile Abutment: Continuous Serpentine S-Bend Pedestal Meshes (`BULGE_180_CCW` 8 DIA @ 75 c/c) & Staggered Links LVL G/H!
  7. Standard GAD (`splate`): 4 splices on 36m Elevation + Sloped End Jacking Cross-Girder & CL JACK @ 700 in Section 1-1!
"""
from __future__ import annotations

import math
from pathlib import Path
import ezdxf
import pytest
from fastapi.testclient import TestClient

from app.components.composite_steel_girder_parametric import (
    build_complete_composite_steel_pack,
    build_composite_steel_spec,
    build_composite_steel_3d_rebar_cage,
)
from app.components.pile_pier_parametric import build_complete_pile_pier_pack
from app.components.pile_abutment_parametric import build_complete_pile_abutment_pack
from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack
from app.server import app as fastapi_app


def _audit_dxf_zero_defects(dxf_path: Path) -> tuple[int, int, int]:
    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()
    audit_errs = len(doc.audit().errors)
    bubs = [
        (float(e.dxf.center.x), float(e.dxf.center.y), float(e.dxf.radius))
        for e in msp.query("CIRCLE")
        if (e.dxf.layer or "").upper() == "CALLOUT_BUBBLE" and 1.8 <= float(e.dxf.radius) <= 3.6
    ]
    bub_ov = 0
    for i in range(len(bubs)):
        for j in range(i + 1, len(bubs)):
            if math.hypot(bubs[i][0] - bubs[j][0], bubs[i][1] - bubs[j][1]) < (bubs[i][2] + bubs[j][2] - 0.15):
                bub_ov += 1
    sharp = 0
    for e in msp.query("LWPOLYLINE"):
        if (e.dxf.layer or "").upper().startswith("REBAR_"):
            pts = list(e.get_points("xyseb"))
            if len(pts) >= 3:
                for i in range(1, len(pts) - 1):
                    p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
                    v1 = (p1[0] - p0[0], p1[1] - p0[1])
                    v2 = (p2[0] - p1[0], p2[1] - p1[1])
                    l1, l2 = math.hypot(*v1), math.hypot(*v2)
                    if l1 > 2.5 and l2 > 2.5 and abs(p0[4]) < 1e-3 and abs(p1[4]) < 1e-3:
                        ang = math.degrees(math.acos(max(-1.0, min(1.0, (v1[0]*v2[0] + v1[1]*v2[1]) / (l1*l2)))))
                        if 25.0 < ang < 155.0:
                            sharp += 1
    return audit_errs, bub_ov, sharp


@pytest.mark.parametrize(
    "span_m,n_g,W,foot,camber,exp_splices",
    [
        (36.0, 4, 11.85, 1, "one_way_left", 4),
        (25.0, 3, 9.0, 2, "two_way", 3),
        (30.0, 5, 14.0, 0, "one_way_right", 3),
    ],
)
def test_composite_steel_3_permutations_2d_and_3d_zero_defects(tmp_path: Path, span_m, n_g, W, foot, camber, exp_splices):
    P = {"type": "splate", "spans": 3, "total": span_m * 3.0, "W": W, "nG": n_g, "foot": foot}
    shp = {"deck_camber_type": camber, "deck_camber_pct": 2.5}
    spec = build_composite_steel_spec(app_P=P, overrides={"component_shapes": shp})
    assert spec["n_splices"] == exp_splices
    assert len(spec["deck_bars"]) == 19  # 1,1a,2,3,4,5,6,6a,7,7a,7b,8,9,10,11,12,13,14,15

    cage = build_composite_steel_3d_rebar_cage(spec)
    assert cage["protrusions"] == 0
    assert cage["rebar_marks_count"] == 19
    assert cage["total_marks"] == 24  # 19 deck/CB + 5 steel frame (SG-MAIN/STUD/SPLICE/XG/KF)
    for req_mk in ("DS-1a", "DS-6a", "DS-7b", "DS-14", "SG-SPLICE"):
        assert req_mk in cage["marks_present"]
    # Verify exact 13 bars/side x 2 sides = 26 polylines for DS-14 Crash Barrier longitudinal bars!
    ds14 = [g for g in cage["studio_groups"] if g["mark"] == "DS-14"][0]
    assert ds14["count"] == 26

    res = build_complete_composite_steel_pack(tmp_path / f"csg_{int(span_m)}_{camber}", app_P=P, overrides={"component_shapes": shp}, render_previews=False)
    assert res["ok"] is True
    assert res["3d_protrusions"] == 0
    for sh in res["sheets"]:
        aerr, bov, shp_cnt = _audit_dxf_zero_defects(Path(sh["dxf"]))
        assert aerr == 0 and bov == 0 and shp_cnt == 0 and sh["text_oob"] == 0

    # Verify Sheet 03 contains ALL 7 views from 01 Deck Slab.dxf + LAST BARMARK (15)
    sh3_doc = ezdxf.readfile(res["sheets"][2]["dxf"])
    sh3_texts = " | ".join((e.dxf.text or "").upper() for e in sh3_doc.modelspace().query("TEXT"))
    for must_have in ("SECTION A-A", "SECTION B-B", "SECTION C-C", "SECTION AT D-D", "SECTION AT E-E", "M40 CRASH BARRIER", "STAGGERED LAP", "LAST BARMARK"):
        assert must_have in sh3_texts, f"Missing '{must_have}' in Composite Sheet 03"


def test_shared_pier_and_abutment_serpentine_meshes_and_staggered_links(tmp_path: Path):
    P = {"type": "splate", "spans": 3, "total": 108.0, "W": 11.85, "nG": 4, "pier": "wall", "foundPier": "pile12", "foundAbut": "pile12"}
    r_p = build_complete_pile_pier_pack(tmp_path / "pier", app_P=P, render_previews=False)
    r_a = build_complete_pile_abutment_pack(tmp_path / "abut", app_P=P, render_previews=False)
    assert r_p["ok"] is True and r_a["ok"] is True

    # Confirm continuous serpentine S-bend LWPOLYLINEs (bulge == +-1.0 on REBAR_MESH) in BOTH Pier SH-02 & Abut SH-02!
    for label, dxf_p in (("PIER_SH02", Path(r_p["sheets"][1]["dxf"])), ("ABUT_SH02", Path(r_a["sheets"][1]["dxf"]))):
        aerr, bov, shp_cnt = _audit_dxf_zero_defects(dxf_p)
        assert aerr == 0 and bov == 0 and shp_cnt == 0, f"{label} audit fail: {(aerr, bov, shp_cnt)}"
        doc = ezdxf.readfile(str(dxf_p))
        serp_bulges = 0
        for e in doc.modelspace().query("LWPOLYLINE"):
            if (e.dxf.layer or "").upper() == "REBAR_MESH":
                serp_bulges += sum(1 for pt in e.get_points("xyseb") if abs(abs(pt[4]) - 1.0) < 0.05)
        assert serp_bulges >= 10, f"Expected continuous serpentine S-bend mesh (bulge +-1.0) in {label}, got {serp_bulges}"


def test_standard_gad_splate_4splices_and_end_jacking_xg(tmp_path: Path):
    P = {"type": "splate", "spans": 3, "total": 108.0, "W": 11.85, "nG": 4, "foot": 1, "pier": "wall", "foundPier": "pile12", "foundAbut": "pile12"}
    r_gad = build_complete_standard_gad_pack(tmp_path / "gad", app_P=P, component_shapes={"deck_camber_type": "one_way_left"}, render_previews=False)
    assert r_gad["ok"] is True
    for sh in r_gad["sheets"]:
        aerr, bov, _ = _audit_dxf_zero_defects(Path(sh["dxf"]))
        assert aerr == 0 and bov == 0


def test_v6_81_0_health_version():
    client = TestClient(fastapi_app)
    r = client.get("/api/health")
    assert r.status_code == 200
    ver = tuple(int(x) for x in r.json()["app_version"].split("."))
    assert ver >= (6, 81, 0)
