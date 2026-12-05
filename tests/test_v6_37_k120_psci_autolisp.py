"""Dedicated Verification Suite for v6.37.0 (K-120):
Pure 3-Zone Precast PSC L-Girder Default Templates (`PI-01..PI-04`),
1:1 Python <-> JS 3D Spray Parity, Bidirectional Parametric AutoLISP (`.lsp`) Engine,
MIDAS `Auto` Optimization on `.lsp` Custom Templates, and Stage-3 AutoLISP SD Pack.
"""

from __future__ import annotations

import io
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parent.parent


def test_k120_psci_3zone_templates_and_py_js_parity():
    """Verify PI-01..PI-04 pure 3-Zone Precast L-Girder geometry, cover & 0.0000% Python<->JS parity."""
    from app.app_paths import APP_VERSION
    from app.html_wrapper import BASE_HTML_PATH
    from app.rebar_builtin_catalog import BUILTIN_REBAR_CATALOG
    from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d

    assert tuple(int(x) for x in APP_VERSION.split(".")) >= (6, 37, 0)
    assert BASE_HTML_PATH.stat().st_size == 809_216

    tmap = {t["id"]: t for t in BUILTIN_REBAR_CATALOG}
    py_results = {}
    for tid in ("PI-01", "PI-02", "PI-03", "PI-04"):
        t = tmap[tid]
        assert t["studioComp"] == "psci_girder"
        assert t["cover"] == 40
        p = dict(t["defaultParams"])
        st = t["studioState"]
        assert len(st["layers"]) == 13, f"{tid} must have all 13 authentic 3-zone bar layers!"
        sgs = compile_layers_to_spray_groups(
            "psci_girder", p, st["cover"], st["layers"], st["activePattern"], float(st["cutRatio"]), st["stirrupZone"]
        )
        ev = evaluate_spray_groups_3d("psci_girder", p, st["cover"], sgs, max_vis_per_instance=64)
        assert ev["irc112_pass"] is True, f"{tid} IRC:112 check failed: {ev.get('checks')}"
        assert ev["pt_strand_kg"] > 2000.0
        assert ev["hysd_steel_kg"] > 4000.0

        gmap = {g["mark"]: g for g in ev["groups_eval"]}
        precast_top_z = float(p["girderD"]) - float(p["slabT"])
        eb_len = float(p.get("endBlockL", 2300.0))
        half_l = 0.5 * float(p["span"])

        # 1) b1 top flange longitudinal strictly inside precast top flange; e1 shear loops project into deck slab
        b1_max_z = max(pt[2] for poly in gmap["b1"]["polylines_3d_mm"] for pt in poly)
        e1_max_z = max(pt[2] for poly in gmap["e1"]["polylines_3d_mm"] for pt in poly)
        assert b1_max_z < precast_top_z
        assert e1_max_z > precast_top_z + 100.0

        # 2) j1 splayed bulb links stop strictly outside the solid End-Blocks
        j1_max_abs_y = max(abs(pt[1]) for poly in gmap["j1"]["polylines_3d_mm"] for pt in poly)
        assert j1_max_abs_y <= (half_l - eb_len + 1.0), (
            f"{tid} j1 bulb link intruded into solid End-Block: {j1_max_abs_y} > {half_l - eb_len}"
        )

        # 3) PB1 bursting spirals live strictly inside the End-Blocks
        pb1_min_abs_y = min(abs(pt[1]) for poly in gmap["PB1"]["polylines_3d_mm"] for pt in poly)
        assert pb1_min_abs_y >= (half_l - eb_len - 1.0), (
            f"{tid} PB1 bursting spiral leaked out of End-Block: {pb1_min_abs_y}"
        )

        # 4) a1 3-zone stirrups carry adapt_psci_3zone=True and 4-legged end-zone setup
        a1_grps = [g for g in sgs if str(g.get("mark", "")).startswith("a1")]
        assert a1_grps and a1_grps[0].get("adapt_psci_3zone") is True and int(a1_grps[0].get("legs") or 0) == 4

        py_results[tid] = {
            "total_steel_kg": ev["total_steel_kg"],
            "hysd_steel_kg": ev["hysd_steel_kg"],
            "pt_strand_kg": ev["pt_strand_kg"],
            "concrete_m3": ev["concrete_m3"],
        }

    # Exact 1:1 Python <-> JS evaluation check via Node
    node_script = """
    global.window = global;
    require('./frontend/rebar_spray_engine.js');
    require('./frontend/rebar_builtin_catalog.js');
    const out = {};
    for (const tid of ['PI-01', 'PI-02', 'PI-03', 'PI-04']) {
      const t = window.DL_REBAR_BUILTIN_CATALOG.find(x => x.id === tid);
      const st = t.studioState;
      const sgs = window.DL_REBAR_SPRAY.compileLayersToSprayGroups(
        'psci_girder', t.defaultParams, st.cover, st.layers, st.activePattern, st.cutRatio, st.stirrupZone
      );
      const ev = window.DL_REBAR_SPRAY.evaluateSprayGroups3D('psci_girder', t.defaultParams, st.cover, sgs, 64);
      out[tid] = {
        total_steel_kg: ev.total_steel_kg,
        hysd_steel_kg: ev.hysd_steel_kg,
        pt_strand_kg: ev.pt_strand_kg,
        concrete_m3: ev.concrete_m3,
      };
    }
    console.log(JSON.stringify(out));
    """
    proc = subprocess.run(["node", "-e", node_script], cwd=str(ROOT), capture_output=True, text=True, check=True)
    js_results = json.loads(proc.stdout.strip().splitlines()[-1])

    for tid, py_v in py_results.items():
        js_v = js_results[tid]
        for k in ("total_steel_kg", "hysd_steel_kg", "pt_strand_kg", "concrete_m3"):
            rel_err = abs(py_v[k] - js_v[k]) / max(1e-6, abs(py_v[k]))
            assert rel_err < 1e-5, f"{tid} Py<->JS mismatch on {k}: py={py_v[k]} vs js={js_v[k]}"


def test_k120_bidirectional_autolisp_endpoints_and_roundtrip():
    """Verify export-lsp, export-sd-dxf (0 audit errors, 21 layers), export-sd-pdf, psci-sd-svg & import-lsp."""
    from app.rebar_builtin_catalog import get_default_builtin_for_component
    from app.rebar_template_store import get_store_snapshot, delete_custom_template
    from app.server import app

    client = TestClient(app)
    pi01 = get_default_builtin_for_component("psci_girder")
    base_payload = {
        "component": "psci_girder",
        "params": dict(pi01["defaultParams"]),
        "cover": pi01["cover"],
        "concreteGrade": pi01["concreteGrade"],
        "steelGrade": pi01["steelGrade"],
        "templateName": pi01["name"],
        "layers": pi01["studioState"]["layers"],
    }

    # 1) Export .LSP
    r_lsp = client.post("/api/rebar-studio/export-lsp", json=base_payload)
    assert r_lsp.status_code == 200
    lsp_text = r_lsp.text
    assert "DL-SD-LSP-1.0" in lsp_text
    assert "(setq *DL_PARAMS*" in lsp_text
    assert "(setq *DL_BARS*" in lsp_text
    assert "(defun c:LGIRDER" in lsp_text
    assert '_.DIMLINEAR' in lsp_text

    # 2) Export 21-Layer SD .DXF (0 ezdxf audit errors!)
    r_dxf = client.post("/api/rebar-studio/export-sd-dxf", json=base_payload)
    assert r_dxf.status_code == 200
    doc = ezdxf.read(io.StringIO(r_dxf.content.decode("utf-8", errors="ignore")))
    aud = doc.audit()
    assert len(aud.errors) == 0, f"21-layer SD DXF had audit errors: {aud.errors}"
    layer_names = {ly.dxf.name for ly in doc.layers}
    for must_ly in ("CONCRETE", "REBAR_MAIN", "REBAR_STIRRUP", "REBAR_WEB_SKIN", "REBAR_DOT", "DIMENSIONS", "BAR_LABELS", "SCHEDULE_SHAPES"):
        assert must_ly in layer_names, f"Missing semantic layer {must_ly} in exported 21-layer DXF"
    dims = list(doc.modelspace().query("DIMENSION"))
    assert len(dims) >= 24, f"Expected >=24 associative DIMENSION entities, got {len(dims)}"

    # 3) Export Vector Color .PDF & Live Dark/White SVGs
    r_pdf = client.post("/api/rebar-studio/export-sd-pdf", json={**base_payload, "theme": "dark"})
    assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")

    for thm in ("dark", "light"):
        r_svg = client.post("/api/rebar-studio/psci-sd-svg", json={**base_payload, "theme": thm})
        assert r_svg.status_code == 200
        js_svg = r_svg.json()
        assert js_svg["ok"] is True and "<svg" in js_svg["svg"]
        assert js_svg["audit"]["audit_errors"] == 0
        assert js_svg["audit"]["layer_count"] >= 21

    # 4) Bidirectional Import .LSP (both Hybrid DL-SD and Standalone AutoCAD L-Girder .LSP)
    created_ids: list[str] = []
    try:
        r_imp1 = client.post(
            "/api/rebar-studio/import-lsp",
            json={"lsp_text": lsp_text, "filename": "ROUNDTRIP_45m_L_GIRDER.lsp", "save_to_store": True},
        )
        assert r_imp1.status_code == 200
        j1 = r_imp1.json()
        assert j1["ok"] is True
        tpl1 = j1["template"]
        created_ids.append(tpl1["id"])
        assert j1["cad_layers_count"] >= 21
        assert abs(float(tpl1["totalSteelKg"]) - 35447.57) < 1.0, f"Round-trip steel mismatch: {tpl1['totalSteelKg']}"
        assert j1["eval_3d_summary"]["irc112_pass"] is True

        standalone_p = Path(r"C:\Users\LAPTOP PC\Downloads\Autolisp_45m_L_Girder_Test\REINFORCEMENT_DETAILS_45m_L_GIRDER.lsp")
        if standalone_p.is_file():
            r_imp2 = client.post(
                "/api/rebar-studio/import-lsp",
                json={"lsp_text": standalone_p.read_text(encoding="utf-8"), "filename": standalone_p.name, "save_to_store": True},
            )
            assert r_imp2.status_code == 200
            j2 = r_imp2.json()
            assert j2["ok"] is True
            tpl2 = j2["template"]
            created_ids.append(tpl2["id"])
            assert j2["layers_count"] == 13
            assert len(tpl2["studioState"]["layers"]) == 13
            assert j2["eval_3d_summary"]["irc112_pass"] is True
    finally:
        for cid in created_ids:
            try:
                delete_custom_template(cid)
            except Exception:
                pass
        snap_after = get_store_snapshot()
        remaining = {t["id"] for t in snap_after.get("custom_templates", [])}
        assert not (set(created_ids) & remaining)


def test_k120_midas_optimizer_and_stage3_psci_autolisp_sync():
    """Verify MIDAS optimizer tunes custom .lsp templates and Stage-3 exports synced 21-layer .lsp/.dxf/.pdf."""
    from app.parametric_gfc_context import extract_unified_gfc_context
    from app.parametric_gfc_dxf_engine import generate_complete_5sheet_gfc_pack
    from app.rebar_auto_optimizer import optimize_component_economical_rebar
    from app.rebar_autolisp_engine import generate_psci_parametric_lsp, parse_imported_lsp_to_template
    from app.server import app

    # 1) Create an under-reinforced custom .lsp template (small stirrups T10 @ 250) and verify MIDAS tunes Dia/Spacing
    under_lsp = generate_psci_parametric_lsp({
        "templateName": "Custom Under-Stirrup L-Girder LSP",
        "params": {"span": 44500, "girderD": 2720, "slabT": 220, "webB": 300, "bulbW": 900, "topFlangeW": 1200, "endBlockL": 2300, "taperL": 2000, "nGirders": 4, "girderSpacing": 2200, "deckW": 8400},
        "layers": [
            {"id": 1, "mark": "PT1", "role": "pt_tendon", "dia": 16, "qty": 6, "mode": "count", "strandsPerCable": 19, "ductDiaMm": 90, "shape": "PT (Parabolic)", "visible": True},
            {"id": 2, "mark": "a1", "role": "tie", "dia": 10, "qty": 275, "mode": "spacing", "shape": "51 (135° Tie)", "legs": 4, "visible": True},
            {"id": 3, "mark": "b1", "role": "top_bar", "dia": 12, "qty": 10, "mode": "count", "shape": "00 (Straight)", "visible": True},
            {"id": 4, "mark": "g1", "role": "main", "dia": 16, "qty": 6, "mode": "count", "shape": "00 (Straight)", "visible": True},
            {"id": 5, "mark": "e1", "role": "shear_loop", "dia": 12, "qty": 200, "mode": "spacing", "shape": "51 (135° Tie)", "visible": True},
            {"id": 6, "mark": "j1", "role": "bulb_link", "dia": 10, "qty": 150, "mode": "spacing", "shape": "51 (135° Tie)", "visible": True},
            {"id": 7, "mark": "PB1", "role": "haunch", "dia": 20, "qty": 60, "mode": "spacing", "shape": "77 (Helical)", "visible": True},
        ],
    })
    parsed_under = parse_imported_lsp_to_template(under_lsp, filename="UNDER_STIRRUP.lsp")
    custom_tpl = parsed_under["template"]

    psci_opt = optimize_component_economical_rebar({
        "component": "psci_girder",
        "bridge_component": "rcc_girder",
        "params": {"span": 44500, "deckW": 8400, "girderD": 2720, "slabT": 220, "webB": 300, "bulbW": 900, "topFlangeW": 1200, "endBlockL": 2300, "taperL": 2000},
        "fck_mpa": 45.0,
        "fy_mpa": 500.0,
        "station_forces": [
            {"ratio": 0.05, "mu_pos": 4500.0, "mu_neg": 0.0, "vu": 3400.0, "pu": 0.0},
            {"ratio": 0.25, "mu_pos": 18200.0, "mu_neg": 0.0, "vu": 1950.0, "pu": 0.0},
            {"ratio": 0.50, "mu_pos": 24500.0, "mu_neg": 0.0, "vu": 350.0, "pu": 0.0},
        ],
        "custom_templates": [custom_tpl],
    })
    assert psci_opt["winner"]["all_pass"] is True, f"Optimizer failed to satisfy high-shear 45m PSC girder: {psci_opt}"
    # Verify winner's tuned layers export cleanly back into a valid 21-layer AutoLISP program!
    winner_lsp = generate_psci_parametric_lsp({
        "templateName": psci_opt["winner"]["name"],
        "params": {"span": 44500, "girderD": 2720, "slabT": 220, "webB": 300, "bulbW": 900, "topFlangeW": 1200, "endBlockL": 2300, "taperL": 2000},
        "layers": psci_opt["winner"]["layers"],
    })
    assert "(defun c:LGIRDER" in winner_lsp and "SCHEDULE OF BEAM REINFORCEMENT" in winner_lsp

    # Verify Stage-3 /api/stage3/psci-autolisp-pack and GFC ZIP Pack include synced 21-layer .lsp + .dxf + .pdf
    client = TestClient(app)
    s3_payload = {
        "P": {"type": "psci", "L": 45.0, "spans": 1, "W": 8.4, "nG": 4, "D": 2.72, "ds": 0.22, "fck": 45},
        "theme": "dark",
    }
    r_s3 = client.post("/api/stage3/psci-autolisp-pack", json=s3_payload)
    assert r_s3.status_code == 200
    j_s3 = r_s3.json()
    assert j_s3["ok"] is True
    assert j_s3["audit"]["audit_errors"] == 0
    assert j_s3["lsp_filename"].endswith(".lsp")
    assert j_s3["dxf_filename"].endswith("_21LAYER.dxf")

    with tempfile.TemporaryDirectory() as tmpd:
        ctx_psci = extract_unified_gfc_context(s3_payload)
        pack_res = generate_complete_5sheet_gfc_pack(ctx_psci, Path(tmpd), dpi=90)
        assert "psci_autolisp_sd" in pack_res
        with zipfile.ZipFile(pack_res["zip_path"], "r") as zf:
            names = zf.namelist()
            assert any(n.startswith("SH03A_PSC_L_GIRDER_SD_AUTOLISP_") and n.endswith(".lsp") for n in names)
            assert any(n.startswith("SH03A_PSC_L_GIRDER_SD_21LAYER_") and n.endswith(".dxf") for n in names)
            assert any(n.startswith("SH03A_PSC_L_GIRDER_SD_COLOR_") and n.endswith(".pdf") for n in names)
