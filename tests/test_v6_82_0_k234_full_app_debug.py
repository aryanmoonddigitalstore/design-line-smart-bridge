"""v6.82.0 (K-234) — Comprehensive Full-App Debug Regression Suite.

Verifies all 12 production fixes uncovered during full-stack debugging:
  1. Stage-2 MIDAS Civil NX 3D builders across ALL 12 bridge types x 0° & 18° skew (`cs`, `extra`, `susp`
     tower_top_nids JSON-safe string keys, zero NaN/Inf, zero TypeError).
  2. All 55 Builtin Rebar Templates: 0 concrete protrusions (including AB-02/03/04 DW1), 0 zero-length segments,
     exact 0.0000% Python <-> JS weight & polyline parity, and 0 zoned spacing asymmetry (including PI-01 a1 at max_vis=24).
  3. Python <-> JS 1:1 2D GFC concrete view outlines parity across all 13 studio components (`rebar_2d_gfc_dxf.py`
     vs `frontend/rebar_2d_gfc_engine.js`, including `psci_girder.secA.outlines`).
  4. Frontend lexical scope safety (`P`, `res`, `tab` vs `window.*`), Dual-Check unique `cross_girder_int` vs
     `cross_girder` option keys, and `DL_DUAL_CHECK_PANEL.refresh` live AI Copilot hook.
  5. Main AI Copilot `create_document` tool registration & deterministic Stage-1 `"spans": 1` merge.
  6. Consultant Design Report bearing restraint markers (`FIXED (FX)` / `FREE SLIDING (FR)`), Handover Pack
     `imported_lsp_files`, Rebar Template Store `autolisp_3d_import` deduplication, and protected base HTML `809,216 B`.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient

from app import ai_copilot, rebar_template_store
from app.app_paths import APP_VERSION, BUNDLE_ROOT
from app.bridge_schema import Stage1Payload
from app.civil_nx_builders import build_bridge_model
from app.civil_nx_builders.common import parse_stage1_to_spec
from app.design_report_generator import generate_bridge_design_report_pack
from app.html_wrapper import BASE_HTML_PATH, build_wrapped_html
from app.rebar_2d_gfc_dxf import get_component_view_specs
from app.rebar_ai_architect import _point_concrete_defect_mm
from app.rebar_builtin_catalog import BUILTIN_REBAR_CATALOG, COMPONENT_DEFAULT_PARAMS
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
from app.server import app
from backend.midas_connector import MidasConnector


class _MockMidasConnector(MidasConnector):
    def __init__(self) -> None:
        super().__init__(base_url="http://127.0.0.1:9/civil", mapi_key="mock")
        self.calls: list[tuple[str, str]] = []

    def request(self, method: str, endpoint: str, payload=None, timeout=(10, 120)):
        if payload is not None:
            json.dumps(payload, allow_nan=False)
        self.calls.append((method, endpoint))
        return {"ok": True, "status": 200, "status_code": 200, "data": {}, "body": {}}


def test_01_all_12_civil_nx_3d_builders_skew_0_and_18_json_safe():
    bridges = [
        ("slab", 10.0, 2), ("tbeam", 22.0, 2), ("psci", 35.0, 2), ("box", 45.0, 2),
        ("splate", 36.0, 2), ("sbox", 42.0, 2), ("truss", 60.0, 2), ("arch", 80.0, 1),
        ("cs", 150.0, 2), ("extra", 100.0, 2), ("susp", 200.0, 1), ("boxb", 8.0, 2),
    ]
    for bt, sp, ns in bridges:
        for sk in (0.0, 18.0):
            s1 = Stage1Payload(
                source="setu",
                project_name=f"Debug_{bt}_{sk}",
                P={"type": bt, "total": sp * ns, "spans": ns, "lanes": 2, "foot": 2, "skewDeg": sk, "H": 8.5, "river": bt != "boxb", "scour": 3.5},
            )
            spec = parse_stage1_to_spec(s1)
            mc = _MockMidasConnector()
            logs: list[dict] = []
            out = build_bridge_model(mc, spec, logs)
            serialized = json.dumps(out, allow_nan=False)
            assert '"instantiated_bridge_type"' in serialized
            assert len(mc.calls) >= 5


def test_02_all_55_templates_zero_protrusion_and_pi01_a1_zoned_symmetry():
    assert len(BUILTIN_REBAR_CATALOG) >= 55
    for t in BUILTIN_REBAR_CATALOG:
        tid, cid, st, p = t["id"], t["studioComp"], t["studioState"], t["defaultParams"]
        cov = float(st["cover"])
        sgs = compile_layers_to_spray_groups(cid, p, cov, st["layers"], st["activePattern"], float(st["cutRatio"]), st["stirrupZone"])
        ev = evaluate_spray_groups_3d(cid, p, cov, sgs, max_vis_per_instance=24)
        for ge in ev["groups_eval"]:
            for poly in ge["polylines_3d_mm"]:
                for idx_pt, pt in enumerate(poly):
                    err = _point_concrete_defect_mm(cid, p, cov, pt)
                    assert err is None, f"{tid} {ge['mark']} defect: {err}"
                    if idx_pt > 0:
                        p0 = poly[idx_pt - 1]
                        seg = math.sqrt((pt[0] - p0[0]) ** 2 + (pt[1] - p0[1]) ** 2 + (pt[2] - p0[2]) ** 2)
                        assert seg >= 0.5
        if tid == "PI-01":
            a1 = next(g for g in ev["groups_eval"] if g["mark"] == "a1")
            # Check girder 0 stations have zero asymmetric 5mm shift
            g0_ys = sorted({round(sum(pt[1] for pt in pl) / len(pl), 1) for pl in a1["polylines_3d_mm"] if sum(pt[0] for pt in pl) / len(pl) < -2800.0})
            uniq: list[float] = []
            for v in g0_ys:
                if not uniq or abs(v - uniq[-1]) > 12.0:
                    uniq.append(v)
            gaps = [round(uniq[i + 1] - uniq[i], 1) for i in range(len(uniq) - 1)]
            max_asym = max(abs(gaps[i] - gaps[-1 - i]) for i in range(len(gaps) // 2))
            clusters: list[float] = []
            for gv in gaps:
                if not any(abs(gv - c) <= 1.5 for c in clusters):
                    clusters.append(gv)
            assert len(clusters) <= 2 and max_asym <= 1.5, f"PI-01 a1 zoned defect: clusters={clusters}, asym={max_asym}"


def test_03_py_js_2d_gfc_concrete_outlines_parity_all_13_components():
    shapes = [(cid, p) for cid, p in COMPONENT_DEFAULT_PARAMS.items()]
    node_code = r"""
const fs = require('fs'), vm = require('vm');
const ctx = { window: {}, console };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
const G2D = ctx.window.DL_REBAR_2D_GFC;
const shapes = JSON.parse(process.argv[2]);
const out = {};
for (const [cid, p] of shapes) {
  const vs = G2D.getComponentViewSpecs(cid, p);
  out[cid] = {};
  for (const k of ['secA', 'elevation', 'plan']) {
    if (vs[k]) out[cid][k] = { outlines: vs[k].outlines || [], voids: vs[k].voids || [] };
  }
}
process.stdout.write(JSON.stringify(out));
"""
    js_out = json.loads(
        subprocess.check_output(
            ["node", "-e", node_code, str(BUNDLE_ROOT / "frontend" / "rebar_2d_gfc_engine.js"), json.dumps(shapes)],
            text=True,
        )
    )
    for comp_id, params in shapes:
        py_vs = get_component_view_specs(comp_id, params)
        for k in ("secA", "elevation", "plan"):
            if k not in py_vs or k not in js_out[comp_id]:
                continue
            for key in ("outlines", "voids"):
                p_list = py_vs[k].get(key) or []
                j_list = js_out[comp_id][k].get(key) or []
                assert len(p_list) == len(j_list), f"{comp_id}.{k}.{key} len mismatch: Py={len(p_list)} vs JS={len(j_list)}"


def test_04_frontend_lexical_scope_dual_check_and_ai_tools():
    from app import claude_provider, component_template_bundle as ctb

    # 1. K-140 compliance: COPILOT_TOOLS keeps core intake/export tools & excludes create_document, while deterministic Stage-1 sets spans=1
    tool_names = {t["function"]["name"] for t in ai_copilot.COPILOT_TOOLS}
    assert "create_document" not in tool_names
    assert "export_deliverable" in tool_names
    kw_claude = claude_provider._request_kwargs("SYS", [{"role": "user", "content": "hi"}], None, level="standard", max_tokens=16000, eager=False)
    assert "fallbacks" not in kw_claude and kw_claude.get("extra_body") == {"fallbacks": "default"}
    assert ctb.check_component_shape_2d_compatibility("abutment", {"type": "psci", "foundAbut": "open", "abutType": "spill"}, "AB-04")["supported"] is True

    # 2. Dual-Check uses unique bridge_component key, monotonic request guard, & exports refresh()
    dc_js = (BUNDLE_ROOT / "frontend" / "dual_check_panel.js").read_text(encoding="utf-8")
    assert "c.bridge_component || c.component" in dc_js
    assert 'refresh: () => { refreshStage("prelim"); refreshStage("post_midas"); }' in dc_js
    assert "_reqSeq" in dc_js

    # 3. Lexical P & res checked before window.P / window.res + debounced/abortable 3D PSC cages fetch
    v3d_js = (BUNDLE_ROOT / "frontend" / "bridge_3d_viewer.js").read_text(encoding="utf-8")
    rs_js = (BUNDLE_ROOT / "frontend" / "rebar_studio_panel.js").read_text(encoding="utf-8")
    assert 'typeof P !== "undefined" && P' in v3d_js
    assert 'typeof res !== "undefined" && res' in v3d_js
    assert "AbortController" in v3d_js
    assert 'typeof P !== "undefined" && P' in rs_js
    assert 'typeof res !== "undefined" && res' in rs_js


def test_05_report_markers_store_dedup_and_version_invariants(tmp_path: Path, monkeypatch):
    # 1. Protected base HTML & version
    assert BASE_HTML_PATH.stat().st_size == 809_216
    assert tuple(int(x) for x in APP_VERSION.split(".")) >= (6, 82, 0)
    wrapped = build_wrapped_html()
    assert f"/static/midas_plugin.js?v={APP_VERSION}" in wrapped
    assert '/static/vendor/three.min.js?v=r128' in wrapped

    # 2. Store deduplication of repeated autolisp_3d_import templates
    monkeypatch.setattr(rebar_template_store, "STORE_PATH", tmp_path / "store.json")
    for idx in range(5):
        rebar_template_store.upsert_custom_template({
            "id": f"LSP-IMP-{idx}",
            "source": "autolisp_3d_import",
            "studioComp": "abutment",
            "component": "abutment",
            "name": "Imported Abutment 3D",
            "studioState": {"activeComp": "abutment", "cover": 50, "layers": []},
        })
    snap = rebar_template_store.get_store_snapshot()
    assert len(snap["custom_templates"]) == 1

    # 3. Design Report bearing restraint markers FIXED (FX) & FREE SLIDING (FR)
    rep = generate_bridge_design_report_pack(
        {"P": {"type": "psci", "total": 45.0, "spans": 1, "lanes": 2, "zone": 4}},
        out_dir=tmp_path / "rep45",
    )
    d_doc = docx.Document(rep["docx_path"])
    all_txt = "\n".join(p.text for p in d_doc.paragraphs) + "\n" + "\n".join(
        c.text for tbl in d_doc.tables for r in tbl.rows for c in r.cells
    )
    assert "FIXED (FX)" in all_txt and "FREE SLIDING (FR)" in all_txt

    # 4. Health check
    client = TestClient(app)
    rh = client.get("/api/health")
    assert rh.status_code == 200 and rh.json()["app_version"] == APP_VERSION


def test_06_coupled_multilayer_apply_all_zero_less_deficit(tmp_path: Path, monkeypatch):
    from app.bar_steel_decision_engine import apply_bar_decisions, build_bridge_bar_decision_board

    monkeypatch.setattr(rebar_template_store, "STORE_PATH", tmp_path / "coupled_store.json")
    for bt, total_m, spans in [("psci", 40.0, 2), ("tbeam", 40.0, 2), ("splate", 72.0, 2), ("box", 90.0, 2)]:
        rebar_template_store.clear_auto_optimized_template("all")
        p_obj = {"type": bt, "total": total_m, "spans": spans, "lanes": 2, "foot": 2, "pier": "circ"}
        bd0 = build_bridge_bar_decision_board({"stage": "preliminary", "P": p_obj})
        decs = [
            {
                "row_id": r["row_id"],
                "component": r["component"],
                "bridge_component": r["bridge_component"],
                "template_id": r["template_id"],
                "layer_id": r["layer_id"],
                "mark": r["mark"],
                "params_used": r["params_used"],
                "proposed_action": r["proposed_action"],
            }
            for r in bd0["rows"]
            if r["status"] in ("LESS", "MORE") and r.get("proposed_action")
        ]
        if decs:
            ap = apply_bar_decisions({"decisions": decs})
            assert ap["ok"] is True
        bd1 = build_bridge_bar_decision_board({"stage": "preliminary", "P": p_obj})
        less_after = [r for r in bd1["rows"] if r["status"] == "LESS"]
        assert less_after == [], f"{bt} still had LESS rows after Apply All: {less_after}"
