"""Comprehensive K-213 (v6.64.0) Verification Suite:
  1. End-to-End Preliminary & Post-MIDAS Steel Decision -> ALL 4 PSC Native 2D Engines 1:1 Round-Trip Sync
     (L-Girder d1/j1/a1/m1/PB1, Cross-Girder End c1/c3/c4 + Int Sheet-3 i1..i5, Deck Slab SL-06 d1..d8,
      Abutment AB-01 c1/c2/c3/c4/s3/Ts2/Ls3 + Open Footing OF-01 f1..f7).
  2. Strict Specific Component Shape <-> 3D <-> 2D Coupling Guard (Coming Soon for non-matched shapes;
     never force-fit wrong concrete drawings onto Solid Slab, Pile Abutment, Spill-Through, or Splayed Wing).
  3. 15-Sheet Master ZIP per-component Cover Isolation + Exact Cross-Girder Master BBS Multiplier (2 End + 3 Int).
  4. `export-sheet-pdf` corrected default sheet_id resolution + `CUST-BARDEC` template deduplication.
  5. Cloud Multi-User Per-User Store Isolation (`user_A` Apply / MIDAS Ast upload NEVER leaks into `user_B`).
  6. Frontend Dual-Check dead globals eliminated (`DL_REBAR.loadServerTemplates`, `DL_3D.refresh`, `calc/renderBody`)
     + Protected Base HTML (`809,216 B`) integrity guard.
"""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import pytest

from app import bar_steel_decision_engine as eng
from app import cloud_user_context as cuc
from app import component_template_bundle as ctb
from app import midas_ast_source as mas
from app import rebar_template_store as rts
from app.components.psc_abutment_parametric import build_psc_abutment_spec
from app.components.psc_cross_girder_parametric import build_psc_cross_girder_spec
from app.components.psc_deck_slab_parametric import build_psc_deck_slab_spec
from app.components.psc_l_girder_parametric import build_psc_lgirder_spec

REPO_ROOT = Path(__file__).resolve().parent.parent
PSC_45M_OPEN_P = {
    "type": "psci",
    "spans": 1,
    "total": 45.0,
    "W": 12.0,
    "nG": 4,
    "Dman": 2.8,
    "ds": 0.22,
    "bw": 0.30,
    "fckG": 50,
    "fckD": 40,
    "fckS": 35,
    "fy": 500,
    "foundAbut": "open",
    "abutType": "wall",
    "abT": 1.5,
    "afT": 1.2,
}


@pytest.fixture
def isolated_user_scope(tmp_path, monkeypatch):
    """Run each test in its own isolated temp user scope so disk store is never dirtied."""
    monkeypatch.setattr(cuc, "KB_DATA_DIR", tmp_path)
    tok = cuc.set_cloud_user_scope("test_k213_main")
    try:
        yield tmp_path
    finally:
        cuc.reset_cloud_user_scope(tok)


def test_k213_decision_board_selects_sl06_and_cg03_for_psc_bridge(isolated_user_scope):
    board = eng.build_bridge_bar_decision_board({"P": PSC_45M_OPEN_P, "stage": "preliminary"})
    assert board["ok"] is True

    by_slot = {(c["component"], c["bridge_component"]): c for c in board["components"]}
    assert by_slot[("psci_girder", "rcc_girder")]["template_id"] == "PI-01"
    # K-213: PSC Deck Slab MUST use SL-06 (NOT Solid Slab SL-01!)
    assert by_slot[("solid_slab", "deck_slab")]["template_id"] == "SL-06"
    # K-213: BOTH End Cross Girder (CG-01) AND Intermediate Cross Girder (CG-03) are evaluated!
    assert by_slot[("cross_girder", "cross_girder")]["template_id"] == "CG-01"
    assert by_slot[("cross_girder", "cross_girder_int")]["template_id"] == "CG-03"
    assert by_slot[("open_footing", "foundation")]["template_id"] == "OF-01"
    assert by_slot[("abutment", "abutment")]["template_id"] == "AB-01"

    # SL-06 must expose d1, d2, d3, d4, d5, d6, d7, d8 directly on the decision board!
    ds_marks = {r["mark"] for r in board["rows"] if r["component"] == "solid_slab"}
    for expected_mk in ("d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8"):
        assert expected_mk in ds_marks, f"Missing SL-06 mark {expected_mk} in board: {ds_marks}"

    # Concrete checks must now expose bw (girder web width) and abT (abutment shaft thickness)!
    conc_keys = {
        f["key"]
        for r in board["concrete_checks"]["rows"]
        for f in r.get("editable_fields", [])
    }
    assert {"Dman", "bw", "fckG", "ds", "afDf", "afT", "abT"}.issubset(conc_keys)


def test_k213_full_roundtrip_bar_apply_syncs_all_4_psc_2d_engines(isolated_user_scope):
    """Apply edits via Dual Check API across ALL 5 rebar slots (PI-01, CG-01, CG-03, SL-06, AB-01, OF-01)
    and prove EVERY single bar propagates 1:1 into the real 2D AutoCAD drawing specs!
    """
    board = eng.build_bridge_bar_decision_board({"P": PSC_45M_OPEN_P, "stage": "preliminary"})
    rows = board["rows"]

    def _find(comp: str, bk: str, mark: str) -> dict:
        for r in rows:
            if r["component"] == comp and r["bridge_component"] == bk and r["mark"] == mark:
                return r
        raise AssertionError(f"Row not found: {comp}/{bk}/{mark}")

    decisions = [
        # 1. L-Girder: d1 & j1 zoned pitches (previously broken!) + m1 & PB1
        {**_find("psci_girder", "rcc_girder", "d1"), "proposed_action": {"new_dia": 16, "new_spacing": 125}},
        {**_find("psci_girder", "rcc_girder", "j1"), "proposed_action": {"new_dia": 16, "new_spacing": 150}},
        {**_find("psci_girder", "rcc_girder", "m1"), "proposed_action": {"new_dia": 10, "new_spacing": 100}},
        {**_find("psci_girder", "rcc_girder", "PB1"), "proposed_action": {"new_dia": 25, "new_spacing": 75}},
        # 2. End Cross Girder (CG-01): c3 count=10 (2x5), c4 count=12 (-> 125 c/c), c1 dia=25 count=6
        {**_find("cross_girder", "cross_girder", "c3"), "proposed_action": {"new_dia": 25, "new_count": 10}},
        {**_find("cross_girder", "cross_girder", "c4"), "proposed_action": {"new_dia": 16, "new_count": 12}},
        {**_find("cross_girder", "cross_girder", "c1"), "proposed_action": {"new_dia": 28, "new_count": 6}},
        # 3. Intermediate Cross Girder (CG-03 Sheet 3): i1, i2, i3, i4, i5 (previously 0% synced!)
        {**_find("cross_girder", "cross_girder_int", "i1"), "proposed_action": {"new_dia": 28, "new_count": 8}},
        {**_find("cross_girder", "cross_girder_int", "i2"), "proposed_action": {"new_dia": 28, "new_count": 8}},
        {**_find("cross_girder", "cross_girder_int", "i4"), "proposed_action": {"new_dia": 16, "new_spacing": 100}},
        # 4. Deck Slab (SL-06): d1, d6, d8 (d6 & d8 newly exposed!)
        {**_find("solid_slab", "deck_slab", "d1"), "proposed_action": {"new_dia": 16, "new_spacing": 125}},
        {**_find("solid_slab", "deck_slab", "d6"), "proposed_action": {"new_dia": 20, "new_count": 10}},
        {**_find("solid_slab", "deck_slab", "d8"), "proposed_action": {"new_dia": 16, "new_spacing": 150}},
        # 5. Open Footing (OF-01 -> Abutment Sheet 2, previously 0% synced!)
        {**_find("open_footing", "foundation", "f2"), "proposed_action": {"new_dia": 25, "new_spacing": 150}},
        {**_find("open_footing", "foundation", "f4"), "proposed_action": {"new_dia": 20, "new_spacing": 125}},
        # 6. Abutment (AB-01): c1 count=30 (15+15, no ==26 trap!), c3 count=10 (5+5), s3 sp=125, Ts1 cage sp=125
        {**_find("abutment", "abutment", "c1"), "proposed_action": {"new_dia": 20, "new_count": 30}},
        {**_find("abutment", "abutment", "c3"), "proposed_action": {"new_dia": 20, "new_count": 10}},
        {**_find("abutment", "abutment", "s3"), "proposed_action": {"new_dia": 25, "new_spacing": 125}},
        {**_find("abutment", "abutment", "Ts1"), "proposed_action": {"new_dia": 12, "new_spacing": 125}},
    ]

    res1 = eng.apply_bar_decisions({"decisions": decisions})
    assert res1["ok"] is True
    assert res1["applied_count"] == len(decisions)

    # Deduplication check: applying a second time must NOT spawn duplicate CUST-BARDEC templates!
    res2 = eng.apply_bar_decisions({"decisions": decisions[:2]})
    snap = rts.get_store_snapshot()
    cust_ids = [t["id"] for t in snap["custom_templates"]]
    assert len(cust_ids) == len(set(cust_ids))
    assert sum(1 for cid in cust_ids if "PSCI_GIRDER" in cid) == 1

    # --- VERIFY ENGINE #1: PSC L-GIRDER ---
    ov_lg = ctb._merge_psc_live_overrides()
    sp_lg = build_psc_lgirder_spec(PSC_45M_OPEN_P, {}, ov_lg)
    assert sp_lg["bars"]["d1"]["dia"] == 16 and sp_lg["bars"]["d1"]["spacing"] == 125.0
    assert sp_lg["bars"]["j1"]["dia"] == 16 and sp_lg["bars"]["j1"]["spacing"] == 150.0
    assert sp_lg["mesh_m1"]["dia"] == 10 and sp_lg["mesh_m1"]["pitch"] == 100.0
    assert sp_lg["spiral_spec"]["dia"] == 25 and sp_lg["spiral_spec"]["pitch"] == 75.0

    # --- VERIFY ENGINE #2: CROSS GIRDER (BOTH SHEET 2 END-XG & SHEET 3 INT-XG!) ---
    ov_xg = ctb._merge_cross_girder_live_overrides()
    sp_xg = build_psc_cross_girder_spec(PSC_45M_OPEN_P, {}, ov_xg)
    assert sp_xg["end_bars"]["c3"]["dia"] == 25 and sp_xg["end_bars"]["c3"]["count_per_layer"] == 5
    assert sp_xg["end_bars"]["c3a"]["dia"] == 25 and sp_xg["end_bars"]["c3a"]["count_per_layer"] == 5
    assert sp_xg["end_bars"]["c4"]["dia"] == 16 and sp_xg["end_bars"]["c4"]["spacing"] < 200.0
    assert sp_xg["end_bars"]["c4a"]["dia"] == 16 and sp_xg["end_bars"]["c4a"]["spacing"] == sp_xg["end_bars"]["c4"]["spacing"]
    assert sp_xg["end_bars"]["c1"]["dia"] == 28 and sp_xg["end_bars"]["c1"]["count"] == 6
    assert sp_xg["end_bars"]["c1a"]["count"] == 6
    assert sp_xg["int_bars"]["i1"]["dia"] == 28 and sp_xg["int_bars"]["i1"]["count"] == 4
    assert sp_xg["int_bars"]["i1a"]["dia"] == 28 and sp_xg["int_bars"]["i1a"]["count"] == 4
    assert sp_xg["int_bars"]["i2"]["dia"] == 28 and sp_xg["int_bars"]["i2"]["count"] == 4
    assert sp_xg["int_bars"]["i4"]["dia"] == 16 and sp_xg["int_bars"]["i4"]["spacing"] == 100.0
    assert sp_xg["int_bars"]["i4a"]["dia"] == 16

    # --- VERIFY ENGINE #3: DECK SLAB (SL-06) ---
    ov_ds = ctb._merge_deck_slab_live_overrides()
    sp_ds = build_psc_deck_slab_spec(PSC_45M_OPEN_P, {}, ov_ds)
    assert sp_ds["bars"]["d1"]["dia"] == 16 and sp_ds["bars"]["d1"]["spacing"] == 125.0
    assert sp_ds["bars"]["d6"]["dia"] == 20 and sp_ds["bars"]["d6"]["count"] == 10
    assert sp_ds["bars"]["d6a"]["dia"] == 20
    assert sp_ds["bars"]["d8"]["dia"] == 16 and sp_ds["bars"]["d8"]["spacing"] == 150.0

    # --- VERIFY ENGINE #4: ABUTMENT (AB-01 + OF-01 MERGED!) ---
    ov_ab = ctb._merge_abutment_live_overrides()
    sp_ab = build_psc_abutment_spec(PSC_45M_OPEN_P, {}, ov_ab)
    ab_b = sp_ab["bars"]
    assert ab_b["f2"]["dia"] == 25 and ab_b["f2"]["spacing"] == 150
    assert ab_b["f2a"]["dia"] == 25 and ab_b["f2a"]["spacing"] == 150
    assert ab_b["f4"]["dia"] == 20 and ab_b["f4"]["spacing"] == 125
    assert ab_b["f4a"]["dia"] == 20 and ab_b["f4a"]["spacing"] == 125
    assert ab_b["c1"]["dia"] == 20 and ab_b["c1"]["qty_per_abutment"] == 15
    assert ab_b["c2"]["dia"] == 20 and ab_b["c2"]["qty_per_abutment"] == 15
    assert ab_b["c3"]["dia"] == 20 and ab_b["c3"]["qty_per_abutment"] == 5
    assert ab_b["c4"]["dia"] == 20 and ab_b["c4"]["qty_per_abutment"] == 5
    assert ab_b["s3"]["dia"] == 25 and ab_b["s3"]["spacing"] == 125
    # Ts1 main bar stays 20Ø while stopper stirrups Ts2/Ts3/Ls3/Ls4 all sync to 12Ø@125!
    assert ab_b["Ts1"]["dia"] == 20
    for stk in ("Ts2", "Ts3", "Ls3", "Ls4"):
        assert ab_b[stk]["dia"] == 12 and ab_b[stk]["spacing"] == 125


def test_k213_shape_bound_2d_compatibility_guard(isolated_user_scope):
    """K-213: 2D Drawings MUST bind strictly to Specific Component Shape; incompatible shapes return Coming Soon!"""
    # 1. Matched shapes -> supported=True
    assert ctb.check_component_shape_2d_compatibility("psci_girder", PSC_45M_OPEN_P, "PI-01")["supported"] is True
    assert ctb.check_component_shape_2d_compatibility("solid_slab", PSC_45M_OPEN_P, "SL-06")["supported"] is True
    assert ctb.check_component_shape_2d_compatibility(
        "abutment", PSC_45M_OPEN_P, "AB-01", {"wing_wall_type": "return_parallel", "footing_profile": "sloped"}
    )["supported"] is True

    # 2. Newly added native engines (pile abutment, splayed wing, spill-through, tbeam_3g, pile_cap, pier_circ) -> supported=True;
    #    truly mismatched shapes (SL-01 on solid slab bridge) & pending box components -> coming_soon=True!
    slab_bridge = {**PSC_45M_OPEN_P, "type": "slab"}
    c_slab = ctb.check_component_shape_2d_compatibility("solid_slab", slab_bridge, "SL-01")
    assert c_slab["supported"] is False and c_slab["coming_soon"] is True

    pile_abut = {**PSC_45M_OPEN_P, "foundAbut": "pile"}
    c_pile = ctb.check_component_shape_2d_compatibility("abutment", pile_abut, "AB-01")
    assert c_pile["supported"] is True

    c_splayed = ctb.check_component_shape_2d_compatibility(
        "abutment", PSC_45M_OPEN_P, "AB-01", {"wing_wall_type": "splayed_30", "footing_profile": "sloped"}
    )
    assert c_splayed["supported"] is True

    c_spill = ctb.check_component_shape_2d_compatibility("abutment", {**PSC_45M_OPEN_P, "abutType": "spill"}, "AB-04")
    assert c_spill["supported"] is True

    # Non-native box components -> coming_soon=True
    for pending_c in ("psc_box_1cell", "box_2cell"):
        chk = ctb.check_component_shape_2d_compatibility(pending_c, PSC_45M_OPEN_P)
        assert chk["supported"] is False and chk["coming_soon"] is True

    # Live render on mismatched Solid Slab bridge returns Coming Soon notice card (not wrong PSC deck drawing!)
    res_cs = ctb.render_bundle_sheet_live_sync(
        "STD_BUNDLE_SOLID_SLAB",
        "02_Deck_Slab_Reinforcement_Details",
        P=slab_bridge,
        active_template_id="SL-01",
    )
    assert res_cs["ok"] is True
    assert res_cs["coming_soon"] is True
    assert res_cs["native_engine"] is False
    assert "Coming Soon" in res_cs["svg"]


def test_k213_15sheet_zip_cover_isolation_and_xg_bbs_multiplier(isolated_user_scope):
    """Passing a single scalar cover (e.g. 75mm from Abutment) MUST NOT overwrite L-Girder/Deck Slab cover,
    and Master BBS CSV must use exact 2 End-XG + 3 Int-XG multipliers for 45m span!
    """
    raw_zip, _fname, summary = ctb.export_complete_15sheet_psc_bridge_zip(
        app_P=PSC_45M_OPEN_P,
        app_res={},
        live_cover=75.0,  # Legacy scalar from Abutment tab must be ignored per-component!
        include_white_pdfs=False,
    )
    assert summary["ok"] is True
    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
        # Check L-Girder stayed 40mm (NOT overwritten to 75mm!)
        lg_reg = [n for n in zf.namelist() if "01_PSC_L_Girder" in n and n.endswith(".json")][0]
        import json
        lg_data = json.loads(zf.read(lg_reg).decode("utf-8"))
        assert float(lg_data["governing_variables_mm"]["cover_mm"]) == 40.0

        # Check Cross-Girder Master BBS multipliers: End-XG c1..c6 = 2 units, Int-XG i1..i5 = 3 units (45m span)
        bbs_name = [n for n in zf.namelist() if n.endswith("Master_BBS.csv")][0]
        rows = list(csv.DictReader(io.StringIO(zf.read(bbs_name).decode("utf-8"))))
        xg_end_units = {int(r["Units"]) for r in rows if r["Component"] == "02_Cross_Girder_Diaphragm" and r["Mark"].startswith("c")}
        xg_int_units = {int(r["Units"]) for r in rows if r["Component"] == "02_Cross_Girder_Diaphragm" and r["Mark"].startswith("i")}
        assert xg_end_units == {2}, f"End XG should have 2 units/span, got {xg_end_units}"
        assert xg_int_units == {3}, f"Int XG should have 3 units/span for 45m span, got {xg_int_units}"


def test_k213_cloud_multi_user_store_isolation(tmp_path, monkeypatch):
    """Subscriber A's bar decisions & MIDAS Ast uploads MUST NEVER leak into Subscriber B."""
    monkeypatch.setattr(cuc, "KB_DATA_DIR", tmp_path)

    tok_a = cuc.set_cloud_user_scope("subscriber_alpha")
    try:
        board_a = eng.build_bridge_bar_decision_board({"P": PSC_45M_OPEN_P, "stage": "preliminary"})
        d1_row = next(r for r in board_a["rows"] if r["component"] == "psci_girder" and r["mark"] == "d1")
        eng.apply_bar_decisions({"decisions": [{**d1_row, "proposed_action": {"new_dia": 16, "new_spacing": 100}}]})
        mas.save_midas_ast_store({"filename": "alpha_midas.csv", "components": {"psci_girder": {"ast_req_bot_peak": 5500.0}}})
        assert "rcc_girder" in rts.get_store_snapshot()["auto_optimized"]
        assert mas.load_midas_ast_store()["filename"] == "alpha_midas.csv"
    finally:
        cuc.reset_cloud_user_scope(tok_a)

    tok_b = cuc.set_cloud_user_scope("subscriber_beta")
    try:
        assert rts.get_store_snapshot()["auto_optimized"] == {}
        assert mas.load_midas_ast_store()["filename"] == ""
        assert ctb._resolve_saved_overlay_for_comp("psci_girder") == (None, None)
    finally:
        cuc.reset_cloud_user_scope(tok_b)


def test_k213_frontend_dead_globals_removed_and_base_html_intact():
    dc_js = (REPO_ROOT / "frontend" / "dual_check_panel.js").read_text(encoding="utf-8")
    assert "DL_REBAR_TPL" not in dc_js
    assert "DL_3D_BRIDGE" not in dc_js
    assert "window.go(" not in dc_js
    assert "window.DL_REBAR.loadServerTemplates" in dc_js
    assert "window.DL_3D.refresh" in dc_js

    mp_js = (REPO_ROOT / "frontend" / "midas_plugin.js").read_text(encoding="utf-8")
    assert "rebarTplCfg.byComponent" not in mp_js
    assert "getLiveStudioOverrideMap" in mp_js

    srv_py = (REPO_ROOT / "app" / "server.py").read_text(encoding="utf-8")
    assert "02_L_Girder_Reinforcement_Details" in srv_py
    assert "02_End_Cross_Girder_Reinforcement_Details" in srv_py
    assert "02_Rebar_Details_of_Longitudinal_Girder" not in srv_py

    base_html = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")
    if base_html.is_file():
        assert base_html.stat().st_size == 809216
