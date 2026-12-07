"""Comprehensive Verification for v6.49.0 — K-155 (1:1 Default 3D Templates <-> 15-Sheet Consultant LSPs)
and K-156 (Multi-Project Workspace + New Project + Complete Project Sharing by Email).
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.app_paths import APP_VERSION, GENERATED_GFC_DIR
from app.html_wrapper import BASE_HTML_PATH, build_wrapped_html
from app.rebar_builtin_catalog import get_builtin_by_id
from app import project_workspace
from app.server import app


def test_k155_default_3d_templates_match_15sheet_lsp_and_patch_e2e():
    """Verify all 6 Consultant PSC 3D templates have 1:1 LSP names/marks, export GAD & bar data, and compile 16/16 sheets."""
    assert APP_VERSION.startswith(("6.49.", "6.50.", "6.51.", "6.52."))
    assert BASE_HTML_PATH.stat().st_size == 809_216
    html_out = build_wrapped_html()
    assert f"/static/project_workspace.js?v={APP_VERSION}" in html_out

    # 1. Verify exact Consultant linked LSP metadata & 1:1 bar marks in catalog
    expected_marks = {
        "PI-01": (["S01", "S04", "S05", "S06"], {"PT1", "a1", "d1", "e1", "b1", "c1", "g1", "k1", "j1", "h1", "i1", "m1", "PB1"}),
        "SL-06": (["S07"], {"d4", "d2", "d1", "d5", "CB1", "CB2"}),
        "CG-01": (["S08"], {"c3", "c1", "c5", "c4", "c6", "m2", "c2"}),
        "CG-03": (["S09"], {"i2", "i1", "i4", "i3", "i5"}),
        "AB-01": (["SUB01", "SUB02", "SUB03"], {"s1", "s1b", "s3", "s4", "c1", "c5", "d1", "d3"}),
        "OF-01": (["FDN01", "SUB02"], {"f2", "f1", "f4", "f3", "f5", "s1", "f7"}),
    }
    for tid, (exp_sheets, exp_mk) in expected_marks.items():
        t = get_builtin_by_id(tid)
        assert t is not None, f"Missing {tid}"
        assert t["lspSheetIds"] == exp_sheets, f"{tid} sheets mismatch: {t['lspSheetIds']}"
        assert len(t["linkedLspTemplates"]) == len(exp_sheets)
        got_mk = {ly["mark"] for ly in t["studioState"]["layers"]}
        assert exp_mk.issubset(got_mk), f"{tid} marks mismatch: got {got_mk}, expected {exp_mk}"

    # 2. Export fresh PSC I-Girder Handover Pack (default templates) & verify active_component_templates + bar schedule + GAD inputs
    from app.rebar_template_store import _read_raw_unlocked, _write_raw_unlocked
    _saved_store = _read_raw_unlocked()
    _clean_store = {**_saved_store, "default_templates": {}, "auto_optimized": {}}
    _write_raw_unlocked(_clean_store)
    client = TestClient(app)
    tmp = Path(tempfile.mkdtemp(prefix="test_k155_"))
    try:
        r = client.post("/api/stage3/export-handover-pack", json={
            "P": {
                "type": "psci",
                "spans": 2,
                "total": 70.0,
                "W": 12.0,
                "lanes": 3,
                "wcOv": 11.0,
                "cw": 11.0,
                "nG": 4,
                "found": "open",
                "foundAbut": "open",
                "foundPier": "open",
                "zone": 4,
                "sbcOv": 320,
                "frl": 108.50,
                "gl": 101.20,
                "hfl": 104.00,
                "fndLevel": 97.50,
            },
            "title_meta": {"project_title": "TEST 2x35m PSC K155", "client_name": "PWD HARYANA"},
            "auto_attach_latest_midas": False,
        })
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True and d["gate0_validation"]["ok"] is True

        zip_path = GENERATED_GFC_DIR / d["sub_dir"] / d["zip_filename"]
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp)
        ho_path = tmp / "Bridge_Handover_Pack" / "02_Master_Handover" / "bridge_3d_handover.json"
        ho = json.loads(ho_path.read_text(encoding="utf-8"))

        # K-160: Stage 3 Handover Pack MUST be 100% Pure 3D ONLY (ZERO 2D template folder!)
        assert not (tmp / "Bridge_Handover_Pack" / "05_Ready_Made_LSP_Templates").exists(), "2D templates leaked into Stage 3 Handover!"
        comp_3d_dir = tmp / "Bridge_Handover_Pack" / "04_Component_3D_LSP"
        assert comp_3d_dir.is_dir()
        lsp_3d_files = sorted(comp_3d_dir.glob("*.lsp"))
        assert len(lsp_3d_files) >= 5, f"Expected pure 3D component .lsp files, got {lsp_3d_files}"
        sample_ab_lsp = (comp_3d_dir / "3D_TEMPLATE_ABUTMENT.lsp").read_text(encoding="utf-8")
        assert "DL-3D-TEMPLATE-LSP-2.0" in sample_ab_lsp
        assert "*DL_SHAPE_3D*" in sample_ab_lsp and "*DL_SPRAY_3D*" in sample_ab_lsp
        assert "dl-draw-elevation" not in sample_ab_lsp and "GFC_DIM_ELEV" not in sample_ab_lsp

        # Active component templates with exact template IDs & names
        act = ho.get("active_component_templates") or {}
        assert act["psci_girder"]["template_id"] == "PI-01"
        assert "[S01/S04/S05/S06]" in act["psci_girder"]["template_name"]
        assert act["psci_girder"]["is_consultant_default"] is True
        assert act["solid_slab"]["template_id"] == "SL-06"
        assert act["cross_girder"]["template_id"] == "CG-01"
        assert act["cross_girder_int"]["template_id"] == "CG-03"
        assert act["abutment"]["template_id"] == "AB-01"
        assert act["open_footing"]["template_id"] == "OF-01"

        # Complete bar schedule by sheet with 1:1 LSP marks
        cbs = ho.get("complete_bar_schedule_by_sheet") or {}
        for sh_id, exp_mk_one in [("S06", "a1"), ("S07", "d1"), ("S08", "c1"), ("S09", "i1"), ("SUB02", "s1"), ("FDN01", "f2")]:
            assert sh_id in cbs and cbs[sh_id]["bar_count"] >= 4
            sh_marks = {b["mark"] for b in cbs[sh_id]["bars"]}
            assert exp_mk_one in sh_marks, f"{sh_id} missing 1:1 bar mark {exp_mk_one}: {sh_marks}"

        # Complete GAD *DL_PARAMS* inputs
        gad = ho.get("gad_lsp_patch_inputs") or {}
        assert gad["SPAN_EXP_CC"] == 35000
        assert gad["DECK_WIDTH"] == 12000
        assert gad["CARRIAGEWAY_WIDTH"] == 11000
        assert gad["GIRDER_COUNT"] == 4
        assert abs(gad["FRL_M"] - 108.50) < 0.01
        assert abs(gad["SBC_KPA"] - 320.0) < 0.5

        # Run Skill build_psc_gfc_pack directly & verify 16/16 compile + *DL_PARAMS*/*DL_BARS* patching!
        scripts_dir = Path(__file__).resolve().parent.parent / "skills" / "bridge-gfc-suite" / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from build_psc_gfc_pack import build_gfc_pack

        gfc_out = tmp / "gfc_out"
        res_pack = build_gfc_pack(ho_path, gfc_out)
        assert len(res_pack["sheets"]) == 16
        assert sum(int(s.get("dxf_errors", 0)) for s in res_pack["sheets"]) == 0

        pr = json.loads((gfc_out / "TEMPLATE_PATCH_REPORT.json").read_text(encoding="utf-8"))
        by_id = {s["sheet_id"]: s for s in pr["sheets"]}
        assert by_id["S06"]["active_app_template_id"] == "PI-01"
        assert by_id["S07"]["active_app_template_id"] == "SL-06"
        assert by_id["S08"]["active_app_template_id"] == "CG-01"
        assert by_id["S09"]["active_app_template_id"] == "CG-03"
        assert by_id["SUB02"]["active_app_template_id"] == "AB-01"
        assert by_id["FDN01"]["active_app_template_id"] == "OF-01"
        assert "SPAN_EXP_CC" in by_id["GAD01"]["dl_params_patched"]
        assert "DECK_WIDTH" in by_id["GAD02"]["dl_params_patched"]
        assert len(by_id["S06"]["dl_bars_patched"]) >= 5
        assert len(by_id["S08"]["dl_bars_patched"]) >= 4
        assert len(by_id["FDN01"]["dl_bars_patched"]) >= 4

        # 3. Verify user override detection if engineer switches abutment default to AB-03
        r_ov = client.post("/api/stage3/export-handover-pack", json={
            "P": {"type": "psci", "spans": 1, "total": 40.0, "width": 8.4, "found": "open"},
            "rebar_templates": {"abutment": {"mode": "manual", "templateId": "AB-03"}},
            "auto_attach_latest_midas": False,
        })
        assert r_ov.status_code == 200
        d_ov = r_ov.json()
        with zipfile.ZipFile(GENERATED_GFC_DIR / d_ov["sub_dir"] / d_ov["zip_filename"]) as zf2:
            ho_entry = [n for n in zf2.namelist() if n.endswith("bridge_3d_handover.json")][0]
            ho2 = json.loads(zf2.read(ho_entry).decode("utf-8"))
        assert ho2["active_component_templates"]["abutment"]["template_id"] == "AB-03"
        assert ho2["active_component_templates"]["abutment"]["user_overridden"] is True
        assert ho2["active_component_templates"]["abutment"]["is_consultant_default"] is False
    finally:
        _write_raw_unlocked(_saved_store)
        shutil.rmtree(tmp, ignore_errors=True)


def test_k156_new_project_switcher_and_complete_email_sharing():
    """Verify + New Project, multi-project isolation, complete email sharing (edit/view/copy/revoke), & MIDAS run access."""
    client = TestClient(app)
    alice_hdr = {"X-Local-User-Email": "alice.test@aakalaninfra.com"}
    bob_hdr = {"X-Local-User-Email": "bob.test@aakalaninfra.com"}
    charlie_hdr = {"X-Local-User-Email": "charlie.test@aakalaninfra.com"}

    created_ids: list[str] = []
    try:
        # 1. Alice creates Project 1 (complete bridge state + shapes + rebar + MIDAS run ID)
        r1 = client.post("/api/projects", headers=alice_hdr, json={
            "name": "NH-44 3x35m PSC Bridge",
            "bridge_type": "psci",
            "summary_label": "3×35m PSCI · 12.0m Wide",
            "midas_run_id": "u1_test_shared_run_999",
            "payload": {
                "P": {"type": "psci", "spans": 3, "total": 105, "W": 12.0, "found": "open", "rebarTplCfg": {"abutment": {"mode": "default", "templateId": "AB-03"}}},
                "rebar_workspace": {
                    "default_templates": {"abutment": "AB-03", "cross_girder": "CG-02"},
                    "custom_templates": [{"id": "CUST-TEST-1", "studioComp": "psci_girder", "name": "Alice Custom Girder"}],
                    "auto_optimized": {},
                },
                "component_shapes": {"wing_wall_type": "l_shaped", "wing_base_profile": "stepped"},
                "cad_settings": {"plot_theme": "monochrome_ctb", "bar_dot_scale": 1.15},
                "gfc_meta": {"project_title": "NH-44 3x35m PSC Bridge", "client_name": "NHAI"},
                "handover_sor_id": "haryana_hsr_ch27",
                "active_run_id": "u1_test_shared_run_999",
            },
        })
        assert r1.status_code == 200 and r1.json()["ok"] is True
        p1 = r1.json()["project"]
        created_ids.append(p1["id"])

        # 2. Alice clicks "+ New Project" -> creates independent Project 2
        r2 = client.post("/api/projects", headers=alice_hdr, json={
            "name": "Village Link 2x16m T-Beam",
            "bridge_type": "tbeam",
            "summary_label": "2×16m TBEAM · 8.5m Wide",
            "payload": {"P": {"type": "tbeam", "spans": 2, "total": 32, "width": 8.5}},
        })
        assert r2.status_code == 200
        p2 = r2.json()["project"]
        created_ids.append(p2["id"])

        # Alice sees both in my_projects
        r_list_a = client.get("/api/projects", headers=alice_hdr).json()
        my_ids = {x["id"] for x in r_list_a["my_projects"]}
        assert p1["id"] in my_ids and p2["id"] in my_ids

        # 3. Invalid email & self-share rejected cleanly (400)
        assert client.post(f"/api/projects/{p1['id']}/share", headers=alice_hdr, json={"email": "not-an-email"}).status_code == 400
        assert client.post(f"/api/projects/{p1['id']}/share", headers=alice_hdr, json={"email": "alice.test@aakalaninfra.com"}).status_code == 400

        # 4. Alice hands over Project 1 to Bob by email (Single-Active-Editor Lock transfers to Bob!)
        r_sh = client.post(f"/api/projects/{p1['id']}/share", headers=alice_hdr, json={
            "email": "BOB.TEST@AAKALANINFRA.COM",
            "permission": "edit",
            "hand_over_work": True,
            "note": "Please verify A1 raft footing",
        })
        assert r_sh.status_code == 200 and r_sh.json()["ok"] is True
        assert r_sh.json()["handed_over_work"] is True
        assert r_sh.json()["active_editor_email"] == "bob.test@aakalaninfra.com"
        assert len(r_sh.json()["shares"]) == 1

        # K-157 Single-User Work Lock: While Bob holds lock, Alice attempting to edit gets HTTP 423 Locked!
        r_lock_a = client.put(f"/api/projects/{p1['id']}", headers=alice_hdr, json={"name": "Conflict Edit By Alice"})
        assert r_lock_a.status_code == 423, f"Expected 423 Locked for Alice while Bob holds lock, got {r_lock_a.status_code}"
        assert "bob.test@aakalaninfra.com" in r_lock_a.json()["detail"].lower()

        # Bob immediately sees Project 1 in Shared with Me & loads complete payload (rebar defaults, custom templates, shapes, CAD, MIDAS)!
        r_list_b = client.get("/api/projects", headers=bob_hdr).json()
        assert any(x["id"] == p1["id"] for x in r_list_b["shared_with_me"])
        r_get_b = client.get(f"/api/projects/{p1['id']}", headers=bob_hdr)
        assert r_get_b.status_code == 200
        got_b = r_get_b.json()["project"]
        assert got_b["access_role"] == "edit"
        assert got_b["is_active_editor"] is True and got_b["locked_by_other"] is False
        assert got_b["payload"]["component_shapes"]["wing_wall_type"] == "l_shaped"
        assert got_b["payload"]["rebar_workspace"]["default_templates"]["abutment"] == "AB-03"
        assert got_b["payload"]["rebar_workspace"]["custom_templates"][0]["id"] == "CUST-TEST-1"
        assert got_b["payload"]["cad_settings"]["plot_theme"] == "monochrome_ctb"
        assert got_b["payload"]["active_run_id"] == "u1_test_shared_run_999"

        # Shared MIDAS run access granted to Bob, denied to Charlie!
        assert project_workspace.user_can_access_midas_run("bob.test@aakalaninfra.com", "u1_test_shared_run_999") is True
        assert project_workspace.user_can_access_midas_run("charlie.test@aakalaninfra.com", "u1_test_shared_run_999") is False

        # Charlie (unshared) gets 403 Forbidden!
        assert client.get(f"/api/projects/{p1['id']}", headers=charlie_hdr).status_code == 403

        # Bob edits Project 1 cleanly as the Single Active Worker!
        r_upd_b = client.put(f"/api/projects/{p1['id']}", headers=bob_hdr, json={
            "summary_label": "3×35m PSCI · 12.0m Wide (Reviewed by Bob)",
        })
        assert r_upd_b.status_code == 200
        assert "Reviewed by Bob" in r_upd_b.json()["project"]["summary_label"]

        # K-157: Bob finishes work and passes project forward to Charlie (any other user)!
        r_ho_c = client.post(f"/api/projects/{p1['id']}/handoff", headers=bob_hdr, json={
            "target_email": "charlie.test@aakalaninfra.com",
            "note": "Please verify superstructure PT cables",
        })
        assert r_ho_c.status_code == 200 and r_ho_c.json()["active_editor_email"] == "charlie.test@aakalaninfra.com"
        # Now Bob gets 423 Locked, and Charlie can edit & save cleanly!
        assert client.put(f"/api/projects/{p1['id']}", headers=bob_hdr, json={"name": "Late Bob Edit"}).status_code == 423
        assert client.put(f"/api/projects/{p1['id']}", headers=charlie_hdr, json={
            "summary_label": "3×35m PSCI · Checked by Bob & Charlie",
        }).status_code == 200

        # K-157: Charlie returns completed project back to Original Owner Alice!
        r_ret_a = client.post(f"/api/projects/{p1['id']}/handoff", headers=charlie_hdr, json={
            "target_email": "alice.test@aakalaninfra.com",
            "note": "All checks complete, returning to original owner",
        })
        assert r_ret_a.status_code == 200 and r_ret_a.json()["returned_to_owner"] is True
        assert r_ret_a.json()["active_editor_email"] == "alice.test@aakalaninfra.com"
        # Charlie is now locked (423), and Alice can edit & save again (200) with full handoff_history!
        assert client.put(f"/api/projects/{p1['id']}", headers=charlie_hdr, json={"name": "Late Charlie Edit"}).status_code == 423
        r_a_back = client.put(f"/api/projects/{p1['id']}", headers=alice_hdr, json={
            "summary_label": "3×35m PSCI · Finalized by Alice",
        })
        assert r_a_back.status_code == 200
        assert len(r_a_back.json()["project"]["handoff_history"]) >= 3

        # Alice hands over to Bob again, then uses Emergency Owner Reclaim!
        assert client.post(f"/api/projects/{p1['id']}/handoff", headers=alice_hdr, json={"target_email": "bob.test@aakalaninfra.com"}).status_code == 200
        r_rec = client.post(f"/api/projects/{p1['id']}/handoff", headers=alice_hdr, json={"reclaim": True})
        assert r_rec.status_code == 200 and r_rec.json()["active_editor_email"] == "alice.test@aakalaninfra.com"

        # Alice downgrades Bob to 'view' -> Bob cannot PUT (403) but CAN Duplicate ("Make My Copy")!
        assert client.post(f"/api/projects/{p1['id']}/share", headers=alice_hdr, json={
            "email": "bob.test@aakalaninfra.com",
            "permission": "view",
            "hand_over_work": False,
        }).status_code == 200
        assert client.put(f"/api/projects/{p1['id']}", headers=bob_hdr, json={"name": "Hack"}).status_code == 403
        r_dup_b = client.post(f"/api/projects/{p1['id']}/duplicate", headers=bob_hdr, json={"name": "Bob Independent Copy"})
        assert r_dup_b.status_code == 200
        p_bob_copy = r_dup_b.json()["project"]
        created_ids.append(p_bob_copy["id"])
        assert p_bob_copy["owner_email"] == "bob.test@aakalaninfra.com"

        # Alice revokes Bob & Charlie -> Bob loses access immediately (403)
        r_rev = client.request("DELETE", f"/api/projects/{p1['id']}/share", headers=alice_hdr, json={"email": "bob.test@aakalaninfra.com"})
        assert r_rev.status_code == 200
        client.request("DELETE", f"/api/projects/{p1['id']}/share", headers=alice_hdr, json={"email": "charlie.test@aakalaninfra.com"})
        assert client.get(f"/api/projects/{p1['id']}", headers=bob_hdr).status_code == 403
    finally:
        # Clean up test records from SQLite
        for pid in created_ids:
            client.delete(f"/api/projects/{pid}", headers=alice_hdr)
            client.delete(f"/api/projects/{pid}", headers=bob_hdr)


def test_k160_pure_3d_lsp_export_import_roundtrip_all_components():
    """Verify K-160: Export 3D .LSP / Import 3D .LSP are 100% Pure 3D (Concrete Shape + Rebar) with lossless round-trip."""
    from app.rebar_builtin_catalog import get_default_builtin_for_component
    client = TestClient(app)
    for cid in ("abutment", "open_footing", "psci_girder", "solid_slab", "cross_girder", "tbeam_3g", "pier_cap"):
        def_tpl = get_default_builtin_for_component(cid)
        r_exp = client.post("/api/rebar-studio/export-lsp", json={
            "component": cid,
            "templateId": def_tpl["id"],
            "templateName": def_tpl["name"],
            "cover": def_tpl["cover"],
            "params": def_tpl["defaultParams"],
            "layers": def_tpl["studioState"]["layers"],
        })
        assert r_exp.status_code == 200, f"{cid} export failed: {r_exp.text}"
        lsp_txt = r_exp.text
        assert "DL-3D-TEMPLATE-LSP-2.0" in lsp_txt
        assert '(\"MODE\" . \"3D_ONLY\")' in lsp_txt
        assert "*DL_SHAPE_3D*" in lsp_txt
        assert "*DL_SPRAY_3D*" in lsp_txt
        assert "(defun dl3d-draw-concrete" in lsp_txt
        assert "(defun dl3d-draw-rebar" in lsp_txt
        assert "3DFACE" in lsp_txt and "AcDb3dPolyline" in lsp_txt
        assert "dl-draw-elevation" not in lsp_txt and "GFC_DIM_ELEV" not in lsp_txt

        # Round-trip re-import via API
        r_imp = client.post("/api/rebar-studio/import-lsp", json={
            "lsp_text": lsp_txt,
            "filename": f"3D_TEMPLATE_{cid.upper()}.lsp",
            "component": cid,
            "save_as_custom": False,
        })
        assert r_imp.status_code == 200, f"{cid} import failed: {r_imp.text}"
        imp_d = r_imp.json()
        assert imp_d["ok"] is True
        assert imp_d["format"] == "DL-3D-TEMPLATE-LSP-2.0"
        assert imp_d["mode"] == "3D_ONLY"
        assert imp_d["shape_solids_count"] >= 1
        assert imp_d["layers_count"] == len(def_tpl["studioState"]["layers"])
        assert imp_d["spray_groups_count"] >= len(def_tpl["studioState"]["layers"])
        assert "sd_svg" not in imp_d  # Zero 2D SVG rendering on 3D import!

    # Edit BOTH 3D concrete shape AND rebar mark in abutment 3D .LSP and verify lossless round-trip!
    ab_def = get_default_builtin_for_component("abutment")
    ab_lsp = client.post("/api/rebar-studio/export-lsp", json={
        "component": "abutment",
        "templateId": "AB-01",
        "templateName": ab_def["name"],
        "cover": ab_def["cover"],
        "params": ab_def["defaultParams"],
        "layers": ab_def["studioState"]["layers"],
    }).text
    assert "BEARING_PEDESTAL_1" in ab_lsp
    assert "SEISMIC_STOPPER_LONG_1" in ab_lsp
    assert "RETURN_WALL_1" in ab_lsp
    ab_lsp_edited = ab_lsp.replace('("PART" . "BEARING_PEDESTAL_1")', '("PART" . "CUSTOM_PEDESTAL_MODIFIED")')
    r_imp_ed = client.post("/api/rebar-studio/import-lsp", json={
        "lsp_text": ab_lsp_edited,
        "filename": "3D_TEMPLATE_ABUTMENT_CUSTOM.lsp",
        "component": "abutment",
        "save_as_custom": False,
    })
    assert r_imp_ed.status_code == 200
    parts = [s["part"] for s in r_imp_ed.json()["shape_3d"]]
    assert "CUSTOM_PEDESTAL_MODIFIED" in parts
    assert "RETURN_WALL_1" in parts
    assert r_imp_ed.json()["layers_count"] == 17
