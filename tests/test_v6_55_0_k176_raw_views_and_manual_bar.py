"""v6.55.0 (K-176) verification:
  1. Raw 3D -> 2D orthographic + section views exporter (actual 3D concrete mesh, z-buffer hidden lines,
     one DXF, named blocks, manifest).
  2. Manual bar decision preview: dia / count / both + immediate re-check + IRC code compliance warnings.
  3. Decided steel flows into the drawing context + BBS (auto_optimized overlay).
"""
from __future__ import annotations
import json
import zipfile
from pathlib import Path
import pytest

from app.bar_steel_decision_engine import (
    apply_bar_decisions, build_bridge_bar_decision_board, preview_bar_change,
)
from app.bridge_3d_raw_views_exporter import build_concrete_mesh_scene, export_raw_3d_views_dxf
from app.parametric_gfc_context import extract_unified_gfc_context
from app.rebar_template_store import clear_auto_optimized_template

P = {"P": {"type": "tbeam", "spans": 2, "total": 36.0, "W": 8.5, "cway": 7.5, "pier": "circ", "found": "pile", "zone": 3, "fckG": 35, "fckD": 35}}


def test_raw_3d_views_single_dxf_with_blocks_and_manifest(tmp_path: Path) -> None:
    scene = build_concrete_mesh_scene(P)
    assert len(scene["verts"]) > 100 and len(scene["faces"]) > 100
    res = export_raw_3d_views_dxf({**P, "preview": False}, out_dir=tmp_path, dpi=90)
    assert res["ok"] is True
    assert res["view_count"] >= 8
    assert res["segments_visible"] > 500
    assert res["segments_hidden"] > 500
    assert res["audit"]["dxf_audit_errors"] == 0
    assert res["audit"]["hidden_line_layer_present"] is True
    ids = [v["id"] for v in res["views"]]
    for need in ("elevation_long", "top_plan", "end_elevation", "long_section", "plan_cut"):
        assert need in ids
    assert any(v["polys"] > 0 for v in res["views"])  # real 3D sections
    mf = json.loads(Path(res["manifest_path"]).read_text(encoding="utf-8"))
    assert mf["hidden_line_method"].startswith("per_view_z_buffer")
    assert len(mf["views"]) == res["view_count"]
    assert Path(res["dxf_path"]).is_file() and Path(res["dxf_path"]).stat().st_size > 50_000


def test_manual_bar_change_preview_recheck_compliance_and_apply(tmp_path: Path) -> None:
    clear_auto_optimized_template("all")
    board = build_bridge_bar_decision_board(P)
    row = next(r for r in board["rows"] if r["bridge_component"] == "abutment" and r["mark"] == "s1")
    change = {"component": row["component"], "bridge_component": row["bridge_component"], "layer_id": row["layer_id"], "mark": row["mark"]}

    # dia-only change -> immediate re-check with colour + D/C
    r1 = preview_bar_change({"P": P["P"], "change": dict(change), "manual": {"mode": "dia", "new_dia": 16}})
    assert r1["ok"] and r1["mode_requested"] == "dia"
    assert r1["after"]["dia_mm"] == 16 and r1["before"]["dia_mm"] == 20
    assert r1["recheck"]["dc"] > 0 and r1["recheck"]["status"] in ("LESS", "MORE", "OPTIMAL")
    assert r1["colour"]["status_hex"].startswith("#")

    # both change
    r2 = preview_bar_change({"P": P["P"], "change": dict(change), "manual": {"mode": "both", "new_dia": 16, "new_qty": 125}})
    assert r2["after"]["dia_mm"] == 16 and r2["after"]["qty_or_spacing"] == 125
    assert r2["recheck"]["ast_req"] > 0 and r2["recheck"]["ast_prov"] > 0

    # code-violating change must produce a blocking error and cannot apply
    bad = preview_bar_change({"P": P["P"], "change": dict(change), "manual": {"mode": "both", "new_dia": 32, "new_qty": 50}})
    codes = [w["code"] for w in bad["warnings"]]
    assert "MIN_CLEAR_SPACING" in codes
    assert bad["can_apply"] is False and bad["requires_force"] is True

    # apply the clean decision -> overlay + drawing context + BBS must reflect the decided steel
    applied = apply_bar_decisions({"decision": r2["decision"]})
    assert applied["applied_count"] == 1
    ctx = extract_unified_gfc_context(P)
    cfg = ctx.rebar_cfgs["abutment"]
    assert cfg.is_auto_optimized is True
    bbs = [b for b in (getattr(ctx, "bbs_sh05", []) or []) if str(getattr(b, "bar_mark", "")).upper() == "S1"]
    assert bbs and int(bbs[0].dia_mm) == 16
    board2 = build_bridge_bar_decision_board(P)
    row2 = next(x for x in board2["rows"] if x["row_id"] == row["row_id"])
    assert row2["current_dia_mm"] == 16 and row2["current_qty_or_spacing"] == 125
    clear_auto_optimized_template("all")
