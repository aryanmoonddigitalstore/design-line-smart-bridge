"""v6.62.0 Regression Suite — K-205 Component #5 (PSC Bridge Complete GAD SH-1 & SH-2 +
Spherical Bearing Layout & Force Schedule IRC:83 Pt-IV) + Complete 15-Sheet Master Bridge Pack Export.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import ezdxf
import pytest
from fastapi.testclient import TestClient

from app.components.psc_gad_bearing_parametric import (
    GAD_BEARING_NAMED_SHEETS,
    build_complete_gad_bearing_pack,
    build_gad_bearing_registry,
    build_psc_gad_bearing_spec,
)
from app.server import app

client = TestClient(app)


@pytest.mark.parametrize("deck_w_m", [7.5, 8.4, 10.5, 12.5, 16.0])
@pytest.mark.parametrize("n_g", [2, 3, 4, 5, 6])
def test_component05_m27_25_matrix_containment(deck_w_m: float, n_g: int):
    sp = build_psc_gad_bearing_spec(app_P={"W": deck_w_m, "nGirders": n_g, "total": 45.0, "spans": 1})
    assert sp["n_girders"] == n_g
    max_e = max(abs(x) for x in sp["girder_xs"]) + sp["bf_top"] * 0.5
    assert max_e <= deck_w_m * 500.0 - 149.0
    assert sp["girder_spacing"] >= sp["bf_top"] + 119.0
    bs = sp["bearing_schedule"]
    assert bs["counts_per_span"]["FX"] == 1
    assert bs["counts_per_span"]["LG"] == 1
    assert bs["counts_per_span"]["TG"] == n_g - 1
    assert bs["counts_per_span"]["FR"] == n_g - 1
    assert bs["total_bearings_per_span"] == 2 * n_g


@pytest.mark.parametrize(
    "label,P",
    [
        ("45m_1x3G_Ref", {"total": 45.0, "spans": 1, "W": 8.4, "nGirders": 3, "zone": "V"}),
        ("30m_2x4G_MultiSpan", {"total": 60.0, "spans": 2, "W": 11.5, "nGirders": 4, "zone": "IV"}),
        ("18m_1x6G_8400W_Tight", {"total": 18.0, "spans": 1, "W": 8.4, "nGirders": 6, "zone": "III"}),
    ],
)
def test_component05_3size_pack_audit_and_pdf_typo_fixes(tmp_path: Path, label: str, P: dict):
    summary = build_complete_gad_bearing_pack(tmp_path / label, app_P=P, render_previews=False)
    assert summary["ok"] is True
    assert summary["3d_containment"]["protrusions"] == 0
    assert len(summary["sheets"]) == 3

    for sh in summary["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0
        assert sh["native_dimensions"] >= 6
        doc = ezdxf.readfile(sh["dxf"])
        all_txt = " ".join(
            (e.dxf.text if e.dxftype() == "TEXT" else e.text)
            for e in doc.modelspace()
            if e.dxftype() in ("TEXT", "MTEXT")
        )
        # All 5 reference PDF typos auto-corrected & zero raw Ø blobs
        assert "Ø" not in all_txt
        assert "SHERICAL" not in all_txt
        assert "EXP. JOIN " not in all_txt
        if label == "45m_1x3G_Ref":
            assert "40m. SPAN" not in all_txt

    spec = build_psc_gad_bearing_spec(app_P=P)
    reg = build_gad_bearing_registry(spec)
    assert len(reg["bars"]) == 4
    if label == "45m_1x3G_Ref":
        b1_sls = reg["bearing_schedule"]["sls"][0]["rows"]
        b1_uls = reg["bearing_schedule"]["uls"][0]["rows"]
        assert max(r["v_max"] for r in b1_sls) == 287
        assert max(r["v_max"] for r in b1_uls) == 431
        assert max(r["ht"] for r in b1_uls) == 261


def test_component05_fastapi_routes_and_complete_15sheet_master_zip():
    P = {"total": 45.0, "spans": 1, "W": 8.4, "nGirders": 3, "fckG": 50, "fckD": 40, "fckS": 35, "zone": "V"}

    # 1. Bundle listing for psc_gad_bearings
    r_list = client.get("/api/template-bundles?component_id=psc_gad_bearings")
    assert r_list.status_code == 200
    b_list = r_list.json()["bundles"]
    std_b = next(b for b in b_list if b["bundle_id"] == "STD_BUNDLE_PSC_GAD_BEARINGS")
    assert std_b["sheet_count_2d"] == 3
    assert [s["sheet_id"] for s in std_b["sheets_2d"]] == [s["sheet_id"] for s in GAD_BEARING_NAMED_SHEETS]

    # 2. Live render all 3 Named GAD & Bearing 2D Sheets
    for sh in GAD_BEARING_NAMED_SHEETS:
        r_ren = client.post(
            "/api/template-bundles/STD_BUNDLE_PSC_GAD_BEARINGS/render-live-2d",
            json={"sheet_id": sh["sheet_id"], "P": P, "cover": 45},
        )
        assert r_ren.status_code == 200
        d = r_ren.json()
        assert d["ok"] is True
        assert d["native_engine"] is True
        assert d["component_id"] == "psc_gad_bearings"
        assert len(d["preview_png_b64"]) > 2000
        assert d["native_stats"].get("audit_errors", 0) == 0
        assert len(d["bar_registry"]["bars"]) == 4

    # 3. Schedule / Single DXF / Native ZIP endpoints
    r_reg = client.post("/api/components/psc_gad_bearings/bar-registry", json={"P": P})
    assert r_reg.status_code == 200
    assert r_reg.json()["registry"]["total_bearings_bridge"] == 6

    r_dxf = client.post(
        "/api/components/psc_gad_bearings/export-sheet-dxf",
        json={"sheet_id": "03_Spherical_Bearing_Layout_and_Force_Schedule", "P": P},
    )
    assert r_dxf.status_code == 200
    assert b"AC1032" in r_dxf.content

    r_zip = client.post("/api/components/psc_gad_bearings/export-native-zip", json={"P": P})
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = set(zf.namelist())
        assert "00_PSC_Bridge_Complete_3D_Assembly.dxf" in names
        assert "00_GAD_and_Bearing_Force_Schedule.json" in names
        for sh in GAD_BEARING_NAMED_SHEETS:
            assert f"{sh['sheet_id']}.dxf" in names

    # 4. Complete 15-Sheet Master PSC Bridge Pack (5x3D + 15x2D + 124-Bar BBS CSV + Bearing Schedule!)
    r_m15 = client.post("/api/components/psc_complete_bridge/export-15sheet-pack-zip", json={"P": P})
    assert r_m15.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_m15.content), "r") as zf:
        names = set(zf.namelist())
        dxf_2d = [n for n in names if n.endswith(".dxf") and "3D" not in n]
        dxf_3d = [n for n in names if n.endswith(".dxf") and "3D" in n]
        assert len(dxf_3d) == 5, f"Expected 5 3D DXFs, got {dxf_3d}"
        assert len(dxf_2d) == 15, f"Expected 15 2D DXFs, got {dxf_2d}"
        assert any(n.endswith("Master_BBS.csv") for n in names)
        assert "00_Master_15Sheet_Bridge_Summary.json" in names


def test_v663_real_app_integration_sheet_pdf_stage3_and_js_parity():
    """Verify v6.63.1 real-app integration: single-sheet White PDF export for all 5 components,
    Stage-3 CARD 0 native 15-sheet suite wiring, cache-buster ?v=6.63.1, and Py<->JS catalog parity."""
    from fastapi.testclient import TestClient
    from app.server import app

    client = TestClient(app)

    # 1. Cache-buster bumped so default http://127.0.0.1:8769/ loads latest APP_VERSION without ?bust=
    from app.app_paths import APP_VERSION
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert f"?v={APP_VERSION}" in r_root.text
    assert f"/static/template_bundle_manager.js?v={APP_VERSION}" in r_root.text
    assert f"/static/midas_plugin.js?v={APP_VERSION}" in r_root.text

    # 2. Single-sheet White Vector PDF export works for ALL 5 native PSC components!
    P = {"span": 45.0, "nG": 4, "cw": 7.5}
    for comp_id, sh_id in [
        ("psci_girder", "02_Reinforcement_Details_of_Longitudinal_Girder"),
        ("cross_girder", "01_Concrete_Dimensions_of_Cross_Girder_and_Diaphragms"),
        ("solid_slab", "02_Reinforcement_Details_of_Deck_Slab"),
        ("abutment", "01_Concrete_Dimensions_of_Abutment_and_Dirt_Wall"),
        ("psc_gad_bearings", "01_GAD_Sheet_01_Elevation_and_Plan"),
    ]:
        r_pdf = client.post(
            f"/api/components/{comp_id}/export-sheet-pdf",
            json={"sheet_id": sh_id, "P": P, "params": {}, "layers": []},
        )
        assert r_pdf.status_code == 200, f"{comp_id} PDF failed: {r_pdf.text}"
        assert r_pdf.content.startswith(b"%PDF-"), f"{comp_id} response is not a valid PDF"
        assert len(r_pdf.content) > 5000

    # 3. Frontend Stage-3 CARD 0 + DL_TEMPLATE_BUNDLE_MGR wiring + JS catalog parity (SL-06, AB-01)
    root_dir = Path(__file__).resolve().parents[1]
    mp_js = (root_dir / "frontend" / "midas_plugin.js").read_text(encoding="utf-8")
    assert "m-stage3-native15-card" in mp_js
    assert "window.DL_TEMPLATE_BUNDLE_MGR" in mp_js
    assert "window.DLTemplateBundles" not in mp_js

    tb_js = (root_dir / "frontend" / "template_bundle_manager.js").read_text(encoding="utf-8")
    assert "tb-btn-pdf-single" in tb_js
    assert "/export-sheet-pdf" in tb_js

    cat_js = (root_dir / "frontend" / "rebar_builtin_catalog.js").read_text(encoding="utf-8")
    assert '"SL-06"' in cat_js
    assert '"AB-01"' in cat_js
    assert '"slW": 8400' in cat_js


def test_v663_2_k211_all_15_sheets_geom_oob_text_titleblock_and_live_catalog_guard(tmp_path):
    """K-211 Permanent Regression Guard across ALL 15 Real-App PSC Bridge Sheets:
    1) Zero DXF audit errors
    2) Zero geometry out-of-bounds (LINE/LWPOLYLINE/CIRCLE/TEXT/MTEXT strictly inside A1 [-2..843, -2..596])
    3) Zero 'BRIDGE ENGINE' typo (must be 'BRIDGE ENGINEER') and zero sliced 'M35 / M40 / Fe'
    4) Zero tofu-risk Unicode glyphs (⊕, ⊗, ⊠, □)
    5) Live catalog parity: PI-01 a2=100 c/c, AB-01 ls_gap=20.0 (never 20000.0!).
    """
    import ezdxf
    from app.rebar_builtin_catalog import get_builtin_by_id
    from app.components.psc_l_girder_parametric import (
        PSC_LGIRDER_NAMED_SHEETS,
        build_psc_lgirder_spec,
        generate_single_named_sheet,
    )
    from app.components.psc_cross_girder_parametric import (
        CROSS_GIRDER_NAMED_SHEETS,
        build_psc_cross_girder_spec,
        generate_single_cross_girder_sheet,
    )
    from app.components.psc_deck_slab_parametric import (
        DECK_SLAB_NAMED_SHEETS,
        build_psc_deck_slab_spec,
        generate_single_deck_slab_sheet,
    )
    from app.components.psc_abutment_parametric import (
        ABUTMENT_NAMED_SHEETS,
        build_psc_abutment_spec,
        generate_single_abutment_sheet,
    )
    from app.components.psc_gad_bearing_parametric import (
        GAD_BEARING_NAMED_SHEETS,
        build_psc_gad_bearing_spec,
        generate_single_gad_bearing_sheet,
    )

    P = {"span": 45.0, "nG": 4, "cw": 7.5, "bridgeType": "psci"}

    def _live_ov(tid: str) -> dict:
        t = get_builtin_by_id(tid)
        assert t is not None, f"Missing builtin template {tid}"
        st = t.get("studioState") or {}
        return {
            "params": dict(t.get("defaultParams") or {}),
            "layers": list(st.get("layers") or t.get("layers") or []),
            "cover": float(st.get("cover", t.get("cover", 45.0))),
        }

    for sub in ("c1", "c2", "c3", "c4", "c5"):
        (tmp_path / sub).mkdir(parents=True, exist_ok=True)
    all_dxfs: list[Path] = []

    # 1. Component 1 (4 sheets) with live PI-01
    sp1 = build_psc_lgirder_spec(app_P=P, overrides=_live_ov("PI-01"))
    assert float(sp1["bars"]["a2"].get("spacing_mm", sp1["bars"]["a2"].get("spacing", 0))) == 100.0, f"PI-01 a2 spacing drifted: {sp1['bars']['a2']}"
    for sh in PSC_LGIRDER_NAMED_SHEETS:
        pth = tmp_path / "c1" / f"{sh['sheet_id']}.dxf"
        generate_single_named_sheet(sp1, sh["sheet_id"], pth)
        all_dxfs.append(pth)

    # 2. Component 2 (3 sheets) with live CG-01
    sp2 = build_psc_cross_girder_spec(app_P=P, overrides=_live_ov("CG-01"))
    for sh in CROSS_GIRDER_NAMED_SHEETS:
        pth = tmp_path / "c2" / f"{sh['sheet_id']}.dxf"
        generate_single_cross_girder_sheet(sp2, sh["sheet_id"], pth)
        all_dxfs.append(pth)

    # 3. Component 3 (2 sheets) with live SL-06
    sp3 = build_psc_deck_slab_spec(app_P=P, overrides=_live_ov("SL-06"))
    for sh in DECK_SLAB_NAMED_SHEETS:
        pth = tmp_path / "c3" / f"{sh['sheet_id']}.dxf"
        generate_single_deck_slab_sheet(sp3, sh["sheet_id"], pth)
        all_dxfs.append(pth)

    # 4. Component 4 (3 sheets) with live AB-01
    sp4 = build_psc_abutment_spec(app_P=P, overrides=_live_ov("AB-01"))
    assert sp4["ls_gap"] == 20.0, f"AB-01 ls_gap unit bug returned! Got {sp4['ls_gap']}"
    for sh in ABUTMENT_NAMED_SHEETS:
        pth = tmp_path / "c4" / f"{sh['sheet_id']}.dxf"
        generate_single_abutment_sheet(sp4, sh["sheet_id"], pth)
        all_dxfs.append(pth)

    # 5. Component 5 (3 sheets)
    sp5 = build_psc_gad_bearing_spec(app_P=P)
    for sh in GAD_BEARING_NAMED_SHEETS:
        pth = tmp_path / "c5" / f"{sh['sheet_id']}.dxf"
        generate_single_gad_bearing_sheet(sp5, sh["sheet_id"], pth)
        all_dxfs.append(pth)

    assert len(all_dxfs) == 15, f"Expected 15 DXFs, got {len(all_dxfs)}"

    tofu_chars = ("\u2295", "\u2297", "\u22a0", "\u25a1")
    for pth in all_dxfs:
        assert pth.is_file(), f"Missing generated DXF: {pth}"
        doc = ezdxf.readfile(str(pth))
        aud = doc.audit()
        assert len(aud.errors) == 0, f"{pth.name}: DXF audit errors={aud.errors}"

        geom_oob = []
        found_bridge_eng = False
        for e in doc.modelspace():
            et = e.dxftype()
            pts = []
            if et == "LINE":
                pts = [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
            elif et == "LWPOLYLINE":
                pts = [(p[0], p[1]) for p in e.get_points("xy")]
            elif et in ("CIRCLE", "ARC"):
                cx, cy, r = e.dxf.center.x, e.dxf.center.y, e.dxf.radius
                pts = [(cx - r, cy - r), (cx + r, cy + r)]
            elif et in ("TEXT", "MTEXT"):
                ins = e.dxf.insert
                pts = [(ins.x, ins.y)]
                txt = (e.dxf.text if et == "TEXT" else e.text) or ""
                if "BRIDGE ENGINEER" in txt:
                    found_bridge_eng = True
                assert not ("BRIDGE ENGINE" in txt and "BRIDGE ENGINEER" not in txt), f"{pth.name}: typo in '{txt}'"
                assert not txt.rstrip().endswith("/ Fe"), f"{pth.name}: sliced steel grade in '{txt}'"
                for tc in tofu_chars:
                    assert tc not in txt, f"{pth.name}: tofu glyph {repr(tc)} in '{txt}'"
            for x, y in pts:
                if x < -2.0 or x > 843.0 or y < -2.0 or y > 596.0:
                    geom_oob.append((et, round(x, 1), round(y, 1)))
        assert found_bridge_eng, f"{pth.name}: missing 'BRIDGE ENGINEER' in titleblock"
        assert len(geom_oob) == 0, f"{pth.name}: {len(geom_oob)} geometry vertices out of A1 bounds! sample={geom_oob[:5]}"


def test_protected_base_html_untouched():
    base_p = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")
    assert base_p.is_file()
    assert base_p.stat().st_size == 809216
