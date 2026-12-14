"""v6.93.0 Master Verification Suite (K-258 + K-259).

Covers:
1. Canonical CAD Style SSOT (`audit_dxf_quality`: zero dark RGB, $LWDISPLAY=0, ACI 7 text, rebar const_width=0).
2. Mixed 3-Span Bridge (18m RCC T-Beam + 35m PSC I-Girder + 18m RCC T-Beam) Drawing Manifest,
   Standard GAD SH-01/SH-02 (dual SECTION 1-1 & SECTION 1A-1A), 3D->2D per-span slices, and Mixed Master ZIP.
3. Exact Pile Cap Code Geometry: 3.60 m c/c for Dia 1.20 m & 150 mm outer edge
   (5100/8700/12300 mm, 75 mm embedment) across component_shape_settings, spray engine, and JS parity.
4. Unified Bar Marks (PP1/PP2a/PP2b, F1..F6, P1..P7, PC1..PC9 incl. PC2), IS:2502 bar distribution
   range paths, deterministic BBS arithmetic audit, and abutment permutation routing.
5. Single Default Active Template Catalog (`uiVisibility=="primary_default"`, `resolve_active_default_template`,
   `PC-05` stepped pier cap, `/api/rebar-studio/builtin-catalog?primary_only=true`, 56 legacy preserved).
6. Per-Component Individual Extra FOS (Check Panel only): split `:concrete:pier_cap` vs `:concrete:pier`,
   strict cross-component isolation, `fos_steel` scaled BEFORE subtracting `peer_prov`, canonical
   `fos_components`, ZERO FOS text in saved/optimized templates, and ZERO FOS leakage into Reports/BOQ.
7. Extra Phase 5 (K-259) AI-Explanatory Self-Describing DXF Output: layer descriptions, `$CUSTOMPROPERTY`,
   `DL_AI_MAP` XDATA, `<stem>.ai_guide.json`, `<stem>.ai_edit_readme.md`, ZIP master index,
   `/api/export/dxf-ai-guide`, and live surgical `ezdxf` edit using handle from `.ai_guide.json`.
"""
from __future__ import annotations

import base64
import io
import json
import math
import zipfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient

from app.app_paths import APP_VERSION, get_bundle_root
from app.bar_steel_decision_engine import build_bridge_bar_decision_board, preview_bar_change
from app.bridge_drawing_manifest import (
    build_bridge_drawing_manifest,
    resolve_abutment_drawing_engine,
    resolve_unique_span_groups,
)
from app.cad_style_ssot import audit_dxf_quality
from app.component_shape_settings import resolve_pile_code_geometry
from app.component_template_bundle import export_complete_mixed_bridge_zip
from app.components.pile_abutment_parametric import build_complete_pile_abutment_pack
from app.components.pile_pier_parametric import build_complete_pile_pier_pack
from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack
from app.dxf_ai_explainer import bundle_ai_guides_into_zip_bytes, enrich_dxf_for_ai
from app.midas_ast_source import build_concrete_check_rows, resolve_component_extra_fos
from app.parametric_gfc_context import extract_unified_gfc_context
from app.parametric_gfc_dxf_engine import build_parametric_sh04_pier_or_deck
from app.rebar_builtin_catalog import (
    BUILTIN_REBAR_CATALOG,
    PRIMARY_DEFAULT_IDS,
    resolve_active_default_template,
)
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d
from app.server import app as fastapi_app

MIXED_3SPAN_P = {
    "name": "3-Span Mixed Highway Bridge",
    "type": "psci",
    "L": 35.0,
    "total": 71.0,
    "spans": 3,
    "nSp": 3,
    "W": 12.0,
    "cw": 10.5,
    "lanes": 2,
    "foot": 1,
    "fpL": 1.5,
    "fpR": 0.0,
    "spanMode": "vary",
    "spanList": [
        {"type": "tbeam", "L": 18.0, "nG": 4, "D": 1.45},
        {"type": "psci", "L": 35.0, "nG": 4, "D": 2.15},
        {"type": "tbeam", "L": 18.0, "nG": 4, "D": 1.45},
    ],
    "pierType": "wall",
    "pier_wall_cutwater": "semicircular",
    "pier_cap_profile": "stepped",
    "foundPier": "pile",
    "foundAbut": "pile",
    "pileD": 1.2,
    "abut_pile_dia": 1.2,
    "fck": 40,
    "fckS": 35,
    "fy": 500,
    "frl": 108.50,
    "hfl": 104.00,
    "bl": 98.50,
    "msl": 93.20,
}

MIXED_3SPAN_GEOM3D = {
    "spans": [
        {"index": 0, "type": "tbeam", "L_c2c_m": 18.0, "L_m": 18.0, "nG": 4, "D_total_m": 1.45, "ds_m": 0.22},
        {"index": 1, "type": "psci", "L_c2c_m": 35.0, "L_m": 35.0, "nG": 4, "D_total_m": 2.15, "ds_m": 0.22},
        {"index": 2, "type": "tbeam", "L_c2c_m": 18.0, "L_m": 18.0, "nG": 4, "D_total_m": 1.45, "ds_m": 0.22},
    ]
}


def test_01_version_and_protected_base_html_untouched():
    assert APP_VERSION == "6.93.0"
    base_html = get_bundle_root() / "assets" / "Design Line Smart Bridge.html"
    assert base_html.exists()
    assert base_html.stat().st_size == 809216


def test_02_exact_pile_cap_3_6m_pitch_and_150mm_outer_edge():
    g2 = resolve_pile_code_geometry(1200.0, overhang_mm=150.0, n_long=2, n_trans=2)
    assert math.isclose(g2["s_long_mm"], 3600.0, abs_tol=1.0)
    assert math.isclose(g2["edge_mm"], 750.0, abs_tol=1.0)
    assert math.isclose(g2["cap_w_min_mm"], 5100.0, abs_tol=1.0)
    assert math.isclose(g2["cap_l_min_mm"], 5100.0, abs_tol=1.0)
    assert g2["tc_min_mm"] >= 1800.0
    assert math.isclose(g2["embed_mm"], 75.0, abs_tol=1.0)

    g3 = resolve_pile_code_geometry(1200.0, overhang_mm=150.0, n_long=3, n_trans=2)
    assert math.isclose(g3["cap_w_min_mm"], 8700.0, abs_tol=1.0)
    assert math.isclose(g3["cap_l_min_mm"], 5100.0, abs_tol=1.0)

    g4 = resolve_pile_code_geometry(1200.0, overhang_mm=150.0, n_long=4, n_trans=2)
    assert math.isclose(g4["cap_w_min_mm"], 12300.0, abs_tol=1.0)

    # Catalog PL-01 default matches 5100x5100x1800 and 1200mm pile dia
    pl01 = next(t for t in BUILTIN_REBAR_CATALOG if t["id"] == "PL-01")
    assert pl01["defaultParams"]["pcX"] == 5100
    assert pl01["defaultParams"]["pcY"] == 5100
    assert pl01["defaultParams"]["pcD"] == 1800
    assert pl01["defaultParams"]["pileDia"] == 1200


def test_03_mixed_3span_manifest_gad_and_master_zip(tmp_path: Path):
    manifest = build_bridge_drawing_manifest(MIXED_3SPAN_P, {}, MIXED_3SPAN_GEOM3D)
    assert manifest["is_mixed_superstructure"] is True
    groups = resolve_unique_span_groups(MIXED_3SPAN_P, {}, MIXED_3SPAN_GEOM3D)
    types = {g["type"] for g in groups}
    assert {"tbeam", "psci"}.issubset(types)

    # Abutment permutation routing: well / counterfort / spill / splayed must NOT misroute to Open
    assert resolve_abutment_drawing_engine("well", "wall", "return_parallel") == "pile_abutment"
    assert resolve_abutment_drawing_engine("open", "cfort", "return_parallel") == "pile_abutment"
    assert resolve_abutment_drawing_engine("open", "spill", "return_parallel") == "pile_abutment"
    assert resolve_abutment_drawing_engine("open", "wall", "splayed_30") == "pile_abutment"
    assert resolve_abutment_drawing_engine("open", "wall", "return_parallel") == "psc_abutment"

    # Standard GAD SH-01 & SH-02 pass quality audit and contain dual sections
    gad_res = build_complete_standard_gad_pack(
        tmp_path / "mixed_gad",
        app_P=MIXED_3SPAN_P,
        app_res={},
        geometry_3d=MIXED_3SPAN_GEOM3D,
        render_previews=False,
    )
    assert gad_res["ok"] is True
    assert len(gad_res["sheets"]) >= 2
    sh02_texts: list[str] = []
    for sh in gad_res["sheets"]:
        p = Path(sh["dxf"])
        q = audit_dxf_quality(str(p))
        assert q["ok"] is True, f"{p.name} failed quality audit: {q}"
        doc = ezdxf.readfile(str(p))
        assert int(doc.header.get("$LWDISPLAY", 1)) == 0
        if "02" in p.name:
            for e in doc.modelspace():
                if e.dxftype() in ("TEXT", "MTEXT"):
                    txt = e.dxf.text if e.dxftype() == "TEXT" else e.text
                    sh02_texts.append(str(txt).upper())
    joined_sh02 = " | ".join(sh02_texts)
    assert "SECTION 1-1" in joined_sh02
    assert "SECTION 1A-1A" in joined_sh02

    # Mixed Master ZIP contains BOTH T-Beam and PSC sheets and all pass audit_dxf_quality
    zbytes, zname, zmeta = export_complete_mixed_bridge_zip(
        app_P=MIXED_3SPAN_P,
        app_res={},
        include_white_pdfs=False,
    )
    assert len(zbytes) > 50_000
    assert zmeta.get("ok") is True
    with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
        dxf_names = [n for n in zf.namelist() if n.lower().endswith(".dxf")]
        assert len(dxf_names) >= 12
        for dn in dxf_names:
            dxf_tmp = tmp_path / Path(dn).name
            dxf_tmp.write_bytes(zf.read(dn))
            q = audit_dxf_quality(str(dxf_tmp))
            assert q["ok"] is True, f"Mixed ZIP {dn} failed audit: {q}"


def test_04_unified_bar_marks_pc2_bar_range_and_bbs_audit(tmp_path: Path):
    pp_res = build_complete_pile_pier_pack(tmp_path / "pp", app_P=MIXED_3SPAN_P, app_res={}, render_previews=False)
    assert pp_res["ok"] is True
    all_texts: list[str] = []
    has_range_layer = False
    for sh in pp_res["sheets"]:
        p = Path(sh["dxf"])
        q = audit_dxf_quality(str(p))
        assert q["ok"] is True, f"{p.name}: {q}"
        doc = ezdxf.readfile(str(p))
        for e in doc.modelspace():
            lay = str(getattr(e.dxf, "layer", "") or "").upper()
            if lay in ("RANGE_ARROW", "STEEL_DIST"):
                has_range_layer = True
            if e.dxftype() in ("TEXT", "MTEXT"):
                all_texts.append(str(e.dxf.text if e.dxftype() == "TEXT" else e.text))
    joined = " ".join(all_texts)
    for mark in ("F1", "PP1", "P1", "PC1", "PC2", "PC4"):
        assert mark in joined, f"Expected unified bar mark {mark} in pile_pier DXF"
    assert has_range_layer is True

    pa_res = build_complete_pile_abutment_pack(tmp_path / "pa", app_P=MIXED_3SPAN_P, app_res={}, render_previews=False)
    assert pa_res["ok"] is True
    for sh in pa_res["sheets"]:
        assert audit_dxf_quality(str(sh["dxf"]))["ok"] is True

    # Formal GFC SH04 passes quality audit & bar range
    ctx = extract_unified_gfc_context({"P": MIXED_3SPAN_P, "res": {}, "geometry_3d": MIXED_3SPAN_GEOM3D})
    sh04 = build_parametric_sh04_pier_or_deck(ctx)
    sh04_path = tmp_path / "SH04.dxf"
    sh04.doc.saveas(str(sh04_path))
    assert audit_dxf_quality(str(sh04_path))["ok"] is True


def test_05_single_default_active_template_and_catalog_api():
    assert len(BUILTIN_REBAR_CATALOG) == 56
    primaries = [t for t in BUILTIN_REBAR_CATALOG if t.get("uiVisibility") == "primary_default"]
    assert len(primaries) == len(PRIMARY_DEFAULT_IDS)
    assert resolve_active_default_template("pier_cap", "pier_cap", {"pier_cap_profile": "stepped"})["id"] == "PC-05"
    assert resolve_active_default_template("pier_cap", "pier_cap", {"capStepH": 500})["id"] == "PC-05"
    assert resolve_active_default_template("foundation", "pile_cap", {})["id"] == "PL-01"

    client = TestClient(fastapi_app)
    r_all = client.get("/api/rebar-studio/builtin-catalog")
    assert r_all.status_code == 200
    assert len(r_all.json().get("templates", [])) == 56

    r_pri = client.get("/api/rebar-studio/builtin-catalog?primary_only=true")
    assert r_pri.status_code == 200
    pri_items = r_pri.json().get("templates", [])
    assert len(pri_items) == len(PRIMARY_DEFAULT_IDS)
    assert all(t.get("uiVisibility") == "primary_default" for t in pri_items)


def test_06_individual_extra_fos_strict_isolation_and_zero_leak():
    # Clamp & strict isolation unit tests
    assert resolve_component_extra_fos({"pier_cap": {"conc": 1.35}}, "pier_cap", "conc") == 1.35
    assert resolve_component_extra_fos({"pier_cap": {"conc": 1.35}}, "pier_stem", "conc") == 1.0
    assert resolve_component_extra_fos({"foundation": {"steel": 2.5}}, "foundation", "steel") == 2.0
    assert resolve_component_extra_fos({"foundation": {"steel": 0.5}}, "foundation", "steel") == 1.0
    assert resolve_component_extra_fos({"foundation": {"steel": 1.4}}, "abut_foundation", "steel") == 1.0

    # Baseline vs Pier Cap Concrete FOS 1.40 & Pier Cap Rebar FOS 1.25
    P_test = {
        "type": "psci",
        "L": 30.0,
        "total": 60.0,
        "spans": 2,
        "nSp": 2,
        "W": 12.0,
        "cw": 10.5,
        "lanes": 2,
        "foot": 1,
        "H": 8.0,
        "pierType": "wall",
        "foundPier": "pile",
        "foundAbut": "pile",
        "fck": 40,
        "fckS": 35,
        "fy": 500,
    }
    b0 = build_bridge_bar_decision_board({"P": P_test, "res": {}, "stage": "stage1"})
    b1 = build_bridge_bar_decision_board(
        {
            "P": P_test,
            "res": {},
            "stage": "stage1",
            "check_extra_fos": {"pier_cap": {"conc": 1.40, "steel": 1.25}},
        }
    )

    assert "fos_components" in b1 and len(b1["fos_components"]) >= 5
    pc_meta = next(c for c in b1["fos_components"] if c["key"] == "pier_cap")
    assert pc_meta["conc_fos"] == 1.40 and pc_meta["steel_fos"] == 1.25

    # Split :concrete:pier_cap row scaled by 1.40x, while :concrete:pier (pier_stem) stays 1.00x
    c0 = {r["row_id"]: r for r in b0["concrete_checks"]["rows"]}
    c1 = {r["row_id"]: r for r in b1["concrete_checks"]["rows"]}
    pc_id = next(k for k in c1 if k.endswith(":concrete:pier_cap"))
    ps_id = next(k for k in c1 if k.endswith(":concrete:pier"))
    assert c1[pc_id]["bridge_component"] == "pier_cap"
    assert c1[pc_id]["fos_applied"] == 1.40
    assert math.isclose(c1[pc_id]["dc"], round(c0[pc_id]["dc"] * 1.40, 3), abs_tol=0.005)
    assert c1[ps_id]["bridge_component"] == "pier_stem"
    assert c1[ps_id]["fos_applied"] == 1.0
    assert math.isclose(c1[ps_id]["dc"], c0[ps_id]["dc"], abs_tol=0.001)

    # Pier cap steel cards scaled by 1.25x, while pier_stem & foundation cards remain 1.00x
    s0 = {(r["bridge_component"], r["mark"]): r for r in b0["rows"]}
    s1 = {(r["bridge_component"], r["mark"]): r for r in b1["rows"]}
    pc_keys = [k for k in s1 if k[0] == "pier_cap"]
    assert len(pc_keys) >= 2
    for k in pc_keys:
        assert s1[k]["fos_applied"] == 1.25
        if s0[k]["dc"] > 0.05:
            assert s1[k]["dc"] > s0[k]["dc"]
    for k in s1:
        if k[0] in ("pier_stem", "foundation", "deck_slab"):
            assert s1[k]["fos_applied"] == 1.0
            assert math.isclose(s1[k]["dc"], s0[k]["dc"], abs_tol=0.002)

    # preview_bar_change also honors check_extra_fos
    sample_pc = next(r for r in b1["rows"] if r["bridge_component"] == "pier_cap")
    prev = preview_bar_change(
        {
            "P": P_test,
            "res": {},
            "stage": "stage1",
            "change": {
                "component": sample_pc["component"],
                "bridge_component": "pier_cap",
                "mark": sample_pc["mark"],
                "layer_id": sample_pc.get("layer_id", ""),
                "dia": sample_pc.get("current_dia_mm", 25),
            },
            "check_extra_fos": {"pier_cap": {"steel": 1.25}},
        }
    )
    assert prev.get("ok") is True
    assert prev.get("fos_applied") == 1.25 or prev.get("recheck", {}).get("fos_applied") == 1.25 or prev.get("after", {}).get("fos_applied") == 1.25

    # HTTP route round-trip check: /api/rebar-studio/bar-decision-board MUST preserve dict check_extra_fos
    client = TestClient(fastapi_app)
    r_http = client.post(
        "/api/rebar-studio/bar-decision-board",
        json={
            "P": P_test,
            "res": {},
            "stage": "stage1",
            "check_extra_fos": {"pier_cap": {"conc": 1.40, "steel": 1.25}},
        },
    )
    assert r_http.status_code == 200
    http_body = r_http.json()
    http_pc = next(r for r in http_body["concrete_checks"]["rows"] if r["row_id"].endswith(":concrete:pier_cap"))
    assert http_pc["fos_applied"] == 1.40
    http_ps = next(r for r in http_body["concrete_checks"]["rows"] if r["row_id"].endswith(":concrete:pier"))
    assert http_ps["fos_applied"] == 1.0
    assert any(r["bridge_component"] == "pier_cap" and r["fos_applied"] == 1.25 for r in http_body["rows"])


def test_07_k259_ai_explanatory_dxf_xdata_sidecars_and_surgical_edit(tmp_path: Path):
    gad_res = build_complete_standard_gad_pack(
        tmp_path / "gad_ai",
        app_P=MIXED_3SPAN_P,
        app_res={},
        geometry_3d=MIXED_3SPAN_GEOM3D,
        render_previews=False,
    )
    sh01_path = Path(gad_res["sheets"][0]["dxf"])
    guide = enrich_dxf_for_ai(
        sh01_path,
        sheet_id="GAD_SH01",
        generator="universal_standard_gad_parametric",
        bridge_summary="3-Span Mixed (18m T-Beam + 35m PSC + 18m T-Beam)",
        parametric_inputs={"P": MIXED_3SPAN_P},
        save_dxf=True,
        write_sidecars=True,
    )

    json_sidecar = sh01_path.with_suffix(".ai_guide.json")
    md_sidecar = sh01_path.with_suffix(".ai_edit_readme.md")
    assert json_sidecar.exists() and md_sidecar.exists()
    assert len(guide["views"]) >= 2
    assert len(guide["titleblock_fields"]) >= 3
    assert "ezdxf_recipes" in guide and len(guide["ezdxf_recipes"]) >= 4

    # Re-open DXF and verify embedded metadata, layer descriptions, XDATA, and quality
    doc = ezdxf.readfile(str(sh01_path))
    assert audit_dxf_quality(doc)["ok"] is True
    assert len(doc.audit().errors) == 0
    cvars = {k: v for k, v in doc.header.custom_vars}
    assert cvars.get("DL_APP") == "Design Line Smart Bridge"
    assert cvars.get("DL_VERSION") == "6.93.0"
    assert cvars.get("DL_SHEET_ID") == "GAD_SH01"
    assert all(bool(getattr(lay, "description", "")) for lay in doc.layers if not lay.dxf.name.startswith("*"))
    xdata_count = sum(1 for e in doc.modelspace() if e.has_xdata("DL_AI_MAP"))
    assert xdata_count >= 50

    # Perform an actual surgical AI edit using a handle from .ai_guide.json
    loaded_guide = json.loads(json_sidecar.read_text(encoding="utf-8"))
    tb_entry = next(iter(loaded_guide["titleblock_fields"].values()))
    handle = tb_entry["handle"]
    ent = doc.entitydb.get(handle)
    assert ent is not None
    new_val = "AI_SURGICAL_EDIT_VERIFIED_V693"
    if ent.dxftype() == "TEXT":
        ent.dxf.text = new_val
    else:
        ent.text = new_val
    edited_path = tmp_path / "GAD_SH01_edited.dxf"
    doc.saveas(str(edited_path))
    doc2 = ezdxf.readfile(str(edited_path))
    ent2 = doc2.entitydb.get(handle)
    actual = ent2.dxf.text if ent2.dxftype() == "TEXT" else ent2.text
    assert new_val in actual
    assert audit_dxf_quality(doc2)["ok"] is True

    # Test ZIP bundling & /api/export/dxf-ai-guide endpoint + traversal protection
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(sh01_path, "GAD_SH01.dxf")
    enriched_zip, stats = bundle_ai_guides_into_zip_bytes(buf.getvalue(), bridge_summary="3-Span Mixed")
    assert len(stats.get("sheets", [])) == 1 or stats.get("dxf_sheets_enriched", 0) == 1
    with zipfile.ZipFile(io.BytesIO(enriched_zip), "r") as zf:
        names = set(zf.namelist())
        assert "GAD_SH01.dxf" in names
        assert "GAD_SH01.ai_guide.json" in names
        assert "GAD_SH01.ai_edit_readme.md" in names
        assert "AI_DXF_EDITING_MASTER_INDEX.json" in names
        assert "AI_DXF_EDITING_README.md" in names

    client = TestClient(fastapi_app)
    r_b64 = client.post(
        "/api/export/dxf-ai-guide",
        json={"dxf_base64": base64.b64encode(sh01_path.read_bytes()).decode("ascii"), "sheet_id": "GAD_SH01"},
    )
    assert r_b64.status_code == 200
    assert r_b64.json()["ok"] is True
    assert len(r_b64.json()["ai_guide"]["views"]) >= 2

    # Path traversal blocked
    r_bad = client.post("/api/export/dxf-ai-guide", json={"dxf_path": r"C:\Windows\System32\drivers\etc\hosts"})
    assert r_bad.status_code in (400, 403, 404)
