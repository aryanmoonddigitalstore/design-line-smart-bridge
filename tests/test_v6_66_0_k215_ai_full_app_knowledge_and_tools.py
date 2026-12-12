"""v6.66.0 — K-215 Regression Suite: Complete In-App AI Knowledge Base, Prompts,
Executable App-Operation Tools (Dual Check, Shape Guard, 124-Bar Inspection, 15-Sheet Export)
& Claude/DeepSeek Provider Tool Schema Compatibility.
"""

from __future__ import annotations

from app import ai_copilot, claude_provider, kb_index
from app.bridge_schema import CopilotChatRequest


def test_01_kb_seed_corpus_indexed_and_searchable_for_all_v666_features():
    """Verify new PSC 15-sheet/124-bar/Dual-Check guide & updated Master Manual are indexed in SQLite FTS5."""
    kb_index.ensure_seeded(force_reindex=True)
    docs = {d["doc_id"]: d for d in kb_index.list_documents()}
    assert "seed_psc_native_15sheets_124bars_and_dual_check_guide" in docs
    assert "seed_smart_bridge_app_master_manual" in docs

    hits_bars = kb_index.search("d7a overhang hairpin 124 bar marks", top_k=5)
    assert any(h["doc_id"] == "seed_psc_native_15sheets_124bars_and_dual_check_guide" for h in hits_bars)

    hits_dual = kb_index.search("Dual Concrete Steel Check Preliminary Post-MIDAS", top_k=5)
    assert len(hits_dual) >= 1

    # All 3 permanent AI master prompts must contain up-to-date v6.66 knowledge (ZERO stale contradiction!)
    main_sys = ai_copilot.get_frozen_system_prompt()
    assert "124/124" in main_sys
    assert "run_dual_concrete_steel_check" in main_sys
    assert "inspect_psc_shapes_and_124_bars" in main_sys
    assert "psc_15sheet_zip" in main_sys
    assert "Coming Soon" in main_sys
    assert "NO IN-APP REPORT GENERATION" not in main_sys

    tpl_sys = kb_index.get_permanent_template_ai_kb_text()
    assert "124/124" in tpl_sys and "Ast_req Top" in tpl_sys and "SL-06" in tpl_sys

    rep_sys = kb_index.get_permanent_report_ai_kb_text()
    assert "Aaklan Infra Consultancy" in rep_sys and "124/124" in rep_sys


def test_02_all_copilot_tools_convert_cleanly_for_ajay_kundu_claude_provider():
    """Ensure every new OpenAI-style tool in COPILOT_TOOLS converts cleanly for Anthropic Claude Opus 5.5."""
    converted = claude_provider.convert_tools(ai_copilot.COPILOT_TOOLS, eager=True)
    names = {t["name"] for t in converted}
    for req_name in (
        "run_dual_concrete_steel_check",
        "apply_dual_check_fix",
        "inspect_psc_shapes_and_124_bars",
        "update_component_shapes",
        "export_deliverable",
        "update_bridge_parameters",
    ):
        assert req_name in names, f"Missing tool {req_name}"
    for t in converted:
        assert isinstance(t["input_schema"], dict) and t["input_schema"].get("type") == "object"


def test_03_new_ai_server_tools_and_client_actions_execute_cleanly():
    """Execute run_dual_concrete_steel_check, inspect_psc_shapes_and_124_bars, update_component_shapes & export_deliverable."""
    base_snap = {
        "P": {"type": "psci", "total": 45, "spans": 1, "W": 8.4, "foundAbut": "open", "abutType": "wall", "fckG": 50, "fckD": 40},
        "res": {"Lmax": 45.0, "D": 3.03, "S": {"D": 3.03, "ds": 0.23, "bw": 0.30, "nG": 3}},
        "component_shapes": {"wing_wall_type": "return_parallel", "footing_profile": "sloped", "psc_girder_profile": "3zone"},
    }
    req = CopilotChatRequest(message="Check dual steel and 124 bars", stage1_snapshot=base_snap)
    cites, seen = [], set()

    # 1. Compact live context includes component_shapes & native_psc_2d_3d_status
    ctx = ai_copilot._build_compact_design_context(req, None)
    assert "component_shapes" in ctx
    assert ctx["native_psc_2d_3d_status"]["abutment"] == "native_2d_and_3d_ready"

    # 2. run_dual_concrete_steel_check (Preliminary)
    dc = ai_copilot._exec_server_tool("run_dual_concrete_steel_check", {"phase": "preliminary"}, cites, seen, req=req)
    assert dc["ok"] is True
    assert dc["total_rows"] > 10
    assert isinstance(dc["concrete_checks"], dict) and len(dc["concrete_checks"].get("rows") or []) >= 3

    # 3. inspect_psc_shapes_and_124_bars (all 5 components + abutment 55/55 bars!)
    sh_all = ai_copilot._exec_server_tool("inspect_psc_shapes_and_124_bars", {"comp_id": "all"}, cites, seen, req=req)
    assert sh_all["ok"] is True
    assert all(sh_all["shape_compatibility"][c]["supported"] is True for c in ("psci_girder", "cross_girder", "solid_slab", "abutment", "psc_gad_bearings"))

    sh_ab = ai_copilot._exec_server_tool("inspect_psc_shapes_and_124_bars", {"comp_id": "abutment", "include_bars": True}, cites, seen, req=req)
    assert sh_ab["ok"] is True and sh_ab["bar_count_2d"] == 55 and sh_ab["bar_count_3d"] == 55 and len(sh_ab["bars"]) == 55

    # 4. Shared Pile Abutment (AB-02 + PF-01) is supported (K-217), while Well Foundation Abutment is cleanly Coming Soon!
    req_pile = CopilotChatRequest(
        message="Check shapes",
        stage1_snapshot={"P": {"type": "psci", "foundAbut": "pile", "abutType": "wall"}, "res": {}},
    )
    sh_pile = ai_copilot._exec_server_tool("inspect_psc_shapes_and_124_bars", {"comp_id": "abutment"}, cites, seen, req=req_pile)
    assert sh_pile["ok"] is True and sh_pile["shape_compatibility"]["abutment"]["supported"] is True

    req_well = CopilotChatRequest(
        message="Check shapes",
        stage1_snapshot={"P": {"type": "psci", "foundAbut": "well", "abutType": "wall"}, "res": {}},
    )
    sh_well = ai_copilot._exec_server_tool("inspect_psc_shapes_and_124_bars", {"comp_id": "abutment"}, cites, seen, req=req_well)
    assert sh_well["ok"] is True and sh_well["shape_compatibility"]["abutment"]["supported"] is False

    # 5. Client action translations for update_component_shapes & export_deliverable(psc_15sheet_zip)
    act_shp = ai_copilot._translate_client_tool_call("update_component_shapes", {"patch": {"footing_profile": "sloped"}})
    assert act_shp and act_shp["type"] == "update_component_shapes"

    act_zip = ai_copilot._translate_client_tool_call("export_deliverable", {"kind": "psc_15sheet_zip"})
    assert act_zip and act_zip["type"] == "export_psc_native" and act_zip["params"]["kind"] == "psc_15sheet_zip"

    act_pdf = ai_copilot._translate_client_tool_call("export_deliverable", {"kind": "psc_sheet_pdf", "comp_id": "abutment", "sheet_id": "02_Abutment_Footing_Shaft_Cap_Reinforcement"})
    assert act_pdf and act_pdf["type"] == "export_psc_native" and act_pdf["params"]["comp_id"] == "abutment"
