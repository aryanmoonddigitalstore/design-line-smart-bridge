"""Resilient Indian Voice Service (TTS + STT Fallback) for BOTH In-App AIs (v5.10 — K-65).

Provides:
  - Clean engineering-aware text preprocessing (strips Markdown, code blocks,
    HTML/details tags, emojis; expands IRC units like mm², kg/m³, kNm, c/c, D/C).
  - Server-side Indian Hindi & Indian English MP3 synthesis (`gtts` with `tld="co.in"`
    primary for zero-skew reliability + `edge_tts` fallback) with an in-memory LRU
    cache (32 clips) so repeat playback is instantaneous.
  - Optional lazy-loaded local `faster_whisper` STT fallback for browsers without
    native Web Speech API (`SpeechRecognition`).
"""

from __future__ import annotations

import asyncio
import importlib.util
import io
import os
import re
import tempfile
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

DEFAULT_HI_VOICE = "gtts-hi-IN"
DEFAULT_EN_VOICE = "gtts-en-IN"
ALLOWED_VOICES: dict[str, dict[str, str]] = {
    "gtts-hi-IN": {"lang": "hi-IN", "label": "Hindi / Hinglish (India)", "provider": "gtts"},
    "gtts-en-IN": {"lang": "en-IN", "label": "English (India)", "provider": "gtts"},
    "hi-IN-SwaraNeural": {"lang": "hi-IN", "label": "Hindi Neural (Swara)", "provider": "edge_tts"},
    "en-IN-NeerjaNeural": {"lang": "en-IN", "label": "English Neural (Neerja)", "provider": "edge_tts"},
}

_TTS_CACHE_MAX = 32
_TTS_CACHE_LOCK = threading.Lock()
_TTS_CACHE: OrderedDict[tuple[str, str], bytes] = OrderedDict()

_WHISPER_LOCK = threading.Lock()
_WHISPER_MODEL: Any = None

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_DETAILS_RE = re.compile(r"<details\b[^>]*>.*?</details>", re.IGNORECASE | re.DOTALL)
_FENCED_CODE_RE = re.compile(r"```[\s\S]*?```")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_URL_RE = re.compile(r"https?://\S+")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")


def _pkg_available(mod_name: str) -> bool:
    try:
        return importlib.util.find_spec(mod_name) is not None
    except Exception:
        return False


def clean_text_for_speech(text: str, max_chars: int = 1400) -> str:
    """Convert Markdown/HTML AI reply into natural spoken text for civil engineers."""
    s = str(text or "")
    if not s.strip():
        return ""

    # Remove collapsible thinking/code blocks and fenced code blocks completely
    s = _DETAILS_RE.sub(" ", s)
    s = _FENCED_CODE_RE.sub(" ", s)
    s = _MD_LINK_RE.sub(r"\1", s)
    s = _URL_RE.sub(" ", s)
    s = _INLINE_CODE_RE.sub(r"\1", s)
    s = _HTML_TAG_RE.sub(" ", s)

    # Decode common HTML entities
    for ent, rep in (
        ("&amp;", " and "),
        ("&lt;", " less than "),
        ("&gt;", " greater than "),
        ("&quot;", " "),
        ("&#39;", "'"),
        ("&nbsp;", " "),
        ("&rarr;", " to "),
        ("&larr;", " "),
        ("&uarr;", " "),
    ):
        s = s.replace(ent, rep)

    # Strip Markdown table divider lines & heading/list prefixes
    lines_out: list[str] = []
    for raw_line in s.splitlines():
        ln = raw_line.strip()
        if not ln:
            continue
        if re.fullmatch(r"[\|\-\:\s]+", ln):
            continue
        ln = re.sub(r"^#{1,6}\s+", "", ln)
        ln = re.sub(r"^[\-\*\+•▪◦]+\s+", "", ln)
        ln = re.sub(r"^\|\s*|\s*\|$", "", ln)
        ln = ln.replace("|", ", ")
        lines_out.append(ln)
    s = ". ".join(lines_out)

    # Strip Markdown bold/italic/strikethrough/blockquote markers
    s = re.sub(r"[*_~>#]", " ", s)

    # Expand civil engineering units & symbols for clear Indian pronunciation
    unit_replacements = (
        ("kg/m³", " kg per cubic meter "),
        ("kg/m3", " kg per cubic meter "),
        ("mm²", " square millimeter "),
        ("mm2", " square millimeter "),
        ("m³", " cubic meter "),
        ("m²", " square meter "),
        ("kNm", " kilonewton meter "),
        ("kN", " kilonewton "),
        ("MPa", " megapascal "),
        ("c/c", " center to center "),
        ("D/C", " D by C ratio "),
        ("₹", " rupees "),
        ("Ø", " diameter "),
        ("ø", " diameter "),
        ("°", " degree "),
        ("×", " by "),
        ("→", " to "),
        ("->", " to "),
        ("≥", " greater than or equal to "),
        (">=", " greater than or equal to "),
        ("≤", " less than or equal to "),
        ("<=", " less than or equal to "),
        ("±", " plus or minus "),
    )
    for tok, spoken in unit_replacements:
        s = s.replace(tok, spoken)

    # Strip emojis & decorative glyphs while retaining Latin, Devanagari, digits & punctuation
    s = re.sub(r"[^\w\s\u0900-\u097F\.\,\!\?\:\;\-\(\)\/\'\"\%।]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"([\.।!\?])[\s\.।]+", r"\1 ", s)
    s = re.sub(r",\s*,+", ", ", s).strip()

    if len(s) > max_chars:
        cut = s[:max_chars]
        best_end = max(cut.rfind("।"), cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        if best_end > int(max_chars * 0.45):
            s = cut[: best_end + 1].strip()
        else:
            last_sp = cut.rfind(" ")
            s = (cut[:last_sp] if last_sp > 0 else cut).strip() + "."

    return s


def detect_speech_lang(text: str, requested_lang: str = "auto", requested_voice: str = "") -> tuple[str, str]:
    """Select optimal Indian voice (Hindi/Hinglish vs Indian English)."""
    dev_count = len(_DEVANAGARI_RE.findall(text or ""))
    req_v = str(requested_voice or "").strip()
    if req_v in ALLOWED_VOICES:
        if dev_count >= 3 and ALLOWED_VOICES[req_v]["lang"].startswith("en"):
            return "hi-IN", DEFAULT_HI_VOICE
        return ALLOWED_VOICES[req_v]["lang"], req_v

    req = str(requested_lang or "auto").strip().lower()
    if dev_count >= 3:
        return "hi-IN", DEFAULT_HI_VOICE
    if req.startswith("hi"):
        return "hi-IN", DEFAULT_HI_VOICE
    if req.startswith("en"):
        return "en-IN", DEFAULT_EN_VOICE
    return "en-IN", DEFAULT_EN_VOICE


def _synthesize_gtts_sync(cleaned: str, lang_code: str) -> bytes:
    from gtts import gTTS

    g_lang = "hi" if lang_code.lower().startswith("hi") else "en"
    buf = io.BytesIO()
    tts = gTTS(text=cleaned, lang=g_lang, tld="co.in", slow=False)
    tts.write_to_fp(buf)
    data = buf.getvalue()
    if not data:
        raise RuntimeError("gTTS returned empty MP3 buffer.")
    return data


async def _synthesize_edge_tts_async(cleaned: str, lang_code: str) -> tuple[bytes, str]:
    import edge_tts

    edge_voice = "hi-IN-SwaraNeural" if lang_code.lower().startswith("hi") else "en-IN-NeerjaNeural"
    comm = edge_tts.Communicate(cleaned, voice=edge_voice, rate="+4%")
    chunks: list[bytes] = []
    async for chunk in comm.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
    data = b"".join(chunks)
    if not data:
        raise RuntimeError("edge_tts returned empty MP3 buffer.")
    return data, edge_voice


async def synthesize_speech_mp3(
    text: str,
    lang: str = "auto",
    voice: str = "",
    rate: str = "+4%",
) -> tuple[bytes, str, str]:
    """Synthesize clear Indian speech MP3 (gTTS Indian primary, edge_tts fallback) with LRU cache."""
    cleaned = clean_text_for_speech(text)
    if not cleaned:
        raise ValueError("No speakable text found in the message.")

    lang_code, chosen_voice = detect_speech_lang(cleaned, requested_lang=lang, requested_voice=voice)
    cache_key = (lang_code, cleaned)

    with _TTS_CACHE_LOCK:
        cached = _TTS_CACHE.get(cache_key)
        if cached:
            _TTS_CACHE.move_to_end(cache_key)
            return cached, chosen_voice, cleaned

    audio_bytes = b""
    used_voice = chosen_voice
    last_err: Exception | None = None

    # Primary: gTTS Indian accent (fast, clock-skew-proof, zero 403)
    if _pkg_available("gtts"):
        try:
            audio_bytes = await asyncio.wait_for(
                asyncio.to_thread(_synthesize_gtts_sync, cleaned, lang_code),
                timeout=15.0,
            )
            used_voice = DEFAULT_HI_VOICE if lang_code.startswith("hi") else DEFAULT_EN_VOICE
        except Exception as exc:
            last_err = exc

    # Secondary: edge_tts neural fallback
    if not audio_bytes and _pkg_available("edge_tts"):
        try:
            audio_bytes, used_voice = await asyncio.wait_for(
                _synthesize_edge_tts_async(cleaned, lang_code),
                timeout=10.0,
            )
        except Exception as exc:
            last_err = exc

    if not audio_bytes:
        raise RuntimeError(f"Server TTS failed ({last_err or 'no backend available'})")

    with _TTS_CACHE_LOCK:
        _TTS_CACHE[cache_key] = audio_bytes
        _TTS_CACHE.move_to_end(cache_key)
        while len(_TTS_CACHE) > _TTS_CACHE_MAX:
            _TTS_CACHE.popitem(last=False)

    return audio_bytes, used_voice, cleaned


def _get_whisper_model() -> Any:
    global _WHISPER_MODEL
    if _WHISPER_MODEL is not None:
        return _WHISPER_MODEL
    with _WHISPER_LOCK:
        if _WHISPER_MODEL is None:
            from faster_whisper import WhisperModel
            _WHISPER_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
        return _WHISPER_MODEL


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "voice.webm",
    lang: str = "auto",
) -> dict[str, Any]:
    """Fallback local speech-to-text via faster_whisper (lazy-loaded on demand)."""
    if not audio_bytes:
        raise ValueError("Empty audio upload.")
    if len(audio_bytes) > 15 * 1024 * 1024:
        raise ValueError("Audio clip exceeds 15 MB limit.")

    ext = Path(filename or "voice.webm").suffix.lower()
    if ext not in {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4"}:
        ext = ".webm"

    req = str(lang or "auto").strip().lower()
    whisper_lang = "hi" if req.startswith("hi") else ("en" if req.startswith("en") else None)

    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tf:
            tf.write(audio_bytes)
            tmp_path = tf.name

        model = _get_whisper_model()
        segments, info = model.transcribe(
            tmp_path,
            language=whisper_lang,
            vad_filter=True,
            beam_size=1,
        )
        text = " ".join(seg.text.strip() for seg in segments if getattr(seg, "text", "").strip()).strip()
        return {
            "ok": True,
            "text": text,
            "language": getattr(info, "language", whisper_lang or "auto"),
        }
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def get_voice_status() -> dict[str, Any]:
    """Report voice capabilities for frontend & diagnostics."""
    gtts_ok = _pkg_available("gtts")
    edge_ok = _pkg_available("edge_tts")
    whisper_ok = _pkg_available("faster_whisper")
    tts_backend = "gtts" if gtts_ok else ("edge_tts" if edge_ok else "browser_speech_synthesis")
    return {
        "ok": True,
        "tts_ready": gtts_ok or edge_ok,
        "tts_backend": tts_backend,
        "stt_fallback_ready": whisper_ok,
        "stt_backend": "web_speech_api_with_faster_whisper_fallback" if whisper_ok else "web_speech_api",
        "default_voices": {"hi-IN": DEFAULT_HI_VOICE, "en-IN": DEFAULT_EN_VOICE},
        "voices": [
            {"id": vid, **meta}
            for vid, meta in ALLOWED_VOICES.items()
        ],
    }
