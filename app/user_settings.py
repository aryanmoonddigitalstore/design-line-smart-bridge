"""Persistent Per-PC User Settings Manager (v6.0 — K-66).

Allows any user on any installed PC to configure:
  - Anthropic Claude / DeepSeek / Gemini AI API keys, model & base URL
  - MIDAS Civil NX optional manual Endpoint & MAPI-Key override (or Auto Registry)
  - Firm / Consultant Titleblock defaults (Consultant Name, Client Name, Drawing Prefix)

NEVER prints or returns raw API keys / MAPI keys in API responses!
"""

from __future__ import annotations

import json
import threading
from typing import Any

from app.app_paths import SETTINGS_PATH, ensure_runtime_dirs

_LOCK = threading.RLock()

_DEFAULT_SETTINGS: dict[str, Any] = {
    "deepseek_api_key": "",
    "deepseek_model": "deepseek-chat",
    "deepseek_base_url": "https://api.deepseek.com",
    "gemini_api_key": "",
    "anthropic_api_key": "",
    "claude_model": "claude-opus-5-5",
    "llm_primary": "claude",  # "claude" (when an Anthropic key is set) | "deepseek"
    "midas_mode": "auto",  # "auto" (Windows Registry) | "manual"
    "midas_base_url": "",
    "midas_mapi_key": "",
    "consultant_name": "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
    "client_name": "",
    "drawing_prefix": "",
}

_OLD_DEFAULT_CONSULTANT = "AAKLAN INFRA CONSULTANCY"


def _mask_secret(val: str) -> str:
    s = str(val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}...{s[-4:]}"


def load_raw_settings() -> dict[str, Any]:
    """Load complete settings dictionary for internal server-side consumers ONLY."""
    with _LOCK:
        out = dict(_DEFAULT_SETTINGS)
        if SETTINGS_PATH.is_file():
            try:
                data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for k in _DEFAULT_SETTINGS:
                        if k in data and data[k] is not None:
                            out[k] = str(data[k]).strip()
                    # Settings saved before the firm rename still hold the old default name.
                    if out["consultant_name"].upper() == _OLD_DEFAULT_CONSULTANT:
                        out["consultant_name"] = _DEFAULT_SETTINGS["consultant_name"]
                    if isinstance(data.get("cad_2d_settings"), dict):
                        out["cad_2d_settings"] = dict(data["cad_2d_settings"])
                    if isinstance(data.get("component_shape_settings"), dict):
                        out["component_shape_settings"] = dict(data["component_shape_settings"])
                    if isinstance(data.get("saved_section_cuts"), list):
                        out["saved_section_cuts"] = list(data["saved_section_cuts"])
            except Exception:
                pass
        return out


def _normalize_section_cut_item(raw: dict[str, Any]) -> dict[str, Any]:
    import time as _time
    import uuid as _uuid

    cid = str(raw.get("id") or f"cut_{_uuid.uuid4().hex[:8]}").strip()[:36]
    name = " ".join(str(raw.get("name") or "A-A").strip().split())[:32] or "A-A"
    p1 = raw.get("p1_mm") if isinstance(raw.get("p1_mm"), (list, tuple)) and len(raw.get("p1_mm")) >= 2 else [0.0, -2500.0]
    p2 = raw.get("p2_mm") if isinstance(raw.get("p2_mm"), (list, tuple)) and len(raw.get("p2_mm")) >= 2 else [0.0, 2500.0]
    comps = [str(c).strip() for c in (raw.get("components") or []) if str(c).strip()][:13]
    u_ax = int(raw.get("u_axis") if raw.get("u_axis") is not None else 1)
    v_ax = int(raw.get("v_axis") if raw.get("v_axis") is not None else 0)
    w_ax = int(raw.get("w_axis") if raw.get("w_axis") is not None else ([ax for ax in (0, 1, 2) if ax not in (u_ax, v_ax)] or [2])[0])
    return {
        "id": cid,
        "name": name,
        "parent_view": str(raw.get("parent_view") or "plan").strip().lower(),
        "scope_key": str(raw.get("scope_key") or "default").strip()[:80],
        "components": comps,
        "u_axis": u_ax if u_ax in (0, 1, 2) else 1,
        "v_axis": v_ax if v_ax in (0, 1, 2) else 0,
        "w_axis": w_ax if w_ax in (0, 1, 2) else 2,
        "p1_mm": [round(float(p1[0]), 1), round(float(p1[1]), 1)],
        "p2_mm": [round(float(p2[0]), 1), round(float(p2[1]), 1)],
        "look_dir": 1 if float(raw.get("look_dir", 1)) >= 0 else -1,
        "with_rebar": bool(raw.get("with_rebar", True)),
        "created_at": str(raw.get("created_at") or _time.strftime("%Y-%m-%d %H:%M:%S")),
    }


def load_section_cuts(scope_key: str | None = None) -> list[dict[str, Any]]:
    """Load persisted named mouse-drawn cutting planes (K-95)."""
    raw = load_raw_settings()
    items = raw.get("saved_section_cuts") if isinstance(raw.get("saved_section_cuts"), list) else []
    norm = [_normalize_section_cut_item(it) for it in items if isinstance(it, dict)]
    if scope_key:
        sk = str(scope_key).strip()
        return [it for it in norm if it["scope_key"] == sk]
    return norm


def save_section_cut(cut_raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Create or update a named cutting plane safely into `DATA_ROOT/settings.json`."""
    if not isinstance(cut_raw, dict):
        raise ValueError("Section cut payload must be a JSON object.")
    item = _normalize_section_cut_item(cut_raw)
    with _LOCK:
        cur = load_raw_settings()
        existing = [
            _normalize_section_cut_item(it)
            for it in (cur.get("saved_section_cuts") if isinstance(cur.get("saved_section_cuts"), list) else [])
            if isinstance(it, dict)
        ]
        replaced = False
        for idx, ex in enumerate(existing):
            if ex["id"] == item["id"] or (ex["scope_key"] == item["scope_key"] and ex["name"].upper() == item["name"].upper()):
                item["id"] = ex["id"]
                existing[idx] = item
                replaced = True
                break
        if not replaced:
            existing.append(item)
        existing = existing[-60:]
        cur["saved_section_cuts"] = existing
        ensure_runtime_dirs()
        tmp = SETTINGS_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(SETTINGS_PATH)
        return [it for it in existing if it["scope_key"] == item["scope_key"]]


def delete_section_cut(cut_id: str, scope_key: str | None = None) -> list[dict[str, Any]]:
    """Remove a stored named cutting plane by ID (or clear scope if `cut_id == 'ALL'`)."""
    cid = str(cut_id or "").strip()
    with _LOCK:
        cur = load_raw_settings()
        existing = [
            _normalize_section_cut_item(it)
            for it in (cur.get("saved_section_cuts") if isinstance(cur.get("saved_section_cuts"), list) else [])
            if isinstance(it, dict)
        ]
        if cid.upper() == "ALL" and scope_key:
            sk = str(scope_key).strip()
            existing = [it for it in existing if it["scope_key"] != sk]
        else:
            existing = [it for it in existing if it["id"] != cid]
        cur["saved_section_cuts"] = existing
        ensure_runtime_dirs()
        tmp = SETTINGS_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(SETTINGS_PATH)
        if scope_key:
            sk = str(scope_key).strip()
            return [it for it in existing if it["scope_key"] == sk]
        return existing


def load_cad_2d_settings() -> dict[str, Any]:
    """Load persisted normalized 2D CAD Drawing Settings (v6.24.0 / K-94)."""
    from app.cad_2d_settings import normalize_cad_2d_settings

    raw = load_raw_settings()
    return normalize_cad_2d_settings(raw.get("cad_2d_settings") if isinstance(raw.get("cad_2d_settings"), dict) else None)


def save_cad_2d_settings(patch: dict[str, Any], replace_all: bool = False) -> dict[str, Any]:
    """Persist normalized 2D CAD Drawing Settings safely into `DATA_ROOT/settings.json`."""
    from app.cad_2d_settings import DEFAULT_CAD_2D_SETTINGS, normalize_cad_2d_settings

    if not isinstance(patch, dict):
        raise ValueError("cad_2d_settings payload must be a JSON object.")

    with _LOCK:
        cur = load_raw_settings()
        base = dict(DEFAULT_CAD_2D_SETTINGS) if replace_all else load_cad_2d_settings()
        if not replace_all and str(patch.get("preset") or "").strip().lower() in ("irc_pwd_clean", "ultra_fine_cad", "presentation_bold", "monochrome_print"):
            # Preset selection overrides base fields cleanly, plus any explicit fields in the same patch
            merged = dict(patch)
        else:
            merged = dict(base)
            merged.update(patch)
        normalized = normalize_cad_2d_settings(merged)
        cur["cad_2d_settings"] = normalized
        ensure_runtime_dirs()
        tmp = SETTINGS_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(SETTINGS_PATH)
        return normalized


def load_component_shape_settings() -> dict[str, Any]:
    """Load persisted normalized 3D Component Shape Settings (v6.43.0 / K-145)."""
    from app.component_shape_settings import normalize_component_shape_settings

    raw = load_raw_settings()
    return normalize_component_shape_settings(
        raw.get("component_shape_settings") if isinstance(raw.get("component_shape_settings"), dict) else None
    )


def save_component_shape_settings(patch: dict[str, Any], replace_all: bool = False) -> dict[str, Any]:
    """Persist normalized 3D Component Shape Settings safely into `DATA_ROOT/settings.json`."""
    from app.component_shape_settings import (
        COMPONENT_SHAPE_PRESETS,
        DEFAULT_COMPONENT_SHAPES,
        normalize_component_shape_settings,
    )

    if not isinstance(patch, dict):
        raise ValueError("component_shape_settings payload must be a JSON object.")

    with _LOCK:
        cur = load_raw_settings()
        base = dict(DEFAULT_COMPONENT_SHAPES) if replace_all else load_component_shape_settings()
        req_preset = str(patch.get("preset") or "").strip().lower()
        if not replace_all and req_preset in COMPONENT_SHAPE_PRESETS and len(patch) <= 2:
            merged = dict(COMPONENT_SHAPE_PRESETS[req_preset]["overrides"])
        else:
            merged = dict(base)
            merged.update(patch)
            if "preset" not in patch or req_preset not in COMPONENT_SHAPE_PRESETS:
                merged.pop("preset", None)
        normalized = normalize_component_shape_settings(merged)
        cur["component_shape_settings"] = normalized
        ensure_runtime_dirs()
        tmp = SETTINGS_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(SETTINGS_PATH)
        return normalized


def get_public_settings() -> dict[str, Any]:
    """Return safe settings snapshot for the browser UI (secrets masked, never raw)."""
    raw = load_raw_settings()
    return {
        "deepseek_configured": bool(raw["deepseek_api_key"]),
        "deepseek_key_masked": _mask_secret(raw["deepseek_api_key"]),
        "deepseek_model": raw["deepseek_model"] or "deepseek-chat",
        "deepseek_base_url": raw["deepseek_base_url"] or "https://api.deepseek.com",
        "gemini_configured": bool(raw["gemini_api_key"]),
        "gemini_key_masked": _mask_secret(raw["gemini_api_key"]),
        "anthropic_configured": bool(raw["anthropic_api_key"]),
        "anthropic_key_masked": _mask_secret(raw["anthropic_api_key"]),
        "claude_model": raw["claude_model"] or "claude-opus-5-5",
        "llm_primary": "deepseek" if raw["llm_primary"] == "deepseek" else "claude",
        "midas_mode": "manual" if raw["midas_mode"] == "manual" else "auto",
        "midas_base_url": raw["midas_base_url"],
        "midas_key_configured": bool(raw["midas_mapi_key"]),
        "midas_key_masked": _mask_secret(raw["midas_mapi_key"]),
        "consultant_name": raw["consultant_name"] or "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
        "client_name": raw["client_name"],
        "drawing_prefix": raw["drawing_prefix"],
    }


def update_settings(patch: dict[str, Any]) -> dict[str, Any]:
    """Update user settings safely and persist atomically to `DATA_ROOT/settings.json`."""
    if not isinstance(patch, dict):
        raise ValueError("Settings payload must be a JSON object.")

    with _LOCK:
        cur = load_raw_settings()

        # Secret fields: empty string keeps existing unless explicit clear_* flag is True
        if patch.get("clear_deepseek_key"):
            cur["deepseek_api_key"] = ""
        elif isinstance(patch.get("deepseek_api_key"), str) and patch["deepseek_api_key"].strip():
            cur["deepseek_api_key"] = patch["deepseek_api_key"].strip()

        if patch.get("clear_gemini_key"):
            cur["gemini_api_key"] = ""
        elif isinstance(patch.get("gemini_api_key"), str) and patch["gemini_api_key"].strip():
            cur["gemini_api_key"] = patch["gemini_api_key"].strip()

        if patch.get("clear_anthropic_key"):
            cur["anthropic_api_key"] = ""
        elif isinstance(patch.get("anthropic_api_key"), str) and patch["anthropic_api_key"].strip():
            cur["anthropic_api_key"] = patch["anthropic_api_key"].strip()

        if "claude_model" in patch and isinstance(patch["claude_model"], str):
            cur["claude_model"] = patch["claude_model"].strip() or "claude-opus-5-5"

        if "llm_primary" in patch:
            cur["llm_primary"] = "deepseek" if str(patch["llm_primary"]).strip().lower() == "deepseek" else "claude"

        if patch.get("clear_midas_key"):
            cur["midas_mapi_key"] = ""
        elif isinstance(patch.get("midas_mapi_key"), str) and patch["midas_mapi_key"].strip():
            cur["midas_mapi_key"] = patch["midas_mapi_key"].strip()

        # Non-secret config fields
        if "deepseek_model" in patch and isinstance(patch["deepseek_model"], str):
            val = patch["deepseek_model"].strip()
            cur["deepseek_model"] = val or "deepseek-chat"

        if "deepseek_base_url" in patch and isinstance(patch["deepseek_base_url"], str):
            val = patch["deepseek_base_url"].strip().rstrip("/")
            cur["deepseek_base_url"] = val or "https://api.deepseek.com"

        if "midas_mode" in patch:
            cur["midas_mode"] = "manual" if str(patch["midas_mode"]).strip().lower() == "manual" else "auto"

        if "midas_base_url" in patch and isinstance(patch["midas_base_url"], str):
            cur["midas_base_url"] = patch["midas_base_url"].strip().rstrip("/")

        if "consultant_name" in patch and isinstance(patch["consultant_name"], str):
            cur["consultant_name"] = patch["consultant_name"].strip()[:120] or "DESIGN LINE CONSULTANCY SERVICES PVT LTD"

        if "client_name" in patch and isinstance(patch["client_name"], str):
            cur["client_name"] = patch["client_name"].strip()[:120]

        if "drawing_prefix" in patch and isinstance(patch["drawing_prefix"], str):
            cur["drawing_prefix"] = patch["drawing_prefix"].strip()[:40]

        ensure_runtime_dirs()
        tmp = SETTINGS_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(SETTINGS_PATH)

    return get_public_settings()
