"""FastAPI Local Server for Design Line Smart Bridge — MIDAS Civil NX + CIM V210 Suite."""

from __future__ import annotations

import inspect
import io
import json
import logging
import os
import re
import socket
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app import ai_voice, cloud_auth, file_intake_and_doc_studio as file_studio, kb_index, llm_provider, project_workspace, rebar_template_store, sor_rate_engine, survey_intake, user_settings
from app.app_paths import (
    APP_VERSION,
    BUNDLE_ROOT,
    DATA_ROOT,
    FRONTEND_DIR,
    GENERATED_GFC_DIR,
    RUNS_DIR,
    ensure_runtime_dirs,
    is_frozen_runtime,
)
from app.ai_closed_loop import execute_stage2_pipeline
from app.ai_copilot import handle_copilot_chat, stream_copilot_chat
from app.bridge_schema import (
    PRESETS,
    CopilotChatRequest,
    KBGapStatusRequest,
    KBNoteRequest,
    ReportAIChatRequest,
    Stage1Payload,
    SuperInstructionUpdateRequest,
    SystemPathRequest,
)
from app.cim_connector import get_cim_cad_status, launch_desktop_app, open_project_subpath
from app.civil_nx_builders.common import open_connector
from app.html_wrapper import build_wrapped_html
from app.parametric_gfc_dxf_engine import (
    SHEET_CATALOG as GFC_SHEET_CATALOG,
    generate_complete_5sheet_gfc_pack,
    generate_single_gfc_sheet,
)
from app.rebar_ai_architect import handle_rebar_ai_suggest, stream_rebar_ai_suggest
from app.report_ai_architect import handle_report_ai_chat, stream_report_ai_chat
from app.rebar_studio_engine import (
    ALL_COMPONENTS as REBAR_STUDIO_COMPONENTS,
    build_component_gfc_and_3d,
    export_3d_wireframe_dxf,
    export_all_8_components_zip,
)

PROJECT_ROOT = BUNDLE_ROOT
ensure_runtime_dirs()
kb_index.ensure_seeded(False)
sor_rate_engine.ensure_sor_schema_and_seed()
project_workspace.init_projects_db()
if cloud_auth.is_cloud_mode():
    cloud_auth.init_auth_db()

app = FastAPI(title="Design Line Smart Bridge — Professional Bridge Studio", version=APP_VERSION)
app.add_middleware(GZipMiddleware, minimum_size=1000)

_CLOUD_PUBLIC_EXACT = {"/", "/favicon.ico", "/api/health", "/api/auth/me", "/api/auth/login", "/api/auth/firebase", "/api/auth/logout"}
_CLOUD_AI_QUOTA_PATHS = {
    "/api/copilot/chat",
    "/api/copilot/stream",
    "/api/rebar-ai/suggest",
    "/api/rebar-ai/stream",
    "/api/report-ai/chat",
    "/api/report-ai/stream",
}


@app.middleware("http")
async def cloud_multi_user_gate(request: Request, call_next: Any) -> Response:
    """Enforce subscription authentication, per-user disk store isolation & AI quota when `DL_CLOUD_MODE=1`."""
    if not cloud_auth.is_cloud_mode():
        return await call_next(request)
    path = request.url.path
    if path in _CLOUD_PUBLIC_EXACT or path.startswith("/static/"):
        return await call_next(request)
    scope_token = None
    if path.startswith("/api/"):
        try:
            user = cloud_auth.require_cloud_user(request)
            request.state.cloud_user = user
            from app.cloud_user_context import set_cloud_user_scope
            uid = user.get("id") or user.get("email") or user.get("username")
            scope_token = set_cloud_user_scope(uid)
            if request.method.upper() == "POST" and path in _CLOUD_AI_QUOTA_PATHS:
                cloud_auth.check_and_consume_ai_quota(user)
        except HTTPException as exc:
            if scope_token is not None:
                from app.cloud_user_context import reset_cloud_user_scope
                reset_cloud_user_scope(scope_token)
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    try:
        return await call_next(request)
    finally:
        if scope_token is not None:
            from app.cloud_user_context import reset_cloud_user_scope
            reset_cloud_user_scope(scope_token)
@app.middleware("http")
async def static_no_stale_cache_headers(request: Request, call_next: Any) -> Response:
    """Prevent stale pre-update JS/CSS browser cache on /static/* assets."""
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response


app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
app.mount("/runs", StaticFiles(directory=str(RUNS_DIR)), name="runs")
app.mount("/gfc-sheets", StaticFiles(directory=str(GENERATED_GFC_DIR)), name="gfc_sheets")

JOBS_LOCK = threading.Lock()
JOBS: dict[str, dict[str, Any]] = {}
JOBS_DIR = DATA_ROOT / "jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)
_MAX_JOBS_KEPT = 80
_STALE_JOB_SECONDS = 360.0
_SERVER_INSTANCE_ID = f"{socket.gethostname()}:{os.getppid()}"
_SAFE_RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
_SAFE_JOB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,40}$")


def _job_file_path(job_id: str) -> Path | None:
    jid = str(job_id or "").strip()
    if not _SAFE_JOB_ID_RE.match(jid):
        return None
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    return JOBS_DIR / f"{jid}.json"


def _persist_job_state(job_id: str, job_data: dict[str, Any]) -> None:
    """Atomically save Stage-2 job state to shared disk so ALL Uvicorn workers read identical state (K-75)."""
    p = _job_file_path(job_id)
    if p is None:
        return
    snap = dict(job_data)
    snap.setdefault("instance_id", _SERVER_INSTANCE_ID)
    snap["updated_at"] = time.time()
    tmp = p.parent / f".{job_id}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        tmp.write_text(json.dumps(snap, ensure_ascii=False, default=str), encoding="utf-8")
        os.replace(tmp, p)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def _load_job_state(job_id: str) -> dict[str, Any] | None:
    """Read fresh job state from shared disk first (multi-worker safe!), clearing orphaned/stale jobs cleanly."""
    p = _job_file_path(job_id)
    job: dict[str, Any] | None = None
    if p is not None and p.is_file():
        try:
            job = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            job = None
    if job is None:
        with JOBS_LOCK:
            j = JOBS.get(job_id)
            job = dict(j) if j is not None else None
    if job is None:
        return None

    # Guard against zombie "running" jobs left behind after a container update/restart or silent Civil NX freeze!
    st = str(job.get("state") or job.get("status") or "").lower()
    if st in ("queued", "running"):
        inst = str(job.get("instance_id") or "")
        upd = float(job.get("updated_at") or (p.stat().st_mtime if (p and p.is_file()) else time.time()))
        age = time.time() - upd
        stale_reason: str | None = None
        if inst and inst != _SERVER_INSTANCE_ID:
            stale_reason = (
                "The server briefly updated/restarted while this check was running, so the previous job was cleared cleanly. "
                "Please click 'Verify Exact Bridge in MIDAS Civil NX' again (takes ~30 seconds)."
            )
        elif not inst and job_id not in JOBS and age > 90:
            stale_reason = (
                "Previous MIDAS job was interrupted by a server update and has been cleared cleanly. "
                "Please click 'Verify Exact Bridge in MIDAS Civil NX' again."
            )
        elif age > _STALE_JOB_SECONDS:
            stale_reason = (
                "MIDAS Civil NX did not respond for 6 minutes — check if Civil NX has a popup dialog open "
                "(or was closed), then click Run again."
            )
        if stale_reason:
            job["state"] = "failed"
            job["progress_pct"] = 100
            job["message"] = stale_reason
            job["error"] = stale_reason
            job["instance_id"] = _SERVER_INSTANCE_ID
            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id].update(job)
            _persist_job_state(job_id, job)
    return job


def _prune_old_jobs_unlocked() -> None:
    if len(JOBS) > _MAX_JOBS_KEPT:
        finished = [jid for jid, j in JOBS.items() if j.get("state") in ("completed", "failed")]
        for jid in finished[: max(0, len(JOBS) - _MAX_JOBS_KEPT)]:
            JOBS.pop(jid, None)
    try:
        files = sorted(JOBS_DIR.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
        for old in files[_MAX_JOBS_KEPT:]:
            old.unlink(missing_ok=True)
    except Exception:
        pass


def _sanitize_run_id(project_name: str, job_id: str) -> str:
    """Produce a guaranteed Windows/POSIX-safe run folder name with zero illegal characters."""
    clean = re.sub(r"[^A-Za-z0-9_-]+", "_", str(project_name or "Bridge")).strip("_-")
    if not clean:
        clean = "Bridge"
    return f"{clean[:28]}_{job_id}"


def _safe_run_dir(run_id: str) -> Path:
    """Resolve `RUNS_DIR / run_id` strictly inside `RUNS_DIR` to prevent path traversal."""
    rid = str(run_id or "").strip()
    if not rid or ".." in rid or not _SAFE_RUN_ID_RE.match(rid):
        raise HTTPException(status_code=400, detail="Invalid run_id format.")
    rdir = (RUNS_DIR / rid).resolve()
    root_res = RUNS_DIR.resolve()
    if root_res not in rdir.parents:
        raise HTTPException(status_code=400, detail="Invalid run_id path.")
    return rdir


def _prune_old_jobs_unlocked() -> None:
    if len(JOBS) <= _MAX_JOBS_KEPT:
        return
    finished = [jid for jid, j in JOBS.items() if j.get("state") in ("completed", "failed")]
    for jid in finished[: max(0, len(JOBS) - _MAX_JOBS_KEPT)]:
        JOBS.pop(jid, None)


@app.get("/", response_class=HTMLResponse)
def serve_index(request: Request) -> HTMLResponse:
    if cloud_auth.is_cloud_mode() and cloud_auth.get_optional_cloud_user(request) is None:
        return HTMLResponse(
            content=cloud_auth.render_cloud_login_page(),
            media_type="text/html",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )
    return HTMLResponse(
        content=build_wrapped_html(),
        media_type="text/html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon() -> Response:
    ico = BUNDLE_ROOT / "assets" / "app_icon.ico"
    if ico.is_file():
        return Response(content=ico.read_bytes(), media_type="image/x-icon", headers={"Cache-Control": "public, max-age=86400"})
    return Response(status_code=204)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "Design Line Smart Bridge MIDAS App",
        "version": "3.0.0",
        "app_version": APP_VERSION,
        "api_revision": "6.0",
        "app_mode": "cloud" if cloud_auth.is_cloud_mode() else ("installed" if is_frozen_runtime() else "development"),
        "cloud_mode": cloud_auth.is_cloud_mode(),
        "data_dir": "" if cloud_auth.is_cloud_mode() else str(DATA_ROOT),
    }


# ---------------------------------------------------------------------------
# Cloud Multi-User Auth, Per-User MIDAS Vault & Admin Subscription Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/auth/me")
def api_auth_me(request: Request) -> dict[str, Any]:
    cm = cloud_auth.is_cloud_mode()
    fb = cloud_auth.get_firebase_public_config() if cm else {"enabled": False}
    if not cm:
        return {"ok": True, "cloud_mode": False, "authenticated": True, "user": None, "firebase": fb}
    u = cloud_auth.get_optional_cloud_user(request)
    return {"ok": True, "cloud_mode": True, "authenticated": bool(u), "user": u, "firebase": fb}


@app.post("/api/auth/firebase")
def api_auth_firebase(payload: dict[str, Any], request: Request) -> JSONResponse:
    if not cloud_auth.is_cloud_mode():
        return JSONResponse({"ok": True, "cloud_mode": False, "authenticated": True, "user": None})
    user = cloud_auth.authenticate_firebase_id_token(str(payload.get("id_token") or ""))
    tok = cloud_auth.create_session_token(user["id"], user["role"], user["email"])
    is_https = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower() == "https"
    resp = JSONResponse({"ok": True, "cloud_mode": True, "authenticated": True, "user": user})
    resp.set_cookie(
        key=cloud_auth.SESSION_COOKIE_NAME,
        value=tok,
        max_age=cloud_auth.SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )
    return resp


@app.post("/api/auth/login")
def api_auth_login(payload: dict[str, Any], request: Request) -> JSONResponse:
    if not cloud_auth.is_cloud_mode():
        return JSONResponse({"ok": True, "cloud_mode": False, "authenticated": True, "user": None})
    user = cloud_auth.authenticate_user(str(payload.get("email") or ""), str(payload.get("password") or ""))
    tok = cloud_auth.create_session_token(user["id"], user["role"], user["email"])
    is_https = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower() == "https"
    resp = JSONResponse({"ok": True, "cloud_mode": True, "authenticated": True, "user": user})
    resp.set_cookie(
        key=cloud_auth.SESSION_COOKIE_NAME,
        value=tok,
        max_age=cloud_auth.SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )
    return resp


@app.post("/api/auth/logout")
def api_auth_logout() -> JSONResponse:
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(key=cloud_auth.SESSION_COOKIE_NAME, path="/")
    return resp


@app.get("/api/user/midas")
def api_user_get_midas(request: Request) -> dict[str, Any]:
    u = cloud_auth.require_cloud_user(request)
    if u is None:
        cfg = user_settings.get_public_settings()
        return {
            "ok": True,
            "cloud_mode": False,
            "midas_base_url": cfg.get("midas_base_url") or cloud_auth.DEFAULT_MIDAS_CLOUD_URL,
            "midas_key_configured": bool(cfg.get("midas_key_configured")),
            "midas_key_masked": cfg.get("midas_key_masked") or "",
        }
    return {
        "ok": True,
        "cloud_mode": True,
        "midas_base_url": u["midas_base_url"],
        "midas_key_configured": u["midas_key_configured"],
        "midas_key_masked": u["midas_key_masked"],
    }


@app.post("/api/user/midas")
def api_user_save_midas(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    u = cloud_auth.require_cloud_user(request)
    if u is None:
        raise HTTPException(status_code=400, detail="Per-user MIDAS vault is used in Cloud VPS mode; use Settings on Local PC.")
    upd = cloud_auth.update_user_midas_credentials(
        int(u["id"]),
        base_url=payload.get("midas_base_url"),
        mapi_key=payload.get("midas_mapi_key"),
        clear_key=bool(payload.get("clear_midas_key")),
    )
    return {"ok": True, "user": upd}


@app.post("/api/user/midas/test")
def api_user_test_midas(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    from backend.midas_connector import MidasConnector
    u = cloud_auth.require_cloud_user(request)
    url = str(payload.get("midas_base_url") or "").strip()
    key = str(payload.get("midas_mapi_key") or "").strip()
    if u is not None and not key:
        saved_url, saved_key = cloud_auth.get_user_midas_credentials(int(u["id"]))
        url = url or saved_url
        key = saved_key
    url = url or cloud_auth.DEFAULT_MIDAS_CLOUD_URL
    if not key:
        return {"ok": False, "detail": "Please paste your personal MIDAS Civil NX MAPI-Key first (Apps → API → API Settings → Connect)."}
    try:
        mc = MidasConnector(base_url=url, mapi_key=key)
        v = mc.verify(timeout=5)
        if not v.get("ok"):
            if v.get("keyVerified"):
                return {
                    "ok": False,
                    "key_verified": True,
                    "status": str(v.get("status") or "disconnected"),
                    "detail": "✓ Your MAPI-Key is VALID! Now open MIDAS Civil NX on your Windows PC → File → New Project → Apps → API → API Settings → click Connect, then click Test again.",
                }
            return {
                "ok": False,
                "key_verified": False,
                "status": str(v.get("status") or "invalid"),
                "detail": "Invalid MAPI-Key — please copy your active MAPI-Key from MIDAS Civil NX (Apps → API → API Settings).",
            }
        ver_str = "MIDAS Civil NX"
        try:
            ver = mc.version(timeout=(3.0, 4.0)).get("VER", {})
            ver_str = f"{ver.get('NAME', 'MIDAS CIVIL NX')} ({ver.get('VERSION', '')})"
        except Exception:
            ver_str = "MIDAS CIVIL NX (Connected — close any popup & open New Project)"
        return {"ok": True, "key_verified": True, "status": "connected", "version": ver_str, "detail": f"Connected live to your MIDAS Civil NX! ({ver_str})"}
    except Exception as exc:
        return {"ok": False, "detail": f"Could not reach MIDAS Cloud Gateway: {exc}"}


@app.get("/api/admin/users")
def api_admin_list_users(request: Request) -> dict[str, Any]:
    cloud_auth.require_cloud_admin(request)
    return {"ok": True, "users": cloud_auth.admin_list_users()}


@app.post("/api/admin/users")
def api_admin_create_user(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    cloud_auth.require_cloud_admin(request)
    try:
        u = cloud_auth.admin_create_user(payload)
        return {"ok": True, "user": u}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put("/api/admin/users/{uid}")
def api_admin_update_user(uid: int, payload: dict[str, Any], request: Request) -> dict[str, Any]:
    cloud_auth.require_cloud_admin(request)
    try:
        u = cloud_auth.admin_update_user(uid, payload)
        return {"ok": True, "user": u}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/admin/users/{uid}")
def api_admin_delete_user(uid: int, request: Request) -> dict[str, Any]:
    adm = cloud_auth.require_cloud_admin(request)
    try:
        return cloud_auth.admin_delete_user(uid, int(adm["id"]))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/settings")
def api_get_settings(request: Request) -> dict[str, Any]:
    is_local = True
    try:
        _require_local_desktop_client(request)
    except HTTPException:
        is_local = False
    return {
        "ok": True,
        "is_local_desktop": is_local,
        "app_version": APP_VERSION,
        "app_mode": "installed" if is_frozen_runtime() else "development",
        "data_dir": str(DATA_ROOT) if is_local else "",
        "settings": user_settings.get_public_settings(),
        "ai_status": llm_provider.get_llm_status(),
    }


@app.post("/api/settings")
def api_update_settings(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    _require_local_desktop_client(request)
    try:
        updated = user_settings.update_settings(payload)
        return {
            "ok": True,
            "settings": updated,
            "ai_status": llm_provider.get_llm_status(),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/settings/test-ai")
def api_test_ai_connection(request: Request) -> dict[str, Any]:
    _require_local_desktop_client(request)
    st = llm_provider.get_llm_status()
    if not st.get("configured"):
        return {
            "ok": False,
            "detail": "No Claude, DeepSeek or Gemini API key configured yet. Paste your key above and click Save.",
            "ai_status": st,
        }
    if st.get("provider") == "claude":
        from app import claude_provider
        return claude_provider.test_connection()
    try:
        cfg = llm_provider._get_config()
        if cfg.get("deepseek_key"):
            import httpx
            url = f"{cfg['deepseek_base'].rstrip('/')}/v1/models"
            r = httpx.get(url, headers={"Authorization": f"Bearer {cfg['deepseek_key']}"}, timeout=10.0)
            if r.status_code == 200:
                return {"ok": True, "provider": "DeepSeek", "model": cfg["deepseek_model"], "detail": "Connected to DeepSeek API successfully!"}
            return {"ok": False, "provider": "DeepSeek", "detail": f"DeepSeek returned HTTP {r.status_code} — verify your API key."}
        if cfg.get("gemini_key"):
            import httpx
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={cfg['gemini_key']}"
            r = httpx.get(url, timeout=10.0)
            if r.status_code == 200:
                return {"ok": True, "provider": "Gemini", "model": "gemini-2.5-flash", "detail": "Connected to Gemini API successfully!"}
            return {"ok": False, "provider": "Gemini", "detail": f"Gemini returned HTTP {r.status_code} — verify your API key."}
        return {"ok": False, "detail": "No API key configured."}
    except Exception as exc:
        return {"ok": False, "detail": f"Connection error: {exc}"}


@app.post("/api/settings/open-data-folder")
def api_open_data_folder(request: Request) -> dict[str, Any]:
    _require_local_desktop_client(request)
    try:
        ensure_runtime_dirs()
        return open_project_subpath(str(DATA_ROOT))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/ai/status")
def ai_status() -> dict[str, Any]:
    return llm_provider.get_llm_status()


@app.get("/api/ai/voice/status")
def api_ai_voice_status() -> dict[str, Any]:
    return ai_voice.get_voice_status()


@app.post("/api/ai/tts")
async def api_ai_tts(payload: dict[str, Any]) -> Response:
    text = str(payload.get("text") or "").strip()
    lang = str(payload.get("lang") or "auto").strip()
    voice = str(payload.get("voice") or "").strip()
    rate = str(payload.get("rate") or "+4%").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required for speech synthesis.")
    try:
        audio_bytes, used_voice, cleaned = await ai_voice.synthesize_speech_mp3(
            text=text, lang=lang, voice=voice, rate=rate
        )
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={
                "X-Voice-Used": used_voice,
                "X-Spoken-Chars": str(len(cleaned)),
                "Cache-Control": "no-store",
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Neural TTS unavailable: {exc}")


@app.post("/api/ai/stt")
async def api_ai_stt(
    audio: UploadFile = File(...),
    lang: str = Form("auto"),
) -> dict[str, Any]:
    raw = await audio.read()
    try:
        return ai_voice.transcribe_audio_bytes(raw, filename=audio.filename or "voice.webm", lang=lang)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Speech transcription failed: {exc}")


@app.get("/api/input/sample-xlsx")
def download_sample_xlsx() -> StreamingResponse:
    data = survey_intake.build_sample_workbook_bytes()
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="Design_Line_Bridge_Sample_Input.xlsx"'},
    )


@app.get("/api/input/sample-csv")
def download_sample_csv() -> StreamingResponse:
    data = survey_intake.build_sample_csv_bytes()
    return StreamingResponse(
        io.BytesIO(data),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="Design_Line_River_Survey_Sample.csv"'},
    )


@app.post("/api/input/parse")
async def api_input_parse(
    file: UploadFile = File(...),
    use_ai: bool = Form(False),
    user_hint: str = Form(""),
) -> dict[str, Any]:
    raw = await file.read()
    if len(raw) > 35 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 35 MB limit")
    fname = file.filename or "survey.xlsx"
    ext = Path(fname).suffix.lower()
    try:
        # Support DXF / TSV / MCT and non-standard Excel workbooks deterministically without auto-AI!
        if not use_ai and ext in (".dxf", ".tsv", ".mct"):
            meta = file_studio.stage_uploaded_file(fname, raw)
            ex = file_studio.extract_bridge_inputs_from_files([meta["file_id"]])
            return ex["intake"]
        return survey_intake.extract_file_with_ai(
            fname,
            raw,
            user_hint=user_hint,
            use_ai=use_ai,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/copilot/stage-file")
async def api_copilot_stage_file(
    files: list[UploadFile] = File(default=[]),
    file: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    """Upload and deterministically stage one or more files WITHOUT running AI automatically (K-101)."""
    upload_list = list(files or [])
    if file is not None:
        upload_list.append(file)
    if not upload_list:
        raise HTTPException(status_code=400, detail="No file uploaded.")
    staged: list[dict[str, Any]] = []
    for uf in upload_list[:12]:
        raw = await uf.read()
        try:
            meta = file_studio.stage_uploaded_file(uf.filename or "upload.bin", raw)
            staged.append(meta)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"{uf.filename or 'file'}: {exc}")
    return {"ok": True, "ai_auto_ran": False, "staged": staged, "file": staged[0]}


@app.get("/api/copilot/staged-files")
def api_copilot_list_staged_files() -> dict[str, Any]:
    return {"ok": True, "files": file_studio.list_staged_files(limit=30)}


@app.delete("/api/copilot/staged-files/{file_id}")
def api_copilot_delete_staged_file(file_id: str) -> dict[str, Any]:
    try:
        deleted = file_studio.delete_staged_file(file_id)
        return {"ok": True, "deleted": deleted, "file_id": file_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/copilot/extract-excel")
def api_copilot_extract_excel(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        fid = str(payload.get("file_id") or "").strip()
        if not fid:
            raise ValueError("file_id is required.")
        return file_studio.extract_excel_data(
            fid,
            sheet_name=str(payload.get("sheet_name") or ""),
            start_row=int(payload.get("start_row") or 1),
            max_rows=int(payload.get("max_rows") or 120),
            search_query=str(payload.get("search_query") or ""),
            include_formulas=bool(payload.get("include_formulas", True)),
            detect_tables=bool(payload.get("detect_tables", True)),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/copilot/extract-bridge-inputs")
def api_copilot_extract_bridge_inputs(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        fids = [str(x).strip() for x in (payload.get("file_ids") or []) if str(x).strip()]
        if not fids:
            raise ValueError("file_ids list is required.")
        return file_studio.extract_bridge_inputs_from_files(
            fids,
            current_bridge_params=payload.get("current_bridge_params") if isinstance(payload.get("current_bridge_params"), dict) else None,
            extra_overrides=payload.get("extra_overrides") if isinstance(payload.get("extra_overrides"), dict) else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/copilot/generate-input-file")
def api_copilot_generate_input_file(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return file_studio.generate_bridge_input_file(dict(payload or {}))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/copilot/create-document")
def api_copilot_create_document(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return file_studio.create_any_document(dict(payload or {}))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/copilot/artifacts")
def api_copilot_list_artifacts() -> dict[str, Any]:
    return {"ok": True, "artifacts": file_studio.list_generated_artifacts(limit=40)}


@app.get("/api/copilot/artifacts/{filename}")
def api_copilot_download_artifact(filename: str) -> FileResponse:
    try:
        fpath, mime = file_studio.resolve_artifact_path(filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return FileResponse(
        path=str(fpath),
        media_type=mime,
        filename=fpath.name,
        headers={"Content-Disposition": f'attachment; filename="{fpath.name}"', "Cache-Control": "no-store"},
    )


@app.post("/api/copilot/upload-and-analyze")
async def api_copilot_upload_and_analyze(
    file: UploadFile = File(...),
    message: str = Form(""),
    index_to_kb: bool = Form(True),
) -> dict[str, Any]:
    raw = await file.read()
    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 25 MB limit")
    fname = file.filename or "upload.txt"
    try:
        intake = survey_intake.extract_file_with_ai(fname, raw, user_hint=message, use_ai=True)
        kb_stats = kb_index.get_stats()
        if index_to_kb and Path(fname).suffix.lower() in (".pdf", ".docx", ".xlsx", ".xlsm", ".csv", ".md", ".txt"):
            try:
                up = kb_index.ingest_uploaded_file(
                    filename=fname,
                    raw=raw,
                    title=f"Uploaded Project Input — {fname}",
                    category="Project Data",
                    code_ref=fname,
                )
                kb_stats = up.get("stats") or kb_stats
            except Exception:
                pass

        patch = intake.get("P_patch") or {}
        der = intake.get("derived") or {}
        prov = intake.get("provenance") or {}
        n_pts = len(intake.get("survey_pts") or [])
        n_bh = len(intake.get("borehole_layers") or [])
        mode = intake.get("parse_mode", "deterministic")

        summary_lines = [
            f"**Uploaded & Parsed `{fname}`** (`{mode}`):",
            f"- **Mapped Fields:** `{len(patch)}` parameters ({sum(1 for v in prov.values() if v == 'document')} from file, {sum(1 for v in prov.values() if v == 'derived')} IRC-derived).",
        ]
        if n_pts:
            summary_lines.append(f"- **Survey Profile:** `{n_pts}` Chainage–RL points loaded (IRC:5 Req VC `{der.get('vc_required_irc5_m')} m`, Scour `{der.get('scour_below_bed_m')} m`).")
        if n_bh:
            geo = der.get("geotech") or {}
            summary_lines.append(f"- **Borehole Log:** `{n_bh}` strata loaded (SBC `{geo.get('sbc_kpa')} kPa`, Seismic Class `{geo.get('seis_soil_class')}`, Liq risk: `{geo.get('liquefaction_risk')}`).")
        if intake.get("notes"):
            summary_lines.append("- **Notes:** " + "; ".join(str(x) for x in intake["notes"][:3]))
        if intake.get("missing_items"):
            summary_lines.append("- **Using Safe IRC Defaults For:** " + "; ".join(str(x) for x in intake["missing_items"][:4]))

        actions: list[dict[str, Any]] = [
            {"type": "apply_parsed_intake", "label": f"Load {fname} into Stage 1", "params": {"intake": intake}},
            {"type": "switch_tab", "label": "Inspect Checks & Profile", "params": {"tab": "checks"}},
        ]
        if any(k in (message or "").lower() for k in ("best", "recommend", "research", "optimize", "optimal")):
            actions.append({"type": "run_expert_research", "label": "Find Best Bridge & Dimensions", "params": {"goal": "cost", "apply_best": True}})

        return {
            "ok": True,
            "reply": "\n".join(summary_lines),
            "mode": mode,
            "intake": intake,
            "actions": actions,
            "citations": [],
            "kb_stats": kb_stats,
            "suggested_next_steps": [
                "Find best bridge type and dimensions for this site",
                "Open Design summary Support Levels Schedule",
                "Run live MIDAS Civil NX Stage 2 verification",
            ],
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/midas/status")
def midas_status(request: Request) -> dict[str, Any]:
    st = get_cim_cad_status()
    civil_api: dict[str, Any] = {"ok": False, "status": "disconnected", "version": ""}
    try:
        if cloud_auth.is_cloud_mode():
            u = getattr(request.state, "cloud_user", None) or cloud_auth.get_optional_cloud_user(request)
            if not u:
                civil_api["error"] = "Sign in and enter your personal MIDAS MAPI-Key in 'My MIDAS'."
                st["civil_api"] = civil_api
                return st
            u_url, u_key = cloud_auth.get_user_midas_credentials(int(u["id"]))
            if not u_key:
                civil_api["error"] = "Paste your personal MIDAS Civil NX MAPI-Key in '🔌 My MIDAS' (top bar) to connect."
                st["civil_api"] = civil_api
                return st
            from backend.midas_connector import MidasConnector
            mc = MidasConnector(base_url=u_url, mapi_key=u_key)
        else:
            mc = open_connector()
        v = mc.verify(timeout=3)
        civil_api["ok"] = bool(v.get("ok"))
        civil_api["status"] = str(v.get("status") or "disconnected")
        if civil_api["ok"]:
            try:
                ver = mc.version(timeout=(2.0, 2.5)).get("VER", {})
                civil_api["version"] = f"{ver.get('NAME', 'MIDAS CIVIL NX')} ({ver.get('VERSION', '')})"
            except Exception:
                civil_api["version"] = "MIDAS CIVIL NX (Connected — Close popup / open New Project)"
                civil_api["ui_blocked"] = True
    except Exception as exc:
        civil_api["error"] = str(exc)
    st["civil_api"] = civil_api
    return st


@app.get("/api/presets")
def get_presets() -> dict[str, Any]:
    return {"presets": list(PRESETS.values())}


@app.post("/api/stage2/run")
def start_stage2_run(payload: Stage1Payload, request: Request) -> dict[str, Any]:
    # MIDAS Stage-2 verification must NEVER accept or forward rebar-studio check_extra_fos
    if isinstance(payload.P, dict):
        payload.P.pop("check_extra_fos", None)
    if isinstance(payload.overrides, dict):
        payload.overrides.pop("check_extra_fos", None)
    job_id = uuid.uuid4().hex[:10]
    cloud_u = getattr(request.state, "cloud_user", None) if cloud_auth.is_cloud_mode() else None
    if cloud_auth.is_cloud_mode():
        if not cloud_u:
            raise HTTPException(status_code=401, detail="Sign in required.")
        u_url, u_key = cloud_auth.get_user_midas_credentials(int(cloud_u["id"]))
        if not payload.options.mapi_key_override:
            if not u_key:
                raise HTTPException(
                    status_code=400,
                    detail="Please paste your own MIDAS Civil NX MAPI-Key in '🔌 My MIDAS' (top bar) before running Stage 2.",
                )
            payload.options.base_url_override = u_url
            payload.options.mapi_key_override = u_key
        run_id = _sanitize_run_id(f"u{cloud_u['id']}_{payload.project_name}", job_id)
    else:
        run_id = _sanitize_run_id(payload.project_name, job_id)
    init_job = {
        "job_id": job_id,
        "run_id": run_id,
        "owner_uid": int(cloud_u["id"]) if cloud_u else None,
        "state": "queued",
        "progress_pct": 0,
        "message": "Queued Stage 2 Civil NX job...",
        "logs": [],
        "result": None,
        "error": None,
    }
    with JOBS_LOCK:
        _prune_old_jobs_unlocked()
        JOBS[job_id] = init_job
        _persist_job_state(job_id, init_job)

    from app.cloud_user_context import get_cloud_user_scope, set_cloud_user_scope, reset_cloud_user_scope
    worker_scope = get_cloud_user_scope() or (
        (cloud_u.get("id") or cloud_u.get("email") or cloud_u.get("username"))
        if isinstance(cloud_u, dict) else None
    )

    def worker() -> None:
        scope_tok = set_cloud_user_scope(worker_scope) if worker_scope is not None else None
        def on_prog(upd: dict[str, Any]) -> None:
            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id]["state"] = "running"
                    JOBS[job_id]["progress_pct"] = upd.get("progress_pct", 0)
                    JOBS[job_id]["message"] = upd.get("message", "")
                    JOBS[job_id]["logs"] = upd.get("logs", [])
                    _persist_job_state(job_id, JOBS[job_id])

        try:
            res = execute_stage2_pipeline(payload, run_id=run_id, progress_cb=on_prog)
            with JOBS_LOCK:
                JOBS[job_id].update({"state": "completed", "progress_pct": 100, "message": "Completed", "result": res, "logs": res.get("api_logs", [])[-25:]})
                _persist_job_state(job_id, JOBS[job_id])
        except Exception as exc:
            with JOBS_LOCK:
                JOBS[job_id].update({"state": "failed", "progress_pct": 100, "message": str(exc), "error": str(exc)})
                _persist_job_state(job_id, JOBS[job_id])
        finally:
            if scope_tok is not None:
                reset_cloud_user_scope(scope_tok)

    threading.Thread(target=worker, daemon=True).start()
    return {"ok": True, "job_id": job_id, "run_id": run_id}


@app.get("/api/stage2/job/{job_id}")
def get_job_status(job_id: str, request: Request) -> dict[str, Any]:
    job = _load_job_state(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if cloud_auth.is_cloud_mode():
        u = getattr(request.state, "cloud_user", None)
        owner = job.get("owner_uid")
        if u and u.get("role") != "admin" and owner is not None and int(owner) != int(u["id"]):
            raise HTTPException(status_code=403, detail="Access denied to another user's MIDAS job.")
    return job


@app.post("/api/stage2/job/{job_id}/cancel")
def cancel_job_status(job_id: str, request: Request) -> dict[str, Any]:
    job = _load_job_state(job_id)
    if not job:
        return {"ok": True, "state": "cancelled"}
    if cloud_auth.is_cloud_mode():
        u = getattr(request.state, "cloud_user", None)
        owner = job.get("owner_uid")
        if u and u.get("role") != "admin" and owner is not None and int(owner) != int(u["id"]):
            raise HTTPException(status_code=403, detail="Access denied to another user's MIDAS job.")
    if job.get("state") in ("queued", "running"):
        job["state"] = "failed"
        job["progress_pct"] = 100
        job["message"] = "Cancelled by user."
        job["error"] = "Cancelled by user."
        with JOBS_LOCK:
            if job_id in JOBS:
                JOBS[job_id].update(job)
        _persist_job_state(job_id, job)
    return {"ok": True, "state": job.get("state")}


def _check_run_access(run_id: str, request: Request) -> None:
    if not cloud_auth.is_cloud_mode():
        return
    u = getattr(request.state, "cloud_user", None)
    if not u:
        raise HTTPException(status_code=401, detail="Sign in required.")
    if u.get("role") == "admin":
        return
    if str(run_id).startswith(f"u{u['id']}_"):
        return
    if project_workspace.user_can_access_midas_run(str(u.get("email") or ""), run_id):
        return
    raise HTTPException(status_code=403, detail="Access denied to another user's MIDAS run.")


@app.get("/api/runs")
def list_runs(request: Request) -> dict[str, Any]:
    cloud_u = getattr(request.state, "cloud_user", None) if cloud_auth.is_cloud_mode() else None
    uid_prefix = f"u{cloud_u['id']}_" if (cloud_u and cloud_u.get("role") != "admin") else ""
    items: list[dict[str, Any]] = []
    for d in sorted(RUNS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not d.is_dir():
            continue
        if uid_prefix and not d.name.startswith(uid_prefix):
            continue
        sp = d / "run_summary.json"
        if not sp.exists():
            continue
        try:
            data = json.loads(sp.read_text(encoding="utf-8"))
            fs = data.get("final_spec", {})
            sm = data.get("final_summary", {})
            items.append({
                "run_id": data.get("run_id", d.name),
                "timestamp": data.get("timestamp", ""),
                "project_name": fs.get("project_name", d.name),
                "bridge_type": fs.get("bridge_type", ""),
                "L_eff_m": fs.get("L_eff_m", 0),
                "all_pass": sm.get("all_pass", False),
                "worst_dc": sm.get("worst_dc", 0),
            })
        except Exception:
            continue
    return {"runs": items[:30]}


@app.get("/api/runs/{run_id}")
def get_run_detail(run_id: str, request: Request) -> dict[str, Any]:
    _check_run_access(run_id, request)
    sp = _safe_run_dir(run_id) / "run_summary.json"
    if not sp.exists():
        raise HTTPException(status_code=404, detail="Run not found")
    return json.loads(sp.read_text(encoding="utf-8"))


@app.get("/api/runs/{run_id}/download-cim-zip")
def download_cim_zip(run_id: str, request: Request) -> StreamingResponse:
    _check_run_access(run_id, request)
    rdir = _safe_run_dir(run_id)
    pdir = rdir / "cim_v210_pack"
    if not pdir.exists():
        raise HTTPException(status_code=404, detail="CIM V210 pack not found")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(pdir.rglob("*")):
            if f.is_file():
                zf.write(f, arcname=f"cim_v210_pack/{f.relative_to(pdir)}")
        rep = rdir / "IRC_Verification_Report.html"
        if rep.exists():
            zf.write(rep, arcname=rep.name)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{run_id}_MIDAS_CIM_V210_Pack.zip"'},
    )


def _require_local_desktop_client(request: Request) -> None:
    """Lock local Windows desktop actions (Explorer / CIM / CAD-ID launch) for remote/cloud browsers (K-58/K-72)."""
    if cloud_auth.is_cloud_mode():
        raise HTTPException(
            status_code=403,
            detail="Server system settings are protected in Cloud VPS mode. Use '🔌 My MIDAS' for your MIDAS key.",
        )
    client_host = (request.client.host if request.client else "") or ""
    host_hdr = (request.headers.get("host") or "").lower().split(":")[0].strip("[]")
    forwarded = bool(
        request.headers.get("cf-connecting-ip")
        or request.headers.get("cf-ray")
        or request.headers.get("x-forwarded-for")
    )
    local_client = client_host in ("127.0.0.1", "::1", "localhost", "testclient")
    local_host = host_hdr in ("127.0.0.1", "::1", "localhost", "testserver", "")
    if forwarded or not local_client or not local_host:
        raise HTTPException(
            status_code=403,
            detail="Local desktop action is locked for remote browser sessions. Please use the browser Download buttons instead.",
        )


@app.post("/api/system/open-folder")
def api_open_folder(req: SystemPathRequest, request: Request) -> dict[str, Any]:
    _require_local_desktop_client(request)
    try:
        return open_project_subpath(req.path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/system/launch-cim")
def api_launch_cim(request: Request) -> dict[str, Any]:
    _require_local_desktop_client(request)
    return launch_desktop_app("cim_v210")


@app.post("/api/system/launch-cad-id")
def api_launch_cad_id(request: Request) -> dict[str, Any]:
    _require_local_desktop_client(request)
    return launch_desktop_app("cad_infra_design")


@app.post("/api/copilot/chat")
def api_copilot_chat(req: CopilotChatRequest) -> dict[str, Any]:
    try:
        return handle_copilot_chat(req)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/copilot/stream")
def api_copilot_stream(req: CopilotChatRequest) -> StreamingResponse:
    return StreamingResponse(
        stream_copilot_chat(req),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/ai/super-instructions")
def api_get_super_instructions() -> dict[str, Any]:
    return kb_index.get_super_instructions()


@app.post("/api/ai/super-instructions")
def api_save_super_instructions(req: SuperInstructionUpdateRequest) -> dict[str, Any]:
    try:
        return kb_index.save_super_instruction(req.scope, req.content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/kb/stats")
def api_kb_stats() -> dict[str, Any]:
    return kb_index.get_stats()


@app.get("/api/kb/documents")
def api_kb_documents(category: str | None = None) -> dict[str, Any]:
    return {"documents": kb_index.list_documents(category=category)}


@app.get("/api/kb/documents/{doc_id}")
def api_kb_document_detail(doc_id: str) -> dict[str, Any]:
    doc = kb_index.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Knowledge document not found")
    return doc


@app.delete("/api/kb/documents/{doc_id}")
def api_kb_document_delete(doc_id: str) -> dict[str, Any]:
    try:
        return kb_index.delete_document(doc_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/kb/search")
def api_kb_search(q: str = "", top_k: int = 8, category: str | None = None) -> dict[str, Any]:
    return {"query": q, "hits": kb_index.search(q, top_k=top_k, category=category)}


@app.post("/api/kb/add-note")
def api_kb_add_note(req: KBNoteRequest) -> dict[str, Any]:
    try:
        return kb_index.ingest_note(
            title=req.title,
            content=req.content,
            category=req.category,
            code_ref=req.code_ref,
            tags=req.tags,
            added_by="user",
            request_id=req.request_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/kb/upload")
async def api_kb_upload(
    file: UploadFile = File(...),
    title: str = Form(""),
    category: str = Form("User Reference"),
    code_ref: str = Form(""),
    tags: str = Form(""),
    request_id: str = Form(""),
) -> dict[str, Any]:
    raw = await file.read()
    if len(raw) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 20 MB limit")
    try:
        return kb_index.ingest_uploaded_file(
            filename=file.filename or "document.txt",
            raw=raw,
            title=title,
            category=category,
            code_ref=code_ref,
            tags=tags,
            request_id=request_id or None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/kb/reindex")
def api_kb_reindex() -> dict[str, Any]:
    return kb_index.ensure_seeded(force_reindex=True)


@app.get("/api/kb/requests")
def api_kb_requests(status: str | None = None) -> dict[str, Any]:
    return {"requests": kb_index.list_requests(status=status)}


@app.post("/api/kb/requests/{req_id}/status")
def api_kb_request_status(req_id: str, req: KBGapStatusRequest) -> dict[str, Any]:
    try:
        return kb_index.update_request_status(req_id, status=req.status, resolved_doc_id=req.resolved_doc_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# =============================================================================
# 3D REBAR TEMPLATE STUDIO, SEPARATE AI REBAR ARCHITECT & 2D AUTOCAD R2018 DXF
# =============================================================================
@app.get("/api/rebar-studio/catalog")
def api_rebar_studio_catalog() -> dict[str, Any]:
    return {"ok": True, "components": REBAR_STUDIO_COMPONENTS}


@app.get("/api/rebar-studio/builtin-catalog")
def api_rebar_studio_builtin_catalog(
    studio_comp: str = "",
    bridge_comp: str = "",
    primary_only: bool = False,
) -> dict[str, Any]:
    from app.rebar_builtin_catalog import (
        LEGACY_TEMPLATE_ALIASES,
        get_all_builtin_templates,
        get_builtins_for_bridge_comp,
        get_builtins_for_studio_comp,
    )
    if studio_comp:
        items = get_builtins_for_studio_comp(studio_comp)
    elif bridge_comp:
        items = get_builtins_for_bridge_comp(bridge_comp)
    else:
        items = get_all_builtin_templates()
    if primary_only:
        items = [t for t in items if str(t.get("uiVisibility") or "") == "primary_default"]
    return {
        "ok": True,
        "count": len(items),
        "primary_only": bool(primary_only),
        "templates": items,
        "legacy_aliases": LEGACY_TEMPLATE_ALIASES,
    }


@app.get("/api/rebar-studio/templates")
def api_get_rebar_templates() -> dict[str, Any]:
    return rebar_template_store.get_store_snapshot()


@app.post("/api/rebar-studio/templates")
def api_save_rebar_template(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        tpl = payload.get("template") if isinstance(payload.get("template"), dict) else payload
        set_def = bool(payload.get("set_as_default", False))
        return rebar_template_store.upsert_custom_template(tpl, set_as_default=set_def)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/rebar-studio/templates/{tpl_id}")
def api_delete_rebar_template(tpl_id: str) -> dict[str, Any]:
    try:
        return rebar_template_store.delete_custom_template(tpl_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/defaults")
def api_set_rebar_default_template(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        comp = str(payload.get("component") or "").strip()
        tid = str(payload.get("template_id") or "").strip()
        return rebar_template_store.set_default_template(comp, tid)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/compute")
def api_rebar_studio_compute(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        res = build_component_gfc_and_3d(payload)
        return {k: v for k, v in res.items() if k not in ("dxf_text", "groups_3d")}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/segment-ast-check")
def api_rebar_studio_segment_ast_check(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.segment_ast_checker import evaluate_studio_segment_ast
        return evaluate_studio_segment_ast(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/auto-optimize")
def api_rebar_studio_auto_optimize(payload: dict[str, Any]) -> dict[str, Any]:
    """Return reviewable Template / Bar-Dia / Spacing options from MIDAS NX segments (proposal-only by default!)."""
    try:
        from app.rebar_auto_optimizer import optimize_component_economical_rebar
        return _forward_rebar_fos_call(optimize_component_economical_rebar, payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/apply-option")
def api_rebar_studio_apply_option(payload: dict[str, Any]) -> dict[str, Any]:
    """Explicitly apply an engineer-chosen Template / Bar-Dia / Spacing option (53 standard templates stay untouched!)."""
    try:
        from app.rebar_auto_optimizer import apply_rebar_option
        return apply_rebar_option(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/auto-optimize-bridge")
def api_rebar_studio_auto_optimize_bridge(payload: dict[str, Any]) -> dict[str, Any]:
    """Auto-optimize all applicable bridge RCC components from active MIDAS Civil NX run (standard templates untouched!)."""
    try:
        from app.rebar_auto_optimizer import optimize_bridge_rebar_from_midas
        return _forward_rebar_fos_call(optimize_bridge_rebar_from_midas, payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/rebar-studio/auto-optimized/{component}")
def api_rebar_studio_clear_auto_optimized(component: str) -> dict[str, Any]:
    """Revert auto-optimized overlay for one component (or 'all') back to pure standard built-in template."""
    try:
        from app.rebar_template_store import clear_auto_optimized_template
        return clear_auto_optimized_template(component)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/bar-decision-board")
def api_rebar_studio_bar_decision_board(payload: dict[str, Any]) -> dict[str, Any]:
    """One-place all-components bar-by-bar More/Less Steel Decision Board (v6.54.0 — K-175)."""
    try:
        from app.bar_steel_decision_engine import build_bridge_bar_decision_board
        return _forward_rebar_fos_call(build_bridge_bar_decision_board, payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/apply-bar-decision")
def api_rebar_studio_apply_bar_decision(payload: dict[str, Any]) -> dict[str, Any]:
    """Apply one or more engineer-approved bar dia/spacing changes into non-destructive overlay (v6.54.0 — K-175)."""
    try:
        from app.bar_steel_decision_engine import apply_bar_decisions
        return apply_bar_decisions(payload or {})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/export-complete-3d-lsp-zip")
def api_rebar_studio_export_complete_3d_lsp_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export Complete Multi-Component Pure 3D `.LSP` Template Pack (.ZIP) for the active bridge (v6.54.0 — K-175)."""
    try:
        from app.bar_steel_decision_engine import export_complete_3d_lsp_pack_zip
        raw_zip, zip_name, _ = export_complete_3d_lsp_pack_zip(payload or {})
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{zip_name}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/import-complete-3d-lsp-zip")
def api_rebar_studio_import_complete_3d_lsp_zip(payload: dict[str, Any]) -> dict[str, Any]:
    """Import Complete Multi-Component Pure 3D `.LSP` Template Pack (.ZIP or single .LSP) (v6.54.0 — K-175)."""
    try:
        from app.bar_steel_decision_engine import import_complete_3d_lsp_pack_zip
        return import_complete_3d_lsp_pack_zip(payload or {})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/preview-bar-change")
def api_rebar_studio_preview_bar_change(payload: dict[str, Any]) -> dict[str, Any]:
    """Preview + live re-check an engineer's MANUAL bar change (dia / count-size / both) with IRC code warnings (v6.55.0 - K-176)."""
    try:
        from app.bar_steel_decision_engine import preview_bar_change
        return _forward_rebar_fos_call(preview_bar_change, payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# K-177: MIDAS CIVIL NX DIRECT IRC:112 Ast_req PRIMARY VETTING SOURCE ENDPOINTS
# =============================================================================
@app.get("/api/midas/design-ast")
def api_midas_design_ast_status() -> dict[str, Any]:
    """Return current MIDAS Civil NX direct IRC:112 Ast_req store status."""
    from app.midas_ast_source import get_midas_ast_summary
    return {"ok": True, **get_midas_ast_summary()}


@app.post("/api/midas/import-design-ast")
def api_midas_import_design_ast(payload: dict[str, Any]) -> dict[str, Any]:
    """Import MIDAS Civil NX RC/PSC Design Result Table (.csv / .xlsx / .json) as Primary Vetting Ast_req (K-177)."""
    try:
        import base64 as _b64
        from app.midas_ast_source import parse_midas_design_ast_upload

        fname = str((payload or {}).get("filename") or "midas_design_ast.csv")
        bt = str((payload or {}).get("bridge_type") or "")
        if (payload or {}).get("content_b64"):
            raw = _b64.b64decode(str(payload["content_b64"]))
        elif (payload or {}).get("content_text") is not None:
            raw = str(payload["content_text"]).encode("utf-8")
        else:
            raise ValueError("Provide 'content_b64' or 'content_text'.")
        return parse_midas_design_ast_upload(fname, raw, bridge_type=bt)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/midas/design-ast")
def api_midas_clear_design_ast() -> dict[str, Any]:
    """Clear uploaded MIDAS Civil NX Design Ast_req store (returns to Preliminary IRC:112 fallback)."""
    from app.midas_ast_source import clear_midas_ast_store
    return {"ok": True, "store": clear_midas_ast_store()}


# =============================================================================
# K-181: PAIRED 3D + 2–3 PARAMETRIC 2D COMPONENT TEMPLATE BUNDLE ENDPOINTS
# =============================================================================
@app.get("/api/template-bundles")
def api_list_template_bundles(component: str | None = None, component_id: str | None = None) -> dict[str, Any]:
    """List all Paired 3D + 2–3 Parametric 2D Component Template Bundles (K-181)."""
    from app.component_template_bundle import list_component_bundles
    return list_component_bundles(component_id=component or component_id)


@app.post("/api/template-bundles/save")
def api_save_template_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    """Create or update a Paired 3D + 2–3 Parametric 2D Component Bundle (K-181)."""
    try:
        from app.component_template_bundle import save_component_bundle
        return save_component_bundle(payload or {})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/template-bundles/active")
def api_set_active_template_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    """Pin an active paired bundle for a bridge component."""
    try:
        from app.component_template_bundle import set_active_bundle
        comp_id = str((payload or {}).get("component_id") or "").strip()
        bundle_id = str((payload or {}).get("bundle_id") or "").strip()
        return set_active_bundle(comp_id, bundle_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/template-bundles/import")
def api_import_template_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    """Import a Paired 3D + 2D Component Bundle (.json or .zip) (K-181)."""
    try:
        import base64 as _b64
        from app.component_template_bundle import import_component_bundle_bytes

        fname = str((payload or {}).get("filename") or "bundle.json")
        if (payload or {}).get("content_b64"):
            raw = _b64.b64decode(str(payload["content_b64"]))
        elif (payload or {}).get("content_text") is not None:
            raw = str(payload["content_text"]).encode("utf-8")
        else:
            raise ValueError("Provide 'content_b64' or 'content_text'.")
        return import_component_bundle_bytes(fname, raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/template-bundles/{bundle_id}/export-zip")
def api_export_template_bundle_zip(bundle_id: str) -> StreamingResponse:
    """Export complete Paired 3D + 2–3 2D Component Bundle as .ZIP (K-181)."""
    try:
        from app.component_template_bundle import export_component_bundle_zip
        raw_zip, fname = export_component_bundle_zip(bundle_id)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


_SERVER_LOG = logging.getLogger("design_line.server")


def _strip_check_extra_fos(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Ensure Report / BOQ / GAD / Handover / MIDAS routes NEVER accept or pass `check_extra_fos`."""
    req = dict(payload or {})
    req.pop("check_extra_fos", None)
    if isinstance(req.get("P"), dict) and "check_extra_fos" in req["P"]:
        p_copy = dict(req["P"])
        p_copy.pop("check_extra_fos", None)
        req["P"] = p_copy
    if isinstance(req.get("options"), dict) and "check_extra_fos" in req["options"]:
        opt_copy = dict(req["options"])
        opt_copy.pop("check_extra_fos", None)
        req["options"] = opt_copy
    return req


def _forward_rebar_fos_call(fn: Any, payload: dict[str, Any] | None) -> Any:
    """Pass per-component `check_extra_fos` dict cleanly from request JSON into Rebar Studio checker/optimizer functions."""
    req = dict(payload or {})
    fos_raw = req.get("check_extra_fos")
    if fos_raw is None and isinstance(req.get("options"), dict):
        fos_raw = req["options"].get("check_extra_fos")
    if isinstance(fos_raw, dict):
        clean_map: dict[str, dict[str, float]] = {}
        for comp_k, comp_v in fos_raw.items():
            if not isinstance(comp_k, str) or not isinstance(comp_v, dict):
                continue
            entry: dict[str, float] = {}
            for kind_k, kind_v in comp_v.items():
                try:
                    fv = float(kind_v)
                    if fv == fv:  # non-NaN
                        entry[str(kind_k)] = max(1.0, min(2.0, round(fv, 2)))
                except (TypeError, ValueError):
                    pass
            if entry:
                clean_map[comp_k.strip()] = entry
        req["check_extra_fos"] = clean_map
    elif fos_raw is not None:
        req.pop("check_extra_fos", None)
    try:
        sig = inspect.signature(fn)
        if "check_extra_fos" in sig.parameters and isinstance(req.get("check_extra_fos"), dict):
            return fn(req, check_extra_fos=req["check_extra_fos"])
    except Exception:
        pass
    return fn(req)


def _summarize_bridge_from_payload(payload: dict[str, Any] | None) -> str:
    """Build a concise, human+AI readable bridge spec string for DXF `$CUSTOMPROPERTY` & sidecars."""
    if not isinstance(payload, dict) or not payload:
        return ""
    try:
        from app.bridge_drawing_manifest import build_bridge_drawing_manifest

        app_P = payload.get("P") if isinstance(payload.get("P"), dict) else {}
        app_res = payload.get("res") if isinstance(payload.get("res"), dict) else {}
        geo3d = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else None
        shapes = payload.get("component_shapes") if isinstance(payload.get("component_shapes"), dict) else None
        if app_P or app_res or geo3d:
            man = build_bridge_drawing_manifest(
                app_P=app_P, app_res=app_res, geometry_3d=geo3d, component_shapes=shapes,
            )
            n_sp = int(man.get("n_spans") or 1)
            spans = man.get("span_specs") or []
            is_mixed = bool(man.get("is_mixed_superstructure"))
            if is_mixed and spans:
                sp_desc = " + ".join(f"{float(s['span_m']):g}m {s['family_label']}" for s in spans[:6])
                head = f"{n_sp}-Span Mixed ({sp_desc})"
            elif spans:
                head = f"{n_sp}-Span ({float(spans[0]['span_m']):g}m {spans[0]['family_label']})"
            else:
                head = f"{n_sp}-Span Bridge"
            parts = [head]
            w_val = app_P.get("W") or app_P.get("deckW")
            if w_val:
                try:
                    parts.append(f"W={float(w_val):g}m")
                except Exception:
                    pass
            sp_prof = man.get("support_profiles") or {}
            p_profs = sp_prof.get("pier_profiles") or sp_prof.get("abutment_profiles") or []
            if p_profs:
                fk = str(p_profs[0].get("found_kind") or "")
                pdia = float(p_profs[0].get("pile_dia_mm") or 0.0)
                if fk == "pile" and pdia > 0:
                    parts.append(f"Pile Dia {pdia / 1000.0:g}m")
                elif fk:
                    parts.append(f"Fnd={fk.upper()}")
            return ", ".join(parts)
    except Exception:
        pass
    P = payload.get("P") if isinstance(payload.get("P"), dict) else payload
    btype = str(P.get("type") or P.get("bridgeType") or P.get("preset_id") or "").strip()
    tot = P.get("total") or P.get("span") or P.get("span_m")
    w = P.get("W") or P.get("deckW") or P.get("width_m")
    bits = [b for b in (btype.upper() if btype else "", f"L={tot}m" if tot else "", f"W={w}m" if w else "") if b]
    return ", ".join(bits)


def _parametric_snapshot_from_payload(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(payload, dict) or not payload:
        return None
    snap: dict[str, Any] = {}
    for k in ("P", "component_shapes", "shape_cfg", "gad_components", "params", "sheet_id", "component"):
        if payload.get(k) is not None:
            snap[k] = payload[k]
    return snap or None


def _safe_enrich_dxf_file(
    dxf_path: str | Path | None,
    *,
    sheet_id: str = "",
    generator: str = "",
    payload: dict[str, Any] | None = None,
    write_sidecars: bool = True,
) -> dict[str, Any] | None:
    """Crash-safe K-259 DXF enrichment for on-disk `.dxf` exports (never breaks a download!)."""
    if not dxf_path:
        return None
    try:
        fp = Path(dxf_path)
        if not fp.is_file():
            return None
        from app.dxf_ai_explainer import enrich_dxf_for_ai

        return enrich_dxf_for_ai(
            fp,
            sheet_id=sheet_id or fp.stem,
            generator=generator,
            bridge_summary=_summarize_bridge_from_payload(payload),
            parametric_inputs=_parametric_snapshot_from_payload(payload),
            write_sidecars=write_sidecars,
            save_dxf=True,
        )
    except Exception as exc:
        _SERVER_LOG.warning("DXF AI enrichment skipped for %s: %s", dxf_path, exc)
        return None


def _safe_enrich_dxf_bytes(
    raw_bytes: bytes,
    *,
    filename: str = "drawing.dxf",
    sheet_id: str = "",
    generator: str = "",
    payload: dict[str, Any] | None = None,
) -> bytes:
    """Crash-safe K-259 DXF enrichment for streaming in-memory `.dxf` downloads."""
    if not raw_bytes:
        return raw_bytes
    try:
        from app.dxf_ai_explainer import enrich_dxf_bytes_for_ai

        enriched, _ = enrich_dxf_bytes_for_ai(
            raw_bytes,
            filename=filename,
            sheet_id=sheet_id or Path(filename or "drawing.dxf").stem,
            generator=generator,
            bridge_summary=_summarize_bridge_from_payload(payload),
            parametric_inputs=_parametric_snapshot_from_payload(payload),
        )
        return enriched
    except Exception as exc:
        _SERVER_LOG.warning("DXF bytes AI enrichment skipped for %s: %s", filename, exc)
        return raw_bytes


def _safe_enrich_zip_file(zip_path: str | Path | None, *, payload: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Crash-safe K-259 ZIP enrichment adding enriched DXFs + sidecars + master index."""
    if not zip_path:
        return None
    try:
        zp = Path(zip_path)
        if not zp.is_file():
            return None
        from app.dxf_ai_explainer import bundle_ai_guides_into_zip

        return bundle_ai_guides_into_zip(
            zp,
            bridge_summary=_summarize_bridge_from_payload(payload),
            parametric_inputs=_parametric_snapshot_from_payload(payload),
        )
    except Exception as exc:
        _SERVER_LOG.warning("ZIP AI guide bundling skipped for %s: %s", zip_path, exc)
        return None


def _safe_enrich_zip_bytes(
    raw_zip: bytes,
    *,
    zip_filename: str = "Bridge_CAD_Pack.zip",
    payload: dict[str, Any] | None = None,
) -> bytes:
    """Crash-safe K-259 ZIP enrichment for streaming in-memory `.zip` downloads."""
    if not raw_zip:
        return raw_zip
    try:
        from app.dxf_ai_explainer import bundle_ai_guides_into_zip_bytes

        enriched, _ = bundle_ai_guides_into_zip_bytes(
            raw_zip,
            zip_filename=zip_filename,
            bridge_summary=_summarize_bridge_from_payload(payload),
            parametric_inputs=_parametric_snapshot_from_payload(payload),
        )
        return enriched
    except Exception as exc:
        _SERVER_LOG.warning("ZIP bytes AI guide bundling skipped for %s: %s", zip_filename, exc)
        return raw_zip


def _resolve_allowed_dxf_path(raw_path: str) -> Path:
    """Validate and resolve a requested DXF path strictly within `GENERATED_GFC_DIR` or `RUNS_DIR`."""
    s = str(raw_path or "").strip()
    if not s:
        raise HTTPException(status_code=400, detail="dxf_path is empty.")
    # Strip query string (e.g. `/gfc-sheets/StdGAD_.../SH01.dxf?t=123`)
    s = s.split("?", 1)[0].strip()
    if ".." in Path(s).parts:
        raise HTTPException(status_code=400, detail="Path traversal is not permitted.")

    cand: Path
    if s.startswith("/gfc-sheets/"):
        cand = GENERATED_GFC_DIR / s[len("/gfc-sheets/"):].lstrip("/\\")
    elif s.startswith("/runs/"):
        cand = RUNS_DIR / s[len("/runs/"):].lstrip("/\\")
    else:
        p0 = Path(s)
        if p0.is_absolute():
            cand = p0
        else:
            c_gfc = GENERATED_GFC_DIR / s.lstrip("/\\")
            cand = c_gfc if c_gfc.is_file() else (RUNS_DIR / s.lstrip("/\\"))

    try:
        resolved = cand.resolve()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid dxf_path: {exc}")

    allowed_roots = (GENERATED_GFC_DIR.resolve(), RUNS_DIR.resolve())
    if not any(root in resolved.parents for root in allowed_roots):
        raise HTTPException(status_code=403, detail="Access denied: dxf_path must lie inside generated_gfc_sheets or runs directory.")
    if resolved.suffix.lower() != ".dxf":
        raise HTTPException(status_code=400, detail="Only .dxf files are supported.")
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail=f"DXF file not found: {resolved.name}")
    return resolved


def _extract_export_overrides(p: dict[str, Any]) -> dict[str, Any]:
    """Extract overrides + live `component_shapes`/`shape_cfg`, `geometry_3d` & `rebar_cfgs` uniformly across all export routes."""
    ov = dict(p.get("overrides")) if isinstance(p.get("overrides"), dict) else {}
    if isinstance(p.get("component_shapes"), dict):
        ov["component_shapes"] = p["component_shapes"]
    elif isinstance(p.get("shape_cfg"), dict):
        ov["component_shapes"] = p["shape_cfg"]
    if isinstance(p.get("geometry_3d"), dict):
        ov["geometry_3d"] = p["geometry_3d"]
    if isinstance(p.get("rebar_cfgs"), dict):
        ov["rebar_cfgs"] = p["rebar_cfgs"]
    return ov


@app.post("/api/template-bundles/{bundle_id}/render-live-2d")
def api_render_bundle_live_2d(bundle_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Render one Paired 2D Sheet using LIVE 3D concrete & rebar parameters (100% auto-sync)."""
    try:
        from app.component_template_bundle import render_bundle_sheet_live_sync
        p = payload or {}
        shp = p.get("component_shapes") if isinstance(p.get("component_shapes"), dict) else (p.get("shape_cfg") if isinstance(p.get("shape_cfg"), dict) else None)
        return render_bundle_sheet_live_sync(
            bundle_id=bundle_id,
            sheet_id=str(p.get("sheet_id") or "SH1"),
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            P=p.get("P") if isinstance(p.get("P"), dict) else None,
            res=p.get("res") if isinstance(p.get("res"), dict) else None,
            active_template_id=str(p.get("active_template_id") or "") or None,
            shape_cfg=shp,
            geometry_3d=p.get("geometry_3d") if isinstance(p.get("geometry_3d"), dict) else None,
            rebar_cfgs=p.get("rebar_cfgs") if isinstance(p.get("rebar_cfgs"), dict) else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/template-bundles/{bundle_id}")
def api_delete_template_bundle(bundle_id: str) -> dict[str, Any]:
    """Delete a user-created Paired Component Bundle."""
    try:
        from app.component_template_bundle import delete_component_bundle
        return delete_component_bundle(bundle_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# K-185..K-192: COMPONENT #1 (PSC L-GIRDER) 100% VARIABLE-DRIVEN NATIVE AUTOCAD ENGINE
# =============================================================================
@app.post("/api/components/psci_girder/bar-registry")
def api_psc_lgirder_bar_registry(payload: dict[str, Any]) -> dict[str, Any]:
    """Return live 29-Bar Master Bar Registry (K-186 + K-188 + K-192) computed directly from App state."""
    try:
        from app.component_template_bundle import get_psc_lgirder_live_registry
        p = payload or {}
        return get_psc_lgirder_live_registry(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/psci_girder/export-sheet-dxf")
def api_psc_lgirder_export_sheet_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D Model DXF) directly from live App variables."""
    try:
        from app.component_template_bundle import export_psc_lgirder_single_dxf
        p = payload or {}
        raw, fname = export_psc_lgirder_single_dxf(
            sheet_id=str(p.get("sheet_id") or "01_L_Girder_Concrete_Dimensions"),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="psc_l_girder_parametric", payload=p)
        return StreamingResponse(
            io.BytesIO(raw),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/psci_girder/export-native-zip")
def api_psc_lgirder_export_native_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export complete 100% variable-driven 3D Model DXF + 4 Named 2D Native AutoCAD DXFs + 29-Bar Registry (.ZIP)."""
    try:
        from app.component_template_bundle import export_psc_lgirder_native_pack_zip
        p = payload or {}
        raw_zip, fname, _summary = export_psc_lgirder_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# K-200: COMPONENT #2 (PSC CROSS GIRDER & DIAPHRAGM) 100% VARIABLE-DRIVEN NATIVE CAD ENGINE
# =============================================================================
@app.post("/api/components/cross_girder/bar-registry")
def api_cross_girder_bar_registry(payload: dict[str, Any]) -> dict[str, Any]:
    """Return live 26-Bar Master Bar Registry (End Cross Girder + Intermediate Diaphragm — K-200)."""
    try:
        from app.component_template_bundle import get_cross_girder_live_registry
        p = payload or {}
        return get_cross_girder_live_registry(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/cross_girder/export-sheet-dxf")
def api_cross_girder_export_sheet_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D BIM DXF) for Cross Girder & Diaphragm."""
    try:
        from app.component_template_bundle import export_cross_girder_single_dxf
        p = payload or {}
        raw, fname = export_cross_girder_single_dxf(
            sheet_id=str(p.get("sheet_id") or "02_End_Cross_Girder_Reinforcement_Details"),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="psc_cross_girder_parametric", payload=p)
        return StreamingResponse(
            io.BytesIO(raw),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/cross_girder/export-native-zip")
def api_cross_girder_export_native_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export complete 100% variable-driven 3D Model DXF + 3 Named 2D Native AutoCAD DXFs + 26-Bar Registry (.ZIP)."""
    try:
        from app.component_template_bundle import export_cross_girder_native_pack_zip
        p = payload or {}
        raw_zip, fname, _summary = export_cross_girder_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# K-201: COMPONENT #3 (PSC DECK SLAB & CRASH BARRIER) 100% VARIABLE-DRIVEN NATIVE CAD ENGINE
# =============================================================================
@app.post("/api/components/solid_slab/bar-registry")
def api_solid_slab_bar_registry(payload: dict[str, Any]) -> dict[str, Any]:
    """Return live 14-Bar Master Bar Registry (Cast-in-Situ RCC Deck Slab & Crash Barrier — K-201)."""
    try:
        from app.component_template_bundle import get_deck_slab_live_registry
        p = payload or {}
        return get_deck_slab_live_registry(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/solid_slab/export-sheet-dxf")
def api_solid_slab_export_sheet_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D BIM DXF) for Deck Slab & Crash Barrier."""
    try:
        from app.component_template_bundle import export_deck_slab_single_dxf
        p = payload or {}
        raw, fname = export_deck_slab_single_dxf(
            sheet_id=str(p.get("sheet_id") or "02_Deck_Slab_Reinforcement_Details"),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="psc_deck_slab_parametric", payload=p)
        return StreamingResponse(
            io.BytesIO(raw),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/solid_slab/export-native-zip")
def api_solid_slab_export_native_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export complete 100% variable-driven 3D Model DXF + 2 Named 2D Native AutoCAD DXFs + 14-Bar Registry (.ZIP)."""
    try:
        from app.component_template_bundle import export_deck_slab_native_pack_zip
        p = payload or {}
        raw_zip, fname, _summary = export_deck_slab_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/psc_superstructure/export-full-pack-zip")
def api_psc_superstructure_export_full_pack_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export Complete Unified PSC Superstructure Pack: 3×3D BIM DXFs + 9×2D Native AutoCAD DXFs + 69-Bar Combined BBS CSV (.ZIP)."""
    try:
        from app.component_template_bundle import export_complete_psc_superstructure_zip
        p = payload or {}
        raw_zip, fname, _summary = export_complete_psc_superstructure_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# K-203/K-204: COMPONENT #4 (PSC ABUTMENT, RETURN WALL, OPEN RAFT & STOPPERS) NATIVE CAD ENGINE
# =============================================================================
@app.post("/api/components/abutment/bar-registry")
def api_abutment_bar_registry(payload: dict[str, Any]) -> dict[str, Any]:
    """Return live 55-Bar Master Bar Registry (PSC Abutment, Dirt Wall, Solid Return Wall, Open Raft & Stoppers)."""
    try:
        from app.component_template_bundle import get_abutment_live_registry
        p = payload or {}
        return get_abutment_live_registry(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/abutment/export-sheet-dxf")
def api_abutment_export_sheet_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """Export one live Named 2D Native AutoCAD R2018 DXF (or 3D BIM DXF) for Component #4 Abutment."""
    try:
        from app.component_template_bundle import export_abutment_single_dxf
        p = payload or {}
        raw, fname = export_abutment_single_dxf(
            sheet_id=str(p.get("sheet_id") or "01_Abutment_Concrete_Dimensions_and_Stoppers"),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            rebar_cfgs=p.get("rebar_cfgs") if isinstance(p.get("rebar_cfgs"), dict) else None,
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="psc_abutment_parametric", payload=p)
        return StreamingResponse(
            io.BytesIO(raw),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/abutment/export-native-zip")
def api_abutment_export_native_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export complete 100% variable-driven 3D Model DXF + 3 Named 2D Native AutoCAD DXFs + 55-Bar Registry (.ZIP)."""
    try:
        from app.component_template_bundle import export_abutment_native_pack_zip
        p = payload or {}
        raw_zip, fname, _summary = export_abutment_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
            rebar_cfgs=p.get("rebar_cfgs") if isinstance(p.get("rebar_cfgs"), dict) else None,
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# K-205: COMPONENT #5 (PSC BRIDGE COMPLETE GAD SH-1/SH-2 & SPHERICAL BEARING FORCES) + 15-SHEET MASTER PACK
# =============================================================================
@app.post("/api/components/psc_gad_bearings/bar-registry")
def api_psc_gad_bearings_registry(payload: dict[str, Any]) -> dict[str, Any]:
    """Return live Full-Bridge GAD & Spherical Bearing Force Schedule (IRC:83 Part-IV)."""
    try:
        from app.component_template_bundle import get_gad_bearing_live_registry
        p = payload or {}
        return get_gad_bearing_live_registry(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            overrides=_extract_export_overrides(p),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/psc_gad_bearings/export-sheet-dxf")
def api_psc_gad_bearings_export_sheet_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """Export one live Named GAD / Bearing 2D Native AutoCAD R2018 DXF (or Complete 3D Assembly DXF)."""
    try:
        from app.component_template_bundle import export_gad_bearing_single_dxf
        p = payload or {}
        raw, fname = export_gad_bearing_single_dxf(
            sheet_id=str(p.get("sheet_id") or "01_Bridge_GAD_Elevation_Plan_and_Girder_Sections"),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            overrides=_extract_export_overrides(p),
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="psc_gad_bearing_parametric", payload=p)
        return StreamingResponse(
            io.BytesIO(raw),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/psc_gad_bearings/export-native-zip")
def api_psc_gad_bearings_export_native_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export complete Component #5 Pack: Full 3D Bridge Assembly DXF + 3 Named GAD & Bearing 2D DXFs + Force Schedule (.ZIP)."""
    try:
        from app.component_template_bundle import export_gad_bearing_native_pack_zip
        p = payload or {}
        raw_zip, fname, _summary = export_gad_bearing_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/psc_complete_bridge/export-15sheet-pack-zip")
def api_psc_complete_bridge_export_15sheet_zip(payload: dict[str, Any]) -> StreamingResponse:
    """Export ONE Master Consultant Submission Pack: ALL 5 Components (5×3D BIM + ALL 15 Named 2D AutoCAD R2018 DXFs + 124-Bar BBS CSV + Bearing Force Schedule)."""
    try:
        from app.component_template_bundle import export_complete_15sheet_psc_bridge_zip
        p = _strip_check_extra_fos(payload)
        raw_cov_15 = p.get("cover_map") if isinstance(p.get("cover_map"), dict) else (p.get("cover") if isinstance(p.get("cover"), dict) else None)
        raw_zip, fname, _summary = export_complete_15sheet_psc_bridge_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_cover=raw_cov_15,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/psc_complete_bridge/rebar-3d-cages")
def api_psc_complete_bridge_rebar_3d_cages(payload: dict[str, Any]) -> dict[str, Any]:
    """K-214: Return ALL 4 PSC I-Girder Bridge 100% 2D-matched 3D rebar cages (124/124 marks + PT1 + CB1/CB2) in one batch for Full-Bridge 3D Viewer."""
    try:
        from app.component_template_bundle import get_psc_complete_bridge_3d_rebar_cages
        p = payload or {}
        shp = p.get("component_shapes") if isinstance(p.get("component_shapes"), dict) else (p.get("shape_cfg") if isinstance(p.get("shape_cfg"), dict) else None)
        return get_psc_complete_bridge_3d_rebar_cages(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            shape_cfg=shp,
            active_template_ids=p.get("active_template_ids") if isinstance(p.get("active_template_ids"), dict) else None,
            geometry_3d=p.get("geometry_3d") if isinstance(p.get("geometry_3d"), dict) else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/{comp_id}/rebar-3d-cage")
def api_component_native_rebar_3d_cage(comp_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """K-214: Return exact 100% 2D-matched 3D rebar cage polylines for a single shape-compatible PSC component (Rebar Studio 3D)."""
    try:
        from app.component_template_bundle import get_component_native_3d_rebar_cage
        p = payload or {}
        shp = p.get("component_shapes") if isinstance(p.get("component_shapes"), dict) else (p.get("shape_cfg") if isinstance(p.get("shape_cfg"), dict) else None)
        return get_component_native_3d_rebar_cage(
            comp_id=comp_id,
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            active_template_id=str(p.get("active_template_id") or "").strip() or None,
            shape_cfg=shp,
            variant=str(p.get("variant") or "").strip() or None,
            include_footing=bool(p.get("include_footing", True)),
            include_crash_barrier=bool(p.get("include_crash_barrier", True)),
            geometry_3d=p.get("geometry_3d") if isinstance(p.get("geometry_3d"), dict) else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/composite_steel_girder/bar-registry")
def api_composite_steel_bar_registry(payload: dict[str, Any]) -> dict[str, Any]:
    """K-218: Return live Composite Steel Plate Girder Fabrication & 18-Mark Deck Slab Rebar Registry."""
    try:
        from app.component_template_bundle import get_composite_steel_live_registry
        p = payload or {}
        return get_composite_steel_live_registry(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/composite_steel_girder/export-sheet-dxf")
def api_composite_steel_export_sheet_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """K-218: Export one live Composite Steel Plate Girder Native AutoCAD R2018 DXF sheet."""
    try:
        from app.component_template_bundle import export_composite_steel_single_dxf
        p = payload or {}
        raw, fname = export_composite_steel_single_dxf(
            sheet_id=str(p.get("sheet_id") or "01_Composite_Bridge_GAD_Elevation_Plan_and_Sections"),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="composite_steel_girder_parametric", payload=p)
        return StreamingResponse(io.BytesIO(raw), media_type="application/dxf", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/composite_steel_girder/export-native-zip")
def api_composite_steel_export_native_zip(payload: dict[str, Any]) -> StreamingResponse:
    """K-218: Export all 3 Composite Steel Girder Superstructure Native AutoCAD R2018 DXFs + Registry (.ZIP)."""
    try:
        from app.component_template_bundle import export_composite_steel_native_pack_zip
        p = payload or {}
        raw_zip, fname, _s = export_composite_steel_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(io.BytesIO(raw_zip), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/composite_steel_complete_bridge/export-master-pack-zip")
def api_composite_steel_complete_bridge_export_zip(payload: dict[str, Any]) -> StreamingResponse:
    """K-218: Export Complete Composite Steel Plate Girder Bridge Master Pack (Superstructure + Shared Pile/Open Abutment + Shared Wall Pier)."""
    try:
        from app.component_template_bundle import export_complete_composite_steel_bridge_zip
        p = _strip_check_extra_fos(payload)
        raw_zip, fname, _s = export_complete_composite_steel_bridge_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(io.BytesIO(raw_zip), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/tbeam_3g/bar-registry")
def api_tbeam_bar_registry(payload: dict[str, Any]) -> dict[str, Any]:
    """K-217: Return live RCC Bulb-T Girder, Cross Girder & Deck Slab Master Bar Registry."""
    try:
        from app.component_template_bundle import get_tbeam_live_registry
        p = payload or {}
        return get_tbeam_live_registry(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/tbeam_3g/export-sheet-dxf")
def api_tbeam_export_sheet_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """K-217: Export one live RCC T-Girder Superstructure Native AutoCAD R2018 DXF sheet."""
    try:
        from app.component_template_bundle import export_tbeam_single_dxf
        p = payload or {}
        raw, fname = export_tbeam_single_dxf(
            sheet_id=str(p.get("sheet_id") or "01_TGirder_GAD_and_Concrete_Dimensions"),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="tbeam_girder_parametric", payload=p)
        return StreamingResponse(io.BytesIO(raw), media_type="application/dxf", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/tbeam_3g/export-native-zip")
def api_tbeam_export_native_zip(payload: dict[str, Any]) -> StreamingResponse:
    """K-217: Export all 4 RCC T-Girder Superstructure Native AutoCAD R2018 DXFs + Registry (.ZIP)."""
    try:
        from app.component_template_bundle import export_tbeam_native_pack_zip
        p = payload or {}
        raw_zip, fname, _summary = export_tbeam_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_layers=p.get("layers") if isinstance(p.get("layers"), list) else None,
            live_cover=float(p["cover"]) if p.get("cover") is not None else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(io.BytesIO(raw_zip), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/tbeam_complete_bridge/export-master-pack-zip")
def api_tbeam_complete_bridge_export_zip(payload: dict[str, Any]) -> StreamingResponse:
    """K-217: Export Complete RCC T-Girder Bridge Pack (Superstructure + Elastomeric Bearing + Shared Pile/Open Abutment + Shared Wall Pier)."""
    try:
        from app.component_template_bundle import export_complete_tbeam_bridge_zip
        p = _strip_check_extra_fos(payload)
        raw_zip, fname, _summary = export_complete_tbeam_bridge_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(io.BytesIO(raw_zip), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/mixed_bridge/export-master-pack-zip")
def api_mixed_bridge_complete_export_zip(payload: dict[str, Any]) -> StreamingResponse:
    """v6.93.0: Export Manifest-Driven Mixed-Superstructure Complete Bridge Master Pack (.ZIP) with K-259 AI DXF Guides."""
    try:
        from app.component_template_bundle import export_complete_mixed_bridge_zip
        p = _strip_check_extra_fos(payload)
        raw_cov = p.get("cover_map") if isinstance(p.get("cover_map"), dict) else (p.get("cover") if isinstance(p.get("cover"), (dict, int, float)) else None)
        raw_zip, fname, _summary = export_complete_mixed_bridge_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            live_cover=raw_cov,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(io.BytesIO(raw_zip), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/elastomeric_bearing/export-sheet-dxf")
def api_elastomeric_bearing_export_dxf(payload: dict[str, Any]) -> StreamingResponse:
    try:
        from app.component_template_bundle import export_elastomeric_bearing_single_dxf
        p = payload or {}
        raw, fname = export_elastomeric_bearing_single_dxf(
            sheet_id=str(p.get("sheet_id") or ""),
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            overrides=_extract_export_overrides(p),
        )
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=str(p.get("sheet_id") or ""), generator="elastomeric_bearing_parametric", payload=p)
        return StreamingResponse(io.BytesIO(raw), media_type="application/dxf", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/elastomeric_bearing/export-native-zip")
def api_elastomeric_bearing_export_zip(payload: dict[str, Any]) -> StreamingResponse:
    try:
        from app.component_template_bundle import export_elastomeric_bearing_native_pack_zip
        p = payload or {}
        raw_zip, fname, _s = export_elastomeric_bearing_native_pack_zip(
            app_P=p.get("P") if isinstance(p.get("P"), dict) else None,
            app_res=p.get("res") if isinstance(p.get("res"), dict) else None,
            live_params=p.get("params") if isinstance(p.get("params"), dict) else None,
            overrides=_extract_export_overrides(p),
            include_white_pdfs=bool(p.get("include_white_pdfs", False)),
        )
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(io.BytesIO(raw_zip), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/{sub_comp}/export-sheet-dxf")
def api_shared_substructure_export_dxf(sub_comp: str, payload: dict[str, Any]) -> StreamingResponse:
    """K-217: Shared Pile Abutment (`pile_abutment`) & Shared Pile+Cutwater Wall/Circ Pier (`pile_pier`/`pier_rect`/`pier_circ`/`pier_cap`/`pile_cap`) DXF export."""
    try:
        from app.component_template_bundle import (
            _map_abutment_sheet_id_for_pile,
            _map_pier_sheet_id_for_pile,
            export_pile_abutment_single_dxf,
            export_pile_pier_single_dxf,
        )
        p = payload or {}
        sid = str(p.get("sheet_id") or "")
        app_P = p.get("P") if isinstance(p.get("P"), dict) else None
        app_res = p.get("res") if isinstance(p.get("res"), dict) else None
        live_params = p.get("params") if isinstance(p.get("params"), dict) else None
        live_layers = p.get("layers") if isinstance(p.get("layers"), list) else None
        live_cover = float(p["cover"]) if p.get("cover") is not None else None
        rebar_cfgs = p.get("rebar_cfgs") if isinstance(p.get("rebar_cfgs"), dict) else None
        overrides = _extract_export_overrides(p)
        if sub_comp == "pile_abutment" or (sub_comp == "pile_cap" and "abutment" in sid.lower()):
            mapped_sid = _map_abutment_sheet_id_for_pile(sid)
            raw, fname = export_pile_abutment_single_dxf(
                mapped_sid, app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
                live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
            )
            gen_name = "pile_abutment_parametric"
        elif sub_comp in ("pile_pier", "pier_rect", "pier_circ", "pier_cap", "pile_cap"):
            mapped_sid = _map_pier_sheet_id_for_pile(sid, comp_id=sub_comp)
            raw, fname = export_pile_pier_single_dxf(
                mapped_sid, app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
                live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs, comp_id=sub_comp,
            )
            gen_name = "pile_pier_parametric"
        else:
            raise ValueError(f"Unsupported shared component DXF export: {sub_comp}")
        raw = _safe_enrich_dxf_bytes(raw, filename=fname, sheet_id=sid or sub_comp, generator=gen_name, payload=p)
        return StreamingResponse(io.BytesIO(raw), media_type="application/dxf", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/{sub_comp}/export-native-zip")
def api_shared_substructure_export_zip(sub_comp: str, payload: dict[str, Any]) -> StreamingResponse:
    """K-217: Shared Pile Abutment (`pile_abutment`) & Shared Pile+Cutwater Wall/Circ Pier (`pile_pier`/`pier_rect`/`pier_circ`/`pier_cap`/`pile_cap`) ZIP export."""
    try:
        from app.component_template_bundle import (
            export_pile_abutment_native_pack_zip,
            export_pile_pier_native_pack_zip,
        )
        p = payload or {}
        app_P = p.get("P") if isinstance(p.get("P"), dict) else None
        app_res = p.get("res") if isinstance(p.get("res"), dict) else None
        live_params = p.get("params") if isinstance(p.get("params"), dict) else None
        live_layers = p.get("layers") if isinstance(p.get("layers"), list) else None
        live_cover = float(p["cover"]) if p.get("cover") is not None else None
        rebar_cfgs = p.get("rebar_cfgs") if isinstance(p.get("rebar_cfgs"), dict) else None
        overrides = _extract_export_overrides(p)
        inc_pdf = bool(p.get("include_white_pdfs", False))
        if sub_comp == "pile_abutment":
            raw_zip, fname, _s = export_pile_abutment_native_pack_zip(
                app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
                include_white_pdfs=inc_pdf, live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
            )
        elif sub_comp in ("pile_pier", "pier_rect", "pier_circ", "pier_cap", "pile_cap"):
            raw_zip, fname, _s = export_pile_pier_native_pack_zip(
                app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
                include_white_pdfs=inc_pdf, live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
            )
        else:
            raise ValueError(f"Unsupported shared component ZIP export: {sub_comp}")
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=fname, payload=p)
        return StreamingResponse(io.BytesIO(raw_zip), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/components/{comp_id}/export-sheet-pdf")
def api_native_component_export_sheet_pdf(comp_id: str, payload: dict[str, Any]) -> StreamingResponse:
    """Export ANY Native AutoCAD R2018 Sheet (PSC + RCC T-Girder + Shared Pile Abutment/Pier + Elastomeric Bearing) as a crisp A1 Vector White .PDF."""
    try:
        import tempfile
        from app.component_template_bundle import (
            _map_abutment_sheet_id_for_pile,
            _map_pier_sheet_id_for_pile,
            export_abutment_single_dxf,
            export_composite_steel_single_dxf,
            export_cross_girder_single_dxf,
            export_deck_slab_single_dxf,
            export_elastomeric_bearing_single_dxf,
            export_gad_bearing_single_dxf,
            export_pile_abutment_single_dxf,
            export_pile_pier_single_dxf,
            export_psc_lgirder_single_dxf,
            export_tbeam_single_dxf,
        )
        from app.components.psc_l_girder_parametric import render_dxf_white_png_and_pdf

        p = payload or {}
        app_P = p.get("P") if isinstance(p.get("P"), dict) else None
        app_res = p.get("res") if isinstance(p.get("res"), dict) else None
        live_params = p.get("params") if isinstance(p.get("params"), dict) else None
        live_layers = p.get("layers") if isinstance(p.get("layers"), list) else None
        live_cover = float(p["cover"]) if p.get("cover") is not None else None
        rebar_cfgs = p.get("rebar_cfgs") if isinstance(p.get("rebar_cfgs"), dict) else None
        overrides = _extract_export_overrides(p)
        sid = str(p.get("sheet_id") or "")

        if comp_id == "composite_steel_girder":
            raw_dxf, dxf_name = export_composite_steel_single_dxf(
                sheet_id=sid or "02_Composite_Steel_Girder_Elevation_Splices_and_Bracing",
                app_P=app_P, app_res=app_res, live_params=live_params, live_layers=live_layers, live_cover=live_cover, overrides=overrides,
            )
        elif comp_id == "tbeam_3g":
            raw_dxf, dxf_name = export_tbeam_single_dxf(
                sheet_id=sid or "02_TGirder_Longitudinal_Rebar_and_Sections",
                app_P=app_P, app_res=app_res, live_params=live_params, live_layers=live_layers, live_cover=live_cover, overrides=overrides,
            )
        elif comp_id == "elastomeric_bearing":
            raw_dxf, dxf_name = export_elastomeric_bearing_single_dxf(
                sheet_id=sid, app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
            )
        elif comp_id == "pile_abutment" or (comp_id == "pile_cap" and "abutment" in sid.lower()):
            mapped_sid = _map_abutment_sheet_id_for_pile(sid)
            raw_dxf, dxf_name = export_pile_abutment_single_dxf(
                sheet_id=mapped_sid,
                app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
                live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs,
            )
        elif comp_id in ("pile_pier", "pier_rect", "pier_circ", "pier_cap", "pile_cap"):
            mapped_sid = _map_pier_sheet_id_for_pile(sid, comp_id=comp_id)
            raw_dxf, dxf_name = export_pile_pier_single_dxf(
                sheet_id=mapped_sid,
                app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
                live_layers=live_layers, live_cover=live_cover, rebar_cfgs=rebar_cfgs, comp_id=comp_id,
            )
        elif comp_id == "psci_girder":
            raw_dxf, dxf_name = export_psc_lgirder_single_dxf(
                sheet_id=sid or "02_L_Girder_Reinforcement_Details",
                app_P=app_P, app_res=app_res, live_params=live_params, live_layers=live_layers, live_cover=live_cover, overrides=overrides,
            )
        elif comp_id == "cross_girder":
            raw_dxf, dxf_name = export_cross_girder_single_dxf(
                sheet_id=sid or "02_End_Cross_Girder_Reinforcement_Details",
                app_P=app_P, app_res=app_res, live_params=live_params, live_layers=live_layers, live_cover=live_cover, overrides=overrides,
            )
        elif comp_id == "solid_slab":
            raw_dxf, dxf_name = export_deck_slab_single_dxf(
                sheet_id=sid or "02_Deck_Slab_Reinforcement_Details",
                app_P=app_P, app_res=app_res, live_params=live_params, live_layers=live_layers, live_cover=live_cover, overrides=overrides,
            )
        elif comp_id == "abutment":
            raw_dxf, dxf_name = export_abutment_single_dxf(
                sheet_id=sid or "02_Abutment_Footing_Shaft_Cap_and_DirtWall_Rebar",
                app_P=app_P, app_res=app_res, live_params=live_params, live_layers=live_layers, live_cover=live_cover,
                overrides=overrides, rebar_cfgs=rebar_cfgs,
            )
        elif comp_id == "psc_gad_bearings":
            raw_dxf, dxf_name = export_gad_bearing_single_dxf(
                sheet_id=sid or "01_Bridge_GAD_Elevation_Plan_and_Girder_Sections",
                app_P=app_P, app_res=app_res, live_params=live_params, overrides=overrides,
            )
        else:
            raise ValueError(f"Unsupported native PDF component: {comp_id}")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            dxf_p = td_p / (dxf_name or f"{sid or comp_id}.dxf")
            png_p = td_p / "sheet.png"
            pdf_p = td_p / f"{dxf_p.stem}.pdf"
            dxf_p.write_bytes(raw_dxf)
            render_dxf_white_png_and_pdf(dxf_p, png_p, pdf_p)
            pdf_bytes = pdf_p.read_bytes()
            pdf_name = pdf_p.name

        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{pdf_name}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/raw-views-ai-compose")
def api_stage3_raw_views_ai_compose(payload: dict[str, Any]) -> dict[str, Any]:
    """Dedicated drawing-composer AI: plain-language request -> DRAWING_SPEC -> final raw-view DXF (v6.55.2 - K-176.2)."""
    try:
        from app.raw_views_ai_composer import compose_from_request
        req = _strip_check_extra_fos(payload)
        req["out_dir"] = GENERATED_GFC_DIR
        res = compose_from_request(req)
        ts = int(time.time() * 1000)
        r0 = res.get("result") or {}
        if r0.get("dxf_filename"):
            dxf_fp = GENERATED_GFC_DIR / str(r0["dxf_filename"])
            if _safe_enrich_dxf_file(dxf_fp, generator="raw_views_ai_composer", payload=req, write_sidecars=True):
                r0["ai_guide_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_guide.json?t={ts}"
                r0["ai_readme_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_edit_readme.md?t={ts}"
        for key in ("dxf_filename", "png_filename", "pdf_filename", "manifest_filename"):
            if r0.get(key):
                r0[key.replace("_filename", "_url")] = f"/gfc-sheets/{r0[key]}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/export-raw-3d-views-dxf")
def api_stage3_export_raw_3d_views_dxf(payload: dict[str, Any]) -> dict[str, Any]:
    """Export ALL raw 3D->2D orthographic + section views (plan / top / elevation / sections) of the ACTUAL 3D concrete into ONE DXF + view manifest (v6.55.0 - K-176)."""
    try:
        from app.bridge_3d_raw_views_exporter import export_raw_3d_views_dxf
        req = _strip_check_extra_fos(payload)
        res = export_raw_3d_views_dxf(req, out_dir=GENERATED_GFC_DIR, dpi=int(req.get("dpi") or 150))
        ts = int(time.time() * 1000)
        if res.get("dxf_filename"):
            dxf_fp = GENERATED_GFC_DIR / str(res["dxf_filename"])
            if _safe_enrich_dxf_file(dxf_fp, generator="bridge_3d_raw_views_exporter", payload=req, write_sidecars=True):
                res["ai_guide_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_guide.json?t={ts}"
                res["ai_readme_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_edit_readme.md?t={ts}"
        for key in ("dxf_filename", "png_filename", "pdf_filename", "manifest_filename"):
            if res.get(key):
                res[key.replace("_filename", "_url")] = f"/gfc-sheets/{res[key]}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/export-dxf")
def api_rebar_studio_export_dxf(payload: dict[str, Any]) -> StreamingResponse:
    try:
        from app.rebar_2d_gfc_dxf import build_synced_2d_multiview_dxf
        res = build_synced_2d_multiview_dxf(payload)
        cid = res["component"]
        fname = f"{cid}_2d_multiview_gfc_rebar_and_bbs.dxf"
        raw = _safe_enrich_dxf_bytes(
            res["dxf_text"].encode("utf-8"),
            filename=fname,
            sheet_id=f"{cid}_2d_gfc",
            generator="rebar_2d_gfc_dxf",
            payload=payload,
        )
        return StreamingResponse(
            io.BytesIO(raw),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/export-3d-dxf")
def api_rebar_studio_export_3d_dxf(payload: dict[str, Any]) -> StreamingResponse:
    try:
        res = build_component_gfc_and_3d(payload)
        cid = res["component"]
        fname = f"{cid}_3d_wireframe_rebar.dxf"
        raw = _safe_enrich_dxf_bytes(
            export_3d_wireframe_dxf(res).encode("utf-8"),
            filename=fname,
            sheet_id=f"{cid}_3d_rebar",
            generator="rebar_studio_engine_3d",
            payload=payload,
        )
        return StreamingResponse(
            io.BytesIO(raw),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/export-all-zip")
def api_rebar_studio_export_all_zip(payload: dict[str, Any] | None = None) -> StreamingResponse:
    try:
        zname = "Smart_Bridge_All_13_Components_GFC_DXF_and_BBS.zip"
        raw_zip = export_all_8_components_zip((payload or {}).get("overrides"))
        raw_zip = _safe_enrich_zip_bytes(raw_zip, zip_filename=zname, payload=payload)
        return StreamingResponse(
            io.BytesIO(raw_zip),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{zname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/import-lsp")
def api_rebar_studio_import_lsp(payload: dict[str, Any]) -> dict[str, Any]:
    """Import a Pure 3D Component Shape + 3D Rebar AutoLISP (`.lsp`) template for ANY of the 13 components (Zero 2D!)."""
    try:
        from app.rebar_3d_template_lsp import parse_imported_3d_template_lsp
        lsp_text = str(payload.get("lsp_text") or payload.get("content") or "")
        fb_comp = str(payload.get("component") or payload.get("activeComp") or "abutment")
        fname = str(payload.get("filename") or f"3D_TEMPLATE_{fb_comp.upper()}.lsp")
        save_custom = payload.get("save_as_custom", True) is not False
        set_def = bool(payload.get("set_as_default", False))
        parsed = parse_imported_3d_template_lsp(lsp_text, filename=fname, fallback_comp=fb_comp)
        tpl = parsed["template"]
        if payload.get("custom_name"):
            tpl["name"] = str(payload["custom_name"]).strip()
        store_snap = None
        if save_custom:
            store_snap = rebar_template_store.upsert_custom_template(tpl, set_as_default=set_def)
        parsed["store"] = store_snap
        return parsed
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/export-lsp")
def api_rebar_studio_export_lsp(payload: dict[str, Any]) -> StreamingResponse:
    """Export 100% Pure 3D Component Concrete Shape + 3D Rebar AutoLISP (`DL-3D-TEMPLATE-LSP-2.0`, 1:1 mm, Zero 2D!)."""
    try:
        from app.rebar_3d_template_lsp import generate_component_3d_template_lsp
        cid = str((payload or {}).get("component") or (payload or {}).get("activeComp") or "abutment").strip().lower()
        lsp_str = generate_component_3d_template_lsp(payload or {})
        fname = f"3D_TEMPLATE_{cid.upper()}.lsp"
        return StreamingResponse(
            io.BytesIO(lsp_str.encode("utf-8")),
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/export-sd-dxf")
def api_rebar_studio_export_sd_dxf(payload: dict[str, Any]) -> StreamingResponse:
    """Export 21-layer ACI-colored AutoCAD R2018 `.dxf` compiled directly from the parametric `.lsp` (all 13 components)."""
    try:
        from app.rebar_autolisp_engine import render_component_lsp_bundle
        cid = str((payload or {}).get("component") or (payload or {}).get("activeComp") or "psci_girder").strip().lower()
        res = render_component_lsp_bundle(payload or {}, theme="dark", include_pdf=False)
        if cid == "psci_girder":
            sp_m = round(float(((payload or {}).get("params") or {}).get("span", 44500)) / 1000.0, 1)
            fname = f"REINFORCEMENT_DETAILS_{sp_m}m_PSC_L_GIRDER_21LAYER.dxf"
        else:
            fname = f"REINFORCEMENT_DETAILS_{cid.upper()}_21LAYER.dxf"
        raw_dxf = _safe_enrich_dxf_bytes(
            res["dxf_bytes"],
            filename=fname,
            sheet_id=cid,
            generator="rebar_autolisp_engine",
            payload=payload,
        )
        return StreamingResponse(
            io.BytesIO(raw_dxf),
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/export-sd-pdf")
def api_rebar_studio_export_sd_pdf(payload: dict[str, Any]) -> StreamingResponse:
    """Export A1 Vector PDF compiled directly from the 21-layer parametric `.lsp` (all 13 components)."""
    try:
        from app.rebar_autolisp_engine import render_component_lsp_bundle
        cid = str((payload or {}).get("component") or (payload or {}).get("activeComp") or "psci_girder").strip().lower()
        theme = str((payload or {}).get("theme") or "dark")
        res = render_component_lsp_bundle(payload or {}, theme=theme, include_pdf=True)
        if cid == "psci_girder":
            sp_m = round(float(((payload or {}).get("params") or {}).get("span", 44500)) / 1000.0, 1)
            fname = f"REINFORCEMENT_DETAILS_{sp_m}m_PSC_L_GIRDER_{theme.upper()}.pdf"
        else:
            fname = f"REINFORCEMENT_DETAILS_{cid.upper()}_{theme.upper()}.pdf"
        return StreamingResponse(
            io.BytesIO(res["pdf_bytes"]),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-studio/psci-sd-svg")
def api_rebar_studio_psci_sd_svg(payload: dict[str, Any]) -> dict[str, Any]:
    """Render live 21-layer colored AutoLISP SD `<svg>` (< 15 ms) for ANY of the 13 bridge components."""
    try:
        from app.rebar_autolisp_engine import render_component_lsp_bundle
        theme = str((payload or {}).get("theme") or "dark")
        res = render_component_lsp_bundle(payload or {}, theme=theme, include_pdf=False)
        return {"ok": True, "component": res["component"], "svg": res["svg_text"], "audit": res["audit"]}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/psci-autolisp-pack")
def api_stage3_psci_autolisp_pack(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate Stage-3 MIDAS/Template-synced `.lsp` + 21-layer `.dxf` + `.pdf` for active PSC I-Girder bridge."""
    try:
        from app.parametric_gfc_context import extract_unified_gfc_context
        from app.rebar_autolisp_engine import build_psci_lsp_payload_from_gfc_ctx, render_component_lsp_bundle

        ctx = extract_unified_gfc_context(payload or {})
        lsp_payload = build_psci_lsp_payload_from_gfc_ctx(ctx)
        theme = str((payload or {}).get("theme") or "dark")
        res = render_component_lsp_bundle(lsp_payload, theme=theme, include_pdf=True)
        ts = int(time.time() * 1000)
        len_tag = f"{int(round(ctx.spans_mm[0] / 1000.0))}m"
        stem = f"PSC_L_GIRDER_SD_{len_tag}"
        lsp_p = GENERATED_GFC_DIR / f"{stem}.lsp"
        dxf_p = GENERATED_GFC_DIR / f"{stem}_21LAYER.dxf"
        pdf_p = GENERATED_GFC_DIR / f"{stem}_{theme.upper()}.pdf"
        lsp_p.write_text(res["lsp_text"], encoding="utf-8")
        dxf_p.write_bytes(res["dxf_bytes"])
        _safe_enrich_dxf_file(dxf_p, sheet_id=stem, generator="rebar_autolisp_engine", payload=payload, write_sidecars=True)
        pdf_p.write_bytes(res["pdf_bytes"])
        return {
            "ok": True,
            "template_used": lsp_payload["templateName"],
            "params": lsp_payload["params"],
            "audit": res["audit"],
            "svg": res["svg_text"],
            "lsp_url": f"/gfc-sheets/{lsp_p.name}?t={ts}",
            "dxf_url": f"/gfc-sheets/{dxf_p.name}?t={ts}",
            "pdf_url": f"/gfc-sheets/{pdf_p.name}?t={ts}",
            "lsp_filename": lsp_p.name,
            "dxf_filename": dxf_p.name,
            "pdf_filename": pdf_p.name,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/bridge-autolisp-pack")
def api_stage3_bridge_autolisp_pack(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate 21-layer Colored AutoLISP Shop Drawings (`.lsp` + `.dxf` + `.pdf` + `<svg>`) for ALL 12 bridge families (`K-125`)."""
    try:
        from app.parametric_gfc_context import extract_unified_gfc_context
        from app.rebar_autolisp_engine import build_all_bridge_lsp_payloads_from_gfc_ctx, render_component_lsp_bundle

        ctx = extract_unified_gfc_context(payload or {})
        all_pls = build_all_bridge_lsp_payloads_from_gfc_ctx(ctx)
        if not all_pls:
            raise ValueError("No active reinforcement components found for current bridge.")

        want_comp = str((payload or {}).get("component") or "").strip().lower()
        sel_pl = next((pl for pl in all_pls if pl["component"] == want_comp), all_pls[0])
        theme = str((payload or {}).get("theme") or "dark")
        want_pdf = bool((payload or {}).get("include_pdf", True))
        export_zip = bool((payload or {}).get("export_all_zip", False))

        res = render_component_lsp_bundle(sel_pl, theme=theme, include_pdf=want_pdf)
        ts = int(time.time() * 1000)
        btype_tag = str(ctx.bridge_type or "bridge").upper()
        len_tag = f"{int(round(ctx.spans_mm[0] / 1000.0))}m"
        stem = f"{btype_tag}_{sel_pl['file_stem']}_{len_tag}"

        lsp_p = GENERATED_GFC_DIR / f"{stem}.lsp"
        dxf_p = GENERATED_GFC_DIR / f"{stem}_21LAYER.dxf"
        lsp_p.write_text(res["lsp_text"], encoding="utf-8")
        dxf_p.write_bytes(res["dxf_bytes"])
        _safe_enrich_dxf_file(dxf_p, sheet_id=stem, generator="rebar_autolisp_engine", payload=payload, write_sidecars=True)
        pdf_url = ""
        pdf_fname = ""
        if want_pdf and res.get("pdf_bytes"):
            pdf_p = GENERATED_GFC_DIR / f"{stem}_{theme.upper()}.pdf"
            pdf_p.write_bytes(res["pdf_bytes"])
            pdf_url = f"/gfc-sheets/{pdf_p.name}?t={ts}"
            pdf_fname = pdf_p.name

        zip_url = ""
        zip_fname = ""
        if export_zip:
            zip_fname = f"All_Component_AutoLISP_SD_{btype_tag}_{len_tag}.zip"
            zip_p = GENERATED_GFC_DIR / zip_fname
            with zipfile.ZipFile(zip_p, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for pl_item in all_pls:
                    r_item = render_component_lsp_bundle(pl_item, theme=theme, include_pdf=True)
                    st_i = f"{btype_tag}_{pl_item['file_stem']}_{len_tag}"
                    zf.writestr(f"{st_i}.lsp", r_item["lsp_text"].encode("utf-8"))
                    zf.writestr(f"{st_i}_21LAYER.dxf", r_item["dxf_bytes"])
                    if r_item.get("pdf_bytes"):
                        zf.writestr(f"{st_i}_{theme.upper()}.pdf", r_item["pdf_bytes"])
            _safe_enrich_zip_file(zip_p, payload=payload)
            zip_url = f"/gfc-sheets/{zip_fname}?t={ts}"

        return {
            "ok": True,
            "bridge_type": ctx.bridge_type,
            "selected_component": sel_pl["component"],
            "selected_label": sel_pl["label"],
            "template_used": sel_pl["templateName"],
            "active_components": [
                {
                    "component": pl["component"],
                    "label": pl["label"],
                    "file_stem": pl["file_stem"],
                    "template_name": pl["templateName"],
                }
                for pl in all_pls
            ],
            "audit": res["audit"],
            "svg": res["svg_text"],
            "lsp_url": f"/gfc-sheets/{lsp_p.name}?t={ts}",
            "dxf_url": f"/gfc-sheets/{dxf_p.name}?t={ts}",
            "pdf_url": pdf_url,
            "zip_url": zip_url,
            "lsp_filename": lsp_p.name,
            "dxf_filename": dxf_p.name,
            "pdf_filename": pdf_fname,
            "zip_filename": zip_fname,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/modular-lsp-pack")
def api_stage3_modular_lsp_pack(payload: dict[str, Any]) -> dict[str, Any]:
    """K-139 (v6.39.0): 3-Tier Modular Consultant AutoLISP Suite (Superstructure / Substructure / GAD & Foundation).

    payload: normal GFC payload + optional ``sheet_id`` (render one sheet), ``theme`` (white|light|dark),
    ``export_all_zip`` (bool).
    """
    try:
        from app.parametric_gfc_context import extract_unified_gfc_context
        from app import psc_15sheet_modular_lsp as mlsp

        p_in = payload or {}
        ctx = extract_unified_gfc_context(p_in)
        pack = mlsp.build_modular_lsp_pack(ctx)
        theme = str(p_in.get("theme") or "white")
        ts = int(time.time() * 1000)
        btype_tag = str(ctx.bridge_type or "bridge").upper()
        len_tag = f"{int(round(ctx.spans_mm[0] / 1000.0))}m"
        want = str(p_in.get("sheet_id") or "").strip()
        sel = next((e for e in pack if e["id"] == want), pack[0])
        res = mlsp.render_pack_entry(sel, ctx, theme=theme, include_pdf=True)
        stem = f"{btype_tag}_{len_tag}_{sel['id']}_{sel['file_stem']}"
        lsp_p = GENERATED_GFC_DIR / f"{stem}.lsp"
        dxf_p = GENERATED_GFC_DIR / f"{stem}.dxf"
        pdf_p = GENERATED_GFC_DIR / f"{stem}_{theme.upper()}.pdf"
        lsp_p.write_text(res["lsp_text"], encoding="utf-8")
        dxf_p.write_bytes(res["dxf_bytes"])
        _safe_enrich_dxf_file(dxf_p, sheet_id=stem, generator="psc_15sheet_modular_lsp", payload=p_in, write_sidecars=True)
        if res.get("pdf_bytes"):
            pdf_p.write_bytes(res["pdf_bytes"])
        zip_url = zip_fname = ""
        if bool(p_in.get("export_all_zip", False)):
            zip_fname = f"3Tier_Modular_AutoLISP_Pack_{btype_tag}_{len_tag}.zip"
            zip_p_mod = GENERATED_GFC_DIR / zip_fname
            zip_p_mod.write_bytes(mlsp.build_pack_zip(ctx, theme=theme, pack=pack))
            _safe_enrich_zip_file(zip_p_mod, payload=p_in)
            zip_url = f"/gfc-sheets/{zip_fname}?t={ts}"
        return {
            "ok": True,
            "bridge_type": ctx.bridge_type,
            "geometry_basis": mlsp.geometry_basis(ctx),
            "pack": mlsp.public_manifest(pack),
            "selected": {k: v for k, v in sel.items() if k != "payload"},
            "audit": res["audit"],
            "svg": res["svg_text"],
            "lsp_url": f"/gfc-sheets/{lsp_p.name}?t={ts}",
            "dxf_url": f"/gfc-sheets/{dxf_p.name}?t={ts}",
            "pdf_url": f"/gfc-sheets/{pdf_p.name}?t={ts}" if res.get("pdf_bytes") else "",
            "zip_url": zip_url,
            "lsp_filename": lsp_p.name,
            "dxf_filename": dxf_p.name,
            "pdf_filename": pdf_p.name if res.get("pdf_bytes") else "",
            "zip_filename": zip_fname,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-ai/suggest")
def api_rebar_ai_suggest(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return handle_rebar_ai_suggest(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/rebar-ai/stream")
def api_rebar_ai_stream(payload: dict[str, Any]) -> StreamingResponse:
    return StreamingResponse(
        stream_rebar_ai_suggest(payload),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/stage3/gfc-catalog")
def api_stage3_gfc_catalog() -> dict[str, Any]:
    return {"ok": True, "sheets": GFC_SHEET_CATALOG}


@app.get("/api/stage3/cad-settings")
def api_get_stage3_cad_settings() -> dict[str, Any]:
    from app.cad_2d_settings import CAD_2D_PRESETS, DEFAULT_CAD_2D_SETTINGS
    from app.user_settings import load_cad_2d_settings

    return {
        "ok": True,
        "settings": load_cad_2d_settings(),
        "defaults": DEFAULT_CAD_2D_SETTINGS,
        "presets": {
            k: {"label": v["label"], "desc": v["desc"], "overrides": v["overrides"]}
            for k, v in CAD_2D_PRESETS.items()
        },
    }


@app.post("/api/stage3/cad-settings")
def api_save_stage3_cad_settings(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.user_settings import save_cad_2d_settings

        patch = payload.get("settings") if isinstance(payload.get("settings"), dict) else payload
        replace_all = bool(payload.get("reset_defaults", False))
        saved = save_cad_2d_settings({} if replace_all else patch, replace_all=replace_all)
        return {"ok": True, "settings": saved}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/settings/component-shapes")
def api_get_component_shape_settings() -> dict[str, Any]:
    from app.component_shape_settings import COMPONENT_SHAPE_PRESETS, DEFAULT_COMPONENT_SHAPES
    from app.user_settings import load_component_shape_settings

    return {
        "ok": True,
        "settings": load_component_shape_settings(),
        "defaults": DEFAULT_COMPONENT_SHAPES,
        "presets": {
            k: {"label": v["label"], "desc": v["desc"], "overrides": v["overrides"]}
            for k, v in COMPONENT_SHAPE_PRESETS.items()
        },
    }


@app.post("/api/settings/component-shapes")
def api_save_component_shape_settings(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.component_shape_settings import DEFAULT_COMPONENT_SHAPES, normalize_component_shape_settings
        from app.user_settings import save_component_shape_settings

        patch = payload.get("settings") if isinstance(payload.get("settings"), dict) else payload
        replace_all = bool(payload.get("reset_defaults", False))
        if cloud_auth.is_cloud_mode():
            # Cloud multi-user sessions keep per-user shape defaults in browser localStorage; normalize & echo cleanly
            norm = dict(DEFAULT_COMPONENT_SHAPES) if replace_all else normalize_component_shape_settings(patch)
            return {"ok": True, "settings": norm, "persisted": "browser"}
        saved = save_component_shape_settings({} if replace_all else patch, replace_all=replace_all)
        return {"ok": True, "settings": saved, "persisted": "disk"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/stage3/slicer-catalog")
def api_stage3_slicer_catalog() -> dict[str, Any]:
    from app.rebar_section_slicer_dxf import get_slicer_catalog
    return get_slicer_catalog()


@app.get("/api/stage3/section-cuts")
def api_get_stage3_section_cuts(scope_key: str | None = None) -> dict[str, Any]:
    from app.user_settings import load_section_cuts
    return {"ok": True, "cuts": load_section_cuts(scope_key=scope_key)}


@app.post("/api/stage3/section-cuts")
def api_save_stage3_section_cut(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.user_settings import save_section_cut
        cut_obj = payload.get("cut") if isinstance(payload.get("cut"), dict) else payload
        cuts = save_section_cut(cut_obj)
        return {"ok": True, "cuts": cuts}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/stage3/section-cuts/{cut_id}")
def api_delete_stage3_section_cut(cut_id: str, scope_key: str | None = None) -> dict[str, Any]:
    try:
        from app.user_settings import delete_section_cut
        cuts = delete_section_cut(cut_id, scope_key=scope_key)
        return {"ok": True, "cuts": cuts}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/slice-dxf")
def api_stage3_slice_dxf(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.rebar_section_slicer_dxf import generate_on_demand_section_or_view_dxf
        res = generate_on_demand_section_or_view_dxf(payload, out_dir=GENERATED_GFC_DIR, dpi=200)
        ts = int(time.time() * 1000)
        if res.get("dxf_filename"):
            dxf_fp = GENERATED_GFC_DIR / str(res["dxf_filename"])
            if _safe_enrich_dxf_file(dxf_fp, generator="rebar_section_slicer_dxf", payload=payload, write_sidecars=True):
                res["ai_guide_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_guide.json?t={ts}"
                res["ai_readme_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_edit_readme.md?t={ts}"
        res["preview_url"] = f"/gfc-sheets/{res['png_filename']}?t={ts}"
        res["dxf_url"] = f"/gfc-sheets/{res['dxf_filename']}?t={ts}"
        if res.get("pdf_filename"):
            res["pdf_url"] = f"/gfc-sheets/{res['pdf_filename']}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/gfc-preview")
def api_stage3_gfc_preview(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        req = _strip_check_extra_fos(payload)
        sid = str(req.get("sheet_id") or "SH01").upper().strip()
        res = generate_single_gfc_sheet(req, sheet_id=sid, out_dir=GENERATED_GFC_DIR, dpi=175)
        ts = int(time.time() * 1000)
        p_name = Path(res["png_path"]).name
        d_path = Path(res["dxf_path"])
        d_name = d_path.name
        f_name = Path(res["pdf_path"]).name
        if _safe_enrich_dxf_file(d_path, sheet_id=sid, generator="parametric_gfc_dxf_engine", payload=req, write_sidecars=True):
            res["ai_guide_url"] = f"/gfc-sheets/{d_path.stem}.ai_guide.json?t={ts}"
            res["ai_readme_url"] = f"/gfc-sheets/{d_path.stem}.ai_edit_readme.md?t={ts}"
        res["preview_url"] = f"/gfc-sheets/{p_name}?t={ts}"
        res["dxf_url"] = f"/gfc-sheets/{d_name}?t={ts}"
        res["pdf_url"] = f"/gfc-sheets/{f_name}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/export-gfc-pack")
def api_stage3_export_gfc_pack(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        req = _strip_check_extra_fos(payload)
        sub = f"Pack_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        pdir = GENERATED_GFC_DIR / sub
        res = generate_complete_5sheet_gfc_pack(req, out_dir=pdir, dpi=180)
        for s_item in res["sheets"]:
            dxf_fp = pdir / str(s_item["dxf_filename"])
            if _safe_enrich_dxf_file(dxf_fp, sheet_id=str(s_item.get("sheet_id") or dxf_fp.stem), generator="parametric_gfc_dxf_engine", payload=req, write_sidecars=True):
                s_item["ai_guide_url"] = f"/gfc-sheets/{sub}/{dxf_fp.stem}.ai_guide.json"
                s_item["ai_readme_url"] = f"/gfc-sheets/{sub}/{dxf_fp.stem}.ai_edit_readme.md"
        if res.get("zip_filename"):
            _safe_enrich_zip_file(pdir / str(res["zip_filename"]), payload=req)
        res["zip_url"] = f"/gfc-sheets/{sub}/{res['zip_filename']}"
        res["csv_url"] = f"/gfc-sheets/{sub}/{Path(res['csv_path']).name}"
        for s_item in res["sheets"]:
            s_item["dxf_url"] = f"/gfc-sheets/{sub}/{s_item['dxf_filename']}"
            s_item["png_url"] = f"/gfc-sheets/{sub}/{s_item['png_filename']}"
            s_item["pdf_url"] = f"/gfc-sheets/{sub}/{Path(s_item['pdf_path']).name}"
        if isinstance(res.get("psci_autolisp_sd"), dict):
            psd = res["psci_autolisp_sd"]
            psd["lsp_url"] = f"/gfc-sheets/{sub}/{psd['lsp_filename']}"
            psd["dxf_url"] = f"/gfc-sheets/{sub}/{psd['dxf_filename']}"
            psd["pdf_url"] = f"/gfc-sheets/{sub}/{psd['pdf_filename']}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/export-3d-bridge-dxf")
def api_stage3_export_3d_bridge_dxf(payload: dict[str, Any]) -> dict[str, Any]:
    """Export Pure 3D Bridge AutoCAD R2018 `.dxf` (`Concrete-Only` OR `Concrete + Active Rebar`) + helper `.lsp`."""
    try:
        from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf
        req = _strip_check_extra_fos(payload)
        res = export_pure_3d_bridge_dxf(req, out_dir=GENERATED_GFC_DIR)
        ts = int(time.time() * 1000)
        if res.get("dxf_filename"):
            dxf_fp = GENERATED_GFC_DIR / str(res["dxf_filename"])
            if _safe_enrich_dxf_file(dxf_fp, generator="bridge_3d_pure_dxf_exporter", payload=req, write_sidecars=True):
                res["ai_guide_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_guide.json?t={ts}"
                res["ai_readme_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_edit_readme.md?t={ts}"
        res["dxf_url"] = f"/gfc-sheets/{res['dxf_filename']}?t={ts}"
        res["preview_url"] = f"/gfc-sheets/{res['preview_png_filename']}?t={ts}"
        if res.get("lisp_filename"):
            res["lisp_url"] = f"/gfc-sheets/{res['lisp_filename']}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/export-handover-pack")
def api_stage3_export_handover_pack(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Export Complete Bridge Handover Pack (.zip = 3D BIM .dxf + bridge_3d_handover.json + Complete MIDAS Analysis + Imported 3D .LSPs)."""
    try:
        from app.bridge_handover_exporter import export_complete_bridge_handover_pack
        req_payload = _strip_check_extra_fos(payload)
        if cloud_auth.is_cloud_mode() and req_payload.get("run_id"):
            _check_run_access(str(req_payload["run_id"]), request)
        res = export_complete_bridge_handover_pack(req_payload, out_root=GENERATED_GFC_DIR)
        sub = res["sub_dir"]
        sub_dir = GENERATED_GFC_DIR / sub
        for dk in ("dxf_rebar_filename", "dxf_conc_filename"):
            if res.get(dk):
                _safe_enrich_dxf_file(sub_dir / str(res[dk]), generator="bridge_handover_exporter", payload=req_payload, write_sidecars=True)
        if res.get("zip_filename"):
            _safe_enrich_zip_file(sub_dir / str(res["zip_filename"]), payload=req_payload)
        ts = int(time.time() * 1000)
        res["zip_url"] = f"/gfc-sheets/{sub}/{res['zip_filename']}?t={ts}"
        res["dxf_rebar_url"] = f"/gfc-sheets/{sub}/{res['dxf_rebar_filename']}?t={ts}"
        res["dxf_conc_url"] = f"/gfc-sheets/{sub}/{res['dxf_conc_filename']}?t={ts}"
        res["helper_lsp_url"] = f"/gfc-sheets/{sub}/{res['helper_lsp_filename']}?t={ts}"
        res["handover_json_url"] = f"/gfc-sheets/{sub}/{res['handover_json_filename']}?t={ts}"
        if res.get("explained_md_filename"):
            res["explained_md_url"] = f"/gfc-sheets/{sub}/{res['explained_md_filename']}?t={ts}"
        if res.get("client_ai_guide_filename"):
            res["client_ai_guide_url"] = f"/gfc-sheets/{sub}/{res['client_ai_guide_filename']}?t={ts}"
        res["preview_url"] = f"/gfc-sheets/{sub}/{res['preview_png_filename']}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/stage3/download-bridge-skill")
def api_stage3_download_bridge_skill():
    """Download the portable `bridge-gfc-suite.zip` Skill Pack for Google Antigravity & Claude Code."""
    try:
        from app.bridge_handover_exporter import package_bridge_gfc_skill_zip
        zp = package_bridge_gfc_skill_zip(GENERATED_GFC_DIR)
        return FileResponse(
            zp,
            media_type="application/zip",
            filename="bridge-gfc-suite.zip",
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/stage3/drawing-templates")
def api_stage3_drawing_templates():
    """Return the unified 1:1 App<->Skill Ready-Made 2D AutoLISP Drawing Template Pack Manifest (K-154)."""
    manifest_p = Path(__file__).resolve().parent.parent / "skills" / "bridge-gfc-suite" / "templates" / "psc_igirder" / "TEMPLATE_PACK_MANIFEST.json"
    if not manifest_p.is_file():
        return {"ok": False, "packs": []}
    data = json.loads(manifest_p.read_text(encoding="utf-8"))
    return {"ok": True, "default_psc_pack": data, "packs": [data]}


@app.post("/api/stage3/generate-design-report")
def api_stage3_generate_design_report(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Generate Submission-Grade Bridge Design Report (.docx + .pdf + .xlsx + .zip + MIDAS Civil NX outputs)."""
    try:
        from app.design_report_generator import generate_bridge_design_report_pack
        req_payload = _strip_check_extra_fos(payload)
        if cloud_auth.is_cloud_mode():
            u = getattr(request.state, "cloud_user", None)
            if req_payload.get("run_id"):
                _check_run_access(str(req_payload["run_id"]), request)
            elif u and u.get("role") != "admin":
                # Never auto-attach another subscriber's MIDAS run in Cloud Mode
                req_payload["auto_attach_latest_midas"] = False
        sub = f"Report_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        rdir = GENERATED_GFC_DIR / sub
        res = generate_bridge_design_report_pack(req_payload, out_dir=rdir)
        ts = int(time.time() * 1000)
        res["docx_url"] = f"/gfc-sheets/{sub}/{res['docx_filename']}?t={ts}"
        res["pdf_url"] = f"/gfc-sheets/{sub}/{res['pdf_filename']}?t={ts}"
        res["xlsx_url"] = f"/gfc-sheets/{sub}/{res['xlsx_filename']}?t={ts}"
        res["zip_url"] = f"/gfc-sheets/{sub}/{res['zip_filename']}?t={ts}"
        res["preview_urls"] = [f"/gfc-sheets/{sub}/{fn}?t={ts}" for fn in (res.get("preview_pngs") or [])]
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# JAMMU / MULTI-STATE KB SOR ENGINE, DETAILED BRIDGE ESTIMATE & DEDICATED REPORT AI (v6.31.0 — K-102)
# =============================================================================
@app.get("/api/sor/schedules")
def api_sor_schedules() -> dict[str, Any]:
    sor_rate_engine.ensure_sor_schema_and_seed()
    scheds = sor_rate_engine.list_sor_schedules()
    return {
        "ok": True,
        "default_sor_id": "jk_jammu_sor_2022_24",
        "count": len(scheds),
        "schedules": scheds,
    }


@app.get("/api/sor/lookup")
def api_sor_lookup(
    q: str = "",
    sor_id: str = "jk_jammu_sor_2022_24",
    bridge_key: str = "",
    top_k: int = 12,
) -> dict[str, Any]:
    sor_rate_engine.ensure_sor_schema_and_seed()
    return sor_rate_engine.lookup_sor_rate(
        query=q,
        sor_id=sor_id,
        bridge_key=bridge_key,
        top_k=max(1, min(50, int(top_k))),
    )


@app.post("/api/sor/upload")
async def api_sor_upload(
    file: UploadFile = File(...),
    sor_name: str = Form(""),
    state: str = Form("Jammu & Kashmir"),
    edition: str = Form("Official Uploaded SOR"),
) -> dict[str, Any]:
    """Upload ANY official State SOR (.xlsx/.xlsm/.csv/.docx/.pdf/.md) directly into KB + structured kb_sor_items."""
    try:
        raw = await file.read()
        if not raw:
            raise ValueError("Uploaded SOR file is empty.")
        fname = file.filename or "official_sor.xlsx"
        title_use = (sor_name or Path(fname).stem.replace("_", " ").title()).strip()
        kb_doc = kb_index.ingest_uploaded_file(
            filename=fname,
            raw=raw,
            title=title_use,
            category="Schedule of Rates (SOR)",
            code_ref=edition or "Official SOR",
            tags=f"sor,{state},jammu,rates,estimate",
        )
        # Ensure structured SOR items are parsed cleanly with explicit metadata even if filename didn't contain 'sor'
        imp = sor_rate_engine.import_sor_file_to_kb(
            fname,
            raw,
            sor_name=title_use,
            state=state or "Jammu & Kashmir",
            edition=edition or "Official Uploaded SOR",
            source_doc_id=str(kb_doc.get("doc_id") or ""),
        )
        return {
            "ok": True,
            "kb_doc_id": kb_doc.get("doc_id"),
            "sor_id": imp.get("sor_id"),
            "sor_name": imp.get("sor_name") or title_use,
            "items_imported": int(imp.get("items_imported") or 0),
            "schedules": sor_rate_engine.list_sor_schedules(),
            "kb_stats": kb_index.get_stats(),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/generate-detailed-estimate")
def api_stage3_generate_detailed_estimate(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate 9-Sheet Live-Formula MoRTH Bill 6A/6B & State SOR Bridge Estimate (.xlsx + .pdf + .docx)."""
    try:
        from app.bridge_estimate_engine import generate_detailed_estimate_pack
        req = _strip_check_extra_fos(payload)
        sor_id = str(req.get("sor_id") or "jk_jammu_sor_2022_24").strip()
        return generate_detailed_estimate_pack(
            req,
            sor_id=sor_id,
            gst_pct=float(req.get("gst_pct") if req.get("gst_pct") is not None else 18.0),
            contingency_pct=float(req.get("contingency_pct") if req.get("contingency_pct") is not None else 3.0),
            qc_pct=float(req.get("qc_pct") if req.get("qc_pct") is not None else 1.0),
            carriage_lead_pct=float(req.get("carriage_lead_pct") if req.get("carriage_lead_pct") is not None else 0.0),
            rate_overrides=req.get("rate_overrides") if isinstance(req.get("rate_overrides"), dict) else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# STAGE-4 PROFESSIONAL CONSULTANT EXPORT HUB: STANDARD GAD, 3D->2D GAD & EXPORT AI (v6.72.0 — K-222)
# =============================================================================
@app.get("/api/export/gad-catalog")
def api_export_gad_catalog() -> dict[str, Any]:
    from app.components.universal_standard_gad_parametric import DEFAULT_GAD_COMPONENTS, GAD_COMPONENT_CATALOG, STANDARD_GAD_SHEETS
    return {
        "ok": True,
        "default_components": dict(DEFAULT_GAD_COMPONENTS),
        "component_catalog": list(GAD_COMPONENT_CATALOG),
        "sheets": list(STANDARD_GAD_SHEETS),
    }


@app.post("/api/export/standard-gad/render")
def api_export_standard_gad_render(payload: dict[str, Any]) -> dict[str, Any]:
    """Render Variable-Driven Standard 2D GAD (SH-01 & SH-02) with 14 Live Component Toggles -> DXF + White PDF + PNG + ZIP."""
    try:
        import zipfile
        from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack

        req = _strip_check_extra_fos(payload)
        app_P = req.get("P") if isinstance(req.get("P"), dict) else {}
        app_res = req.get("res") if isinstance(req.get("res"), dict) else {}
        geometry_3d = req.get("geometry_3d") if isinstance(req.get("geometry_3d"), dict) else None
        comp_shapes = req.get("component_shapes") if isinstance(req.get("component_shapes"), dict) else None
        if comp_shapes is None:
            try:
                from app.user_settings import load_component_shape_settings
                comp_shapes = load_component_shape_settings()
            except Exception:
                comp_shapes = None
        gad_comps = req.get("gad_components") if isinstance(req.get("gad_components"), dict) else None
        meta = req.get("title_meta") if isinstance(req.get("title_meta"), dict) else (req.get("meta") if isinstance(req.get("meta"), dict) else None)
        custom_notes = req.get("gad_custom_notes") if isinstance(req.get("gad_custom_notes"), list) else None

        sub = f"StdGAD_{int(time.time())}_{uuid.uuid4().hex[:5]}"
        out_dir = GENERATED_GFC_DIR / sub
        pack = build_complete_standard_gad_pack(
            out_dir,
            app_P=app_P,
            app_res=app_res,
            gad_components=gad_comps,
            meta=meta,
            custom_notes=custom_notes,
            geometry_3d=geometry_3d,
            component_shapes=comp_shapes,
            render_previews=bool(req.get("render_previews", True)),
        )
        ts = int(time.time() * 1000)
        # K-259: Enrich every generated Standard GAD DXF with embedded AI map + companion sidecars
        for sh in pack.get("sheets") or []:
            dxf_fp = Path(str(sh.get("dxf") or ""))
            if dxf_fp.is_file():
                _safe_enrich_dxf_file(
                    dxf_fp,
                    sheet_id=str(sh.get("sheet_id") or dxf_fp.stem),
                    generator="universal_standard_gad_parametric",
                    payload=req,
                    write_sidecars=True,
                )

        zip_name = f"Standard_GAD_{str(pack.get('bridge_type') or 'BRIDGE').upper()}_{sub}.zip"
        zip_path = out_dir / zip_name
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for sh in pack.get("sheets") or []:
                for k_ext in ("dxf", "pdf"):
                    fp = Path(str(sh.get(k_ext) or ""))
                    if fp.is_file():
                        zf.write(fp, arcname=fp.name)
        _safe_enrich_zip_file(zip_path, payload=req)

        sheets_api: list[dict[str, Any]] = []
        for sh in pack.get("sheets") or []:
            dxf_p = Path(str(sh.get("dxf") or "")) if sh.get("dxf") else None
            dxf_n = dxf_p.name if dxf_p else ""
            pdf_n = Path(str(sh.get("pdf") or "")).name if sh.get("pdf") else ""
            png_n = Path(str(sh.get("png") or "")).name if sh.get("png") else ""
            guide_n = f"{dxf_p.stem}.ai_guide.json" if (dxf_p and dxf_p.with_name(f"{dxf_p.stem}.ai_guide.json").is_file()) else ""
            readme_n = f"{dxf_p.stem}.ai_edit_readme.md" if (dxf_p and dxf_p.with_name(f"{dxf_p.stem}.ai_edit_readme.md").is_file()) else ""
            sheets_api.append({
                "sheet_id": sh.get("sheet_id"),
                "sheet_title": sh.get("sheet_title"),
                "scale_hint": sh.get("scale_hint"),
                "dxf_url": f"/gfc-sheets/{sub}/{dxf_n}?t={ts}" if dxf_n else "",
                "pdf_url": f"/gfc-sheets/{sub}/{pdf_n}?t={ts}" if pdf_n else "",
                "png_url": f"/gfc-sheets/{sub}/{png_n}?t={ts}" if png_n else "",
                "ai_guide_url": f"/gfc-sheets/{sub}/{guide_n}?t={ts}" if guide_n else "",
                "ai_readme_url": f"/gfc-sheets/{sub}/{readme_n}?t={ts}" if readme_n else "",
                "dxf_filename": dxf_n,
                "pdf_filename": pdf_n,
                "audit_errors": int(sh.get("dxf_audit_errors") or 0),
                "text_oob": int(sh.get("text_oob") or 0),
                "native_dimensions": int(sh.get("native_dimensions") or 0),
            })

        return {
            "ok": True,
            "mode": "standard_parametric_gad",
            "bridge_type": pack["bridge_type"],
            "family_label": pack["family_label"],
            "components": pack["components"],
            "component_catalog": pack["component_catalog"],
            "spec": {
                "n_spans": pack["spec"]["n_spans"],
                "spans_mm": pack["spec"]["spans_mm"],
                "span_m": pack["spec"]["span_m"],
                "L_tot_m": pack["spec"]["L_tot_m"],
                "deck_w_mm": pack["spec"]["deck_w_mm"],
                "cw_w_mm": pack["spec"]["cw_w_mm"],
                "n_footpaths": pack["spec"]["n_footpaths"],
                "deck_t_mm": pack["spec"]["deck_t_mm"],
                "D_girder_mm": pack["spec"]["D_girder_mm"],
                "D_tot_mm": pack["spec"]["D_tot_mm"],
                "n_girders": pack["spec"]["n_girders"],
                "pier_type": pack["spec"]["pier_type"],
                "abut_type": pack["spec"]["abut_type"],
                "found_pier": pack["spec"]["found_pier"],
                "found_abut": pack["spec"]["found_abut"],
                "fnd_summary": pack["spec"]["fnd_summary"],
                "footing_profile": pack["spec"]["footing_profile"],
                "footing_collar_mm": pack["spec"]["footing_collar_mm"],
                "footing_edge_ratio": pack["spec"]["footing_edge_ratio"],
                "abut_cap_profile": pack["spec"]["abut_cap_profile"],
                "pier_cap_profile": pack["spec"]["pier_cap_profile"],
                "pier_wall_cutwater": pack["spec"]["pier_wall_cutwater"],
                "wing_wall_type": pack["spec"]["wing_wall_type"],
                "wing_slope_ratio": pack["spec"]["wing_slope_ratio"],
                "skew_deg": pack["spec"]["skew_deg"],
                "is_pile": pack["spec"]["is_pile"],
                "frl": pack["spec"]["frl"],
                "hfl": pack["spec"]["hfl"],
                "fdn_rl": pack["spec"]["fdn_rl"],
                "abut_fdn_rl": pack["spec"]["abut_fdn_rl"],
                "pier_fdn_rl": pack["spec"]["pier_fdn_rl"],
                "brg_label": pack["spec"]["brg_label"],
            },
            "sheets": sheets_api,
            "zip_url": f"/gfc-sheets/{sub}/{zip_name}?t={ts}",
            "zip_filename": zip_name,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/export/3d-to-2d-gad")
def api_export_3d_to_2d_gad(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate an A1 Consultant-Formatted 2D GAD directly from the LIVE 3D Concrete Bridge Model."""
    try:
        from app.bridge_3d_raw_views_exporter import export_3d_to_2d_formatted_gad

        req = _strip_check_extra_fos(payload)
        sub = f"GAD3D2D_{int(time.time())}_{uuid.uuid4().hex[:5]}"
        out_dir = GENERATED_GFC_DIR / sub
        res = export_3d_to_2d_formatted_gad(req, out_dir=out_dir, dpi=170)
        ts = int(time.time() * 1000)
        if res.get("dxf_filename"):
            dxf_fp = out_dir / str(res["dxf_filename"])
            if _safe_enrich_dxf_file(dxf_fp, generator="bridge_3d_raw_views_exporter", payload=req, write_sidecars=True):
                res["ai_guide_url"] = f"/gfc-sheets/{sub}/{dxf_fp.stem}.ai_guide.json?t={ts}"
                res["ai_readme_url"] = f"/gfc-sheets/{sub}/{dxf_fp.stem}.ai_edit_readme.md?t={ts}"
        res["dxf_url"] = f"/gfc-sheets/{sub}/{res['dxf_filename']}?t={ts}" if res.get("dxf_filename") else ""
        res["pdf_url"] = f"/gfc-sheets/{sub}/{res['pdf_filename']}?t={ts}" if res.get("pdf_filename") else ""
        res["png_url"] = f"/gfc-sheets/{sub}/{res['png_filename']}?t={ts}" if res.get("png_filename") else ""
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/export/dxf-ai-guide")
def api_export_dxf_ai_guide(payload: dict[str, Any]) -> dict[str, Any]:
    """K-259: Return full AI-explanatory DXF handle map (`ai_guide`) + Markdown cheat-sheet (`readme_md`) on demand."""
    try:
        import base64 as _b64
        import tempfile
        from app.dxf_ai_explainer import enrich_dxf_for_ai, render_ai_edit_readme_md

        req = _strip_check_extra_fos(payload)
        dxf_path_in = str(req.get("dxf_path") or "").strip()
        dxf_b64_in = str(req.get("dxf_base64") or "").strip()
        sheet_key = str(req.get("sheet_key") or "").strip()
        bridge_sum = _summarize_bridge_from_payload(req)
        param_snap = _parametric_snapshot_from_payload(req)

        if dxf_path_in:
            fp = _resolve_allowed_dxf_path(dxf_path_in)
            guide = enrich_dxf_for_ai(
                fp,
                sheet_id=str(req.get("sheet_id") or fp.stem),
                generator="api_export_dxf_ai_guide",
                bridge_summary=bridge_sum,
                parametric_inputs=param_snap,
                write_sidecars=bool(req.get("write_sidecars", False)),
                save_dxf=bool(req.get("save_dxf", False)),
            )
            return {"ok": True, "ai_guide": guide, "readme_md": render_ai_edit_readme_md(guide)}

        if dxf_b64_in:
            raw_b = _b64.b64decode(dxf_b64_in)
            if len(raw_b) > 25 * 1024 * 1024:
                raise HTTPException(status_code=400, detail="dxf_base64 exceeds 25 MB limit.")
            fname = Path(str(req.get("filename") or "uploaded_sheet.dxf")).name
            if not fname.lower().endswith(".dxf"):
                fname = f"{fname}.dxf"
            with tempfile.TemporaryDirectory(prefix="dl_ai_guide_b64_") as td:
                fp = Path(td) / fname
                fp.write_bytes(raw_b)
                guide = enrich_dxf_for_ai(
                    fp,
                    sheet_id=str(req.get("sheet_id") or fp.stem),
                    generator="api_export_dxf_ai_guide_b64",
                    bridge_summary=bridge_sum,
                    parametric_inputs=param_snap,
                    write_sidecars=False,
                    save_dxf=False,
                )
            return {"ok": True, "ai_guide": guide, "readme_md": render_ai_edit_readme_md(guide)}

        if sheet_key:
            sk_l = sheet_key.lower().replace("-", "_")
            app_P = req.get("P") if isinstance(req.get("P"), dict) else {}
            app_res = req.get("res") if isinstance(req.get("res"), dict) else {}
            ov = _extract_export_overrides(req)
            with tempfile.TemporaryDirectory(prefix="dl_ai_guide_gen_") as td:
                td_p = Path(td)
                gen_dxf: Path | None = None
                gen_name = "api_export_dxf_ai_guide_generated"
                if sk_l in ("standard_gad", "standard_gad_sh01", "gad_sh01", "sh01", "sh_01", "standard_gad_sh02", "gad_sh02", "sh02", "sh_02"):
                    from app.components.universal_standard_gad_parametric import build_complete_standard_gad_pack
                    pack = build_complete_standard_gad_pack(
                        td_p,
                        app_P=app_P,
                        app_res=app_res,
                        geometry_3d=req.get("geometry_3d") if isinstance(req.get("geometry_3d"), dict) else None,
                        component_shapes=req.get("component_shapes") if isinstance(req.get("component_shapes"), dict) else None,
                        render_previews=False,
                    )
                    sheets = pack.get("sheets") or []
                    want_idx = 1 if ("02" in sk_l or "sh2" in sk_l) else 0
                    chosen = sheets[want_idx] if want_idx < len(sheets) else (sheets[0] if sheets else None)
                    if chosen and chosen.get("dxf"):
                        gen_dxf = Path(str(chosen["dxf"]))
                    gen_name = "universal_standard_gad_parametric"
                else:
                    from app.component_template_bundle import (
                        export_abutment_single_dxf,
                        export_composite_steel_single_dxf,
                        export_cross_girder_single_dxf,
                        export_deck_slab_single_dxf,
                        export_elastomeric_bearing_single_dxf,
                        export_gad_bearing_single_dxf,
                        export_pile_abutment_single_dxf,
                        export_pile_pier_single_dxf,
                        export_psc_lgirder_single_dxf,
                        export_tbeam_single_dxf,
                    )
                    sid_req = str(req.get("sheet_id") or "")
                    dispatch_map = {
                        "pile_pier": (export_pile_pier_single_dxf, sid_req or "01_Pier_Pile_and_PileCap_Rebar"),
                        "pile_abutment": (export_pile_abutment_single_dxf, sid_req or "01_Abutment_Pile_and_PileCap_Rebar"),
                        "psci_girder": (export_psc_lgirder_single_dxf, sid_req or "02_L_Girder_Reinforcement_Details"),
                        "cross_girder": (export_cross_girder_single_dxf, sid_req or "02_End_Cross_Girder_Reinforcement_Details"),
                        "solid_slab": (export_deck_slab_single_dxf, sid_req or "02_Deck_Slab_Reinforcement_Details"),
                        "abutment": (export_abutment_single_dxf, sid_req or "01_Abutment_Concrete_Dimensions_and_Stoppers"),
                        "tbeam_3g": (export_tbeam_single_dxf, sid_req or "01_TGirder_GAD_and_Concrete_Dimensions"),
                        "composite_steel_girder": (export_composite_steel_single_dxf, sid_req or "01_Composite_Bridge_GAD_Elevation_Plan_and_Sections"),
                        "elastomeric_bearing": (export_elastomeric_bearing_single_dxf, sid_req),
                        "psc_gad_bearings": (export_gad_bearing_single_dxf, sid_req or "01_Bridge_GAD_Elevation_Plan_and_Girder_Sections"),
                    }
                    if sk_l in dispatch_map:
                        fn_d, default_sid = dispatch_map[sk_l]
                        raw_d, fname_d = fn_d(
                            sheet_id=default_sid,
                            app_P=app_P,
                            app_res=app_res,
                            overrides=ov,
                        )
                        gen_dxf = td_p / (fname_d or f"{sk_l}.dxf")
                        gen_dxf.write_bytes(raw_d)
                        gen_name = f"{sk_l}_parametric"
                    else:
                        gfc_res = generate_single_gfc_sheet(req, sheet_id=sheet_key.upper(), out_dir=td_p, dpi=120)
                        gen_dxf = Path(str(gfc_res["dxf_path"]))
                        gen_name = "parametric_gfc_dxf_engine"

                if gen_dxf is None or not gen_dxf.is_file():
                    raise HTTPException(status_code=404, detail=f"Could not generate DXF for sheet_key='{sheet_key}'.")
                guide = enrich_dxf_for_ai(
                    gen_dxf,
                    sheet_id=str(req.get("sheet_id") or gen_dxf.stem),
                    generator=gen_name,
                    bridge_summary=bridge_sum,
                    parametric_inputs=param_snap,
                    write_sidecars=False,
                    save_dxf=False,
                )
            return {"ok": True, "ai_guide": guide, "readme_md": render_ai_edit_readme_md(guide)}

        raise HTTPException(status_code=400, detail="Provide one of 'dxf_path', 'dxf_base64', or 'sheet_key'.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/bridge/drawing-manifest")
def api_bridge_drawing_manifest(payload: dict[str, Any]) -> dict[str, Any]:
    """v6.93.0: Return the canonical mixed-span Bridge Drawing Manifest (GAD sheets, 3D->2D slices & component packs)."""
    try:
        from app.bridge_drawing_manifest import build_bridge_drawing_manifest

        req = _strip_check_extra_fos(payload)
        app_P = req.get("P") if isinstance(req.get("P"), dict) else {}
        app_res = req.get("res") if isinstance(req.get("res"), dict) else {}
        geo3d = req.get("geometry_3d") if isinstance(req.get("geometry_3d"), dict) else None
        comp_shapes = req.get("component_shapes") if isinstance(req.get("component_shapes"), dict) else None
        manifest = build_bridge_drawing_manifest(
            app_P=app_P,
            app_res=app_res,
            geometry_3d=geo3d,
            component_shapes=comp_shapes,
        )
        return {"ok": True, **manifest, "manifest": manifest}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/export/ai-assistant")
def api_export_ai_assistant(payload: dict[str, Any]) -> dict[str, Any]:
    """Stage-4 Export AI Assistant: edit Standard GAD components/variables/notes, Report volumes/chapters, and BOQ options."""
    try:
        from app.export_ai_assistant import process_export_ai_command

        req = _strip_check_extra_fos(payload)
        req["dxf_ai_system_context"] = (
            "Every generated DXF embeds DL_AI_MAP XDATA, $CUSTOMPROPERTY metadata (DL_*), and self-documenting layer descriptions. "
            "Companion <sheet>.ai_guide.json + <sheet>.ai_edit_readme.md sidecars (and POST /api/export/dxf-ai-guide) provide exact handles and guardrails for zero-guesswork surgical editing."
        )
        out = process_export_ai_command(req)
        if isinstance(out, dict):
            out["dxf_ai_capabilities"] = {
                "xdata_appid": "DL_AI_MAP",
                "custom_properties": True,
                "sidecars": ["<sheet>.ai_guide.json", "<sheet>.ai_edit_readme.md"],
                "guide_endpoint": "/api/export/dxf-ai-guide",
            }
            msg_l = str(req.get("message") or "").lower()
            if any(k in msg_l for k in ("dxf", "ai_guide", "ai guide", "xdata", "handle", "ezdxf", "autocad edit", "sidecar")):
                note = (
                    "\n• Tip (K-259 Self-Describing DXF): Every exported DXF embeds `DL_AI_MAP` XDATA, `$CUSTOMPROPERTY` metadata, "
                    "and companion `<sheet>.ai_guide.json` + `<sheet>.ai_edit_readme.md` sidecars (also via `POST /api/export/dxf-ai-guide`) "
                    "for zero-guesswork surgical `ezdxf` editing."
                )
                if "DL_AI_MAP" not in str(out.get("reply") or ""):
                    out["reply"] = str(out.get("reply") or "").rstrip() + note
        return out
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/report-ai/readiness")
def api_report_ai_readiness(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Evaluate strict MIDAS Civil NX completion gate & scoped KB economy for Final Design Report AI."""
    try:
        from app.report_ai_architect import evaluate_midas_report_readiness
        req_p = dict(payload or {})
        if cloud_auth.is_cloud_mode():
            u = getattr(request.state, "cloud_user", None)
            if u and u.get("role") != "admin":
                req_p["cloud_non_admin"] = True
        return evaluate_midas_report_readiness(req_p)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/report-ai/kb-docs")
def api_report_ai_kb_docs(bridge_type: str = "") -> dict[str, Any]:
    """Return scoped Report AI Knowledge Base documents, SOR schedules, and Super Instruction."""
    kb_index.ensure_seeded(False)
    sor_rate_engine.ensure_sor_schema_and_seed()
    scoped_docs = kb_index.list_documents(scope="report_ai", bridge_type=bridge_type)
    all_docs = kb_index.list_documents()
    sup = kb_index.get_super_instructions()
    return {
        "ok": True,
        "bridge_type": bridge_type,
        "documents": scoped_docs,
        "scoped_count": len(scoped_docs),
        "excluded_noise_count": max(0, len(all_docs) - len(scoped_docs)),
        "sor_schedules": sor_rate_engine.list_sor_schedules(),
        "super_instruction": sup.get("report_ai") or "",
        "super_instruction_chars": int(sup.get("report_ai_chars") or 0),
    }


@app.post("/api/report-ai/import-midas-run")
async def api_report_ai_import_midas_run(file: UploadFile = File(...), request: Request = None) -> dict[str, Any]:
    """Import a completed MIDAS Civil NX `run_summary.json` into RUNS_DIR so Final Report AI can verify & lock onto it."""
    try:
        raw = await file.read()
        data = json.loads(raw.decode("utf-8", errors="replace"))
        if not isinstance(data, dict) or not isinstance(data.get("final_summary"), dict):
            raise ValueError("Invalid MIDAS run JSON: expected 'final_summary' with completed FEA checks.")
        rid_raw = re.sub(r"[^A-Za-z0-9._-]+", "_", str(data.get("run_id") or f"imported_nx_{int(time.time())}")).strip("_")[:64]
        rid = rid_raw or f"imported_nx_{int(time.time())}"
        data["run_id"] = rid
        if cloud_auth.is_cloud_mode() and request is not None:
            u = getattr(request.state, "cloud_user", None)
            if u and u.get("id"):
                data["owner_user_id"] = u["id"]
        rdir = RUNS_DIR / rid
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "run_summary.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "run_id": rid, "run_summary": data}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/report-ai/chat")
def api_report_ai_chat(req: ReportAIChatRequest, request: Request) -> dict[str, Any]:
    try:
        if cloud_auth.is_cloud_mode():
            u = getattr(request.state, "cloud_user", None)
            if u and u.get("role") != "admin":
                req.cloud_non_admin = True
        return handle_report_ai_chat(req)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/report-ai/stream")
def api_report_ai_stream(req: ReportAIChatRequest, request: Request) -> StreamingResponse:
    if cloud_auth.is_cloud_mode():
        u = getattr(request.state, "cloud_user", None)
        if u and u.get("role") != "admin":
            req.cloud_non_admin = True
    return StreamingResponse(
        stream_report_ai_chat(req),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# =============================================================================
# CUSTOM DRAWING SHEET STUDIO & SHEET GROUPS API (v6.29.0 — K-100)
# =============================================================================
@app.get("/api/stage3/custom-sheets")
def api_list_custom_sheets(bridge_type: str = "psci") -> dict[str, Any]:
    from app.custom_sheet_store import (
        BRIDGE_TYPES_META,
        PAPER_SIZES_MM,
        get_other_bridge_types_catalog,
        list_groups_for_bridge_type,
        list_sheets_for_bridge_type,
        normalize_bridge_type,
    )

    bt = normalize_bridge_type(bridge_type)
    return {
        "ok": True,
        "bridge_type": bt,
        "bridge_meta": BRIDGE_TYPES_META[bt],
        "bridge_types_meta": BRIDGE_TYPES_META,
        "paper_sizes": {k: {"w": v[0], "h": v[1]} for k, v in PAPER_SIZES_MM.items()},
        "sheets": list_sheets_for_bridge_type(bt),
        "groups": list_groups_for_bridge_type(bt),
        "other_bridge_catalog": get_other_bridge_types_catalog(exclude_bt=bt),
    }


@app.post("/api/stage3/custom-sheets/save")
def api_save_custom_sheet(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.custom_sheet_store import list_sheets_for_bridge_type, save_sheet

        sh_raw = payload.get("sheet") if isinstance(payload.get("sheet"), dict) else payload
        saved = save_sheet(sh_raw)
        return {
            "ok": True,
            "sheet": saved,
            "sheets": list_sheets_for_bridge_type(saved["bridge_type"]),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/custom-sheets/reset-builtin")
def api_reset_builtin_sheet(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.custom_sheet_store import list_sheets_for_bridge_type, reset_builtin_sheet

        sid = str(payload.get("sheet_id") or "").strip()
        restored = reset_builtin_sheet(sid)
        return {
            "ok": True,
            "sheet": restored,
            "sheets": list_sheets_for_bridge_type(restored["bridge_type"]),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/stage3/custom-sheets/{sheet_id}")
def api_delete_custom_sheet(sheet_id: str, bridge_type: str = "psci") -> dict[str, Any]:
    try:
        from app.custom_sheet_store import (
            delete_custom_sheet,
            list_groups_for_bridge_type,
            list_sheets_for_bridge_type,
            normalize_bridge_type,
        )

        bt = normalize_bridge_type(bridge_type)
        res = delete_custom_sheet(sheet_id)
        res["sheets"] = list_sheets_for_bridge_type(bt)
        res["groups"] = list_groups_for_bridge_type(bt)
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/custom-sheets/clone-to-bridge")
def api_clone_sheet_or_group_to_bridge(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.custom_sheet_store import (
            clone_group_to_bridge_type,
            clone_sheet_to_bridge_type,
            list_groups_for_bridge_type,
            list_sheets_for_bridge_type,
            normalize_bridge_type,
        )

        target_bt = normalize_bridge_type(payload.get("target_bridge_type") or "psci")
        if payload.get("source_group_id"):
            grp = clone_group_to_bridge_type(
                str(payload["source_group_id"]),
                target_bt,
                new_name=payload.get("new_name"),
            )
            return {
                "ok": True,
                "kind": "group",
                "target_bridge_type": target_bt,
                "group": grp,
                "sheets": list_sheets_for_bridge_type(target_bt),
                "groups": list_groups_for_bridge_type(target_bt),
            }
        sh = clone_sheet_to_bridge_type(
            str(payload.get("source_sheet_id") or ""),
            target_bt,
            new_name=payload.get("new_name"),
            new_sheet_no=payload.get("new_sheet_no"),
        )
        return {
            "ok": True,
            "kind": "sheet",
            "target_bridge_type": target_bt,
            "sheet": sh,
            "sheets": list_sheets_for_bridge_type(target_bt),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/custom-sheets/groups/save")
def api_save_sheet_group(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.custom_sheet_store import list_groups_for_bridge_type, save_group

        g_raw = payload.get("group") if isinstance(payload.get("group"), dict) else payload
        saved = save_group(g_raw)
        return {
            "ok": True,
            "group": saved,
            "groups": list_groups_for_bridge_type(saved["bridge_type"]),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/stage3/custom-sheets/groups/{group_id}")
def api_delete_sheet_group(group_id: str, bridge_type: str = "psci") -> dict[str, Any]:
    try:
        from app.custom_sheet_store import delete_custom_group, list_groups_for_bridge_type, normalize_bridge_type

        bt = normalize_bridge_type(bridge_type)
        res = delete_custom_group(group_id)
        res["groups"] = list_groups_for_bridge_type(bt)
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/custom-sheets/render")
def api_render_custom_sheet(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.custom_sheet_composer import compose_custom_sheet_dxf
        from app.user_settings import load_cad_2d_settings, load_section_cuts

        req = dict(payload or {})
        if not isinstance(req.get("cad_settings"), dict):
            req["cad_settings"] = load_cad_2d_settings()
        if not isinstance(req.get("saved_cuts"), list):
            req["saved_cuts"] = load_section_cuts()
        dpi = int(req.get("dpi") or 185)
        dpi = max(110, min(260, dpi))
        res = compose_custom_sheet_dxf(req, out_dir=GENERATED_GFC_DIR, dpi=dpi)
        ts = int(time.time() * 1000)
        if res.get("dxf_filename"):
            dxf_fp = GENERATED_GFC_DIR / str(res["dxf_filename"])
            if _safe_enrich_dxf_file(dxf_fp, generator="custom_sheet_composer", payload=req, write_sidecars=True):
                res["ai_guide_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_guide.json?t={ts}"
                res["ai_readme_url"] = f"/gfc-sheets/{dxf_fp.stem}.ai_edit_readme.md?t={ts}"
        res["preview_url"] = f"/gfc-sheets/{res['png_filename']}?t={ts}"
        res["dxf_url"] = f"/gfc-sheets/{res['dxf_filename']}?t={ts}"
        res["pdf_url"] = f"/gfc-sheets/{res['pdf_filename']}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stage3/custom-sheets/render-group")
def api_render_sheet_group(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.custom_sheet_composer import compose_sheet_group_pack
        from app.user_settings import load_cad_2d_settings, load_section_cuts

        req = dict(payload or {})
        if not isinstance(req.get("cad_settings"), dict):
            req["cad_settings"] = load_cad_2d_settings()
        if not isinstance(req.get("saved_cuts"), list):
            req["saved_cuts"] = load_section_cuts()
        sub = f"SheetGroup_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        gdir = GENERATED_GFC_DIR / sub
        res = compose_sheet_group_pack(req, out_dir=gdir, dpi=170)
        if res.get("zip_filename"):
            _safe_enrich_zip_file(gdir / str(res["zip_filename"]), payload=req)
        ts = int(time.time() * 1000)
        res["combined_pdf_url"] = f"/gfc-sheets/{sub}/{res['combined_pdf_filename']}?t={ts}"
        res["zip_url"] = f"/gfc-sheets/{sub}/{res['zip_filename']}?t={ts}"
        res["csv_url"] = f"/gfc-sheets/{sub}/{res['csv_filename']}?t={ts}"
        for sh in res["sheets"]:
            sh["dxf_url"] = f"/gfc-sheets/{sub}/{sh['dxf_filename']}?t={ts}"
            sh["pdf_url"] = f"/gfc-sheets/{sub}/{sh['pdf_filename']}?t={ts}"
            sh["png_url"] = f"/gfc-sheets/{sub}/{sh['png_filename']}?t={ts}"
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# STANDALONE FOOT OVER BRIDGE (FOB) STUDIO API — 100% ISOLATED (v6.85.0 K-237)
# =============================================================================
@app.get("/api/fob/presets")
def api_fob_presets() -> dict[str, Any]:
    from app.fob_engine import (
        FOB_CROSSING_TYPES,
        FOB_LAYOUT_TYPES,
        FOB_PRESETS,
        FOB_SECTIONS,
        FOB_STRUCTURAL_TYPES,
        FOB_SUPPORT_TYPES,
        STEEL_GRADES,
    )
    from app.fob_dxf_engine import FOB_ALL_SHEET_SPECS, FOB_SHEET_SPECS
    from app import sor_rate_engine

    sor_rate_engine.ensure_sor_schema_and_seed()
    return {
        "ok": True,
        "presets": list(FOB_PRESETS.values()),
        "structural_types": FOB_STRUCTURAL_TYPES,
        "layout_types": FOB_LAYOUT_TYPES,
        "crossing_types": FOB_CROSSING_TYPES,
        "support_types": FOB_SUPPORT_TYPES,
        "sections": list(FOB_SECTIONS.keys()),
        "steel_grades": [{"id": k, "label": v["label"]} for k, v in STEEL_GRADES.items()],
        "sheets": FOB_SHEET_SPECS,
        "all_sheets": FOB_ALL_SHEET_SPECS,
        "sor_schedules": sor_rate_engine.list_sor_schedules(),
    }


@app.post("/api/fob/analyze")
def api_fob_analyze(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.fob_engine import analyze_fob
        from app.fob_dxf_engine import render_fob_live_svgs

        res = analyze_fob(payload or {})
        res["svgs"] = render_fob_live_svgs(res)
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/fob/boq/xlsx")
def api_fob_boq_xlsx(payload: dict[str, Any]) -> Response:
    try:
        from app.fob_engine import analyze_fob, build_fob_boq_excel

        res = analyze_fob(payload or {})
        xlsx_bytes = build_fob_boq_excel(res)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(res["config"].get("preset_id") or "FOB"))
        return Response(
            content=xlsx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="FOB_10Sheet_BOQ_{slug}.xlsx"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/fob/drawings/sheet")
def api_fob_drawings_sheet(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        from app.fob_engine import analyze_fob
        from app.fob_dxf_engine import FOB_ALL_SHEET_SPECS, render_fob_dxf_sheet

        req = dict(payload or {})
        sheet_id = str(req.pop("sheet_id", "FOB-SUB-01") or "FOB-SUB-01")
        res = analyze_fob(req)
        dxf_b, pdf_b, png_b = render_fob_dxf_sheet(res, sheet_id)
        fob_dir = GENERATED_GFC_DIR / "fob"
        fob_dir.mkdir(parents=True, exist_ok=True)
        ts = int(time.time() * 1000)
        base_nm = f"{sheet_id}_{ts}"
        dxf_fp = fob_dir / f"{base_nm}.dxf"
        dxf_fp.write_bytes(dxf_b)
        ai_ok = bool(_safe_enrich_dxf_file(dxf_fp, sheet_id=sheet_id, generator="fob_dxf_engine", payload=req, write_sidecars=True))
        (fob_dir / f"{base_nm}.pdf").write_bytes(pdf_b)
        (fob_dir / f"{base_nm}.png").write_bytes(png_b)
        spec = next((s for s in FOB_ALL_SHEET_SPECS if s["id"] == sheet_id), FOB_ALL_SHEET_SPECS[0])
        return {
            "ok": True,
            "sheet_id": sheet_id,
            "title": spec["title"],
            "dxf_url": f"/gfc-sheets/fob/{base_nm}.dxf",
            "pdf_url": f"/gfc-sheets/fob/{base_nm}.pdf",
            "png_url": f"/gfc-sheets/fob/{base_nm}.png",
            "ai_guide_url": f"/gfc-sheets/fob/{base_nm}.ai_guide.json" if ai_ok else "",
            "ai_readme_url": f"/gfc-sheets/fob/{base_nm}.ai_edit_readme.md" if ai_ok else "",
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/fob/drawings/zip")
def api_fob_drawings_zip(payload: dict[str, Any]) -> Response:
    try:
        from app.fob_engine import analyze_fob
        from app.fob_dxf_engine import build_fob_drawings_zip

        req = dict(payload or {})
        inc_fab = bool(req.pop("include_fabrication", False))
        res = analyze_fob(req)
        zip_bytes = build_fob_drawings_zip(res, include_fabrication=inc_fab)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(res["config"].get("preset_id") or "FOB"))
        n_sh = 8 if inc_fab else 5
        zname = f"FOB_{n_sh}Sheet_GFC_CAD_{slug}.zip"
        zip_bytes = _safe_enrich_zip_bytes(zip_bytes, zip_filename=zname, payload=req)
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{zname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/fob/3d-dxf")
def api_fob_3d_dxf(payload: dict[str, Any]) -> Response:
    try:
        from app.fob_engine import analyze_fob
        from app.fob_dxf_engine import build_fob_pure_3d_dxf

        res = analyze_fob(payload or {})
        dxf_bytes = build_fob_pure_3d_dxf(res)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(res["config"].get("preset_id") or "FOB"))
        fname = f"FOB_Pure_3D_{slug}.dxf"
        dxf_bytes = _safe_enrich_dxf_bytes(dxf_bytes, filename=fname, sheet_id=f"FOB_3D_{slug}", generator="fob_dxf_engine_3d", payload=payload)
        return Response(
            content=dxf_bytes,
            media_type="application/dxf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/fob/midas/mct")
def api_fob_midas_mct(payload: dict[str, Any]) -> Response:
    try:
        from app.fob_engine import analyze_fob
        from app.fob_civil_nx_builder import export_fob_mct

        res = analyze_fob(payload or {})
        mct_text = export_fob_mct(res)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(res["config"].get("preset_id") or "FOB"))
        return Response(
            content=mct_text.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="FOB_MIDAS_CivilNX_{slug}.mct"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/fob/midas/run")
def api_fob_midas_run(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    req = dict(payload or {})
    midas_url_ov = str(req.pop("midas_base_url", "") or "").strip() or None
    midas_key_ov = str(req.pop("midas_mapi_key", "") or "").strip() or None
    cloud_u = getattr(request.state, "cloud_user", None) if cloud_auth.is_cloud_mode() else None
    if cloud_auth.is_cloud_mode():
        if not cloud_u:
            raise HTTPException(status_code=401, detail="Sign in required.")
        u_url, u_key = cloud_auth.get_user_midas_credentials(int(cloud_u["id"]))
        if not midas_key_ov:
            if not u_key:
                raise HTTPException(
                    status_code=400,
                    detail="Please paste your personal MIDAS Civil NX MAPI-Key in 'My MIDAS' before running live FOB FEA checks.",
                )
            midas_url_ov, midas_key_ov = u_url, u_key

    job_id = "fob_" + uuid.uuid4().hex[:10]
    init_job = {
        "job_id": job_id,
        "owner_uid": int(cloud_u["id"]) if cloud_u else None,
        "state": "queued",
        "progress_pct": 0,
        "message": "Queued MIDAS Civil NX 3D FOB Verification...",
        "logs": [],
        "result": None,
        "error": None,
    }
    with JOBS_LOCK:
        _prune_old_jobs_unlocked()
        JOBS[job_id] = init_job
        _persist_job_state(job_id, init_job)

    from app.cloud_user_context import get_cloud_user_scope, set_cloud_user_scope, reset_cloud_user_scope
    fob_worker_scope = get_cloud_user_scope() or (
        (cloud_u.get("id") or cloud_u.get("email") or cloud_u.get("username"))
        if isinstance(cloud_u, dict) else None
    )

    def _worker() -> None:
        scope_tok = set_cloud_user_scope(fob_worker_scope) if fob_worker_scope is not None else None
        def _on_prog(upd: dict[str, Any]) -> None:
            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id]["state"] = "running"
                    JOBS[job_id]["progress_pct"] = upd.get("progress_pct", 0)
                    JOBS[job_id]["message"] = upd.get("message", "")
                    JOBS[job_id]["logs"] = upd.get("logs", [])
                    _persist_job_state(job_id, JOBS[job_id])

        try:
            from app.fob_civil_nx_builder import run_fob_midas_civil_nx_check

            res = run_fob_midas_civil_nx_check(req, base_url=midas_url_ov, mapi_key=midas_key_ov, progress_cb=_on_prog)
            with JOBS_LOCK:
                JOBS[job_id].update({"state": "completed", "progress_pct": 100, "message": "Completed", "result": res, "logs": res.get("api_logs", [])[-25:]})
                _persist_job_state(job_id, JOBS[job_id])
        except Exception as exc:
            with JOBS_LOCK:
                JOBS[job_id].update({"state": "failed", "progress_pct": 100, "message": str(exc), "error": str(exc)})
                _persist_job_state(job_id, JOBS[job_id])
        finally:
            if scope_tok is not None:
                reset_cloud_user_scope(scope_tok)

    threading.Thread(target=_worker, daemon=True).start()
    return {"ok": True, "job_id": job_id, "state": "queued"}


@app.get("/api/fob/midas/status/{job_id}")
def api_fob_midas_status(job_id: str, request: Request) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id) or _load_persisted_job_state(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="FOB MIDAS job not found")
        if cloud_auth.is_cloud_mode():
            u = getattr(request.state, "cloud_user", None)
            if job.get("owner_uid") is not None and (not u or int(u["id"]) != int(job["owner_uid"])):
                raise HTTPException(status_code=403, detail="Forbidden")
        return dict(job)


@app.post("/api/fob/report")
def api_fob_report(payload: dict[str, Any]) -> Response:
    try:
        from app.fob_engine import analyze_fob
        from app.fob_report_engine import build_fob_dbr_html, build_fob_dbr_pdf

        req = dict(payload or {})
        fmt = str(req.pop("format", "pdf") or "pdf").lower().strip()
        midas_res = req.pop("midas_results", None)
        res = analyze_fob(req)
        if isinstance(midas_res, dict) and midas_res:
            res["midas_results"] = midas_res
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(res["config"].get("preset_id") or "FOB"))
        if fmt == "html":
            html_str = build_fob_dbr_html(res)
            return Response(
                content=html_str.encode("utf-8"),
                media_type="text/html; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="FOB_DBR_Report_{slug}.html"'},
            )
        pdf_bytes = build_fob_dbr_pdf(res)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="FOB_DBR_Report_{slug}.pdf"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =============================================================================
# K-156: Multi-Project Workspace (`+ New Project`, Switcher) & Share by Email
# =============================================================================
def _resolve_project_actor(request: Request) -> tuple[str, str, bool]:
    """Return `(email, full_name, is_admin)` for Cloud or Local Workspace."""
    if cloud_auth.is_cloud_mode():
        u = getattr(request.state, "cloud_user", None)
        if not u:
            raise HTTPException(status_code=401, detail="Please sign in to access projects.")
        return (
            str(u.get("email") or "").strip().lower(),
            str(u.get("full_name") or u.get("email") or ""),
            str(u.get("role") or "") == "admin",
        )
    # Local PC Mode: allow optional local actor header (useful for tests/local sharing) else default local workspace
    hdr_em = str(request.headers.get("X-Local-User-Email") or "").strip().lower()
    if hdr_em and "@" in hdr_em:
        return (hdr_em, hdr_em.split("@")[0], False)
    return (project_workspace.LOCAL_DEFAULT_EMAIL, "Local Engineer", False)


@app.get("/api/projects")
def api_projects_list(request: Request) -> dict[str, Any]:
    em, _, _ = _resolve_project_actor(request)
    res = project_workspace.list_projects_for_user(em)
    return {"ok": True, **res}


@app.post("/api/projects")
def api_projects_create(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    em, nm, _ = _resolve_project_actor(request)
    try:
        proj = project_workspace.create_project(
            owner_email=em,
            owner_name=nm,
            name=str(payload.get("name") or "Untitled Bridge Project"),
            bridge_type=str(payload.get("bridge_type") or "psci"),
            summary_label=str(payload.get("summary_label") or ""),
            payload=payload.get("payload") if isinstance(payload.get("payload"), dict) else {},
            midas_run_id=str(payload.get("midas_run_id") or ""),
        )
        return {"ok": True, "project": proj}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/projects/{project_id}")
def api_projects_get(project_id: str, request: Request) -> dict[str, Any]:
    em, _, is_adm = _resolve_project_actor(request)
    try:
        proj = project_workspace.get_project(project_id, em, is_admin=is_adm)
        return {"ok": True, "project": proj, "access_role": proj.get("access_role", "view")}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.put("/api/projects/{project_id}")
def api_projects_update(project_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
    em, _, is_adm = _resolve_project_actor(request)
    try:
        proj = project_workspace.update_project(
            project_id,
            em,
            name=payload.get("name"),
            bridge_type=payload.get("bridge_type"),
            summary_label=payload.get("summary_label"),
            payload=payload.get("payload") if isinstance(payload.get("payload"), dict) else None,
            midas_run_id=payload.get("midas_run_id"),
            is_admin=is_adm,
        )
        return {"ok": True, "project": proj}
    except project_workspace.ProjectLockedError as exc:
        raise HTTPException(status_code=423, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/projects/{project_id}/duplicate")
def api_projects_duplicate(project_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
    em, nm, is_adm = _resolve_project_actor(request)
    try:
        proj = project_workspace.duplicate_project(
            project_id,
            em,
            nm,
            new_name=(payload or {}).get("name"),
            is_admin=is_adm,
        )
        return {"ok": True, "project": proj}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.delete("/api/projects/{project_id}")
def api_projects_delete(project_id: str, request: Request) -> dict[str, Any]:
    em, _, is_adm = _resolve_project_actor(request)
    try:
        res = project_workspace.delete_project(project_id, em, is_admin=is_adm)
        return {"ok": True, **res}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.post("/api/projects/{project_id}/share")
def api_projects_share(project_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
    em, _, is_adm = _resolve_project_actor(request)
    try:
        res = project_workspace.share_project(
            project_id,
            em,
            str((payload or {}).get("email") or ""),
            permission=str((payload or {}).get("permission") or "edit"),
            note=str((payload or {}).get("note") or ""),
            hand_over_work=bool((payload or {}).get("hand_over_work", True)),
            is_admin=is_adm,
        )
        return {"ok": True, **res}
    except project_workspace.ProjectLockedError as exc:
        raise HTTPException(status_code=423, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/projects/{project_id}/handoff")
def api_projects_handoff(project_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
    em, _, is_adm = _resolve_project_actor(request)
    try:
        res = project_workspace.handoff_project(
            project_id,
            em,
            target_email=str((payload or {}).get("target_email") or ""),
            note=str((payload or {}).get("note") or ""),
            reclaim=bool((payload or {}).get("reclaim", False)),
            is_admin=is_adm,
        )
        return {"ok": True, **res}
    except project_workspace.ProjectLockedError as exc:
        raise HTTPException(status_code=423, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/projects/{project_id}/share")
def api_projects_unshare(project_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
    em, _, is_adm = _resolve_project_actor(request)
    try:
        res = project_workspace.unshare_project(
            project_id,
            em,
            str((payload or {}).get("email") or ""),
            is_admin=is_adm,
        )
        return {"ok": True, **res}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))





