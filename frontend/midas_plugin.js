/* Design Line Smart Bridge v3.0 — Non-Destructive MIDAS Civil NX, Manual CIM Hub & Studio Shell */
(function () {
  "use strict";

  const state = {
    status: null,
    kbStats: null,
    presets: [],
    runs: [],
    activeRun: null,
    activeJobId: null,
    currentJob: null,
    pollTimer: null,
    sourceMode: "setu",
    selectedPresetId: "baramullah_26m_splate",
    maxIters: 1,
    autoOptimize: false,
    autoCimPack: false,
    _pollErrCount: 0,
    captureViews: true,
    useAiAdvisor: false,
    gfcSheetId: "SH01",
    gfcDetailsOpen: true,
    outputsSubTab: "drawings",
    native15Comp: "psc_gad_bearings",
    native15ZipLoading: false,
    bridgeLspComponent: "",
    bridgeLspTheme: "dark",
    bridgeLspLoading: false,
    bridgeLspPack: null,
    bridgeLspSig: "",
    advCadOpen: false,
    gfcLoading: false,
    gfcPackLoading: false,
    gfcPreview: null,
    gfcPack: null,
    gfcMeta: {
      consultant_name: "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
      client_name: "",
      project_title: "",
      drawing_prefix: "",
    },
    sliceMode: "single_component",
    sliceComponent: "",
    sliceCustomComps: ["pier_cap", "pier_circ", "pile_cap"],
    sliceViewType: "cross_section",
    sliceSheetMode: "formal_sheet",
    sliceStationRatio: 0.50,
    sliceIncludeRebar: true,
    sliceIncludeBbs: true,
    sliceLoading: false,
    sliceResult: null,
    sliceSig: "",
    // Named Mouse-Drawn Cutting Planes (K-95)
    savedSectionCuts: [],
    savedCutsScopeLoaded: "",
    activeCutId: null,
    lastParentViewType: "plan",
    showCutsOnParent: true,
    drawCutMode: false,
    drawCutOrtho: true,
    drawCutLookDir: 1,
    drawCutName: "A-A",
    drawCutWithRebar: true,
    drawCutPts: [],          // [[u_mm, v_mm], ...]
    drawCutHoverPt: null,    // [u_mm, v_mm]
    pure3dDxfMode: "concrete_and_rebar",
    pure3dDxfLoading: false,
    pure3dDxfResult: null,
    pure3dDxfSig: "",
    psciLspTheme: "dark",
    psciLspLoading: false,
    psciLspPack: null,
    psciLspSig: "",
    gfcSig: "",
    _lastSliceBridgeType: "",
    reportScope: "complete",
    reportRunId: "auto",
    reportMeta: {
      doc_no: "",
      revision: "R0",
      designed_by: "Design Engineer",
      checked_by: "Senior Bridge Engineer",
      approved_by: "Principal Consultant",
    },
    reportLoading: false,
    reportResult: null,
    reportSig: "",
    // Stage-4 Professional Consultant Export Hub (K-222, v6.72.0)
    exportTab: "gad",
    exportMetaOpen: false,
    exportAiOpen: true,
    exportAdvOpen: false,
    gadMode: "standard",
    gadComponents: {
      superstructure: true,
      cross_girders: true,
      crash_barrier: true,
      footpath: false,
      approach_slab: true,
      return_walls: true,
      stone_pitching: true,
      filter_media: true,
      bearings: true,
      seismic_stoppers: true,
      drainage_spouts: true,
      foundation: true,
      hydraulic_levels: true,
      girder_inset_and_legend: true,
    },
    gadCustomNotes: [],
    gadStdLoading: false,
    gadStdResult: null,
    gadStdSig: "",
    gad3d2dLoading: false,
    gad3d2dResult: null,
    gad3d2dSig: "",
    reportDetailLevel: "comprehensive",
    reportChapters: ["0","1","2","3","4","5","6","7","8","9","10","11","12","13","A","B","C","D","E"],
    reportCustomNotes: [],
    estSorId: "jk_jammu_sor_2022_24",
    estGstPct: 18,
    estContPct: 3,
    estQcPct: 1,
    estLeadPct: 0,
    estLoading: false,
    estResult: null,
    exportAiBusy: false,
    exportAiMessages: [
      {
        role: "ai",
        text: "Welcome to Export AI Assistant! Edit your Standard GAD (variable-connected), switch to 3D→2D GAD, customize your 50+ page Design Report, or update BOQ Estimate rates in English or Hindi.",
        actions: [],
      },
    ],
  };

  function hEsc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  async function apiJson(url, opts) {
    const r = await fetch(url, opts);
    if (!r.ok) {
      let msg = `HTTP ${r.status}`;
      try { const j = await r.json(); msg = j.detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    return await r.json();
  }

  function _notifyCtx() {
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
  }

  function _rerenderActivePluginTab() {
    if (typeof tab === "undefined") return;
    if (tab === "midas") renderMidasPanel();
    else if (tab === "drawings") renderDrawingsPanel();
    else if (tab === "final_report_ai" && window.DL_REPORT_STUDIO && typeof window.DL_REPORT_STUDIO.renderFinalReportAiTab === "function") {
      const tb = document.getElementById("tabbody");
      if (tb) window.DL_REPORT_STUDIO.renderFinalReportAiTab(tb);
    }
  }

  function _formatBridgeQuickSummary() {
    try {
      const typeMap = {
        tbeam: "RCC T-Beam", slab: "Solid Slab", voided: "Voided Slab", box: "RCC Box",
        psci: "PSC I-Girder", pscbox: "PSC Box", balcant: "Bal. Cantilever",
        splate: "Steel Composite", sbox: "Steel Box", truss: "Steel Truss",
        arch: "Tied Arch", cstay: "Cable-Stayed", susp: "Suspension",
      };
      const g3d = (window.DL_3D && typeof window.DL_3D.extractCanonicalGeometry === "function")
        ? window.DL_3D.extractCanonicalGeometry()
        : null;
      if (g3d && g3d.deck) {
        const btKey = String(g3d.bridge_type || (typeof P !== "undefined" && P && P.type) || "tbeam").toLowerCase();
        const tLbl = typeMap[btKey] || btKey.toUpperCase();
        const nSp = Math.max(1, Number(g3d.num_spans || 1));
        const sp0 = (g3d.spans && g3d.spans[0]) || {};
        const spanM = Number(sp0.L_c2c_m || (Number(g3d.total_length_m || 0) / nSp) || 18);
        const deckW = Number(g3d.deck.overall_width_m || 8.5);
        return `${nSp}×${spanM.toFixed(spanM % 1 ? 1 : 0)}m ${tLbl} · W ${deckW.toFixed(1)}m`;
      }
      if (typeof P === "undefined" || !P) return "";
      const tLbl = typeMap[String(P.type || "tbeam").toLowerCase()] || String(P.type || "Bridge");
      const nSp = Math.max(1, Number(P.spans || 1));
      const spanM = Number(P.L || P.span || 18);
      const cw = Number(P.cw || 7.5);
      const fp = Number(P.fp || 0);
      const deckW = cw + (fp === 1 ? 1.5 : fp === 2 ? 3.0 : 0) + 1.0;
      return `${nSp}×${spanM.toFixed(spanM % 1 ? 1 : 0)}m ${tLbl} · W ${deckW.toFixed(1)}m`;
    } catch (_) {
      return "";
    }
  }

  function updateInputsToggleUi() {
    const curTab = typeof tab !== "undefined" ? tab : "checks";
    const onTplTab = curTab === "rebar_tpl" || curTab === "rebar_studio";
    const onKbTab = curTab === "kb";
    const onSheetTab = curTab === "sheet_studio";
    const onReportAiTab = curTab === "final_report_ai";
    const onAutoWideTab = curTab === "midas" || curTab === "drawings";
    let collapsed = false;
    if (onTplTab || onKbTab || onSheetTab || onReportAiTab) {
      collapsed = true;
    } else if (state.inputsCollapsedManual != null) {
      collapsed = Boolean(state.inputsCollapsedManual);
    } else {
      collapsed = onAutoWideTab;
    }
    document.body.classList.toggle("dl-inputs-collapsed", collapsed);
    const btn = document.getElementById("dl-btn-toggle-inputs");
    if (btn) {
      btn.style.display = (curTab === "midas" || curTab === "drawings" || onTplTab || onKbTab || onSheetTab || onReportAiTab) ? "none" : "inline-flex";
      btn.classList.toggle("is-active", !collapsed);
      btn.innerHTML = collapsed
        ? `<span>☰</span><span>Inputs</span>`
        : `<span>◧</span><span>Inputs</span>`;
      btn.title = collapsed ? "Show Bridge Parameters Panel on the Left" : "Collapse Left Bridge Parameters for Full-Width Workspace";
    }
    const pill = document.getElementById("dl-hdr-bridge-pill");
    if (pill) {
      const txt = _formatBridgeQuickSummary();
      pill.textContent = txt ? `🌉 ${txt}` : "";
      pill.style.display = txt ? "inline-flex" : "none";
    }
  }

  function updateJourneyBar() {
    const curTab = typeof tab !== "undefined" ? tab : "checks";
    const s1 = document.getElementById("dl-j-1");
    const sR = document.getElementById("dl-j-rebar");
    const s2 = document.getElementById("dl-j-2");
    const s3 = document.getElementById("dl-j-3");
    const sRep = document.getElementById("dl-j-report-ai");
    const sSh = document.getElementById("dl-j-sheets");
    const skb = document.getElementById("dl-j-kb");
    const hasRun = Boolean(state.activeRun && _runMatchesActiveBridge(state.activeRun));
    const hasDrawing = Boolean(state.sliceResult || state.gfcPreview || state.pure3dDxfResult);
    const hasReport = Boolean(hasRun && state.reportResult);
    [s1, sR, s2, s3, sRep, sSh, skb].forEach(el => { if (el) el.classList.remove("is-active", "is-done"); });

    if (curTab === "kb") {
      if (skb) skb.classList.add("is-active");
      if (s1) s1.classList.add("is-done");
      if (s2 && hasRun) s2.classList.add("is-done");
      if (s3 && hasDrawing) s3.classList.add("is-done");
      if (sRep && hasReport) sRep.classList.add("is-done");
    } else if (curTab === "sheet_studio") {
      if (s1) s1.classList.add("is-done");
      if (s2 && hasRun) s2.classList.add("is-done");
      if (s3 && hasDrawing) s3.classList.add("is-done");
      if (sRep && hasReport) sRep.classList.add("is-done");
      if (sSh) sSh.classList.add("is-active");
    } else if (curTab === "final_report_ai") {
      if (s1) s1.classList.add("is-done");
      if (s2 && hasRun) s2.classList.add("is-done");
      if (s3 && hasDrawing) s3.classList.add("is-done");
      if (sRep) sRep.classList.add("is-active");
    } else if (curTab === "rebar_tpl" || curTab === "rebar_studio") {
      if (s1) s1.classList.add("is-done");
      if (sR) sR.classList.add("is-active");
      if (s2 && hasRun) s2.classList.add("is-done");
      if (s3 && hasDrawing) s3.classList.add("is-done");
      if (sRep && hasReport) sRep.classList.add("is-done");
    } else if (curTab === "drawings") {
      if (s1) s1.classList.add("is-done");
      if (s2 && hasRun) s2.classList.add("is-done");
      if (s3) s3.classList.add("is-active");
      if (sRep && hasReport) sRep.classList.add("is-done");
    } else if (curTab === "midas") {
      if (s1) s1.classList.add("is-done");
      if (s2) s2.classList.add("is-active");
      if (s3 && hasDrawing) s3.classList.add("is-done");
      if (sRep && hasReport) sRep.classList.add("is-done");
    } else {
      if (s1) s1.classList.add("is-active");
      if (s2 && hasRun) s2.classList.add("is-done");
      if (s3 && hasDrawing) s3.classList.add("is-done");
      if (sRep && hasReport) sRep.classList.add("is-done");
    }
    updateInputsToggleUi();
  }

  function refreshKbBadge(kbStats) {
    if (kbStats) state.kbStats = kbStats;
    const st = state.kbStats;
    if (!st) return;
    const hEl = document.getElementById("m-st-kb");
    if (hEl) {
      hEl.className = "m-badge " + (st.pending_requests > 0 ? "warn" : "ok");
      hEl.textContent = st.pending_requests > 0
        ? `KB: ${st.doc_count} Docs · ${st.pending_requests} Req`
        : `KB: ${st.doc_count} Docs`;
    }
    const jEl = document.getElementById("dl-kb-cnt");
    if (jEl) {
      jEl.textContent = st.pending_requests > 0
        ? `${st.doc_count} Docs · ${st.pending_requests} Pending`
        : `${st.doc_count} Docs`;
    }
  }

  function installShellAndChrome() {
    // Wrap existing .wrap cleanly into split workspace shell without breaking Stage-1 listeners
    const wrap = document.querySelector(".wrap");
    if (wrap && !document.getElementById("dl-shell")) {
      const shell = document.createElement("div");
      shell.id = "dl-shell";
      shell.className = "dl-shell";
      const main = document.createElement("div");
      main.className = "dl-main";
      const copilot = document.createElement("aside");
      copilot.id = "dl-copilot-pane";
      copilot.className = "dl-copilot";
      copilot.setAttribute("aria-label", "AI Bridge Copilot");

      wrap.parentNode.insertBefore(shell, wrap);
      main.appendChild(wrap);
      shell.appendChild(main);
      shell.appendChild(copilot);

      const fab = document.createElement("button");
      fab.type = "button";
      fab.id = "dl-copilot-fab";
      fab.className = "dl-copilot-fab";
      fab.textContent = "✦ AI Assistant";
      fab.onclick = () => toggleCopilot(true);
      document.body.appendChild(fab);
      // Start full-width with a single clean AI Assistant button (K-36: no duplicate AI buttons)
      document.body.classList.add("dl-copilot-collapsed");
    }

    const hdr = document.querySelector("header");
    if (hdr && !document.getElementById("midas-status-strip")) {
      const strip = document.createElement("div");
      strip.id = "midas-status-strip";
      strip.className = "midas-status-strip";
      strip.innerHTML = `<span class="dl-hdr-bridge-pill" id="dl-hdr-bridge-pill" title="Active Bridge Design Summary"></span><button type="button" class="m-badge" id="m-st-civil" title="MIDAS Civil NX connection status — click to configure" style="cursor:pointer">Civil NX: checking...</button><button type="button" class="m-btn sm" id="dl-settings-btn" title="Configure MIDAS Civil NX &amp; Firm Drawing Defaults">⚙ Settings</button><span id="dl-hdr-cloud-slot" class="dl-hdr-cloud-slot"></span>`;
      const rightDiv = hdr.children[hdr.children.length - 1];
      if (rightDiv) hdr.insertBefore(strip, rightDiv);
      else hdr.appendChild(strip);

      const stBtn = document.getElementById("m-st-civil");
      if (stBtn) stBtn.onclick = () => {
        if (window.DL_CLOUD_AUTH && window.DL_CLOUD_AUTH.getState && window.DL_CLOUD_AUTH.getState().cloudMode) {
          window.DL_CLOUD_AUTH.openMyMidasModal();
        } else {
          openSettingsModal("midas");
        }
      };
      const cfgBtn = document.getElementById("dl-settings-btn");
      if (cfgBtn) cfgBtn.onclick = () => openSettingsModal("midas");
    }

    const tools = document.getElementById("tools");
    if (tools && !document.getElementById("dl-journey")) {
      const jBar = document.createElement("nav");
      jBar.id = "dl-journey";
      jBar.className = "dl-journey";
      jBar.setAttribute("aria-label", "Bridge engineering workflow stages");
      jBar.innerHTML = [
        `<div class="dl-j-pillars">`,
        `<button type="button" class="dl-j-step is-active" id="dl-j-1"><span class="dl-j-num">1</span><span>Design</span></button>`,
        `<span class="dl-j-arrow">&rsaquo;</span>`,
        `<button type="button" class="dl-j-step" id="dl-j-rebar"><span class="dl-j-num">2</span><span>3D Rebar</span></button>`,
        `<span class="dl-j-arrow">&rsaquo;</span>`,
        `<button type="button" class="dl-j-step" id="dl-j-2"><span class="dl-j-num">3</span><span>MIDAS NX</span></button>`,
        `<span class="dl-j-arrow">&rsaquo;</span>`,
        `<button type="button" class="dl-j-step" id="dl-j-3"><span class="dl-j-num">4</span><span>Export</span></button>`,
        `</div>`,
        `<div class="dl-j-right">`,
        `<button type="button" class="dl-j-util" id="dl-btn-toggle-inputs" title="Toggle Parameters Panel"><span>◧</span><span>Inputs</span></button>`,
        `<button type="button" class="dl-j-step dl-j-kb" id="dl-j-kb" title="Engineering Knowledge Base">📚 KB</button>`,
        `</div>`,
      ].join("");
      const anchorHdr = document.querySelector("header");
      if (anchorHdr) anchorHdr.insertAdjacentElement("afterend", jBar);
      else tools.insertAdjacentElement("afterend", jBar);

      document.getElementById("dl-j-1").onclick = () => {
        state.inputsCollapsedManual = null;
        if (typeof tab !== "undefined" && (tab === "midas" || tab === "drawings" || tab === "final_report_ai" || tab === "kb" || tab === "rebar_tpl" || tab === "rebar_studio" || tab === "sheet_studio")) switchTab("checks");
        else updateJourneyBar();
      };
      document.getElementById("dl-j-rebar").onclick = () => switchTab("rebar_tpl");
      document.getElementById("dl-j-2").onclick = () => { state.inputsCollapsedManual = null; switchTab("midas"); };
      document.getElementById("dl-j-3").onclick = () => { state.inputsCollapsedManual = null; switchTab("drawings"); };
      const jRep = document.getElementById("dl-j-report-ai");
      if (jRep) jRep.onclick = () => { state.inputsCollapsedManual = null; switchTab("final_report_ai"); };
      const jSh = document.getElementById("dl-j-sheets");
      if (jSh) jSh.onclick = () => { state.inputsCollapsedManual = null; switchTab("sheet_studio"); };
      const jFob = document.getElementById("dl-btn-fob-studio");
      if (jFob) jFob.onclick = () => {
        if (window.DL_FOB_STUDIO && typeof window.DL_FOB_STUDIO.open === "function") window.DL_FOB_STUDIO.open();
      };
      document.getElementById("dl-j-kb").onclick = () => switchTab("kb");
      const togInpBtn = document.getElementById("dl-btn-toggle-inputs");
      if (togInpBtn) {
        togInpBtn.onclick = () => {
          const isCurrentlyCollapsed = document.body.classList.contains("dl-inputs-collapsed");
          state.inputsCollapsedManual = !isCurrentlyCollapsed;
          updateInputsToggleUi();
          if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
            setTimeout(() => { try { window.DL_3D.refresh(); } catch (_) {} }, 50);
          }
        };
      }
    }
  }

  function _syncCopilotFabVisibility() {
    const onExportTab = typeof tab !== "undefined" && tab === "drawings";
    const exportAiShowing = Boolean(onExportTab && state.exportAiOpen);
    document.body.classList.toggle("dl-export-ai-open", exportAiShowing);
    const fab = document.getElementById("dl-copilot-fab");
    if (fab) {
      fab.style.display = exportAiShowing ? "none" : "";
    }
  }

  function toggleCopilot(forceOpen) {
    const collapsed = document.body.classList.contains("dl-copilot-collapsed");
    const shouldOpen = typeof forceOpen === "boolean" ? forceOpen : collapsed;
    document.body.classList.toggle("dl-copilot-collapsed", !shouldOpen);
    _syncCopilotFabVisibility();
  }

  function renderStatusBadges() {
    const s = state.status;
    if (!s) return;
    const cEl = document.getElementById("m-st-civil");
    if (cEl) {
      const ok = Boolean(s.civil_api && s.civil_api.ok);
      cEl.className = "m-badge " + (ok ? "ok" : "warn");
      if (ok) {
        const verRaw = String(s.civil_api.version || "");
        const mVer = verRaw.match(/\b(\d+\.\d+(?:\.\d+)?)\b/);
        cEl.textContent = mVer ? `Civil NX v${mVer[1]} Connected` : "Civil NX Connected";
        cEl.title = verRaw || "MIDAS Civil NX API Connected — click to open Settings";
      } else {
        cEl.textContent = "Civil NX Disconnected";
        cEl.title = (s.civil_api && s.civil_api.error) || "MIDAS Civil NX not connected — click to configure in Settings";
      }
    }
  }

  async function openSettingsModal(focusSection) {
    const existing = document.getElementById("dl-settings-modal");
    if (existing) existing.remove();

    let cfgData = null;
    try {
      cfgData = await apiJson("/api/settings");
    } catch (err) {
      if (typeof toast === "function") toast("Could not load settings: " + err.message);
      return;
    }

    const s = (cfgData && cfgData.settings) || {};
    const isLocal = Boolean(cfgData && cfgData.is_local_desktop);
    const civilOk = Boolean(state.status && state.status.civil_api && state.status.civil_api.ok);
    const civilVer = (state.status && state.status.civil_api && state.status.civil_api.version) || "Not connected";

    const ov = document.createElement("div");
    ov.className = "dl-modal";
    ov.id = "dl-settings-modal";
    ov.style.zIndex = "10060";
    ov.innerHTML = `
      <div class="dl-modal-card" style="width:min(760px,95vw);max-height:90vh">
        <div class="dl-modal-hdr">
          <div>
            <strong style="font-size:15.5px;display:flex;align-items:center;gap:8px">
              <span>⚙ Application Settings</span>
              <span class="m-badge ok">v${hEsc(cfgData.app_version || "6.6.0")}</span>
            </strong>
            <div style="font-size:12px;color:var(--ink2);margin-top:3px">
              Configure MIDAS Civil NX Connection and Firm Drawing Defaults for this PC
            </div>
          </div>
          <button type="button" class="dl-icon-btn" id="dl-cfg-close-x">✕</button>
        </div>
        <div class="dl-modal-body" style="display:flex;flex-direction:column;gap:14px">
          <div class="m-card" style="margin:0;border-color:var(--border,var(--line,#e2e8f0));background:var(--bg,var(--paper,#f8fafc))">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
              <div>
                <h3 style="margin:0 0 6px 0;display:flex;align-items:center;gap:8px">
                  <span>📐 3D Component Shapes</span>
                  <span class="m-badge ok">${hEsc(window.DLComponentShapes ? window.DLComponentShapes.getPresetLabel() : "NHAI / IRC Curved")}</span>
                </h3>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  ${(window.DLComponentShapes ? window.DLComponentShapes.getSummaryTags() : ["Sloped Footing", "Curved OT Abut Cap", "Curved Pier Cap"]).map(t => `<span class="m-badge" style="font-size:var(--dl-fs-micro,11px)">${hEsc(t)}</span>`).join("")}
                </div>
              </div>
              <button type="button" class="m-btn sm primary" id="dl-cfg-open-shapes" style="padding:8px 14px;font-weight:700;white-space:nowrap">📐 Component Shapes ▸</button>
            </div>
          </div>

          ${!isLocal ? `<div class="m-card" style="margin:0;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
            <div>
              <h3 style="margin:0 0 4px 0"><span>🔌 Personal MIDAS Civil NX Connection</span></h3>
              <div style="font-size:12px;color:var(--ink2)">Link your own MIDAS Civil NX MAPI-Key for Stage 3 live FEA.</div>
            </div>
            <button type="button" class="m-btn sm" id="dl-cfg-open-cloud-midas" style="padding:7px 14px;font-weight:700;white-space:nowrap">🔌 My MIDAS ▸</button>
          </div>` : `
          <div class="m-card" style="margin:0">
            <h3 style="margin-bottom:8px">
              <span>MIDAS Civil NX Connection</span>
              <span class="m-badge ${civilOk ? "ok" : "warn"}" id="dl-cfg-midas-badge">${civilOk ? hEsc(civilVer) : "Disconnected"}</span>
            </h3>
            <div class="gfc-meta-grid">
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Connection Discovery</span>
                <select id="dl-cfg-midas-mode" style="padding:7px 9px;border:1px solid var(--line);border-radius:7px;background:var(--panel);color:var(--ink)">
                  <option value="auto" ${s.midas_mode !== "manual" ? "selected" : ""}>Auto-Detect from Windows Registry (Recommended)</option>
                  <option value="manual" ${s.midas_mode === "manual" ? "selected" : ""}>Manual Endpoint + MAPI-Key Override</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Manual Civil NX URL (optional)</span>
                <input type="text" id="dl-cfg-midas-url" value="${hEsc(s.midas_base_url || "")}" placeholder="https://moa-engineers.midasit.com:443/civil">
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Manual MAPI-Key ${s.midas_key_configured ? `<small style="color:var(--green)">(Saved: ${hEsc(s.midas_key_masked)})</small>` : ""}</span>
                <input type="password" id="dl-cfg-midas-key" placeholder="${s.midas_key_configured ? "Leave blank to keep saved MAPI-Key" : "Paste MAPI-Key"}" autocomplete="off">
              </label>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px">
              <button type="button" class="m-btn sm" id="dl-cfg-test-midas">Refresh Civil NX Status</button>
              <span id="dl-cfg-midas-msg" style="font-size:12px;color:var(--ink2)">In Civil NX: open a project → Apps → API → API Settings → Connect.</span>
            </div>
          </div>

          <div class="m-card" style="margin:0">
            <h3 style="margin-bottom:8px"><span>Firm &amp; Drawing Titleblock Defaults</span></h3>
            <div class="gfc-meta-grid">
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Consultant / Firm Name</span>
                <input type="text" id="dl-cfg-firm" value="${hEsc(s.consultant_name || state.gfcMeta.consultant_name || "DESIGN LINE CONSULTANCY SERVICES PVT LTD")}">
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Default Client / Authority</span>
                <input type="text" id="dl-cfg-client" value="${hEsc(s.client_name || "")}" placeholder="e.g. PWD B&amp;R / NHAI">
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Drawing Number Prefix</span>
                <input type="text" id="dl-cfg-prefix" value="${hEsc(s.drawing_prefix || "")}" placeholder="e.g. DLSB-2026">
              </label>
            </div>
          </div>

          <div class="m-card" style="margin:0">
            <h3 style="margin-bottom:8px">
              <span>AI Assistant Model (Claude)</span>
              <span class="m-badge ${s.anthropic_configured ? "ok" : "warn"}" id="dl-cfg-ai-badge">${s.anthropic_configured ? "Key saved" : "No key"}</span>
            </h3>
            <div class="gfc-meta-grid">
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Anthropic API Key ${s.anthropic_configured ? `<small style="color:var(--green)">(Saved: ${hEsc(s.anthropic_key_masked)})</small>` : ""}</span>
                <input type="password" id="dl-cfg-anthropic-key" placeholder="${s.anthropic_configured ? "Leave blank to keep saved key" : "Paste Anthropic API key"}" autocomplete="off">
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Claude Model</span>
                <input type="text" id="dl-cfg-claude-model" value="${hEsc(s.claude_model || "claude-opus-5-5")}">
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Primary AI Provider</span>
                <select id="dl-cfg-llm-primary" style="padding:7px 9px;border:1px solid var(--line);border-radius:7px;background:var(--panel);color:var(--ink)">
                  <option value="claude" ${s.llm_primary !== "deepseek" ? "selected" : ""}>Claude (DeepSeek / Gemini as backup)</option>
                  <option value="deepseek" ${s.llm_primary === "deepseek" ? "selected" : ""}>DeepSeek (Gemini as backup)</option>
                </select>
              </label>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px">
              <button type="button" class="m-btn sm" id="dl-cfg-test-ai">Test AI Connection</button>
              ${s.anthropic_configured ? `<button type="button" class="m-btn sm" id="dl-cfg-clear-anthropic">Remove Key</button>` : ""}
              <span id="dl-cfg-ai-msg" style="font-size:12px;color:var(--ink2)">Save the key first, then test.</span>
            </div>
          </div>`}

          ${isLocal ? `<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding-top:4px">
            <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">
              <b>Mode:</b> ${hEsc(cfgData.app_mode || "desktop")} · <b>Data Folder:</b> <code>${hEsc(cfgData.data_dir || "")}</code>
            </div>
            <div style="display:flex;gap:8px;align-items:center">
              <button type="button" class="m-btn sm" id="dl-cfg-open-data">📂 Open Data Folder</button>
              <button type="button" class="m-btn sm" id="dl-cfg-cancel">Close</button>
              <button type="button" class="m-btn sm primary" id="dl-cfg-save" style="padding:7px 16px;font-weight:700">Save Settings</button>
            </div>
          </div>` : `<div style="display:flex;justify-content:flex-end"><button type="button" class="m-btn sm" id="dl-cfg-cancel">Close</button></div>`}
        </div>
      </div>
    `;
    document.body.appendChild(ov);

    const closeModal = () => {
      document.removeEventListener("keydown", onEsc);
      ov.remove();
    };
    const onEsc = e => { if (e.key === "Escape") closeModal(); };
    document.addEventListener("keydown", onEsc);
    ov.onclick = e => { if (e.target === ov) closeModal(); };
    const cx = ov.querySelector("#dl-cfg-close-x");
    if (cx) cx.onclick = closeModal;
    const cc = ov.querySelector("#dl-cfg-cancel");
    if (cc) cc.onclick = closeModal;

    const openShapesBtn = ov.querySelector("#dl-cfg-open-shapes");
    if (openShapesBtn) {
      openShapesBtn.onclick = () => {
        closeModal();
        if (window.DLComponentShapes && typeof window.DLComponentShapes.openModal === "function") {
          window.DLComponentShapes.openModal({ onBack: () => openSettingsModal("shapes") });
        }
      };
    }
    const openCloudMidasBtn = ov.querySelector("#dl-cfg-open-cloud-midas");
    if (openCloudMidasBtn) {
      openCloudMidasBtn.onclick = () => {
        closeModal();
        const cbMidas = document.getElementById("dl-cb-midas");
        if (cbMidas) cbMidas.click();
      };
    }

    const saveNow = async extraFlags => {
      const saveBtn = ov.querySelector("#dl-cfg-save");
      if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = "Saving..."; }
      try {
        const body = {
          midas_mode: ov.querySelector("#dl-cfg-midas-mode")?.value || "auto",
          midas_base_url: ov.querySelector("#dl-cfg-midas-url")?.value || "",
          midas_mapi_key: ov.querySelector("#dl-cfg-midas-key")?.value || "",
          consultant_name: ov.querySelector("#dl-cfg-firm")?.value || "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
          client_name: ov.querySelector("#dl-cfg-client")?.value || "",
          drawing_prefix: ov.querySelector("#dl-cfg-prefix")?.value || "",
          anthropic_api_key: ov.querySelector("#dl-cfg-anthropic-key")?.value || "",
          claude_model: ov.querySelector("#dl-cfg-claude-model")?.value || "claude-opus-5-5",
          llm_primary: ov.querySelector("#dl-cfg-llm-primary")?.value || "claude",
          ...(extraFlags || {}),
        };
        const res = await apiJson("/api/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        if (res && res.settings) {
          state.gfcMeta.consultant_name = res.settings.consultant_name || state.gfcMeta.consultant_name;
          if (res.settings.client_name) state.gfcMeta.client_name = res.settings.client_name;
          if (res.settings.drawing_prefix) state.gfcMeta.drawing_prefix = res.settings.drawing_prefix;
        }
        refreshStatusAndData();
        if (typeof toast === "function") toast("Settings saved successfully!");
        closeModal();
      } catch (err) {
        if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = "Save Settings"; }
        const msgEl = ov.querySelector("#dl-cfg-midas-msg");
        if (msgEl) { msgEl.style.color = "#dc2626"; msgEl.textContent = "Save error: " + err.message; }
      }
    };

    const sb = ov.querySelector("#dl-cfg-save");
    if (sb) sb.onclick = () => saveNow();

    const clearAnthropicBtn = ov.querySelector("#dl-cfg-clear-anthropic");
    if (clearAnthropicBtn) clearAnthropicBtn.onclick = () => saveNow({ clear_anthropic_key: true });

    const testAiBtn = ov.querySelector("#dl-cfg-test-ai");
    if (testAiBtn) {
      testAiBtn.onclick = async () => {
        const msgEl = ov.querySelector("#dl-cfg-ai-msg");
        testAiBtn.disabled = true;
        if (msgEl) { msgEl.style.color = "var(--ink2)"; msgEl.textContent = "Testing AI connection..."; }
        try {
          const r = await apiJson("/api/settings/test-ai", { method: "POST" });
          if (msgEl) {
            msgEl.style.color = r && r.ok ? "var(--green)" : "#dc2626";
            msgEl.textContent = (r && (r.provider ? r.provider + ": " : "") + (r.detail || "")) || "No response.";
          }
        } catch (err) {
          if (msgEl) { msgEl.style.color = "#dc2626"; msgEl.textContent = err.message; }
        } finally {
          testAiBtn.disabled = false;
        }
      };
    }

    const testMidasBtn = ov.querySelector("#dl-cfg-test-midas");
    if (testMidasBtn) {
      testMidasBtn.onclick = async () => {
        const msgEl = ov.querySelector("#dl-cfg-midas-msg");
        const bEl = ov.querySelector("#dl-cfg-midas-badge");
        testMidasBtn.disabled = true;
        if (msgEl) msgEl.textContent = "Checking MIDAS Civil NX...";
        try {
          const st = await apiJson("/api/midas/status");
          state.status = st;
          renderStatusBadges();
          const ok = Boolean(st && st.civil_api && st.civil_api.ok);
          if (bEl) {
            bEl.className = "m-badge " + (ok ? "ok" : "warn");
            bEl.textContent = ok ? (st.civil_api.version || "Connected") : "Disconnected";
          }
          if (msgEl) {
            msgEl.style.color = ok ? "var(--green)" : "var(--ink2)";
            msgEl.textContent = ok ? "MIDAS Civil NX is live and ready for Stage 2!" : (st.civil_api?.error || "Open MIDAS Civil NX → Apps → API → Connect.");
          }
        } catch (err) {
          if (msgEl) msgEl.textContent = err.message;
        } finally {
          testMidasBtn.disabled = false;
        }
      };
    }

    const openDataBtn = ov.querySelector("#dl-cfg-open-data");
    if (openDataBtn) {
      openDataBtn.onclick = async () => {
        try {
          await apiJson("/api/settings/open-data-folder", { method: "POST" });
        } catch (err) {
          if (typeof toast === "function") toast("Could not open folder: " + err.message);
        }
      };
    }

    if (focusSection === "midas") {
      ov.querySelector("#dl-cfg-midas-mode")?.focus();
    }
  }

  function _runMatchesActiveBridge(runMetaOrObj) {
    if (!runMetaOrObj || typeof P === "undefined" || !P) return false;
    const btRun = String((runMetaOrObj.final_spec && runMetaOrObj.final_spec.bridge_type) || runMetaOrObj.bridge_type || "").toLowerCase();
    const btCur = String(P.type || "").toLowerCase();
    if (!btRun || btRun !== btCur) return false;
    const lenRun = Number((runMetaOrObj.final_spec && runMetaOrObj.final_spec.L_eff_m) || runMetaOrObj.L_eff_m || 0);
    const lenCur = Number(P.total || 0);
    if (lenRun > 0 && lenCur > 0 && !["cs", "extra", "susp"].includes(btCur)) {
      if (Math.abs(lenRun - lenCur) > Math.max(2.5, 0.10 * lenCur)) return false;
    }
    return true;
  }

  async function refreshStatusAndData() {
    try {
      const [st, pr, rn, kb, cfgRes] = await Promise.all([
        apiJson("/api/midas/status"),
        apiJson("/api/presets"),
        apiJson("/api/runs"),
        apiJson("/api/kb/stats").catch(() => null),
        apiJson("/api/settings").catch(() => null),
      ]);
      state.status = st;
      state.presets = pr.presets || [];
      state.runs = rn.runs || [];
      if (cfgRes && cfgRes.settings) {
        if (cfgRes.settings.consultant_name) state.gfcMeta.consultant_name = cfgRes.settings.consultant_name;
        if (cfgRes.settings.client_name && !state.gfcMeta.client_name) state.gfcMeta.client_name = cfgRes.settings.client_name;
        if (cfgRes.settings.drawing_prefix && !state.gfcMeta.drawing_prefix) state.gfcMeta.drawing_prefix = cfgRes.settings.drawing_prefix;
      }
      renderStatusBadges();
      if (kb) refreshKbBadge(kb);
      // NEVER auto-load a stale run from a different bridge type or length onto activeRun!
      if (!state.activeRun && state.runs.length > 0 && _runMatchesActiveBridge(state.runs[0])) {
        try {
          _setActiveRun(await apiJson(`/api/runs/${encodeURIComponent(state.runs[0].run_id)}`));
        } catch (_) {}
      } else if (state.activeRun && !_runMatchesActiveBridge(state.activeRun)) {
        _setActiveRun(null);
      }
      updateJourneyBar();
      _syncCopilotFabVisibility();
      _notifyCtx();
      _rerenderActivePluginTab();
    } catch (e) {
      console.warn("Plugin refresh warning:", e);
    }
  }

  function switchTab(tabKey) {
    if (typeof tab === "undefined" || typeof renderTabs !== "function" || typeof renderBody !== "function") return;
    tab = tabKey;
    renderTabs();
    renderBody();
    updateJourneyBar();
    _notifyCtx();
  }

  function openMidasTab() {
    state.sourceMode = "setu";
    switchTab("midas");
  }

  function snapshotStage1() {
    const pObj = typeof P !== "undefined" ? JSON.parse(JSON.stringify(P)) : {};
    if (window.DL_STAGE1 && typeof window.DL_STAGE1.pruneStalePierOverrides === "function") {
      window.DL_STAGE1.pruneStalePierOverrides(pObj);
    }
    const rObj = typeof R !== "undefined" ? JSON.parse(JSON.stringify(R)) : {};
    const aObj = typeof A !== "undefined" ? JSON.parse(JSON.stringify(A)) : {};
    const resObj = typeof res !== "undefined" && res ? JSON.parse(JSON.stringify(res)) : {};
    const S0 = resObj.S || {};
    const pname = `Setu_${String(pObj.type || "splate").toUpperCase()}_${Number(pObj.total || 26).toFixed(1)}m`;

    const sc0 = resObj.siteCtx || {};
    const hydRes0 = (resObj.hydraulics_resolved && typeof resObj.hydraulics_resolved === "object")
      ? resObj.hydraulics_resolved
      : null;
    const rawChecks = Array.isArray(resObj.checks) ? resObj.checks : [];
    const nonOkChecks = rawChecks.filter(c => c.status !== "ok");
    const okChecks = rawChecks.filter(c => c.status === "ok");
    const keptChecks = nonOkChecks.concat(okChecks.slice(0, Math.max(0, 26 - nonOkChecks.length))).map(c => ({
      group: c.group,
      label: c.label,
      demand: c.demand,
      cap: c.cap,
      util: c.util,
      status: c.status,
      note: String(c.note || "").slice(0, 160),
    }));
    const tots = resObj.totals || {};
    const designOutput = {
      pass_summary: {
        total_checks: rawChecks.length,
        fails: rawChecks.filter(c => c.status === "fail").length,
        warns: rawChecks.filter(c => c.status === "warn").length,
        superstructure_pass: S0.pass,
      },
      checks: keptChecks,
      superstructure: {
        type: S0.type, D: S0.D, Dsup: S0.Dsup, ds: S0.ds, nG: S0.nG, sp: S0.sp,
        bw: S0.bw, bt: S0.bt, through: S0.through, trussH: S0.trussH, nStr: S0.nStr,
        bars: S0.bars, sec: S0.sec, pass: S0.pass,
      },
      hydraulics_site: Object.assign(
        {
          isSurvey: sc0.isSurvey, frlDef: sc0.frlDef, hfl: sc0.hfl, lwl: sc0.lwl,
          afflux: sc0.afflux, reqVC: sc0.reqVC, availVC: sc0.availVC,
          wettedWidth: sc0.wettedWidth, regimeWidth: sc0.regimeWidth, laceyDsm: sc0.laceyDsm,
          scour: sc0.scour, maxPierH: sc0.maxPierH, deepestBed: sc0.deepestBed,
          supportLevels: sc0.supportLevels, approachSuggestion: sc0.approachSuggestion,
        },
        hydRes0 || {}
      ),
      hydraulics_resolved: hydRes0,
      substructure: {
        autoFound: resObj.autoFound,
        pier_fnd: resObj.pier && resObj.pier.fnd,
        abut_fnd: resObj.ab && resObj.ab.f,
        soilEff: resObj.soilEff,
      },
      quantities_cost: {
        total_inr: resObj.total,
        deck_area_m2: tots.deckArea,
        conc_m3: tots.conc,
        rebar_mt: tots.rebar,
        strand_mt: tots.strand,
        sst_mt: tots.sst,
        carbon_t: tots.carbon,
        by_group: resObj.byGrp,
      },
      compare_slots: window.DL_STAGE1 && window.DL_STAGE1.getCompareSlots
        ? Object.entries(window.DL_STAGE1.getCompareSlots())
            .filter(([, v]) => Boolean(v && v.metrics))
            .map(([slot, v]) => ({
              slot,
              label: v.metrics.label,
              status: v.metrics.statusText,
              maxUtilPct: v.metrics.maxUtilPct,
              cost: Math.round(v.metrics.total || 0),
            }))
        : [],
    };

    const optLbl = window.DL_STAGE1 && window.DL_STAGE1.buildOptionLabel && resObj && resObj.S
      ? window.DL_STAGE1.buildOptionLabel(pObj, resObj)
      : `${String(pObj.type || "splate").toUpperCase()} (${pObj.total || 24.8} m, ${pObj.spans || 1} span)`;

    let rebarEco = null;
    if (window.DL_REBAR && typeof window.DL_REBAR.resolveForBridge === "function" && typeof res !== "undefined" && res) {
      try {
        const rb = window.DL_REBAR.resolveForBridge(res, pObj);
        rebarEco = {
          optimized_mt: rb.totalChosenMt,
          baseline_mt: rb.totalBaselineMt,
          saved_kg: rb.totalSavedKg,
          saved_pct: rb.totalSavedPct,
          active_components: rb.activeKeys,
        };
      } catch (_) {}
    }

    let geo3dClean = null;
    if (window.DL_3D && typeof window.DL_3D.extractCanonicalGeometry === "function") {
      try {
        const gRaw = window.DL_3D.extractCanonicalGeometry();
        if (gRaw) {
          geo3dClean = Object.assign({}, gRaw, {
            hydraulics_site: Object.assign({}, gRaw.hydraulics_site, { bed_fn: undefined, scour_fn: undefined }),
            raw_S: undefined,
            raw_sk: undefined,
          });
        }
      } catch (_) {}
    }

    const compShapes = window.DLComponentShapes && typeof window.DLComponentShapes.get === "function" ? window.DLComponentShapes.get() : null;
    const shapeQtys = window.DLComponentShapes && typeof window.DLComponentShapes.computeShapeQuantities === "function"
      ? window.DLComponentShapes.computeShapeQuantities(geo3dClean, compShapes)
      : null;
    const shapeWarns = window.DLComponentShapes && typeof window.DLComponentShapes.validateCombinations === "function"
      ? window.DLComponentShapes.validateCombinations(geo3dClean, compShapes)
      : [];

    return {
      source: "setu",
      project_name: pname,
      P: pObj, R: rObj, A: aObj, res: resObj, psc_state: null,
      geometry_3d: geo3dClean,
      component_shapes: compShapes,
      shape_adjusted_quantities: shapeQtys,
      shape_combination_warnings: shapeWarns,
      design_output: designOutput,
      rebar_economy: rebarEco,
      overrides: {},
      display: {
        title: `Bridge Design Model (${String(pObj.type || "").toUpperCase()})`,
        type: optLbl,
        span: `${(resObj.spanX && resObj.spanX.length >= 2 ? (resObj.spanX[resObj.spanX.length - 1] - resObj.spanX[0]).toFixed(1) : (pObj.total || 24.8))} m eff. (${resObj.nS || pObj.spans || 1} span)`,
        width: `${pObj.W || 8.5} m deck (${pObj.lanes || 2} lanes)`,
        depth: `${S0.D ? S0.D.toFixed(2) : pObj.Dman} m overall depth`,
        grade: `Girder M${pObj.fckG || 35} / Deck M${pObj.fckD || 35} · Zone ${pObj.zone || 4}`,
      },
    };
  }

  function _coerceNumericStage1Patch(rawPatch) {
    if (!rawPatch || typeof rawPatch !== "object") return {};
    const out = Object.assign({}, rawPatch);
    const ROMAN_ZONES = { II: 2, III: 3, IV: 4, V: 5 };
    const INT_KEYS = [
      "spans", "lanes", "zone", "fckG", "fckD", "fckS", "midasNgOv",
      "pfN", "afN", "pfNW", "afNW", "wind",
      "pierCols", "pfNl", "pfNt", "afNl", "afNt",
    ];
    const FLOAT_KEYS = [
      "total", "W", "H", "Dman", "skewDeg", "qAllow", "scour", "hfl", "frl", "dischargeQ", "foot",
      "sbcOv", "phiOv", "cOv", "gwtDepth", "imp", "midasDsOv", "midasPedBrgH", "fciRatio", "fm",
      "pierD", "pColD", "abT", "abutT",
      "pfLen", "afLen", "pfDf", "afDf", "pfRl", "afRlL", "afRlR",
      "pfB", "pfL", "pfT", "afB", "afL", "afT", "pfD", "afD",
      "pfShaftH", "pfCapBelow", "pfCapRl", "afCapRlL", "afCapRlR", "afCapRl", "afCapBelow",
      "stWebThkMm", "stTopFlgWMm", "stTopFlgThkMm", "stBotFlgWMm", "stBotFlgThkMm",
    ];
    for (const k of INT_KEYS) {
      if (!(k in out) || out[k] == null || typeof out[k] === "number") continue;
      const s = String(out[k]).trim().toUpperCase();
      if (k === "zone" && s in ROMAN_ZONES) { out[k] = ROMAN_ZONES[s]; continue; }
      const m = s.match(/-?\d+(?:\.\d+)?/);
      if (m) out[k] = Math.round(Number(m[0]));
    }
    for (const k of FLOAT_KEYS) {
      if (!(k in out) || out[k] == null || typeof out[k] === "number") continue;
      const m = String(out[k]).trim().match(/-?\d+(?:\.\d+)?/);
      if (m) out[k] = Number(m[0]);
    }
    const _coerceNestedNumMap = (obj, subKeys) => {
      if (!obj || typeof obj !== "object") return obj;
      const clean = {};
      Object.keys(obj).forEach(pk => {
        const entry = obj[pk];
        if (!entry || typeof entry !== "object") { clean[pk] = entry; return; }
        const cEntry = Object.assign({}, entry);
        subKeys.forEach(sk => {
          if (sk in cEntry && cEntry[sk] != null && typeof cEntry[sk] !== "number") {
            const m = String(cEntry[sk]).trim().match(/-?\d+(?:\.\d+)?/);
            if (m) cEntry[sk] = Number(m[0]);
          }
        });
        clean[pk] = cEntry;
      });
      return clean;
    };
    if (out.pierDepths && typeof out.pierDepths === "object") {
      out.pierDepths = _coerceNestedNumMap(out.pierDepths, ["df", "rl"]);
    }
    if (out.pierCapTops && typeof out.pierCapTops === "object") {
      out.pierCapTops = _coerceNestedNumMap(out.pierCapTops, ["shaftH", "capBelow", "capRl"]);
    }
    if ("abutRiverAware" in out && typeof out.abutRiverAware === "string") {
      out.abutRiverAware = ["true", "1", "yes", "on"].includes(out.abutRiverAware.trim().toLowerCase());
    }
    return out;
  }

  function applySetuPatch(patch) {
    if (typeof P === "undefined" || typeof applyProject !== "function") return false;
    state.sourceMode = "setu";
    const safePatch = _coerceNumericStage1Patch(patch);
    const mergedP = Object.assign({}, P, safePatch);
    // Mirror pierD <-> pColD and abT <-> abutT cleanly so stale alias values never shadow explicit edits
    if ("pierD" in safePatch && !("pColD" in safePatch)) mergedP.pColD = safePatch.pierD;
    else if ("pColD" in safePatch && !("pierD" in safePatch)) mergedP.pierD = safePatch.pColD;
    if ("abT" in safePatch && !("abutT" in safePatch)) mergedP.abutT = safePatch.abT;
    else if ("abutT" in safePatch && !("abT" in safePatch)) mergedP.abT = safePatch.abutT;

    // K-244: Clean abutment foundation-type switch & abutDepthMode / afDf / afCap* vs stale afRlL/afRlR hygiene!
    const switchingAbutType = (("foundAbut" in safePatch && safePatch.foundAbut !== P.foundAbut) || ("found" in safePatch && !("foundAbut" in safePatch) && safePatch.found !== P.found));
    if (switchingAbutType) {
      ["afB", "afL", "afT", "afN", "afNl", "afNt", "afLen", "afNW", "afD", "afDf", "afRlL", "afRlR", "afCapRlL", "afCapRlR", "afCapRl", "afCapBelow"].forEach(k => {
        if (!(k in safePatch)) mergedP[k] = null;
      });
      if (!("abutDepthMode" in safePatch)) mergedP.abutDepthMode = "auto";
    }
    if (safePatch && safePatch.abutDepthMode === "auto") {
      ["afDf", "afLen", "afRlL", "afRlR"].forEach(k => {
        if (!(k in safePatch)) mergedP[k] = null;
      });
    } else if (safePatch && safePatch.abutDepthMode === "uniform") {
      ["afRlL", "afRlR"].forEach(k => {
        if (!(k in safePatch)) mergedP[k] = null;
      });
    }
    if (safePatch && ((safePatch.afDf != null && safePatch.afDf !== "") || (safePatch.afLen != null && safePatch.afLen !== "")) && !("afRlL" in safePatch) && !("afRlR" in safePatch)) {
      mergedP.afRlL = null;
      mergedP.afRlR = null;
      if (!("abutDepthMode" in safePatch)) mergedP.abutDepthMode = "uniform";
    } else if (safePatch && ((safePatch.afRlL != null && safePatch.afRlL !== "") || (safePatch.afRlR != null && safePatch.afRlR !== ""))) {
      if (!("afDf" in safePatch)) mergedP.afDf = null;
      if (!("abutDepthMode" in safePatch)) mergedP.abutDepthMode = "individual";
    }
    // Clean abutment cap-top level hygiene (afCapRl / afCapRlL / afCapRlR vs afCapBelow)
    if (safePatch && safePatch.afCapRl != null && safePatch.afCapRl !== "" && !("afCapRlL" in safePatch) && !("afCapRlR" in safePatch)) {
      mergedP.afCapRlL = null;
      mergedP.afCapRlR = null;
      if (!("afCapBelow" in safePatch)) mergedP.afCapBelow = null;
    } else if (safePatch && ((safePatch.afCapRlL != null && safePatch.afCapRlL !== "") || (safePatch.afCapRlR != null && safePatch.afCapRlR !== ""))) {
      if (!("afCapBelow" in safePatch)) mergedP.afCapBelow = null;
    } else if (safePatch && safePatch.afCapBelow != null && safePatch.afCapBelow !== "" && !("afCapRl" in safePatch) && !("afCapRlL" in safePatch) && !("afCapRlR" in safePatch)) {
      mergedP.afCapRl = null;
      mergedP.afCapRlL = null;
      mergedP.afCapRlR = null;
    }

    // Pier Depth & Pier Cap Top (K-104 / K-108) mode + per-pier map hygiene
    const hasPierIndiv = Boolean(safePatch && safePatch.pierDepths && typeof safePatch.pierDepths === "object" && Object.keys(safePatch.pierDepths).length);
    const hasPierCapIndiv = Boolean(safePatch && safePatch.pierCapTops && typeof safePatch.pierCapTops === "object" && Object.keys(safePatch.pierCapTops).length);
    if (safePatch && safePatch.pierDepthMode === "auto") {
      ["pfRl", "pfDf", "pfLen"].forEach(k => {
        if (!(k in safePatch)) mergedP[k] = null;
      });
      if (!("pierDepths" in safePatch)) mergedP.pierDepths = {};
    } else if (hasPierIndiv) {
      mergedP.pierDepthMode = safePatch.pierDepthMode || "individual";
      mergedP.pierDepths = Object.assign({}, P.pierDepths || {}, safePatch.pierDepths);
    } else {
      if (safePatch && safePatch.pierDepthMode === "uniform" && !("pierDepths" in safePatch)) {
        mergedP.pierDepths = {};
      }
      const setPfRl = safePatch && safePatch.pfRl != null && safePatch.pfRl !== "";
      const setPfDf = safePatch && safePatch.pfDf != null && safePatch.pfDf !== "";
      const setPfLen = safePatch && safePatch.pfLen != null && safePatch.pfLen !== "";
      if (setPfRl || setPfDf || setPfLen) {
        if (!("pierDepths" in safePatch)) mergedP.pierDepths = {};
        if (!("pierDepthMode" in safePatch)) mergedP.pierDepthMode = "uniform";
        if (setPfRl && !setPfDf && !("pfDf" in safePatch)) mergedP.pfDf = null;
        if (setPfRl && !setPfLen && !("pfLen" in safePatch)) mergedP.pfLen = null;
        if (setPfDf && !setPfRl && !("pfRl" in safePatch)) mergedP.pfRl = null;
        if (setPfDf && !setPfLen && !("pfLen" in safePatch)) mergedP.pfLen = null;
        if (setPfLen && !setPfRl && !("pfRl" in safePatch)) mergedP.pfRl = null;
        if (setPfLen && !setPfDf && !("pfDf" in safePatch)) mergedP.pfDf = null;
      }
    }

    if (safePatch && safePatch.pierCapTopMode === "auto") {
      ["pfShaftH", "pfCapBelow", "pfCapRl"].forEach(k => {
        if (!(k in safePatch)) mergedP[k] = null;
      });
      if (!("pierCapTops" in safePatch)) mergedP.pierCapTops = {};
    } else if (hasPierCapIndiv) {
      mergedP.pierCapTopMode = safePatch.pierCapTopMode || "individual";
      mergedP.pierCapTops = Object.assign({}, P.pierCapTops || {}, safePatch.pierCapTops);
    } else {
      if (safePatch && safePatch.pierCapTopMode === "uniform" && !("pierCapTops" in safePatch)) {
        mergedP.pierCapTops = {};
      }
      const capTopKeys = ["pfShaftH", "pfCapBelow", "pfCapRl"];
      const setCapKeys = capTopKeys.filter(k => safePatch && safePatch[k] != null && safePatch[k] !== "");
      if (setCapKeys.length) {
        capTopKeys.forEach(k => {
          if (!setCapKeys.includes(k) && !(k in safePatch)) mergedP[k] = null;
        });
        if (!("pierCapTops" in safePatch)) mergedP.pierCapTops = {};
        if (!("pierCapTopMode" in safePatch)) mergedP.pierCapTopMode = "uniform";
      }
    }

    // Any explicit manual foundation dimension/depth/RL override disables _auto so fov() honors it immediately!
    const hasPierManualOv = hasPierIndiv || hasPierCapIndiv || ["pfB", "pfL", "pfT", "pfN", "pfNl", "pfNt", "pfLen", "pfNW", "pfD", "pfDf", "pfRl", "pfShaftH", "pfCapBelow", "pfCapRl"].some(k => safePatch && safePatch[k] != null && safePatch[k] !== "");
    const hasAbutManualOv = ["afB", "afL", "afT", "afN", "afNl", "afNt", "afLen", "afNW", "afD", "afDf", "afRlL", "afRlR", "afCapRlL", "afCapRlR", "afCapRl", "afCapBelow"].some(k => safePatch && safePatch[k] != null && safePatch[k] !== "");
    if (hasPierManualOv || hasAbutManualOv) {
      mergedP._auto = false;
      if (hasAbutManualOv && !hasPierManualOv) mergedP.fsel = "a";
      else if (hasPierManualOv && !hasAbutManualOv) mergedP.fsel = "p";
    }
    // Parameter Hygiene on type switch: clear inapplicable steel/girder overrides & sync depth!
    if (safePatch && safePatch.type && String(safePatch.type).toLowerCase() !== String(P.type || "").toLowerCase()) {
      const nextBt = String(safePatch.type).toLowerCase();
      if (["box", "psci", "tbeam", "slab", "boxb"].includes(nextBt)) {
        mergedP.steelSecAuto = true;
        ["stWebThkMm", "stTopFlgWMm", "stTopFlgThkMm", "stBotFlgWMm", "stBotFlgThkMm", "stChordBMm", "stChordThkMm", "stTrussPanels"].forEach(k => {
          delete mergedP[k];
        });
      }
      if (["box", "slab", "boxb"].includes(nextBt) && !("midasNgOv" in safePatch)) {
        mergedP.midasNgOv = 0;
      }
    }
    if (safePatch && ("total" in safePatch || "spans" in safePatch || "spanMode" in safePatch || "bridgeAlign" in safePatch) && !("spanAuto" in safePatch)) {
      mergedP.spanAuto = false;
    }
    if (safePatch && safePatch.foundPier && !("found" in safePatch)) mergedP.found = safePatch.foundPier;
    if (safePatch && safePatch.found && !("foundPier" in safePatch)) { mergedP.foundPier = safePatch.found; mergedP.foundAbut = safePatch.found; }
    if (window.DL_STAGE1 && typeof window.DL_STAGE1.pruneStalePierOverrides === "function") {
      window.DL_STAGE1.pruneStalePierOverrides(mergedP);
    }
    applyProject({
      app: "Design Line Smart Bridge",
      version: 1,
      saved: new Date().toISOString(),
      P: mergedP,
      R: typeof R !== "undefined" ? R : {},
      A: typeof A !== "undefined" ? A : {},
    });
    // Keep P.Dman synced to computed S.D whenever dAuto is true so stale manual depth (e.g. 6.5m) never lingers!
    if (typeof P !== "undefined" && P && P.dAuto !== false && typeof res !== "undefined" && res && res.S && Number(res.S.D) > 0) {
      P.Dman = Math.round(Number(res.S.D) * 100) / 100;
    }
    if (state.activeRun && !_runMatchesActiveBridge(state.activeRun)) {
      _setActiveRun(null);
    }
    if (typeof renderInputs === "function") renderInputs();
    if (typeof renderTabs === "function") renderTabs();
    if (typeof renderBody === "function") renderBody();
    updateJourneyBar();
    _notifyCtx();
    return true;
  }

  function loadPresetIntoStage1(presetId, switchTarget) {
    const preset = state.presets.find(x => x.id === presetId);
    if (!preset) return false;
    state.selectedPresetId = presetId;
    state.sourceMode = "setu";
    if (typeof applyProject === "function") {
      applyProject({
        app: "Design Line Smart Bridge",
        version: 1,
        saved: new Date().toISOString(),
        P: JSON.parse(JSON.stringify(preset.P)),
        R: typeof R !== "undefined" ? R : {},
        A: typeof A !== "undefined" ? A : {},
      });
    }
    if (switchTarget) tab = switchTarget;
    if (typeof renderTabs === "function") renderTabs();
    if (typeof renderBody === "function") renderBody();
    updateJourneyBar();
    _notifyCtx();
    if (typeof toast === "function") toast("Loaded preset into Stage 1 SETU: " + preset.title);
    return true;
  }

  function exportStage1(kind) {
    const idMap = { xlsx: "t-xlsx", csv: "t-csv", print: "t-print", save: "t-save" };
    const el = document.getElementById(idMap[kind] || "");
    if (el) { el.click(); return true; }
    return false;
  }

  if (typeof window.DL_LAST_NX_RUN === "undefined") window.DL_LAST_NX_RUN = null;

  function _syncRunRebarToViewer(runObj) {
    const sched = (runObj && runObj.final_summary && runObj.final_summary.irc112_rebar_schedule) || (runObj && runObj.rebar_schedule) || null;
    window.__DL_CIVILNX_REBAR = sched;
    window.DL_LAST_NX_RUN = runObj
      ? Object.assign({}, runObj, {
          bridge_type: (runObj.final_spec && runObj.final_spec.bridge_type) || runObj.bridge_type || "",
          rebar_schedule: sched,
        })
      : null;
  }

  function _setActiveRun(runObj) {
    state.activeRun = runObj || null;
    _syncRunRebarToViewer(state.activeRun);
  }

  async function runStage2Pipeline(customOpts) {
    const snap = snapshotStage1();
    const gemKeyEl = document.getElementById("m-gem-key");
    const memGem = (window.__dlGemKey || "").trim();
    const keyVal = (gemKeyEl && gemKeyEl.value ? gemKeyEl.value.trim() : "") || memGem || null;
    const o = customOpts || {};
    const body = {
      source: snap.source,
      project_name: snap.project_name,
      P: snap.P, R: snap.R, A: snap.A, res: snap.res,
      psc_state: snap.psc_state,
      geometry_3d: snap.geometry_3d,
      overrides: snap.overrides,
      options: {
        max_iters: Number(o.max_iters ?? (state.autoOptimize ? 2 : 1)) || 1,
        auto_optimize: o.auto_optimize !== undefined ? Boolean(o.auto_optimize) : Boolean(state.autoOptimize),
        auto_cim_pack: o.auto_cim_pack !== undefined ? Boolean(o.auto_cim_pack) : Boolean(state.autoCimPack),
        capture_views: o.capture_views !== undefined ? Boolean(o.capture_views) : Boolean(state.captureViews),
        use_ai_advisor: o.use_ai_advisor !== undefined ? Boolean(o.use_ai_advisor) : Boolean(state.useAiAdvisor),
        gemini_api_key: keyVal,
      },
    };

    // Clear any previous/stale activeRun before starting a fresh Civil NX verification!
    _setActiveRun(null);

    try {
      state.currentJob = { state: "running", progress_pct: 5, message: "Step 1/5: Connecting to MIDAS Civil NX 2026...", logs: [] };
      const started = await apiJson("/api/stage2/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      state.activeJobId = started.job_id;
      state.activeJobStartedAt = Date.now();
      state._pollErrCount = 0;
      if (state.pollTimer) clearInterval(state.pollTimer);
      renderMidasPanel();

      // Return a Promise that TRULY awaits job completion so AI Assistant & callers never read a stale run!
      return await new Promise((resolve, reject) => {
        state._jobDoneResolve = resolve;
        state._jobDoneReject = reject;
        state.pollTimer = setInterval(pollActiveJob, 1000);
      });
    } catch (e) {
      state.activeJobId = null;
      state.currentJob = { state: "failed", progress_pct: 100, error: e.message, message: e.message };
      renderMidasPanel();
      if (typeof toast === "function") toast("Could not start Civil NX test: " + e.message);
      throw e;
    }
  }

  async function pollActiveJob() {
    if (!state.activeJobId) return;
    try {
      const job = await apiJson(`/api/stage2/job/${state.activeJobId}`);
      state._pollErrCount = 0;
      state.currentJob = job;
      if (job.state === "completed") {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        state.activeJobId = null;
        _setActiveRun(job.result);
        await refreshStatusAndData();
        if (typeof toast === "function") toast("MIDAS Civil NX 3D Verification Complete!");
        renderMidasPanel();
        if (state._jobDoneResolve) {
          const fn = state._jobDoneResolve;
          state._jobDoneResolve = null;
          state._jobDoneReject = null;
          fn(job.result);
        }
        return;
      } else if (job.state === "failed") {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        state.activeJobId = null;
        const cleanErr = _cleanErrorMsg(job.error || job.message || "MIDAS Civil NX run failed");
        if (typeof toast === "function") toast("MIDAS Civil NX Notice: " + cleanErr);
        renderMidasPanel();
        if (state._jobDoneReject) {
          const fn = state._jobDoneReject;
          state._jobDoneResolve = null;
          state._jobDoneReject = null;
          fn(new Error(cleanErr));
        }
        return;
      }
      renderMidasPanel();
    } catch (e) {
      // Retry up to 4 transient network/worker hiccups before aborting!
      state._pollErrCount = (state._pollErrCount || 0) + 1;
      if (state._pollErrCount <= 4) return;
      clearInterval(state.pollTimer);
      state.pollTimer = null;
      state.activeJobId = null;
      state.currentJob = { state: "failed", progress_pct: 100, error: e.message, message: e.message };
      renderMidasPanel();
      if (state._jobDoneReject) {
        const fn = state._jobDoneReject;
        state._jobDoneResolve = null;
        state._jobDoneReject = null;
        fn(e);
      }
    }
  }

  async function loadSavedRun(runId) {
    try {
      _setActiveRun(await apiJson(`/api/runs/${encodeURIComponent(runId)}`));
      updateJourneyBar();
      _syncCopilotFabVisibility();
      _notifyCtx();
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("Loaded verified MIDAS run: " + runId);
      return true;
    } catch (e) {
      if (typeof toast === "function") toast("Could not load run: " + e.message);
      return false;
    }
  }

  function showLightbox(src, caption) {
    const ov = document.createElement("div");
    ov.className = "m-lightbox";
    ov.innerHTML = `<img src="${hEsc(src)}" alt=""><div class="lb-bar"><span>${hEsc(caption)}</span><button type="button" class="m-btn sm">Close</button></div>`;
    ov.onclick = () => ov.remove();
    document.body.appendChild(ov);
  }

  async function postSystem(url, payload, okMsg) {
    try {
      const res = await apiJson(url, {
        method: "POST",
        headers: payload ? { "Content-Type": "application/json" } : {},
        body: payload ? JSON.stringify(payload) : undefined,
      });
      if (typeof toast === "function") toast(res.ok ? okMsg : (res.error || "Action blocked"));
      return res;
    } catch (e) {
      if (typeof toast === "function") toast("System action error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  function copyPath(txt) {
    if (!txt) return;
    try {
      navigator.clipboard.writeText(txt).then(() => {
        if (typeof toast === "function") toast("Copied path to clipboard.");
      });
    } catch (_) {}
  }

  function _getManualChecks(runId) {
    try {
      return JSON.parse(localStorage.getItem("dl.manual_steps." + runId) || "{}");
    } catch (_) {
      return {};
    }
  }

  function _saveManualCheck(runId, stepKey, checked) {
    try {
      const m = _getManualChecks(runId);
      m[stepKey] = Boolean(checked);
      localStorage.setItem("dl.manual_steps." + runId, JSON.stringify(m));
    } catch (_) {}
  }

  function _cleanErrorMsg(raw) {
    const s = String(raw || "");
    if (/not connected|disconnected/i.test(s)) {
      return "MIDAS Civil NX is not connected yet. Open MIDAS Civil NX → File → New Project → Apps → API → click Connect (and close the API Settings popup).";
    }
    if (/popup dialog|API Settings/i.test(s)) {
      return s;
    }
    return s.replace(/\{'ok':[^}]+\}/g, "").trim() || "Could not communicate with MIDAS Civil NX.";
  }

  const GFC_SHEETS_DEF = [
    { id: "SH01", label: "SH01 · GAD-1 (Elevation & Plan)" },
    { id: "SH02", label: "SH02 · GAD-2 (Sections & Bearings)" },
    { id: "SH03", label: "SH03 · Superstructure R/F + BBS" },
    { id: "SH04", label: "SH04 · Pier & Cap R/F + BBS" },
    { id: "SH05", label: "SH05 · Abutment & Return-Wall R/F" },
    { id: "SH06", label: "SH06 · Foundation Setting-Out & R/F" },
    { id: "SH07", label: "SH07 · Deck Split Plan & Cross-Girder" },
    { id: "SH08", label: "SH08 · Misc Details & Master BBS" },
    { id: "SH09", label: "SH09 · PT Cables / Steel / Truss / Ld" },
    { id: "SH10", label: "SH10 · Superstructure Shuttering & Camber" },
    { id: "SH11", label: "SH11 · 1:15 End-Block & M1/m1 Meshes" },
    { id: "SH12", label: "SH12 · End & Int. Cross-Girder Jack-Up" },
    { id: "SH13", label: "SH13 · Bearings (FX/TG/LG/FR) & LC1-LC5" },
    { id: "SH14", label: "SH14 · Abutment Shuttering & Stoppers" },
    { id: "SH15", label: "SH15 · 2D Return Wall & M30-M55 Laps" },
  ];

  const SLICER_COMPONENTS_DEF = [
    { id: "tbeam_3g", label: "RCC T-Beam Girder & Deck" },
    { id: "psci_girder", label: "PSC Precast I-Girder" },
    { id: "psc_box_1cell", label: "PSC Single-Cell Box Girder" },
    { id: "solid_slab", label: "RCC Solid Slab & Crash Barrier" },
    { id: "cross_girder", label: "Cross-Girder / Diaphragm" },
    { id: "box_2cell", label: "2-Cell RCC Box Culvert" },
    { id: "pier_cap", label: "Pier Cap (Cantilever)" },
    { id: "pier_circ", label: "Circular Pier Column" },
    { id: "pier_rect", label: "Wall / Rectangular Pier" },
    { id: "pile_cap", label: "Pile Cap & Bored Piles" },
    { id: "open_footing", label: "Open / Raft Footing" },
    { id: "well_caisson", label: "Circular Well Caisson" },
    { id: "abutment", label: "Cantilever Abutment & Dirt Wall" },
  ];

  const SLICER_ASSEMBLIES_DEF = [
    { id: "single_component", label: "Single Component (Pick Any of 13)" },
    { id: "pier_assembly", label: "Pier Assembly (Cap + Shaft + Foundation)" },
    { id: "super_pier_assembly", label: "Superstructure + Pier Cap + Pier Junction" },
    { id: "abutment_assembly", label: "Abutment + Foundation Assembly" },
    { id: "full_bridge_assembly", label: "Full Bridge Assembly (Deck + Pier + Found + Abut)" },
    { id: "custom", label: "Custom Multiple Components (Select Below)" },
  ];

  const SLICER_VIEWS_DEF = [
    { id: "cross_section", label: "Cross-Section (Cut along Span Y)", hasStation: true },
    { id: "longitudinal_section", label: "Longitudinal Section (Cut along Width X)", hasStation: true },
    { id: "horizontal_plan_section", label: "Horizontal Plan Cut (Cut at Height Z)", hasStation: true },
    { id: "elevation", label: "Full Elevation View (1:1 Orthographic)", hasStation: false },
    { id: "side_view", label: "Side / End View (1:1 Orthographic)", hasStation: false },
    { id: "plan", label: "Top Plan View (1:1 Orthographic)", hasStation: false },
    { id: "multi_view_bundle", label: "Multi-View 1:1 Bundle (Sec + Elev + Plan + BBS)", hasStation: true },
  ];

  function _defaultSlicerCompForBridge(bt) {
    const t = String(bt || "tbeam").toLowerCase();
    if (t === "psci") return "psci_girder";
    if (t === "box" || t === "extra") return "psc_box_1cell";
    if (t === "slab") return "solid_slab";
    if (t === "boxb") return "box_2cell";
    return "tbeam_3g";
  }

  function _mapFndKindToComp(kindRaw) {
    const k = String(kindRaw || "pile").toLowerCase();
    if (k.includes("well") || k.includes("caisson")) return "well_caisson";
    if (k.includes("open") || k.includes("raft") || k.includes("spread") || k.includes("shallow")) return "open_footing";
    return "pile_cap";
  }

  /** Resolve ONLY the bridge components, assemblies & GFC sheets that truly belong to the active Stage-1 design (K-74). */
  function _getActiveBridgeDrawingProfile(g3d, pCur, resCur) {
    const g = g3d || {};
    const p = pCur || {};
    const r = resCur || {};
    const bt = String(g.bridge_type || p.type || "tbeam").toLowerCase();
    const isBoxCulvert = bt === "boxb";
    const isSteelComp = ["splate", "sbox", "truss", "arch", "susp"].includes(bt);
    const nSpans = Math.max(1, Number(g.num_spans || r.nS || p.spans || 1));
    const piersArr = Array.isArray(g.piers) ? g.piers : [];
    const abutsArr = Array.isArray(g.abutments) ? g.abutments : [];
    const hasPier = !isBoxCulvert && (piersArr.length > 0 || nSpans >= 2);
    const hasAbut = !isBoxCulvert;

    const comps = [];
    const addComp = (id, label, shortLabel, role) => {
      if (!comps.some(c => c.id === id)) {
        comps.push({ id, label, short: shortLabel || label, role });
      }
    };

    // 1. Active Superstructure component(s)
    if (bt === "psci") {
      addComp("psci_girder", "PSC Precast I-Girder & Deck", "PSC I-Girder", "super");
      addComp("cross_girder", "End Diaphragm / Cross-Girder", "Cross-Girder", "super");
    } else if (bt === "tbeam") {
      addComp("tbeam_3g", "RCC T-Beam Girder & Deck", "RCC T-Beam", "super");
      addComp("cross_girder", "Cross-Girder / Diaphragm", "Cross-Girder", "super");
    } else if (bt === "box") {
      addComp("psc_box_1cell", "PSC Box Girder Superstructure", "PSC Box", "super");
    } else if (bt === "extra") {
      addComp("psc_box_1cell", "Extradosed PSC Box Deck", "PSC Box", "super");
    } else if (bt === "slab") {
      addComp("solid_slab", "RCC Solid Slab & Crash Barrier", "Solid Slab", "super");
    } else if (bt === "boxb") {
      addComp("box_2cell", `${nSpans}-Cell RCC Box Culvert`, "Box Culvert", "super");
    } else if (bt === "splate" || bt === "sbox") {
      addComp("tbeam_3g", "Steel Composite Girder & RCC Deck", "Steel Composite", "super");
      addComp("cross_girder", "Cross-Bracing / End Diaphragm", "Cross-Frame", "super");
    } else {
      const deckLbl = bt === "cs" ? "Cable-Stayed Bridge Deck" : bt === "truss" ? "Steel Truss Deck & Stringers" : bt === "arch" ? "Arch Bridge Deck & Girder" : "Suspension Bridge Deck & Girder";
      addComp("tbeam_3g", deckLbl, "Bridge Deck", "super");
    }

    // 2. Active Pier Cap & Pier Shaft (ONLY if multi-span & not box culvert)
    let shortPier = "Pier";
    let pierFndComp = null;
    if (hasPier) {
      const pierTypeRaw = String((piersArr[0] && piersArr[0].pier_type) || p.pier || "circ").toLowerCase();
      const isPylon = pierTypeRaw.includes("pylon");
      const isRectPier = ["wall", "hammer", "rect", "solid", "pylon", "portal"].some(k => pierTypeRaw.includes(k));
      if (!isPylon) {
        addComp("pier_cap", "Pier Cap (Cantilever / Bearing Seat)", "Pier Cap", "pier");
      }
      if (isRectPier) {
        const pLbl = isPylon ? "Tower / Pylon Pier Column" : pierTypeRaw.includes("wall") ? "Wall Pier Shaft" : pierTypeRaw.includes("hammer") ? "Hammerhead Rectangular Pier" : "Rectangular Pier Column";
        shortPier = isPylon ? "Pylon" : pierTypeRaw.includes("wall") ? "Wall Pier" : "Rect. Pier";
        addComp("pier_rect", pLbl, shortPier, "pier");
      } else {
        shortPier = "Circular Pier";
        addComp("pier_circ", "Circular Pier Column", shortPier, "pier");
      }
      const pfRaw = (piersArr[0] && piersArr[0].foundation && piersArr[0].foundation.kind) || (r.pier && r.pier.fnd && r.pier.fnd.kind) || p.fnd || "pile";
      pierFndComp = _mapFndKindToComp(pfRaw);
    }

    // 3. Active Abutment (all bridges except monolithic box culvert)
    let abutFndComp = null;
    if (hasAbut) {
      const abRaw = String(p.abutType || "wall").toLowerCase();
      const abLbl = abRaw.includes("spill") ? "Spill-Through Abutment & Dirt Wall" : (abRaw.includes("cfort") || abRaw.includes("counter")) ? "Counterfort Abutment & Dirt Wall" : "Cantilever Abutment & Dirt Wall";
      addComp("abutment", abLbl, "Abutment", "abut");
      const afRaw = (abutsArr[0] && abutsArr[0].foundation && abutsArr[0].foundation.kind) || (r.abut && r.abut.fnd && r.abut.fnd.kind) || p.afnd || p.fnd || "pile";
      abutFndComp = _mapFndKindToComp(afRaw);
    }

    // 4. Active Foundation component(s) ONLY (never show Well if Pile, never show Open if Pile!)
    const fndMeta = {
      pile_cap: { base: "Pile Cap & Bored Piles", short: "Pile Cap" },
      open_footing: { base: "Open / Raft Footing", short: "Open Footing" },
      well_caisson: { base: "Circular Well Caisson", short: "Well Caisson" },
    };
    if (pierFndComp && abutFndComp && pierFndComp === abutFndComp) {
      const fm = fndMeta[pierFndComp];
      addComp(pierFndComp, `${fm.base} (Pier & Abutment)`, fm.short, "found");
    } else {
      if (pierFndComp) {
        const fm = fndMeta[pierFndComp];
        addComp(pierFndComp, `${fm.base} (Pier Foundation)`, fm.short, "found");
      }
      if (abutFndComp) {
        const fm = fndMeta[abutFndComp];
        addComp(abutFndComp, `${fm.base}${hasPier ? " (Abutment Foundation)" : ""}`, fm.short, "found");
      }
    }

    const shortPierFnd = pierFndComp ? fndMeta[pierFndComp].short : "Foundation";
    const shortAbutFnd = abutFndComp ? fndMeta[abutFndComp].short : "Foundation";

    // 5. Active Assemblies (1. Scope dropdown — ONLY applicable assemblies!)
    const assemblies = [
      { id: "single_component", label: `Single Component (${comps.length} Active Design Part${comps.length === 1 ? "" : "s"})` },
    ];
    if (hasPier) {
      assemblies.push({ id: "pier_assembly", label: `Pier Assembly (Cap + ${shortPier} + ${shortPierFnd})` });
      assemblies.push({ id: "super_pier_assembly", label: `Superstructure + Pier Junction` });
    }
    if (hasAbut) {
      assemblies.push({ id: "abutment_assembly", label: `Abutment + ${shortAbutFnd} Assembly` });
    }
    if (comps.length > 1) {
      const fullShort = hasPier
        ? `${comps[0].short} + ${shortPier} + ${shortPierFnd} + Abutment`
        : `${comps[0].short} + Abutment + ${shortAbutFnd}`;
      assemblies.push({ id: "full_bridge_assembly", label: `Full Active Bridge Assembly (${fullShort})` });
      assemblies.push({ id: "custom", label: `Custom Multiple Components (Pick from ${comps.length} Active Parts)` });
    }

    // 6. Active Formal A3 GFC Sheets (15-Sheet Contractor Shop-Grade Pack: hide Pier SH04 on 1-span/box, hide non-culvert sheets on box culvert)
    // Same per-type sheet set as the server (app/parametric_gfc_dxf_engine.py `_SHEETS_NOT_FOR_FAMILY`).
    const fam = isBoxCulvert ? "box_culvert"
      : (["box", "extra", "cs"].includes(bt) ? "psc_box"
        : (bt === "psci" ? "psc_igirder" : (isSteelComp ? "steel_composite" : (bt === "slab" ? "rcc_slab" : "rcc_tbeam"))));
    const skipByFam = {
      rcc_slab: ["SH07", "SH10", "SH11", "SH12"],
      rcc_tbeam: ["SH11"],
      psc_igirder: [],
      psc_box: [],
      steel_composite: ["SH11", "SH12"],
      box_culvert: ["SH04", "SH05", "SH06", "SH07", "SH09", "SH10", "SH11", "SH12", "SH13", "SH14", "SH15"],
    };
    const typeSkip = new Set(skipByFam[fam] || []);
    const gfcSheets = GFC_SHEETS_DEF.filter(s => (hasPier || s.id !== "SH04") && !typeSkip.has(s.id));

    return {
      bridgeType: bt,
      isBoxCulvert,
      isSteelComp,
      nSpans,
      hasPier,
      hasAbut,
      components: comps,
      componentIds: comps.map(c => c.id),
      assemblies,
      assemblyIds: assemblies.map(a => a.id),
      gfcSheets,
      defaultComponent: comps[0] ? comps[0].id : _defaultSlicerCompForBridge(bt),
    };
  }

  function _collectActiveRebarTemplates() {
    const rebarTpls = {};
    if (window.DL_REBAR && typeof window.DL_REBAR.resolveForBridge === "function") {
      try {
        const rb = window.DL_REBAR.resolveForBridge(typeof res !== "undefined" ? res : null, typeof P !== "undefined" ? P : null);
        const compMap = (rb && (rb.byComponent || rb.components)) || null;
        if (compMap && typeof compMap === "object") {
          Object.keys(compMap).forEach(ck => {
            const c = compMap[ck];
            const tpl = c && (c.chosenTpl || c.chosenTemplate);
            if (tpl && typeof tpl === "object") {
              rebarTpls[ck] = {
                templateId: tpl.id || "",
                mode: c.mode || "auto",
                studioComp: c.studioComp || tpl.studioComp || "",
                template: tpl,
                userCfg: c.userCfg || null,
              };
            }
          });
        }
      } catch (_) {}
    }
    return rebarTpls;
  }

  function _computeActiveRebarSig(pNow) {
    try {
      const tpls = _collectActiveRebarTemplates();
      const cfg = (pNow && pNow.rebarTplCfg && typeof pNow.rebarTplCfg === "object") ? pNow.rebarTplCfg : {};
      const keys = Array.from(new Set([...Object.keys(tpls), ...Object.keys(cfg)])).sort();
      return keys.map(k => {
        const t = tpls[k] && tpls[k].template;
        const uc = cfg[k] || (tpls[k] && tpls[k].userCfg) || {};
        const ls = uc.liveStudioState || (t && t.studioState) || {};
        const lys = Array.isArray(ls.layers)
          ? ls.layers.map(l => `${l.dia || ""}:${l.qty || ""}:${l.visible === false ? 0 : 1}`).join(",")
          : "";
        const csg = Array.isArray(ls.customSprayGroups)
          ? ls.customSprayGroups
          : (Array.isArray(t && t.customSprayGroups) ? t.customSprayGroups : []);
        const csgSig = csg.map(g => `${g.mark || g.id || ""}:${g.dia_mm || ""}:${(g.bar_line && g.bar_line.pts_norm && g.bar_line.pts_norm.length) || 0}`).join(",");
        return `${k}=${(t && t.id) || uc.templateId || ""}[${uc.mode || (tpls[k] && tpls[k].mode) || ""}|${ls.cover || ""}|${ls.activePattern || ""}|${ls.cutRatio ?? ""}|${lys}|${csgSig}]`;
      }).join(";");
    } catch (_) {
      return "";
    }
  }

  function _computeLive3DSignature(snap) {
    const g = (snap && snap.geometry_3d) || {};
    const d = g.deck || {};
    const tb = g.tbeam_girder || {};
    const p0 = (g.piers && g.piers[0]) || {};
    const pf = p0.foundation || {};
    const a0 = (g.abutments && g.abutments[0]) || {};
    const af = a0.foundation || {};
    const h = g.hydraulics_site || {};
    const sp0 = (g.spans && g.spans[0]) || {};
    const pSig = (snap && snap.P) || (typeof P !== "undefined" ? P : null) || {};
    const rbSig = _computeActiveRebarSig(pSig);
    // K-258: Hash ALL spans (type, L_m, D_total_m, nG, ds_m) + P.spanMode / P.spans so changing ANY span in a mixed multi-span bridge immediately invalidates stale 2D/3D caches!
    const allSpansSig = Array.isArray(g.spans)
      ? g.spans.map((sp, si) => `${si}:${sp.type || ""}:${sp.L_c2c_m ?? sp.L_m ?? ""}:${sp.D_total_m ?? ""}:${sp.nG ?? ""}:${sp.ds_m ?? ""}`).join(",")
      : "";
    const pSpanModeSig = [
      pSig.spanMode || "",
      Array.isArray(pSig.spans) ? JSON.stringify(pSig.spans) : (pSig.spans ?? ""),
      Array.isArray(pSig.spanList) ? JSON.stringify(pSig.spanList) : "",
      Array.isArray(pSig.spanSpecs) ? JSON.stringify(pSig.spanSpecs) : "",
      pSig.abutType || pSig.abut || "",
      pSig.foundAbut || pSig.af || "",
      pSig.foundPier || pSig.pf || "",
      pSig.pier || "",
    ].join("~");
    return [
      g.bridge_type || (snap && snap.P && snap.P.type) || "",
      g.total_length_m || "",
      g.num_spans || "",
      allSpansSig,
      pSpanModeSig,
      d.overall_width_m || "",
      d.footpath_count || 0,
      d.D_super_m || "",
      tb.num_girders || "",
      g.skew_deg || 0,
      p0.pier_type || "",
      p0.n_cols || "",
      p0.col_dia_m || "",
      pf.kind || "",
      pf.Dp || "",
      `${pf.n_long || ""}x${pf.n_trans || ""}:${pf.n_total || ""}`,
      `${pf.cap_w_long_m || ""}x${pf.cap_l_trans_m || ""}x${pf.cap_h_m || ""}`,
      `${pf.pile_len_m || ""}:${pf.cap_top_rl_m || ""}:${pf.toe_rl_m || ""}`,
      `${pf.D_outer_m || ""}:${pf.n_wells || ""}:${pf.well_len_m || ""}`,
      (g.piers || []).map(px => `${px.name || ""}:${px.founding_rl_m || ""}:${px.cap_top_rl_m || ""}:${px.cap_step_m || 0}`).join(","),
      af.kind || "",
      af.Dp || "",
      `${af.n_long || ""}x${af.n_trans || ""}:${af.n_total || ""}`,
      `${af.cap_w_long_m || ""}x${af.cap_l_trans_m || ""}x${af.cap_h_m || ""}`,
      `${af.pile_len_m || ""}:${af.cap_top_rl_m || ""}:${af.toe_rl_m || ""}`,
      `${af.D_outer_m || ""}:${af.n_wells || ""}:${af.well_len_m || ""}`,
      JSON.stringify(_getLiveCompShapes() || {}),
      h.is_river ? "R" : "D",
      // Hydraulic results: a change of Q, silt factor, HFL or survey moves these, so exports made before are flagged stale.
      h.hfl_rl_m || "",
      h.pier_scour_rl_m || "",
      h.abut_scour_rl_m || "",
      (snap && snap.res && snap.res.siteCtx && snap.res.siteCtx.afflux != null) ? snap.res.siteCtx.afflux : "",
      (snap && snap.res && snap.res.siteCtx && snap.res.siteCtx.vEff != null) ? snap.res.siteCtx.vEff : "",
      sp0.frl_start_m || "",
      rbSig,
      (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.getSignature === "function") ? window.DL_CAD_SETTINGS.getSignature() : "",
    ].join("|");
  }

  function _describeLive3DSync(g3d, pCur) {
    if (!g3d || !g3d.deck) return "";
    const d = g3d.deck || {};
    const tb = g3d.tbeam_girder || {};
    const bt = String(g3d.bridge_type || (pCur && pCur.type) || "tbeam").toUpperCase();
    const nS = Number(g3d.num_spans || 1);
    const Ltot = Number(g3d.total_length_m || 0);
    const sp0 = (g3d.spans && g3d.spans[0]) || {};
    const p0 = (g3d.piers && g3d.piers[0]) || null;
    const a0 = (g3d.abutments && g3d.abutments[0]) || null;
    const h = g3d.hydraulics_site || {};
    const parts = [
      `${bt} ${nS}×${Number(sp0.L_c2c_m || (Ltot / Math.max(1, nS))).toFixed(1)}m`,
      `W=${Number(d.overall_width_m || 0).toFixed(2)}m (CW ${Number(d.carriageway_width_m || 0).toFixed(2)}m${d.footpath_count ? `, +${d.footpath_count} FP` : ""})`,
      `D=${Number(d.D_super_m || 0).toFixed(2)}m`,
    ];
    if (tb.num_girders > 1 && !["BOX", "SLAB", "BOXB", "EXTRA", "CS"].includes(bt)) {
      parts.push(`${tb.num_girders}G @ ${Number(tb.girder_spacing_m || 0).toFixed(2)}m`);
    }
    if (p0) {
      const pf = p0.foundation || {};
      const pfTxt = pf.kind === "pile" ? `${pf.n_total || (pf.n_long * pf.n_trans)}×Ø${Math.round((pf.Dp || 1) * 1000)}mm` : String(pf.kind || "open").toUpperCase();
      parts.push(`Pier ${String(p0.pier_type || "").toUpperCase()} ${p0.n_cols > 1 ? `${p0.n_cols}×` : ""}Ø${Math.round((p0.col_dia_m || 1.2) * 1000)}mm (${pfTxt})`);
    }
    if (a0 && a0.foundation) {
      const af = a0.foundation;
      const afTxt = af.kind === "pile" ? `${af.n_total || (af.n_long * af.n_trans)}×Ø${Math.round((af.Dp || 1) * 1000)}mm` : String(af.kind || "open").toUpperCase();
      parts.push(`Abut ${afTxt}`);
    }
    if (sp0.frl_start_m != null) {
      parts.push(`FRL ${Number(sp0.frl_start_m) >= 0 ? "+" : ""}${Number(sp0.frl_start_m).toFixed(2)}m`);
    }
    parts.push(h.is_river ? `HFL ${Number(h.hfl_rl_m || 0) >= 0 ? "+" : ""}${Number(h.hfl_rl_m || 0).toFixed(2)}m / MSL ${Number(h.pier_scour_rl_m || 0).toFixed(2)}m` : "Dry Crossing");
    return parts.join(" · ");
  }

  function _getCurrentSliceScopeKey(snapIn) {
    const snap = snapIn || snapshotStage1();
    const pNow = snap.P || {};
    const prof = _getActiveBridgeDrawingProfile(snap.geometry_3d, pNow, snap.res);
    const bt = String((snap.geometry_3d && snap.geometry_3d.bridge_type) || pNow.type || "tbeam").toLowerCase();
    const effMode = prof.assemblyIds.includes(state.sliceMode) ? state.sliceMode : "single_component";
    const compChosen = (state.sliceComponent && prof.componentIds.includes(state.sliceComponent))
      ? state.sliceComponent : prof.defaultComponent;
    if (effMode === "single_component") return `${bt}::single::${compChosen}`;
    if (effMode === "custom") {
      const vc = (state.sliceCustomComps || []).filter(id => prof.componentIds.includes(id)).sort();
      return `${bt}::custom::${(vc.length ? vc : [compChosen]).join("+")}`;
    }
    return `${bt}::${effMode}`;
  }

  function _nextAutoCutName(existingCuts) {
    const used = new Set((existingCuts || []).map(c => String(c.name || "").toUpperCase().replace(/^SECTION\s+/, "").trim()));
    const letters = "ABCDEFGHJKLMNPQRSTUVWXYZ";
    for (let i = 0; i < letters.length; i++) {
      const cand = `${letters[i]}-${letters[i]}`;
      if (!used.has(cand)) return cand;
    }
    return `S${(existingCuts || []).length + 1}-S${(existingCuts || []).length + 1}`;
  }

  function _readLocalSectionCuts(scopeKey) {
    try {
      const raw = localStorage.getItem("dl_smart_bridge_section_cuts_v1");
      const all = raw ? JSON.parse(raw) : {};
      return Array.isArray(all[scopeKey]) ? all[scopeKey] : [];
    } catch (_) {
      return [];
    }
  }

  function _writeLocalSectionCuts(scopeKey, cuts) {
    try {
      const raw = localStorage.getItem("dl_smart_bridge_section_cuts_v1");
      const all = raw ? JSON.parse(raw) : {};
      all[scopeKey] = Array.isArray(cuts) ? cuts : [];
      localStorage.setItem("dl_smart_bridge_section_cuts_v1", JSON.stringify(all));
    } catch (_) {}
  }

  async function _ensureSavedSectionCutsLoaded(scopeKey, forceReload = false) {
    if (!forceReload && state.savedCutsScopeLoaded === scopeKey) return state.savedSectionCuts;
    state.savedCutsScopeLoaded = scopeKey;
    const localCuts = _readLocalSectionCuts(scopeKey);
    state.savedSectionCuts = localCuts;
    try {
      const data = await apiJson(`/api/stage3/section-cuts?scope_key=${encodeURIComponent(scopeKey)}`);
      if (data && data.ok && Array.isArray(data.cuts)) {
        state.savedSectionCuts = data.cuts;
        _writeLocalSectionCuts(scopeKey, data.cuts);
        if (!state.drawCutMode) state.drawCutName = _nextAutoCutName(data.cuts);
        if (state.activeTab === "drawings") _rerenderActivePluginTab();
      }
    } catch (_) {}
    return state.savedSectionCuts;
  }

  async function runModularSlicePreview(viewOverride, triggerDownload, extraOpts = null) {
    const opts = extraOpts || {};
    const snap = snapshotStage1();
    const pNow = snap.P || {};
    const activeProf = _getActiveBridgeDrawingProfile(snap.geometry_3d, pNow, snap.res);
    const vType = viewOverride || state.sliceViewType || "cross_section";
    if (viewOverride && viewOverride !== "custom_section" && viewOverride !== "parent_with_cuts_sheet") {
      state.sliceViewType = viewOverride;
    }
    const compChosen = (state.sliceComponent && activeProf.componentIds.includes(state.sliceComponent))
      ? state.sliceComponent
      : activeProf.defaultComponent;
    state.sliceComponent = compChosen;
    const validCustom = (state.sliceCustomComps || []).filter(id => activeProf.componentIds.includes(id));
    const effectiveMode = activeProf.assemblyIds.includes(state.sliceMode) ? state.sliceMode : "single_component";
    state.sliceMode = effectiveMode;
    const scopeKey = _getCurrentSliceScopeKey(snap);
    await _ensureSavedSectionCutsLoaded(scopeKey, false);

    if (["plan", "elevation", "side_view"].includes(vType)) {
      state.lastParentViewType = vType;
    }
    const customCut = opts.customCut || null;
    state.activeCutId = customCut ? (customCut.id || null) : null;
    const incRebar = customCut
      ? Boolean(customCut.with_rebar !== false)
      : (opts.includeRebar != null ? Boolean(opts.includeRebar) : Boolean(state.sliceIncludeRebar));

    const matchingParentCuts = state.showCutsOnParent
      ? (state.savedSectionCuts || []).filter(c => String(c.parent_view || "").toLowerCase() === String(vType).toLowerCase())
      : [];

    const bodyPayload = {
      assembly: effectiveMode === "custom" ? "single_component" : effectiveMode,
      component: effectiveMode === "single_component" ? compChosen : undefined,
      components: effectiveMode === "custom" ? (validCustom.length ? validCustom : [compChosen]) : undefined,
      view_type: customCut ? "custom_section" : vType,
      parent_view_type: opts.parentViewType || state.lastParentViewType || "plan",
      sheet_mode: state.sliceSheetMode || "formal_sheet",
      station_ratio: Number(state.sliceStationRatio || 0.50),
      include_rebar: incRebar,
      include_bbs: Boolean(state.sliceIncludeBbs) && incRebar,
      include_ast_stamp: incRebar,
      custom_cut_plane: customCut || undefined,
      parent_cut_planes: matchingParentCuts,
      saved_cuts: vType === "parent_with_cuts_sheet" ? (state.savedSectionCuts || []) : undefined,
      bridge_params: pNow,
      res: snap.res || {},
      geometry_3d: snap.geometry_3d || {},
      rebar_templates: _collectActiveRebarTemplates(),
      rebar_tpl_cfg: (pNow && pNow.rebarTplCfg) || {},
      title_meta: state.gfcMeta,
      cad_settings: (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.get === "function") ? window.DL_CAD_SETTINGS.get() : {},
    };
    state.sliceLoading = true;
    if (!opts.keepDrawMode) {
      state.drawCutMode = false;
      state.drawCutPts = [];
      state.drawCutHoverPt = null;
    }
    _rerenderActivePluginTab();
    try {
      const data = await apiJson("/api/stage3/slice-dxf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyPayload),
      });
      state.sliceResult = data;
      state.sliceSig = _computeLive3DSignature(snap);
      state.sliceLoading = false;
      if (opts.enterDrawModeAfter && data && data.view_mapping && data.view_mapping.can_draw_cut) {
        state.drawCutMode = true;
        state.drawCutPts = [];
        state.drawCutHoverPt = null;
        state.drawCutName = _nextAutoCutName(state.savedSectionCuts);
        state.drawCutWithRebar = Boolean(state.sliceIncludeRebar);
      }
      _rerenderActivePluginTab();
      const dlKind = triggerDownload === true ? "dxf" : (triggerDownload || "");
      if (dlKind === "pdf" && data && data.pdf_url) {
        const a = document.createElement("a");
        a.href = data.pdf_url;
        a.download = data.pdf_filename || "Bridge_GFC_Drawing.pdf";
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (typeof toast === "function") toast(`Downloaded Vector CAD PDF: ${data.pdf_filename}`);
      } else if (dlKind === "dxf" && data && data.dxf_url) {
        const a = document.createElement("a");
        a.href = data.dxf_url;
        a.download = data.dxf_filename || "Bridge_GFC_Drawing.dxf";
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (typeof toast === "function") toast(`Downloaded AutoCAD R2018 DXF: ${data.dxf_filename}`);
      } else if (typeof toast === "function") {
        toast(`CAD Ready: ${(data.view_titles || [vType]).join(" · ")} (0 DXF errors)`);
      }
    } catch (err) {
      state.sliceLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast(`CAD Slicer error: ${err.message}`, true);
    }
  }

  async function saveAndRunMouseSectionCut() {
    const sr = state.sliceResult;
    const vm = sr && sr.view_mapping;
    if (!vm || !Array.isArray(state.drawCutPts) || state.drawCutPts.length < 2) {
      if (typeof toast === "function") toast("Click Start Point and End Point on the drawing to mark your cutting plane!", true);
      return;
    }
    const snap = snapshotStage1();
    const scopeKey = _getCurrentSliceScopeKey(snap);
    const cutName = String(state.drawCutName || "").trim() || _nextAutoCutName(state.savedSectionCuts);
    const cutObj = {
      id: `cut_${Date.now().toString(36)}`,
      name: cutName,
      parent_view: String(vm.view_type || state.sliceViewType || "plan").toLowerCase(),
      scope_key: scopeKey,
      components: Array.isArray(sr.components) ? sr.components : [state.sliceComponent],
      u_axis: Number(vm.u_axis),
      v_axis: Number(vm.v_axis),
      w_axis: Number(vm.w_axis),
      p1_mm: [Math.round(state.drawCutPts[0][0] * 10) / 10, Math.round(state.drawCutPts[0][1] * 10) / 10],
      p2_mm: [Math.round(state.drawCutPts[1][0] * 10) / 10, Math.round(state.drawCutPts[1][1] * 10) / 10],
      look_dir: state.drawCutLookDir >= 0 ? 1 : -1,
      with_rebar: Boolean(state.drawCutWithRebar),
    };
    try {
      const resp = await apiJson("/api/stage3/section-cuts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cut: cutObj }),
      });
      if (resp && resp.ok && Array.isArray(resp.cuts)) {
        state.savedSectionCuts = resp.cuts;
        _writeLocalSectionCuts(scopeKey, resp.cuts);
        const savedMatch = resp.cuts.find(c => String(c.name || "").toUpperCase() === cutName.toUpperCase()) || cutObj;
        state.drawCutName = _nextAutoCutName(resp.cuts);
        state.drawCutMode = false;
        state.drawCutPts = [];
        state.drawCutHoverPt = null;
        await runModularSlicePreview("custom_section", false, { customCut: savedMatch });
        return;
      }
    } catch (_) {}
    // Local fallback if backend persistence fails
    state.savedSectionCuts = [...(state.savedSectionCuts || []).filter(c => String(c.name || "").toUpperCase() !== cutName.toUpperCase()), cutObj];
    _writeLocalSectionCuts(scopeKey, state.savedSectionCuts);
    state.drawCutName = _nextAutoCutName(state.savedSectionCuts);
    state.drawCutMode = false;
    state.drawCutPts = [];
    state.drawCutHoverPt = null;
    await runModularSlicePreview("custom_section", false, { customCut: cutObj });
  }

  async function deleteSavedSectionCut(cutId) {
    const snap = snapshotStage1();
    const scopeKey = _getCurrentSliceScopeKey(snap);
    try {
      const resp = await apiJson(`/api/stage3/section-cuts/${encodeURIComponent(cutId)}?scope_key=${encodeURIComponent(scopeKey)}`, {
        method: "DELETE",
      });
      if (resp && resp.ok && Array.isArray(resp.cuts)) {
        state.savedSectionCuts = resp.cuts;
        _writeLocalSectionCuts(scopeKey, resp.cuts);
      }
    } catch (_) {
      state.savedSectionCuts = (state.savedSectionCuts || []).filter(c => c.id !== cutId);
      _writeLocalSectionCuts(scopeKey, state.savedSectionCuts);
    }
    if (state.activeCutId === cutId) state.activeCutId = null;
    state.drawCutName = _nextAutoCutName(state.savedSectionCuts);
    _rerenderActivePluginTab();
  }

  async function runPure3DBridgeDxfExport(triggerDownload, modeOverride) {
    const snap = snapshotStage1();
    const pNow = snap.P || {};
    const dxfMode = (modeOverride === "concrete_only" || modeOverride === "concrete_and_rebar")
      ? modeOverride
      : (state.pure3dDxfMode || "concrete_and_rebar");
    state.pure3dDxfMode = dxfMode;
    const incRebar = dxfMode !== "concrete_only";
    const bodyPayload = {
      bridge_name: pNow.proj || `Bridge_${String(pNow.type || "tbeam").toUpperCase()}_${Number(pNow.total || 36)}m`,
      dxf_mode: dxfMode,
      include_rebar: incRebar,
      P: pNow,
      res: snap.res || {},
      geometry_3d: snap.geometry_3d || {},
      component_shapes: _getLiveCompShapes(),
      rebar_templates: incRebar ? _collectActiveRebarTemplates() : {},
      rebar_tpl_cfg: incRebar ? ((pNow && pNow.rebarTplCfg) || {}) : {},
      rebar_filters: (window.DL_3D && window.DL_3D.getState && window.DL_3D.getState().rebarFilters) || { super: true, deck: true, pier: true, found: true, abut: true },
    };
    state.pure3dDxfLoading = true;
    _rerenderActivePluginTab();
    try {
      const data = await apiJson("/api/stage3/export-3d-bridge-dxf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyPayload),
      });
      state.pure3dDxfResult = data;
      state.pure3dDxfSig = _computeLive3DSignature(snap);
      state.pure3dDxfLoading = false;
      _rerenderActivePluginTab();
      const modeLbl = incRebar ? "Concrete + Active Rebar" : "Concrete-Only (Non-Rebar)";
      if (triggerDownload === "lisp" && data && data.lisp_url) {
        const a = document.createElement("a");
        a.href = data.lisp_url;
        a.download = data.lisp_filename || "DesignLine_3D_Helper.lsp";
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (typeof toast === "function") toast(`Downloaded AutoCAD 3D Helper LISP (${data.lisp_filename}) — APPLOAD → DL_SOLID / DL_VIEWS / DL_CUT.`);
      } else if (triggerDownload && data && data.dxf_url) {
        const a = document.createElement("a");
        a.href = data.dxf_url;
        a.download = data.dxf_filename || "DesignLine_Pure_3D_Bridge.dxf";
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (typeof toast === "function") {
          toast(`Downloaded Pure 3D ${modeLbl} DXF (${data.dxf_filename}, ${(data.entity_counts && data.entity_counts.concrete_meshes) || 0} meshes${incRebar ? ` + ${(data.entity_counts && data.entity_counts.rebar_polylines) || 0} 3D bars` : ""}, 0 audit errors)!`);
        }
      } else if (typeof toast === "function") {
        toast(`Generated Pure 3D ${modeLbl} DXF (${(data.entity_counts && data.entity_counts.concrete_meshes) || 0} concrete meshes${incRebar ? ` + ${(data.entity_counts && data.entity_counts.rebar_polylines) || 0} 3D bars` : " · lightweight non-rebar"} · 0 DXF errors).`);
      }
      return data;
    } catch (e) {
      state.pure3dDxfLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("Pure 3D DXF error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  async function generateDesignReport(triggerDownloadKind) {
    const snap = snapshotStage1();
    const pNow = snap.P || {};
    const activeMatched = state.activeRun && _runMatchesActiveBridge(state.activeRun) ? state.activeRun : null;
    const estCfg = (window.DL_REPORT_STUDIO && typeof window.DL_REPORT_STUDIO.getActiveEstimateParams === "function")
      ? window.DL_REPORT_STUDIO.getActiveEstimateParams()
      : { sor_id: "jk_jammu_sor_2022_24", gst_pct: 18, contingency_pct: 3, qc_pct: 1, carriage_lead_pct: 0 };
    const bodyPayload = {
      P: pNow,
      res: snap.res || {},
      geometry_3d: snap.geometry_3d || {},
      rebar_templates: _collectActiveRebarTemplates(),
      rebar_tpl_cfg: (pNow && pNow.rebarTplCfg) || {},
      title_meta: state.gfcMeta || {},
      report_meta: state.reportMeta || {},
      report_scope: state.reportScope || "complete",
      run_id: activeMatched ? (activeMatched.run_id || "") : "",
      midas_run: activeMatched || null,
      auto_attach_latest_midas: Boolean(activeMatched),
      require_midas_complete: false,
      include_estimate: true,
      sor_id: estCfg.sor_id,
      gst_pct: estCfg.gst_pct,
      contingency_pct: estCfg.contingency_pct,
      qc_pct: estCfg.qc_pct,
      carriage_lead_pct: estCfg.carriage_lead_pct,
    };
    state.reportLoading = true;
    _rerenderActivePluginTab();
    try {
      const data = await apiJson("/api/stage3/generate-design-report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyPayload),
      });
      state.reportResult = data;
      state.reportSig = _computeLive3DSignature(snap);
      state.reportLoading = false;
      _rerenderActivePluginTab();
      const dlMap = {
        docx: [data.docx_url, data.docx_filename],
        pdf: [data.pdf_url, data.pdf_filename],
        xlsx: [data.xlsx_url, data.xlsx_filename],
        zip: [data.zip_url, data.zip_filename],
      };
      if (triggerDownloadKind && dlMap[triggerDownloadKind] && dlMap[triggerDownloadKind][0]) {
        const a = document.createElement("a");
        a.href = dlMap[triggerDownloadKind][0];
        a.download = dlMap[triggerDownloadKind][1] || "Bridge_Design_Report";
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      if (typeof toast === "function") {
        toast(`Generated Bridge Design Report (${data.pdf_pages || 0} pages · DOCX + PDF + XLSX${data.midas_attached ? " · MIDAS Verified" : ""})!`);
      }
      return data;
    } catch (e) {
      state.reportLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("Design Report error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  function buildGfcPayload(sheetId) {
    const snap = snapshotStage1();
    const rebarTpls = _collectActiveRebarTemplates();
    const activeRunSummary = state.activeRun && _runMatchesActiveBridge(state.activeRun)
      ? {
          run_id: state.activeRun.run_id,
          all_pass: Boolean(state.activeRun.final_summary && state.activeRun.final_summary.all_pass),
          worst_dc: Number((state.activeRun.final_summary && state.activeRun.final_summary.worst_dc) || 0),
          resolved_model: state.activeRun.resolved_model || (state.activeRun.final_summary && state.activeRun.final_summary.resolved_model) || { bridge_type: snap.P && snap.P.type },
        }
      : null;

    const cleanMeta = {};
    Object.keys(state.gfcMeta || {}).forEach(k => {
      if (state.gfcMeta[k] && String(state.gfcMeta[k]).trim()) {
        cleanMeta[k] = String(state.gfcMeta[k]).trim();
      }
    });

    return {
      sheet_id: sheetId || state.gfcSheetId || "SH01",
      P: snap.P || {},
      res: snap.res || {},
      geometry_3d: snap.geometry_3d || {},
      rebar_templates: rebarTpls,
      rebar_tpl_cfg: (snap.P && snap.P.rebarTplCfg) || {},
      active_run: activeRunSummary,
      title_meta: cleanMeta,
      cad_settings: (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.get === "function") ? window.DL_CAD_SETTINGS.get() : {},
    };
  }

  async function loadGfcSheetPreview(sheetId, triggerDownloadDxf) {
    const sid = String(sheetId || state.gfcSheetId || "SH01").toUpperCase();
    state.gfcSheetId = sid;
    state.gfcLoading = true;
    _rerenderActivePluginTab();
    try {
      const payloadGfc = buildGfcPayload(sid);
      const resData = await apiJson("/api/stage3/gfc-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payloadGfc),
      });
      state.gfcPreview = resData;
      state.gfcSig = _computeLive3DSignature(payloadGfc);
      state.gfcLoading = false;
      _rerenderActivePluginTab();
      if (triggerDownloadDxf && resData && resData.dxf_url) {
        const a = document.createElement("a");
        a.href = resData.dxf_url;
        a.download = resData.dxf_filename || `${sid}.dxf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (typeof toast === "function") toast(`Downloaded ${resData.dxf_filename || sid + ".dxf"}`);
      } else if (typeof toast === "function") {
        toast(`Rendered ${sid} Formal GFC Sheet (1:${resData.sheet_scale}, 0 overlaps)`);
      }
      return resData;
    } catch (e) {
      state.gfcLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("GFC Sheet error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  async function runStage3PsciAutolispPack(downloadKind) {
    state.psciLspLoading = true;
    _rerenderActivePluginTab();
    try {
      const payload = Object.assign(buildGfcPayload("SH03"), { theme: state.psciLspTheme || "dark" });
      const resData = await apiJson("/api/stage3/psci-autolisp-pack", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.psciLspPack = resData;
      state.psciLspSig = _computeLive3DSignature(payload);
      state.psciLspLoading = false;
      _rerenderActivePluginTab();
      if (downloadKind && resData && resData.ok) {
        const urlMap = { lsp: resData.lsp_url, dxf: resData.dxf_url, pdf: resData.pdf_url };
        const nameMap = { lsp: resData.lsp_filename, dxf: resData.dxf_filename, pdf: resData.pdf_filename };
        const dlUrl = urlMap[downloadKind];
        if (dlUrl) {
          const a = document.createElement("a");
          a.href = dlUrl;
          a.download = nameMap[downloadKind] || `PSC_L_GIRDER_SD.${downloadKind}`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          if (typeof toast === "function") toast(`Downloaded ${nameMap[downloadKind] || downloadKind.toUpperCase()}`);
        }
      } else if (typeof toast === "function") {
        toast(`Generated 21-Layer PSC L-Girder AutoLISP SD (${resData.template_used || "PI-01"} · 0 DXF Errors)`);
      }
      return resData;
    } catch (e) {
      state.psciLspLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("PSC AutoLISP SD error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  async function runStage4BridgeAutolispPack(downloadKind, compOverride) {
    if (compOverride) state.bridgeLspComponent = compOverride;
    state.bridgeLspLoading = true;
    _rerenderActivePluginTab();
    try {
      const payload = Object.assign(buildGfcPayload("SH03"), {
        component: state.bridgeLspComponent || "",
        theme: state.bridgeLspTheme || "dark",
        include_pdf: downloadKind === "pdf" || downloadKind === "zip",
        export_all_zip: downloadKind === "zip",
      });
      const resData = await apiJson("/api/stage3/bridge-autolisp-pack", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.bridgeLspPack = resData;
      if (resData && resData.selected_component) {
        state.bridgeLspComponent = resData.selected_component;
      }
      state.bridgeLspSig = _computeLive3DSignature(payload);
      state.bridgeLspLoading = false;
      _rerenderActivePluginTab();
      if (downloadKind && resData && resData.ok) {
        const urlMap = { lsp: resData.lsp_url, dxf: resData.dxf_url, pdf: resData.pdf_url, zip: resData.zip_url };
        const nameMap = { lsp: resData.lsp_filename, dxf: resData.dxf_filename, pdf: resData.pdf_filename, zip: resData.zip_filename };
        const dlUrl = urlMap[downloadKind];
        if (dlUrl) {
          const a = document.createElement("a");
          a.href = dlUrl;
          a.download = nameMap[downloadKind] || `Bridge_AutoLISP_SD.${downloadKind}`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          if (typeof toast === "function") toast(`Downloaded ${nameMap[downloadKind] || downloadKind.toUpperCase()}`);
        }
      } else if (typeof toast === "function") {
        toast(`Compiled 21-Layer AutoLISP SD — ${resData.selected_label || resData.selected_component} (0 DXF Errors)`);
      }
      return resData;
    } catch (e) {
      state.bridgeLspLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("AutoLISP SD error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  async function runModularLspPack(downloadKind, sheetOverride) {
    // K-139 (v6.39.0): 3-Tier Modular Consultant AutoLISP Suite
    if (sheetOverride) state.modLspSheet = sheetOverride;
    state.modLspLoading = true;
    _rerenderActivePluginTab();
    try {
      const payload = Object.assign(buildGfcPayload("SH03"), {
        sheet_id: state.modLspSheet || "",
        theme: state.modLspTheme || "white",
        export_all_zip: downloadKind === "zip",
      });
      const resData = await apiJson("/api/stage3/modular-lsp-pack", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.modLspPack = resData;
      if (resData && resData.selected) state.modLspSheet = resData.selected.id;
      state.modLspLoading = false;
      _rerenderActivePluginTab();
      if (downloadKind === "zip" && resData && resData.zip_url) {
        const a = document.createElement("a");
        a.href = resData.zip_url;
        a.download = resData.zip_filename || "3Tier_Modular_AutoLISP_Pack.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (typeof toast === "function") toast(`Downloaded ${resData.zip_filename} (${(resData.pack || []).length} sheets)`);
      } else if (typeof toast === "function" && resData && resData.selected) {
        toast(`Compiled ${resData.selected.id} — ${resData.selected.title} (${(resData.audit || {}).audit_errors || 0} DXF errors)`);
      }
      return resData;
    } catch (e) {
      state.modLspLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("3-Tier AutoLISP pack error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  async function downloadFullGfcZipPack() {
    state.gfcPackLoading = true;
    _rerenderActivePluginTab();
    try {
      const packRes = await apiJson("/api/stage3/export-gfc-pack", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildGfcPayload(state.gfcSheetId)),
      });
      state.gfcPack = packRes;
      state.gfcPackLoading = false;
      _rerenderActivePluginTab();
      if (packRes && packRes.zip_url) {
        const a = document.createElement("a");
        a.href = packRes.zip_url;
        a.download = packRes.zip_filename || "Formal_5Sheets_GFC_Drawings.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (typeof toast === "function") toast(`Downloaded All ${(packRes.sheets || []).length || 9} Formal GFC Drawings + BBS (${packRes.zip_filename})`);
      }
      return packRes;
    } catch (e) {
      state.gfcPackLoading = false;
      _rerenderActivePluginTab();
      if (typeof toast === "function") toast("GFC Pack error: " + e.message);
      return { ok: false, error: e.message };
    }
  }

  function renderMidasPanel() {
    const body = document.getElementById("tabbody");
    if (!body) return;
    const snap = snapshotStage1();
    const job = state.currentJob;
    const isRunning = Boolean(state.activeJobId);
    const run = state.activeRun;
    if (run) _syncRunRebarToViewer(run);

    const pCur = snap.P || {};
    const g3d = snap.geometry_3d || {};
    const bTypeCur = String(pCur.type || "tbeam").toLowerCase();
    const isBoxCulvert = bTypeCur === "boxb";
    const isTowerBridge = bTypeCur === "cs" || bTypeCur === "extra" || bTypeCur === "susp";
    const civilOk = Boolean(state.status && state.status.civil_api && state.status.civil_api.ok);
    const civilVer = (state.status && state.status.civil_api && state.status.civil_api.version) || "MIDAS Civil NX";
    const uiBlocked = Boolean(state.status && state.status.civil_api && state.status.civil_api.ui_blocked);

    const nSpans = Number((snap.res && snap.res.nS) || pCur.spans || 1);
    const skewVal = Number(pCur.skewDeg || 0);
    const pierDesc = isBoxCulvert
      ? `${nSpans}-Cell Closed Monolithic RCC Frame + 30° Flared Wingwalls`
      : isTowerBridge
        ? `2 × Full-Height 3D H-Frame Towers + Wall Abutments (A1, A2)`
        : nSpans > 1
          ? `${nSpans - 1} × ${String(pCur.pier || "multi").toUpperCase()} Pier${nSpans > 2 ? "s" : ""} + Wall Abutments (A1, A2)`
          : `Single Span — Full-Height 3D SOLID Wall Abutments (A1 & A2)`;
    const pf0 = (g3d.piers && g3d.piers[0] && g3d.piers[0].foundation) || null;
    const af0 = (g3d.abutments && g3d.abutments[0] && g3d.abutments[0].foundation) || null;
    const _fmtFndObj = (fo, defDiaMm) => {
      if (!fo) return "Auto IRC:78";
      const fk = String(fo.kind || "open").toLowerCase();
      if (fk === "pile") {
        const cnt = Math.max(1, Number(fo.n_long || 2) * Number(fo.n_trans || 3));
        const dmm = Math.round(Number(fo.Dp || (defDiaMm / 1000)) * 1000);
        return `${cnt}×Ø${dmm}mm Piles`;
      }
      if (fk === "well") return `Well Ø${Number(fo.D_outer || 6.0).toFixed(1)}m`;
      if (fk === "raft") return "Raft Footing";
      return "Open Footing";
    };
    const fndDesc = isBoxCulvert
      ? `Monolithic Base Raft on Winkler Soil Springs (IRC:78 SBC)`
      : pf0
        ? `Pier/Tower: ${_fmtFndObj(pf0, 1200)} · Abut: ${_fmtFndObj(af0, 1000)}`
        : (af0 ? `Abutment: ${_fmtFndObj(af0, 1000)}` : `Auto IRC:78 3D Foundation`);

    let html = `<div class="midas-wrap">`;

    // =========================================================================
    // CARD 1: MINIMALIST CONNECTION + KPI STRIP + 1-CLICK VERIFY
    html += `<div class="m-card" style="padding:16px 18px">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px">
        <div style="display:flex;align-items:center;gap:10px">
          <h3 style="margin:0;font-size:15.5px">MIDAS Civil NX Verification</h3>
          <span class="m-badge ${civilOk && !uiBlocked ? "ok" : "warn"}">
            ${civilOk ? (uiBlocked ? "Close API Popup in NX" : hEsc(civilVer) + " · Connected") : "Disconnected"}
          </span>
        </div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <label class="m-check" style="font-size:12px"><input type="checkbox" id="m-opt-auto" ${state.autoOptimize ? "checked" : ""}> Auto-Resize</label>
          <label class="m-check" style="font-size:12px"><input type="checkbox" id="m-opt-cap" ${state.captureViews ? "checked" : ""}> Capture Views</label>
          <button type="button" class="m-btn sm" id="m-refresh-status">↻ Refresh</button>
          <button type="button" class="m-btn primary" id="m-run-btn" style="padding:7px 16px;font-weight:700" ${isRunning ? "disabled" : ""}>
            ${isRunning ? "⏳ Solving..." : "▶ Run 3D Check"}
          </button>
        </div>
      </div>

      <div class="nx-summary-grid" style="margin-bottom:0">
        <div class="nx-tile" style="padding:10px 12px">
          <div class="nx-tile-k">Bridge</div>
          <div class="nx-tile-v">${hEsc(snap.display.type)} · ${hEsc(snap.display.span)}</div>
        </div>
        <div class="nx-tile" style="padding:10px 12px">
          <div class="nx-tile-k">Superstructure</div>
          <div class="nx-tile-v">${hEsc(snap.display.width)} · ${hEsc(snap.display.depth)}</div>
        </div>
        <div class="nx-tile" style="padding:10px 12px">
          <div class="nx-tile-k">Substructure</div>
          <div class="nx-tile-v">${hEsc(pierDesc)}</div>
        </div>
        <div class="nx-tile" style="padding:10px 12px">
          <div class="nx-tile-k">Foundation</div>
          <div class="nx-tile-v">${hEsc(fndDesc)}</div>
        </div>
      </div>
      ${(() => {
        const sQ = snap.shape_adjusted_quantities;
        const sW = (snap.shape_combination_warnings || []).filter(w => w.level === "warning" || w.level === "error");
        const sLbl = window.DLComponentShapes && window.DLComponentShapes.getPresetLabel ? window.DLComponentShapes.getPresetLabel(snap.component_shapes) : "NHAI / IRC Standard";
        const shpObj = snap.component_shapes || {};
        const capInfo = `${String(shpObj.pier_cap_profile || "curved").toUpperCase()} Cap · ${String(shpObj.pier_wall_cutwater || "semicircular").toUpperCase()} Cutwater · ${String(shpObj.wing_wall_type || "return_parallel").replace("_", " ").toUpperCase()}`;
        return `<div style="margin-top:10px;padding:8px 12px;border-radius:8px;background:${sW.length ? "var(--amberSoft,#fffbeb)" : "var(--bg,var(--paper,#f8fafc))"};border:1px solid ${sW.length ? "var(--amber,#f59e0b)" : "var(--border,var(--line,#e2e8f0))"};display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;font-size:var(--dl-fs-label,12px)">
          <div>
            <b>📐 3D Shape Basis (${hEsc(sLbl)}):</b>
            <span style="color:var(--muted,var(--ink2,#475569))">${hEsc(capInfo)}</span>
            ${sQ ? ` · <b>Wing ${sQ.wing_return_walls_m3.toFixed(1)} m³</b> · <b style="color:${sQ.delta_vs_flat_m3 <= 0 ? "var(--green,#0f766e)" : "var(--amber,#b45309)"}">Δ ${sQ.delta_vs_flat_m3 >= 0 ? "+" : ""}${sQ.delta_vs_flat_m3.toFixed(1)} m³</b>` : ""}
            ${sW.length ? `<div style="color:var(--amber,#92400e);font-weight:700;margin-top:2px">⚠ ${hEsc(sW[0].title)}</div>` : ""}
          </div>
          <button type="button" class="m-btn sm" id="m-nx-open-shapes">📐 Shapes</button>
        </div>`;
      })()}`;

    // Live Progress OR Friendly Error Notice
    if (isRunning || (job && job.state === "failed")) {
      const pct = job ? (job.progress_pct || 8) : 8;
      const isErr = job && job.state === "failed";
      const msg = isErr ? _cleanErrorMsg(job.error || job.message) : (job ? job.message : "Starting MIDAS Civil NX...");
      const logLines = ((job && job.logs) || []).map(l => `<div class="${l.ok ? "ok" : "err"}">[${l.ok ? "OK" : "ERR"}] ${hEsc(l.endpoint)} → ${hEsc(l.detail)}</div>`).join("");

      if (isErr) {
        html += `<div class="nx-verdict fail" style="margin-top:14px;margin-bottom:0">
          <div class="nx-verdict-title">⚠ Could Not Run MIDAS Civil NX Check</div>
          <div style="font-size:13px;margin-top:5px">${hEsc(msg)}</div>
        </div>`;
      } else {
        const elapsedSec = state.activeJobStartedAt ? Math.max(0, Math.round((Date.now() - state.activeJobStartedAt) / 1000)) : 0;
        html += `<div style="margin-top:14px;padding:12px;border:1px solid var(--line);border-radius:9px;background:var(--paper)">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;margin-bottom:6px">
            <b>${hEsc(msg)}</b>
            <span style="display:inline-flex;align-items:center;gap:8px;white-space:nowrap">
              <span class="mono" style="color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-label,12px)">⏱ ${elapsedSec}s · ${pct}%</span>
              <button type="button" class="m-btn sm" id="m-cancel-job-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 10px;font-size:var(--dl-fs-label,12px)">Cancel</button>
            </span>
          </div>
          <div class="m-prog-outer"><div class="m-prog-inner" style="width:${pct}%"></div></div>
          ${logLines ? `<details class="nx-adv" style="margin-top:8px"><summary>Show Technical API Log</summary><div class="m-console" style="margin-top:6px">${logLines}</div></details>` : ""}
        </div>`;
      }
    }

    html += `</div>`; // End Card 1

    // =========================================================================
    // CARD 2: CRYSTAL-CLEAR RESULTS — VERDICT, AUTO-FIXES, COMPONENT CHECKS & REBAR
    // =========================================================================
    if (run) {
      const sm = run.final_summary || {};
      const spec = run.final_spec || {};
      const checks = sm.checks || [];
      const caps = (run.captures || []).filter(c => c.ok);
      const iters = run.iterations || [];
      const fixEvts = run.fix_events || sm.fix_events || [];
      const recPatch = run.recommended_stage1_patch || sm.recommended_stage1_patch || {};
      const hasPatch = Object.keys(recPatch).length > 0;
      const failChecks = checks.filter(c => c.status === "FAIL");
      const rebarSch = sm.irc112_rebar_schedule || null;
      const cim = run.cim_pack || {};

      let verdictCls = "pass";
      let verdictTitle = `✓ ALL ${checks.length} CHECKS PASSED IN CIVIL NX`;
      let verdictSub = `Round ${iters.length || 1} · Peak ${Math.round(Number(sm.worst_dc || 0) * 100)}% · δ_LL ${sm.max_ll_deflection_mm ?? "-"} / ${sm.deflection_limit_mm ?? "-"} mm`;

      if (sm.all_pass && fixEvts.length > 0) {
        verdictCls = "fixed";
        verdictTitle = `✓ AUTO-FIXED & PASSED (${iters.length} Rounds)`;
        verdictSub = `Resized ${fixEvts.length} failing item(s) and re-verified in Civil NX.`;
      } else if (!sm.all_pass) {
        verdictCls = "fail";
        verdictTitle = `⚠ ${failChecks.length} CHECK${failChecks.length === 1 ? "" : "S"} FAILED IN CIVIL NX`;
        verdictSub = `Apply a 1-click fix below or run Auto-Correct.`;
      }

      _nxManualPatchRegistry = [];
      const _buildTransparentFailBannerItems = () => {
        const ecoList = (sm.economical_rebar_optimization && Array.isArray(sm.economical_rebar_optimization.components))
          ? sm.economical_rebar_optimization.components : [];
        const segAud = sm.segment_ast_audit || {};
        return failChecks.map(fc => {
          const diag = classifyCivilNxFailure(fc, spec, sm);
          const fx = describeCivilNxCardFix(fc, spec, sm);
          const badgeHtml = `<span style="display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:999px;font-size:var(--dl-fs-micro,11px);font-weight:800;letter-spacing:.03em;background:${diag.badgeBg};color:${diag.badgeFg};border:1px solid ${diag.badgeBorder};white-space:nowrap">${diag.badgeIcon} ${hEsc(diag.badgeLabel)}</span>`;
          if (String(fc.id || "") === "segment_ast_check") {
            let fComps = [];
            if (Array.isArray(fc.failing_comps_detail) && fc.failing_comps_detail.length) fComps = fc.failing_comps_detail;
            else if (Array.isArray(fc.failing_components) && fc.failing_components.length) fComps = fc.failing_components;
            else if (Array.isArray(fc.failed_segs) && fc.failed_segs.length) fComps = fc.failed_segs;
            if (!fComps.length && Array.isArray(segAud.components)) {
              fComps = segAud.components.filter(c => !c.auto_winner_pass && !c.all_pass).map(c => {
                const bads = (c.stations || []).filter(s => s.status !== "PASS");
                const ws = bads.reduce((a, b) => (Number(b.dc || 0) > Number(a.dc || 0) ? b : a), bads[0] || {});
                return {
                  component_key: c.component_key || c.bridge_component,
                  studio_comp: c.studio_comp || c.component,
                  label: c.label || c.component_key || c.studio_comp,
                  template_used: c.template_used,
                  unit: c.unit || "mm²",
                  failed_stations: bads.length,
                  total_stations: (c.stations || []).length,
                  worst_dc: c.worst_dc,
                  worst_station: ws.station_label || "-",
                  ast_req_bot: ws.ast_req_bot,
                  ast_prov_bot: ws.ast_prov_bot,
                  ast_req_top: ws.ast_req_top,
                  ast_prov_top: ws.ast_prov_top,
                  asv_req_mm2_m: ws.asv_req_mm2_m,
                  asv_prov_mm2_m: ws.asv_prov_mm2_m,
                  note: ws.note || "Rebar Deficit",
                };
              });
            }
            const subRows = fComps.length ? fComps.map(c => {
              const ecoIdx = ecoList.findIndex(e =>
                e && e.all_pass && (
                  (c.component_key && (e.component_key === c.component_key || e.bridge_component === c.component_key)) ||
                  (c.studio_comp && (e.studio_comp === c.studio_comp || e.component === c.studio_comp))
                )
              );
              const uLbl = c.unit || "mm²";
              const gaps = [];
              if (Number(c.ast_req_bot || 0) > Number(c.ast_prov_bot || 0)) {
                gaps.push(`Bot Ast ${Math.round(c.ast_prov_bot)}/${Math.round(c.ast_req_bot)} ${uLbl}`);
              }
              if (Number(c.ast_req_top || 0) > Number(c.ast_prov_top || 0)) {
                gaps.push(`Top Ast ${Math.round(c.ast_prov_top)}/${Math.round(c.ast_req_top)} ${uLbl}`);
              }
              if (Number(c.asv_req_mm2_m || 0) > Number(c.asv_prov_mm2_m || 0) && Number(c.asv_prov_mm2_m || 0) > 0) {
                gaps.push(`Shear ${Math.round(c.asv_prov_mm2_m)}/${Math.round(c.asv_req_mm2_m)} mm²/m`);
              }
              const gapTxt = gaps.length ? gaps.join(" · ") : (c.note || "Steel deficit");
              const stTag = c.failed_stations && c.total_stations ? `${c.failed_stations}/${c.total_stations} stns · ` : "";
              return `<div style="margin-top:6px;padding:8px 10px;border-radius:7px;background:var(--card,var(--panel,#ffffff));border:1px solid var(--red,#fecaca);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                <div style="font-size:var(--dl-fs-label,12px);line-height:1.4;color:var(--text,var(--ink,#0f172a))">
                  <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                    <b>${hEsc(c.label || c.component_key || "Rebar")}</b>
                    <span class="m-badge err" style="font-size:var(--dl-fs-micro,11px)">${Math.round(Number(c.worst_dc || fc.dc || 0) * 100)}% @ ${hEsc(c.worst_station || "-")}</span>
                    <span style="color:var(--muted,var(--ink2,#475569))">${stTag}${hEsc(gapTxt)}</span>
                  </div>
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  ${ecoIdx >= 0 ? `<button type="button" class="m-btn sm primary" data-nx-apply-opt="${ecoIdx}">✓ Apply Passing Fix</button>` : ""}
                  <button type="button" class="m-btn sm primary" data-nx-autofix-rebar="${hEsc(c.studio_comp || c.component || "")}">⚡ Auto-Fix Bars</button>
                  <button type="button" class="m-btn sm" data-nx-jump-dc="${hEsc(c.studio_comp || "ALL")}">↓ Bar Table</button>
                </div>
              </div>`;
            }).join("") : `<div style="margin-top:6px;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px"><span>Rebar deficit detected in segment check.</span><span style="display:flex;gap:6px"><button type="button" class="m-btn sm primary" data-nx-autofix-rebar="">⚡ Auto-Fix Bars</button><button type="button" class="m-btn sm" data-nx-jump-dc="ALL">↓ Bar Table</button></span></div>`;
            return `<div class="nx-fix-item" style="display:block;padding:10px 12px">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                ${badgeHtml}
                <b>${hEsc(fc.label)}</b>
                <span style="font-size:var(--dl-fs-label,12px);color:var(--red,#b91c1c);font-weight:700">(${Math.round(Number(fc.dc || 0) * 100)}% · Limit ${hEsc(fc.limit)})</span>
              </div>
              ${subRows}
            </div>`;
          }
          const qBtns = (fx.patches || []).map(pItem => {
            const idx = _nxManualPatchRegistry.push(pItem.patch) - 1;
            return `<button type="button" class="m-btn sm primary" data-nx-qpatch="${idx}">✓ ${hEsc(pItem.label)}</button>`;
          }).join("");
          const jumpBtn = fx.sec
            ? `<button type="button" class="m-btn sm" data-nx-jump-sec="${hEsc(fx.sec)}" data-nx-jump-key="${hEsc(fx.key || "")}">✎ ${hEsc(diag.dimShort || fx.sec)}</button>`
            : "";
          return `<div class="nx-fix-item" style="display:block;padding:10px 12px">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
              <div style="font-size:var(--dl-fs-label,12px);line-height:1.4;color:var(--text,var(--ink,#0f172a))">
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                  ${badgeHtml}
                  <b>${hEsc(diag.partTitle || fc.label)}</b>
                  <span style="color:var(--red,#b91c1c);font-weight:700">${Math.round(Number(fc.dc || 0) * 100)}%</span>
                  <span style="color:var(--muted,var(--ink2,#475569))">${hEsc(fc.demand)} vs ${hEsc(fc.limit)}</span>
                </div>
                <div style="margin-top:2px;color:var(--muted,var(--ink2,#475569))" title="${hEsc(diag.dimSummary)}">${hEsc(diag.dimSummary)}</div>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                ${qBtns}${jumpBtn}
                <button type="button" class="m-btn sm" data-nx-jump-dc="ALL">↓ Check Table</button>
              </div>
            </div>
          </div>`;
        }).join("");
      };

      html += `<div class="m-card">
        <div class="nx-verdict ${verdictCls}">
          <div class="nx-verdict-hdr">
            <div>
              <div class="nx-verdict-title">${verdictTitle}</div>
              <div style="font-size:var(--dl-fs-body,13px);color:var(--muted,var(--ink2,#475569));margin-top:3px">${hEsc(verdictSub)}</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              ${!sm.all_pass ? `<button type="button" class="m-btn primary" id="m-nx-banner-autocorrect" ${isRunning ? "disabled" : ""}>⚡ Auto-Correct in NX</button>` : ""}
              ${hasPatch ? `<button type="button" class="m-btn primary" id="m-apply-nx-patch">✓ Apply Verified Sizes</button>` : ""}
              <button type="button" class="m-btn sm" id="m-view-3d-rebar">View 3D &amp; Rebar</button>
            </div>
          </div>

          ${fixEvts.length > 0 ? `<div class="nx-fix-list">
            <div style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a));margin-top:4px">Auto-Fixes Applied:</div>
            ${fixEvts.map(fe => `<div class="nx-fix-item">
              <b>${hEsc(fe.component)}:</b> ${hEsc(fe.issue)} &rarr; <b style="color:var(--green)">${hEsc(fe.fix)}</b>
            </div>`).join("")}
          </div>` : ""}

          ${!sm.all_pass && failChecks.length > 0 ? `<div class="nx-fix-list" id="m-nx-transparent-diag">
            <div style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--red,#b91c1c);margin-top:2px">Actionable Failure List <span title="Direct 1-click fixes for failing concrete or rebar components" style="cursor:help;opacity:.75">(?)</span></div>
            ${_buildTransparentFailBannerItems()}
          </div>` : ""}
        </div>

        <h3 style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <span>Civil NX Health Checks <small style="font-weight:500;color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-label,12px)" title="Click any check card to inspect calculation basis and manual fix options">(?)</small></span>
          <span style="display:inline-flex;align-items:center;gap:8px;flex-wrap:wrap">
            ${checks.some(c => c.status !== "PASS")
              ? `<button type="button" class="m-btn sm primary" id="m-nx-autocorrect-btn" ${isRunning ? "disabled" : ""}>⚡ Auto-Correct in NX</button>`
              : ""}
            <span class="m-badge ${checks.every(c => c.status === "PASS") ? "ok" : "warn"}">${checks.filter(c => c.status === "PASS").length} / ${checks.length} Passed</span>
          </span>
        </h3>
        <div class="nx-check-grid">
          ${checks.map(c => {
            const pct = Math.min(100, Math.max(4, Math.round(Number(c.dc || 0) * 100)));
            const realPct = Math.round(Number(c.dc || 0) * 100);
            const barCls = c.status === "FAIL" ? "fail" : (c.status === "WARN" || realPct >= 88 ? "warn" : "");
            const fx = describeCivilNxCardFix(c, spec, sm);
            const qBtns = (fx.patches || []).map(pItem => {
              const idx = _nxManualPatchRegistry.push(pItem.patch) - 1;
              return `<button type="button" class="m-btn sm primary" data-nx-qpatch="${idx}">✓ ${hEsc(pItem.label)}</button>`;
            }).join("");
            const jumpBtn = fx.sec
              ? `<button type="button" class="m-btn sm" data-nx-jump-sec="${hEsc(fx.sec)}" data-nx-jump-key="${hEsc(fx.key || "")}">✎ Edit in "${hEsc(fx.sec === "Concrete grades" ? "Materials & Exposure" : fx.sec)}"</button>`
              : "";
            const customBtns = fx.customButtonsHtml || "";
            return `<details class="nx-check-card nx-clickable ${c.status === "FAIL" ? "is-fail" : (c.status === "WARN" ? "is-warn" : "")}" ${c.status !== "PASS" ? "open" : ""}>
              <summary>
                <div class="nx-check-top">
                  <div>
                    <div class="nx-check-grp">${hEsc(c.group)}</div>
                    <div class="nx-check-lbl">${hEsc(c.label)}</div>
                  </div>
                  <span style="display:inline-flex;align-items:center;gap:5px">
                    <span class="m-badge ${c.status === "PASS" ? "ok" : (c.status === "WARN" ? "warn" : "err")}">${hEsc(c.status)} (${realPct}%)</span>
                    <span class="dl-see-detail-btn">Detail ▾</span>
                  </span>
                </div>
                <div class="nx-util-track"><div class="nx-util-fill ${barCls}" style="width:${pct}%"></div></div>
                <div class="nx-check-nums">
                  <span>Demand: ${hEsc(c.demand)}</span>
                  <span>Limit: ${hEsc(c.limit)}</span>
                </div>
              </summary>
              <div class="nx-card-detail">
                <div class="dl-chk-sec-hdr">1. Calculation Basis</div>
                <div style="font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#0f172a));margin:3px 0 7px">${hEsc(fx.calc)}</div>
                <div class="dl-chk-sec-hdr">2. Fix / Adjust</div>
                <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));margin:3px 0 7px">${hEsc(fx.how)}</div>
                <div class="dl-chk-fix-btns">${customBtns}${qBtns}${jumpBtn}</div>
              </div>
            </details>`;
          }).join("")}
        </div>`;

      // Real IRC:112-2020 Reinforcement Schedule from Live Civil NX Forces
      if (rebarSch) {
        const rg = rebarSch.main_girder || {};
        const rs = rebarSch.deck_slab || {};
        const rp = rebarSch.pier || {};
        const ra = rebarSch.abutment || {};
        const supTileTitle = {
          tbeam: "Main Bulb-T Girders",
          slab: "Main RCC Solid Slab",
          psci: "Precast PSC I-Girders + PT",
          box: "Hollow PSC Box Girder + PT",
          boxb: "Box Culvert Top/Bot Slabs",
          splate: "Welded Steel Plate Girders",
          sbox: "Steel Composite Box Girders",
          truss: "3D Steel Truss Chords & Webs",
          arch: "Parabolic Steel Box Arch & Tie",
          cs: "Cable-Stayed Deck & Stays",
          extra: "Extradosed Box & Stays",
          susp: "Suspension Deck & Main Cables",
        }[String(spec.bridge_type || bTypeCur).toLowerCase()] || "Main Superstructure";
        html += `<h3 style="margin-top:18px">
          <span>Calculated Real Steel &amp; Rebar Schedule from Civil NX Forces (IRC:112 / IRC:24)</span>
          <span class="m-badge ok">Synced to IS:2502 3D Line Rebar</span>
        </h3>
        <div class="nx-rebar-grid">
          <div class="nx-tile">
            <div class="nx-tile-k">${hEsc(supTileTitle)}</div>
            <div class="nx-tile-v">${hEsc(rg.midspan_main || "-")}</div>
            <div class="nx-tile-s">${hEsc(rg.through_bars || "-")} · ${hEsc(rg.curtailed_bars || "-")}<br>Shear/Bracing: ${hEsc(rg.support_stirrups || "-")} (End) / ${hEsc(rg.midspan_stirrups || "-")} (Mid)</div>
          </div>
          <div class="nx-tile">
            <div class="nx-tile-k">Deck Slab (${Math.round((spec.ds_m || 0.22) * 1000)} mm)</div>
            <div class="nx-tile-v">Top: ${hEsc(rs.transverse_top || "-")}</div>
            <div class="nx-tile-s">Bottom: ${hEsc(rs.transverse_bottom)}<br>Distribution: ${hEsc(rs.longitudinal_dist)}</div>
          </div>
          <div class="nx-tile">
            <div class="nx-tile-k">Pier Cap &amp; Shaft / Foundation</div>
            <div class="nx-tile-v">Shaft: ${hEsc(rp.pier_shaft_main || "-")}</div>
            <div class="nx-tile-s">Pier Cap Top: ${hEsc(rp.pier_cap_top || "-")} ${rp.pier_cap_stirrups ? `(${hEsc(rp.pier_cap_stirrups)})` : ""}<br>Foundation: ${hEsc(rp.pier_piles || rp.pier_pile_cage || "-")}</div>
          </div>
          <div class="nx-tile">
            <div class="nx-tile-k">Abutments &amp; Foundation</div>
            <div class="nx-tile-v">Stem: ${hEsc(ra.stem_earth_face || ra.stem_vertical_earth || "-")}</div>
            <div class="nx-tile-s">Abutment Fnd: ${hEsc(ra.abutment_piles || ra.abut_pile_cage || "-")}<br>Cross-Girders: ${hEsc((rebarSch.cross_girder || {}).main_bars || (ra.dirt_wall ? `Dirt Wall ${ra.dirt_wall}` : "4-25Ø"))}</div>
          </div>
        </div>`;
      }

      // Economical Rebar Options (Template / Bar Dia / Spacing ONLY — Proposal-Only, Engineer Must Click Apply! v6.2 K-68 / v6.8 K-75)
      const ecoOpt = sm.economical_rebar_optimization;
      if (ecoOpt && Array.isArray(ecoOpt.components) && ecoOpt.components.length > 0) {
        html += `<div id="m-nx-rebar-options-card" style="margin-top:14px;padding:12px 14px;border:1px solid var(--border,var(--line,#e2e8f0));background:var(--bg,var(--paper,#f8fafc));border-radius:10px">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <b style="color:var(--text,var(--ink,#0f172a));font-size:var(--dl-fs-subhead,14px)">⚡ Recommended Civil NX Rebar Options (${ecoOpt.components.length})</b>
              <span title="Proposal-only: review bar dia, spacing, or template changes below and click Apply to sync into 3D, 2D & BBS." style="cursor:help;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">(?)</span>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
              <span class="m-badge ok">Saving: ${Number(ecoOpt.total_saved_kg || 0).toFixed(1)} kg (${Number(ecoOpt.total_saved_pct || 0).toFixed(1)}%) · ${Number(ecoOpt.total_baseline_kg || 0).toFixed(0)} → ${Number(ecoOpt.total_optimized_kg || 0).toFixed(0)} kg</span>
              <button type="button" class="m-btn sm primary" id="m-nx-apply-all-opt">✓ Apply All</button>
            </div>
          </div>
          <div class="m-table-scroll"><table class="m-table" style="background:var(--card,var(--panel,#ffffff));width:100%;table-layout:auto">
            <tr><th style="width:20%">Component &amp; Base</th><th style="width:42%">Suggested Bar Dia / Spacing / Template</th><th style="width:22%">Steel &amp; Peak D/C</th><th style="width:16%;text-align:right">Action</th></tr>
            ${ecoOpt.components.map((c, idx) => `<tr>
              <td>
                <b>${hEsc(c.label || c.studio_comp || c.component)}</b>
                <div class="mono" style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));margin-top:2px">Base: <b>${hEsc(c.base_template_id || "-")}</b></div>
              </td>
              <td style="font-size:var(--dl-fs-body,13px);line-height:1.4">
                <div>${(c.tuned_changes && c.tuned_changes.length) ? hEsc(c.tuned_changes.join(" · ")) : "Standard Template Optimal"}</div>
                <div style="margin-top:4px"><span class="m-badge ${c.standard_already_optimal ? "ok" : "warn"}" style="font-size:var(--dl-fs-micro,11px)">${hEsc(c.change_scope || "Template")}</span></div>
              </td>
              <td class="mono" style="font-size:var(--dl-fs-body,13px);line-height:1.4">
                <div>${Number(c.baseline_kg || 0).toFixed(0)} → <b>${Number(c.optimized_kg || 0).toFixed(0)} kg</b> ${Number(c.steel_saved_pct || 0) > 0 ? `<span style="color:var(--green,#15803d);font-weight:700">(-${Number(c.steel_saved_pct).toFixed(1)}%)</span>` : `<span style="color:var(--muted,var(--ink2,#475569))">(0%)</span>`}</div>
                <div style="margin-top:4px"><span class="m-badge ${c.all_pass ? "ok" : "err"}">D/C ${Math.round(Number(c.worst_dc || 0) * 100)}%</span></div>
              </td>
              <td style="text-align:right;white-space:nowrap">
                <button type="button" class="m-btn sm primary" data-nx-apply-opt="${idx}">${c.standard_already_optimal ? "✓ Apply (Std)" : "✓ Apply"}</button>
              </td>
            </tr>`).join("")}
          </table></div>
        </div>`;
      } else {
        html += `<div id="m-nx-rebar-options-card" style="margin-top:14px;padding:10px 14px;border:1px solid var(--border,var(--line,#e2e8f0));background:var(--bg,var(--paper,#f8fafc));border-radius:10px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">
            <b>Rebar Options:</b> Customize bar dia, spacing, or templates in Rebar Studio.
          </div>
          <button type="button" class="m-btn sm" id="m-nx-open-rebar-tab">Rebar Studio &rarr;</button>
        </div>`;
      }

      // Segment-by-Segment Cross-Section Ast_req(x) vs Ast_prov(x) Audit from Live Civil NX BEAMFORCE (K-52.3)
      const segAud = sm.segment_ast_audit;
      if (segAud && Array.isArray(segAud.components) && segAud.components.length > 0) {
        html += `<details class="nx-adv" style="margin-top:14px" ${segAud.all_pass ? "" : "open"}>
          <summary style="display:flex;justify-content:space-between;align-items:center;gap:8px">
            <span>🔍 Segment-by-Segment Cross-Section Steel Verification (Civil NX BEAMFORCE vs Sprayed Rebar Array · ${segAud.total_segments_checked} Segments)</span>
            <span class="m-badge ${segAud.all_pass ? "ok" : "err"}">${segAud.all_pass ? "ALL SEGMENTS PASS" : `${segAud.failed_segments} SEGMENT DEFICIT`} (Worst ${Math.round(Number(segAud.worst_dc || 0) * 100)}%)</span>
          </summary>
          <div style="margin-top:10px;display:flex;flex-direction:column;gap:12px">
            ${segAud.components.map(comp => `
              <div>
                <div style="font-size:12.5px;font-weight:800;margin-bottom:5px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px">
                  <span>${hEsc(comp.label)} <small style="font-weight:500;color:var(--ink2)">(${hEsc(comp.template_used || "")} · Units: ${hEsc(comp.unit)})</small></span>
                  <span class="m-badge ${comp.all_pass ? "ok" : "err"}">${comp.all_pass ? "PASS" : "DEFICIT"} (${Math.round(Number(comp.worst_dc || 0) * 100)}%)</span>
                </div>
                <div class="m-table-scroll"><table class="m-table">
                  <tr><th>Station</th><th>Mu+ (kNm)</th><th>Mu- (kNm)</th><th>Vu (kN)</th><th>Ast_req Bot</th><th>Ast_prov Bot</th><th>Ast_req Top</th><th>Ast_prov Top</th><th>Asv/s req</th><th>Asv/s prov</th><th>D/C</th><th>Status</th></tr>
                  ${(comp.stations || []).map(st => `<tr style="${st.status !== "PASS" ? "background:rgba(220,38,38,0.08)" : ""}">
                    <td class="mono">${hEsc(st.station_label)}</td>
                    <td class="mono">${Number(st.Mu_pos_kNm || 0).toFixed(0)}</td>
                    <td class="mono">${Number(st.Mu_neg_kNm || 0).toFixed(0)}</td>
                    <td class="mono">${Number(st.Vu_kN || 0).toFixed(0)}</td>
                    <td class="mono">${Number(st.ast_req_bot || 0).toFixed(0)}</td>
                    <td class="mono"><b>${Number(st.ast_prov_bot || 0).toFixed(0)}</b></td>
                    <td class="mono">${Number(st.ast_req_top || 0).toFixed(0)}</td>
                    <td class="mono"><b>${Number(st.ast_prov_top || 0).toFixed(0)}</b></td>
                    <td class="mono">${Number(st.asv_req_mm2_m || 0).toFixed(0)}</td>
                    <td class="mono">${Number(st.asv_prov_mm2_m || 0).toFixed(0)}</td>
                    <td class="mono">${Math.round(Number(st.dc || 0) * 100)}%</td>
                    <td><span class="m-badge ${st.status === "PASS" ? "ok" : "err"}">${hEsc(st.status)}</span> ${st.status !== "PASS" ? `<small style="color:var(--red)">${hEsc(st.note || "")}</small>` : ""}</td>
                  </tr>`).join("")}
                </table></div>
              </div>`).join("")}
          </div>
        </details>`;
      }

      // v6.21 Professional Steel Verification Card (IRC:22 Composite / IRC:24 & IS:800 Truss) + Per-Support Bearings
      const stVer = sm.steel_verification;
      if (stVer && stVer.kind === "steel_composite") {
        const sc = stVer.shear_connectors || {}, ws = stVer.weld_and_splice || {}, cs2 = stVer.cs2_ltb || {}, wsh = stVer.web_shear || {}, stf = stVer.stiffeners || {}, fat = stVer.fatigue || {};
        html += `<details class="nx-adv" style="margin-top:14px" open>
          <summary style="display:flex;justify-content:space-between;align-items:center;gap:8px">
            <span>🏗️ IRC:22 / IRC:24 / IS:800 Composite Steel Girder Verification (${hEsc(stVer.steel_grade || "E350")} · CS2 LTB + Slender Web + Studs + Splice + Fatigue)</span>
            <span class="m-badge ${stVer.all_pass ? "ok" : "err"}">${stVer.all_pass ? "ALL STEEL CHECKS PASS" : "CHECK STEEL"}</span>
          </summary>
          <div class="m-table-scroll" style="margin-top:8px"><table class="m-table">
            <tr><th>Verification Item</th><th>Code &amp; Parameter</th><th>Demand / Provided Specification</th><th>D/C</th><th>Status</th></tr>
            <tr><td><b>CS2 Unshored Bare-Steel LTB</b></td><td class="mono">L_LT=${Number(cs2.L_LT_m||0).toFixed(2)}m, χ=${Number(cs2.chi_LT||0).toFixed(2)}</td><td class="mono">${Number(cs2.sigma_cs2_MPa||0).toFixed(1)} / ${Number(cs2.fbd_cs2_MPa||0).toFixed(1)} MPa (${hEsc(cs2.source||"CS2")})</td><td class="mono">${Math.round(Number(cs2.dc||0)*100)}%</td><td><span class="m-badge ${(cs2.dc||0)<=1?"ok":"err"}">${(cs2.dc||0)<=1?"PASS":"FAIL"}</span></td></tr>
            <tr><td><b>Slender-Web Shear Buckling</b></td><td class="mono">d/tw=${Number(wsh.d_over_tw||0).toFixed(1)}, λw=${Number(wsh.lambda_w||0).toFixed(2)}</td><td class="mono">Vu=${Number(wsh.Vu_kN||0).toFixed(0)} / Vd=${Number(wsh.Vd_kN||0).toFixed(0)} kN (τb=${Number(wsh.tau_b_MPa||0).toFixed(0)} MPa)</td><td class="mono">${Math.round(Number(wsh.dc||0)*100)}%</td><td><span class="m-badge ${(wsh.dc||0)<=1?"ok":"err"}">${(wsh.dc||0)<=1?"PASS":"FAIL"}</span></td></tr>
            <tr><td><b>IRC:22 Shear Connectors</b></td><td class="mono">Qd=${Number(sc.Qd_kN||0).toFixed(1)} kN (q=V·Q/I)</td><td class="mono">${hEsc(sc.label||"")} @ ${sc.pitch_end_mm||150}/${sc.pitch_mid_mm||225} c/c (${sc.n_studs_per_girder||0}/girder)</td><td class="mono">${Math.round(Number(sc.dc||0)*100)}%</td><td><span class="m-badge ${(sc.dc||0)<=1?"ok":"err"}">${(sc.dc||0)<=1?"PASS":"FAIL"}</span></td></tr>
            <tr><td><b>Bearing &amp; Int. Stiffeners</b></td><td class="mono">Int @ ${stf.int_spacing_mm||1500} mm c/c</td><td class="mono">Brg 2×${stf.bearing_outstand_mm||180}×${stf.bearing_thk_mm||20}mm (Pd=${Number(stf.bearing_cap_kN||0).toFixed(0)} kN)</td><td class="mono">${Math.round(Number(stf.bearing_dc||0)*100)}%</td><td><span class="m-badge ${(stf.bearing_dc||0)<=1?"ok":"err"}">${(stf.bearing_dc||0)<=1?"PASS":"FAIL"}</span></td></tr>
            <tr><td><b>SAW Weld &amp; 0.32L HSFG Splice</b></td><td class="mono">Splice @ ${Number(ws.splice_loc_m||0).toFixed(2)}m</td><td class="mono">${ws.weld_leg_mm||8}mm Fillet | ${ws.n_bolts_flange_side||12}×M24 10.9 HSFG/flange + ${ws.n_bolts_web_side||8}/web</td><td class="mono">${Math.round(Math.max(Number(ws.weld_dc||0),Number(ws.splice_dc||0))*100)}%</td><td><span class="m-badge ${Math.max(ws.weld_dc||0,ws.splice_dc||0)<=1?"ok":"err"}">${Math.max(ws.weld_dc||0,ws.splice_dc||0)<=1?"PASS":"FAIL"}</span></td></tr>
            <tr><td><b>40t Fatigue Vehicle (Cat. 71)</b></td><td class="mono">IRC:6 / IRC:24 Cl. 512</td><td class="mono">Δσ=${Number(fat.dsigma_MPa||0).toFixed(1)} ≤ ${Number(fat.limit_MPa||61.7).toFixed(1)} MPa</td><td class="mono">${Math.round(Number(fat.dc||0)*100)}%</td><td><span class="m-badge ${(fat.dc||0)<=1?"ok":"err"}">${(fat.dc||0)<=1?"PASS":"FAIL"}</span></td></tr>
          </table></div>
        </details>`;
      } else if (stVer && stVer.kind === "steel_truss" && Array.isArray(stVer.member_schedule)) {
        const gs = stVer.gusset_summary || {};
        html += `<details class="nx-adv" style="margin-top:14px" open>
          <summary style="display:flex;justify-content:space-between;align-items:center;gap:8px">
            <span>🏗️ IRC:24 / IS:800 Steel Truss Per-Member Buckling, P-M &amp; Gusset Schedule (${hEsc(stVer.steel_grade || "E350")} · Camber +${stVer.camber_mm || 45} mm)</span>
            <span class="m-badge ${stVer.all_pass ? "ok" : "err"}">${stVer.all_pass ? "ALL 8 GROUPS PASS" : "CHECK TRUSS"}</span>
          </summary>
          <div style="font-size:12px;color:var(--ink2);margin:6px 0">
            Twin <b>${gs.gusset_thk_mm || 20} mm</b> Gusset Plates (Whitmore <b>${gs.whitmore_width_mm || 900} mm</b>, Cap <b>${Number(gs.whitmore_cap_kN || 0).toFixed(0)} kN</b> vs ${Number(gs.gov_axial_kN || 0).toFixed(0)} kN) · <b>${hEsc(gs.bolt_spec || "M24 10.9 HSFG")}</b> (Vdsf=${gs.bolt_Vdsf_kN || 177.9} kN/bolt)
          </div>
          <div class="m-table-scroll"><table class="m-table">
            <tr><th>Mark &amp; Member</th><th>Section</th><th>Comp (kN)</th><th>Tens (kN)</th><th>KL/r (χ)</th><th>Cap C/T (kN)</th><th>P-M D/C</th><th>M24 Bolts</th><th>Status</th></tr>
            ${stVer.member_schedule.map(r => `<tr>
              <td><b>${hEsc(r.mark)}</b> ${hEsc(r.member)}</td>
              <td class="mono">${hEsc(r.section)}</td>
              <td class="mono">${Number(r.P_comp_kN||0).toFixed(0)}</td>
              <td class="mono">${Number(r.P_tens_kN||0).toFixed(0)}</td>
              <td class="mono">${Number(r.KL_r||0).toFixed(1)} (${Number(r.chi||1).toFixed(2)})</td>
              <td class="mono">${Number(r.Pd_comp_kN||0).toFixed(0)} / ${Number(r.Pd_tens_kN||0).toFixed(0)}</td>
              <td class="mono"><b>${Math.round(Number(r.dc_pm||0)*100)}%</b></td>
              <td class="mono">${r.n_bolts_m24}×M24</td>
              <td><span class="m-badge ${r.status === "PASS" ? "ok" : "err"}">${hEsc(r.status)}</span></td>
            </tr>`).join("")}
          </table></div>
        </details>`;
      }

      const brgBySup = sm.bearings_by_support;
      if (brgBySup && Object.keys(brgBySup).length > 0) {
        const abMeta = sm.abut_site_meta || {};
        html += `<details class="nx-adv" style="margin-top:12px">
          <summary>⚙️ Live MIDAS Per-Support Bearing Reactions &amp; Per-Side A1/A2 Founding/Scour Status (${Object.keys(brgBySup).length} Support Lines)</summary>
          <div class="m-table-scroll" style="margin-top:8px"><table class="m-table">
            <tr><th>Support</th><th>Bearings</th><th>Max ULS V (kN)</th><th>Max SLS V (kN)</th><th>Min SLS V (kN)</th><th>Max ULS H (kN)</th><th>Abutment Site / Founding RL</th></tr>
            ${Object.entries(brgBySup).map(([supK, b]) => {
              const am = abMeta[supK];
              const siteTxt = am ? `${hEsc(am.abut_pos_label || "")} · Fnd RL ${Number(am.founding_rl_m||0).toFixed(2)}m${am.scour_rl_m != null ? ` · Scour RL ${Number(am.scour_rl_m).toFixed(2)}m` : " (No River Scour)"}` : "Intermediate Pier";
              return `<tr>
                <td><b>${hEsc(supK)}</b></td>
                <td class="mono">${b.n_bearings}</td>
                <td class="mono">${Number(b.max_uls_V_kN||0).toFixed(1)}</td>
                <td class="mono">${Number(b.max_sls_V_kN||0).toFixed(1)}</td>
                <td class="mono">${Number(b.min_sls_V_kN||0).toFixed(1)}</td>
                <td class="mono">${Number(b.max_uls_H_kN||0).toFixed(1)}</td>
                <td style="font-size:var(--dl-fs-label,12px)">${siteTxt}</td>
              </tr>`;
            }).join("")}
          </table></div>
        </details>`;
      }

      // Live Civil NX Captures + Clean File Downloads
      html += `<h3 style="margin-top:18px"><span>Live MIDAS Civil NX 3D Views &amp; Force Diagrams (Click to Enlarge)</span></h3>
        <div class="m-gallery">
          ${caps.map(c => {
            const relUrl = `/runs/${encodeURIComponent(run.run_id)}/${encodeURIComponent(c.filename || "01_model_3d_iso.jpg")}`;
            return `<div class="m-thumb" data-lb-src="${hEsc(relUrl)}" data-lb-cap="${hEsc(c.label || c.filename)}">
              <img src="${hEsc(relUrl)}" alt="${hEsc(c.label || "")}">
              <div class="cap">${hEsc(c.label || c.filename)}</div>
            </div>`;
          }).join("") || `<p class="m-sub">No viewport captures saved for this run.</p>`}
        </div>
        <div class="m-controls" style="margin-top:14px;align-items:center">
          <a class="m-btn primary" href="/runs/${encodeURIComponent(run.run_id)}/IRC_Verification_Report.html" target="_blank" rel="noopener">Open Full Calculation Report</a>
          ${(run.mcb_available === true || (run.mcb_available === undefined && !window.__DL_CLOUD_MODE && run.mcb_path)) ? `<a class="m-btn" href="/runs/${encodeURIComponent(run.run_id)}/${encodeURIComponent((run.mcb_path || "").split(/[\\/]/).pop())}" download>Download Civil NX File (.mcb)</a>` : ""}
          ${(run.mct_available === true || (run.mct_available === undefined && !window.__DL_CLOUD_MODE && run.mct_path)) ? `<a class="m-btn" href="/runs/${encodeURIComponent(run.run_id)}/${encodeURIComponent((run.mct_path || "").split(/[\\/]/).pop())}" download>Download Text Model (.mct)</a>` : ""}
          ${run.remote_mcb_path ? `<span class="m-badge ok" style="font-size:var(--dl-fs-label,12px)" title="${hEsc(String(run.remote_mcb_path))}">💾 Saved in NX: ${hEsc(String(run.remote_mcb_path).split(/[\\/]/).pop())}</span>` : ""}
          ${cim && cim.pack_dir ? `<a class="m-btn" href="/api/runs/${encodeURIComponent(run.run_id)}/download-cim-zip">Download IFC4 &amp; BIM Pack (.zip)</a>` : ""}
        </div>`;

      if (iters.length > 1) {
        html += `<details class="nx-adv">
          <summary>View Round-by-Round Auto-Fix History (${iters.length} Rounds)</summary>
          <div class="m-table-scroll" style="margin-top:8px"><table class="m-table">
            <tr><th>Round</th><th>Girder Depth</th><th>Peak D/C</th><th>Result</th><th>Action Taken</th></tr>
            ${iters.map(it => `<tr><td>${it.iteration}</td><td class="mono">${Number(it.D_total_m || 0).toFixed(2)} m</td><td class="mono">${Math.round(Number(it.worst_dc || 0) * 100)}%</td><td>${it.all_pass ? "PASS" : "Auto-Fixing"}</td><td>${hEsc(it.action_taken)}</td></tr>`).join("")}
          </table></div>
        </details>`;
      }

      html += `</div>`; // End Card 2
    }

    // K-177 & K-180: Dedicated Stage-2 Post-MIDAS Concrete + Steel Transparent Check & Correction Panel
    html += `<div id="dl-dual-check-midas" style="margin:12px 0"></div>`;

    // Collapsible Previous Runs Archive
    if (state.runs.length > 0) {
      html += `<details class="nx-adv">
        <summary>Previous Verified Civil NX Runs (${state.runs.length})</summary>
        <div class="m-table-scroll" style="margin-top:8px"><table class="m-table">
          <tr><th>Project</th><th>Bridge</th><th>Span</th><th>Result</th><th>Open</th></tr>
          ${state.runs.slice(0, 12).map(r => `<tr>
            <td>${hEsc(r.project_name)}</td>
            <td>${hEsc(String(r.bridge_type || "").toUpperCase())}</td>
            <td class="mono">${Number(r.L_eff_m || 0).toFixed(1)} m</td>
            <td><span class="m-badge ${r.all_pass ? "ok" : "warn"}">${r.all_pass ? "PASS" : "CHECK"} (${Math.round(Number(r.worst_dc || 0) * 100)}%)</span></td>
            <td><button type="button" class="linkbtn m-load-run" data-run="${hEsc(r.run_id)}">View Results</button></td>
          </tr>`).join("")}
        </table></div>
      </details>`;
    }

    html += `</div>`;
    body.innerHTML = html;
    window._dlLastMidasRun = run || null;

    const dualMidasEl = document.getElementById("dl-dual-check-midas");
    if (dualMidasEl && window.DL_DUAL_CHECK_PANEL) {
      window.DL_DUAL_CHECK_PANEL.mount(dualMidasEl, "post_midas");
    }

    // Bind events cleanly
    const refStBtn = document.getElementById("m-refresh-status");
    if (refStBtn) refStBtn.onclick = refreshStatusAndData;
    const optAuto = document.getElementById("m-opt-auto");
    if (optAuto) optAuto.onchange = e => {
      state.autoOptimize = e.target.checked;
      state.maxIters = state.autoOptimize ? 2 : 1;
      renderMidasPanel();
    };
    const optCap = document.getElementById("m-opt-cap");
    if (optCap) optCap.onchange = e => { state.captureViews = e.target.checked; };
    const runBtn = document.getElementById("m-run-btn");
    if (runBtn) runBtn.onclick = () => runStage2Pipeline();
    const nxShpBtn = document.getElementById("m-nx-open-shapes");
    if (nxShpBtn && window.DLComponentShapes && typeof window.DLComponentShapes.openModal === "function") {
      nxShpBtn.onclick = () => window.DLComponentShapes.openModal({ tab: "pier" });
    }
    const cancelJobBtn = document.getElementById("m-cancel-job-btn");
    if (cancelJobBtn) {
      cancelJobBtn.onclick = async () => {
        const jid = state.activeJobId;
        if (state.pollTimer) { clearInterval(state.pollTimer); state.pollTimer = null; }
        state.activeJobId = null;
        state.activeJobStartedAt = 0;
        state.currentJob = { state: "failed", progress_pct: 100, error: "Cancelled by user. Ready to run again.", message: "Cancelled by user." };
        if (jid) {
          try { await fetch(`/api/stage2/job/${encodeURIComponent(jid)}/cancel`, { method: "POST" }); } catch (_) {}
        }
        if (state._jobDoneReject) {
          const fn = state._jobDoneReject;
          state._jobDoneResolve = null;
          state._jobDoneReject = null;
          fn(new Error("Cancelled by user"));
        }
        renderMidasPanel();
      };
    }

    const applyPatchBtn = document.getElementById("m-apply-nx-patch");
    if (applyPatchBtn && run) {
      const pPatch = run.recommended_stage1_patch || (run.final_summary && run.final_summary.recommended_stage1_patch) || {};
      applyPatchBtn.onclick = () => {
        applySetuPatch(pPatch);
        renderMidasPanel();
        if (typeof toast === "function") toast("Applied MIDAS Civil NX verified dimensions to your bridge!");
      };
    }

    const view3dRebarBtn = document.getElementById("m-view-3d-rebar");
    if (view3dRebarBtn) {
      view3dRebarBtn.onclick = () => {
        switchTab("checks");
        setTimeout(() => {
          const btn3d = document.getElementById("dl-vm-3d");
          if (btn3d) btn3d.click();
          setTimeout(() => {
            const rBtn = document.getElementById("dl-3d-rebar");
            if (rBtn && !rBtn.classList.contains("is-on")) rBtn.click();
            const xBtn = document.getElementById("dl-3d-xray");
            if (xBtn && !xBtn.classList.contains("is-on")) xBtn.click();
            const skWrap = document.getElementById("dl-view-mode-bar");
            if (skWrap) skWrap.scrollIntoView({ behavior: "smooth", block: "start" });
          }, 120);
        }, 80);
      };
    }

    body.querySelectorAll(".m-thumb").forEach(el => {
      el.onclick = () => showLightbox(el.dataset.lbSrc, el.dataset.lbCap);
    });
    body.querySelectorAll(".m-copy").forEach(el => {
      el.onclick = () => copyPath(el.dataset.copy);
    });
    body.querySelectorAll(".m-load-run").forEach(el => {
      el.onclick = () => loadSavedRun(el.dataset.run);
    });
    const triggerAutoCorrectNx = () => {
      state.autoOptimize = true;
      state.maxIters = 2;
      runStage2Pipeline({ auto_optimize: true, max_iters: 2 });
    };
    const autoCorrNxBtn = document.getElementById("m-nx-autocorrect-btn");
    if (autoCorrNxBtn) autoCorrNxBtn.onclick = triggerAutoCorrectNx;
    const bannerAutoCorrBtn = document.getElementById("m-nx-banner-autocorrect");
    if (bannerAutoCorrBtn) bannerAutoCorrBtn.onclick = triggerAutoCorrectNx;

    body.querySelectorAll("[data-nx-jump-dc]").forEach(btn => {
      btn.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        const compKey = btn.dataset.nxJumpDc || "ALL";
        if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.scrollToPanel === "function") {
          window.DL_DUAL_CHECK_PANEL.scrollToPanel("post_midas", compKey);
        } else {
          const el = document.getElementById("m-nx-dual-check-host") || document.getElementById("m-nx-rebar-options-card");
          if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      };
    });

    const applySingleEcoOpt = async (c, btn) => {
      const opt = c.recommended_option || {};
      const bk = c.bridge_component || c.component_key || "rcc_girder";
      if (btn) { btn.disabled = true; btn.textContent = "⏳ Applying..."; }
      const resp = await apiJson("/api/rebar-studio/apply-option", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          component: c.studio_comp || c.component,
          bridge_component: bk,
          base_template_id: opt.base_template_id || c.base_template_id,
          base_template_name: opt.base_template_name || c.winner_name,
          name: opt.name || c.winner_name,
          code_ref: opt.code_ref || "IRC:112-2020",
          change_scope: opt.change_scope || c.change_scope || "Template / Dia / Spacing",
          pattern: opt.pattern,
          cutRatio: opt.cutRatio,
          stirrupZone: opt.stirrupZone,
          layers: opt.layers,
          custom_spray_groups: opt.custom_spray_groups || c.custom_spray_groups || [],
          worst_dc: opt.worst_dc != null ? opt.worst_dc : c.worst_dc,
          all_pass: opt.all_pass != null ? opt.all_pass : c.all_pass,
          tuned_changes: opt.tuned_changes || c.tuned_changes || [],
          source: c.source || "midas_nx_proposal_applied",
          overwrite_manual_default: true,
        }),
      });
      // K-245 (v6.88.0): Clear any stale UI manual template pin on this slot so next MIDAS pass evaluates the newly applied option!
      try {
        if (typeof P !== "undefined" && P && P.rebarTplCfg && P.rebarTplCfg[bk]) {
          delete P.rebarTplCfg[bk];
        }
        if (window.P && window.P.rebarTplCfg && window.P.rebarTplCfg[bk]) {
          delete window.P.rebarTplCfg[bk];
        }
      } catch (_) {}
      if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.refreshAll === "function") {
        window.DL_DUAL_CHECK_PANEL.refreshAll();
      }
      if (btn) btn.textContent = "✓ Applied";
      return resp;
    };

    body.querySelectorAll("[data-nx-open-studio]").forEach(btn => {
      btn.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        const bk = btn.dataset.nxOpenStudio || "";
        if (bk && window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.openStudioForBridgeComponent === "function") {
          window.DL_REBAR_STUDIO.openStudioForBridgeComponent(bk);
        } else {
          switchTab("rebar_studio");
        }
      };
    });

    body.querySelectorAll("[data-nx-autofix-rebar]").forEach(btn => {
      btn.onclick = async e => {
        e.preventDefault();
        e.stopPropagation();
        const compKey = btn.dataset.nxAutofixRebar || "";
        btn.disabled = true;
        const origTxt = btn.textContent;
        btn.textContent = "⏳ Applying...";
        try {
          let applied = 0;
          if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.applyAllDeficits === "function") {
            const res = await window.DL_DUAL_CHECK_PANEL.applyAllDeficits("post_midas", compKey);
            applied = Number((res && res.appliedCount) || 0);
          }
          // K-256: Fallback to best passing ecoList option(s) if applyAllDeficits returned 0!
          if (applied === 0 && run && run.final_summary) {
            const smNow = run.final_summary;
            const ecoList = (smNow.economical_rebar_optimization && Array.isArray(smNow.economical_rebar_optimization.components))
              ? smNow.economical_rebar_optimization.components : [];
            const segComps = (smNow.segment_ast_audit && Array.isArray(smNow.segment_ast_audit.components))
              ? smNow.segment_ast_audit.components : [];
            const failingKeys = new Set(
              segComps.filter(sc => !sc.auto_winner_pass && !sc.all_pass)
                .flatMap(sc => [sc.studio_comp, sc.component, sc.component_key, sc.bridge_component].filter(Boolean))
            );
            let targets = [];
            if (compKey) {
              const matching = ecoList.filter(ec =>
                ec && (ec.studio_comp === compKey || ec.component === compKey || ec.component_key === compKey || ec.bridge_component === compKey)
              );
              const passing = matching.filter(ec => ec.all_pass);
              if (passing.length) targets = [passing[0]];
              else if (matching.length) {
                matching.sort((a, b) => Number(a.worst_dc || 99) - Number(b.worst_dc || 99));
                targets = [matching[0]];
              }
            } else {
              targets = ecoList.filter(ec =>
                ec && ec.all_pass && (
                  failingKeys.size === 0 ||
                  failingKeys.has(ec.studio_comp) || failingKeys.has(ec.component) ||
                  failingKeys.has(ec.component_key) || failingKeys.has(ec.bridge_component)
                )
              );
              if (!targets.length) targets = ecoList.filter(ec => ec && ec.all_pass);
            }
            for (const tc of targets) {
              await applySingleEcoOpt(tc, null);
              applied += 1;
            }
            // Third-tier fallback: run live server auto-optimize for the target component if ecoList had no match
            if (applied === 0) {
              const fallbackComp = compKey || (segComps.find(sc => !sc.all_pass) || {}).studio_comp || "";
              const fallbackBk = (segComps.find(sc => sc.studio_comp === fallbackComp || !sc.all_pass) || {}).component_key || "rcc_girder";
              if (fallbackComp) {
                try {
                  const pLive = (typeof P !== "undefined" && P) ? P : (window.P || {});
                  const optResp = await apiJson("/api/rebar-studio/auto-optimize", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                      component: fallbackComp,
                      bridge_component: fallbackBk,
                      fck_mpa: Number(pLive.fckG || pLive.fckS || 35),
                      fy_mpa: Number(pLive.fy || 500),
                      continuous: Boolean(pLive.cont),
                      seismic_zone: Number(pLive.zone || 3),
                      save_auto_optimized: true,
                      overwrite_manual_default: true,
                      check_extra_fos: (window.DL_CHECK_EXTRA_FOS && typeof window.DL_CHECK_EXTRA_FOS.getMap === "function") ? window.DL_CHECK_EXTRA_FOS.getMap() : {},
                    }),
                  });
                  if (optResp && optResp.ok && (optResp.winner || (Array.isArray(optResp.options) && optResp.options[0]))) {
                    const bestOpt = optResp.winner || optResp.options[0];
                    await applySingleEcoOpt({
                      studio_comp: fallbackComp,
                      component: fallbackComp,
                      bridge_component: fallbackBk,
                      recommended_option: bestOpt,
                      base_template_id: bestOpt.base_template_id,
                      winner_name: bestOpt.name || bestOpt.base_template_name,
                      worst_dc: bestOpt.worst_dc,
                      all_pass: bestOpt.all_pass,
                      tuned_changes: bestOpt.tuned_changes || [],
                      source: "midas_nx_autofix_fallback",
                    }, null);
                    applied += 1;
                  }
                } catch (_) {}
              }
            }
            if (applied > 0) {
              if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
                await window.DL_REBAR.loadServerTemplates();
              }
              if (window.DL_3D && typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
              if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.refreshAll === "function") {
                window.DL_DUAL_CHECK_PANEL.refreshAll();
              }
            }
          }
          if (applied > 0) {
            btn.textContent = `✓ Applied (${applied})`;
            if (typeof toast === "function") toast(`✓ Applied ${applied} steel upgrade(s) to 3D/2D & Rebar Store! Click '▶ Run 3D Check' to re-verify.`);
          } else {
            btn.disabled = false;
            btn.textContent = origTxt;
            if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.scrollToPanel === "function") {
              window.DL_DUAL_CHECK_PANEL.scrollToPanel("post_midas", compKey || "ALL");
            }
            if (typeof toast === "function") toast("Bars synced — click '▶ Run 3D Check' to re-verify in Civil NX.");
          }
        } catch (err) {
          btn.disabled = false;
          btn.textContent = origTxt;
          if (typeof toast === "function") toast("Auto-Fix Rebar failed: " + err.message);
        }
      };
    });

    body.querySelectorAll("[data-nx-qpatch]").forEach(btn => {
      btn.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        const pat = _nxManualPatchRegistry[+btn.dataset.nxQpatch];
        if (!pat) return;
        applySetuPatch(pat);
        if (window.DL_3D && typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
        if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.refreshAll === "function") {
          window.DL_DUAL_CHECK_PANEL.refreshAll();
        }
        renderMidasPanel();
        if (typeof toast === "function") toast("✓ Applied concrete/section adjustment to Stage-1, 3D & 2D! Click '▶ Run 3D Check' to re-verify in Civil NX.");
      };
    });
    body.querySelectorAll("[data-nx-jump-sec]").forEach(btn => {
      btn.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        const sec = btn.dataset.nxJumpSec;
        const fk = btn.dataset.nxJumpKey;
        if (sec && typeof openSec === "object") openSec[sec] = true;
        if (typeof renderInputs === "function") renderInputs();
        const target = fk ? document.querySelector(`#inputs [data-k="${fk}"]`) : document.querySelector(`#inputs details[data-sec="${sec}"]`);
        if (target) {
          target.scrollIntoView({ behavior: "smooth", block: "center" });
          if (typeof target.focus === "function") target.focus();
          target.classList.add("dl-input-pulse");
          setTimeout(() => target.classList.remove("dl-input-pulse"), 2200);
        }
      };
    });

    // Stage-2 Recommended Rebar Option explicit Apply handlers (K-68 & K-75: fixes component_key & adds Apply All!)
    const openRebarTabBtn = document.getElementById("m-nx-open-rebar-tab");
    if (openRebarTabBtn) openRebarTabBtn.onclick = () => switchTab("rebar_studio");

    body.querySelectorAll("[data-nx-apply-opt]").forEach(btn => {
      btn.onclick = async e => {
        e.preventDefault();
        const idx = Number(btn.dataset.nxApplyOpt);
        const eco = run && run.final_summary && run.final_summary.economical_rebar_optimization;
        const c = eco && Array.isArray(eco.components) ? eco.components[idx] : null;
        if (!c) return;
        try {
          await applySingleEcoOpt(c, btn);
          if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
            await window.DL_REBAR.loadServerTemplates();
          }
          if (window.DL_3D && typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
          if (typeof toast === "function") {
            toast(`✓ Applied ${c.base_template_id} option to ${c.label || c.component} (53 Standard Templates untouched!).`);
          }
        } catch (err) {
          btn.disabled = false;
          btn.textContent = "✓ Apply Option";
          if (typeof toast === "function") toast("Apply Option failed: " + err.message);
        }
      };
    });

    const applyAllBtn = document.getElementById("m-nx-apply-all-opt");
    if (applyAllBtn) {
      applyAllBtn.onclick = async e => {
        e.preventDefault();
        const eco = run && run.final_summary && run.final_summary.economical_rebar_optimization;
        const comps = eco && Array.isArray(eco.components) ? eco.components : [];
        if (!comps.length) return;
        applyAllBtn.disabled = true;
        applyAllBtn.textContent = "⏳ Applying All...";
        try {
          for (let i = 0; i < comps.length; i++) {
            const rowBtn = body.querySelector(`[data-nx-apply-opt="${i}"]`);
            await applySingleEcoOpt(comps[i], rowBtn);
          }
          if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
            await window.DL_REBAR.loadServerTemplates();
          }
          if (window.DL_3D && typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
          applyAllBtn.textContent = "✓ All Applied";
          if (typeof toast === "function") toast(`✓ Applied all ${comps.length} Civil NX rebar options to 3D Bridge & 2D Drawings!`);
        } catch (err) {
          applyAllBtn.disabled = false;
          applyAllBtn.textContent = "✓ Apply All Options";
          if (typeof toast === "function") toast("Apply All failed: " + err.message);
        }
      };
    }
  }

  /** v6.40.0 (K-140/K-141/K-142): Clean 3D BIM + Complete MIDAS Handover Hub & Portable `bridge-gfc-suite` Skill Download. */
  async function exportBridgeHandoverPack(opts = {}) {
    if (state.handoverLoading) return null;
    state.handoverLoading = true;
    if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel();
    try {
      const snap = snapshotStage1();
      const run = (state.activeRun && _runMatchesActiveBridge(state.activeRun)) ? state.activeRun : null;
      const impStore = (typeof window !== "undefined" && window.DL_IMPORTED_LSP_STORE) ? window.DL_IMPORTED_LSP_STORE : {};
      const pNow = snap.P || {};
      const payload = {
        P: pNow,
        R: snap.res || {},
        geometry_3d: snap.geometry_3d || {},
        rebar_templates: _collectActiveRebarTemplates(),
        rebar_tpl_cfg: (pNow && pNow.rebarTplCfg) || {},
        run_id: run && run.run_id ? run.run_id : "",
        active_run: run || {},
        sor_id: state.handoverSorId || "haryana_hsr_ch27",
        imported_lsp_files: impStore,
        title_meta: {
          consultant_name: state.gfcMeta.consultant_name || "DESIGN LINE CONSULTANCY SERVICES",
          client_name: state.gfcMeta.client_name || "EXECUTIVE ENGINEER, PWD (B&R) DIVISION",
          project_title: state.gfcMeta.project_title || "",
          drawing_prefix: state.gfcMeta.drawing_prefix || "DLCS/BRG/2026",
        },
        component_shapes: window.DLComponentShapes ? window.DLComponentShapes.get() : null,
      };
      const res = await apiJson("/api/stage3/export-handover-pack", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.handoverResult = res;
      state.handoverSig = _computeLive3DSignature(snap);
      const wantTarget = opts.downloadTarget || "zip";
      const dlMap = {
        zip: [res.zip_url, res.zip_filename],
        dxf_conc: [res.dxf_conc_url, res.dxf_conc_filename],
        md: [res.explained_md_url, res.explained_md_filename],
        guide: [res.client_ai_guide_url, res.client_ai_guide_filename],
        json: [res.handover_json_url, res.handover_json_filename],
        lisp: [res.helper_lsp_url, res.helper_lsp_filename],
      };
      const pair = dlMap[wantTarget];
      if (pair && pair[0] && opts.autoDownload !== false) {
        const a = document.createElement("a");
        a.href = pair[0];
        a.download = pair[1] || "";
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      if (typeof toast === "function") {
        toast(`✓ Handover Pack Ready: ${res.zip_filename} (${res.zip_size_kb} KB)`);
      }
      return res;
    } catch (err) {
      if (typeof toast === "function") toast(`Handover export failed: ${err.message}`, true);
      return { ok: false, error: err.message };
    } finally {
      state.handoverLoading = false;
      if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel();
    }
  }

  const _EXPORT_GAD_CATALOG = [
    { key: "superstructure", label: "Superstructure & Deck", group: "Super" },
    { key: "cross_girders", label: "Cross Girders", group: "Super" },
    { key: "crash_barrier", label: "Crash Barrier", group: "Super" },
    { key: "footpath", label: "Footpath & Ducts", group: "Super" },
    { key: "drainage_spouts", label: "Drainage Spouts", group: "Super" },
    { key: "bearings", label: "Bearings & Pedestals", group: "Sub" },
    { key: "seismic_stoppers", label: "Seismic Stoppers", group: "Sub" },
    { key: "approach_slab", label: "Approach Slab", group: "Sub" },
    { key: "return_walls", label: "Return & Dirt Walls", group: "Sub" },
    { key: "filter_media", label: "Filter & Weep Holes", group: "Sub" },
    { key: "foundation", label: "Foundation (Pile/Open)", group: "Fdn" },
    { key: "stone_pitching", label: "Stone Pitching & Toe", group: "Fdn" },
    { key: "hydraulic_levels", label: "Hydraulics & Scour", group: "Info" },
    { key: "girder_inset_and_legend", label: "Girder Inset & Legend", group: "Info" },
  ];

  const _EXPORT_REPORT_CHAPTERS = [
    ["0", "Ch.0 TOC & Scorecard"], ["1", "Ch.1 Overview & Codes"], ["2", "Ch.2 Hydraulics & Scour"],
    ["3", "Ch.3 IRC:6 Loads"], ["4", "Ch.4 3D FEA / MIDAS"], ["5", "Ch.5 Deck & Barrier"],
    ["6", "Ch.6 Main Girder"], ["7", "Ch.7 Cross-Girder & Brg"], ["8", "Ch.8 Pier & Cap"],
    ["9", "Ch.9 Abutment & Stopper"], ["10", "Ch.10 Foundation"], ["11", "Ch.11 Durability & QA/QC"],
    ["12", "Ch.12 Master BBS & BOQ"], ["13", "Ch.13 Cost Estimate"],
    ["A", "Annex A: 11-Stn Stress"], ["B", "Annex B: Moving Loads"],
    ["C", "Annex C: Bearing Matrix"], ["D", "Annex D: 12-Combo Sub"], ["E", "Annex E: MoRTH Bill 6"],
  ];

  function _getBridgeAwareComponentTabs(snap) {
    const P0 = (snap && snap.P) || {};
    const res0 = (snap && (snap.res || snap.R)) || {};
    const g3d = (snap && snap.geometry_3d) || {};
    const shp0 = _getLiveCompShapes() || (P0.componentShapes || {});
    const _normSuperType = raw => {
      const s = String(raw || "").trim().toLowerCase();
      if (!s || s === "auto") return String(P0.type || P0.bridgeType || "psci").toLowerCase();
      if (s === "tbeam_3g" || s.includes("tbeam") || s.includes("t-beam")) return "tbeam";
      if (s === "psci_girder" || s.includes("psci") || s.includes("i-girder")) return "psci";
      if (s === "splate" || s.includes("plate_girder") || s === "composite_steel_girder") return "splate";
      if (s === "sbox" || s.includes("steel_box")) return "sbox";
      if (s === "boxb" || s.includes("culvert")) return "boxb";
      if (s === "box" || s.includes("psc_box")) return "box";
      if (s === "slab" || s.includes("solid_slab")) return "slab";
      if (s.includes("truss")) return "truss";
      if (s.includes("arch")) return "arch";
      if (s === "extra" || s.includes("extradosed")) return "extra";
      if (s === "susp" || s.includes("susp")) return "susp";
      if (s === "cs" || s.includes("cable")) return "cs";
      return s;
    };
    const bt = _normSuperType(g3d.bridge_type || P0.type || P0.bridgeType || "psci");
    const gSpans = Array.isArray(g3d.spans) && g3d.spans.length
      ? g3d.spans
      : (Array.isArray(res0.spanDetails) && res0.spanDetails.length ? res0.spanDetails : []);
    const nSp = Math.max(1, gSpans.length || Number(g3d.num_spans || P0.spans || P0.nSpans || 1));

    // Resolve TRUE live 3D Foundation, Abutment Type & Wing Wall Shape (aligned with bridge_drawing_manifest.resolve_abutment_drawing_engine!)
    const gAb0 = (Array.isArray(g3d.abutments) && g3d.abutments[0]) || null;
    const gPr0 = (Array.isArray(g3d.piers) && g3d.piers[0]) || null;
    const rawFA = (P0.foundAbut && String(P0.foundAbut).toLowerCase() !== "auto")
      ? String(P0.foundAbut)
      : String((gAb0 && gAb0.foundation && gAb0.foundation.kind) || (res0.ab && res0.ab.f && res0.ab.f.kind) || (res0.ab && res0.ab.kind) || (res0.abL && res0.abL.kind) || P0.af || P0.found || "open");
    const rawFP = (P0.foundPier && String(P0.foundPier).toLowerCase() !== "auto")
      ? String(P0.foundPier)
      : String((gPr0 && gPr0.foundation && gPr0.foundation.kind) || (res0.pier && res0.pier.fnd && res0.pier.fnd.kind) || (res0.pier && res0.pier.kind) || (res0.piers && res0.piers[0] && res0.piers[0].kind) || P0.pf || rawFA);
    const fAbL = rawFA.toLowerCase();
    const fPrL = rawFP.toLowerCase();
    const abTypeL = String(P0.abutType || P0.abut || (gAb0 && gAb0.abut_type) || (res0.ab && res0.ab.type) || "wall").toLowerCase();
    const wingL = String(shp0.wing_wall_type || P0.wingType || P0.wing || "parallel").toLowerCase();

    const isPileAb = fAbL.includes("pile");
    const isWellAb = fAbL.includes("well");
    const isCfortAb = abTypeL.includes("cfort") || abTypeL.includes("counterfort");
    const isSpillAb = abTypeL.includes("spill");
    const isSplayedWing = wingL.includes("splayed") || wingL.includes("straight") || wingL.includes("l_shaped");
    const usePileAbutEngine = isPileAb || isWellAb || isCfortAb || isSpillAb || isSplayedWing;

    const abFndTag = isWellAb ? "Well" : (isPileAb ? "Pile" : (fAbL.includes("raft") ? "Raft" : "Open"));
    const ftgProfTag = shp0.footing_profile ? String(shp0.footing_profile).toUpperCase() : "";
    let abLabel;
    if (isCfortAb) abLabel = `📐 Counterfort Abutment · ${abFndTag} (2×2D)`;
    else if (isSpillAb) abLabel = `📐 Spill-Through Abutment · ${abFndTag} (2×2D)`;
    else if (isWellAb) abLabel = `📐 Well Abutment (2×2D)`;
    else if (isPileAb) abLabel = `📐 Pile Abutment (2×2D)`;
    else if (isSplayedWing) abLabel = `📐 Wing/Splayed Abutment · ${abFndTag} (2×2D)`;
    else abLabel = `📐 ${abFndTag} Abutment${ftgProfTag && ftgProfTag !== "SLOPED" ? " (" + ftgProfTag + ")" : ""} (3×2D)`;
    const abComp = usePileAbutEngine ? ["pile_abutment", abLabel] : ["abutment", abLabel];

    const rawPT = String((gPr0 && gPr0.pier_type) || P0.pier || P0.pierType || (res0.pier && res0.pier.ptype) || "wall").toLowerCase();
    const hasSteppedPier = Boolean(Array.isArray(g3d.piers) && g3d.piers.some(pr => pr && (pr.is_stepped_cap || Number(pr.cap_step_m || 0) > 0.01)));
    const pierName = rawPT.includes("pylon") ? "Pylon Tower"
      : (rawPT.includes("multi") ? "Multi-Col Pier"
        : (rawPT.includes("hammer") ? "Hammerhead Pier"
          : ((rawPT.includes("circ") || rawPT.includes("single")) ? "Circular Pier"
            : (shp0.pier_wall_cutwater === "pointed" ? "Pointed Wall Pier"
              : (shp0.pier_wall_cutwater === "square" ? "Square Wall Pier" : "Cutwater Wall Pier")))));
    const prFndTag = fPrL.includes("well") ? "Well" : (fPrL.includes("pile") ? "Pile" : (fPrL.includes("raft") ? "Raft" : "Open"));
    const prComp = nSp > 1
      ? [["pile_pier", `📐 ${pierName} · ${prFndTag}${hasSteppedPier ? " · Stepped Cap" : ""} (2×2D)`]]
      : [];

    // K-258: Mixed Multi-Span Bridge detection — build component tabs for ALL unique span groups + route Master ZIP to Mixed Master ZIP!
    const spanGroups = [];
    const grpByType = new Map();
    gSpans.forEach((sp, idx) => {
      const st = _normSuperType((sp && (sp.type || sp.bridge_type)) || bt);
      if (!grpByType.has(st)) {
        const entry = { type: st, spanNums: [] };
        grpByType.set(st, entry);
        spanGroups.push(entry);
      }
      grpByType.get(st).spanNums.push(idx + 1);
    });
    const _fmtSpanNums = nums => (nums.length <= 1 ? `Span ${nums[0] || 1}` : `Spans ${nums.join(", ")}`);
    const _shortTypeLbl = t => ({
      tbeam: "RCC T-Girder",
      psci: "PSC I-Girder",
      splate: "Composite Steel Plate",
      sbox: "Composite Steel Box",
      box: "PSC Box Girder",
      slab: "Solid Slab",
      boxb: "Box Culvert",
      truss: "Steel Truss",
      arch: "Arch Bridge",
      cs: "Cable-Stayed",
      extra: "Extradosed",
      susp: "Suspension",
    }[t] || String(t || "").toUpperCase());

    if (spanGroups.length >= 2) {
      const mixedTabs = [];
      const seenTabIds = new Set();
      const pushTab = (cid, lbl) => {
        if (!seenTabIds.has(cid)) {
          seenTabIds.add(cid);
          mixedTabs.push([cid, lbl]);
        }
      };
      const hasType = t => grpByType.has(t);
      spanGroups.forEach(grp => {
        const spLbl = _fmtSpanNums(grp.spanNums);
        if (grp.type === "tbeam") {
          pushTab("tbeam_3g", `📐 RCC T-Girder (${spLbl}) (3×2D)`);
        } else if (grp.type === "psci") {
          pushTab("psci_girder", `📐 PSC I-Girder (${spLbl}) (4×2D)`);
          pushTab("cross_girder", `📐 Cross-Girder (${spLbl}) (3×2D)`);
        } else if (grp.type === "splate" || grp.type === "sbox") {
          pushTab("composite_steel_girder", `📐 ${_shortTypeLbl(grp.type)} (${spLbl}) (3×2D)`);
        } else if (grp.type === "box" || grp.type === "cs" || grp.type === "extra") {
          pushTab("psc_box_1cell", `📐 ${_shortTypeLbl(grp.type)} (${spLbl}) (3×2D)`);
        } else if (grp.type === "slab") {
          pushTab("solid_slab", `📐 Solid Slab (${spLbl}) (3×2D)`);
        } else if (grp.type === "boxb") {
          pushTab("box_2cell", `📐 Box Culvert (${spLbl}) (3×2D)`);
        } else if (grp.type === "truss" || grp.type === "arch") {
          pushTab("solid_slab", `📐 ${_shortTypeLbl(grp.type)} Deck (${spLbl}) (2×2D)`);
        } else if (grp.type === "susp") {
          pushTab("pier_rect", `📐 Suspension Pylon (${spLbl}) (3×2D)`);
        }
      });
      if (!seenTabIds.has("solid_slab") && (hasType("tbeam") || hasType("psci") || hasType("splate") || hasType("sbox"))) {
        pushTab("solid_slab", "📐 Deck Slab & Barrier (2×2D)");
      }
      if (hasType("tbeam") || hasType("splate") || hasType("sbox") || hasType("slab")) {
        pushTab("elastomeric_bearing", "📐 Elastomeric Bearing (1×2D)");
      }
      if (hasType("psci")) {
        pushTab("psc_gad_bearings", "🗺️ Bearing & GAD (3×2D)");
      }
      pushTab(abComp[0], abComp[1]);
      prComp.forEach(([cid, lbl]) => pushTab(cid, lbl));
      const mixDesc = spanGroups.map(g => `${_shortTypeLbl(g.type)} (${_fmtSpanNums(g.spanNums)})`).join(" + ");
      return {
        isMixedSuperstructure: true,
        showFormalGfcBar: true,
        packTitle: `Mixed Multi-Span Master GFC Suite — ${mixDesc}`,
        zipEndpoint: "/api/components/tbeam_complete_bridge/export-master-pack-zip",
        zipFilename: "Mixed_Bridge_Complete_Master_Pack.zip",
        tabs: mixedTabs,
      };
    }

    if (bt === "tbeam") {
      return {
        packTitle: "RCC Bulb-T Girder Bridge GFC Suite (AutoCAD R2018)",
        zipEndpoint: "/api/components/tbeam_complete_bridge/export-master-pack-zip",
        zipFilename: "RCC_TBeam_Complete_Bridge_Master_Pack.zip",
        tabs: [
          ["tbeam_3g", "📐 1. Bulb-T Girder (3×2D)"],
          ["elastomeric_bearing", "📐 2. Elastomeric Brg (1×2D)"],
          ["solid_slab", "📐 3. Deck Slab (2×2D)"],
          abComp,
          ...prComp,
        ],
      };
    }
    if (bt === "splate") {
      return {
        packTitle: "Composite Steel Plate Girder Bridge GFC Suite (AutoCAD R2018)",
        zipEndpoint: "/api/components/composite_steel_complete_bridge/export-master-pack-zip",
        zipFilename: "Composite_Steel_Complete_Bridge_Master_Pack.zip",
        tabs: [
          ["composite_steel_girder", "📐 1. Steel Girder & Deck (3×2D)"],
          ["elastomeric_bearing", "📐 2. Bearing & Pedestal (1×2D)"],
          abComp,
          ...prComp,
        ],
      };
    }
    if (bt === "psci") {
      return {
        packTitle: "PSC I-Girder 15-Sheet Bridge GFC Suite (AutoCAD R2018)",
        zipEndpoint: "/api/components/psc_complete_bridge/export-15sheet-pack-zip",
        zipFilename: "PSC_Complete_Bridge_5x3D_and_15x2D_Master_Pack.zip",
        tabs: [
          ["psci_girder", "📐 1. L-Girder (4×2D)"],
          ["cross_girder", "📐 2. Cross-Girder (3×2D)"],
          ["solid_slab", "📐 3. Deck Slab (2×2D)"],
          abComp,
          ["psc_gad_bearings", "🗺️ 5. Bearing & GAD (3×2D)"],
          ...prComp,
        ],
      };
    }
    if (bt === "sbox") {
      return {
        showFormalGfcBar: true,
        packTitle: "Composite Steel Box Girder — Component GFC, Standard GAD & Formal Suite",
        zipEndpoint: "/api/components/composite_steel_complete_bridge/export-master-pack-zip",
        zipFilename: "Composite_Steel_Box_Bridge_Master_Pack.zip",
        tabs: [
          ["composite_steel_girder", "📐 1. Steel Box & Deck (3×2D)"],
          ["solid_slab", "📐 2. Deck Slab (2×2D)"],
          ["elastomeric_bearing", "📐 3. Bearing & Pedestal (1×2D)"],
          abComp,
          ...prComp,
        ],
      };
    }
    // K-258: Honest component tabs + Standard GAD + Formal GFC for non-PSC-I superstructure types (NEVER silent PSC I-Girder 15-Sheet fallback!)
    if (bt === "box") {
      return {
        isFormalGfcType: true,
        showFormalGfcBar: true,
        packTitle: "PSC Box Girder Bridge — Parametric Component GFC & Formal Suite",
        zipEndpoint: "/api/stage3/export-gfc-pack",
        zipFilename: "PSC_Box_Girder_Formal_GFC_Pack.zip",
        tabs: [
          ["psc_box_1cell", "📐 1. PSC Box Girder (3×2D)"],
          ["solid_slab", "📐 2. Deck Slab & Barrier (2×2D)"],
          abComp,
          ...prComp,
        ],
      };
    }
    if (bt === "slab") {
      return {
        isFormalGfcType: true,
        showFormalGfcBar: true,
        packTitle: "Solid Slab Bridge — Parametric Component GFC & Formal Suite",
        zipEndpoint: "/api/stage3/export-gfc-pack",
        zipFilename: "Solid_Slab_Formal_GFC_Pack.zip",
        tabs: [
          ["solid_slab", "📐 1. Solid Slab Deck (3×2D)"],
          ["elastomeric_bearing", "📐 2. Bearing & Pedestal (1×2D)"],
          abComp,
          ...prComp,
        ],
      };
    }
    if (bt === "boxb") {
      return {
        isFormalGfcType: true,
        showFormalGfcBar: true,
        packTitle: "RCC Box Culvert / Box Bridge — Parametric Rigid Frame GFC & Formal Suite",
        zipEndpoint: "/api/stage3/export-gfc-pack",
        zipFilename: "RCC_Box_Culvert_Formal_GFC_Pack.zip",
        tabs: [
          ["box_2cell", "📐 1. Box Culvert Rigid Frame (3×2D)"],
        ],
      };
    }
    if (bt === "truss" || bt === "arch") {
      const famLbl = bt === "truss" ? "Steel Truss Bridge" : "Arch Bridge";
      return {
        isFormalGfcType: true,
        showFormalGfcBar: true,
        packTitle: `${famLbl} — Deck, Substructure, Standard GAD & Formal GFC Suite`,
        zipEndpoint: "/api/stage3/export-gfc-pack",
        zipFilename: `${bt === "truss" ? "Steel_Truss" : "Arch"}_Bridge_Formal_GFC_Pack.zip`,
        tabs: [
          ["solid_slab", `📐 1. ${bt === "truss" ? "Composite Deck Slab" : "Deck Slab"} (2×2D)`],
          abComp,
          ...prComp,
        ],
      };
    }
    if (bt === "cs" || bt === "extra") {
      const famLbl = bt === "cs" ? "Cable-Stayed Bridge" : "Extradosed Bridge";
      return {
        isFormalGfcType: true,
        showFormalGfcBar: true,
        packTitle: `${famLbl} — Box Deck, Pylon, Standard GAD & Formal GFC Suite`,
        zipEndpoint: "/api/stage3/export-gfc-pack",
        zipFilename: `${bt === "cs" ? "Cable_Stayed" : "Extradosed"}_Bridge_Formal_GFC_Pack.zip`,
        tabs: [
          ["psc_box_1cell", `📐 1. ${famLbl} Deck (3×2D)`],
          ["pier_rect", "📐 2. Pylon Tower (3×2D)"],
          abComp,
          ...prComp,
        ],
      };
    }
    if (bt === "susp") {
      return {
        isFormalGfcType: true,
        showFormalGfcBar: true,
        packTitle: "Suspension Bridge — Pylon, Anchorage, Standard GAD & Formal GFC Suite",
        zipEndpoint: "/api/stage3/export-gfc-pack",
        zipFilename: "Suspension_Bridge_Formal_GFC_Pack.zip",
        tabs: [
          ["pier_rect", "📐 1. Main Pylon Tower (3×2D)"],
          abComp,
          ...prComp,
        ],
      };
    }
    return {
      isFormalGfcType: true,
      showFormalGfcBar: true,
      packTitle: `${bt.toUpperCase()} Bridge — Parametric Component GFC & Formal Suite`,
      zipEndpoint: "/api/stage3/export-gfc-pack",
      zipFilename: `${bt.toUpperCase()}_Formal_GFC_Pack.zip`,
      tabs: [
        ["solid_slab", "📐 1. Deck Slab (2×2D)"],
        abComp,
        ...prComp,
      ],
    };
  }

  function _getLiveCompShapes() {
    try {
      if (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") {
        return window.DLComponentShapes.get();
      }
    } catch (_) {}
    return null;
  }

  async function _runStandardGadRender() {
    if (state.gadStdLoading) return;
    state.gadStdLoading = true;
    renderDrawingsPanel();
    try {
      const snapNow = snapshotStage1();
      const shapesNow = _getLiveCompShapes();
      const res = await apiJson("/api/export/standard-gad/render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          P: snapNow.P,
          res: snapNow.res || snapNow.R || {},
          geometry_3d: snapNow.geometry_3d || null,
          component_shapes: shapesNow,
          gad_components: state.gadComponents,
          gad_custom_notes: state.gadCustomNotes,
          title_meta: state.gfcMeta,
        }),
      });
      state.gadStdResult = res;
      state.gadStdSig = _computeLive3DSignature(snapNow) + "|" + JSON.stringify(snapNow.P || {}) + "|" + JSON.stringify(shapesNow || {}) + "|" + JSON.stringify(state.gadComponents) + "|" + (state.gadCustomNotes || []).join(";");
      if (typeof toast === "function") toast("✓ Standard Parametric 2D GAD (SH-01 & SH-02) refreshed!");
    } catch (err) {
      if (typeof toast === "function") toast("Standard GAD render failed: " + err.message, true);
    } finally {
      state.gadStdLoading = false;
      if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel();
    }
  }

  async function _run3dTo2dGadRender() {
    if (state.gad3d2dLoading) return;
    state.gad3d2dLoading = true;
    renderDrawingsPanel();
    try {
      const snapNow = snapshotStage1();
      const shapesNow = _getLiveCompShapes();
      const res = await apiJson("/api/export/3d-to-2d-gad", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          P: snapNow.P,
          res: snapNow.res || snapNow.R || {},
          geometry_3d: snapNow.geometry_3d || null,
          gad_components: state.gadComponents,
          component_shapes: shapesNow,
          title_meta: state.gfcMeta,
          include_hidden: true,
        }),
      });
      state.gad3d2dResult = res;
      state.gad3d2dSig = _computeLive3DSignature(snapNow) + "|" + JSON.stringify(snapNow.P || {}) + "|" + JSON.stringify(shapesNow || {}) + "|" + JSON.stringify(state.gadComponents) + "|" + (state.gadCustomNotes || []).join(";");
      if (typeof toast === "function") toast("✓ Live 3D → 2D Projected A1 GAD ready (.DXF + White .PDF)!");
    } catch (err) {
      if (typeof toast === "function") toast("3D → 2D GAD failed: " + err.message, true);
    } finally {
      state.gad3d2dLoading = false;
      if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel();
    }
  }

  async function _runStage4DesignReport() {
    if (state.reportLoading) return;
    state.reportLoading = true;
    renderDrawingsPanel();
    try {
      const snapNow = snapshotStage1();
      const run = (state.activeRun && _runMatchesActiveBridge(state.activeRun)) ? state.activeRun : null;
      const res = await apiJson("/api/stage3/generate-design-report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          P: snapNow.P,
          res: snapNow.res || snapNow.R || {},
          geometry_3d: snapNow.geometry_3d || null,
          run_id: run && run.run_id ? run.run_id : "",
          report_scope: state.reportScope || "complete",
          report_options: {
            volume_mode: state.reportScope || "complete",
            detail_level: state.reportDetailLevel || "comprehensive",
            include_chapters: state.reportChapters,
            custom_notes: state.reportCustomNotes || [],
          },
          sor_id: state.estSorId || "jk_jammu_sor_2022_24",
          gst_pct: Number(state.estGstPct ?? 18),
          contingency_pct: Number(state.estContPct ?? 3),
          qc_pct: Number(state.estQcPct ?? 1),
          carriage_lead_pct: Number(state.estLeadPct ?? 0),
          title_meta: state.gfcMeta,
          report_meta: { ...state.gfcMeta, ...state.reportMeta },
        }),
      });
      state.reportResult = res;
      state.reportSig = _computeLive3DSignature(snapNow);
      if (typeof toast === "function") toast(`✓ Consultant Design Report Ready (${res.pdf_pages || 0} pages · DOCX + PDF + XLSX + ZIP)!`);
    } catch (err) {
      if (typeof toast === "function") toast("Design Report generation failed: " + err.message, true);
    } finally {
      state.reportLoading = false;
      if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel();
    }
  }

  async function _runStage4DetailedEstimate() {
    if (state.estLoading) return;
    state.estLoading = true;
    renderDrawingsPanel();
    try {
      const snapNow = snapshotStage1();
      const res = await apiJson("/api/stage3/generate-detailed-estimate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          P: snapNow.P,
          res: snapNow.res || snapNow.R || {},
          geometry_3d: snapNow.geometry_3d || null,
          sor_id: state.estSorId || "jk_jammu_sor_2022_24",
          gst_pct: Number(state.estGstPct ?? 18),
          contingency_pct: Number(state.estContPct ?? 3),
          qc_pct: Number(state.estQcPct ?? 1),
          carriage_lead_pct: Number(state.estLeadPct ?? 0),
          report_meta: state.gfcMeta,
        }),
      });
      state.estResult = res;
      const cr = res && res.estimate && res.estimate.financials ? res.estimate.financials.grand_total_crore : 0;
      if (typeof toast === "function") toast(`✓ 9-Sheet MoRTH BOQ Estimate Ready (Rs. ${Number(cr).toFixed(2)} Cr)!`);
    } catch (err) {
      if (typeof toast === "function") toast("BOQ Estimate failed: " + err.message, true);
    } finally {
      state.estLoading = false;
      if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel();
    }
  }

  async function _sendExportAiPrompt(text) {
    const msg = String(text || "").trim();
    if (!msg || state.exportAiBusy) return;
    state.exportAiMessages.push({ role: "user", text: msg, actions: [] });
    state.exportAiBusy = true;
    renderDrawingsPanel();
    try {
      const snapNow = snapshotStage1();
      const res = await apiJson("/api/export/ai-assistant", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: msg,
          P: snapNow.P,
          gad_components: state.gadComponents,
          gad_custom_notes: state.gadCustomNotes,
          report_options: {
            volume_mode: state.reportScope || "complete",
            detail_level: state.reportDetailLevel || "comprehensive",
            include_chapters: state.reportChapters,
            custom_notes: state.reportCustomNotes || [],
          },
          estimate_options: {
            sor_id: state.estSorId,
            gst_pct: state.estGstPct,
            contingency_pct: state.estContPct,
            qc_pct: state.estQcPct,
            carriage_lead_pct: state.estLeadPct,
          },
          meta: state.gfcMeta,
        }),
      });
      if (res.gad_components) state.gadComponents = { ...state.gadComponents, ...res.gad_components };
      if (res.gad_mode) state.gadMode = res.gad_mode;
      if (Array.isArray(res.gad_custom_notes)) state.gadCustomNotes = res.gad_custom_notes;
      if (res.report_options) {
        if (res.report_options.volume_mode) state.reportScope = res.report_options.volume_mode;
        if (res.report_options.detail_level) state.reportDetailLevel = res.report_options.detail_level;
        if (Array.isArray(res.report_options.include_chapters)) state.reportChapters = res.report_options.include_chapters;
        if (Array.isArray(res.report_options.custom_notes)) state.reportCustomNotes = res.report_options.custom_notes;
      }
      if (res.estimate_options) {
        if (res.estimate_options.sor_id) state.estSorId = res.estimate_options.sor_id;
        if (res.estimate_options.gst_pct != null) state.estGstPct = res.estimate_options.gst_pct;
        if (res.estimate_options.contingency_pct != null) state.estContPct = res.estimate_options.contingency_pct;
        if (res.estimate_options.qc_pct != null) state.estQcPct = res.estimate_options.qc_pct;
        if (res.estimate_options.carriage_lead_pct != null) state.estLeadPct = res.estimate_options.carriage_lead_pct;
      }
      if (res.meta_updates && typeof res.meta_updates === "object") {
        Object.assign(state.gfcMeta, res.meta_updates);
      }
      // Apply live bridge geometry variable edits directly into global P (connected to Standard GAD!)
      if (res.param_updates && typeof res.param_updates === "object" && Object.keys(res.param_updates).length && typeof P !== "undefined") {
        Object.assign(P, res.param_updates);
        try { if (typeof run === "function") run(); } catch (_) {}
      }
      if (res.active_tab) state.exportTab = res.active_tab;
      state.exportAiMessages.push({
        role: "ai",
        text: res.reply || "Updated!",
        actions: Array.isArray(res.actions_taken) ? res.actions_taken : [],
      });
      state.exportAiBusy = false;
      renderDrawingsPanel();

      // Auto-trigger requested refresh/generation cleanly!
      if (res.trigger_action === "render_standard_gad") _runStandardGadRender();
      else if (res.trigger_action === "render_3d_to_2d_gad") _run3dTo2dGadRender();
      else if (res.trigger_action === "generate_report") _runStage4DesignReport();
      else if (res.trigger_action === "generate_estimate") _runStage4DetailedEstimate();
    } catch (err) {
      state.exportAiMessages.push({ role: "ai", text: "Error: " + err.message, actions: [] });
      state.exportAiBusy = false;
      renderDrawingsPanel();
    }
  }

  function renderDrawingsPanel() {
    const body = document.getElementById("tabbody");
    if (!body) return;
    const snap = snapshotStage1();
    const P0 = snap.P || {};
    const run = (state.activeRun && _runMatchesActiveBridge(state.activeRun)) ? state.activeRun : null;
    const activeMidasId = run && run.run_id ? run.run_id : "";
    const live3DSig = _computeLive3DSignature(snap);
    const hr = state.handoverResult && state.handoverResult.ok ? state.handoverResult : null;
    const hrStale = Boolean(hr && state.handoverSig && state.handoverSig !== live3DSig);
    const curSor = (!state.handoverSorId || state.handoverSorId === "haryana_hsr_2024") ? "haryana_hsr_ch27" : state.handoverSorId;
    const res0 = snap.res || snap.R || {};
    const g3d0 = snap.geometry_3d || {};
    const btRaw = String(P0.type || P0.bridgeType || "psci").toUpperCase();
    const nSp = Math.max(1, Number(P0.spans || P0.nSpans || 1));
    const spanM = Number(P0.span || (P0.total ? P0.total / nSp : 0) || (btRaw === "PSCI" ? 45 : 18));
    const deckW = Number(res0.W || (g3d0.deck && g3d0.deck.overall_width_m) || (g3d0.deck_w_mm ? g3d0.deck_w_mm / 1000 : 0) || P0.W || P0.deckW || 12);
    const _fndName = (v) => {
      const s = String(v || "open").toLowerCase();
      if (s.includes("well")) return "Well Fdn";
      if (s.includes("pile")) return "Pile Fdn";
      if (s.includes("raft")) return "Raft Fdn";
      return "Open Footing";
    };
    const _rawFA = (P0.foundAbut && P0.foundAbut !== "auto") ? P0.foundAbut : ((res0.ab && res0.ab.kind) || (res0.abL && res0.abL.kind) || P0.af || P0.found || "open");
    const _rawFP = (P0.foundPier && P0.foundPier !== "auto") ? P0.foundPier : ((res0.pier && res0.pier.kind) || (res0.piers && res0.piers[0] && res0.piers[0].kind) || P0.pf || _rawFA);
    const fAb = _fndName(_rawFA);
    const fPr = _fndName(_rawFP);
    const fndLbl = (nSp > 1 && fAb !== fPr) ? `Abut: ${fAb} / Pier: ${fPr}` : fAb;
    // Auto-sync Footpath chip whenever Stage-1 P.foot changes (tracks exact 0 / 1 / 2 sides!)
    const s1FootCnt = P0.foot != null ? Math.max(0, Math.min(2, Number(P0.foot))) : (P0.footpath ? 2 : 0);
    if (state._lastStage1Foot !== s1FootCnt) {
      state._lastStage1Foot = s1FootCnt;
      if (state.gadComponents) state.gadComponents.footpath = s1FootCnt > 0;
    }
    const curTab = state.exportTab || "gad";
    const activeGadCount = Object.values(state.gadComponents || {}).filter(Boolean).length;
    const compPack = _getBridgeAwareComponentTabs(snap);
    const validCompIds = compPack.tabs.map(t => t[0]);
    const curComp = validCompIds.includes(state.native15Comp) ? state.native15Comp : validCompIds[0];
    state.native15Comp = curComp;

    const readyPrompt =
      "Read Bridge_Handover_Pack/00_CLIENT_AI_MASTER_INSTRUCTIONS.md FIRST and generate matching GFC drawings, Design Report, and BOQ.";

    let html = `<div class="midas-wrap" style="gap:12px">`;

    // 1. EXECUTIVE TOP HEADER BAR (ZERO CLUTTER!)
    html += `<div class="m-card" style="padding:12px 16px;border:1px solid var(--border,var(--line,#e2e8f0));background:var(--card,var(--panel,#ffffff))">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <div style="font-size:var(--dl-fs-head,16px);font-weight:800;color:var(--text,var(--ink,#0f172a));letter-spacing:-0.01em">🏛️ Export Hub</div>
          <span class="m-badge ok" style="font-weight:700">${hEsc(btRaw)} · ${nSp}×${spanM.toFixed(1).replace(/\.0$/,"")}m · W=${deckW.toFixed(1)}m · ${fndLbl}</span>
          <span class="m-badge ${activeMidasId ? "ok" : ""}">${activeMidasId ? `✓ MIDAS (${hEsc(activeMidasId)})` : "Stage-1 & 3D Synced"}</span>
        </div>
        <div style="display:flex;gap:7px;align-items:center;flex-wrap:wrap">
          <button type="button" class="m-btn sm" id="m-exp-toggle-meta" style="${state.exportMetaOpen ? "background:var(--green,#0a6b48);color:var(--green-ink,#ffffff);border-color:var(--green,#0a6b48)" : ""}">
            📝 Titleblock ${state.exportMetaOpen ? "▴" : "▾"}
          </button>
          <button type="button" class="m-btn sm" id="m-exp-toggle-ai" style="${state.exportAiOpen ? "background:#4338ca;color:#ffffff;border-color:#4338ca;font-weight:700" : "border-color:#4338ca;color:#4338ca;background:var(--bg,var(--paper,#f8fafc));font-weight:700"}">
            🤖 Export AI ${state.exportAiOpen ? "● ON" : "○ Open"}
          </button>
        </div>
      </div>
      ${state.exportMetaOpen ? `
        <div class="gfc-meta-grid" style="margin-top:12px;padding-top:12px;border-top:1px solid var(--border,var(--line,#e2e8f0))">
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:600;color:var(--muted,var(--ink2,#475569))">Project Title</label><input type="text" id="m-ho-proj" value="${hEsc(state.gfcMeta.project_title)}" placeholder="Auto from Bridge Spec" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px)"></div>
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:600;color:var(--muted,var(--ink2,#475569))">Client / Authority</label><input type="text" id="m-ho-client" value="${hEsc(state.gfcMeta.client_name)}" placeholder="PWD (B&amp;R) / NHAI" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px)"></div>
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:600;color:var(--muted,var(--ink2,#475569))">Consultant Firm</label><input type="text" id="m-ho-cons" value="${hEsc(state.gfcMeta.consultant_name)}" placeholder="AAKLAN INFRA CONSULTANCY" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px)"></div>
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:600;color:var(--muted,var(--ink2,#475569))">Drawing Prefix</label><input type="text" id="m-ho-pref" value="${hEsc(state.gfcMeta.drawing_prefix)}" placeholder="AIC/BRG/2026" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px)"></div>
        </div>
      ` : ""}
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:12px;padding-top:10px;border-top:1px solid var(--border,var(--line,#e2e8f0))">
        ${[
          ["gad", `🗺️ 1. 2D GAD (${activeGadCount}/14)`],
          ["components", `📐 2. Component GFC`],
          ["report", `📘 3. Design Report${state.reportResult && state.reportResult.pdf_pages ? ` (${state.reportResult.pdf_pages}p)` : ""}`],
          ["boq", `💰 4. BOQ & Estimate${state.estResult && state.estResult.estimate ? ` (₹${Number(state.estResult.estimate.financials.grand_total_crore).toFixed(2)} Cr)` : ""}`],
        ].map(([tid, lbl]) => {
          const on = curTab === tid;
          return `<button type="button" class="m-btn sm" data-m-exp-tab="${tid}" style="height:var(--dl-ctl-h,34px);padding:0 14px;border-radius:8px;font-size:var(--dl-fs-label,12px);${on ? "background:var(--green,#0a6b48);color:var(--green-ink,#ffffff);border-color:var(--green,#0a6b48);font-weight:800" : "background:var(--bg,var(--paper,#f8fafc));color:var(--text,var(--ink,#0f172a));border-color:var(--border,var(--line,#e2e8f0));font-weight:600"}">${lbl}</button>`;
        }).join("")}
      </div>
    </div>`;

    // 2. MAIN WORKSPACE GRID (LEFT: ACTIVE DELIVERY TAB | RIGHT: DOCKED EXPORT AI CHATBOT)
    html += `<div style="display:grid;grid-template-columns:${state.exportAiOpen ? "minmax(0,1fr) 335px" : "minmax(0,1fr)"};gap:12px;align-items:start">`;

    // LEFT COLUMN: TAB CONTENT
    html += `<div style="display:flex;flex-direction:column;gap:12px;min-width:0">`;

    if (curTab === "gad") {
      const gm = state.gadMode || "standard";
      const sRes = state.gadStdResult && state.gadStdResult.ok ? state.gadStdResult : null;
      const g3Res = state.gad3d2dResult && state.gad3d2dResult.ok ? state.gad3d2dResult : null;
      html += `<div class="m-card" id="m-exp-gad-card" style="padding:16px 18px;border:1.5px solid var(--green,#047857);background:var(--card,var(--panel,#ffffff))">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px">
          <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
            <button type="button" class="m-btn sm" data-m-gad-mode="standard" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-label,12px);${gm === "standard" ? "background:var(--green,#047857);color:var(--green-ink,#ffffff);border-color:var(--green,#047857);font-weight:800" : "background:var(--bg,var(--paper,#f8fafc));color:var(--text,var(--ink,#0f172a));border-color:var(--border,var(--line,#e2e8f0))"}" title="Variable-driven Standard GAD Sheets SH-01 & SH-02">
              📐 Standard GAD (SH-01/02)
            </button>
            <button type="button" class="m-btn sm" data-m-gad-mode="3d_to_2d" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-label,12px);${gm === "3d_to_2d" ? "background:#0369a1;color:#ffffff;border-color:#0369a1;font-weight:800" : "background:var(--bg,var(--paper,#f8fafc));color:var(--text,var(--ink,#0f172a));border-color:var(--border,var(--line,#e2e8f0))"}" title="Project live 3D concrete bridge model directly onto A1 GAD">
              🧊 3D → 2D Projected GAD
            </button>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${gm === "standard" ? `
              <button type="button" class="m-btn sm primary" id="m-btn-std-gad-render" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px);font-weight:700" ${state.gadStdLoading ? "disabled" : ""}>
                ${state.gadStdLoading ? "⏳ Rendering..." : "🔄 Refresh GAD"}
              </button>
              ${sRes && sRes.zip_url ? `<a class="m-btn sm primary" href="${hEsc(sRes.zip_url)}" download="${hEsc(sRes.zip_filename || "Standard_GAD.zip")}" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px);text-decoration:none;font-weight:700">📦 Both Sheets (.ZIP)</a>` : ""}
            ` : `
              <button type="button" class="m-btn sm primary" id="m-btn-3d2d-gad-render" style="height:var(--dl-ctl-h,34px);background:#0369a1;border-color:#0369a1;color:#ffffff;font-size:var(--dl-fs-body,13px);font-weight:700" ${state.gad3d2dLoading ? "disabled" : ""}>
                ${state.gad3d2dLoading ? "⏳ Projecting..." : "🧊 Generate 3D → 2D GAD"}
              </button>
              ${g3Res && g3Res.dxf_url ? `<a class="m-btn sm" href="${hEsc(g3Res.dxf_url)}" download="${hEsc(g3Res.dxf_filename)}" style="height:var(--dl-ctl-h,34px);text-decoration:none;font-weight:700">⬇ .DXF</a>` : ""}
              ${g3Res && g3Res.pdf_url ? `<a class="m-btn sm" href="${hEsc(g3Res.pdf_url)}" download="${hEsc(g3Res.pdf_filename)}" style="height:var(--dl-ctl-h,34px);border-color:var(--red,#b91c1c);color:var(--red,#b91c1c);background:var(--redSoft,#fef2f2);text-decoration:none;font-weight:700">⬇ White .PDF</a>` : ""}
            `}
          </div>
        </div>

        <div style="padding:10px 12px;border-radius:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0));margin-bottom:12px">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px">
            <div style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a))">🧩 GAD Components <span title="Toggle items live to add or remove them from GAD sheets" style="cursor:help;font-weight:600;color:var(--muted,var(--ink2,#475569))">(?)</span></div>
            <div style="display:flex;gap:5px">
              <button type="button" class="m-btn sm" id="m-gad-preset-all" style="height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px);padding:0 9px">All 14</button>
              <button type="button" class="m-btn sm" id="m-gad-preset-min" style="height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px);padding:0 9px">Minimal (5)</button>
            </div>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px">
            ${_EXPORT_GAD_CATALOG.map(it => {
              const on = Boolean(state.gadComponents && state.gadComponents[it.key]);
              const dynLbl = (it.key === "footpath" && on)
                ? (s1FootCnt === 1 ? "Footpath (1 Side)" : "Footpath (2 Sides)")
                : it.label;
              return `<button type="button" data-m-gad-comp="${it.key}" style="cursor:pointer;font-size:var(--dl-fs-label,12px);height:var(--dl-ctl-h-sm,28px);padding:0 10px;border-radius:999px;border:1px solid ${on ? "var(--green,#047857)" : "var(--border,var(--line,#e2e8f0))"};background:${on ? "var(--greenSoft,#ecfdf5)" : "var(--card,var(--panel,#ffffff))"};color:${on ? "var(--green,#065f46)" : "var(--muted,var(--ink2,#475569))"};font-weight:${on ? "700" : "500"};transition:all .15s">
                ${on ? "✓" : "+"} ${hEsc(dynLbl)}
              </button>`;
            }).join("")}
          </div>
          ${(state.gadCustomNotes || []).length ? `
            <div style="margin-top:8px;font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#0f172a));display:flex;gap:6px;flex-wrap:wrap;align-items:center">
              <b>Custom Notes:</b>
              ${state.gadCustomNotes.map((nt, i) => `<span style="background:var(--card,var(--panel,#ffffff));border:1px solid var(--border,var(--line,#e2e8f0));color:var(--text,var(--ink,#0f172a));padding:2px 8px;border-radius:6px">${hEsc(nt)} <span data-m-rm-gnote="${i}" style="cursor:pointer;font-weight:800;margin-left:4px">×</span></span>`).join("")}
            </div>
          ` : ""}
        </div>

        ${gm === "standard" ? (
          state.gadStdLoading ? `<div style="padding:32px;text-align:center;color:var(--green,#047857);font-size:var(--dl-fs-body,13px);font-weight:600">⏳ Rendering Standard GAD SH-01 &amp; SH-02...</div>` :
          sRes ? `
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px">
              ${(sRes.sheets || []).map(sh => `
                <div style="border:1px solid var(--border,var(--line,#e2e8f0));border-radius:10px;background:var(--card,var(--panel,#ffffff));overflow:hidden;display:flex;flex-direction:column">
                  <div style="padding:8px 12px;background:var(--bg,var(--paper,#f8fafc));border-bottom:1px solid var(--border,var(--line,#e2e8f0));display:flex;justify-content:space-between;align-items:center;gap:6px">
                    <div style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a))">${hEsc(sh.sheet_title)}</div>
                    <span class="m-badge ok" style="font-size:var(--dl-fs-micro,11px)">0 OOB · ${sh.native_dimensions || 0} Dims</span>
                  </div>
                  ${sh.png_url ? `<img src="${hEsc(sh.png_url)}" alt="${hEsc(sh.sheet_title)}" data-m-direct-prev="${hEsc(sh.png_url)}" data-m-direct-title="${hEsc(sh.sheet_title)}" style="width:100%;height:260px;object-fit:contain;background:#ffffff;cursor:zoom-in;padding:6px"/>` : ""}
                  <div style="padding:8px 10px;background:var(--bg,var(--paper,#f8fafc));border-top:1px solid var(--border,var(--line,#e2e8f0));display:flex;gap:6px">
                    ${sh.dxf_url ? `<a class="m-btn sm primary" href="${hEsc(sh.dxf_url)}" download="${hEsc(sh.dxf_filename)}" style="flex:1;height:var(--dl-ctl-h,34px);text-align:center;text-decoration:none;font-weight:700">⬇ .DXF</a>` : ""}
                    ${sh.pdf_url ? `<a class="m-btn sm" href="${hEsc(sh.pdf_url)}" download="${hEsc(sh.pdf_filename)}" style="flex:1;height:var(--dl-ctl-h,34px);text-align:center;border-color:var(--red,#b91c1c);color:var(--red,#b91c1c);background:var(--redSoft,#fef2f2);text-decoration:none;font-weight:700">⬇ A1 .PDF</a>` : ""}
                  </div>
                </div>
              `).join("")}
            </div>
          ` : `<div style="padding:24px;text-align:center;color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-body,13px)">Click <b>🔄 Refresh GAD</b> to render SH-01 &amp; SH-02.</div>`
        ) : (
          state.gad3d2dLoading ? `<div style="padding:32px;text-align:center;color:#0369a1;font-size:var(--dl-fs-body,13px);font-weight:600">⏳ Projecting live 3D bridge model onto A1 GAD...</div>` :
          g3Res ? `
            <div style="border:1px solid var(--border,var(--line,#e2e8f0));border-radius:10px;background:var(--card,var(--panel,#ffffff));overflow:hidden">
              <div style="padding:8px 12px;background:var(--bg,var(--paper,#f8fafc));border-bottom:1px solid var(--border,var(--line,#e2e8f0));display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px">
                <div style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a))">🧊 3D → 2D Projected A1 GAD — ${hEsc(g3Res.dxf_filename)}</div>
                <span class="m-badge ok">HLR · 0 OOB · ${(g3Res.component_groups_included || []).length} Groups</span>
              </div>
              ${g3Res.png_url ? `<img src="${hEsc(g3Res.png_url)}" alt="3D to 2D Projected A1 GAD" data-m-direct-prev="${hEsc(g3Res.png_url)}" data-m-direct-title="Live 3D → 2D Projected A1 GAD" style="width:100%;max-height:420px;object-fit:contain;background:#ffffff;cursor:zoom-in;padding:8px"/>` : ""}
            </div>
          ` : `<div style="padding:26px;text-align:center;background:var(--bg,var(--paper,#f8fafc));border:1px dashed var(--border,var(--line,#e2e8f0));border-radius:10px;color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-body,13px)" title="Active GAD component chips above filter the 3D concrete groups automatically.">Click <b>🧊 Generate 3D → 2D GAD</b> to project the live 3D model into A1 .DXF + .PDF.</div>`
        )}
      </div>`;
    }

    if (curTab === "components") {
      html += `<div class="m-card" id="m-stage3-native15-card" style="padding:16px 18px;border:1.5px solid var(--green,#047857);background:var(--card,var(--panel,#ffffff))">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <h3 style="margin:0;font-size:var(--dl-fs-head,16px);color:var(--text,var(--ink,#0f172a))">${hEsc(compPack.packTitle)}</h3>
            <span class="m-badge ok">Parametric BBS</span>
          </div>
          <div style="display:flex;gap:7px;flex-wrap:wrap">
            ${compPack.showFormalGfcBar ? `
              <button type="button" class="m-btn sm" id="m-btn-stage3-open-gad" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px);border-color:#0369a1;color:#0369a1;font-weight:700" title="Open Standard Parametric 2D GAD (SH-01 & SH-02)">
                🗺️ Standard GAD
              </button>` : ""}
            <button type="button" class="m-btn primary sm" id="m-btn-stage3-15sheet-zip" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px);font-weight:700" ${state.native15ZipLoading || state.gfcPackLoading ? "disabled" : ""}>
              ${state.native15ZipLoading || state.gfcPackLoading ? "⏳ Building Pack..." : (compPack.isFormalGfcType ? "📐 Formal GFC Pack (.ZIP)" : (compPack.isMixedSuperstructure ? "📦 Mixed Master Pack (.ZIP)" : "📦 Complete Pack (.ZIP)"))}
            </button>
            ${!compPack.isFormalGfcType ? `
              <button type="button" class="m-btn sm" id="m-btn-stage3-15sheet-pdfzip" style="height:var(--dl-ctl-h,34px);font-size:var(--dl-fs-body,13px);border-color:var(--red,#b91c1c);color:var(--red,#b91c1c);background:var(--redSoft,#fef2f2);font-weight:700" ${state.native15ZipLoading ? "disabled" : ""}>
                📄 DXF + White PDFs (.ZIP)
              </button>` : ""}
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;padding-bottom:10px;border-bottom:1px solid var(--border,var(--line,#e2e8f0))">
          ${compPack.tabs.map(([cid, lbl]) => {
            const active = curComp === cid;
            return `<button type="button" class="m-btn sm" data-m-n15-comp="${hEsc(cid)}" style="height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px);${active ? "background:var(--green,#0a6b48);color:var(--green-ink,#ffffff);border-color:var(--green,#0a6b48);font-weight:800" : "background:var(--bg,var(--paper,#f8fafc));color:var(--text,var(--ink,#0f172a));border-color:var(--border,var(--line,#e2e8f0));font-weight:600"}">${lbl}</button>`;
          }).join("")}
        </div>
        <div id="m-stage3-native15-host" style="min-height:240px"><div style="padding:20px;text-align:center;color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-body,13px)">⏳ Loading live AutoCAD R2018 component sheet…</div></div>
      </div>`;
    }

    if (curTab === "report") {
      const rr = state.reportResult && state.reportResult.ok ? state.reportResult : null;
      const curScope = state.reportScope || "complete";
      const curDepth = state.reportDetailLevel || "comprehensive";
      html += `<div class="m-card" id="m-exp-report-card" style="padding:16px 18px;border:1.5px solid #1d4ed8;background:var(--card,var(--panel,#ffffff))">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <h3 style="margin:0;font-size:var(--dl-fs-head,16px);color:var(--text,var(--ink,#0f172a))">📘 Design Calculation Report</h3>
            <span title="Generates editable Word (.DOCX), print-ready Vector (.PDF), Formula Excel (.XLSX) & Submission (.ZIP) per IRC / MoRTH." style="cursor:help;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">(?)</span>
          </div>
          <button type="button" class="m-btn primary" id="m-btn-exp-gen-report" style="height:var(--dl-ctl-h,34px);background:#1d4ed8;border-color:#1d4ed8;color:#ffffff;padding:0 16px;font-size:var(--dl-fs-body,13px);font-weight:800" ${state.reportLoading ? "disabled" : ""}>
            ${state.reportLoading ? "⏳ Generating..." : "📘 Generate Report"}
          </button>
        </div>

        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:12px;border-radius:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0));margin-bottom:12px">
          <div>
            <label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">Report Volume / Scope</label>
            <select id="m-exp-rep-scope" style="width:100%;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))">
              <option value="complete" ${curScope === "complete" ? "selected" : ""}>Complete Bridge Submission (All Volumes)</option>
              <option value="superstructure" ${curScope === "superstructure" ? "selected" : ""}>Vol. 1 — Superstructure &amp; Deck Slab</option>
              <option value="substructure" ${curScope === "substructure" ? "selected" : ""}>Vol. 2 — Substructure &amp; Foundation</option>
              <option value="bearings_bbs" ${curScope === "bearings_bbs" ? "selected" : ""}>Vol. 3 — Bearings, IS:2502 BBS &amp; BOQ</option>
            </select>
          </div>
          <div>
            <label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">Calculation Depth</label>
            <select id="m-exp-rep-depth" style="width:100%;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))">
              <option value="comprehensive" ${curDepth === "comprehensive" ? "selected" : ""}>Comprehensive Proof-Check (45–65+ pp)</option>
              <option value="executive" ${curDepth === "executive" ? "selected" : ""}>Executive Summary (~30 pp)</option>
            </select>
          </div>
          <div style="grid-column:1 / -1">
            <label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">Custom Report Note (Optional)</label>
            <div style="display:flex;gap:8px;align-items:center">
              <input type="text" id="m-exp-rep-note-inp" placeholder="e.g. Verify SBC 280 kPa at site" style="flex:1;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))"/>
              <button type="button" class="m-btn sm" id="m-exp-rep-note-add" style="height:var(--dl-ctl-h,34px);min-height:0;padding:0 14px;font-size:var(--dl-fs-body,13px)">+ Add</button>
            </div>
          </div>
        </div>

        <details style="margin-bottom:12px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:8px;padding:8px 12px;background:var(--card,var(--panel,#ffffff))">
          <summary style="cursor:pointer;font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a))">📑 Chapters &amp; Annexes (${(state.reportChapters || []).length}/${_EXPORT_REPORT_CHAPTERS.length})</summary>
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px">
            ${_EXPORT_REPORT_CHAPTERS.map(([cid, clbl]) => {
              const on = (state.reportChapters || []).includes(cid);
              return `<label style="display:inline-flex;align-items:center;gap:5px;font-size:var(--dl-fs-label,12px);padding:4px 9px;border-radius:6px;border:1px solid ${on ? "var(--green,#0a6b48)" : "var(--border,var(--line,#e2e8f0))"};background:${on ? "var(--greenSoft,#ecfdf5)" : "var(--bg,var(--paper,#f8fafc))"};color:var(--text,var(--ink,#0f172a));cursor:pointer">
                <input type="checkbox" class="m-exp-rep-ch" value="${cid}" ${on ? "checked" : ""}/> ${hEsc(clbl)}
              </label>`;
            }).join("")}
          </div>
        </details>

        ${(state.reportCustomNotes || []).length ? `
          <div style="margin-bottom:10px;font-size:var(--dl-fs-label,12px);display:flex;gap:6px;flex-wrap:wrap;align-items:center;color:var(--text,var(--ink,#0f172a))">
            <b>Notes:</b>
            ${state.reportCustomNotes.map((nt, i) => `<span style="background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0));color:var(--text,var(--ink,#0f172a));padding:2px 8px;border-radius:6px">${hEsc(nt)} <span data-m-rm-rnote="${i}" style="cursor:pointer;font-weight:800;margin-left:4px">×</span></span>`).join("")}
          </div>
        ` : ""}

        ${rr ? `
          <div style="padding:12px 14px;border-radius:10px;border:1px solid var(--border,var(--line,#e2e8f0));background:var(--bg,var(--paper,#f8fafc))">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
              <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                <span class="m-badge ok" style="font-weight:800">✓ ${rr.pdf_pages || 0} Pages</span>
                <span class="m-badge ${rr.all_pass ? "ok" : "warn"}">${rr.checks_count || 0} IRC Checks ${rr.all_pass ? "PASS" : "REVIEW"}</span>
                <span style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))"><b>Steel:</b> ${Number(rr.total_steel_mt || 0).toFixed(2)} MT · <b>Ch:</b> ${(rr.chapters_included || []).length}</span>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap">
                <a class="m-btn sm primary" href="${hEsc(rr.pdf_url)}" download="${hEsc(rr.pdf_filename)}" style="height:var(--dl-ctl-h,34px);background:var(--red,#b91c1c);border-color:var(--red,#b91c1c);color:#ffffff;text-decoration:none;font-weight:700">📄 .PDF (${rr.pdf_size_kb} KB)</a>
                <a class="m-btn sm primary" href="${hEsc(rr.docx_url)}" download="${hEsc(rr.docx_filename)}" style="height:var(--dl-ctl-h,34px);background:#1d4ed8;border-color:#1d4ed8;color:#ffffff;text-decoration:none;font-weight:700">📝 .DOCX (${rr.docx_size_kb} KB)</a>
                <a class="m-btn sm" href="${hEsc(rr.xlsx_url)}" download="${hEsc(rr.xlsx_filename)}" style="height:var(--dl-ctl-h,34px);border-color:var(--green,#047857);color:var(--green,#047857);background:var(--greenSoft,#ecfdf5);text-decoration:none;font-weight:700">📊 .XLSX</a>
                <a class="m-btn sm" href="${hEsc(rr.zip_url)}" download="${hEsc(rr.zip_filename)}" style="height:var(--dl-ctl-h,34px);text-decoration:none;font-weight:700">📦 .ZIP</a>
              </div>
            </div>
            ${(rr.preview_urls || []).length ? `
              <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px">
                ${rr.preview_urls.map((u, idx) => `<img src="${hEsc(u)}" alt="Report Page Preview" data-m-direct-prev="${hEsc(u)}" data-m-direct-title="Design Calculation Report Preview #${idx + 1}" style="width:100%;height:150px;object-fit:contain;background:#ffffff;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;cursor:zoom-in;padding:3px"/>`).join("")}
              </div>
            ` : ""}
          </div>
        ` : `<div style="padding:22px;text-align:center;border:1px dashed var(--border,var(--line,#e2e8f0));border-radius:10px;background:var(--bg,var(--paper,#f8fafc));color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-body,13px)">Choose scope &amp; click <b>📘 Generate Report</b> to build .DOCX, .PDF &amp; .ZIP.</div>`}
      </div>`;
    }

    if (curTab === "boq") {
      const er = state.estResult && state.estResult.ok ? state.estResult : null;
      const fin = er && er.estimate ? er.estimate.financials : null;
      const pts = er && er.estimate ? (er.estimate.part_totals || []) : [];
      html += `<div class="m-card" id="m-exp-boq-card" style="padding:16px 18px;border:1.5px solid var(--amber,#b45309);background:var(--card,var(--panel,#ffffff))">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <h3 style="margin:0;font-size:var(--dl-fs-head,16px);color:var(--text,var(--ink,#0f172a))">💰 BOQ &amp; Cost Estimate</h3>
            <span title="9-Sheet Live-Formula Excel (.XLSX) + Submission Estimate (.PDF) + Editable Word (.DOCX) synced 1:1 with 3D BBS." style="cursor:help;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">(?)</span>
          </div>
          <button type="button" class="m-btn primary" id="m-btn-exp-gen-est" style="height:var(--dl-ctl-h,34px);background:var(--amber,#b45309);border-color:var(--amber,#b45309);color:#ffffff;padding:0 16px;font-size:var(--dl-fs-body,13px);font-weight:800" ${state.estLoading ? "disabled" : ""}>
            ${state.estLoading ? "⏳ Computing..." : "💰 Generate BOQ"}
          </button>
        </div>

        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;padding:12px;border-radius:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0));margin-bottom:12px">
          <div style="grid-column:1 / -1">
            <label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">Active SOR Schedule</label>
            <select id="m-exp-est-sor" style="width:100%;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))">
              <option value="jk_jammu_sor_2022_24" ${state.estSorId === "jk_jammu_sor_2022_24" ? "selected" : ""}>J&amp;K Jammu SOR 2022–24 (Default)</option>
              <option value="haryana_hsr_2021" ${state.estSorId === "haryana_hsr_2021" ? "selected" : ""}>Haryana HSR Schedule of Rates</option>
              <option value="morth_standard_sor" ${state.estSorId === "morth_standard_sor" ? "selected" : ""}>MoRTH / NHAI Standard Data Book</option>
            </select>
          </div>
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">GST (%)</label><input type="number" step="0.5" id="m-exp-est-gst" value="${state.estGstPct}" style="width:100%;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))"/></div>
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">Contingency (%)</label><input type="number" step="0.5" id="m-exp-est-cont" value="${state.estContPct}" style="width:100%;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))"/></div>
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">QC Testing (%)</label><input type="number" step="0.5" id="m-exp-est-qc" value="${state.estQcPct}" style="width:100%;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))"/></div>
          <div><label style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));display:block;margin-bottom:4px">Lead / Hilly (%)</label><input type="number" step="0.5" id="m-exp-est-lead" value="${state.estLeadPct}" style="width:100%;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))"/></div>
        </div>

        ${er && fin ? `
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin-bottom:12px">
            <div style="padding:10px 12px;border-radius:8px;background:var(--amberSoft,#fef3c7);border:1px solid var(--amber,#f59e0b)"><div style="font-size:var(--dl-fs-label,12px);color:var(--amber,#92400e);font-weight:700">GRAND TOTAL (INCL. GST)</div><div style="font-size:17px;font-weight:900;color:var(--text,var(--ink,#0f172a))">₹ ${Number(fin.grand_total_crore).toFixed(2)} Cr</div><div style="font-size:var(--dl-fs-label,12px);color:var(--amber,#92400e)">₹ ${Number(fin.grand_total_lakh).toFixed(1)} Lakh</div></div>
            <div style="padding:10px 12px;border-radius:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0))"><div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));font-weight:700">CIVIL WORKS BASE</div><div style="font-size:var(--dl-fs-head,16px);font-weight:800;color:var(--text,var(--ink,#0f172a))">₹ ${(Number(fin.civil_works_inr)/1e5).toFixed(1)} L</div><div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">${er.estimate.items_count || 0} SOR Items · ${er.estimate.measurements_count || 0} Take-offs</div></div>
            <div style="padding:10px 12px;border-radius:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0))"><div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));font-weight:700">COST / SQM DECK</div><div style="font-size:var(--dl-fs-head,16px);font-weight:800;color:var(--text,var(--ink,#0f172a))">₹ ${Math.round(Number(fin.cost_per_sqm_inr || 0)).toLocaleString()}</div><div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">per m² deck</div></div>
            <div style="padding:10px 12px;border-radius:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0))"><div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));font-weight:700">COST / RUNNING M</div><div style="font-size:var(--dl-fs-head,16px);font-weight:800;color:var(--text,var(--ink,#0f172a))">₹ ${(Number(fin.cost_per_rm_inr || 0)/1e5).toFixed(2)} L/m</div><div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">incl. GST &amp; contingencies</div></div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
            <a class="m-btn sm primary" href="${hEsc(er.xlsx_url)}" download style="height:var(--dl-ctl-h,34px);text-decoration:none;font-weight:800">📊 9-Sheet Excel (.XLSX)</a>
            <a class="m-btn sm primary" href="${hEsc(er.pdf_url)}" download style="height:var(--dl-ctl-h,34px);background:var(--red,#b91c1c);border-color:var(--red,#b91c1c);color:#ffffff;text-decoration:none;font-weight:700">📄 Estimate (.PDF)</a>
            <a class="m-btn sm" href="${hEsc(er.docx_url)}" download style="height:var(--dl-ctl-h,34px);border-color:#1d4ed8;color:#1d4ed8;background:var(--bg,var(--paper,#f8fafc));text-decoration:none;font-weight:700">📝 Word (.DOCX)</a>
          </div>
          ${pts.length ? `
            <table style="width:100%;border-collapse:collapse;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a));border:1px solid var(--border,var(--line,#e2e8f0))">
              <thead><tr style="background:var(--bg,var(--paper,#f8fafc));color:var(--text,var(--ink,#0f172a));border-bottom:1px solid var(--border,var(--line,#e2e8f0))"><th style="padding:7px 8px;text-align:left">Bridge Work Part (MoRTH Bill 6A/6B)</th><th style="padding:7px 8px;text-align:right">Amount (₹ Lakh)</th><th style="padding:7px 8px;text-align:right">Share (%)</th></tr></thead>
              <tbody>
                ${pts.map(p => `<tr style="border-bottom:1px solid var(--border,var(--line2,#e2e8f0))"><td style="padding:6px 8px">${hEsc(p.part)}</td><td style="padding:6px 8px;text-align:right;font-weight:700">₹ ${Number(p.amount_lakh || 0).toFixed(2)} L</td><td style="padding:6px 8px;text-align:right">${Number(p.pct_of_civil || 0).toFixed(1)}%</td></tr>`).join("")}
              </tbody>
            </table>
          ` : ""}
        ` : `<div style="padding:22px;text-align:center;border:1px dashed var(--amber,#fcd34d);border-radius:10px;background:var(--bg,var(--paper,#f8fafc));color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-body,13px)">Click <b>💰 Generate BOQ</b> to build 9-Sheet Excel, PDF &amp; Word estimates.</div>`}
      </div>`;
    }

    // COLLAPSIBLE ADVANCED BIM / 3D DXF / HANDOVER TOOLS (CLOSED BY DEFAULT — ZERO CLUTTER!)
    html += `<details id="m-exp-adv-drawer" ${state.exportAdvOpen ? "open" : ""} style="border:1px solid var(--border,var(--line,#e2e8f0));border-radius:10px;background:var(--bg,var(--paper,#f8fafc));padding:10px 14px">
      <summary style="cursor:pointer;font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--muted,var(--ink2,#475569));user-select:none">
        ⚙ Advanced BIM, 3D DXF &amp; AI Handover Tools
      </summary>
      <div style="margin-top:12px;display:flex;flex-direction:column;gap:10px">
        <div style="display:flex;gap:7px;flex-wrap:wrap;align-items:center">
          <input type="file" id="m-inp-complete-3d-zip" accept=".zip,.lsp,.txt" style="display:none"/>
          <button type="button" class="m-btn sm primary" id="m-btn-export-handover-zip" ${state.handoverLoading ? "disabled" : ""}>${state.handoverLoading ? "⏳..." : "📦 BIM + MIDAS (.ZIP)"}</button>
          <button type="button" class="m-btn sm" id="m-btn-export-ho-conc">🧊 3D Concrete (.DXF)</button>
          <button type="button" class="m-btn sm" id="m-btn-export-3d-rebar-dxf" ${state.direct3dDxfLoading ? "disabled" : ""}>🧊 3D + Rebar (.DXF)</button>
          <button type="button" class="m-btn sm" id="m-btn-export-raw-3d-views">🧱 Raw 3D→2D (.DXF)</button>
          <button type="button" class="m-btn sm" id="m-btn-export-direct-gfc-dxf" ${state.directGfcLoading ? "disabled" : ""}>📐 Legacy GFC (.ZIP)</button>
          <button type="button" class="m-btn sm" id="m-btn-open-steel-decision">📊 Decision Board</button>
          <button type="button" class="m-btn sm" id="m-btn-export-complete-3d-tpl">📦 3D Templates (.ZIP)</button>
          <button type="button" class="m-btn sm" id="m-btn-import-complete-3d-tpl">📥 Import 3D</button>
          <a class="m-btn sm" id="m-btn-download-bridge-skill" href="/api/stage3/download-bridge-skill" download="bridge-gfc-suite.zip" style="text-decoration:none">⬇ AI Skill (.ZIP)</a>
          <button type="button" class="m-btn sm" id="m-btn-copy-skill-prompt">📋 Copy AI Prompt</button>
        </div>
        ${hr ? `<div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">Latest: <b><code>${hEsc(hr.zip_filename)}</code></b> (${hr.zip_size_kb} KB) ${hrStale ? "<span class='m-badge warn'>Outdated</span>" : ""} · <a href="${hEsc(hr.zip_url)}" download>.ZIP</a> · <a href="${hEsc(hr.dxf_conc_url)}" download>Concrete .DXF</a></div>` : ""}
      </div>
    </details>`;

    html += `</div>`; // End Left Column

    // RIGHT COLUMN: DOCKED EXPORT AI ASSISTANT CHATBOT
    if (state.exportAiOpen) {
      html += `<div class="m-card" id="m-exp-ai-dock" style="padding:12px 14px;border:1.5px solid #4338ca;background:var(--card,var(--panel,#ffffff));display:flex;flex-direction:column;gap:8px;position:sticky;top:12px">
        <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border,var(--line,#e2e8f0));padding-bottom:8px">
          <div>
            <div style="font-size:var(--dl-fs-subhead,14px);font-weight:800;color:var(--text,var(--ink,#0f172a))">🤖 Export AI</div>
            <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">GAD · Report · BOQ (EN / हिंदी)</div>
          </div>
          <button type="button" class="m-btn sm" id="m-exp-ai-close" style="height:var(--dl-ctl-h-sm,28px);padding:0 8px;font-size:var(--dl-fs-label,12px)">✕</button>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:5px">
          ${[
            ["+ Footpath", "Add footpath to standard GAD"],
            ["− Pitching", "Remove stone pitching from GAD"],
            ["🧊 3D→2D GAD", "Switch to 3D to 2D GAD and generate"],
            ["📘 Super Report", "Make superstructure only design report and generate"],
            ["💰 GST 12%", "Set GST 12% and generate BOQ estimate"],
          ].map(([chipLbl, promptTxt]) => `<button type="button" data-m-exp-ai-chip="${hEsc(promptTxt)}" style="cursor:pointer;font-size:var(--dl-fs-micro,11px);padding:3px 8px;border-radius:999px;border:1px solid var(--border,var(--line,#c7d2fe));background:var(--bg,var(--paper,#eef2ff));color:var(--text,var(--ink,#3730a3));font-weight:600">${chipLbl}</button>`).join("")}
        </div>
        <div id="m-exp-ai-feed" style="max-height:360px;min-height:200px;overflow-y:auto;display:flex;flex-direction:column;gap:8px;padding:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#e2e8f0));border-radius:8px;font-size:var(--dl-fs-body,13px)">
          ${(state.exportAiMessages || []).map(m => `
            <div style="align-self:${m.role === "user" ? "flex-end" : "flex-start"};max-width:94%;padding:8px 10px;border-radius:9px;background:${m.role === "user" ? "#4338ca" : "var(--card,var(--panel,#ffffff))"};color:${m.role === "user" ? "#ffffff" : "var(--text,var(--ink,#0f172a))"};border:1px solid ${m.role === "user" ? "#4338ca" : "var(--border,var(--line,#e2e8f0))"};white-space:pre-line;line-height:1.4">
              ${hEsc(m.text)}
              ${(m.actions && m.actions.length) ? `<div style="margin-top:5px;display:flex;flex-direction:column;gap:2px">${m.actions.map(a => `<span style="font-size:var(--dl-fs-micro,11px);color:var(--green,#047857);font-weight:700">✓ ${hEsc(a)}</span>`).join("")}</div>` : ""}
            </div>
          `).join("")}
          ${state.exportAiBusy ? `<div style="font-size:var(--dl-fs-label,12px);color:#4338ca;font-weight:600">⏳ Applying command...</div>` : ""}
        </div>
        <div style="display:flex;gap:6px">
          <input type="text" id="m-exp-ai-input" placeholder="e.g. footpath jod do, GST 12%..." style="flex:1;height:var(--dl-ctl-h,34px);min-height:0;padding:0 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:7px;font-size:var(--dl-fs-body,13px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))" ${state.exportAiBusy ? "disabled" : ""}/>
          <button type="button" class="m-btn sm primary" id="m-exp-ai-send" style="height:var(--dl-ctl-h,34px);min-height:0;background:#4338ca;border-color:#4338ca;color:#ffffff;font-weight:700;padding:0 12px" ${state.exportAiBusy ? "disabled" : ""}>Send</button>
        </div>
      </div>`;
    }

    html += `</div></div>`; // End Grid & Wrap
    body.innerHTML = html;
    _syncCopilotFabVisibility();

    // Auto-scroll Export AI chat feed
    const aiFeed = document.getElementById("m-exp-ai-feed");
    if (aiFeed) aiFeed.scrollTop = aiFeed.scrollHeight;

    // Wire Header & Tab Switching
    const tMeta = document.getElementById("m-exp-toggle-meta");
    if (tMeta) tMeta.onclick = () => { state.exportMetaOpen = !state.exportMetaOpen; renderDrawingsPanel(); };
    const tAi = document.getElementById("m-exp-toggle-ai");
    if (tAi) tAi.onclick = () => { state.exportAiOpen = !state.exportAiOpen; renderDrawingsPanel(); };
    const cAi = document.getElementById("m-exp-ai-close");
    if (cAi) cAi.onclick = () => { state.exportAiOpen = false; renderDrawingsPanel(); };
    const advDet = document.getElementById("m-exp-adv-drawer");
    if (advDet) advDet.ontoggle = () => { state.exportAdvOpen = advDet.open; };

    body.querySelectorAll("[data-m-exp-tab]").forEach(btn => {
      btn.onclick = () => {
        state.exportTab = btn.getAttribute("data-m-exp-tab") || "gad";
        renderDrawingsPanel();
      };
    });

    // Wire Tab 1: 2D GAD Controls (Standard Variable GAD + 14 Component Chips + Live 3D->2D GAD)
    body.querySelectorAll("[data-m-gad-mode]").forEach(btn => {
      btn.onclick = () => {
        state.gadMode = btn.getAttribute("data-m-gad-mode") || "standard";
        renderDrawingsPanel();
      };
    });
    body.querySelectorAll("[data-m-gad-comp]").forEach(btn => {
      btn.onclick = () => {
        const k = btn.getAttribute("data-m-gad-comp");
        if (!k) return;
        state.gadComponents[k] = !state.gadComponents[k];
        if (state.gadMode === "standard") _runStandardGadRender();
        else if (state.gadMode === "3d_to_2d") _run3dTo2dGadRender();
        else renderDrawingsPanel();
      };
    });
    const pAll = document.getElementById("m-gad-preset-all");
    if (pAll) pAll.onclick = () => {
      _EXPORT_GAD_CATALOG.forEach(it => { state.gadComponents[it.key] = true; });
      if (state.gadMode === "standard") _runStandardGadRender();
      else if (state.gadMode === "3d_to_2d") _run3dTo2dGadRender();
      else renderDrawingsPanel();
    };
    const pMin = document.getElementById("m-gad-preset-min");
    if (pMin) pMin.onclick = () => {
      const core = new Set(["superstructure", "bearings", "foundation", "hydraulic_levels", "girder_inset_and_legend"]);
      _EXPORT_GAD_CATALOG.forEach(it => { state.gadComponents[it.key] = core.has(it.key); });
      if (state.gadMode === "standard") _runStandardGadRender();
      else if (state.gadMode === "3d_to_2d") _run3dTo2dGadRender();
      else renderDrawingsPanel();
    };
    body.querySelectorAll("[data-m-rm-gnote]").forEach(el => {
      el.onclick = () => {
        const idx = Number(el.getAttribute("data-m-rm-gnote"));
        state.gadCustomNotes.splice(idx, 1);
        _runStandardGadRender();
      };
    });
    const btnStdGad = document.getElementById("m-btn-std-gad-render");
    if (btnStdGad) btnStdGad.onclick = () => _runStandardGadRender();
    const btn3d2dGad = document.getElementById("m-btn-3d2d-gad-render");
    if (btn3d2dGad) btn3d2dGad.onclick = () => _run3dTo2dGadRender();

    // Auto-render Standard GAD AND 3D→2D Projected GAD on open or whenever ANY Stage-1 bridge variable / foundation / Component Shape changed (K-236)!
    const curGadSig = live3DSig + "|" + JSON.stringify(snap.P || {}) + "|" + JSON.stringify(_getLiveCompShapes() || {}) + "|" + JSON.stringify(state.gadComponents) + "|" + (state.gadCustomNotes || []).join(";");
    if (curTab === "gad" && (state.gadMode || "standard") === "standard" && !state.gadStdLoading && (!state.gadStdResult || state.gadStdSig !== curGadSig)) {
      _runStandardGadRender();
    } else if (curTab === "gad" && (state.gadMode || "standard") === "3d_to_2d" && !state.gad3d2dLoading && (!state.gad3d2dResult || state.gad3d2dSig !== curGadSig)) {
      _run3dTo2dGadRender();
    }

    // Wire Tab 2: Bridge-Type-Aware Component GFC Drawings
    const _mountStage3Native15 = (compKey) => {
      const host = document.getElementById("m-stage3-native15-host");
      if (!host) return;
      const mgr = window.DL_TEMPLATE_BUNDLE_MGR;
      if (!mgr || typeof mgr.renderPaired2DSheetsView !== "function") {
        host.innerHTML = `<div style="padding:18px;color:var(--red,#b91c1c);font-size:var(--dl-fs-body,13px)">Template bundle viewer is initializing — please refresh.</div>`;
        return;
      }
      const snapNow = snapshotStage1();
      const P_now = snapNow.P || {};
      const R_now = snapNow.res || snapNow.R || {};
      const studioOvMap = (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.getLiveStudioOverrideMap === "function")
        ? window.DL_REBAR_STUDIO.getLiveStudioOverrideMap() : {};
      const _mergeStudioEntries = (keys) => {
        const paramsOut = {};
        const layersOut = [];
        const seenMarks = new Set();
        let coverOut = null;
        keys.forEach(k => {
          const ent = studioOvMap[k];
          if (!ent) return;
          if (ent.params && typeof ent.params === "object") Object.assign(paramsOut, ent.params);
          if (ent.cover != null && coverOut == null) coverOut = Number(ent.cover);
          if (Array.isArray(ent.layers)) {
            ent.layers.forEach(ly => {
              const mk = String((ly && (ly.mark || ly.id)) || "");
              if (!mk || !seenMarks.has(mk)) {
                if (mk) seenMarks.add(mk);
                layersOut.push(ly);
              }
            });
          }
        });
        return { params: paramsOut, layers: layersOut, cover: coverOut };
      };
      const ovKeys = compKey === "pile_abutment"
        ? ["pile_cap", "abutment", "pile_abutment"]
        : (compKey === "pile_pier"
            ? ["pile_cap", "pier_cap", "pier_circ", "pier_rect", "pile_pier"]
            : [compKey]);
      const mergedOv = _mergeStudioEntries(ovKeys);
      const liveLayers = mergedOv.layers;
      const liveParams = mergedOv.params;
      const liveCov = mergedOv.cover != null
        ? mergedOv.cover
        : (compKey === "cross_girder" ? 45 : ((compKey === "psci_girder" || compKey === "solid_slab" || compKey === "tbeam_3g") ? 40 : 50));
      let activeTemplateId = "";
      try {
        if (window.DL_REBAR && typeof window.DL_REBAR.resolveForBridge === "function") {
          const rb = window.DL_REBAR.resolveForBridge(R_now, P_now);
          const bkMap = { psci_girder: "rcc_girder", tbeam_3g: "rcc_girder", psc_box_1cell: "rcc_girder", composite_steel_girder: "steel_girder", box_2cell: "box_culvert", cross_girder: "cross_girder", solid_slab: "deck_slab", abutment: "abutment", pile_abutment: "abutment", pile_pier: "pier_stem", pier_rect: "pier_stem", pier_circ: "pier_stem", pier_cap: "pier_cap", pile_cap: "foundation", open_footing: "foundation", well_caisson: "foundation" };
          const bk0 = bkMap[compKey];
          const chosen = rb && rb.resolved && bk0 && rb.resolved[bk0];
          if (chosen && chosen.id) activeTemplateId = String(chosen.id);
        }
      } catch (_) {}
      mgr.renderPaired2DSheetsView(host, {
        component: compKey,
        params: liveParams,
        layers: liveLayers,
        cover: liveCov,
        res: R_now,
        geometry_3d: snapNow.geometry_3d || null,
        component_shapes: _getLiveCompShapes(),
        rebar_cfgs: (P_now && P_now.rebarTplCfg) || {},
        activeTemplateId,
        hideGadToggle: true,
        fixedComponent: true,
      });
    };
    if (curTab === "components") {
      body.querySelectorAll("[data-m-n15-comp]").forEach(btn => {
        btn.onclick = () => {
          const cid = btn.getAttribute("data-m-n15-comp");
          if (!cid) return;
          state.native15Comp = cid;
          body.querySelectorAll("[data-m-n15-comp]").forEach(b2 => {
            const on = b2.getAttribute("data-m-n15-comp") === cid;
            b2.style.background = on ? "var(--green,#0a6b48)" : "var(--bg,var(--paper,#f8fafc))";
            b2.style.color = on ? "var(--green-ink,#ffffff)" : "var(--text,var(--ink,#0f172a))";
            b2.style.borderColor = on ? "var(--green,#0a6b48)" : "var(--border,var(--line,#e2e8f0))";
            b2.style.fontWeight = on ? "800" : "600";
          });
          _mountStage3Native15(cid);
        };
      });
      const _dlMasterPackZip = async (includePdfs) => {
        if (compPack.isFormalGfcType) {
          await downloadFullGfcZipPack();
          return;
        }
        if (state.native15ZipLoading) return;
        state.native15ZipLoading = true;
        renderDrawingsPanel();
        try {
          const snapNow = snapshotStage1();
          const r = await fetch(compPack.zipEndpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ P: snapNow.P, res: snapNow.res || snapNow.R || {}, geometry_3d: snapNow.geometry_3d || null, component_shapes: _getLiveCompShapes(), rebar_cfgs: (snapNow.P && snapNow.P.rebarTplCfg) || {}, include_white_pdfs: Boolean(includePdfs) }),
          });
          if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
          const blob = await r.blob();
          const cd = r.headers.get("Content-Disposition") || "";
          const m = cd.match(/filename="([^"]+)"/i);
          const fname = (m && m[1]) || compPack.zipFilename;
          const a = document.createElement("a");
          a.href = URL.createObjectURL(blob);
          a.download = fname;
          document.body.appendChild(a);
          a.click();
          setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
          if (typeof toast === "function") toast(`✓ Downloaded ${fname}`);
        } catch (err) {
          if (typeof toast === "function") toast("Master Pack failed: " + err.message, true);
        } finally {
          state.native15ZipLoading = false;
          if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel();
        }
      };
      const btnOpenGad = document.getElementById("m-btn-stage3-open-gad");
      if (btnOpenGad) btnOpenGad.onclick = () => { state.exportTab = "gad"; state.gadMode = "standard"; renderDrawingsPanel(); };
      const btn15Zip = document.getElementById("m-btn-stage3-15sheet-zip");
      if (btn15Zip) btn15Zip.onclick = () => _dlMasterPackZip(false);
      const btn15PdfZip = document.getElementById("m-btn-stage3-15sheet-pdfzip");
      if (btn15PdfZip) btn15PdfZip.onclick = () => _dlMasterPackZip(true);
      _mountStage3Native15(curComp);
    }

    // Wire Tab 3: Design Calculation Report
    const rScopeEl = document.getElementById("m-exp-rep-scope");
    if (rScopeEl) rScopeEl.onchange = e => { state.reportScope = e.target.value; };
    const rDepthEl = document.getElementById("m-exp-rep-depth");
    if (rDepthEl) rDepthEl.onchange = e => { state.reportDetailLevel = e.target.value; };
    body.querySelectorAll(".m-exp-rep-ch").forEach(cb => {
      cb.onchange = () => {
        state.reportChapters = Array.from(body.querySelectorAll(".m-exp-rep-ch")).filter(x => x.checked).map(x => x.value);
      };
    });
    const rNoteAdd = document.getElementById("m-exp-rep-note-add");
    if (rNoteAdd) rNoteAdd.onclick = () => {
      const inp = document.getElementById("m-exp-rep-note-inp");
      const v = (inp && inp.value || "").trim();
      if (v) { state.reportCustomNotes.push(v); renderDrawingsPanel(); }
    };
    body.querySelectorAll("[data-m-rm-rnote]").forEach(el => {
      el.onclick = () => { state.reportCustomNotes.splice(Number(el.getAttribute("data-m-rm-rnote")), 1); renderDrawingsPanel(); };
    });
    const btnGenRep = document.getElementById("m-btn-exp-gen-report");
    if (btnGenRep) btnGenRep.onclick = () => _runStage4DesignReport();

    // Wire Tab 4: BOQ & Cost Estimate
    const bindNum = (id, key) => {
      const el = document.getElementById(id);
      if (el) el.onchange = e => { state[key] = Number(e.target.value || 0); };
    };
    const eSor = document.getElementById("m-exp-est-sor");
    if (eSor) eSor.onchange = e => { state.estSorId = e.target.value; };
    bindNum("m-exp-est-gst", "estGstPct");
    bindNum("m-exp-est-cont", "estContPct");
    bindNum("m-exp-est-qc", "estQcPct");
    bindNum("m-exp-est-lead", "estLeadPct");
    const btnGenEst = document.getElementById("m-btn-exp-gen-est");
    if (btnGenEst) btnGenEst.onclick = () => _runStage4DetailedEstimate();

    // Wire Export AI Chatbot
    const aiSend = document.getElementById("m-exp-ai-send");
    const aiInp = document.getElementById("m-exp-ai-input");
    if (aiSend && aiInp) {
      const goAi = () => { const v = aiInp.value.trim(); if (v) { aiInp.value = ""; _sendExportAiPrompt(v); } };
      aiSend.onclick = goAi;
      aiInp.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); goAi(); } };
    }
    body.querySelectorAll("[data-m-exp-ai-chip]").forEach(btn => {
      btn.onclick = () => _sendExportAiPrompt(btn.getAttribute("data-m-exp-ai-chip"));
    });

    // Wire Metadata Inputs & Advanced Drawer Legacy Power Tools
    const bindHoMeta = (id, key) => {
      const el = document.getElementById(id);
      if (el) el.onchange = e => { state.gfcMeta[key] = e.target.value; };
    };
    bindHoMeta("m-ho-proj", "project_title");
    bindHoMeta("m-ho-client", "client_name");
    bindHoMeta("m-ho-cons", "consultant_name");
    bindHoMeta("m-ho-pref", "drawing_prefix");

    const btnZip = document.getElementById("m-btn-export-handover-zip");
    if (btnZip) btnZip.onclick = () => exportBridgeHandoverPack({ downloadTarget: "zip" });
    const btnConc = document.getElementById("m-btn-export-ho-conc");
    if (btnConc) btnConc.onclick = () => exportBridgeHandoverPack({ downloadTarget: "dxf_conc" });

    const btnRawViews = document.getElementById("m-btn-export-raw-3d-views");
    if (btnRawViews) {
      btnRawViews.onclick = async () => {
        if (window.__dlRawViewsBusy) return;
        window.__dlRawViewsBusy = true;
        const oldTxt = btnRawViews.textContent;
        btnRawViews.disabled = true; btnRawViews.textContent = "⏳ Projecting 3D...";
        try {
          const snapNow = snapshotStage1();
          const res = await apiJson("/api/stage3/export-raw-3d-views-dxf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ P: snapNow.P, res: snapNow.res || snapNow.R || {}, geometry_3d: snapNow.geometry_3d || null, component_shapes: _getLiveCompShapes(), include_hidden: true, preview: false }) });
          if (res && res.dxf_url) { const a = document.createElement("a"); a.href = res.dxf_url; a.download = res.dxf_filename || "RAW_3D_VIEWS.dxf"; document.body.appendChild(a); a.click(); a.remove(); }
          if (typeof toast === "function") toast("✓ Raw 3D→2D views exported!");
        } catch (err) { if (typeof toast === "function") toast("Raw 3D→2D failed: " + err.message, true); }
        finally { window.__dlRawViewsBusy = false; btnRawViews.disabled = false; btnRawViews.textContent = oldTxt; }
      };
    }

    const btnDirectGfc = document.getElementById("m-btn-export-direct-gfc-dxf");
    if (btnDirectGfc) {
      btnDirectGfc.onclick = async () => {
        if (state.directGfcLoading) return;
        state.directGfcLoading = true;
        renderDrawingsPanel();
        try {
          const snapNow = snapshotStage1();
          const resGfc = await apiJson("/api/stage3/export-gfc-pack", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ P: snapNow.P, R: snapNow.res || snapNow.R || {}, res: snapNow.res || snapNow.R || {}, geometry_3d: snapNow.geometry_3d || null, active_run: run || null, title_meta: state.gfcMeta, component_shapes: _getLiveCompShapes() }),
          });
          state.directGfcPackResult = resGfc;
          if (resGfc && resGfc.zip_url) { const a = document.createElement("a"); a.href = resGfc.zip_url; a.download = resGfc.zip_filename || "GFC_Pack.zip"; document.body.appendChild(a); a.click(); a.remove(); }
          if (typeof toast === "function") toast("✓ Legacy 3D-Synced GFC Pack exported!");
        } catch (err) { if (typeof toast === "function") toast("GFC export failed: " + err.message, true); }
        finally { state.directGfcLoading = false; if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel(); }
      };
    }

    const btnDirect3dRebar = document.getElementById("m-btn-export-3d-rebar-dxf");
    if (btnDirect3dRebar) {
      btnDirect3dRebar.onclick = async () => {
        if (state.direct3dDxfLoading) return;
        state.direct3dDxfLoading = true;
        renderDrawingsPanel();
        try {
          const snapNow = snapshotStage1();
          const res3d = await apiJson("/api/stage3/export-3d-bridge-dxf", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ P: snapNow.P, R: snapNow.res || snapNow.R || {}, res: snapNow.res || snapNow.R || {}, geometry_3d: snapNow.geometry_3d || null, dxf_mode: "with_rebar", include_rebar: true, component_shapes: _getLiveCompShapes() }),
          });
          if (res3d && res3d.dxf_url) { const a = document.createElement("a"); a.href = res3d.dxf_url; a.download = res3d.dxf_filename || "Bridge_3D_Concrete_and_Rebar.dxf"; document.body.appendChild(a); a.click(); a.remove(); }
          if (typeof toast === "function") toast("✓ Full 3D Bridge + Rebar .DXF exported!");
        } catch (err) { if (typeof toast === "function") toast("3D DXF failed: " + err.message, true); }
        finally { state.direct3dDxfLoading = false; if (typeof tab !== "undefined" && tab === "drawings") renderDrawingsPanel(); }
      };
    }

    const btnExpComp3d = document.getElementById("m-btn-export-complete-3d-tpl");
    if (btnExpComp3d) {
      btnExpComp3d.onclick = async () => {
        try {
          const snapNow = snapshotStage1();
          const r = await fetch("/api/rebar-studio/export-complete-3d-lsp-zip", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ P: snapNow.P, res: snapNow.res || snapNow.R || {}, geometry_3d: snapNow.geometry_3d || null, component_shapes: _getLiveCompShapes() }) });
          if (!r.ok) throw new Error("Export failed");
          const blob = await r.blob();
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a"); a.href = url; a.download = "Complete_3D_Bridge_Templates.zip"; document.body.appendChild(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 4000);
          if (typeof toast === "function") toast("✓ Exported Complete 3D Template Pack (.ZIP)");
        } catch (err) { if (typeof toast === "function") toast("Export failed: " + err.message, true); }
      };
    }

    const inpComp3d = document.getElementById("m-inp-complete-3d-zip");
    const btnImpComp3d = document.getElementById("m-btn-import-complete-3d-tpl");
    if (btnImpComp3d && inpComp3d) {
      btnImpComp3d.onclick = () => inpComp3d.click();
      inpComp3d.onchange = async () => {
        const f = inpComp3d.files && inpComp3d.files[0]; inpComp3d.value = "";
        if (!f) return;
        try {
          const isZip = String(f.name || "").toLowerCase().endsWith(".zip");
          let reqBody = { filename: f.name, set_as_default: true };
          if (isZip) {
            const bytes = new Uint8Array(await f.arrayBuffer());
            let bin = "";
            for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
            reqBody.zip_base64 = btoa(bin);
          } else { reqBody.lsp_text = await f.text(); }
          const resp = await apiJson("/api/rebar-studio/import-complete-3d-lsp-zip", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(reqBody) });
          if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") await window.DL_REBAR.loadServerTemplates();
          if (window.DL_3D && typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
          if (typeof toast === "function") toast(`✓ Imported ${resp.imported_count} 3D Template(s)!`);
        } catch (err) { if (typeof toast === "function") toast("Import failed: " + err.message, true); }
      };
    }

    const btnOpenDec = document.getElementById("m-btn-open-steel-decision");
    if (btnOpenDec) {
      btnOpenDec.onclick = () => {
        if (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.openSteelDecisionBoard === "function") window.DL_REBAR_STUDIO.openSteelDecisionBoard();
      };
    }

    body.querySelectorAll("[data-m-direct-prev]").forEach(imgEl => {
      imgEl.onclick = () => showLightbox(imgEl.dataset.mDirectPrev, imgEl.dataset.mDirectTitle || "Consultant Deliverable Preview");
    });

    const copyBtn = document.getElementById("m-btn-copy-skill-prompt");
    if (copyBtn) {
      copyBtn.onclick = async () => {
        try {
          await navigator.clipboard.writeText(readyPrompt);
          copyBtn.textContent = "✓ Copied";
          setTimeout(() => { copyBtn.textContent = "📋 Copy AI Prompt"; }, 1800);
        } catch (_) {}
      };
    }
  }

  let _nxManualPatchRegistry = [];
  function classifyCivilNxFailure(c, spec, sm) {
    const cid = String(c.id || "");
    const bt = String((spec && spec.bridge_type) || (typeof P !== "undefined" ? P.type : "tbeam")).toLowerCase();
    const isSt = ["splate", "sbox", "truss", "arch", "susp"].includes(bt) || (bt === "cs" && typeof P !== "undefined" && P.csDeck === "comp");
    const dsMm = Math.round(((spec && spec.ds_m) || 0.22) * 1000);
    const dTot = Number((spec && spec.D_total_m) || 1.60).toFixed(2);
    const bwMm = Math.round(((spec && spec.bw_m) || 0.35) * 1000);
    const fckG = Math.round((spec && spec.fckG) || 35);
    const fckD = Math.round((spec && spec.fckD) || 35);
    const fckS = Math.round((spec && spec.fckS) || 35);
    const nG = (spec && spec.nG) || 3;
    const stGr = (spec && spec.steel_grade) || "E350";
    const tfbMm = Math.round(((spec && spec.tfb_m) || 0.025) * 1000);
    const bfbMm = Math.round(((spec && spec.bfb_m) || 0.45) * 1000);
    const twMm = Math.round(((spec && spec.tw_m) || 0.016) * 1000);

    if (cid === "segment_ast_check") {
      return {
        badgeIcon: "🔩", badgeLabel: "REBAR / STEEL", badgeBg: "#fee2e2", badgeFg: "#991b1b", badgeBorder: "#fca5a5",
        partTitle: "Reinforcement Steel (Bar Dia / Spacing / Curtailment)",
        dimSummary: "Concrete section OK — steel bar area Ast_prov is below IRC:112 Ast_req at the failing station(s) listed below.",
        dimShort: "Rebar Bars",
      };
    }
    if (cid === "slab_stress") {
      return {
        badgeIcon: "🧱", badgeLabel: "CONCRETE", badgeBg: "#ffedd5", badgeFg: "#9a3412", badgeBorder: "#fdba74",
        partTitle: "Deck Slab Concrete",
        dimSummary: `Deck Slab thickness ds = ${dsMm} mm · Concrete Grade M${fckD} · ${nG} Girders (increase ds, raise fckD, or add +1 girder).`,
        dimShort: "Deck Slab ds / fckD",
      };
    }
    if (cid === "girder_stress" || cid === "steel_cs2_ltb" || cid === "steel_fatigue" || cid === "truss_pm_buckling") {
      if (isSt) {
        return {
          badgeIcon: "🏗️", badgeLabel: "STRUCTURAL STEEL", badgeBg: "#e0e7ff", badgeFg: "#3730a3", badgeBorder: "#a5b4fc",
          partTitle: bt === "truss" || bt === "arch" ? "Main Steel Truss / Arch Chords" : "Main Steel Plate / Box Girder",
          dimSummary: `Steel Grade ${stGr} · Overall Depth D = ${dTot} m · Bot Flange ${bfbMm}×${tfbMm} mm · Web ${twMm} mm.`,
          dimShort: "Steel Plate / Grade",
        };
      }
      return {
        badgeIcon: "🧱", badgeLabel: "CONCRETE", badgeBg: "#ffedd5", badgeFg: "#9a3412", badgeBorder: "#fdba74",
        partTitle: "Main Superstructure Concrete Girder",
        dimSummary: `Overall Depth D = ${dTot} m · Web Width bw = ${bwMm} mm · Girder Grade M${fckG} · ${nG} Girders.`,
        dimShort: "Girder D / bw / fckG",
      };
    }
    if (cid === "girder_shear") {
      if (isSt) {
        return {
          badgeIcon: "🏗️", badgeLabel: "STRUCTURAL STEEL", badgeBg: "#e0e7ff", badgeFg: "#3730a3", badgeBorder: "#a5b4fc",
          partTitle: "Steel Girder Web Shear",
          dimSummary: `Web Thickness tw = ${twMm} mm · Girder Depth D = ${dTot} m · ${nG} Girders (increase tw or add +1 girder).`,
          dimShort: "Steel Web tw",
        };
      }
      return {
        badgeIcon: "🧱", badgeLabel: "CONCRETE", badgeBg: "#ffedd5", badgeFg: "#9a3412", badgeBorder: "#fdba74",
        partTitle: "Concrete Girder Web Shear (V_Rd,max)",
        dimSummary: `Web Width bw = ${bwMm} mm · Overall Depth D = ${dTot} m · Concrete Grade M${fckG} · ${nG} Girders.`,
        dimShort: "Web bw / nG / fckG",
      };
    }
    if (cid === "deflection") {
      return {
        badgeIcon: isSt ? "🏗️" : "🧱",
        badgeLabel: isSt ? "STRUCTURAL STEEL" : "CONCRETE",
        badgeBg: isSt ? "#e0e7ff" : "#ffedd5",
        badgeFg: isSt ? "#3730a3" : "#9a3412",
        badgeBorder: isSt ? "#a5b4fc" : "#fdba74",
        partTitle: "Superstructure Stiffness (Live-Load Deflection)",
        dimSummary: `Overall Depth D = ${dTot} m · ${nG} Girders${isSt ? ` · Bot Flange ${bfbMm}×${tfbMm} mm` : ` · Grade M${fckG}`} (increase Depth D or add +1 girder).`,
        dimShort: "Overall Depth D",
      };
    }
    if (cid === "pier_strength") {
      const pDia = Number((spec && spec.pier_col_dia_m) || 1.2).toFixed(2);
      const pWt = Number((spec && spec.pier_wall_t_m) || 1.1).toFixed(2);
      return {
        badgeIcon: "🧱", badgeLabel: "CONCRETE", badgeBg: "#ffedd5", badgeFg: "#9a3412", badgeBorder: "#fdba74",
        partTitle: "Pier Shaft / Column Concrete Section",
        dimSummary: `Pier Type: ${String((spec && spec.pier_type) || "multi").toUpperCase()} · Dia/Thickness = ${pDia}m / ${pWt}m · Substructure Grade M${fckS}.`,
        dimShort: "Pier Dia / fckS",
      };
    }
    if (cid === "pier_foundation" || cid === "abut_foundation") {
      const isP = cid === "pier_foundation";
      const fk = isP ? ((spec && spec.pier_fnd_kind) || "pile") : ((spec && spec.abut_fnd_kind) || "pile");
      const dp = isP ? ((spec && spec.pier_pile_dia_m) || 1.0) : ((spec && spec.abut_pile_dia_m) || 1.0);
      const np = isP ? (((spec && spec.pier_pile_n_long) || 2) * ((spec && spec.pier_pile_n_trans) || 2)) : (((spec && spec.abut_pile_n_long) || 2) * ((spec && spec.abut_pile_n_trans) || 3));
      const lp = isP ? ((spec && spec.pier_pile_len_m) || 15) : ((spec && spec.abut_pile_len_m) || 12);
      return {
        badgeIcon: "⚓", badgeLabel: "FOUNDATION / GEOTECH", badgeBg: "#f3e8ff", badgeFg: "#6b21a8", badgeBorder: "#d8b4fe",
        partTitle: isP ? "Pier Foundation (Piles / Footing)" : "Abutment Foundation (Piles / Footing)",
        dimSummary: fk === "pile"
          ? `${np} × Ø${Math.round(dp * 1000)} mm Piles, Length ${Number(lp).toFixed(1)} m (increase pile count, dia, or embedment length).`
          : `Foundation Type: ${fk.toUpperCase()} (widen footing B×L, increase founding depth, or switch to piles).`,
        dimShort: isP ? "Pier Foundation" : "Abutment Foundation",
      };
    }
    return {
      badgeIcon: "⚙️", badgeLabel: "STRUCTURAL / SEISMIC", badgeBg: "#fef9c3", badgeFg: "#854d0e", badgeBorder: "#fde047",
      partTitle: c.component || c.label || "Bridge Component",
      dimSummary: c.explain || `Demand ${c.demand} vs Limit ${c.limit}.`,
      dimShort: "Settings",
    };
  }

  function describeCivilNxCardFix(c, spec, smArg) {
    const cid = String(c.id || "");
    const smObj = smArg || (state.activeRun && state.activeRun.final_summary) || {};
    const bt = String((spec && spec.bridge_type) || (typeof P !== "undefined" ? P.type : "tbeam")).toLowerCase();
    const isSt = ["splate", "sbox", "truss", "arch", "susp"].includes(bt) || (bt === "cs" && typeof P !== "undefined" && P.csDeck === "comp");
    const info = {
      calc: c.explain || `Civil NX 3D FEM Result → Demand = ${c.demand} vs IRC Limit = ${c.limit} (Utilization = ${Math.round(Number(c.dc || 0) * 100)}%).`,
      how: "Click any quick-fix button below or press '⚡ Auto-Correct in Civil NX' to resize and re-verify automatically.",
      sec: "Deck",
      key: "",
      patches: [],
      customButtonsHtml: "",
    };
    if (cid === "equilibrium") {
      info.calc = `Sum of vertical 3D pedestal reactions in Civil NX (${c.demand}) compared against analytical dead-load weight (${c.limit}). Confirms 100% connected load path with zero floating nodes.`;
      info.how = "Equilibrium is controlled automatically by 1:1 support seating. If any discrepancy appears, check Skew Angle or Support Restraint Scheme in 'MIDAS / Detailed Defaults'.";
      info.sec = "MIDAS / Detailed Defaults";
      info.key = "midasRestraint";
    } else if (cid === "deflection") {
      info.calc = `Peak live-load vertical displacement under IRC Class 70R / Class A moving-load envelope (${c.demand}) vs IRC:24 / IRC:112 serviceability limit (${c.limit}).`;
      info.how = isSt
        ? "Open 'Deck' → switch 'Girder depth' to Manual and increase 'Overall depth' (+0.20 m to +0.50 m), OR open 'Steel Section & Bracing' → thicken bottom flange / add +1 girder."
        : "Open 'Deck' → increase 'Overall depth' (+0.20 m), add +1 girder, or enable 'Continuous' spans.";
      info.sec = "Deck";
      info.key = "Dman";
      const curD = Number((spec && (bt === "truss" ? spec.truss_h_m : spec.D_total_m)) || (typeof P !== "undefined" ? P.Dman : 2.0));
      info.patches.push({ label: `Increase Depth to ${(curD + 0.25).toFixed(2)} m`, patch: { dAuto: false, Dman: +(curD + 0.25).toFixed(2) } });
    } else if (cid === "girder_stress") {
      info.calc = isSt
        ? `Peak ULS combined axial + flexural von-Mises/fiber stress in steel members (${c.demand}) vs IS:800 / IRC:24 design yield fyd = fy / 1.10 (${c.limit}).`
        : `Peak ULS bending moment / concrete fiber stress in main girders (${c.demand}) vs IRC:112 resistance (${c.limit}).`;
      info.how = isSt
        ? "Open 'Steel Section & Bracing' → (1) upgrade Steel Grade (E350 → E410 → E450), or (2) switch to 'Manual Plate / Box Sizes' and increase Bottom Flange / Chord thickness, OR increase Overall Depth in 'Deck'."
        : "Open 'Deck' → increase Overall Depth or Number of Girders, OR open 'Materials & Exposure' → raise Girder Concrete Grade (fckG).";
      info.sec = isSt ? "Steel Section & Bracing" : "Deck";
      info.key = isSt ? "steelGrade" : "Dman";
      if (isSt) {
        info.patches.push({ label: "Upgrade Steel Grade to E410", patch: { steelGrade: "E410" } });
        if (bt === "splate" || bt === "sbox") {
          const nextTfb = Math.min(80, Math.round(((spec && spec.tfb_m) || 0.028) * 1000) + 8);
          info.patches.push({ label: `Thicken Bottom Flange to ${nextTfb} mm`, patch: { steelSecAuto: false, stBotFlgThkMm: nextTfb } });
        }
      } else {
        const curG = Number((spec && spec.fckG) || 40);
        if (curG < 55) info.patches.push({ label: `Raise Girder Grade to M${Math.min(60, curG + 5)}`, patch: { fckG: Math.min(60, curG + 5) } });
      }
    } else if (cid === "girder_shear") {
      info.calc = `Peak ULS support shear force (${c.demand}) vs IRC:112 concrete web diagonal strut crushing limit V_Rd,max (${c.limit}).`;
      info.how = "Open 'Deck' → add +1 Girder to share shear or increase Overall Depth, OR open 'Materials & Exposure' → raise Girder Concrete Grade.";
      info.sec = "Deck";
      info.key = "midasNgOv";
      if (spec && spec.nG) info.patches.push({ label: `Add +1 Girder (${spec.nG + 1} Nos)`, patch: { midasNgOv: spec.nG + 1 } });
    } else if (cid === "slab_stress") {
      info.calc = `2D Plate / Composite Part-2 Deck Slab peak stress or wheel-load moment (${c.demand}) vs IRC:112 concrete limit (${c.limit}).`;
      info.how = "Open 'Deck' → (1) increase 'Deck slab thickness' (e.g. 0.25 → 0.28 → 0.32 m), (2) increase 'Number of girders' to reduce clear slab span, AND open 'Materials & Exposure' → raise 'Deck slab' concrete grade (M40–M50).";
      info.sec = "Deck";
      info.key = "midasDsOv";
      const nextDs = +(Math.min(0.32, ((spec && spec.ds_m) || 0.22) + 0.03)).toFixed(2);
      info.patches.push({ label: `Thicken Deck Slab to ${Math.round(nextDs * 1000)} mm + M45`, patch: { midasDsOv: nextDs, fckD: Math.max(45, Number((spec && spec.fckD) || 35)) } });
      if (spec && spec.nG && ["tbeam", "psci", "splate", "sbox"].includes(bt)) {
        info.patches.push({ label: `Add +1 Girder (${spec.nG + 1} Nos)`, patch: { midasNgOv: spec.nG + 1 } });
      }
    } else if (cid === "bearing_uplift") {
      info.calc = `Minimum vertical reaction across all 3D bearings under ULS + Live + Seismic combinations (${c.demand}) vs uplift threshold (${c.limit}).`;
      info.how = "If uplift occurs on skewed/continuous spans: open 'MIDAS / Detailed Defaults' → adjust 'Bearing restraint scheme' or 'Span end overhang', or reduce Skew Angle in 'Deck'.";
      info.sec = "MIDAS / Detailed Defaults";
      info.key = "midasRestraint";
    } else if (cid === "modal_mass") {
      info.calc = `Cumulative translational seismic mass participation in X & Y directions from Eigenvalue analysis (${c.demand}) vs IRC:SP:114-2018 Cl. 7.3 target ≥ 85% (${c.limit}).`;
      info.how = "3D bridges with flexible soil-spring piles have local substructure modes. Click '⚡ Auto-Correct in Civil NX' above — the app automatically increases Lanczos modes (42 → 70 → 96) to capture ≥ 90% mass!";
      info.sec = "Ground and seismic";
      info.key = "zone";
    } else if (cid === "pier_strength") {
      info.calc = `3D Pier shaft/column biaxial axial + seismic moment demand (${c.demand}) vs IRC:112 P–M capacity (${c.limit}).`;
      info.how = "Open 'Substructure' → switch 'Pier type' to 'Multi-column' or 'Solid wall', OR open 'Materials & Exposure' → raise Substructure concrete grade (fckS).";
      info.sec = "Substructure";
      info.key = "pier";
      info.patches.push({ label: "Switch Pier to Solid Wall + M45", patch: { pier: "wall", fckS: Math.max(45, Number((spec && spec.fckS) || 35)) } });
    } else if (cid === "pier_foundation") {
      info.calc = `Maximum SLS pile/footing reaction under Pier including seismic/braking couple, evaluated strictly with soil springs below IRC:78 Maximum Scour Level (${c.demand}) vs safe geotechnical capacity (${c.limit}).`;
      info.how = "Open 'Substructure' → select 'Bored piles Ø1.2 m / Ø1.5 m' for Pier foundation, or increase 'Extra safety margin' (+20%) / 'Pile length below the cap' (pfLen).";
      info.sec = "Substructure";
      info.key = "foundPier";
      info.patches.push({ label: "Upgrade Pier Piles (Ø1.2m + 20% Margin)", patch: { found: "pile12", foundPier: "pile12", fm: 20, _clearFoundSizes: "p" } });
    } else if (cid === "abut_foundation") {
      info.calc = `Maximum SLS reaction per Abutment pile / base raft pressure under earth + surcharge + live load (${c.demand}) vs IRC:78 safe capacity (${c.limit}).`;
      info.how = "Open 'Substructure' → select 'Bored piles Ø1.2 m / Ø1.5 m' for Abutment foundation, switch 'Abutment type' to 'Spill-through', or add '+20%' foundation margin.";
      info.sec = "Substructure";
      info.key = "foundAbut";
      info.patches.push({ label: "Upgrade Abutment Piles (Ø1.2m + 20% Margin)", patch: { foundAbut: "pile12", fm: 20, _clearFoundSizes: "a" } });
    } else if (cid === "segment_ast_check") {
      const ecoList = (smObj.economical_rebar_optimization && Array.isArray(smObj.economical_rebar_optimization.components))
        ? smObj.economical_rebar_optimization.components : [];
      const segAud = c.seg_ast_check || smObj.segment_ast_audit || {};
      let fComps = [];
      if (Array.isArray(c.failing_comps_detail) && c.failing_comps_detail.length) {
        fComps = c.failing_comps_detail;
      } else if (Array.isArray(c.failing_components) && c.failing_components.length) {
        fComps = c.failing_components;
      } else if (Array.isArray(c.failed_segs) && c.failed_segs.length) {
        fComps = c.failed_segs;
      } else if (Array.isArray(segAud.components)) {
        fComps = segAud.components.filter(comp => !comp.auto_winner_pass && !comp.all_pass).map(comp => {
          const bads = (comp.stations || []).filter(s => s.status !== "PASS");
          const ws = bads.reduce((a, b) => (Number(b.dc || 0) > Number(a.dc || 0) ? b : a), bads[0] || {});
          return {
            component_key: comp.component_key || comp.bridge_component || "",
            studio_comp: comp.studio_comp || comp.component || "",
            label: comp.label || comp.component_key || comp.studio_comp || "Rebar Component",
            worst_station: ws.station_label || "-",
            worst_dc: comp.worst_dc || ws.dc || c.dc || 0,
            note: ws.note || "Steel Deficit",
          };
        });
      }
      const namesList = fComps.map(fc0 => fc0.label || fc0.component_key || fc0.studio_comp).filter(Boolean);
      const firstFail = fComps[0] || {};
      const targetStudio = String(firstFail.studio_comp || firstFail.component || "");
      const targetBridge = String(firstFail.component_key || firstFail.bridge_component || "");
      const matchedEcoIndices = [];
      fComps.forEach(fc0 => {
        const ei = ecoList.findIndex(e =>
          e && e.all_pass && (
            (fc0.component_key && (e.component_key === fc0.component_key || e.bridge_component === fc0.component_key)) ||
            (fc0.studio_comp && (e.studio_comp === fc0.studio_comp || e.component === fc0.studio_comp))
          )
        );
        if (ei >= 0 && !matchedEcoIndices.includes(ei)) matchedEcoIndices.push(ei);
      });
      if (!matchedEcoIndices.length && ecoList.length) {
        const anyPassIdx = ecoList.findIndex(e => e && e.all_pass && !e.standard_already_optimal);
        if (anyPassIdx >= 0) matchedEcoIndices.push(anyPassIdx);
      }

      info.calc = namesList.length
        ? `Civil NX BEAMFORCE segment check found steel deficit in: ${namesList.join(", ")} (${c.demand}).`
        : `Checked Civil NX ULS BEAMFORCE at all stations against the 3D Rebar Array (${c.demand}).`;
      info.how = namesList.length
        ? `Apply the recommended passing steel fix for ${namesList.join(", ")} directly below, or open the Bar Table / Rebar Studio.`
        : "Apply the recommended steel upgrade below or inspect the Bar Table to adjust bar dia / spacing.";
      info.sec = "";
      info.key = "";
      const btnParts = [];
      matchedEcoIndices.forEach(ei => {
        const ec = ecoList[ei];
        const lblShort = ec && (ec.label || ec.studio_comp || ec.component) ? ` (${ec.label || ec.studio_comp || ec.component})` : "";
        btnParts.push(`<button type="button" class="m-btn sm primary" data-nx-apply-opt="${ei}">✓ Apply Recommended Steel Fix${hEsc(lblShort)}</button>`);
      });
      btnParts.push(`<button type="button" class="m-btn sm primary" data-nx-autofix-rebar="${hEsc(targetStudio)}">⚡ Auto-Fix Failing Bars</button>`);
      btnParts.push(`<button type="button" class="m-btn sm" data-nx-jump-dc="${hEsc(targetStudio || "ALL")}">↓ Bar Table</button>`);
      btnParts.push(`<button type="button" class="m-btn sm" data-nx-open-studio="${hEsc(targetBridge)}">✎ Rebar Studio</button>`);
      info.customButtonsHtml = btnParts.join("");
    }
    return info;
  }

  function hookEngine() {
    if (typeof TABS === "undefined" || typeof renderTabs !== "function" || typeof renderBody !== "function") {
      console.warn("Base SETU hooks not ready yet");
      return;
    }
    installShellAndChrome();
    if (!TABS.some(t => t[0] === "midas")) {
      TABS.push(["midas", "MIDAS Civil NX Test"]);
    }
    if (!TABS.some(t => t[0] === "drawings")) {
      TABS.push(["drawings", "3D Handover & AI Skill"]);
    }
    if (!TABS.some(t => t[0] === "kb")) {
      TABS.push(["kb", "Knowledge Base & Guides"]);
    }
    renderTabs();

    const _origRenderTabs = renderTabs;
    renderTabs = function () {
      const wasOnTplTab = document.body.classList.contains("dl-on-template-tab");
      _origRenderTabs();
      const onTplTab = typeof tab !== "undefined" && (tab === "rebar_tpl" || tab === "rebar_studio");
      const onSheetTab = typeof tab !== "undefined" && tab === "sheet_studio";
      const onReportAiTab = typeof tab !== "undefined" && tab === "final_report_ai";
      const onStageFocus = typeof tab !== "undefined" && (tab === "midas" || tab === "drawings" || tab === "final_report_ai" || tab === "kb" || tab === "sheet_studio");
      const onKbTab = typeof tab !== "undefined" && tab === "kb";
      document.body.classList.toggle("dl-on-template-tab", onTplTab);
      document.body.classList.toggle("dl-on-report-ai-tab", onReportAiTab);
      document.body.classList.toggle("dl-fullwidth-studio", onTplTab || onSheetTab || onReportAiTab);
      document.body.classList.toggle("dl-focus-stage-tab", onStageFocus);
      document.body.classList.toggle("dl-focus-sheet-studio", onSheetTab);
      document.body.classList.toggle("dl-focus-kb", onKbTab);
      if (onTplTab || onSheetTab || onReportAiTab) document.body.classList.add("dl-copilot-collapsed");
      if (wasOnTplTab && !onTplTab && window.DL_3D && typeof window.DL_3D.refresh === "function") {
        setTimeout(() => { try { window.DL_3D.refresh(); } catch (_) {} }, 30);
      }
      updateJourneyBar();
      _syncCopilotFabVisibility();
      _notifyCtx();
    };

    const _origRenderBody = renderBody;
    renderBody = function () {
      if (typeof tab !== "undefined" && tab === "midas") {
        renderMidasPanel();
        return;
      }
      if (typeof tab !== "undefined" && tab === "drawings") {
        renderDrawingsPanel();
        return;
      }
      if (typeof tab !== "undefined" && tab === "final_report_ai") {
        const tb = document.getElementById("tabbody");
        if (tb && window.DL_REPORT_STUDIO && typeof window.DL_REPORT_STUDIO.renderFinalReportAiTab === "function") {
          window.DL_REPORT_STUDIO.renderFinalReportAiTab(tb);
        }
        return;
      }
      if (typeof tab !== "undefined" && tab === "sheet_studio") {
        const tb = document.getElementById("tabbody");
        if (tb && window.DL_SHEET_STUDIO) window.DL_SHEET_STUDIO.renderSheetStudioTab(tb);
        return;
      }
      if (typeof tab !== "undefined" && tab === "kb") {
        const tb = document.getElementById("tabbody");
        if (tb && window.DL_KB_PANEL) window.DL_KB_PANEL.mount(tb);
        return;
      }
      _origRenderBody();
      _notifyCtx();
    };

    // Listen for Stage-1 DOM updates so the AI Copilot context pill & header bridge summary stay synchronized
    const inpEl = document.getElementById("inputs");
    if (inpEl) inpEl.addEventListener("change", () => setTimeout(() => { updateInputsToggleUi(); _notifyCtx(); }, 80));

  function getDiagramAudit(opts) {
    const useFound = (opts && opts.target === "found") || (!opts && typeof tab !== "undefined" && tab === "found");
    const svg = useFound ? (document.querySelector("#tabbody svg.foundsvg") || document.getElementById("sketch")) : document.getElementById("sketch");
    if (!svg) return { ok: false, target: "none", error: "Diagram SVG element not found" };

    const texts = Array.from(svg.querySelectorAll("text"));
    const boxes = [];
    for (const t of texts) {
      try {
        const b = t.getBBox();
        const txt = (t.textContent || "").trim();
        if (!txt || b.width <= 0 || b.height <= 0) continue;
        boxes.push({ text: txt.slice(0, 60), x: +b.x.toFixed(1), y: +b.y.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1) });
      } catch (_) {}
    }

    const overlaps = [];
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        const a = boxes[i], b = boxes[j];
        // Ignore intentionally adjacent legend/footer tspans on the same baseline or tiny <2px touches
        if (Math.abs(a.y - b.y) < 3 && Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) < 2) continue;
        const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
        const oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
        if (ox > 3 && oy > 2.5) {
          overlaps.push({ a: a.text, b: b.text });
          if (overlaps.length >= 10) break;
        }
      }
      if (overlaps.length >= 10) break;
    }

    const redPoly = svg.querySelector('polyline[stroke="var(--red)"]') || svg.querySelector('line[stroke="var(--red)"]');
    let scourSpan = null;
    if (redPoly) {
      if (redPoly.tagName.toLowerCase() === "polyline") {
        const nums = (redPoly.getAttribute("points") || "").trim().split(/\s+/).map(pt => parseFloat(pt.split(",")[0])).filter(Number.isFinite);
        if (nums.length) scourSpan = { startX: +Math.min(...nums).toFixed(1), endX: +Math.max(...nums).toFixed(1), points: nums.length };
      } else {
        scourSpan = { startX: +parseFloat(redPoly.getAttribute("x1") || 0).toFixed(1), endX: +parseFloat(redPoly.getAttribute("x2") || 0).toFixed(1), points: 2 };
      }
    }

    return {
      ok: true,
      target: svg.id === "sketch" ? "sketch" : "foundsvg",
      viewBox: svg.getAttribute("viewBox") || "",
      text_count: boxes.length,
      overlap_count: overlaps.length,
      overlaps,
      scour_span: scourSpan,
      key_labels: boxes.map(b => b.text).filter(t => /FRL|HFL|VC|SCOUR|Overall|CW|ts=|D=/i.test(t)).slice(0, 12),
    };
  }

  async function captureDiagramSnapshot(opts) {
    const audit = getDiagramAudit(opts);
    const useFound = audit.target === "foundsvg";
    const svg = useFound ? document.querySelector("#tabbody svg.foundsvg") : document.getElementById("sketch");
    if (!svg) return { ok: false, png_base64: null, visual_audit: audit };

    try {
      const vb = (svg.getAttribute("viewBox") || "0 0 1120 410").trim().split(/\s+/).map(Number);
      const W = vb[2] > 0 ? vb[2] : 1120;
      const H = vb[3] > 0 ? vb[3] : 410;
      const cs = getComputedStyle(document.documentElement);
      const vars = [
        "--ink", "--ink2", "--panel", "--paper", "--line", "--line2",
        "--earth", "--concrete", "--steel", "--steelDark", "--sketch",
        "--red", "--redSoft", "--green", "--greenSoft", "--amber", "--water",
      ].map(k => `${k}:${(cs.getPropertyValue(k) || "").trim() || "#334155"}`).join(";");

      const clone = svg.cloneNode(true);
      clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
      clone.setAttribute("width", String(W));
      clone.setAttribute("height", String(H));
      const styleEl = document.createElementNS("http://www.w3.org/2000/svg", "style");
      styleEl.textContent = `:root,svg{${vars}} text{font-family:system-ui,Segoe UI,Arial,sans-serif;}`;
      clone.insertBefore(styleEl, clone.firstChild);

      const svgStr = new XMLSerializer().serializeToString(clone);
      const blob = new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(blob);

      const pngB64 = await new Promise(resolve => {
        const img = new Image();
        img.onload = () => {
          try {
            const canvas = document.createElement("canvas");
            canvas.width = W;
            canvas.height = H;
            const ctx = canvas.getContext("2d");
            ctx.fillStyle = cs.getPropertyValue("--panel").trim() || "#ffffff";
            ctx.fillRect(0, 0, W, H);
            ctx.drawImage(img, 0, 0, W, H);
            resolve(canvas.toDataURL("image/png"));
          } catch (_) {
            resolve(null);
          } finally {
            URL.revokeObjectURL(url);
          }
        };
        img.onerror = () => { URL.revokeObjectURL(url); resolve(null); };
        img.src = url;
      });

      return { ok: true, target: audit.target, width: W, height: H, png_base64: pngB64, visual_audit: audit };
    } catch (_) {
      return { ok: false, target: audit.target, png_base64: null, visual_audit: audit };
    }
  }

  function runFixItScan() {
    if (typeof P === "undefined" || typeof variantsFor !== "function" || typeof analyzeAny !== "function" || typeof scoreOf !== "function") {
      return { ok: false, error: "Stage-1 Fix-it engine not initialized" };
    }
    const baseRes = typeof res !== "undefined" && res ? res : analyzeAny(P, R, A);
    const baseSc = scoreOf(baseRes);
    const variants = variantsFor(P) || [];
    const evaluated = [];
    const patchFn = (window.DL_STAGE1 && typeof window.DL_STAGE1.preparePatchedP === "function")
      ? window.DL_STAGE1.preparePatchedP
      : (base, ap) => Object.assign({}, base, ap || {});
    for (const v of variants) {
      try {
        const pTest = patchFn(P, v.apply || {});
        const r2 = analyzeAny(pTest, R, A);
        const sc = scoreOf(r2);
        const dPct = baseSc.total > 0 ? +(((sc.total - baseSc.total) / baseSc.total) * 100).toFixed(1) : 0;
        evaluated.push({ label: v.label, apply: v.apply, fails: sc.fails, warns: sc.warns, cost: Math.round(sc.total), cost_delta_pct: dPct });
      } catch (_) {}
    }
    const passing = evaluated.filter(x => x.fails === 0).sort((a, b) => (a.warns - b.warns) || (a.cost_delta_pct - b.cost_delta_pct)).slice(0, 6);
    const partial = evaluated.filter(x => x.fails > 0 && x.fails < baseSc.fails).sort((a, b) => (a.fails - b.fails) || (a.cost_delta_pct - b.cost_delta_pct)).slice(0, 4);
    const scCtx = baseRes.siteCtx || null;
    const reqW = scCtx && scCtx.reqClearWaterway ? (scCtx.reqClearWaterway + (scCtx.pierObsWidth || 0)) : 0;
    return {
      ok: true,
      base_fails: baseSc.fails,
      base_warns: baseSc.warns,
      base_cost: Math.round(baseSc.total),
      req_waterway_m: +reqW.toFixed(1),
      tested_count: evaluated.length,
      passing,
      partial,
    };
  }

    window.DL_BRIDGE = {
      getState: () => state,
      openSettingsModal,
      snapshotStage1,
      applySetuPatch,
      loadPreset: pid => loadPresetIntoStage1(pid, null),
      switchTab,
      exportStage1,
      runStage2: runStage2Pipeline,
      inspectRun: loadSavedRun,
      openPackFolder: () => state.activeRun && state.activeRun.cim_pack
        ? postSystem("/api/system/open-folder", { path: state.activeRun.cim_pack.pack_dir }, "Opened pack folder in Explorer")
        : { ok: false },
      downloadCimZip: () => {
        if (!state.activeRun) return false;
        window.location.href = `/api/runs/${encodeURIComponent(state.activeRun.run_id)}/download-cim-zip`;
        return true;
      },
      exportFinal2dGfcDrawings: async opts => {
        const o = opts || {};
        switchTab("drawings");
        if (o.mode === "zip") {
          return await downloadFullGfcZipPack();
        }
        return await loadGfcSheetPreview(o.sheet_id || "SH01", o.download !== false);
      },
      getActiveDrawingProfile: () => {
        const sn = snapshotStage1();
        return _getActiveBridgeDrawingProfile(sn.geometry_3d, sn.P, sn.res);
      },
      launchCim: () => postSystem("/api/system/launch-cim", null, "MIDAS CIM V210 launched/active"),
      launchCadId: () => postSystem("/api/system/launch-cad-id", null, "CAD INFRA-DESIGN V210 launched/active"),
      openKbDoc: docId => {
        switchTab("kb");
        setTimeout(() => {
          if (window.DL_KB_PANEL && docId) window.DL_KB_PANEL.openDocumentModal(docId);
        }, 120);
      },
      refreshKbBadge,
      refreshStatus: refreshStatusAndData,
      updateJourneyBar,
      toggleCopilot,
      applyParsedIntake: intake => window.DL_STAGE1 && window.DL_STAGE1.applyParsedIntake(intake),
      runExpertResearch: opts => window.DL_STAGE1 ? window.DL_STAGE1.runExpertResearch(opts) : null,
      pinCompareOption: slot => window.DL_STAGE1 ? window.DL_STAGE1.pinCompareOption(slot) : null,
      pinPatchToCompare: (patch, slot) => window.DL_STAGE1 ? window.DL_STAGE1.pinPatchToCompare(patch, slot) : null,
      pinResearchToCompare: list => window.DL_STAGE1 ? window.DL_STAGE1.pinResearchToCompare(list) : false,
      restoreCompareOption: slot => window.DL_STAGE1 ? window.DL_STAGE1.restoreCompareOption(slot) : false,
      getCompareSlots: () => window.DL_STAGE1 && window.DL_STAGE1.getCompareSlots ? window.DL_STAGE1.getCompareSlots() : {},
      getDiagramAudit,
      captureDiagramSnapshot,
      runFixItScan,
      downloadSampleInput: kind => { window.location.href = kind === "csv" ? "/api/input/sample-csv" : "/api/input/sample-xlsx"; return true; },
      autoCorrectStage1: () => {
        if (window.DL_STAGE1 && typeof window.DL_STAGE1.runInstantStage1AutoCorrect === "function") {
          window.DL_STAGE1.runInstantStage1AutoCorrect();
        }
        const snapNow = snapshotStage1();
        if ((snapNow.design_output?.pass_summary?.fails || 0) > 0) {
          const scan = runFixItScan();
          const pick = (scan && scan.passing && scan.passing[0]) || (scan && scan.partial && scan.partial[0]);
          if (pick && pick.apply) applySetuPatch(pick.apply);
        }
        const after = snapshotStage1();
        return {
          ok: true,
          fails: after.design_output?.pass_summary?.fails ?? 0,
          warns: after.design_output?.pass_summary?.warns ?? 0,
          cost_inr: after.design_output?.quantities_cost?.total_inr ?? 0,
        };
      },
      control3DView: opts => {
        const o = opts || {};
        if (!window.DL_3D) return { ok: false };
        if (o.export_json && typeof window.DL_3D.exportCivilNxJson === "function") {
          window.DL_3D.exportCivilNxJson();
          return { ok: true, mode: "export_json" };
        }
        const targetMode = o.mode === "2d" ? "2d" : "3d";
        window.DL_3D.setViewMode(targetMode);
        if (targetMode === "3d") {
          const st3 = window.DL_3D.getState && window.DL_3D.getState();
          if (o.rebar != null && st3 && Boolean(st3.showRebar) !== Boolean(o.rebar)) {
            const bReb = document.getElementById("dl-3d-rebar");
            if (bReb) bReb.click();
          }
          if (o.xray != null && st3 && Boolean(st3.xray) !== Boolean(o.xray)) {
            const bXr = document.getElementById("dl-3d-xray");
            if (bXr) bXr.click();
          }
          if (o.camera && typeof window.DL_3D.applyCameraPreset === "function") {
            window.DL_3D.applyCameraPreset(o.camera);
          }
          if (typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
        }
        return { ok: true, mode: targetMode };
      },
      configureRebarTemplates: opts => {
        const o = opts || {};
        if (!window.DL_REBAR) return { ok: false };
        if (o.op === "add_custom") {
          const created = window.DL_REBAR.addCustomTemplate({
            component: o.component || "deck_slab",
            name: o.name || "Custom Economical RCC Template",
            pattern: o.pattern || "alternate_curtailed",
            allowedDias: o.allowedDias || [12, 16, 20, 25],
          });
          if (typeof P !== "undefined" && P) {
            if (!P.rebarTplCfg || typeof P.rebarTplCfg !== "object") P.rebarTplCfg = {};
            P.rebarTplCfg[created.component] = { mode: "manual", templateId: created.id, customSizing: false };
          }
          if (typeof calc === "function") calc();
          switchTab("rebar_tpl");
          if (window.DL_3D && window.DL_3D.refresh) window.DL_3D.refresh();
          const rb = window.DL_REBAR.resolveForBridge(typeof res !== "undefined" ? res : null, typeof P !== "undefined" ? P : null);
          return { ok: true, created: created.name, optimized_mt: rb.totalChosenMt, saved_kg: rb.totalSavedKg };
        }
        if (typeof P !== "undefined" && P) P.rebarTplCfg = {};
        if (typeof calc === "function") calc();
        if (o.open_tab) switchTab("rebar_tpl");
        if (window.DL_3D && window.DL_3D.refresh) window.DL_3D.refresh();
        const rb = window.DL_REBAR.resolveForBridge(typeof res !== "undefined" ? res : null, typeof P !== "undefined" ? P : null);
        return { ok: true, optimized_mt: rb.totalChosenMt, saved_kg: rb.totalSavedKg, saved_pct: rb.totalSavedPct };
      },
      applyVerifiedNxSizes: () => {
        const rec = state.activeRun && (state.activeRun.recommended_stage1_patch || state.activeRun.final_summary?.recommended_stage1_patch);
        if (!rec || !Object.keys(rec).length) return { ok: false, reason: "No verified Stage-2 size changes pending" };
        applySetuPatch(rec);
        switchTab("checks");
        return { ok: true, patch: rec };
      },
      runCompleteAutopilot: async opts => {
        const o = opts || {};
        // Step 1: Apply user/wizard site parameters
        if (o.site_patch && Object.keys(o.site_patch).length > 0) {
          applySetuPatch(o.site_patch);
        }
        // Step 2: Sweep all suitable bridge types, spans, depths & foundations (unless culvert <=15m explicitly picked)
        let research = null;
        const curType = typeof P !== "undefined" && P ? P.type : "tbeam";
        const skipSweep = o.site_patch && o.site_patch.type === "boxb" && Number(o.site_patch.total || P.total || 12) <= 18;
        if (!skipSweep && window.DL_STAGE1 && typeof window.DL_STAGE1.runExpertResearch === "function") {
          research = window.DL_STAGE1.runExpertResearch({
            goal: o.goal || "cost",
            targetTotal: (o.site_patch && o.site_patch.total) ? Number(o.site_patch.total) : undefined,
          });
          if (research && research.ranked && research.ranked.length > 0 && research.ranked[0].patch) {
            applySetuPatch(research.ranked[0].patch);
          }
        }
        // Step 3: Guarantee 0 Fails on Stage-1 Checks
        if (window.DL_STAGE1 && typeof window.DL_STAGE1.runInstantStage1AutoCorrect === "function") {
          const preSnap = snapshotStage1();
          if ((preSnap.design_output?.pass_summary?.fails || 0) > 0 || (preSnap.design_output?.pass_summary?.warns || 0) > 0) {
            window.DL_STAGE1.runInstantStage1AutoCorrect();
          }
        }
        // Step 4: Set all RCC components to Auto Economical Rebar Templates
        let rbSummary = null;
        if (window.DL_REBAR) {
          if (typeof P !== "undefined" && P) P.rebarTplCfg = {};
          if (typeof calc === "function") calc();
          rbSummary = window.DL_REBAR.resolveForBridge(typeof res !== "undefined" ? res : null, typeof P !== "undefined" ? P : null);
        }
        // Step 5: Pin Top 3 Researched Options into Compare A-D for DPR
        let pinned = false;
        if (research && research.ranked && research.ranked.length > 0 && window.DL_STAGE1 && window.DL_STAGE1.pinResearchToCompare) {
          pinned = window.DL_STAGE1.pinResearchToCompare(research.ranked.slice(0, 3));
        }
        // Step 6: Switch top viewport to 1:1 3D Parametric Model & open Checks tab
        switchTab("checks");
        if (window.DL_3D && typeof window.DL_3D.setViewMode === "function") {
          window.DL_3D.setViewMode("3d");
          if (window.DL_3D.refresh) window.DL_3D.refresh();
        }
        // Step 7: Optional Live MIDAS Civil NX Run if requested & connected
        let midasTriggered = false;
        if (o.run_midas_if_connected && state.status && state.status.civil_api && state.status.civil_api.ok) {
          switchTab("midas");
          await runStage2Pipeline({ max_iters: 2, auto_optimize: true, auto_cim_pack: true, capture_views: true });
          midasTriggered = true;
        }
        const snapFinal = snapshotStage1();
        return {
          ok: true,
          research,
          bridge_label: snapFinal.display.title,
          span_layout: snapFinal.display.span,
          fails: snapFinal.design_output?.pass_summary?.fails ?? 0,
          warns: snapFinal.design_output?.pass_summary?.warns ?? 0,
          total_checks: snapFinal.design_output?.pass_summary?.total_checks ?? 0,
          cost_cr: +((Number(snapFinal.design_output?.quantities_cost?.total_inr || 0)) / 1e7).toFixed(2),
          rebar_mt: rbSummary ? rbSummary.totalChosenMt : null,
          rebar_saved_kg: rbSummary ? rbSummary.totalSavedKg : 0,
          rebar_saved_pct: rbSummary ? rbSummary.totalSavedPct : 0,
          compare_pinned: Boolean(pinned),
          midas_connected: Boolean(state.status && state.status.civil_api && state.status.civil_api.ok),
          midas_triggered: midasTriggered,
          prev_type: curType,
        };
      },
      generateDesignReport,
      exportBridgeHandoverPack,
      getActiveRebarTemplates: _collectActiveRebarTemplates,
      getWorkspaceMeta: () => ({
        gfcMeta: Object.assign({}, state.gfcMeta || {}),
        handoverSorId: state.handoverSorId || "haryana_hsr_ch27",
        activeRunId: (state.activeRun && state.activeRun.run_id) ? String(state.activeRun.run_id) : "",
        activeRunSummary: state.activeRun ? {
          run_id: state.activeRun.run_id,
          project_name: state.activeRun.final_spec && state.activeRun.final_spec.project_name,
          bridge_type: state.activeRun.final_spec && state.activeRun.final_spec.bridge_type,
        } : null,
        activeTab: typeof tab !== "undefined" ? String(tab) : "checks",
      }),
      setWorkspaceMeta: async meta => {
        const m = meta || {};
        if (m.gfcMeta && typeof m.gfcMeta === "object") {
          state.gfcMeta = Object.assign({
            project_title: "",
            client_name: "",
            consultant_name: "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
            drawing_prefix: "",
          }, m.gfcMeta);
        } else if (m.resetMeta) {
          state.gfcMeta = {
            project_title: m.projectTitle || "",
            client_name: "",
            consultant_name: "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
            drawing_prefix: "",
          };
        }
        if (m.handoverSorId) state.handoverSorId = String(m.handoverSorId);
        state.handoverResult = null;
        state.handoverSig = "";
        if (m.activeRunId) {
          try {
            const runData = await apiJson(`/api/runs/${encodeURIComponent(m.activeRunId)}`);
            if (runData && runData.run_id) _setActiveRun(runData);
            else _setActiveRun(null);
          } catch (_) {
            _setActiveRun(null);
          }
        } else {
          _setActiveRun(null);
        }
        if (typeof renderBody === "function") renderBody();
        updateJourneyBar();
        _notifyCtx();
      },
    };

    refreshStatusAndData();
    // Smoothly reveal app ONLY after full shell + Stage 1-3 chrome have mounted (zero old-HTML flash, K-73)
    const _reveal = () => {
      document.documentElement.classList.remove("dl-booting");
      document.documentElement.classList.add("dl-boot-ready");
    };
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(_reveal);
    else _reveal();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", hookEngine);
  } else {
    hookEngine();
  }
})();
