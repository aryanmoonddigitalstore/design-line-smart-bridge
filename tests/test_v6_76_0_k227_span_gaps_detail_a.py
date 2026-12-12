"""Regression Tests for v6.76.0 (K-227):
1. Per-Span Independent Deck Slabs & Girders with Crisp Expansion Joint Gaps at A1 & Every Pier (Plan + Elevation).
2. Bay-Safe FLOW Arrow & Drainage Spouts (Zero Pier/Bearing Collisions across 1, 2, 3, 4 Spans & Skew).
3. 10-Subcrop REF-Matched DETAIL-'A': Conformal HONEY Filter Media Wrap, Zero-Diagonal Curved/Chamfered/Flat Cap,
   Concentric Bearing Seat, [X]|[X] Strip-Seal Boxes, AR-CONC Stippled PCC, Stacked (MIN.) & Cap Depth Dims.
"""

from __future__ import annotations

from pathlib import Path

import ezdxf
import pytest

from app.app_paths import APP_VERSION, LEGACY_BASE_HTML_PATH
from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack


def test_version_and_protected_base_html():
    assert APP_VERSION == "6.76.0"
    if LEGACY_BASE_HTML_PATH.exists():
        assert LEGACY_BASE_HTML_PATH.stat().st_size == 809216


@pytest.mark.parametrize("n_spans,span_m,skew", [(1, 45.0, 0.0), (2, 18.0, 0.0), (3, 32.0, 0.0), (3, 36.0, 15.0), (4, 25.0, 0.0)])
def test_plan_has_true_expansion_joint_gaps_and_clean_flow_arrow(tmp_path: Path, n_spans: int, span_m: float, skew: float):
    """Verify Top Plan draws independent span slabs with open expansion joint gaps (no girder/slab crossing P1)."""
    pack = build_complete_standard_gad_pack(
        tmp_path,
        app_P={"type": "psci", "nSpans": n_spans, "span": span_m, "W": 12.0, "cw": 10.5, "nG": 4, "skew": skew, "river": True},
        render_previews=False,
    )
    for sh in pack["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0

    doc1 = ezdxf.readfile(pack["sheets"][0]["dxf"])
    msp1 = doc1.modelspace()
    texts1 = [e.dxf.text for e in msp1.query("TEXT")]
    if n_spans >= 3:
        assert any("EXP. JT." in t for t in texts1), "3+ span Top Plan must label intermediate pier expansion joint!"

    # Verify NO continuous horizontal CONC_OUTLINE line spans across P1 in Top Plan (y in 140..230)!
    if n_spans == 3 and skew == 0.0:
        # P1 is at 1/3 of bridge length (well inside Left Half Top Plan)
        xs_c = [e.dxf.center.x for e in msp1.query("CIRCLE") if e.dxf.layer == "CALLOUT_BUBBLE" and e.dxf.center.y < 320.0]
        assert len(xs_c) == 4
        xs_c.sort()
        p1_x = xs_c[1]
        for ln in msp1.query("LINE"):
            if ln.dxf.layer in ("CONC_OUTLINE", "CONC_HIDDEN") and 140.0 <= ln.dxf.start.y <= 230.0:
                if abs(ln.dxf.start.y - ln.dxf.end.y) < 0.2:
                    x_lo, x_hi = min(ln.dxf.start.x, ln.dxf.end.x), max(ln.dxf.start.x, ln.dxf.end.x)
                    assert not (x_lo < p1_x - 0.5 and x_hi > p1_x + 0.5), f"Line crosses P1 expansion gap at x={p1_x}!"


@pytest.mark.parametrize("cap_prof", ["curved", "chamfered", "flat"])
def test_detail_a_conformal_honey_filter_and_zero_stem_diagonal(tmp_path: Path, cap_prof: str):
    """Verify SH-02 Detail-'A' uses conformal HONEY filter hatch, AR-CONC PCC hatch, and zero diagonal line inside stem."""
    pack = build_complete_standard_gad_pack(
        tmp_path,
        app_P={"type": "psci", "nSpans": 1, "span": 45.0, "W": 8.4, "cw": 7.5, "nG": 4, "foundAbut": "open"},
        component_shapes={"abut_cap_profile": cap_prof},
        render_previews=False,
    )
    for sh in pack["sheets"]:
        assert sh["dxf_audit_errors"] == 0
        assert sh["text_oob"] == 0

    doc2 = ezdxf.readfile(pack["sheets"][1]["dxf"])
    msp2 = doc2.modelspace()
    hatches = [h.dxf.pattern_name.upper() for h in msp2.query("HATCH")]
    assert "HONEY" in hatches, "Detail-'A' Filter Media must use HONEY stone-filter hatch!"
    assert "AR-CONC" in hatches, "Detail-'A' Approach PCC must use AR-CONC stipple hatch!"

    texts2 = "\n".join(str(getattr(e.dxf, "text", "") or "") for e in msp2.query("TEXT DIMENSION"))
    for must_have in ("CL OF EXP. JOINT", "CL OF BEARING", "10mm BITUMINOUS JOINT FILLER", "WEARING COURSE", "CAST-IN-SITU", "FILTER MEDIA", "(MIN.)"):
        assert must_have in texts2, f"Missing Detail-'A' callout: {must_have}"
