"""Regression tests for v6.87.0 (K-244):
1. Restored Stage-1 tabs (Fix it, Design summary, Cost, Rates, Compare A-D) & 4-tile Cost KPI strip.
2. Unified Abutment Founding Resolver (resolveAbutmentFoundingForSupport), afDf on Pile/Auto abutments,
   single-source-of-truth Abutment BOQ/Cost/Check sync, clean clearA override reset, and backend null pass-through.
"""
from pathlib import Path

from app.ai_copilot import _sanitize_stage1_patch
from app.app_paths import APP_VERSION

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_v687_version_and_base_html_protected():
    parts = tuple(int(x) for x in APP_VERSION.split("."))
    assert parts >= (6, 87, 0), f"Expected APP_VERSION >= 6.87.0, got {APP_VERSION}"
    base_html = REPO_ROOT / "assets" / "Design Line Smart Bridge.html"
    assert base_html.stat().st_size == 809216, "Protected base HTML must remain exactly 809,216 bytes"


def test_v687_stage1_cost_compare_tabs_restored_in_css():
    css = (REPO_ROOT / "frontend" / "midas_plugin.css").read_text(encoding="utf-8")
    # The 5 Stage-1 tabs and Cost/Per-m2 KPI tiles must NOT be force-hidden!
    for restored in [
        '#tabs button[data-tab="fix"]',
        '#tabs button[data-tab="summary"]',
        '#tabs button[data-tab="cost"]',
        '#tabs button[data-tab="rates"]',
        '#tabs button[data-tab="compare"]',
        "#strip > div:nth-child(1)",
        "#strip > div:nth-child(2)",
    ]:
        assert restored not in css, f"Restored Stage-1 UI element is still hidden in CSS: {restored}"
    assert "grid-template-columns: repeat(4, minmax(0, 1fr)) !important;" in css
    # Focus mode for Stage 2/3/4 must still hide #tabs cleanly
    assert "body.dl-focus-stage-tab #tabs" in css


def test_v687_ai_copilot_preserves_null_clears_and_abut_depth_mode():
    cleaned = _sanitize_stage1_patch({
        "afRlL": None,
        "afRlR": None,
        "afDf": 3.5,
        "abutDepthMode": "uniform",
        "pfRl": None,
    })
    assert cleaned["afRlL"] is None
    assert cleaned["afRlR"] is None
    assert cleaned["pfRl"] is None
    assert cleaned["afDf"] == 3.5
    assert cleaned["abutDepthMode"] == "uniform"

    # Auto mode normalization
    c_auto = _sanitize_stage1_patch({"abutDepthMode": "AUTO"})
    assert c_auto == {"abutDepthMode": "auto"}


def test_v687_stage1_abutment_resolver_and_boq_sync_present():
    s1 = (REPO_ROOT / "frontend" / "stage1_upgrade.js").read_text(encoding="utf-8")
    mp = (REPO_ROOT / "frontend" / "midas_plugin.js").read_text(encoding="utf-8")
    assert "function hasManualAbutDepth(P0)" in s1
    assert "function resolveAbutmentFoundingForSupport(P0, sl, isLeft, fA, dfAuto, riverAwareEff)" in s1
    assert "r._abutDepthBoqSynced = true;" in s1
    assert 'it.key === "excS" || it.key === "excR"' in s1
    assert "const effManShaftLen =" in s1
    assert "Pwork.afRlL = null;" in s1 and "Pwork.afRlR = null;" in s1
    assert "switchingAbutType" in mp
    assert "abutDepthMode" in mp
