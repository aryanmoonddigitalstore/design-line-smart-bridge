"""Regression: Open Footing / Raft Mat (OF-01) segment check must count only bars inside the footing depth.

Before the fix, the cross-section slicer counted the pedestal ties (OF7, which sit ABOVE the footing top) as
footing top-mat steel, so Ast_prov Top jumped from ~1349 to ~1404 mm2/m at the mid stations only. The same
pattern counted crash-barrier bars above a deck as deck/girder top steel. Bars outside the member's concrete
depth are not part of that section's flexural or shear steel.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import segment_ast_checker as sac  # noqa: E402
from app.rebar_spray_engine import evaluate_spray_groups_3d  # noqa: E402


def _slices(comp: str, ov: dict | None):
    p, cov, groups, _tpl = sac._resolve_active_spray_groups_for_component(comp, "foundation" if comp in ("open_footing", "pile_cap") else None, ov)
    ev = evaluate_spray_groups_3d(comp, p, cov, groups, max_vis_per_instance=500)
    return [sac.slice_spray_groups_ast_at_station(comp, p, cov, groups, r, evaluated_cache=ev) for r in (0.0, 0.25, 0.5, 0.75, 1.0)]


def test_open_footing_pedestal_ties_not_counted_as_top_mat():
    for depth in (1000, 1500, 1800):
        sl = _slices("open_footing", {"ftX": 6500, "ftY": 8500, "ftD": depth})
        for s in sl:
            assert "OF7" not in s["marks_present"], f"pedestal tie OF7 counted in footing section at D={depth}: {s}"
        tops = {round(s["ast_prov_top_mm2"], 1) for s in sl}
        assert len(tops) == 1, f"top mat must be uniform across the footing (only OF3 crosses the cut), got {tops}"
        # Bottom mat unchanged by the fix (OF1 = 25 dia @ 125 -> 3927 mm2/m)
        assert all(abs(s["ast_prov_bot_mm2"] - 3927.0) < 1.0 for s in sl)


def test_open_footing_top_mat_check_still_reports_genuine_min_steel_deficit():
    """The FAIL itself is genuine: OF-01 top mat (16 dia @ ~150) is below the IRC:112 minimum it is checked against."""
    sl = _slices("open_footing", {"ftX": 6500, "ftY": 8500, "ftD": 1500})
    d_eff = 1500 - 75.0 - 18.0
    ast_req_t = sac.calc_irc112_flex_ast_mm2(156.6, 1000.0, d_eff, 35.0, 500.0, min_steel=True)
    assert ast_req_t / sl[2]["ast_prov_top_mm2"] > 1.0


def test_deck_sections_exclude_crash_barrier_bars():
    for comp in ("tbeam_3g", "solid_slab", "psc_box_1cell"):
        for s in _slices(comp, None):
            assert "CB2" not in s["marks_present"], f"crash-barrier bars counted in {comp} section: {s['marks_present']}"
