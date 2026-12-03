"""Verification Suite for Design Line Smart Bridge v3.0 (Manual CIM Pack, Indexed FTS5 KB, Unified AI Copilot & Policy Checks)."""

from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import openpyxl
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app import kb_index  # noqa: E402
from app.cim_pack_generator import build_cim_pack, write_irc_calculation_report  # noqa: E402
from app.civil_nx_builders.common import BridgeSpec  # noqa: E402
from app.server import app  # noqa: E402

RUN_IDS = [
    "verify_run1_baramullah_26m_splate",
    "verify_run2_katra_32m_psci",
    "verify_run3_hisar_18m_tbeam",
    "verify_run4_narwana_boxb",
    "verify_run5_closed_loop_opt",
]


def _check_balanced_lisp(src: str, lsp_path: Path) -> None:
    depth = 0
    in_str = False
    esc = False
    for ch in src:
        if in_str:
            if ch in ("\n", "\r"):
                raise AssertionError(f"Unescaped raw newline inside string literal in {lsp_path}")
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            assert depth >= 0, f"Extra closing paren in {lsp_path}"
    assert not in_str, f"Unterminated string literal in {lsp_path}"
    assert depth == 0, f"Unbalanced LISP parens (depth={depth}) in {lsp_path}"


def test_refresh_manual_cim_packs() -> None:
    assert not (PROJECT_ROOT / "app" / "cim_automation.py").exists(), "Legacy cim_automation.py must remain removed!"
    for rid in RUN_IDS:
        rdir = PROJECT_ROOT / "runs" / rid
        sfile = rdir / "run_summary.json"
        assert sfile.exists(), f"Missing run_summary.json: {sfile}"
        data = json.loads(sfile.read_text(encoding="utf-8"))
        spec = BridgeSpec(**data["final_spec"])
        mct_p = Path(data["mct_path"]) if data.get("mct_path") else None
        cim = build_cim_pack(spec, rdir / "cim_v210_pack", data["final_summary"], mct_p, data.get("boq_reconciliation", []))
        data["cim_pack"] = cim
        rep = write_irc_calculation_report(rdir, data)
        data["report_html_path"] = str(rep)
        sfile.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

        pdir = Path(cim["pack_dir"])
        # G-12: Zero desktop automation .bat or .scr files
        assert not (pdir / "Auto_Run_CIM_and_CAD_ID.bat").exists(), f"{rid}: legacy Auto_Run_CIM_and_CAD_ID.bat must not exist"
        assert not (pdir / "cad_id_automation").exists(), f"{rid}: legacy cad_id_automation dir must not exist"
        assert "auto_bat" not in cim and "cad_import_scr" not in cim

        # IFC4 valid geometry
        assert cim["ifc_info"]["bad_geo"] == 0, f"{rid}: bad_geo != 0"
        assert Path(cim["ifc_path"]).exists()

        # Official CIM CSVs
        csvs = [Path(p) for p in cim["text_csvs"]]
        assert len(csvs) >= 1
        for c in csvs:
            txt = c.read_text(encoding="utf-8")
            assert "*SETTING_USER_SECTION" in txt
            assert re.search(r"^\*SECTION_SHAPE,\s+\S+", txt, flags=re.M)
        assert "*HORIZONTAL_ALIGNMENT_BY_LENGTH, Main_Layout" in Path(cim["layout_csv"]).read_text(encoding="utf-8")
        assert "*PATH_LINKED_ENTITY" in Path(cim["curve_csv"]).read_text(encoding="utf-8")
        assert "*MAIN_CONSTRAINT_PATH" in Path(cim["assembly_csv"]).read_text(encoding="utf-8")

        # Optional manual CAD ID helper LISP
        lsp_p = Path(cim["cad_helper_lsp"])
        assert lsp_p.exists() and lsp_p.parent.name == "cad_id_helpers"
        lsp_txt = lsp_p.read_text(encoding="utf-8")
        _check_balanced_lisp(lsp_txt, lsp_p)
        for fn in ("c:DL_SYNC", "c:DL_SECTIONS", "c:DL_AUTODIM", "c:DL_EXPORT_ALL"):
            assert fn in lsp_txt

        # Excel Sheet 5 = CIM_V210_Manual_Guide
        wb = openpyxl.load_workbook(cim["xlsx_path"], read_only=True)
        try:
            assert "CIM_V210_Manual_Guide" in wb.sheetnames
        finally:
            wb.close()

        print(f"[PASS PACK] {rid}: Manual CIM V210 + CAD ID Helper + {cim['ifc_info']['total_products']} IFC4 solids (bad_geo=0)")


def test_kb_index_and_copilot_api() -> None:
    kb_index.ensure_seeded(force_reindex=True)
    client = TestClient(app)

    # Verify health & removed automation endpoints return 404
    rh = client.get("/api/health")
    assert rh.status_code == 200 and rh.json()["version"] == "3.0.0"
    for gone in (
        "/api/system/desktop-automation-status",
        "/api/system/automate-cim-import",
        "/api/system/automate-stage3-all",
    ):
        resp = client.get(gone) if "status" in gone else client.post(gone, json={"run_id": RUN_IDS[0]})
        assert resp.status_code == 404, f"Legacy route {gone} must be removed (got {resp.status_code})"

    # Stats & seed search checks
    rs = client.get("/api/kb/stats")
    assert rs.status_code == 200
    st = rs.json()
    assert st["doc_count"] >= 10 and st["chunk_count"] >= 30, f"Unexpected low KB counts: {st}"

    for q in ("By Plane CAD ID", "IRC 22 shear connector ISMC 100", "Lacey scour depth"):
        rhit = client.get("/api/kb/search", params={"q": q})
        assert rhit.status_code == 200
        hits = rhit.json()["hits"]
        assert len(hits) >= 1, f"FTS5 search returned 0 hits for '{q}'"

    # Punctuation-heavy FTS5 query stability
    rpunc = client.get("/api/kb/search", params={"q": "IRC:112-2020 (L/600) POT-PTFE??"})
    assert rpunc.status_code == 200 and len(rpunc.json()["hits"]) >= 1

    # Chat Actions across Stage 1 -> Stage 3
    r_s1 = client.post("/api/copilot/chat", json={"message": "Design a 28m 2-lane steel plate girder in Zone V with M40 deck"})
    assert r_s1.status_code == 200
    d_s1 = r_s1.json()
    assert d_s1["ok"] is True
    assert any(a["type"] == "update_stage1_setu" for a in d_s1["actions"]), f"Missing Stage-1 update action: {d_s1['actions']}"
    s1_patch = next(a["params"]["patch"] for a in d_s1["actions"] if a["type"] == "update_stage1_setu")
    assert s1_patch["type"] == "splate" and s1_patch["total"] == 28.0 and s1_patch.get("spans") == 1 and s1_patch["lanes"] == 2 and s1_patch["zone"] == 5 and s1_patch["fckD"] == 40

    r_pre = client.post("/api/copilot/chat", json={"message": "Load Baramullah 26m Pilot preset"})
    assert r_pre.status_code == 200
    assert any(a["type"] == "load_preset" and a["params"]["preset_id"] == "baramullah_26m_splate" for a in r_pre.json()["actions"])

    r_st2 = client.post("/api/copilot/chat", json={"message": "Run live MIDAS Civil NX Stage 2 verification"})
    assert r_st2.status_code == 200
    assert any(a["type"] == "run_stage2_midas" for a in r_st2.json()["actions"])

    r_cim = client.post("/api/copilot/chat", json={"message": "How to manually import into MIDAS CIM V210 and CAD ID?"})
    assert r_cim.status_code == 200
    assert any(k in r_cim.json()["reply"] for k in ("Blue", "CIM", "IFC", "Import", "import"))
    assert len(r_cim.json()["citations"]) >= 1

    # Knowledge-Gap Creation + Fulfillment via Note + Cleanup (use genuinely unindexed IRC:SP:37)
    r_gap = client.post("/api/copilot/chat", json={"message": "Check IRC:SP:37 bridge load carrying capacity and load-testing rules"})
    assert r_gap.status_code == 200
    g_req = r_gap.json().get("kb_gap_request")
    assert g_req and "37" in g_req["code_or_doc"], f"Expected IRC:SP:37 gap request, got {g_req}"
    req_id = g_req["req_id"]

    reqs = client.get("/api/kb/requests", params={"status": "pending"}).json()["requests"]
    assert any(x["req_id"] == req_id for x in reqs)

    # Fulfill via add-note linked to request_id
    r_add = client.post(
        "/api/kb/add-note",
        json={
            "title": "IRC:SP:37-2010 Bridge Load Rating Temp Note",
            "code_ref": "IRC:SP:37-2010",
            "category": "IRC Code",
            "content": "Bridge load rating under IRC:SP:37 evaluates inventory and operating load factors with full-scale load testing.",
            "request_id": req_id,
        },
    )
    assert r_add.status_code == 200
    added_doc_id = r_add.json()["document"]["doc_id"]

    # Subsequent query finds indexed IRC:SP:37 and does NOT re-raise gap
    r_after = client.post("/api/copilot/chat", json={"message": "Check IRC:SP:37 bridge load carrying capacity and load-testing rules"})
    assert r_after.status_code == 200 and r_after.json().get("kb_gap_request") is None

    # Upload TXT + XLSX check
    r_up1 = client.post(
        "/api/kb/upload",
        files={"file": ("test_borelog.txt", b"Borehole BH-1 shows dense sand with N=35 and SBC=320 kPa at 4.5m depth.", "text/plain")},
        data={"title": "Test Borehole Log BH-1", "category": "Project Data", "code_ref": "BH-1"},
    )
    assert r_up1.status_code == 200
    up1_id = r_up1.json()["document"]["doc_id"]

    # Build in-memory XLSX
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rates"
    ws.append(["Item", "Unit", "Rate_INR"])
    ws.append(["M40 Concrete Girder", "cum", 9850])
    xb = io.BytesIO()
    wb.save(xb)
    r_up2 = client.post(
        "/api/kb/upload",
        files={"file": ("test_sor.xlsx", xb.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"title": "Test SOR Workbook", "category": "Project Rates", "code_ref": "TEST-SOR"},
    )
    assert r_up2.status_code == 200
    up2_id = r_up2.json()["document"]["doc_id"]

    # Verify XLSX content searchable
    rx = client.get("/api/kb/search", params={"q": "9850 M40 Concrete"})
    assert any(h["doc_id"] == up2_id for h in rx.json()["hits"])

    # Clean up test user docs & test request so repo DB stays spotless
    for did in (added_doc_id, up1_id, up2_id):
        rd = client.delete(f"/api/kb/documents/{did}")
        assert rd.status_code == 200
    with kb_index._get_conn() as conn:
        conn.execute("DELETE FROM kb_requests WHERE req_id = ?", (req_id,))
        conn.commit()

    # Ensure HTML shell injects all v3 scripts safely via rpartition
    r_root = client.get("/")
    assert r_root.status_code == 200
    html_txt = r_root.text
    for scr in ("midas_plugin.css", "midas_plugin.js", "kb_panel.js", "ai_copilot.js"):
        assert scr in html_txt, f"Missing {scr} in served index HTML"

    print("[PASS KB+COPILOT] FTS5 seed + search + note/txt/xlsx upload + gap lifecycle + Copilot actions + v3 HTML shell passed!")


def test_preservation_security_and_g11() -> None:
    html_p = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")
    lsp_p = Path(r"C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\AutoLISP_StepByStep\BRIDGE_26M_COMP01_02.lsp")
    cf_p = Path(r"C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\aaklan-bridge-autolisp")
    assert html_p.exists() and html_p.stat().st_size == 809216
    assert lsp_p.exists() and lsp_p.stat().st_size == 102503
    assert cf_p.exists()

    pdfs = list((PROJECT_ROOT / "runs").rglob("*.pdf"))
    assert len(pdfs) == 0, f"G-11 violation: unexpected PDFs in runs/: {pdfs}"

    pat = re.compile(r"(AIza[0-9A-Za-z_-]{20,}|sk-[0-9A-Za-z]{20,}|MAPI-Key\s*[:=]\s*['\"][0-9A-Za-z._-]{15,}['\"]|PKID\s*[:=]\s*['\"][0-9A-Za-z-]{8,}['\"])")
    for p in PROJECT_ROOT.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".py", ".js", ".css", ".html", ".md", ".bat", ".json", ".txt", ".csv", ".lsp", ".xml"):
            assert not pat.search(p.read_text(errors="ignore")), f"Secret pattern in {p}"

    for folder in ("app", "backend", "frontend", "knowledge_base"):
        for p in (PROJECT_ROOT / folder).rglob("*"):
            if p.is_file() and p.suffix.lower() in (".py", ".js", ".css", ".html", ".md"):
                low = p.read_text(errors="ignore").lower()
                assert "micada" not in low and "sdonarwanacad" not in low and "sdo narwana" not in low, f"Office identity leaked in {p}"

    print("[PASS POLICY+SEC] HTML 809216 B & AutoLISP 102503 B untouched, 0 runs/*.pdf (G-11), 0 secret leaks, 0 SDO/MICADA hits!")


def main() -> int:
    test_refresh_manual_cim_packs()
    test_kb_index_and_copilot_api()
    test_preservation_security_and_g11()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
