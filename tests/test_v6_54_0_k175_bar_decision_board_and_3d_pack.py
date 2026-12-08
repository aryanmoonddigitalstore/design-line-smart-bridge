"""End-to-End Verification for v6.54.0 (K-175):
  1. One-Place All-Components Bar-by-Bar Steel Decision Board (`MORE` / `LESS` / `OPTIMAL` with 3D colour, code, plain-English statement, and 1-click Apply!)
  2. Automatic bar update via `apply_bar_decisions` (non-destructive `auto_optimized` overlay, `userExplicitDecision=True`, 54 built-in standard templates untouched!)
  3. Complete Multi-Component Pure 3D `.LSP` Template Pack `.ZIP` Export & Round-Trip Re-Import
  4. Direct 3D-Synced AutoCAD `.DXF` GAD + Sectional Views + Rebar Detailing Pack (`generate_complete_5sheet_gfc_pack`)
  5. Protected Base HTML immutability (`809,216` bytes exact)
"""

from __future__ import annotations

import base64
import io
import zipfile
from pathlib import Path

from app.app_paths import LEGACY_BASE_HTML_PATH
from app.bar_steel_decision_engine import (
    apply_bar_decisions,
    build_bridge_bar_decision_board,
    export_complete_3d_lsp_pack_zip,
    import_complete_3d_lsp_pack_zip,
)
from app.parametric_gfc_dxf_engine import generate_complete_5sheet_gfc_pack
from app.rebar_template_store import clear_auto_optimized_template


def test_k175_bar_steel_decision_board_and_one_click_apply() -> None:
    if LEGACY_BASE_HTML_PATH.is_file():
        assert LEGACY_BASE_HTML_PATH.stat().st_size == 809_216

    clear_auto_optimized_template("all")

    payload = {
        "P": {
            "type": "tbeam",
            "spans": 2,
            "total": 36.0,
            "W": 8.5,
            "fckG": 35,
            "fckD": 35,
            "fckS": 35,
            "pier": "circ",
            "found": "pile",
            "zone": 3,
        }
    }

    board = build_bridge_bar_decision_board(payload)
    assert board["ok"] is True
    assert board["standard_templates_untouched"] is True
    assert board["summary"]["active_components"] >= 6
    assert board["summary"]["total_bars_checked"] >= 25

    rows = board["rows"]
    # Verify every row has 3D colour hex + human colour name, bar code, current provision, status, and plain-English decision statement!
    for r in rows:
        assert r["mark"]
        assert r["color_hex"].startswith("#")
        assert len(r["color_name"]) >= 3
        assert r["status"] in ("LESS", "MORE", "OPTIMAL", "LOCKED")
        assert r["mark"] in r["decision_statement"]
        assert r["color_name"] in r["decision_statement"]

    # Pick an actionable MORE or LESS bar decision and click Apply!
    actionable = [r for r in rows if r["status"] in ("MORE", "LESS") and r.get("proposed_action")]
    assert len(actionable) >= 2, "Expected at least 2 actionable MORE/LESS bar decisions across the 2-span T-Beam bridge"

    chosen = actionable[0]
    old_dia = chosen["current_dia_mm"]
    old_qty = chosen["current_qty_or_spacing"]

    applied = apply_bar_decisions({"decision": chosen})
    assert applied["ok"] is True
    assert applied["applied_count"] == 1
    assert applied["standard_templates_untouched"] is True
    ao_entry = applied["auto_optimized"].get(chosen["bridge_component"])
    assert ao_entry is not None
    assert ao_entry.get("userExplicitDecision") is True

    # Re-run board and confirm the applied bar actually changed in live state!
    board_after = build_bridge_bar_decision_board(payload)
    updated_row = next(x for x in board_after["rows"] if x["row_id"] == chosen["row_id"])
    assert (updated_row["current_dia_mm"] != old_dia) or (updated_row["current_qty_or_spacing"] != old_qty)

    # Clean up overlay so test leaves store pristine
    clear_auto_optimized_template("all")


def test_k175_complete_3d_lsp_zip_roundtrip_and_direct_3d_synced_gfc_dxf(tmp_path: Path) -> None:
    payload = {
        "P": {
            "type": "tbeam",
            "spans": 2,
            "total": 36.0,
            "W": 8.5,
            "fckG": 35,
            "fckD": 35,
            "fckS": 35,
            "pier": "circ",
            "found": "pile",
            "zone": 3,
        }
    }

    # 1. Export Complete All-Components 3D Template Pack (.ZIP)
    raw_zip, zip_name, manifest = export_complete_3d_lsp_pack_zip(payload)
    assert zip_name.endswith(".zip")
    assert len(manifest["components"]) >= 6
    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
        names = zf.namelist()
        assert "00_COMPLETE_3D_TEMPLATES_MANIFEST.json" in names
        lsp_files = [n for n in names if n.endswith(".lsp")]
        assert len(lsp_files) == len(manifest["components"])

    # 2. Re-import the Complete 3D Template Pack (.ZIP) in one call
    imp = import_complete_3d_lsp_pack_zip({
        "filename": zip_name,
        "zip_base64": base64.b64encode(raw_zip).decode("ascii"),
        "set_as_default": False,
    })
    assert imp["ok"] is True
    assert imp["imported_count"] == len(manifest["components"])

    # 3. Direct 3D-Synced AutoCAD .DXF Pack (GAD + Sectional Views + Rebar Detailing)
    gfc_res = generate_complete_5sheet_gfc_pack(payload, out_dir=tmp_path / "gfc_pack", dpi=120)
    assert gfc_res["ok"] is True
    assert len(gfc_res["sheets"]) >= 4
    for sh in gfc_res["sheets"]:
        assert Path(sh["dxf_path"]).is_file()
        assert Path(sh["pdf_path"]).is_file()
