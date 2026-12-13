"""Non-destructive HTML wrapper for Design Line Smart Bridge.html (Guideline G-05, Portable v6.9)."""

from __future__ import annotations

from pathlib import Path

from app.app_paths import LEGACY_BASE_HTML_PATH, resolve_base_html_path

# Kept exported for test & backward-compatibility checks (original Downloads master stays untouched).
BASE_HTML_PATH = LEGACY_BASE_HTML_PATH if LEGACY_BASE_HTML_PATH.is_file() else resolve_base_html_path()

CSS_HOOK = (
    '<style id="dl-boot-cloak">'
    'html.dl-booting{background:#f4f7f6}'
    'html.dl-booting::before{content:"Design Line Smart Bridge — Loading Workspace…";position:fixed;inset:0;display:flex;align-items:center;justify-content:center;font:700 15px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#0f2b46;letter-spacing:.2px;z-index:2147483647}'
    'html.dl-booting body{opacity:0!important;visibility:hidden!important}'
    'html.dl-boot-ready body{opacity:1!important;visibility:visible!important;transition:opacity .12s ease-out}'
    '</style>\n'
    '<script>(function(){document.documentElement.classList.add("dl-booting");'
    'setTimeout(function(){document.documentElement.classList.remove("dl-booting");'
    'document.documentElement.classList.add("dl-boot-ready");},12000);})();</script>\n'
    '<link rel="icon" href="/favicon.ico?v=6.91.0">\n'
    '<link rel="stylesheet" href="/static/midas_plugin.css?v=6.91.0">\n</head>'
)
JS_HOOK = (
    '<script src="/static/cloud_auth.js?v=6.91.0"></script>\n'
    '<script src="/static/vendor/three.min.js?v=r128"></script>\n'
    '<script src="/static/ai_voice.js?v=6.91.0"></script>\n'
    '<script src="/static/cad_2d_settings.js?v=6.91.0"></script>\n'
    '<script src="/static/component_shape_settings.js?v=6.91.0"></script>\n'
    '<script src="/static/rebar_spray_engine.js?v=6.91.0"></script>\n'
    '<script src="/static/rebar_2d_gfc_engine.js?v=6.91.0"></script>\n'
    '<script src="/static/rebar_mouse_designer.js?v=6.91.0"></script>\n'
    '<script src="/static/rebar_builtin_catalog.js?v=6.91.0"></script>\n'
    '<script src="/static/rebar_templates.js?v=6.91.0"></script>\n'
    '<script src="/static/template_bundle_manager.js?v=6.91.0"></script>\n'
    '<script src="/static/dual_check_panel.js?v=6.91.0"></script>\n'
    '<script src="/static/rebar_studio_panel.js?v=6.91.0"></script>\n'
    '<script src="/static/stage1_upgrade.js?v=6.91.0"></script>\n'
    '<script src="/static/diagrams_pro.js?v=6.91.0"></script>\n'
    '<script src="/static/foundation_studio_panel.js?v=6.91.0"></script>\n'
    '<script src="/static/bridge_3d_viewer.js?v=6.91.0"></script>\n'
    '<script src="/static/custom_sheet_studio.js?v=6.91.0"></script>\n'
    '<script src="/static/report_ai_studio.js?v=6.91.0"></script>\n'
    '<script src="/static/fob_3d_viewer.js?v=6.91.0"></script>\n'
    '<script src="/static/fob_studio.js?v=6.91.0"></script>\n'
    '<script src="/static/bridge_launcher.js?v=6.91.0"></script>\n'
    '<script src="/static/midas_plugin.js?v=6.91.0"></script>\n'
    '<script src="/static/project_workspace.js?v=6.91.0"></script>\n'
    '<script src="/static/kb_panel.js?v=6.91.0"></script>\n'
    '<script src="/static/ai_copilot.js?v=6.91.0"></script>\n'
    '</body>'
)

_DEAD_BALINI_PSC_MARKER = "<script>\n/* PSC detailed module: engine */"


def build_wrapped_html(base_path: Path | None = None) -> str:
    """Read bundled/master base HTML read-only, strip dead 438 KB Balini Checkpost PSC module, and inject Stage 2-3 hooks."""
    target = Path(base_path) if base_path is not None else resolve_base_html_path()
    if not target.exists():
        raise FileNotFoundError(f"Base HTML not found: {target}")
    raw = target.read_text(encoding="utf-8", errors="replace")

    # Strip the entire unused 438 KB Balini Checkpost Katra / PSC detailed module (L3388..L6477) from served HTML!
    # Original Downloads master file on disk stays 100% untouched (G-05).
    norm_raw = raw.replace("\r\n", "\n")
    psc_idx = norm_raw.find(_DEAD_BALINI_PSC_MARKER)
    if psc_idx > 0:
        _, sep_b, after_b = norm_raw.rpartition("</body>")
        if sep_b:
            norm_raw = norm_raw[:psc_idx] + "\n</body>" + after_b

    head_idx = norm_raw.find("</head>")
    if head_idx < 0:
        raise ValueError("Base HTML is missing </head>")
    out = norm_raw[:head_idx] + CSS_HOOK + norm_raw[head_idx + len("</head>"):]

    before, sep, after = out.rpartition("</body>")
    if not sep:
        raise ValueError("Base HTML is missing final </body>")
    return before + JS_HOOK + after
