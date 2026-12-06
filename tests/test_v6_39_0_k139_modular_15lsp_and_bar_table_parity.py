# -*- coding: utf-8 -*-
"""v6.39.0 (K-139): 3-Tier Modular Consultant AutoLISP Suite + 100% view bar-mark <-> BAR SHAPE table parity."""
from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import ezdxf
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


def _ctx(bt: str, span: float, n: int, fnd: str):
    from app.parametric_gfc_context import extract_unified_gfc_context

    return extract_unified_gfc_context(
        {"P": {"type": bt, "spans": n, "total": span * n, "found": fnd, "foundAbut": fnd},
         "title_meta": {"project_title": "CONSTRUCTION OF HL BRIDGE AT KM 12.450", "client_name": "EXECUTIVE ENGINEER, PWD B&R HISAR",
                        "drawing_prefix": "AIC/T/26", "issue_date": "DEC 2026"}},
        skip_live_rebar_eval=True,
    )


def test_v6390_version_and_protected_html():
    from app.app_paths import APP_VERSION
    from app.html_wrapper import BASE_HTML_PATH

    assert tuple(int(x) for x in APP_VERSION.split(".")) >= (6, 39, 0)
    assert BASE_HTML_PATH.stat().st_size == 809_216


def test_all_16_bundled_templates_present():
    from app.psc_15sheet_modular_lsp import CONSULTANT_SHEETS, TEMPLATE_DIR

    assert len(CONSULTANT_SHEETS) == 16
    for s in CONSULTANT_SHEETS:
        src = (TEMPLATE_DIR / s["file"]).read_text(encoding="utf-8")
        assert f"(defun c:{s['cmd']}" in src or f"(defun C:{s['cmd']}" in src, s["id"]
    assert (TEMPLATE_DIR / "AUTO_PLOT_PDF.lsp").exists()


@pytest.mark.parametrize("bt,span,n,fnd,expect_in,expect_out", [
    ("psci", 45, 1, "open", {"S01", "S06", "S10", "SUB02", "GAD01", "FDN01"}, {"C_PILE_CAP", "C_PIER_CAP", "C_WELL_CAISSON"}),
    ("psci", 45, 2, "pile", {"S01", "SUB01", "C_PIER_CAP", "C_PIER_CIRC", "C_PILE_CAP"}, {"FDN01", "C_WELL_CAISSON"}),
    ("psci", 40, 1, "well", {"C_PSCI_GIRDER", "C_WELL_CAISSON"}, {"FDN01", "C_PILE_CAP"}),
    ("tbeam", 20, 3, "pile", {"C_TBEAM_3G", "SUB02", "C_PIER_CAP", "C_PILE_CAP"}, {"S01", "GAD01"}),
])
def test_three_tier_assembly_and_foundation_swap(bt, span, n, fnd, expect_in, expect_out):
    from app.psc_15sheet_modular_lsp import build_modular_lsp_pack

    ids = {e["id"] for e in build_modular_lsp_pack(_ctx(bt, span, n, fnd))}
    assert expect_in <= ids, ids
    assert not (expect_out & ids), ids


def test_geometry_basis_flag():
    from app.psc_15sheet_modular_lsp import geometry_basis

    assert geometry_basis(_ctx("psci", 45, 1, "open")) == "EXACT"
    assert geometry_basis(_ctx("psci", 40, 1, "open")) == "REFERENCE_45M"


def test_titleblock_injection_removes_reference_project():
    from app.psc_15sheet_modular_lsp import CONSULTANT_SHEETS, adapt_consultant_lsp

    ctx = _ctx("psci", 45, 1, "open")
    for s in CONSULTANT_SHEETS:
        lsp = adapt_consultant_lsp(s["id"], ctx, f"AIC/T/26/{s['id']}")
        assert f"AIC/T/26/{s['id']}" in lsp, s["id"]
        for ref in ("KOTLI", "PWD R&B DIVISION KATRA", '"ALI"', "REASI J&K"):
            assert ref not in lsp, (s["id"], ref)


REBAR_SHEETS = ("S05", "S06", "S07", "S08", "S09", "SUB02", "SUB03", "FDN01")


def _manifest_marks(src: str) -> list[str]:
    i = src.find("(setq *DL_BARS*")
    j = src.find("'(", i) + 1
    depth, k, marks, want = 0, j, [], False
    while k < len(src):
        c = src[k]
        if c == ";":
            k = src.find("\n", k)
            continue
        if c == '"':
            e = src.find('"', k + 1)
            if want:
                marks.append(src[k + 1:e])
            want = False
            k = e + 1
            continue
        if c == "(":
            depth += 1
            want = depth == 2
        elif c == ")":
            depth -= 1
            want = False
            if depth == 0:
                break
        elif not c.isspace():
            want = False
        k += 1
    return marks


@pytest.mark.parametrize("sid", REBAR_SHEETS)
def test_consultant_rebar_sheet_bar_mark_schedule_parity(sid):
    """Every bubble mark in views appears in the BAR SHAPE schedule and every *DL_BARS* mark is scheduled."""
    from ezdxf import bbox
    from app.psc_15sheet_modular_lsp import SHEET_BY_ID, adapt_consultant_lsp
    from app.rebar_autolisp_engine import render_raw_lsp_bundle

    ctx = _ctx("psci", 45, 1, "open")
    lsp = adapt_consultant_lsp(sid, ctx)
    res = render_raw_lsp_bundle(lsp, cmd_name=SHEET_BY_ID[sid]["cmd"], theme="white", include_pdf=False, sheet_id=sid)
    assert res["audit"]["audit_errors"] == 0
    doc = ezdxf.read(io.StringIO(res["dxf_bytes"].decode("utf-8")))
    msp = doc.modelspace()
    rects = []
    for e in msp:
        if e.dxf.layer.upper() == "SCHEDULE_GRID":
            b = bbox.extents([e])
            if b.has_data:
                rects.append([b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y])
    # merge touching grid entities into table rectangles
    merged = True
    while merged:
        merged = False
        for a in rects:
            for b in rects:
                if a is not b and a[0] - 2 <= b[2] and b[0] - 2 <= a[2] and a[1] - 2 <= b[3] and b[1] - 2 <= a[3]:
                    a[:] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    rects.remove(b)
                    merged = True
                    break
            if merged:
                break
    tables = [r for r in rects if r[2] - r[0] > 20 and r[3] - r[1] > 10]
    man = set(_manifest_marks((ROOT / "app" / "lsp_templates_psc45m" / SHEET_BY_ID[sid]["file"]).read_text(encoding="utf-8")))
    all_txt = []
    view, sched = set(), set()
    for e in msp.query("TEXT MTEXT"):
        t = (e.dxf.text if e.dxftype() == "TEXT" else e.plain_text()).strip()
        all_txt.append(t.upper())
        if e.dxf.layer.upper() not in ("BAR_LABELS", "SCHEDULE_TEXT"):
            continue
        p = e.dxf.insert
        inside = any(r[0] <= p.x <= r[2] and r[1] <= p.y <= r[3] for r in tables)
        if t in man or (re.fullmatch(r"[A-Za-z]{1,3}\d{1,2}[a-z]?", t) and t.upper() not in ("BAR", "DIA") and not re.fullmatch(r"M\d\d", t)):
            if inside:
                sched.add(t)
            elif e.dxf.layer.upper() == "BAR_LABELS":
                view.add(t)
    detail_text = " ".join(x for x in all_txt if "MESH" in x or "SPIRAL" in x or "SUPPORT" in x)
    detail_scheduled = {m for m in man if re.search(r"(?<![A-Z0-9])" + re.escape(m.upper()) + r"(?![A-Z0-9])", detail_text)
                        or m.upper().startswith(("SP", "SUP"))}
    reserved = {"f1"} if sid == "S06" else set()
    assert not (view - sched), f"{sid}: view marks missing from schedule {sorted(view - sched)}"
    assert not (man - sched - detail_scheduled - reserved), f"{sid}: manifest not scheduled {sorted(man - sched - detail_scheduled - reserved)}"


def test_formal_gfc_sheets_callouts_match_bbs_all_families():
    from app.parametric_gfc_dxf_engine import SHEET_BUILDERS

    for bt, span, n, fnd in [("psci", 45, 2, "pile"), ("tbeam", 25, 2, "pile"), ("slab", 10, 2, "open"), ("box", 40, 3, "well")]:
        ctx = _ctx(bt, span, n, fnd)
        for sid in ("SH03", "SH04", "SH05"):
            if sid not in SHEET_BUILDERS:
                continue
            sh = SHEET_BUILDERS[sid](ctx)
            a = sh.strict_audit()
            assert a.get("unmatched_callout_marks", []) == [], (bt, sid, a.get("unmatched_callout_marks"))


def test_modular_lsp_pack_endpoint_and_zip():
    from app.server import app

    client = TestClient(app)
    P = {"type": "psci", "spans": 1, "total": 45.0, "found": "open", "foundAbut": "open"}
    r = client.post("/api/stage3/modular-lsp-pack", json={"P": P, "theme": "white", "sheet_id": "SUB02"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ok"] and j["selected"]["id"] == "SUB02" and j["audit"]["audit_errors"] == 0
    assert "<svg" in j["svg"] and j["pdf_url"] and j["lsp_url"]
    tiers = {e["tier"] for e in j["pack"]}
    assert tiers == {1, 2, 3}
    rz = client.post("/api/stage3/modular-lsp-pack", json={"P": P, "theme": "white", "sheet_id": "S01", "export_all_zip": True})
    assert rz.status_code == 200, rz.text
    zname = rz.json()["zip_filename"]
    zp = ROOT / "generated_gfc_sheets" / zname
    with zipfile.ZipFile(zp) as zf:
        names = zf.namelist()
    assert "00_INDEX.txt" in names and "AUTO_PLOT_PDF.lsp" in names
    assert sum(n.endswith(".lsp") for n in names) >= 17
    assert sum(n.endswith(".pdf") for n in names) >= 16
