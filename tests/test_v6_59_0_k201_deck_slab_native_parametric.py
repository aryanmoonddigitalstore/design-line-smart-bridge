"""v6.59.0 — K-201 Component #3 (PSC Deck Slab & Crash Barrier) 100% Variable-Driven Native CAD Suite Tests."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.components.psc_deck_slab_parametric import (
    DECK_SLAB_NAMED_SHEETS,
    build_complete_deck_slab_pack,
    build_deck_slab_bar_registry,
    build_psc_deck_slab_spec,
)
from app.server import app

REPO = Path(__file__).resolve().parents[1]


def test_k201_permanent_deck_slab_bar_research_doc_exists():
    doc_p = REPO / "docs" / "components" / "03_PSC_Deck_Slab_Crash_Barrier_Parametric_Bar_Table.md"
    assert doc_p.is_file(), "Permanent Component #3 Bar Research Table missing!"
    txt = doc_p.read_text(encoding="utf-8")
    for mk in ("d1", "d2", "d2a", "d2b", "d3", "d4", "d4a", "d5", "d5a", "d6", "d6a", "d7", "d7a", "d8"):
        assert f"**{mk}**" in txt, f"Bar {mk} missing from permanent research doc!"


def test_k201_deck_slab_parametric_3size_stress_and_pdf_typo_fixes(tmp_path: Path):
    cases = [
        ("ref45", {"span": 45.0, "W": 8.4, "nGirders": 3, "Dman": 2.80, "ds": 0.23, "fckD": 40, "rebarGrade": "Fe500D"}, {}, 530.0),
        ("wide24", {"span": 24.0, "W": 12.0, "nGirders": 4, "Dman": 1.75, "ds": 0.25, "fckD": 35, "rebarGrade": "Fe550D"}, {"end_xg_w": 450}, 505.0),
        ("compact16", {"span": 16.0, "W": 7.5, "nGirders": 3, "Dman": 1.35, "ds": 0.22, "fckD": 35, "rebarGrade": "Fe500D"}, {"end_xg_w": 350}, 555.0),
    ]
    steels = []
    for tag, P, ov, exp_lip in cases:
        out_dir = tmp_path / tag
        summary = build_complete_deck_slab_pack(out_dir, app_P=P, overrides=ov, render_previews=False)
        assert summary["ok"] is True
        assert summary["3d_verification"]["protrusions"] == 0
        assert summary["3d_verification"]["audit_errors"] == 0
        assert abs(summary["lip_overhang_mm"] - exp_lip) < 0.5
        assert len(summary["sheets"]) == 2
        for sh in summary["sheets"]:
            assert sh["audit_errors"] == 0
            assert sh["text_oob"] == 0
        # Verify PDF typos fixed in Sheet 02 DXF!
        s2_txt = Path(summary["sheets"][1]["dxf"]).read_text(encoding="utf-8", errors="ignore")
        assert "(ALTERNATIVE WITH d2)" in s2_txt
        assert "(ALTERNATIVE WITH a2)" not in s2_txt
        assert "AAKLAN INFRA CONSULTANCY" in s2_txt
        assert "MICADA" not in s2_txt
        steels.append(summary["total_steel_kg"])

    assert steels[0] > steels[1] > steels[2] > 0

    # Verify live bar override changes steel tonnage dynamically!
    spec_base = build_psc_deck_slab_spec(app_P={"span": 45.0, "W": 8.4, "nGirders": 3, "ds": 0.23})
    spec_big = build_psc_deck_slab_spec(app_P={"span": 45.0, "W": 8.4, "nGirders": 3, "ds": 0.23}, overrides={"bars": {"d1": {"dia": 16, "spacing": 100}}})
    reg_base = build_deck_slab_bar_registry(spec_base)
    reg_big = build_deck_slab_bar_registry(spec_big)
    assert reg_base["total_bars_count"] == 14
    assert reg_big["total_unfactored_steel_kg_per_span"] > reg_base["total_unfactored_steel_kg_per_span"] + 500.0


def test_k201_deck_slab_live_fastapi_endpoints_and_paired_bundle():
    client = TestClient(app)
    payload = {"P": {"span": 30.0, "W": 10.5, "nGirders": 4, "Dman": 2.1, "ds": 0.24, "fckD": 40, "rebarGrade": "Fe500D"}}

    r_reg = client.post("/api/components/solid_slab/bar-registry", json=payload)
    assert r_reg.status_code == 200
    j_reg = r_reg.json()
    assert j_reg["ok"] is True
    assert j_reg["component_id"] == "solid_slab"
    assert len(j_reg["named_sheets"]) == len(DECK_SLAB_NAMED_SHEETS) == 2
    assert j_reg["registry"]["total_bars_count"] == 14

    r_dxf = client.post("/api/components/solid_slab/export-sheet-dxf", json={**payload, "sheet_id": "02_Deck_Slab_Reinforcement_Details"})
    assert r_dxf.status_code == 200
    assert len(r_dxf.content) > 25000
    assert b"AC1032" in r_dxf.content

    r_zip = client.post("/api/components/solid_slab/export-native-zip", json=payload)
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
        names = set(zf.namelist())
        assert "00_PSC_Deck_Slab_Crash_Barrier_3D_Model.dxf" in names
        assert "01_Deck_Slab_and_Superstructure_Concrete_Dimensions.dxf" in names
        assert "02_Deck_Slab_Reinforcement_Details.dxf" in names
        assert "00_Deck_Slab_Master_Bar_Registry.json" in names

    # Paired Bundle live-2D preview must return native_engine=True + real PNG!
    r_b = client.post(
        "/api/template-bundles/STD_BUNDLE_SOLID_SLAB/render-live-2d",
        json={"sheet_id": "02_Deck_Slab_Reinforcement_Details", **payload},
    )
    assert r_b.status_code == 200
    jb = r_b.json()
    assert jb["ok"] is True
    assert jb["native_engine"] is True
    assert len(jb.get("preview_png_b64") or "") > 5000
