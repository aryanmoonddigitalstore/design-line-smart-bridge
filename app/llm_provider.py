"""Server-side DeepSeek (and optional Gemini fallback) LLM provider for Design Line Smart Bridge.

Loads credentials strictly on the server from:
  1. Process environment variables (DEEPSEEK_API_KEY / DEEPSEEK_MODEL / DEEPSEEK_BASE_URL)
  2. Project-local .env (if present)
  3. Sibling boxdraw/webapp/.env on this workstation (if present)

NEVER logs, returns, or exposes raw API keys to the browser or files.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx

from app import claude_provider, user_settings
from app.app_paths import BUNDLE_ROOT, DATA_ROOT, is_frozen_runtime

PROJECT_ROOT = BUNDLE_ROOT
_ENV_CANDIDATES = [
    DATA_ROOT / ".env",
    BUNDLE_ROOT / ".env",
    *([] if is_frozen_runtime() else [BUNDLE_ROOT.parent / "boxdraw" / "webapp" / ".env"]),
]

GEMINI_OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"

# Cooldown tracker when primary DeepSeek key hits HTTP 401/402/403/429 so subsequent hops
# route directly to Gemini in 0ms without repeating failed HTTP round-trips.
_DEEPSEEK_COOLDOWN: dict[str, Any] = {
    "until_ts": 0.0,
    "reason": "",
    "key_sig": "",
}


def _normalize_deepseek_model(raw_model: str | None) -> str:
    m = str(raw_model or "").strip().lower()
    if "reasoner" in m or "r1" in m:
        return "deepseek-reasoner"
    return "deepseek-chat"


def _key_fingerprint(key: str) -> str:
    return f"{len(key)}:{key[:5]}:{key[-3:]}" if len(key) >= 8 else str(len(key))


def _is_deepseek_cooled_down(ds_key: str) -> bool:
    if not ds_key:
        return True
    sig = _key_fingerprint(ds_key)
    if _DEEPSEEK_COOLDOWN["key_sig"] != sig:
        return False
    return time.time() < float(_DEEPSEEK_COOLDOWN["until_ts"] or 0.0)


def _mark_deepseek_cooldown(ds_key: str, reason: str, duration_s: float = 60.0) -> None:
    if not ds_key:
        return
    _DEEPSEEK_COOLDOWN["key_sig"] = _key_fingerprint(ds_key)
    _DEEPSEEK_COOLDOWN["until_ts"] = time.time() + duration_s
    _DEEPSEEK_COOLDOWN["reason"] = reason


def _clear_deepseek_cooldown() -> None:
    _DEEPSEEK_COOLDOWN["until_ts"] = 0.0
    _DEEPSEEK_COOLDOWN["reason"] = ""

# DeepSeek V3.2 official API pricing (USD per 1M tokens) -> INR @ 86.0
_USD_TO_INR = 86.0
_PRICE_CACHE_HIT_PER_M = 0.028
_PRICE_CACHE_MISS_PER_M = 0.28
_PRICE_COMPLETION_PER_M = 0.42

SESSION_ECONOMY_STATS: dict[str, Any] = {
    "llm_calls": 0,
    "zero_cost_calls": 0,
    "response_cache_hits": 0,
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "cache_hit_tokens": 0,
    "cache_miss_tokens": 0,
    "spent_inr": 0.0,
    "saved_inr": 0.0,
}


def compute_usage_cost_inr(usage: dict[str, Any]) -> tuple[float, float]:
    """Return (actual_cost_inr, saved_by_kv_cache_inr) for a single LLM call."""
    if usage.get("provider") == "claude":
        hit_c = int(usage.get("prompt_cache_hit_tokens") or 0)
        saved_c = (hit_c / 1_000_000.0) * (claude_provider._PRICE_IN_PER_M - claude_provider._PRICE_CACHE_READ_PER_M)
        return round(claude_provider.compute_cost_usd(usage) * _USD_TO_INR, 5), round(saved_c * _USD_TO_INR, 5)
    hit = int(usage.get("prompt_cache_hit_tokens") or 0)
    miss = int(usage.get("prompt_cache_miss_tokens") or 0)
    comp = int(usage.get("completion_tokens") or 0)
    cost_usd = (
        (hit / 1_000_000.0) * _PRICE_CACHE_HIT_PER_M
        + (miss / 1_000_000.0) * _PRICE_CACHE_MISS_PER_M
        + (comp / 1_000_000.0) * _PRICE_COMPLETION_PER_M
    )
    saved_usd = (hit / 1_000_000.0) * (_PRICE_CACHE_MISS_PER_M - _PRICE_CACHE_HIT_PER_M)
    return round(cost_usd * _USD_TO_INR, 5), round(saved_usd * _USD_TO_INR, 5)


def record_zero_cost_turn(is_cache_hit: bool = False) -> None:
    SESSION_ECONOMY_STATS["zero_cost_calls"] += 1
    if is_cache_hit:
        SESSION_ECONOMY_STATS["response_cache_hits"] += 1
    # Typical un-optimized multi-hop LLM turn (~6k prompt + ~800 completion) would cost ~₹0.18
    SESSION_ECONOMY_STATS["saved_inr"] = round(float(SESSION_ECONOMY_STATS["saved_inr"]) + 0.18, 4)


def _record_llm_usage(usage: dict[str, int]) -> None:
    cost_inr, kv_saved_inr = compute_usage_cost_inr(usage)
    SESSION_ECONOMY_STATS["llm_calls"] += 1
    SESSION_ECONOMY_STATS["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
    SESSION_ECONOMY_STATS["completion_tokens"] += int(usage.get("completion_tokens") or 0)
    SESSION_ECONOMY_STATS["cache_hit_tokens"] += int(usage.get("prompt_cache_hit_tokens") or 0)
    SESSION_ECONOMY_STATS["cache_miss_tokens"] += int(usage.get("prompt_cache_miss_tokens") or 0)
    SESSION_ECONOMY_STATS["spent_inr"] = round(float(SESSION_ECONOMY_STATS["spent_inr"]) + cost_inr, 4)
    SESSION_ECONOMY_STATS["saved_inr"] = round(float(SESSION_ECONOMY_STATS["saved_inr"]) + kv_saved_inr, 4)


def get_economy_summary() -> dict[str, Any]:
    tot_p = int(SESSION_ECONOMY_STATS["prompt_tokens"])
    hit_p = int(SESSION_ECONOMY_STATS["cache_hit_tokens"])
    return {
        **SESSION_ECONOMY_STATS,
        "spent_inr": round(float(SESSION_ECONOMY_STATS["spent_inr"]), 3),
        "saved_inr": round(float(SESSION_ECONOMY_STATS["saved_inr"]), 2),
        "kv_cache_hit_pct": round((100.0 * hit_p / tot_p), 1) if tot_p > 0 else 0.0,
    }


def _read_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k:
                out[k] = v
    except Exception:
        pass
    return out


def _get_config() -> dict[str, str]:
    merged: dict[str, str] = {}
    # Load lowest-priority first: sibling/bundle/data .env -> process env -> explicit in-app Settings UI
    for p in reversed(_ENV_CANDIDATES):
        merged.update(_read_env_file(p))
    for k in ("DEEPSEEK_API_KEY", "DEEPSEEK_MODEL", "DEEPSEEK_BASE_URL", "GEMINI_API_KEY"):
        ev = os.environ.get(k)
        if ev and ev.strip():
            merged[k] = ev.strip()
    ui_cfg = user_settings.load_raw_settings()
    if ui_cfg.get("deepseek_api_key"):
        merged["DEEPSEEK_API_KEY"] = ui_cfg["deepseek_api_key"]
    if ui_cfg.get("deepseek_model") and (ui_cfg.get("deepseek_api_key") or not merged.get("DEEPSEEK_MODEL")):
        merged["DEEPSEEK_MODEL"] = ui_cfg["deepseek_model"]
    if ui_cfg.get("deepseek_base_url") and (ui_cfg.get("deepseek_api_key") or not merged.get("DEEPSEEK_BASE_URL")):
        merged["DEEPSEEK_BASE_URL"] = ui_cfg["deepseek_base_url"]
    if ui_cfg.get("gemini_api_key"):
        merged["GEMINI_API_KEY"] = ui_cfg["gemini_api_key"]
    return {
        "deepseek_key": (merged.get("DEEPSEEK_API_KEY") or "").strip(),
        "deepseek_model": _normalize_deepseek_model(merged.get("DEEPSEEK_MODEL")),
        "deepseek_base": (merged.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").strip() or "https://api.deepseek.com",
        "gemini_key": (merged.get("GEMINI_API_KEY") or "").strip(),
    }


def get_llm_status() -> dict[str, Any]:
    """Return safe LLM availability metadata + session economy stats (never includes secrets)."""
    cfg = _get_config()
    ds_ok = bool(cfg["deepseek_key"])
    gm_ok = bool(cfg["gemini_key"])
    ds_cooled = _is_deepseek_cooled_down(cfg["deepseek_key"]) if ds_ok else True
    cl_cfg = claude_provider.get_config()
    cl_ok = bool(cl_cfg["key"])
    if claude_provider.is_active():
        return {
            "provider": "claude",
            "configured": True,
            "claude_configured": True,
            "deepseek_configured": ds_ok,
            "gemini_configured": gm_ok,
            "failover_active": False,
            "model": cl_cfg["model"],
            "base_url": "https://api.anthropic.com",
            "economy": get_economy_summary(),
        }
    active_provider = "deepseek" if (ds_ok and not ds_cooled) else ("gemini" if gm_ok else ("deepseek" if ds_ok else "offline_kb"))
    active_model = cfg["deepseek_model"] if active_provider == "deepseek" else ("gemini-2.5-flash" if active_provider == "gemini" else "deterministic_kb")
    return {
        "provider": active_provider,
        "configured": ds_ok or gm_ok,
        "claude_configured": cl_ok,
        "deepseek_configured": ds_ok,
        "gemini_configured": gm_ok,
        "failover_active": bool(ds_ok and ds_cooled and gm_ok),
        "model": active_model,
        "base_url": cfg["deepseek_base"] if active_provider == "deepseek" else (GEMINI_OPENAI_BASE_URL if active_provider == "gemini" else ""),
        "economy": get_economy_summary(),
    }


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    s = raw.strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    i0 = s.find("{")
    i1 = s.rfind("}")
    if i0 >= 0 and i1 > i0:
        try:
            obj = json.loads(s[i0 : i1 + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def call_deepseek_json(
    system_prompt: str,
    messages: list[dict[str, Any]],
    *,
    max_tokens: int = 16384,
    reasoning_effort: str = "low",
    timeout_s: float = 75.0,
) -> tuple[dict[str, Any] | None, str]:
    """Call Claude (when configured), else DeepSeek, with automatic Gemini failover, expecting a JSON object."""
    if claude_provider.is_active():
        cl_txt, cl_mode = claude_provider.json_call(system_prompt, messages, max_tokens=max_tokens, timeout_s=max(timeout_s, 120.0))
        if cl_txt:
            parsed = _extract_json_object(cl_txt)
            if parsed is not None:
                return parsed, cl_mode
            return {"reply": cl_txt.strip(), "actions": [], "suggested_next_steps": []}, f"{cl_mode}_text"
    cfg = _get_config()
    ds_key = cfg["deepseek_key"]
    gm_key = cfg["gemini_key"]
    if not ds_key and not gm_key:
        return None, "no_llm_key"
    messages = _sanitize_for_openai(messages)

    full_msgs = [{"role": "system", "content": system_prompt}, *_sanitize_for_openai(messages)]
    last_err = "llm_failed"

    if ds_key and not _is_deepseek_cooled_down(ds_key):
        model = cfg["deepseek_model"]
        url = f"{cfg['deepseek_base'].rstrip('/')}/chat/completions"
        attempts: list[dict[str, Any]] = [
            {
                "model": model,
                "messages": full_msgs,
                "temperature": 0.1,
                "max_tokens": min(max_tokens, 8192),
                "response_format": {"type": "json_object"},
                **({"reasoning_effort": reasoning_effort} if "reasoner" in model and reasoning_effort in ("low", "medium", "high") else {}),
            },
            {
                "model": "deepseek-chat",
                "messages": full_msgs,
                "temperature": 0.1,
                "max_tokens": min(max_tokens, 8192),
                "response_format": {"type": "json_object"},
            },
        ]
        headers = {"Authorization": f"Bearer {ds_key}", "Content-Type": "application/json"}
        for idx, payload in enumerate(attempts):
            try:
                resp = httpx.post(url, headers=headers, json=payload, timeout=timeout_s)
                if resp.status_code in (401, 402, 403, 429):
                    _mark_deepseek_cooldown(ds_key, f"http_{resp.status_code}")
                    last_err = f"auth_or_quota_{resp.status_code}"
                    break
                if resp.status_code == 400 and idx + 1 < len(attempts):
                    last_err = "http_400"
                    continue
                if resp.status_code >= 500:
                    _mark_deepseek_cooldown(ds_key, f"http_{resp.status_code}", duration_s=90.0)
                    last_err = f"http_{resp.status_code}"
                    break
                resp.raise_for_status()
                _clear_deepseek_cooldown()
                data = resp.json()
                choice = (data.get("choices") or [{}])[0]
                content = (choice.get("message") or {}).get("content") or ""
                parsed = _extract_json_object(content)
                if parsed is not None:
                    return parsed, f"deepseek_{payload['model']}"
                if content.strip():
                    return {"reply": content.strip(), "actions": [], "suggested_next_steps": []}, f"deepseek_{payload['model']}_text"
                last_err = "empty_response"
            except httpx.TimeoutException:
                _mark_deepseek_cooldown(ds_key, "timeout", duration_s=60.0)
                last_err = "timeout"
                break
            except Exception as exc:
                last_err = f"error:{type(exc).__name__}"
                if idx + 1 >= len(attempts):
                    break

    # Seamless Gemini OpenAI-compatible failover
    if gm_key:
        g_url = f"{GEMINI_OPENAI_BASE_URL}/chat/completions"
        g_headers = {"Authorization": f"Bearer {gm_key}", "Content-Type": "application/json"}
        g_payload = {
            "model": "gemini-2.5-flash",
            "messages": [{"role": "system", "content": system_prompt + "\n\nIMPORTANT: Return valid JSON object."}, *messages],
            "temperature": 0.1,
            "max_tokens": min(max_tokens, 8192),
            "response_format": {"type": "json_object"},
        }
        try:
            resp = httpx.post(g_url, headers=g_headers, json=g_payload, timeout=timeout_s)
            if resp.status_code >= 400:
                g_payload.pop("response_format", None)
                resp = httpx.post(g_url, headers=g_headers, json=g_payload, timeout=timeout_s)
            resp.raise_for_status()
            data = resp.json()
            content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            parsed = _extract_json_object(content)
            if parsed is not None:
                return parsed, "gemini_2.5_flash"
            if content.strip():
                return {"reply": content.strip(), "actions": [], "suggested_next_steps": []}, "gemini_2.5_flash_text"
        except Exception as exc:
            last_err = f"gemini_error:{type(exc).__name__}"

    return None, last_err


def call_deepseek_text(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 8192,
    timeout_s: float = 55.0,
) -> str | None:
    """Call Claude (when configured), else DeepSeek, with automatic Gemini failover, for freeform technical review text."""
    if claude_provider.is_active():
        cl_out = claude_provider.text_call(system_prompt, user_prompt, max_tokens=max_tokens, timeout_s=max(timeout_s, 120.0))
        if cl_out:
            return cl_out
    cfg = _get_config()
    ds_key = cfg["deepseek_key"]
    gm_key = cfg["gemini_key"]
    msgs = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    if ds_key and not _is_deepseek_cooled_down(ds_key):
        url = f"{cfg['deepseek_base'].rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": cfg["deepseek_model"],
            "messages": msgs,
            "temperature": 0.15,
            "max_tokens": min(max_tokens, 8192),
        }
        try:
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {ds_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=timeout_s,
            )
            if resp.status_code in (401, 402, 403, 429):
                _mark_deepseek_cooldown(ds_key, f"http_{resp.status_code}")
            else:
                if resp.status_code >= 400 and payload["model"] != "deepseek-chat":
                    payload["model"] = "deepseek-chat"
                    resp = httpx.post(
                        url,
                        headers={"Authorization": f"Bearer {ds_key}", "Content-Type": "application/json"},
                        json=payload,
                        timeout=timeout_s,
                    )
                resp.raise_for_status()
                _clear_deepseek_cooldown()
                data = resp.json()
                txt = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                out = re.sub(r"\n{3,}", "\n\n", txt).strip()
                if out:
                    return out
        except Exception:
            pass

    if gm_key:
        try:
            resp = httpx.post(
                f"{GEMINI_OPENAI_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {gm_key}", "Content-Type": "application/json"},
                json={"model": "gemini-2.5-flash", "messages": msgs, "temperature": 0.15, "max_tokens": min(max_tokens, 8192)},
                timeout=timeout_s,
            )
            resp.raise_for_status()
            data = resp.json()
            txt = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            return re.sub(r"\n{3,}", "\n\n", txt).strip() or None
        except Exception:
            return None
    return None


def _extract_usage_stats(data: dict[str, Any]) -> dict[str, int]:
    usage = data.get("usage") or {}
    details = usage.get("prompt_tokens_details") or {}
    prompt_tok = int(usage.get("prompt_tokens") or 0)
    comp_tok = int(usage.get("completion_tokens") or 0)
    cache_hit = int(usage.get("prompt_cache_hit_tokens") or details.get("cached_tokens") or 0)
    cache_miss = int(usage.get("prompt_cache_miss_tokens") or max(0, prompt_tok - cache_hit))
    return {
        "prompt_tokens": prompt_tok,
        "completion_tokens": comp_tok,
        "prompt_cache_hit_tokens": cache_hit,
        "prompt_cache_miss_tokens": cache_miss,
    }


def call_deepseek_agent_turn(
    system_prompt: str,
    messages: list[dict[str, Any]],
    *,
    max_tokens: int = 1600,
    reasoning_effort: str = "low",
    prefer_fast_chat: bool = True,
    timeout_s: float = 55.0,
) -> tuple[dict[str, Any] | None, str, dict[str, int]]:
    """Call DeepSeek (with Gemini failover) with frozen system prefix + compact messages, returning (json, mode, usage)."""
    empty_usage = {"prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0}
    parsed, mode = call_deepseek_json(
        system_prompt,
        messages,
        max_tokens=max_tokens,
        reasoning_effort=reasoning_effort,
        timeout_s=timeout_s,
    )
    if parsed is None:
        return None, mode, empty_usage
    if "reply" in parsed and "status" not in parsed:
        parsed["status"] = "final"
    return parsed, mode, empty_usage


_INTERNAL_NOTE_RE = re.compile(
    r"(?im)^\s*[_*]*\s*(?:नोट|note)\s*:\s*.*KAPIL_SIR_INSTRUCTIONS.*$"
)


def salvage_clean_prose(raw: str) -> str:
    """Guarantee zero raw JSON wrappers (even truncated) and zero internal meta-notes in chat bubbles."""
    s = (raw or "").strip()
    if not s:
        return ""
    if s.startswith("```"):
        s_unfence = re.sub(r"^```(?:json|markdown|md)?\s*", "", s, flags=re.I)
        s_unfence = re.sub(r"\s*```$", "", s_unfence).strip()
        if s_unfence.startswith("{"):
            s = s_unfence

    if s.startswith("{") and ('"reply"' in s or '"status"' in s):
        parsed = _extract_json_object(s)
        if isinstance(parsed, dict):
            rep = str(parsed.get("reply") or parsed.get("thought") or "").strip()
            if rep:
                s = rep
        else:
            # Truncated JSON recovery: extract `"reply": "..."` even when cut off before closing `"}`!
            m_rep = re.search(r'"reply"\s*:\s*"((?:\\.|[^"\\])*)', s, flags=re.S)
            if m_rep:
                frag = m_rep.group(1)
                frag = re.sub(r"\\+$", "", frag)
                try:
                    s = json.loads(f'"{frag}"')
                except Exception:
                    s = (
                        frag.replace("\\n", "\n")
                        .replace('\\"', '"')
                        .replace("\\t", " ")
                        .replace("\\\\", "\\")
                    )
                s = s.strip()

    # Strip any leaked internal meta-directive lines referencing KAPIL_SIR_INSTRUCTIONS.md
    s = _INTERNAL_NOTE_RE.sub("", s)
    s = re.sub(r"KAPIL_SIR_INSTRUCTIONS\.md[^\n]*", "", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return s


def _parse_tool_calls_list(raw_tcs: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not isinstance(raw_tcs, list):
        return out
    for idx, tc in enumerate(raw_tcs):
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") or {}
        name = str(fn.get("name") or "").strip()
        if not name:
            continue
        raw_args = fn.get("arguments")
        args_dict: dict[str, Any] = {}
        if isinstance(raw_args, dict):
            args_dict = raw_args
            raw_args_str = json.dumps(raw_args, separators=(",", ":"), ensure_ascii=False)
        else:
            raw_args_str = str(raw_args or "{}").strip() or "{}"
            try:
                loaded = json.loads(raw_args_str)
                if isinstance(loaded, dict):
                    args_dict = loaded
            except Exception:
                ext = _extract_json_object(raw_args_str)
                if isinstance(ext, dict):
                    args_dict = ext
        tc_id = str(tc.get("id") or f"call_{idx}_{name}")
        out.append({
            "id": tc_id,
            "name": name,
            "args": args_dict,
            "raw": {
                "id": tc_id,
                "type": "function",
                "function": {"name": name, "arguments": raw_args_str},
            },
        })
    return out


THINKING_LEVEL_PROFILES: dict[str, dict[str, Any]] = {
    "fast": {
        "level": "fast",
        "label": "Fast",
        "model": "deepseek-chat",
        "is_reasoner": False,
        "temperature": 0.15,
        "max_tokens": 2200,
        "max_hops": 2,
        "timeout_s": 45.0,
    },
    "standard": {
        "level": "standard",
        "label": "Standard",
        "model": "deepseek-chat",
        "is_reasoner": False,
        "temperature": 0.20,
        "max_tokens": 4096,
        "max_hops": 4,
        "timeout_s": 60.0,
    },
    "high": {
        "level": "high",
        "label": "High",
        "model": "deepseek-reasoner",
        "is_reasoner": True,
        "temperature": None,
        "max_tokens": 6144,
        "max_hops": 5,
        "timeout_s": 90.0,
    },
    "max": {
        "level": "max",
        "label": "Max Deep",
        "model": "deepseek-reasoner",
        "is_reasoner": True,
        "temperature": None,
        "max_tokens": 8192,
        "max_hops": 6,
        "timeout_s": 110.0,
    },
}


def resolve_thinking_profile(thinking_level: str | None = None) -> dict[str, Any]:
    """Normalize user thinking_level ('fast' | 'standard' | 'high' | 'max') to canonical LLM execution parameters."""
    raw = str(thinking_level or "standard").strip().lower()
    aliases = {
        "low": "fast",
        "quick": "fast",
        "eco": "standard",
        "normal": "standard",
        "medium": "standard",
        "balanced": "standard",
        "deep": "high",
        "reasoner": "high",
        "max_deep": "max",
        "ultra": "max",
    }
    norm = aliases.get(raw, raw)
    if norm not in THINKING_LEVEL_PROFILES:
        norm = "standard"
    return dict(THINKING_LEVEL_PROFILES[norm])


def _sanitize_for_openai(msgs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop Claude's stored content blocks before sending history to an OpenAI-compatible API."""
    return [
        {k: v for k, v in m.items() if k != claude_provider.ANTHROPIC_CONTENT_KEY} if isinstance(m, dict) and claude_provider.ANTHROPIC_CONTENT_KEY in m else m
        for m in msgs
    ]


def _strip_reasoning_for_chat_fallback(msgs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in _sanitize_for_openai(msgs):
        if isinstance(m, dict) and "reasoning_content" in m:
            mc = dict(m)
            mc.pop("reasoning_content", None)
            out.append(mc)
        else:
            out.append(m)
    return out


def call_deepseek_tools_turn(
    system_prompt: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    *,
    thinking_level: str = "standard",
    max_tokens: int | None = None,
    temperature: float | None = 0.2,
    prefer_fast_chat: bool = True,
    timeout_s: float | None = None,
) -> tuple[dict[str, Any] | None, str, dict[str, int]]:
    """Native Function/Tool-Calling turn: Claude (when configured), else DeepSeek, + Automatic Gemini Failover."""
    if claude_provider.is_active():
        cl_prof = resolve_thinking_profile(thinking_level)
        cl_res, cl_mode, cl_usage = claude_provider.tools_turn(
            system_prompt, messages, tools,
            level=cl_prof["level"], max_tokens=int(max_tokens or cl_prof["max_tokens"]),
            timeout_s=float(timeout_s or cl_prof["timeout_s"]),
        )
        if cl_usage.get("completion_tokens"):
            _record_llm_usage(cl_usage)
        if cl_res is not None:
            cl_res["content"] = salvage_clean_prose(cl_res["content"])
            return cl_res, cl_mode, cl_usage
    cfg = _get_config()
    ds_key = cfg["deepseek_key"]
    gm_key = cfg["gemini_key"]
    empty_usage = {"prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0}
    if not ds_key and not gm_key:
        return None, "no_llm_key", empty_usage

    prof = resolve_thinking_profile(thinking_level)
    is_reasoner = bool(prof["is_reasoner"])
    eff_max_tokens = min(int(max_tokens or prof["max_tokens"]), 8192)
    eff_timeout = float(timeout_s or prof["timeout_s"])
    full_msgs = [{"role": "system", "content": system_prompt}, *_sanitize_for_openai(messages)]
    last_err = "llm_failed"

    # 1. Primary DeepSeek path (skipped immediately during 402/401 cooldown)
    if ds_key and not _is_deepseek_cooled_down(ds_key):
        model_name = prof["model"] if is_reasoner else ("deepseek-chat" if prefer_fast_chat else cfg["deepseek_model"])
        url = f"{cfg['deepseek_base'].rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": model_name,
            "messages": full_msgs,
            "max_tokens": eff_max_tokens,
        }
        if is_reasoner or "reasoner" in model_name.lower():
            payload["thinking"] = {"type": "enabled"}
            if prof["level"] == "max":
                payload["reasoning_effort"] = "high"
        else:
            payload["temperature"] = float(prof["temperature"] if temperature is None else temperature)
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        headers = {"Authorization": f"Bearer {ds_key}", "Content-Type": "application/json"}
        try:
            resp = httpx.post(url, headers=headers, json=payload, timeout=eff_timeout)
            if resp.status_code in (401, 402, 403, 429):
                _mark_deepseek_cooldown(ds_key, f"http_{resp.status_code}")
                last_err = f"auth_or_quota_{resp.status_code}"
            else:
                if resp.status_code >= 400 and payload["model"] != "deepseek-chat":
                    fallback_payload = dict(payload)
                    fallback_payload.pop("thinking", None)
                    fallback_payload.pop("reasoning_effort", None)
                    fallback_payload["model"] = "deepseek-chat"
                    fallback_payload["messages"] = _strip_reasoning_for_chat_fallback(full_msgs)
                    fallback_payload["temperature"] = 0.2
                    fallback_payload["max_tokens"] = min(eff_max_tokens, 4096)
                    resp = httpx.post(url, headers=headers, json=fallback_payload, timeout=eff_timeout)
                    payload = fallback_payload
                if resp.status_code >= 500:
                    _mark_deepseek_cooldown(ds_key, f"http_{resp.status_code}", duration_s=90.0)
                    last_err = f"http_{resp.status_code}"
                else:
                    resp.raise_for_status()
                    _clear_deepseek_cooldown()
                    data = resp.json()
                    u_stats = _extract_usage_stats(data)
                    _record_llm_usage(u_stats)
                    choice = (data.get("choices") or [{}])[0]
                    msg_obj = choice.get("message") or {}
                    raw_content = str(msg_obj.get("content") or "")
                    raw_reasoning = str(msg_obj.get("reasoning_content") or "")
                    clean_content = salvage_clean_prose(raw_content)
                    tool_calls = _parse_tool_calls_list(msg_obj.get("tool_calls"))
                    raw_assistant_msg: dict[str, Any] = {"role": "assistant", "content": raw_content or ""}
                    if "reasoner" in str(payload["model"]).lower():
                        raw_assistant_msg["reasoning_content"] = raw_reasoning
                    if tool_calls:
                        raw_assistant_msg["tool_calls"] = [tc["raw"] for tc in tool_calls]
                    return (
                        {
                            "content": clean_content,
                            "reasoning": raw_reasoning.strip(),
                            "tool_calls": tool_calls,
                            "finish_reason": choice.get("finish_reason") or "stop",
                            "raw_assistant_msg": raw_assistant_msg,
                            "thinking_level": prof["level"],
                        },
                        f"deepseek_{payload['model']}",
                        u_stats,
                    )
        except httpx.TimeoutException:
            _mark_deepseek_cooldown(ds_key, "timeout", duration_s=60.0)
            last_err = "timeout"
        except Exception as exc:
            last_err = f"error:{type(exc).__name__}"

    # 2. Automatic Gemini OpenAI-Compatible Tool-Calling Failover
    if gm_key:
        g_models = ["gemini-2.5-pro", "gemini-2.5-flash"] if is_reasoner else ["gemini-2.5-flash"]
        g_url = f"{GEMINI_OPENAI_BASE_URL}/chat/completions"
        g_headers = {"Authorization": f"Bearer {gm_key}", "Content-Type": "application/json"}
        clean_msgs = _strip_reasoning_for_chat_fallback(full_msgs)
        eff_temp = 0.2 if temperature is None else float(temperature)
        for gm_model in g_models:
            g_payload: dict[str, Any] = {
                "model": gm_model,
                "messages": clean_msgs,
                "max_tokens": eff_max_tokens,
                "temperature": eff_temp,
            }
            if tools:
                g_payload["tools"] = tools
                g_payload["tool_choice"] = "auto"
            try:
                resp = httpx.post(g_url, headers=g_headers, json=g_payload, timeout=eff_timeout)
                if resp.status_code >= 400 and gm_model != "gemini-2.5-flash":
                    continue
                resp.raise_for_status()
                data = resp.json()
                u_stats = _extract_usage_stats(data)
                _record_llm_usage(u_stats)
                choice = (data.get("choices") or [{}])[0]
                msg_obj = choice.get("message") or {}
                raw_content = str(msg_obj.get("content") or "")
                clean_content = salvage_clean_prose(raw_content)
                tool_calls = _parse_tool_calls_list(msg_obj.get("tool_calls"))
                raw_assistant_msg = {"role": "assistant", "content": raw_content or ""}
                if tool_calls:
                    raw_assistant_msg["tool_calls"] = [tc["raw"] for tc in tool_calls]
                return (
                    {
                        "content": clean_content,
                        "reasoning": "",
                        "tool_calls": tool_calls,
                        "finish_reason": choice.get("finish_reason") or "stop",
                        "raw_assistant_msg": raw_assistant_msg,
                        "thinking_level": prof["level"],
                    },
                    f"gemini_{gm_model}",
                    u_stats,
                )
            except Exception as exc:
                last_err = f"gemini_error:{type(exc).__name__}"

    return None, last_err, empty_usage


def stream_deepseek_tools_turn(
    system_prompt: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    *,
    thinking_level: str = "standard",
    max_tokens: int | None = None,
    temperature: float | None = 0.2,
    timeout_s: float | None = None,
):
    """Stream live reasoning, tokens, and native tool_calls from Claude (when configured) or DeepSeek, with Gemini SSE failover."""
    if claude_provider.is_active():
        cl_prof = resolve_thinking_profile(thinking_level)
        for ev_type, ev_payload in claude_provider.stream_tools_turn(
            system_prompt, messages, tools,
            level=cl_prof["level"], max_tokens=int(max_tokens or cl_prof["max_tokens"]),
            timeout_s=float(timeout_s or cl_prof["timeout_s"]),
        ):
            if ev_type == "turn_end":
                if ev_payload["usage"].get("completion_tokens"):
                    _record_llm_usage(ev_payload["usage"])
                ev_payload["content"] = salvage_clean_prose(ev_payload["content"])
                yield (ev_type, ev_payload)
                return
            if ev_type == "error":
                if ev_payload["usage"].get("completion_tokens"):
                    _record_llm_usage(ev_payload["usage"])
                break  # fall through to DeepSeek / Gemini
            yield (ev_type, ev_payload)
    cfg = _get_config()
    ds_key = cfg["deepseek_key"]
    gm_key = cfg["gemini_key"]
    empty_usage = {"prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0}
    if not ds_key and not gm_key:
        yield ("error", {"reason": "no_llm_key", "usage": empty_usage})
        return

    prof = resolve_thinking_profile(thinking_level)
    is_reasoner = bool(prof["is_reasoner"])
    eff_max_tokens = min(int(max_tokens or prof["max_tokens"]), 8192)
    eff_timeout = float(timeout_s or prof["timeout_s"])
    full_msgs = [{"role": "system", "content": system_prompt}, *_sanitize_for_openai(messages)]

    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    tc_accum: dict[int, dict[str, str]] = {}
    u_stats = dict(empty_usage)
    finish_reason = "stop"

    def _reset_buffers() -> None:
        nonlocal u_stats, finish_reason
        content_parts.clear()
        reasoning_parts.clear()
        tc_accum.clear()
        u_stats = dict(empty_usage)
        finish_reason = "stop"

    def _consume_stream(endpoint_url: str, auth_headers: dict[str, str], req_payload: dict[str, Any]) -> int:
        nonlocal u_stats, finish_reason
        with httpx.stream("POST", endpoint_url, headers=auth_headers, json=req_payload, timeout=eff_timeout) as resp:
            if resp.status_code >= 400:
                return resp.status_code
            for raw_line in resp.iter_lines():
                if not raw_line:
                    continue
                line = raw_line.strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                except Exception:
                    continue
                if chunk.get("usage"):
                    u_stats = _extract_usage_stats(chunk)
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                c0 = choices[0]
                if c0.get("finish_reason"):
                    finish_reason = str(c0["finish_reason"])
                delta = c0.get("delta") or {}
                r_piece = delta.get("reasoning_content")
                if r_piece:
                    reasoning_parts.append(r_piece)
                    yield ("reasoning", r_piece)
                txt_piece = delta.get("content")
                if txt_piece:
                    content_parts.append(txt_piece)
                    yield ("delta", txt_piece)
                for tc_d in delta.get("tool_calls") or []:
                    idx = int(tc_d.get("index", 0))
                    slot = tc_accum.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                    if tc_d.get("id"):
                        slot["id"] = str(tc_d["id"])
                    fn_d = tc_d.get("function") or {}
                    if fn_d.get("name"):
                        slot["name"] += str(fn_d["name"])
                    if fn_d.get("arguments"):
                        slot["arguments"] += str(fn_d["arguments"])
            return 200

    active_mode = ""
    active_model_used = ""
    http_code = 500

    # 1. Try Primary DeepSeek SSE Stream (unless in 401/402/403/429 cooldown)
    if ds_key and not _is_deepseek_cooled_down(ds_key):
        model_name = prof["model"]
        ds_url = f"{cfg['deepseek_base'].rstrip('/')}/chat/completions"
        ds_headers = {"Authorization": f"Bearer {ds_key}", "Content-Type": "application/json"}
        payload: dict[str, Any] = {
            "model": model_name,
            "messages": full_msgs,
            "max_tokens": eff_max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if is_reasoner:
            payload["thinking"] = {"type": "enabled"}
            if prof["level"] == "max":
                payload["reasoning_effort"] = "high"
        else:
            payload["temperature"] = float(prof["temperature"] if temperature is None else temperature)
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        try:
            gen = _consume_stream(ds_url, ds_headers, payload)
            try:
                while True:
                    yield next(gen)
            except StopIteration as stop_ex:
                http_code = int(stop_ex.value or 200)

            if http_code in (401, 402, 403, 429):
                _mark_deepseek_cooldown(ds_key, f"http_{http_code}")
            elif http_code >= 400 and model_name != "deepseek-chat":
                _reset_buffers()
                model_name = "deepseek-chat"
                fb_payload = dict(payload)
                fb_payload.pop("thinking", None)
                fb_payload.pop("reasoning_effort", None)
                fb_payload["model"] = "deepseek-chat"
                fb_payload["messages"] = _strip_reasoning_for_chat_fallback(full_msgs)
                fb_payload["temperature"] = 0.2
                fb_payload["max_tokens"] = min(eff_max_tokens, 4096)
                gen2 = _consume_stream(ds_url, ds_headers, fb_payload)
                try:
                    while True:
                        yield next(gen2)
                except StopIteration as stop_ex2:
                    http_code = int(stop_ex2.value or 200)

            if http_code == 200 and (content_parts or tc_accum or reasoning_parts):
                _clear_deepseek_cooldown()
                active_mode = f"deepseek_{model_name}"
                active_model_used = model_name
            elif http_code >= 500:
                _mark_deepseek_cooldown(ds_key, f"http_{http_code}", duration_s=90.0)
        except httpx.TimeoutException:
            _mark_deepseek_cooldown(ds_key, "timeout", duration_s=60.0)
            http_code = 504
        except Exception:
            http_code = 502

    # 2. Seamless Gemini OpenAI-Compatible SSE Stream Failover (+ non-stream safety net!)
    if not active_mode and gm_key:
        _reset_buffers()
        g_models = ["gemini-2.5-pro", "gemini-2.5-flash"] if is_reasoner else ["gemini-2.5-flash"]
        g_url = f"{GEMINI_OPENAI_BASE_URL}/chat/completions"
        g_headers = {"Authorization": f"Bearer {gm_key}", "Content-Type": "application/json"}
        clean_msgs = _strip_reasoning_for_chat_fallback(full_msgs)
        eff_temp = 0.2 if temperature is None else float(temperature)
        for gm_model in g_models:
            _reset_buffers()
            g_payload: dict[str, Any] = {
                "model": gm_model,
                "messages": clean_msgs,
                "max_tokens": eff_max_tokens,
                "temperature": eff_temp,
                "stream": True,
            }
            if tools:
                g_payload["tools"] = tools
                g_payload["tool_choice"] = "auto"
            try:
                gen_g = _consume_stream(g_url, g_headers, g_payload)
                try:
                    while True:
                        yield next(gen_g)
                except StopIteration as stop_g:
                    http_code = int(stop_g.value or 200)
                if http_code == 200 and (content_parts or tc_accum):
                    active_mode = f"gemini_{gm_model}"
                    active_model_used = gm_model
                    break
            except Exception:
                http_code = 502

        # Final non-streaming safety net if SSE chunked framing had empty body
        if not active_mode:
            sync_res, sync_mode, sync_u = call_deepseek_tools_turn(
                system_prompt,
                messages,
                tools=tools,
                thinking_level=thinking_level,
                max_tokens=eff_max_tokens,
                temperature=temperature,
                timeout_s=eff_timeout,
            )
            if sync_res:
                if sync_res.get("content"):
                    yield ("delta", sync_res["content"])
                yield (
                    "turn_end",
                    {
                        "content": sync_res.get("content", ""),
                        "reasoning": sync_res.get("reasoning", ""),
                        "tool_calls": sync_res.get("tool_calls") or [],
                        "finish_reason": sync_res.get("finish_reason") or "stop",
                        "raw_assistant_msg": sync_res["raw_assistant_msg"],
                        "mode": sync_mode,
                        "thinking_level": prof["level"],
                        "usage": sync_u,
                    },
                )
                return

    if not active_mode:
        yield ("error", {"reason": f"http_{http_code}", "usage": empty_usage})
        return

    if u_stats.get("prompt_tokens", 0) > 0 or u_stats.get("completion_tokens", 0) > 0:
        _record_llm_usage(u_stats)

    raw_content = "".join(content_parts)
    raw_reasoning = "".join(reasoning_parts)
    clean_content = salvage_clean_prose(raw_content)
    raw_tc_list = [
        {
            "id": slot["id"] or f"call_{idx}_{slot['name']}",
            "type": "function",
            "function": {"name": slot["name"], "arguments": slot["arguments"] or "{}"},
        }
        for idx, slot in sorted(tc_accum.items())
        if slot["name"]
    ]
    tool_calls = _parse_tool_calls_list(raw_tc_list)
    raw_assistant_msg: dict[str, Any] = {"role": "assistant", "content": raw_content or ""}
    if "reasoner" in active_model_used.lower():
        raw_assistant_msg["reasoning_content"] = raw_reasoning
    if tool_calls:
        raw_assistant_msg["tool_calls"] = [tc["raw"] for tc in tool_calls]

    yield (
        "turn_end",
        {
            "content": clean_content,
            "reasoning": raw_reasoning.strip(),
            "tool_calls": tool_calls,
            "finish_reason": finish_reason,
            "raw_assistant_msg": raw_assistant_msg,
            "mode": active_mode,
            "thinking_level": prof["level"],
            "usage": u_stats,
        },
    )


def analyze_diagram_vision(
    png_b64: str,
    prompt: str,
    gemini_api_key: str | None = None,
) -> str | None:
    """Inspect a PNG bridge diagram visually when Gemini multimodal key is available (never throws)."""
    if not png_b64:
        return None
    raw_b64 = png_b64.split(",", 1)[1] if "," in png_b64 else png_b64
    try:
        img_bytes = base64.b64decode(raw_b64)
        if len(img_bytes) < 100:
            return None
    except Exception:
        return None

    cfg = _get_config()
    g_key = (gemini_api_key or cfg.get("gemini_key") or "").strip()
    if not g_key:
        return None
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=g_key)
        part = types.Part.from_bytes(data=img_bytes, mime_type="image/png")
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[prompt, part],
        )
        return (resp.text or "").strip() or None
    except Exception:
        return None
