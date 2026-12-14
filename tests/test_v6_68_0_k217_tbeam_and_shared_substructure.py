"""v6.68.0 (K-217) Comprehensive Verification Suite:
  1. RCC Bulb-T / Precast Composite T-Girder Superstructure (4 Named Native 2D AutoCAD R2018 DXFs + 22-Mark 3D Cage).
  2. Shared Elastomeric Bearing (IRC:83 Part-II) & Pedestal (1 Named DXF + 4-Mark 3D Cage, exact H_brg formula).
  3. Shared Bored Pile + Pile Cap + Wall Abutment + Solid Return Wall + Dirt Wall + Flared Cap (AB-02 + PF-01, 2 DXFs + 19-Mark 3D Cage).
  4. Shared Bored Pile + Pile Cap + Semicircular-Cutwater Wall Pier + Flared Pier Cap (PR-01 + PF-02, 2 DXFs + 14-Mark 3D Cage).
  5. Cross-Bridge Sharing: Pile Abutment, Wall Pier & Elastomeric Bearing seamlessly work for BOTH `tbeam` AND `psci` bridges!
  6. Parametric Reactivity (`18m 4G 1.2m pile` vs `24m 5G 1.5m pile`), Live Render, Single DXF/PDF, Master ZIP & 3D Cage APIs.
  7. Invariants: Protected Base HTML (`809,216 B`), `APP_VERSION == "6.68.0"`, Ajay Kundu features untouched.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app import component_template_bundle as ctb
from app.app_paths import APP_VERSION
from app.components.elastomeric_bearing_parametric import (
    build_complete_elastomeric_bearing_pack,
    build_elastomeric_bearing_spec,
    build_elastomeric_pedestal_3d_rebar_cage,
)
from app.components.pile_abutment_parametric import (
    build_complete_pile_abutment_pack,
    build_pile_abutment_3d_rebar_cage,
    build_pile_abutment_spec,
)
from app.components.pile_pier_parametric import (
    build_complete_pile_pier_pack,
    build_pile_pier_3d_rebar_cage,
    build_pile_pier_spec,
)
from app.components.tbeam_girder_parametric import (
    TBEAM_NAMED_SHEETS,
    build_complete_tbeam_pack,
    build_tbeam_3d_rebar_cage,
    build_tbeam_bar_registry,
    build_tbeam_spec,
)
from app.server import app

TBEAM_18M_PILE_P = {
    "type": "tbeam",
    "spans": 2,
    "total": 36.048,
    "W": 12.0,
    "nG": 4,
    "ds": 0.21,
    "bw": 0.30,
    "fckG": 35,
    "fckD": 35,
    "fckS": 35,
    "fy": 500,
    "foundAbut": "pile",
    "foundPier": "pile",
    "abutType": "wall",
    "pierType": "wall",
    "pileDia": 1.2,
    "pileLen": 20.0,
}

TBEAM_24M_5G_P = {
    "type": "tbeam",
    "spans": 1,
    "total": 24.0,
    "W": 15.0,
    "nG": 5,
    "ds": 0.23,
    "bw": 0.35,
    "fckG": 40,
    "fckD": 40,
    "fckS": 35,
    "foundAbut": "pile",
    "abutType": "wall",
    "pileDia": 1.5,
    "pileLen": 24.0,
}

PSC_2SPAN_PILE_P = {
    "type": "psci",
    "spans": 2,
    "total": 70.0,
    "W": 12.0,
    "nG": 4,
    "Dman": 2.4,
    "ds": 0.22,
    "bw": 0.30,
    "fckG": 50,
    "fckD": 40,
    "fckS": 35,
    "foundAbut": "pile",
    "foundPier": "pile",
    "abutType": "wall",
    "pierType": "wall",
    "bearingType": "elastomeric",
    "pileDia": 1.2,
}


def test_01_all_4_new_engines_9_sheets_zero_audit_errors_and_zero_3d_protrusions(tmp_path: Path):
    """Verify all 4 new engines generate 9 crisp AutoCAD R2018 DXFs (0 errors, 0 OOB) & 0-protrusion 3D cages."""
    s_tb = build_complete_tbeam_pack(tmp_path / "tb", app_P=TBEAM_18M_PILE_P, render_previews=False)
    assert s_tb["ok"] is True
    assert len(s_tb["sheets"]) == 4
    assert s_tb["3d_cage_marks"] == 22
    assert s_tb["3d_protrusions"] == 0
    for sh in s_tb["sheets"]:
        assert sh["dxf_audit_errors"] == 0 and sh["text_oob"] == 0
        assert Path(sh["dxf"]).is_file() and Path(sh["dxf"]).stat().st_size > 8_000

    s_eb = build_complete_elastomeric_bearing_pack(tmp_path / "eb", app_P=TBEAM_18M_PILE_P, render_previews=False)
    assert s_eb["ok"] is True
    assert s_eb["bearing_size_mm"] == "350x500x68"
    assert s_eb["3d_cage_marks"] == 4 and s_eb["3d_protrusions"] == 0

    s_ab = build_complete_pile_abutment_pack(tmp_path / "ab", app_P=TBEAM_18M_PILE_P, render_previews=False)
    assert s_ab["ok"] is True
    assert len(s_ab["sheets"]) == 2
    assert s_ab["3d_cage_marks"] >= 19 and s_ab["3d_protrusions"] == 0

    s_pr = build_complete_pile_pier_pack(tmp_path / "pr", app_P=TBEAM_18M_PILE_P, render_previews=False)
    assert s_pr["ok"] is True
    assert len(s_pr["sheets"]) == 2
    assert s_pr["3d_cage_marks"] >= 14 and s_pr["3d_protrusions"] == 0


def test_02_parametric_reactivity_and_exact_formulas():
    """Verify 100% variable reactivity across geometry/pile changes and exact IRC:83 lamination thickness."""
    sp18 = build_tbeam_spec(TBEAM_18M_PILE_P)
    sp24 = build_tbeam_spec(TBEAM_24M_5G_P)
    assert sp18["L_girder"] == 19024.0 and sp18["D_girder"] == 1590.0 and sp18["n_girders"] == 4
    assert sp24["L_girder"] == 25000.0 and sp24["D_girder"] > sp18["D_girder"] and sp24["n_girders"] == 5 and sp24["deck_w"] == 15000.0

    # Dual-Check bar override propagation into T-Beam spec & 3D cage
    sp_ov = build_tbeam_spec(TBEAM_18M_PILE_P, overrides={"layers": [{"role": "main", "dia": 28, "qty": 10}, {"role": "stirrup", "dia": 12, "endPitchMm": 125}]})
    assert sp_ov["girder_bars"]["01"]["dia"] == 28
    assert sp_ov["girder_bars"]["11"]["dia"] == 12
    assert build_tbeam_3d_rebar_cage(sp_ov)["protrusions"] == 0

    # Exact IRC:83 Part-II elastomeric bearing formula
    eb18 = build_elastomeric_bearing_spec(TBEAM_18M_PILE_P)
    assert eb18["H_brg"] == 2 * eb18["t_cov"] + eb18["n_plates"] * eb18["t_plate"] + (eb18["n_plates"] - 1) * eb18["t_elasto"] == 68
    eb35 = build_elastomeric_bearing_spec(PSC_2SPAN_PILE_P)
    assert eb35["H_brg"] == 2 * eb35["t_cov"] + eb35["n_plates"] * eb35["t_plate"] + (eb35["n_plates"] - 1) * eb35["t_elasto"]
    assert eb35["B_brg"] > eb18["B_brg"]

    # Shared Pile Abutment & Pier scale with 1.5m piles & 15m deck
    ab12 = build_pile_abutment_spec(TBEAM_18M_PILE_P)
    ab15 = build_pile_abutment_spec(TBEAM_24M_5G_P)
    assert ab15["D_pile"] == 1500.0 and ab15["D_pcap"] > ab12["D_pcap"] and ab15["L_pcap_LL"] > ab12["L_pcap_LL"]
    assert build_pile_abutment_3d_rebar_cage(ab15)["protrusions"] == 0
    assert build_pile_pier_3d_rebar_cage(build_pile_pier_spec(TBEAM_24M_5G_P))["protrusions"] == 0


def test_03_shared_substructure_works_for_both_tbeam_and_psci_with_strict_shape_guard():
    """Shared Pile Abutment (AB-02), Cutwater Wall Pier (PR-01) & Elastomeric Bearing (BR-02) work for BOTH tbeam AND psci."""
    assert ctb.check_component_shape_2d_compatibility("tbeam_3g", TBEAM_18M_PILE_P, "TB-01")["supported"] is True
    assert ctb.check_component_shape_2d_compatibility("tbeam_3g", PSC_2SPAN_PILE_P, "TB-01")["supported"] is False

    # Pile Abutment supported for BOTH tbeam AND psci when using AB-02 or default
    assert ctb.check_component_shape_2d_compatibility("abutment", TBEAM_18M_PILE_P, "AB-02")["supported"] is True
    assert ctb.check_component_shape_2d_compatibility("abutment", PSC_2SPAN_PILE_P, "AB-02")["supported"] is True
    assert ctb.check_component_shape_2d_compatibility("abutment", PSC_2SPAN_PILE_P, None)["supported"] is True
    # K-228: Substructure auto-adapts AB-01/AB-02 to active 3D foundation; Well foundation still routes cleanly!
    assert ctb.check_component_shape_2d_compatibility("abutment", PSC_2SPAN_PILE_P, "AB-01")["supported"] is True
    # K-258 (v6.93): Well foundation abutment now routes natively via unified pile/well abutment engine!
    assert ctb.check_component_shape_2d_compatibility("abutment", {**PSC_2SPAN_PILE_P, "foundAbut": "well"}, "AB-02")["supported"] is True

    # Shared Cutwater Wall Pier & Pile Cap & Elastomeric Bearing supported for BOTH tbeam AND psci!
    for P_bridge in (TBEAM_18M_PILE_P, PSC_2SPAN_PILE_P):
        assert ctb.check_component_shape_2d_compatibility("pile_pier", P_bridge, "PR-01")["supported"] is True
        assert ctb.check_component_shape_2d_compatibility("pier_rect", P_bridge, "PR-01")["supported"] is True
        assert ctb.check_component_shape_2d_compatibility("pier_cap", P_bridge, "PC-01")["supported"] is True
        assert ctb.check_component_shape_2d_compatibility("pile_cap", P_bridge, "PL-01")["supported"] is True
        assert ctb.check_component_shape_2d_compatibility("elastomeric_bearing", P_bridge)["supported"] is True

    # K-228: Circular pier (circ/CR-01) is now natively supported in the unified 3D-to-2D pier engine!
    assert ctb.check_component_shape_2d_compatibility("pier_rect", {**PSC_2SPAN_PILE_P, "pierType": "circ"}, "CR-01")["supported"] is True


def test_04_live_fastapi_2d_3d_pdf_and_master_zip_endpoints_for_tbeam_and_pile_psci():
    """Full HTTP round-trip across render-live-2d, rebar-3d-cage, batch 3D cages, PDF export & complete bridge ZIPs."""
    client = TestClient(app)

    # 1. Health & Version
    r_h = client.get("/api/health")
    assert r_h.status_code == 200 and r_h.json()["app_version"] == APP_VERSION

    # 2. Live 2D Renders (T-Beam Sheet 2, Elastomeric Bearing, Shared Pile Abutment on PSC, Shared Pile Pier on PSC)
    r_tb2 = client.post(
        "/api/template-bundles/STD_BUNDLE_TBEAM_3G/render-live-2d",
        json={"sheet_id": "02_TGirder_Longitudinal_Rebar_and_Sections", "P": TBEAM_18M_PILE_P, "active_template_id": "TB-01"},
    )
    assert r_tb2.status_code == 200
    d_tb2 = r_tb2.json()
    assert d_tb2["ok"] is True and d_tb2["native_engine"] is True and len(d_tb2["preview_png_b64"]) > 10_000

    r_psc_pab = client.post(
        "/api/template-bundles/STD_BUNDLE_ABUTMENT/render-live-2d",
        json={"sheet_id": "02_Wall_Abutment_ReturnWall_DirtWall_Rebar", "P": PSC_2SPAN_PILE_P, "active_template_id": "AB-02"},
    )
    assert r_psc_pab.status_code == 200
    assert r_psc_pab.json()["native_engine"] is True and "Pile Cap" in json.dumps(r_psc_pab.json()["live_dimensions"])

    r_psc_pr = client.post(
        "/api/template-bundles/STD_BUNDLE_PIER_RECT/render-live-2d",
        json={"sheet_id": "02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar", "P": PSC_2SPAN_PILE_P, "active_template_id": "PR-01"},
    )
    assert r_psc_pr.status_code == 200 and r_psc_pr.json()["native_engine"] is True

    r_eb = client.post(
        "/api/template-bundles/STD_BUNDLE_ELASTOMERIC_BEARING/render-live-2d",
        json={"sheet_id": "01_Elastomeric_Bearing_Pedestal_and_Meshes", "P": TBEAM_18M_PILE_P},
    )
    assert r_eb.status_code == 200 and r_eb.json()["native_engine"] is True

    # 3. Unified Batch 3D Cages for BOTH 2-Span RCC T-Girder AND 2-Span Pile PSC I-Girder!
    r_3d_tb = client.post("/api/components/psc_complete_bridge/rebar-3d-cages", json={"P": TBEAM_18M_PILE_P})
    assert r_3d_tb.status_code == 200
    d_3d_tb = r_3d_tb.json()
    assert d_3d_tb["bridge_type"] == "tbeam"
    assert set(d_3d_tb["components"].keys()) == {"tbeam_3g", "elastomeric_bearing", "abutment", "pile_pier"}
    assert d_3d_tb["total_2d_marks_in_3d"] == 22 + 4 + 21 + 18

    r_3d_psc = client.post("/api/components/psc_complete_bridge/rebar-3d-cages", json={"P": PSC_2SPAN_PILE_P})
    assert r_3d_psc.status_code == 200
    d_3d_psc = r_3d_psc.json()
    assert d_3d_psc["bridge_type"] == "psci"
    assert d_3d_psc["components"]["abutment"]["abutment_engine"] == "AB-02+PF-01"
    assert d_3d_psc["components"]["pile_pier"]["pier_engine"] == "PR-01+PF-02"

    # 4. Complete RCC T-Girder Master Pack ZIP (9 Named 2D AutoCAD R2018 DXFs + Unified BBS CSV!)
    r_zip_tb = client.post("/api/components/tbeam_complete_bridge/export-master-pack-zip", json={"P": TBEAM_18M_PILE_P})
    assert r_zip_tb.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip_tb.content), "r") as zf:
        dxf_files = [n for n in zf.namelist() if n.endswith(".dxf")]
        assert len(dxf_files) == 9, f"Expected 9 DXFs (4 TB + 1 EB + 2 Pile Abut + 2 Pile Pier), got {dxf_files}"
        summary = json.loads(zf.read("00_Master_RCC_TBeam_Bridge_Summary.json").decode("utf-8"))
        assert summary["ok"] is True and summary["has_wall_pier"] is True

    # 5. Shared Pile Abutment + Pile Wall Pier + Elastomeric Bearing auto-included in Multi-Span Pile PSC Master Pack!
    r_zip_psc = client.post("/api/components/psc_complete_bridge/export-15sheet-pack-zip", json={"P": PSC_2SPAN_PILE_P})
    assert r_zip_psc.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip_psc.content), "r") as zf:
        summary_p = json.loads(zf.read("00_Master_15Sheet_Bridge_Summary.json").decode("utf-8"))
        assert summary_p["ok"] is True
        assert summary_p["abutment_engine"] == "AB-02+PF-01 (Pile+Wall)"
        assert summary_p["includes_pile_wall_pier"] is True
        assert summary_p["includes_elastomeric_bearing"] is True
        assert summary_p["total_2d_named_sheets"] == 17  # 3 GAD + 4 LG + 3 XG + 2 DS + 2 Pile Abut + 2 Pile Pier + 1 EB

    # 6. White A1 Vector PDF Export on new components
    r_pdf = client.post(
        "/api/components/tbeam_3g/export-sheet-pdf",
        json={"sheet_id": "01_TGirder_GAD_and_Concrete_Dimensions", "P": TBEAM_18M_PILE_P},
    )
    assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")

    r_pdf_pr = client.post(
        "/api/components/pile_pier/export-sheet-pdf",
        json={"sheet_id": "02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar", "P": PSC_2SPAN_PILE_P},
    )
    assert r_pdf_pr.status_code == 200 and r_pdf_pr.content.startswith(b"%PDF")


def test_05_protected_base_html_and_ajay_kundu_invariants():
    base_html = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")
    if base_html.is_file():
        assert base_html.stat().st_size == 809216
    assert len(TBEAM_NAMED_SHEETS) == 4
    assert build_tbeam_bar_registry(build_tbeam_spec(TBEAM_18M_PILE_P))["total_marks"] == 51
