/* ==========================================================================
 * Design Line Smart Bridge v5.10 — Unified Speak & Listen Voice Engine (K-65)
 * Shared by BOTH Main `AI Assistant` and Separate `Template AI`:
 *   - Speak (Mic Input): Web Speech API live Hindi/English recognition with
 *     automatic MediaRecorder -> `/api/ai/stt` (faster_whisper) fallback.
 *   - Listen (Audio Output): Per-message Listen + Auto-Listen toggle via
 *     `/api/ai/tts` Indian MP3 with automatic offline `speechSynthesis` fallback.
 *   - Global Barge-In Coordinator: Zero overlapping audio; mic stops speaker.
 * ========================================================================== */
(function () {
  "use strict";

  const STORAGE_LANG = "dl.voice.lang";
  const STORAGE_AUTO_PREFIX = "dl.voice.auto.";

  function readStorage(key, fallback) {
    try {
      const v = localStorage.getItem(key);
      return v == null ? fallback : v;
    } catch (_) {
      return fallback;
    }
  }

  function writeStorage(key, val) {
    try {
      localStorage.setItem(key, String(val));
    } catch (_) {}
  }

  function showNotice(msg) {
    try {
      if (typeof toast === "function") {
        toast(msg);
        return;
      }
    } catch (_) {}
    console.info("[DL_VOICE]", msg);
  }

  const SpeechRecCtor = window.SpeechRecognition || window.webkitSpeechRecognition || null;

  const vState = {
    lang: (function () {
      const saved = readStorage(STORAGE_LANG, "hi-IN");
      return saved === "en-IN" ? "en-IN" : "hi-IN";
    })(),
    autoListen: {
      main_ai: readStorage(STORAGE_AUTO_PREFIX + "main_ai", "0") === "1",
      template_ai: readStorage(STORAGE_AUTO_PREFIX + "template_ai", "0") === "1",
    },
    // Playback state
    speakingKey: null,
    speakingScope: null,
    speakingLoading: false,
    speakSession: 0,
    activeAudio: null,
    activeObjectUrl: null,
    activeFetchCtrl: null,
    // Mic state
    listeningScope: null,
    listeningMode: null, // "webspeech" | "recorder" | null
    transcribingScope: null,
    activeRec: null,
    activeRecorder: null,
    activeStream: null,
    manualStop: false,
    listeners: new Set(),
  };

  function emitChange() {
    const snap = getSnapshot();
    vState.listeners.forEach(fn => {
      try {
        fn(snap);
      } catch (err) {
        console.warn("[DL_VOICE] listener error:", err);
      }
    });
  }

  function getSnapshot() {
    return {
      lang: vState.lang,
      autoListen: { ...vState.autoListen },
      speakingKey: vState.speakingKey,
      speakingScope: vState.speakingScope,
      speakingLoading: vState.speakingLoading,
      listeningScope: vState.listeningScope,
      transcribingScope: vState.transcribingScope,
      hasWebSpeech: Boolean(SpeechRecCtor),
      hasRecorder: Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && typeof MediaRecorder !== "undefined"),
    };
  }

  // Clean Markdown/HTML text cleanly for client-side fallback TTS
  function cleanTextForSpeechClient(raw) {
    let s = String(raw || "");
    if (!s.trim()) return "";
    s = s
      .replace(/<details\b[^>]*>[\s\S]*?<\/details>/gi, " ")
      .replace(/```[\s\S]*?```/g, " ")
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/https?:\/\/\S+/g, " ")
      .replace(/`([^`]+)`/g, "$1")
      .replace(/<[^>]+>/g, " ")
      .replace(/&amp;/g, " and ")
      .replace(/&nbsp;/g, " ")
      .replace(/[*_~>#|]/g, " ")
      .replace(/kg\/m[³3]/g, " kg per cubic meter ")
      .replace(/mm[²2]/g, " square millimeter ")
      .replace(/m³|m3/g, " cubic meter ")
      .replace(/kNm/g, " kilonewton meter ")
      .replace(/\bkN\b/g, " kilonewton ")
      .replace(/\bMPa\b/g, " megapascal ")
      .replace(/c\/c/g, " center to center ")
      .replace(/D\/C/g, " D by C ratio ")
      .replace(/[Øø]/g, " diameter ")
      .replace(/°/g, " degree ")
      .replace(/×/g, " by ")
      .replace(/→|->/g, " to ")
      .replace(/≥|>=/g, " greater than or equal to ")
      .replace(/≤|<=/g, " less than or equal to ")
      .replace(/₹/g, " rupees ")
      .replace(/[\u2600-\u27BF\uD83C-\uDBFF\uDC00-\uDFFF✦⚡🧠🔊🎙📐🧱✓⚠★📸📖📎👁↩●▶]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    if (s.length > 1400) {
      const cut = s.slice(0, 1400);
      const end = Math.max(cut.lastIndexOf("।"), cut.lastIndexOf(". "), cut.lastIndexOf("! "));
      s = end > 600 ? cut.slice(0, end + 1).trim() : cut.trim() + ".";
    }
    return s;
  }

  function hasDevanagari(text) {
    const m = String(text || "").match(/[\u0900-\u097F]/g);
    return Boolean(m && m.length >= 3);
  }

  // -------------------------------------------------------------------------
  // AUDIO PLAYBACK (LISTEN)
  // -------------------------------------------------------------------------
  function stopSpeaking() {
    vState.speakSession += 1;
    if (vState.activeFetchCtrl) {
      try { vState.activeFetchCtrl.abort(); } catch (_) {}
      vState.activeFetchCtrl = null;
    }
    if (vState.activeAudio) {
      try {
        vState.activeAudio.onplaying = null;
        vState.activeAudio.onended = null;
        vState.activeAudio.onerror = null;
        vState.activeAudio.pause();
        vState.activeAudio.src = "";
      } catch (_) {}
      vState.activeAudio = null;
    }
    if (vState.activeObjectUrl) {
      try { URL.revokeObjectURL(vState.activeObjectUrl); } catch (_) {}
      vState.activeObjectUrl = null;
    }
    if (window.speechSynthesis) {
      try { window.speechSynthesis.cancel(); } catch (_) {}
    }
    const changed = Boolean(vState.speakingKey || vState.speakingLoading);
    vState.speakingKey = null;
    vState.speakingScope = null;
    vState.speakingLoading = false;
    if (changed) emitChange();
  }

  function pickBrowserVoice(wantHindi) {
    if (!window.speechSynthesis || typeof window.speechSynthesis.getVoices !== "function") return null;
    const voices = window.speechSynthesis.getVoices() || [];
    if (!voices.length) return null;
    if (wantHindi) {
      return (
        voices.find(v => /hi[-_]in/i.test(v.lang) && /swara|google|natural|neural/i.test(v.name)) ||
        voices.find(v => /hi[-_]in/i.test(v.lang)) ||
        voices.find(v => /^hi/i.test(v.lang)) ||
        voices.find(v => /en[-_]in/i.test(v.lang)) ||
        null
      );
    }
    return (
      voices.find(v => /en[-_]in/i.test(v.lang) && /neerja|google|natural|neural|heera/i.test(v.name)) ||
      voices.find(v => /en[-_]in/i.test(v.lang)) ||
      voices.find(v => /^en/i.test(v.lang)) ||
      null
    );
  }

  function speakViaBrowserFallback(cleaned, sessionId, key, scope) {
    if (sessionId !== vState.speakSession) return;
    if (!window.speechSynthesis || typeof SpeechSynthesisUtterance === "undefined") {
      if (sessionId === vState.speakSession) {
        vState.speakingKey = null;
        vState.speakingScope = null;
        vState.speakingLoading = false;
        emitChange();
        showNotice("Voice playback is not supported in this browser.");
      }
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const wantHi = hasDevanagari(cleaned) || vState.lang === "hi-IN";
      const utter = new SpeechSynthesisUtterance(cleaned);
      utter.lang = wantHi ? "hi-IN" : "en-IN";
      utter.rate = 1.03;
      const chosen = pickBrowserVoice(wantHi);
      if (chosen) utter.voice = chosen;

      utter.onstart = () => {
        if (sessionId !== vState.speakSession) return;
        vState.speakingLoading = false;
        vState.speakingKey = key;
        vState.speakingScope = scope;
        emitChange();
      };
      utter.onend = () => {
        if (sessionId !== vState.speakSession) return;
        vState.speakingKey = null;
        vState.speakingScope = null;
        vState.speakingLoading = false;
        emitChange();
      };
      utter.onerror = () => {
        if (sessionId !== vState.speakSession) return;
        vState.speakingKey = null;
        vState.speakingScope = null;
        vState.speakingLoading = false;
        emitChange();
      };
      vState.speakingLoading = false;
      emitChange();
      window.speechSynthesis.speak(utter);
    } catch (_) {
      if (sessionId === vState.speakSession) {
        vState.speakingKey = null;
        vState.speakingScope = null;
        vState.speakingLoading = false;
        emitChange();
      }
    }
  }

  async function speak(rawText, opts = {}) {
    const cleaned = cleanTextForSpeechClient(rawText);
    if (!cleaned) {
      showNotice("इस संदेश में पढ़ने योग्य टेक्स्ट नहीं है।");
      return false;
    }

    const scope = opts.scope || "main_ai";
    const key = opts.key || `${scope}:msg`;
    const reqLang = opts.lang || "auto";

    stopSpeaking();
    const sessionId = vState.speakSession;
    vState.speakingKey = key;
    vState.speakingScope = scope;
    vState.speakingLoading = true;
    emitChange();

    const ctrl = new AbortController();
    vState.activeFetchCtrl = ctrl;

    try {
      const resp = await fetch("/api/ai/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: cleaned, lang: reqLang }),
        signal: ctrl.signal,
      });
      if (sessionId !== vState.speakSession) return false;

      if (!resp.ok) {
        throw new Error(`TTS HTTP ${resp.status}`);
      }
      const blob = await resp.blob();
      if (sessionId !== vState.speakSession) return false;
      if (!blob || blob.size < 200) {
        throw new Error("Empty TTS audio");
      }

      const objUrl = URL.createObjectURL(blob);
      const audio = new Audio(objUrl);
      vState.activeObjectUrl = objUrl;
      vState.activeAudio = audio;
      vState.activeFetchCtrl = null;

      audio.onplaying = () => {
        if (sessionId !== vState.speakSession) return;
        vState.speakingLoading = false;
        emitChange();
      };
      audio.onended = () => {
        if (sessionId !== vState.speakSession) return;
        stopSpeaking();
      };
      audio.onerror = () => {
        if (sessionId !== vState.speakSession) return;
        // Fallback smoothly to browser offline voice if audio decode fails
        if (vState.activeObjectUrl) {
          try { URL.revokeObjectURL(vState.activeObjectUrl); } catch (_) {}
          vState.activeObjectUrl = null;
        }
        vState.activeAudio = null;
        speakViaBrowserFallback(cleaned, sessionId, key, scope);
      };

      await audio.play();
      return true;
    } catch (err) {
      if (sessionId !== vState.speakSession) return false;
      vState.activeFetchCtrl = null;
      if (err && err.name === "AbortError") return false;
      if (err && err.name === "NotAllowedError") {
        // Autoplay policy blocked unattended auto-listen playback — clean silent reset
        stopSpeaking();
        showNotice("ऑडियो सुनने के लिए मैसेज पर 🔊 Listen बटन दबाएँ।");
        return false;
      }
      // Server offline / 503 -> automatic offline browser SpeechSynthesis fallback!
      speakViaBrowserFallback(cleaned, sessionId, key, scope);
      return true;
    }
  }

  function toggleSpeak(rawText, opts = {}) {
    const key = opts.key || `${opts.scope || "main_ai"}:msg`;
    if (vState.speakingKey === key) {
      stopSpeaking();
      return false;
    }
    speak(rawText, opts);
    return true;
  }

  function isSpeaking(key) {
    if (!key) return Boolean(vState.speakingKey);
    return vState.speakingKey === key;
  }

  function isSpeakingLoading(key) {
    return Boolean(vState.speakingLoading && (!key || vState.speakingKey === key));
  }

  // -------------------------------------------------------------------------
  // VOICE INPUT (SPEAK / MICROPHONE)
  // -------------------------------------------------------------------------
  function releaseRecorderStream() {
    if (vState.activeStream) {
      try {
        vState.activeStream.getTracks().forEach(t => t.stop());
      } catch (_) {}
      vState.activeStream = null;
    }
    vState.activeRecorder = null;
  }

  function stopListening(manual = true) {
    vState.manualStop = Boolean(manual);
    if (vState.activeRec) {
      try {
        vState.activeRec.stop();
      } catch (_) {}
      vState.activeRec = null;
    }
    if (vState.activeRecorder && vState.activeRecorder.state === "recording") {
      try {
        vState.activeRecorder.stop();
      } catch (_) {}
      return;
    }
    releaseRecorderStream();
    const had = Boolean(vState.listeningScope);
    vState.listeningScope = null;
    vState.listeningMode = null;
    if (had) emitChange();
  }

  function resolveInput(opts) {
    if (typeof opts.getInputEl === "function") return opts.getInputEl();
    return opts.inputEl || null;
  }

  async function startMediaRecorderFallback(opts) {
    const scope = opts.scope || "main_ai";
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
      showNotice("इस ब्राउज़र में माइक (Speech Input) उपलब्ध नहीं है। Chrome या Edge का उपयोग करें।");
      return false;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks = [];
      const rec = new MediaRecorder(stream);
      vState.activeStream = stream;
      vState.activeRecorder = rec;
      vState.listeningScope = scope;
      vState.listeningMode = "recorder";
      vState.manualStop = false;
      emitChange();

      rec.ondataavailable = ev => {
        if (ev.data && ev.data.size > 0) chunks.push(ev.data);
      };
      rec.onstop = async () => {
        releaseRecorderStream();
        vState.listeningScope = null;
        vState.listeningMode = null;
        if (!chunks.length) {
          emitChange();
          return;
        }
        vState.transcribingScope = scope;
        emitChange();
        try {
          const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
          const fd = new FormData();
          fd.append("audio", blob, "voice.webm");
          fd.append("lang", vState.lang);
          const r = await fetch("/api/ai/stt", { method: "POST", body: fd });
          const j = await r.json();
          if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
          const spoken = String(j.text || "").trim();
          const inp = resolveInput(opts);
          if (spoken && inp) {
            const prev = inp.value.trim();
            inp.value = prev ? `${prev} ${spoken}` : spoken;
            inp.focus();
            if (opts.autoSend !== false && typeof opts.onSubmit === "function") {
              opts.onSubmit(inp.value.trim());
            }
          } else {
            showNotice("कोई स्पष्ट आवाज़ नहीं मिली — कृपया दोबारा बोलें।");
          }
        } catch (err) {
          showNotice("Voice transcription error: " + (err.message || "failed"));
        } finally {
          vState.transcribingScope = null;
          emitChange();
        }
      };

      rec.start();
      showNotice("🎙 बोलिए... रुकने पर ⏹ Stop दबाएँ।");
      return true;
    } catch (err) {
      releaseRecorderStream();
      vState.listeningScope = null;
      vState.listeningMode = null;
      emitChange();
      showNotice("माइक्रोफ़ोन अनुमति (Microphone permission) नहीं मिली। कृपया ब्राउज़र में Mic Allow करें।");
      return false;
    }
  }

  function startListening(opts = {}) {
    const scope = opts.scope || "main_ai";
    // Barge-in: stop AI audio immediately before opening mic
    stopSpeaking();
    // Stop any other active mic first
    if (vState.listeningScope) {
      stopListening(true);
    }

    if (!SpeechRecCtor) {
      return startMediaRecorderFallback(opts);
    }

    try {
      const rec = new SpeechRecCtor();
      rec.lang = vState.lang || "hi-IN";
      rec.interimResults = true;
      rec.continuous = false;
      rec.maxAlternatives = 1;

      const inp0 = resolveInput(opts);
      const baseText = inp0 ? inp0.value.trim() : "";
      let finalTranscript = "";
      let hadError = false;

      vState.activeRec = rec;
      vState.listeningScope = scope;
      vState.listeningMode = "webspeech";
      vState.manualStop = false;
      emitChange();

      rec.onresult = ev => {
        let interim = "";
        let finalized = "";
        for (let i = 0; i < ev.results.length; i++) {
          const seg = ev.results[i][0] ? ev.results[i][0].transcript : "";
          if (ev.results[i].isFinal) finalized += seg;
          else interim += seg;
        }
        finalTranscript = (finalized || interim).trim();
        const combined = [baseText, finalized.trim(), interim.trim()].filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
        const inp = resolveInput(opts);
        if (inp) {
          inp.value = combined;
          inp.scrollTop = inp.scrollHeight;
        }
      };

      rec.onerror = ev => {
        hadError = true;
        const code = ev && ev.error ? ev.error : "";
        if (code === "not-allowed" || code === "service-not-allowed") {
          showNotice("माइक्रोफ़ोन अनुमति ब्लॉक है — ब्राउज़र एड्रेस बार में Mic Allow करें।");
        } else if (code === "audio-capture") {
          showNotice("कोई माइक्रोफ़ोन कनेक्टेड नहीं मिला।");
        } else if (code === "no-speech") {
          showNotice("कोई आवाज़ सुनाई नहीं दी — दोबारा Speak दबाकर बोलें।");
        } else if (code && code !== "aborted") {
          showNotice("Voice input error: " + code);
        }
      };

      rec.onend = () => {
        const wasManual = vState.manualStop;
        vState.activeRec = null;
        vState.listeningScope = null;
        vState.listeningMode = null;
        emitChange();

        const inp = resolveInput(opts);
        const readyText = inp ? inp.value.trim() : finalTranscript;
        if (!hadError && !wasManual && finalTranscript && readyText && opts.autoSend !== false && typeof opts.onSubmit === "function") {
          setTimeout(() => {
            const curInp = resolveInput(opts);
            const curVal = curInp ? curInp.value.trim() : readyText;
            if (curVal) opts.onSubmit(curVal);
          }, 220);
        } else if (inp && readyText) {
          inp.focus();
        }
      };

      rec.start();
      return true;
    } catch (err) {
      vState.activeRec = null;
      vState.listeningScope = null;
      vState.listeningMode = null;
      emitChange();
      showNotice("माइक शुरू नहीं हो सका: " + (err.message || err));
      return false;
    }
  }

  function toggleListening(opts = {}) {
    const scope = opts.scope || "main_ai";
    if (vState.listeningScope === scope) {
      stopListening(true);
      return false;
    }
    return startListening(opts);
  }

  function isListening(scope) {
    if (!scope) return Boolean(vState.listeningScope);
    return vState.listeningScope === scope;
  }

  function isTranscribing(scope) {
    if (!scope) return Boolean(vState.transcribingScope);
    return vState.transcribingScope === scope;
  }

  // -------------------------------------------------------------------------
  // LANGUAGE & AUTO-LISTEN PREFERENCES
  // -------------------------------------------------------------------------
  function getLang() {
    return vState.lang;
  }

  function setLang(newLang) {
    const norm = newLang === "en-IN" ? "en-IN" : "hi-IN";
    vState.lang = norm;
    writeStorage(STORAGE_LANG, norm);
    emitChange();
    return norm;
  }

  function toggleLang() {
    const next = vState.lang === "hi-IN" ? "en-IN" : "hi-IN";
    setLang(next);
    showNotice(next === "hi-IN" ? "🎙 Voice Language: हिंदी / Hinglish (hi-IN)" : "🎙 Voice Language: English India (en-IN)");
    return next;
  }

  function isAutoListen(scope) {
    const key = scope === "template_ai" ? "template_ai" : "main_ai";
    return Boolean(vState.autoListen[key]);
  }

  function setAutoListen(scope, enabled) {
    const key = scope === "template_ai" ? "template_ai" : "main_ai";
    vState.autoListen[key] = Boolean(enabled);
    writeStorage(STORAGE_AUTO_PREFIX + key, vState.autoListen[key] ? "1" : "0");
    if (!vState.autoListen[key] && vState.speakingScope === key) {
      stopSpeaking();
    }
    emitChange();
    return vState.autoListen[key];
  }

  function toggleAutoListen(scope) {
    const next = !isAutoListen(scope);
    setAutoListen(scope, next);
    showNotice(next ? "🔊 Auto-Listen ON — AI का हर नया जवाब अपने आप सुनाई देगा।" : "🔇 Auto-Listen OFF");
    return next;
  }

  function onStateChange(cb) {
    if (typeof cb !== "function") return () => {};
    vState.listeners.add(cb);
    return () => vState.listeners.delete(cb);
  }

  // Warm up browser voices list silently on load so offline fallback is instant
  if (window.speechSynthesis && typeof window.speechSynthesis.getVoices === "function") {
    try { window.speechSynthesis.getVoices(); } catch (_) {}
  }

  window.DL_VOICE = {
    speak,
    stopSpeaking,
    toggleSpeak,
    isSpeaking,
    isSpeakingLoading,
    startListening,
    stopListening,
    toggleListening,
    isListening,
    isTranscribing,
    getLang,
    setLang,
    toggleLang,
    isAutoListen,
    setAutoListen,
    toggleAutoListen,
    onStateChange,
    getSnapshot,
    cleanTextForSpeech: cleanTextForSpeechClient,
  };
})();
