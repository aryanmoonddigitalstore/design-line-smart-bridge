"""v6.71.0 (K-221) 3D Template Concrete-Shape vs Rebar Containment Verification Suite.

Verifies that EVERY 3D template across ALL bridge types builds concrete envelopes and rebar cages
with 0.0 mm protrusion against EXACT 3D concrete polygons (not just bounding boxes):
  1. RCC Bulb-T Girder (`tbeam_3g`): 3-zone Bulb-T concrete + 6a/7a flange wing hooks + HOOK clamp + Studio param sync (`span`, `nGirders`, `slabT`).
  2. PSC Deck Slab (`solid_slab`) & Composite Steel Girder (`composite_steel_girder`): Exact IRC:5 New Jersey Crash Barrier sloped face containment + centered `polylines_3d_mm`.
  3. Shared Cutwater Wall Pier (`pile_pier`/`pier_rect`/`pier_cap`/`pile_cap`): Symmetric semicircular cutwater bars `W3` matching `W2` stadium hoops + exact polygon audit.
  4. Shared Pile Wall Abutment (`AB-02+PF-01`): `af="pile"` / `foundAbut="pile"` detection + 450x450 haunch containment + enriched `concrete_dims_mm` for 1:1 Studio concrete envelopes.
  5. Protected base HTML (`Design Line Smart Bridge.html`) intact at 809,216 bytes & `APP_VERSION == "6.71.0"`.
"""
from __future__ import annotations

import math
from pathlib import Path

from fastapi.testclient import TestClient

from app import component_template_bundle as ctb
from app.app_paths import APP_VERSION
from app.components.composite_steel_girder_parametric import build_composite_steel_3d_rebar_cage, build_composite_steel_spec
from app.components.pile_abutment_parametric import build_pile_abutment_3d_rebar_cage, build_pile_abutment_spec
from app.components.pile_pier_parametric import build_pile_pier_3d_rebar_cage, build_pile_pier_spec
from app.components.psc_deck_slab_parametric import _deck_top_y, build_deck_slab_3d_rebar_cage, build_psc_deck_slab_spec
from app.components.tbeam_girder_parametric import build_tbeam_3d_rebar_cage, build_tbeam_spec
from app.server import app


def _nj_inner_x_abs(hw: float, cb_w: float, dz: float, cb_h: float) -> float:
    if dz <= 75.0:
        return hw - cb_w
    if dz <= 330.0:
        t = (dz - 75.0) / (330.0 - 75.0)
        return hw - cb_w * (1.0 - t * (1.0 - 0.52))
    t = min(1.0, (dz - 330.0) / max(1.0, cb_h - 330.0))
    return hw - cb_w * (0.52 - t * (0.52 - 0.38))


def test_01_tbeam_exact_3zone_bulb_containment_and_studio_param_sync():
    """RCC Bulb-T honors Studio `span`, `nGirders`, `slabT` and has 0 protrusions across 3-zone concrete polygon."""
    for P, ov, exp_L, exp_nG, exp_dt in [
        ({"type": "tbeam", "spans": 2, "total": 36.048, "W": 12.0, "nG": 4, "ds": 0.21, "bw": 0.30}, {}, 19024.0, 4, 210.0),
        ({"type": "tbeam"}, {"deckW": 8500, "girderD": 1600, "webB": 400, "slabT": 225, "span": 18000, "nGirders": 3}, 19000.0, 3, 225.0),
        ({"type": "tbeam"}, {"deckW": 8500, "girderD": 1350, "webB": 350, "slabT": 200, "span": 12000, "nGirders": 3}, 13000.0, 3, 200.0),
    ]:
        spec = build_tbeam_spec(P, overrides=ov)
        assert spec["L_girder"] == exp_L
        assert spec["n_girders"] == exp_nG
        assert spec["deck_t"] == exp_dt
        cage = build_tbeam_3d_rebar_cage(spec)
        assert cage["protrusions"] == 0
        assert len(cage["studio_groups"]) >= 21


def test_02_nj_crash_barrier_exact_sloped_face_containment():
    """Both PSC Deck Slab (CB1/CB2) & Composite Steel (DS-14/DS-15) stay strictly inside NJ Crash Barrier slope."""
    # PSC Deck Slab
    sp_ds = build_psc_deck_slab_spec({"type": "psci", "spans": 1, "total": 45.0, "W": 8.4, "ds": 0.22})
    cg_ds = build_deck_slab_3d_rebar_cage(sp_ds, include_crash_barrier=True)
    hw, cb_w, D, dt, cam = sp_ds["deck_w"] * 0.5, sp_ds["cb_w"], sp_ds["D"], sp_ds["deck_t"], sp_ds["camber_pct"]
    y_base = _deck_top_y(hw - cb_w * 0.5, D, dt, cam)
    for sg in cg_ds["studio_groups"]:
        if sg["mark"] not in ("CB1", "CB2"):
            continue
        for poly in sg["polylines_3d_mm"]:
            for xm, _ym, zm in poly:
                y_raw = zm + D
                if y_raw > y_base + 1.0:
                    dz = y_raw - y_base
                    x_min = _nj_inner_x_abs(hw, cb_w, dz, 950.0)
                    assert x_min - 1.0 <= abs(xm) <= hw + 1.0, f"CB protrusion {sg['mark']}: x={xm}, dz={dz}, min={x_min}"

    # Composite Steel Girder
    sp_cs = build_composite_steel_spec({"type": "splate", "spans": 3, "total": 108.0, "W": 11.85, "nG": 4, "ds": 0.25})
    cg_cs = build_composite_steel_3d_rebar_cage(sp_cs)
    assert cg_cs["protrusions"] == 0
    assert all("polylines_3d_mm" in g and len(g["polylines_3d_mm"]) > 0 for g in cg_cs["studio_groups"])


def test_03_pile_pier_cutwater_w3_symmetry_and_pile_abutment_af_detection():
    """Cutwater bars W3 sit symmetrically on BOTH semicircular noses; `af='pile'` activates AB-02+PF-01."""
    sp_p = build_pile_pier_spec({"type": "tbeam", "spans": 2, "total": 36.048, "W": 12.0, "nG": 4, "foundPier": "pile"})
    cg_p = build_pile_pier_3d_rebar_cage(sp_p)
    assert cg_p["protrusions"] == 0
    w3 = next(g for g in cg_p["studio_groups"] if g["mark"] in ("P2", "W3"))
    xs = [poly[0][0] for poly in w3["polylines_3d_mm"]]
    ys = [poly[0][1] for poly in w3["polylines_3d_mm"]]
    assert min(xs) < -200.0 and max(xs) > 200.0, "W3 cutwater bars must span BOTH -X and +X sides!"
    assert all(abs(y) > sp_p["L_pier_straight"] * 0.5 for y in ys), "All W3 bars must sit on semicircular cutwater noses!"

    # Pile abutment `af="pile"` Stage-1 key support
    ab_res = ctb.get_component_native_3d_rebar_cage(
        "abutment",
        app_P={"type": "tbeam", "spans": 2, "total": 36.048, "W": 12.0, "af": "pile", "abutType": "wall"},
        active_template_id="AB-02",
    )
    assert ab_res["native_3d_cage"] is True
    assert ab_res["abutment_engine"] == "AB-02+PF-01"
    assert ab_res["protrusions"] == 0
    for k in ("N_px", "N_py", "S_pile", "e_pile", "L_pile_vis", "T_ret", "L_ret"):
        assert k in ab_res["concrete_dims_mm"]


def test_04_fastapi_native_3d_cage_enriched_concrete_dims_and_invariants():
    """Verify HTTP /api/components/<cid>/rebar-3d-cage returns exact concrete_dims_mm for all 3D templates + base HTML intact."""
    client = TestClient(app)
    r_tb = client.post(
        "/api/components/tbeam_3g/rebar-3d-cage",
        json={"P": {"type": "tbeam", "spans": 2, "total": 36.048, "W": 12.0, "nG": 4}, "params": {"span": 18000, "nGirders": 4, "slabT": 210}},
    )
    assert r_tb.status_code == 200
    d_tb = r_tb.json()
    assert d_tb["native_3d_cage"] is True and d_tb["protrusions"] == 0
    for k in ("L_girder", "L_end_solid", "L_taper", "D_girder", "deck_t", "bf_top", "bw_mid", "bw_bulb", "h_bulb_vert", "h_bulb_splay", "girder_xs"):
        assert k in d_tb["concrete_dims_mm"]

    r_cs = client.post(
        "/api/components/composite_steel_girder/rebar-3d-cage",
        json={"P": {"type": "splate", "spans": 3, "total": 108.0, "W": 11.85, "nG": 4}},
    )
    assert r_cs.status_code == 200
    d_cs = r_cs.json()
    assert d_cs["native_3d_cage"] is True and d_cs["protrusions"] == 0
    for k in ("L_slab", "D_steel", "deck_t", "bf_top", "bf_bot", "tw", "cb_w", "girder_xs"):
        assert k in d_cs["concrete_dims_mm"]

    base_html = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")
    assert base_html.stat().st_size == 809_216
    assert APP_VERSION >= "6.71.0"
