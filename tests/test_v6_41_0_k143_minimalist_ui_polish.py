from pathlib import Path

from app.app_paths import APP_VERSION

REPO_ROOT = Path(__file__).resolve().parents[1]
MASTER_HTML = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")


def test_v641_app_version_and_master_html_protected():
    parts = tuple(int(x) for x in APP_VERSION.split("."))
    assert parts >= (6, 41, 0), f"Expected APP_VERSION >= 6.41.0, got {APP_VERSION}"
    if MASTER_HTML.exists():
        assert MASTER_HTML.stat().st_size == 809216, "Protected master HTML must remain exactly 809,216 bytes"


def test_v641_unwanted_ui_and_verbose_bloat_removed():
    css = (REPO_ROOT / "frontend" / "midas_plugin.css").read_text(encoding="utf-8")
    js_midas = (REPO_ROOT / "frontend" / "midas_plugin.js").read_text(encoding="utf-8")
    js_rebar = (REPO_ROOT / "frontend" / "rebar_studio_panel.js").read_text(encoding="utf-8")
    js_ai = (REPO_ROOT / "frontend" / "ai_copilot.js").read_text(encoding="utf-8")

    # 1. CSS hides all unwanted Stage-1 buttons, tabs, cost/carbon strip tiles, hints, and disclaimers
    for selector in [
        "#t-xlsx",
        "#t-csv",
        "#t-print",
        "#t-dl-sample",
        "#dl-btn-fob-studio",
        "#verdict",
        'button[data-tab="fix"]',
        'button[data-tab="summary"]',
        'button[data-tab="cost"]',
        'button[data-tab="rates"]',
        'button[data-tab="compare"]',
        "#strip > div:nth-child(1)",
        "#strip > div:nth-child(2)",
        "#strip > div:nth-child(5)",
        "p.foot",
        ".dl-chk-hint",
        "#tabbody > p.note",
    ]:
        assert selector in css, f"Missing minimalist CSS hide/style rule for {selector}"

    # 2. Obsolete Stage-3 pre-K140 GFC/BOQ/Report banner is completely removed from renderMidasPanel
    assert "Stage 4 Final Outputs: 21-Layer .LSP / GFC Drawings" not in js_midas
    assert 'id="m-jump-final-report"' not in js_midas

    # 3. Stage-2 Rebar Studio enforces active-bridge components only (no All 13 Shapes clutter) and 2-col layout
    assert 'id="rs-btn-all-shapes"' not in js_rebar
    assert "state.showAllShapes = false;" in js_rebar
    assert "@media (max-width: 680px)" in js_rebar

    # 4. AI Copilot stays concise with zero report-making bloat
    assert "create_document" not in js_ai
    assert "generate_detailed_bridge_estimate" not in js_ai
