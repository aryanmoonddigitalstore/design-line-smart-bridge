"""Claude provider for the AI Assistant: format conversion, routing and fallback, against a mocked Messages API.

No network: every request goes to an in-process mock transport that replays Server-Sent Events.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import anthropic  # noqa: E402
import httpx  # noqa: E402

from app import claude_provider, llm_provider, user_settings  # noqa: E402

TOOLS = [{
    "type": "function",
    "function": {
        "name": "search_kb",
        "description": "Search the knowledge base.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
}]


def _sse(events: list[dict]) -> bytes:
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def _message_events(blocks: list[dict], stop_reason: str) -> list[dict]:
    ev: list[dict] = [{
        "type": "message_start",
        "message": {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": [],
                    "stop_reason": None, "stop_sequence": None,
                    "usage": {"input_tokens": 100, "output_tokens": 1, "cache_read_input_tokens": 50, "cache_creation_input_tokens": 10}},
    }]
    for i, b in enumerate(blocks):
        if b["type"] == "thinking":
            ev.append({"type": "content_block_start", "index": i, "content_block": {"type": "thinking", "thinking": "", "signature": ""}})
            ev.append({"type": "content_block_delta", "index": i, "delta": {"type": "thinking_delta", "thinking": b["thinking"]}})
            ev.append({"type": "content_block_delta", "index": i, "delta": {"type": "signature_delta", "signature": "sig123"}})
        elif b["type"] == "text":
            ev.append({"type": "content_block_start", "index": i, "content_block": {"type": "text", "text": ""}})
            ev.append({"type": "content_block_delta", "index": i, "delta": {"type": "text_delta", "text": b["text"]}})
        elif b["type"] == "tool_use":
            ev.append({"type": "content_block_start", "index": i, "content_block": {"type": "tool_use", "id": b["id"], "name": b["name"], "input": {}}})
            ev.append({"type": "content_block_delta", "index": i, "delta": {"type": "input_json_delta", "partial_json": json.dumps(b["input"])}})
        ev.append({"type": "content_block_stop", "index": i})
    ev.append({"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None}, "usage": {"output_tokens": 40}})
    ev.append({"type": "message_stop"})
    return ev


class _Mock:
    def __init__(self, replies: list[tuple[int, bytes]]):
        self.replies = list(replies)
        self.requests: list[dict] = []
        self.headers: list[dict] = []

    def __call__(self, request):
        self.requests.append(json.loads(request.content or b"{}"))
        self.headers.append(dict(request.headers))
        status, body = self.replies.pop(0)
        ctype = "text/event-stream" if status == 200 else "application/json"
        return httpx.Response(status, content=body, headers={"content-type": ctype})


@pytest.fixture
def claude_on(monkeypatch):
    for env_k in ("DEEPSEEK_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(env_k, raising=False)
    monkeypatch.setattr(llm_provider, "_ENV_CANDIDATES", [])
    monkeypatch.setattr(user_settings, "load_raw_settings", lambda: {
        **user_settings._DEFAULT_SETTINGS, "anthropic_api_key": "sk-ant-test-not-real", "deepseek_api_key": "", "gemini_api_key": "",
    })
    holder: dict = {}

    def install(replies):
        mock = _Mock(replies)
        holder["mock"] = mock
        monkeypatch.setattr(claude_provider, "_client", lambda timeout_s: anthropic.Anthropic(
            api_key="sk-ant-test-not-real", max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(mock))))
        return mock

    return install


def test_status_reports_claude_when_key_set(claude_on):
    st = llm_provider.get_llm_status()
    assert st["provider"] == "claude" and st["model"] == "claude-opus-5-5" and st["configured"] is True
    assert "sk-ant" not in json.dumps(st)


def test_tool_loop_round_trip_echoes_blocks(claude_on):
    mock = claude_on([
        (200, _sse(_message_events([
            {"type": "thinking", "thinking": "Need the code clause."},
            {"type": "text", "text": "Checking IRC 6."},
            {"type": "tool_use", "id": "toolu_01", "name": "search_kb", "input": {"query": "IRC 6 impact factor"}},
        ], "tool_use"))),
        (200, _sse(_message_events([{"type": "text", "text": "Impact factor is per IRC:6 cl. 208."}], "end_turn"))),
    ])
    msgs = [{"role": "user", "content": "What impact factor applies?"}]
    res, mode, usage = llm_provider.call_deepseek_tools_turn("SYS", msgs, tools=TOOLS, thinking_level="standard")
    assert mode == "claude_claude-opus-5-5"
    assert res["tool_calls"][0]["name"] == "search_kb" and res["tool_calls"][0]["args"] == {"query": "IRC 6 impact factor"}
    assert res["reasoning"] == "Need the code clause."
    assert usage["prompt_cache_hit_tokens"] == 50 and usage["completion_tokens"] == 40

    req1 = mock.requests[0]
    assert req1["model"] == "claude-opus-5-5"
    assert req1["thinking"]["type"] == "adaptive" and req1["output_config"]["effort"] == "medium"
    assert req1["tools"][0]["input_schema"]["required"] == ["query"] and req1["tool_choice"] == {"type": "auto"}
    assert req1["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in mock.headers[0].get("anthropic-beta", "")
    assert "temperature" not in req1 and req1["system"] == "SYS"

    # Hop 2: the app appends the raw assistant msg + an OpenAI-style tool result.
    msgs += [res["raw_assistant_msg"], {"role": "tool", "tool_call_id": "toolu_01", "content": '{"hits":1}'}]
    res2, _, _ = llm_provider.call_deepseek_tools_turn("SYS", msgs, tools=TOOLS)
    assert res2["content"].startswith("Impact factor") and not res2["tool_calls"]
    req2 = mock.requests[1]
    a_turn = req2["messages"][1]
    assert a_turn["role"] == "assistant"
    assert [b["type"] for b in a_turn["content"]] == ["thinking", "text", "tool_use"]
    assert a_turn["content"][0]["signature"] == "sig123"  # thinking echoed unchanged
    assert req2["messages"][2] == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_01", "content": '{"hits":1}'}]}


def test_stream_yields_reasoning_and_deltas(claude_on):
    claude_on([(200, _sse(_message_events([
        {"type": "thinking", "thinking": "Plan."}, {"type": "text", "text": "Hello engineer."}], "end_turn")))])
    evs = list(llm_provider.stream_deepseek_tools_turn("SYS", [{"role": "user", "content": "hi"}], tools=TOOLS))
    kinds = [k for k, _ in evs]
    assert kinds == ["reasoning", "delta", "turn_end"]
    assert evs[-1][1]["content"] == "Hello engineer." and evs[-1][1]["mode"].startswith("claude_")


def test_refusal_and_http_error_fall_back(claude_on, monkeypatch):
    claude_on([(200, _sse(_message_events([{"type": "text", "text": ""}], "refusal")))])
    res, mode, _ = llm_provider.call_deepseek_tools_turn("SYS", [{"role": "user", "content": "x"}], tools=TOOLS)
    assert res is None and mode == "no_llm_key"  # no DeepSeek/Gemini key in this test: falls through cleanly

    claude_on([(401, b'{"type":"error","error":{"type":"authentication_error","message":"invalid x-api-key"}}')])
    evs = list(llm_provider.stream_deepseek_tools_turn("SYS", [{"role": "user", "content": "x"}], tools=TOOLS))
    assert evs[-1][0] == "error"


def test_openai_paths_never_see_claude_blocks():
    msgs = [{"role": "assistant", "content": "a", claude_provider.ANTHROPIC_CONTENT_KEY: [{"type": "text", "text": "a"}]}]
    assert llm_provider._sanitize_for_openai(msgs) == [{"role": "assistant", "content": "a"}]
    assert llm_provider._strip_reasoning_for_chat_fallback(msgs) == [{"role": "assistant", "content": "a"}]


def test_message_conversion_edge_cases():
    sys_extra, out = claude_provider.convert_messages([
        {"role": "assistant", "content": "orphan first"},
        {"role": "system", "content": "extra rule"},
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "call 0!", "type": "function", "function": {"name": "f", "arguments": "{\"a\":1}"}}]},
        {"role": "tool", "tool_call_id": "call 0!", "content": "r1"},
    ])
    assert sys_extra == "extra rule"
    assert out[0]["role"] == "user"
    assert out[1]["content"][0] == {"type": "tool_use", "id": "call_0_", "name": "f", "input": {"a": 1}}
    assert out[2]["content"][0]["tool_use_id"] == "call_0_"


def test_settings_roundtrip_masks_key(tmp_path, monkeypatch):
    monkeypatch.setattr(user_settings, "SETTINGS_PATH", tmp_path / "settings.json")
    pub = user_settings.update_settings({"anthropic_api_key": "sk-ant-abcdef123456", "llm_primary": "deepseek"})
    assert pub["anthropic_configured"] is True and pub["llm_primary"] == "deepseek"
    assert "abcdef123456" not in json.dumps(pub)
    pub = user_settings.update_settings({"clear_anthropic_key": True, "llm_primary": "claude"})
    assert pub["anthropic_configured"] is False
