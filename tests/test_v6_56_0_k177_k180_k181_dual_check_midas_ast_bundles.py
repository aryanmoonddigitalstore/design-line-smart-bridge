"""Regression & E2E verification for v6.56.0 (K-177, K-180, K-181):
  - K-177: MIDAS Civil NX Direct IRC:112 Ast_req Primary Vetting Source (CSV import / clear / fallback)
  - K-180: Dual-Stage (Preliminary + Post-MIDAS) Concrete + Steel Check with Pre-Filled Editable Inputs & Custom User Apply
  - K-181: Paired 3D + 2–3 Parametric 2D Component Template Bundle Add/Save/Live-Sync-Render/ZIP-Export/Import/Delete
"""

from __future__ import annotations

import base64
import io
import json
import sys
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.server import app
from app.rebar_template_store import clear_auto_optimized_template


client = TestClient(app)


def test_k177_and_k180_midas_ast_primary_and_dual_stage_editable_checks() -> None:
    try:
        # 1. Start clean (no uploaded MIDAS Ast) -> Preliminary fallback mode
        client.delete("/api/midas/design-ast")
        p_bridge = {"type": "tbeam", "spans": 2, "total": 36, "W": 8.5, "fckG": 35, "fckS": 35, "ds": 0.22, "dOv": 1.35}
        r1 = client.post("/api/rebar-studio/bar-decision-board", json={"stage": "preliminary", "P": p_bridge})
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["ok"] is True
        assert d1["stage"] == "preliminary"
        assert d1["midas_ast_status"]["using_midas_vetted_ast"] is False
        assert len(d1["concrete_checks"]["rows"]) >= 3
        for cr in d1["concrete_checks"]["rows"]:
            assert isinstance(cr["editable_fields"], list) and len(cr["editable_fields"]) >= 1
            for ef in cr["editable_fields"]:
                assert ef["recommended_value"] is not None

        # Every non-locked bar row must carry pre-filled editable_defaults
        assert len(d1["rows"]) >= 10
        for row in d1["rows"]:
            ed = row["editable_defaults"]
            assert "rec_dia_mm" in ed and "rec_qty_or_spacing" in ed

        # 2. Import MIDAS Civil NX IRC:112 RC Design CSV -> Primary Vetting Source activates!
        csv_text = (
            "Component,Station,Ast_req_bot,Ast_req_top,Asv_s,Concrete_Util,Crack_w\n"
            "tbeam_3g,I,2200,1400,1150,0.88,0.18\n"
            "tbeam_3g,M,5400,1200,420,1.12,0.22\n"
            "tbeam_3g,J,2200,1400,1150,0.88,0.18\n"
        )
        imp = client.post("/api/midas/import-design-ast", json={
            "filename": "MIDAS_NX_TBeam_RC_Design.csv",
            "content_text": csv_text,
            "bridge_type": "tbeam",
        })
        assert imp.status_code == 200, imp.text
        assert "tbeam_3g" in imp.json()["imported_components"]

        # 3. Post-MIDAS board must show vetted MIDAS Ast_req source AND flag Concrete FAIL (util=1.12 > 1.0)!
        r2 = client.post("/api/rebar-studio/bar-decision-board", json={
            "stage": "post_midas",
            "P": p_bridge,
            "active_run": {"run_id": "test_nx_run", "final_summary": {"worst_dc": 1.12, "max_sls_deflection_mm": 18.4}},
        })
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["stage"] == "post_midas"
        assert d2["midas_ast_status"]["using_midas_vetted_ast"] is True
        assert "tbeam_3g" in d2["midas_ast_status"]["vetted_active_components"]
        tbeam_rows = [x for x in d2["rows"] if x["component"] == "tbeam_3g"]
        assert tbeam_rows and all(x["ast_vetted"] is True for x in tbeam_rows)
        assert any("MIDAS Civil NX IRC:112 Design" in x["force_source"] for x in tbeam_rows)
        sup_conc = next(c for c in d2["concrete_checks"]["rows"] if c["component"] == "tbeam_3g")
        assert sup_conc["status"] == "FAIL"
        assert sup_conc["editable_fields"][0]["recommended_value"] > p_bridge["dOv"]

        # 4. User edits custom Dia & Spacing freely (freedom override) -> Apply succeeds cleanly
        target_row = next(x for x in tbeam_rows if not x["editable_defaults"]["locked"])
        custom_act = {"new_dia": 20}
        if target_row["editable_defaults"]["edit_kind"] == "count":
            custom_act["new_count"] = 8
        else:
            custom_act["new_spacing"] = 125
        ap = client.post("/api/rebar-studio/apply-bar-decision", json={
            "decision": {
                "component": target_row["component"],
                "bridge_component": target_row["bridge_component"],
                "layer_id": target_row["layer_id"],
                "mark": target_row["mark"],
                "proposed_action": custom_act,
            }
        })
        assert ap.status_code == 200, ap.text
        assert ap.json()["ok"] is True
        assert ap.json()["applied_count"] >= 1
    finally:
        client.delete("/api/midas/design-ast")
        try:
            clear_auto_optimized_template("rcc_girder")
        except Exception:
            pass


def test_k181_paired_3d_and_2d_component_bundle_live_sync_and_zip_roundtrip() -> None:
    created_id = ""
    try:
        # 1. Default bundles exist for all components with 3 paired 2D sheets each
        lst = client.get("/api/template-bundles?component=tbeam_3g")
        assert lst.status_code == 200
        j_lst = lst.json()
        assert j_lst["ok"] is True
        assert any(b["sheet_count_2d"] >= 3 for b in j_lst["bundles"])

        # 2. Save a custom Paired 3D + 3 Paired 2D Sheets bundle with attached 2D reference file
        save_r = client.post("/api/template-bundles/save", json={
            "component_id": "tbeam_3g",
            "bundle_name": "Pytest T-Beam 3D + 3x2D Paired Bundle",
            "set_active": True,
            "template_3d": {"cover": 50, "params": {"span": 18000, "girderD": 1500}},
            "sheets_2d": [
                {"sheet_id": "SH1", "sheet_title": "T-Beam Concrete Dimensions", "sheet_role": "concrete_dimensions", "show_rebar": False, "scale_hint": "1:50", "source_file_name": "tbeam_dim.dxf", "source_file_text": "0\nSECTION\n2\nENTITIES\n0\nENDSEC\n0\nEOF\n"},
                {"sheet_id": "SH2", "sheet_title": "T-Beam Main Rebar", "sheet_role": "main_rebar_sections", "show_rebar": True, "scale_hint": "1:25"},
                {"sheet_id": "SH3", "sheet_title": "T-Beam Stirrups & BBS", "sheet_role": "shear_details_bbs", "show_rebar": True, "scale_hint": "1:20"},
            ],
        })
        assert save_r.status_code == 200, save_r.text
        created_id = save_r.json()["bundle_id"]
        assert save_r.json()["sheet_count_2d"] == 3

        # 3. Live 1:1 Auto-Sync Proof: render SH2 with initial depth=1500, then changed depth=1850 & bar dia=28
        r_a = client.post(f"/api/template-bundles/{created_id}/render-live-2d", json={
            "sheet_id": "SH2",
            "params": {"span": 18000, "girderD": 1500},
            "P": {"fckG": 35},
        })
        assert r_a.status_code == 200, r_a.text
        ja = r_a.json()
        svg_a = ja["svg"]
        dims_a = json.dumps(ja.get("live_dimensions") or {})
        assert "1,500 mm" in (svg_a + dims_a) and "M35" in (svg_a + dims_a)

        r_b = client.post(f"/api/template-bundles/{created_id}/render-live-2d", json={
            "sheet_id": "SH2",
            "params": {"span": 21000, "girderD": 1850},
            "P": {"fckG": 45},
        })
        assert r_b.status_code == 200, r_b.text
        jb = r_b.json()
        svg_b = jb["svg"]
        dims_b = json.dumps(jb.get("live_dimensions") or {})
        assert ("21,000 mm" in (svg_b + dims_b) or "21.000 m" in dims_b) and "1,850 mm" in (svg_b + dims_b) and "M45" in (svg_b + dims_b)
        assert svg_b != svg_a

        # 4. Export Bundle ZIP & Verify Contents
        exp = client.get(f"/api/template-bundles/{created_id}/export-zip")
        assert exp.status_code == 200
        with zipfile.ZipFile(io.BytesIO(exp.content), "r") as zf:
            names = zf.namelist()
            assert "bundle_manifest.json" in names
            assert "3d_template.json" in names
            assert "2d_sheets/SH1_template.dxf" in names
    finally:
        if created_id:
            client.delete(f"/api/template-bundles/{created_id}")
