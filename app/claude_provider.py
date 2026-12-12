"""Anthropic Claude provider for the Design Line Smart Bridge AI Assistant.

Claude runs as the primary model when an Anthropic API key is configured (Settings UI field
`anthropic_api_key`, or the ANTHROPIC_API_KEY environment variable). `llm_provider` falls back to
DeepSeek and then Gemini when Claude is not configured, refuses, or fails.

The rest of the app speaks the OpenAI chat format (system/user/assistant/tool messages, `tool_calls`,
`{"type": "function", ...}` tools). This module converts that format to the Messages API and converts
the reply back into the same dict shapes `llm_provider` returns for DeepSeek, so every caller stays
unchanged. The assistant turn keeps Claude's exact content blocks under `_anthropic_content`, so the
next hop of a tool loop echoes thinking/tool_use blocks back unchanged, as the API requires.

NEVER logs, returns, or exposes the raw API key.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Iterator

from app import user_settings

DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
ANTHROPIC_CONTENT_KEY = "_anthropic_content"

# Opus 5.5 pricing (USD per 1M tokens): input 4, output 20, cache read 0.20, cache write (5 min) 1.25x input.
_PRICE_IN_PER_M = 4.0
_PRICE_OUT_PER_M = 20.0
_PRICE_CACHE_READ_PER_M = 0.20
_PRICE_CACHE_WRITE_PER_M = 5.0

# App thinking levels -> Claude effort. Opus 5.5 always thinks; effort is the only depth control.
_EFFORT_BY_LEVEL = {"fast": "low", "standard": "medium", "high": "high", "max": "xhigh"}

_FALLBACK_BETA = "server-side-fallback-2026-07-01"
_TOOL_ID_RE = re.compile(r"[^a-zA-Z0-9_-]")
_EMPTY_USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0}


# ---------------------------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------------------------

def get_config() -> dict[str, str]:
    raw = user_settings.load_raw_settings()
    key = str(raw.get("anthropic_api_key") or "").strip() or (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    model = str(raw.get("claude_model") or "").strip() or (os.environ.get("CLAUDE_MODEL") or "").strip() or DEFAULT_CLAUDE_MODEL
    primary = str(raw.get("llm_primary") or "claude").strip().lower()
    return {"key": key, "model": model, "primary": primary}


def is_active() -> bool:
    """Claude is used first when a key is set and the user has not chosen DeepSeek as primary."""
    cfg = get_config()
    return bool(cfg["key"]) and cfg["primary"] != "deepseek"


def _client(timeout_s: float):
    import anthropic

    return anthropic.Anthropic(api_key=get_config()["key"], timeout=timeout_s, max_retries=2)


def test_connection() -> dict[str, Any]:
    """Cheap connectivity check for the Settings 'Test AI' button (no tokens spent)."""
    import anthropic

    cfg = get_config()
    if not cfg["key"]:
        return {"ok": False, "provider": "Claude", "detail": "No Anthropic API key configured."}
    try:
        m = _client(15.0).models.retrieve(cfg["model"])
        return {"ok": True, "provider": "Claude", "model": m.id, "detail": f"Connected to Anthropic API successfully ({m.display_name})."}
    except anthropic.AuthenticationError:
        return {"ok": False, "provider": "Claude", "detail": "Anthropic rejected the API key (401). Verify the key."}
    except anthropic.NotFoundError:
        return {"ok": False, "provider": "Claude", "detail": f"Model '{cfg['model']}' was not found for this key."}
    except anthropic.APIStatusError as exc:
        return {"ok": False, "provider": "Claude", "detail": f"Anthropic returned HTTP {exc.status_code}."}
    except anthropic.APIConnectionError:
        return {"ok": False, "provider": "Claude", "detail": "Could not reach api.anthropic.com (network)."}


def compute_cost_usd(usage: dict[str, Any]) -> float:
    return (
        int(usage.get("claude_input_tokens") or 0) * _PRICE_IN_PER_M
        + int(usage.get("completion_tokens") or 0) * _PRICE_OUT_PER_M
        + int(usage.get("prompt_cache_hit_tokens") or 0) * _PRICE_CACHE_READ_PER_M
        + int(usage.get("claude_cache_write_tokens") or 0) * _PRICE_CACHE_WRITE_PER_M
    ) / 1_000_000.0


# ---------------------------------------------------------------------------------------------
# OpenAI chat format -> Messages API
# ---------------------------------------------------------------------------------------------

def _tool_id(raw: Any, idx: int) -> str:
    s = _TOOL_ID_RE.sub("_", str(raw or "")) or f"call_{idx}"
    return s[:64]


def convert_tools(tools: list[dict[str, Any]] | None, *, eager: bool) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for t in tools or []:
        fn = t.get("function") if isinstance(t, dict) and t.get("type") == "function" else t
        if not isinstance(fn, dict) or not fn.get("name"):
            continue
        schema = fn.get("parameters") or fn.get("input_schema") or {"type": "object", "properties": {}}
        item: dict[str, Any] = {"name": str(fn["name"]), "description": str(fn.get("description") or ""), "input_schema": schema}
        if eager:
            item["eager_input_streaming"] = True
        out.append(item)
    return out


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(p.get("text") or "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return str(content or "")


def convert_messages(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Return (extra_system_text, anthropic_messages) from OpenAI-style chat messages."""
    extra_system: list[str] = []
    out: list[dict[str, Any]] = []

    def push(role: str, blocks: list[dict[str, Any]]) -> None:
        if not blocks:
            return
        if out and out[-1]["role"] == role:
            out[-1]["content"].extend(blocks)
        else:
            out.append({"role": role, "content": list(blocks)})

    for idx, m in enumerate(messages or []):
        if not isinstance(m, dict):
            continue
        role = str(m.get("role") or "")
        if role == "system":
            txt = _text_of(m.get("content")).strip()
            if txt:
                extra_system.append(txt)
        elif role == "user":
            txt = _text_of(m.get("content"))
            if txt.strip():
                push("user", [{"type": "text", "text": txt}])
        elif role == "assistant":
            stored = m.get(ANTHROPIC_CONTENT_KEY)
            if isinstance(stored, list) and stored:
                push("assistant", [dict(b) for b in stored])
                continue
            blocks: list[dict[str, Any]] = []
            txt = _text_of(m.get("content"))
            if txt.strip():
                blocks.append({"type": "text", "text": txt})
            for j, tc in enumerate(m.get("tool_calls") or []):
                fn = (tc or {}).get("function") or {}
                args = fn.get("arguments")
                if isinstance(args, str):
                    try:
                        args = json.loads(args or "{}")
                    except Exception:
                        args = {}
                blocks.append({
                    "type": "tool_use",
                    "id": _tool_id(tc.get("id"), j),
                    "name": str(fn.get("name") or "tool"),
                    "input": args if isinstance(args, dict) else {},
                })
            push("assistant", blocks)
        elif role == "tool":
            push("user", [{
                "type": "tool_result",
                "tool_use_id": _tool_id(m.get("tool_call_id"), idx),
                "content": _text_of(m.get("content")) or "{}",
            }])

    # The Messages API requires the first message to be a user turn.
    while out and out[0]["role"] != "user":
        out.pop(0)
    return "\n\n".join(extra_system), out


def _block_dicts(content: list[Any]) -> list[dict[str, Any]]:
    """SDK content blocks -> plain JSON dicts, ready to echo back on the next request."""
    blocks = [b.to_dict() if hasattr(b, "to_dict") else dict(b) for b in content]
    # After a mid-output fallback, thinking/tool_use blocks before the last `fallback` block are not echoed.
    last_fb = max((i for i, b in enumerate(blocks) if b.get("type") == "fallback"), default=-1)
    if last_fb > 0:
        drop = {"thinking", "redacted_thinking", "tool_use"}
        blocks = [b for i, b in enumerate(blocks) if i >= last_fb or b.get("type") not in drop]
    return blocks


def _usage_stats(usage: Any) -> dict[str, Any]:
    inp = int(getattr(usage, "input_tokens", 0) or 0)
    out = int(getattr(usage, "output_tokens", 0) or 0)
    c_read = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
    c_write = int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
    return {
        "prompt_tokens": inp + c_read + c_write,
        "completion_tokens": out,
        "prompt_cache_hit_tokens": c_read,
        "prompt_cache_miss_tokens": inp + c_write,
        "provider": "claude",
        "claude_input_tokens": inp,
        "claude_cache_write_tokens": c_write,
    }


def _turn_result(msg: Any, level: str) -> dict[str, Any]:
    blocks = _block_dicts(msg.content)
    texts = [b.get("text") or "" for b in blocks if b.get("type") == "text"]
    thoughts = [b.get("thinking") or "" for b in blocks if b.get("type") == "thinking"]
    truncated = msg.stop_reason == "max_tokens"
    tool_calls: list[dict[str, Any]] = []
    if not truncated:  # a tool input cut off by max_tokens may parse as a partial object: never run it
        for b in blocks:
            if b.get("type") != "tool_use":
                continue
            args = b.get("input") if isinstance(b.get("input"), dict) else {}
            raw = {"id": b["id"], "type": "function", "function": {"name": b["name"], "arguments": json.dumps(args, ensure_ascii=False)}}
            tool_calls.append({"id": b["id"], "name": b["name"], "args": args, "raw": raw})
    raw_content = "".join(texts)
    raw_assistant_msg: dict[str, Any] = {"role": "assistant", "content": raw_content, ANTHROPIC_CONTENT_KEY: blocks}
    if tool_calls:
        raw_assistant_msg["tool_calls"] = [tc["raw"] for tc in tool_calls]
    return {
        "content": raw_content,
        "reasoning": "\n\n".join(t for t in thoughts if t).strip(),
        "tool_calls": tool_calls,
        "finish_reason": "tool_calls" if tool_calls else ("length" if truncated else "stop"),
        "raw_assistant_msg": raw_assistant_msg,
        "thinking_level": level,
    }


def _request_kwargs(system_prompt: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None,
                    *, level: str, max_tokens: int, eager: bool) -> dict[str, Any]:
    extra_sys, a_msgs = convert_messages(messages)
    system = system_prompt + (f"\n\n{extra_sys}" if extra_sys else "")
    kw: dict[str, Any] = {
        "model": get_config()["model"],
        "max_tokens": max(int(max_tokens), 16000),  # thinking counts against max_tokens on Opus 5.5
        "system": system,
        "messages": a_msgs,
        "thinking": {"type": "adaptive", "display": "summarized"},
        "output_config": {"effort": _EFFORT_BY_LEVEL.get(level, "medium")},
        "cache_control": {"type": "ephemeral"},
        "betas": [_FALLBACK_BETA],
        "extra_body": {"fallbacks": "default"},
    }
    a_tools = convert_tools(tools, eager=eager)
    if a_tools:
        kw["tools"] = a_tools
        kw["tool_choice"] = {"type": "auto"}
    return kw


# ---------------------------------------------------------------------------------------------
# Calls used by llm_provider (same return shapes as the DeepSeek functions)
# ---------------------------------------------------------------------------------------------

def tools_turn(system_prompt: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, *,
               level: str = "standard", max_tokens: int = 16000, timeout_s: float = 120.0
               ) -> tuple[dict[str, Any] | None, str, dict[str, Any]]:
    """One non-streamed tool-calling turn. Returns (result, mode, usage) or (None, error, usage)."""
    import anthropic

    if not is_active():
        return None, "claude_not_configured", dict(_EMPTY_USAGE)
    kw = _request_kwargs(system_prompt, messages, tools, level=level, max_tokens=max_tokens, eager=False)
    if not kw["messages"]:
        return None, "claude_no_messages", dict(_EMPTY_USAGE)
    try:
        # Streamed under the hood so long thinking never hits an HTTP timeout.
        with _client(max(timeout_s, 120.0)).beta.messages.stream(**kw) as stream:
            msg = stream.get_final_message()
    except anthropic.APIStatusError as exc:
        return None, f"claude_http_{exc.status_code}", dict(_EMPTY_USAGE)
    except anthropic.APIConnectionError:
        return None, "claude_connection_error", dict(_EMPTY_USAGE)
    usage = _usage_stats(msg.usage)
    if msg.stop_reason == "refusal":
        return None, "claude_refusal", usage
    return _turn_result(msg, level), f"claude_{msg.model}", usage


def stream_tools_turn(system_prompt: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, *,
                      level: str = "standard", max_tokens: int = 16000, timeout_s: float = 120.0
                      ) -> Iterator[tuple[str, Any]]:
    """Yield ("reasoning", str) / ("delta", str) events, then ("turn_end", dict) or ("error", dict).

    An "error" before any delta lets the caller fall back to another provider cleanly.
    """
    import anthropic

    if not is_active():
        yield ("error", {"reason": "claude_not_configured", "usage": dict(_EMPTY_USAGE), "emitted": False})
        return
    emitted = False
    for eager in (True, False):
        kw = _request_kwargs(system_prompt, messages, tools, level=level, max_tokens=max_tokens, eager=eager)
        if not kw["messages"]:
            yield ("error", {"reason": "claude_no_messages", "usage": dict(_EMPTY_USAGE), "emitted": False})
            return
        try:
            with _client(max(timeout_s, 120.0)).beta.messages.stream(**kw) as stream:
                for event in stream:
                    if event.type == "content_block_delta":
                        d = event.delta
                        if d.type == "thinking_delta" and d.thinking:
                            emitted = True
                            yield ("reasoning", d.thinking)
                        elif d.type == "text_delta" and d.text:
                            emitted = True
                            yield ("delta", d.text)
                msg = stream.get_final_message()
        except ValueError:
            # Eager tool input the SDK could not parse at all: re-issue once with buffered (validated) input.
            if eager and not emitted:
                continue
            yield ("error", {"reason": "claude_invalid_tool_json", "usage": dict(_EMPTY_USAGE), "emitted": emitted})
            return
        except anthropic.APIStatusError as exc:
            yield ("error", {"reason": f"claude_http_{exc.status_code}", "usage": dict(_EMPTY_USAGE), "emitted": emitted})
            return
        except anthropic.APIConnectionError:
            yield ("error", {"reason": "claude_connection_error", "usage": dict(_EMPTY_USAGE), "emitted": emitted})
            return
        usage = _usage_stats(msg.usage)
        if msg.stop_reason == "refusal":
            yield ("error", {"reason": "claude_refusal", "usage": usage, "emitted": emitted})
            return
        res = _turn_result(msg, level)
        yield ("turn_end", {**res, "mode": f"claude_{msg.model}", "usage": usage})
        return


def json_call(system_prompt: str, messages: list[dict[str, Any]], *, max_tokens: int = 16000, timeout_s: float = 120.0
              ) -> tuple[str | None, str]:
    """Plain-text turn for callers that expect a JSON object back; parsing stays in llm_provider."""
    res, mode, _usage = tools_turn(
        system_prompt + "\n\nIMPORTANT: Reply with one valid JSON object only, no prose around it.",
        messages, None, level="fast", max_tokens=max_tokens, timeout_s=timeout_s,
    )
    return (res["content"] if res else None), mode


def text_call(system_prompt: str, user_prompt: str, *, max_tokens: int = 8192, timeout_s: float = 120.0) -> str | None:
    res, _mode, _usage = tools_turn(system_prompt, [{"role": "user", "content": user_prompt}], None,
                                    level="fast", max_tokens=max_tokens, timeout_s=timeout_s)
    txt = (res or {}).get("content") or ""
    return re.sub(r"\n{3,}", "\n\n", txt).strip() or None
