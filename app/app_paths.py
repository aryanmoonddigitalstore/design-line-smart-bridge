"""Centralized Path Resolution for Both Development & Installed Windows PC Modes (v6.0 — K-66).

Guarantees:
  - Read-only bundled resources (`frontend/`, `assets/`, `knowledge_base/seed_corpus/`, `docs/`)
    always resolve from `BUNDLE_ROOT` (works in normal Python AND PyInstaller frozen `sys._MEIPASS`).
  - Writable runtime state (`runs/`, `generated_gfc_sheets/`, `knowledge_base/kb_index.sqlite`,
    `knowledge_base/rebar_templates_store.json`, `knowledge_base/super_instructions.json`,
    `knowledge_base/user_docs/`, `settings.json`, `logs/`) always resolves inside `DATA_ROOT`:
      * Development mode (running from source tree): `DATA_ROOT == BUNDLE_ROOT` (unless `DL_DATA_DIR` set).
      * Installed / Frozen PC mode (`sys.frozen` or `DL_INSTALLED=1`):
        `%LOCALAPPDATA%\\DesignLineSmartBridge` (writable on ANY Windows PC without Admin rights!).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_VERSION = "6.52.1"
APP_NAME = "Design Line Smart Bridge"
APP_FOLDER_NAME = "DesignLineSmartBridge"

LEGACY_BASE_HTML_PATH = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")


def is_frozen_runtime() -> bool:
    return bool(getattr(sys, "frozen", False)) or os.environ.get("DL_INSTALLED", "").strip() in ("1", "true", "yes")


def get_bundle_root() -> Path:
    """Return read-only application bundle directory."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_data_root() -> Path:
    """Return writable per-user data directory (safe even when app is under Program Files)."""
    env_dir = os.environ.get("DL_DATA_DIR", "").strip()
    if env_dir:
        p = Path(env_dir).expanduser().resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    if is_frozen_runtime():
        local_app = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app:
            p = Path(local_app) / APP_FOLDER_NAME
        else:
            p = Path.home() / f".{APP_FOLDER_NAME}"
        p.mkdir(parents=True, exist_ok=True)
        return p

    return get_bundle_root()


BUNDLE_ROOT: Path = get_bundle_root()
DATA_ROOT: Path = get_data_root()

# Read-only bundled resources
FRONTEND_DIR: Path = BUNDLE_ROOT / "frontend"
ASSETS_DIR: Path = BUNDLE_ROOT / "assets"
SEED_CORPUS_DIR: Path = BUNDLE_ROOT / "knowledge_base" / "seed_corpus"
DOCS_DIR: Path = BUNDLE_ROOT / "docs"

# Writable runtime directories & files
KB_DATA_DIR: Path = DATA_ROOT / "knowledge_base"
USER_DOCS_DIR: Path = KB_DATA_DIR / "user_docs"
KB_DB_PATH: Path = KB_DATA_DIR / "kb_index.sqlite"
SUPER_INSTR_PATH: Path = KB_DATA_DIR / "super_instructions.json"
REBAR_STORE_PATH: Path = KB_DATA_DIR / "rebar_templates_store.json"
CUSTOM_SHEETS_STORE_PATH: Path = KB_DATA_DIR / "custom_sheets_store.json"
RUNS_DIR: Path = DATA_ROOT / "runs"
GENERATED_GFC_DIR: Path = DATA_ROOT / "generated_gfc_sheets"
AI_UPLOADS_DIR: Path = DATA_ROOT / "ai_uploads"
AI_DOCS_DIR: Path = GENERATED_GFC_DIR / "ai_docs"
SETTINGS_PATH: Path = DATA_ROOT / "settings.json"
LOGS_DIR: Path = DATA_ROOT / "logs"


def ensure_runtime_dirs() -> None:
    """Ensure all writable runtime directories exist cleanly."""
    for d in (DATA_ROOT, KB_DATA_DIR, USER_DOCS_DIR, RUNS_DIR, GENERATED_GFC_DIR, AI_UPLOADS_DIR, AI_DOCS_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def resolve_base_html_path() -> Path:
    """Resolve read-only Stage-1 Base HTML safely on ANY PC without touching the Downloads master."""
    env_html = os.environ.get("DL_BASE_HTML", "").strip()
    if env_html:
        p = Path(env_html).expanduser()
        if p.is_file():
            return p

    bundled = ASSETS_DIR / "Design Line Smart Bridge.html"
    if bundled.is_file():
        return bundled

    if LEGACY_BASE_HTML_PATH.is_file():
        return LEGACY_BASE_HTML_PATH

    return bundled


def sanitize_display_path(raw_path: str | Path) -> str:
    """Strip developer/user home directory prefixes so internal paths never leak in APIs."""
    s = str(raw_path or "").strip()
    if not s:
        return ""
    try:
        p = Path(s).resolve()
        for root_lbl, root_dir in (("app://", BUNDLE_ROOT.resolve()), ("data://", DATA_ROOT.resolve())):
            if p == root_dir:
                return root_lbl
            if root_dir in p.parents:
                return root_lbl + p.relative_to(root_dir).as_posix()
    except Exception:
        pass
    # Fallback: never return absolute Windows user profile path
    return Path(s).name
