"""v6.73.0 (K-223 + K-224) Master v2 Universal Standard GAD & 100% Stage-1 Variable Binding Tests."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import ezdxf
import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from app.components.universal_standard_gad_parametric import (
    _CLEAN_METRIC_SCALES,
    build_complete_standard_gad_pack,
    build_standard_gad_spec,
)


def _dxf_texts(dxf_path: str | Path) -> str:
    doc = ezdxf.readfile(str(dxf_path))
    out: list[str] = []
    for e in doc.modelspace():
        t = e.dxftype()
        if t in ("TEXT", "DIMENSION"):
            out.append(e.dxf.text or "")
        elif t == "MTEXT":
            out.append(e.text or "")
    return "\n".join(out)


@pytest.mark.parametrize(
    "case_name,P,expect_substrs",
    [
        (
            "psc_1x45_open",
            {"type": "psci", "spans": 1, "total": 45.0, "W": 8.4, "cw": 7.5, "nG": 3, "foundAbut": "open", "FRL": 1552.568, "GL": 1546.803, "foot": 0},
            ["45000 C/C OF EXP. JOINT", "PRECAST PSC GIRDER", "PROPOSED FRL (m)", "OPEN FOOTING PLAN (ABUTMENT)", "DETAIL - 'A'"],
        ),
        (
            "tbeam_1x16p6_fp",
            {"type": "tbeam", "spans": 1, "total": 16.6, "W": 16.0, "cw": 11.0, "nG": 5, "foundAbut": "open", "FRL": 201.975, "HFL": 199.007, "GL": 197.117, "foot": 2, "footWOv": 1.5},
            ["16600 C/C OF EXP. JOINT", "16000 OVERALL DECK WIDTH", "11000 CARRIAGEWAY", "500+1500+500", "OPEN FOOTING PLAN (ABUTMENT)"],
        ),
        (
            "splate_3x36_pile",
            {"type": "splate", "spans": 3, "total": 108.0, "W": 12.0, "cw": 9.5, "nG": 4, "pier": "wall", "foundPier": "pile", "foundAbut": "pile", "FRL": 100.900, "GL": 94.820, "foot": 2},
            ["108000 C/C OF EXP. JOINT", "STEEL PLATE GIRDER", "PILE CAP PLAN (AT ABUTMENT)", "PILES 1000 DIA"],
        ),
        (
            "stress_psc_3x32_circ_pile",
            {"type": "psci", "spans": 3, "total": 96.0, "W": 12.5, "cw": 7.5, "nG": 4, "pier": "circ", "abut": "wall", "foundPier": "pile", "foundAbut": "pile", "foot": 2, "footWOv": 1.5},
            ["96000 C/C OF EXP. JOINT", "CIRCULAR COLUMN PIER", "PILE CAP PLAN (AT ABUTMENT)"],
        ),
        (
            "stress_tbeam_2x14_well_spill",
            {"type": "tbeam", "spans": 2, "total": 28.0, "W": 8.5, "cw": 7.5, "nG": 3, "pier": "wall", "abut": "spill", "foundPier": "well", "foundAbut": "open", "foot": 0},
            ["28000 C/C OF EXP. JOINT", "SPILL-THROUGH COLUMN ABUTMENT", "WELL FOUNDATION PLAN (AT PIER)", "WELL 6000 DIA"],
        ),
        (
            "stress_splate_2x48_cfort_raft_skew15",
            {"type": "splate", "spans": 2, "total": 96.0, "W": 15.0, "cw": 11.0, "nG": 5, "pier": "hammer", "abut": "cfort", "foundPier": "pile", "foundAbut": "raft", "skew": 15.0, "foot": 2},
            ["96000 C/C OF EXP. JOINT (SKEW 15 DEG)", "COUNTERFORT ABUTMENT", "HAMMERHEAD PIER", "PILE CAP PLAN (AT PIER)", "RAFT 12500"],
        ),
    ],
)
def test_all_3_types_and_3_stress_cases_zero_defects_and_clean_scales(tmp_path: Path, case_name: str, P: dict, expect_substrs: list[str]):
    res = build_complete_standard_gad_pack(tmp_path / case_name, app_P=P, render_previews=False)
    assert res["ok"] is True
    assert len(res["sheets"]) == 2
    all_txt = ""
    for sh in res["sheets"]:
        assert sh["dxf_audit_errors"] == 0, f"{case_name} {sh['sheet_id']} audit errors!"
        assert sh["text_oob"] == 0, f"{case_name} {sh['sheet_id']} text OOB!"
        txt = _dxf_texts(sh["dxf"])
        assert "ACTIVE GAD ITEMS" not in txt, "Software UI status leaked into CAD!"
        assert "PSC PSC" not in txt, "Double PSC typo leaked into CAD!"
        assert "1000000 DIA" not in txt and "1200000 DIA" not in txt, "Double-1000x pile dia unit bug!"
        scales = [int(m) for m in re.findall(r"SCALE\s+1:(\d+)", txt)]
        assert scales, "Every GAD sheet must display clean metric scales!"
        for sv in scales:
            assert sv in _CLEAN_METRIC_SCALES, f"Non-standard ugly scale 1:{sv} in {case_name}!"
        all_txt += "\n" + txt
    for sub in expect_substrs:
        assert sub in all_txt, f"Expected '{sub}' missing in {case_name} DXF!"


def test_k224_100pct_stage1_variable_binding_every_parameter_changes_dxf(tmp_path: Path):
    """Prove EVERY Stage-1 variable change updates spec & DXF 1:1 (ZERO hardcoded geometry!)."""
    base_P = {
        "type": "psci",
        "spans": 1,
        "total": 24.0,
        "W": 8.4,
        "cw": 7.5,
        "foot": 0,
        "pier": "wall",
        "abut": "wall",
        "foundPier": "open",
        "foundAbut": "open",
        "skew": 0.0,
        "FRL": 200.0,
        "GL": 193.0,
        "fckG": 45,
        "fckD": 35,
        "fckS": 30,
    }
    mod_P = {
        "type": "psci",
        "spans": 3,
        "total": 76.0,
        "spanX": [22.0, 32.0, 22.0],
        "W": 15.0,
        "cw": 10.5,
        "foot": 2,
        "footWOv": 1.5,
        "pier": "hammer",
        "abut": "cfort",
        "foundPier": "well",
        "foundAbut": "pile",
        "afD": 1.5,
        "wellD": 7.0,
        "skew": 12.0,
        "FRL": 218.5,
        "GL": 210.2,
        "fckG": 55,
        "fckD": 40,
        "fckS": 35,
    }
    r_base = build_complete_standard_gad_pack(tmp_path / "base", app_P=base_P, render_previews=False)
    r_mod = build_complete_standard_gad_pack(tmp_path / "mod", app_P=mod_P, render_previews=False)

    sb, sm = r_base["spec"], r_mod["spec"]
    assert sb["spans_mm"] == [24000]
    assert sm["spans_mm"] == [22000, 32000, 22000]
    assert sb["deck_w_mm"] == 8400 and sm["deck_w_mm"] == 15000
    assert sb["components"]["footpath"] is False and sm["components"]["footpath"] is True
    assert sb["abut_type"] == "wall" and sm["abut_type"] == "cfort"
    assert sb["pier_type"] == "wall" and sm["pier_type"] == "hammer"
    assert sb["found_abut"] == "open" and sm["found_abut"] == "pile"
    assert sb["found_pier"] == "open" and sm["found_pier"] == "well"
    assert sm["abut_pile_dia_mm"] == 1500
    assert sm["well_outer_d_mm"] == 7000
    assert sb["skew_deg"] == 0.0 and sm["skew_deg"] == 12.0
    assert sb["frl"] == 200.0 and sm["frl"] == 218.5
    assert sb["fck_g"] == 45 and sm["fck_g"] == 55

    txt_mod = _dxf_texts(r_mod["sheets"][0]["dxf"]) + "\n" + _dxf_texts(r_mod["sheets"][1]["dxf"])
    for needle in (
        "76000 C/C OF EXP. JOINT",
        "22000 (",
        "32000 (",
        "15000 OVERALL DECK WIDTH",
        "COUNTERFORT ABUTMENT",
        "HAMMERHEAD PIER",
        "WELL 7000 DIA",
        "PILES 1500 DIA",
        "SKEW 12 DEG",
        "218.500",
        "M55",
    ):
        assert needle in txt_mod, f"Modified Stage-1 variable '{needle}' did NOT propagate into Standard GAD DXF!"


def test_k224_real_stage1_res_and_geometry_3d_precedence():
    """Verify real Stage-1 res.S & geometry_3d override default assumptions cleanly."""
    spec = build_standard_gad_spec(
        app_P={"type": "psci", "spans": 2, "total": 60.0, "W": 11.5, "foot": 1},
        app_res={"S": {"nG": 4, "sp": 2.8, "h": 2.4, "ts": 0.25}},
        geometry_3d={"deck_w_mm": 11500, "girder_depth_mm": 2400},
    )
    assert spec["n_girders"] == 4
    assert spec["g_sp_mm"] == 2800
    assert spec["deck_t_mm"] == 250
    assert spec["components"]["footpath"] is True


def test_k224_fastapi_standard_gad_endpoint_binds_live_variables():
    """Verify HTTP /api/export/standard-gad/render binds Stage-1 P, res & geometry_3d cleanly."""
    from fastapi.testclient import TestClient
    from app.server import app

    client = TestClient(app)
    r = client.post(
        "/api/export/standard-gad/render",
        json={
            "P": {"type": "tbeam", "spans": 2, "total": 34.0, "W": 12.5, "foot": 2, "pier": "circ", "abut": "spill", "foundPier": "well", "foundAbut": "open", "skew": 10.0},
            "res": {"S": {"nG": 4, "sp": 3.0, "ts": 0.23}},
            "geometry_3d": {"deck_w_mm": 12500},
            "render_previews": False,
        },
    )
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True
    assert d["spec"]["spans_mm"] == [17000, 17000]
    assert d["spec"]["deck_w_mm"] == 12500
    assert d["spec"]["deck_t_mm"] == 230
    assert d["spec"]["pier_type"] == "circ"
    assert d["spec"]["abut_type"] == "spill"
    assert d["spec"]["found_pier"] == "well"
    assert d["spec"]["found_abut"] == "open"
    assert d["spec"]["skew_deg"] == 10.0
    assert len(d["sheets"]) == 2
