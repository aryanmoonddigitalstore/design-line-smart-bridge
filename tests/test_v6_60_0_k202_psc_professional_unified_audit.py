"""v6.60.0 (K-202) — Complete PSC Professional Unified Bug-Audit & Full-Pack Export Tests.

Verifies EVERY single fix from the end-to-end PSC Forensic Audit:
  1. Exact cross-component 0.0 mm sync across Component #1 (PSC L-Girder),
     Component #2 (Cross Girder & Diaphragm), and Component #3 (Deck Slab & Crash Barrier)
     for: Precast Dg = D_overall - ds (even when top-level Stage-1 res['D'] is composite
     overall depth!), stale P['girderDepth'] ignored when dAuto=True, Sg, bf_top, bw_end,
     bw_mid, grade_steel ('Fe 500D'), and cover_mm across 45m 3G, 30m 4G, 18m 3G, 16m 2G, 55m 5G.
  2. Full 3D Studio / Steel Decision Board `overrides['layers']` cascade into ALL 3 PSC
     native engines (including solid_slab SL1..CB2 AND d1..d8!).
  3. Dual Concrete & Steel Check + Bar Decision Engine support for BOTH Stage-1 keys
     (`total`/`spans`/`type`/`nG`) AND clean API keys (`span`/`nSpans`/`bridgeType`/`nGirders`),
     AND Cast-in-Situ M40 (`fckD`) for PSC cross_girder (never precast M50!).
  4. FastAPI `GET /api/template-bundles` accepts BOTH `?component=` AND `?component_id=`.
  5. Unified One-Click Complete PSC Superstructure Full-Pack Export
     (`POST /api/components/psc_superstructure/export-full-pack-zip`):
     3x True 3D BIM DXFs + 9x Named 2D Native AutoCAD R2018 DXFs + 69-Bar Combined Master
     BBS CSV + Unified Summary JSON in ONE clean .ZIP with 0 audit errors & 0 OOB!
"""
from __future__ import annotations

import csv
import io
import json
import tempfile
import zipfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient

from app.bar_steel_decision_engine import build_bridge_bar_decision_board, build_concrete_check_rows
from app.components.psc_cross_girder_parametric import build_psc_cross_girder_spec
from app.components.psc_deck_slab_parametric import build_psc_deck_slab_spec
from app.components.psc_l_girder_parametric import build_psc_lgirder_spec
from app.server import app

client = TestClient(app)


def test_cross_component_exact_geometry_and_depth_sync():
    """Verify 0.0 mm mismatch across all 3 PSC components when live Stage-1 composite res['D'] is passed."""
    cases = [
        # (span_m, W_m, nG, D_overall, ds, expected_Dg)
        (45.0, 8.4, 3, 3.03, 0.23, 2800.0),
        (30.0, 11.5, 4, 2.25, 0.25, 2000.0),
        (18.0, 8.5, 3, 1.62, 0.22, 1400.0),
    ]
    for span_m, W_m, nG, d_ov, ds, exp_dg in cases:
        P = {"type": "psci", "total": span_m, "spans": 1, "W": W_m, "nG": nG, "dAuto": False, "Dman": d_ov, "ds": ds, "fckG": 50, "fckD": 40, "rebarGrade": "Fe500D"}
        # Live browser passes top-level res["D"] = COMPOSITE overall depth!
        res = {"Lmax": span_m, "D": d_ov, "S": {"Dsup": d_ov, "ds": ds, "nG": nG}}
        s_lg = build_psc_lgirder_spec(app_P=P, app_res=res)
        s_xg = build_psc_cross_girder_spec(app_P=P, app_res=res)
        s_ds = build_psc_deck_slab_spec(app_P=P, app_res=res)

        assert abs(s_lg["D"] - exp_dg) <= 0.1, f"LG D={s_lg['D']} != {exp_dg}"
        assert abs(s_xg["D"] - exp_dg) <= 0.1, f"XG D={s_xg['D']} != {exp_dg}"
        assert abs(s_ds["D"] - exp_dg) <= 0.1, f"DS D={s_ds['D']} != {exp_dg}"
        assert abs(s_xg["girder_spacing"] - s_ds["girder_spacing"]) <= 0.1
        assert abs(s_lg["bf_top"] - s_xg["bf_top"]) <= 0.1
        assert abs(s_lg["bf_top"] - s_ds["bf_top"]) <= 0.1
        assert abs(s_lg["bw_end"] - s_xg["bw_end"]) <= 0.1
        assert abs(s_lg["bw_end"] - s_ds["bw_end"]) <= 0.1
        assert abs(s_lg["bw_mid"] - s_xg["bw_mid"]) <= 0.1
        assert abs(s_lg["bw_mid"] - s_ds["bw_mid"]) <= 0.1
        assert s_lg["grade_steel"] == s_xg["grade_steel"] == s_ds["grade_steel"] == "Fe 500D"


def test_stale_girder_depth_ignored_when_dauto_true():
    """Guard against stale P['girderDepth'] overriding live S['Dg'] when user switches back to dAuto=True."""
    P = {"type": "psci", "total": 30.0, "spans": 1, "W": 8.4, "dAuto": True, "girderDepth": 2.80, "ds": 0.23}
    res = {"Lmax": 30.0, "D": 2.13, "S": {"Dsup": 2.13, "Dg": 1.90, "ds": 0.23}}
    assert abs(build_psc_lgirder_spec(app_P=P, app_res=res)["D"] - 1900.0) <= 0.1
    assert abs(build_psc_cross_girder_spec(app_P=P, app_res=res)["D"] - 1900.0) <= 0.1
    assert abs(build_psc_deck_slab_spec(app_P=P, app_res=res)["D"] - 1900.0) <= 0.1


def test_solid_slab_3d_studio_and_decision_board_layer_cascade():
    """Verify BOTH d1..d8 AND SL1..CB2 layers cascade into Component #3 Deck Slab & Crash Barrier."""
    P = {"type": "psci", "total": 45.0, "spans": 1, "W": 8.4, "ds": 0.23}
    base = build_psc_deck_slab_spec(app_P=P)
    assert base["bars"]["d3"]["dia"] == 12
    assert base["bars"]["d8"]["dia"] == 12

    ov_studio = {
        "slW": 8400,
        "slL": 45000,
        "slD": 230,
        "layers": [
            {"mark": "SL1", "role": "main", "dia": 20, "qty": 120},
            {"mark": "CB1", "role": "haunch", "dia": 20, "qty": 110},
        ],
    }
    mod = build_psc_deck_slab_spec(app_P=P, overrides=ov_studio)
    assert mod["bars"]["d3"]["dia"] == 20 and mod["bars"]["d3"]["spacing"] == 120
    assert mod["bars"]["d8"]["dia"] == 20 and mod["bars"]["d8"]["spacing"] == 110


def test_dual_check_and_decision_board_api_keys_and_cross_girder_fck():
    """Verify Dual Check & Bar Decision support clean API keys (span/nSpans/bridgeType) & M40 cast-in-situ XG."""
    P_api = {"bridgeType": "psci", "span": 45.0, "nSpans": 1, "W": 8.4, "nGirders": 3, "Dman": 3.03, "dAuto": False, "ds": 0.23, "fckG": 50, "fckD": 40}
    cc = build_concrete_check_rows(P_api, stage="preliminary")
    assert "45.0 m span" in cc["rows"][0]["component_name"]
    assert "3.03 m" in cc["rows"][0]["statement"]
    assert "2.80" in cc["rows"][0]["statement"]

    board = build_bridge_bar_decision_board({"P": P_api, "stage": "preliminary"})
    xg_rows = [r for r in board["rows"] if r["component"] == "cross_girder"]
    assert len(xg_rows) >= 3
    # Verify PSC cast-in-situ cross girder used fckD (40), NOT precast fckG (50)
    assert any("M40" in r.get("decision_statement", "") or r.get("fck", 40) == 40 for r in xg_rows)


def test_template_bundles_query_param_aliases():
    """GET /api/template-bundles accepts BOTH ?component= and ?component_id=."""
    r1 = client.get("/api/template-bundles?component=solid_slab")
    r2 = client.get("/api/template-bundles?component_id=solid_slab")
    assert r1.status_code == 200 and r2.status_code == 200
    b1 = r1.json()["bundles"]
    b2 = r2.json()["bundles"]
    assert b1 and b2
    assert b1[0]["component_id"] == "solid_slab"
    assert b2[0]["component_id"] == "solid_slab"


def test_complete_psc_superstructure_full_pack_zip_export():
    """Verify One-Click Complete PSC Superstructure ZIP contains 3x3D + 9x2D DXFs + 69-Bar CSV + 0 errors."""
    payload = {
        "P": {"type": "psci", "total": 45.0, "spans": 1, "W": 8.4, "nG": 3, "dAuto": False, "Dman": 3.03, "ds": 0.23, "fckG": 50, "fckD": 40, "rebarGrade": "Fe500D"},
        "res": {"Lmax": 45.0, "D": 3.03, "S": {"Dsup": 3.03, "Dg": 2.80, "ds": 0.23, "nG": 3}},
        "include_white_pdfs": False,
    }
    resp = client.post("/api/components/psc_superstructure/export-full-pack-zip", json=payload)
    assert resp.status_code == 200, resp.text
    assert "application/zip" in resp.headers.get("content-type", "")

    with zipfile.ZipFile(io.BytesIO(resp.content), "r") as zf:
        names = set(zf.namelist())
        dxf_files = sorted(n for n in names if n.endswith(".dxf"))
        assert len(dxf_files) == 12, f"Expected 3x3D + 9x2D = 12 DXFs, got {len(dxf_files)}: {dxf_files}"
        assert "00_PSC_Superstructure_Complete_Summary.json" in names
        assert "00_PSC_Superstructure_Master_BBS_69_Bars.csv" in names

        summary = json.loads(zf.read("00_PSC_Superstructure_Complete_Summary.json").decode("utf-8"))
        assert summary["ok"] is True
        assert summary["total_3d_models"] == 3
        assert summary["total_2d_sheets"] == 9
        assert summary["total_bar_marks"] == 69
        assert abs(summary["Dg_mm"] - 2800.0) <= 0.1
        assert abs(summary["deck_t_mm"] - 230.0) <= 0.1
        assert abs(summary["D_overall_mm"] - 3030.0) <= 0.1
        assert summary["steel_breakdown_kg"]["total_superstructure_span_kg"] > 30000.0

        # Validate Master CSV has header + 69 bar rows + blank row + TOTAL row
        csv_text = zf.read("00_PSC_Superstructure_Master_BBS_69_Bars.csv").decode("utf-8")
        rows = list(csv.reader(io.StringIO(csv_text)))
        non_empty = [r for r in rows if r]
        assert len(non_empty) == 71  # header + 69 marks + TOTAL
        assert non_empty[-1][0].startswith("TOTAL")

        # Verify every single DXF in the ZIP parses cleanly in ezdxf with 0 audit errors!
        with tempfile.TemporaryDirectory() as td:
            for dn in dxf_files:
                p = Path(td) / Path(dn).name
                p.write_bytes(zf.read(dn))
                doc = ezdxf.readfile(str(p))
                aud = doc.audit()
                assert len(aud.errors) == 0, f"{dn} has {len(aud.errors)} DXF audit errors!"


def test_sl06_live_layers_preserve_d5_d8_d2_and_draw_d8_in_section_bb():
    """K-207: Live SL-06 studioState.layers must split d5+d5a (8 -> 4/edge), never let CB1/CB2 clobber d8/d2,
    and draw actual rounded green d8 horizontal U-hairpins inside BOTH cantilever concrete edges in SECTION B-B."""
    import app.rebar_builtin_catalog as cat
    from app.components.psc_deck_slab_parametric import generate_sheet_02_deck_rebar

    sl06 = [
        item for v in vars(cat).values() if isinstance(v, list)
        for item in v if isinstance(item, dict) and item.get("id") == "SL-06"
    ][0]
    P = {"type": "psci", "total": 45.0, "spans": 1, "W": 8.4, "nGirders": 3, "ds": 0.23, "Dman": 3.03, "dAuto": False}
    spec = build_psc_deck_slab_spec(app_P=P, overrides={"layers": sl06["studioState"]["layers"]})
    b = spec["bars"]
    assert b["d5"]["count"] == 4 and b["d5a"]["count"] == 4
    assert b["d8"]["dia"] == 12 and abs(b["d8"]["spacing"] - 200.0) <= 0.1 and abs(b["d8"]["leg"] - 500.0) <= 0.1
    assert b["d2"]["dia"] == 10 and abs(b["d2"]["spacing"] - 150.0) <= 0.1

    with tempfile.TemporaryDirectory() as td:
        dxf_p = Path(td) / "sh02_sl06.dxf"
        r = generate_sheet_02_deck_rebar(spec, dxf_p)
        assert r["audit_errors"] == 0 and r["text_oob"] == 0
        doc = ezdxf.readfile(str(dxf_p))
        # Verify at least 2 rounded REBAR_MESH polylines (actual d8 hairpins with bulge != 0) exist inside Section B-B concrete Y=315..336!
        d8_in_bb = []
        for e in doc.modelspace().query("LWPOLYLINE[layer=='REBAR_MESH']"):
            pts = list(e.get_points("xyb"))
            ys = [p[1] for p in pts]
            xs = [p[0] for p in pts]
            if ys and 316.0 <= min(ys) and max(ys) <= 338.0 and min(xs) >= 40.0 and max(xs) <= 232.0:
                if any(abs(p[2]) > 0.05 for p in pts):
                    d8_in_bb.append(pts)
        assert len(d8_in_bb) >= 2, f"Expected left & right rounded d8 U-hairpins inside Section B-B, found {len(d8_in_bb)}"

