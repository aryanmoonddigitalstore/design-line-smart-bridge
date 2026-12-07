"""Multi-Project Workspace & Complete Project Sharing by Email (K-156, v6.49.0).

Stores complete bridge design projects (Stage-1 `P`/`R`/`A`, 3D Component Shape Settings,
active/custom Rebar Studio templates, Titleblock/Client/SOR metadata, and linked MIDAS
Civil NX run IDs) in SQLite (`DATA_ROOT / "bridge_projects.sqlite"`), supporting:
  - `+ New Project` with zero leftover state from previous projects
  - Seamless switching between My Projects and Shared with Me
  - Complete Project Sharing by entering only the recipient's email address (`edit` or `view`)
  - Works seamlessly in BOTH Cloud Mode (per-user authenticated email) and Local Mode
  - Safe pending shares: sharing with an email before they sign up automatically unlocks
    the project the moment they log in with that email!
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import re
import secrets
import sqlite3
import threading
from pathlib import Path
from typing import Any

from app.app_paths import DATA_ROOT, ensure_runtime_dirs

_PROJ_LOCK = threading.RLock()
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LOCAL_DEFAULT_EMAIL = "local@workspace"


class ProjectLockedError(PermissionError):
    """Raised when a user tries to edit/save a project currently locked by another active worker."""

    def __init__(self, active_editor_email: str, message: str | None = None) -> None:
        self.active_editor_email = active_editor_email
        super().__init__(
            message
            or f"Warning: This project is currently locked for editing by {active_editor_email}. "
               f"Only one user can work on a project at a time."
        )


def _db_path() -> Path:
    ensure_runtime_dirs()
    return DATA_ROOT / "bridge_projects.sqlite"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_email(raw: str) -> str:
    return str(raw or "").strip().lower()


def validate_email(raw: str) -> str:
    em = normalize_email(raw)
    if not em or not _EMAIL_RE.match(em) or len(em) > 180:
        raise ValueError("Please enter a valid email address (e.g. colleague@company.com).")
    return em


@contextmanager
def _conn() -> Any:
    con = sqlite3.connect(str(_db_path()), timeout=15.0)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL;")
    con.execute("PRAGMA foreign_keys=ON;")
    try:
        yield con
    finally:
        con.close()


def init_projects_db() -> None:
    with _PROJ_LOCK:
        with _conn() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    owner_email TEXT NOT NULL COLLATE NOCASE,
                    owner_name TEXT NOT NULL DEFAULT '',
                    name TEXT NOT NULL,
                    bridge_type TEXT NOT NULL DEFAULT 'psci',
                    summary_label TEXT NOT NULL DEFAULT '',
                    midas_run_id TEXT NOT NULL DEFAULT '',
                    payload_json TEXT NOT NULL,
                    active_editor_email TEXT NOT NULL DEFAULT '',
                    handoff_history_json TEXT NOT NULL DEFAULT '[]',
                    updated_by_email TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Safe idempotent schema migration for pre-K-157 SQLite files
            cols = {str(r[1]) for r in con.execute("PRAGMA table_info(projects)").fetchall()}
            if "active_editor_email" not in cols:
                con.execute("ALTER TABLE projects ADD COLUMN active_editor_email TEXT NOT NULL DEFAULT ''")
            if "handoff_history_json" not in cols:
                con.execute("ALTER TABLE projects ADD COLUMN handoff_history_json TEXT NOT NULL DEFAULT '[]'")
            con.execute("UPDATE projects SET active_editor_email = owner_email WHERE trim(active_editor_email) = ''")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS project_shares (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    shared_by_email TEXT NOT NULL COLLATE NOCASE,
                    shared_with_email TEXT NOT NULL COLLATE NOCASE,
                    permission TEXT NOT NULL DEFAULT 'edit',
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(project_id, shared_with_email)
                )
                """
            )
            con.execute("CREATE INDEX IF NOT EXISTS idx_projects_owner ON projects(owner_email)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_projects_midas ON projects(midas_run_id)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_shares_target ON project_shares(shared_with_email)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_shares_proj ON project_shares(project_id)")
            con.commit()


def _new_project_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"PRJ_{stamp}_{secrets.token_hex(4)}"


def _serialize_project_row(
    row: sqlite3.Row | dict[str, Any],
    *,
    include_payload: bool = False,
    access_role: str = "owner",
    requester_email: str = "",
    shares: list[dict[str, Any]] | None = None,
    share_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    d = dict(row)
    owner_em = normalize_email(str(d["owner_email"]))
    active_ed = normalize_email(str(d.get("active_editor_email") or "")) or owner_em
    req_em = normalize_email(requester_email) or (owner_em if access_role == "owner" else "")
    is_active_ed = bool(req_em and req_em == active_ed)
    try:
        hist = json.loads(str(d.get("handoff_history_json") or "[]"))
        if not isinstance(hist, list):
            hist = []
    except Exception:
        hist = []
    out: dict[str, Any] = {
        "id": str(d["id"]),
        "name": str(d["name"]),
        "owner_email": owner_em,
        "owner_name": str(d.get("owner_name") or ""),
        "bridge_type": str(d.get("bridge_type") or "psci"),
        "summary_label": str(d.get("summary_label") or ""),
        "midas_run_id": str(d.get("midas_run_id") or ""),
        "active_editor_email": active_ed,
        "is_active_editor": is_active_ed,
        "can_edit_now": bool(is_active_ed and access_role in ("owner", "edit")),
        "locked_by_other": bool(not is_active_ed),
        "handoff_history": hist,
        "updated_by_email": str(d.get("updated_by_email") or owner_em),
        "created_at": str(d.get("created_at") or ""),
        "updated_at": str(d.get("updated_at") or ""),
        "access_role": access_role,
    }
    if shares is not None:
        out["shares"] = shares
        out["share_count"] = len(shares)
    if share_info is not None:
        out["shared_by_email"] = str(share_info.get("shared_by_email") or d["owner_email"])
        out["shared_at"] = str(share_info.get("created_at") or "")
        out["share_note"] = str(share_info.get("note") or "")
        out["permission"] = str(share_info.get("permission") or "edit")
    if include_payload:
        try:
            out["payload"] = json.loads(str(d.get("payload_json") or "{}"))
        except Exception:
            out["payload"] = {}
    return out


def _get_shares_for_project(con: sqlite3.Connection, project_id: str) -> list[dict[str, Any]]:
    rows = con.execute(
        """
        SELECT id, project_id, shared_by_email, shared_with_email, permission, note, created_at
        FROM project_shares
        WHERE project_id = ?
        ORDER BY created_at DESC
        """,
        (project_id,),
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "project_id": str(r["project_id"]),
            "shared_by_email": str(r["shared_by_email"]),
            "shared_with_email": str(r["shared_with_email"]),
            "permission": str(r["permission"]),
            "note": str(r["note"] or ""),
            "created_at": str(r["created_at"] or ""),
        }
        for r in rows
    ]


def list_projects_for_user(user_email: str) -> dict[str, Any]:
    init_projects_db()
    em = normalize_email(user_email) or LOCAL_DEFAULT_EMAIL
    with _PROJ_LOCK:
        with _conn() as con:
            owned_rows = con.execute(
                """
                SELECT * FROM projects
                WHERE lower(owner_email) = ?
                ORDER BY updated_at DESC
                """,
                (em,),
            ).fetchall()
            my_projects = [
                _serialize_project_row(
                    r,
                    include_payload=False,
                    access_role="owner",
                    requester_email=em,
                    shares=_get_shares_for_project(con, str(r["id"])),
                )
                for r in owned_rows
            ]

            shared_rows = con.execute(
                """
                SELECT p.*, s.shared_by_email, s.permission, s.note AS share_note, s.created_at AS shared_at
                FROM project_shares s
                JOIN projects p ON p.id = s.project_id
                WHERE lower(s.shared_with_email) = ?
                ORDER BY p.updated_at DESC
                """,
                (em,),
            ).fetchall()
            shared_with_me = [
                _serialize_project_row(
                    r,
                    include_payload=False,
                    access_role=str(r["permission"] or "edit"),
                    requester_email=em,
                    share_info={
                        "shared_by_email": r["shared_by_email"],
                        "permission": r["permission"],
                        "note": r["share_note"],
                        "created_at": r["shared_at"],
                    },
                )
                for r in shared_rows
            ]
    return {
        "current_user_email": em,
        "my_projects": my_projects,
        "shared_with_me": shared_with_me,
    }


def create_project(
    *,
    owner_email: str,
    owner_name: str = "",
    name: str,
    bridge_type: str = "psci",
    summary_label: str = "",
    payload: dict[str, Any] | None = None,
    midas_run_id: str = "",
) -> dict[str, Any]:
    init_projects_db()
    em = normalize_email(owner_email) or LOCAL_DEFAULT_EMAIL
    clean_name = str(name or "").strip()[:140] or "Untitled Bridge Project"
    clean_bt = str(bridge_type or "psci").strip().lower()[:32]
    clean_sum = str(summary_label or "").strip()[:200]
    clean_rid = str(midas_run_id or "").strip()[:120]
    p_json = json.dumps(payload if isinstance(payload, dict) else {}, ensure_ascii=False)
    pid = _new_project_id()
    now = _now_iso()
    with _PROJ_LOCK:
        with _conn() as con:
            con.execute(
                """
                INSERT INTO projects (
                    id, owner_email, owner_name, name, bridge_type, summary_label,
                    midas_run_id, payload_json, active_editor_email, handoff_history_json,
                    updated_by_email, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', ?, ?, ?)
                """,
                (pid, em, str(owner_name or "").strip()[:100], clean_name, clean_bt, clean_sum, clean_rid, p_json, em, em, now, now),
            )
            con.commit()
            row = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            return _serialize_project_row(row, include_payload=True, access_role="owner", requester_email=em, shares=[])


def get_project(project_id: str, requester_email: str, *, is_admin: bool = False) -> dict[str, Any]:
    init_projects_db()
    em = normalize_email(requester_email) or LOCAL_DEFAULT_EMAIL
    pid = str(project_id or "").strip()
    with _PROJ_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise KeyError("Project not found.")
            is_owner = normalize_email(str(row["owner_email"])) == em
            sh = con.execute(
                "SELECT * FROM project_shares WHERE project_id = ? AND lower(shared_with_email) = ?",
                (pid, em),
            ).fetchone()
            if not (is_owner or sh is not None or is_admin):
                raise PermissionError("You do not have access to this project.")
            role = "owner" if (is_owner or is_admin) else str(sh["permission"] or "view")
            shares = _get_shares_for_project(con, pid) if (is_owner or is_admin or normalize_email(str(row["active_editor_email"] or "")) == em) else None
            share_info = dict(sh) if sh is not None else None
            return _serialize_project_row(
                row,
                include_payload=True,
                access_role=role,
                requester_email=em,
                shares=shares,
                share_info=share_info,
            )


def update_project(
    project_id: str,
    requester_email: str,
    *,
    name: str | None = None,
    bridge_type: str | None = None,
    summary_label: str | None = None,
    payload: dict[str, Any] | None = None,
    midas_run_id: str | None = None,
    is_admin: bool = False,
) -> dict[str, Any]:
    init_projects_db()
    em = normalize_email(requester_email) or LOCAL_DEFAULT_EMAIL
    pid = str(project_id or "").strip()
    with _PROJ_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise KeyError("Project not found.")
            is_owner = normalize_email(str(row["owner_email"])) == em
            sh = con.execute(
                "SELECT * FROM project_shares WHERE project_id = ? AND lower(shared_with_email) = ?",
                (pid, em),
            ).fetchone()
            can_edit = is_owner or is_admin or (sh is not None and str(sh["permission"]).lower() == "edit")
            if not can_edit:
                raise PermissionError("This shared project is View-Only. Click 'Make My Copy' to edit your own copy.")
            active_ed = normalize_email(str(row["active_editor_email"] or "")) or normalize_email(str(row["owner_email"]))
            if not is_admin and active_ed != em:
                raise ProjectLockedError(active_ed)

            nxt_name = str(name).strip()[:140] if (name is not None and str(name).strip()) else str(row["name"])
            nxt_bt = str(bridge_type).strip().lower()[:32] if bridge_type is not None else str(row["bridge_type"])
            nxt_sum = str(summary_label).strip()[:200] if summary_label is not None else str(row["summary_label"])
            nxt_rid = str(midas_run_id).strip()[:120] if midas_run_id is not None else str(row["midas_run_id"])
            nxt_payload = json.dumps(payload, ensure_ascii=False) if isinstance(payload, dict) else str(row["payload_json"])
            now = _now_iso()

            con.execute(
                """
                UPDATE projects
                SET name=?, bridge_type=?, summary_label=?, midas_run_id=?, payload_json=?, updated_by_email=?, updated_at=?
                WHERE id=?
                """,
                (nxt_name, nxt_bt, nxt_sum, nxt_rid, nxt_payload, em, now, pid),
            )
            con.commit()
            updated = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            role = "owner" if (is_owner or is_admin) else "edit"
            shares = _get_shares_for_project(con, pid) if (is_owner or is_admin or active_ed == em) else None
            return _serialize_project_row(updated, include_payload=True, access_role=role, requester_email=em, shares=shares)


def duplicate_project(
    project_id: str,
    requester_email: str,
    requester_name: str = "",
    new_name: str | None = None,
    *,
    is_admin: bool = False,
) -> dict[str, Any]:
    src = get_project(project_id, requester_email, is_admin=is_admin)
    copy_name = str(new_name or "").strip()[:140] or f"Copy of {src['name']}"[:140]
    return create_project(
        owner_email=requester_email,
        owner_name=requester_name,
        name=copy_name,
        bridge_type=src.get("bridge_type") or "psci",
        summary_label=src.get("summary_label") or "",
        payload=src.get("payload") or {},
        midas_run_id=src.get("midas_run_id") or "",
    )


def delete_project(project_id: str, requester_email: str, *, is_admin: bool = False) -> dict[str, Any]:
    init_projects_db()
    em = normalize_email(requester_email) or LOCAL_DEFAULT_EMAIL
    pid = str(project_id or "").strip()
    with _PROJ_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise KeyError("Project not found.")
            is_owner = normalize_email(str(row["owner_email"])) == em
            if is_owner or is_admin:
                con.execute("DELETE FROM projects WHERE id = ?", (pid,))
                con.commit()
                return {"action": "deleted", "project_id": pid}
            sh = con.execute(
                "SELECT id FROM project_shares WHERE project_id = ? AND lower(shared_with_email) = ?",
                (pid, em),
            ).fetchone()
            if sh is not None:
                con.execute("DELETE FROM project_shares WHERE id = ?", (int(sh["id"]),))
                con.commit()
                return {"action": "removed_from_shared", "project_id": pid}
            raise PermissionError("Only the project owner can delete this project.")


def share_project(
    project_id: str,
    requester_email: str,
    target_email: str,
    *,
    permission: str = "edit",
    note: str = "",
    hand_over_work: bool = True,
    is_admin: bool = False,
) -> dict[str, Any]:
    init_projects_db()
    req_em = normalize_email(requester_email) or LOCAL_DEFAULT_EMAIL
    tgt_em = validate_email(target_email)
    if tgt_em == req_em:
        raise ValueError("Cannot share a project with your own email address.")
    perm = "view" if str(permission or "").strip().lower() == "view" else "edit"
    clean_note = str(note or "").strip()[:300]
    pid = str(project_id or "").strip()

    with _PROJ_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise KeyError("Project not found.")
            owner_em = normalize_email(str(row["owner_email"]))
            cur_active = normalize_email(str(row["active_editor_email"] or "")) or owner_em
            is_owner = owner_em == req_em
            is_active = cur_active == req_em
            if not (is_owner or is_active or is_admin):
                raise PermissionError("Only the project owner or current active worker can share/hand over this project.")
            if tgt_em == owner_em:
                # Handing back directly to original owner!
                return handoff_project(pid, req_em, owner_em, note=clean_note, is_admin=is_admin)

            now = _now_iso()
            con.execute(
                """
                INSERT INTO project_shares (project_id, shared_by_email, shared_with_email, permission, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id, shared_with_email)
                DO UPDATE SET permission=excluded.permission, note=excluded.note, shared_by_email=excluded.shared_by_email, created_at=excluded.created_at
                """,
                (pid, req_em, tgt_em, perm, clean_note, now),
            )
            # Single-Active-Editor Rule (K-157): If handing over active work (`edit` + `hand_over_work`), transfer lock!
            transferred = False
            if perm == "edit" and hand_over_work:
                try:
                    hist = json.loads(str(row["handoff_history_json"] or "[]"))
                    if not isinstance(hist, list):
                        hist = []
                except Exception:
                    hist = []
                hist.append({"from_email": req_em, "to_email": tgt_em, "note": clean_note, "at": now})
                con.execute(
                    "UPDATE projects SET active_editor_email=?, handoff_history_json=?, updated_at=? WHERE id=?",
                    (tgt_em, json.dumps(hist[-30:], ensure_ascii=False), now, pid),
                )
                transferred = True
            elif perm == "view" and cur_active == tgt_em:
                # Downgrading the current active worker to view-only returns lock safely to owner!
                con.execute(
                    "UPDATE projects SET active_editor_email=?, updated_at=? WHERE id=?",
                    (owner_em, now, pid),
                )
            con.commit()
            updated = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            shares = _get_shares_for_project(con, pid)
            share_row = next((s for s in shares if normalize_email(s["shared_with_email"]) == tgt_em), None)
            proj_out = _serialize_project_row(
                updated,
                include_payload=False,
                access_role="owner" if (is_owner or is_admin) else "edit",
                requester_email=req_em,
                shares=shares,
            )

    recipient_registered = False
    try:
        from app import cloud_auth
        if cloud_auth.get_user_by_email(tgt_em) is not None:
            recipient_registered = True
    except Exception:
        pass

    return {
        "project_id": pid,
        "project": proj_out,
        "share": share_row,
        "handed_over_work": transferred,
        "active_editor_email": proj_out["active_editor_email"],
        "recipient_registered": recipient_registered,
        "shares": shares,
    }


def handoff_project(
    project_id: str,
    requester_email: str,
    target_email: str = "",
    *,
    note: str = "",
    reclaim: bool = False,
    is_admin: bool = False,
) -> dict[str, Any]:
    """Transfer the Single-Active-Editor work lock back to Original Owner, to ANY other email, or Reclaim by Owner."""
    init_projects_db()
    req_em = normalize_email(requester_email) or LOCAL_DEFAULT_EMAIL
    clean_note = str(note or "").strip()[:300]
    pid = str(project_id or "").strip()

    with _PROJ_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise KeyError("Project not found.")
            owner_em = normalize_email(str(row["owner_email"]))
            cur_active = normalize_email(str(row["active_editor_email"] or "")) or owner_em
            is_owner = owner_em == req_em
            is_active = cur_active == req_em

            if reclaim:
                if not (is_owner or is_admin):
                    raise PermissionError("Only the original project owner can reclaim editing control.")
                tgt_em = owner_em
            else:
                if not (is_active or is_owner or is_admin):
                    raise ProjectLockedError(
                        cur_active,
                        f"Only the current active worker ({cur_active}) or original owner can hand over this project.",
                    )
                tgt_em = validate_email(target_email) if str(target_email or "").strip() else owner_em

            now = _now_iso()
            # If handing over to a third-party colleague (not original owner), ensure they have 'edit' share!
            if tgt_em != owner_em:
                con.execute(
                    """
                    INSERT INTO project_shares (project_id, shared_by_email, shared_with_email, permission, note, created_at)
                    VALUES (?, ?, ?, 'edit', ?, ?)
                    ON CONFLICT(project_id, shared_with_email)
                    DO UPDATE SET permission='edit', note=CASE WHEN excluded.note != '' THEN excluded.note ELSE project_shares.note END
                    """,
                    (pid, req_em, tgt_em, clean_note, now),
                )
            try:
                hist = json.loads(str(row["handoff_history_json"] or "[]"))
                if not isinstance(hist, list):
                    hist = []
            except Exception:
                hist = []
            hist.append({
                "from_email": cur_active,
                "to_email": tgt_em,
                "by_email": req_em,
                "action": "reclaim" if reclaim else ("return_to_owner" if tgt_em == owner_em else "handoff"),
                "note": clean_note,
                "at": now,
            })
            con.execute(
                "UPDATE projects SET active_editor_email=?, handoff_history_json=?, updated_at=? WHERE id=?",
                (tgt_em, json.dumps(hist[-30:], ensure_ascii=False), now, pid),
            )
            con.commit()
            updated = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            shares = _get_shares_for_project(con, pid)
            proj_out = _serialize_project_row(
                updated,
                include_payload=False,
                access_role="owner" if (is_owner or is_admin) else "edit",
                requester_email=req_em,
                shares=shares,
            )

    recipient_registered = False
    try:
        from app import cloud_auth
        if cloud_auth.get_user_by_email(tgt_em) is not None:
            recipient_registered = True
    except Exception:
        pass

    return {
        "project_id": pid,
        "project": proj_out,
        "active_editor_email": tgt_em,
        "returned_to_owner": tgt_em == owner_em,
        "recipient_registered": recipient_registered,
        "shares": shares,
    }


def unshare_project(
    project_id: str,
    requester_email: str,
    target_email: str,
    *,
    is_admin: bool = False,
) -> dict[str, Any]:
    init_projects_db()
    req_em = normalize_email(requester_email) or LOCAL_DEFAULT_EMAIL
    tgt_em = normalize_email(target_email)
    pid = str(project_id or "").strip()
    with _PROJ_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise KeyError("Project not found.")
            is_owner = normalize_email(str(row["owner_email"])) == req_em
            if not (is_owner or is_admin or req_em == tgt_em):
                raise PermissionError("Not authorized to revoke this share.")
            con.execute(
                "DELETE FROM project_shares WHERE project_id = ? AND lower(shared_with_email) = ?",
                (pid, tgt_em),
            )
            owner_em = normalize_email(str(row["owner_email"]))
            cur_active = normalize_email(str(row["active_editor_email"] or "")) or owner_em
            if cur_active == tgt_em:
                con.execute(
                    "UPDATE projects SET active_editor_email=?, updated_at=? WHERE id=?",
                    (owner_em, _now_iso(), pid),
                )
            con.commit()
            shares = _get_shares_for_project(con, pid)
    return {"project_id": pid, "removed_email": tgt_em, "shares": shares}


def user_can_access_midas_run(user_email: str, run_id: str) -> bool:
    """Return True if `user_email` owns or has been shared any project linking to `run_id`."""
    em = normalize_email(user_email)
    rid = str(run_id or "").strip()
    if not em or not rid:
        return False
    init_projects_db()
    with _PROJ_LOCK:
        with _conn() as con:
            r = con.execute(
                """
                SELECT 1 FROM projects p
                LEFT JOIN project_shares s ON s.project_id = p.id AND lower(s.shared_with_email) = ?
                WHERE p.midas_run_id = ? AND (lower(p.owner_email) = ? OR s.id IS NOT NULL)
                LIMIT 1
                """,
                (em, rid, em),
            ).fetchone()
            return r is not None
