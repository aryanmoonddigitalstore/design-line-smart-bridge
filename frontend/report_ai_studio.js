/* Dedicated Final Design Report AI System (Post-MIDAS Gated + Economical Scoped KB) & SOR Estimate Studio (v6.33.0 — K-102 / K-107). */
(function () {
  "use strict";

  const studioState = {
    sorId: "jk_jammu_sor_2022_24",
    schedules: [],
    schedulesLoaded: false,
    gstPct: 18,
    contingencyPct: 3,
    qcPct: 1,
    carriageLeadPct: 0,
    sorSearchQuery: "",
    sorSearchLoading: false,
    sorSearchItems: [],
    sorUploadLoading: false,
    estLoading: false,
    estResult: null,
    // Separate Final Design Report AI System state
    subTab: "ai", // "ai" | "kb"
    readiness: null,
    readinessLoading: false,
    importedMidasRun: null,
    reportScope: "complete",
    docNo: "",
    revision: "R0",
    clientName: "",
    projectTitle: "",
    designedBy: "Design Engineer",
    checkedBy: "Senior Bridge Engineer",
    approvedBy: "Principal Consultant",
    directCompileLoading: false,
    directCompileResult: null,
    aiStreaming: false,
    aiThinking: "standard",
    aiHistory: [],
    aiMessages: [
      {
        role: "assistant",
        content:
          "**Dedicated Final Design Report AI (PW(R&B) / NHAI D&D Standard)**\n\n" +
          "- **Strict Post-MIDAS Gate:** Unlocks automatically once **Stage-2 MIDAS Civil NX 3D FEA** verification is completed for your active bridge.\n" +
          "- **Economical Scoped KB:** Uses a compact prefix-cached blueprint, ~240-token verified MIDAS digest, and scoped IRC + SOR references (zero unrelated doc bloat).\n" +
          "- Produces **100% consistent 14-Chapter Final Design Reports** (`.pdf` + `.docx` + `.xlsx` + `.zip`) matching your sample D&D & Jammu/State SOR format.",
        artifacts: [],
        stepTrace: [],
      },
    ],
    // Scoped Report KB & Instructions Manager state
    kbLoaded: false,
    kbDocs: [],
    kbExcludedCount: 0,
    superInstructionText: "",
    superSaving: false,
    kbNoteTitle: "",
    kbNoteCode: "",
    kbNoteBody: "",
    kbUploading: false,
  };

  function hEsc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatInlineMd(line) {
    return String(line || "")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+?)\*\*/g, "<b>$1</b>")
      .replace(/(^|[\s(>])\*([^\s*][^*]*?[^\s*]|[^\s*])\*(?=$|[\s.,;:!?<)])/g, "$1<em>$2</em>");
  }

  function splitPipeRow(raw) {
    let s = raw.trim();
    if (s.startsWith("|")) s = s.slice(1);
    if (s.endsWith("|")) s = s.slice(0, -1);
    return s.split("|").map(c => c.trim());
  }

  function isSepRow(raw) {
    const s = raw.trim();
    if (!s.includes("|") || !s.includes("-")) return false;
    const cells = splitPipeRow(s);
    return cells.length >= 2 && cells.every(c => /^:?-{2,}:?$/.test(c));
  }

  function renderMdLite(text) {
    const lines = hEsc(text || "").split(/\r?\n/);
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const tr = lines[i].trim();
      if (!tr) { i += 1; continue; }
      if (tr.includes("|") && i + 1 < lines.length && isSepRow(lines[i + 1])) {
        const hdrs = splitPipeRow(lines[i]);
        const rows = [];
        i += 2;
        while (i < lines.length && lines[i].trim() && lines[i].includes("|") && !isSepRow(lines[i])) {
          rows.push(splitPipeRow(lines[i]));
          i += 1;
        }
        out.push(
          `<div class="dl-md-tbl-wrap"><table class="dl-md-tbl"><thead><tr>${hdrs.map(h => `<th>${formatInlineMd(h)}</th>`).join("")}</tr></thead>` +
          `<tbody>${rows.map(r => `<tr>${hdrs.map((_, ci) => `<td>${formatInlineMd(r[ci] || "")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
        );
        continue;
      }
      if (/^#{1,4}\s+/.test(tr)) {
        out.push(`<p class="dl-md-h">${formatInlineMd(tr.replace(/^#{1,4}\s+/, ""))}</p>`);
      } else if (/^\s*[-*•]\s+/.test(lines[i])) {
        out.push(`<p style="padding-left:10px">&bull; ${formatInlineMd(lines[i].replace(/^\s*[-*•]\s+/, ""))}</p>`);
      } else {
        out.push(`<p>${formatInlineMd(tr)}</p>`);
      }
      i += 1;
    }
    return out.join("");
  }

  function fmtBadgeCls(fmt) {
    const f = String(fmt || "").toLowerCase();
    if (f === "xlsx" || f === "csv") return "is-xlsx";
    if (f === "docx") return "is-docx";
    if (f === "pdf") return "is-pdf";
    if (f === "zip") return "is-json";
    return "is-doc";
  }

  function getActiveBridgeSnap() {
    if (window.DL_BRIDGE && typeof window.DL_BRIDGE.snapshotStage1 === "function") {
      return window.DL_BRIDGE.snapshotStage1();
    }
    return { P: (typeof window.P === "object" && window.P) ? window.P : {}, res: (typeof window.lastRes === "object" && window.lastRes) ? window.lastRes : {} };
  }

  function getActiveRunId() {
    if (studioState.importedMidasRun && studioState.importedMidasRun.run_id) {
      return studioState.importedMidasRun.run_id;
    }
    if (window.DL_BRIDGE && typeof window.DL_BRIDGE.getState === "function") {
      const st = window.DL_BRIDGE.getState();
      if (st && st.activeRun && st.activeRun.run_id) return st.activeRun.run_id;
    }
    return null;
  }

  function getActiveReportMeta() {
    return {
      doc_no: studioState.docNo || "",
      revision: studioState.revision || "R0",
      client_name: studioState.clientName || "",
      project_title: studioState.projectTitle || "",
      designed_by: studioState.designedBy || "Design Engineer",
      checked_by: studioState.checkedBy || "Senior Bridge Engineer",
      approved_by: studioState.approvedBy || "Principal Consultant",
    };
  }

  let _estimateMountId = "dl-report-studio-mount";
  let _finalTabContainer = null;

  function rerenderAll() {
    rerenderEstimateCard();
    if (_finalTabContainer && document.body.contains(_finalTabContainer)) {
      renderFinalReportAiTab(_finalTabContainer, true);
    }
  }

  async function loadSorSchedules(force) {
    if (studioState.schedulesLoaded && !force) return studioState.schedules;
    try {
      const r = await fetch("/api/sor/schedules");
      if (r.ok) {
        const j = await r.json();
        studioState.schedules = Array.isArray(j.schedules) ? j.schedules : [];
        studioState.schedulesLoaded = true;
        if (studioState.schedules.length && !studioState.schedules.some(s => s.sor_id === studioState.sorId)) {
          studioState.sorId = studioState.schedules[0].sor_id;
        }
        rerenderAll();
      }
    } catch (_) {}
    return studioState.schedules;
  }

  async function refreshMidasReadiness() {
    studioState.readinessLoading = true;
    try {
      const snap = getActiveBridgeSnap();
      const r = await fetch("/api/report-ai/readiness", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          stage1_snapshot: snap,
          active_run_id: getActiveRunId(),
          midas_run: studioState.importedMidasRun || null,
        }),
      });
      if (r.ok) {
        studioState.readiness = await r.json();
      }
    } catch (_) {
    } finally {
      studioState.readinessLoading = false;
      rerenderAll();
    }
    return studioState.readiness;
  }

  async function refreshReportKbDocs() {
    const snap = getActiveBridgeSnap();
    const bt = String((snap.P && snap.P.type) || "psci").toLowerCase();
    try {
      const r = await fetch(`/api/report-ai/kb-docs?bridge_type=${encodeURIComponent(bt)}`);
      if (r.ok) {
        const j = await r.json();
        studioState.kbDocs = Array.isArray(j.documents) ? j.documents : [];
        studioState.kbExcludedCount = Number(j.excluded_noise_count || 0);
        if (Array.isArray(j.sor_schedules) && j.sor_schedules.length) {
          studioState.schedules = j.sor_schedules;
          studioState.schedulesLoaded = true;
        }
        if (typeof j.super_instruction === "string") {
          studioState.superInstructionText = j.super_instruction;
        }
        studioState.kbLoaded = true;
        rerenderAll();
      }
    } catch (_) {}
  }

  async function runSorLookup(queryText) {
    const q = String(queryText != null ? queryText : studioState.sorSearchQuery).trim();
    studioState.sorSearchQuery = q;
    studioState.sorSearchLoading = true;
    rerenderAll();
    try {
      const url = `/api/sor/lookup?q=${encodeURIComponent(q)}&sor_id=${encodeURIComponent(studioState.sorId)}&top_k=10`;
      const r = await fetch(url);
      const j = await r.json();
      studioState.sorSearchItems = (r.ok && Array.isArray(j.items)) ? j.items : [];
    } catch (_) {
      studioState.sorSearchItems = [];
    } finally {
      studioState.sorSearchLoading = false;
      rerenderAll();
    }
  }

  async function uploadOfficialSorFile(file) {
    if (!file) return;
    studioState.sorUploadLoading = true;
    rerenderAll();
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("sor_name", file.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " "));
      fd.append("state", "Jammu & Kashmir");
      fd.append("edition", "Official Uploaded SOR");
      const r = await fetch("/api/sor/upload", { method: "POST", body: fd });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
      if (Array.isArray(j.schedules)) studioState.schedules = j.schedules;
      if (j.sor_id) studioState.sorId = j.sor_id;
      if (window.DL_BRIDGE && j.kb_stats && typeof window.DL_BRIDGE.refreshKbBadge === "function") {
        window.DL_BRIDGE.refreshKbBadge(j.kb_stats);
      }
      await refreshReportKbDocs();
      if (typeof toast === "function") {
        toast(`✓ Uploaded Official SOR to KB: ${j.sor_name} (${j.items_imported} rate items indexed)!`);
      }
    } catch (err) {
      if (typeof toast === "function") toast("SOR Upload failed: " + err.message);
    } finally {
      studioState.sorUploadLoading = false;
      rerenderAll();
    }
  }

  async function importVerifiedMidasRunFile(file) {
    if (!file) return;
    try {
      const fd = new FormData();
      fd.append("file", file);
      const r = await fetch("/api/report-ai/import-midas-run", { method: "POST", body: fd });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
      studioState.importedMidasRun = j.run_summary || { run_id: j.run_id };
      await refreshMidasReadiness();
      if (typeof toast === "function") {
        toast(`✓ Imported MIDAS Civil NX Run '${j.run_id}' — verifying geometry match!`);
      }
    } catch (err) {
      if (typeof toast === "function") toast("MIDAS Run Import Error: " + err.message);
    }
  }

  async function generateDetailedEstimate(autoDownloadXlsx) {
    const snap = getActiveBridgeSnap();
    studioState.estLoading = true;
    rerenderAll();
    try {
      const payload = {
        P: snap.P || {},
        res: snap.res || {},
        geometry_3d: snap.geometry_3d || {},
        report_meta: getActiveReportMeta(),
        sor_id: studioState.sorId,
        gst_pct: Number(studioState.gstPct),
        contingency_pct: Number(studioState.contingencyPct),
        qc_pct: Number(studioState.qcPct),
        carriage_lead_pct: Number(studioState.carriageLeadPct),
      };
      const r = await fetch("/api/stage3/generate-detailed-estimate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
      studioState.estResult = j;
      if (autoDownloadXlsx && j.xlsx_url) {
        const a = document.createElement("a");
        a.href = j.xlsx_url;
        a.download = (j.xlsx_artifact && j.xlsx_artifact.filename) || "Detailed_Bridge_Estimate.xlsx";
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      if (typeof toast === "function") {
        const cr = j.estimate && j.estimate.financials ? j.estimate.financials.grand_total_crore : 0;
        const sorNm = j.estimate && j.estimate.sor ? j.estimate.sor.edition : "Jammu SOR";
        toast(`✓ Detailed Estimate Built (${sorNm} · ₹${Number(cr).toFixed(3)} Cr · 7-Sheet Formula Excel + PDF + Word)!`);
      }
      return j;
    } catch (err) {
      if (typeof toast === "function") toast("Estimate error: " + err.message);
      return { ok: false, error: err.message };
    } finally {
      studioState.estLoading = false;
      rerenderAll();
    }
  }

  async function compileDirectFinalReport() {
    const rd = studioState.readiness;
    if (!rd || !rd.midas_complete) {
      if (typeof toast === "function") toast("Complete Stage-2 MIDAS Civil NX verification first!");
      return;
    }
    studioState.directCompileLoading = true;
    rerenderAll();
    try {
      const snap = getActiveBridgeSnap();
      const payload = {
        P: snap.P || {},
        res: snap.res || {},
        geometry_3d: snap.geometry_3d || {},
        run_id: rd.matched_run_id || getActiveRunId(),
        midas_run: studioState.importedMidasRun || undefined,
        require_midas_complete: true,
        report_scope: studioState.reportScope,
        sor_id: studioState.sorId,
        include_estimate: true,
        gst_pct: Number(studioState.gstPct),
        contingency_pct: Number(studioState.contingencyPct),
        qc_pct: Number(studioState.qcPct),
        carriage_lead_pct: Number(studioState.carriageLeadPct),
        report_meta: getActiveReportMeta(),
      };
      const r = await fetch("/api/stage3/generate-design-report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
      studioState.directCompileResult = j;
      if (typeof toast === "function") {
        toast(`✓ Final MIDAS-Verified Design Report Ready (${j.pdf_pages}p PDF + Word + Excel + ZIP)!`);
      }
    } catch (err) {
      if (typeof toast === "function") toast("Final Report Error: " + err.message);
    } finally {
      studioState.directCompileLoading = false;
      rerenderAll();
    }
  }

  async function sendReportAiPrompt(rawText) {
    const text = String(rawText || "").trim();
    if (!text || studioState.aiStreaming) return;
    studioState.aiStreaming = true;
    studioState.aiMessages.push({ role: "user", content: text });
    const aiMsg = {
      role: "assistant",
      content: "",
      reasoning: "",
      stepTrace: [],
      artifacts: [],
      citations: [],
      streaming: true,
      liveStep: "Verifying MIDAS FEA Gate & Connecting to Final Report AI...",
    };
    studioState.aiMessages.push(aiMsg);
    rerenderAll();
    scrollAiToBottom();

    const snap = getActiveBridgeSnap();
    const rd = studioState.readiness;
    try {
      const resp = await fetch("/api/report-ai/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          llm_history: studioState.aiHistory.slice(-8),
          stage1_snapshot: snap,
          active_run_id: (rd && rd.matched_run_id) || getActiveRunId(),
          midas_run: studioState.importedMidasRun || null,
          require_midas_complete: true,
          sor_id: studioState.sorId,
          gst_pct: Number(studioState.gstPct),
          contingency_pct: Number(studioState.contingencyPct),
          qc_pct: Number(studioState.qcPct),
          carriage_lead_pct: Number(studioState.carriageLeadPct),
          report_meta: getActiveReportMeta(),
          thinking_level: studioState.aiThinking,
        }),
      });
      if (!resp.ok || !resp.body) {
        const errTxt = await resp.text().catch(() => `HTTP ${resp.status}`);
        throw new Error(errTxt || `HTTP ${resp.status}`);
      }
      const reader = resp.body.getReader();
      const dec = new TextDecoder("utf-8");
      let buf = "";
      let curEvent = "message";

      const flushFrame = (ev, dataStr) => {
        if (!dataStr) return;
        let obj = null;
        try { obj = JSON.parse(dataStr); } catch (_) { return; }
        if (ev === "step" && obj.label) {
          aiMsg.liveStep = obj.label;
          if (!aiMsg.stepTrace.includes(obj.label)) aiMsg.stepTrace.push(obj.label);
        } else if (ev === "reasoning" && obj.text) {
          aiMsg.reasoning += obj.text;
        } else if (ev === "delta" && obj.text) {
          aiMsg.content += obj.text;
        } else if (ev === "file_artifact" && obj.filename) {
          if (!aiMsg.artifacts.some(a => a.filename === obj.filename)) {
            aiMsg.artifacts.push(obj);
          }
        } else if (ev === "done") {
          aiMsg.streaming = false;
          if (obj.reply && !aiMsg.content.trim()) aiMsg.content = obj.reply;
          if (obj.readiness) studioState.readiness = obj.readiness;
          if (Array.isArray(obj.citations)) aiMsg.citations = obj.citations;
          if (Array.isArray(obj.artifacts) && obj.artifacts.length) {
            obj.artifacts.forEach(a => {
              if (!aiMsg.artifacts.some(x => x.filename === a.filename)) aiMsg.artifacts.push(a);
            });
          }
          if (Array.isArray(obj.llm_history)) studioState.aiHistory = obj.llm_history;
        }
        renderAiMessagesOnly();
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const parts = buf.split("\n\n");
        buf = parts.pop() || "";
        for (const frame of parts) {
          const lines = frame.split(/\r?\n/);
          let evName = curEvent;
          const dataLines = [];
          for (const ln of lines) {
            if (ln.startsWith("event:")) evName = ln.slice(6).trim();
            else if (ln.startsWith("data:")) dataLines.push(ln.slice(5).trim());
          }
          flushFrame(evName, dataLines.join("\n"));
        }
      }
      aiMsg.streaming = false;
    } catch (err) {
      aiMsg.streaming = false;
      aiMsg.content = aiMsg.content || `**Final Report AI Error:** ${err.message}`;
    } finally {
      studioState.aiStreaming = false;
      rerenderAll();
      scrollAiToBottom();
    }
  }

  function scrollAiToBottom() {
    const el = document.getElementById("dl-rai-msgs");
    if (el) el.scrollTop = el.scrollHeight;
  }

  function buildAiMessagesHtml() {
    return studioState.aiMessages.map((m, idx) => {
      if (m.role === "user") {
        return `<div class="dl-rai-user">${hEsc(m.content)}</div>`;
      }
      const stepsHtml = (m.stepTrace && m.stepTrace.length)
        ? `<div class="dl-trace-box">${m.stepTrace.map(st => `<span class="dl-trace-step">&#9881; ${hEsc(st)}</span>`).join("")}</div>`
        : "";
      const proseHtml = m.content
        ? `<div class="dl-ai-prose">${renderMdLite(m.content)}${m.streaming ? `<span class="dl-stream-cursor"></span>` : ""}</div>`
        : (m.streaming ? `<div class="dl-ai-prose"><i style="color:var(--ink2)">${hEsc(m.liveStep || "Working...")}</i><span class="dl-stream-cursor"></span></div>` : "");
      const artsHtml = (m.artifacts && m.artifacts.length)
        ? `<div class="dl-artifact-list">${m.artifacts.map(a => `
            <div class="dl-artifact-card">
              <span class="dl-art-badge ${fmtBadgeCls(a.format)}">${hEsc(String(a.format || "FILE").toUpperCase())}</span>
              <div class="dl-art-meta">
                <div class="dl-art-title">${hEsc(a.title || a.filename)}</div>
                <div class="dl-art-sub">${hEsc(a.filename)} · ${a.size_kb != null ? a.size_kb + " KB" : ""}</div>
              </div>
              <a class="m-btn sm primary dl-art-dl" href="${hEsc(a.download_url || a.static_url)}" download="${hEsc(a.filename)}">⬇ Download</a>
            </div>
          `).join("")}</div>`
        : "";
      const citesHtml = (m.citations && m.citations.length)
        ? `<div class="dl-cite-list" style="margin-top:6px">${m.citations.map(c => `<button type="button" class="dl-cite-chip" data-rai-doc="${hEsc(c.doc_id)}">📖 ${hEsc(String(c.code_ref || c.title || "Ref").slice(0, 32))}</button>`).join("")}</div>`
        : "";
      const voiceHtml = (!m.streaming && (m.content || "").trim() && window.DL_VOICE)
        ? `<div class="dl-msg-voice-row"><button type="button" class="dl-msg-listen-btn" data-rai-listen="${idx}">🔊 Listen</button></div>`
        : "";
      return `<div class="dl-rai-ai">${stepsHtml}${proseHtml}${artsHtml}${citesHtml}${voiceHtml}</div>`;
    }).join("");
  }

  function renderAiMessagesOnly() {
    const el = document.getElementById("dl-rai-msgs");
    if (el) {
      el.innerHTML = buildAiMessagesHtml();
      wireMessageButtons(el);
      scrollAiToBottom();
    }
  }

  function wireMessageButtons(root) {
    if (!root) return;
    root.querySelectorAll("[data-rai-doc]").forEach(btn => {
      btn.onclick = () => {
        if (window.DL_BRIDGE && typeof window.DL_BRIDGE.openKbDoc === "function") {
          window.DL_BRIDGE.openKbDoc(btn.dataset.raiDoc);
        }
      };
    });
    root.querySelectorAll("[data-rai-listen]").forEach(btn => {
      btn.onclick = () => {
        const idx = Number(btn.dataset.raiListen);
        const msg = studioState.aiMessages[idx];
        if (msg && msg.content && window.DL_VOICE) {
          window.DL_VOICE.toggleSpeak(msg.content, { scope: "report_ai", key: `rai:${idx}` });
        }
      };
    });
  }

  // =========================================================================
  // 1. ESTIMATE STUDIO CARD (MOUNTED IN TAB 4: DRAWINGS & ESTIMATES)
  // =========================================================================
  function rerenderEstimateCard() {
    const host = document.getElementById(_estimateMountId);
    if (!host) return;
    const scheds = studioState.schedules.length
      ? studioState.schedules
      : [{ sor_id: "jk_jammu_sor_2022_24", sor_name: "J&K PW(R&B) Jammu SOR (2022/2024 Bridge Ref.)", edition: "JKSOR-2022/2024", item_count: 38, is_user_uploaded: false }];
    const activeSched = scheds.find(s => s.sor_id === studioState.sorId) || scheds[0];
    const est = studioState.estResult && studioState.estResult.ok ? studioState.estResult : null;
    const estFin = est && est.estimate ? est.estimate.financials : null;
    const estParts = est && est.estimate ? (est.estimate.part_totals || []) : [];
    const rd = studioState.readiness;
    const midasOk = Boolean(rd && rd.midas_complete);

    host.innerHTML = `
      <div class="m-card dl-rs-studio" id="dl-sor-estimate-card">
        <div class="dl-rs-hdr">
          <div>
            <h3 style="margin:0;font-size:14.5px;color:#0f2b46">📊 Detailed Bridge Cost Estimate Studio &amp; KB SOR Rate Engine</h3>
            <div style="font-size:12px;color:var(--ink2);margin-top:2px">
              7-Sheet Live-Formula PWD / DPR Excel (<code>1-Input</code> · <code>2a-BBS</code> · <code>2-Calc</code> · <code>3-DOQ</code> · <code>4-Abstract</code> · <code>5-SOR-Rates</code> · <code>6-Notes</code>) + Executive PDF &amp; Word — Powered by <b>Knowledge Base SORs</b>.
            </div>
          </div>
          <span class="m-badge ok">Active SOR: ${hEsc(activeSched.edition || activeSched.sor_id)}</span>
        </div>

        <div class="dl-sor-bar">
          <div class="m-ctrl" style="flex:1.6;min-width:230px">
            <label for="dl-sor-select">1. Active Knowledge Base SOR Schedule (Default: Jammu SOR)</label>
            <select id="dl-sor-select">
              ${scheds.map(s => `<option value="${hEsc(s.sor_id)}" ${s.sor_id === studioState.sorId ? "selected" : ""}>${s.is_user_uploaded ? "★ " : ""}${hEsc(s.sor_name)} (${s.item_count} items)</option>`).join("")}
            </select>
          </div>
          <div class="m-ctrl" style="min-width:95px;max-width:115px">
            <label for="dl-est-gst">GST (%)</label>
            <input type="number" id="dl-est-gst" min="0" max="28" step="0.5" value="${studioState.gstPct}">
          </div>
          <div class="m-ctrl" style="min-width:95px;max-width:115px">
            <label for="dl-est-cont">Conting. (%)</label>
            <input type="number" id="dl-est-cont" min="0" max="15" step="0.5" value="${studioState.contingencyPct}">
          </div>
          <div class="m-ctrl" style="min-width:85px;max-width:105px">
            <label for="dl-est-qc">QC (%)</label>
            <input type="number" id="dl-est-qc" min="0" max="10" step="0.25" value="${studioState.qcPct}">
          </div>
          <div class="m-ctrl" style="min-width:105px;max-width:125px">
            <label for="dl-est-lead">Hilly Lead (%)</label>
            <input type="number" id="dl-est-lead" min="0" max="40" step="1" value="${studioState.carriageLeadPct}">
          </div>
          <div style="display:flex;align-items:flex-end;gap:6px">
            <input type="file" id="dl-sor-file-inp" accept=".xlsx,.xlsm,.csv,.docx,.pdf,.md,.txt" style="display:none">
            <button type="button" class="m-btn sm" id="dl-sor-upload-btn" style="border-color:#0f766e;color:#0f766e;font-weight:700;height:34px" ${studioState.sorUploadLoading ? "disabled" : ""}>
              ${studioState.sorUploadLoading ? "⏳ Indexing SOR..." : "📤 Upload Official SOR"}
            </button>
          </div>
        </div>

        <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px">
          <button type="button" class="m-btn primary" id="dl-btn-gen-estimate" style="background:#0f766e;border-color:#0f766e" ${studioState.estLoading ? "disabled" : ""}>
            ${studioState.estLoading ? "⏳ Building 7-Sheet Live-Formula Estimate..." : "📊 Generate Detailed Bridge Estimate (7-Sheet .xlsx + .pdf + .docx)"}
          </button>
          ${est ? `
            <a class="m-btn primary" href="${hEsc(est.xlsx_url)}" download="${hEsc(est.xlsx_artifact.filename)}" style="background:#15803d;border-color:#15803d">⬇ 7-Sheet Formula Excel (.xlsx · ${est.xlsx_artifact.size_kb} KB)</a>
            <a class="m-btn" href="${hEsc(est.pdf_url)}" download="${hEsc(est.pdf_artifact.filename)}" style="border-color:#b91c1c;color:#b91c1c;font-weight:700">⬇ Estimate PDF (${est.pdf_artifact.size_kb} KB)</a>
            <a class="m-btn" href="${hEsc(est.docx_url)}" download="${hEsc(est.docx_artifact.filename)}" style="border-color:#1d4ed8;color:#1d4ed8;font-weight:700">⬇ Estimate Word (.docx · ${est.docx_artifact.size_kb} KB)</a>
          ` : ""}
        </div>

        ${estFin ? `
          <div class="dl-est-kpi-grid">
            <div class="dl-est-kpi is-hero">
              <div class="dl-est-kpi-k">Grand Total Estimate (Incl. ${estFin.gst_pct}% GST)</div>
              <div class="dl-est-kpi-v">₹ ${Number(estFin.grand_total_crore).toFixed(3)} Cr</div>
              <div class="dl-est-kpi-s">₹ ${Number(estFin.grand_total_lakh).toLocaleString("en-IN", { maximumFractionDigits: 2 })} Lakh · ${hEsc(est.estimate.sor.edition)}</div>
            </div>
            <div class="dl-est-kpi">
              <div class="dl-est-kpi-k">Civil Bridge Works (Parts A–E)</div>
              <div class="dl-est-kpi-v">₹ ${(Number(estFin.civil_works_inr) / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 2 })} L</div>
              <div class="dl-est-kpi-s">${est.estimate.items_count} SOR items · ${est.estimate.measurements_count} measurements</div>
            </div>
            <div class="dl-est-kpi">
              <div class="dl-est-kpi-k">Benchmark Unit Cost</div>
              <div class="dl-est-kpi-v">₹ ${Number(estFin.cost_per_sqm_inr).toLocaleString("en-IN")}/m²</div>
              <div class="dl-est-kpi-s">₹ ${Number(estFin.cost_per_rm_inr).toLocaleString("en-IN")}/rm Bridge Length</div>
            </div>
            <div class="dl-est-kpi">
              <div class="dl-est-kpi-k">Statutory &amp; DPR Add-Ons</div>
              <div class="dl-est-kpi-v">₹ ${((estFin.gst_inr + estFin.contingency_inr + estFin.qc_inr + estFin.carriage_lead_inr) / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 2 })} L</div>
              <div class="dl-est-kpi-s">GST ${estFin.gst_pct}% · Cont ${estFin.contingency_pct}% · QC ${estFin.qc_pct}%</div>
            </div>
          </div>
          <div class="dl-est-parts-wrap">
            ${estParts.map(p => `
              <div class="dl-est-part-row">
                <div class="dl-est-part-lbl">${hEsc(p.part)}</div>
                <div class="dl-est-part-track"><div class="dl-est-part-fill" style="width:${Math.max(4, Math.min(100, Number(p.pct_of_civil || 0)))}%"></div></div>
                <div class="dl-est-part-val">₹ ${Number(p.amount_lakh).toLocaleString("en-IN", { maximumFractionDigits: 2 })} L (${Number(p.pct_of_civil).toFixed(1)}%)</div>
              </div>
            `).join("")}
          </div>
        ` : ""}

        <div class="dl-sor-lookup-box">
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <span style="font-size:12px;font-weight:800;color:#0f2b46">🔍 Quick KB SOR Rate Lookup:</span>
            <input type="text" id="dl-sor-search-inp" value="${hEsc(studioState.sorSearchQuery)}" placeholder="Search Jammu SOR / KB rates (e.g., M45 PSC, bored pile 1200, Fe500D, POT PTFE, wearing coat)..." style="flex:1;min-width:220px;padding:6px 10px;border:1px solid #cbd5e1;border-radius:7px;font-size:12px">
            <button type="button" class="m-btn sm primary" id="dl-sor-search-btn" ${studioState.sorSearchLoading ? "disabled" : ""}>${studioState.sorSearchLoading ? "..." : "Search Rates"}</button>
          </div>
          ${studioState.sorSearchItems.length ? `
            <div class="m-table-scroll" style="margin-top:8px;max-height:210px;overflow:auto">
              <table class="m-table" style="font-size:11.5px;background:#fff">
                <tr><th style="width:14%">SOR Code</th><th style="width:48%">Item Description</th><th style="width:9%">Unit</th><th style="width:14%;text-align:right">Rate (₹)</th><th style="width:15%">Schedule</th></tr>
                ${studioState.sorSearchItems.map(it => `
                  <tr>
                    <td class="mono"><b>${hEsc(it.item_code)}</b></td>
                    <td>${hEsc(it.description)}</td>
                    <td class="mono">${hEsc(it.unit)}</td>
                    <td class="mono" style="text-align:right;font-weight:800;color:#0f766e">₹ ${Number(it.rate_inr).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                    <td style="font-size:10.5px;color:var(--ink2)">${hEsc(it.edition || it.sor_id)}</td>
                  </tr>
                `).join("")}
              </table>
            </div>
          ` : ""}
        </div>
      </div>

      <div class="m-card" style="border-color:#93c5fd;background:linear-gradient(135deg,#f0f7ff 0%,#ffffff 100%)">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px">
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <strong style="font-size:14.5px;color:#0f2b46">📘 Separate Final Design Report AI System (Post-MIDAS D&amp;D Standard)</strong>
              <span class="m-badge ${midasOk ? "ok" : "warn"}">${midasOk ? `✓ MIDAS Verified (${hEsc(rd.matched_run_id)})` : "🔒 Unlocks After Step 3 MIDAS Completion"}</span>
            </div>
            <div style="font-size:12px;color:var(--ink2);margin-top:4px">
              Dedicated AI &amp; Scoped Knowledge Base for generating sample-grade 14-Chapter Final Bridge Design Reports strictly after MIDAS Civil NX verification is complete.
            </div>
          </div>
          <button type="button" class="m-btn primary" id="dl-btn-open-final-report-stage" style="background:#0f2b46;border-color:#0f2b46;font-weight:700">
            📘 Open Step 5: Final Report AI &rarr;
          </button>
        </div>
      </div>
    `;

    const sorSel = document.getElementById("dl-sor-select");
    if (sorSel) sorSel.onchange = e => { studioState.sorId = e.target.value; rerenderAll(); };
    const gstInp = document.getElementById("dl-est-gst");
    if (gstInp) gstInp.onchange = e => { studioState.gstPct = Math.max(0, Number(e.target.value || 0)); };
    const contInp = document.getElementById("dl-est-cont");
    if (contInp) contInp.onchange = e => { studioState.contingencyPct = Math.max(0, Number(e.target.value || 0)); };
    const qcInp = document.getElementById("dl-est-qc");
    if (qcInp) qcInp.onchange = e => { studioState.qcPct = Math.max(0, Number(e.target.value || 0)); };
    const leadInp = document.getElementById("dl-est-lead");
    if (leadInp) leadInp.onchange = e => { studioState.carriageLeadPct = Math.max(0, Number(e.target.value || 0)); };

    const upBtn = document.getElementById("dl-sor-upload-btn");
    const upInp = document.getElementById("dl-sor-file-inp");
    if (upBtn && upInp) {
      upBtn.onclick = () => upInp.click();
      upInp.onchange = () => {
        const f = upInp.files && upInp.files[0];
        upInp.value = "";
        if (f) uploadOfficialSorFile(f);
      };
    }

    const genEstBtn = document.getElementById("dl-btn-gen-estimate");
    if (genEstBtn) genEstBtn.onclick = () => generateDetailedEstimate(false);

    const sInp = document.getElementById("dl-sor-search-inp");
    const sBtn = document.getElementById("dl-sor-search-btn");
    if (sBtn && sInp) {
      sBtn.onclick = () => runSorLookup(sInp.value);
      sInp.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); runSorLookup(sInp.value); } };
    }

    const openStgBtn = document.getElementById("dl-btn-open-final-report-stage");
    if (openStgBtn && window.DL_BRIDGE) {
      openStgBtn.onclick = () => window.DL_BRIDGE.switchTab("final_report_ai");
    }
  }

  // =========================================================================
  // 2. DEDICATED STAGE 5: SEPARATE FINAL DESIGN REPORT AI SYSTEM (POST-MIDAS)
  // =========================================================================
  function renderFinalReportAiTab(container, skipFetch) {
    if (!container) return;
    _finalTabContainer = container;
    if (!skipFetch) {
      loadSorSchedules(false);
      refreshMidasReadiness();
      if (!studioState.kbLoaded) refreshReportKbDocs();
    }

    const rd = studioState.readiness;
    const midasOk = Boolean(rd && rd.midas_complete);
    const ab = (rd && rd.active_bridge) || {};
    const dig = (rd && rd.midas_digest) || null;
    const eco = (rd && rd.kb_economy) || {};
    const scheds = studioState.schedules.length
      ? studioState.schedules
      : [{ sor_id: "jk_jammu_sor_2022_24", sor_name: "J&K PW(R&B) Jammu SOR (2022/2024 Bridge Ref.)", edition: "JKSOR-2022/2024", item_count: 38 }];
    const dRep = studioState.directCompileResult && studioState.directCompileResult.ok ? studioState.directCompileResult : null;

    let html = `<div class="midas-wrap" id="dl-final-report-ai-stage">`;

    // TOP STUDIO HEADER + SUB-TABS
    html += `
      <div class="m-card" style="border-color:#0f2b46;background:linear-gradient(135deg,#0f2b46 0%,#163e63 100%);color:#fff;padding:14px 18px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px">
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span style="font-size:16px;font-weight:800;letter-spacing:0.2px">📘 Final Bridge Design Report AI System</span>
              <span class="m-badge" style="background:${midasOk ? "#059669" : "#d97706"};color:#fff;border:none;font-weight:800">
                ${midasOk ? `✓ MIDAS COMPLETE · RUN ${hEsc(rd.matched_run_id)}` : "🔒 POST-MIDAS GATE ACTIVE"}
              </span>
              <span class="m-badge" style="background:rgba(255,255,255,0.14);color:#e2e8f0;border:1px solid rgba(255,255,255,0.22)">
                Eco KB: ${eco.scoped_kb_docs_count ?? "..."} Scoped Docs (${eco.excluded_noise_docs ?? 0} Noise Excluded)
              </span>
            </div>
            <div style="font-size:12px;color:#cbd5e1;margin-top:4px">
              Dedicated PW(R&amp;B) / NHAI Sample-Grade 14-Chapter D&amp;D Report Architect — Operates strictly on verified Stage-2 MIDAS Civil NX FEA outputs &amp; Scoped SOR Knowledge Base.
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="m-btn sm" id="frai-tab-ai" style="background:${studioState.subTab === "ai" ? "#ffffff" : "rgba(255,255,255,0.12)"};color:${studioState.subTab === "ai" ? "#0f2b46" : "#ffffff"};border:none;font-weight:800">
              ✦ Final Report AI &amp; Compiler
            </button>
            <button type="button" class="m-btn sm" id="frai-tab-kb" style="background:${studioState.subTab === "kb" ? "#ffffff" : "rgba(255,255,255,0.12)"};color:${studioState.subTab === "kb" ? "#0f2b46" : "#ffffff"};border:none;font-weight:800">
              📚 Report KB, SOR &amp; Instructions (${studioState.superInstructionText ? "Custom Rules Active" : "Eco"})
            </button>
          </div>
        </div>
      </div>
    `;

    // MIDAS COMPLETION GATE BANNER
    if (!midasOk) {
      html += `
        <div class="m-card" id="frai-midas-gate-card" style="border:2px solid #f59e0b;background:#fffbeb">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:14px">
            <div style="flex:1;min-width:280px">
              <div style="font-size:14.5px;font-weight:800;color:#92400e;margin-bottom:4px">
                🔒 Waiting for Stage-2 MIDAS Civil NX Completion (Strict Engineering Gate)
              </div>
              <p style="margin:0 0 8px;font-size:12.5px;color:#78350f;line-height:1.5">
                ${hEsc((rd && rd.gate_reason) || "Final Design Report generation activates strictly after Stage-2 MIDAS Civil NX 3D FEA verification is completed for the active bridge.")}
              </p>
              <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:11.8px;color:#92400e">
                <span><b>✓ Step 1 Bridge Sizing:</b> ${ab.n_spans || 1} × ${ab.span_each_m || 30}m = ${ab.total_len_m || 60}m ${hEsc(String(ab.bridge_type || "psci").toUpperCase())} (W ${ab.deck_width_m || 8.5}m)</span>
                <span><b>⏳ Step 2 MIDAS Civil NX 3D FEA:</b> Pending for this exact geometry</span>
              </div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <button type="button" class="m-btn primary" id="frai-btn-goto-midas" style="background:#b45309;border-color:#b45309;font-weight:800">
                ▶ Go to Step 3: Run MIDAS Civil NX &rarr;
              </button>
              <input type="file" id="frai-import-midas-inp" accept=".json" style="display:none">
              <button type="button" class="m-btn sm" id="frai-btn-import-midas" style="border-color:#92400e;color:#92400e;font-weight:700" title="Import a completed MIDAS run_summary.json from your desktop Civil NX workstation">
                📤 Attach Completed MIDAS Run (.json)
              </button>
              <button type="button" class="m-btn sm" id="frai-btn-recheck-midas" ${studioState.readinessLoading ? "disabled" : ""}>
                ${studioState.readinessLoading ? "Checking..." : "↻ Re-Check"}
              </button>
            </div>
          </div>
        </div>
      `;
    } else {
      html += `
        <div class="m-card" id="frai-midas-unlocked-card" style="border:1.5px solid #10b981;background:#ecfdf5">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
            <div>
              <div style="font-size:13.5px;font-weight:800;color:#065f46">
                ✓ Stage-2 MIDAS Civil NX Complete &amp; Geometry-Locked — Final Design Report AI Unlocked!
              </div>
              <div style="font-size:12px;color:#047857;margin-top:3px">
                Run <code>${hEsc(rd.matched_run_id)}</code> · ${hEsc(dig ? dig.civil_nx : "MIDAS Civil NX")} ·
                Status: <b>${dig && dig.all_pass ? "ALL CHECKS PASS" : "VERIFIED FEA"}</b> ·
                Peak Utilization: <b>${dig ? Math.round((dig.worst_dc || 0) * 100) : 0}%</b> ·
                Max LL Deflection: <b>${dig && dig.max_ll_defl_mm != null ? dig.max_ll_defl_mm + " mm" : "Verified"}</b> ·
                Passes: <b>${dig ? dig.rounds_used : 1}</b>
              </div>
            </div>
            <div style="display:flex;gap:6px;align-items:center">
              <input type="file" id="frai-import-midas-inp" accept=".json" style="display:none">
              <button type="button" class="m-btn sm" id="frai-btn-import-midas" title="Switch or attach another completed MIDAS run JSON">📤 Switch Run</button>
              <button type="button" class="m-btn sm" id="frai-btn-recheck-midas">↻ Sync</button>
            </div>
          </div>
        </div>
      `;
    }

    if (studioState.subTab === "ai") {
      // 1-CLICK DETERMINISTIC FINAL REPORT COMPILER + AI CHAT
      html += `
        <div class="m-card" style="opacity:${midasOk ? "1" : "0.68"}">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
            <strong style="font-size:13.8px;color:#0f2b46">1. Sample-Faithful 14-Chapter Final D&amp;D Report Compiler (Word .docx + Vector .pdf + Formula .xlsx + .zip)</strong>
            <span class="m-badge ${midasOk ? "ok" : "warn"}">${midasOk ? "Ready · Locked Template" : "Locked Until MIDAS Complete"}</span>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:8px;margin-bottom:10px">
            <div class="m-ctrl">
              <label>Report Scope</label>
              <select id="frai-scope" ${!midasOk ? "disabled" : ""}>
                <option value="complete" ${studioState.reportScope === "complete" ? "selected" : ""}>Complete D&amp;D Dossier (Ch. 0–13 + SOR)</option>
                <option value="superstructure" ${studioState.reportScope === "superstructure" ? "selected" : ""}>Vol I — Superstructure, FEA &amp; Bearings</option>
                <option value="substructure" ${studioState.reportScope === "substructure" ? "selected" : ""}>Vol II — Hydraulics, Pier, Abutment &amp; Found.</option>
              </select>
            </div>
            <div class="m-ctrl">
              <label>Active KB SOR Schedule (Ch. 13)</label>
              <select id="frai-sor-sel" ${!midasOk ? "disabled" : ""}>
                ${scheds.map(s => `<option value="${hEsc(s.sor_id)}" ${s.sor_id === studioState.sorId ? "selected" : ""}>${hEsc(s.sor_name)}</option>`).join("")}
              </select>
            </div>
            <div class="m-ctrl">
              <label>Client / Authority</label>
              <input type="text" id="frai-client" value="${hEsc(studioState.clientName)}" placeholder="e.g. PW(R&B) Jammu / NHAI" ${!midasOk ? "disabled" : ""}>
            </div>
            <div class="m-ctrl">
              <label>Doc No. &amp; Rev</label>
              <div style="display:flex;gap:5px">
                <input type="text" id="frai-docno" value="${hEsc(studioState.docNo)}" placeholder="DL/BRG/2026/DC-01" style="flex:1" ${!midasOk ? "disabled" : ""}>
                <input type="text" id="frai-rev" value="${hEsc(studioState.revision)}" placeholder="R0" style="width:52px" ${!midasOk ? "disabled" : ""}>
              </div>
            </div>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">
            <button type="button" class="m-btn primary" id="frai-btn-compile-now" style="background:#0f2b46;border-color:#0f2b46;font-weight:800" ${(!midasOk || studioState.directCompileLoading) ? "disabled" : ""}>
              ${studioState.directCompileLoading ? "⏳ Compiling MIDAS-Verified Report..." : "📘 Compile Final 14-Chapter Design Report (.pdf + .docx + .xlsx + .zip)"}
            </button>
            ${dRep ? `
              <a class="m-btn primary" href="${hEsc(dRep.pdf_url)}" download="${hEsc(dRep.pdf_filename)}" style="background:#b91c1c;border-color:#b91c1c">⬇ Final PDF (${dRep.pdf_pages}p)</a>
              <a class="m-btn primary" href="${hEsc(dRep.docx_url)}" download="${hEsc(dRep.docx_filename)}" style="background:#0f766e;border-color:#0f766e">⬇ Editable Word (.docx)</a>
              <a class="m-btn" href="${hEsc(dRep.xlsx_url)}" download="${hEsc(dRep.xlsx_filename)}">⬇ Formula Excel (.xlsx)</a>
              <a class="m-btn" href="${hEsc(dRep.zip_url)}" download="${hEsc(dRep.zip_filename)}">📦 Complete Dossier (.zip)</a>
            ` : ""}
          </div>
        </div>

        <div class="m-card dl-rai-shell" id="dl-report-ai-card">
          <div class="dl-rai-hdr">
            <div>
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span style="font-size:14.5px;font-weight:800;color:#0f2b46">✦ Interactive Final Design Report AI Architect</span>
                <span class="m-badge ok">Prefix-Cached · Temp 0.15</span>
                <span class="m-badge" style="background:#e0f2fe;color:#0369a1;border-color:#7dd3fc">Scoped Report KB</span>
              </div>
              <div style="font-size:11.8px;color:var(--ink2);margin-top:2px">
                Discuss verified MIDAS FEA checks, customize Executive Summary / QA Notes, audit SOR rates, or generate custom Proof-Check Replies.
              </div>
            </div>
            <div style="display:flex;gap:6px;align-items:center;flex-wrap:nowrap;flex-shrink:0">
              <button type="button" class="m-btn sm" id="dl-rai-open-kb-btn" style="border-color:#0f766e;color:#0f766e;font-weight:700;white-space:nowrap">📚 Report KB &amp; Rules</button>
              <select id="dl-rai-think-sel" style="width:auto;min-width:108px;max-width:128px;padding:4px 8px;border:1px solid #cbd5e1;border-radius:6px;font-size:11.5px;font-weight:700;background:#fff">
                <option value="fast" ${studioState.aiThinking === "fast" ? "selected" : ""}>⚡ Fast</option>
                <option value="standard" ${studioState.aiThinking === "standard" ? "selected" : ""}>⚖ Standard</option>
                <option value="high" ${studioState.aiThinking === "high" ? "selected" : ""}>🧠 Deep</option>
              </select>
              <button type="button" class="m-btn sm" id="dl-rai-clear-btn" style="white-space:nowrap">🗑 Clear</button>
            </div>
          </div>

          <div class="dl-rai-presets">
            <button type="button" class="dl-rai-chip" data-rai-q="Inspect the verified MIDAS Civil NX FEA checks and compile the complete 14-chapter Final Design Report (PDF, Word, Excel, ZIP) with Jammu SOR Chapter 13." ${!midasOk ? "disabled" : ""}>📘 Full 14-Ch MIDAS D&amp;D Report</button>
            <button type="button" class="dl-rai-chip" data-rai-q="Review governing MIDAS Civil NX bending, shear, deflection, and foundation utilization ratios and summarize key proof-checking observations." ${!midasOk ? "disabled" : ""}>🔍 Audit Verified MIDAS Ratios</button>
            <button type="button" class="dl-rai-chip" data-rai-q="Generate a formal Proof-Check Compliance & Clause Substantiation Note (.docx) citing exact IRC:6, IRC:112, IRC:78, and IRC:83 clauses for this verified bridge." ${!midasOk ? "disabled" : ""}>📝 Proof-Check Reply (.docx)</button>
          </div>

          <div class="dl-rai-msgs" id="dl-rai-msgs">${buildAiMessagesHtml()}</div>

          <div class="dl-rai-input-row">
            <textarea id="dl-rai-input" rows="2" placeholder="${midasOk ? "Ask Final Design Report AI (e.g., 'Compile complete 45m PW(R&B) Jammu D&D report with custom QA notes on 7-day curing & jacking elongation')..." : "🔒 Locked: Complete Stage-2 MIDAS Civil NX verification in Step 3 first (or attach a verified MIDAS run above) to unlock Final Design Report AI."}" ${(!midasOk || studioState.aiStreaming) ? "disabled" : ""}></textarea>
            <button type="button" class="m-btn primary" id="dl-rai-send-btn" style="background:#0f2b46;border-color:#0f2b46;min-width:96px" ${(!midasOk || studioState.aiStreaming) ? "disabled" : ""}>
              ${studioState.aiStreaming ? "⏳ Running..." : (midasOk ? "✦ Send" : "🔒 Locked")}
            </button>
          </div>
        </div>
      `;
    } else {
      // TAB 2: DEDICATED SCOPED REPORT KNOWLEDGE BASE & ECONOMICAL INSTRUCTIONS MANAGER
      html += `
        <div class="m-card">
          <h3 style="margin-bottom:6px">
            <span>⚡ Economical Context &amp; Prefix-Cache Budget (Dedicated to Final Report AI)</span>
            <span class="m-badge ok">90%+ KV Prefix-Cache Ready</span>
          </h3>
          <p class="m-sub" style="margin-bottom:10px">
            Report AI's instructions and Knowledge Base are strictly isolated from UI/API noise so every turn stays ultra-fast, accurate, and economical.
          </p>
          <div class="nx-summary-grid">
            <div class="nx-tile">
              <div class="nx-tile-k">1. Byte-Frozen System Blueprint</div>
              <div class="nx-tile-v">~${eco.frozen_system_tokens || 520} tokens</div>
              <div class="nx-tile-s">Cached at #0 prefix across all turns (0.1× cached token cost)</div>
            </div>
            <div class="nx-tile">
              <div class="nx-tile-k">2. Compact MIDAS FEA Digest</div>
              <div class="nx-tile-v">~${eco.midas_digest_tokens || 240} tokens</div>
              <div class="nx-tile-s">Replaces 25,000-token raw FEA dumps with exact governing envelopes</div>
            </div>
            <div class="nx-tile">
              <div class="nx-tile-k">3. Scoped Report KB Documents</div>
              <div class="nx-tile-v">${studioState.kbDocs.length || eco.scoped_kb_docs_count || 0} Active Docs</div>
              <div class="nx-tile-s">${studioState.kbExcludedCount || eco.excluded_noise_docs || 0} unrelated API/UI/other-bridge docs excluded</div>
            </div>
            <div class="nx-tile">
              <div class="nx-tile-k">4. Report AI Super Instructions</div>
              <div class="nx-tile-v">${studioState.superInstructionText ? `~${Math.max(1, Math.round(studioState.superInstructionText.length / 3.8))} tok` : "0 tok (Default)"}</div>
              <div class="nx-tile-s">${studioState.superInstructionText.length} chars custom override</div>
            </div>
          </div>
        </div>

        <div class="m-card">
          <h3 style="margin-bottom:6px">
            <span>🎯 Dedicated Report AI Super Instructions (Supreme Authority — <code>report_ai</code> Scope Only)</span>
            <span class="m-badge">${studioState.superInstructionText.length} chars</span>
          </h3>
          <p class="m-sub" style="margin-bottom:8px">
            Write concise, permanent formatting or engineering rules exclusively for Final Design Report AI (e.g., preferred authority title, concrete cover table notes, proof-consultant clauses, or SOR lead assumptions). Keep concise for maximum token economy.
          </p>
          <textarea id="frai-super-txt" rows="4" style="width:100%;padding:9px 11px;border:1px solid #cbd5e1;border-radius:8px;font-size:12.5px;font-family:inherit" placeholder="Example: Address reports to Chief Engineer PW(R&B) Jammu. Always highlight IRC:112 Cl. 12.3.2 crack-width limit (0.20mm) and ±5% jacking elongation tolerance in QA recommendations.">${hEsc(studioState.superInstructionText)}</textarea>
          <div style="display:flex;gap:8px;margin-top:8px;align-items:center">
            <button type="button" class="m-btn primary" id="frai-btn-save-super" ${studioState.superSaving ? "disabled" : ""}>
              ${studioState.superSaving ? "Saving..." : "💾 Save Report AI Instructions"}
            </button>
            <button type="button" class="m-btn sm" id="frai-btn-clear-super">Clear</button>
          </div>
        </div>

        <div class="m-card">
          <h3 style="margin-bottom:6px">
            <span>📥 Add Reference Clause / Sample Standard to Report KB Only</span>
            <span class="m-badge ok">Tagged: Report Reference</span>
          </h3>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:8px">
            <form id="frai-kb-upload-form" style="padding:10px;border:1px solid var(--line);border-radius:8px;background:var(--paper)">
              <div style="font-weight:700;font-size:12.5px;margin-bottom:6px">Upload Sample Report / Circular / SOR (.pdf, .docx, .xlsx, .md)</div>
              <input type="file" id="frai-kb-file" accept=".pdf,.docx,.xlsx,.xlsm,.csv,.md,.txt" required style="margin-bottom:6px;width:100%">
              <input type="text" id="frai-kb-up-title" placeholder="Optional Title (e.g. PW(R&B) D&D Clause Notes)" style="width:100%;margin-bottom:6px">
              <button type="submit" class="m-btn sm primary" ${studioState.kbUploading ? "disabled" : ""}>${studioState.kbUploading ? "Indexing..." : "📤 Upload to Report KB"}</button>
            </form>
            <form id="frai-kb-note-form" style="padding:10px;border:1px solid var(--line);border-radius:8px;background:var(--paper)">
              <div style="font-weight:700;font-size:12.5px;margin-bottom:6px">Paste Compact Report Clause / Standard Note</div>
              <div style="display:flex;gap:6px;margin-bottom:6px">
                <input type="text" id="frai-nt-title" placeholder="Note Title" required style="flex:1">
                <input type="text" id="frai-nt-code" placeholder="Code Ref (e.g. IRC:112)" style="width:120px">
              </div>
              <textarea id="frai-nt-body" rows="2" placeholder="Paste concise clause or departmental requirement..." required style="width:100%;margin-bottom:6px"></textarea>
              <button type="submit" class="m-btn sm primary">💾 Save Report Note</button>
            </form>
          </div>

          <div style="margin-top:14px">
            <strong style="font-size:12.8px;color:#0f2b46">Scoped Report Knowledge Base Documents (${studioState.kbDocs.length})</strong>
            <div class="m-table-scroll" style="margin-top:6px;max-height:260px;overflow:auto">
              <table class="m-table" style="font-size:11.5px">
                <tr><th>Title</th><th>Category</th><th>Code Ref</th><th>Chunks</th><th>Action</th></tr>
                ${studioState.kbDocs.map(d => `
                  <tr>
                    <td><b>${hEsc(d.title)}</b></td>
                    <td>${hEsc(d.category)}</td>
                    <td class="mono">${hEsc(d.code_ref || "—")}</td>
                    <td class="mono">${d.chunk_count}</td>
                    <td>
                      <button type="button" class="linkbtn" data-frai-view-doc="${hEsc(d.doc_id)}">Inspect</button>
                      ${d.added_by === "user" ? ` · <button type="button" class="linkbtn" style="color:#dc2626" data-frai-del-doc="${hEsc(d.doc_id)}">Delete</button>` : ""}
                    </td>
                  </tr>
                `).join("")}
              </table>
            </div>
          </div>
        </div>
      `;
    }

    html += `</div>`;
    container.innerHTML = html;

    // Wire events for Stage 5
    const tAi = document.getElementById("frai-tab-ai");
    if (tAi) tAi.onclick = () => { studioState.subTab = "ai"; renderFinalReportAiTab(container, true); };
    const tKb = document.getElementById("frai-tab-kb");
    if (tKb) tKb.onclick = () => { studioState.subTab = "kb"; refreshReportKbDocs(); renderFinalReportAiTab(container, true); };

    const goMidas = document.getElementById("frai-btn-goto-midas");
    if (goMidas && window.DL_BRIDGE) goMidas.onclick = () => window.DL_BRIDGE.switchTab("midas");

    const impBtn = document.getElementById("frai-btn-import-midas");
    const impInp = document.getElementById("frai-import-midas-inp");
    if (impBtn && impInp) {
      impBtn.onclick = () => impInp.click();
      impInp.onchange = () => {
        const f = impInp.files && impInp.files[0];
        impInp.value = "";
        if (f) importVerifiedMidasRunFile(f);
      };
    }
    const rechk = document.getElementById("frai-btn-recheck-midas");
    if (rechk) rechk.onclick = () => refreshMidasReadiness();

    const scSel = document.getElementById("frai-scope");
    if (scSel) scSel.onchange = e => { studioState.reportScope = e.target.value; };
    const sorSel2 = document.getElementById("frai-sor-sel");
    if (sorSel2) sorSel2.onchange = e => { studioState.sorId = e.target.value; };
    const clInp = document.getElementById("frai-client");
    if (clInp) clInp.onchange = e => { studioState.clientName = e.target.value; };
    const dnInp = document.getElementById("frai-docno");
    if (dnInp) dnInp.onchange = e => { studioState.docNo = e.target.value; };
    const rvInp = document.getElementById("frai-rev");
    if (rvInp) rvInp.onchange = e => { studioState.revision = e.target.value; };

    const cmpBtn = document.getElementById("frai-btn-compile-now");
    if (cmpBtn) cmpBtn.onclick = () => compileDirectFinalReport();

    const openKbBtn = document.getElementById("dl-rai-open-kb-btn");
    if (openKbBtn) openKbBtn.onclick = () => { studioState.subTab = "kb"; refreshReportKbDocs(); renderFinalReportAiTab(container, true); };

    const thSel = document.getElementById("dl-rai-think-sel");
    if (thSel) thSel.onchange = e => { studioState.aiThinking = e.target.value; };
    const clrBtn = document.getElementById("dl-rai-clear-btn");
    if (clrBtn) {
      clrBtn.onclick = () => {
        studioState.aiHistory = [];
        studioState.aiMessages = studioState.aiMessages.slice(0, 1);
        renderFinalReportAiTab(container, true);
      };
    }

    container.querySelectorAll("[data-rai-q]").forEach(btn => {
      btn.onclick = () => sendReportAiPrompt(btn.dataset.raiQ);
    });

    const raiInp = document.getElementById("dl-rai-input");
    const raiSend = document.getElementById("dl-rai-send-btn");
    if (raiSend && raiInp) {
      const doSend = () => {
        const v = raiInp.value.trim();
        if (!v) return;
        raiInp.value = "";
        sendReportAiPrompt(v);
      };
      raiSend.onclick = doSend;
      raiInp.onkeydown = e => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          doSend();
        }
      };
    }
    wireMessageButtons(document.getElementById("dl-rai-msgs"));

    // KB & Instructions Manager events
    const saveSupBtn = document.getElementById("frai-btn-save-super");
    const supTxtEl = document.getElementById("frai-super-txt");
    if (saveSupBtn && supTxtEl) {
      saveSupBtn.onclick = async () => {
        studioState.superSaving = true;
        renderFinalReportAiTab(container, true);
        try {
          const r = await fetch("/api/ai/super-instructions", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ scope: "report_ai", content: supTxtEl.value }),
          });
          if (r.ok) {
            studioState.superInstructionText = supTxtEl.value;
            await refreshMidasReadiness();
            await refreshReportKbDocs();
            if (typeof toast === "function") toast("✓ Saved dedicated Report AI Super Instructions!");
          }
        } finally {
          studioState.superSaving = false;
          renderFinalReportAiTab(container, true);
        }
      };
    }
    const clrSupBtn = document.getElementById("frai-btn-clear-super");
    if (clrSupBtn && supTxtEl) {
      clrSupBtn.onclick = () => { supTxtEl.value = ""; };
    }

    const upForm = document.getElementById("frai-kb-upload-form");
    if (upForm) {
      upForm.onsubmit = async e => {
        e.preventDefault();
        const fEl = document.getElementById("frai-kb-file");
        const tEl = document.getElementById("frai-kb-up-title");
        const f = fEl && fEl.files && fEl.files[0];
        if (!f) return;
        studioState.kbUploading = true;
        renderFinalReportAiTab(container, true);
        try {
          const fd = new FormData();
          fd.append("file", f);
          fd.append("title", (tEl && tEl.value.trim()) || f.name);
          fd.append("category", "Report Reference");
          fd.append("code_ref", "Report Reference");
          fd.append("tags", "report_ai,report_reference");
          const r = await fetch("/api/kb/upload", { method: "POST", body: fd });
          if (!r.ok) {
            const ej = await r.json().catch(() => ({}));
            throw new Error(ej.detail || `HTTP ${r.status}`);
          }
          await refreshReportKbDocs();
          await refreshMidasReadiness();
          if (typeof toast === "function") toast("✓ Indexed document into Scoped Report KB!");
        } catch (err) {
          if (typeof toast === "function") toast("Upload failed: " + err.message);
        } finally {
          studioState.kbUploading = false;
          renderFinalReportAiTab(container, true);
        }
      };
    }

    const ntForm = document.getElementById("frai-kb-note-form");
    if (ntForm) {
      ntForm.onsubmit = async e => {
        e.preventDefault();
        const tEl = document.getElementById("frai-nt-title");
        const cEl = document.getElementById("frai-nt-code");
        const bEl = document.getElementById("frai-nt-body");
        if (!tEl || !bEl || !bEl.value.trim()) return;
        try {
          const r = await fetch("/api/kb/note", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              title: tEl.value.trim(),
              code_ref: (cEl && cEl.value.trim()) || "Report Clause",
              category: "Report Reference",
              tags: "report_ai,report_reference",
              content: bEl.value.trim(),
            }),
          });
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          await refreshReportKbDocs();
          await refreshMidasReadiness();
          if (typeof toast === "function") toast("✓ Saved Report Clause Note to Scoped KB!");
        } catch (err) {
          if (typeof toast === "function") toast("Note failed: " + err.message);
        }
      };
    }

    container.querySelectorAll("[data-frai-view-doc]").forEach(btn => {
      btn.onclick = () => {
        if (window.DL_BRIDGE && typeof window.DL_BRIDGE.openKbDoc === "function") {
          window.DL_BRIDGE.openKbDoc(btn.dataset.fraiViewDoc);
        }
      };
    });
    container.querySelectorAll("[data-frai-del-doc]").forEach(btn => {
      btn.onclick = async () => {
        const did = btn.dataset.fraiDelDoc;
        if (!did) return;
        try {
          const r = await fetch(`/api/kb/documents/${encodeURIComponent(did)}`, { method: "DELETE" });
          if (r.ok) {
            await refreshReportKbDocs();
            await refreshMidasReadiness();
            if (typeof toast === "function") toast("Deleted document from Report KB.");
          }
        } catch (_) {}
      };
    });
  }

  function mount(containerId) {
    _estimateMountId = containerId || "dl-report-studio-mount";
    rerenderEstimateCard();
    loadSorSchedules(false);
    refreshMidasReadiness();
  }

  // Keep MIDAS gate automatically synchronized whenever bridge parameters or active MIDAS run change!
  window.addEventListener("dl:context-changed", () => {
    if (_finalTabContainer && document.body.contains(_finalTabContainer)) {
      refreshMidasReadiness();
    }
  });

  window.DL_REPORT_STUDIO = {
    mount,
    renderFinalReportAiTab,
    refreshMidasReadiness,
    refreshReportKbDocs,
    loadSorSchedules,
    runSorLookup,
    generateDetailedEstimate,
    sendReportAiPrompt,
    getActiveEstimateParams: () => ({
      sor_id: studioState.sorId,
      gst_pct: Number(studioState.gstPct),
      contingency_pct: Number(studioState.contingencyPct),
      qc_pct: Number(studioState.qcPct),
      carriage_lead_pct: Number(studioState.carriageLeadPct),
    }),
    getState: () => studioState,
  };
})();
