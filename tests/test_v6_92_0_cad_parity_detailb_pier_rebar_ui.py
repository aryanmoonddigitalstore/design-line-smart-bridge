"""Comprehensive Regression Suite for v6.92.0 (K-253, K-254, K-255, K-256, K-257):
- K-253: Pile Abutment Preview<->DXF<->PDF 1:1 Parity + Consulting-Grade CAD Rebuild (0 undeclared layers,
         snapped scales, zero dead zone, Front Elevation T-T, abut_type/cap_profile/wing_wall + live rebar sync)
- K-254: Standard GAD Enlarged Pier Closer View DETAIL - 'B' (SH-01 callout + SH-02 1:50 detail + zero overlap)
- K-255: Live Component-Driven Pier/Pier-Cap Reinforcement (pile_pier_parametric, SH04, gfc_live_rebar_overlay,
         PR-01..04 cutwater/ties/crossties, CR-01..04 multi-col top hinge, PC-01..05 profile gating & pedestals,
         56/56 Py<->JS 0.0000% parity)
- K-256: Post-MIDAS 1.01 (5 deficit) Root-Cause Elimination (PL-01 T20@125, segment_ast_checker effective width
         & extra-check surfacing, rebar_auto_optimizer PL-01/SL-06/PC-05 options, midas_plugin inline apply & ecoList fallback)
- K-257: Whole-App UI Systematic Redesign (unified 11-16px typography tokens, 34px/28px control heights,
         0 <11px fonts, aligned grids, concise copy, Dark Mode vars, Cache-Control no-store)
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient

from app.app_paths import APP_VERSION

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_01_version_base_html_and_cache_control() -> None:
    assert tuple(int(x) for x in APP_VERSION.split(".")[:3]) >= (6, 92, 0)
    base_html = PROJECT_ROOT / "assets" / "Design Line Smart Bridge.html"
    assert base_html.stat().st_size == 809216
    wrapper = (PROJECT_ROOT / "app" / "html_wrapper.py").read_text(encoding="utf-8")
    assert f"/static/midas_plugin.css?v={APP_VERSION}" in wrapper
    assert f"/static/midas_plugin.js?v={APP_VERSION}" in wrapper

    from app.server import app
    client = TestClient(app)
    r_root = client.get("/")
    assert r_root.status_code == 200
    cc = r_root.headers.get("cache-control", "").lower()
    assert "no-store" in cc and "no-cache" in cc
    r_css = client.get(f"/static/midas_plugin.css?v={APP_VERSION}")
    assert r_css.status_code == 200
    assert "no-cache" in r_css.headers.get("cache-control", "").lower()


def test_02_k253_pile_abutment_consulting_cad_and_live_overrides() -> None:
    from app.components.pile_abutment_parametric import (
        PILE_ABUTMENT_NAMED_SHEETS,
        generate_pile_abutment_dxf,
    )

    sid1 = PILE_ABUTMENT_NAMED_SHEETS[0]["sheet_id"]
    sid2 = PILE_ABUTMENT_NAMED_SHEETS[1]["sheet_id"]

    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        # 1) Counterfort + chamfered + splayed_30 + live rebar override
        P_ab = {
            "type": "psci", "nSpans": 3, "span": 30.0, "cw": 10.5, "W": 12.0, "nG": 4,
            "foundAbut": "pile12", "abutType": "counterfort", "afN": 10, "afD": 1.2, "afLen": 18.0,
            "H": 7.5, "fck": 35, "fy": 500,
        }
        sh = {"abut_type": "counterfort", "abut_cap_profile": "chamfered", "wing_wall_type": "splayed_30"}
        live_layers = [{"mark": "PC1", "dia": 32, "spacing": 125}, {"mark": "W1", "dia": 28, "spacing": 120}]

        dxf1 = tdp / "ab_sh1.dxf"
        m1 = generate_pile_abutment_dxf(sid1, dxf1, app_P=P_ab, overrides={"component_shapes": sh}, live_layers=live_layers, live_cover=60.0)
        assert m1.get("audit_errors", 0) == 0
        doc1 = ezdxf.readfile(str(dxf1))
        declared1 = {ly.dxf.name for ly in doc1.layers}
        used1 = {e.dxf.layer for e in doc1.modelspace() if hasattr(e.dxf, "layer")}
        assert "REBAR_DIST" not in used1
        assert used1 - declared1 == set(), f"Undeclared layers in SH01: {used1 - declared1}"
        texts1 = " ".join(
            (e.dxf.text if e.dxftype() == "TEXT" else e.plain_text())
            for e in doc1.modelspace() if e.dxftype() in ("TEXT", "MTEXT")
        )
        assert "PG1" in texts1
        assert "32" in texts1 and "125" in texts1

        dxf2 = tdp / "ab_sh2.dxf"
        m2 = generate_pile_abutment_dxf(sid2, dxf2, app_P=P_ab, overrides={"component_shapes": sh}, live_layers=live_layers, live_cover=60.0)
        assert m2.get("audit_errors", 0) == 0
        doc2 = ezdxf.readfile(str(dxf2))
        declared2 = {ly.dxf.name for ly in doc2.layers}
        used2 = {e.dxf.layer for e in doc2.modelspace() if hasattr(e.dxf, "layer")}
        assert used2 - declared2 == set(), f"Undeclared layers in SH02: {used2 - declared2}"
        texts2 = " ".join(
            (e.dxf.text if e.dxftype() == "TEXT" else e.plain_text())
            for e in doc2.modelspace() if e.dxftype() in ("TEXT", "MTEXT")
        )
        assert "FRONT ELEVATION" in texts2.upper() or "SECTION T-T" in texts2.upper()
        assert "COUNTERFORT" in texts2.upper()
        assert "28" in texts2 and "120" in texts2


def test_03_k253_preview_dxf_pdf_sheet_mapping_and_bundle_parity() -> None:
    from app.component_template_bundle import (
        NATIVE_2D_SHAPE_REGISTRY,
        _DEFAULT_2D_SHEETS_BY_COMP,
        _map_abutment_sheet_id_for_pile,
        _map_pier_sheet_id_for_pile,
    )
    from app.components.pile_abutment_parametric import PILE_ABUTMENT_NAMED_SHEETS
    from app.components.pile_pier_parametric import PILE_PIER_NAMED_SHEETS

    sh1_ab = PILE_ABUTMENT_NAMED_SHEETS[0]["sheet_id"]
    sh2_ab = PILE_ABUTMENT_NAMED_SHEETS[1]["sheet_id"]
    assert _map_abutment_sheet_id_for_pile("01_Abutment_Foundation") == sh1_ab
    assert _map_abutment_sheet_id_for_pile("02_Abutment_Wall_Rebar") == sh2_ab
    assert _map_abutment_sheet_id_for_pile("03_Abutment_Return_Wall") == sh2_ab

    sh1_pr = PILE_PIER_NAMED_SHEETS[0]["sheet_id"]
    sh2_pr = PILE_PIER_NAMED_SHEETS[1]["sheet_id"]
    assert _map_pier_sheet_id_for_pile("01_Pier_Pile_Cap") == sh1_pr
    assert _map_pier_sheet_id_for_pile("02_Pier_Shaft_Rebar") == sh2_pr
    assert _map_pier_sheet_id_for_pile("02_Pier_Cap_Rebar", comp_id="pier_cap") == sh2_pr

    assert "pier_circ" in _DEFAULT_2D_SHEETS_BY_COMP
    assert "pier_circ" in NATIVE_2D_SHAPE_REGISTRY
    assert "pier_cap" in NATIVE_2D_SHAPE_REGISTRY
    # PC-05 registered for pier_cap
    pc_reg = json.dumps(NATIVE_2D_SHAPE_REGISTRY["pier_cap"])
    assert "PC-05" in pc_reg


def test_04_k254_standard_gad_detail_b_pier_closer_view() -> None:
    from app.components.universal_standard_gad_parametric import (
        build_standard_gad_spec,
        generate_standard_gad_sh01,
        generate_standard_gad_sh02,
    )

    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        # Multi-span mixed stepped transition pier
        P = {"type": "psci", "nSpans": 3, "span": 30.0, "cw": 10.5, "W": 12.0, "nG": 4,
             "pierType": "hammer", "foundPier": "pile12", "foundAbut": "open"}
        sh = {"pier_type": "hammer", "pier_cap_profile": "curved", "bearing_style": "pot_ptfe"}
        g3d = {"piers": [{"name": "P1", "pier_type": "hammer", "cap_step_mm": 350.0, "step_side": "right",
                          "ped_h_left_mm": 350.0, "ped_h_right_mm": 250.0,
                          "girder_depth_left_mm": 1900.0, "girder_depth_right_mm": 1450.0,
                          "cap_top_rl_left_m": 106.05, "cap_top_rl_right_m": 106.40}]}
        spec = build_standard_gad_spec(app_P=P, component_shapes=sh, geometry_3d=g3d)
        p1, p2 = tdp / "gad_sh1.dxf", tdp / "gad_sh2.dxf"
        m1 = generate_standard_gad_sh01(spec, p1)
        m2 = generate_standard_gad_sh02(spec, p2)
        assert m1.get("audit_errors", 0) == 0
        assert m2.get("audit_errors", 0) == 0

        doc1 = ezdxf.readfile(str(p1))
        t1 = " ".join((e.dxf.text if e.dxftype() == "TEXT" else e.plain_text())
                      for e in doc1.modelspace() if e.dxftype() in ("TEXT", "MTEXT"))
        assert "DETAIL" in t1.upper() and "'B'" in t1.upper()

        doc2 = ezdxf.readfile(str(p2))
        t2 = " ".join((e.dxf.text if e.dxftype() == "TEXT" else e.plain_text())
                      for e in doc2.modelspace() if e.dxftype() in ("TEXT", "MTEXT"))
        assert "DETAIL - 'B'" in t2.upper() or "DETAIL-'B'" in t2.upper()
        assert "PIER CAP" in t2.upper()
        assert "STOPPER" in t2.upper() or "ARRESTOR" in t2.upper()
        assert "350" in t2

        # Single-span should NOT render Detail - 'B'
        P1 = {"type": "tbeam", "nSpans": 1, "span": 20.0, "cw": 10.5, "W": 12.0, "foundAbut": "open"}
        spec1 = build_standard_gad_spec(app_P=P1)
        p2_1s = tdp / "gad_1span_sh2.dxf"
        m2_1s = generate_standard_gad_sh02(spec1, p2_1s)
        assert m2_1s.get("audit_errors", 0) == 0
        doc2_1s = ezdxf.readfile(str(p2_1s))
        t2_1s = " ".join((e.dxf.text if e.dxftype() == "TEXT" else e.plain_text())
                         for e in doc2_1s.modelspace() if e.dxftype() in ("TEXT", "MTEXT"))
        assert "DETAIL - 'B'" not in t2_1s.upper()


def test_05_k255_live_component_pier_dxf_and_56_template_py_js_parity() -> None:
    from app.components.pile_pier_parametric import PILE_PIER_NAMED_SHEETS, generate_pile_pier_dxf
    from app.rebar_builtin_catalog import BUILTIN_REBAR_CATALOG, get_builtin_by_id
    from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d

    # 1) Verify catalog upgrades
    pl01 = get_builtin_by_id("PL-01")
    pl01_layers = pl01["studioState"]["layers"]
    f3 = next(l for l in pl01_layers if l["mark"] == "F3")
    f4 = next(l for l in pl01_layers if l["mark"] == "F4")
    assert f3["qty"] == 125 and f4["qty"] == 125
    assert any(l["role"] == "hinge_hoop" for l in get_builtin_by_id("CR-03")["studioState"]["layers"])
    for tid in ("PC-02", "PC-03", "PC-04"):
        assert any(l["mark"] == "PC7" for l in get_builtin_by_id(tid)["studioState"]["layers"])
    assert any(l["mark"] == "PC6" for l in get_builtin_by_id("PC-05")["studioState"]["layers"])

    # 2) Verify pile_pier_parametric live rebar + pointed prow + dynamic title
    sid2 = PILE_PIER_NAMED_SHEETS[1]["sheet_id"]
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        p_dxf = tdp / "pier_pointed.dxf"
        meta = generate_pile_pier_dxf(
            p_dxf, sheet_id=sid2,
            app_P={"type": "psci", "nSpans": 3, "span": 30.0, "cw": 10.5, "W": 12.0, "pierType": "wall", "foundPier": "pile12"},
            overrides={"component_shapes": {"pier_type": "wall", "pier_wall_cutwater": "pointed", "pier_cap_profile": "curved"}},
            rebar_cfgs={"pier_rect": {"template_id": "PR-02", "cover": 50, "layers": [{"mark": "M1", "dia": 28, "spacing": 125}]}},
        )
        assert meta.get("audit_errors", 0) == 0
        doc = ezdxf.readfile(str(p_dxf))
        txt = " ".join((e.dxf.text if e.dxftype() == "TEXT" else e.plain_text())
                       for e in doc.modelspace() if e.dxftype() in ("TEXT", "MTEXT"))
        assert "28" in txt and "125" in txt

        # Multi-column circular pier must NOT print "WALL-TYPE PIER SHAFT SCHEDULE"
        p_circ = tdp / "pier_multi.dxf"
        generate_pile_pier_dxf(
            p_circ, sheet_id=sid2,
            app_P={"type": "psci", "nSpans": 3, "span": 30.0, "cw": 10.5, "W": 12.0, "pierType": "multi", "foundPier": "pile12"},
            overrides={"component_shapes": {"pier_type": "multi", "pier_cap_profile": "flat"}},
        )
        doc_c = ezdxf.readfile(str(p_circ))
        txt_c = " ".join((e.dxf.text if e.dxftype() == "TEXT" else e.plain_text())
                         for e in doc_c.modelspace() if e.dxftype() in ("TEXT", "MTEXT"))
        assert "WALL-TYPE PIER SHAFT SCHEDULE" not in txt_c.upper()

    # 3) Verify 56/56 Python <-> JS 0.0000% parity via Node
    py_summary = {}
    for tpl in BUILTIN_REBAR_CATALOG:
        geo = dict(tpl.get("defaultParams") or {})
        st = tpl.get("studioState") or {}
        grps = compile_layers_to_spray_groups(
            tpl["studioComp"], geo, tpl.get("cover", 50), st.get("layers", []),
            st.get("activePattern", "uniform_straight"),
            float(st.get("cutRatio", 0.0) or 0.0),
            st.get("stirrupZone", "zoned_3"),
        )
        ev = evaluate_spray_groups_3d(tpl["studioComp"], geo, tpl.get("cover", 50), grps)
        py_bars = sum(int(g.get("count") or 0) for g in (ev.get("groups_eval") or []))
        py_summary[tpl["id"]] = (py_bars, round(float(ev["total_steel_kg"]), 3))

    js_script = r"""
const fs = require('fs');
const vm = require('vm');
const sandbox = { window: {}, console };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync('frontend/rebar_spray_engine.js', 'utf8'), sandbox);
vm.runInNewContext(fs.readFileSync('frontend/rebar_builtin_catalog.js', 'utf8'), sandbox);
const cat = sandbox.window.DL_REBAR_BUILTIN_CATALOG || [];
const out = {};
for (const tpl of cat) {
  const geo = Object.assign({}, tpl.defaultParams || {});
  const st = tpl.studioState || {};
  const grps = sandbox.window.DL_REBAR_SPRAY.compileLayersToSprayGroups(
    tpl.studioComp, geo, tpl.cover || 50, st.layers || [],
    st.activePattern || 'uniform_straight', Number(st.cutRatio || 0), st.stirrupZone || 'zoned_3'
  );
  const ev = sandbox.window.DL_REBAR_SPRAY.evaluateSprayGroups3D(tpl.studioComp, geo, tpl.cover || 50, grps);
  const bars = (ev.groups_eval || []).reduce((a, g) => a + (Number(g.count) || 0), 0);
  out[tpl.id] = [bars, Math.round(Number(ev.total_steel_kg || 0) * 1000) / 1000];
}
console.log(JSON.stringify(out));
"""
    proc = subprocess.run(["node", "-e", js_script], cwd=str(PROJECT_ROOT), capture_output=True, text=True, check=True)
    js_summary = json.loads(proc.stdout.strip())
    assert len(py_summary) == 56 and len(js_summary) == 56
    mismatches = [k for k in py_summary if list(py_summary[k]) != js_summary.get(k)]
    assert mismatches == [], f"Py<->JS parity mismatches: {mismatches}"


def test_06_k256_zero_101_deficit_and_optimizer_coverage() -> None:
    from app.rebar_auto_optimizer import optimize_component_economical_rebar
    from app.segment_ast_checker import evaluate_studio_segment_ast
    from app.rebar_builtin_catalog import get_builtin_by_id

    # PL-01 default at pcD=1600 M35 must pass cleanly (no 1.01 cliff)
    pl01 = get_builtin_by_id("PL-01")
    geo_pl = {"pcX": 5100, "pcY": 12300, "pcD": 1600, "pileD": 1200, "pileLen": 15000, "nPilesX": 2, "nPilesY": 4, "fck": 35, "fy": 500}
    res_pl = evaluate_studio_segment_ast({
        "component": "pile_cap", "layers": pl01["studioState"]["layers"], "params": geo_pl, "cover": pl01["cover"],
        "forces": {"M_hog_kNm": 3500, "M_sag_kNm": 8500, "V_kN": 4200},
    })
    assert res_pl["worst_dc"] <= 1.001, f"PL-01 unexpected fail: {res_pl['worst_dc']}"

    # Auto-optimizer must return non-empty passing options for PL-01 heavy uplift, SL-06 heavy deck, PC-05 stepped cap
    opt_pl = optimize_component_economical_rebar({
        "component": "pile_cap", "params": geo_pl, "forces": {"M_hog_kNm": 14000, "M_sag_kNm": 18000, "V_kN": 6000},
    })
    assert opt_pl.get("options"), "PL-01 optimizer returned empty options!"
    assert any(o.get("all_pass") for o in opt_pl["options"])

    geo_sl = {"slL": 2800, "slW": 12000, "slT": 250, "fck": 35, "fy": 500}
    opt_sl = optimize_component_economical_rebar({
        "component": "solid_slab", "bridge_component": "deck_slab", "params": geo_sl,
        "forces": {"M_sag_kNm": 65, "M_hog_kNm": 80, "V_kN": 120},
    })
    assert opt_sl.get("options"), "SL-06 optimizer returned empty options!"
    assert any(o.get("all_pass") for o in opt_sl["options"])

    geo_pc5 = {"capW": 2400, "capL": 10500, "capD": 1500, "capStepH": 350, "stepSide": "right", "nGirders": 4, "fck": 35, "fy": 500}
    opt_pc5 = optimize_component_economical_rebar({
        "component": "pier_cap", "params": geo_pc5, "forces": {"M_hog_kNm": 9500, "M_sag_kNm": 4000, "V_kN": 5200},
    })
    assert opt_pc5.get("options"), "PC-05 optimizer returned empty options!"
    assert any(o.get("all_pass") for o in opt_pc5["options"])
    assert opt_pc5["options"][0].get("base_template_id") == "PC-05"


def test_07_k257_whole_app_ui_typography_and_alignment_tokens() -> None:
    css = (PROJECT_ROOT / "frontend" / "midas_plugin.css").read_text(encoding="utf-8")
    for tok in ("--dl-fs-micro: 11px", "--dl-fs-label: 12px", "--dl-fs-body: 13px", "--dl-ctl-h: 34px", "--dl-ctl-h-sm: 28px"):
        assert tok in css, f"Missing design token: {tok}"
    assert ".dl-f-meta" in css and ".dl-cs-grid.cols-4" in css and ".dl-kpi-chip" in css

    # Verify ZERO <11px font-size across CSS and all 7 UI JS files
    ui_files = [
        "frontend/midas_plugin.css",
        "frontend/stage1_upgrade.js",
        "frontend/foundation_studio_panel.js",
        "frontend/dual_check_panel.js",
        "frontend/midas_plugin.js",
        "frontend/template_bundle_manager.js",
        "frontend/rebar_studio_panel.js",
        "frontend/component_shape_settings.js",
    ]
    tiny_re = re.compile(r"font-size\s*:\s*([0-9]|10(?:\.\d+)?)px", re.IGNORECASE)
    for rel in ui_files:
        txt = (PROJECT_ROOT / rel).read_text(encoding="utf-8")
        hits = tiny_re.findall(txt)
        assert not hits, f"Found <11px font-size in {rel}: {hits[:5]}"
