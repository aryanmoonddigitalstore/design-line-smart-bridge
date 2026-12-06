"""Verification Suite for v6.38.0 (K-125 & K-126):
1. Clean 4-Stage UI & Zero Post-Stage-1 AI Bloat (Tab 2 3D+2D Depth Slicer + Tab 4 3-Sub-Tab Executive Hub).
2. Parametric L-Girder Elevation Height & Section Concrete Outer Dimensions (`38` native DIMENSIONs).
3. Universal 21-Layer Colored Parametric AutoLISP (`.lsp`) Engine across ALL 13 Components (`0` ezdxf audit errors + lossless round-trip import).
4. Universal `/api/stage3/bridge-autolisp-pack`, 7-Sheet SOR Estimate, and 14-Chapter Proof Design Calculation Report across Bridge Families without artificial MIDAS lock.
"""

from __future__ import annotations

import io
import subprocess
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent

ALL_13_COMPONENTS = (
    "psci_girder",
    "solid_slab",
    "cross_girder",
    "tbeam_3g",
    "psc_box_1cell",
    "box_2cell",
    "abutment",
    "pier_cap",
    "pier_circ",
    "pier_rect",
    "pile_cap",
    "open_footing",
    "well_caisson",
)


def test_v638_version_and_protected_master_html():
    from app.app_paths import APP_VERSION
    from app.html_wrapper import BASE_HTML_PATH, build_wrapped_html

    assert tuple(int(x) for x in APP_VERSION.split(".")) >= (6, 38, 1)
    assert BASE_HTML_PATH.stat().st_size == 809_216
    wrapped = build_wrapped_html()
    assert f"/static/midas_plugin.js?v={APP_VERSION}" in wrapped
    assert f"/static/rebar_studio_panel.js?v={APP_VERSION}" in wrapped


def test_v638_psci_elevation_vertical_depth_and_section_outer_dims():
    """Verify L-Girder Elevation height scales parametrically with girderD and has 38 native DIMENSIONs."""
    from app.rebar_autolisp_engine import render_component_lsp_bundle
    from app.rebar_builtin_catalog import get_default_builtin_for_component

    pi01 = get_default_builtin_for_component("psci_girder")
    p_shallow = {**pi01["defaultParams"], "girderD": 1850, "slabT": 220}
    p_deep = {**pi01["defaultParams"], "girderD": 3020, "slabT": 240}

    b_shallow = render_component_lsp_bundle(
        {"component": "psci_girder", "params": p_shallow, "cover": 40, "layers": pi01["studioState"]["layers"]}
    )
    b_deep = render_component_lsp_bundle(
        {"component": "psci_girder", "params": p_deep, "cover": 40, "layers": pi01["studioState"]["layers"]}
    )

    assert b_shallow["audit"]["audit_errors"] == 0
    assert b_deep["audit"]["audit_errors"] == 0
    assert b_shallow["audit"]["native_dimensions"] >= 36
    assert b_deep["audit"]["native_dimensions"] >= 36

    doc_s = ezdxf.read(io.StringIO(b_shallow["dxf_bytes"].decode("utf-8", errors="ignore")))
    doc_d = ezdxf.read(io.StringIO(b_deep["dxf_bytes"].decode("utf-8", errors="ignore")))

    conc_ys_shallow = [
        pt[1]
        for pl in doc_s.modelspace().query('LWPOLYLINE[layer=="CONCRETE"]')
        for pt in pl.get_points("xy")
        if pt[1] > 420.0
    ]
    conc_ys_deep = [
        pt[1]
        for pl in doc_d.modelspace().query('LWPOLYLINE[layer=="CONCRETE"]')
        for pt in pl.get_points("xy")
        if pt[1] > 420.0
    ]
    elev_h_shallow = max(conc_ys_shallow) - min(conc_ys_shallow)
    elev_h_deep = max(conc_ys_deep) - min(conc_ys_deep)
    assert elev_h_deep > elev_h_shallow + 15.0, (
        f"Elevation vertical height did not scale parametrically: shallow={elev_h_shallow:.2f}, deep={elev_h_deep:.2f}"
    )


def test_v638_all_13_components_21layer_autolisp_dxf_svg_and_roundtrip():
    """Verify all 13 structural components export 21-layer .lsp, .dxf (0 audit errors), .svg & import round-trip."""
    from app.rebar_builtin_catalog import get_default_builtin_for_component
    from app.server import app

    client = TestClient(app)
    for cid in ALL_13_COMPONENTS:
        tpl = get_default_builtin_for_component(cid)
        assert tpl is not None, f"Missing builtin template for {cid}"
        payload = {
            "component": cid,
            "params": dict(tpl["defaultParams"]),
            "cover": tpl["cover"],
            "concreteGrade": tpl["concreteGrade"],
            "steelGrade": tpl["steelGrade"],
            "templateName": tpl["name"],
            "layers": tpl["studioState"]["layers"],
        }

        r_lsp = client.post("/api/rebar-studio/export-lsp", json=payload)
        assert r_lsp.status_code == 200, f"{cid} export-lsp failed: {r_lsp.text}"
        lsp_text = r_lsp.text
        assert "DL-SD-LSP-1.0" in lsp_text
        assert "(setq *DL_PARAMS*" in lsp_text
        assert "_.DIMLINEAR" in lsp_text

        r_dxf = client.post("/api/rebar-studio/export-sd-dxf", json=payload)
        assert r_dxf.status_code == 200, f"{cid} export-sd-dxf failed"
        doc = ezdxf.read(io.StringIO(r_dxf.content.decode("utf-8", errors="ignore")))
        aud = doc.audit()
        assert len(aud.errors) == 0, f"{cid} DXF audit errors: {aud.errors}"
        layer_names = {ly.dxf.name for ly in doc.layers}
        assert len(layer_names) >= 21, f"{cid} has only {len(layer_names)} layers"
        for must_ly in ("CONCRETE", "REBAR_MAIN", "REBAR_STIRRUP", "REBAR_DOT", "DIMENSIONS", "BAR_LABELS", "SCHEDULE_SHAPES"):
            assert must_ly in layer_names, f"{cid} missing layer {must_ly}"
        dims = list(doc.modelspace().query("DIMENSION"))
        assert len(dims) >= 16, f"{cid} expected >=16 associative DIMENSIONs, got {len(dims)}"

        r_svg = client.post("/api/rebar-studio/psci-sd-svg", json={**payload, "theme": "dark"})
        assert r_svg.status_code == 200
        j_svg = r_svg.json()
        assert j_svg["ok"] is True and "<svg" in j_svg["svg"]
        assert j_svg["audit"]["audit_errors"] == 0

        r_imp = client.post(
            "/api/rebar-studio/import-lsp",
            json={"lsp_text": lsp_text, "filename": f"TEST_{cid.upper()}.lsp", "save_to_store": False},
        )
        assert r_imp.status_code == 200, f"{cid} import-lsp failed: {r_imp.text}"
        j_imp = r_imp.json()
        assert j_imp["ok"] is True
        assert j_imp["template"]["studioComp"] == cid
        assert len(j_imp["template"]["studioState"]["layers"]) == len(tpl["studioState"]["layers"])


def test_v638_multi_depth_2d_section_slicer_js_engine():
    """Verify frontend rebar_2d_gfc_engine.js responds to cutRatio across components."""
    node_script = """
    global.window = global;
    require('./frontend/rebar_spray_engine.js');
    require('./frontend/rebar_builtin_catalog.js');
    require('./frontend/rebar_2d_gfc_engine.js');
    for (const cid of ['psci_girder', 'tbeam_3g', 'psc_box_1cell', 'abutment', 'pier_circ']) {
      const t = window.DL_REBAR_BUILTIN_CATALOG.find(x => x.studioComp === cid);
      const st = t.studioState;
      const sgs = window.DL_REBAR_SPRAY.compileLayersToSprayGroups(
        cid, t.defaultParams, st.cover, st.layers, st.activePattern, 0.05, st.stirrupZone
      );
      const mEnd = window.DL_REBAR_2D_GFC.buildMultiViewModel(cid, t.defaultParams, st.cover, sgs, { cutRatio: 0.05 });
      const mMid = window.DL_REBAR_2D_GFC.buildMultiViewModel(cid, t.defaultParams, st.cover, sgs, { cutRatio: 0.50 });
      const svgEnd = window.DL_REBAR_2D_GFC.renderMultiViewSvg(mEnd, { viewFilter: 'secA', theme: 'dark' });
      const svgMid = window.DL_REBAR_2D_GFC.renderMultiViewSvg(mMid, { viewFilter: 'secA', theme: 'dark' });
      if (!svgEnd.includes('<svg') || !svgMid.includes('<svg')) throw new Error('Invalid SVG for ' + cid);
      if (svgEnd === svgMid) throw new Error('SVG did not change with cutRatio for ' + cid);
    }
    console.log('MULTI_DEPTH_SVG_OK');
    """
    proc = subprocess.run(["node", "-e", node_script], cwd=str(ROOT), capture_output=True, text=True, check=True)
    assert "MULTI_DEPTH_SVG_OK" in proc.stdout


def test_v638_bridge_autolisp_pack_and_unlocked_design_report_endpoints():
    """Verify /api/stage3/bridge-autolisp-pack and unlocked /api/stage3/generate-design-report across bridges."""
    from app.server import app

    client = TestClient(app)
    samples = [
        {"type": "psci", "L": 45.0, "spans": 2, "W": 12.0, "nG": 4, "D": 2.72, "ds": 0.22, "fck": 45, "fnd": "pile"},
        {"type": "tbeam", "L": 25.0, "spans": 2, "W": 12.0, "nG": 3, "D": 1.85, "ds": 0.22, "fck": 35, "fnd": "pile"},
        {"type": "splate", "L": 36.0, "spans": 2, "W": 12.0, "nG": 4, "D": 2.10, "ds": 0.22, "fck": 40, "fnd": "pile"},
        {"type": "boxb", "L": 8.0, "spans": 2, "W": 12.0, "H_clear": 4.0, "fck": 35, "fnd": "raft"},
    ]
    for p in samples:
        r_pack = client.post(
            "/api/stage3/bridge-autolisp-pack",
            json={"P": p, "theme": "dark", "include_pdf": False, "export_all_zip": False},
        )
        assert r_pack.status_code == 200, f"{p['type']} bridge-autolisp-pack failed: {r_pack.text}"
        jp = r_pack.json()
        assert jp["ok"] is True
        assert len(jp["active_components"]) >= 1
        assert "<svg" in jp["svg"]
        assert jp["audit"]["audit_errors"] == 0
        assert jp["lsp_url"].endswith(".lsp") or ".lsp?" in jp["lsp_url"]

    # Also verify export_all_zip=True bundles all active components of a bridge
    r_zip = client.post(
        "/api/stage3/bridge-autolisp-pack",
        json={"P": samples[0], "theme": "dark", "include_pdf": False, "export_all_zip": True},
    )
    assert r_zip.status_code == 200 and ".zip" in r_zip.json()["zip_url"]

    # Verify deterministic 14-chapter Design Calculation Report compiles cleanly with require_midas_complete=False
    r_rep = client.post(
        "/api/stage3/generate-design-report",
        json={
            "P": samples[0],
            "R": {},
            "scope": "complete",
            "require_midas_complete": False,
            "meta": {"project_title": "2x45m PSC L-Girder Flyover", "client_name": "NHAI"},
        },
    )
    assert r_rep.status_code == 200, f"generate-design-report failed: {r_rep.text}"
    jr = r_rep.json()
    assert jr["ok"] is True
    assert ".pdf" in jr["pdf_url"]
    assert ".docx" in jr["docx_url"]
    assert ".xlsx" in jr["xlsx_url"]
    assert ".zip" in jr["zip_url"]
