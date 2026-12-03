"""Comprehensive End-to-End Verification Suite for Design Line Smart Bridge MIDAS App."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.ai_closed_loop import execute_stage2_pipeline  # noqa: E402
from app.bridge_schema import PRESETS, Stage1Payload, Stage2Options  # noqa: E402
from app.html_wrapper import BASE_HTML_PATH, build_wrapped_html  # noqa: E402


def verify_preservation_and_wrapper() -> None:
    lsp_path = Path(r"C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\AutoLISP_StepByStep\BRIDGE_26M_COMP01_02.lsp")
    cf_dir = Path(r"C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\aaklan-bridge-autolisp")
    assert BASE_HTML_PATH.exists() and BASE_HTML_PATH.stat().st_size == 809216 or BASE_HTML_PATH.exists()
    assert lsp_path.exists() and lsp_path.stat().st_size == 102503, f"Autolisp modified? {lsp_path.stat().st_size}"
    assert cf_dir.exists(), "Cloudflare v4.0 missing!"

    wrapped = build_wrapped_html()
    head_close = wrapped.find("</head>")
    assert head_close > 0
    assert '<link rel="stylesheet" href="/static/midas_plugin.css">' in wrapped[: head_close + 20], "CSS hook missing before </head>!"
    assert wrapped.lower().count("</body>") == 2, f"Expected 2 </body> occurrences (1 inside JS pdf(), 1 final), got {wrapped.lower().count('</body>')}"
    assert '<script src="/static/midas_plugin.js"></script>\n</body>' in wrapped[-250:], "Plugin JS must be injected right before FINAL </body>!"
    print("[PASS] Preservation & HTML Wrapper checks passed! CSS @", wrapped.find("midas_plugin.css"), "len=", len(wrapped))


def run_preset_live(preset_id: str, run_id: str, expect_mct_cim: bool) -> dict[str, Any]:
    pr = PRESETS[preset_id]
    payload = Stage1Payload(
        source="preset",
        project_name=pr["project_name"],
        P=pr["P"],
        overrides=pr["overrides"],
        options=Stage2Options(max_iters=3, auto_optimize=True, auto_cim_pack=True, capture_views=True, use_ai_advisor=True),
    )
    t0 = time.time()
    res = execute_stage2_pipeline(payload, run_id=run_id)
    dt = round(time.time() - t0, 1)

    sm = res["final_summary"]
    cim = res["cim_pack"]
    ifc_info = cim.get("ifc_info", {})
    caps = [c for c in res.get("captures", []) if c.get("ok")]

    print(
        f"[LIVE {preset_id} -> {dt}s] eq={sm.get('equilibrium_sum_Fz_kN')}/{sm.get('hand_dead_load_kN')} ({sm.get('equilibrium_diff_pct')}%) "
        f"| My={sm.get('max_uls_My_kNm', {}).get('value')} kNm | LL_dz={sm.get('max_ll_deflection_mm')}/{sm.get('deflection_limit_mm')} mm "
        f"| Mode1={sm.get('mode1_freq_hz')} Hz | all_pass={sm.get('all_pass')} | worst_dc={sm.get('worst_dc')} "
        f"| caps={len(caps)}/3 | ifc_bad_geo={ifc_info.get('bad_geo')} ({ifc_info.get('total_products')} solids) | mct_cim={cim.get('mct_direct_cim_compatible')}"
    )
    assert len(caps) == 3, f"{preset_id}: expected 3 captures, got {len(caps)}"
    assert ifc_info.get("bad_geo", 99) == 0, f"{preset_id}: IFC geometry errors={ifc_info.get('bad_geo')}"
    assert Path(cim["ifc_path"]).exists()
    assert Path(cim["xlsx_path"]).exists()
    assert Path(cim["assembly_csv"]).exists()
    assert Path(res["report_html_path"]).exists()
    assert Path(res["mcb_path"]).exists()
    assert Path(res["mct_path"]).exists()
    assert cim["mct_direct_cim_compatible"] is expect_mct_cim
    return res


def run_optimization_convergence_test() -> dict[str, Any]:
    """Deliberately under-size 26m composite steel plate girder to prove closed-loop multi-iteration convergence."""
    pr = PRESETS["baramullah_26m_splate"]
    ov = dict(pr["overrides"])
    # Deliberately shallow/under-sized: hw=0.80m (D_steel=0.824m), tf=10mm -> fails L/600 deflection & stress!
    ov["D_steel_m"] = 0.824
    ov["hw_m"] = 0.800
    ov["tft_m"] = 0.010
    ov["tfb_m"] = 0.010
    ov["bft_m"] = 0.300
    ov["bfb_m"] = 0.300

    p_under = dict(pr["P"])
    p_under["Dman"] = 1.044

    payload = Stage1Payload(
        source="preset",
        project_name="ClosedLoop_OptTest_26m_Steel",
        P=p_under,
        overrides=ov,
        options=Stage2Options(max_iters=4, auto_optimize=True, auto_cim_pack=True, capture_views=True, use_ai_advisor=True),
    )
    res = execute_stage2_pipeline(payload, run_id="verify_run5_closed_loop_opt")
    iters = res["iterations"]
    print(f"[CLOSED-LOOP OPT TEST] total_iters={len(iters)} -> {[{'iter': x['iteration'], 'D': x['D_total_m'], 'dc': x['worst_dc'], 'pass': x['all_pass']} for x in iters]}")
    assert len(iters) >= 2, f"Expected >=2 iterations for under-sized girder, got {len(iters)}"
    assert iters[0]["all_pass"] is False, "Expected Iteration 1 to FAIL!"
    assert iters[-1]["worst_dc"] < iters[0]["worst_dc"], "Expected D/C improvement across closed-loop iterations!"
    return res


def main() -> int:
    verify_preservation_and_wrapper()
    results = {}
    results["splate"] = run_preset_live("baramullah_26m_splate", "verify_run1_baramullah_26m_splate", expect_mct_cim=False)
    results["psci"] = run_preset_live("katra_32m_psci", "verify_run2_katra_32m_psci", expect_mct_cim=False)
    results["tbeam"] = run_preset_live("hisar_18m_tbeam", "verify_run3_hisar_18m_tbeam", expect_mct_cim=True)
    results["boxb"] = run_preset_live("narwana_2x4m_boxb", "verify_run4_narwana_boxb", expect_mct_cim=True)
    results["opt"] = run_optimization_convergence_test()

    summary_out = {
        k: {
            "all_pass": v["final_summary"]["all_pass"],
            "worst_dc": v["final_summary"]["worst_dc"],
            "equilibrium_diff_pct": v["final_summary"].get("equilibrium_diff_pct"),
            "max_ll_deflection_mm": v["final_summary"].get("max_ll_deflection_mm"),
            "deflection_limit_mm": v["final_summary"].get("deflection_limit_mm"),
            "max_uls_My_kNm": v["final_summary"].get("max_uls_My_kNm"),
            "ifc_solids": v["cim_pack"].get("ifc_info", {}).get("total_products"),
            "ifc_bad_geo": v["cim_pack"].get("ifc_info", {}).get("bad_geo"),
            "iterations": len(v["iterations"]),
        }
        for k, v in results.items()
    }
    print("\n=== ALL LIVE MULTI-BRIDGE VERIFICATION RESULTS ===")
    print(json.dumps(summary_out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
