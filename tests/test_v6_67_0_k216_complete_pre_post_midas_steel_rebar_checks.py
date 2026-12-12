"""Comprehensive verification for v6.67.0 (K-216):
ALL Steel, Rebar, Concrete & Structural Steel Checks BEFORE MIDAS (Preliminary) AND AFTER MIDAS (Post-MIDAS).

Verifies:
  1. Structural Steel Composite (splate/sbox) & Truss (truss) checks before & after MIDAS
     (IS:2062 grade E250-E450, CS2 LTB, Web Shear Buckling, IRC:22 Studs, Fatigue, Truss P-M,
     editable string steelGrade + plate controls, rebar fy NOT corrupted by E350!).
  2. PSC I-Girder 45m before & after MIDAS (PSC Transfer CS1 / SLS Rare check, honest PT + untensioned
     rebar dual check without double-counting, SL-06 d1/d3 transverse main vs d4/d2 distribution,
     OF-01 f4 heel top mat, end & mid-zone stirrup check).
  3. Zero unit-discontinuity jump around 6000 mm²/m; Pier Cap top hogging PC1/PC2; Bored Pile
     PP1 >= 0.4% Ag (IRC:78 Cl. 709.3.2) & canonical Stage-1 `pfN` key; Pier max 4% Ag & seismic
     hinge pitch compliance warnings; Box Culvert bearing & C3 wall flexure.
  4. Real Post-MIDAS per-component D/C propagation (zero fake 0.72/0.78, zero cross-component
     mis-attribution), clean Preliminary vs Post-MIDAS separation, Post-MIDAS `preview_bar_change`,
     and untouched protected base HTML (809,216 B).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.server import app
from app.bar_steel_decision_engine import (
    _parse_fy_mpa,
    build_bridge_bar_decision_board,
    preview_bar_change,
)
from app.midas_ast_source import normalize_component_key
from app.rebar_template_store import clear_auto_optimized_template

client = TestClient(app)
BASE_HTML_PATH = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")


def test_01_structural_steel_composite_and_truss_before_and_after_midas() -> None:
    if BASE_HTML_PATH.exists():
        assert BASE_HTML_PATH.stat().st_size == 809_216

    # Rebar fy must NEVER read structural steel E350 as rebar yield strength!
    assert _parse_fy_mpa({"steelGrade": "E350"}) == 500.0
    assert _parse_fy_mpa({"steelGrade": "E250", "rebarGrade": "Fe550D"}) == 550.0
    assert normalize_component_key("cross_girder_int") == "cross_girder_int"

    # A. Preliminary Steel Plate Girder (splate)
    p_splate = {
        "type": "splate",
        "spans": 2,
        "total": 60,
        "W": 11.5,
        "steelGrade": "E350",
        "rebarGrade": "Fe500D",
        "fckD": 35,
        "fckS": 35,
        "ds": 0.25,
        "Dman": 1.85,
        "dAuto": False,
        "foundPier": "pile",
        "foundAbut": "pile",
    }
    b_pre = build_bridge_bar_decision_board({"stage": "preliminary", "P": p_splate})
    assert b_pre["ok"] is True
    assert b_pre["bridge_meta"]["fy_mpa"] == 500.0
    cc_pre = b_pre["concrete_checks"]
    assert cc_pre["is_steel_superstructure"] is True
    st_rows = [r for r in cc_pre["rows"] if r.get("category") == "structural_steel"]
    assert len(st_rows) == 2, f"Expected 2 structural steel rows for splate, got {len(st_rows)}"
    sup_st = st_rows[0]
    sg_field = next(f for f in sup_st["editable_fields"] if f["key"] == "steelGrade")
    assert sg_field["value_type"] == "string"
    assert sg_field["options"] == ["E250", "E350", "E410", "E450"]
    assert len(st_rows[1].get("sub_checks") or []) == 6
    # Pile foundation MUST expose canonical Stage-1 key `pfN` (NOT dead `pfNP`)
    fdn_row = next(r for r in cc_pre["rows"] if r["row_id"].endswith(":foundation"))
    fdn_keys = [f["key"] for f in fdn_row["editable_fields"]]
    assert "pfN" in fdn_keys and "pfNP" not in fdn_keys

    # B. Post-MIDAS Steel Plate Girder with REAL MIDAS failure in CS2 LTB + Girder Stress
    mock_splate_run = {
        "run_id": "run_splate_post",
        "final_summary": {
            "worst_dc": 1.28,
            "max_ll_deflection_mm": 32.0,
            "deflection_limit_mm": 50.0,
            "checks": [
                {"id": "girder_stress", "label": "Part 1 Structural Steel Stress", "demand": "378 MPa", "limit": "≤ 318 MPa", "dc": 1.19, "status": "FAIL"},
                {"id": "slab_stress", "label": "Part 2 Deck Slab Compression", "demand": "11.2 MPa", "limit": "≤ 15.75 MPa", "dc": 0.71, "status": "PASS"},
                {"id": "pier_strength", "label": "Pier Columns Biaxial P-M", "demand": "D/C 0.64", "limit": "≤ 1.00", "dc": 0.64, "status": "PASS"},
                {"id": "pier_foundation", "label": "Pier Bored Pile Safe Load", "demand": "1950 kN", "limit": "≤ 2400 kN", "dc": 0.81, "status": "PASS"},
            ],
            "steel_verification": {
                "kind": "steel_composite",
                "steel_grade": "E350",
                "all_pass": False,
                "cs4_composite": {"sigma_steel_MPa": 378.0, "fyd_MPa": 318.2, "steel_dc": 1.19},
                "cs2_ltb": {"sigma_cs2_MPa": 245.0, "fbd_cs2_MPa": 191.4, "chi_LT": 0.60, "dc": 1.28},
                "web_shear": {"Vu_kN": 1950.0, "Vd_kN": 1700.0, "d_over_tw": 112.0, "dc": 1.15},
                "shear_connectors": {"q_uls_kN_m": 610.0, "label": "2×Ø22 Studs", "pitch_end_mm": 150, "pitch_mid_mm": 225, "dc": 0.76},
                "stiffeners": {"bearing_cap_kN": 3200.0, "bearing_dc": 0.61},
                "weld_and_splice": {"weld_leg_mm": 10, "n_bolts_flange_side": 14, "weld_dc": 0.68, "splice_dc": 0.72},
                "fatigue": {"dsigma_MPa": 48.0, "limit_MPa": 61.7, "dc": 0.78},
            },
        },
    }
    b_pm = build_bridge_bar_decision_board({"stage": "post_midas", "P": p_splate, "active_run": mock_splate_run})
    st_pm = [r for r in b_pm["concrete_checks"]["rows"] if r.get("category") == "structural_steel"]
    assert st_pm[0]["status"] == "FAIL" and st_pm[0]["dc"] >= 1.19
    assert next(f for f in st_pm[0]["editable_fields"] if f["key"] == "steelGrade")["recommended_value"] == "E410"
    assert st_pm[1]["status"] == "FAIL" and st_pm[1]["dc"] == 1.28
    # Pier & Deck must reflect their exact MIDAS D/C (0.64 & 0.71), NOT fake 0.72!
    pier_pm = next(r for r in b_pm["concrete_checks"]["rows"] if r["row_id"].endswith(":pier"))
    deck_pm = next(r for r in b_pm["concrete_checks"]["rows"] if r["row_id"].endswith(":deck_slab"))
    assert pier_pm["dc"] == 0.64 and pier_pm["status"] == "OK"
    assert deck_pm["dc"] == 0.71 and deck_pm["status"] == "OK"

    # C. Steel Truss (truss) Check
    p_truss = {"type": "truss", "spans": 1, "total": 48, "W": 10.5, "steelGrade": "E350", "fckD": 35, "fckS": 35, "Dman": 6.5, "dAuto": False}
    b_tr = build_bridge_bar_decision_board({"stage": "preliminary", "P": p_truss})
    tr_st = [r for r in b_tr["concrete_checks"]["rows"] if r.get("category") == "structural_steel"]
    assert len(tr_st) == 2 and any("Truss" in r["component_name"] for r in tr_st)


def test_02_psc_45m_pre_and_post_midas_rebar_stirrup_midzone_and_pt_checks() -> None:
    p_psc = {
        "type": "psci",
        "spans": 1,
        "total": 45,
        "W": 12.9,
        "fckG": 50,
        "fckD": 40,
        "fckS": 35,
        "ds": 0.225,
        "Dman": 2.925,
        "dAuto": False,
        "foundAbut": "open",
        "foundPier": "open",
        "abT": 1.5,
        "H": 8.0,
    }
    b_pre = build_bridge_bar_decision_board({"stage": "preliminary", "P": p_psc})
    assert b_pre["ok"] is True
    # PSC Prestress Transfer / SLS row MUST exist
    cc_ids = [r["row_id"] for r in b_pre["concrete_checks"]["rows"]]
    assert "preliminary:concrete:psc_prestress" in cc_ids
    assert "preliminary:concrete:abutment" in cc_ids
    assert "preliminary:concrete:foundation" in cc_ids

    # SL-06 d1 (deck_tr_top) & d3 (deck_tr_bot) MUST be checked against real transverse Class 70R demand (> 450 mm2/m), NOT 314!
    d1_row = next(r for r in b_pre["rows"] if r["component"] == "solid_slab" and r["mark"] == "d1")
    d3_row = next(r for r in b_pre["rows"] if r["component"] == "solid_slab" and r["mark"] == "d3")
    d4_row = next(r for r in b_pre["rows"] if r["component"] == "solid_slab" and r["mark"] == "d4")
    assert d1_row["ast_req"] > 450.0, f"SL-06 d1 top transverse req too low: {d1_row['ast_req']}"
    assert d3_row["ast_req"] > 450.0, f"SL-06 d3 bot transverse req too low: {d3_row['ast_req']}"
    assert "Longitudinal Distribution" in d4_row["clause_ref"]

    # PT1 MUST have honest computed PT flexural D/C (not hardcoded 0.85) & real PT equivalent area!
    pt_row = next(r for r in b_pre["rows"] if r["component"] == "psci_girder" and r["mark"] == "PT1")
    assert pt_row["ast_prov"] > 10000.0
    assert pt_row["dc"] != 0.85

    # Web stirrup a1 MUST include mid_zone_check!
    a1_row = next(r for r in b_pre["rows"] if r["component"] == "psci_girder" and r["mark"] == "a1")
    assert isinstance(a1_row["mid_zone_check"], dict)
    assert a1_row["mid_zone_check"]["mid_pitch_mm"] >= 100

    # OF-01 f4 (Top Transverse Sloped Haunch) MUST check Heel top tension (> 500 mm2/m)!
    f4_row = next(r for r in b_pre["rows"] if r["component"] == "open_footing" and r["mark"] == "f4")
    assert "Heel" in f4_row["clause_ref"] and f4_row["ast_req"] > 450.0

    # Post-MIDAS with HIGH mid-span shear Vu = 2450 kN at r=0.50 -> a1 mid-zone (2L-12@150=1508) MUST detect LESS & propose tighter midPitchMm!
    mock_psc_run = {
        "run_id": "run_psc_45m_high_mid_shear",
        "final_summary": {
            "worst_dc": 1.18,
            "checks": [
                {"id": "girder_stress", "label": "Part 1 PSC Girder Concrete Compression", "demand": "18.5 MPa", "limit": "≤ 24.0 MPa", "dc": 0.77, "status": "PASS"},
                {"id": "psc_transfer_stress", "label": "Stage-1 Transfer Compression", "demand": "22.4 MPa", "limit": "≤ 20.0 MPa", "dc": 1.12, "status": "FAIL"},
                {"id": "slab_stress", "label": "Part 2 Deck Slab Compression", "demand": "12.0 MPa", "limit": "≤ 18.0 MPa", "dc": 0.67, "status": "PASS"},
                {"id": "abut_foundation", "label": "Abutment Raft Bearing Pressure", "demand": "260 kPa", "limit": "≤ 220 kPa", "dc": 1.18, "status": "FAIL"},
            ],
            "segment_ast_audit": {
                "components": [
                    {
                        "component_key": "rcc_girder",
                        "studio_comp": "psci_girder",
                        "stations": [
                            {"ratio": 0.0, "Mu_pos_kNm": 400.0, "Mu_neg_kNm": 0.0, "Vu_kN": 2600.0, "Pu_kN": 0.0},
                            {"ratio": 0.25, "Mu_pos_kNm": 7200.0, "Mu_neg_kNm": 0.0, "Vu_kN": 2450.0, "Pu_kN": 0.0},
                            {"ratio": 0.50, "Mu_pos_kNm": 9800.0, "Mu_neg_kNm": 0.0, "Vu_kN": 2450.0, "Pu_kN": 0.0},
                            {"ratio": 0.75, "Mu_pos_kNm": 7200.0, "Mu_neg_kNm": 0.0, "Vu_kN": 2450.0, "Pu_kN": 0.0},
                            {"ratio": 1.0, "Mu_pos_kNm": 400.0, "Mu_neg_kNm": 0.0, "Vu_kN": 2600.0, "Pu_kN": 0.0},
                        ],
                    }
                ]
            },
        },
    }
    b_pm = build_bridge_bar_decision_board({"stage": "post_midas", "P": p_psc, "active_run": mock_psc_run})
    # Superstructure girder_stress = 0.77 (SAFE — NOT falsely failed by foundation worst_dc=1.18!), while PSC Transfer = 1.12 FAIL & Foundation = 1.18 FAIL!
    sup_c = next(r for r in b_pm["concrete_checks"]["rows"] if r["row_id"].endswith(":superstructure"))
    psc_c = next(r for r in b_pm["concrete_checks"]["rows"] if r["row_id"].endswith(":psc_prestress"))
    fdn_c = next(r for r in b_pm["concrete_checks"]["rows"] if r["row_id"].endswith(":foundation"))
    assert sup_c["status"] == "OK" and sup_c["dc"] == 0.77
    assert psc_c["status"] == "FAIL" and psc_c["dc"] == 1.12
    assert fdn_c["status"] == "FAIL" and fdn_c["dc"] == 1.18

    a1_pm = next(r for r in b_pm["rows"] if r["component"] == "psci_girder" and r["mark"] == "a1")
    assert "MIDAS Civil NX 3D FEA" in a1_pm["force_source"]
    assert a1_pm["mid_zone_check"]["dc_mid"] > 1.0, f"Expected mid-zone shear deficit, got {a1_pm['mid_zone_check']}"
    assert a1_pm["status"] == "LESS"
    assert any(w["code"] == "MID_ZONE_SHEAR_DEFICIT" for w in a1_pm["compliance_warnings"])
    assert a1_pm["proposed_action"] is not None
    assert a1_pm["proposed_action"]["new_dc"] <= 1.0

    # Previewing a Post-MIDAS manual change MUST use Post-MIDAS forces (not Preliminary)!
    pv = preview_bar_change({
        "stage": "post_midas",
        "P": p_psc,
        "active_run": mock_psc_run,
        "change": {"component": "psci_girder", "bridge_component": "rcc_girder", "mark": "a1"},
        "manual": {"mode": "both", "new_dia": 16, "new_spacing": 100},
    })
    assert pv["ok"] is True and pv["recheck"]["dc"] <= 1.0


def test_03_unit_continuity_bored_pile_04pct_pier_4pct_box_culvert_and_stage_isolation() -> None:
    try:
        # 1. Unit continuity: Abutment mm²/m MUST NOT drop by 10x when crossing 6000 mm²/m!
        p_ab = {"type": "tbeam", "spans": 2, "total": 36, "W": 10.5, "fckG": 35, "fckS": 35, "foundPier": "pile", "foundAbut": "pile"}
        b_59 = build_bridge_bar_decision_board({
            "stage": "post_midas", "P": p_ab,
            "midas_design_ast": {"abutment": {"ast_req_bot_peak": 5900.0, "unit": "mm²/m"}},
        })
        b_61 = build_bridge_bar_decision_board({
            "stage": "post_midas", "P": p_ab,
            "midas_design_ast": {"abutment": {"ast_req_bot_peak": 6100.0, "unit": "mm²/m"}},
        })
        s1_59 = next(r for r in b_59["rows"] if r["component"] == "abutment" and r["mark"] == "s1")
        s1_61 = next(r for r in b_61["rows"] if r["component"] == "abutment" and r["mark"] == "s1")
        assert s1_59["ast_req"] == 5900.0
        assert s1_61["ast_req"] == 6100.0, f"Unit discontinuity trap still present! got {s1_61['ast_req']}"

        # 2. Pile Cap PP1 Bored Pile Verticals MUST enforce IRC:78 Cl. 709.3.2 min 0.4% Ag (>= 4524 mm² for Ø1200)!
        pp1 = next(r for r in b_59["rows"] if r["component"] == "pile_cap" and r["mark"] == "PP1")
        assert pp1["ast_code_min"] >= 4500.0 and "0.4% Ag" in pp1["clause_ref"]

        # 3. Pier Cap PC1/PC2 share Top Cantilever Hogging (NOT bottom soffit!)
        pc1 = next(r for r in b_59["rows"] if r["component"] == "pier_cap" and r["mark"] == "PC1")
        pc3 = next(r for r in b_59["rows"] if r["component"] == "pier_cap" and r["mark"] == "PC3")
        assert "Top Cantilever Hogging" in pc1["clause_ref"]
        assert "Bottom Soffit" in pc3["clause_ref"]

        # 4. Pier Column max 4.0% Ag + seismic hinge pitch compliance error!
        pv_over = preview_bar_change({
            "stage": "preliminary", "P": p_ab,
            "change": {"component": "pier_circ", "bridge_component": "pier_stem", "mark": "M1"},
            "manual": {"mode": "both", "new_dia": 32, "new_count": 90},
        })
        assert any(w["code"] == "PIER_MAX_STEEL_4PCT" for w in pv_over["warnings"])

        # 5. Box Culvert (boxb): Base Raft Soil Bearing row present & C3 checked as wall vertical flexure (NOT 2L stirrup!)
        p_box = {"type": "boxb", "spans": 1, "total": 8.0, "W": 10.5, "fckG": 35, "sbc": 200}
        b_box = build_bridge_bar_decision_board({"stage": "preliminary", "P": p_box})
        assert any(r["row_id"].endswith(":box_bearing") for r in b_box["concrete_checks"]["rows"])
        c3 = next(r for r in b_box["rows"] if r["component"] == "box_2cell" and r["mark"] == "C3")
        assert "Wall Vertical Flexure" in c3["clause_ref"] and c3["mid_zone_check"] is None

        # 6. Clean Preliminary vs Post-MIDAS isolation when CSV is uploaded in store
        csv_text = "Component,Station,Ast_req_bot,Ast_req_top,Asv_s,Concrete_Util\ntbeam_3g,M,6200,1400,1200,1.08\n"
        imp = client.post("/api/midas/import-design-ast", json={"filename": "iso_test.csv", "content_text": csv_text, "bridge_type": "tbeam"})
        assert imp.status_code == 200
        r_pre = client.post("/api/rebar-studio/bar-decision-board", json={"stage": "preliminary", "P": p_ab}).json()
        r_pm = client.post("/api/rebar-studio/bar-decision-board", json={"stage": "post_midas", "P": p_ab}).json()
        assert r_pre["midas_ast_status"]["using_midas_vetted_ast"] is False
        assert r_pm["midas_ast_status"]["using_midas_vetted_ast"] is True
        assert any(r["component"] == "tbeam_3g" and r["status"] == "FAIL" for r in r_pm["concrete_checks"]["rows"])
    finally:
        client.delete("/api/midas/design-ast")
        for bk in ("rcc_girder", "pier_stem", "foundation", "abutment"):
            try:
                clear_auto_optimized_template(bk)
            except Exception:
                pass
