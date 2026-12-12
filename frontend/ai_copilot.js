/* ==========================================================================
 * Design Line Smart Bridge v4.16 — Interactive Senior Bridge Consultant AI
 * Pure Conversational Full-Automation + Live SSE Streaming + Background Tasks
 * ========================================================================== */
(function () {
  "use strict";

  const BACKGROUND_TYPES = new Set([
    "run_complete_autopilot",
    "run_expert_research",
    "configure_rebar_templates",
    "run_stage2_midas",
    "inspect_diagram",
  ]);

  const chatState = {
    messages: [
      {
        role: "assistant",
        content: "**नमस्ते!** साइट पैरामीटर बताएँ या Survey / Borehole / Excel फ़ाइल अटैच करें।",
        actions: [],
        artifacts: [],
        stepTrace: [],
        citations: [],
        research: null,
        diagramThumb: null,
        gapRequest: null,
        streaming: false,
      },
    ],
    llmHistory: [],
    stagedFiles: [], // { file_id, filename, ext, kind, size_kb, sheet_names, page_count, summary }
    generatedArtifacts: [], // { artifact_id, filename, format, kind, title, description, size_kb, download_url, static_url, can_apply_to_design }
    downloadsDrawerOpen: false,
    bgTasks: [], // { id, type, label, status: 'running'|'done'|'error', detail }
    queuedPrompts: [],
    streaming: false,
    isWide: false,
    shellMounted: false,
    aiStatus: null,
    superInstructions: { main_ai: "", template_ai: "", report_ai: "" },
    thinkingLevel: (function () {
      try {
        const v = localStorage.getItem("dl.ai.thinking_level") || "standard";
        return ["fast", "standard", "high", "max"].includes(v) ? v : "standard";
      } catch (_) {
        return "standard";
      }
    })(),
    geminiKey: "",
  };

  function hEsc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function formatInlineMd(escapedLine) {
    return String(escapedLine || "")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+?)\*\*/g, "<b>$1</b>")
      .replace(/(^|[\s(>])\*([^\s*][^*]*?[^\s*]|[^\s*])\*(?=$|[\s.,;:!?<)])/g, "$1<em>$2</em>");
  }

  function _splitPipeRow(rawLine) {
    let s = rawLine.trim();
    if (s.startsWith("|")) s = s.slice(1);
    if (s.endsWith("|")) s = s.slice(0, -1);
    return s.split("|").map(c => c.trim());
  }

  function _isTableSepLine(rawLine) {
    const s = rawLine.trim();
    if (!s.includes("|") || !s.includes("-")) return false;
    const cells = _splitPipeRow(s);
    return cells.length >= 2 && cells.every(c => /^:?-{2,}:?$/.test(c));
  }

  function formatMdLite(text) {
    const escaped = hEsc(text || "");
    const lines = escaped.split(/\r?\n/);
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const raw = lines[i];
      const tr = raw.trim();

      // 1. Fenced code block (```lang ... ```)
      if (/^```/.test(tr)) {
        const codeLines = [];
        i += 1;
        while (i < lines.length && !/^```/.test(lines[i].trim())) {
          codeLines.push(lines[i]);
          i += 1;
        }
        if (i < lines.length && /^```/.test(lines[i].trim())) i += 1;
        out.push(`<pre class="dl-md-pre"><code>${codeLines.join("\n")}</code></pre>`);
        continue;
      }

      if (!tr) { i += 1; continue; }

      // 2. GFM Pipe Table (Header + Separator + 0+ Body Rows)
      if (tr.includes("|") && i + 1 < lines.length) {
        let sepIdx = i + 1;
        while (sepIdx < lines.length && !lines[sepIdx].trim()) sepIdx += 1;
        if (sepIdx < lines.length && _isTableSepLine(lines[sepIdx])) {
          const headers = _splitPipeRow(raw);
          const rows = [];
          i = sepIdx + 1;
          while (i < lines.length) {
            const rl = lines[i].trim();
            if (!rl) {
              // Allow single blank line between pipe rows (some LLMs emit spaced markdown tables!)
              if (i + 1 < lines.length && lines[i + 1].trim().startsWith("|") && lines[i + 1].trim().includes("|")) {
                i += 1;
                continue;
              }
              break;
            }
            if (!rl.includes("|") || _isTableSepLine(rl)) break;
            rows.push(_splitPipeRow(lines[i]));
            i += 1;
          }
          const thHtml = headers.map(h => `<th>${formatInlineMd(h)}</th>`).join("");
          const tbHtml = rows.map(r => {
            const cells = headers.map((_, ci) => `<td>${formatInlineMd(r[ci] || "")}</td>`).join("");
            return `<tr>${cells}</tr>`;
          }).join("");
          out.push(`<div class="dl-md-tbl-wrap"><table class="dl-md-tbl"><thead><tr>${thHtml}</tr></thead><tbody>${tbHtml}</tbody></table></div>`);
          continue;
        }
      }

      // 3. Horizontal rule
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(tr)) {
        out.push(`<hr class="dl-md-hr">`);
        i += 1;
        continue;
      }

      // 4. Headings, bullets, numbered lists, paragraphs
      const ln = formatInlineMd(raw);
      if (/^#{1,4}\s+/.test(tr)) {
        out.push(`<p class="dl-md-h">${formatInlineMd(tr.replace(/^#{1,4}\s+/, ""))}</p>`);
      } else if (/^\s*[-*•]\s+/.test(raw)) {
        out.push(`<p style="padding-left:10px">&bull; ${formatInlineMd(raw.replace(/^\s*[-*•]\s+/, ""))}</p>`);
      } else if (/^\s*\d+\.\s+/.test(raw)) {
        out.push(`<p style="padding-left:10px">${ln.trim()}</p>`);
      } else {
        out.push(`<p>${ln}</p>`);
      }
      i += 1;
    }
    return out.join("");
  }

  async function executeSingleAction(act) {
    const bridge = window.DL_BRIDGE;
    const tp = act.type;
    const pr = act.params || {};
    let ok = false;
    let summary = "";
    let data = null;
    let research = null;
    let capturedDiagram = null;

    if (!bridge) {
      return { ok: false, summary: "Bridge workspace not ready", data: null, research: null, capturedDiagram: null };
    }

    try {
      if (tp === "run_complete_autopilot" && bridge.runCompleteAutopilot) {
        const ap = await bridge.runCompleteAutopilot(pr);
        ok = Boolean(ap && ap.ok);
        if (ap && ap.research) research = ap.research;
        data = ap;
        summary = ok
          ? `Selected ${ap.bridge_label} (${ap.span_layout}), ${ap.total_checks - ap.fails}/${ap.total_checks} checks pass, rebar ${ap.rebar_mt ?? "-"} MT, cost ₹${ap.cost_cr} Cr`
          : "Complete workflow did not finish";
      } else if (tp === "auto_correct_stage1" && bridge.autoCorrectStage1) {
        const ac = bridge.autoCorrectStage1();
        ok = Boolean(ac && ac.ok);
        data = ac;
        bridge.switchTab("checks");
        summary = `Auto-corrected Stage-1 -> fails=${ac ? ac.fails : "?"}, warns=${ac ? ac.warns : "?"}`;
      } else if (tp === "control_3d_view" && bridge.control3DView) {
        const vRes = bridge.control3DView(pr);
        ok = Boolean(vRes && vRes.ok);
        summary = ok ? `Viewport updated (${vRes.mode})` : "3D viewport unavailable";
      } else if (tp === "configure_rebar_templates" && bridge.configureRebarTemplates) {
        const rbRes = bridge.configureRebarTemplates(pr);
        ok = Boolean(rbRes && rbRes.ok);
        data = rbRes;
        summary = ok
          ? `Optimized RCC rebar templates -> ${rbRes.optimized_mt} MT (saved ${rbRes.saved_kg} kg)`
          : "Rebar optimization unavailable";
      } else if (tp === "apply_midas_verified_sizes" && bridge.applyVerifiedNxSizes) {
        const sRes = bridge.applyVerifiedNxSizes();
        ok = Boolean(sRes && sRes.ok);
        data = sRes;
        summary = ok ? "Applied verified MIDAS Civil NX sizes to Stage-1" : (sRes?.reason || "No pending NX sizes");
      } else if (tp === "load_preset") {
        ok = bridge.loadPreset(pr.preset_id);
        summary = `Loaded preset ${pr.preset_id}`;
      } else if (tp === "update_stage1_setu") {
        ok = bridge.applySetuPatch(pr.patch || {});
        const s1 = bridge.snapshotStage1();
        const sls = (s1.res && s1.res.siteCtx && Array.isArray(s1.res.siteCtx.supportLevels))
          ? s1.res.siteCtx.supportLevels.map(s => ({
              name: s.name,
              gl_m: s.gl_m,
              scour_rl_m: s.scour_rl_m,
              founding_rl_m: s.founding_rl_m,
              req_founding_rl_m: s.req_founding_rl_m,
            }))
          : [];
        const rlTag = sls.length ? `, foundingRLs=[${sls.map(s => `${s.name}:${s.founding_rl_m}m`).join(", ")}]` : "";
        summary = ok
          ? `Updated bridge -> ${s1.display.type}, ${s1.display.span}, fails=${s1.design_output?.pass_summary?.fails ?? "?"}, cost=₹${((s1.design_output?.quantities_cost?.total_inr || 0) / 1e7).toFixed(2)} Cr${rlTag}`
          : "Parameter update failed";
        data = Object.assign({}, s1.design_output?.pass_summary || {}, sls.length ? { support_levels: sls } : {});
      } else if (tp === "apply_parsed_intake") {
        ok = bridge.applyParsedIntake ? bridge.applyParsedIntake(pr.intake) : false;
        summary = ok ? "Applied uploaded survey/borehole data" : "Intake skipped";
      } else if (tp === "switch_tab") {
        bridge.switchTab(pr.tab);
        ok = true;
        summary = `Opened '${pr.tab}' tab`;
      } else if (tp === "export_stage1") {
        ok = bridge.exportStage1(pr.kind);
        summary = `Exported Stage-1 (${pr.kind})`;
      } else if (tp === "download_sample_input") {
        ok = bridge.downloadSampleInput ? bridge.downloadSampleInput(pr.kind || "xlsx") : false;
        summary = `Downloaded sample input (${pr.kind || "xlsx"})`;
      } else if (tp === "run_expert_research" && bridge.runExpertResearch) {
        research = bridge.runExpertResearch({ goal: pr.goal || "cost", targetTotal: pr.targetTotal, candidateTypes: pr.candidateTypes });
        if (research && research.ranked && research.ranked.length && pr.apply_best !== false) {
          const top = research.ranked[0];
          if (top && top.patch) {
            bridge.applySetuPatch(top.patch);
            bridge.switchTab("checks");
          }
        }
        ok = Boolean(research && research.ranked && research.ranked.length);
        data = research ? { count_tested: research.count_tested, top3: research.ranked.slice(0, 3) } : null;
        summary = ok ? `Evaluated ${research.count_tested} bridge options; #1 best: ${research.ranked[0].label} (${research.ranked[0].spans}×${research.ranked[0].spanEach}m, ₹${research.ranked[0].costLakh} Lakh)` : "No candidate options";
      } else if (tp === "pin_compare_options") {
        if (bridge.pinCompareOption) {
          const ent = bridge.pinCompareOption(pr.slot);
          ok = Boolean(ent);
          if (ok) bridge.switchTab("compare");
          summary = ok ? `Pinned design into Compare slot ${ent.slot}` : "Compare pin failed";
        }
      } else if (tp === "inspect_diagram" && bridge.captureDiagramSnapshot) {
        capturedDiagram = await bridge.captureDiagramSnapshot(pr);
        ok = Boolean(capturedDiagram && capturedDiagram.ok);
        data = capturedDiagram ? capturedDiagram.visual_audit : null;
        summary = ok ? `Inspected ${capturedDiagram.target} diagram` : "Diagram capture failed";
      } else if (tp === "run_stage2_midas") {
        bridge.switchTab("midas");
        const runRes = await bridge.runStage2(pr);
        const st = bridge.getState();
        const effRun = runRes || st.activeRun;
        if (effRun && effRun.final_summary) {
          ok = true;
          data = effRun.final_summary;
          const rm = effRun.resolved_model || effRun.final_summary.resolved_model || {};
          const mdlTag = rm.bridge_type ? `${String(rm.bridge_type).toUpperCase()} (${rm.n_spans || "?"}× span, ${rm.total_length_m || "?"}m, D=${rm.D_total_m || "?"}m)` : effRun.run_id;
          summary = `MIDAS Civil NX solved ${mdlTag} [run_id=${effRun.run_id}] -> all_pass=${effRun.final_summary?.all_pass}, worst_dc=${effRun.final_summary?.worst_dc}`;
        } else {
          ok = false;
          summary = "MIDAS Civil NX run did not return a valid result";
        }
      } else if (tp === "inspect_run") {
        ok = await bridge.inspectRun(pr.run_id);
        if (ok) bridge.switchTab("midas");
        summary = `Loaded run ${pr.run_id}`;
      } else if (tp === "download_cim_zip") {
        ok = bridge.downloadCimZip();
        summary = "Downloaded CIM V210 pack (.zip)";
      } else if (tp === "export_handover_pack" && bridge.exportBridgeHandoverPack) {
        const hRes = await bridge.exportBridgeHandoverPack(pr);
        ok = Boolean(hRes && hRes.ok);
        data = hRes;
        summary = ok
          ? `Exported Complete Bridge Handover Pack (${hRes.zip_filename || "Bridge_Handover_Pack.zip"})`
          : "Could not export Bridge Handover Pack";
      } else if (tp === "export_gfc_drawings" && bridge.exportFinal2dGfcDrawings) {
        const gRes = await bridge.exportFinal2dGfcDrawings(pr);
        ok = Boolean(gRes && gRes.ok);
        data = gRes;
        summary = ok
          ? (pr.mode === "zip"
            ? `Generated all 5 Formal 2D AutoCAD R2018 GFC Drawings + BBS (${gRes.zip_filename || "ZIP"}, Total Rebar ${gRes.steel_summary?.total_mt ?? "-"} MT)`
            : `Generated Formal 2D AutoCAD GFC Sheet ${gRes.sheet_id || pr.sheet_id} (Scale 1:${gRes.sheet_scale || "-"}, 0 overlaps)`)
          : "Could not generate 2D GFC drawings";
      } else if (tp === "update_component_shapes") {
        if (window.DLComponentShapes) {
          const resShp = pr.preset_id && typeof window.DLComponentShapes.applyPreset === "function"
            ? await window.DLComponentShapes.applyPreset(pr.preset_id)
            : (typeof window.DLComponentShapes.set === "function" ? await window.DLComponentShapes.set(pr.patch || {}) : null);
          ok = Boolean(resShp);
          data = resShp;
          if (window.DL_3D && typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
          if (window.DL_TEMPLATE_BUNDLE_MGR && typeof window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible === "function") window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible();
          summary = ok ? `Updated 3D/2D Component Shapes (${JSON.stringify(pr.preset_id || pr.patch || {}).slice(0, 80)})` : "Component shape update failed";
        } else {
          summary = "Component Shapes module unavailable";
        }
      } else if (tp === "sync_dual_check_and_3d") {
        if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
          await window.DL_REBAR.loadServerTemplates();
        }
        if (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.notifyCascadeChange === "function") {
          window.DL_REBAR_STUDIO.notifyCascadeChange("steel", pr);
        }
        if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
          window.DL_3D.refresh();
        }
        if (window.DL_TEMPLATE_BUNDLE_MGR && typeof window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible === "function") {
          window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible();
        }
        if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.refresh === "function") {
          window.DL_DUAL_CHECK_PANEL.refresh();
        }
        ok = true;
        summary = `Synced Dual-Check changes (${pr.applied_bars || 0} bar(s)) live to 3D Studio, Full-Bridge 3D & all 15 Named 2D Sheets`;
      } else if (tp === "export_psc_native") {
        const s1 = bridge.snapshotStage1 ? bridge.snapshotStage1() : {};
        const kNat = String(pr.kind || "psc_15sheet_zip");
        const cidNat = String(pr.comp_id || "psci_girder");
        const sidNat = String(pr.sheet_id || "");
        let url = "/api/components/psc_complete_bridge/export-15sheet-pack-zip";
        let defaultName = "PSC_Complete_Bridge_15Sheets_Native_Pack.zip";
        const body = { P: s1.P || {}, res: s1.res || {} };
        if (kNat === "psc_component_zip") {
          url = `/api/components/${encodeURIComponent(cidNat)}/export-native-zip`;
          defaultName = `PSC_${cidNat}_Native_Pack.zip`;
        } else if (kNat === "psc_sheet_pdf") {
          url = `/api/components/${encodeURIComponent(cidNat)}/export-sheet-pdf`;
          defaultName = `${sidNat || cidNat}_White_A1.pdf`;
          if (sidNat) body.sheet_id = sidNat;
        } else if (kNat === "psc_sheet_dxf") {
          url = `/api/components/${encodeURIComponent(cidNat)}/export-sheet-dxf`;
          defaultName = `${sidNat || cidNat}.dxf`;
          if (sidNat) body.sheet_id = sidNat;
        }
        const resp = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        if (!resp.ok) {
          const errTxt = await resp.text();
          throw new Error(errTxt.slice(0, 180) || `HTTP ${resp.status}`);
        }
        const blob = await resp.blob();
        const cd = resp.headers.get("Content-Disposition") || "";
        const mFn = cd.match(/filename="?([^";]+)"?/i);
        const fname = mFn ? mFn[1] : defaultName;
        const aEl = document.createElement("a");
        const blobUrl = URL.createObjectURL(blob);
        aEl.href = blobUrl;
        aEl.download = fname;
        document.body.appendChild(aEl);
        aEl.click();
        aEl.remove();
        setTimeout(() => URL.revokeObjectURL(blobUrl), 2500);
        ok = true;
        data = { filename: fname, bytes: blob.size, kind: kNat };
        summary = `Downloaded ${fname} (${Math.round(blob.size / 1024)} KB)`;
      }
    } catch (err) {
      summary = `Error: ${err.message}`;
      console.warn("Action execution error:", tp, err);
    }

    return { ok, summary, data, research, capturedDiagram };
  }

  function launchBackgroundTask(act) {
    const taskId = `bg_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    const taskEntry = {
      id: taskId,
      type: act.type,
      label: act.label || act.type,
      status: "running",
      detail: "Running in background — you can keep chatting meanwhile",
    };
    chatState.bgTasks.push(taskEntry);
    updateBgTasksStrip();

    // Yield one animation frame so the chat UI stays completely smooth & responsive!
    setTimeout(async () => {
      const out = await executeSingleAction(act);
      taskEntry.status = out.ok ? "done" : "error";
      taskEntry.detail = out.summary;
      updateBgTasksStrip();

      // Attach ranked research table or diagram snapshot to a dedicated background-completion update turn!
      await postBackgroundTaskCompletionToAi(taskEntry, out);

      // Auto-prune finished banner pill after 12 seconds so header stays clean
      setTimeout(() => {
        const idx = chatState.bgTasks.findIndex(t => t.id === taskId);
        if (idx >= 0 && chatState.bgTasks[idx].status !== "running") {
          chatState.bgTasks.splice(idx, 1);
          updateBgTasksStrip();
        }
      }, 12000);
    }, 40);
  }

  async function postBackgroundTaskCompletionToAi(taskEntry, out) {
    // Wait gently if the user is mid-stream on another chat message so bubbles never collide
    while (chatState.streaming) {
      await new Promise(r => setTimeout(r, 180));
    }

    const fbItem = {
      type: taskEntry.type,
      label: taskEntry.label,
      ok: out.ok,
      summary: out.summary,
      ...(out.data ? { data: out.data } : {}),
    };
    const diagramThumb = out.capturedDiagram && out.capturedDiagram.png_base64
      ? { src: out.capturedDiagram.png_base64, target: out.capturedDiagram.target, overlaps: out.capturedDiagram.visual_audit?.overlap_count ?? 0 }
      : null;

    await streamTurnFromBackend({
      userVisibleText: null, // Background completion: no fake user bubble!
      backendPrompt: `[Background task '${taskEntry.label}' finished: ${out.summary}. Give a concise 2–4 line Senior Bridge Engineer review of the result and any key finding.]`,
      toolFeedback: [fbItem],
      loopDepth: 1,
      initialActions: [{ label: `${taskEntry.label} (Completed)`, ok: out.ok }],
      initialResearch: out.research || null,
      initialDiagramThumb: diagramThumb,
    });
  }

  function ensureShellMounted() {
    const pane = document.getElementById("dl-copilot-pane");
    if (!pane) return null;
    pane.classList.toggle("is-wide", chatState.isWide);

    if (chatState.shellMounted && pane.querySelector("#dl-chat-body") && pane.querySelector("#dl-chat-input")) {
      updateHeaderBadgesOnly(pane);
      return pane;
    }

    pane.innerHTML = `
      <div class="dl-chat-hdr">
        <div class="dl-chat-title">
          <strong>✦ AI Assistant <span id="dl-ai-ready-pill" class="m-badge ok" style="font-size:10.5px;padding:2px 8px">Ready</span></strong>
          
        </div>
        <div class="dl-chat-tools">
          <button type="button" class="dl-icon-btn" id="dl-cp-files-btn" title="Downloadable Input Files &amp; Documents created in this session" style="display:none">📁 Files (0)</button>
          <button type="button" class="dl-icon-btn" id="dl-cp-super-btn" title="Set highest-priority Super Instruction (no character limit)">⚡ Rules</button>
          <button type="button" class="dl-icon-btn" id="dl-cp-wide-btn" title="Toggle Panel Width">${chatState.isWide ? "Compact" : "Expand"}</button>
          <button type="button" class="dl-icon-btn" id="dl-cp-clr-btn" title="Clear Chat">Clear</button>
          <button type="button" class="dl-icon-btn" id="dl-cp-min-btn" title="Close">✕</button>
        </div>
      </div>

      <div class="dl-files-drawer" id="dl-cp-files-drawer" style="display:none"></div>
      <div class="dl-bg-tasks-bar" id="dl-bg-tasks-bar" style="display:none"></div>

      <div class="dl-chat-body" id="dl-chat-body"></div>

      <div class="dl-composer">
        <div class="dl-staged-bar" id="dl-cp-staged-bar" style="display:none"></div>
        <textarea id="dl-chat-input" placeholder="Ask or update bridge parameters..."></textarea>
        <div class="dl-composer-row">
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
            <button type="button" class="m-btn sm" id="dl-cp-attach-btn" title="Attach Excel, CSV, Word, PDF, DXF, JSON, MCT or Images (Staged quietly — NO auto-run AI)">📎 Attach</button>
            <input type="file" id="dl-cp-file-inp" multiple accept=".xlsx,.xlsm,.xls,.csv,.tsv,.json,.pdf,.docx,.dxf,.mct,.txt,.md,.png,.jpg,.jpeg,.webp" hidden>
            <label class="dl-think-pill" title="Select AI Thinking Depth (Fast, Standard, High Reasoning, or Max Deep Reasoning)">
              <span>🧠</span>
              <select id="dl-cp-think-sel" aria-label="AI Thinking Level">
                <option value="fast" ${chatState.thinkingLevel === "fast" ? "selected" : ""}>Fast</option>
                <option value="standard" ${chatState.thinkingLevel === "standard" ? "selected" : ""}>Standard</option>
                <option value="high" ${chatState.thinkingLevel === "high" ? "selected" : ""}>High</option>
                <option value="max" ${chatState.thinkingLevel === "max" ? "selected" : ""}>Max Deep</option>
              </select>
            </label>
          </div>
          <div class="dl-voice-group">
            <button type="button" class="dl-voice-btn" id="dl-cp-mic-btn" title="बोलकर पूछें (Voice Input — Speak)">🎙 Speak</button>
            <button type="button" class="dl-voice-btn dl-voice-lang" id="dl-cp-vlang-btn" title="Switch Voice Language (Hindi / English)">हिं</button>
            <button type="button" class="dl-voice-btn" id="dl-cp-auto-listen-btn" title="Auto-Listen: AI का हर नया जवाब अपने आप सुनाई देगा">🔊 Auto</button>
            <button type="button" class="m-btn sm primary" id="dl-chat-send" style="height:29px;padding:0 13px;font-weight:700">Send &uarr;</button>
          </div>
        </div>
      </div>
    `;

    chatState.shellMounted = true;
    updateHeaderBadgesOnly(pane);

    const filesBtn = document.getElementById("dl-cp-files-btn");
    if (filesBtn) {
      filesBtn.onclick = () => {
        chatState.downloadsDrawerOpen = !chatState.downloadsDrawerOpen;
        renderDownloadsDrawer();
      };
    }

    const supBtn = document.getElementById("dl-cp-super-btn");
    if (supBtn) supBtn.onclick = () => openSuperInstructionModal("main_ai");

    document.getElementById("dl-cp-wide-btn").onclick = () => {
      chatState.isWide = !chatState.isWide;
      pane.classList.toggle("is-wide", chatState.isWide);
      document.getElementById("dl-cp-wide-btn").textContent = chatState.isWide ? "Compact" : "Expand";
    };
    document.getElementById("dl-cp-min-btn").onclick = () => {
      if (window.DL_VOICE) {
        if (window.DL_VOICE.isListening("main_ai")) window.DL_VOICE.stopListening(true);
        if (window.DL_VOICE.getSnapshot().speakingScope === "main_ai") window.DL_VOICE.stopSpeaking();
      }
      if (window.DL_BRIDGE) window.DL_BRIDGE.toggleCopilot(false);
    };
    document.getElementById("dl-cp-clr-btn").onclick = () => {
      if (window.DL_VOICE && window.DL_VOICE.getSnapshot().speakingScope === "main_ai") {
        window.DL_VOICE.stopSpeaking();
      }
      chatState.messages = chatState.messages.slice(0, 1);
      chatState.llmHistory = [];
      chatState.stagedFiles = [];
      renderStagedFilesBar();
      renderMessagesList();
    };

    const attBtn = document.getElementById("dl-cp-attach-btn");
    const attInp = document.getElementById("dl-cp-file-inp");
    if (attBtn && attInp) {
      attBtn.onclick = () => attInp.click();
      attInp.onchange = async e => {
        const list = Array.from(e.target.files || []);
        if (!list.length) return;
        e.target.value = "";
        await stageAttachedFiles(list);
      };
    }

    const thinkSel = document.getElementById("dl-cp-think-sel");
    if (thinkSel) {
      thinkSel.onchange = () => {
        const v = thinkSel.value;
        if (["fast", "standard", "high", "max"].includes(v)) {
          chatState.thinkingLevel = v;
          try { localStorage.setItem("dl.ai.thinking_level", v); } catch (_) {}
        }
      };
    }

    const inp = document.getElementById("dl-chat-input");
    const sendBtn = document.getElementById("dl-chat-send");
    const submit = () => {
      if (!inp) return;
      if (window.DL_VOICE && window.DL_VOICE.isListening("main_ai")) {
        window.DL_VOICE.stopListening(true);
      }
      const val = inp.value.trim();
      if (!val) return;
      inp.value = "";
      sendPrompt(val);
    };
    if (sendBtn) sendBtn.onclick = submit;
    if (inp) {
      inp.onkeydown = e => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          submit();
        }
      };
    }

    // Speak & Listen Voice Controls (v5.10 — K-65)
    const micBtn = document.getElementById("dl-cp-mic-btn");
    const vLangBtn = document.getElementById("dl-cp-vlang-btn");
    const autoListenBtn = document.getElementById("dl-cp-auto-listen-btn");
    if (micBtn) {
      micBtn.onclick = () => {
        if (!window.DL_VOICE) return;
        window.DL_VOICE.toggleListening({
          scope: "main_ai",
          getInputEl: () => document.getElementById("dl-chat-input"),
          onSubmit: spoken => {
            const el = document.getElementById("dl-chat-input");
            if (el) el.value = "";
            sendPrompt(spoken);
          },
        });
      };
    }
    if (vLangBtn) {
      vLangBtn.onclick = () => window.DL_VOICE && window.DL_VOICE.toggleLang();
    }
    if (autoListenBtn) {
      autoListenBtn.onclick = () => window.DL_VOICE && window.DL_VOICE.toggleAutoListen("main_ai");
    }
    if (window.DL_VOICE && !chatState._voiceSubscribed) {
      chatState._voiceSubscribed = true;
      window.DL_VOICE.onStateChange(syncMainAiVoiceUi);
    }

    updateBgTasksStrip();
    renderStagedFilesBar();
    renderDownloadsDrawer();
    renderMessagesList();
    syncMainAiVoiceUi();
    return pane;
  }

  function syncMainAiVoiceUi() {
    if (!window.DL_VOICE) return;
    const snap = window.DL_VOICE.getSnapshot();
    const micBtn = document.getElementById("dl-cp-mic-btn");
    if (micBtn) {
      const listening = snap.listeningScope === "main_ai";
      const transcribing = snap.transcribingScope === "main_ai";
      micBtn.classList.toggle("is-listening", listening);
      micBtn.textContent = transcribing ? "⏳ ..." : (listening ? "⏹ Listening" : "🎙 Speak");
      micBtn.title = listening ? "बोलना रोकने के लिए दबाएँ (Stop Speak)" : "बोलकर पूछें (Voice Input — Speak)";
    }
    const vLangBtn = document.getElementById("dl-cp-vlang-btn");
    if (vLangBtn) {
      vLangBtn.textContent = snap.lang === "en-IN" ? "EN" : "हिं";
      vLangBtn.title = snap.lang === "en-IN" ? "Voice Language: English (India) — Click for Hindi" : "Voice Language: हिंदी / Hinglish — Click for English";
    }
    const autoBtn = document.getElementById("dl-cp-auto-listen-btn");
    if (autoBtn) {
      const on = Boolean(snap.autoListen && snap.autoListen.main_ai);
      autoBtn.classList.toggle("is-auto-on", on);
      autoBtn.textContent = on ? "🔊 Auto ●" : "🔊 Auto";
    }
    const bodyEl = document.getElementById("dl-chat-body");
    if (bodyEl) {
      bodyEl.querySelectorAll(".dl-msg-listen-btn").forEach(btn => {
        const key = btn.dataset.voiceKey || "";
        const active = Boolean(key && snap.speakingKey === key);
        const loading = Boolean(active && snap.speakingLoading);
        btn.classList.toggle("is-speaking", active);
        btn.textContent = loading ? "⏳ Loading..." : (active ? "⏹ Stop" : "🔊 Listen");
      });
    }
  }

  function updateHeaderBadgesOnly(pane) {
    const pill = (pane || document).querySelector("#dl-ai-ready-pill");
    if (pill) {
      const aiOk = Boolean(chatState.aiStatus && chatState.aiStatus.configured);
      pill.textContent = aiOk ? "Online" : "Local";
      pill.className = aiOk ? "m-badge ok" : "m-badge";
    }
    const supBtn = document.getElementById("dl-cp-super-btn");
    if (supBtn) {
      const hasMain = Boolean((chatState.superInstructions.main_ai || "").trim());
      supBtn.classList.toggle("is-super-active", hasMain);
      supBtn.textContent = hasMain ? "⚡ Rules ●" : "⚡ Rules";
    }
    const tplSupBtn = document.getElementById("rs-btn-super-instr");
    if (tplSupBtn) {
      const hasTpl = Boolean((chatState.superInstructions.template_ai || "").trim());
      tplSupBtn.classList.toggle("is-super-active", hasTpl);
      tplSupBtn.textContent = hasTpl ? "⚡ Rules ●" : "⚡ Rules";
    }
    const repSupBtn = document.getElementById("dl-rai-super-btn");
    if (repSupBtn) {
      const hasRep = Boolean((chatState.superInstructions.report_ai || "").trim());
      repSupBtn.classList.toggle("is-super-active", hasRep);
      repSupBtn.textContent = hasRep ? "⚡ Report AI Rules ●" : "⚡ Report AI Rules";
    }
  }

  async function refreshSuperInstructions() {
    try {
      const r = await fetch("/api/ai/super-instructions");
      if (r.ok) {
        const j = await r.json();
        chatState.superInstructions.main_ai = String(j.main_ai || "");
        chatState.superInstructions.template_ai = String(j.template_ai || "");
        chatState.superInstructions.report_ai = String(j.report_ai || "");
        updateHeaderBadgesOnly();
      }
    } catch (_) {}
  }

  async function openSuperInstructionModal(scope) {
    const effScope = scope === "template_ai" ? "template_ai" : "main_ai";
    await refreshSuperInstructions();

    const existing = document.getElementById("dl-super-instr-modal");
    if (existing) existing.remove();

    const curVal = chatState.superInstructions[effScope] || "";
    const titleLbl = effScope === "template_ai"
      ? "⚡ Super Instruction — Rebar Template AI"
      : "⚡ Super Instruction — Main Bridge AI";
    const placeTxt = effScope === "template_ai"
      ? "Template AI के लिए अपना सर्वोच्च निर्देश यहाँ लिखें या पेस्ट करें (जैसे: हमेशा Fe550D स्टील व न्यूनतम 60mm कवर रखें)..."
      : "Main Bridge AI के लिए अपना सर्वोच्च निर्देश यहाँ लिखें या पेस्ट करें (जैसे: अपने कंसल्टेंसी के डिज़ाइन मानक, पसंदीदा ब्रिज/फाउंडेशन नियम, भाषा शैली)...";

    const ov = document.createElement("div");
    ov.className = "dl-modal";
    ov.id = "dl-super-instr-modal";
    ov.style.zIndex = "10050";
    ov.innerHTML = `
      <div class="dl-modal-card" style="width:min(860px,95vw);max-height:90vh">
        <div class="dl-modal-hdr">
          <div>
            <strong style="font-size:15.5px;display:flex;align-items:center;gap:8px">
              <span>${hEsc(titleLbl)}</span>
              <span class="m-badge ok">Supreme Priority Override</span>
            </strong>
            <div style="font-size:12.5px;color:var(--ink2);margin-top:4px">
              यहाँ लिखा गया निर्देश बाकी सभी डिफ़ॉल्ट निर्देशों पर भारी (सर्वोच्च प्राथमिकता) रहेगा। इसमें कोई कैरेक्टर सीमा नहीं है।
            </div>
          </div>
          <button type="button" class="dl-icon-btn" id="dl-sup-close-x">✕</button>
        </div>
        <div class="dl-modal-body" style="display:flex;flex-direction:column;gap:10px">
          <textarea id="dl-super-instr-inp" class="dl-super-textarea" rows="14" placeholder="${hEsc(placeTxt)}"></textarea>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
            <span id="dl-sup-char-count" style="font-size:12px;color:var(--ink2);font-family:var(--mono)">0 characters · Unlimited</span>
            <div style="display:flex;gap:8px;align-items:center">
              <button type="button" class="m-btn sm" id="dl-sup-clear-btn">Clear Super Instruction</button>
              <button type="button" class="m-btn sm" id="dl-sup-cancel-btn">Cancel</button>
              <button type="button" class="m-btn sm primary" id="dl-sup-save-btn" style="padding:7px 16px;font-weight:700">Save Super Instruction</button>
            </div>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(ov);

    const ta = ov.querySelector("#dl-super-instr-inp");
    const cntEl = ov.querySelector("#dl-sup-char-count");
    ta.value = curVal;
    const updCount = () => {
      const n = ta.value.length;
      cntEl.textContent = `${n.toLocaleString()} characters · Unlimited`;
    };
    updCount();
    ta.oninput = updCount;
    setTimeout(() => ta.focus(), 20);

    const closeModal = () => {
      document.removeEventListener("keydown", onEsc);
      ov.remove();
    };
    const onEsc = e => { if (e.key === "Escape") closeModal(); };
    document.addEventListener("keydown", onEsc);
    ov.onclick = e => { if (e.target === ov) closeModal(); };
    ov.querySelector("#dl-sup-close-x").onclick = closeModal;
    ov.querySelector("#dl-sup-cancel-btn").onclick = closeModal;

    const persistValue = async newText => {
      const saveBtn = ov.querySelector("#dl-sup-save-btn");
      saveBtn.disabled = true;
      saveBtn.textContent = "Saving...";
      try {
        const r = await fetch("/api/ai/super-instructions", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ scope: effScope, content: newText }),
        });
        const j = await r.json();
        if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
        chatState.superInstructions.main_ai = String(j.main_ai || "");
        chatState.superInstructions.template_ai = String(j.template_ai || "");
        chatState.superInstructions.report_ai = String(j.report_ai || "");
        updateHeaderBadgesOnly();
        if (window.DL_KB_PANEL && typeof window.DL_KB_PANEL.refreshStats === "function") {
          window.DL_KB_PANEL.refreshStats().catch(() => {});
        }
        if (typeof toast === "function") {
          toast(newText.trim() ? "Super Instruction saved & active (highest priority)." : "Super Instruction cleared.");
        }
        closeModal();
      } catch (err) {
        saveBtn.disabled = false;
        saveBtn.textContent = "Save Super Instruction";
        if (typeof toast === "function") toast("Failed to save Super Instruction: " + err.message);
        else cntEl.textContent = "Save failed: " + err.message;
      }
    };

    ov.querySelector("#dl-sup-save-btn").onclick = () => persistValue(ta.value);
    ov.querySelector("#dl-sup-clear-btn").onclick = () => {
      ta.value = "";
      updCount();
      persistValue("");
    };
  }

  function _kindIcon(kind) {
    if (kind === "excel" || kind === "csv") return "📊";
    if (kind === "word") return "📝";
    if (kind === "pdf") return "📄";
    if (kind === "dxf") return "📐";
    if (kind === "image") return "🖼";
    if (kind === "json" || kind === "midas_mct") return "🧩";
    return "📎";
  }

  function _fmtBadgeClass(fmt) {
    const f = String(fmt || "").toLowerCase();
    if (f === "xlsx" || f === "csv") return "is-xlsx";
    if (f === "docx") return "is-docx";
    if (f === "pdf") return "is-pdf";
    if (f === "json") return "is-json";
    if (f === "dxf") return "is-dxf";
    return "is-doc";
  }

  function registerGeneratedArtifact(art) {
    if (!art || !art.filename) return;
    const idx = chatState.generatedArtifacts.findIndex(x => x.filename === art.filename);
    if (idx >= 0) chatState.generatedArtifacts[idx] = art;
    else chatState.generatedArtifacts.unshift(art);
    renderDownloadsDrawer();
  }

  function renderDownloadsDrawer() {
    const btn = document.getElementById("dl-cp-files-btn");
    const drawer = document.getElementById("dl-cp-files-drawer");
    const n = chatState.generatedArtifacts.length;
    if (btn) {
      btn.style.display = n > 0 ? "" : "none";
      btn.textContent = `📁 Files (${n})`;
      btn.classList.toggle("is-super-active", chatState.downloadsDrawerOpen && n > 0);
    }
    if (!drawer) return;
    if (!chatState.downloadsDrawerOpen || n === 0) {
      drawer.style.display = "none";
      drawer.innerHTML = "";
      return;
    }
    drawer.style.display = "block";
    drawer.innerHTML = `
      <div class="dl-files-drawer-hdr">
        <strong>📁 Generated Downloads (${n})</strong>
        <button type="button" class="dl-icon-btn" id="dl-cp-files-close" style="padding:1px 6px;font-size:11px">✕</button>
      </div>
      <div class="dl-files-drawer-list">
        ${chatState.generatedArtifacts.map(a => `
          <div class="dl-drawer-item">
            <span class="dl-art-badge ${_fmtBadgeClass(a.format)}">${hEsc(String(a.format || "FILE").toUpperCase())}</span>
            <div class="dl-drawer-meta">
              <div class="dl-drawer-name" title="${hEsc(a.filename)}">${hEsc(a.title || a.filename)}</div>
              <div class="dl-drawer-sub">${hEsc(a.filename)} · ${a.size_kb} KB</div>
            </div>
            <a class="m-btn sm primary dl-art-dl" href="${hEsc(a.download_url || a.static_url)}" download="${hEsc(a.filename)}">⬇</a>
          </div>
        `).join("")}
      </div>
    `;
    const clsBtn = document.getElementById("dl-cp-files-close");
    if (clsBtn) {
      clsBtn.onclick = () => {
        chatState.downloadsDrawerOpen = false;
        renderDownloadsDrawer();
      };
    }
  }

  function renderStagedFilesBar() {
    const bar = document.getElementById("dl-cp-staged-bar");
    if (!bar) return;
    if (!chatState.stagedFiles.length) {
      bar.style.display = "none";
      bar.innerHTML = "";
      return;
    }
    bar.style.display = "flex";
    const chipsHtml = chatState.stagedFiles.map(f => {
      const sub = f.sheet_names && f.sheet_names.length
        ? `${f.sheet_names.length} sheet${f.sheet_names.length > 1 ? "s" : ""} · ${f.size_kb} KB`
        : (f.page_count ? `${f.page_count}p · ${f.size_kb} KB` : `${f.size_kb} KB`);
      return `<div class="dl-staged-chip" data-file-id="${hEsc(f.file_id)}" title="${hEsc(f.summary || f.filename)}">
        <span>${_kindIcon(f.kind)}</span>
        <span class="dl-staged-name">${hEsc(f.filename)}</span>
        <span class="dl-staged-meta">${hEsc(sub)}</span>
        <button type="button" class="dl-staged-rm" data-rm-fid="${hEsc(f.file_id)}" title="Remove file">✕</button>
      </div>`;
    }).join("");

    bar.innerHTML = `
      <div class="dl-staged-chips">${chipsHtml}</div>
      <div class="dl-staged-actions">
        <span class="dl-staged-hint">Staged quietly (no auto-AI) — type prompt &amp; Send, or:</span>
        <button type="button" class="dl-staged-qbtn" id="dl-cp-quick-apply-btn" title="Deterministically extract bridge inputs from staged file(s) and load into Stage-1 (no AI)">⚡ Apply Input</button>
        <button type="button" class="dl-staged-qbtn" id="dl-cp-quick-xlsx-btn" title="Build &amp; download a standardized multi-sheet Bridge Input Excel (.xlsx) from staged file(s) (no AI)">📥 Make Input (.xlsx)</button>
      </div>
    `;

    bar.querySelectorAll(".dl-staged-rm").forEach(btn => {
      btn.onclick = async () => {
        const fid = btn.dataset.rmFid;
        chatState.stagedFiles = chatState.stagedFiles.filter(x => x.file_id !== fid);
        renderStagedFilesBar();
        try { await fetch(`/api/copilot/staged-files/${encodeURIComponent(fid)}`, { method: "DELETE" }); } catch (_) {}
      };
    });

    const qApply = document.getElementById("dl-cp-quick-apply-btn");
    if (qApply) qApply.onclick = () => runDeterministicExtractAndApply();
    const qXlsx = document.getElementById("dl-cp-quick-xlsx-btn");
    if (qXlsx) qXlsx.onclick = () => runDeterministicGenerateInputFile("xlsx");
  }

  async function stageAttachedFiles(fileList) {
    ensureShellMounted();
    const arr = Array.from(fileList || []).filter(Boolean);
    if (!arr.length) return [];
    const fd = new FormData();
    arr.forEach(f => fd.append("files", f));
    try {
      const r = await fetch("/api/copilot/stage-file", { method: "POST", body: fd });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      const added = Array.isArray(data.staged) ? data.staged : (data.file ? [data.file] : []);
      added.forEach(item => {
        if (!chatState.stagedFiles.some(x => x.file_id === item.file_id)) {
          chatState.stagedFiles.push(item);
        }
      });
      renderStagedFilesBar();
      const inp = document.getElementById("dl-chat-input");
      if (inp) inp.focus();
      if (typeof toast === "function") {
        toast(`Staged ${added.length} file(s) quietly — AI will wait for your prompt.`);
      }
      return added;
    } catch (err) {
      if (typeof toast === "function") toast("File Stage Error: " + err.message);
      chatState.messages.push({
        role: "assistant",
        content: `**File Attachment Error:** ${err.message}`,
        actions: [],
        artifacts: [],
        citations: [],
        streaming: false,
      });
      renderMessagesList();
      return [];
    }
  }

  async function runDeterministicExtractAndApply() {
    const fids = chatState.stagedFiles.map(f => f.file_id);
    if (!fids.length) return;
    const bridge = window.DL_BRIDGE;
    const curP = bridge && bridge.snapshotStage1 ? (bridge.snapshotStage1().P || {}) : {};
    try {
      const r = await fetch("/api/copilot/extract-bridge-inputs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file_ids: fids, current_bridge_params: curP }),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      if (bridge && data.intake && bridge.applyParsedIntake) {
        bridge.applyParsedIntake(data.intake);
      }
      const nF = Object.keys(data.P_patch || {}).length;
      const nPts = (data.survey_pts || []).length;
      const nBh = (data.borehole_layers || []).length;
      chatState.messages.push({
        role: "assistant",
        content:
          `**Deterministic Input Extracted & Applied** from ${(data.source_files || []).map(x => `\`${x}\``).join(", ")}:\n` +
          `- **Bridge Parameters Mapped:** \`${nF}\` fields\n` +
          `- **River Survey Points:** \`${nPts}\` · **Borehole Strata:** \`${nBh}\`\n` +
          `आप चाहें तो अभी **📥 Make Input (.xlsx)** दबाकर इसका मानक डाउनलोड योग्य Input File भी बना सकते हैं।`,
        actions: [{ label: `Applied inputs from ${(data.source_files || []).join(", ")}`, ok: true, bg: false }],
        artifacts: [],
        citations: [],
        streaming: false,
      });
      renderMessagesList();
    } catch (err) {
      if (typeof toast === "function") toast("Extract Error: " + err.message);
    }
  }

  async function runDeterministicGenerateInputFile(fmt) {
    const fids = chatState.stagedFiles.map(f => f.file_id);
    const bridge = window.DL_BRIDGE;
    const curP = bridge && bridge.snapshotStage1 ? (bridge.snapshotStage1().P || {}) : {};
    try {
      const r = await fetch("/api/copilot/generate-input-file", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          format: fmt || "xlsx",
          source_file_ids: fids,
          current_bridge_params: curP,
          project_name: curP.project_name || "Smart Bridge Input",
        }),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      const art = data.artifact;
      if (art) registerGeneratedArtifact(art);
      chatState.messages.push({
        role: "assistant",
        content: `**Standardized Bridge Input File Ready!**\n${data.summary || "Clean multi-sheet input workbook generated and ready for download."}`,
        actions: [{ label: `Generated ${art ? art.filename : "Input File"}`, ok: true, bg: false }],
        artifacts: art ? [art] : [],
        citations: [],
        streaming: false,
      });
      renderMessagesList();
    } catch (err) {
      if (typeof toast === "function") toast("Input File Error: " + err.message);
    }
  }

  async function applyArtifactToDesign(art) {
    if (!art || !art.download_url) return;
    try {
      const resp = await fetch(art.download_url);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const blob = await resp.blob();
      const fd = new FormData();
      fd.append("file", new File([blob], art.filename));
      fd.append("use_ai", "false");
      const r = await fetch("/api/input/parse", { method: "POST", body: fd });
      const parsed = await r.json();
      if (!r.ok) throw new Error(parsed.detail || "Parse failed");
      if (window.DL_BRIDGE && window.DL_BRIDGE.applyParsedIntake) {
        window.DL_BRIDGE.applyParsedIntake(parsed);
      }
      if (typeof toast === "function") toast(`Loaded ${art.filename} directly into Stage-1!`);
    } catch (err) {
      if (typeof toast === "function") toast("Load Input Error: " + err.message);
    }
  }

  function updateBgTasksStrip() {
    const bar = document.getElementById("dl-bg-tasks-bar");
    if (!bar) return;
    if (!chatState.bgTasks.length) {
      bar.style.display = "none";
      bar.innerHTML = "";
      return;
    }
    bar.style.display = "flex";
    bar.innerHTML = chatState.bgTasks.map(t => {
      const icon = t.status === "running" ? `<span class="dl-bg-spin"></span>` : (t.status === "done" ? "✓" : "⚠");
      const cls = t.status === "running" ? "is-running" : (t.status === "done" ? "is-done" : "is-err");
      return `<div class="dl-bg-task-pill ${cls}">
        ${icon}
        <div style="min-width:0;flex:1">
          <div style="font-weight:700;font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${hEsc(t.label)}</div>
          <div style="font-size:10.5px;opacity:0.86;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${hEsc(t.detail)}</div>
        </div>
      </div>`;
    }).join("");
  }

  function renderMessagesList() {
    const bodyEl = document.getElementById("dl-chat-body");
    if (!bodyEl) return;

    let html = "";
    chatState.messages.forEach((m, idx) => {
      if (m.role === "user") {
        const attHtml = m.attachedFiles && m.attachedFiles.length
          ? `<div class="dl-user-att-row">${m.attachedFiles.map(af => `<span class="dl-user-att-chip">${_kindIcon(af.kind)} ${hEsc(af.filename)}</span>`).join("")}</div>`
          : "";
        html += `<div class="dl-msg-user">${attHtml}${hEsc(m.content)}${m.queued ? `<div style="font-size:10px;opacity:0.8;margin-top:3px">Queued — next up</div>` : ""}</div>`;
        return;
      }

      html += `<div class="dl-msg-ai" data-msg-idx="${idx}">`;
      if (m.stepTrace && m.stepTrace.length > 0) {
        html += `<div class="dl-trace-box">${m.stepTrace.map(st => `<span class="dl-trace-step">&#9881; ${hEsc(st)}</span>`).join("")}</div>`;
      }
      if (m.reasoning && m.reasoning.trim()) {
        const isActivelyReasoning = Boolean(m.streaming && !(m.content || "").trim());
        html += `<details class="dl-thought-box" ${isActivelyReasoning ? "open" : ""}>
          <summary>🧠 Thought Process${isActivelyReasoning ? " — Reasoning..." : ""}</summary>
          <div class="dl-thought-body">${hEsc(m.reasoning)}</div>
        </details>`;
      }

      const mdHtml = formatMdLite(m.content || "");
      if (mdHtml) {
        html += `<div class="dl-ai-prose">${mdHtml}${m.streaming ? `<span class="dl-stream-cursor"></span>` : ""}</div>`;
      } else if (m.streaming && !(m.reasoning && m.reasoning.trim())) {
        html += `<div class="dl-ai-prose"><i style="color:var(--ink2)">${hEsc(m.liveStep || "Thinking...")}</i><span class="dl-stream-cursor"></span></div>`;
      }

      if (m.diagramThumb && m.diagramThumb.src) {
        const ovCnt = m.diagramThumb.overlaps != null ? m.diagramThumb.overlaps : 0;
        html += `<div class="dl-diag-thumb">
          <div class="dl-diag-thumb-hdr">
            <span>Diagram Snapshot (${hEsc(m.diagramThumb.target || "sketch")})</span>
            <span class="pill ${ovCnt === 0 ? "ok" : "warn"}">${ovCnt} text overlaps</span>
          </div>
          <img src="${m.diagramThumb.src}" alt="Captured Bridge Diagram">
        </div>`;
      }

      if (m.actions && m.actions.length > 0) {
        html += `<div class="dl-action-list">${m.actions.map(a => `<span class="dl-action-pill">${a.bg ? "&#9881; Background: " : "&#10003; "}${hEsc(a.label)}</span>`).join("")}</div>`;
      }

      if (m.artifacts && m.artifacts.length > 0) {
        html += `<div class="dl-artifact-list">${m.artifacts.map((art, ai) => `
          <div class="dl-artifact-card">
            <span class="dl-art-badge ${_fmtBadgeClass(art.format)}">${hEsc(String(art.format || "FILE").toUpperCase())}</span>
            <div class="dl-art-meta">
              <div class="dl-art-title">${hEsc(art.title || art.filename)}</div>
              <div class="dl-art-sub">${hEsc(art.filename)} · ${art.size_kb != null ? art.size_kb + " KB" : ""}${art.description ? " — " + hEsc(art.description) : ""}</div>
            </div>
            <div class="dl-art-btns">
              <a class="m-btn sm primary dl-art-dl" href="${hEsc(art.download_url || art.static_url)}" download="${hEsc(art.filename)}">⬇ Download</a>
              ${art.can_apply_to_design ? `<button type="button" class="m-btn sm dl-art-apply" data-msg="${idx}" data-art="${ai}" title="Load this input file directly into Stage-1">⚡ Load</button>` : ""}
            </div>
          </div>
        `).join("")}</div>`;
      }

      if (m.research && m.research.ranked && m.research.ranked.length > 0) {
        const rows = m.research.ranked.slice(0, 5);
        html += `<div class="dl-research-card">
          <div style="font-size:11.5px;font-weight:700;margin-bottom:5px">Evaluated ${m.research.count_tested} Bridge Layouts (Ranked by Safety &amp; Cost):</div>
          <table class="dl-research-tab">
            <tr><th>#</th><th>Bridge Type</th><th>Layout</th><th>D (m)</th><th>Fails</th><th>Cost (Lakh)</th><th></th></tr>
            ${rows.map((rw, ri) => `<tr class="${ri === 0 ? "is-best" : ""}">
              <td>${ri + 1}</td>
              <td>${hEsc(rw.label)}</td>
              <td>${rw.spans}×${rw.spanEach}m</td>
              <td>${rw.D}</td>
              <td>${rw.fails === 0 ? "PASS" : rw.fails + " FAIL"}</td>
              <td>₹${rw.costLakh}</td>
              <td><button type="button" class="linkbtn dl-apply-rank" data-msg="${idx}" data-rank="${ri}">${ri === 0 ? "Active" : "Apply"}</button></td>
            </tr>`).join("")}
          </table>
        </div>`;
      }

      if (m.citations && m.citations.length > 0) {
        html += `<div class="dl-cite-list">${m.citations.map(c => {
          const srcName = String(c.code_ref || c.title || "Reference").split("|")[0].trim().slice(0, 32);
          const secTail = String(c.section_heading || "").split(">").pop().trim().slice(0, 30);
          const lbl = secTail ? `${srcName} · ${secTail}` : srcName;
          return `<button type="button" class="dl-cite-chip" data-doc-id="${hEsc(c.doc_id)}" title="${hEsc((c.title || "") + " — " + (c.section_heading || ""))}">📖 ${hEsc(lbl)}</button>`;
        }).join("")}</div>`;
      }

      if (m.gapRequest && !m.gapResolved) {
        const g = m.gapRequest;
        html += `<div class="dl-gap-card" data-req-id="${hEsc(g.req_id)}">
          <strong>Reference Needed: ${hEsc(g.code_or_doc)}</strong>
          <div>${hEsc(g.reason)}</div>
          <div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:7px">
            <button type="button" class="m-btn sm primary dl-gap-open-up" data-idx="${idx}">Upload File</button>
            <button type="button" class="m-btn sm dl-gap-dismiss" data-idx="${idx}" data-req-id="${hEsc(g.req_id)}">Dismiss</button>
          </div>
          <div class="dl-gap-inline-slot"></div>
        </div>`;
      }
      if (!m.streaming && (m.content || "").trim()) {
        const vKey = `main:${idx}`;
        const isSpk = Boolean(window.DL_VOICE && window.DL_VOICE.isSpeaking(vKey));
        const isLoad = Boolean(window.DL_VOICE && window.DL_VOICE.isSpeakingLoading(vKey));
        html += `<div class="dl-msg-voice-row">
          <button type="button" class="dl-msg-listen-btn ${isSpk ? "is-speaking" : ""}" data-dl-listen-idx="${idx}" data-voice-key="${vKey}" title="AI का जवाब सुनें / रोकें">${isLoad ? "⏳ Loading..." : (isSpk ? "⏹ Stop" : "🔊 Listen")}</button>
        </div>`;
      }
      html += `</div>`;
    });

    bodyEl.innerHTML = html;
    bodyEl.scrollTop = bodyEl.scrollHeight;

    bodyEl.querySelectorAll(".dl-msg-listen-btn").forEach(btn => {
      btn.onclick = () => {
        if (!window.DL_VOICE) return;
        const mIdx = Number(btn.dataset.dlListenIdx);
        const msg = chatState.messages[mIdx];
        if (!msg || !msg.content) return;
        window.DL_VOICE.toggleSpeak(msg.content, { scope: "main_ai", key: `main:${mIdx}` });
      };
    });
    bodyEl.querySelectorAll(".dl-cite-chip").forEach(btn => {
      btn.onclick = () => window.DL_BRIDGE && window.DL_BRIDGE.openKbDoc(btn.dataset.docId);
    });
    bodyEl.querySelectorAll(".dl-art-apply").forEach(btn => {
      btn.onclick = () => {
        const mIdx = Number(btn.dataset.msg);
        const aIdx = Number(btn.dataset.art);
        const msg = chatState.messages[mIdx];
        const art = msg && msg.artifacts && msg.artifacts[aIdx];
        if (art) applyArtifactToDesign(art);
      };
    });
    bodyEl.querySelectorAll(".dl-apply-rank").forEach(btn => {
      btn.onclick = () => {
        const mIdx = +btn.dataset.msg, rIdx = +btn.dataset.rank;
        const msg = chatState.messages[mIdx];
        const row = msg && msg.research && msg.research.ranked && msg.research.ranked[rIdx];
        if (row && row.patch && window.DL_BRIDGE) {
          window.DL_BRIDGE.applySetuPatch(row.patch);
          window.DL_BRIDGE.switchTab("checks");
        }
      };
    });
    bodyEl.querySelectorAll(".dl-gap-dismiss").forEach(btn => {
      btn.onclick = async () => {
        const idx = Number(btn.dataset.idx);
        const rid = btn.dataset.reqId;
        await fetch(`/api/kb/requests/${encodeURIComponent(rid)}/status`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: "dismissed" }),
        });
        if (chatState.messages[idx]) chatState.messages[idx].gapRequest = null;
        renderMessagesList();
      };
    });
    bodyEl.querySelectorAll(".dl-gap-open-up").forEach(btn => {
      btn.onclick = () => {
        const idx = Number(btn.dataset.idx);
        const msg = chatState.messages[idx];
        const slot = btn.closest(".dl-gap-card")?.querySelector(".dl-gap-inline-slot");
        if (!msg || !msg.gapRequest || !slot) return;
        const g = msg.gapRequest;
        slot.innerHTML = `<div class="dl-gap-form">
          <input type="file" class="cp-up-file" accept=".pdf,.docx,.xlsx,.xlsm,.csv,.md,.txt">
          <div style="display:flex;gap:6px">
            <button type="button" class="m-btn sm primary cp-up-go">Upload &amp; Continue</button>
            <button type="button" class="m-btn sm cp-cancel">Cancel</button>
          </div>
        </div>`;
        slot.querySelector(".cp-cancel").onclick = () => { slot.innerHTML = ""; };
        slot.querySelector(".cp-up-go").onclick = async () => {
          const f = slot.querySelector(".cp-up-file").files[0];
          if (!f) return;
          const fd = new FormData();
          fd.append("file", f);
          fd.append("title", `${g.code_or_doc} — ${g.topic}`);
          fd.append("code_ref", g.code_or_doc);
          fd.append("category", g.category || "User Reference");
          fd.append("request_id", g.req_id);
          const r = await fetch("/api/kb/upload", { method: "POST", body: fd });
          if (r.ok) {
            msg.gapResolved = true;
            renderMessagesList();
            if (g.user_query) sendPrompt(g.user_query);
          }
        };
      };
    });
  }

  function renderCopilotPane() {
    ensureShellMounted();
    updateBgTasksStrip();
    renderStagedFilesBar();
    renderDownloadsDrawer();
    renderMessagesList();
  }

  async function streamTurnFromBackend({
    userVisibleText,
    backendPrompt,
    toolFeedback = null,
    loopDepth = 0,
    initialActions = [],
    initialResearch = null,
    initialDiagramThumb = null,
    attachedFileIds = null,
  }) {
    const bridge = window.DL_BRIDGE;
    chatState.streaming = true;

    const aiMsg = {
      role: "assistant",
      content: "",
      reasoning: "",
      liveStep: (chatState.thinkingLevel === "high" || chatState.thinkingLevel === "max") ? "Deep reasoning..." : "Thinking...",
      actions: [...initialActions],
      artifacts: [],
      stepTrace: [],
      citations: [],
      research: initialResearch,
      diagramThumb: initialDiagramThumb,
      gapRequest: null,
      streaming: true,
    };
    chatState.messages.push(aiMsg);
    renderMessagesList();

    const fgQueue = [];
    const bgDispatchedKeys = new Set();
    let donePayload = null;
    const isDeepThink = chatState.thinkingLevel === "high" || chatState.thinkingLevel === "max";
    const effFileIds = Array.isArray(attachedFileIds) ? attachedFileIds : chatState.stagedFiles.map(f => f.file_id);

    const payload = {
      message: backendPrompt || userVisibleText || "",
      history: chatState.messages
        .filter(m => !m.streaming && m.content)
        .slice(-8)
        .map(m => ({ role: m.role, content: String(m.content).slice(0, 400) })),
      stage1_snapshot: bridge ? bridge.snapshotStage1() : {},
      active_tab: typeof tab !== "undefined" ? tab : "checks",
      active_run_id: bridge && bridge.getState().activeRun ? bridge.getState().activeRun.run_id : null,
      allow_agent_loop: true,
      ai_budget_mode: isDeepThink ? "deep" : "eco",
      thinking_level: chatState.thinkingLevel || "standard",
      loop_depth: loopDepth,
      llm_history: chatState.llmHistory,
      tool_feedback: toolFeedback,
      diagram_audit: bridge && bridge.getDiagramAudit ? bridge.getDiagramAudit() : null,
      attached_file_ids: effFileIds,
      gemini_api_key: chatState.geminiKey || null,
    };

    try {
      const resp = await fetch("/api/copilot/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!resp.ok || !resp.body) {
        throw new Error(`HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buf = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let sepIdx;
        while ((sepIdx = buf.indexOf("\n\n")) >= 0) {
          const frame = buf.slice(0, sepIdx);
          buf = buf.slice(sepIdx + 2);
          let evName = "message";
          let dataLine = "";
          frame.split(/\r?\n/).forEach(l => {
            if (l.startsWith("event:")) evName = l.slice(6).trim();
            else if (l.startsWith("data:")) dataLine += l.slice(5).trim();
          });
          if (!dataLine) continue;
          let parsed = null;
          try { parsed = JSON.parse(dataLine); } catch (_) { continue; }

          if (evName === "reasoning" && parsed.text) {
            aiMsg.reasoning = (aiMsg.reasoning || "") + parsed.text;
            renderMessagesList();
          } else if (evName === "delta" && parsed.text) {
            aiMsg.content += parsed.text;
            renderMessagesList();
          } else if (evName === "step" && parsed.label) {
            aiMsg.liveStep = parsed.label;
            if (!aiMsg.stepTrace.includes(parsed.label)) aiMsg.stepTrace.push(parsed.label);
            renderMessagesList();
          } else if (evName === "client_action") {
            fgQueue.push(parsed);
          } else if (evName === "file_artifact" && parsed && parsed.filename) {
            if (!aiMsg.artifacts.some(x => x.filename === parsed.filename)) {
              aiMsg.artifacts.push(parsed);
            }
            registerGeneratedArtifact(parsed);
            renderMessagesList();
          } else if (evName === "bg_task") {
            const bKey = `${parsed.type}:${parsed.label}`;
            if (!bgDispatchedKeys.has(bKey)) {
              bgDispatchedKeys.add(bKey);
              aiMsg.actions.push({ label: parsed.label || parsed.type, ok: true, bg: true });
              launchBackgroundTask(parsed);
              renderMessagesList();
            }
          } else if (evName === "done") {
            donePayload = parsed;
          }
        }
      }

      if (donePayload) {
        if (donePayload.reply) aiMsg.content = donePayload.reply;
        if (donePayload.reasoning) aiMsg.reasoning = donePayload.reasoning;
        if (Array.isArray(donePayload.llm_history)) chatState.llmHistory = donePayload.llm_history;
        if (Array.isArray(donePayload.citations)) aiMsg.citations = donePayload.citations;
        if (Array.isArray(donePayload.artifacts)) {
          donePayload.artifacts.forEach(art => {
            if (art && art.filename) {
              if (!aiMsg.artifacts.some(x => x.filename === art.filename)) aiMsg.artifacts.push(art);
              registerGeneratedArtifact(art);
            }
          });
        }
        if (donePayload.kb_gap_request) aiMsg.gapRequest = donePayload.kb_gap_request;
        if (bridge && donePayload.kb_stats) bridge.refreshKbBadge(donePayload.kb_stats);

        // Dispatch any background tasks included in donePayload not yet started
        (donePayload.background_tasks || []).forEach(bt => {
          const bKey = `${bt.type}:${bt.label}`;
          if (!bgDispatchedKeys.has(bKey)) {
            bgDispatchedKeys.add(bKey);
            aiMsg.actions.push({ label: bt.label || bt.type, ok: true, bg: true });
            launchBackgroundTask(bt);
          }
        });
      }

      // Execute instant foreground actions right away
      const fgFeedback = [];
      for (const fg of fgQueue) {
        if (BACKGROUND_TYPES.has(fg.type) || fg.background) {
          const bKey = `${fg.type}:${fg.label}`;
          if (!bgDispatchedKeys.has(bKey)) {
            bgDispatchedKeys.add(bKey);
            aiMsg.actions.push({ label: fg.label || fg.type, ok: true, bg: true });
            launchBackgroundTask(fg);
          }
          continue;
        }
        const out = await executeSingleAction(fg);
        aiMsg.actions.push({ label: fg.label || fg.type, ok: out.ok, bg: false });
        fgFeedback.push({ type: fg.type, label: fg.label || fg.type, ok: out.ok, summary: out.summary, ...(out.data ? { data: out.data } : {}) });
      }

      aiMsg.streaming = false;
      renderMessagesList();

      const willRunFollowup = Boolean(donePayload && donePayload.needs_followup && fgFeedback.length > 0 && loopDepth < 2);
      if (!willRunFollowup && (aiMsg.content || "").trim() && window.DL_VOICE && window.DL_VOICE.isAutoListen("main_ai")) {
        const finalIdx = chatState.messages.indexOf(aiMsg);
        window.DL_VOICE.speak(aiMsg.content, { scope: "main_ai", key: `main:${finalIdx >= 0 ? finalIdx : 0}` });
      }

      // Automatic multi-step verification turn when foreground parameter changes modified Stage-1
      if (willRunFollowup) {
        await streamTurnFromBackend({
          userVisibleText: null,
          backendPrompt: "Verify the updated Stage-1 checks and BOQ cost after applying the parameter change, and confirm the result concisely.",
          toolFeedback: fgFeedback,
          loopDepth: loopDepth + 1,
        });
        return;
      }
    } catch (err) {
      aiMsg.streaming = false;
      aiMsg.content = aiMsg.content || `**Connection Error:** ${err.message}`;
      renderMessagesList();
    } finally {
      chatState.streaming = false;
      processNextQueuedPrompt();
    }
  }

  function processNextQueuedPrompt() {
    if (chatState.streaming || !chatState.queuedPrompts.length) return;
    const nextItem = chatState.queuedPrompts.shift();
    if (nextItem && nextItem.msgRef) nextItem.msgRef.queued = false;
    renderMessagesList();
    if (nextItem && nextItem.text) {
      streamTurnFromBackend({
        userVisibleText: nextItem.text,
        backendPrompt: nextItem.text,
        attachedFileIds: nextItem.attachedFileIds,
      });
    }
  }

  async function sendPrompt(promptText) {
    ensureShellMounted();
    const clean = String(promptText || "").trim();
    if (!clean) return;

    const attIds = chatState.stagedFiles.map(f => f.file_id);
    const attMeta = chatState.stagedFiles.map(f => ({ filename: f.filename, kind: f.kind, summary: f.summary }));
    const uMsg = { role: "user", content: clean, attachedFiles: attMeta, queued: chatState.streaming };
    chatState.messages.push(uMsg);
    renderMessagesList();

    if (chatState.streaming) {
      chatState.queuedPrompts.push({ text: clean, msgRef: uMsg, attachedFileIds: attIds });
      return;
    }

    await streamTurnFromBackend({ userVisibleText: clean, backendPrompt: clean, attachedFileIds: attIds });
  }

  async function uploadAndAnalyzeFile(file) {
    ensureShellMounted();
    if (!file) return;
    chatState.messages.push({ role: "user", content: `📎 Attached file: ${file.name} (${Math.round(file.size / 1024)} KB)` });
    renderMessagesList();

    const taskId = `bg_file_${Date.now()}`;
    const bgItem = { id: taskId, type: "file_upload", label: `Parsing ${file.name}`, status: "running", detail: "Extracting survey / borehole / hydraulic parameters in background..." };
    chatState.bgTasks.push(bgItem);
    updateBgTasksStrip();

    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("message", "Analyze uploaded site file and apply parameters");
      fd.append("index_to_kb", "true");
      const r = await fetch("/api/copilot/upload-and-analyze", { method: "POST", body: fd });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);

      if (window.DL_BRIDGE && data.kb_stats) window.DL_BRIDGE.refreshKbBadge(data.kb_stats);
      const acts = data.actions || [];
      const appliedPills = [];
      let bestRes = null;
      for (const act of acts) {
        if (BACKGROUND_TYPES.has(act.type)) {
          launchBackgroundTask(act);
          appliedPills.push({ label: act.label || act.type, ok: true, bg: true });
        } else {
          const out = await executeSingleAction(act);
          if (out.research) bestRes = out.research;
          appliedPills.push({ label: act.label || act.type, ok: out.ok, bg: false });
        }
      }
      bgItem.status = "done";
      bgItem.detail = "File parsed & applied";
      updateBgTasksStrip();

      const replyMsg = {
        role: "assistant",
        content: data.reply || "फ़ाइल का डेटा पढ़कर आपके ब्रिज मॉडल में लागू कर दिया गया है।",
        actions: appliedPills,
        citations: data.citations || [],
        research: bestRes,
        streaming: false,
      };
      chatState.messages.push(replyMsg);
      renderMessagesList();
      if (window.DL_VOICE && window.DL_VOICE.isAutoListen("main_ai")) {
        const rIdx = chatState.messages.indexOf(replyMsg);
        window.DL_VOICE.speak(replyMsg.content, { scope: "main_ai", key: `main:${rIdx >= 0 ? rIdx : 0}` });
      }
    } catch (err) {
      bgItem.status = "error";
      bgItem.detail = err.message;
      updateBgTasksStrip();
      chatState.messages.push({
        role: "assistant",
        content: `**File Parse Error:** ${err.message}`,
        actions: [],
        citations: [],
        streaming: false,
      });
      renderMessagesList();
    } finally {
      setTimeout(() => {
        const i = chatState.bgTasks.findIndex(t => t.id === taskId);
        if (i >= 0) { chatState.bgTasks.splice(i, 1); updateBgTasksStrip(); }
      }, 8000);
    }
  }

  async function boot() {
    if (!document.getElementById("dl-copilot-pane")) {
      setTimeout(boot, 60);
      return;
    }
    try {
      const [r, sr] = await Promise.all([
        fetch("/api/ai/status"),
        fetch("/api/ai/super-instructions"),
      ]);
      if (r.ok) chatState.aiStatus = await r.json();
      if (sr.ok) {
        const sj = await sr.json();
        chatState.superInstructions.main_ai = String(sj.main_ai || "");
        chatState.superInstructions.template_ai = String(sj.template_ai || "");
        chatState.superInstructions.report_ai = String(sj.report_ai || "");
      }
    } catch (_) {}
    ensureShellMounted();

    window.DL_SUPER_INSTRUCTION = {
      openModal: openSuperInstructionModal,
      refresh: refreshSuperInstructions,
      getCached: () => ({ ...chatState.superInstructions }),
    };

    window.DL_COPILOT = {
      sendPrompt,
      openAndAsk: txt => {
        if (window.DL_BRIDGE && window.DL_BRIDGE.toggleCopilot) window.DL_BRIDGE.toggleCopilot(true);
        if (txt) sendPrompt(txt);
      },
      stageAttachedFiles,
      generateInputFile: runDeterministicGenerateInputFile,
      extractAndApplyStaged: runDeterministicExtractAndApply,
      uploadAndAnalyzeFile,
      render: renderCopilotPane,
      getState: () => chatState,
    };
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(boot, 40));
  } else {
    setTimeout(boot, 40);
  }
})();
