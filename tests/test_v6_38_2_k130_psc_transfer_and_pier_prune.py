"""Verification Suite for v6.38.2 (K-130 Engineering & AI Reforms):
1. Automatic pruning of stale per-pier overrides (`pierDepths`, `pierCapTops`, `pfRl`, `pfDf`, etc.) whenever `spans` is reduced across Stage-1 JS, `midas_plugin.js`, and `ai_copilot.py`.
2. True Stage-1 preliminary PSC prestress transfer compression check (`0.50·f_ci`, IRC:112 Cl. 7.9.2) + 2-stage post-deck stressing check (`0.48·f_ck`, IRC:112 Cl. 12.2.1) with configurable `fciRatio`.
3. Distinct Stage-2 MIDAS `CS1` (`0.50·f_ci`) vs `CS3` (`0.48·f_ck`) checks in `common.py` (never mislabeling `CS3` as `0.48·fci`) + improved `y_end = 0.38*sc_g` bottom-cable end draping in `psc_bridges.py`.
4. In-App AI Knowledge Base rules distinguishing Post-Tensioned (`psci`, `box`) vs Pretensioned girders (never recommending Pretensioned PVC strand debonding on Post-Tensioned ducted girders).
"""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Any

import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_v6382_version_and_protected_master_html() -> None:
    from app.app_paths import APP_VERSION
    from app.html_wrapper import BASE_HTML_PATH, build_wrapped_html

    assert tuple(int(x) for x in APP_VERSION.split(".")) >= (6, 38, 2)
    assert BASE_HTML_PATH.stat().st_size == 809_216
    wrapped = build_wrapped_html()
    assert f"/static/stage1_upgrade.js?v={APP_VERSION}" in wrapped
    assert f"/static/midas_plugin.js?v={APP_VERSION}" in wrapped


def test_v6382_stage1_browser_pier_pruning_and_psc_transfer_checks() -> None:
    from app.server import app

    port = _free_port()
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    time.sleep(1.2)

    js_errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda e: js_errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_function("() => typeof window.DL_BRIDGE !== 'undefined' && typeof window.DL_STAGE1 !== 'undefined'", timeout=20000)

            res_eval = page.evaluate(
                """() => {
                // 1. Test 3 spans -> 2 spans -> 1 span automatic pier override pruning!
                window.DL_BRIDGE.applySetuPatch({
                  type: 'psci',
                  spanAuto: false,
                  total: 90,
                  spans: 3,
                  pierDepthMode: 'individual',
                  pierDepths: { P1: { df: 7.0, rl: null }, P2: { df: 8.5, rl: null } },
                  pierCapTopMode: 'individual',
                  pierCapTops: { P1: { shaftH: 6.5, capBelow: null, capRl: null }, P2: { shaftH: 7.5, capBelow: null, capRl: null } }
                });
                const keys3 = Object.keys(P.pierDepths || {}).sort();

                // Reduce to 2 spans (only P1 exists; P2 must auto-prune!)
                window.DL_BRIDGE.applySetuPatch({ spans: 2, total: 60 });
                const keys2 = Object.keys(P.pierDepths || {}).sort();
                const capKeys2 = Object.keys(P.pierCapTops || {}).sort();

                // Reduce to 1 span (0 piers; P1 + pierDepthMode + pierCapTopMode must auto-prune!)
                window.DL_BRIDGE.applySetuPatch({ spans: 1, total: 45, fckG: 55, fciRatio: 0.80, dAuto: true });
                const keys1 = Object.keys(P.pierDepths || {});
                const capKeys1 = Object.keys(P.pierCapTops || {});
                const snap1 = window.DL_BRIDGE.snapshotStage1();

                // 2. Inspect Stage-1 PSC Transfer & Stage-2 checks on 1x45m M55 L-Girder
                const cks45_80 = (res && res.S && res.S.checks) ? res.S.checks : [];
                const tr80 = cks45_80.find(c => /Prestress transfer compression/i.test(c.label));
                const st2_80 = cks45_80.find(c => /Stage-2 post-deck stressing compression/i.test(c.label));

                window.DL_BRIDGE.applySetuPatch({ fciRatio: 0.75 });
                const tr75 = ((res && res.S && res.S.checks) || []).find(c => /Prestress transfer compression/i.test(c.label));
                window.DL_BRIDGE.applySetuPatch({ fciRatio: 0.85 });
                const tr85 = ((res && res.S && res.S.checks) || []).find(c => /Prestress transfer compression/i.test(c.label));

                // 3. Single-stage 22m psci & 40m PSC Box
                window.DL_BRIDGE.applySetuPatch({ type: 'psci', spans: 1, total: 22, fckG: 45, fciRatio: 0.80, dAuto: true });
                const cks22 = (res && res.S && res.S.checks) || [];
                const tr22 = cks22.find(c => /Prestress transfer compression/i.test(c.label));
                const st2_22 = cks22.find(c => /Stage-2 post-deck stressing compression/i.test(c.label));

                window.DL_BRIDGE.applySetuPatch({ type: 'box', spans: 1, total: 45, fckG: 50, fciRatio: 0.80, dAuto: true });
                const trBox = ((res && res.S && res.S.checks) || []).find(c => /Prestress transfer compression/i.test(c.label));

                // 4. Sweep all 12 bridge families with dAuto:true to ensure clean Superstructure pass
                const sweepSpecs = [
                  { type: 'slab', total: 10, spans: 1, fckG: 35 },
                  { type: 'tbeam', total: 36, spans: 2, fckG: 40 },
                  { type: 'psci', total: 60, spans: 2, fckG: 45, fciRatio: 0.80 },
                  { type: 'box', total: 90, spans: 2, fckG: 50, fciRatio: 0.80 },
                  { type: 'boxb', total: 16, spans: 2, fckG: 35 },
                  { type: 'splate', total: 40, spans: 1, fckD: 35 },
                  { type: 'sbox', total: 60, spans: 1, fckD: 40 },
                  { type: 'truss', total: 65, spans: 1, fckD: 35 },
                  { type: 'arch', total: 90, main: 90, spans: 1, steelGrade: 'E410', fckD: 40 },
                  { type: 'extra', total: 240, main: 120, spans: 3, fckG: 55 },
                  { type: 'cs', total: 400, main: 200, spans: 3, fckG: 55 },
                  { type: 'susp', total: 600, main: 350, spans: 3, fckD: 40 },
                ];
                const sweep = sweepSpecs.map(sp => {
                  window.DL_BRIDGE.applySetuPatch(Object.assign({ spanAuto: false, dAuto: true }, sp));
                  const supFails = ((res && res.checks) || []).filter(c => c.group === 'Superstructure' && c.status === 'fail').map(c => c.label);
                  return { type: sp.type, supFails };
                });

                return {
                  keys3, keys2, capKeys2, keys1, capKeys1,
                  pierDepthMode1: P.pierDepthMode,
                  pierCapTopMode1: P.pierCapTopMode,
                  snapPierDepthKeys: Object.keys((snap1.P && snap1.P.pierDepths) || {}),
                  tr80, st2_80, tr75, tr85, tr22, hasSt2On22m: Boolean(st2_22), trBox, sweep
                };
                }"""
            )
            browser.close()
    finally:
        srv.should_exit = True
        th.join(timeout=3.0)

    assert js_errors == [], f"Unexpected browser JS errors: {js_errors}"
    assert res_eval["keys3"] == ["P1", "P2"]
    assert res_eval["keys2"] == ["P1"] and res_eval["capKeys2"] == ["P1"]
    assert res_eval["keys1"] == [] and res_eval["capKeys1"] == []
    assert res_eval["pierDepthMode1"] == "auto" and res_eval["pierCapTopMode1"] == "auto"
    assert res_eval["snapPierDepthKeys"] == []

    assert res_eval["tr80"] is not None and res_eval["st2_80"] is not None
    assert "≤ 22.00 MPa" in res_eval["tr80"]["cap"]
    assert "≤ 26.40 MPa" in res_eval["st2_80"]["cap"]
    assert res_eval["tr85"]["util"] < res_eval["tr80"]["util"] < res_eval["tr75"]["util"]
    assert res_eval["tr80"]["status"] == "ok" and res_eval["st2_80"]["status"] == "ok"

    assert res_eval["tr22"] is not None and res_eval["hasSt2On22m"] is False
    assert res_eval["trBox"] is not None and res_eval["trBox"]["status"] == "ok"

    for item in res_eval["sweep"]:
        assert item["supFails"] == [], f"Unexpected Superstructure failure on {item['type']}: {item['supFails']}"


def test_v6382_midas_cs1_vs_cs3_separation_and_end_draping() -> None:
    from app.civil_nx_builders.common import Stage1Payload, extract_and_evaluate, parse_stage1_to_spec

    payload = Stage1Payload(
        source="setu",
        project_name="PSC_1x45m_M55",
        P={"type": "psci", "total": 45.0, "spans": 1, "W": 12.0, "lanes": 2, "fckG": 55, "fckD": 40, "fckS": 35, "fciRatio": 0.80},
        res={"S": {"D": 2.95, "ds": 0.22, "nG": 4, "sp": 3.0}},
    )
    spec = parse_stage1_to_spec(payload)
    assert abs(spec.fci_ratio - 0.80) < 1e-6

    class _FakeMidasConnector:
        def post_table(self, body: dict[str, Any]) -> dict[str, Any]:
            t_type = body.get("TABLE_TYPE")
            t_name = body.get("TABLE_NAME", "TBL")
            opt_cs = bool(body.get("OPT_CS"))
            if t_type == "COMPSECTBEAMSTRESS" and opt_cs:
                return {
                    "ok": True,
                    "data": {
                        t_name: {
                            "HEAD": ["Elem", "Stage", "Load", "Section Part", "Cb1(-y+z)", "Cb2(+y+z)", "Cb3(+y-z)", "Cb4(-y-z)", "Axial"],
                            "DATA": [
                                # CS1 Yard Release: -15.40 MPa (-15400 kPa) <= 22.00 MPa (0.50*0.80*55)
                                [101, "CS1", "Summation", "1", -4200.0, -4100.0, -15400.0, -15200.0, -9200.0],
                                # CS3 Day-28 Post-Deck Stressing: -24.96 MPa (-24960 kPa) <= 26.40 MPa (0.48*55)
                                [101, "CS3", "Summation", "1", -6800.0, -6700.0, -24960.0, -24500.0, -13800.0],
                            ],
                        }
                    },
                }
            if t_type == "COMPSECTBEAMSTRESS" and not opt_cs:
                return {
                    "ok": True,
                    "data": {
                        t_name: {
                            "HEAD": ["Elem", "Load", "Section Part", "Cb1(-y+z)", "Cb2(+y+z)", "Cb3(+y-z)", "Cb4(-y-z)", "Axial"],
                            "DATA": [
                                [101, "ULS_70R(CB:min)", "1", -18500.0, -18200.0, -12000.0, -11800.0, -11000.0],
                                [101, "SLS_70R(CB:max)", "1", -14200.0, -14000.0, -2100.0, -1900.0, -10500.0],
                                [101, "ULS_70R(CB:min)", "2", -8500.0, -8400.0, -2000.0, -1900.0, -3000.0],
                                [101, "SLS_70R(CB:min)", "2", -6200.0, -6100.0, -1200.0, -1100.0, -2200.0],
                            ],
                        }
                    },
                }
            return {"ok": True, "data": {t_name: {"HEAD": [], "DATA": []}}}

    meta = {
        "support_nodes": [1, 2],
        "check_disp_nodes": [10],
        "main_eids": [101],
        "has_cs": True,
        "final_stage": "CS4",
        "is_composite": True,
        "hand_dl_kn": 5200.0,
    }
    res_nx = extract_and_evaluate(_FakeMidasConnector(), spec, meta, [])  # type: ignore[arg-type]
    by_id = {c["id"]: c for c in res_nx["checks"]}

    assert "psc_transfer_stress" in by_id
    assert "psc_stage2_stress" in by_id
    c_cs1 = by_id["psc_transfer_stress"]
    c_cs3 = by_id["psc_stage2_stress"]

    assert c_cs1["demand"] == "15.40 MPa"
    assert c_cs1["limit"] == "≤ 22.00 MPa (0.50·f_ci)"
    assert c_cs1["status"] == "PASS"

    assert c_cs3["demand"] == "24.96 MPa"
    assert c_cs3["limit"] == "≤ 26.40 MPa (0.48·f_ck)"
    assert "(0.48·fci)" not in c_cs3["limit"]
    assert c_cs3["status"] == "PASS"

    psc_src = (ROOT / "app" / "civil_nx_builders" / "psc_bridges.py").read_text(encoding="utf-8")
    assert "round(0.38 * sc_g, 4)" in psc_src


def test_v6382_ai_copilot_pier_prune_and_kb_post_tensioned_rules() -> None:
    from app import ai_copilot as _cop
    from app import kb_index as _kb

    # 1. Patch sanitizer prunes stale pier overrides on 1-span and 2-span patches
    p1 = _cop._sanitize_stage1_patch({
        "spans": 1,
        "fciRatio": "0.85",
        "pierDepths": {"P1": {"df": 7.0}, "P2": {"df": 8.0}},
        "pierCapTops": {"P1": {"shaftH": 6.0}},
    })
    assert p1["fciRatio"] == 0.85
    assert p1["pierDepths"] == {} and p1["pierDepthMode"] == "auto"
    assert p1["pierCapTops"] == {} and p1["pierCapTopMode"] == "auto"

    p2 = _cop._sanitize_stage1_patch({
        "spans": 2,
        "pierDepths": {"P1": {"df": 7.0}, "P2": {"df": 8.0}},
    })
    assert list(p2["pierDepths"].keys()) == ["P1"]

    # 2. Compact context prunes stale P1 when spans == 1 even if old snapshot had it
    req = _cop.CopilotChatRequest(
        message="check my bridge",
        stage1_snapshot={
            "P": {
                "type": "psci",
                "total": 45,
                "spans": 1,
                "fckG": 55,
                "fciRatio": 0.80,
                "pierDepthMode": "individual",
                "pierDepths": {"P1": {"df": 6.5}},
                "pfRl": 89.0,
            },
            "res": {},
        },
    )
    ctx = _cop._build_compact_design_context(req, None)
    assert "pierDepths" not in ctx["P"]
    assert "pierDepthMode" not in ctx["P"]
    assert "pfRl" not in ctx["P"]
    assert ctx["P"]["fciRatio"] == 0.80

    # 3. Knowledge base indexes Post-Tensioned vs Pretensioned rule (never PVC strand debonding)
    _kb.ensure_seeded()
    hits = _kb.search("post-tensioned debonding prestress transfer CS1 CS3", top_k=5)
    joined = " ".join((h.get("snippet") or h.get("content") or "") + " " + (h.get("title") or "") for h in hits).lower()
    assert "post-tensioned" in joined or "f_ci" in joined
    core_md = (ROOT / "knowledge_base" / "seed_corpus" / "00_permanent_expert_core_kb.md").read_text(encoding="utf-8")
    assert "NEVER recommend PVC tube strand debonding" in core_md
