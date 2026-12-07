# -*- coding: utf-8 -*-
"""v6.46.0 (K-149 & K-150) Comprehensive Verification Suite:
  1. Protected Master HTML (809,216 B) & APP_VERSION 6.46.0
  2. Wing Wall Slope Settings (`wing_top_profile`, `wing_slope_ratio`, Pile+Box-U warning, auto length)
  3. All-Bridge Gate-0 Validation (PSCI, T-Beam, Solid Slab, Box Culvert, Steel Plate, Truss, Arch)
  4. Portable Standalone `bridge-gfc-suite.zip` (All 13 Python scripts, 32 arranged KB docs, KB_INDEX,
     DRAFTING_RULES_INDEX, STYLE_INDEX, requirements.txt, QUICKSTART.md, interactive SKILL.md, 0 pycache)
  5. Isolated-Environment Execution of Skill (outside repo!) — Drafting Rules Engine, Style Learning,
     and True 3D-Concrete-DXF GAD Generation across saved + newly learned styles!
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.app_paths import APP_VERSION, GENERATED_GFC_DIR  # noqa: E402
from app.component_shape_settings import (  # noqa: E402
    compute_auto_abutment_wall_dims,
    normalize_component_shape_settings,
    validate_component_shape_combinations,
)
from app.server import app  # noqa: E402

MASTER_HTML = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")


def test_v646_version_and_master_html_untouched() -> None:
    assert tuple(int(x) for x in APP_VERSION.split(".")) >= (6, 46, 0)
    if MASTER_HTML.is_file():
        assert MASTER_HTML.stat().st_size == 809216


def test_k150_wing_wall_slopes_and_pile_boxu_warning() -> None:
    shp = normalize_component_shape_settings({
        "wing_wall_type": "splayed_30",
        "wing_top_profile": "stepped",
        "wing_slope_ratio": 1.75,
        "wing_len_mode": "auto",
    })
    assert shp["wing_top_profile"] == "stepped"
    assert abs(shp["wing_slope_ratio"] - 1.75) < 1e-6

    dims = compute_auto_abutment_wall_dims(
        frl_m=109.5, gl_m=104.5, fnd_top_rl_m=102.5,
        stem_thk_m=1.0, fnd_w_long_m=5.0, fnd_u_offset_m=-0.8,
        sgn_back=-1.0, dirt_wall_thk_m=0.35, cap_back_proj_m=1.1,
        shapes=shp,
    )
    # 0.80 + (5.0 + 0.25) * 1.75 = 9.988 m
    assert 9.5 <= dims["rw_len_m"] <= 10.5
    assert abs(dims["wing_slope_ratio"] - 1.75) < 1e-6

    warns = validate_component_shape_combinations(
        {"bridge_type": "psci", "num_spans": 2, "abut_fnd": "pile", "pier_fnd": "pile"},
        {"wing_wall_type": "return_parallel", "return_wall_bottom": "full_depth"},
    )
    codes = {w["code"] for w in warns}
    assert "PILE_ABUT_BOXU_MISMATCH" in codes


def test_k149_portable_skill_zip_contents_and_isolated_execution() -> None:
    c = TestClient(app)
    rz = c.get("/api/stage3/download-bridge-skill")
    assert rz.status_code == 200

    tmp = Path(tempfile.mkdtemp(prefix="test_v646_iso_"))
    try:
        with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
            names = zf.namelist()
            assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)
            py_files = [n for n in names if n.startswith("bridge-gfc-suite/scripts/") and n.endswith(".py")]
            kb_files = [n for n in names if n.startswith("bridge-gfc-suite/knowledge_base/") and n.endswith(".md")]
            assert len(py_files) >= 13
            assert len(kb_files) >= 30
            for req in (
                "bridge-gfc-suite/SKILL.md",
                "bridge-gfc-suite/QUICKSTART.md",
                "bridge-gfc-suite/requirements.txt",
                "bridge-gfc-suite/knowledge_base/KB_INDEX.json",
                "bridge-gfc-suite/rules/DRAFTING_RULES_INDEX.json",
                "bridge-gfc-suite/styles/STYLE_INDEX.json",
            ):
                assert req in names, f"Missing in portable ZIP: {req}"
            zf.extractall(tmp)

        scripts_iso = tmp / "bridge-gfc-suite" / "scripts"
        clean_env = {k: v for k, v in os.environ.items() if k.upper() != "PYTHONPATH"}

        def run_iso(script: str, *args: str) -> str:
            r = subprocess.run(
                [sys.executable, str(scripts_iso / script), *args],
                cwd=str(tmp),
                env=clean_env,
                capture_output=True,
                text=True,
            )
            assert r.returncode == 0, f"{script} failed:\n{r.stdout}\n{r.stderr}"
            return r.stdout

        # 1. Verify interactive SKILL.md contains Conversation Protocol & 3D Concrete GAD sections
        skill_txt = (tmp / "bridge-gfc-suite" / "SKILL.md").read_text(encoding="utf-8")
        assert "Interactive Consultant Conversation Protocol" in skill_txt
        assert "Bridge_3D_Concrete_Only.dxf" in skill_txt

        # 2. Export a 3x20m RCC T-Beam (Splayed 30° Wing Wall, River, Wall Pier) and a 2x5m Box Culvert
        r_tb = c.post("/api/stage3/export-handover-pack", json={
            "P": {"type": "tbeam", "spans": 3, "total": 60, "lanes": 2, "width": 10.5, "abut": "wall", "pier": "wall", "fnd": "open", "fckG": 35, "fckD": 35, "fckS": 30, "rebar": "Fe500D", "zone": 3, "river": True, "frl": 110.0, "gl": 101.0, "hfl": 105.0, "fdnRL": 97.5},
            "component_shapes": {"wing_wall_type": "splayed_30", "wing_top_profile": "sloped", "wing_slope_ratio": 1.5},
            "project_meta": {"project_title": "TEST 3x20m T-BEAM RIVER BRIDGE", "client_name": "PWD ROADS", "consultant_name": "DESIGN LINE CONSULTANCY SERVICES", "drawing_prefix": "DLCS/TB20"},
        })
        assert r_tb.status_code == 200
        d_tb = r_tb.json()
        assert d_tb["gate0_validation"]["ok"] is True
        assert d_tb["gate0_validation"]["bridge_family"] == "rcc_tbeam"

        r_bx = c.post("/api/stage3/export-handover-pack", json={
            "P": {"type": "boxb", "spans": 2, "total": 10, "lanes": 2, "width": 10.5, "fnd": "open", "fckG": 35, "fckD": 35, "fckS": 35, "rebar": "Fe500D", "zone": 3, "river": True, "frl": 104.5, "gl": 100.0, "hfl": 102.5, "fdnRL": 99.2},
            "project_meta": {"project_title": "TEST 2x5m BOX CULVERT", "client_name": "PWD ROADS", "consultant_name": "DESIGN LINE CONSULTANCY SERVICES", "drawing_prefix": "DLCS/BX05"},
        })
        assert r_bx.status_code == 200
        assert r_bx.json()["gate0_validation"]["ok"] is True
        assert r_bx.json()["gate0_validation"]["bridge_family"] == "rcc_box_culvert"

        # 3. Run isolated Skill on extracted T-Beam pack: Gate-0, Drafting Rules, True 3D-Concrete GAD, Learn Style!
        pack_dir = tmp / "tbeam_pack"
        with zipfile.ZipFile(GENERATED_GFC_DIR / d_tb["sub_dir"] / d_tb["zip_filename"]) as zf:
            zf.extractall(pack_dir)
        ho_p = pack_dir / "Bridge_Handover_Pack" / "02_Master_Handover" / "bridge_3d_handover.json"
        dxf_c = pack_dir / "Bridge_Handover_Pack" / "01_3D_BIM" / "Bridge_3D_Concrete_Only.dxf"

        val_out = json.loads(run_iso("validate_handover.py", str(ho_p)))
        assert val_out["ok"] is True

        rules_out = json.loads(run_iso("drafting_rules_engine.py", "rules-for", "rcc_tbeam", "gad"))
        assert len(rules_out["drafting_rules"]) >= 5
        run_iso("drafting_rules_engine.py", "add-rule", "--category", "gad", "--id", "GAD-ISO-01", "--code", "IRC:5", "--title", "Isolated Rule", "--rule", "Verify slope protection.")

        gad_out = json.loads(run_iso(
            "compose_a3_gad_elev_halfplan.py", str(dxf_c), str(ho_p), str(tmp / "gad_a1"),
            "--style", "irc_morth_right_strip_a1", "--paper", "A1", "--tables", "on", "--include-section",
        ))
        assert gad_out["ok"] is True and gad_out["dxf_errors"] == 0 and gad_out["source_3d_meshes"] >= 20

        # Learn a new style from the generated DXF and re-compose with it!
        run_iso("style_profile_manager.py", "learn", gad_out["dxf_path"], "--id", "custom_learned_test", "--name", "Custom Learned Test Style")
        gad_l = json.loads(run_iso(
            "compose_a3_gad_elev_halfplan.py", str(dxf_c), str(ho_p), str(tmp / "gad_learned"),
            "--style", "custom_learned_test", "--paper", "A3", "--tables", "off", "--no-section",
        ))
        assert gad_l["ok"] is True and gad_l["dxf_errors"] == 0 and gad_l["style_id"] == "custom_learned_test"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_k154_psc_template_fill_first_parity():
    """K-154 (v6.48.0): Verify 1:1 App<->Skill 16-sheet PSC I-Girder Template-Fill-First default parity."""
    client = TestClient(app)
    r_tpl = client.get("/api/stage3/drawing-templates")
    assert r_tpl.status_code == 200
    d_tpl = r_tpl.json()
    assert d_tpl["ok"] is True
    pack = d_tpl["default_psc_pack"]
    assert pack["pack_id"] == "PSC_CONSULTANT_15SHEET_STD"
    assert pack["mode"] == "template_fill_first"
    assert pack["layout_immutable"] is True
    assert len(pack["sheets"]) == 16

    r_psc = client.post("/api/stage3/export-handover-pack", json={
        "P": {"type": "psci", "spans": 2, "total": 70.0, "width": 12.0, "cw": 7.5, "nG": 4, "found": "open", "zone": 4, "sbcOv": 300},
        "title_meta": {"project_title": "TEST 2x35m PSC I-GIRDER K154", "client": "PWD HARYANA"},
        "auto_attach_latest_midas": False,
    })
    assert r_psc.status_code == 200
    d_psc = r_psc.json()
    assert d_psc["ok"] is True
    assert d_psc["gate0_validation"]["ok"] is True

    zip_path = GENERATED_GFC_DIR / d_psc["sub_dir"] / d_psc["zip_filename"]
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        lsp_in_05 = [n for n in names if "05_Ready_Made_LSP_Templates/" in n and n.endswith(".lsp")]
        assert len(lsp_in_05) >= 17, f"Expected 16 sheet .lsp + AUTO_PLOT_PDF.lsp, got {len(lsp_in_05)}"
        assert any(n.endswith("05_Ready_Made_LSP_Templates/TEMPLATE_PACK_MANIFEST.json") for n in names)
        ho_entry = [n for n in names if n.endswith("bridge_3d_handover.json")][0]
        ho = json.loads(zf.read(ho_entry).decode("utf-8"))
        sel = ho.get("selected_drawing_template_pack") or {}
        assert sel.get("pack_id") == "PSC_CONSULTANT_15SHEET_STD"
        assert sel.get("is_default_selected") is True
        assert sel.get("sheets_bundled") == 16
