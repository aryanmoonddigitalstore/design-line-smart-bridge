"""Per-user disk store scoping for Cloud Multi-User Mode (v6.64.0 — K-213).

Prevents Subscriber A's rebar decisions, custom templates, paired 2D bundles, or uploaded
MIDAS Design Ast tables from leaking into Subscriber B on https://bridge.aakalaninfra.com,
while keeping Local / Desktop single-user mode 100% backward-compatible on the default paths.
"""
from __future__ import annotations

import contextvars
import re
from pathlib import Path

from app.app_paths import KB_DATA_DIR

_CLOUD_USER_SCOPE: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "dl_cloud_user_scope", default=None
)
_SAFE_SCOPE_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def sanitize_user_scope(user_id: str | int | None) -> str | None:
    if user_id is None:
        return None
    raw = str(user_id).strip()
    if not raw:
        return None
    clean = _SAFE_SCOPE_RE.sub("_", raw).strip("._-")
    return clean[:64] if clean else None


def set_cloud_user_scope(user_id: str | int | None) -> contextvars.Token[str | None]:
    """Bind the active request/task to a specific cloud subscriber scope."""
    return _CLOUD_USER_SCOPE.set(sanitize_user_scope(user_id))


def reset_cloud_user_scope(token: contextvars.Token[str | None]) -> None:
    """Restore previous user scope after a request completes."""
    try:
        _CLOUD_USER_SCOPE.reset(token)
    except Exception:
        pass


def get_cloud_user_scope() -> str | None:
    """Return active sanitized cloud user scope ID, or None in local single-user mode."""
    return _CLOUD_USER_SCOPE.get()


def scoped_store_path(default_path: Path) -> Path:
    """Return per-user isolated store path when a cloud user scope is active, else `default_path`."""
    uid = _CLOUD_USER_SCOPE.get()
    if not uid:
        return default_path
    user_dir = KB_DATA_DIR / "user_stores" / uid
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir / default_path.name
