/* Dedicated Report, Jammu SOR Detailed Estimate & Consistent Report AI Studio (v6.31.0 — K-102). */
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
    // Dedicated Report & Estimate AI Architect state
    aiOpen: true,
    aiStreaming: false,
    aiThinking: "standard",
    aiHistory: [],
    aiMessages: [
      {
        role: "assistant",
        content:
          "**Consistent Report & Estimate AI Architect** ready.\n\n" +
          "- Fetches verified rates straight from **Knowledge Base SORs** (default: **J&K PW(R&B) Jammu SOR 2022/2024**, Haryana HSR, or any official State SOR you upload).\n" +
          "- Generates **100% consistent, locked-schema** 14-Chapter Bridge Design Reports (`.docx` + `.pdf` + `.xlsx` + `.zip`) & 7-Sheet Live-Formula Detailed Estimates.",
        artifacts: [],
        stepTrace: [],
      },
    ],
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

  function getActiveReportMeta() {
    const docNo = document.getElementById("m-rep-docno");
    const rev = document.getElementById("m-rep-rev");
    const dsgn = document.getElementById("m-rep-dsgn");
    const chkd = document.getElementById("m-rep-chkd");
    const appd = document.getElementById("m-rep-appd");
    return {
      doc_no: docNo ? docNo.value : "",
      revision: rev ? rev.value : "R0",
      designed_by: dsgn ? dsgn.value : "Design Engineer",
      checked_by: chkd ? chkd.value : "Senior Bridge Engineer",
      approved_by: appd ? appd.value : "Principal Consultant",
    };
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
        rerender();
      }
    } catch (_) {}
    return studioState.schedules;
  }

  async function runSorLookup(queryText) {
    const q = String(queryText != null ? queryText : studioState.sorSearchQuery).trim();
    studioState.sorSearchQuery = q;
    studioState.sorSearchLoading = true;
    rerender();
    try {
      const url = `/api/sor/lookup?q=${encodeURIComponent(q)}&sor_id=${encodeURIComponent(studioState.sorId)}&top_k=10`;
      const r = await fetch(url);
      const j = await r.json();
      studioState.sorSearchItems = (r.ok && Array.isArray(j.items)) ? j.items : [];
    } catch (_) {
      studioState.sorSearchItems = [];
    } finally {
      studioState.sorSearchLoading = false;
      rerender();
    }
  }

  async function uploadOfficialSorFile(file) {
    if (!file) return;
    studioState.sorUploadLoading = true;
    rerender();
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
      if (typeof toast === "function") {
        toast(`✓ Uploaded Official SOR to KB: ${j.sor_name} (${j.items_imported} rate items indexed)!`);
      }
    } catch (err) {
      if (typeof toast === "function") toast("SOR Upload failed: " + err.message);
    } finally {
      studioState.sorUploadLoading = false;
      rerender();
    }
  }

  async function generateDetailedEstimate(autoDownloadXlsx) {
    const snap = getActiveBridgeSnap();
    studioState.estLoading = true;
    rerender();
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
      rerender();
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
      streaming: true,
      liveStep: "Connecting to Consistent Report & SOR AI...",
    };
    studioState.aiMessages.push(aiMsg);
    rerender();
    scrollAiToBottom();

    const snap = getActiveBridgeSnap();
    try {
      const resp = await fetch("/api/report-ai/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          llm_history: studioState.aiHistory.slice(-10),
          stage1_snapshot: snap,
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
      aiMsg.content = aiMsg.content || `**Report AI Error:** ${err.message}`;
    } finally {
      studioState.aiStreaming = false;
      rerender();
      scrollAiToBottom();
    }
  }

  function scrollAiToBottom() {
    const el = document.getElementById("dl-rai-msgs");
    if (el) el.scrollTop = el.scrollHeight;
  }

  function buildAiMessagesHtml() {
    return studioState.aiMessages.map(m => {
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
      return `<div class="dl-rai-ai">${stepsHtml}${proseHtml}${artsHtml}</div>`;
    }).join("");
  }

  function renderAiMessagesOnly() {
    const el = document.getElementById("dl-rai-msgs");
    if (el) {
      el.innerHTML = buildAiMessagesHtml();
      scrollAiToBottom();
    }
  }

  let _mountId = "dl-report-studio-mount";

  function rerender() {
    const host = document.getElementById(_mountId);
    if (!host) return;
    const scheds = studioState.schedules.length
      ? studioState.schedules
      : [{ sor_id: "jk_jammu_sor_2022_24", sor_name: "J&K PW(R&B) Jammu SOR (2022/2024 Bridge Ref.)", edition: "JKSOR-2022/2024", item_count: 38, is_user_uploaded: false }];
    const activeSched = scheds.find(s => s.sor_id === studioState.sorId) || scheds[0];
    const est = studioState.estResult && studioState.estResult.ok ? studioState.estResult : null;
    const estFin = est && est.estimate ? est.estimate.financials : null;
    const estParts = est && est.estimate ? (est.estimate.part_totals || []) : [];

    host.innerHTML = `
      <!-- CARD 3: DETAILED BRIDGE COST ESTIMATE STUDIO (JAMMU SOR DEFAULT + UNIVERSAL KB SOR) -->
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

        <!-- ACTIVE KB SOR BAR -->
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
            <button type="button" class="m-btn sm" id="dl-sor-upload-btn" style="border-color:#0f766e;color:#0f766e;font-weight:700;height:34px" ${studioState.sorUploadLoading ? "disabled" : ""} title="Upload official State SOR Excel/PDF/Word to Knowledge Base">
              ${studioState.sorUploadLoading ? "⏳ Indexing SOR..." : "📤 Upload Official SOR"}
            </button>
          </div>
        </div>

        <!-- ACTION ROW -->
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
              <div class="dl-est-kpi-s">GST ${estFin.gst_pct}% · Cont ${estFin.contingency_pct}% · QC ${estFin.qc_pct}%${estFin.carriage_lead_pct ? ` · Lead ${estFin.carriage_lead_pct}%` : ""}</div>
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

        <!-- LIVE KB SOR RATE LOOKUP -->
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

      <!-- CARD 4: DEDICATED SPECIAL REPORT & ESTIMATE AI ARCHITECT (CONSISTENT LOCKED-SCHEMA MODE) -->
      <div class="m-card dl-rai-shell" id="dl-report-ai-card">
        <div class="dl-rai-hdr">
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span style="font-size:14.5px;font-weight:800;color:#0f2b46">✦ Dedicated Report &amp; Estimate AI Architect</span>
              <span class="m-badge ok">Locked-Schema Consistency · Temp 0.15</span>
              <span class="m-badge" style="background:#e0f2fe;color:#0369a1;border-color:#7dd3fc">KB SOR Grounded</span>
            </div>
            <div style="font-size:11.8px;color:var(--ink2);margin-top:2px">
              Specialist AI strictly dedicated to consistent Bridge Design Reports, DPR Abstracts &amp; Jammu/State SOR Cost Estimates — zero invented rates, direct Word/PDF/Excel download cards.
            </div>
          </div>
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:nowrap;flex-shrink:0">
            <button type="button" class="m-btn sm" id="dl-rai-super-btn" style="border-color:#d97706;color:#92400e;font-weight:700;white-space:nowrap" title="Set supreme-priority custom rules exclusively for Report & Estimate AI">⚡ Report AI Rules</button>
            <select id="dl-rai-think-sel" style="width:auto;min-width:108px;max-width:128px;padding:4px 8px;border:1px solid #cbd5e1;border-radius:6px;font-size:11.5px;font-weight:700;background:#fff">
              <option value="fast" ${studioState.aiThinking === "fast" ? "selected" : ""}>⚡ Fast</option>
              <option value="standard" ${studioState.aiThinking === "standard" ? "selected" : ""}>⚖ Standard</option>
              <option value="high" ${studioState.aiThinking === "high" ? "selected" : ""}>🧠 Deep</option>
            </select>
            <button type="button" class="m-btn sm" id="dl-rai-clear-btn" style="white-space:nowrap" title="Reset Report AI chat">🗑 Clear</button>
          </div>
        </div>

        <div class="dl-rai-presets">
          <button type="button" class="dl-rai-chip" data-rai-q="Generate the complete consistent 14-chapter Bridge Design Report (Word, PDF, Excel, ZIP) with Chapter 13 Jammu SOR Estimate for the active bridge.">📘 Full 14-Ch Report + Jammu SOR</button>
          <button type="button" class="dl-rai-chip" data-rai-q="Generate the 7-sheet live-formula Detailed Bridge Cost Estimate (Excel, PDF, Word) using the active Jammu SOR from Knowledge Base and explain part-wise cost share.">📊 7-Sheet Jammu SOR Estimate</button>
          <button type="button" class="dl-rai-chip" data-rai-q="Look up the exact Jammu SOR rates from Knowledge Base for PSC M45 concrete, HYSD Fe500D rebar, HT prestressing strands, 1200mm bored piles, and POT-PTFE bearings.">🔍 Audit Jammu SOR Rates (KB)</button>
          <button type="button" class="dl-rai-chip" data-rai-q="Recalculate and generate the Detailed Jammu SOR Estimate with 10% hilly terrain carriage lead and 18% GST for Katra / Reasi J&K site.">🏔 Jammu Hilly Estimate (+10% Lead)</button>
        </div>

        <div class="dl-rai-msgs" id="dl-rai-msgs">${buildAiMessagesHtml()}</div>

        <div class="dl-rai-input-row">
          <textarea id="dl-rai-input" rows="2" placeholder="Ask Report & Estimate AI (e.g., 'Generate complete 45m PW(R&B) Jammu report with Chapter 13 SOR abstract' or 'Lookup M50 PSC & Elastomeric bearing rates from Jammu SOR')..." ${studioState.aiStreaming ? "disabled" : ""}></textarea>
          <button type="button" class="m-btn primary" id="dl-rai-send-btn" style="background:#0f2b46;border-color:#0f2b46;min-width:96px" ${studioState.aiStreaming ? "disabled" : ""}>
            ${studioState.aiStreaming ? "⏳ Running..." : "✦ Send"}
          </button>
        </div>
      </div>
    `;

    // Wire events
    const sorSel = document.getElementById("dl-sor-select");
    if (sorSel) sorSel.onchange = e => { studioState.sorId = e.target.value; rerender(); };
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

    const supBtn = document.getElementById("dl-rai-super-btn");
    if (supBtn) {
      supBtn.onclick = () => {
        if (window.DL_SUPER_INSTRUCTION && typeof window.DL_SUPER_INSTRUCTION.openModal === "function") {
          window.DL_SUPER_INSTRUCTION.openModal("report_ai");
        }
      };
    }
    const thSel = document.getElementById("dl-rai-think-sel");
    if (thSel) thSel.onchange = e => { studioState.aiThinking = e.target.value; };
    const clrBtn = document.getElementById("dl-rai-clear-btn");
    if (clrBtn) {
      clrBtn.onclick = () => {
        studioState.aiHistory = [];
        studioState.aiMessages = studioState.aiMessages.slice(0, 1);
        rerender();
      };
    }

    host.querySelectorAll("[data-rai-q]").forEach(btn => {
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
  }

  function mount(containerId) {
    _mountId = containerId || "dl-report-studio-mount";
    rerender();
    loadSorSchedules(false);
  }

  window.DL_REPORT_STUDIO = {
    mount,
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
